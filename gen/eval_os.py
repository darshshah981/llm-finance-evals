"""Eval operating-system metadata.

This file describes the eval as a system: what profiles exist, what tracks are
covered, and what caveats a reader should carry into any score comparison.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any

from gen.base import all_families
from gen.task_cards import all_task_cards, capability_map


@dataclass(frozen=True)
class RunProfile:
    name: str
    purpose: str
    recommended_seeds: int
    recommended_attempts: int
    requires_traces: bool
    use_when: str


RUN_PROFILES: dict[str, RunProfile] = {
    "smoke": RunProfile(
        name="smoke",
        purpose="Prove the harness is wired correctly before spending model budget.",
        recommended_seeds=1,
        recommended_attempts=1,
        requires_traces=False,
        use_when="You changed code and need a fast sanity check.",
    ),
    "pilot": RunProfile(
        name="pilot",
        purpose="Compare models directionally and inspect failure modes.",
        recommended_seeds=4,
        recommended_attempts=1,
        requires_traces=True,
        use_when="You want a useful weekend-experiment style result.",
    ),
    "release": RunProfile(
        name="release",
        purpose="Publish a more defensible comparison with uncertainty and traces.",
        recommended_seeds=12,
        recommended_attempts=3,
        requires_traces=True,
        use_when="You want to make public claims or choose a production model.",
    ),
}


FINANCE_TRACKS: list[dict[str, Any]] = [
    {
        "id": "close-and-controls",
        "name": "Close and controls",
        "status": "covered",
        "families": ["golden_bank_erp_recon", "reconciliation", "consolidation", "period_alignment"],
        "plain_english": "Can the model keep ledgers, periods, and entities straight?",
    },
    {
        "id": "management-reporting",
        "name": "Management reporting",
        "status": "covered",
        "families": ["variance_waterfall", "board_variance_pack", "rolling_forecast", "ambiguity_source_of_truth", "ambiguity_board_driver_discipline"],
        "plain_english": "Can the model turn finance data into an explainable management view?",
    },
    {
        "id": "ambiguity-judgment",
        "name": "Ambiguity judgment",
        "status": "covered",
        "families": [
            "ambiguity_source_of_truth",
            "ambiguity_split_payment",
            "ambiguity_dirty_customer_names",
            "ambiguity_board_driver_discipline",
            "ambiguity_partial_cutoff",
        ],
        "plain_english": "Can the model notice unclear finance inputs, make a reasonable working assumption, and explain it without overclaiming?",
    },
    {
        "id": "equity-and-capital-markets",
        "name": "Equity and capital markets",
        "status": "covered",
        "families": ["share_rollforward"],
        "plain_english": "Can the model reason through share-count movements?",
    },
    {
        "id": "working-capital",
        "name": "Working capital",
        "status": "covered",
        "families": ["cash_conversion"],
        "plain_english": "Can the model calculate operational cash metrics correctly?",
    },
    {
        "id": "filings-and-disclosures",
        "name": "Filings and disclosures",
        "status": "planned",
        "families": [],
        "plain_english": "Can the model extract and reconcile facts from realistic filing excerpts?",
    },
    {
        "id": "forecast-model-maintenance",
        "name": "Forecast model maintenance",
        "status": "planned",
        "families": [],
        "plain_english": "Can the model update a working model without breaking formulas or assumptions?",
    },
    {
        "id": "audit-and-evidence",
        "name": "Audit and evidence",
        "status": "planned",
        "families": [],
        "plain_english": "Can the model produce traceable workpapers and tie-outs?",
    },
]


SYSTEM_CAVEATS = [
    "Most current tasks are generated synthetic cases, not real company files.",
    "A passing self-check proves the grader accepts the known answer; it does not prove the eval is realistic.",
    "Agentic failures can come from the model, the tool scaffold, file permissions, or artifact handling.",
    "Small samples should be read as directional until repeated across more seeds and attempts.",
    "Scores should be interpreted by task family, not only as one blended leaderboard number.",
]


def profile(name: str) -> RunProfile:
    if name not in RUN_PROFILES:
        raise KeyError(f"unknown profile: {name}")
    return RUN_PROFILES[name]


def build_manifest(profile_name: str = "pilot") -> dict[str, Any]:
    prof = profile(profile_name)
    registered = all_families()
    cards = all_task_cards()
    missing_cards = sorted(set(registered) - set(cards))
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "profile": asdict(prof),
        "families": sorted(registered),
        "task_cards": {name: card.to_dict() for name, card in sorted(cards.items())},
        "missing_task_cards": missing_cards,
        "capability_map": capability_map(),
        "finance_tracks": FINANCE_TRACKS,
        "caveats": SYSTEM_CAVEATS,
    }


def manifest_markdown(manifest: dict[str, Any]) -> str:
    lines = [
        "# Eval Operating System",
        "",
        f"Generated: {manifest['generated_at']}",
        "",
        "## Run Profile",
        "",
        f"- Name: `{manifest['profile']['name']}`",
        f"- Purpose: {manifest['profile']['purpose']}",
        f"- Recommended seeds: {manifest['profile']['recommended_seeds']}",
        f"- Recommended attempts: {manifest['profile']['recommended_attempts']}",
        f"- Requires traces: {manifest['profile']['requires_traces']}",
        "",
        "## Tracks",
        "",
    ]
    for track in manifest["finance_tracks"]:
        families = ", ".join(f"`{f}`" for f in track["families"]) or "none yet"
        lines.extend([
            f"### {track['name']}",
            "",
            f"Status: {track['status']}",
            "",
            track["plain_english"],
            "",
            f"Families: {families}",
            "",
        ])
    lines.extend(["## Caveats", ""])
    lines.extend(f"- {item}" for item in manifest["caveats"])
    lines.append("")
    return "\n".join(lines)
