"""Canonical skill labels, synonym mapping, and employee–requirement matching."""

from __future__ import annotations

import re
from typing import Any

# Phrase groups → canonical skill name (used in matrix + PRD)
_SKILL_RULES: list[tuple[str, ...]] = [
    (
        "Machine Learning",
        r"machine learning|\bml\b|model training|training pipeline|feature store|"
        r"xgboost|scikit|random forest|classifier|regression model",
    ),
    (
        "Deep Learning",
        r"deep learning|neural net|pytorch|tensorflow|keras|cnn|rnn|lstm|transformer|"
        r"\bllm\b|fine-?tun|embedding|gpu training|diffusion",
    ),
    (
        "React",
        r"\breact\b|next\.?js|spa|frontend component|hooks|redux|typescript react",
    ),
    (
        "FastAPI",
        r"fastapi|python api|async api|pydantic|uvicorn|rest api.*python",
    ),
    (
        "PostgreSQL",
        r"postgres|postgresql|sqlalchemy|relational db|rds",
    ),
    (
        "DevOps",
        r"kubernetes|docker|terraform|ci/cd|github actions|helm",
    ),
    (
        "Data Engineering",
        r"etl|airflow|spark|data pipeline|warehouse|dbt",
    ),
    (
        "Product",
        r"prd|product owner|roadmap|stakeholder|requirements workshop",
    ),
    (
        "QA",
        r"qa\b|quality assurance|test automation|pytest|jest|cypress",
    ),
]


def canonical_skill_label(text: str) -> str:
    """Map free-text / informal tags to a canonical label."""
    if not text or not str(text).strip():
        return "General"
    s = str(text).strip().lower()
    for label, pattern in _SKILL_RULES:
        if re.search(pattern, s, re.I):
            return label
    return str(text).strip().title()


def merge_required_skills_for_matching(analysis: dict[str, Any]) -> dict[str, float]:
    """Build a single dict of canonical_skill → minimum level from PRD + topics."""
    merged: dict[str, float] = {}

    raw = analysis.get("required_skills")
    if isinstance(raw, list):
        for x in raw:
            if isinstance(x, str):
                ck = canonical_skill_label(x)
                merged[ck] = max(merged.get(ck, 0.0), 7.0)
    elif isinstance(raw, dict):
        for k, v in raw.items():
            ck = canonical_skill_label(str(k))
            try:
                lvl = float(v)
            except (TypeError, ValueError):
                lvl = 7.0
            merged[ck] = max(merged.get(ck, 0.0), lvl)

    topics = analysis.get("required_skills_topics") or []
    for item in topics:
        if isinstance(item, dict):
            maps = item.get("maps_to") or item.get("skill")
            phrase = item.get("phrase") or item.get("topic") or ""
            if maps:
                ck = canonical_skill_label(str(maps))
            else:
                ck = canonical_skill_label(str(phrase))
            try:
                lvl = float(item.get("min_level") or item.get("level") or 7)
            except (TypeError, ValueError):
                lvl = 7.0
            merged[ck] = max(merged.get(ck, 0.0), lvl)
        elif isinstance(item, str):
            ck = canonical_skill_label(item)
            merged[ck] = max(merged.get(ck, 0.0), 7.0)

    return merged


def normalize_analysis_skills(analysis: dict[str, Any]) -> dict[str, Any]:
    """Mutate a copy: flatten required_skills to canonical keys for storage + matching."""
    out = dict(analysis)
    merged = merge_required_skills_for_matching(out)
    out["required_skills"] = merged
    out["required_skills_canonical_keys"] = list(merged.keys())
    return out


def employee_level_for_requirement(emp_skills: dict[str, Any], req_skill: str) -> float:
    """Best proficiency (0–10) this employee has against one required canonical skill."""
    req_c = canonical_skill_label(req_skill)
    best = 0.0
    if not emp_skills:
        return 0.0
    for k, v in emp_skills.items():
        try:
            val = float(v)
        except (TypeError, ValueError):
            continue
        key_c = canonical_skill_label(str(k))
        if key_c.lower() == req_c.lower():
            best = max(best, val)
            continue
        kl = str(k).lower()
        rl = req_c.lower()
        if rl in kl or kl in rl:
            best = max(best, val * 0.88)
    return min(10.0, best)
