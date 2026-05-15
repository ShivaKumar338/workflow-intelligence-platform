"""Seed demo users (run from `backend/`): python -m scripts.seed"""

from __future__ import annotations

from sqlalchemy import select

from app.core.security import get_password_hash
from app.db.sync_session import create_all_tables_sync, get_sync_session
from app.models import (
    AvailabilityStatus,
    EmployeeProfile,
    User,
    UserRole,
)

# 18 diverse IC profiles — skills 1–10, emphasis on ML / DL / React / FastAPI
WORKFORCE: list[dict] = [
    {
        "email": "aria.nguyen@workforce.demo",
        "full_name": "Aria Nguyen",
        "title": "Senior ML Engineer",
        "department": "AI Lab",
        "skills": {
            "Machine Learning": 9,
            "Deep Learning": 8,
            "Python": 9,
            "FastAPI": 7,
            "PostgreSQL": 7,
        },
    },
    {
        "email": "marcus.choi@workforce.demo",
        "full_name": "Marcus Choi",
        "title": "Deep Learning Lead",
        "department": "AI Lab",
        "skills": {
            "Deep Learning": 10,
            "Machine Learning": 8,
            "Python": 8,
            "Data Engineering": 6,
        },
    },
    {
        "email": "elena.volkov@workforce.demo",
        "full_name": "Elena Volkov",
        "title": "MLOps Engineer",
        "department": "Platform",
        "skills": {
            "Machine Learning": 8,
            "DevOps": 9,
            "Python": 8,
            "FastAPI": 8,
            "PostgreSQL": 8,
        },
    },
    {
        "email": "jordan.reeves@workforce.demo",
        "full_name": "Jordan Reeves",
        "title": "Full-Stack Engineer",
        "department": "Product Engineering",
        "skills": {
            "React": 9,
            "FastAPI": 9,
            "PostgreSQL": 7,
            "Machine Learning": 5,
        },
    },
    {
        "email": "priya.shah@workforce.demo",
        "full_name": "Priya Shah",
        "title": "Frontend Architect",
        "department": "Product Engineering",
        "skills": {"React": 10, "TypeScript": 9, "FastAPI": 6, "QA": 6},
    },
    {
        "email": "diego.morales@workforce.demo",
        "full_name": "Diego Morales",
        "title": "Backend Engineer",
        "department": "Product Engineering",
        "skills": {
            "FastAPI": 10,
            "PostgreSQL": 9,
            "Python": 9,
            "Machine Learning": 6,
        },
    },
    {
        "email": "yuki.tanaka@workforce.demo",
        "full_name": "Yuki Tanaka",
        "title": "Research Scientist",
        "department": "AI Lab",
        "skills": {
            "Deep Learning": 9,
            "Machine Learning": 9,
            "Python": 8,
            "Data Engineering": 7,
        },
    },
    {
        "email": "sam.okonkwo@workforce.demo",
        "full_name": "Sam Okonkwo",
        "title": "Applied Scientist",
        "department": "AI Lab",
        "skills": {
            "Machine Learning": 9,
            "Deep Learning": 7,
            "Python": 8,
            "React": 4,
        },
    },
    {
        "email": "clara.berg@workforce.demo",
        "full_name": "Clara Berg",
        "title": "Data Scientist",
        "department": "Analytics",
        "skills": {
            "Machine Learning": 8,
            "PostgreSQL": 8,
            "Python": 8,
            "Deep Learning": 6,
        },
    },
    {
        "email": "vikram.nair@workforce.demo",
        "full_name": "Vikram Nair",
        "title": "Staff Engineer — APIs",
        "department": "Platform",
        "skills": {
            "FastAPI": 9,
            "PostgreSQL": 8,
            "DevOps": 8,
            "React": 5,
        },
    },
    {
        "email": "sofia.rossi@workforce.demo",
        "full_name": "Sofia Rossi",
        "title": "UI Engineer",
        "department": "Product Engineering",
        "skills": {"React": 9, "FastAPI": 5, "QA": 7, "Product": 6},
    },
    {
        "email": "henrik.lind@workforce.demo",
        "full_name": "Henrik Lind",
        "title": "Platform Engineer",
        "department": "Platform",
        "skills": {
            "DevOps": 9,
            "PostgreSQL": 8,
            "FastAPI": 7,
            "Data Engineering": 8,
        },
    },
    {
        "email": "mei.lin@workforce.demo",
        "full_name": "Mei Lin",
        "title": "ML Platform Engineer",
        "department": "AI Lab",
        "skills": {
            "Machine Learning": 8,
            "Deep Learning": 7,
            "FastAPI": 8,
            "DevOps": 7,
        },
    },
    {
        "email": "noah.fischer@workforce.demo",
        "full_name": "Noah Fischer",
        "title": "QA Automation Lead",
        "department": "Quality",
        "skills": {"QA": 9, "React": 7, "Python": 7, "FastAPI": 6},
    },
    {
        "email": "zara.haddad@workforce.demo",
        "full_name": "Zara Haddad",
        "title": "Product Engineer",
        "department": "Product",
        "skills": {
            "Product": 9,
            "React": 7,
            "FastAPI": 7,
            "Machine Learning": 5,
        },
    },
    {
        "email": "oliver.brooks@workforce.demo",
        "full_name": "Oliver Brooks",
        "title": "Inference Engineer",
        "department": "AI Lab",
        "skills": {
            "Deep Learning": 8,
            "Machine Learning": 8,
            "Python": 8,
            "FastAPI": 7,
        },
    },
    {
        "email": "ina.kowalski@workforce.demo",
        "full_name": "Ina Kowalski",
        "title": "Security Engineer",
        "department": "Platform",
        "skills": {
            "FastAPI": 8,
            "DevOps": 8,
            "PostgreSQL": 7,
            "QA": 7,
        },
    },
    {
        "email": "theo.martin@workforce.demo",
        "full_name": "Theo Martin",
        "title": "Junior ML Engineer",
        "department": "AI Lab",
        "skills": {
            "Machine Learning": 6,
            "Deep Learning": 5,
            "Python": 7,
            "React": 5,
        },
    },
]


