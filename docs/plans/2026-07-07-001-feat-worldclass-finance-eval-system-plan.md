---
artifact_contract: ce-unified-plan/v1
artifact_readiness: implementation-ready
execution: code
product_contract_source: ce-plan-bootstrap
id: 2026-07-07-001-feat-worldclass-finance-eval-system
title: World-Class Finance Eval Operating System
owner: codex
created: 2026-07-07
---

# World-Class Finance Eval Operating System

## Goal Capsule

Turn the current finance eval harness from a set of generated tasks into an operating system for judging finance models. The result should explain what each task tests, which finance capability it maps to, why failures happened, how reliable the results are, and where the eval still has gaps.

## Problem Frame

The current project already has useful finance task families and automatic graders. It can self-check generated answers and run providers head-to-head. The gap is that a reader still has to infer too much:

- What exact finance skill each task is testing.
- Whether a task is realistic, synthetic, or a golden real-world case.
- Whether a model failed because of reasoning, artifact creation, format, tool use, or runtime scaffold issues.
- Whether a reported win is robust or just noise from a small sample.
- Which finance tracks are covered today and which are still missing.

This work adds that missing layer without replacing the existing generator-based harness.

## Requirements

- Add a repo-level eval operating system that can describe the eval set, not just run it.
- Add task cards for every current task family.
- Add a capability map that links task families to finance workflow capabilities.
- Add a failure reason classifier that separates model errors from tool/runtime/scaffold errors.
- Add reliability and statistics summaries for pass rates, confidence intervals, repeated attempts, and failure mix.
- Add a golden case layer so hand-authored realistic cases can sit beside generated synthetic cases.
- Add new finance track definitions for future expansion.
- Keep current self-checks and generated-family behavior working.
- Prefer plain-English outputs that are readable by a non-specialist while remaining technically precise.

## Key Technical Decisions

### KTD-001: Metadata First, Not Prompt Rewrites

The task families already work. The first improvement should be a metadata and reporting layer around them rather than rewriting prompts. This gives us immediate clarity and preserves the existing self-check evidence.

### KTD-002: Failure Classification Is Post-Grading

The classifier should run after each provider response is graded. It should use the checker type, grade detail, runtime error, and trace presence to label the most likely failure reason. It should not change the score.

### KTD-003: Reliability Statistics Are Descriptive

The first statistics layer should report confidence intervals and repeated-attempt behavior without pretending the sample is larger than it is. It should help the reader understand uncertainty instead of hiding it.

### KTD-004: Golden Cases Are a Layer

Golden cases should be introduced as a manifest and track system first. They should not be mixed invisibly into generated synthetic tasks. The report must say whether a case is synthetic generated, golden hand-authored, or future planned.

## Implementation Units

### U1: Eval Operating System

Add shared metadata describing profiles, tracks, current families, and operating modes.

Files:

- `gen/eval_os.py`
- `gen_run.py`

Acceptance:

- CLI can emit an eval operating-system manifest.
- Manifest includes current families, tracks, profiles, and caveats.

### U2: Task Cards and Capability Map

Add task cards for all eight current families and a capability map that explains what is being tested.

Files:

- `gen/task_cards.py`
- `gen_run.py`

Acceptance:

- Every registered family has a task card.
- CLI can write task cards as JSON and Markdown.
- Missing cards fail a local unit test.

### U3: Failure Reason Classifier

Classify each provider result into a readable failure reason.

Files:

- `gen/failure_taxonomy.py`
- `gen/runner.py`
- `gen_run.py`

Acceptance:

- Run JSON includes per-provider failure classifications.
- Trace folders include `failure.json`.
- Classifier distinguishes runtime/tool errors, missing artifacts, parse failures, numeric misses, record mismatches, JSON fact failures, and passes.

### U4: Reliability and Statistics Protocol

Add descriptive statistics for pass rates, confidence intervals, repeated attempts, and failure mix.

Files:

- `gen/statistics.py`
- `gen_run.py`

Acceptance:

- Run JSON summary includes provider-level and family-level statistics.
- Markdown report includes a concise reliability section.
- CLI supports repeated attempts per generated instance.

### U5: Golden Case Layer and New Finance Tracks

Add a manifest for golden cases and define the next finance tracks.

Files:

- `gen/goldens.py`
- `gen_run.py`

Acceptance:

- CLI can emit a golden-case manifest.
- Manifest marks initial cases as planned, draft, or active.
- Tracks distinguish today’s generated evals from future golden cases.

### U6: Documentation and Verification

Update top-level docs and add tests for the new operating-system layer.

Files:

- `README.md`
- `tests/test_eval_operating_system.py`

Acceptance:

- Unit tests pass.
- Current representative self-check still passes.
- README explains the generated evals, task cards, failure classifier, reliability protocol, and golden case layer.

## Verification Contract

Run:

- `.venv/bin/python -m unittest discover -s tests`
- `.venv/bin/python ./gen_run.py cards --out results/eval-cards`
- `.venv/bin/python ./gen_run.py goldens --out results/golden-cases`
- `.venv/bin/python ./gen_run.py manifest --out results/eval-operating-system`
- `.venv/bin/python ./gen_run.py selfcheck reconciliation --seeds 3 --tiers easy med hard`

## Definition of Done

- The repo contains a plan, implementation, tests, and generated documentation artifacts.
- A reader can understand what the eval is testing without reading the generator code.
- A result file can explain not just who won, but why failures happened and how reliable the result is.
- The implementation does not revert or overwrite existing reports, notes, or ideation files.
