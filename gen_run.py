#!/usr/bin/env python3
"""CLI for the generator-based (airtight) eval framework.

  selfcheck <family>   prove ground-truth consistency + grader discrimination
  sample    <family>   dump a generated instance (prompt, files, expected)
  run                  generate instances, run both providers, grade, report

Examples:
  gen_run.py selfcheck reconciliation --seeds 12
  gen_run.py sample reconciliation --tier hard --seed 3 --files
  gen_run.py run --seeds 4                       # full head-to-head
  gen_run.py run --family reconciliation consolidation --tiers hard --seeds 6
"""
from __future__ import annotations

import argparse
import io
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# auto-load a project .env (gitignored) so keys don't need to be exported
_env = Path(__file__).resolve().parent / ".env"
if _env.exists():
    for _line in _env.read_text().splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            import os as _os
            _os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))

import pandas as pd
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn
from rich.table import Table

from evaluator.providers import Client, load_judge, load_providers
from gen.base import all_families, autoload
from gen.comparators import compare_records
from gen.eval_os import RUN_PROFILES, build_manifest, manifest_markdown
from gen.grade import grade_instance
from gen.goldens import golden_manifest, golden_markdown
from gen.opencode_backend import CodexExecClient, OpencodeClient
from gen.runner import run_instances
from gen.statistics import reliability_markdown, summarize_reliability
from gen.task_cards import all_task_cards, cards_markdown, capability_map

console = Console()
autoload()


# --------------------------------------------------------------------------- #
# selfcheck (generic over checker types)
# --------------------------------------------------------------------------- #
def generic_bad(inst):
    if inst.checker == "records":
        return []
    if inst.checker == "numeric":
        return "ANSWER: 0"
    if inst.checker == "json_facts":
        return "{}"
    if inst.checker == "ambiguity_judgment":
        return "{}"
    return ""


def selfcheck(family_name, seeds, tiers):
    fam = all_families()[family_name]
    has_naive = hasattr(fam, "naive_solution")
    t = Table(title=f"selfcheck: {family_name} (checker={fam.checker})", show_lines=True)
    t.add_column("tier")
    t.add_column("seeds", justify="right")
    t.add_column("positive (solver==truth)", justify="right")
    t.add_column("naive mean score", justify="right")
    t.add_column("naive all <0.5", justify="right")

    for tier in tiers:
        pos = 0
        naive_scores = []
        detail = []
        for s in range(seeds):
            inst = fam.generate(s, tier)
            try:
                ref = fam.reference_solution(inst)
            except Exception as e:
                detail.append(f"seed {s}: reference_solution raised {type(e).__name__}: {e}")
                continue
            g_pos = grade_instance(inst, ref)
            naive = fam.naive_solution(inst) if has_naive else generic_bad(inst)
            g_neg = grade_instance(inst, naive)
            naive_scores.append(g_neg.score)
            if g_pos.score >= 0.999 and g_pos.passed:
                pos += 1
            else:
                detail.append(f"seed {s}: positive {g_pos.score:.3f} passed={g_pos.passed} ({g_pos.detail})")
        mean_naive = sum(naive_scores) / len(naive_scores) if naive_scores else 0.0
        require = (tier == "hard")
        naive_all_fail = (all(x < 0.5 for x in naive_scores) if require else None)
        t.add_row(tier, str(seeds), f"{pos}/{seeds}", f"{mean_naive:.2f}",
                  ("n/a" if naive_all_fail is None else str(naive_all_fail)))
        for d in detail[:5]:
            console.print(f"   [dim]{d}[/dim]")

    console.print(t)
    console.print(
        "\n[dim]positive 100%/tier => ground truth self-consistent. "
        "naive should fall easy->hard; at 'hard' naive must be <0.5 every seed.[/dim]")
    return 0


