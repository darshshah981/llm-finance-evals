"""Messiness injection library.

Every helper takes an `intensity` in [0,1] (sourced from the difficulty tier)
and returns BOTH the mangled artifact AND the bookkeeping the family needs to
recover exact ground truth. That invariant is what makes synthetic evals
airtight: the generator always knows the true answer despite the noise.

Five noise types, matching the messiness profile we agreed on:
  1. cross-system key/name mismatches   -> name_variants()
  2. multi-currency / multi-period      -> currency_rates()
  3. bad formats / free-text numerics   -> mangle_amount()
  4. duplicate or partial rows          -> duplicate_rows()
  5. inconsistent units/scales          -> unit_factors()
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Iterable

import numpy as np


# --------------------------------------------------------------------------- #
# 1. cross-system name mismatches
# --------------------------------------------------------------------------- #
def make_variant(rng: random.Random, label: str, intensity: float) -> str:
    """Surface a label differently (acronym / lower / title / suffix-drop)."""
    if rng.random() > intensity:
        return label
    style = rng.choice(["acronym", "lower", "title", "suffix_drop"])
    base = label.replace("&", "n")
    if style == "acronym":
        parts = [p for p in base.replace("-", " ").split() if p]
        return "".join(p[0] for p in parts).upper()
    if style == "lower":
        return label.lower()
    if style == "title":
        parts = label.replace("-", " ").split()
        return " ".join(p.capitalize() for p in parts)
    return label.split("-")[0]


def name_variants(rng: random.Random, canonical: Iterable[str], intensity: float):
    """Build a surface->canonical map. At intensity 0 every surface == canonical.
    Returns (canonical_to_surface, surface_to_canonical)."""
    c2s, s2c = {}, {}
    for c in canonical:
        s = make_variant(rng, c, intensity)
        # guarantee uniqueness of surface strings so the inverse is well-defined
        base, i = s, 1
        while s in s2c and s2c[s] != c:
            i += 1
            s = f"{base}{i}"
        c2s[c] = s
        s2c[s] = c
    return c2s, s2c


# --------------------------------------------------------------------------- #
# 5. inconsistent units / scales
# --------------------------------------------------------------------------- #
_UNITS = [(1.0, "$"), (1_000.0, "$'000"), (1_000_000.0, "$M")]


def unit_factors(rng: random.Random, intensity: float) -> dict:
    """Return {'gl': (factor, label), 'plan': (factor, label)}.
    Low intensity => both actuals; high => tables in different scales."""
    if rng.random() > intensity:
        f = _UNITS[0]
        return {"gl": f, "plan": f}
    return {"gl": rng.choice(_UNITS), "plan": rng.choice(_UNITS)}


# --------------------------------------------------------------------------- #
# 2. multi-currency
# --------------------------------------------------------------------------- #
_CURRENCIES = ["USD", "EUR", "GBP", "JPY", "CAD"]


def currency_rates(rng: random.Random, entities: Iterable[str], intensity: float,
                   period: str) -> dict:
    """Assign each entity a local currency + rate to USD. Returns:
    {'map': {entity: ccy}, 'end': {ccy: rate}, 'avg': {ccy: rate}}.
    USD always 1.0. At intensity 0 everything is USD."""
    if rng.random() > intensity:
        return {"map": {e: "USD" for e in entities}, "end": {"USD": 1.0}, "avg": {"USD": 1.0}}
    ccys = set()
    emap = {}
    for e in entities:
        c = "USD" if rng.random() < 0.4 else rng.choice([c for c in _CURRENCIES if c != "USD"])
        emap[e] = c
        ccys.add(c)
    ccys.add("USD")
    end = {c: (1.0 if c == "USD" else round(1.0 / rng.uniform(0.8, 1.5), 4)) for c in ccys}
    avg = {c: (1.0 if c == "USD" else round(1.0 / rng.uniform(0.8, 1.5), 4)) for c in ccys}
    return {"map": emap, "end": end, "avg": avg, "period": period}


# --------------------------------------------------------------------------- #
# 3. bad formats / free-text numerics
# --------------------------------------------------------------------------- #
def mangle_amount(rng: random.Random, value: float, intensity: float) -> str | float:
    """Occasionally render a number as a free-text string ('1.2M', '(500)',
    'n/a'). Ground truth always keeps the raw float in meta, so this only
    affects what the model sees."""
    if rng.random() > intensity:
        return value
    style = rng.choice(["M_suffix", "K_suffix", "paren_neg", "na"])
    if style == "M_suffix":
        return f"{round(value / 1_000_000, 3)}M" if value else "0"
    if style == "K_suffix":
        return f"{round(value / 1_000, 1)}K"
    if style == "paren_neg" and value < 0:
        return f"({abs(round(value))})"
    return "n/a"


# --------------------------------------------------------------------------- #
# 4. duplicate / partial rows
# --------------------------------------------------------------------------- #
def duplicate_rows(rng: random.Random, rows: list[dict], intensity: float,
                   key_fields: list[str] | None = None) -> list[dict]:
    """Add verbatim duplicate copies of some rows. Because the reference
    solution aggregates each table with a groupby-sum, duplicates simply inflate
    that key's total on the appropriate side -- which is exactly the ground
    truth the model must recover. No splitting needed."""
    if rng.random() > intensity or not rows:
        return list(rows)
    out = list(rows)
    n_dup = max(1, int(len(rows) * rng.uniform(0.1, 0.3)))
    for _ in range(n_dup):
        out.append(dict(rng.choice(rows)))
    return out


def drop_rows(rng: random.Random, rows: list[dict], intensity: float, frac: float = 0.1) -> list[dict]:
    """Drop a fraction of rows (creates keys present in only one source)."""
    if rng.random() > intensity or not rows:
        return list(rows)
    n = max(1, int(len(rows) * frac))
    keep = set(rng.sample(range(len(rows)), max(0, len(rows) - n)))
    return [r for i, r in enumerate(rows) if i in keep]


def new_rng(seed: int) -> random.Random:
    return random.Random(seed)


def rows_to_csv(rows: list[dict]) -> str:
    import csv as _csv
    import io as _io
    if not rows:
        return ""
    buf = _io.StringIO()
    w = _csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return buf.getvalue()
