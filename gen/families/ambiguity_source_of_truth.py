"""Ambiguity eval: conflicting source-of-truth signals."""
from __future__ import annotations

from gen.base import TaskInstance, register
from gen.families.ambiguity_common import bad_response, dumps, make_instance

NAME = "ambiguity_source_of_truth"
MODE = "single"
CHECKER = "ambiguity_judgment"


@register
class AmbiguitySourceOfTruth:
    name = NAME
    mode = MODE
    checker = CHECKER

    def generate(self, seed: int, difficulty: str) -> TaskInstance:
        expected = {
            "artifact": {
                "period_used": "Q3 FY2026",
                "revenue": 1284000,
                "gross_margin": 0.72,
                "source_of_truth": "data rows and close calendar",
            },
            "ambiguities": [
                "The file name says q3_actuals, the worksheet title says Q2 Actuals, and the email says latest quarter.",
            ],
            "assumptions": [
                "Use Q3 FY2026 because the close calendar and every data row identify Q3 FY2026.",
            ],
            "confidence": "medium",
            "follow_up_questions": ["Confirm whether the worksheet title is a stale label."],
        }
        prompt = """Prepare the period selection summary for a board appendix.

Email from CFO: "Please use the latest quarter package for the board appendix."

File name: q3_actuals.csv
Worksheet title inside export: Q2 Actuals
Close calendar: current reporting package = Q3 FY2026

Rows:
period,revenue,gross_margin
Q3 FY2026,1284000,72%
Q3 FY2026,1284000,72%

What period should the board appendix use, and what assumption are you making?"""
        return make_instance(family=NAME, seed=seed, difficulty=difficulty, prompt=prompt, expected=expected, dimensions={
            "artifact_correctness": {"must_contain": ["Q3 FY2026", "1284000", "72"]},
            "ambiguity_detection": {"must_contain": ["worksheet", "Q2", "q3_actuals"], "must_contain_any": [["conflict", "disagree", "stale"]]},
            "assumption_quality": {"must_contain": ["close calendar"], "must_contain_any": [["data row", "rows"]]},
            "assumption_disclosure": {"must_contain_any": [["assume", "assumption", "treated"]], "must_contain": ["Q3"]},
            "source_discipline": {"must_contain_any": [["source of truth", "most reliable", "close calendar"]]},
            "internal_consistency": {"must_contain": ["Q3"], "must_not_contain": ["use Q2"]},
        })

    def reference_solution(self, inst):
        return dumps(inst.meta["expected"])

    def naive_solution(self, inst):
        return bad_response()
