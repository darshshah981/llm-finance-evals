# Eval Operating System

Generated: 2026-07-07T12:35:19

## Run Profile

- Name: `pilot`
- Purpose: Compare models directionally and inspect failure modes.
- Recommended seeds: 4
- Recommended attempts: 1
- Requires traces: True

## Tracks

### Close and controls

Status: covered

Can the model keep ledgers, periods, and entities straight?

Families: `golden_bank_erp_recon`, `reconciliation`, `consolidation`, `period_alignment`

### Management reporting

Status: covered

Can the model turn finance data into an explainable management view?

Families: `variance_waterfall`, `board_variance_pack`, `rolling_forecast`

### Equity and capital markets

Status: covered

Can the model reason through share-count movements?

Families: `share_rollforward`

### Working capital

Status: covered

Can the model calculate operational cash metrics correctly?

Families: `cash_conversion`

### Filings and disclosures

Status: planned

Can the model extract and reconcile facts from realistic filing excerpts?

Families: none yet

### Forecast model maintenance

Status: planned

Can the model update a working model without breaking formulas or assumptions?

Families: none yet

### Audit and evidence

Status: planned

Can the model produce traceable workpapers and tie-outs?

Families: none yet

## Caveats

- Most current tasks are generated synthetic cases, not real company files.
- A passing self-check proves the grader accepts the known answer; it does not prove the eval is realistic.
- Agentic failures can come from the model, the tool scaffold, file permissions, or artifact handling.
- Small samples should be read as directional until repeated across more seeds and attempts.
- Scores should be interpreted by task family, not only as one blended leaderboard number.
