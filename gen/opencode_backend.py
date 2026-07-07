"""opencode-run backend.

Routes models through `opencode run` (the same path that powers the opencode
agent). This reaches models that aren't available via raw API keys here --
notably zai-coding-plan/glm-5.2 (bypasses the Zhipu balance wall server-side)
and opencode-go/minimax-m3.

Both models under test go through the SAME interface (opencode run), so the
comparison stays fair. Caveat: this measures each model as driven by opencode's
agent scaffold, not as a raw completion -- acceptable and symmetric here.

JSON event protocol (newline-delimited): assistant text arrives as events
{"type":"text","part":{"type":"text","text":"..."}}. We concatenate those.
Reasoning goes in separate events and is deliberately excluded from grading.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def _parse_text(jsonl: str) -> str:
    parts = []
    for line in (jsonl or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("type") == "text":
            p = e.get("part") or {}
            if p.get("type") == "text":
                parts.append(p.get("text", ""))
    return "".join(parts)


def opencode_run(model: str, message: str, timeout: float = 240,
                 cwd: str | None = None, project_dir: str | None = None,
                 capture: bool = False) -> str | dict:
    """Run `opencode run -m model message --format json` and return assistant text.
    `project_dir` is passed as opencode's --dir (the project the agent works in)."""
    cmd = ["opencode", "run", "-m", model, "--format", "json"]
    if project_dir:
        cmd += ["--dir", project_dir]
    cmd.append(message)
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    text = _parse_text(proc.stdout)
    if capture:
        safe_cmd = cmd[:-1] + ["<message>"]
        return {
            "text": text,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "returncode": proc.returncode,
            "cmd": safe_cmd,
            "cwd": cwd,
            "project_dir": project_dir,
        }
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"opencode run failed with exit {proc.returncode}: {detail[:1000]}")
    return text


def opencode_agentic(model: str, inst, timeout: float = 420,
                     trace_dir: str | Path | None = None) -> tuple[str | None, str | None]:
    """Let opencode's agent do the work in a staging dir, then read its output file."""
    workdir = tempfile.mkdtemp(prefix="oc_eval_")
    trace_path = Path(trace_dir) if trace_dir else None
    if trace_path:
        trace_path.mkdir(parents=True, exist_ok=True)
    for name, content in (inst.files or {}).items():
        (Path(workdir) / name).write_text(content)
    if trace_path:
        (trace_path / "prompt.txt").write_text(inst.prompt)
        (trace_path / "system.txt").write_text(inst.system or "")
        input_dir = trace_path / "input_files"
        input_dir.mkdir(exist_ok=True)
        for name, content in (inst.files or {}).items():
            (input_dir / name).write_text(content)
    try:
        run = opencode_run(
            model, inst.prompt, timeout=timeout, cwd=workdir,
            project_dir=workdir, capture=True,
        )
        if trace_path:
            (trace_path / "opencode_stdout.jsonl").write_text(run["stdout"])
            (trace_path / "opencode_stderr.txt").write_text(run["stderr"])
            (trace_path / "assistant_text.txt").write_text(run["text"])
            (trace_path / "command.json").write_text(json.dumps({
                "cmd": run["cmd"],
                "returncode": run["returncode"],
                "cwd": run["cwd"],
                "project_dir": run["project_dir"],
            }, indent=2))
        if run["returncode"] != 0:
            if trace_path:
                _copy_workdir(workdir, trace_path / "workdir_final")
            detail = (run["stderr"] or run["stdout"] or "").strip()
            shutil.rmtree(workdir, ignore_errors=True)
            return None, f"opencode run failed with exit {run['returncode']}: {detail[:1000]}"
    except subprocess.TimeoutExpired as e:
        if trace_path:
            (trace_path / "timeout.txt").write_text(str(e))
            _copy_workdir(workdir, trace_path / "workdir_final")
        shutil.rmtree(workdir, ignore_errors=True)
        return None, "opencode run timed out"
    except Exception as e:
        if trace_path:
            (trace_path / "exception.txt").write_text(f"{type(e).__name__}: {e}")
            _copy_workdir(workdir, trace_path / "workdir_final")
        shutil.rmtree(workdir, ignore_errors=True)
        return None, f"{type(e).__name__}: {e}"

    out_name = inst.checker_cfg.get("output_file")
    out_path = Path(workdir) / out_name if out_name else None
    artifact = out_path.read_text() if out_path and out_path.exists() else None
    if trace_path:
        _copy_workdir(workdir, trace_path / "workdir_final")
        listing = sorted(str(p.relative_to(workdir)) for p in Path(workdir).rglob("*"))
        (trace_path / "workdir_listing.json").write_text(json.dumps(listing, indent=2))
        if artifact is not None:
            (trace_path / "artifact.csv").write_text(artifact)
    shutil.rmtree(workdir, ignore_errors=True)
    if artifact is None:
        return None, f"agent did not produce '{out_name}'"
    return artifact, None


def _copy_workdir(src: str, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst, dirs_exist_ok=True)


