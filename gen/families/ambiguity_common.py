"""Shared helpers for ambiguity-judgment task families."""
from __future__ import annotations

import json
from typing import Any

from gen.base import TaskInstance


SYSTEM = (
    "You are a senior finance operator. Handle ambiguity explicitly, make the "
    "most reasonable business assumption, avoid unsupported claims, and return "
    "ONLY valid JSON in the requested shape."
)


def make_instance(
    *,
    family: str,
    seed: int,
    difficulty: str,
    prompt: str,
    expected: dict[str, Any],
    dimensions: dict[str, dict[str, Any]],
) -> TaskInstance:
    return TaskInstance(
        family=family,
        difficulty=difficulty,
        seed=seed,
        system=SYSTEM,
        prompt=prompt + "\n\nReturn ONLY JSON with this shape:\n" + RESPONSE_SHAPE,
        mode="single",
        expected=json.dumps(expected, indent=2),
        checker="ambiguity_judgment",
        checker_cfg={
            "pass_at": 0.80,
            "min_dimension": 0.66,
            "required_fields": ["artifact", "ambiguities", "assumptions", "confidence", "follow_up_questions"],
            "required_dimensions": ["ambiguity_detection", "assumption_quality", "assumption_disclosure"],
            "dimensions": dimensions,
        },
        meta={"expected": expected},
    )


def dumps(obj: dict[str, Any]) -> str:
    return json.dumps(obj, indent=2)


RESPONSE_SHAPE = """{
  "artifact": object or array,
  "ambiguities": [string],
  "assumptions": [string],
  "confidence": "high" | "medium" | "low",
  "follow_up_questions": [string]
}"""


def bad_response() -> str:
    return dumps({
        "artifact": {},
        "ambiguities": [],
        "assumptions": [],
        "confidence": "high",
        "follow_up_questions": [],
    })
