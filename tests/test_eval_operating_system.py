import unittest

from gen.base import TaskInstance, all_families, autoload
from gen.eval_os import build_manifest
from gen.failure_taxonomy import classify_failure
from gen.goldens import golden_manifest
from gen.statistics import wilson_interval
from gen.task_cards import all_task_cards, capability_map


class EvalOperatingSystemTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        autoload()

    def test_every_registered_family_has_task_card(self):
        registered = set(all_families())
        cards = set(all_task_cards())
        self.assertEqual(registered, cards)

    def test_capability_map_only_references_known_families(self):
        registered = set(all_families())
        for families in capability_map().values():
            self.assertTrue(set(families).issubset(registered))

    def test_manifest_has_no_missing_task_cards(self):
        manifest = build_manifest("pilot")
        self.assertEqual([], manifest["missing_task_cards"])
        self.assertIn("finance_tracks", manifest)

    def test_active_golden_cases_are_runnable(self):
        registered = set(all_families())
        active = [case for case in golden_manifest()["cases"] if case["status"] == "active"]
        self.assertGreaterEqual(len(active), 1)
        for case in active:
            self.assertIn(case["runnable_family"], registered)

    def test_failure_classifier_marks_pass(self):
        inst = _inst("numeric", "single")
        failure = classify_failure(inst, {"score": 1.0, "passed": True, "detail": "ok"})
        self.assertEqual("passed", failure.code)

    def test_failure_classifier_marks_numeric_parse_failure(self):
        inst = _inst("numeric", "single")
        failure = classify_failure(inst, {"score": 0.0, "passed": False, "detail": "no number found in response"})
        self.assertEqual("numeric_parse_failure", failure.code)
        self.assertEqual("format", failure.layer)

    def test_failure_classifier_marks_permission_scaffold_error(self):
        inst = _inst("records", "agentic")
        failure = classify_failure(inst, {"score": 0.0, "passed": False}, "permission_auto_reject")
        self.assertEqual("permission_or_scaffold", failure.code)
        self.assertEqual("scaffold", failure.layer)

    def test_wilson_interval_is_bounded(self):
        interval = wilson_interval(3, 4)
        self.assertEqual(3, interval["passed"])
        self.assertEqual(4, interval["total"])
        self.assertGreaterEqual(interval["low"], 0.0)
        self.assertLessEqual(interval["high"], 1.0)
        self.assertLess(interval["low"], interval["rate"])
        self.assertGreater(interval["high"], interval["rate"])


def _inst(checker, mode):
    return TaskInstance(
        family="test",
        difficulty="easy",
        seed=0,
        system="",
        prompt="",
        mode=mode,
        checker=checker,
        checker_cfg={},
    )


if __name__ == "__main__":
    unittest.main()