def main() -> None:
    create_all_tables_sync()
    print("Schema ready (tables created if missing).")

    with get_sync_session() as db:
        if not db.execute(
            select(User.id).where(User.email == "admin@example.com")
        ).scalar_one_or_none():
            db.add_all(
                [
                    User(
                        email="admin@example.com",
                        hashed_password=get_password_hash("Admin12345!"),
                        full_name="Alex Admin",
                        role=UserRole.admin,
                    ),
                    User(
                        email="manager@example.com",
                        hashed_password=get_password_hash("Manager12345!"),
                        full_name="Morgan Manager",
                        role=UserRole.manager,
                    ),
                ]
            )
            db.flush()

        created = 0
        for row in WORKFORCE:
            if db.execute(
                select(User.id).where(User.email == row["email"])
            ).scalar_one_or_none():
                continue
            u = User(
                email=row["email"],
                hashed_password=get_password_hash("Employee12345!"),
                full_name=row["full_name"],
                role=UserRole.employee,
            )
            db.add(u)
            db.flush()
            db.add(
                EmployeeProfile(
                    user_id=u.id,
                    department=row["department"],
                    title=row["title"],
                    skills=row["skills"],
                    years_experience=4 + (created % 8),
                    productivity_score=72.0 + (created % 18),
                    collaboration_score=74.0 + (created % 14),
                    ai_confidence_score=68.0 + (created % 20),
                    availability=AvailabilityStatus.available,
                )
            )
            created += 1

        print("Seeded admin@example.com / Admin12345!")
        print("Seeded manager@example.com / Manager12345!")
        print(f"Workforce: created {created} new employees (password Employee12345!)")
        print("See WORKFORCE list in scripts/seed.py for emails & skill matrix.")


if __name__ == "__main__":
    main()
