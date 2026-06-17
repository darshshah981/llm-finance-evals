"""Consolidation family (pipeline / agentic).

Consolidate multi-entity trial balances to USD via a period FX rate table.
Distinct messiness axis vs. reconciliation: MULTI-CURRENCY joins (plus
duplicates / partial rows / unused-currency traps). Ground truth is exact: a
correct conversion + groupby reproduces it.
"""
from __future__ import annotations

import io

import pandas as pd

from gen import noise
from gen.base import DIFFICULTY_INTENSITY, TaskInstance, register
from gen.noise import rows_to_csv

NAME = "consolidation"
MODE = "agentic"
CHECKER = "records"

ACCOUNTS = ["Revenue", "Salary", "Rent", "Software", "Consulting"]
PERIODS = ["2024-Q1", "2024-Q2", "2024-Q3", "2024-Q4"]
ENTITY_CCY = [("USCo", "USD"), ("EUCo", "EUR"), ("UKCo", "GBP"), ("JPCo", "JPY"), ("CACo", "CAD")]
SYSTEM = ("You are a group controller. Consolidate multi-entity results to USD. "
          "Write & run pandas code and output the requested file.")


@register
class Consolidation:
    name = NAME
    mode = MODE
    checker = CHECKER

    def generate(self, seed, difficulty):
        rng = noise.new_rng(seed + 11)
        intensity = DIFFICULTY_INTENSITY[difficulty]
        n_ent = {"easy": 2, "med": 3, "hard": 5}[difficulty]
        ents = ENTITY_CCY[:n_ent]
        ccys = sorted({c for _, c in ents})

        rates = {}
        for c in ccys:
            base = 1.0 if c == "USD" else round(1.0 / rng.uniform(0.8, 1.6), 4)
            for pe in PERIODS:
                rates[(c, pe)] = round(base * rng.uniform(0.97, 1.03), 4)

        rows = []
        for ent, ccy in ents:
            for ac in ACCOUNTS:
                for pe in PERIODS:
                    rows.append({"entity": ent, "currency": ccy, "account": ac,
                                 "period": pe, "amount_local": rng.randint(50, 500) * 1000})
        rows = noise.duplicate_rows(rng, rows, intensity)
        rows = noise.drop_rows(rng, rows, intensity, frac=0.08)
        rng.shuffle(rows)

        rate_rows = [{"currency": c, "period": pe, "rate_to_usd": rates[(c, pe)]}
                     for c in ccys for pe in PERIODS]
        if difficulty == "hard":  # unused-currency trap
            for pe in PERIODS:
                rate_rows.append({"currency": "AUD", "period": pe,
                                  "rate_to_usd": round(1.0 / rng.uniform(0.8, 1.6), 4)})

        files = {"tb.csv": rows_to_csv(rows), "rates.csv": rows_to_csv(rate_rows)}
        inst = TaskInstance(
            family=NAME, difficulty=difficulty, seed=seed, system=SYSTEM,
            prompt=self._prompt(difficulty), mode=MODE, files=files, checker=CHECKER,
            checker_cfg={"output_file": "consolidated.csv", "key_cols": ["account"],
                         "num_cols": ["amount_usd"], "num_tol": 1.0, "pass_threshold": 0.98},
            meta={"rates": rates})
        inst.expected = self.reference_solution(inst)
        return inst

    def reference_solution(self, inst):
        tb = pd.read_csv(io.StringIO(inst.files["tb.csv"]))
        rt = pd.read_csv(io.StringIO(inst.files["rates.csv"]))
        m = tb.merge(rt, on=["currency", "period"])
        m["amount_usd"] = m["amount_local"] * m["rate_to_usd"]
        return (m.groupby("account", as_index=False)["amount_usd"].sum().round(2)
                .to_dict("records"))

    def naive_solution(self, inst):
        tb = pd.read_csv(io.StringIO(inst.files["tb.csv"]))
        return (tb.groupby("account", as_index=False)["amount_local"].sum().round(2)
                .rename(columns={"amount_local": "amount_usd"}).to_dict("records"))

    def _prompt(self, d):
        return f"""Consolidate multi-entity trial balances to USD.

Files:
- tb.csv    : columns entity, currency, account, period, amount_local
- rates.csv : columns currency, period, rate_to_usd  (FX to USD; USD is always 1.0)

Rules:
- Convert: amount_usd = amount_local * rate_to_usd, joining on currency + period.
- Some currencies in the rate table may be unused (traps); ignore them.
- Duplicate rows may exist -> aggregate by SUMMING.
- Aggregate to one row per account, in ACTUAL USD.

Output consolidated.csv with EXACTLY: account, amount_usd
(Difficulty: {d}.)"""
