"""Schema contract (ADR-004).

The contract that the messy source got normalized to a known shape. Asserts the landed
tables carry exactly the expected columns. Run AFTER `run-full`:

    python tests/contract_schema.py
"""
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DUCKDB = ROOT / "output" / "helix.duckdb"

EXPECTED = {
    "dim_loan": {
        "loan_id", "customer_id", "product_type", "principal_amount", "interest_rate",
        "term_months", "origination_date", "origination_channel", "status", "credit_score",
        "employment", "annual_income", "years_employed", "borrower_info_parse_fail",
        "loan_sk", "is_current", "valid_from", "valid_to",
    },
    "fact_payment": {
        "payment_id", "loan_id", "loan_sk", "amount", "timestamp", "payment_method_type",
        "payment_method_last_four", "payment_method_bank", "metadata_source",
        "metadata_user_agent", "tz_assumed",
    },
}


def main() -> int:
    if not DUCKDB.exists():
        print("SKIP: no output/helix.duckdb — run `python -m src.cli run-full` first.")
        return 0
    con = duckdb.connect(str(DUCKDB), read_only=True)
    failures = []
    for table, expected_cols in EXPECTED.items():
        actual = {r[1] for r in con.sql(f"PRAGMA table_info('{table}')").fetchall()}
        missing = expected_cols - actual
        extra = actual - expected_cols
        if missing:
            failures.append(f"{table}: missing columns {sorted(missing)}")
        if extra:
            failures.append(f"{table}: unexpected columns {sorted(extra)}")
    con.close()

    if failures:
        print("SCHEMA CONTRACT: FAIL")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("SCHEMA CONTRACT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
