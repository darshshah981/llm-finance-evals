"""Per-instance runner.

Every instance is answered by BOTH models on the SAME generated inputs
(apples-to-apples; required for pairwise). Then graded. Presentation families
additionally run a pairwise comparison on the judgment layer.
"""
from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from gen.failure_taxonomy import classify_failure
from gen.grade import grade_instance
from gen.opencode_backend import CodexExecClient, OpencodeClient, codex_agentic, opencode_agentic, opencode_run
from gen.sandbox import solve_agentic


@dataclass
class InstResult:
    family: str
    difficulty: str
    seed: int
    checker: str
    mode: str
    attempt: int = 0
    # per-model factual grade
    grades: dict = field(default_factory=dict)        # provider -> {score, passed, detail}
    responses: dict = field(default_factory=dict)     # provider -> str (artifact or text)
    pairwise: Optional[dict] = None                   # {winner, reason} or {error}
    latencies: dict = field(default_factory=dict)     # provider -> ms
    errors: dict = field(default_factory=dict)
    traces: dict = field(default_factory=dict)        # provider -> trace path
    failures: dict = field(default_factory=dict)      # provider -> failure classification


def _solve(client, inst, trace_dir: str | Path | None = None):
    """Return (output_for_grading, latency_ms, error)."""
    start = time.perf_counter()
    try:
        # opencode-run providers: let opencode's agent execute agentic tasks itself
        if inst.mode == "agentic" and isinstance(client, OpencodeClient):
            artifact, err = opencode_agentic(client.provider.model, inst, trace_dir=trace_dir)
            latency = (time.perf_counter() - start) * 1000
            if err:
                return "", latency, err
            return artifact, latency, None
        if inst.mode == "agentic" and isinstance(client, CodexExecClient):
            artifact, err = codex_agentic(client.profile, inst, trace_dir=trace_dir)
            latency = (time.perf_counter() - start) * 1000
            if err:
                return "", latency, err
            return artifact, latency, None
        if inst.mode == "agentic":
            ar = solve_agentic(client, inst, trace_dir=trace_dir)
            latency = (time.perf_counter() - start) * 1000
            if ar.ok:
                return ar.artifact, latency, None
            return (ar.transcript[-1] if ar.transcript else ""), latency, ar.error
        # single-shot
        if isinstance(client, OpencodeClient):
            msg = ((inst.system or "").strip() + "\n\n" if inst.system else "") + inst.prompt
            if trace_dir:
                p = Path(trace_dir)
                p.mkdir(parents=True, exist_ok=True)
                (p / "prompt.txt").write_text(inst.prompt)
                (p / "system.txt").write_text(inst.system or "")
                run = opencode_run(client.provider.model, msg, capture=True)
                (p / "opencode_stdout.jsonl").write_text(run["stdout"])
                (p / "opencode_stderr.txt").write_text(run["stderr"])
                (p / "assistant_text.txt").write_text(run["text"])
                (p / "command.json").write_text(json.dumps({
                    "cmd": run["cmd"],
                    "returncode": run["returncode"],
                    "cwd": run["cwd"],
                    "project_dir": run["project_dir"],
                }, indent=2))
                if run["returncode"] != 0:
                    detail = (run["stderr"] or run["stdout"] or "").strip()
                    raise RuntimeError(f"opencode run failed with exit {run['returncode']}: {detail[:1000]}")
                resp = run["text"]
            else:
                resp = client.chat(inst.prompt, system=inst.system or None)
        else:
            resp = client.chat(inst.prompt, system=inst.system or None)
        latency = (time.perf_counter() - start) * 1000
        if trace_dir:
            p = Path(trace_dir)
            p.mkdir(parents=True, exist_ok=True)
            (p / "prompt.txt").write_text(inst.prompt)
            (p / "system.txt").write_text(inst.system or "")
            (p / "response.txt").write_text(resp)
        return resp, latency, None
    except Exception as e:
        latency = (time.perf_counter() - start) * 1000
        return "", latency, f"{type(e).__name__}: {e}"


