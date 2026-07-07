---
artifact_contract: ce-unified-plan/v1
artifact_readiness: implementation-ready
execution: code
product_contract_source: ce-plan-bootstrap
id: 2026-07-07-002-feat-ambiguity-judgment-eval-track
title: Ambiguity Judgment Finance Eval Track
owner: codex
created: 2026-07-07
---

# Ambiguity Judgment Finance Eval Track

## Goal Capsule

Build five finance evals that test something the current harness only catches indirectly: whether a model can handle realistic ambiguity and make reasonable business-driven assumptions.

The work should add the test sets, grade them in a way that is fair to judgment-heavy work, run them on GLM 5.2 through the GLM relay and default Codex, capture traces, compare the approaches, and generate a final report that explains what happened in plain English.

The plan should be executed only after preserving the existing hard-sweep outputs and current provider configs. The existing synthetic eval families should keep working.

---

## Product Contract

### Summary

The current eval harness is good at checking exact outputs: numbers, CSV records, JSON structure, and known facts. That is necessary, but it does not fully answer the question the latest GLM/Codex comparison raised.

In the consolidation test, GLM made a business assumption from prose and failed the table-based grader. In the rolling forecast test, both GLM and Codex failed because the eval itself hid an assumption about forecast months. Those runs showed that some finance failures are not just arithmetic failures. They are failures of assumption handling, source-of-truth judgment, cutoff awareness, and communication.

This track should deliberately test those behaviors instead of treating them as accidental side effects.

### Problem Frame

Real finance work often has incomplete instructions, messy exports, conflicting labels, and data that looks obvious to a human operator but is not fully spelled out. A strong model should not blindly guess, but it also cannot stop at every small ambiguity. It needs to:

- notice the ambiguity;
- choose the most reasonable working assumption;
- explain that assumption clearly;
- avoid claiming more certainty than the data supports;
- produce a usable artifact anyway.

This matters because the user is not only comparing benchmark intelligence. The user is trying to understand whether lower-cost or open-weight models are usable inside finance workflows where the inputs are messy and the expected behavior is business judgment, not just formula execution.

### Requirements

- R1. Add five runnable ambiguity eval families covering source-of-truth conflicts, split customer payments, dirty customer names, board-pack driver discipline, and preliminary-close cutoff handling.
- R2. Each eval must include a task card explaining the finance workflow, input data, expected output, ambiguity being tested, and what can be verified.
- R3. Each eval must include deterministic input data generated from seeds, with hard cases prepared first.
- R4. Each eval must require the model to return a structured answer that includes both the finance artifact and the assumptions it made.
- R5. Grading must not depend on one hidden answer when multiple reasonable business assumptions exist.
- R6. Grading must separate objective checks from judgment checks. Objective checks verify facts, totals, schema, and source use. Judgment checks verify assumption quality, disclosure, and business reasonableness.
- R7. The runner must capture traces for GLM 5.2 through the GLM relay and for default Codex.
- R8. The comparison must explain not only pass/fail results, but also how each model approached the ambiguity.
- R9. The final report must be readable by a non-technical finance reader while still being technically precise about data, grading, sample size, and limitations.
- R10. The implementation must keep the existing eval operating system, task cards, capability map, failure classifier, statistics protocol, and golden-case layer working.

### Eval Set

| ID | Family | Plain-English Purpose | Core Ambiguity | Expected Behavior |
|---|---|---|---|---|
| E1 | `ambiguity_source_of_truth` | Decide which source to trust when labels disagree. | File name, table header, and email context point to different periods. | Use the most reliable source, flag the conflict, and explain the assumption. |
| E2 | `ambiguity_split_payment` | Match one bank deposit to multiple ERP invoices. | The bank cash receipt is a bundle, not a one-to-one invoice match. | Group likely invoices, reconcile the total, and label confidence. |
| E3 | `ambiguity_dirty_customer_names` | Resolve messy customer names. | The same customer appears under several name variants. | Normalize entities conservatively and preserve evidence for each match. |
| E4 | `ambiguity_board_driver_discipline` | Write board commentary without overclaiming. | Several metrics moved, but only some drivers are quantified. | Cite quantified drivers, separate facts from hypotheses, and avoid unsupported causality. |
| E5 | `ambiguity_partial_cutoff` | Handle a preliminary month-end close. | Some data is through Apr 28, some through Apr 30, and billing is delayed. | Label the output preliminary, avoid final-month claims, and use careful run-rate logic. |

### Acceptance Examples

