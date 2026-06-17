"""Eval definitions + loading from YAML."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class Eval:
    id: str
    category: str
    name: str
    prompt: str
    grading: dict
    tags: list[str] = field(default_factory=list)
    system: str = ""
    points: float = 1.0


def load_evals(dir_path: str) -> list[Eval]:
    """Load every *.yaml eval file in a directory."""
    evals: list[Eval] = []
    for fp in sorted(Path(dir_path).glob("*.yaml")):
        with open(fp) as f:
            data = yaml.safe_load(f) or {}
        category = data.get("category", fp.stem)
        defaults = data.get("defaults", {}) or {}
        for item in data.get("evals", []) or []:
            evals.append(
                Eval(
                    id=item["id"],
                    category=category,
                    name=item.get("name", item["id"]),
                    prompt=item["prompt"],
                    grading=item.get("grading", {}) or {},
                    tags=item.get("tags", []) or [],
                    system=item.get("system", defaults.get("system", "")),
                    points=float(item.get("points", defaults.get("points", 1.0))),
                )
            )
    return evals
