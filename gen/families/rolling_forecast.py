"""Rolling forecast family (calc / single-shot, numeric).

Build a revenue forecast from actuals + stated assumptions and report one
number. Difficulty = number of compounding layers (growth -> +seasonality ->
+ acquisition step-up). Exact expected value computed from the same rules.
"""
from __future__ import annotations

import math

from gen import noise
from gen.base import DIFFICULTY_INTENSITY, TaskInstance, register

NAME = "rolling_forecast"
MODE = "single"
CHECKER = "numeric"
SYSTEM = ("You are FP&A. Forecast precisely from the stated rules. Show your "
          "work, then put the final number alone on the last line as "
          "ANSWER: <number> (in the requested units).")


@register
class RollingForecast:
    name = NAME
    mode = MODE
    checker = CHECKER

    def generate(self, seed, difficulty):
        rng = noise.new_rng(seed + 41)
        r0 = rng.randint(800, 1500)                       # $K, month -6
        g = round(rng.uniform(0.015, 0.04), 4)            # monthly growth
        n_act = 6
        actuals = [round(r0 * (1 + g) ** i) for i in range(n_act)]
        last = actuals[-1]

        # seasonality index (med/hard)
        seas = [round(1 + 0.12 * math.sin((m - 3) / 12 * 2 * math.pi), 3) for m in range(12)]
        use_seas = difficulty in ("med", "hard")

        # acquisition step-up (hard): from the 2nd forecast month, +uplift
        uplift = round(rng.uniform(0.08, 0.15), 3) if difficulty == "hard" else 0.0
        use_step = difficulty == "hard"

        fc = []
        for k in range(1, 4):                              # next 3 months
            val = last * (1 + g) ** k
            if use_seas:
                val *= seas[(n_act + k) % 12]
            if use_step and k >= 2:
                val *= (1 + uplift)
            fc.append(round(val))
        expected = round(sum(fc))

        prompt = self._prompt(actuals, g, seas if use_seas else None,
                              uplift if use_step else None, difficulty)
        return TaskInstance(
            family=NAME, difficulty=difficulty, seed=seed, system=SYSTEM,
            prompt=prompt, mode=MODE, checker=CHECKER,
            checker_cfg={"expected": expected, "tolerance": 0.0,
                         "relative": 0.005, "min_abs": 5},
            meta={"expected": expected})

    def reference_solution(self, inst):
        return f"workings... ANSWER: {inst.meta['expected']}"

    def _prompt(self, actuals, g, seas, uplift, d):
        lines = [
            "Forecast the next 3 months of revenue and report their SUM (in $K).",
            "",
            f"Actuals (in $K), oldest to newest: {list(actuals)}",
            f"Assumed monthly growth: {g} (i.e. next = prior * (1 + {g})).",
        ]
        if seas is not None:
            lines.append(f"Seasonality index by calendar month (Jan..Dec): {seas}; "
                         "multiply each forecast month by its index.")
        if uplift:
            lines.append(f"Acquisition step-up: from the 2ND forecast month onward, "
                         f"apply an additional factor of (1 + {uplift}).")
        lines += ["", f"Report the SUM of the 3 forecast months in $K. "
                      f"Last line: ANSWER: <number>  (Difficulty: {d}.)"]
        return "\n".join(lines)
