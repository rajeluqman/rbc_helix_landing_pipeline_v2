"""Clean loans: normalize, parse, quarantine-not-drop.

Decisions (data-proven, documented in README "Data dictionary decisions"):
  D1 origination_date: three formats; MM/DD/YYYY proven by 844 rows with day>12.
  D3 conflicting-duplicate loan_id: quarantine BOTH (no safe rule to pick one).
  D6 negative principal: quarantine.
  D8 borrower_info: flatten JSON to 4 typed columns; null-fill + flag on parse failure.
"""
import hashlib
import json
import re
from datetime import date

import pandas as pd

# Three origination_date formats present in the source (Profiler-confirmed).
_DATE_FORMATS = [
    "%Y-%m-%d",    # ISO: 2023-05-03
    "%d-%b-%Y",    # DD-Mon-YYYY: 22-Jan-2025
    "%m/%d/%Y",    # MM/DD/YYYY: 08/19/2020 — data-proven (day-segment >12 exists), not assumed
]


def classify_date_format(val) -> str | None:
    """Return a label for which of the three known formats a raw date string matches.

    Used by the sampler to prove every date-format variant is in the sample.
    """
    if not val or pd.isna(val):
        return None
    s = str(val).strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        return "iso"
    if re.match(r"^\d{1,2}-[A-Za-z]{3}-\d{4}$", s):
        return "dd_mon_yyyy"
    if re.match(r"^\d{1,2}/\d{1,2}/\d{4}$", s):
        return "mm_dd_yyyy"
    return "unknown"


def _parse_date(val) -> date | None:
    if not val or pd.isna(val):
        return None
    val = str(val).strip()
    for fmt in _DATE_FORMATS:
        try:
            return pd.to_datetime(val, format=fmt).date()
        except (ValueError, TypeError):
            continue
    return None


def _parse_principal(val) -> float | None:
    if not val or pd.isna(val):
        return None
    cleaned = re.sub(r"[$,\s]", "", str(val))
    try:
        return float(cleaned)
    except (ValueError, TypeError):
        return None


def parse_borrower_info(raw) -> dict:
    """Parse embedded JSON to 4 flat columns. On failure, null-fill + flag. Never drop."""
    empty = {
        "credit_score": None, "employment": None,
        "annual_income": None, "years_employed": None,
        "borrower_info_parse_fail": True,
    }
    if not raw or pd.isna(raw):
        return empty
    try:
        obj = json.loads(str(raw))
        return {
            "credit_score": int(obj["credit_score"]) if obj.get("credit_score") is not None else None,
            "employment": str(obj["employment"]) if obj.get("employment") is not None else None,
            "annual_income": float(obj["annual_income"]) if obj.get("annual_income") is not None else None,
            "years_employed": float(obj["years_employed"]) if obj.get("years_employed") is not None else None,
            "borrower_info_parse_fail": False,
        }
    except (ValueError, KeyError, TypeError):
        return empty


def _md5(val) -> str:
    return hashlib.md5(str(val).encode()).hexdigest()


def clean_loans(df_raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (clean_df, quarantine_df). Bad rows are isolated, never dropped silently."""
    quarantine_rows: list[dict] = []
    df = df_raw.copy()

    # Normalize categoricals (source has many casing variants).
    df["product_type"] = df["product_type"].str.strip().str.lower()
    df["origination_channel"] = df["origination_channel"].str.strip().str.lower()
    df["status"] = df["status"].str.strip().str.lower()

    # Principal: parse, quarantine negatives (D6).
    df["principal_amount"] = df["principal_amount"].apply(_parse_principal)
    negative_mask = df["principal_amount"].notna() & (df["principal_amount"] < 0)
    for _, row in df[negative_mask].iterrows():
        quarantine_rows.append({"source": "loans", "row_id": row["loan_id"],
                                "reason": "negative_principal", "raw_data": row.to_dict()})
    df = df[~negative_mask].reset_index(drop=True)

    # Dates + numerics (D1).
    df["origination_date"] = df["origination_date"].apply(_parse_date)
    df["interest_rate"] = pd.to_numeric(df["interest_rate"], errors="coerce")
    df["term_months"] = pd.to_numeric(df["term_months"], errors="coerce").astype("Int64")

    # Flatten borrower_info JSON (D8).
    borrower_parsed = df["borrower_info"].apply(parse_borrower_info)
    borrower_df = pd.DataFrame(list(borrower_parsed), index=df.index)
    df = pd.concat([df.drop(columns=["borrower_info"]), borrower_df], axis=1)

    # Dedup loan_id (D3): exact dups -> keep first; conflicting dups -> quarantine both.
    dup_mask = df.duplicated(subset=["loan_id"], keep=False)
    dup_df = df[dup_mask].copy()
    if not dup_df.empty:
        conflicting_ids: set = set()
        for loan_id, grp in dup_df.groupby("loan_id"):
            if grp.drop(columns=["loan_id"]).drop_duplicates().shape[0] != 1:
                conflicting_ids.add(loan_id)
        for _, row in df[df["loan_id"].isin(conflicting_ids)].iterrows():
            quarantine_rows.append({"source": "loans", "row_id": row["loan_id"],
                                    "reason": "conflicting_duplicate", "raw_data": row.to_dict()})
        df = df[~df["loan_id"].isin(conflicting_ids)]
        df = df.drop_duplicates(subset=["loan_id"], keep="first").reset_index(drop=True)

    # SCD2-ready surrogate key columns (full SCD2 population deferred — see README).
    df["loan_sk"] = df["loan_id"].apply(_md5)
    df["is_current"] = True
    df["valid_from"] = df["origination_date"]
    df["valid_to"] = None

    col_order = [
        "loan_id", "customer_id", "product_type", "principal_amount",
        "interest_rate", "term_months", "origination_date", "origination_channel",
        "status", "credit_score", "employment", "annual_income", "years_employed",
        "borrower_info_parse_fail", "loan_sk", "is_current", "valid_from", "valid_to",
    ]
    df = df[col_order]

    quarantine_df = pd.DataFrame(quarantine_rows,
                                 columns=["source", "row_id", "reason", "raw_data"])
    return df, quarantine_df
