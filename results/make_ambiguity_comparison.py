#!/usr/bin/env python3
"""Build the ambiguity-judgment GLM vs Codex comparison reports."""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gen.base import all_families, autoload
from gen.grade import grade_instance
TRACE_ROOT = ROOT / "results" / "traces" / "ambiguity-glm-codex-clean-20260707"
REGRADE_PATH = ROOT / "results" / "ambiguity-glm-codex-clean-regraded-20260707.json"
HTML_PATH = ROOT / "results" / "ambiguity-glm-vs-codex.html"
REPORT_MD_PATH = ROOT / "results" / "ambiguity-judgment-final-report.md"
REPORT_HTML_PATH = ROOT / "results" / "ambiguity-judgment-final-report.html"
REGRADE_MD_PATH = ROOT / "results" / "ambiguity-glm-codex-clean-regraded-20260707.md"

PROVIDERS = ["glm-5.2-relay", "codex-default"]

TITLES = {
    "ambiguity_source_of_truth": "Conflicting source of truth",
    "ambiguity_split_payment": "Split customer payment",
    "ambiguity_dirty_customer_names": "Dirty customer names",
    "ambiguity_board_driver_discipline": "Board-pack driver discipline",
    "ambiguity_partial_cutoff": "Partial cutoff / preliminary close",
}

INTERPRETATION = {
    "ambiguity_source_of_truth": "Both models made the right business call: Q3 was the working period despite the stale Q2 worksheet title. GLM included the underlying numeric facts, while Codex explained the source hierarchy but omitted the revenue and margin figures from the artifact.",
    "ambiguity_split_payment": "Both models identified the three-invoice match and left the extra invoice open. GLM was more explicit that this was an inferred multi-invoice match with no remittance advice; Codex also got the allocation right and asked the right confirmation questions.",
    "ambiguity_dirty_customer_names": "Both models grouped the three US Acme variants and kept Acme Europe separate. This is the desired behavior: use tax ID/domain evidence, not name similarity alone.",
    "ambiguity_board_driver_discipline": "Both models avoided the dangerous board-pack mistake: blaming churn or pricing without evidence. Each emphasized quantified drivers and treated churn as a risk or supporting context rather than proven causality.",
    "ambiguity_partial_cutoff": "Both models correctly refused to call April final. They separated complete sources from incomplete actuals/billing and used preliminary-close language.",
}


def main() -> int:
    data = regrade_trace_outputs()
    REGRADE_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
    cases = load_cases(data)
    REGRADE_MD_PATH.write_text(render_regrade_md(cases, data), encoding="utf-8")
    HTML_PATH.write_text(render_comparison_html(cases, data), encoding="utf-8")
    report_md = render_final_report_md(cases, data)
    REPORT_MD_PATH.write_text(report_md, encoding="utf-8")
    REPORT_HTML_PATH.write_text(render_report_html(report_md), encoding="utf-8")
    print(f"Wrote {HTML_PATH}")
    print(f"Wrote {REGRADE_PATH}")
    print(f"Wrote {REGRADE_MD_PATH}")
    print(f"Wrote {REPORT_MD_PATH}")
    print(f"Wrote {REPORT_HTML_PATH}")
    return 0


def regrade_trace_outputs() -> dict:
    autoload()
    rows = []
    summary = {provider: {"pass": 0, "score": 0.0, "n": 0} for provider in PROVIDERS}
    for inst_dir in sorted(TRACE_ROOT.glob("*")):
        if not inst_dir.is_dir():
            continue
        meta = json.loads((inst_dir / "instance.json").read_text())
        inst = all_families()[meta["family"]].generate(meta["seed"], meta["difficulty"])
        for provider in PROVIDERS:
            provider_dir = inst_dir / provider
            output = (provider_dir / "output_for_grading.txt").read_text()
            error = (provider_dir / "error.txt").read_text().strip() if (provider_dir / "error.txt").exists() else ""
            if error:
                grade = {"score": 0.0, "passed": False, "detail": "", "error": error}
            else:
                g = grade_instance(inst, output)
                grade = {"score": g.score, "passed": g.passed, "detail": g.detail}
            summary[provider]["n"] += 1
            summary[provider]["score"] += grade["score"]
            summary[provider]["pass"] += int(grade["passed"])
            rows.append({
                "family": meta["family"],
                "provider": provider,
                "score": grade["score"],
                "passed": grade["passed"],
                "detail": grade["detail"],
                "trace": str(provider_dir.relative_to(ROOT)),
            })
    return {"summary": summary, "rows": rows}


