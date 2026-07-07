# LLM Finance Evals

This repo is a finance-focused eval harness for comparing language models on work that resembles real FP&A, accounting, reconciliation, and reporting workflows.

The main path is the generator-based harness in `gen_run.py`. It creates deterministic task instances, grades them against exact answers, and can capture traces so failures can be inspected instead of guessed at.

## Why This Exists

Frontier models are broadly capable, but finance work is full of edge cases: joins, cutoff dates, rollforwards, reconciliations, CSV artifacts, and management narratives. A general benchmark score does not tell you whether a model can do those jobs reliably inside an agent scaffold.

This harness asks a narrower question:

Can this model complete specific finance workflows, produce the expected artifact, and do it repeatedly enough that we trust the result?

## Current Eval Set

The current eval set has eight generated task families plus one active golden case:

| Family | Workflow | Mode | Checker |
|---|---|---|---|
| `golden_bank_erp_recon` | Golden bank-to-ERP cash reconciliation | agentic | records |
| `reconciliation` | Tie two ledgers and identify breaks | agentic | records |
| `consolidation` | Consolidate entity-level financials | agentic | records |
| `period_alignment` | Map activity to the correct fiscal period | agentic | records |
| `variance_waterfall` | Build a variance bridge from drivers | agentic | records |
| `board_variance_pack` | Produce an executive variance summary | single | JSON facts |
| `rolling_forecast` | Update a forecast from assumptions | single | numeric |
| `share_rollforward` | Calculate ending share count | single | numeric |
| `cash_conversion` | Calculate working-capital cash conversion | single | numeric |

Each generated family can create easy, medium, and hard cases. The golden case uses a fixed, hand-authored realistic input package. In both paths, the expected answer is known exactly, so the harness can self-check whether its own grader accepts the correct answer.

## Eval Operating System

The repo now includes an operating-system layer around the raw evals:

- Task cards explain what each task family is testing, why it matters, what inputs it uses, and where the gaps are.
- A capability map links task families to broader skills like joins, artifact creation, period reasoning, finance arithmetic, and management narrative.
- A failure classifier labels failed runs as runtime, scaffold, format, artifact, content, or reasoning failures.
- A reliability protocol reports pass-rate confidence intervals, repeated-attempt behavior, latency, and failure mix.
- A golden-case manifest defines realistic future cases that should sit beside generated synthetic tasks.

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Set keys used by config/providers.yaml when running live providers.
export ZEN_API_KEY=...
```

## Useful Commands

Self-check one family:

```bash
.venv/bin/python ./gen_run.py selfcheck reconciliation --seeds 3 --tiers easy med hard
```

Inspect a generated case:

```bash
.venv/bin/python ./gen_run.py sample reconciliation --tier hard --seed 2 --files
```

Emit task cards and the capability map:

```bash
.venv/bin/python ./gen_run.py cards --out results/eval-cards
```

Emit the operating-system manifest:

```bash
.venv/bin/python ./gen_run.py manifest --profile pilot --out results/eval-operating-system
```

Emit the golden-case manifest:

```bash
.venv/bin/python ./gen_run.py goldens --out results/golden-cases
```

Run a traced provider comparison:

```bash
.venv/bin/python ./gen_run.py run \
  --profile pilot \
  --seeds 4 \
  --attempts 1 \
  --trace \
  --label pilot
```

For a more publication-grade run, use more seeds, more attempts, and traces:

```bash
.venv/bin/python ./gen_run.py run \
  --profile release \
  --seeds 12 \
  --attempts 3 \
  --trace \
  --label release
```

## How To Read Results

Do not read one blended score as the whole story. Look at:

- Pass rate by family.
- Pass rate by difficulty.
- Failure mix by provider.
- Trace evidence for failed agentic tasks.
- Confidence intervals, especially when sample size is small.
- Whether repeated attempts reveal flaky behavior.

A model can be strong overall and still brittle in a specific finance workflow. That is the point of running these evals.

## Known Limits

- Most current tasks are generated synthetic cases, not real company files.
- Self-check proves the grader accepts the known answer; it does not prove the task is realistic.
- Agentic failures can come from the model, the opencode scaffold, file permissions, or artifact handling.
- `rolling_forecast` has been flagged as needing golden-case review before strong public claims.
- The golden-case layer is a manifest today; active golden cases still need source artifacts and calibrated grading.
