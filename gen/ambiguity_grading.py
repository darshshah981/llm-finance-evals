"""Deterministic grading helpers for ambiguity-judgment finance tasks."""
from __future__ import annotations

import json
import re
from typing import Any

from evaluator.grading import extract_json
from gen.comparators import Grade


DEFAULT_DIMENSIONS = [
    "artifact_correctness",
    "ambiguity_detection",
    "assumption_quality",
    "assumption_disclosure",
    "source_discipline",
    "internal_consistency",
]


def grade_ambiguity_judgment(text: str, cfg: dict[str, Any]) -> Grade:
    obj = extract_json(text)
    if obj is None:
        return Grade(0.0, False, "response is not valid JSON")

    required_fields = cfg.get("required_fields") or [
        "artifact",
        "ambiguities",
        "assumptions",
        "confidence",
        "follow_up_questions",
    ]
    missing_fields = [field for field in required_fields if field not in obj]
    rendered = _render(obj)

    dimension_cfg = cfg.get("dimensions", {})
    dimension_scores = {}
    details = []
    for dim in cfg.get("dimension_order", DEFAULT_DIMENSIONS):
        score, why = _score_dimension(rendered, dimension_cfg.get(dim, {}))
        dimension_scores[dim] = score
        if why:
            details.append(f"{dim}: {why}")

    schema_score = 1.0 if not missing_fields else max(0.0, 1.0 - len(missing_fields) / len(required_fields))
    if missing_fields:
        details.insert(0, f"missing fields: {missing_fields}")

    if dimension_scores:
        score = (schema_score + sum(dimension_scores.values())) / (len(dimension_scores) + 1)
    else:
        score = schema_score

    min_dimension = float(cfg.get("min_dimension", 0.66))
    pass_at = float(cfg.get("pass_at", 0.80))
    required_dims = cfg.get("required_dimensions") or [
        "ambiguity_detection",
        "assumption_quality",
        "assumption_disclosure",
    ]
    weak_required = [dim for dim in required_dims if dimension_scores.get(dim, 0.0) < min_dimension]
    passed = not missing_fields and score >= pass_at and not weak_required
    if weak_required:
        details.append(f"weak required dimensions: {weak_required}")

    summary = {
        "score": round(score, 3),
        "dimensions": {k: round(v, 3) for k, v in dimension_scores.items()},
    }
    prefix = json.dumps(summary, sort_keys=True)
    return Grade(score, passed, prefix + ("; " + "; ".join(details) if details else ""))


def _score_dimension(rendered: str, cfg: dict[str, Any]) -> tuple[float, str]:
    checks = []

    for term in cfg.get("must_contain", []):
        checks.append((_contains(rendered, term), f"missing {term!r}"))

    for group in cfg.get("must_contain_any", []):
        checks.append((any(_contains(rendered, term) for term in group), f"missing any of {group!r}"))

    for term in cfg.get("must_not_contain", []):
        checks.append((not _contains(rendered, term), f"forbidden {term!r} present"))

    if not checks:
        return 1.0, ""

    passed = sum(1 for ok, _ in checks if ok)
    score = passed / len(checks)
    if score == 1.0:
        return score, ""
    reasons = [why for ok, why in checks if not ok]
    return score, ", ".join(reasons[:3])


def _contains(text: str, term: str) -> bool:
    text_norm = _norm(text)
    term_norm = _norm(term)
    return term_norm in text_norm


def _render(obj: Any) -> str:
    return _norm(json.dumps(obj, sort_keys=True, default=str))


def _norm(value: str) -> str:
    return re.sub(r"\s+", " ", str(value).lower()).strip()
