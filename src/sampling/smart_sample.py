"""Smart sampling (ADR-002) — Phase 1's core.

A naive `LIMIT 1%` or random sample is dangerous: the failure classes that matter
(0.3% conflicting-duplicate loans, 0.34% orphan payments, malformed JSON) would
appear ~0 times by chance, and a sign-off based on that sample would be a lie about
the full run. "Smart" = two clearly separated parts:

  1. STRATIFIED DRAW  — proportional 1% across product_type x status, largest-remainder
     rounding. This is the *representative* part; its job is unbiased distribution.
  2. EDGE-CASE OVERLAY — every known failure class forced in deterministically. This is
     the *coverage* part; its job is to exercise every code path (parsers, quarantine,
     RI gate) at least once.

The two are kept separate in the manifest so the "1% representative" claim is not
contaminated by the forced rows (senior-DE's warning). Referential integrity is
preserved in the sample: payments are drawn by following the sampled loans, not
sampled independently (which would make almost all of them orphans).
"""
import json
import math

import pandas as pd

from src.transform.clean_loans import classify_date_format
from src.transform.clean_payments import has_timezone


# --- edge-case detection on RAW data -----------------------------------------

def detect_loan_edge_cases(raw_loans: pd.DataFrame) -> dict:
    """Return {class: set(row positional index)} for each loan edge class."""
    df = raw_loans.reset_index(drop=True)

    # Conflicting duplicate loan_ids: same id, differing attributes.
    conflicting = set()
    dup_ids = df["loan_id"][df["loan_id"].duplicated(keep=False)].unique()
    for lid in dup_ids:
        grp = df[df["loan_id"] == lid]
        if grp.drop(columns=["loan_id"]).drop_duplicates().shape[0] != 1:
            conflicting.update(grp.index.tolist())

    # Malformed borrower_info JSON.
    def _bad_json(v):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return True
        try:
            json.loads(str(v))
            return False
        except (ValueError, TypeError):
            return True
    malformed_json = set(df.index[df["borrower_info"].apply(_bad_json)].tolist())

    # Negative principal.
    def _is_negative(v):
        try:
            return float(str(v).replace("$", "").replace(",", "").strip()) < 0
        except (ValueError, TypeError):
            return False
    negative_principal = set(df.index[df["principal_amount"].apply(_is_negative)].tolist())

    # One representative row per date-format variant.
    fmt = df["origination_date"].apply(classify_date_format)
    date_format_reps = set()
    for variant in fmt.dropna().unique():
        date_format_reps.add(df.index[fmt == variant][0])

    return {
        "conflicting_duplicate": conflicting,
        "malformed_borrower_info": malformed_json,
        "negative_principal": negative_principal,
        "date_format_variant": date_format_reps,
    }


def detect_payment_edge_cases(raw_payments: pd.DataFrame, valid_loan_ids: set) -> dict:
    df = raw_payments.reset_index(drop=True)

    orphan = set(df.index[~df["loan_id"].isin(valid_loan_ids)].tolist())

    def _null_amount(v):
        return v is None or (isinstance(v, float) and pd.isna(v))
    null_amount = set(df.index[df["amount"].apply(_null_amount)].tolist())

    tz = df["timestamp"].apply(has_timezone)
    has_tz = set(df.index[tz == True].tolist())       # noqa: E712
    missing_tz = set(df.index[tz == False].tolist())  # noqa: E712

    return {
        "orphan_payment": orphan,
        "null_amount": null_amount,
        "has_timezone": has_tz,
        "missing_timezone": missing_tz,
    }


# --- stratified draw ----------------------------------------------------------

def stratified_loan_indices(raw_loans: pd.DataFrame, rate: float, seed: int) -> tuple[set, dict]:
    """Proportional allocation across product_type x status, largest-remainder rounding."""
    df = raw_loans.reset_index(drop=True).copy()
    df["_stratum"] = (df["product_type"].fillna("NA").str.strip().str.lower()
                      + " | " + df["status"].fillna("NA").str.strip().str.lower())

    n_total = len(df)
    target_total = round(rate * n_total)

    # floor allocation per stratum + remainder for largest-remainder distribution
    alloc, remainders = {}, {}
    for stratum, grp in df.groupby("_stratum"):
        exact = rate * len(grp)
        alloc[stratum] = int(math.floor(exact))
        remainders[stratum] = exact - alloc[stratum]
    leftover = target_total - sum(alloc.values())
    for stratum in sorted(remainders, key=remainders.get, reverse=True)[:max(0, leftover)]:
        alloc[stratum] += 1

    chosen, strata_report = set(), {}
    for stratum, grp in df.groupby("_stratum"):
        n = min(alloc.get(stratum, 0), len(grp))
        picked = grp.sample(n=n, random_state=seed) if n > 0 else grp.iloc[0:0]
        chosen.update(picked.index.tolist())
        strata_report[stratum] = {
            "population": len(grp),
            "population_pct": round(100 * len(grp) / n_total, 3),
            "sample": n,
            "sample_pct": round(100 * n / max(target_total, 1), 3),
        }
    return chosen, strata_report


