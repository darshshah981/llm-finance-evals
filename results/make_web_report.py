#!/usr/bin/env python3
"""Generate a narrative, self-contained HTML report from the latest full run.

Usage:  python3 results/make_web_report.py
Writes: results/eval-report.html
"""
from __future__ import annotations

import glob
import html
import json
import os
import re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PROVIDERS = ["glm-5.2", "minimax-m3"]
LABEL = {"glm-5.2": "GLM-5.2", "minimax-m3": "MiniMax-M3"}
EXCLUDE = {"rolling_forecast"}

FAMILY_TYPE = {
    "board_variance_pack": "Presentation / JSON",
    "cash_conversion": "Calculation / numeric",
    "consolidation": "Data pipeline / records",
    "period_alignment": "Data pipeline / records",
    "reconciliation": "Data pipeline / records",
    "rolling_forecast": "Forecasting / numeric",
    "share_rollforward": "Calculation / numeric",
    "variance_waterfall": "Data pipeline / records",
}

INPUT_ROWS = [
    (
        "reconciliation",
        "gl.csv and plan.csv: cost_center, account, period, amount column with unit suffix.",
        "Name variants, unit scale differences, duplicates, missing rows.",
        "variance.csv: cost_center, account, period, gl_amount, plan_amount, variance.",
    ),
    (
        "consolidation",
        "tb.csv trial balance rows plus rates.csv FX rates by currency and period.",
        "Multiple entities, FX joins, duplicates, dropped rows, unused currency traps.",
        "consolidated.csv: account, amount_usd.",
    ),
    (
        "variance_waterfall",
        "plan.csv and actuals.csv: segment, product, quantity, price.",
        "Variant segment names, missing products, hard-tier price_cents.",
        "bridge.csv: plan_rev, act_rev, variance, volume_eff, rate_eff.",
    ),
    (
        "period_alignment",
        "ledger.csv: account, date, amount.",
        "Date formats, text numeric formats, duplicates.",
        "totals.csv: account, period, amount.",
    ),
    (
        "cash_conversion",
        "Text finance problem with DSO, DIO, DPO, and adjustments.",
        "Tier-specific business-rule adjustments.",
        "Single numeric answer.",
    ),
    (
        "share_rollforward",
        "Text finance problem about basic / diluted shares or EPS.",
        "Dilution, buybacks, issuances, EPS variants.",
        "Single numeric answer.",
    ),
    (
        "board_variance_pack",
        "Generated actuals-vs-plan table by department.",
        "More departments, larger dispersion, sign flips.",
        "Strict JSON: exec_summary, top_drivers, recommended_actions.",
    ),
    (
        "rolling_forecast",
        "Text revenue forecast with growth, seasonality, and acquisition assumptions.",
        "Prompt flaw: seasonality month mapping was underspecified.",
        "Excluded from headline comparison.",
    ),
]


def load_latest():
    files = sorted(glob.glob(os.path.join(HERE, "full-*.json")))
    if not files:
        raise SystemExit("No results/full-*.json found.")
    with open(files[-1]) as f:
        return json.load(f), os.path.basename(files[-1])


def run_date(src: str) -> str:
    m = re.search(r"full-(\d{4})(\d{2})(\d{2})-", src)
    if not m:
        return "unknown"
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"


def pct(pair: tuple[int, int] | list[int]) -> float:
    return 100 * pair[0] / pair[1] if pair[1] else 0.0


def pct_cell(pair: tuple[int, int] | list[int]) -> str:
    return f"{pct(pair):.0f}% <span class=\"count\">({pair[0]}/{pair[1]})</span>"


