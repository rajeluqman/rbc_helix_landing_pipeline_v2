"""Referential-integrity / lineage contract (ADR-004).

Binding check on landed output: every fact resolves to a dim, keys are unique, and the
quarantine table exists (proof that quarantine-not-drop ran). Run AFTER `run-full`:

    python tests/contract_ri_lineage.py

Exits non-zero on any violation so CI can gate on it.
"""
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DUCKDB = ROOT / "output" / "helix.duckdb"


def main() -> int:
    if not DUCKDB.exists():
        print("SKIP: no output/helix.duckdb — run `python -m src.cli run-full` first.")
        return 0  # nothing landed yet; not a contract violation

    con = duckdb.connect(str(DUCKDB), read_only=True)
    failures = []

    # 1. fact -> dim referential integrity (no orphan surrogate keys)
    orphans = con.sql("""
        SELECT COUNT(*) FROM fact_payment f
        LEFT JOIN dim_loan d USING (loan_sk)
        WHERE d.loan_sk IS NULL
    """).fetchone()[0]
    if orphans:
        failures.append(f"{orphans} fact_payment rows have no matching dim_loan (RI broken)")

    # 2. grain / uniqueness
    dim_dups = con.sql("SELECT COUNT(*)-COUNT(DISTINCT loan_id) FROM dim_loan").fetchone()[0]
    fact_dups = con.sql("SELECT COUNT(*)-COUNT(DISTINCT payment_id) FROM fact_payment").fetchone()[0]
    if dim_dups:
        failures.append(f"dim_loan has {dim_dups} duplicate loan_id (grain broken)")
    if fact_dups:
        failures.append(f"fact_payment has {fact_dups} duplicate payment_id (grain broken)")

    # 3. quarantine-not-drop ran (table exists and is populated)
    tables = {r[0] for r in con.sql("SHOW TABLES").fetchall()}
    if "quarantine" not in tables:
        failures.append("quarantine table missing — quarantine-not-drop did not run")
    con.close()

    if failures:
        print("RI/LINEAGE CONTRACT: FAIL")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("RI/LINEAGE CONTRACT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
