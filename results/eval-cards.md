# Finance Eval Task Cards

## Board variance summary

- Family: `board_variance_pack`
- Track: `management-reporting`
- Mode: `single`
- Checker: `json_facts`

Summarize key business movements for an executive audience.

Why it matters: Finance models must communicate clearly, not only calculate correctly.

Tests:

- fact selection
- structured narrative
- JSON schema following
- finance explanation

Verifiable dimensions:

- schema validity
- required fact coverage
- instruction following

Known gaps:

- Fact presence is easier to grade than narrative quality.
- Pairwise judging is still optional.

## Cash conversion cycle

- Family: `cash_conversion`
- Track: `working-capital`
- Mode: `single`
- Checker: `numeric`

Calculate cash conversion metrics from working-capital assumptions.

Why it matters: Working-capital metrics reveal whether accounting profit is turning into cash.

Tests:

- DSO/DIO/DPO logic
- formula selection
- numeric extraction

Verifiable dimensions:

- formula use
- final number
- tolerance

Known gaps:

- Does not yet require source-table extraction or multi-period trend analysis.

## Entity consolidation

- Family: `consolidation`
- Track: `close-and-controls`
- Mode: `agentic`
- Checker: `records`

Combine subsidiary-level financials into a consolidated view.

Why it matters: Consolidation errors flow directly into management reporting and external reporting.

Tests:

- entity mapping
- currency or ownership-like adjustments
- aggregation
- structured output

Verifiable dimensions:

- grouping keys
- totals
- row completeness
- CSV parseability

Known gaps:

- Does not yet include real consolidation systems or intercompany eliminations at full complexity.

## Period alignment

- Family: `period_alignment`
- Track: `close-and-controls`
- Mode: `agentic`
- Checker: `records`

Align fiscal periods and transaction dates before comparing results.

Why it matters: A correct calculation is still wrong if the model puts it in the wrong month or quarter.

Tests:

- calendar reasoning
- period mapping
- cutoff logic
- artifact creation

Verifiable dimensions:

- period labels
- cutoff dates
- row counts
- numeric totals

Known gaps:

- Needs more real-world fiscal calendars and restatement scenarios.

## Ledger reconciliation

- Family: `reconciliation`
- Track: `close-and-controls`
- Mode: `agentic`
- Checker: `records`

Tie transactions from two ledgers and explain breaks.

Why it matters: Finance teams spend a large amount of time tying systems that should agree but often do not.

Tests:

- joining messy records
- duplicate handling
- break identification
- CSV artifact creation

Verifiable dimensions:

- record keys
- numeric tolerances
- missing breaks
- artifact format

Known gaps:

- Synthetic ledgers are cleaner than real ERP exports.
- Does not yet test reviewer-style narrative explanations.

## Rolling forecast

- Family: `rolling_forecast`
- Track: `management-reporting`
- Mode: `single`
- Checker: `numeric`

Update a forecast from actuals and recent run-rate information.

Why it matters: Forecast maintenance is a common place where small assumption errors become large planning errors.

Tests:

- forecast math
- assumption application
- numeric answer extraction

Verifiable dimensions:

- final number
- tolerance
- difficulty scaling

Known gaps:

- Earlier report analysis flagged prompt ambiguity risk; this family needs golden-case review before public claims.

## Share rollforward

- Family: `share_rollforward`
- Track: `equity-and-capital-markets`
- Mode: `single`
- Checker: `numeric`

Move from beginning to ending shares after issuances, buybacks, and equity events.

Why it matters: Share count mistakes affect EPS, valuation, and investor-facing reporting.

Tests:

- rollforward arithmetic
- sign handling
- capital markets vocabulary

Verifiable dimensions:

- final number
- tolerance
- event inclusion

Known gaps:

- Does not yet test weighted-average shares or diluted-share mechanics.

## Variance waterfall

- Family: `variance_waterfall`
- Track: `management-reporting`
- Mode: `agentic`
- Checker: `records`

Bridge actuals to plan by explaining the drivers of variance.

Why it matters: Variance analysis is where finance turns numbers into an operating diagnosis.

Tests:

- variance math
- driver decomposition
- multi-step table output
- sign discipline

Verifiable dimensions:

- driver rows
- signs
- bridge total
- numeric tolerances

Known gaps:

- Does not yet test board-ready prose quality or ambiguous driver attribution.

## Capability Map

- `agentic_file_work`: `reconciliation`, `consolidation`, `period_alignment`, `variance_waterfall`
- `artifact_creation`: `reconciliation`, `consolidation`, `period_alignment`, `variance_waterfall`
- `finance_arithmetic`: `cash_conversion`, `share_rollforward`, `rolling_forecast`, `variance_waterfall`
- `management_narrative`: `board_variance_pack`, `variance_waterfall`
- `period_and_cutoff_reasoning`: `period_alignment`, `rolling_forecast`
- `spreadsheet_like_joins`: `reconciliation`, `consolidation`, `period_alignment`
- `structured_output_following`: `board_variance_pack`, `reconciliation`, `consolidation`, `period_alignment`, `variance_waterfall`