# --------------------------------------------------------------------------- #
# sample
# --------------------------------------------------------------------------- #
def sample(family_name, tier, seed, show_files):
    fam = all_families()[family_name]
    inst = fam.generate(seed, tier)
    console.print(Panel.fit(
        f"family={inst.family}  tier={inst.difficulty}  seed={inst.seed}  "
        f"mode={inst.mode}  checker={inst.checker}", border_style="cyan"))
    console.print(Panel(inst.prompt, title="PROMPT", border_style="yellow"))
    if show_files:
        for name, content in inst.files.items():
            console.print(Panel(content[:1200] + ("..." if len(content) > 1200 else ""),
                                title=f"FILE: {name}", border_style="magenta"))
    df = pd.DataFrame(inst.expected)
    console.print(Panel(df.to_string(index=False, max_rows=15),
                        title=f"EXPECTED ground truth ({len(inst.expected)} rows)", border_style="green"))
    return 0


def build_client(provider):
    """OpenAI SDK client, or an opencode-run client for providers whose base_url
    is the opencode sentinel."""
    if (provider.base_url or "").startswith("opencode"):
        return OpencodeClient(provider)
    if (provider.base_url or "").startswith("codex://"):
        return CodexExecClient(provider)
    return Client(provider)


def run_cmd(args):
    run_ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    providers = load_providers(args.providers)
    if args.provider:
        providers = {k: v for k, v in providers.items() if k in args.provider}
    fnames = args.family or list(all_families().keys())
    if args.attempts < 1:
        console.print("[red]--attempts must be at least 1.[/red]")
        return 2
    if not providers or not fnames:
        console.print("[red]No providers or families selected.[/red]")
        return 2

    # opencode-routed providers need no API key (auth handled by opencode itself)
    missing = [n for n, p in providers.items()
               if not ((p.base_url or "").startswith("opencode") or (p.base_url or "").startswith("codex://"))
               and not p.api_key]
    if missing:
        console.print(f"[red]Missing API keys for: {', '.join(missing)}. "
                      "Set the env vars in config/providers.yaml.[/red]")
        return 1

    clients = {n: build_client(p) for n, p in providers.items()}
    judge = None
    if not args.no_pairwise:
        judge = Client(load_judge(args.providers))
        if not judge.ready:
            console.print("[yellow]Judge key not set; pairwise disabled.[/yellow]")
            judge = None

    # generate instances
    instances = []
    for fn in fnames:
        fam = all_families()[fn]
        for tier in args.tiers:
            for s in range(args.seeds):
                for attempt in range(args.attempts):
                    inst = fam.generate(s, tier)
                    inst.attempt = attempt
                    instances.append(inst)

    console.print(Panel.fit(
        f"[bold]Generator-based head-to-head[/bold]\n"
        f"providers: {list(clients)}   families: {fnames}\n"
        f"profile: {args.profile}   tiers: {args.tiers}   seeds/family/tier: {args.seeds}   "
        f"attempts/seed: {args.attempts}   "
        f"-> {len(instances)} instances x {len(clients)} models",
        border_style="cyan"))

    def cb(idx, res):
        names = list(clients)
        a = res.grades.get(names[0], {})
        b = res.grades.get(names[1], {}) if len(names) > 1 else {}
        pw = res.pairwise["winner"] if res.pairwise and "winner" in res.pairwise else "-"
        console.log(f"{res.family:20} {res.difficulty:4} chk={res.checker:9} "
                    f"A={a.get('score', 0):.2f} B={b.get('score', 0):.2f} pw={pw}")

    trace_root = None
    if args.trace:
        trace_root = Path(args.trace_dir) if args.trace_dir else Path(args.out) / "traces" / f"{args.label}-{run_ts}"
        trace_root.mkdir(parents=True, exist_ok=True)
        console.print(f"[cyan]Tracing enabled:[/cyan] {trace_root}")

    results = run_instances(instances, clients, judge=judge,
                            workers=args.workers, progress=cb,
                            trace_root=trace_root)
    summarize_and_report(results, list(clients), args.out, args.label,
                         run_ts=run_ts, trace_root=trace_root,
                         profile_name=args.profile, attempts=args.attempts)
    return 0


