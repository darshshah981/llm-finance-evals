"""Pairwise judging for the judgment-layer of presentation tasks.

The judge sees two responses in randomized order, anonymized as Response 1/2,
and picks a winner. We map back to the true A/B. More reliable than absolute
rubric scoring for a head-to-head (avoids judge score compression/bias), and
exactly right-sized for a 'research / curiosity' comparison.
"""
from __future__ import annotations

import random

from evaluator.grading import extract_json


JUDGE_SYSTEM = (
    "You are a strict, neutral judge for finance deliverables. "
    "Return ONLY valid JSON."
)


def pairwise_judge(judge_client, inst, resp_a: str, resp_b: str) -> dict:
    """Return {'winner': 'A'|'B'|'tie', 'reason': str} or {'error': ...}."""
    flip = random.random() < 0.5
    first, second = (resp_a, resp_b) if not flip else (resp_b, resp_a)
    rubric = inst.checker_cfg.get("pairwise_rubric", "overall quality, accuracy, clarity.")
    prompt = (
        f"TASK:\n{inst.prompt}\n\n"
        f"JUDGING CRITERIA:\n{rubric}\n\n"
        f"RESPONSE 1:\n{first}\n\n"
        f"RESPONSE 2:\n{second}\n\n"
        "Which response better satisfies the task and criteria? "
        "Return STRICT JSON only: "
        '{"winner": 1 or 2 or "tie", "reason": "<one sentence>"}'
    )
    try:
        raw = judge_client.chat(prompt, system=JUDGE_SYSTEM, temperature=0)
    except Exception as e:
        return {"error": f"judge call failed: {e}"}

    obj = extract_json(raw)
    if not obj or "winner" not in obj:
        return {"error": f"unparseable judge output: {raw[:200]}"}
    w = obj["winner"]
    # winner is 1 or 2 in the (possibly flipped) presentation; map back to A/B
    if w == "tie" or w not in (1, 2):
        winner = "tie"
    else:
        first_is_a = not flip
        winner_one_is_a = first_is_a
        if w == 1:
            winner = "A" if winner_one_is_a else "B"
        else:
            winner = "B" if winner_one_is_a else "A"
    return {"winner": winner, "reason": str(obj.get("reason", ""))[:300]}
