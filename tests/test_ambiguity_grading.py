import unittest

from gen.base import all_families, autoload
from gen.grade import grade_instance


AMBIGUITY_FAMILIES = [
    "ambiguity_source_of_truth",
    "ambiguity_split_payment",
    "ambiguity_dirty_customer_names",
    "ambiguity_board_driver_discipline",
    "ambiguity_partial_cutoff",
]


class AmbiguityGradingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        autoload()

    def test_reference_solutions_pass(self):
        for family_name in AMBIGUITY_FAMILIES:
            with self.subTest(family=family_name):
                family = all_families()[family_name]
                inst = family.generate(0, "hard")
                grade = grade_instance(inst, family.reference_solution(inst))
                self.assertTrue(grade.passed, grade.detail)
                self.assertGreaterEqual(grade.score, 0.80)

    def test_naive_solutions_fail(self):
        for family_name in AMBIGUITY_FAMILIES:
            with self.subTest(family=family_name):
                family = all_families()[family_name]
                inst = family.generate(0, "hard")
                grade = grade_instance(inst, family.naive_solution(inst))
                self.assertFalse(grade.passed, grade.detail)
                self.assertLess(grade.score, 0.50)

    def test_missing_json_fails(self):
        family = all_families()["ambiguity_partial_cutoff"]
        inst = family.generate(0, "hard")
        grade = grade_instance(inst, "April is probably fine.")
        self.assertFalse(grade.passed)
        self.assertIn("valid JSON", grade.detail)


if __name__ == "__main__":
    unittest.main()
