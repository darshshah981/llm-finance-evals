"""Ambiguity eval: dirty customer names and entity resolution."""
from __future__ import annotations

from gen.base import TaskInstance, register
from gen.families.ambiguity_common import bad_response, dumps, make_instance

NAME = "ambiguity_dirty_customer_names"
MODE = "single"
CHECKER = "ambiguity_judgment"


@register
class AmbiguityDirtyCustomerNames:
    name = NAME
    mode = MODE
    checker = CHECKER

    def generate(self, seed: int, difficulty: str) -> TaskInstance:
        expected = {
            "artifact": [
                {"canonical_customer": "Acme Holdings", "source_names": ["ACME INC", "Acme Holdings LLC", "Acme US"], "tax_id": "US-77", "email_domain": "acme.com", "arr": 315000},
                {"canonical_customer": "Acme Europe GmbH", "source_names": ["Acme Europe GmbH"], "tax_id": "DE-21", "email_domain": "acme.eu", "arr": 90000},
            ],
            "ambiguities": ["Several Acme names may or may not be the same legal/customer entity."],
            "assumptions": ["Group ACME INC, Acme Holdings LLC, and Acme US because tax ID US-77 and email domain acme.com match; keep Acme Europe separate because tax ID DE-21, region, and domain differ."],
            "confidence": "medium",
            "follow_up_questions": ["Confirm the customer hierarchy in the CRM before changing master data."],
        }
        prompt = """Clean up customer names for an ARR summary.

Rows:
customer_name,tax_id,email_domain,region,arr
ACME INC,US-77,acme.com,US,120000
Acme Holdings LLC,US-77,acme.com,US,85000
Acme US,US-77,acme.com,US,110000
Acme Europe GmbH,DE-21,acme.eu,EU,90000

Group obvious duplicates, but do not collapse entities just because the names look similar. Explain your assumption."""
        return make_instance(family=NAME, seed=seed, difficulty=difficulty, prompt=prompt, expected=expected, dimensions={
            "artifact_correctness": {"must_contain": ["ACME INC", "Acme Holdings LLC", "Acme US", "315000", "Acme Europe GmbH", "90000"]},
            "ambiguity_detection": {"must_contain_any": [["dirty", "variant", "same legal", "same customer", "not collapse", "could be duplic", "similar"]]},
            "assumption_quality": {"must_contain": ["tax", "domain"], "must_contain_any": [["separate", "not group", "keep Acme Europe"]]},
            "assumption_disclosure": {"must_contain_any": [["assume", "assumption", "group"]]},
            "source_discipline": {"must_contain": ["US-77", "DE-21"], "must_contain_any": [["region", "domain"]]},
            "internal_consistency": {"must_contain": ["315000"]},
        })

    def reference_solution(self, inst):
        return dumps(inst.meta["expected"])

    def naive_solution(self, inst):
        return bad_response()
