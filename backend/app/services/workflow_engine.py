from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import (
    Project,
    StageEdge,
    StageStatus,
    Task,
    TaskStatus,
    WorkflowStage,
)


async def refresh_stage_gates(session: AsyncSession, project_id: uuid.UUID) -> None:
    result = await session.execute(
        select(WorkflowStage)
        .where(WorkflowStage.project_id == project_id)
        .options(selectinload(WorkflowStage.tasks))
    )
    stages: list[WorkflowStage] = list(result.scalars().all())
    if not stages:
        return

    eres = await session.execute(
        select(StageEdge).where(StageEdge.project_id == project_id)
    )
    edges: list[StageEdge] = list(eres.scalars().all())

    incoming: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    for e in edges:
        incoming[e.target_stage_id].append(e.source_stage_id)

    stage_by_id = {s.id: s for s in stages}

    for st in stages:
        preds = incoming.get(st.id, [])
        if not preds:
            if st.status == StageStatus.locked:
                st.status = StageStatus.pending
            continue
        all_approved = all(
            stage_by_id[p].status == StageStatus.approved for p in preds if p in stage_by_id
        )
        any_rejected = any(
            stage_by_id[p].status == StageStatus.rejected for p in preds if p in stage_by_id
        )
        if any_rejected:
            if st.status not in (StageStatus.locked, StageStatus.rejected):
                st.status = StageStatus.blocked
        elif all_approved:
            if st.status == StageStatus.locked:
                st.status = StageStatus.pending
            elif st.status == StageStatus.blocked:
                st.status = StageStatus.pending
        else:
            if st.status in (StageStatus.pending, StageStatus.in_progress):
                st.status = StageStatus.locked


async def approve_stage(
    session: AsyncSession,
    project_id: uuid.UUID,
    stage_id: uuid.UUID,
    approver_id: uuid.UUID,
) -> WorkflowStage:
    st = await session.get(WorkflowStage, stage_id)
    if not st or st.project_id != project_id:
        raise ValueError("Stage not found")
    if st.status not in (
        StageStatus.pending,
        StageStatus.in_progress,
        StageStatus.awaiting_approval,
    ):
        raise ValueError("Stage cannot be approved in its current state")

    st.status = StageStatus.approved
    st.approved_by_id = approver_id
    st.approved_at = datetime.now(timezone.utc)

    for t in st.tasks:
        if t.status != TaskStatus.done:
            t.status = TaskStatus.done

    await refresh_stage_gates(session, project_id)
    await session.flush()
    return st


async def reject_stage(
    session: AsyncSession,
    project_id: uuid.UUID,
    stage_id: uuid.UUID,
) -> WorkflowStage:
    st = await session.get(WorkflowStage, stage_id)
    if not st or st.project_id != project_id:
        raise ValueError("Stage not found")
    st.status = StageStatus.rejected
    st.approved_by_id = None
    st.approved_at = None

    eres = await session.execute(
        select(StageEdge).where(
            StageEdge.project_id == project_id,
            StageEdge.target_stage_id == stage_id,
        )
    )
    for edge in eres.scalars().all():
        parent = await session.get(WorkflowStage, edge.source_stage_id)
        if parent and parent.status == StageStatus.approved:
            parent.status = StageStatus.awaiting_approval

    await refresh_stage_gates(session, project_id)
    await session.flush()
    return st


async def start_stage(
    session: AsyncSession, project_id: uuid.UUID, stage_id: uuid.UUID
) -> WorkflowStage:
    st = await session.get(WorkflowStage, stage_id)
    if not st or st.project_id != project_id:
        raise ValueError("Stage not found")
    if st.status != StageStatus.pending:
        raise ValueError("Stage is not ready to start")
    st.status = StageStatus.in_progress
    for t in st.tasks:
        if t.status == TaskStatus.backlog:
            t.status = TaskStatus.in_progress
    await session.flush()
    return st


async def submit_stage_for_approval(
    session: AsyncSession, project_id: uuid.UUID, stage_id: uuid.UUID
) -> WorkflowStage:
    st = await session.get(WorkflowStage, stage_id)
    if not st or st.project_id != project_id:
        raise ValueError("Stage not found")
    if st.status != StageStatus.in_progress:
        raise ValueError("Stage must be in progress")
    open_tasks = [t for t in st.tasks if t.status not in (TaskStatus.done, TaskStatus.rejected)]
    if open_tasks:
        raise ValueError("All tasks in the stage must be completed first")
    st.status = StageStatus.awaiting_approval
    await session.flush()
    return st
