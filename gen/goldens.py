"""Golden-case manifest for realistic finance eval expansion."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class GoldenCase:
    id: str
    title: str
    track: str
    status: str
    source_type: str
    why_it_is_golden: str
    input_artifacts: list[str]
    expected_answer_shape: str
    grading_method: str
    current_gap_closed: str
    runnable_family: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


GOLDEN_CASES: list[GoldenCase] = [
    GoldenCase(
        id="golden-recon-bank-erp-001",
        title="Bank statement to ERP cash reconciliation",
        track="close-and-controls",
        status="active",
        source_type="anonymized real-world style workpaper",
        why_it_is_golden="It tests the messy matching, timing differences, and explanation quality that synthetic ledgers only approximate.",
        input_artifacts=["bank_statement.csv", "erp_cash_ledger.csv", "recon_policy.md"],
        expected_answer_shape="CSV break schedule plus short reviewer note.",
        grading_method="records checker for break schedule; reviewer note remains future work.",
        current_gap_closed="Realistic reconciliation messiness and reviewer-facing explanation.",
        runnable_family="golden_bank_erp_recon",
    ),
    GoldenCase(
        id="golden-board-pack-saas-001",
        title="SaaS board pack variance narrative",
        track="management-reporting",
        status="active",
        source_type="hand-authored realistic board pack",
        why_it_is_golden="It tests whether the model can choose the few facts that matter rather than reciting every number.",
        input_artifacts=["actuals.csv", "plan.csv", "metrics_glossary.md", "prior_board_notes.md"],
        expected_answer_shape="JSON fact object and one-page memo.",
        grading_method="json_facts for required facts, pairwise judge for memo usefulness, human calibration set.",
        current_gap_closed="Narrative quality and executive relevance.",
        runnable_family="ambiguity_board_driver_discipline",
    ),
    GoldenCase(
        id="golden-10q-disclosure-tieout-001",
        title="10-Q disclosure tie-out",
        track="filings-and-disclosures",
        status="planned",
        source_type="public filing excerpt plus synthetic support schedule",
        why_it_is_golden="It connects filing language, numbers, and support schedules instead of testing arithmetic in isolation.",
        input_artifacts=["filing_excerpt.md", "support_schedule.xlsx", "tieout_instructions.md"],
        expected_answer_shape="JSON list of tied facts, exceptions, and source references.",
        grading_method="json schema, numeric tolerance checks, citation presence checks.",
        current_gap_closed="Disclosure extraction, source grounding, and evidence traceability.",
    ),
    GoldenCase(
        id="golden-forecast-model-update-001",
        title="Rolling forecast model update",
        track="forecast-model-maintenance",
        status="planned",
        source_type="synthetic spreadsheet modeled after real FP&A workflow",
        why_it_is_golden="It tests whether the model can update an artifact without breaking formulas or assumptions.",
        input_artifacts=["forecast_model.xlsx", "actuals_update.csv", "assumption_changes.md"],
        expected_answer_shape="Updated workbook plus change log.",
        grading_method="spreadsheet formula checks, numeric outputs, and change-log fact checks.",
        current_gap_closed="Workbook maintenance instead of prompt-only forecasting.",
    ),
    GoldenCase(
        id="golden-audit-pbc-tieout-001",
        title="PBC support tie-out",
        track="audit-and-evidence",
        status="planned",
        source_type="hand-authored audit support package",
        why_it_is_golden="It tests whether the model can create a traceable evidence trail, not just the final number.",
        input_artifacts=["trial_balance.csv", "support_folder_index.md", "sample_invoices.csv"],
        expected_answer_shape="Workpaper table with source references and exception flags.",
        grading_method="records checker for tie-out, citation checks for evidence, human review for sufficiency.",
        current_gap_closed="Auditability and evidence-backed finance work.",
    ),
]


def golden_manifest() -> dict[str, Any]:
    return {
        "purpose": "Track realistic finance cases that supplement generated synthetic tasks.",
        "case_count": len(GOLDEN_CASES),
        "cases": [case.to_dict() for case in GOLDEN_CASES],
        "status_meanings": {
            "planned": "Not implemented yet; included to make the roadmap explicit.",
            "draft": "Case design exists, but grading and calibration are not finished.",
            "active": "Can be run and graded as part of the eval.",
        },
    }


def golden_markdown(manifest: dict[str, Any] | None = None) -> str:
    manifest = manifest or golden_manifest()
    lines = [
        "# Golden Finance Cases",
        "",
        manifest["purpose"],
        "",
    ]
    for case in manifest["cases"]:
        lines.extend([
            f"## {case['title']}",
            "",
            f"- ID: `{case['id']}`",
            f"- Track: `{case['track']}`",
            f"- Status: `{case['status']}`",
            f"- Source type: {case['source_type']}",
            f"- Runnable family: `{case['runnable_family']}`" if case["runnable_family"] else "- Runnable family: not yet implemented",
            "",
            f"Why this is golden: {case['why_it_is_golden']}",
            "",
            f"Expected answer shape: {case['expected_answer_shape']}",
            "",
            f"Grading method: {case['grading_method']}",
            "",
            f"Gap closed: {case['current_gap_closed']}",
            "",
        ])
    return "\n".join(lines)
