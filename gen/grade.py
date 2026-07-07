"""Grade dispatch for the generator-based harness.

Routes an instance's checker type to the right comparator. `pairwise` is handled
separately by the runner because it needs BOTH models' responses.
"""
from __future__ import annotations

import io
import json
from typing import Any

import jsonschema

from evaluator.grading import extract_json, extract_number
from gen.ambiguity_grading import grade_ambiguity_judgment
from gen.comparators import Grade, compare_records


def parse_csv_text(text: str) -> list[dict]:
    import csv
    return list(csv.DictReader(io.StringIO(text)))


def grade_instance(inst, model_output: Any) -> Grade:
    """`model_output` is: raw CSV text (records), the model's message text
    (numeric / json_facts), or already-parsed rows (records)."""
    cfg = inst.checker_cfg
    t = inst.checker

    if t == "records":
        got = parse_csv_text(model_output) if isinstance(model_output, str) else model_output
        return compare_records(
            inst.expected, got,
            cfg["key_cols"], cfg["num_cols"],
            cfg.get("num_tol", 1.0), cfg.get("pass_threshold", 0.98),
        )

    if t == "numeric":
        exp = float(cfg["expected"])
        tol = float(cfg.get("tolerance", 1e-6))
        rel = float(cfg.get("relative", 0.0))
        got = extract_number(str(model_output))
        if got is None:
            return Grade(0.0, False, "no number found in response")
        threshold = max(tol, abs(exp) * rel) if rel else tol
        ok = abs(got - exp) <= threshold
        return Grade(1.0 if ok else 0.0, ok, f"exp {exp}, got {got}, threshold {threshold}")

    if t == "json_facts":
        return grade_json_facts(str(model_output), cfg)

    if t == "ambiguity_judgment":
        return grade_ambiguity_judgment(str(model_output), cfg)

    return Grade(0.0, False, f"unknown checker: {t}")


def grade_json_facts(text: str, cfg: dict) -> Grade:
    obj = extract_json(text)
    if obj is None:
        return Grade(0.0, False, "response is not valid JSON")
    detail = []
    schema_ok = True
    schema = cfg.get("schema")
    if schema:
        try:
            jsonschema.validate(obj, schema)
        except jsonschema.ValidationError as e:
            schema_ok = False
            detail.append(f"schema: {e.message}")
    must = cfg.get("must_contain", [])
    low = text.lower()
    present = sum(1 for s in must if str(s).lower() in low)
    frac = present / len(must) if must else 1.0
    if present < len(must):
        detail.append(f"{len(must) - present} of {len(must)} required facts missing")
    score = 0.5 * (1.0 if schema_ok else 0.0) + 0.5 * frac
    passed = bool(schema_ok and frac == 1.0)
    return Grade(score, passed, "; ".join(detail) or "all facts present")
