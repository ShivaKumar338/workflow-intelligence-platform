import asyncio
import json
import re
import uuid
from typing import Any

import google.generativeai as genai

from app.core.config import settings
from app.services.skill_matching import employee_level_for_requirement, merge_required_skills_for_matching


ANALYSIS_PROMPT = """You are an enterprise delivery architect. Analyze the requirements and respond with ONLY valid JSON (no markdown fences).

Map informal phrases to canonical skills where applicable:
- "Model training", "ML pipelines", "classifiers" → Machine Learning
- "Neural nets", "PyTorch", "LLMs", "fine-tuning" → Deep Learning
- "SPA", "Next.js", "UI components" → React
- "Python REST", "Pydantic APIs" → FastAPI

JSON shape:
{
  "project_name": string,
  "required_skills": { "CanonicalSkillName": number },
  "required_skills_topics": [
    { "phrase": string, "maps_to": "Machine Learning"|"Deep Learning"|"React"|"FastAPI"|other, "min_level": number }
  ],
  "technologies": string[],
  "tasks": { "title": string, "description": string, "required_skills": string[], "complexity": "low"|"medium"|"high", "priority": "low"|"medium"|"high" }[],
  "milestones": string[],
  "estimated_duration_weeks": number,
  "recommended_team_size": number,
  "workflow_stages": string[],
  "risks": string[],
  "mini_prd": {
    "summary": string,
    "goals": string[],
    "non_goals": string[],
    "success_metrics": string[],
    "timeline": string
  }
}

Requirements text:
"""


def _strip_json_fence(text: str) -> str:
    text = text.strip()
    m = re.match(r"^```(?:json)?\s*([\s\S]*?)\s*```$", text)
    if m:
        return m.group(1).strip()
    return text


async def analyze_requirements_text(raw_text: str) -> dict[str, Any]:
    if not settings.gemini_api_key:
        return _mock_analysis(raw_text)

    def _call() -> str:
        genai.configure(api_key=settings.gemini_api_key)
        model = genai.GenerativeModel(settings.gemini_model)
        response = model.generate_content(
            ANALYSIS_PROMPT + raw_text[:120_000],
            generation_config={"temperature": 0.35},
        )
        return response.text or "{}"

    text = await asyncio.to_thread(_call)
    cleaned = _strip_json_fence(text)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return _mock_analysis(raw_text)


def _mock_analysis(raw_text: str) -> dict[str, Any]:
    snippet = (raw_text[:200] + "…") if len(raw_text) > 200 else raw_text
    return {
        "project_name": "ML Platform Sprint (mock — set GEMINI_API_KEY)",
        "required_skills": {
            "Machine Learning": 8,
            "Deep Learning": 7,
            "React": 7,
            "FastAPI": 8,
            "PostgreSQL": 6,
        },
        "required_skills_topics": [
            {
                "phrase": "Model training and evaluation pipeline",
                "maps_to": "Machine Learning",
                "min_level": 8,
            },
            {
                "phrase": "Fine-tune transformer for classification",
                "maps_to": "Deep Learning",
                "min_level": 7,
            },
            {"phrase": "Operator dashboard in React", "maps_to": "React", "min_level": 7},
            {"phrase": "Async inference API", "maps_to": "FastAPI", "min_level": 8},
        ],
        "technologies": ["FastAPI", "Next.js", "PostgreSQL", "PyTorch"],
        "tasks": [
            {
                "title": "Design experiment registry",
                "description": "Track datasets and model versions.",
                "required_skills": ["Machine Learning", "PostgreSQL"],
                "complexity": "medium",
                "priority": "high",
            },
            {
                "title": "Implement training worker",
                "description": "GPU jobs and metrics.",
                "required_skills": ["Deep Learning", "Python"],
                "complexity": "high",
                "priority": "high",
            },
            {
                "title": "Build monitoring UI",
                "description": "Latency and drift charts.",
                "required_skills": ["React"],
                "complexity": "high",
                "priority": "medium",
            },
            {
                "title": "Public REST + auth",
                "description": "JWT, rate limits, OpenAPI.",
                "required_skills": ["FastAPI"],
                "complexity": "high",
                "priority": "high",
            },
        ],
        "milestones": ["M1 Design", "M2 Train", "M3 Ship"],
        "estimated_duration_weeks": 10,
        "recommended_team_size": 5,
        "workflow_stages": [
            "Requirements",
            "Design",
            "ML Core",
            "API & UI",
            "Testing",
            "Deployment",
        ],
        "risks": ["GPU capacity", "Data quality"],
        "mini_prd": {
            "summary": f"Mock PRD: internal ML platform refresh. Context: {snippet}",
            "goals": ["Ship inference + dashboard MVP"],
            "non_goals": ["On-prem GPU farm"],
            "success_metrics": ["P95 latency", "Model approval rate"],
            "timeline": "10 weeks",
        },
    }


def rank_employees_for_skills(
    employees: list[dict[str, Any]], required_skills: dict[str, float]
) -> list[dict[str, Any]]:
    """Rank by coverage of required skills using synonym-aware employee levels."""
    merged_req = merge_required_skills_for_matching({"required_skills": required_skills})
    if not merged_req:
        merged_req = dict(required_skills)

    ranked: list[tuple[float, dict[str, Any]]] = []
    for emp in employees:
        skills: dict[str, Any] = emp.get("skills") or {}
        if not merged_req:
            score = float(emp.get("productivity_score", 70))
        else:
            parts: list[float] = []
            for sk, min_level in merged_req.items():
                lvl = employee_level_for_requirement(skills, sk)
                parts.append(min(10.0, lvl) / max(float(min_level), 1.0))
            coverage = sum(parts) / len(merged_req)
            score = (
                coverage * 52
                + float(emp.get("productivity_score", 70)) * 0.23
                + float(emp.get("collaboration_score", 70)) * 0.15
                + float(emp.get("ai_confidence_score", 70)) * 0.10
            )
        ranked.append((score, emp))
    ranked.sort(key=lambda x: x[0], reverse=True)
    return [{**emp, "match_score": round(s, 2)} for s, emp in ranked]


def build_team_candidates(
    ranked_employees: list[dict[str, Any]],
    team_size: int,
    num_teams: int = 3,
) -> list[dict[str, Any]]:
    teams: list[dict[str, Any]] = []
    pool = list(ranked_employees)
    for i in range(num_teams):
        members = pool[i * team_size : (i + 1) * team_size]
        if not members:
            break
        eff = sum(float(m.get("match_score", 0)) for m in members) / max(
            len(members), 1
        )
        teams.append(
            {
                "id": str(uuid.uuid4()),
                "rank": i + 1,
                "efficiency_score": round(eff, 2),
                "members": [
                    {
                        "user_id": m["user_id"],
                        "full_name": m["full_name"],
                        "title": m.get("title"),
                        "skills": m.get("skills"),
                        "match_score": m.get("match_score"),
                    }
                    for m in members
                ],
            }
        )
    return teams