# --- top-level orchestration --------------------------------------------------

def smart_sample(raw_loans: pd.DataFrame, raw_payments: pd.DataFrame,
                 rate: float, seed: int) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    loans = raw_loans.reset_index(drop=True)
    payments = raw_payments.reset_index(drop=True)

    # 1. stratified representative draw of loans
    stratified_idx, strata_report = stratified_loan_indices(loans, rate, seed)

    # 2. loan edge-case overlay (forced)
    loan_edges = detect_loan_edge_cases(loans)
    edge_loan_idx = set().union(*loan_edges.values()) if loan_edges else set()

    final_loan_idx = stratified_idx | edge_loan_idx
    sampled_loans = loans.loc[sorted(final_loan_idx)].reset_index(drop=True)
    sampled_loan_ids = set(sampled_loans["loan_id"].dropna().unique())

    # 3. payments: follow the sampled loans to preserve referential integrity
    follow_idx = set(payments.index[payments["loan_id"].isin(sampled_loan_ids)].tolist())

    # 4. payment edge-case overlay (forced): orphans, null amounts, both tz variants
    all_loan_ids = set(loans["loan_id"].dropna().unique())
    pay_edges = detect_payment_edge_cases(payments, all_loan_ids)
    forced_pay = set()
    forced_pay |= set(list(pay_edges["orphan_payment"])[: max(10, round(rate * len(pay_edges["orphan_payment"])))])
    forced_pay |= set(list(pay_edges["null_amount"])[:10])
    forced_pay |= set(list(pay_edges["has_timezone"])[:5])
    forced_pay |= set(list(pay_edges["missing_timezone"])[:5])

    final_pay_idx = follow_idx | forced_pay
    sampled_payments = payments.loc[sorted(final_pay_idx)].reset_index(drop=True)

    manifest = _build_manifest(
        rate, seed, loans, payments, sampled_loans, sampled_payments,
        strata_report, loan_edges, edge_loan_idx, stratified_idx,
        pay_edges, follow_idx, forced_pay,
    )
    return sampled_loans, sampled_payments, manifest


def _build_manifest(rate, seed, loans, payments, sampled_loans, sampled_payments,
                    strata_report, loan_edges, edge_loan_idx, stratified_idx,
                    pay_edges, follow_idx, forced_pay) -> dict:
    """Coverage proof — numbers, not adjectives. Representative stats and edge-case
    overlay are reported separately so the 1% claim isn't contaminated."""
    return {
        "rate": rate,
        "seed": seed,
        "population": {"loans": len(loans), "payments": len(payments)},
        "sample": {"loans": len(sampled_loans), "payments": len(sampled_payments)},
        "loan_strata": strata_report,
        "loan_edge_coverage": {
            cls: {"population": len(idx), "in_sample": len(idx)}  # forced => full coverage
            for cls, idx in loan_edges.items()
        },
        "stratified_loan_count": len(stratified_idx),
        "edge_overlay_loan_count": len(edge_loan_idx),
        "payment_coverage": {
            "followed_from_sampled_loans": len(follow_idx),
            "forced_edge_overlay": len(forced_pay),
            "orphan_in_population": len(pay_edges["orphan_payment"]),
            "orphan_in_sample": len((pay_edges["orphan_payment"]) & set(
                payments.index[payments["payment_id"].isin(sampled_payments["payment_id"])])),
            "null_amount_in_population": len(pay_edges["null_amount"]),
            "has_tz_in_sample": int((sampled_payments["timestamp"].apply(has_timezone) == True).sum()),   # noqa: E712
            "missing_tz_in_sample": int((sampled_payments["timestamp"].apply(has_timezone) == False).sum()),  # noqa: E712
        },
    }
