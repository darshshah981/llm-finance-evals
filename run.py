#!/usr/bin/env python3
"""Run finance-focused LLM evals across GLM-5.2 and MiniMax-M3.

Examples
--------
  # run everything (needs ZHIPUAI_API_KEY, MINIMAX_API_KEY, OPENAI_API_KEY)
  ./run.py

  # just the coding + reasoning categories, against glm only
  ./run.py --category coding reasoning --provider glm-5.2

  # dry-run: print prompts without calling any API
  ./run.py --dry-run

  # grade rubric evals with a specific judge instead of config default
  ./run.py --judge-provider glm-5.2
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

from evaluator.evals import load_evals
from evaluator.providers import Client, load_judge, load_providers
from evaluator.report import print_console, summarize, write_reports
from evaluator.runner import RunConfig, run_evals

HERE = Path(__file__).resolve().parent
console = Console()


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--providers", default=str(HERE / "config" / "providers.yaml"))
    ap.add_argument("--evals", default=str(HERE / "config" / "evals"))
    ap.add_argument("--out", default=str(HERE / "results"))
    ap.add_argument("--label", default="run")
    ap.add_argument("--category", nargs="*", help="filter to these categories")
    ap.add_argument("--provider", nargs="*", help="filter to these providers")
    ap.add_argument("--eval-id", nargs="*", help="filter to these eval ids")
    ap.add_argument("--tag", nargs="*", help="filter to evals with these tags")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--temperature", type=float, default=None)
    ap.add_argument("--max-tokens", type=int, default=None)
    ap.add_argument("--judge-provider", default=None, help="use this provider as judge")
    ap.add_argument("--skip-judge", action="store_true", help="don't call the judge (rubric evals scored 0)")
    ap.add_argument("--dry-run", action="store_true", help="print the plan + sample prompts, call no APIs")
    ap.add_argument("--show-responses", action="store_true", help="print each response in the console")
    return ap.parse_args(argv)


def filter_evals(evals, args):
    out = evals
    if args.category:
        out = [e for e in out if e.category in args.category]
    if args.eval_id:
        out = [e for e in out if e.id in args.eval_id]
    if args.tag:
        out = [e for e in out if any(t in e.tags for t in args.tag)]
    return out


def main(argv=None) -> int:
    args = parse_args(argv)
    providers = load_providers(args.providers)
    if args.provider:
        providers = {k: v for k, v in providers.items() if k in args.provider}

    evals = filter_evals(load_evals(args.evals), args)

    console.print(Panel.fit(
        f"[bold]GLM-5.2 vs MiniMax-M3 finance eval harness[/bold]\n"
        f"providers: {list(providers) or '[none]'}\n"
        f"evals: {len(evals)}  categories: {sorted({e.category for e in evals})}",
        border_style="cyan",
    ))

    if not providers or not evals:
        console.print("[red]No providers or evals selected. Check filters / config.[/red]")
        return 2

    if args.dry_run:
        for ev in evals[:5]:
            console.print(Panel(ev.prompt[:600] + ("..." if len(ev.prompt) > 600 else ""),
                                title=f"{ev.category}/{ev.id}  [grade={ev.grading.get('type')}]",
                                border_style="yellow"))
        console.print(f"\n[dim]Dry run: {len(evals)} evals, {len(providers)} providers. "
                      f"No API calls made.[/dim]")
        return 0

    needs_judge = any((e.grading or {}).get("type", "rubric") == "rubric" for e in evals)
    missing = [name for name, p in providers.items() if not p.api_key]
    if missing:
        console.print(
            f"[red]Missing API keys for: {', '.join(missing)}. "
            "Set the env vars listed in config/providers.yaml and rerun.[/red]"
        )
        return 1
    judge = None
    if needs_judge and not args.skip_judge:
        if args.judge_provider:
            judge = Client(providers[args.judge_provider])
            judge_env = providers[args.judge_provider].name
        else:
            jp = load_judge(args.providers)
            judge = Client(jp)
            judge_env = jp.name
        if not judge.ready:
            console.print(f"[yellow]Warning: judge API key is not set; rubric evals will "
                          f"fail. Set the judge key env var in config/providers.yaml "
                          f"or pass --judge-provider.[/yellow]")

    cfg = RunConfig(
        max_workers=args.workers,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        skip_judge=args.skip_judge,
    )

    total = len(providers) * len(evals)
    done = [0]
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
                  BarColumn(), TextColumn("{task.completed}/{task.total}"),
                  console=console) as prog:
        task = prog.add_task("running evals...", total=total)
        def cb(res):
            done[0] += 1
            mark = "[green]pass[/green]" if res.passed else "[red]FAIL[/red]"
            if res.error:
                mark = f"[red]ERR[/red]"
            prog.console.log(f"{res.provider:12} {res.category:14} {res.eval_id:22} "
                             f"{res.grading_type:11} {mark}  {res.score:.2f}  "
                             f"{res.latency_ms:7.0f}ms  {res.error or res.detail[:80]}")
            if args.show_responses and not res.error:
                prog.console.print(Panel(res.response[:1500], title=f"{res.provider}/{res.eval_id}",
                                         border_style="dim"))
            prog.advance(task)
        results = run_evals(providers, evals, cfg, judge=judge, progress=cb)

    summary = summarize(results)
    print_console(summary, results, console)
    md, js = write_reports(summary, results, args.out, args.label)
    console.print(f"\n[cyan]Reports written:[/cyan]\n  {md}\n  {js}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
