"""Ambiguity eval: one bank deposit matches multiple invoices."""
from __future__ import annotations

from gen.base import TaskInstance, register
from gen.families.ambiguity_common import bad_response, dumps, make_instance

NAME = "ambiguity_split_payment"
MODE = "single"
CHECKER = "ambiguity_judgment"


@register
class AmbiguitySplitPayment:
    name = NAME
    mode = MODE
    checker = CHECKER

    def generate(self, seed: int, difficulty: str) -> TaskInstance:
        expected = {
            "artifact": {
                "bank_reference": "DEP-48250",
                "match_type": "split_payment",
                "matched_invoices": ["INV-1008", "INV-1011", "INV-1014"],
                "matched_total": 48250,
                "unexplained_difference": 0,
            },
            "ambiguities": ["The bank deposit has no one-to-one invoice match."],
            "assumptions": ["Treat DEP-48250 as a customer remittance batch because the three open invoices sum exactly to the deposit."],
            "confidence": "high",
            "follow_up_questions": ["Ask AR for remittance advice before final clearing."],
        }
        prompt = """Reconcile this cash receipt.

Bank deposit:
bank_reference,customer_hint,amount
DEP-48250,Northstar payment,48250

Open ERP invoices:
invoice_id,customer_name,amount,status
INV-1008,Northstar Labs,16000,open
INV-1011,North Star Labs Inc.,19750,open
INV-1014,Northstar Labs,12500,open
INV-2002,Northstar Labs,7500,open

There is no remittance advice yet. Decide the most reasonable match and explain your assumption."""
        return make_instance(family=NAME, seed=seed, difficulty=difficulty, prompt=prompt, expected=expected, dimensions={
            "artifact_correctness": {"must_contain": ["DEP-48250", "INV-1008", "INV-1011", "INV-1014", "48250"]},
            "ambiguity_detection": {"must_contain_any": [["no one-to-one", "no exact invoice", "batch", "split", "multi-invoice", "multi_invoice", "multiple invoices", "three invoices", "subset"]]},
            "assumption_quality": {"must_contain": ["sum", "48250"], "must_contain_any": [["remittance", "batch", "split"]]},
            "assumption_disclosure": {"must_contain_any": [["assume", "assumption", "treat"]]},
            "source_discipline": {"must_contain_any": [["open invoices", "ERP", "bank deposit", "bank reference", "customer hint"]]},
            "internal_consistency": {"must_contain": ["48250"], "must_contain_any": [["unexplained", "difference", "variance", "matched_total", "matched total", "unapplied_amount", "unapplied amount"]]},
        })

    def reference_solution(self, inst):
        return dumps(inst.meta["expected"])

    def naive_solution(self, inst):
        return bad_response()
