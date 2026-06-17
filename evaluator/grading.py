"""Grading.

Each grader takes the model's response + the eval's grading spec and returns a
Grade(score in 0..1, passed bool, detail str). Supported grading `type`s:

    exact       normalized string equality vs `expected`
    numeric     parse the final ANSWER:<num> (or last number) and compare to
                `expected` within `tolerance`
    contains    every string in `expected` is present (case-insensitive)
    regex       `pattern` must match somewhere in the response
    json_schema response (or its ```json``` block) parses as JSON and validates
                against `schema`
    unit_test   extract the model's python code, append `test_code`, execute in
                a subprocess; pass iff exit code 0
    rubric      LLM-as-judge scores against `criteria` + optional `pass_at`
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from typing import Optional

import jsonschema

if False:  # typing only
    from .providers import Client


@dataclass
class Grade:
    score: float
    passed: bool
    detail: str = ""


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def extract_code(text: str, lang: str = "python") -> str:
    """Return the last fenced code block (optionally for a language), else the
    whole text if it already looks like code."""
    blocks = re.findall(r"```(?:[A-Za-z0-9_+-]*)?\n(.*?)```", text, flags=re.DOTALL)
    if blocks:
        # prefer a python-tagged block when present
        py = re.findall(r"```(?:[Pp]ython)?\n(.*?)```", text, flags=re.DOTALL)
        return (py or blocks)[-1].strip()
    return text.strip()


def extract_json(text: str) -> Optional[dict]:
    """Parse a JSON object from a response, tolerating ```json fences and
    surrounding prose."""
    for candidate in re.findall(r"```(?:json)?\n?(.*?)```", text, flags=re.DOTALL):
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue
    # fall back to the first {...} span
    m = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            pass
    return None


def extract_number(text: str) -> Optional[float]:
    """Pull the ANSWER:<n> value; otherwise the last number-looking token."""
    m = re.findall(r"ANSWER\s*[:=]?\s*(-?\d[\d,]*\.?\d*)", text, flags=re.IGNORECASE)
    if m:
        return _to_float(m[-1])
    nums = re.findall(r"-?\d[\d,]*\.?\d*", text)
    if nums:
        return _to_float(nums[-1])
    return None


def _to_float(token: str) -> float:
    return float(token.replace(",", ""))


# --------------------------------------------------------------------------- #
# deterministic graders
# --------------------------------------------------------------------------- #
def grade_exact(resp: str, spec: dict) -> Grade:
    exp = spec.get("expected", "")
    exp_list = exp if isinstance(exp, list) else [exp]
    ok = _norm(resp) in [_norm(x) for x in exp_list]
    return Grade(1.0 if ok else 0.0, ok, f"expected one of {exp_list!r}")


def grade_numeric(resp: str, spec: dict) -> Grade:
    expected = float(spec["expected"])
    tol = float(spec.get("tolerance", 1e-6))
    rel = float(spec.get("relative", 0.0))
    got = extract_number(resp)
    if got is None:
        return Grade(0.0, False, "no number found in response")
    threshold = max(tol, abs(expected) * rel) if rel else tol
    ok = abs(got - expected) <= threshold
    return Grade(
        1.0 if ok else 0.0,
        ok,
        f"expected {expected}, got {got}, threshold {threshold}",
    )


def grade_contains(resp: str, spec: dict) -> Grade:
    needles = spec.get("expected", [])
    if isinstance(needles, str):
        needles = [needles]
    low = _norm(resp)
    missing = [n for n in needles if _norm(n) not in low]
    ok = not missing
    return Grade(1.0 if ok else 0.0, ok, f"missing {missing}" if missing else "all present")


def grade_regex(resp: str, spec: dict) -> Grade:
    flags = re.IGNORECASE if spec.get("ignore_case", True) else 0
    ok = re.search(spec["pattern"], resp, flags) is not None
    return Grade(1.0 if ok else 0.0, ok, "regex match" if ok else "no regex match")


def grade_json_schema(resp: str, spec: dict) -> Grade:
    obj = extract_json(resp)
    if obj is None:
        return Grade(0.0, False, "response is not valid JSON")
    schema = spec.get("schema")
    if schema:
        try:
            jsonschema.validate(obj, schema)
        except jsonschema.ValidationError as e:
            return Grade(0.0, False, f"schema violation: {e.message}")
    required = spec.get("required_fields") or []
    missing = [k for k in required if k not in obj]
    if missing:
        return Grade(0.0, False, f"missing fields: {missing}")
    return Grade(1.0, True, "valid JSON")


def grade_unit_test(resp: str, spec: dict) -> Grade:
    code = extract_code(resp)
    test_code = spec.get("test_code", "")
    full = code + "\n\n" + test_code
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as tf:
        tf.write(full)
        path = tf.name
    try:
        proc = subprocess.run(
            [sys.executable, path],
            capture_output=True,
            text=True,
            timeout=float(spec.get("timeout", 15)),
        )
    except subprocess.TimeoutExpired:
        return Grade(0.0, False, "execution timed out")
    if proc.returncode == 0:
        return Grade(1.0, True, "tests passed")
    err = (proc.stderr or proc.stdout or "").strip().splitlines()
    tail = "\n".join(err[-4:])
    return Grade(0.0, False, f"tests failed:\n{tail}")


# --------------------------------------------------------------------------- #
# rubric grader (LLM-as-judge)
# --------------------------------------------------------------------------- #
JUDGE_SYSTEM = (
    "You are a strict but fair grader for finance domain tasks. "
    "Score the candidate answer against the rubric. Return ONLY valid JSON."
)

JUDGE_TMPL = """\
TASK PROMPT:
{prompt}

RUBRIC (weight in parentheses where given):
{criteria}

CANDIDATE ANSWER:
{response}

Grade the candidate. Return STRICT JSON only, no prose, of the form:
{{"score": <float 0.0-1.0>, "pass": <true if score >= threshold>, "reasoning": "<one or two sentences>"}}
"""


def grade_rubric(resp: str, spec: dict, eval, judge: Optional["Client"]) -> Grade:
    if judge is None:
        return Grade(0.0, False, "no judge configured")
    criteria = spec.get("criteria", "")
    if isinstance(criteria, list):
        criteria = "\n".join(f"- {c}" for c in criteria)
    prompt = JUDGE_TMPL.format(prompt=eval.prompt, criteria=criteria, response=resp)
    try:
        raw = judge.chat(prompt, system=JUDGE_SYSTEM, temperature=0)
    except Exception as e:  # judge failure shouldn't crash the run
        return Grade(0.0, False, f"judge call failed: {e}")

    obj = extract_json(raw)
    if not obj or "score" not in obj:
        return Grade(0.0, False, f"judge returned unparseable output: {raw[:200]}")
    try:
        score = max(0.0, min(1.0, float(obj["score"])))
    except (TypeError, ValueError):
        score = 0.0
    threshold = float(spec.get("pass_at", 0.7))
    passed = bool(obj.get("pass", score >= threshold))
    return Grade(score, passed, str(obj.get("reasoning", ""))[:300])


# --------------------------------------------------------------------------- #
# dispatch
# --------------------------------------------------------------------------- #
GRADERS = {
    "exact": grade_exact,
    "numeric": grade_numeric,
    "contains": grade_contains,
    "regex": grade_regex,
    "json_schema": grade_json_schema,
    "unit_test": grade_unit_test,
}


def grade(eval, resp: str, judge: Optional["Client"] = None) -> Grade:
    spec = eval.grading or {}
    gtype = spec.get("type", "rubric")
    if gtype == "rubric":
        return grade_rubric(resp, spec, eval, judge)
    fn = GRADERS.get(gtype)
    if fn is None:
        return Grade(0.0, False, f"unknown grading type: {gtype}")
    return fn(resp, spec)
