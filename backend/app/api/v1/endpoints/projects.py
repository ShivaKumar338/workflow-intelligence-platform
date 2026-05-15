from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
)
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, get_db, require_roles
from app.models import (
    AvailabilityStatus,
    EmployeeProfile,
    Notification,
    Project,
    ProjectMember,
    ProjectStatus,
    StageEdge,
    Task,
    TaskStatus,
    User,
    UserRole,
    WorkflowStage,
)
from app.services.document_extract import extract_text_from_file
from app.services.email_resend import send_project_clarity_email
from app.services.gemini import (
    analyze_requirements_text,
    build_team_candidates,
    rank_employees_for_skills,
)
from app.services.skill_matching import (
    employee_level_for_requirement,
    merge_required_skills_for_matching,
    normalize_analysis_skills,
)
from app.services.workflow_engine import refresh_stage_gates
from app.websocket.manager import manager
from app.workers.tasks import send_assignment_emails

router = APIRouter(prefix="/projects", tags=["projects"])


class ProjectSummary(BaseModel):
    id: uuid.UUID
    name: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TeamSelectIn(BaseModel):
    team_rank: int = Field(ge=1, le=10)


class TaskStatusUpdate(BaseModel):
    status: str


class TaskCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    description: str = ""
    stage_id: uuid.UUID | None = None
    priority: str = "medium"
    complexity: str = "medium"
    required_skills: list[str] = Field(default_factory=list)


class SendProjectClarityIn(BaseModel):
    user_ids: list[uuid.UUID] = Field(
        default_factory=list,
        description="Recipients; empty = all project members",
    )


def _project_members_payload(
    p: Project, umap: dict[uuid.UUID, User]
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in p.members:
        u = umap.get(m.user_id)
        if not u:
            continue
        out.append(
            {
                "user_id": str(m.user_id),
                "email": u.email,
                "full_name": u.full_name,
                "role_label": m.role_label,
            }
        )
    return out


def _project_query_for_user(user: User):
    stmt = select(Project).order_by(Project.created_at.desc())
    if user.role == UserRole.admin:
        return stmt
    if user.role == UserRole.manager:
        return stmt.where(Project.owner_id == user.id)
    return (
        stmt.join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(ProjectMember.user_id == user.id)
        .distinct()
    )


@router.get("", response_model=list[ProjectSummary])
async def list_projects(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(_project_query_for_user(user))
    projects = result.scalars().all()
    out: list[ProjectSummary] = []
    for p in projects:
        out.append(
            ProjectSummary(
                id=p.id,
                name=p.name,
                status=p.status.value,
                created_at=p.created_at,
            )
        )
    return out


@router.post("/from-requirements", response_model=ProjectSummary)
async def create_from_requirements(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.manager, UserRole.admin)),
    requirements_notes: str = Form(""),
    file: UploadFile | None = File(None),
):
    chunks: list[str] = []
    if requirements_notes.strip():
        chunks.append(requirements_notes.strip())
    if file and file.filename:
        raw = await file.read()
        chunks.append(extract_text_from_file(file.filename, raw))
    combined = "\n\n".join(chunks).strip()
    if not combined:
        raise HTTPException(400, "Provide notes and/or a document")

    raw_analysis = await analyze_requirements_text(combined)
    analysis = normalize_analysis_skills(raw_analysis)
    project_name = analysis.get("project_name") or "New initiative"
    mini_prd = analysis.get("mini_prd") or {}

    project = Project(
        name=project_name,
        description=combined[:8000],
        owner_id=user.id,
        status=ProjectStatus.planning,
        mini_prd=mini_prd if isinstance(mini_prd, dict) else {"summary": str(mini_prd)},
        ai_analysis=analysis,
    )
    db.add(project)
    await db.flush()

    stage_names: list[str] = list(analysis.get("workflow_stages") or [])
    if not stage_names:
        stage_names = [
            "Requirements",
            "Design",
            "Implementation",
            "Testing",
            "Deployment",
        ]

    stages: list[WorkflowStage] = []
    for i, name in enumerate(stage_names):
        st = WorkflowStage(
            project_id=project.id,
            name=name,
            description="",
            order_index=i,
            position_x=float(i * 320),
            position_y=40.0,
        )
        db.add(st)
        stages.append(st)
    await db.flush()

    for i in range(len(stages) - 1):
        db.add(
            StageEdge(
                project_id=project.id,
                source_stage_id=stages[i].id,
                target_stage_id=stages[i + 1].id,
            )
        )

    task_defs = analysis.get("tasks") or []
    if not isinstance(task_defs, list):
        task_defs = []
    for idx, td in enumerate(task_defs):
        if not isinstance(td, dict):
            continue
        stage = stages[idx % len(stages)]
        skills = td.get("required_skills") or []
        if not isinstance(skills, list):
            skills = []
        t = Task(
            project_id=project.id,
            stage_id=stage.id,
            title=str(td.get("title", f"Task {idx+1}")),
            description=str(td.get("description", "")),
            priority=str(td.get("priority", "medium")),
            complexity=str(td.get("complexity", "medium")),
            required_skills=skills,
        )
        db.add(t)

    db.add(
        Notification(
            user_id=user.id,
            project_id=project.id,
            kind="prd_generated",
            title=f"PRD generated: {project_name}",
            body="Structured PRD, tasks, and DAG are ready. Review AI team options and workflow.",
            read=False,
        )
    )

    await refresh_stage_gates(db, project.id)
    await db.commit()
    await db.refresh(project)
    await manager.broadcast_project(
        project.id, {"type": "project_created", "project_id": str(project.id)}
    )
    return ProjectSummary(
        id=project.id,
        name=project.name,
        status=project.status.value,
        created_at=project.created_at,
    )


