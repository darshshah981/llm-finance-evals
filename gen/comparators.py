"""Artifact comparison graders.

These compare a model's output artifact to the generator's exact ground truth.
Forgiving on presentation (column order/names, row order, extra columns),
honest on substance (the right keys must be present with the right numbers).

For Stage 1 these operate on parsed row-lists. Stage 2 adds the layer that
reads the model's actual CSV/DataFrame/JSON output from the sandbox.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class Grade:
    score: float
    passed: bool
    detail: str = ""


def _norm_col(c: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(c).lower())


def _norm_val(v):
    if v is None:
        return ""
    s = str(v).strip().lower()
    return s


def _to_float(v) -> float | None:
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "").replace("$", "")
    s = re.sub(r"[^0-9.\-()]", "", s)
    if s in ("", "n/a", "nan"):
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    try:
        f = float(s)
    except ValueError:
        return None
    return -f if neg else f


def compare_records(expected: list[dict], got: list[dict],
                    key_cols: list[str], num_cols: list[str],
                    num_tol: float = 1.0, pass_threshold: float = 0.98) -> Grade:
    """Compare two record-sets keyed by `key_cols`. Numeric columns compared
    within `num_tol`; everything else by normalized equality.

    Score = fraction of expected rows that match on keys AND all compared cols.
    """
    exp_idx = _index_rows(expected, key_cols)
    got_idx = _index_rows(got, key_cols)

    matched, missing, wrong = 0, [], []
    # build a normalized column-name lookup once per side
    exp_cols = {c: _norm_col(c) for c in (expected[0].keys() if expected else [])}
    got_cols = {c: _norm_col(c) for c in (got[0].keys() if got else [])}

    for k, er in exp_idx.items():
        if k not in got_idx:
            missing.append(k)
            continue
        gr = got_idx[k]
        ok = True
        diffs = []
        for nc in num_cols:
            ev = _col(er, _norm_col(nc))
            gv = _col(gr, _norm_col(nc))
            ef, gf = _to_float(ev), _to_float(gv)
            if ef is None or gf is None or abs(ef - gf) > num_tol:
                ok = False
                diffs.append(f"{nc}: exp {ev} got {gv}")
        if ok:
            matched += 1
        else:
            wrong.append((k, "; ".join(diffs[:3])))

    total = len(exp_idx) or 1
    score = matched / total
    detail = []
    if missing:
        detail.append(f"missing {len(missing)} keys, e.g. {missing[:3]}")
    if wrong:
        detail.append(f"{len(wrong)} mismatched, e.g. {wrong[:3]}")
    return Grade(score, score >= pass_threshold, "; ".join(detail) or f"{matched}/{total} matched")


def _col(row: dict, norm_name: str):
    """Fetch a value from a row by normalized column name."""
    for k, v in row.items():
        if _norm_col(k) == norm_name:
            return v
    return None


def _index_rows(rows: list[dict], key_cols: list[str]) -> dict:
    """Index rows by the tuple of normalized key-column values."""
    idx = {}
    for r in rows:
        key = tuple(_norm_val(_col(r, _norm_col(k))) for k in key_cols)
        # if duplicate keys, aggregate numerics by sum, keep first non-numeric
        if key in idx:
            idx[key] = _merge(idx[key], r)
        else:
            idx[key] = r
    return idx


def _merge(a: dict, b: dict) -> dict:
    out = dict(a)
    for k, v in b.items():
        fa, fb = _to_float(v), _to_float(out.get(k))
        if fa is not None and fb is not None:
            out[k] = fa + fb
    return out
