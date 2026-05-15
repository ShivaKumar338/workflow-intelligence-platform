from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, get_db
from app.models import EmployeeProfile, Project, ProjectMember, Task, User, UserRole

router = APIRouter(prefix="/search", tags=["search"])


@router.get("", response_model=dict[str, Any])
async def global_search(
    q: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = (q or "").strip()
    if len(q) < 2:
        return {"employees": [], "tasks": [], "projects": []}

    term = f"%{q}%"

    emp_stmt = (
        select(EmployeeProfile)
        .options(selectinload(EmployeeProfile.user))
        .join(User, User.id == EmployeeProfile.user_id)
        .where(
            or_(
                User.full_name.ilike(term),
                User.email.ilike(term),
                EmployeeProfile.title.ilike(term),
            )
        )
        .limit(15)
    )
    if user.role == UserRole.employee:
        emp_stmt = emp_stmt.where(User.id == user.id)
    emps = (await db.execute(emp_stmt)).scalars().all()
    employees_out = [
        {
            "user_id": str(ep.user_id),
            "email": ep.user.email,
            "full_name": ep.user.full_name,
            "title": ep.title,
        }
        for ep in emps
        if ep.user
    ]

    proj_stmt = select(Project).where(Project.name.ilike(term)).limit(10)
    if user.role == UserRole.manager:
        proj_stmt = proj_stmt.where(Project.owner_id == user.id)
    elif user.role == UserRole.employee:
        proj_stmt = (
            select(Project)
            .join(ProjectMember, ProjectMember.project_id == Project.id)
            .where(ProjectMember.user_id == user.id, Project.name.ilike(term))
            .limit(10)
        )
    projects = (await db.execute(proj_stmt)).scalars().all()
    projects_out = [
        {"id": str(p.id), "name": p.name, "status": p.status.value} for p in projects
    ]

    task_stmt = select(Task).join(Project).where(Task.title.ilike(term)).limit(15)
    if user.role == UserRole.manager:
        task_stmt = task_stmt.where(Project.owner_id == user.id)
    elif user.role == UserRole.employee:
        task_stmt = (
            select(Task)
            .join(Project)
            .join(ProjectMember, ProjectMember.project_id == Project.id)
            .where(
                ProjectMember.user_id == user.id,
                Task.title.ilike(term),
            )
            .limit(15)
        )
    tasks = (await db.execute(task_stmt)).scalars().all()
    tasks_out = [
        {
            "id": str(t.id),
            "title": t.title,
            "project_id": str(t.project_id),
            "status": t.status.value,
        }
        for t in tasks
    ]

    return {
        "employees": employees_out,
        "tasks": tasks_out,
        "projects": projects_out,
    }
