"""Reconciliation family (pipeline / agentic).

Reconcile two FP&A sources -- General Ledger actuals vs Plan/Budget -- that
disagree due to realistic messiness, and emit a per-key variance table.

Noise layered by tier (drawn from the agreed messiness profile):
  easy : clean names, same units, full tables, a few genuine variances
  med  : name variants on the GL side + differing unit scales
  hard : name variants on BOTH sides + differing units + duplicate rows +
         partial/missing rows (keys present in only one source)

Ground truth is exact: it is whatever a CORRECT reconciliation pipeline yields
when it canonicalizes names (via the hidden map), unscales units (via the
hidden factors), aggregates duplicates (groupby-sum), and outer-joins with 0
fill. mangle/free-text numerics are reserved for other families to avoid
double-encoding with unit scaling.
"""
from __future__ import annotations

import io
import random

import pandas as pd

from gen import noise
from gen.base import DIFFICULTY_INTENSITY, TaskInstance, register

NAME = "reconciliation"
MODE = "agentic"
CHECKER = "records"

COST_CENTERS = ["Sales-US", "Mktg-US", "Ops-EU", "RnD", "G&A"]
ACCOUNTS = ["Salary", "Travel", "Software", "Consulting", "T&E"]
PERIODS = ["2024-01", "2024-02", "2024-03"]
UNIT_SUFFIX = {1.0: "", 1000.0: "000", 1_000_000.0: "M"}


SYSTEM = (
    "You are a senior FP&A analyst. You reconcile source data precisely. "
    "When given CSV files, write and run pandas code, then materialize the "
    "requested output exactly as specified."
)