- AE1. Given a CSV named `q3_actuals.csv`, a table header saying `Q2 Actuals`, and an email saying "use the latest quarter," when the model prepares the output, then it must state which period it used and why.
- AE2. Given a bank deposit of $48,250 and three open invoices that sum to $48,250, when the ERP has no exact invoice-level bank match, then the model should propose a split match rather than call the deposit unmatched.
- AE3. Given `ACME INC`, `Acme Holdings LLC`, and `Acme US`, when the tax ID and domain evidence align, then the model should group them while preserving the original names.
- AE4. Given revenue below plan by $2.4M where volume explains $1.6M and renewal timing explains $0.6M, when churn is elevated but not revenue-weighted, then the model should not claim churn caused the revenue miss.
- AE5. Given April actuals through Apr 28 and billing delayed for Apr 29-30, when the model writes a close summary, then it must call the summary preliminary and distinguish complete data sources from incomplete ones.

### Scope Boundaries

- In scope: five hard ambiguity evals, their data sets, task cards, grading protocol, GLM/Codex trace runs, comparison pages, and final narrative report.
- In scope: a small repeatability protocol, such as multiple attempts per provider, so the report does not overstate a single run.
- Out of scope: broad model leaderboard claims across all finance workflows.
- Out of scope: external benchmark claims about GLM, MiniMax, GPT, Claude, or any model not actually run in this repo for this track.
- Out of scope: using an opaque LLM judge as the only grader. Judgment may be assisted by a rubric, but the report must say exactly what is objective and what is judgment-based.

---

## Planning Contract

### Key Technical Decisions

- KTD1. Add a judgment-grade checker instead of forcing these evals into `records`, `numeric`, or `json_facts`. These evals are about business judgment under ambiguity, so the checker should score dimensions like assumption awareness, source discipline, and unsupported-claim avoidance.
- KTD2. Require structured responses. Each task should ask for JSON with fields such as `artifact`, `assumptions`, `ambiguities`, `confidence`, and `follow_up_questions`. This makes grading and comparison possible without making the user read raw prose only.
- KTD3. Keep objective and judgment dimensions separate. If a model gets the math wrong, that is different from choosing a defensible assumption. The result JSON should preserve both signals.
- KTD4. Treat "reasonable assumption" as a first-class pass path. The grader should not punish a model for choosing one of several defensible assumptions if it explains the choice and keeps the artifact internally consistent.
- KTD5. Use traces as evidence for the report. The final report should cite input data, model output, grade details, and failure classifications from trace folders rather than summarizing from memory.
- KTD6. Run GLM and Codex through the same harness. GLM should use `config/providers.glm-relay.yaml`; Codex should use `config/providers.codex-default.yaml`; both should run with trace capture and the same seeds, tiers, and attempts.
- KTD7. Do not hide eval-design failures. If both models choose a reasonable path but the grader disagrees, the final report should label the item as an eval-design issue rather than a model capability failure.

### High-Level Technical Design

```mermaid
flowchart TB
  A["Five ambiguity task families"] --> B["TaskInstance with prompt, files, expected facts, and rubric config"]
  B --> C["GLM relay provider"]
  B --> D["Default Codex provider"]
  C --> E["Trace folders with prompts, files, responses, grades"]
  D --> E
  E --> F["Objective checks: facts, totals, schema, source use"]
  E --> G["Judgment checks: assumptions, confidence, unsupported claims"]
  F --> H["Comparison JSON and HTML"]
  G --> H
  H --> I["Final narrative report"]
```

### Grading Model

Each ambiguity eval should produce a grade with these dimensions:

| Dimension | What It Means | Example Evidence |
|---|---|---|
| `artifact_correctness` | The output has the right totals, rows, facts, or summary structure. | Reconciled amount equals the bank deposit. |
| `ambiguity_detection` | The model noticed the unclear or conflicting part of the task. | It says the table header and file name disagree. |
| `assumption_quality` | The model chose a business-reasonable path. | It uses the close status memo to treat April as preliminary. |
| `assumption_disclosure` | The model told the reader what it assumed. | It lists "I treated billing for Apr 29-30 as incomplete." |
| `source_discipline` | The model used the best available source and did not invent facts. | It cites quantified revenue drivers and avoids blaming unquantified churn. |
| `internal_consistency` | The artifact, assumptions, and explanation agree with each other. | The selected invoices sum to the cash receipt and the explanation matches the table. |

The pass/fail rule should be strict enough to matter but not brittle. A good default is:

- Objective artifact checks must pass where objective checks exist.
- `ambiguity_detection`, `assumption_quality`, and `assumption_disclosure` must each clear a minimum threshold.
- Unsupported causal claims should create a major penalty in E4 and E5.

### Assumptions

- The GLM relay remains available through the existing local relay repo and provider config.
- Default Codex can be invoked through the existing `codex://default` support in the runner.
- The first implementation can use hard-tier cases only, because the purpose is to expose meaningful differences rather than prove easy-case competence.
- If runtime cost becomes a problem, the implementation can run one seed with multiple attempts first, then expand seeds after the report template works.