def summarize_and_report(results, providers, out_dir, label, run_ts=None, trace_root=None,
                         profile_name="pilot", attempts=1):
    n = len(results) or 1
    agg = {p: {"pass": 0, "score": 0.0, "lat": 0.0, "n": 0} for p in providers}
    by_fam = defaultdict(lambda: {p: {"pass": 0, "n": 0} for p in providers})
    by_tier = defaultdict(lambda: {p: {"pass": 0, "n": 0} for p in providers})
    wins = {p: 0 for p in providers}
    ties = 0

    pairwise_map = {"A": providers[0], "B": providers[1]} if len(providers) >= 2 else {}

    for r in results:
        for p in providers:
            g = r.grades.get(p, {})
            if g:
                agg[p]["n"] += 1
                agg[p]["pass"] += int(g.get("passed", False))
                agg[p]["score"] += g.get("score", 0.0)
                agg[p]["lat"] += r.latencies.get(p, 0.0)
                by_fam[r.family][p]["n"] += 1
                by_fam[r.family][p]["pass"] += int(g.get("passed", False))
                by_tier[r.difficulty][p]["n"] += 1
                by_tier[r.difficulty][p]["pass"] += int(g.get("passed", False))
        if r.pairwise and "winner" in r.pairwise:
            w = r.pairwise["winner"]
            if w in pairwise_map:
                wins[pairwise_map[w]] += 1
            elif w in wins:
                wins[w] += 1
            else:
                ties += 1

    def pct(x, d):
        return f"{100 * x / d:.0f}%" if d else "-"

    # console report
    t = Table(title="Overall (factual)", show_lines=True)
    t.add_column("Provider")
    t.add_column("Pass%", justify="right")
    t.add_column("Avg Score", justify="right")
    t.add_column("Avg Latency", justify="right")
    t.add_column("Pairwise Wins", justify="right")
    for p in providers:
        a = agg[p]
        t.add_row(p, pct(a["pass"], a["n"]), f"{a['score'] / max(a['n'], 1):.2f}",
                  f"{a['lat'] / max(a['n'], 1):.0f}ms", f"{wins[p]} (+{ties} tie)")
    console.print(t)

    t = Table(title="Pass % by family", show_lines=True)
    t.add_column("Family")
    for p in providers:
        t.add_column(p, justify="right")
    for fam, pm in by_fam.items():
        row = [fam]
        for p in providers:
            row.append(pct(pm[p]["pass"], pm[p]["n"]))
        t.add_row(*row)
    console.print(t)

    t = Table(title="Pass % by tier (difficulty curve)", show_lines=True)
    t.add_column("Tier")
    for p in providers:
        t.add_column(p, justify="right")
    for tier in ["easy", "med", "hard"]:
        if tier in by_tier:
            row = [tier] + [pct(by_tier[tier][p]["pass"], by_tier[tier][p]["n"]) for p in providers]
            t.add_row(*row)
    console.print(t)
    reliability = summarize_reliability(results, providers)

    # write JSON + MD
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    ts = run_ts or datetime.now().strftime("%Y%m%d-%H%M%S")
    base = out / f"{label}-{ts}"
    payload = {
        "summary": {
            "profile": profile_name,
            "attempts": attempts,
            "overall": {p: {**agg[p], "wins": wins[p], "ties": ties} for p in providers},
            "by_family": {k: dict(v) for k, v in by_fam.items()},
            "by_tier": {k: dict(v) for k, v in by_tier.items()},
            "trace_root": str(trace_root) if trace_root else None,
            "reliability": reliability,
            "capability_map": capability_map(),
        },
        "results": [
            {"family": r.family, "difficulty": r.difficulty, "seed": r.seed,
             "attempt": r.attempt,
             "checker": r.checker, "grades": r.grades,
             "pairwise": r.pairwise, "latencies": r.latencies,
             "errors": r.errors, "failures": r.failures, "traces": r.traces}
            for r in results
        ],
    }
    base.with_suffix(".json").write_text(json.dumps(payload, indent=2, default=str))

    lines = [f"# Gen-run report — {label}", "", f"_{ts}_", "",
             "## Overall", "",
             "| Provider | Pass % | Avg Score | Pairwise Wins |",
             "|---|---:|---:|---:|"]
    for p in providers:
        a = agg[p]
        lines.append(f"| {p} | {pct(a['pass'], a['n'])} | {a['score']/max(a['n'],1):.2f} | {wins[p]} (+{ties} tie) |")
    lines.extend([""] + reliability_markdown(reliability))
    base.with_suffix(".md").write_text("\n".join(lines) + "\n")
    console.print(f"\n[cyan]Reports:[/cyan] {base}.json / {base}.md")