async def _get_project_allowed(
    db: AsyncSession, user: User, project_id: uuid.UUID
) -> Project | None:
    p = await db.get(
        Project,
        project_id,
        options=[
            selectinload(Project.stages),
            selectinload(Project.tasks),
            selectinload(Project.members),
        ],
    )
    if not p:
        return None
    if user.role == UserRole.admin or p.owner_id == user.id:
        return p
    if user.role == UserRole.employee:
        for m in p.members:
            if m.user_id == user.id:
                return p
    return None


@router.get("/{project_id}", response_model=dict[str, Any])
async def get_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    p = await _get_project_allowed(db, user, project_id)
    if not p:
        raise HTTPException(404, "Not found")
    mids = [m.user_id for m in p.members]
    umap: dict[uuid.UUID, User] = {}
    if mids:
        ures = await db.execute(select(User).where(User.id.in_(mids)))
        for u in ures.scalars().all():
            umap[u.id] = u
    return {
        "id": str(p.id),
        "name": p.name,
        "description": p.description,
        "status": p.status.value,
        "mini_prd": p.mini_prd,
        "ai_analysis": p.ai_analysis,
        "selected_team_rank": p.selected_team_rank,
        "stages": [
            {
                "id": str(s.id),
                "name": s.name,
                "status": s.status.value,
                "order_index": s.order_index,
                "position": {"x": s.position_x, "y": s.position_y},
            }
            for s in sorted(p.stages, key=lambda x: x.order_index)
        ],
        "tasks": [
            {
                "id": str(t.id),
                "title": t.title,
                "description": t.description,
                "status": t.status.value,
                "stage_id": str(t.stage_id) if t.stage_id else None,
                "assignee_id": str(t.assignee_id) if t.assignee_id else None,
                "required_skills": t.required_skills or [],
            }
            for t in p.tasks
        ],
        "members": _project_members_payload(p, umap),
    }