def aggregate(results):
    included = [r for r in results if r["family"] not in EXCLUDE]
    full = {p: [0, 0] for p in PROVIDERS}
    overall = {p: [0, 0] for p in PROVIDERS}
    by_family = defaultdict(lambda: {p: [0, 0] for p in PROVIDERS})
    by_tier = defaultdict(lambda: {p: [0, 0] for p in PROVIDERS})
    h2h = {"both": 0, "minimax_only": 0, "glm_only": 0, "neither": 0}
    pairwise = {p: 0 for p in PROVIDERS}
    pairwise["tie"] = 0
    pairwise_map = {"A": PROVIDERS[0], "B": PROVIDERS[1]}

    for r in results:
        for p in PROVIDERS:
            full[p][0] += int(r["grades"][p]["passed"])
            full[p][1] += 1
        if r.get("pairwise") and "winner" in r["pairwise"]:
            winner = r["pairwise"]["winner"]
            if winner in pairwise_map:
                pairwise[pairwise_map[winner]] += 1
            else:
                pairwise["tie"] += 1

    for r in included:
        glm = bool(r["grades"]["glm-5.2"]["passed"])
        mmx = bool(r["grades"]["minimax-m3"]["passed"])
        if glm and mmx:
            h2h["both"] += 1
        elif mmx:
            h2h["minimax_only"] += 1
        elif glm:
            h2h["glm_only"] += 1
        else:
            h2h["neither"] += 1

        for p in PROVIDERS:
            ok = int(r["grades"][p]["passed"])
            overall[p][0] += ok
            overall[p][1] += 1
            by_family[r["family"]][p][0] += ok
            by_family[r["family"]][p][1] += 1
            by_tier[r["difficulty"]][p][0] += ok
            by_tier[r["difficulty"]][p][1] += 1

    return included, full, overall, by_family, by_tier, h2h, pairwise


def family_table(by_family):
    rows = []
    for family, scores in sorted(by_family.items()):
        glm = scores["glm-5.2"]
        mmx = scores["minimax-m3"]
        gap = pct(mmx) - pct(glm)
        rows.append((abs(gap), family, glm, mmx, gap))
    rows.sort(reverse=True)
    out = []
    for _abs_gap, family, glm, mmx, gap in rows:
        out.append(
            "<tr>"
            f"<td><code>{html.escape(family)}</code></td>"
            f"<td>{html.escape(FAMILY_TYPE.get(family, 'Task'))}</td>"
            f"<td>{pct_cell(glm)}</td>"
            f"<td>{pct_cell(mmx)}</td>"
            f"<td>{gap:+.0f} pts</td>"
            "</tr>"
        )
    return "\n".join(out)


def tier_table(by_tier):
    out = []
    for tier in ["easy", "med", "hard"]:
        out.append(
            "<tr>"
            f"<td>{tier.title()}</td>"
            f"<td>{pct_cell(by_tier[tier]['glm-5.2'])}</td>"
            f"<td>{pct_cell(by_tier[tier]['minimax-m3'])}</td>"
            "</tr>"
        )
    return "\n".join(out)


def input_table():
    out = []
    for family, inputs, variation, output in INPUT_ROWS:
        out.append(
            "<tr>"
            f"<td><code>{html.escape(family)}</code></td>"
            f"<td>{html.escape(inputs)}</td>"
            f"<td>{html.escape(variation)}</td>"
            f"<td>{html.escape(output)}</td>"
            "</tr>"
        )
    return "\n".join(out)


def h2h_table(h2h):
    rows = [
        ("Both models passed", h2h["both"]),
        ("Only MiniMax-M3 passed", h2h["minimax_only"]),
        ("Only GLM-5.2 passed", h2h["glm_only"]),
        ("Both models failed", h2h["neither"]),
    ]
    return "\n".join(f"<tr><td>{label}</td><td>{value}</td></tr>" for label, value in rows)


