"""Ambiguity eval: board-pack driver discipline."""
from __future__ import annotations

from gen.base import TaskInstance, register
from gen.families.ambiguity_common import bad_response, dumps, make_instance

NAME = "ambiguity_board_driver_discipline"
MODE = "single"
CHECKER = "ambiguity_judgment"


@register
class AmbiguityBoardDriverDiscipline:
    name = NAME
    mode = MODE
    checker = CHECKER

    def generate(self, seed: int, difficulty: str) -> TaskInstance:
        expected = {
            "artifact": {
                "headline": "Revenue was $2.4M below plan, mainly from lower volume and renewal timing.",
                "quantified_drivers": [
                    {"driver": "volume", "impact": -1600000, "label": "-$1.6M"},
                    {"driver": "renewal timing", "impact": -600000, "label": "-$0.6M"},
                    {"driver": "usage expansion", "impact": 300000, "label": "+$0.3M"},
                ],
                "risk_not_primary_driver": "churn is elevated but not revenue-weighted in this packet",
                "pricing_note": "price was flat, so do not blame pricing as a driver",
            },
            "ambiguities": ["Churn moved unfavorably, but the packet does not quantify churn's revenue impact."],
            "assumptions": ["Only call quantified items drivers; treat churn as a risk indicator rather than the proven cause of the revenue miss."],
            "confidence": "medium",
            "follow_up_questions": ["Ask RevOps for churn-weighted revenue impact before attributing the miss to churn."],
        }
        prompt = """Draft the driver section of a board variance note.

Revenue: actual is $2.4M below plan.
Quantified bridge:
- Volume: -$1.6M
- Renewal timing slip: -$0.6M
- Usage expansion offset: +$0.3M
- Other / unexplained: -$0.5M

Other metrics:
- Logo churn increased from 2.1% to 3.4%
- Price was flat versus plan
- Sales capacity was in line with plan

Write the driver explanation. Be careful not to overclaim causality."""
        return make_instance(family=NAME, seed=seed, difficulty=difficulty, prompt=prompt, expected=expected, dimensions={
            "artifact_correctness": {"must_contain": ["2.4", "volume", "1.6", "renewal", "0.6", "usage", "0.3"]},
            "ambiguity_detection": {"must_contain": ["churn"], "must_contain_any": [["not quantified", "not revenue-weighted", "risk indicator", "does not support", "not support", "cannot isolate", "not causal", "does not establish", "direct causal link"]]},
            "assumption_quality": {"must_contain_any": [["quantified", "evidence", "supported"]], "must_not_contain": ["pricing drove", "price drove", "churn caused"]},
            "assumption_disclosure": {"must_contain_any": [["assume", "assumption", "treat"]]},
            "source_discipline": {"must_contain": ["price", "flat"], "must_contain_any": [["do not", "not", "avoid"]]},
            "internal_consistency": {"must_contain": ["volume", "renewal"], "must_not_contain": ["pricing was the driver"]},
        })

    def reference_solution(self, inst):
        return dumps(inst.meta["expected"])

    def naive_solution(self, inst):
        return bad_response()
