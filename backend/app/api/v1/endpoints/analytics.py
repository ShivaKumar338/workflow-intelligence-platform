from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, require_roles
from app.models import EmployeeProfile, Task, TaskStatus, User, UserRole

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary", response_model=dict[str, Any])
async def summary(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.manager, UserRole.admin)),
):
    total_tasks = int(await db.scalar(select(func.count(Task.id))) or 0)
    done = int(
        await db.scalar(
            select(func.count(Task.id)).where(Task.status == TaskStatus.done)
        )
        or 0
    )
    delayed = int(
        await db.scalar(
            select(func.count(Task.id)).where(Task.status == TaskStatus.delayed)
        )
        or 0
    )
    active_tasks = int(
        await db.scalar(
            select(func.count(Task.id)).where(
                Task.status.in_(
                    [
                        TaskStatus.backlog,
                        TaskStatus.in_progress,
                        TaskStatus.delayed,
                    ]
                )
            )
        )
        or 0
    )

    team_efficiency = float(
        (
            await db.scalar(select(func.avg(EmployeeProfile.productivity_score)))
            or 0.0
        )
    )
    ai_confidence_avg = float(
        (
            await db.scalar(select(func.avg(EmployeeProfile.ai_confidence_score)))
            or 0.0
        )
    )

    emps = (
        await db.execute(
            select(EmployeeProfile).order_by(
                EmployeeProfile.productivity_score.desc()
            )
        )
    ).scalars().all()
    leaderboard = [
        {
            "user_id": str(ep.user_id),
            "productivity": ep.productivity_score,
            "collaboration": ep.collaboration_score,
            "ai_confidence": ep.ai_confidence_score,
        }
        for ep in emps[:20]
    ]

    return {
        "tasks_total": total_tasks,
        "tasks_done": done,
        "tasks_delayed": delayed,
        "active_tasks": active_tasks,
        "team_efficiency": round(team_efficiency, 2),
        "ai_confidence_avg": round(ai_confidence_avg, 2),
        "leaderboard": leaderboard,
    }


@router.get("/me", response_model=dict[str, Any])
async def my_stats(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    profile = await db.scalar(
        select(EmployeeProfile).where(EmployeeProfile.user_id == user.id)
    )
    if not profile:
        return {"message": "No employee profile"}
    my_tasks = (
        await db.execute(select(Task).where(Task.assignee_id == user.id))
    ).scalars().all()
    active = len(
        [
            t
            for t in my_tasks
            if t.status
            in (
                TaskStatus.backlog,
                TaskStatus.in_progress,
                TaskStatus.delayed,
            )
        ]
    )
    return {
        "productivity_score": profile.productivity_score,
        "collaboration_score": profile.collaboration_score,
        "ai_confidence_score": profile.ai_confidence_score,
        "tasks_assigned": len(my_tasks),
        "tasks_done": len([t for t in my_tasks if t.status == TaskStatus.done]),
        "active_tasks": active,
    }