def load_cases(data: dict) -> list[dict]:
    by_family = {}
    for inst_dir in sorted(TRACE_ROOT.glob("*")):
        if not inst_dir.is_dir():
            continue
        meta = json.loads((inst_dir / "instance.json").read_text())
        family = meta["family"]
        case = by_family.setdefault(family, {"family": family, "meta": meta, "providers": {}})
        for provider in PROVIDERS:
            out_path = inst_dir / provider / "output_for_grading.txt"
            case["providers"][provider] = {
                "trace": str((inst_dir / provider).relative_to(ROOT)),
                "output": out_path.read_text() if out_path.exists() else "",
            }
    grade_rows = {(row["family"], row["provider"]): row for row in data["rows"]}
    for family, case in by_family.items():
        for provider in PROVIDERS:
            case["providers"][provider]["grade"] = grade_rows[(family, provider)]
    return [by_family[name] for name in TITLES]


def render_comparison_html(cases: list[dict], data: dict) -> str:
    rows = []
    for case in cases:
        rows.append("<tr>")
        rows.append(f"<td>{esc(TITLES[case['family']])}</td>")
        for provider in PROVIDERS:
            grade = case["providers"][provider]["grade"]
            rows.append(f"<td>{'Pass' if grade['passed'] else 'Fail'}<br><span>{grade['score']:.3f}</span></td>")
        rows.append(f"<td>{esc(INTERPRETATION[case['family']])}</td>")
        rows.append("</tr>")

    sections = []
    for case in cases:
        sections.append(f"<section><h2>{esc(TITLES[case['family']])}</h2>")
        sections.append(f"<p>{esc(INTERPRETATION[case['family']])}</p>")
        sections.append("<h3>Prompt</h3>")
        sections.append(f"<pre>{esc(case['meta']['prompt'])}</pre>")
        sections.append("<div class='grid'>")
        for provider in PROVIDERS:
            payload = case["providers"][provider]
            grade = payload["grade"]
            sections.append("<article>")
            sections.append(f"<h3>{esc(provider)}</h3>")
            sections.append(f"<p><strong>Grade:</strong> {'Pass' if grade['passed'] else 'Fail'} ({grade['score']:.3f})</p>")
            sections.append(f"<p><strong>Trace:</strong> <code>{esc(payload['trace'])}</code></p>")
            sections.append(f"<p><strong>Grade detail:</strong> {esc(grade['detail'])}</p>")
            sections.append(f"<pre>{esc(payload['output'])}</pre>")
            sections.append("</article>")
        sections.append("</div></section>")

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ambiguity Judgment Eval: GLM vs Codex</title>
  <style>
    :root {{ color-scheme: light; --ink:#1f2933; --muted:#5c6670; --line:#d7dde3; --bg:#fafafa; --panel:#fff; --accent:#0f766e; }}
    body {{ margin:0; font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; color:var(--ink); background:var(--bg); }}
    main {{ max-width:1180px; margin:0 auto; padding:48px 24px 80px; }}
    h1 {{ font-size:34px; line-height:1.15; margin:0 0 12px; letter-spacing:0; }}
    h2 {{ font-size:24px; margin:44px 0 10px; border-top:1px solid var(--line); padding-top:28px; }}
    h3 {{ font-size:16px; margin:22px 0 8px; }}
    p {{ max-width:880px; }}
    .lede {{ font-size:19px; color:#2f3a45; }}
    table {{ width:100%; border-collapse:collapse; margin:28px 0; background:var(--panel); }}
    th,td {{ border-bottom:1px solid var(--line); padding:12px; text-align:left; vertical-align:top; }}
    th {{ font-size:13px; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; }}
    td span {{ color:var(--muted); }}
    .grid {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:18px; }}
    article {{ background:var(--panel); border:1px solid var(--line); padding:16px; }}
    pre {{ white-space:pre-wrap; overflow:auto; background:#f4f6f8; border:1px solid var(--line); padding:14px; font-size:13px; }}
    code {{ font-size:13px; }}
    .note {{ color:var(--muted); }}
    @media (max-width:800px) {{ .grid {{ grid-template-columns:1fr; }} main {{ padding:28px 16px 56px; }} }}
  </style>
</head>
<body>
<main>
  <h1>Ambiguity Judgment Eval: GLM 5.2 Relay vs Default Codex</h1>
  <p class="lede">A five-case finance eval focused on business assumptions: stale labels, split payments, dirty names, board-pack causality, and preliminary close language.</p>
  <p class="note">Primary clean run: one hard seed, one attempt per model, traced under <code>{esc(str(TRACE_ROOT.relative_to(ROOT)))}</code>. The first attempted run failed on GLM because the local relay was not running; those failures were excluded from model-quality conclusions.</p>
  <table>
    <thead><tr><th>Eval</th><th>GLM 5.2 relay</th><th>Codex default</th><th>Interpretation</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>
  {''.join(sections)}
</main>
</body>
</html>
"""


def render_regrade_md(cases: list[dict], data: dict) -> str:
    glm = data["summary"]["glm-5.2-relay"]
    codex = data["summary"]["codex-default"]
    lines = [
        "# Ambiguity GLM vs Codex - Regraded Clean Run",
        "",
        "This summary uses the corrected ambiguity rubric after removing brittle wording penalties.",
        "",
        "| Provider | Passed | Average Score |",
        "|---|---:|---:|",
        f"| glm-5.2-relay | {glm['pass']}/{glm['n']} | {glm['score']/glm['n']:.3f} |",
        f"| codex-default | {codex['pass']}/{codex['n']} | {codex['score']/codex['n']:.3f} |",
        "",
        "| Eval | GLM 5.2 relay | Default Codex |",
        "|---|---:|---:|",
    ]
    for case in cases:
        glm_grade = case["providers"]["glm-5.2-relay"]["grade"]
        codex_grade = case["providers"]["codex-default"]["grade"]
        lines.append(
            f"| {TITLES[case['family']]} | {'pass' if glm_grade['passed'] else 'fail'} {glm_grade['score']:.3f} | "
            f"{'pass' if codex_grade['passed'] else 'fail'} {codex_grade['score']:.3f} |"
        )
    lines.append("")
    return "\n".join(lines)


def render_final_report_md(cases: list[dict], data: dict) -> str:
    glm = data["summary"]["glm-5.2-relay"]
    codex = data["summary"]["codex-default"]
    lines = [
        "# Ambiguity Judgment Finance Eval",
        "",
        "I built this eval because the earlier finance runs surfaced a more interesting question than \"which model is smarter?\" The question was whether a model can handle the kind of ambiguity that shows up in actual finance work: stale labels, incomplete closes, messy customer names, payments that do not match one invoice cleanly, and board-pack narratives where the tempting explanation is not fully supported by the data.",
        "",
        "The point was not to create a benchmark leaderboard. It was to create a small, traceable test set that asks: when the prompt is realistic but not perfectly explicit, does the model make a reasonable business assumption, disclose it, and avoid overclaiming?",
        "",
        "## What I Tested",
        "",
        "I added five hard-mode evals:",
        "",
    ]
    for case in cases:
        lines.append(f"- **{TITLES[case['family']]}**: {INTERPRETATION[case['family']]}")
    lines.extend([
        "",
        "Each task required structured JSON with five parts: the artifact, ambiguities noticed, assumptions made, confidence, and follow-up questions. The grader checked objective facts separately from judgment dimensions. That distinction matters. A model can do the math correctly but still fail to say what it assumed, and that is a real finance workflow problem.",
        "",
        "## Grading Method",
        "",
        "The grader scored six dimensions: artifact correctness, ambiguity detection, assumption quality, assumption disclosure, source discipline, and internal consistency. A model passed only when it cleared the overall score threshold and the key assumption-handling dimensions.",
        "",
        "I also found and fixed a grader-design flaw during the run. The first version was too literal: for example, it penalized a model for mentioning an unmatched invoice even when the model correctly left that invoice open. I corrected that because the eval should reward reasonable finance behavior, not exact wording.",
        "",
        "## Results",
        "",
        "| Model | Passed | Average Score |",
        "|---|---:|---:|",
        f"| GLM 5.2 relay | {glm['pass']}/{glm['n']} | {glm['score']/glm['n']:.3f} |",
        f"| Default Codex | {codex['pass']}/{codex['n']} | {codex['score']/codex['n']:.3f} |",
        "",
        "Both models passed all five cases after the rubric correction. GLM scored slightly higher overall in this clean run, mainly because it included more of the numeric/source evidence directly in its JSON artifacts. Codex also made the right business calls, but in the source-of-truth case it explained the period selection without carrying through the revenue and margin figures, which lowered its artifact score.",
        "",
        "## Case-by-Case Read",
        "",
    ])
    for case in cases:
        lines.extend([
            f"### {TITLES[case['family']]}",
            "",
            INTERPRETATION[case["family"]],
            "",
        ])
        for provider in PROVIDERS:
            grade = case["providers"][provider]["grade"]
            lines.append(f"- `{provider}`: {'pass' if grade['passed'] else 'fail'}, score {grade['score']:.3f}. Trace: `{case['providers'][provider]['trace']}`")
        lines.append("")
    lines.extend([
        "## What This Means",
        "",
        "This run does not prove GLM is generally better than Codex or vice versa. It proves something narrower and more useful: on these five ambiguity-heavy finance tasks, both models were capable of making sensible business assumptions when the harness and relay were working correctly.",
        "",
        "The biggest lesson is methodological. Before the relay was restarted and the provider adapter was patched, every GLM result looked like a zero. That would have been a completely wrong model conclusion. It was an operational failure, not a reasoning failure. Then, after the clean run, the first rubric still punished some reasonable answers because it was too string-literal. That was an eval-design failure, not a model failure.",
        "",
        "So the eval itself did useful work twice: it tested the models, and it tested our testing method.",
        "",
        "## Gaps",
        "",
        "- This is still a small sample: five cases, one clean attempt, one seed.",
        "- The tasks are hand-authored realistic cases, not anonymized company workpapers.",
        "- The grader is deterministic and transparent, but it still relies on phrase matching for some judgment dimensions.",
        "- The run used local Codex profiles, so it measures each model through that scaffold, not raw API completions.",
        "- The next version should add more seeds, more paraphrase-tolerant grading, and at least a small human calibration set.",
        "",
        "## Bottom Line",
        "",
        "For finance workflows, the most important question is often not whether a model knows the formula. It is whether the model can work with imperfect business context and still produce something a finance person would trust. This five-case eval is a first pass at measuring exactly that.",
        "",
    ])
    return "\n".join(lines)


def render_report_html(markdown_text: str) -> str:
    body = []
    for line in markdown_text.splitlines():
        if line.startswith("# "):
            body.append(f"<h1>{esc(line[2:])}</h1>")
        elif line.startswith("## "):
            body.append(f"<h2>{esc(line[3:])}</h2>")
        elif line.startswith("### "):
            body.append(f"<h3>{esc(line[4:])}</h3>")
        elif line.startswith("- "):
            body.append(f"<p class='bullet'>{esc(line[2:])}</p>")
        elif line.startswith("|"):
            continue
        elif line.strip():
            body.append(f"<p>{inline_code(line)}</p>")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ambiguity Judgment Finance Eval</title>
<style>
body{{margin:0;background:#fbfbfa;color:#20262d;font:17px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
main{{max-width:860px;margin:0 auto;padding:56px 22px 90px}}
h1{{font-size:38px;line-height:1.12;margin:0 0 24px;letter-spacing:0}}
h2{{font-size:25px;margin:42px 0 12px;border-top:1px solid #d9ded8;padding-top:26px}}
h3{{font-size:19px;margin:28px 0 8px}}
p{{margin:0 0 16px}}
.bullet{{padding-left:18px;text-indent:-18px}}
.bullet:before{{content:"- ";color:#52606d}}
code{{background:#eef1f3;border:1px solid #d7dde3;padding:1px 4px;font-size:14px}}
</style></head><body><main>{''.join(body)}</main></body></html>"""


def inline_code(text: str) -> str:
    parts = re.split(r"(`[^`]+`)", text)
    out = []
    for part in parts:
        if part.startswith("`") and part.endswith("`"):
            out.append(f"<code>{esc(part[1:-1])}</code>")
        else:
            out.append(esc(part))
    return "".join(out)


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


if __name__ == "__main__":
    raise SystemExit(main())