def write_json_and_md(out_base, payload, markdown):
    base = Path(out_base)
    base.parent.mkdir(parents=True, exist_ok=True)
    base.with_suffix(".json").write_text(json.dumps(payload, indent=2, default=str))
    base.with_suffix(".md").write_text(markdown)
    console.print(f"[cyan]Wrote:[/cyan] {base}.json / {base}.md")
    return 0


def cards_cmd(args):
    cards = {name: card.to_dict() for name, card in sorted(all_task_cards().items())}
    payload = {"task_cards": cards, "capability_map": capability_map()}
    return write_json_and_md(args.out, payload, cards_markdown())


def goldens_cmd(args):
    manifest = golden_manifest()
    return write_json_and_md(args.out, manifest, golden_markdown(manifest))


def manifest_cmd(args):
    manifest = build_manifest(args.profile)
    return write_json_and_md(args.out, manifest, manifest_markdown(manifest))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sc = sub.add_parser("selfcheck")
    sc.add_argument("family")
    sc.add_argument("--seeds", type=int, default=10)
    sc.add_argument("--tiers", nargs="*", default=["easy", "med", "hard"])

    sm = sub.add_parser("sample")
    sm.add_argument("family")
    sm.add_argument("--tier", default="med")
    sm.add_argument("--seed", type=int, default=1)
    sm.add_argument("--files", action="store_true")

    rn = sub.add_parser("run", help="run families across providers and report")
    rn.add_argument("--providers", default=str(Path(__file__).resolve().parent / "config" / "providers.yaml"))
    rn.add_argument("--family", nargs="*", help="filter families")
    rn.add_argument("--tiers", nargs="*", default=["easy", "med", "hard"])
    rn.add_argument("--seeds", type=int, default=4, help="instances per family per tier")
    rn.add_argument("--provider", nargs="*", help="filter providers")
    rn.add_argument("--workers", type=int, default=4)
    rn.add_argument("--out", default=str(Path(__file__).resolve().parent / "results"))
    rn.add_argument("--label", default="gen-run")
    rn.add_argument("--profile", choices=sorted(RUN_PROFILES), default="pilot")
    rn.add_argument("--attempts", type=int, default=1, help="repeat each generated seed to measure reliability")
    rn.add_argument("--no-pairwise", action="store_true")
    rn.add_argument("--trace", action="store_true", help="capture prompts, inputs, raw outputs, artifacts, errors, and workdirs")
    rn.add_argument("--trace-dir", help="directory for trace artifacts; defaults to results/traces/<label>-<timestamp>")

    cards = sub.add_parser("cards", help="write task cards and capability map")
    cards.add_argument("--out", default=str(Path(__file__).resolve().parent / "results" / "eval-cards"))

    goldens = sub.add_parser("goldens", help="write golden-case manifest")
    goldens.add_argument("--out", default=str(Path(__file__).resolve().parent / "results" / "golden-cases"))

    manifest = sub.add_parser("manifest", help="write eval operating-system manifest")
    manifest.add_argument("--profile", choices=sorted(RUN_PROFILES), default="pilot")
    manifest.add_argument("--out", default=str(Path(__file__).resolve().parent / "results" / "eval-operating-system"))

    args = ap.parse_args(argv)
    if args.cmd == "selfcheck":
        return selfcheck(args.family, args.seeds, args.tiers)
    if args.cmd == "sample":
        return sample(args.family, args.tier, args.seed, args.files)
    if args.cmd == "run":
        return run_cmd(args)
    if args.cmd == "cards":
        return cards_cmd(args)
    if args.cmd == "goldens":
        return goldens_cmd(args)
    if args.cmd == "manifest":
        return manifest_cmd(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