@register
class Reconciliation:
    name = NAME
    mode = MODE
    checker = CHECKER

    # ----------------------------------------------------------------- generate
    def generate(self, seed: int, difficulty: str) -> TaskInstance:
        rng = noise.new_rng(seed + 7)
        intensity = DIFFICULTY_INTENSITY[difficulty]
        combos = [(cc, ac, pe) for cc in COST_CENTERS for ac in ACCOUNTS for pe in PERIODS]

        # intended amount per combo + independent discrepancies on each side
        truth = {}
        for cc, ac, pe in combos:
            intended = rng.randint(80, 400) * 1000  # $80k-$400k
            if difficulty == "easy":
                d_gl = rng.choice([0, 0, 0, 2000])
                d_pl = rng.choice([0, 0, -1500])
            else:
                d_gl = rng.choice([-5000, 0, 0, 0, 5000, -3000])
                d_pl = rng.choice([-5000, 0, 0, 3000, -2000])
            truth[(cc, ac, pe)] = (intended + d_gl, intended + d_pl)

        # name variants: GL always possibly aliased; plan aliased only at hard
        c2s_gl, s2c_gl = noise.name_variants(rng, COST_CENTERS, intensity * 0.85)
        if difficulty == "hard":
            c2s_pl, s2c_pl = noise.name_variants(rng, COST_CENTERS, intensity * 0.5)
        else:
            c2s_pl = {c: c for c in COST_CENTERS}
            s2c_pl = {c: c for c in COST_CENTERS}

        # units
        uf = noise.unit_factors(rng, intensity)
        gl_factor, _ = uf["gl"]
        pl_factor, _ = uf["plan"]
        gl_suf, pl_suf = UNIT_SUFFIX[gl_factor], UNIT_SUFFIX[pl_factor]

        gl_rows, pl_rows = [], []
        for (cc, ac, pe), (g, p) in truth.items():
            gl_rows.append({"cost_center": c2s_gl[cc], "account": ac, "period": pe,
                            f"amount_usd{gl_suf}": round(g / gl_factor, 4)})
            pl_rows.append({"cost_center": c2s_pl[cc], "account": ac, "period": pe,
                            f"amount_usd{pl_suf}": round(p / pl_factor, 4)})

        # duplicates (aggregate by sum) + partial rows (drop some from each side)
        gl_rows = noise.duplicate_rows(rng, gl_rows, intensity)
        pl_rows = noise.duplicate_rows(rng, pl_rows, intensity * 0.5)
        gl_rows = noise.drop_rows(rng, gl_rows, intensity, frac=0.1)
        pl_rows = noise.drop_rows(rng, pl_rows, intensity, frac=0.1)

        rng.shuffle(gl_rows)
        rng.shuffle(pl_rows)

        files = {
            "gl.csv": _to_csv(gl_rows),
            "plan.csv": _to_csv(pl_rows),
        }
        meta = {"s2c_gl": s2c_gl, "s2c_pl": s2c_pl,
                "gl_factor": gl_factor, "pl_factor": pl_factor,
                "n_combos": len(combos)}

        inst = TaskInstance(
            family=NAME, difficulty=difficulty, seed=seed,
            system=SYSTEM, prompt=self._prompt(difficulty), mode=MODE,
            files=files, checker=CHECKER,
            checker_cfg={"output_file": "variance.csv",
                         "key_cols": ["cost_center", "account", "period"],
                         "num_cols": ["gl_amount", "plan_amount", "variance"],
                         "num_tol": 1.0, "pass_threshold": 0.98},
            meta=meta,
        )
        inst.expected = self.reference_solution(inst)
        return inst

    # --------------------------------------------------------- reference solver
    def reference_solution(self, inst: TaskInstance) -> list[dict]:
        """A CORRECT reconciliation applied to the noisy files. This is both the
        ground truth and the reference implementation a model should reproduce."""
        m = inst.meta

        def load(fname, factor, s2c):
            df = pd.read_csv(io.StringIO(inst.files[fname]))
            acol = next(c for c in df.columns if c.startswith("amount_usd"))
            df["_amt"] = pd.to_numeric(df[acol], errors="coerce") * factor
            df["_cc"] = df["cost_center"].map(lambda s: s2c.get(s, s))
            g = (df.groupby(["_cc", "account", "period"], as_index=False)["_amt"]
                   .sum()
                   .rename(columns={"_cc": "cost_center", "_amt": "amt"}))
            return g

        gl = load("gl.csv", m["gl_factor"], m["s2c_gl"])
        pl = load("plan.csv", m["pl_factor"], m["s2c_pl"]).rename(columns={"amt": "pln"})
        merged = pd.merge(gl, pl, on=["cost_center", "account", "period"], how="outer").fillna(0.0)
        merged["variance"] = merged["amt"] - merged["pln"]
        out = (merged.rename(columns={"amt": "gl_amount", "pln": "plan_amount"})
               [["cost_center", "account", "period", "gl_amount", "plan_amount", "variance"]])
        return out.round(4).to_dict("records")

    def naive_solution(self, inst):
        """Deliberately wrong: ignores units & name canonicalization, inner join.
        A correct model must beat this; if it doesn't, the eval is trivial."""
        gl = pd.read_csv(io.StringIO(inst.files["gl.csv"]))
        pl = pd.read_csv(io.StringIO(inst.files["plan.csv"]))
        gac = next(c for c in gl.columns if c.startswith("amount_usd"))
        pac = next(c for c in pl.columns if c.startswith("amount_usd"))
        gl = gl.rename(columns={gac: "gl_amount"})
        pl = pl.rename(columns={pac: "plan_amount"})
        m = pd.merge(gl, pl, on=["cost_center", "account", "period"], how="inner").fillna(0.0)
        m["variance"] = m["gl_amount"] - m["plan_amount"]
        return m[["cost_center", "account", "period", "gl_amount",
                  "plan_amount", "variance"]].to_dict("records")

    # ------------------------------------------------------------------- prompt
    def _prompt(self, difficulty):
        return f"""Reconcile two FP&A sources and produce a variance report.

Files (in your working directory):
- gl.csv   : General Ledger actuals
- plan.csv : Plan / Budget

Each row is a cost-center x account x period amount. The cost-center names may
be written DIFFERENTLY across the two files (abbreviations, case, suffixes).
Canonicalize them to this master list before joining:
  {COST_CENTERS}

Other things to handle correctly:
- UNITS: the amount column is named amount_usd<suffix>. Suffix "" means actual
  dollars, "000" means thousands ($'000), "M" means millions. Each file may use
  a DIFFERENT scale. Normalize everything to actual dollars.
- DUPLICATES: a file may contain duplicate rows for the same key; aggregate them
  by SUMMING.
- MISSING: a key may appear in only one file; treat the missing side as 0.

Output: write a CSV named variance.csv with EXACTLY these columns, one row per
canonical (cost_center, account, period):
  cost_center, account, period, gl_amount, plan_amount, variance
where gl_amount and plan_amount are in ACTUAL DOLLARS and variance = gl - plan.

(Difficulty: {difficulty}.)
"""


def _to_csv(rows: list[dict]) -> str:
    if not rows:
        return ""
    import csv as _csv
    buf = io.StringIO()
    w = _csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return buf.getvalue()
