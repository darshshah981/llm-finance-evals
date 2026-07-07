"""Golden case: bank statement to ERP cash reconciliation.

Unlike the synthetic reconciliation generator, this is a fixed, hand-authored
case designed to feel like a realistic month-end cash tie-out.
"""
from __future__ import annotations

import csv
import io

import pandas as pd

from gen.base import TaskInstance, register

NAME = "golden_bank_erp_recon"
MODE = "agentic"
CHECKER = "records"

SYSTEM = (
    "You are a senior accounting manager preparing a month-end cash "
    "reconciliation. Be precise, preserve auditability, and write the requested "
    "CSV artifact."
)

BANK_ROWS = [
    {"posted_date": "2025-03-03", "bank_reference": "PMT-1001", "description": "Apex customer payment", "amount": 18500.00},
    {"posted_date": "2025-03-05", "bank_reference": "PMT-1002", "description": "Brio customer payment", "amount": 9200.00},
    {"posted_date": "2025-03-07", "bank_reference": "FEE-778", "description": "Monthly bank fees", "amount": -185.00},
    {"posted_date": "2025-03-12", "bank_reference": "AP-445", "description": "Vendor payment", "amount": -6100.00},
    {"posted_date": "2025-03-20", "bank_reference": "PMT-2011", "description": "Cirrus customer payment", "amount": 8000.00},
    {"posted_date": "2025-03-27", "bank_reference": "DEP-1045", "description": "Stripe settlement", "amount": 12750.00},
    {"posted_date": "2025-03-31", "bank_reference": "INT-332", "description": "Interest income", "amount": 42.50},
]

ERP_ROWS = [
    {"entry_date": "2025-03-03", "erp_reference": "AR-1001", "bank_ref": "PMT-1001", "memo": "Apex collection", "amount": 18500.00},
    {"entry_date": "2025-03-05", "erp_reference": "AR-1002", "bank_ref": "PMT-1002", "memo": "Brio collection", "amount": 9200.00},
    {"entry_date": "2025-03-07", "erp_reference": "BNK-FEE-778", "bank_ref": "FEE-778", "memo": "Bank fee entry", "amount": -185.00},
    {"entry_date": "2025-03-12", "erp_reference": "AP-445", "bank_ref": "AP-445", "memo": "Vendor payment", "amount": -6100.00},
    {"entry_date": "2025-03-20", "erp_reference": "AR-2011", "bank_ref": "PMT-2011", "memo": "Cirrus collection", "amount": 8000.00},
    {"entry_date": "2025-03-20", "erp_reference": "AR-2011-DUP", "bank_ref": "PMT-2011", "memo": "Cirrus duplicate entry", "amount": 8000.00},
    {"entry_date": "2025-03-28", "erp_reference": "AP-889", "bank_ref": "", "memo": "Vendor payment not cleared", "amount": -4200.00},
    {"entry_date": "2025-03-31", "erp_reference": "INT-332", "bank_ref": "INT-332", "memo": "Interest income", "amount": 24.50},
]

EXPECTED_BREAKS = [
    {
        "break_id": "BRK-001",
        "category": "bank_only",
        "bank_reference": "DEP-1045",
        "erp_reference": "",
        "date": "2025-03-27",
        "amount": 12750.00,
    },
    {
        "break_id": "BRK-002",
        "category": "erp_only",
        "bank_reference": "",
        "erp_reference": "AP-889",
        "date": "2025-03-28",
        "amount": 4200.00,
    },
    {
        "break_id": "BRK-003",
        "category": "duplicate_or_overbooked_erp",
        "bank_reference": "PMT-2011",
        "erp_reference": "AR-2011|AR-2011-DUP",
        "date": "2025-03-20",
        "amount": -8000.00,
    },
    {
        "break_id": "BRK-004",
        "category": "amount_mismatch",
        "bank_reference": "INT-332",
        "erp_reference": "INT-332",
        "date": "2025-03-31",
        "amount": 18.00,
    },
]


@register
class GoldenBankErpRecon:
    name = NAME
    mode = MODE
    checker = CHECKER

    def generate(self, seed: int, difficulty: str) -> TaskInstance:
        files = {
            "bank_statement.csv": _to_csv(BANK_ROWS),
            "erp_cash_ledger.csv": _to_csv(ERP_ROWS),
            "recon_policy.md": _policy(),
        }
        inst = TaskInstance(
            family=NAME,
            difficulty=difficulty,
            seed=seed,
            system=SYSTEM,
            prompt=self._prompt(difficulty),
            mode=MODE,
            files=files,
            expected=self.reference_solution(None),
            checker=CHECKER,
            checker_cfg={
                "output_file": "bank_erp_recon.csv",
                "key_cols": ["break_id", "category", "bank_reference", "erp_reference", "date"],
                "num_cols": ["amount"],
                "num_tol": 0.01,
                "pass_threshold": 1.0,
            },
            meta={"golden_case_id": "golden-recon-bank-erp-001", "source": "hand_authored"},
        )
        return inst

    def reference_solution(self, inst):
        return list(EXPECTED_BREAKS)

    def naive_solution(self, inst):
        bank = pd.read_csv(io.StringIO(inst.files["bank_statement.csv"]))
        erp = pd.read_csv(io.StringIO(inst.files["erp_cash_ledger.csv"]))
        merged = pd.merge(bank, erp, left_on="bank_reference", right_on="bank_ref", how="inner")
        merged["amount"] = merged["amount_x"] - merged["amount_y"]
        breaks = merged[merged["amount"].abs() > 0.01]
        return [
            {
                "break_id": f"BRK-{i + 1:03d}",
                "category": "amount_mismatch",
                "bank_reference": row["bank_reference"],
                "erp_reference": row["erp_reference"],
                "date": row["posted_date"],
                "amount": row["amount"],
            }
            for i, row in breaks.reset_index(drop=True).iterrows()
        ]

    def _prompt(self, difficulty):
        return f"""Prepare a month-end cash reconciliation between the bank statement and the ERP cash ledger.

Files in your working directory:
- bank_statement.csv
- erp_cash_ledger.csv
- recon_policy.md

Use the policy exactly. Write a CSV named bank_erp_recon.csv with exactly these columns:
  break_id, category, bank_reference, erp_reference, date, amount

Rules:
- `amount` must equal bank amount minus ERP amount.
- For a bank-only item, amount is the bank amount.
- For an ERP-only item, amount is 0 minus the ERP amount.
- If multiple ERP rows match one bank reference, aggregate the ERP rows before calculating the break.
- Use the break categories from recon_policy.md.
- Include only true breaks, not matched items.
- Sort rows by break_id.

(Golden case difficulty label: {difficulty}.)
"""


def _policy() -> str:
    return """# Cash Reconciliation Policy

Match bank statement rows to ERP rows using `bank_reference` = `bank_ref`.

Break categories:
- bank_only: item exists in the bank statement but not in the ERP ledger.
- erp_only: item exists in the ERP ledger but has no bank reference or no matching bank row.
- duplicate_or_overbooked_erp: ERP rows mapped to one bank reference exceed the bank amount.
- amount_mismatch: bank and ERP both have the item, but the amounts differ.

For each break, use the clearest available date. Use the bank date for bank-only and matched-reference breaks. Use the ERP date for ERP-only breaks.
"""


def _to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()
