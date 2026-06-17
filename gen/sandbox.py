"""Agentic sandbox: execute model-written Python against an instance's files.

Flow per instance:
  1. stage inst.files into a fresh temp workdir
  2. ask the model for code (system prompt tells it to write & run pandas and
     write the required output artifact)
  3. run its code in a subprocess (timeout, no shell)
  4. if it produced the output artifact -> done; else feed the error back and
     retry, up to max_turns

Security note: this runs untrusted model output as local code. It is NOT
network-isolated and only gets a CPU timeout. That's acceptable here because all
inputs are synthesized by us; do not point it at untrusted models/data without
hardening (container, seccomp, network egress block).
"""
from __future__ import annotations

import os
import re
import json
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class AgenticResult:
    ok: bool
    artifact: str | None = None        # contents of the output file the model wrote
    transcript: list[str] = field(default_factory=list)
    error: str | None = None
    turns_used: int = 0


def extract_code(text: str) -> str:
    blocks = re.findall(r"```(?:[Pp]ython)?\n?(.*?)```", text, flags=re.DOTALL)
    if blocks:
        return blocks[-1].strip()
    return text.strip()


def run_python(code: str, workdir: str, timeout: float = 30) -> tuple[int, str, str]:
    script = Path(workdir) / "_solution.py"
    script.write_text(code)
    try:
        proc = subprocess.run(
            [sys.executable, str(script)],
            cwd=workdir,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "execution timed out"


def solve_agentic(client, inst, max_turns: int = 2, timeout: float = 30,
                  trace_dir: str | Path | None = None) -> AgenticResult:
    output_file = inst.checker_cfg.get("output_file")
    if not output_file:
        return AgenticResult(False, error="instance has no output_file in checker_cfg")

    workdir = tempfile.mkdtemp(prefix="eval_")
    trace_path = Path(trace_dir) if trace_dir else None
    if trace_path:
        trace_path.mkdir(parents=True, exist_ok=True)
        (trace_path / "prompt.txt").write_text(inst.prompt)
        (trace_path / "system.txt").write_text(inst.system or "")
        input_dir = trace_path / "input_files"
        input_dir.mkdir(exist_ok=True)
    for name, content in inst.files.items():
        (Path(workdir) / name).write_text(content)
        if trace_path:
            (input_dir / name).write_text(content)

    res = AgenticResult(False)
    last_error = None
    for turn in range(1, max_turns + 1):
        res.turns_used = turn
        msg = inst.prompt if turn == 1 else _retry_prompt(inst, last_error)
        try:
            resp = client.chat(msg, system=inst.system)
        except Exception as e:
            res.error = f"model call failed: {e}"
            if trace_path:
                _write_generic_trace(trace_path, workdir, res)
            return res
        res.transcript.append(resp)
        if trace_path:
            (trace_path / f"turn_{turn}_response.txt").write_text(resp)
        code = extract_code(resp)
        if trace_path:
            (trace_path / f"turn_{turn}_code.py").write_text(code)
        if not code or "def " not in code and "import" not in code and "=" not in code:
            last_error = "no code block found in response"
            continue
        rc, out, err = run_python(code, workdir, timeout)
        if trace_path:
            (trace_path / f"turn_{turn}_stdout.txt").write_text(out)
            (trace_path / f"turn_{turn}_stderr.txt").write_text(err)
            (trace_path / f"turn_{turn}_returncode.txt").write_text(str(rc))
        if rc == 0:
            artifact_path = Path(workdir) / output_file
            if artifact_path.exists():
                res.ok = True
                res.artifact = artifact_path.read_text()
                res.error = None
                if trace_path:
                    (trace_path / "artifact.csv").write_text(res.artifact)
                    _write_generic_trace(trace_path, workdir, res)
                return res
            last_error = (f"code ran but did not produce '{output_file}'. "
                          f"stdout tail: {out[-300:]}")
        else:
            last_error = (err or out or "")[-500:]
    res.error = last_error
    if trace_path:
        _write_generic_trace(trace_path, workdir, res)
    return res


def _write_generic_trace(trace_path: Path, workdir: str, res: AgenticResult) -> None:
    (trace_path / "agentic_result.json").write_text(json.dumps({
        "ok": res.ok,
        "turns_used": res.turns_used,
        "error": res.error,
    }, indent=2))
    if Path(workdir).exists():
        dst = trace_path / "workdir_final"
        if dst.exists():
            shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(workdir, dst, dirs_exist_ok=True)


def _retry_prompt(inst, error: str) -> str:
    return (
        f"Your previous attempt failed. Fix it and produce the output file "
        f"'{inst.checker_cfg.get('output_file')}'.\n\nERROR:\n{error}\n\n"
        f"Original task:\n{inst.prompt}"
    )
