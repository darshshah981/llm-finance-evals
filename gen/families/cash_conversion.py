"""Cash conversion cycle family (calc / single-shot, numeric).

Compute the cash conversion cycle (CCC = DSO + DIO - DPO) from working-capital
lines. Difficulty = averaging across periods (med) + a distortion to adjust
(hard, e.g. exclude acquired receivables). Exact expected value.
"""
from __future__ import annotations

from gen import noise
from gen.base import DIFFICULTY_INTENSITY, TaskInstance, register

NAME = "cash_conversion"
MODE = "single"
CHECKER = "numeric"
SYSTEM = ("You are FP&A. Compute the cash conversion cycle precisely. Show "
          "your work, then put the final number alone on the last line as "
          "ANSWER: <number> (in days, one decimal).")


@register
class CashConversion:
    name = NAME
    mode = MODE
    checker = CHECKER

    def generate(self, seed, difficulty):
        rng = noise.new_rng(seed + 53)
        rev = rng.randint(4000, 9000) * 1000
        cogs = round(rev * rng.uniform(0.55, 0.7))

        if difficulty == "easy":
            ar, ap, inv = (rng.randint(300, 900) * 1000 for _ in range(3))
            dso = ar / rev * 365
            dio = inv / cogs * 365
            dpo = ap / cogs * 365
            ccc = round(dso + dio - dpo, 1)
            prompt = self._prompt_easy(rev, cogs, ar, ap, inv)
            nums = {"rev": rev, "cogs": cogs, "ar": ar, "ap": ap, "inv": inv}
        else:
            ar0, ar1 = (rng.randint(300, 900) * 1000 for _ in range(2))
            ap0, ap1 = (rng.randint(200, 600) * 1000 for _ in range(2))
            inv0, inv1 = (rng.randint(250, 700) * 1000 for _ in range(2))
            ending_ar = ar1
            distort = 0
            if difficulty == "hard":
                distort = ar1 // 4
                ending_ar = ar1 - distort
            ar = (ar0 + ending_ar) / 2
            ap = (ap0 + ap1) / 2
            inv = (inv0 + inv1) / 2
            dso = ar / rev * 365
            dio = inv / cogs * 365
            dpo = ap / cogs * 365
            ccc = round(dso + dio - dpo, 1)
            prompt = self._prompt_med(rev, cogs, ar0, ar1, ap0, ap1, inv0, inv1,
                                      difficulty, distort)

        return TaskInstance(
            family=NAME, difficulty=difficulty, seed=seed, system=SYSTEM,
            prompt=prompt, mode=MODE, checker=CHECKER,
            checker_cfg={"expected": ccc, "tolerance": 0.3, "relative": 0.0},
            meta={"expected": ccc})

    def reference_solution(self, inst):
        return f"workings... ANSWER: {inst.meta['expected']}"

    def _prompt_easy(self, rev, cogs, ar, ap, inv):
        return ("Compute the cash conversion cycle (days) for the year.\n\n"
                f"Revenue (annual): {rev}\nCOGS (annual): {cogs}\n"
                f"Accounts receivable: {ar}\nAccounts payable: {ap}\n"
                f"Inventory: {inv}\n\n"
                "Use: DSO = AR/Revenue*365, DIO = Inventory/COGS*365, "
                "DPO = AP/COGS*365, CCC = DSO + DIO - DPO.\n"
                "Last line: ANSWER: <days> (one decimal).")

    def _prompt_med(self, rev, cogs, ar0, ar1, ap0, ap1, inv0, inv1, d, distort=0):
        extra = ""
        if d == "hard":
            extra = (f"\nNOTE: ${distort} of the ENDING AR relates to an acquired "
                     "business bought near year-end and should be EXCLUDED from "
                     "the AR average (use ending AR minus that amount).")
        return ("Compute the cash conversion cycle (days) using AVERAGE balances.\n\n"
                f"Revenue (annual): {rev}\nCOGS (annual): {cogs}\n"
                f"AR beginning / ending: {ar0} / {ar1}\n"
                f"AP beginning / ending: {ap0} / {ap1}\n"
                f"Inventory beginning / ending: {inv0} / {inv1}\n\n"
                "Use average (begin+end)/2 balances for AR, AP, Inventory.\n"
                "DSO = avg AR/Revenue*365, DIO = avg Inv/COGS*365, "
                "DPO = avg AP/COGS*365, CCC = DSO + DIO - DPO."
                f"{extra}\nLast line: ANSWER: <days> (one decimal).")