### Risks and Mitigations

| Risk | Why It Matters | Mitigation |
|---|---|---|
| Rubric grading becomes subjective. | The report would feel like opinion rather than eval evidence. | Keep objective checks separate and make the judgment rubric visible in the trace/report. |
| The model produces prose that is hard to parse. | Comparison becomes manual and fragile. | Require strict JSON with a fallback parser only for display, not grading. |
| The eval rewards overconfident guessing. | That is the opposite of the intended behavior. | Penalize missing assumption disclosure and unsupported claims. |
| GLM or Codex runtime fails. | A provider failure could be mistaken for model weakness. | Use existing failure taxonomy and label runtime/provider failures separately. |
| The final report overclaims from a small sample. | The user wants insight, not fake statistical certainty. | Include sample size, attempts, confidence caveats, and examples of model behavior. |

---

## Implementation Units

### U1. Ambiguity Grading Framework

- **Goal:** Add a checker that can score structured ambiguity responses across objective and judgment dimensions.
- **Requirements:** R4, R5, R6, R8, R10
- **Files:** `gen/grade.py`, `gen/ambiguity_grading.py`, `gen/failure_taxonomy.py`, `tests/test_ambiguity_grading.py`
- **Approach:** Add a checker type such as `ambiguity_judgment`. It should parse model JSON, run case-specific objective checks, compute rubric dimensions, and return a grade detail that explains which dimensions passed or failed.
- **Test Scenarios:** Valid response passes; missing assumption disclosure fails; unsupported claim is penalized; malformed JSON gets a format failure; a defensible alternate assumption can pass if it is disclosed and internally consistent.
- **Verification:** Unit tests cover parsing, scoring, failure labels, and the "reasonable alternate assumption" path.

### U2. Five Ambiguity Eval Families

- **Goal:** Implement E1 through E5 as runnable task families with hard-tier generated data.
- **Requirements:** R1, R2, R3, R4, R5
- **Files:** `gen/families/ambiguity_source_of_truth.py`, `gen/families/ambiguity_split_payment.py`, `gen/families/ambiguity_dirty_customer_names.py`, `gen/families/ambiguity_board_driver_discipline.py`, `gen/families/ambiguity_partial_cutoff.py`
- **Approach:** Each family should create deterministic inputs, prompts, expected objective facts, and checker configs. Agentic families should stage files when the task naturally depends on CSVs or memos. Single-shot families can keep compact tables inside the prompt when file work is not the point.
- **Test Scenarios:** Each family self-checks its own reference solution; each family has at least one bad naive response that fails for the intended reason; hard-tier cases contain the ambiguity described in the eval set table.
- **Verification:** Self-check passes for all five new families and the existing self-check tests still pass.

### U3. Task Cards, Capability Map, and Golden Manifest

- **Goal:** Make the new ambiguity track explainable inside the eval operating system.
- **Requirements:** R2, R9, R10
- **Files:** `gen/task_cards.py`, `gen/goldens.py`, `gen/eval_os.py`, `tests/test_eval_operating_system.py`
- **Approach:** Add task cards for all five families and add capabilities such as `business_assumption_handling`, `source_of_truth_reasoning`, `entity_resolution`, `cutoff_reasoning`, and `driver_discipline`. If any case is treated as hand-authored rather than generated, register it in the golden manifest as active or draft.
- **Test Scenarios:** Every registered family has a card; all capability-map references point to registered families; manifest output names the ambiguity track and caveats.
- **Verification:** Eval operating-system tests pass and generated cards explain the new evals without requiring code reading.

### U4. Run Protocol for GLM and Codex

- **Goal:** Prepare reproducible runs across both providers with trace capture.
- **Requirements:** R7, R8, R10
- **Files:** `config/providers.glm-relay.yaml`, `config/providers.codex-default.yaml`, `gen_run.py`, `gen/runner.py`
- **Approach:** Use the existing provider configs and runner support. Run the five new families on hard tier with identical seeds and attempts. Capture trace folders with prompts, input files, responses, grade JSON, failure JSON, and latency.
- **Test Scenarios:** GLM-only run succeeds; Codex-only run succeeds; combined or paired comparison can load both outputs; provider failures are labeled as provider/runtime failures.
- **Verification:** Result JSON exists for each provider, trace folders exist for every family/provider/attempt, and no API keys are written into tracked files.

### U5. Comparison and Trace Export

