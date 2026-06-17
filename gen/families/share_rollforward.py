"""Share rollforward family (calc / single-shot, numeric).

Roll forward share count through equity events, then report basic shares (easy),
diluted shares via the treasury-stock method (med), or diluted EPS (hard).
Exact expected value.
"""
from __future__ import annotations

from gen import noise
from gen.base import DIFFICULTY_INTENSITY, TaskInstance, register

NAME = "share_rollforward"
MODE = "single"
CHECKER = "numeric"
SYSTEM = ("You are a buyside analyst. Solve precisely, then put the final "
          "number alone on the last line as ANSWER: <number>.")


@register
class ShareRollforward:
    name = NAME
    mode = MODE
    checker = CHECKER

    def generate(self, seed, difficulty):
        rng = noise.new_rng(seed + 67)
        begin = rng.randint(100, 300)                       # million shares
        exercised = rng.randint(2, 12)
        buyback = rng.randint(5, 20)
        issuance = rng.randint(1, 8)
        ending_basic = begin + exercised - buyback + issuance

        if difficulty == "easy":
            expected = ending_basic
            prompt = self._prompt_easy(begin, exercised, buyback, issuance)
        else:
            # dilutive options via treasury stock method
            opt_n = rng.randint(10, 40)
            strike = rng.randint(20, 60)
            price = strike + rng.randint(10, 40)
            net_new = opt_n * (1 - strike / price)
            diluted = ending_basic + net_new
            if difficulty == "med":
                expected = round(diluted, 2)
                prompt = self._prompt_med(begin, exercised, buyback, issuance,
                                          opt_n, strike, price)
            else:  # hard -> diluted EPS
                ni = rng.randint(400, 1200)                  # $M
                eps = ni / diluted
                expected = round(eps, 2)
                prompt = self._prompt_hard(begin, exercised, buyback, issuance,
                                           opt_n, strike, price, ni)

        return TaskInstance(
            family=NAME, difficulty=difficulty, seed=seed, system=SYSTEM,
            prompt=prompt, mode=MODE, checker=CHECKER,
            checker_cfg={"expected": expected, "tolerance": 0.05, "relative": 0.005},
            meta={"expected": expected})

    def reference_solution(self, inst):
        return f"workings... ANSWER: {inst.meta['expected']}"

    def _prompt_easy(self, b, ex, bb, iss):
        return (f"A company begins the year with {b} million basic shares.\n"
                f"During the year: {ex}M options exercised, {bb}M shares "
                f"repurchased (buyback), {iss}M new shares issued.\n\n"
                "Compute ENDING BASIC shares (millions).\n"
                "Last line: ANSWER: <number>  (Difficulty: easy.)")

    def _prompt_med(self, b, ex, bb, iss, opt_n, strike, price):
        return (f"A company begins the year with {b} million basic shares.\n"
                f"Events: {ex}M options exercised, {bb}M buyback, {iss}M issuance.\n"
                f"ENDING BASIC shares after these events.\n"
                f"Additionally, {opt_n} million outstanding stock options at an "
                f"exercise price of ${strike}, with avg market price ${price}.\n\n"
                "Compute ENDING DILUTED shares (millions) using the treasury "
                "stock method for the options.\n"
                "Last line: ANSWER: <number>  (Difficulty: med.)")

    def _prompt_hard(self, b, ex, bb, iss, opt_n, strike, price, ni):
        return (f"A company begins the year with {b} million basic shares.\n"
                f"Events: {ex}M options exercised, {bb}M buyback, {iss}M issuance.\n"
                f"{opt_n}M outstanding options, strike ${strike}, avg market "
                f"price ${price}.\nNet income for the year: ${ni} million.\n\n"
                "Compute DILUTED EPS (use treasury stock method for options; "
                "diluted shares in millions, NI in $M -> EPS in $).\n"
                "Last line: ANSWER: <number>  (Difficulty: hard.)")
