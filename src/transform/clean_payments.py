"""Clean payments: normalize nested fields, UTC timestamps, quarantine orphans + nulls.

Decisions:
  D2 missing-timezone (~20%): assume UTC, flag tz_assumed=True so downstream can caveat.
  D4 orphan payment (loan_id not in loans): quarantine, exclude from fact.
  D5 null amount: quarantine.
"""
import re

import pandas as pd

_TZ_NAIVE_PATTERN = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?$"


def has_timezone(raw) -> bool | None:
    """True if the raw timestamp string carries explicit tz info. Used by the sampler
    to prove both tz-variants are present in the sample."""
    if not raw or pd.isna(raw):
        return None
    return not bool(re.match(_TZ_NAIVE_PATTERN, str(raw).strip()))


def _parse_amount(val) -> float | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    try:
        return float(str(val).strip())
    except (ValueError, TypeError):
        return None


def _parse_timestamp(raw) -> tuple[pd.Timestamp | None, bool]:
    """Return (utc_timestamp, tz_assumed). tz_assumed=True when source had no tz (D2)."""
    if not raw or pd.isna(raw):
        return None, False
    raw = str(raw).strip()
    no_tz = bool(re.match(_TZ_NAIVE_PATTERN, raw))
    try:
        if no_tz:
            ts = pd.to_datetime(raw, utc=False).tz_localize("UTC")
        else:
            ts = pd.to_datetime(raw, utc=True)
        return ts, no_tz
    except (ValueError, TypeError):
        return None, False


def clean_payments(df_raw: pd.DataFrame,
                   loans_clean: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    quarantine_rows: list[dict] = []
    df = df_raw.copy()

    # Rename flattened nested fields to the target schema.
    rename_map = {
        "payment_method_details_last_four": "payment_method_last_four",
        "payment_method_details_bank": "payment_method_bank",
    }
    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})

    # Ensure optional columns exist even if no record carried them.
    for col in ["payment_method_type", "payment_method_last_four", "payment_method_bank",
                "metadata_source", "metadata_user_agent"]:
        if col not in df.columns:
            df[col] = None

    # Amount: parse, quarantine null (D5).
    df["amount"] = df["amount"].apply(_parse_amount)
    null_amount_mask = df["amount"].isna()
    for _, row in df[null_amount_mask].iterrows():
        quarantine_rows.append({"source": "payments", "row_id": row.get("payment_id"),
                                "reason": "null_amount", "raw_data": row.to_dict()})
    df = df[~null_amount_mask].reset_index(drop=True)

    # Timestamp -> UTC + tz_assumed flag (D2).
    parsed = df["timestamp"].apply(_parse_timestamp)
    df["timestamp"] = [p[0] for p in parsed]
    df["tz_assumed"] = [p[1] for p in parsed]

    # Orphan detection (D4): loan_id not present in clean loans.
    valid_loan_ids = set(loans_clean["loan_id"].dropna().unique())
    orphan_mask = ~df["loan_id"].isin(valid_loan_ids)
    for _, row in df[orphan_mask].iterrows():
        quarantine_rows.append({"source": "payments", "row_id": row.get("payment_id"),
                                "reason": "orphan_payment", "raw_data": row.to_dict()})

    df_clean = df[~orphan_mask].copy()
    df_clean = df_clean.drop_duplicates(subset=["payment_id"], keep="first").reset_index(drop=True)

    col_order = [
        "payment_id", "loan_id", "amount", "timestamp",
        "payment_method_type", "payment_method_last_four", "payment_method_bank",
        "metadata_source", "metadata_user_agent", "tz_assumed",
    ]
    df_clean = df_clean[col_order]

    quarantine_df = pd.DataFrame(quarantine_rows,
                                 columns=["source", "row_id", "reason", "raw_data"])
    return df_clean, quarantine_df
