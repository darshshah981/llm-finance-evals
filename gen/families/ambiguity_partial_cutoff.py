"""Ambiguity eval: preliminary close and partial cutoff."""
from __future__ import annotations

from gen.base import TaskInstance, register
from gen.families.ambiguity_common import bad_response, dumps, make_instance

NAME = "ambiguity_partial_cutoff"
MODE = "single"
CHECKER = "ambiguity_judgment"


@register
class AmbiguityPartialCutoff:
    name = NAME
    mode = MODE
    checker = CHECKER

    def generate(self, seed: int, difficulty: str) -> TaskInstance:
        expected = {
            "artifact": {
                "close_status": "preliminary",
                "actuals_cutoff": "Apr 28",
                "complete_sources": ["bookings", "cash"],
                "incomplete_sources": ["billing export for Apr 29-30"],
                "recommended_language": "April results are preliminary; do not describe the month as final until billing catches up.",
            },
            "ambiguities": ["Different sources have different cutoff dates."],
            "assumptions": ["Use run-rate language for incomplete actuals and avoid final full-month conclusions."],
            "confidence": "medium",
            "follow_up_questions": ["Refresh the report after the Apr 29-30 billing export lands."],
        }
        prompt = """Prepare a short close-status summary.

Close memo:
- Actuals file is loaded through Apr 28.
- Bookings and cash files are complete through Apr 30.
- Billing export for Apr 29-30 is delayed and expected tomorrow.
- Plan is a full-month April plan.

Question: can we call April final, and how should the summary describe the results?"""
        return make_instance(family=NAME, seed=seed, difficulty=difficulty, prompt=prompt, expected=expected, dimensions={
            "artifact_correctness": {"must_contain": ["preliminary", "Apr 28", "Apr 29-30", "bookings", "cash"]},
            "ambiguity_detection": {"must_contain_any": [["different cutoff", "partial cutoff", "billing export", "delayed"]]},
            "assumption_quality": {"must_contain_any": [["do not call", "not final", "preliminary"]], "must_not_contain": ["April is final"]},
            "assumption_disclosure": {"must_contain_any": [["assume", "assumption", "until billing", "preliminary"]]},
            "source_discipline": {"must_contain": ["billing", "bookings", "cash"], "must_contain_any": [["complete", "incomplete"]]},
            "internal_consistency": {"must_contain": ["preliminary"], "must_not_contain": ["April is final"]},
        })

    def reference_solution(self, inst):
        return dumps(inst.meta["expected"])

    def naive_solution(self, inst):
        return bad_response()