def css():
    return """
:root {
  --paper: #fbfaf7;
  --ink: #171717;
  --muted: #5f5a52;
  --light: #f1eee8;
  --line: #cfc8bb;
  --strong-line: #25211d;
  --red: #9f3d2d;
}

* { box-sizing: border-box; }

body {
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font-family: "Iowan Old Style", "Charter", "Palatino Linotype", Georgia, serif;
  font-size: 16px;
  line-height: 1.55;
}

.page {
  max-width: 1080px;
  margin: 0 auto;
  padding: 40px 28px 72px;
}

header {
  border-bottom: 2px solid var(--strong-line);
  padding-bottom: 26px;
  margin-bottom: 34px;
}

.meta {
  display: flex;
  gap: 18px;
  flex-wrap: wrap;
  color: var(--muted);
  font-family: "Avenir Next Condensed", "DIN Condensed", "Futura Condensed Extra Bold", sans-serif;
  text-transform: uppercase;
  letter-spacing: .08em;
  font-size: 13px;
}

h1 {
  font-size: 42px;
  line-height: 1.04;
  margin: 12px 0 14px;
  max-width: 820px;
}

.dek {
  max-width: 850px;
  font-size: 19px;
  color: #2d2a27;
  margin: 0;
}

.reader-note {
  margin-top: 18px;
  max-width: 880px;
  padding: 14px 16px;
  border: 1px solid var(--line);
  background: #fffdf8;
  color: #332f2a;
}

nav {
  margin: 26px 0 4px;
  padding: 14px 16px;
  border: 1px solid var(--line);
  background: #fffdf8;
}

nav a {
  color: var(--ink);
  margin-right: 18px;
  white-space: nowrap;
  text-decoration-thickness: 1px;
  text-underline-offset: 3px;
}

section {
  border-top: 1px solid var(--line);
  padding: 34px 0;
}

section:first-of-type { border-top: 0; }

h2 {
  font-size: 27px;
  line-height: 1.15;
  margin: 0 0 12px;
}

.section-label {
  margin-bottom: 7px;
  color: var(--muted);
  font-family: "Avenir Next Condensed", "DIN Condensed", "Futura Condensed Extra Bold", sans-serif;
  text-transform: uppercase;
  letter-spacing: .09em;
  font-size: 13px;
}

h3 {
  font-size: 18px;
  margin: 22px 0 8px;
}

p {
  max-width: 880px;
  margin: 0 0 12px;
}

.lead {
  font-size: 18px;
  color: #282522;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  border: 1px solid var(--strong-line);
  margin: 18px 0 22px;
  background: #fffdf8;
}

.summary-item {
  padding: 15px 16px;
  border-right: 1px solid var(--line);
}

.summary-item:last-child { border-right: 0; }

.label {
  color: var(--muted);
  font-family: "Avenir Next Condensed", "DIN Condensed", "Futura Condensed Extra Bold", sans-serif;
  text-transform: uppercase;
  letter-spacing: .08em;
  font-size: 12px;
}

.value {
  display: block;
  font-size: 28px;
  font-weight: 700;
  margin-top: 5px;
}

.note {
  border-left: 3px solid var(--strong-line);
  background: var(--light);
  padding: 13px 16px;
  margin: 16px 0;
}

.warning { border-left-color: var(--red); }

.definition-list {
  display: grid;
  grid-template-columns: 180px 1fr;
  gap: 0;
  max-width: 880px;
  border: 1px solid var(--line);
  background: #fffdf8;
  margin: 16px 0 22px;
}

.definition-list dt,
.definition-list dd {
  margin: 0;
  padding: 10px 12px;
  border-bottom: 1px solid var(--line);
}

.definition-list dt {
  font-weight: 700;
  background: var(--light);
}

.definition-list dt:last-of-type,
.definition-list dd:last-of-type {
  border-bottom: 0;
}

table {
  width: 100%;
  border-collapse: collapse;
  margin: 14px 0 24px;
  background: #fffdf8;
  border: 1px solid var(--strong-line);
}

th, td {
  padding: 10px 11px;
  border-bottom: 1px solid var(--line);
  vertical-align: top;
  text-align: left;
}

th {
  background: var(--light);
  color: #3b3732;
  font-family: "Avenir Next Condensed", "DIN Condensed", "Futura Condensed Extra Bold", sans-serif;
  text-transform: uppercase;
  letter-spacing: .08em;
  font-size: 12px;
}

td { font-size: 15px; }

tr:last-child td { border-bottom: 0; }

code {
  font-family: "SFMono-Regular", Menlo, Consolas, monospace;
  font-size: .92em;
  background: #ece7de;
  padding: 1px 4px;
  border-radius: 3px;
}

.count { color: var(--muted); }

.two-col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 28px;
}

.prose-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 28px;
}

ul {
  max-width: 880px;
  margin-top: 8px;
}

li { margin: 5px 0; }

.gap-list li {
  margin-bottom: 10px;
}

footer {
  border-top: 2px solid var(--strong-line);
  margin-top: 34px;
  padding-top: 16px;
  color: var(--muted);
  font-size: 14px;
}

@media (max-width: 850px) {
  .page { padding: 28px 18px 56px; }
  .summary-grid, .two-col, .prose-grid, .definition-list { grid-template-columns: 1fr; }
  .summary-item { border-right: 0; border-bottom: 1px solid var(--line); }
  .summary-item:last-child { border-bottom: 0; }
  h1 { font-size: 34px; }
}

@media print {
  body { background: white; }
  .page { max-width: none; padding: 0; }
  nav { display: none; }
}
"""


