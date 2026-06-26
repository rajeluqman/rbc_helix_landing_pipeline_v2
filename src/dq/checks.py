"""Data-quality gate. Runs on CLEAN data, so these are post-clean invariants:
if a CRITICAL check fails, the cleaning logic is broken, not just the source.

Severity (debate D5):
  freshness            WARNING  — source is historical; staleness is expected, not a bug.
  completeness         CRITICAL — a null in a key/date column after clean = broken parse.
  uniqueness           CRITICAL — duplicate keys after dedup = broken dedup.
  referential_integrity CRITICAL — orphans are quarantined in clean; any remaining = bug.
"""
from datetime import datetime, timezone

import pandas as pd


def check_freshness(loans, payments, max_days_stale: int = 30) -> dict:
    today = datetime.now(timezone.utc).date()
    loans_max = pd.to_datetime(loans["origination_date"]).max()
    loans_max_date = loans_max.date() if not pd.isnull(loans_max) else None
    loans_days_stale = (today - loans_max_date).days if loans_max_date else 9999

    payments_ts = pd.to_datetime(payments["timestamp"], utc=True)
    payments_max = payments_ts.max()
    payments_max_ts = payments_max.isoformat() if not pd.isnull(payments_max) else None
    payments_days_stale = (today - payments_max.date()).days if payments_max_ts else 9999

    passed = (loans_days_stale <= max_days_stale) and (payments_days_stale <= max_days_stale)
    return {
        "passed": passed, "severity": "WARNING" if not passed else "OK",
        "loans_max_date": str(loans_max_date), "payments_max_ts": str(payments_max_ts),
        "loans_days_stale": loans_days_stale, "payments_days_stale": payments_days_stale,
    }


def check_completeness(loans, payments) -> dict:
    loan_critical = ["loan_id", "origination_date"]
    payment_critical = ["payment_id", "loan_id", "amount", "timestamp"]
    loan_cols = loan_critical + ["principal_amount", "interest_rate", "term_months",
                                 "product_type", "status"]
    payment_cols = payment_critical

    null_counts = {}
    for col in loan_cols:
        null_counts[f"loans.{col}"] = int(loans[col].isnull().sum()) if col in loans.columns else len(loans)
    for col in payment_cols:
        null_counts[f"payments.{col}"] = int(payments[col].isnull().sum()) if col in payments.columns else len(payments)

    critical_failures = [f"loans.{c}" for c in loan_critical if null_counts.get(f"loans.{c}", 0) > 0]
    critical_failures += [f"payments.{c}" for c in payment_critical if null_counts.get(f"payments.{c}", 0) > 0]

    passed = len(critical_failures) == 0
    return {"passed": passed, "severity": "CRITICAL" if not passed else "OK",
            "null_counts": null_counts, "critical_failures": critical_failures}


def check_uniqueness(loans, payments) -> dict:
    loan_dups = int(loans["loan_id"].duplicated().sum())
    payment_dups = int(payments["payment_id"].duplicated().sum())
    passed = (loan_dups == 0) and (payment_dups == 0)
    return {"passed": passed, "severity": "CRITICAL" if not passed else "OK",
            "loan_id_duplicates": loan_dups, "payment_id_duplicates": payment_dups}


def check_referential_integrity(payments, loans) -> dict:
    valid = set(loans["loan_id"].dropna())
    orphan_mask = ~payments["loan_id"].isin(valid)
    orphan_count = int(orphan_mask.sum())
    # CRITICAL on clean data: clean_payments already quarantined orphans, so any
    # remaining orphan means the quarantine step failed.
    passed = orphan_count == 0
    return {"passed": passed, "severity": "CRITICAL" if not passed else "OK",
            "orphan_payment_count": orphan_count,
            "orphan_loan_ids": payments.loc[orphan_mask, "loan_id"].unique().tolist()[:50]}


def run_all_checks(loans, payments) -> dict:
    checks = {
        "freshness": check_freshness(loans, payments),
        "completeness": check_completeness(loans, payments),
        "uniqueness": check_uniqueness(loans, payments),
        "referential_integrity": check_referential_integrity(payments, loans),
    }
    critical_failed = any(not c["passed"] and c["severity"] == "CRITICAL" for c in checks.values())
    return {"overall_passed": not critical_failed, "checks": checks}