@router.get("/{project_id}/workflow-graph", response_model=dict[str, Any])
async def workflow_graph(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    p = await _get_project_allowed(db, user, project_id)
    if not p:
        raise HTTPException(404, "Not found")
    eres = await db.execute(select(StageEdge).where(StageEdge.project_id == project_id))
    edges_db = eres.scalars().all()
    now = datetime.now(timezone.utc)
    delayed_task_ids: list[str] = []
    for t in p.tasks:
        if t.due_date and t.due_date < now and t.status not in (
            TaskStatus.done,
            TaskStatus.rejected,
        ):
            delayed_task_ids.append(str(t.id))
    nodes = [
        {
            "id": str(s.id),
            "label": s.name,
            "status": s.status.value,
            "order_index": s.order_index,
            "position": {"x": s.position_x, "y": s.position_y},
        }
        for s in sorted(p.stages, key=lambda x: x.order_index)
    ]
    edges = [
        {
            "id": str(e.id),
            "source": str(e.source_stage_id),
            "target": str(e.target_stage_id),
        }
        for e in edges_db
    ]
    return {"nodes": nodes, "edges": edges, "delayed_task_ids": delayed_task_ids}


async def _compute_team_suggestions(db: AsyncSession, p: Project) -> dict[str, Any]:
    req_norm = merge_required_skills_for_matching(p.ai_analysis or {})

    eres = await db.execute(
        select(EmployeeProfile).options(selectinload(EmployeeProfile.user))
    )
    profiles = eres.scalars().all()
    employees: list[dict[str, Any]] = []
    for ep in profiles:
        if ep.availability == AvailabilityStatus.ooo:
            continue
        u = ep.user
        employees.append(
            {
                "user_id": str(u.id),
                "full_name": u.full_name,
                "title": ep.title,
                "skills": ep.skills or {},
                "productivity_score": ep.productivity_score,
                "collaboration_score": ep.collaboration_score,
                "ai_confidence_score": ep.ai_confidence_score,
            }
        )
    ranked = rank_employees_for_skills(employees, req_norm)
    team_size = int((p.ai_analysis or {}).get("recommended_team_size") or 3)
    team_size = max(2, min(team_size, 8))
    teams = build_team_candidates(ranked, team_size=team_size, num_teams=4)
    return {"required_skills": req_norm, "teams": teams}


@router.get("/{project_id}/team-suggestions", response_model=dict[str, Any])
async def team_suggestions(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.manager, UserRole.admin)),
):
    p = await _get_project_allowed(db, user, project_id)
    if not p or not p.ai_analysis:
        raise HTTPException(404, "Not found or not analyzed yet")
    return await _compute_team_suggestions(db, p)


@router.post("/{project_id}/teams/select", response_model=dict[str, Any])
async def select_team(
    project_id: uuid.UUID,
    body: TeamSelectIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.manager, UserRole.admin)),
):
    p = await _get_project_allowed(db, user, project_id)
    if not p or not p.ai_analysis:
        raise HTTPException(404, "Not found")

    sug = await _compute_team_suggestions(db, p)
    teams = sug["teams"]
    chosen = next((t for t in teams if t["rank"] == body.team_rank), None)
    if not chosen:
        raise HTTPException(400, "Invalid team rank")

    await db.execute(delete(ProjectMember).where(ProjectMember.project_id == project_id))
    for m in chosen["members"]:
        db.add(
            ProjectMember(
                project_id=project_id,
                user_id=uuid.UUID(m["user_id"]),
                role_label="Core contributor",
            )
        )
    p.selected_team_rank = body.team_rank
    p.status = ProjectStatus.active

    member_ids = [uuid.UUID(m["user_id"]) for m in chosen["members"]]
    profiles = (
        await db.execute(
            select(EmployeeProfile).where(EmployeeProfile.user_id.in_(member_ids))
        )
    ).scalars().all()
    profile_by_user = {ep.user_id: ep for ep in profiles}

    for t in p.tasks:
        best = _pick_assignee(t, member_ids, profile_by_user)
        if best:
            t.assignee_id = best

    await db.commit()
    try:
        send_assignment_emails.delay(str(project_id))
    except Exception:
        send_assignment_emails.run(str(project_id))

    await manager.broadcast_project(
        project_id, {"type": "team_selected", "project_id": str(project_id)}
    )
    return {"ok": True, "team": chosen}


def _pick_assignee(
    task: Task,
    member_user_ids: list[uuid.UUID],
    profile_by_user: dict[uuid.UUID, EmployeeProfile],
) -> uuid.UUID | None:
    if not member_user_ids:
        return None
    req = [str(s) for s in (task.required_skills or [])]
    if not req:
        return member_user_ids[0]
    best_uid = member_user_ids[0]
    best_score = -1.0
    for uid in member_user_ids:
        prof = profile_by_user.get(uid)
        skills = prof.skills if prof else {}
        score = 0.0
        for r in req:
            score += employee_level_for_requirement(skills, r)
        if score > best_score:
            best_score = score
            best_uid = uid
    return best_uid


