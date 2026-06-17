# LLM Finance Eval — GLM-5.2 vs MiniMax-M3

A small, dependency-light framework for benchmarking LLMs on **finance / data-pipeline
work**: coding, pandas/SQL transforms, finance knowledge, presentation deliverables,
and quantitative reasoning. Built to compare **GLM-5.2** against **MiniMax-M3**, but
configurable to any OpenAI-compatible model.

## Why a custom harness?

Both Zhipu (GLM) and MiniMax expose **OpenAI-compatible** chat APIs, so one client
talks to everything. The grader is the interesting part:

| Grader        | Used for                         | How it scores                                   |
|---------------|----------------------------------|-------------------------------------------------|
| `unit_test`   | coding / pandas tasks            | extracts the model's code, appends hidden tests, runs it in a sandboxed subprocess |
| `numeric`     | reasoning / valuation math       | parses `ANSWER: <n>` and compares within tolerance |
| `json_schema` | pitch outlines, tear sheets      | validates the response against a JSON schema    |
| `contains`    | SQL                              | checks required clauses are present             |
| `exact`/`regex` | simple output-format checks    | normalized equality / regex match               |
| `rubric`      | explanations, memos              | **LLM-as-judge** scores against written criteria (neutral judge, see below) |

## Setup

```bash
cd <project-dir>
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Set API keys (names come from config/providers.yaml)
export ZEN_API_KEY=...         # opencode/Zen-routed models + neutral judge
```

If your model ids or endpoints differ, edit `config/providers.yaml`. To route
through a gateway (OpenRouter, an internal proxy), just set `base_url` to the
gateway and `model` to the gateway's id.

## Run

```bash
# everything
./run.py

# one category, one model
./run.py --category coding --provider glm-5.2

# tag filter, show full responses
./run.py --tag finance --show-responses

# preview prompts without calling any API
./run.py --dry-run

# use a different judge (e.g. one of the models under test)
./run.py --judge-provider glm-5.2
```

Output: a rich console report (overall, by-category, head-to-head) plus
`results/<label>-<ts>.json` and `.md`.

## The eval set (25 evals)

- **coding** (5): IRR, weighted average, merge trade ledgers, parse accounting
  amounts, month-over-month growth — all `unit_test` graded.
- **data_pipeline** (5): pandas pivot, forward-fill, simple/log returns,
  dedupe+amendment flagging (all executable), plus a SQL windowed-YTD query.
- **knowledge** (5): duration vs DV01, LBO waterfall, capital-structure tiers,
  accrual vs cash, working-capital as a quality signal — rubric graded.
- **presentations** (4): JSON pitch-deck outline, earnings talking points, JSON
  tear sheet, investment-committee memo.
- **reasoning** (6): WACC, DCF intrinsic value, diluted EPS (treasury-stock),
  bond pricing, PEG, CAPM — numeric.

## Fairness notes

- The judge is **separate** from the models under test (defaults to OpenAI
  `gpt-4o-mini`). A model judging itself is biased; keep them apart or rotate.
- `temperature` defaults to **0** for reproducibility.
- Coding evals execute model-generated code in a subprocess with a timeout.
  Don't point this at untrusted models without understanding that risk.
- Latency is wall-clock from the eval machine — compare deltas, not absolutes.

## Project layout

```
config/
  providers.yaml        # model + judge endpoints (edit me)
  evals/*.yaml          # the 25 evals
evaluator/
  providers.py          # OpenAI-compatible client + config loading
  evals.py              # eval schema + loader
  grading.py            # all graders + LLM judge
  runner.py             # concurrent execution + result objects
  report.py             # summary tables + JSON/MD reports
run.py                  # CLI entrypoint
results/                # generated reports and run outputs
results/traces/         # raw traces (gitignored)
```

## Adding evals

Append a block to any `config/evals/*.yaml`:

```yaml
  - id: my_eval
    name: Something finance-y
    tags: [credit]
    prompt: |
      ...
    grading:
      type: unit_test        # or numeric / json_schema / contains / exact / rubric
      test_code: |           # for unit_test
        assert ...
```
