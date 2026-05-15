import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, get_db, require_roles
from app.core.security import get_password_hash
from app.models import EmployeeProfile, Task, TaskStatus, User, UserRole

router = APIRouter(prefix="/employees", tags=["employees"])


class EmployeeOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    email: str
    full_name: str
    department: str
    title: str
    skills: dict[str, Any]
    years_experience: int
    productivity_score: float
    collaboration_score: float
    ai_confidence_score: float
    availability: str
    active_workload: int = 0

    model_config = {"from_attributes": True}


class EmployeeCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str
    department: str = "Engineering"
    title: str = "Engineer"
    skills: dict[str, int] = Field(default_factory=dict)
    years_experience: int = 0
    productivity_score: float = 75.0
    collaboration_score: float = 75.0
    ai_confidence_score: float = 70.0


class EmployeePatch(BaseModel):
    department: str | None = None
    title: str | None = None
    skills: dict[str, int] | None = None
    years_experience: int | None = None
    productivity_score: float | None = None
    collaboration_score: float | None = None
    ai_confidence_score: float | None = None
    availability: str | None = None


def _to_out(
    user: User, profile: EmployeeProfile, workload: int = 0
) -> EmployeeOut:
    return EmployeeOut(
        id=profile.id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        department=profile.department,
        title=profile.title,
        skills=profile.skills or {},
        years_experience=profile.years_experience,
        productivity_score=profile.productivity_score,
        collaboration_score=profile.collaboration_score,
        ai_confidence_score=profile.ai_confidence_score,
        availability=profile.availability.value,
        active_workload=workload,
    )


@router.get("", response_model=list[EmployeeOut])
async def list_employees(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles(UserRole.manager, UserRole.admin)),
    search: str | None = Query(None, description="Filter by name, email, title, department"),
):
    counts_res = await db.execute(
        select(Task.assignee_id, func.count(Task.id)).where(
            Task.status.in_(
                [
                    TaskStatus.backlog,
                    TaskStatus.in_progress,
                    TaskStatus.delayed,
                ]
            ),
            Task.assignee_id.isnot(None),
        ).group_by(Task.assignee_id)
    )
    workload: dict[uuid.UUID, int] = {
        row[0]: int(row[1]) for row in counts_res.all() if row[0]
    }

    stmt = select(EmployeeProfile).options(selectinload(EmployeeProfile.user))
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = (
            stmt.join(User, User.id == EmployeeProfile.user_id)
            .where(
                or_(
                    User.full_name.ilike(term),
                    User.email.ilike(term),
                    EmployeeProfile.title.ilike(term),
                    EmployeeProfile.department.ilike(term),
                )
            )
            .order_by(User.full_name)
        )
    else:
        stmt = stmt.join(User, User.id == EmployeeProfile.user_id).order_by(
            User.full_name
        )

    result = await db.execute(stmt)
    rows = result.scalars().all()
    out: list[EmployeeOut] = []
    for p in rows:
        if not p.user:
            continue
        out.append(
            _to_out(p.user, p, workload.get(p.user_id, 0)),
        )
    return out


@router.post("", response_model=EmployeeOut)
async def create_employee(
    data: EmployeeCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles(UserRole.admin)),
):
    exists = await db.scalar(select(User.id).where(User.email == data.email))
    if exists:
        raise HTTPException(400, "Email exists")
    user = User(
        email=data.email,
        hashed_password=get_password_hash(data.password),
        full_name=data.full_name,
        role=UserRole.employee,
    )
    db.add(user)
    await db.flush()
    profile = EmployeeProfile(
        user_id=user.id,
        department=data.department,
        title=data.title,
        skills=data.skills,
        years_experience=data.years_experience,
        productivity_score=data.productivity_score,
        collaboration_score=data.collaboration_score,
        ai_confidence_score=data.ai_confidence_score,
    )
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    await db.refresh(user)
    return _to_out(user, profile, 0)


@router.patch("/{profile_id}", response_model=EmployeeOut)
async def patch_employee(
    profile_id: uuid.UUID,
    data: EmployeePatch,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles(UserRole.admin, UserRole.manager)),
):
    profile = await db.get(EmployeeProfile, profile_id)
    if not profile:
        raise HTTPException(404, "Not found")
    user = await db.get(User, profile.user_id)
    if not user:
        raise HTTPException(404, "User missing")
    for field, val in data.model_dump(exclude_unset=True).items():
        if val is None:
            continue
        if field == "availability":
            from app.models import AvailabilityStatus

            profile.availability = AvailabilityStatus(val)
        else:
            setattr(profile, field, val)
    await db.commit()
    await db.refresh(profile)
    return _to_out(user, profile, 0)