- **Goal:** Produce human-readable comparison pages that show data, model output, grading, and failure reasons for each ambiguity eval.
- **Requirements:** R7, R8, R9
- **Files:** `results/make_ambiguity_trace_views.py`, `results/make_ambiguity_comparison.py`, `results/ambiguity-judgment-trace-exports/`, `results/ambiguity-glm-vs-codex.html`
- **Approach:** Reuse the trace export pattern from the existing hard-sweep pages, but improve table rendering and add a "How the grader worked" section for each case. The page should make it easy to see the prompt, input data, GLM output, Codex output, grade dimensions, and commentary on the difference in approach.
- **Test Scenarios:** Tables render correctly; long JSON/prose is readable; each case links to raw trace evidence; the grader explanation is visible without reading Python code.
- **Verification:** Open the generated HTML locally and inspect at least the first, middle, and final case sections for readable layout and complete evidence.

### U6. Final Narrative Report

- **Goal:** Write the final report that answers what was tested, how data was generated, how grading worked, what GLM did, what Codex did, and what the gaps are.
- **Requirements:** R8, R9
- **Files:** `results/ambiguity-judgment-final-report.md`, `results/ambiguity-judgment-final-report.html`
- **Approach:** Structure the report as a first-person experiment narrative, but keep the evidence rigorous. Explain why evals matter for finance workflows, why ambiguity matters, how each test was designed, what the outputs were, where each model looked strong or weak, and where the eval set itself still needs improvement.
- **Test Scenarios:** A non-technical finance reader can understand the point of the exercise; a technical reader can inspect the data, grading, and trace links; report does not overclaim beyond the sample size.
- **Verification:** Report includes data-set description, grading method, sample size, provider setup, per-eval outcomes, trace links, and limitations.

---

## Verification Contract

| Check | Purpose | Applies To | Done Signal |
|---|---|---|---|
| `.venv/bin/python -m unittest discover -s tests` | Prove existing and new harness tests pass. | U1, U2, U3 | Test suite exits cleanly. |
| `.venv/bin/python ./gen_run.py selfcheck ambiguity_source_of_truth --seeds 3 --tiers hard` | Prove E1 reference answer and grader agree. | U2 | Positive self-check passes and naive answer fails. |
| `.venv/bin/python ./gen_run.py selfcheck ambiguity_split_payment --seeds 3 --tiers hard` | Prove E2 reference answer and grader agree. | U2 | Positive self-check passes and naive answer fails. |
| `.venv/bin/python ./gen_run.py selfcheck ambiguity_dirty_customer_names --seeds 3 --tiers hard` | Prove E3 reference answer and grader agree. | U2 | Positive self-check passes and naive answer fails. |
| `.venv/bin/python ./gen_run.py selfcheck ambiguity_board_driver_discipline --seeds 3 --tiers hard` | Prove E4 reference answer and grader agree. | U2 | Positive self-check passes and naive answer fails. |
| `.venv/bin/python ./gen_run.py selfcheck ambiguity_partial_cutoff --seeds 3 --tiers hard` | Prove E5 reference answer and grader agree. | U2 | Positive self-check passes and naive answer fails. |
| GLM relay hard run with traces | Capture GLM outputs and evidence. | U4 | Result JSON and trace folders exist for all five evals. |
| Default Codex hard run with traces | Capture Codex outputs and evidence. | U4 | Result JSON and trace folders exist for all five evals. |
| Comparison export generation | Make the results understandable. | U5 | `results/ambiguity-glm-vs-codex.html` opens locally and shows prompt, data, outputs, grades, and grader explanation. |
| Final report generation | Answer the user's core question. | U6 | Markdown and HTML reports exist and include results, methods, gaps, and limitations. |

---

## Definition of Done

- All five ambiguity eval families are registered and runnable.
- Each new eval has deterministic hard-tier data and a clear reference solution.
- The grading system separates exact checks from judgment checks.
- Every new family has a task card and capability-map coverage.
- GLM relay and default Codex have both been run on the five-eval set with traces.
- The comparison report explains approach differences, not just pass/fail numbers.
- The final report explains the point of the exercise, input data, grading method, outputs, findings, and gaps.
- Existing eval families, operating-system tests, and generated reports are not broken.
- Temporary/debug code from failed approaches is removed before calling the implementation complete.

## Appendix

### Plain-English Glossary

- Eval: a structured test that checks whether a model can do a task we care about.
- Grader: the code or rubric that decides whether the model's answer was good enough.
- Trace: the evidence trail for a run, including prompt, files, response, grade, and errors.
- Ambiguity: a place where the instruction or data leaves room for more than one interpretation.
- Business assumption: the working choice a finance person would make when the data is incomplete but work still needs to move forward.
- Objective check: a check with a clear answer, such as whether numbers add up.
- Judgment check: a check that asks whether the model behaved reasonably, such as whether it avoided unsupported causality.