def run_instances(instances, clients, judge=None, workers=4, progress=None,
                  trace_root: str | Path | None = None) -> list[InstResult]:
    results = [None] * len(instances)
    trace_root_path = Path(trace_root) if trace_root else None
    if trace_root_path:
        trace_root_path.mkdir(parents=True, exist_ok=True)

    def handle(idx, inst):
        inst_trace = _write_instance_trace(trace_root_path, idx, inst) if trace_root_path else None
        per_output, per_lat, per_err = {}, {}, {}
        for name, client in clients.items():
            provider_trace = inst_trace / _safe(name) if inst_trace else None
            out, lat, err = _solve(client, inst, trace_dir=provider_trace)
            per_output[name] = out
            per_lat[name] = lat
            per_err[name] = err
            if provider_trace:
                provider_trace.mkdir(parents=True, exist_ok=True)
                (provider_trace / "output_for_grading.txt").write_text(out or "")
                (provider_trace / "error.txt").write_text(err or "")
                (provider_trace / "latency_ms.txt").write_text(f"{lat:.3f}")

        grades = {}
        failures = {}
        for name in clients:
            if per_err[name]:
                grades[name] = {"score": 0.0, "passed": False, "detail": "", "error": per_err[name]}
            else:
                g = grade_instance(inst, per_output[name])
                grades[name] = {"score": g.score, "passed": g.passed, "detail": g.detail}
            failures[name] = classify_failure(inst, grades[name], per_err[name], per_output[name]).to_dict()
            if inst_trace:
                provider_trace = inst_trace / _safe(name)
                (provider_trace / "grade.json").write_text(json.dumps(grades[name], indent=2))
                (provider_trace / "failure.json").write_text(json.dumps(failures[name], indent=2))

        pairwise = None
        if inst.checker_cfg.get("also_pairwise") and judge is not None:
            names = list(clients)
            if len(names) >= 2:
                from gen.pairwise import pairwise_judge
                pairwise = pairwise_judge(judge, inst, per_output[names[0]], per_output[names[1]])
                if inst_trace:
                    (inst_trace / "pairwise.json").write_text(json.dumps(pairwise, indent=2))

        res = InstResult(
            family=inst.family, difficulty=inst.difficulty, seed=inst.seed,
            attempt=getattr(inst, "attempt", 0),
            checker=inst.checker, mode=inst.mode,
            grades=grades, responses=per_output, pairwise=pairwise,
            latencies=per_lat, errors=per_err,
            failures=failures,
            traces={name: str(inst_trace / _safe(name)) for name in clients} if inst_trace else {},
        )
        if progress is not None:
            progress(idx, res)
        return idx, res

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(handle, i, inst): i for i, inst in enumerate(instances)}
        for fut in as_completed(futures):
            idx, res = fut.result()
            results[idx] = res

    return results


def _safe(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("_") or "item"


def _write_instance_trace(trace_root: Path, idx: int, inst) -> Path:
    inst_dir = trace_root / f"{idx:04d}_{_safe(inst.family)}_{_safe(inst.difficulty)}_seed{inst.seed}"
    inst_dir.mkdir(parents=True, exist_ok=True)
    (inst_dir / "instance.json").write_text(json.dumps({
        "index": idx,
        "family": inst.family,
        "difficulty": inst.difficulty,
        "seed": inst.seed,
        "attempt": getattr(inst, "attempt", 0),
        "checker": inst.checker,
        "mode": inst.mode,
        "system": inst.system,
        "prompt": inst.prompt,
        "checker_cfg": inst.checker_cfg,
        "expected": inst.expected,
        "files": sorted((inst.files or {}).keys()),
    }, indent=2, default=str))
    input_dir = inst_dir / "input_files"
    input_dir.mkdir(exist_ok=True)
    for name, content in (inst.files or {}).items():
        (input_dir / name).write_text(content)
    return inst_dir
