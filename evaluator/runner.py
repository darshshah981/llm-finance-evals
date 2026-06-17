"""Run a set of evals across providers and collect graded results."""
from __future__ import annotations

import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, asdict
from typing import Optional

from .evals import Eval
from .grading import Grade, grade
from .providers import Client, Provider


@dataclass
class Result:
    provider: str
    eval_id: str
    category: str
    grading_type: str
    response: str
    score: float
    passed: bool
    detail: str
    latency_ms: float
    error: Optional[str] = None


@dataclass
class RunConfig:
    max_workers: int = 4
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    skip_judge: bool = False


def _needs_judge(evals: list[Eval]) -> bool:
    return any((e.grading or {}).get("type", "rubric") == "rubric" for e in evals)


def run_evals(
    providers: dict[str, Provider],
    evals: list[Eval],
    cfg: RunConfig,
    judge: Optional[Client] = None,
    progress=None,
) -> list[Result]:
    """Execute every (provider, eval) pair and grade the responses."""
    clients = {name: Client(p) for name, p in providers.items()}

    # sanity-check API keys
    missing = [name for name, c in clients.items() if not c.ready]
    if missing:
        raise RuntimeError(
            "Missing API keys for providers: "
            + ", ".join(missing)
            + ". Set the referenced env vars (see config/providers.yaml)."
        )

    if _needs_judge(evals) and not cfg.skip_judge and judge is None:
        raise RuntimeError("Rubric evals require a judge but none was provided.")
    judge_client = None if cfg.skip_judge else judge

    tasks = [(name, ev) for name in providers for ev in evals]
    results: list[Result] = []
    task_queue = {f"{name}::{ev.id}": (name, ev) for name, ev in tasks}

    with ThreadPoolExecutor(max_workers=cfg.max_workers) as pool:
        futures = {
            pool.submit(_one, clients[name], ev, cfg, judge_client): f"{name}::{ev.id}"
            for name, ev in tasks
        }
        for fut in as_completed(futures):
            key = futures[fut]
            try:
                res = fut.result()
            except Exception as e:  # never let one task kill the run
                name, ev = task_queue[key]
                res = Result(
                    provider=name,
                    eval_id=ev.id,
                    category=ev.category,
                    grading_type=(ev.grading or {}).get("type", "rubric"),
                    response="",
                    score=0.0,
                    passed=False,
                    detail="",
                    latency_ms=0.0,
                    error=f"{type(e).__name__}: {e}",
                )
            results.append(res)
            if progress is not None:
                progress(res)
    return results


def _one(client: Client, ev: Eval, cfg: RunConfig, judge: Optional[Client]) -> Result:
    start = time.perf_counter()
    error = None
    resp = ""
    try:
        resp = client.chat(
            ev.prompt,
            system=ev.system or None,
            temperature=cfg.temperature if cfg.temperature is not None else None,
            max_tokens=cfg.max_tokens if cfg.max_tokens is not None else None,
        )
    except Exception as e:
        error = f"{type(e).__name__}: {e}"
    latency_ms = (time.perf_counter() - start) * 1000.0

    if error:
        return Result(
            provider=client.provider.name,
            eval_id=ev.id,
            category=ev.category,
            grading_type=(ev.grading or {}).get("type", "rubric"),
            response="",
            score=0.0,
            passed=False,
            detail="",
            latency_ms=latency_ms,
            error=error,
        )

    g: Grade = grade(ev, resp, judge=judge)
    return Result(
        provider=client.provider.name,
        eval_id=ev.id,
        category=ev.category,
        grading_type=(ev.grading or {}).get("type", "rubric"),
        response=resp,
        score=g.score,
        passed=g.passed,
        detail=g.detail,
        latency_ms=latency_ms,
    )


def results_to_dict(results: list[Result]) -> list[dict]:
    return [asdict(r) for r in results]
