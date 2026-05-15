import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, require_roles
from app.models import User, UserRole
from app.services import workflow_engine as wf
from app.websocket.manager import manager

router = APIRouter(prefix="/workflow", tags=["workflow"])


@router.post("/projects/{project_id}/stages/{stage_id}/start")
async def start_stage(
    project_id: uuid.UUID,
    stage_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.manager, UserRole.admin)),
):
    from app.api.v1.endpoints.projects import _get_project_allowed

    p = await _get_project_allowed(db, user, project_id)
    if not p:
        raise HTTPException(404, "Not found")
    if user.role == UserRole.manager and p.owner_id != user.id:
        raise HTTPException(403, "Forbidden")
    try:
        st = await wf.start_stage(db, project_id, stage_id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    await db.commit()
    await manager.broadcast_project(
        project_id,
        {"type": "stage_updated", "stage_id": str(stage_id), "status": st.status.value},
    )
    return {"ok": True, "status": st.status.value}


@router.post("/projects/{project_id}/stages/{stage_id}/submit")
async def submit_stage(
    project_id: uuid.UUID,
    stage_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.manager, UserRole.admin, UserRole.employee)),
):
    from app.api.v1.endpoints.projects import _get_project_allowed

    p = await _get_project_allowed(db, user, project_id)
    if not p:
        raise HTTPException(404, "Not found")
    try:
        st = await wf.submit_stage_for_approval(db, project_id, stage_id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    await db.commit()
    await manager.broadcast_project(
        project_id,
        {"type": "stage_updated", "stage_id": str(stage_id), "status": st.status.value},
    )
    return {"ok": True, "status": st.status.value}


@router.post("/projects/{project_id}/stages/{stage_id}/approve")
async def approve_stage(
    project_id: uuid.UUID,
    stage_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.manager, UserRole.admin)),
):
    from app.api.v1.endpoints.projects import _get_project_allowed

    p = await _get_project_allowed(db, user, project_id)
    if not p:
        raise HTTPException(404, "Not found")
    if user.role == UserRole.manager and p.owner_id != user.id:
        raise HTTPException(403, "Forbidden")
    try:
        st = await wf.approve_stage(db, project_id, stage_id, user.id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    await db.commit()
    await manager.broadcast_project(
        project_id,
        {"type": "stage_updated", "stage_id": str(stage_id), "status": st.status.value},
    )
    return {"ok": True, "status": st.status.value}


@router.post("/projects/{project_id}/stages/{stage_id}/reject")
async def reject_stage(
    project_id: uuid.UUID,
    stage_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.manager, UserRole.admin)),
):
    from app.api.v1.endpoints.projects import _get_project_allowed

    p = await _get_project_allowed(db, user, project_id)
    if not p:
        raise HTTPException(404, "Not found")
    if user.role == UserRole.manager and p.owner_id != user.id:
        raise HTTPException(403, "Forbidden")
    try:
        st = await wf.reject_stage(db, project_id, stage_id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    await db.commit()
    await manager.broadcast_project(
        project_id,
        {"type": "stage_updated", "stage_id": str(stage_id), "status": st.status.value},
    )
    return {"ok": True, "status": st.status.value}


@router.get("/projects/{project_id}/health", response_model=dict[str, Any])
async def workflow_health(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from app.api.v1.endpoints.projects import _get_project_allowed

    p = await _get_project_allowed(db, user, project_id)
    if not p:
        raise HTTPException(404, "Not found")
    blocked = [s for s in p.stages if s.status.value == "blocked"]
    awaiting = [s for s in p.stages if s.status.value == "awaiting_approval"]
    return {
        "blocked_stages": len(blocked),
        "awaiting_approval": len(awaiting),
        "total_stages": len(p.stages),
    }
