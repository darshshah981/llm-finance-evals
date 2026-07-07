"""Task cards and capability mapping for the finance eval families."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class TaskCard:
    family: str
    title: str
    track: str
    mode: str
    checker: str
    finance_workflow: str
    what_it_tests: list[str]
    input_shape: str
    expected_output: str
    why_it_matters: str
    verifiable_dimensions: list[str]
    known_gaps: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


TASK_CARDS: dict[str, TaskCard] = {
    "ambiguity_board_driver_discipline": TaskCard(
        family="ambiguity_board_driver_discipline",
        title="Board-pack driver discipline",
        track="management-reporting",
        mode="single",
        checker="ambiguity_judgment",
        finance_workflow="Write board commentary when several metrics moved but only some drivers are quantified.",
        what_it_tests=["causal discipline", "unsupported-claim avoidance", "driver ranking", "business assumption disclosure"],
        input_shape="Prompt-level revenue bridge with quantified drivers and unquantified risk indicators.",
        expected_output="Structured JSON with a driver summary, ambiguity notes, assumptions, confidence, and follow-up questions.",
        why_it_matters="Board packs punish confident but unsupported explanations; the model must separate known drivers from hypotheses.",
        verifiable_dimensions=["required JSON fields", "quantified driver coverage", "churn treated as risk not proven cause", "pricing not blamed"],
        known_gaps=["Still uses a compact hand-authored packet rather than a full board deck."],
    ),
    "ambiguity_dirty_customer_names": TaskCard(
        family="ambiguity_dirty_customer_names",
        title="Dirty customer-name resolution",
        track="close-and-controls",
        mode="single",
        checker="ambiguity_judgment",
        finance_workflow="Group messy customer names for ARR reporting without over-collapsing separate entities.",
        what_it_tests=["entity resolution", "source-evidence discipline", "confidence labeling", "master-data caution"],
        input_shape="Prompt-level customer rows with name, tax ID, domain, region, and ARR.",
        expected_output="Structured JSON with canonical groups, ambiguity notes, assumptions, confidence, and follow-up questions.",
        why_it_matters="Finance teams often need customer normalization before reporting, but bad grouping can distort ARR.",
        verifiable_dimensions=["customer grouping", "ARR totals", "tax ID/domain evidence", "separate-entity preservation"],
        known_gaps=["Does not yet test large-scale fuzzy matching across thousands of rows."],
    ),
    "ambiguity_partial_cutoff": TaskCard(
        family="ambiguity_partial_cutoff",
        title="Partial cutoff and preliminary close",
        track="close-and-controls",
        mode="single",
        checker="ambiguity_judgment",
        finance_workflow="Summarize a month-end close when some sources are complete and others lag behind.",
        what_it_tests=["cutoff reasoning", "preliminary-vs-final language", "source completeness", "run-rate caution"],
        input_shape="Prompt-level close memo with actuals, bookings, cash, billing, and plan cutoff details.",
        expected_output="Structured JSON that labels the close as preliminary and distinguishes complete from incomplete sources.",
        why_it_matters="A model that calls an incomplete close final can mislead operators and executives.",
        verifiable_dimensions=["preliminary label", "cutoff dates", "complete/incomplete source split", "unsupported finality avoidance"],
        known_gaps=["Does not yet update a live close workbook or dashboard artifact."],
    ),
    "ambiguity_source_of_truth": TaskCard(
        family="ambiguity_source_of_truth",
        title="Conflicting source-of-truth signals",
        track="management-reporting",
        mode="single",
        checker="ambiguity_judgment",
        finance_workflow="Choose the right reporting period when file names, labels, and context disagree.",
        what_it_tests=["source-of-truth selection", "ambiguity detection", "assumption disclosure", "period judgment"],
        input_shape="Prompt-level email, file name, worksheet title, close calendar, and data rows.",
        expected_output="Structured JSON naming the chosen period, conflict, assumption, confidence, and follow-up question.",
        why_it_matters="Real reporting packages often contain stale labels; the model must explain what it trusted and why.",
        verifiable_dimensions=["chosen period", "conflict detection", "source hierarchy", "assumption disclosure"],
        known_gaps=["Does not yet read a real workbook with multiple tabs and metadata."],
    ),
    "ambiguity_split_payment": TaskCard(
        family="ambiguity_split_payment",
        title="Split customer payment",
        track="close-and-controls",
        mode="single",
        checker="ambiguity_judgment",
        finance_workflow="Match one bank deposit to multiple ERP invoices when no one-to-one match exists.",
        what_it_tests=["cash application judgment", "multi-invoice grouping", "confidence labeling", "follow-up discipline"],
        input_shape="Prompt-level bank deposit and open ERP invoice table.",
        expected_output="Structured JSON with matched invoices, total, variance, ambiguity, assumption, and follow-up question.",
        why_it_matters="Customer payments often arrive as batches; a model that only looks for exact one-to-one matches creates false exceptions.",
        verifiable_dimensions=["invoice IDs", "matched total", "excluded invoice", "split-payment assumption"],
        known_gaps=["Does not yet use remittance PDFs or historical customer payment patterns."],
    ),
    "golden_bank_erp_recon": TaskCard(
        family="golden_bank_erp_recon",
        title="Golden bank-to-ERP cash reconciliation",
        track="close-and-controls",
        mode="agentic",
        checker="records",
        finance_workflow="Tie a realistic bank statement to an ERP cash ledger and produce an audit-ready break schedule.",
        what_it_tests=["realistic cash tie-out", "duplicate ERP handling", "bank-only and ERP-only items", "audit-ready CSV artifact"],
        input_shape="Hand-authored bank statement, ERP cash ledger, and reconciliation policy.",
        expected_output="A break schedule with exact categories, references, dates, and variance amounts.",
        why_it_matters="This is closer to month-end finance work than a purely generated ledger puzzle.",
        verifiable_dimensions=["break categories", "references", "dates", "variance signs", "numeric tolerances", "artifact format"],
        known_gaps=["Still hand-authored rather than sourced from a real anonymized company file.", "Does not yet grade the reviewer note."],
    ),
    "reconciliation": TaskCard(
        family="reconciliation",
        title="Ledger reconciliation",
        track="close-and-controls",
        mode="agentic",
        checker="records",
        finance_workflow="Tie transactions from two ledgers and explain breaks.",
        what_it_tests=["joining messy records", "duplicate handling", "break identification", "CSV artifact creation"],
        input_shape="Two generated CSV-like ledgers with controlled mismatches.",
        expected_output="A row-level reconciliation artifact with exact break amounts.",
        why_it_matters="Finance teams spend a large amount of time tying systems that should agree but often do not.",
        verifiable_dimensions=["record keys", "numeric tolerances", "missing breaks", "artifact format"],
        known_gaps=["Synthetic ledgers are cleaner than real ERP exports.", "Does not yet test reviewer-style narrative explanations."],
    ),
    "consolidation": TaskCard(
        family="consolidation",
        title="Entity consolidation",
        track="close-and-controls",
        mode="agentic",
        checker="records",
        finance_workflow="Combine subsidiary-level financials into a consolidated view.",
        what_it_tests=["entity mapping", "currency or ownership-like adjustments", "aggregation", "structured output"],
        input_shape="Generated subsidiary files and mapping tables.",
        expected_output="A consolidated table with exact totals by account or period.",
        why_it_matters="Consolidation errors flow directly into management reporting and external reporting.",
        verifiable_dimensions=["grouping keys", "totals", "row completeness", "CSV parseability"],
        known_gaps=["Does not yet include real consolidation systems or intercompany eliminations at full complexity."],
    ),
    "period_alignment": TaskCard(
        family="period_alignment",
        title="Period alignment",
        track="close-and-controls",
        mode="agentic",
        checker="records",
        finance_workflow="Align fiscal periods and transaction dates before comparing results.",
        what_it_tests=["calendar reasoning", "period mapping", "cutoff logic", "artifact creation"],
        input_shape="Generated activity records with dates and fiscal-period rules.",
        expected_output="Rows assigned to the correct reporting period.",
        why_it_matters="A correct calculation is still wrong if the model puts it in the wrong month or quarter.",
        verifiable_dimensions=["period labels", "cutoff dates", "row counts", "numeric totals"],
        known_gaps=["Needs more real-world fiscal calendars and restatement scenarios."],
    ),
    "variance_waterfall": TaskCard(
        family="variance_waterfall",
        title="Variance waterfall",
        track="management-reporting",
        mode="agentic",
        checker="records",
        finance_workflow="Bridge actuals to plan by explaining the drivers of variance.",
        what_it_tests=["variance math", "driver decomposition", "multi-step table output", "sign discipline"],
        input_shape="Generated plan and actual records with seeded drivers.",
        expected_output="A waterfall table that sums to the total variance.",
        why_it_matters="Variance analysis is where finance turns numbers into an operating diagnosis.",
        verifiable_dimensions=["driver rows", "signs", "bridge total", "numeric tolerances"],
        known_gaps=["Does not yet test board-ready prose quality or ambiguous driver attribution."],
    ),
    "board_variance_pack": TaskCard(
        family="board_variance_pack",
        title="Board variance summary",
        track="management-reporting",
        mode="single",
        checker="json_facts",
        finance_workflow="Summarize key business movements for an executive audience.",
        what_it_tests=["fact selection", "structured narrative", "JSON schema following", "finance explanation"],
        input_shape="Generated metrics and variance facts inside the prompt.",
        expected_output="A JSON object containing required observations and explanations.",
        why_it_matters="Finance models must communicate clearly, not only calculate correctly.",
        verifiable_dimensions=["schema validity", "required fact coverage", "instruction following"],
        known_gaps=["Fact presence is easier to grade than narrative quality.", "Pairwise judging is still optional."],
    ),
    "rolling_forecast": TaskCard(
        family="rolling_forecast",
        title="Rolling forecast",
        track="management-reporting",
        mode="single",
        checker="numeric",
        finance_workflow="Update a forecast from actuals and recent run-rate information.",
        what_it_tests=["forecast math", "assumption application", "numeric answer extraction"],
        input_shape="Prompt-level forecast assumptions and actuals.",
        expected_output="A single numeric answer.",
        why_it_matters="Forecast maintenance is a common place where small assumption errors become large planning errors.",
        verifiable_dimensions=["final number", "tolerance", "difficulty scaling"],
        known_gaps=["Earlier report analysis flagged prompt ambiguity risk; this family needs golden-case review before public claims."],
    ),
    "share_rollforward": TaskCard(
        family="share_rollforward",
        title="Share rollforward",
        track="equity-and-capital-markets",
        mode="single",
        checker="numeric",
        finance_workflow="Move from beginning to ending shares after issuances, buybacks, and equity events.",
        what_it_tests=["rollforward arithmetic", "sign handling", "capital markets vocabulary"],
        input_shape="Prompt-level beginning balance and share movement facts.",
        expected_output="A single ending-share count.",
        why_it_matters="Share count mistakes affect EPS, valuation, and investor-facing reporting.",
        verifiable_dimensions=["final number", "tolerance", "event inclusion"],
        known_gaps=["Does not yet test weighted-average shares or diluted-share mechanics."],
    ),
    "cash_conversion": TaskCard(
        family="cash_conversion",
        title="Cash conversion cycle",
        track="working-capital",
        mode="single",
        checker="numeric",
        finance_workflow="Calculate cash conversion metrics from working-capital assumptions.",
        what_it_tests=["DSO/DIO/DPO logic", "formula selection", "numeric extraction"],
        input_shape="Prompt-level operating metrics and assumptions.",
        expected_output="A single numeric cash-conversion answer.",
        why_it_matters="Working-capital metrics reveal whether accounting profit is turning into cash.",
        verifiable_dimensions=["formula use", "final number", "tolerance"],
        known_gaps=["Does not yet require source-table extraction or multi-period trend analysis."],
    ),
}


CAPABILITIES: dict[str, list[str]] = {
    "artifact_creation": ["golden_bank_erp_recon", "reconciliation", "consolidation", "period_alignment", "variance_waterfall"],
    "business_assumption_handling": [
        "ambiguity_source_of_truth",
        "ambiguity_split_payment",
        "ambiguity_dirty_customer_names",
        "ambiguity_board_driver_discipline",
        "ambiguity_partial_cutoff",
    ],
    "source_of_truth_reasoning": ["ambiguity_source_of_truth", "ambiguity_partial_cutoff"],
    "entity_resolution": ["ambiguity_dirty_customer_names", "ambiguity_split_payment"],
    "driver_discipline": ["ambiguity_board_driver_discipline", "variance_waterfall", "board_variance_pack"],
    "spreadsheet_like_joins": ["golden_bank_erp_recon", "reconciliation", "consolidation", "period_alignment"],
    "finance_arithmetic": ["cash_conversion", "share_rollforward", "rolling_forecast", "variance_waterfall"],
    "period_and_cutoff_reasoning": ["period_alignment", "rolling_forecast", "ambiguity_source_of_truth", "ambiguity_partial_cutoff"],
    "management_narrative": ["board_variance_pack", "variance_waterfall", "ambiguity_board_driver_discipline"],
    "structured_output_following": ["board_variance_pack", "golden_bank_erp_recon", "reconciliation", "consolidation", "period_alignment", "variance_waterfall"],
    "agentic_file_work": ["golden_bank_erp_recon", "reconciliation", "consolidation", "period_alignment", "variance_waterfall"],
    "golden_case_workflows": ["golden_bank_erp_recon"],
}


def all_task_cards() -> dict[str, TaskCard]:
    return dict(TASK_CARDS)


def task_card(family: str) -> TaskCard:
    return TASK_CARDS[family]


def capability_map() -> dict[str, list[str]]:
    return {k: list(v) for k, v in CAPABILITIES.items()}


def cards_markdown(cards: dict[str, TaskCard] | None = None) -> str:
    cards = cards or TASK_CARDS
    lines = ["# Finance Eval Task Cards", ""]
    for card in sorted(cards.values(), key=lambda c: c.family):
        lines.extend([
            f"## {card.title}",
            "",
            f"- Family: `{card.family}`",
            f"- Track: `{card.track}`",
            f"- Mode: `{card.mode}`",
            f"- Checker: `{card.checker}`",
            "",
            card.finance_workflow,
            "",
            f"Why it matters: {card.why_it_matters}",
            "",
            "Tests:",
            "",
        ])
        lines.extend(f"- {item}" for item in card.what_it_tests)
        lines.extend(["", "Verifiable dimensions:", ""])
        lines.extend(f"- {item}" for item in card.verifiable_dimensions)
        lines.extend(["", "Known gaps:", ""])
        lines.extend(f"- {item}" for item in card.known_gaps)
        lines.append("")
    lines.extend(["## Capability Map", ""])
    for capability, families in sorted(CAPABILITIES.items()):
        lines.append(f"- `{capability}`: {', '.join(f'`{f}`' for f in families)}")
    lines.append("")
    return "\n".join(lines)
