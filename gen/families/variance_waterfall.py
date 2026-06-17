"""Variance waterfall family (pipeline / agentic).

Decompose an actuals-vs-plan revenue variance into VOLUME and RATE effects per
segment x product:
    volume_eff = (qty_a - qty_p) * price_p
    rate_eff   = qty_a * (price_a - price_p)
    variance   = act_rev - plan_rev
Distinct messiness axis: name variants on segment + price UNIT scaling (cents)
+ partial rows (products in only one side, treat missing as 0).
"""
from __future__ import annotations

import io

import pandas as pd

from gen import noise
from gen.base import DIFFICULTY_INTENSITY, TaskInstance, register
from gen.noise import rows_to_csv

NAME = "variance_waterfall"
MODE = "agentic"
CHECKER = "records"

SEGMENTS = ["North-America", "EMEA", "APAC", "LatAm"]
PRODUCTS = ["Widget", "Gadget", "Sprocket", "Doohickey"]
SYSTEM = ("You are FP&A. Decompose a revenue variance into volume and rate "
          "effects. Write & run pandas code and output the requested file.")


@register
class VarianceWaterfall:
    name = NAME
    mode = MODE
    checker = CHECKER

    def generate(self, seed, difficulty):
        rng = noise.new_rng(seed + 23)
        intensity = DIFFICULTY_INTENSITY[difficulty]
        n_seg = {"easy": 2, "med": 3, "hard": 4}[difficulty]
        segs = SEGMENTS[:n_seg]
        prods = PRODUCTS[: {"easy": 2, "med": 3, "hard": 4}[difficulty]]

        c2s_a, s2c_a = noise.name_variants(rng, segs, intensity * 0.8)
        price_cents = (difficulty == "hard")  # actuals price in cents at hard

        plan_rows, act_rows = [], []
        for seg in segs:
            for prod in prods:
                qp, pp = rng.randint(100, 1000), rng.randint(20, 200)
                plan_rows.append({"segment": seg, "product": prod, "qty": qp, "price": pp})
                qa = max(1, qp + rng.randint(-150, 150))
                pa = max(1, pp + rng.randint(-30, 30))
                # actuals: variant segment name; price possibly in cents
                if price_cents:
                    act_rows.append({"segment": c2s_a[seg], "product": prod,
                                     "qty": qa, "price_cents": pa * 100})
                else:
                    act_rows.append({"segment": c2s_a[seg], "product": prod,
                                     "qty": qa, "price": pa})

        # partial rows: drop a few products from one side
        plan_rows = noise.drop_rows(rng, plan_rows, intensity, frac=0.15)
        act_rows = noise.drop_rows(rng, act_rows, intensity, frac=0.15)

        files = {"plan.csv": rows_to_csv(plan_rows), "actuals.csv": rows_to_csv(act_rows)}
        inst = TaskInstance(
            family=NAME, difficulty=difficulty, seed=seed, system=SYSTEM,
            prompt=self._prompt(difficulty, price_cents), mode=MODE, files=files,
            checker=CHECKER,
            checker_cfg={"output_file": "bridge.csv", "key_cols": ["segment", "product"],
                         "num_cols": ["plan_rev", "act_rev", "variance",
                                      "volume_eff", "rate_eff"],
                         "num_tol": 1.0, "pass_threshold": 0.98},
            meta={"s2c": s2c_a, "price_cents": price_cents})
        inst.expected = self.reference_solution(inst)
        return inst

    def reference_solution(self, inst):
        m = inst.meta
        plan = pd.read_csv(io.StringIO(inst.files["plan.csv"]))
        act = pd.read_csv(io.StringIO(inst.files["actuals.csv"]))
        act["segment"] = act["segment"].map(lambda s: m["s2c"].get(s, s))
        if m["price_cents"]:
            act["price"] = act["price_cents"] / 100.0
        plan["plan_rev"] = plan["qty"] * plan["price"]
        act["act_rev"] = act["qty"] * act["price"]
        merged = pd.merge(plan, act, on=["segment", "product"], how="outer").fillna(0)
        merged["variance"] = merged["act_rev"] - merged["plan_rev"]
        merged["volume_eff"] = (merged["qty_y"] - merged["qty_x"]) * merged["price_x"]
        merged["rate_eff"] = merged["qty_y"] * (merged["price_y"] - merged["price_x"])
        out = merged[["segment", "product", "plan_rev", "act_rev",
                      "variance", "volume_eff", "rate_eff"]].round(2)
        return out.to_dict("records")

    def naive_solution(self, inst):
        # ignores name canonicalization -> keys won't match
        plan = pd.read_csv(io.StringIO(inst.files["plan.csv"]))
        act = pd.read_csv(io.StringIO(inst.files["actuals.csv"]))
        plan["plan_rev"] = plan["qty"] * plan["price"]
        act["act_rev"] = act["qty"] * act.get("price", act.get("price_cents", 0))
        m = pd.merge(plan, act, on=["segment", "product"], how="outer").fillna(0)
        m["variance"] = m["act_rev"] - m["plan_rev"]
        m["volume_eff"] = 0.0
        m["rate_eff"] = 0.0
        return m[["segment", "product", "plan_rev", "act_rev", "variance",
                  "volume_eff", "rate_eff"]].to_dict("records")

    def _prompt(self, d, price_cents):
        price_note = ("NOTE: actuals price is in CENTS in the 'price_cents' column; "
                      "convert to dollars.\n") if price_cents else ""
        return f"""Decompose the revenue variance between plan and actuals.

Files:
- plan.csv    : segment, product, qty, price
- actuals.csv : segment, product, qty, price{'  (or price_cents)' if price_cents else ''}

Rules:
- Segment names may be written DIFFERENTLY across the two files; canonicalize to
  the plan-side spelling before joining.
{price_note}- A product may appear in only one file; treat the missing side as 0.
- For each segment x product compute:
    plan_rev   = qty_p * price_p
    act_rev    = qty_a * price_a
    variance   = act_rev - plan_rev
    volume_eff = (qty_a - qty_p) * price_p
    rate_eff   = qty_a * (price_a - price_p)

Output bridge.csv with EXACTLY:
  segment, product, plan_rev, act_rev, variance, volume_eff, rate_eff
(Difficulty: {d}.)"""
