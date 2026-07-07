# Golden Finance Cases

Track realistic finance cases that supplement generated synthetic tasks.

## Bank statement to ERP cash reconciliation

- ID: `golden-recon-bank-erp-001`
- Track: `close-and-controls`
- Status: `active`
- Source type: anonymized real-world style workpaper
- Runnable family: `golden_bank_erp_recon`

Why this is golden: It tests the messy matching, timing differences, and explanation quality that synthetic ledgers only approximate.

Expected answer shape: CSV break schedule plus short reviewer note.

Grading method: records checker for break schedule; reviewer note remains future work.

Gap closed: Realistic reconciliation messiness and reviewer-facing explanation.

## SaaS board pack variance narrative

- ID: `golden-board-pack-saas-001`
- Track: `management-reporting`
- Status: `planned`
- Source type: hand-authored realistic board pack
- Runnable family: not yet implemented

Why this is golden: It tests whether the model can choose the few facts that matter rather than reciting every number.

Expected answer shape: JSON fact object and one-page memo.

Grading method: json_facts for required facts, pairwise judge for memo usefulness, human calibration set.

Gap closed: Narrative quality and executive relevance.

## 10-Q disclosure tie-out

- ID: `golden-10q-disclosure-tieout-001`
- Track: `filings-and-disclosures`
- Status: `planned`
- Source type: public filing excerpt plus synthetic support schedule
- Runnable family: not yet implemented

Why this is golden: It connects filing language, numbers, and support schedules instead of testing arithmetic in isolation.

Expected answer shape: JSON list of tied facts, exceptions, and source references.

Grading method: json schema, numeric tolerance checks, citation presence checks.

Gap closed: Disclosure extraction, source grounding, and evidence traceability.

## Rolling forecast model update

- ID: `golden-forecast-model-update-001`
- Track: `forecast-model-maintenance`
- Status: `planned`
- Source type: synthetic spreadsheet modeled after real FP&A workflow
- Runnable family: not yet implemented

Why this is golden: It tests whether the model can update an artifact without breaking formulas or assumptions.

Expected answer shape: Updated workbook plus change log.

Grading method: spreadsheet formula checks, numeric outputs, and change-log fact checks.

Gap closed: Workbook maintenance instead of prompt-only forecasting.

## PBC support tie-out

- ID: `golden-audit-pbc-tieout-001`
- Track: `audit-and-evidence`
- Status: `planned`
- Source type: hand-authored audit support package
- Runnable family: not yet implemented

Why this is golden: It tests whether the model can create a traceable evidence trail, not just the final number.

Expected answer shape: Workpaper table with source references and exception flags.

Grading method: records checker for tie-out, citation checks for evidence, human review for sufficiency.

Gap closed: Auditability and evidence-backed finance work.