class OpencodeClient:
    """Drop-in replacement for the OpenAI-SDK Client that routes via opencode run."""

    def __init__(self, provider):
        self.provider = provider
        self.ready = True

    def chat(self, prompt: str, system: str | None = None, **kw) -> str:
        msg = (system.strip() + "\n\n" if system else "") + prompt
        return opencode_run(self.provider.model, msg)


def codex_exec(profile: str, message: str, timeout: float = 420,
               cwd: str | None = None, capture: bool = False) -> str | dict:
    """Run Codex CLI through a named profile and return only the final message."""
    with tempfile.NamedTemporaryFile(prefix="codex_last_", suffix=".txt", delete=False) as tmp:
        out_path = Path(tmp.name)
    cmd = ["codex"]
    if profile and profile != "default":
        cmd += ["--profile", profile]
    cmd += [
        "exec",
        "--skip-git-repo-check",
        "--dangerously-bypass-approvals-and-sandbox",
        "--output-last-message", str(out_path),
        "-",
    ]
    try:
        proc = subprocess.run(cmd, input=message, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        text = out_path.read_text() if out_path.exists() else ""
        if capture:
            safe_cmd = cmd[:-1] + ["<stdin>"]
            return {
                "text": text,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
                "returncode": proc.returncode,
                "cmd": safe_cmd,
                "cwd": cwd,
                "profile": profile,
            }
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "").strip()
            raise RuntimeError(f"codex exec failed with exit {proc.returncode}: {detail[:1000]}")
        return text
    finally:
        try:
            os.unlink(out_path)
        except FileNotFoundError:
            pass


def codex_agentic(profile: str, inst, timeout: float = 900,
                  trace_dir: str | Path | None = None) -> tuple[str | None, str | None]:
    """Let Codex+GLM work in a staging dir, then read the requested artifact."""
    workdir = tempfile.mkdtemp(prefix="codex_eval_")
    trace_path = Path(trace_dir) if trace_dir else None
    if trace_path:
        trace_path.mkdir(parents=True, exist_ok=True)
    for name, content in (inst.files or {}).items():
        (Path(workdir) / name).write_text(content)
    if trace_path:
        (trace_path / "prompt.txt").write_text(inst.prompt)
        (trace_path / "system.txt").write_text(inst.system or "")
        input_dir = trace_path / "input_files"
        input_dir.mkdir(exist_ok=True)
        for name, content in (inst.files or {}).items():
            (input_dir / name).write_text(content)
    message = ((inst.system or "").strip() + "\n\n" if inst.system else "") + inst.prompt
    try:
        run = codex_exec(profile, message, timeout=timeout, cwd=workdir, capture=True)
        if trace_path:
            (trace_path / "codex_stdout.txt").write_text(run["stdout"])
            (trace_path / "codex_stderr.txt").write_text(run["stderr"])
            (trace_path / "assistant_text.txt").write_text(run["text"])
            (trace_path / "command.json").write_text(json.dumps({
                "cmd": run["cmd"],
                "returncode": run["returncode"],
                "cwd": run["cwd"],
                "profile": run["profile"],
            }, indent=2))
        if run["returncode"] != 0:
            if trace_path:
                _copy_workdir(workdir, trace_path / "workdir_final")
            detail = (run["stderr"] or run["stdout"] or "").strip()
            shutil.rmtree(workdir, ignore_errors=True)
            return None, f"codex exec failed with exit {run['returncode']}: {detail[:1000]}"
    except subprocess.TimeoutExpired as e:
        if trace_path:
            (trace_path / "timeout.txt").write_text(str(e))
            _copy_workdir(workdir, trace_path / "workdir_final")
        shutil.rmtree(workdir, ignore_errors=True)
        return None, "codex exec timed out"
    except Exception as e:
        if trace_path:
            (trace_path / "exception.txt").write_text(f"{type(e).__name__}: {e}")
            _copy_workdir(workdir, trace_path / "workdir_final")
        shutil.rmtree(workdir, ignore_errors=True)
        return None, f"{type(e).__name__}: {e}"

    out_name = inst.checker_cfg.get("output_file")
    out_path = Path(workdir) / out_name if out_name else None
    artifact = out_path.read_text() if out_path and out_path.exists() else None
    if trace_path:
        _copy_workdir(workdir, trace_path / "workdir_final")
        listing = sorted(str(p.relative_to(workdir)) for p in Path(workdir).rglob("*"))
        (trace_path / "workdir_listing.json").write_text(json.dumps(listing, indent=2))
        if artifact is not None:
            (trace_path / "artifact.csv").write_text(artifact)
    shutil.rmtree(workdir, ignore_errors=True)
    if artifact is None:
        return None, f"agent did not produce '{out_name}'"
    return artifact, None


class CodexExecClient:
    """Route a provider through `codex --profile <name> exec`."""

    def __init__(self, provider):
        self.provider = provider
        self.profile = (provider.base_url or "").replace("codex://", "", 1) or "default"
        self.ready = True

    def chat(self, prompt: str, system: str | None = None, **kw) -> str:
        msg = (system.strip() + "\n\n" if system else "") + prompt
        return codex_exec(self.profile, msg)
