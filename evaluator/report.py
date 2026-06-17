"""Aggregate results into summary tables + write JSON/Markdown reports."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from rich.console import Console
from rich.table import Table

from .runner import Result


def summarize(results: list[Result]) -> dict:
    by_provider = defaultdict(lambda: {"n": 0, "pass": 0, "score": 0.0, "lat": 0.0, "err": 0})
    by_provider_cat = defaultdict(lambda: defaultdict(lambda: {"n": 0, "pass": 0, "score": 0.0}))
    by_eval = defaultdict(dict)

    for r in results:
        b = by_provider[r.provider]
        b["n"] += 1
        b["pass"] += int(r.passed)
        b["score"] += r.score
        b["lat"] += r.latency_ms
        if r.error:
            b["err"] += 1

        bc = by_provider_cat[r.category][r.provider]
        bc["n"] += 1
        bc["pass"] += int(r.passed)
        bc["score"] += r.score

        by_eval[r.eval_id][r.provider] = {
            "score": r.score,
            "passed": r.passed,
            "latency_ms": round(r.latency_ms, 0),
            "error": r.error,
        }

    providers = list(by_provider)
    summary = {
        "providers": providers,
        "overall": {
            p: {
                "pass_rate": by_provider[p]["pass"] / by_provider[p]["n"],
                "avg_score": by_provider[p]["score"] / by_provider[p]["n"],
                "avg_latency_ms": by_provider[p]["lat"] / by_provider[p]["n"],
                "errors": by_provider[p]["err"],
                "n": by_provider[p]["n"],
            }
            for p in providers
        },
        "by_category": {
            cat: {
                p: {
                    "pass_rate": d["pass"] / d["n"],
                    "avg_score": d["score"] / d["n"],
                    "n": d["n"],
                }
                for p, d in pmap.items()
            }
            for cat, pmap in by_provider_cat.items()
        },
        "by_eval": by_eval,
    }
    return summary


def _pct(x: float) -> str:
    return f"{x * 100:5.1f}%"


def print_console(summary: dict, results: list[Result], console: Console):
    providers = summary["providers"]

    # overall table
    t = Table(title="Overall", show_lines=True)
    t.add_column("Provider")
    t.add_column("Pass%", justify="right")
    t.add_column("Avg Score", justify="right")
    t.add_column("Avg Latency", justify="right")
    t.add_column("Errors", justify="right")
    for p in providers:
        o = summary["overall"][p]
        t.add_row(
            p,
            _pct(o["pass_rate"]),
            f"{o['avg_score']:.2f}",
            f"{o['avg_latency_ms']:.0f} ms",
            str(o["errors"]),
        )
    console.print(t)

    # per-category table
    t = Table(title="By Category (pass %)", show_lines=True)
    t.add_column("Category")
    for p in providers:
        t.add_column(p, justify="right")
    for cat, pmap in summary["by_category"].items():
        row = [cat]
        for p in providers:
            if p in pmap:
                d = pmap[p]
                row.append(f"{_pct(d['pass_rate'])}  ({d['avg_score']:.2f})")
            else:
                row.append("-")
        t.add_row(*row)
    console.print(t)

    # head-to-head per eval
    t = Table(title="Head-to-Head by Eval", show_lines=True)
    t.add_column("Eval")
    t.add_column("Category")
    for p in providers:
        t.add_column(f"{p}\nscore/lat", justify="right")
    for eval_id, pmap in summary["by_eval"].items():
        cat = next((r.category for r in results if r.eval_id == eval_id), "")
        row = [eval_id, cat]
        for p in providers:
            cell = pmap.get(p)
            if cell:
                mark = "pass" if cell["passed"] else "FAIL"
                row.append(f"{cell['score']:.2f} {mark} [{cell['latency_ms']:.0f}ms]")
            else:
                row.append("-")
        t.add_row(*row)
    console.print(t)


def write_reports(summary: dict, results: list[Result], out_dir: str, label: str):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    base = out / f"{label}-{ts}"

    (base.with_suffix(".json")).write_text(
        json.dumps(
            {"summary": summary, "results": [r.__dict__ for r in results]},
            indent=2,
        )
    )

    # markdown
    providers = summary["providers"]
    lines = [
        f"# Eval Report — {label}",
        "",
        f"_Generated {ts}_",
        "",
        "## Overall",
        "",
        "| Provider | Pass % | Avg Score | Avg Latency (ms) | Errors |",
        "|---|---:|---:|---:|---:|",
    ]
    for p in providers:
        o = summary["overall"][p]
        lines.append(
            f"| {p} | {_pct(o['pass_rate'])} | {o['avg_score']:.2f} | "
            f"{o['avg_latency_ms']:.0f} | {o['errors']} |"
        )
    lines += ["", "## By Category", "", "| Category | " + " | ".join(providers) + " |",
              "|---|" + "|".join(["---:"] * len(providers)) + "|"]
    for cat, pmap in summary["by_category"].items():
        cells = [f"{_pct(pmap[p]['pass_rate'])} ({pmap[p]['avg_score']:.2f})" if p in pmap else "-" for p in providers]
        lines.append(f"| {cat} | " + " | ".join(cells) + " |")
    base.with_suffix(".md").write_text("\n".join(lines) + "\n")

    return base.with_suffix(".md"), base.with_suffix(".json")
