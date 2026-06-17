"""Board variance pack family (presentation / single-shot).

Turn an actuals-vs-plan table into a structured board pack as JSON. Two graded
layers:
  - json_facts (deterministic): schema compliance + the response names the top
    driver departments (structural correctness).
  - pairwise (relative): the judge scores accuracy of cited figures, driver
    ranking, exec-summary clarity, and actionability -- the substantive quality
    that is hard to grade deterministically.

This honestly separates what CAN be verified exactly (structure) from what needs
a judge (substance), and uses a neutral pairwise judge for the latter.
"""
from __future__ import annotations

import json

from gen import noise
from gen.base import DIFFICULTY_INTENSITY, TaskInstance, register

NAME = "board_variance_pack"
MODE = "single"
CHECKER = "json_facts"
SYSTEM = ("You are an FP&A manager writing a board variance pack. Return ONLY "
          "valid JSON matching the requested schema -- no prose outside the JSON.")

_SCHEMA = {
    "type": "object",
    "required": ["exec_summary", "top_drivers", "recommended_actions"],
    "properties": {
        "exec_summary": {"type": "string", "minLength": 20},
        "top_drivers": {
            "type": "array", "minItems": 3,
            "items": {"type": "object", "required": ["driver", "variance", "explanation"],
                      "properties": {
                          "driver": {"type": "string"},
                          "variance": {"type": ["number", "string"]},
                          "explanation": {"type": "string"}}}},
        "recommended_actions": {"type": "array", "minItems": 2, "items": {"type": "string"}},
    },
}

_RUBRIC = (
    "1) Correctly identifies the largest absolute variances and their direction "
    "(favorable/unfavorable). 2) Cites variance figures that match the input "
    "table. 3) Explanations are plausible and specific. 4) Exec summary is "
    "concise and highlights the headline. 5) Recommended actions are concrete."
)


@register
class BoardVariancePack:
    name = NAME
    mode = MODE
    checker = CHECKER

    def generate(self, seed, difficulty):
        rng = noise.new_rng(seed + 89)
        depts = ["Sales", "Marketing", "Operations", "Engineering", "G&A",
                 "Legal", "Facilities", "IT"]
        n = {"easy": 4, "med": 6, "hard": 8}[difficulty]
        chosen = rng.sample(depts, n)
        rows, total_var = [], 0
        for d in chosen:
            plan = rng.randint(500, 3000) * 1000
            # harder tiers add more dispersion / sign flips
            spread = rng.randint(-30, 30) / 100.0 * (1.5 if difficulty == "hard" else 1.0)
            act = round(plan * (1 + spread))
            var = act - plan
            total_var += var
            rows.append({"department": d, "plan": plan, "actual": act, "variance": var})
        rows.sort(key=lambda r: -abs(r["variance"]))

        # must name the top-3 driver departments
        must_contain = [r["department"] for r in rows[:3]]

        prompt = self._prompt(rows, total_var, difficulty)
        return TaskInstance(
            family=NAME, difficulty=difficulty, seed=seed, system=SYSTEM,
            prompt=prompt, mode=MODE, files={}, checker=CHECKER,
            checker_cfg={"schema": _SCHEMA, "must_contain": must_contain,
                         "also_pairwise": True, "pairwise_rubric": _RUBRIC},
            meta={"rows": rows, "total_var": total_var})

    def reference_solution(self, inst):
        rows = inst.meta["rows"]
        return json.dumps({
            "exec_summary": f"Total variance vs plan is ${inst.meta['total_var']:,}. "
                            f"Largest driver: {rows[0]['department']}.",
            "top_drivers": [{"driver": r["department"], "variance": r["variance"],
                             "explanation": "driver commentary"} for r in rows[:3]],
            "recommended_actions": ["Action one.", "Action two."],
        })

    def _prompt(self, rows, total_var, d):
        table = "\n".join(f"  {r['department']}: plan ${r['plan']:,}, "
                          f"actual ${r['actual']:,}, variance ${r['variance']:,}"
                          for r in rows)
        return (f"Write a board variance pack as STRICT JSON.\n\n"
                f"Input (department, plan, actual, variance in $):\n{table}\n\n"
                "Return JSON with EXACTLY this shape:\n"
                "{\n"
                "  \"exec_summary\": string,\n"
                "  \"top_drivers\": [ {driver, variance, explanation}, ... ],  "
                ">= 3 items, ranked by absolute variance,\n"
                "  \"recommended_actions\": [ string, ... ]  >= 2 items\n"
                "}\n"
                "Cite exact figures from the input. Return ONLY JSON. "
                f"(Difficulty: {d}.)")
