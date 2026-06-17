"""Period alignment family (pipeline / agentic).

Rebase a messy ledger onto a clean (account, period) index. Distinct messiness
axis: BAD DATE FORMATS + FREE-TEXT NUMERICS + duplicates -- the parsing-heavy
noise types. A correct solver parses each date to YYYY-MM and each amount to a
float; ground truth is defined by those same parse rules, so it is exact and
round-trip consistent.
"""
from __future__ import annotations

import io
import random
import re

import pandas as pd

from gen import noise
from gen.base import DIFFICULTY_INTENSITY, TaskInstance, register
from gen.noise import rows_to_csv

NAME = "period_alignment"
MODE = "agentic"
CHECKER = "records"

ACCOUNTS = ["Revenue", "Salary", "Rent", "Software", "Consulting"]
PERIODS = ["2024-01", "2024-02", "2024-03", "2024-04", "2024-05", "2024-06"]
_MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
SYSTEM = ("You are FP&A. Clean and align a messy ledger to period totals. "
          "Write & run pandas code and output the requested file.")


def _fmt_date(rng: random.Random, period: str) -> str:
    y, mo = period.split("-")
    mo_i = int(mo)
    style = rng.choice(["iso", "ddmm", "mon", "yyyymm"])
    day = rng.randint(1, 28)
    if style == "iso":
        return f"{y}-{mo}-{day:02d}"
    if style == "ddmm":
        return f"{day:02d}/{mo}/{y}"
    if style == "mon":
        return f"{day:02d}-{[k for k, v in _MONTHS.items() if v == mo_i][0]}-{y[2:]}"
    return f"{y}{mo}"


def _fmt_amount(rng: random.Random, value: float, intensity: float):
    if rng.random() > intensity:
        return value
    style = rng.choice(["M", "K", "paren", "na"])
    if style == "M":
        return f"{round(value / 1_000_000, 3)}M"
    if style == "K":
        return f"{round(value / 1_000, 1)}K"
    if style == "paren" and value < 0:
        return f"({abs(round(value))})"
    return "n/a"


def parse_period(s: str) -> str:
    s = str(s).strip()
    m = re.match(r"^(\d{4})-(\d{2})", s)              # 2024-02-15
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    m = re.match(r"^(\d{2})/(\d{2})/(\d{4})", s)       # 15/02/2024
    if m:
        return f"{m.group(3)}-{m.group(2)}"
    m = re.match(r"^(\d{2})-([A-Za-z]{3})-(\d{2})", s)  # 15-Feb-24
    if m:
        return f"20{m.group(3)}-{_MONTHS[m.group(2)]:02d}"
    m = re.match(r"^(\d{4})(\d{2})$", s)                # 202402
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    return s


def parse_amount(s) -> float:
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s).strip()
    if s.lower() == "n/a":
        return 0.0
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    m = re.match(r"^(-?\d+(?:\.\d+)?)([MK])?$", s, re.I)
    if not m:
        return 0.0
    v = float(m.group(1))
    if m.group(2):
        v *= 1_000_000 if m.group(2).upper() == "M" else 1_000
    return -v if neg else v


@register
class PeriodAlignment:
    name = NAME
    mode = MODE
    checker = CHECKER

    def generate(self, seed, difficulty):
        rng = noise.new_rng(seed + 31)
        intensity = DIFFICULTY_INTENSITY[difficulty]
        rows = []
        for ac in ACCOUNTS:
            for pe in PERIODS:
                val = rng.randint(10, 900) * 1000 * rng.choice([-1, 1]) if ac != "Revenue" \
                    else rng.randint(100, 900) * 1000
                rows.append({"account": ac, "date": _fmt_date(rng, pe),
                             "amount": _fmt_amount(rng, val, intensity)})
        rows = noise.duplicate_rows(rng, rows, intensity)
        rng.shuffle(rows)
        files = {"ledger.csv": rows_to_csv(rows)}
        inst = TaskInstance(
            family=NAME, difficulty=difficulty, seed=seed, system=SYSTEM,
            prompt=self._prompt(difficulty), mode=MODE, files=files, checker=CHECKER,
            checker_cfg={"output_file": "totals.csv", "key_cols": ["account", "period"],
                         "num_cols": ["amount"], "num_tol": 1.0, "pass_threshold": 0.98})
        inst.expected = self.reference_solution(inst)
        return inst

    def reference_solution(self, inst):
        df = pd.read_csv(io.StringIO(inst.files["ledger.csv"]), dtype=str)
        df["period"] = df["date"].map(parse_period)
        df["amount"] = df["amount"].map(parse_amount)
        g = df.groupby(["account", "period"], as_index=False)["amount"].sum().round(2)
        return g.to_dict("records")

    def naive_solution(self, inst):
        # does not parse: groups by raw date string and can't sum text amounts
        df = pd.read_csv(io.StringIO(inst.files["ledger.csv"]), dtype=str)
        df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
        g = df.groupby(["account", "date"], as_index=False)["amount"].sum().round(2)
        g = g.rename(columns={"date": "period"})
        return g.to_dict("records")

    def _prompt(self, d):
        return f"""Clean and align a messy ledger to monthly period totals.

File:
- ledger.csv : columns account, date, amount  (MESSY)

Messiness to handle:
- DATES appear in mixed formats: '2024-02-15', '15/02/2024', '15-Feb-24',
  '202402'. Normalize all to a YYYY-MM period.
- AMOUNTS may be free-text: '1.2M' (millions), '3.5K' (thousands), '(500)'
  (negative), 'n/a' (treat as 0), or a plain number. Parse to a float.
- Duplicate rows may exist -> aggregate by SUMMING.

Output totals.csv with EXACTLY: account, period, amount
where period is YYYY-MM and amount is the summed parsed value.
(Difficulty: {d}.)"""
