import uuid

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db.sync_session import get_sync_session
from app.models import Project, ProjectMember, UserRole, WorkflowStage
from app.services.email_resend import (
    build_assignment_email_html,
    send_assignment_email,
)
from app.workers.celery_app import celery_app


@celery_app.task(name="workflow.send_assignment_emails")
def send_assignment_emails(project_id: str) -> dict:
    pid = uuid.UUID(project_id)
    with get_sync_session() as session:
        project = session.get(
            Project,
            pid,
            options=[
                selectinload(Project.members).selectinload(ProjectMember.user),
                selectinload(Project.stages),
            ],
        )
        if not project:
            return {"error": "project not found"}

        mini = project.mini_prd or {}
        summary = str(mini.get("summary", project.description[:500]))
        project_name = project.name
        stages = sorted(project.stages, key=lambda s: s.order_index)
        stage_name = stages[0].name if stages else "Kickoff"
        team_names = [m.user.full_name for m in project.members]

        sent = 0
        for m in project.members:
            user = m.user
            if user.role in (UserRole.employee, UserRole.manager):
                html = build_assignment_email_html(
                    employee_name=user.full_name,
                    project_name=project_name,
                    role_label=m.role_label,
                    deadline=None,
                    team_names=team_names,
                    stage_name=stage_name,
                    mini_prd_summary=summary,
                )
                send_assignment_email(
                    to_email=user.email,
                    subject=f"[{project_name}] You are on the team",
                    html_body=html,
                )
                sent += 1
        return {"emails_attempted": sent}