@router.post("/{project_id}/tasks", response_model=dict[str, Any])
async def create_project_task(
    project_id: uuid.UUID,
    body: TaskCreateIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.manager, UserRole.admin)),
):
    p = await _get_project_allowed(db, user, project_id)
    if not p:
        raise HTTPException(404, "Not found")
    if user.role == UserRole.manager and p.owner_id != user.id:
        raise HTTPException(403, "Forbidden")
    stages = sorted(p.stages, key=lambda x: x.order_index)
    sid = body.stage_id
    if sid is None:
        if not stages:
            raise HTTPException(400, "Project has no workflow stages")
        sid = stages[0].id
    elif not any(s.id == sid for s in stages):
        raise HTTPException(400, "Invalid stage_id")
    t = Task(
        project_id=project_id,
        stage_id=sid,
        title=body.title,
        description=body.description,
        priority=body.priority,
        complexity=body.complexity,
        required_skills=body.required_skills,
        status=TaskStatus.backlog,
    )
    db.add(t)
    await db.commit()
    await db.refresh(t)
    await manager.broadcast_project(
        project_id,
        {"type": "task_created", "task_id": str(t.id)},
    )
    return {"id": str(t.id), "title": t.title, "status": t.status.value}


@router.post("/{project_id}/send-project-clarity", response_model=dict[str, Any])
async def send_project_clarity(
    project_id: uuid.UUID,
    body: SendProjectClarityIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.manager, UserRole.admin)),
):
    p = await _get_project_allowed(db, user, project_id)
    if not p:
        raise HTTPException(404, "Not found")
    if user.role == UserRole.manager and p.owner_id != user.id:
        raise HTTPException(403, "Forbidden")
    recipient_ids: list[uuid.UUID] = (
        list(body.user_ids) if body.user_ids else [m.user_id for m in p.members]
    )
    if not recipient_ids:
        raise HTTPException(
            400,
            "No recipients: assign a team first or pass user_ids for project members.",
        )
    member_set = {m.user_id for m in p.members}
    if body.user_ids:
        for uid in recipient_ids:
            if uid not in member_set:
                raise HTTPException(
                    400,
                    detail="All user_ids must be current project team members.",
                )
    users = (
        await db.execute(select(User).where(User.id.in_(recipient_ids)))
    ).scalars().all()
    if not users:
        raise HTTPException(400, "No valid users")

    mini = p.mini_prd or {}
    task_rows = [
        {
            "title": t.title,
            "description": t.description or "",
            "status": t.status.value,
            "required_skills": t.required_skills or [],
        }
        for t in sorted(p.tasks, key=lambda x: x.created_at)
    ]
    results: list[dict[str, Any]] = []
    for u in users:
        results.append(
            send_project_clarity_email(
                to_email=u.email,
                project_name=p.name,
                mini_prd=mini if isinstance(mini, dict) else {"summary": str(mini)},
                tasks=task_rows,
            )
        )
    await manager.broadcast_project(
        project_id,
        {"type": "clarity_emails_sent", "count": len(results)},
    )
    return {"ok": True, "sent": len(results), "results": results}


@router.patch("/{project_id}/tasks/{task_id}/status", response_model=dict[str, Any])
async def update_task_status(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    body: TaskStatusUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    p = await _get_project_allowed(db, user, project_id)
    if not p:
        raise HTTPException(404, "Not found")
    task = await db.get(Task, task_id)
    if not task or task.project_id != project_id:
        raise HTTPException(404, "Task not found")
    if user.role == UserRole.employee and task.assignee_id != user.id:
        raise HTTPException(403, "Not your task")
    try:
        task.status = TaskStatus(body.status)
    except ValueError as e:
        raise HTTPException(400, "Invalid status") from e
    await db.commit()
    await manager.broadcast_project(
        project_id, {"type": "task_updated", "task_id": str(task_id)}
    )
    return {"ok": True, "status": task.status.value}