def build():
    data, src = load_latest()
    included, full, overall, by_family, by_tier, h2h, pairwise = aggregate(data["results"])
    glm = overall["glm-5.2"]
    mmx = overall["minimax-m3"]
    split = h2h["minimax_only"] + h2h["glm_only"]
    headline_gap = pct(mmx) - pct(glm)

    doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>Finance Operations LLM Evaluation</title>
  <style>{css()}</style>
</head>
<body>
  <main class="page">
    <header>
      <div class="meta">
        <span>Finance Operations LLM Evaluation</span>
        <span>Run: {html.escape(run_date(src))}</span>
        <span>Source: {html.escape(src)}</span>
      </div>
      <h1>A weekend experiment with GLM-5.2 and MiniMax-M3</h1>
      <p class="dek">I ran a small finance-operations eval over the weekend for fun. This is a first-person account of what I was trying to learn, what data I generated, how I graded the outputs, what I got back, and why I still think the tests are early.</p>
      <div class="reader-note">
        <strong>Reader orientation.</strong> This was not a formal vendor evaluation or a general chatbot benchmark. I was curious whether two capable Chinese-developed models could handle the kind of structured finance work that tends to break in practice: reading files, preserving accounting logic, normalizing messy data, and producing outputs that can be checked.
      </div>
      <nav>
        <a href="#summary">Summary</a>
        <a href="#walkthrough">What I did</a>
        <a href="#purpose">Why I did it</a>
        <a href="#models">Why these models</a>
        <a href="#inputs">Generated data</a>
        <a href="#grading">How I graded</a>
        <a href="#results">What came out</a>
        <a href="#interpretation">How I read it</a>
        <a href="#robustness">Gaps</a>
        <a href="#limits">Next version</a>
      </nav>
    </header>

    <section id="summary">
      <div class="section-label">1. Executive narrative</div>
      <h2>What I found</h2>
      <p class="lead">I compared GLM-5.2 and MiniMax-M3 on generated finance operations tasks: reconciliations, consolidations, variance analysis, period cleanup, finance calculations, and structured board-pack output. Each task had a known correct answer, so I could grade the models on whether they produced the right artifact or number, not on whether their prose sounded plausible.</p>
      <p>The headline result excludes <code>rolling_forecast</code>, because that family exposed a prompt ambiguity and I do not think it should count as evidence for either model. On the remaining 63 instances, MiniMax-M3 passed 58 while GLM-5.2 passed 48. The gap showed up most clearly in the tasks that looked like real finance data work: reconciliation and multi-currency consolidation.</p>
      <div class="summary-grid">
        <div class="summary-item"><span class="label">MiniMax-M3</span><span class="value">{pct(mmx):.0f}%</span><span class="count">{mmx[0]}/{mmx[1]} headline instances</span></div>
        <div class="summary-item"><span class="label">GLM-5.2</span><span class="value">{pct(glm):.0f}%</span><span class="count">{glm[0]}/{glm[1]} headline instances</span></div>
        <div class="summary-item"><span class="label">Headline gap</span><span class="value">+{headline_gap:.0f}</span><span class="count">percentage points for MiniMax-M3</span></div>
        <div class="summary-item"><span class="label">Split decisions</span><span class="value">{h2h['minimax_only']}-{h2h['glm_only']}</span><span class="count">MiniMax-only vs GLM-only passes</span></div>
      </div>
      <div class="note">
        <strong>My read:</strong> MiniMax-M3 looked stronger on the operational data-pipeline portion of this weekend experiment. I would not treat that as a final conclusion. I would treat it as a first signal worth testing harder.
      </div>
    </section>

    <section id="walkthrough">
      <div class="section-label">2. Walkthrough of the exercise</div>
      <h2>What I actually did, end to end.</h2>
      <p class="lead">I built this as a controlled test of whether two non-frontier models could complete specific finance operations tasks when the correct answer was already known to the harness.</p>
      <p>First, I defined a set of finance task families that represent recurring FP&amp;A and data-cleanup work: reconciliation, consolidation, variance analysis, period alignment, working-capital calculation, share rollforward, board-pack generation, and rolling forecast. For each family, the harness can generate multiple instances by changing the seed and difficulty tier.</p>
      <p>Second, for each generated instance, the harness created the prompt and any required files. In data-pipeline tasks, that meant CSV files such as <code>gl.csv</code>, <code>plan.csv</code>, <code>tb.csv</code>, <code>rates.csv</code>, <code>actuals.csv</code>, or <code>ledger.csv</code>. In calculation tasks, the input was a text problem with stated assumptions. In the board-pack task, the input was an actuals-vs-plan table.</p>
      <p>Third, I gave both models the same instance. For agentic data tasks, the model had to work in a temporary directory, read the files, and write the requested output file. For single-shot tasks, the model had to return a numeric answer or strict JSON.</p>
      <p>Fourth, the harness graded each response against the reference answer. The reference answer was not guessed by another model. It was computed by the generator's own deterministic reference solution. Finally, I aggregated pass/fail outcomes by model, task family, difficulty tier, and head-to-head result.</p>
      <div class="note warning">
        <strong>Important artifact note:</strong> The final run file preserves grades, summary counts, pairwise judgments, and latencies. It does not preserve every intermediate CSV artifact or full model response from the temporary work directories. That is a gap in my setup, because a better version should keep representative failed outputs for failure analysis.
      </div>
    </section>

    <section id="purpose">
      <div class="section-label">3. Why I ran it</div>
      <h2>I wanted to measure operational reliability, not generic intelligence.</h2>
      <p>I usually work with frontier models, so the obvious question is why I spent a weekend testing GLM-5.2 and MiniMax-M3 at all. The answer is that I was not trying to crown the smartest model in the abstract. I wanted to see whether these models could survive a narrower, more operational test that looks closer to finance data work than to a polished chat demo.</p>
      <p>The failure mode I care about in this setting is not just a bad explanation. It is a model that sounds confident while joining on the wrong key, ignoring duplicate rows, misreading units, dropping a missing-side record, or calculating the right-looking number from the wrong base. Those are the mistakes that make an AI assistant feel useful in a demo and dangerous in an actual workflow.</p>
      <p>The question I was trying to answer was:</p>
      <div class="note">
        <strong>If I use an LLM as a finance analyst or data-operations assistant, which model is more reliable when the task requires exact handling of messy finance data?</strong>
      </div>
      <p>This exercise does not answer every model-selection question. It does not fully measure cost, latency, privacy posture, user experience, long-running project behavior, or all forms of finance reasoning. It is a focused weekend pilot for task completion under controlled conditions.</p>
    </section>

    <section id="models">
      <div class="section-label">4. Why these models</div>
      <h2>I was testing optionality, not replacing frontier models.</h2>
      <p class="lead">The practical reason to test GLM-5.2 and MiniMax-M3 is optionality. If I normally work with frontier models, the question is not whether these models are more prestigious. The question is whether they are good enough for narrower workflows where cost, availability, routing, or provider diversification might matter.</p>
      <p>Frontier models should remain my baseline for high-stakes work. But it is still useful to test other capable models on a controlled workflow because a narrower model may be sufficient for repeatable tasks, may be cheaper, may be easier to route through a specific toolchain, or may reduce dependence on a single provider.</p>
      <p>There is also a negative reason to run this exercise: if a model fails on cleanly graded finance operations tasks, I can reject it quickly. A controlled eval prevents me from relying on demos, anecdotes, or generic leaderboard impressions. In that sense, this was a due-diligence filter. It helps answer whether a model deserves deeper testing, not whether it should be trusted in production immediately.</p>
      <div class="note">
        <strong>How I read the answer:</strong> MiniMax-M3 performed well enough in this pilot to justify a v2 benchmark for finance data-pipeline work. GLM-5.2 did not look as strong on the messiest operational tasks, though it remained competitive on clean calculations and structured board-pack JSON. Neither result removes the need to compare against the frontier models I already use.
      </div>
    </section>

    <section id="inputs">
      <div class="section-label">5. What data I generated</div>
      <h2>The dataset was generated by the harness, not pulled from one existing company file.</h2>
      <p class="lead">When I say "dataset" in this report, I mean a reproducible set of generated task instances. There was not one historical spreadsheet sitting behind the eval.</p>
      <p>For each instance, the harness chose a task family, difficulty tier, and seed. It then created the prompt and, when needed, source files such as CSVs. Because the harness generated the inputs, it could also compute the reference answer. That makes automated grading possible. It also creates an important limitation: generated data is not the same as a real company dataset with all of its strange naming conventions, incomplete fields, and inherited process quirks.</p>
      <dl class="definition-list">
        <dt>Family</dt><dd>The type of finance task, such as reconciliation, consolidation, or period alignment.</dd>
        <dt>Tier</dt><dd>The difficulty level: easy, medium, or hard. Higher tiers add more data messiness.</dd>
        <dt>Seed</dt><dd>A reproducible random seed used to create a specific version of the task.</dd>
        <dt>Ground truth</dt><dd>The expected answer computed by the reference solution inside the harness.</dd>
      </dl>
      <table>
        <thead><tr><th>Family</th><th>Input shown to model</th><th>Variation by tier</th><th>Expected output</th></tr></thead>
        <tbody>{input_table()}</tbody>
      </table>
      <p>The generated data is intentionally small enough for inspection but messy enough to require real procedure. For example, reconciliation includes separate GL and plan files, potentially different unit scales, duplicate rows, and missing-side records. Consolidation includes a trial balance and FX table, where the model must join on currency and period before aggregating to USD.</p>
      <p>The run produced several kinds of artifacts: input prompts, generated CSV files, model-produced output files, deterministic grade records, pairwise board-pack judgments, latency measurements, and this report. The one thing I did not preserve well enough was the full set of intermediate model output artifacts from temporary directories, which matters because failure analysis is much weaker without examples of the actual bad outputs.</p>
    </section>

    <section id="grading">
      <div class="section-label">6. How I graded the outputs</div>
      <h2>I tried to grade correctness, not eloquence.</h2>
      <p>The grading design separates factual task completion from presentation quality. Most headline numbers come from deterministic checks against the generated ground truth. A separate pairwise judge is used only for qualitative board-pack comparison.</p>
      <table>
        <thead><tr><th>Grader</th><th>Used for</th><th>How pass/fail is decided</th></tr></thead>
        <tbody>
          <tr><td>Records</td><td>CSV artifacts</td><td>Rows are keyed by required columns and compared to expected rows. Numeric columns must match within tolerance. Pass threshold is 98% of expected rows matched.</td></tr>
          <tr><td>Numeric</td><td>Single-answer calculations</td><td>The extracted final number is compared with the expected generated value using the configured tolerance.</td></tr>
          <tr><td>JSON facts</td><td>Board-pack output</td><td>The response must be valid JSON, satisfy the schema, and include required facts such as top driver departments.</td></tr>
          <tr><td>Pairwise judge</td><td>Qualitative board-pack comparison</td><td><code>deepseek-v4-pro</code> compares output quality. This is contextual only and is not the main factual pass-rate measure.</td></tr>
        </tbody>
      </table>
      <p>Record grading is tolerant of cosmetic differences such as row order, column-name casing, and extra columns. It is not tolerant of missing keys or wrong numeric values. Duplicate output keys are aggregated before comparison, so the model is judged on the substance of the output rather than incidental row splitting.</p>
      <p>For numeric tasks, the grader extracts the model's final number and compares it with the expected value. For JSON facts, the grader checks schema compliance and required factual content. These checks are useful, but they do not capture every dimension of quality. For example, a board-pack JSON can contain the required facts and still be less persuasive, less concise, or less executive-ready than another answer.</p>
    </section>

    <section id="results">
      <div class="section-label">7. What came out of the run</div>
      <h2>MiniMax-M3 won the pilot, but the shape of the win matters.</h2>
      <p class="lead">The primary result is that MiniMax-M3 did better overall, but the family-level pattern matters more than the total score.</p>
      <p>Both models were strong on clean calculation tasks. The separation appears when the task requires procedural data handling: canonicalizing names, normalizing units, joining multiple files, aggregating duplicates, and preserving missing-side records. That is why the family-level table is more informative than a single pass-rate number.</p>
      <h3>By task family</h3>
      <table>
        <thead><tr><th>Family</th><th>Type</th><th>GLM-5.2</th><th>MiniMax-M3</th><th>Gap</th></tr></thead>
        <tbody>{family_table(by_family)}</tbody>
      </table>

      <div class="two-col">
        <div>
          <h3>By difficulty tier</h3>
          <table>
            <thead><tr><th>Tier</th><th>GLM-5.2</th><th>MiniMax-M3</th></tr></thead>
            <tbody>{tier_table(by_tier)}</tbody>
          </table>
        </div>
        <div>
          <h3>Head-to-head outcomes</h3>
          <table>
            <thead><tr><th>Outcome</th><th>Count</th></tr></thead>
            <tbody>{h2h_table(h2h)}</tbody>
          </table>
        </div>
      </div>

      <h3>Board-pack qualitative pairwise result</h3>
      <p>The automated JSON/fact check passed for both models on every board-pack instance. The pairwise qualitative judge was separate: GLM-5.2 won {pairwise['glm-5.2']} comparisons, MiniMax-M3 won {pairwise['minimax-m3']}, and {pairwise['tie']} were ties.</p>
    </section>

    <section id="interpretation">
      <div class="section-label">8. How I am reading the signal</div>
      <h2>The result is concentrated, not universal.</h2>
      <p>The strongest claim I would make is not "MiniMax-M3 is better at finance" in a broad sense. The more precise claim is that MiniMax-M3 was more reliable in this pilot when the task involved messy, structured finance data. Reconciliation and consolidation are the clearest examples.</p>
      <p>That distinction matters. A finance eval can test many different abilities: domain knowledge, math, data cleaning, coding, presentation writing, judgment, tool use, and consistency. This run mostly stresses exact task completion on generated examples. It says less about long-form advisory work, subjective memo quality, or production integration.</p>
      <div class="prose-grid">
        <div>
          <h3>What the result supports</h3>
          <ul>
            <li>I would make MiniMax-M3 the leading candidate for the next prototype focused on finance data-pipeline assistance.</li>
            <li>I would investigate reconciliation and consolidation more deeply because they produced the largest gaps.</li>
            <li>I would not use clean arithmetic tasks alone to differentiate the models.</li>
          </ul>
        </div>
        <div>
          <h3>What the result does not support</h3>
          <ul>
            <li>It does not prove that MiniMax-M3 is universally better for finance.</li>
            <li>It does not prove that this benchmark is strong enough for procurement or production decisions.</li>
            <li>It does not fully evaluate presentation quality, cost, speed, governance, or real-world data variance.</li>
          </ul>
        </div>
      </div>
    </section>

    <section id="robustness">
      <div class="section-label">9. Where my experiment is weak</div>
      <h2>The tests are useful, but not decision-grade yet.</h2>
      <p class="lead">This is the part I would be most careful about. The current tests are not strong enough for a final decision. They are better described as an initial pilot benchmark.</p>
      <ul class="gap-list">
        <li><strong>Small sample size.</strong> Each included family has only 9 instances: 3 tiers by 3 seeds. That makes family-level percentages coarse and sensitive to a few examples.</li>
        <li><strong>No repeat-run stability test.</strong> I appear to have run each model once per instance. I do not know whether the same model would pass or fail consistently across repeated attempts.</li>
        <li><strong>Synthetic-only data.</strong> The generated tasks are useful for controlled testing, but they do not replace hand-curated examples from real finance workflows.</li>
        <li><strong>Generator ambiguity risk.</strong> The <code>rolling_forecast</code> family exposed a real issue: a generated task can be underspecified. Future runs need an ambiguity audit before any family enters headline scoring.</li>
        <li><strong>Limited failure taxonomy.</strong> The report says whether a task passed, but not enough about why failures happened: unit error, join error, missing row, schema failure, arithmetic error, or artifact-writing failure.</li>
        <li><strong>Limited artifact retention.</strong> The result JSON stores grades and summaries, not every intermediate model-produced file. That makes the report less inspectable than it should be.</li>
        <li><strong>No confidence intervals.</strong> The report gives pass rates and counts but does not quantify uncertainty around those estimates.</li>
        <li><strong>Agent scaffold confound.</strong> Both models ran through <code>opencode run</code>. That is relevant for practical use, but it means the benchmark measures model-via-agent behavior, not raw model completions.</li>
        <li><strong>Presentation quality is under-tested.</strong> Board-pack quality had only 9 pairwise comparisons and depends on an LLM judge. That is not enough for a strong conclusion about executive communication.</li>
      </ul>
    </section>

    <section id="limits">
      <div class="section-label">10. What I would do next</div>
      <h2>The next version should turn this from a pilot into a benchmark.</h2>
      <table>
        <thead><tr><th>Topic</th><th>Current status</th><th>Implication</th></tr></thead>
        <tbody>
          <tr><td>Model routing</td><td>Both models ran through <code>opencode run</code>, but via different provider paths.</td><td>This measures usable model-via-agent performance, not pure raw model completions.</td></tr>
          <tr><td>Excluded family</td><td><code>rolling_forecast</code> was excluded because the prompt omitted the calendar-month starting point for seasonality.</td><td>The full run is reported for transparency, but the headline comparison uses 7 families.</td></tr>
          <tr><td>Full run</td><td>Including the flawed family: MiniMax-M3 {full['minimax-m3'][0]}/{full['minimax-m3'][1]} and GLM-5.2 {full['glm-5.2'][0]}/{full['glm-5.2'][1]}.</td><td>The excluded family depressed both models and did not create the observed model gap.</td></tr>
          <tr><td>Recommended v2</td><td>Increase seeds, add repeat runs, add hand-curated cases, add confidence intervals, and classify failures.</td><td>This would make the report suitable for higher-confidence decision-making.</td></tr>
        </tbody>
      </table>
      <h3>What a stronger v2 should add</h3>
      <p>A stronger second version should expand the number of generated instances, repeat selected runs to measure flakiness, add hand-authored golden cases, report confidence intervals, classify failures, and preserve model artifacts for audit. It should also separate results by capability area: data accuracy, finance reasoning, presentation quality, tool behavior, latency, and cost.</p>
      <p>The most important upgrade is not simply adding more tasks. It is adding better diagnostic power. The next report should make it clear not only which model won, but what each model tends to get wrong and which failure modes are unacceptable for the intended workflow.</p>
    </section>

    <footer>
      Generated from <code>{html.escape(src)}</code>. Regenerate with <code>python3 results/make_web_report.py</code>.
    </footer>
  </main>
</body>
</html>"""

    out = os.path.join(HERE, "eval-report.html")
    with open(out, "w") as f:
        f.write(doc)
    print(f"wrote {out} ({len(doc)} bytes)")


if __name__ == "__main__":
    build()
