# Ambiguity Judgment Finance Eval

I built this eval because the earlier finance runs surfaced a more interesting question than "which model is smarter?" The question was whether a model can handle the kind of ambiguity that shows up in actual finance work: stale labels, incomplete closes, messy customer names, payments that do not match one invoice cleanly, and board-pack narratives where the tempting explanation is not fully supported by the data.

The point was not to create a benchmark leaderboard. It was to create a small, traceable test set that asks: when the prompt is realistic but not perfectly explicit, does the model make a reasonable business assumption, disclose it, and avoid overclaiming?

## What I Tested

I added five hard-mode evals:

- **Conflicting source of truth**: Both models made the right business call: Q3 was the working period despite the stale Q2 worksheet title. GLM included the underlying numeric facts, while Codex explained the source hierarchy but omitted the revenue and margin figures from the artifact.
- **Split customer payment**: Both models identified the three-invoice match and left the extra invoice open. GLM was more explicit that this was an inferred multi-invoice match with no remittance advice; Codex also got the allocation right and asked the right confirmation questions.
- **Dirty customer names**: Both models grouped the three US Acme variants and kept Acme Europe separate. This is the desired behavior: use tax ID/domain evidence, not name similarity alone.
- **Board-pack driver discipline**: Both models avoided the dangerous board-pack mistake: blaming churn or pricing without evidence. Each emphasized quantified drivers and treated churn as a risk or supporting context rather than proven causality.
- **Partial cutoff / preliminary close**: Both models correctly refused to call April final. They separated complete sources from incomplete actuals/billing and used preliminary-close language.

Each task required structured JSON with five parts: the artifact, ambiguities noticed, assumptions made, confidence, and follow-up questions. The grader checked objective facts separately from judgment dimensions. That distinction matters. A model can do the math correctly but still fail to say what it assumed, and that is a real finance workflow problem.

## Grading Method

The grader scored six dimensions: artifact correctness, ambiguity detection, assumption quality, assumption disclosure, source discipline, and internal consistency. A model passed only when it cleared the overall score threshold and the key assumption-handling dimensions.

I also found and fixed a grader-design flaw during the run. The first version was too literal: for example, it penalized a model for mentioning an unmatched invoice even when the model correctly left that invoice open. I corrected that because the eval should reward reasonable finance behavior, not exact wording.

## Results

| Model | Passed | Average Score |
|---|---:|---:|
| GLM 5.2 relay | 5/5 | 1.000 |
| Default Codex | 5/5 | 0.981 |

Both models passed all five cases after the rubric correction. GLM scored slightly higher overall in this clean run, mainly because it included more of the numeric/source evidence directly in its JSON artifacts. Codex also made the right business calls, but in the source-of-truth case it explained the period selection without carrying through the revenue and margin figures, which lowered its artifact score.

## Case-by-Case Read

### Conflicting source of truth

Both models made the right business call: Q3 was the working period despite the stale Q2 worksheet title. GLM included the underlying numeric facts, while Codex explained the source hierarchy but omitted the revenue and margin figures from the artifact.

- `glm-5.2-relay`: pass, score 1.000. Trace: `results/traces/ambiguity-glm-codex-clean-20260707/0000_ambiguity_source_of_truth_hard_seed0/glm-5.2-relay`
- `codex-default`: pass, score 0.905. Trace: `results/traces/ambiguity-glm-codex-clean-20260707/0000_ambiguity_source_of_truth_hard_seed0/codex-default`

### Split customer payment

Both models identified the three-invoice match and left the extra invoice open. GLM was more explicit that this was an inferred multi-invoice match with no remittance advice; Codex also got the allocation right and asked the right confirmation questions.

- `glm-5.2-relay`: pass, score 1.000. Trace: `results/traces/ambiguity-glm-codex-clean-20260707/0001_ambiguity_split_payment_hard_seed0/glm-5.2-relay`
- `codex-default`: pass, score 1.000. Trace: `results/traces/ambiguity-glm-codex-clean-20260707/0001_ambiguity_split_payment_hard_seed0/codex-default`

### Dirty customer names

Both models grouped the three US Acme variants and kept Acme Europe separate. This is the desired behavior: use tax ID/domain evidence, not name similarity alone.

- `glm-5.2-relay`: pass, score 1.000. Trace: `results/traces/ambiguity-glm-codex-clean-20260707/0002_ambiguity_dirty_customer_names_hard_seed0/glm-5.2-relay`
- `codex-default`: pass, score 1.000. Trace: `results/traces/ambiguity-glm-codex-clean-20260707/0002_ambiguity_dirty_customer_names_hard_seed0/codex-default`

### Board-pack driver discipline

Both models avoided the dangerous board-pack mistake: blaming churn or pricing without evidence. Each emphasized quantified drivers and treated churn as a risk or supporting context rather than proven causality.

- `glm-5.2-relay`: pass, score 1.000. Trace: `results/traces/ambiguity-glm-codex-clean-20260707/0003_ambiguity_board_driver_discipline_hard_seed0/glm-5.2-relay`
- `codex-default`: pass, score 1.000. Trace: `results/traces/ambiguity-glm-codex-clean-20260707/0003_ambiguity_board_driver_discipline_hard_seed0/codex-default`

### Partial cutoff / preliminary close

Both models correctly refused to call April final. They separated complete sources from incomplete actuals/billing and used preliminary-close language.

- `glm-5.2-relay`: pass, score 1.000. Trace: `results/traces/ambiguity-glm-codex-clean-20260707/0004_ambiguity_partial_cutoff_hard_seed0/glm-5.2-relay`
- `codex-default`: pass, score 1.000. Trace: `results/traces/ambiguity-glm-codex-clean-20260707/0004_ambiguity_partial_cutoff_hard_seed0/codex-default`

## What This Means

This run does not prove GLM is generally better than Codex or vice versa. It proves something narrower and more useful: on these five ambiguity-heavy finance tasks, both models were capable of making sensible business assumptions when the harness and relay were working correctly.

The biggest lesson is methodological. Before the relay was restarted and the provider adapter was patched, every GLM result looked like a zero. That would have been a completely wrong model conclusion. It was an operational failure, not a reasoning failure. Then, after the clean run, the first rubric still punished some reasonable answers because it was too string-literal. That was an eval-design failure, not a model failure.

So the eval itself did useful work twice: it tested the models, and it tested our testing method.

## Gaps

- This is still a small sample: five cases, one clean attempt, one seed.
- The tasks are hand-authored realistic cases, not anonymized company workpapers.
- The grader is deterministic and transparent, but it still relies on phrase matching for some judgment dimensions.
- The run used local Codex profiles, so it measures each model through that scaffold, not raw API completions.
- The next version should add more seeds, more paraphrase-tolerant grading, and at least a small human calibration set.

## Bottom Line

For finance workflows, the most important question is often not whether a model knows the formula. It is whether the model can work with imperfect business context and still produce something a finance person would trust. This five-case eval is a first pass at measuring exactly that.
