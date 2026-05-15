from typing import Any

import httpx

from app.core.config import settings


def send_assignment_email(
    to_email: str,
    subject: str,
    html_body: str,
) -> dict[str, Any]:
    if not settings.resend_api_key:
        return {"skipped": True, "reason": "RESEND_API_KEY not configured"}
    with httpx.Client(timeout=30.0) as client:
        r = client.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {settings.resend_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "from": settings.email_from,
                "to": [to_email],
                "subject": subject,
                "html": html_body,
            },
        )
        r.raise_for_status()
        return r.json()


def build_assignment_email_html(
    employee_name: str,
    project_name: str,
    role_label: str,
    deadline: str | None,
    team_names: list[str],
    stage_name: str,
    mini_prd_summary: str,
) -> str:
    team_html = ", ".join(team_names) if team_names else "TBD"
    return f"""
    <div style="font-family:system-ui,sans-serif;max-width:640px;margin:0 auto;padding:24px;background:#0f172a;color:#e2e8f0;border-radius:12px;">
      <h1 style="font-size:20px;">Project assignment</h1>
      <p>Hi {employee_name},</p>
      <p>You have been assigned to <strong>{project_name}</strong> as <strong>{role_label}</strong>.</p>
      <p><strong>Current workflow stage:</strong> {stage_name}</p>
      <p><strong>Deadline:</strong> {deadline or "TBD"}</p>
      <p><strong>Team:</strong> {team_html}</p>
      <hr style="border-color:#334155;margin:20px 0;" />
      <h2 style="font-size:16px;">Mini PRD summary</h2>
      <p style="white-space:pre-wrap;">{mini_prd_summary}</p>
    </div>
    """


def build_project_clarity_email_html(
    project_name: str,
    mini_prd: dict[str, Any],
    tasks: list[dict[str, Any]],
) -> str:
    import html as _html
    import json as _json

    prd_block = _json.dumps(mini_prd, indent=2) if mini_prd else "{}"
    parts: list[str] = []
    for t in tasks:
        title = _html.escape(str(t.get("title", "")))
        st = _html.escape(str(t.get("status", "")))
        desc = _html.escape(str(t.get("description", "")))
        sk = ", ".join(
            _html.escape(str(x)) for x in (t.get("required_skills") or [])
        )
        parts.append(
            f"<li><strong>{title}</strong> — {st}"
            f"{f' — {desc}' if desc else ''}"
            f" — skills: {sk or '—'}</li>"
        )
    task_lines = "".join(parts)
    return f"""
    <div style="font-family:system-ui,sans-serif;max-width:720px;margin:0 auto;padding:28px;background:#0f172a;color:#e2e8f0;border-radius:14px;">
      <h1 style="font-size:22px;margin-bottom:8px;">Project clarity pack</h1>
      <p style="color:#94a3b8;">{project_name}</p>
      <h2 style="font-size:15px;margin-top:24px;">Mini PRD (JSON)</h2>
      <pre style="background:#020617;padding:14px;border-radius:10px;overflow:auto;font-size:12px;">{prd_block}</pre>
      <h2 style="font-size:15px;margin-top:20px;">Task list</h2>
      <ul style="padding-left:18px;line-height:1.6;">{task_lines or "<li>No tasks yet.</li>"}</ul>
      <p style="margin-top:24px;font-size:12px;color:#64748b;">Sent from FlowIntel — reply to your manager for questions.</p>
    </div>
    """


def send_project_clarity_email(
    to_email: str,
    project_name: str,
    mini_prd: dict[str, Any],
    tasks: list[dict[str, Any]],
) -> dict[str, Any]:
    html = build_project_clarity_email_html(project_name, mini_prd, tasks)
    return send_assignment_email(
        to_email=to_email,
        subject=f"[{project_name}] PRD & task clarity",
        html_body=html,
    )
