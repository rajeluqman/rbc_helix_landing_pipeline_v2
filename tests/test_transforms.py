"""Unit tests for transformation logic — the decisions that need defending."""
from src.transform.clean_loans import clean_loans, classify_date_format
from src.transform.clean_payments import clean_payments, has_timezone


def test_date_formats_all_parse(raw_loans):
    clean, _ = clean_loans(raw_loans)
    # every non-quarantined loan got a real date
    assert clean["origination_date"].notna().all()


def test_classify_date_format():
    assert classify_date_format("2023-05-03") == "iso"
    assert classify_date_format("22-Jan-2025") == "dd_mon_yyyy"
    assert classify_date_format("08/19/2020") == "mm_dd_yyyy"


def test_principal_currency_stripped(raw_loans):
    clean, _ = clean_loans(raw_loans)
    mortgage = clean[clean["loan_id"] == "L3"].iloc[0]
    assert mortgage["principal_amount"] == 250000.0  # "$250,000" parsed


def test_negative_principal_quarantined(raw_loans):
    clean, quar = clean_loans(raw_loans)
    assert "L4" not in set(clean["loan_id"])
    assert "negative_principal" in set(quar["reason"])


def test_conflicting_duplicate_quarantines_both(raw_loans):
    clean, quar = clean_loans(raw_loans)
    # both L5 rows quarantined, none kept
    assert "L5" not in set(clean["loan_id"])
    assert (quar["reason"] == "conflicting_duplicate").sum() == 2


def test_malformed_json_flagged_not_dropped(raw_loans):
    import pandas as pd
    clean, _ = clean_loans(raw_loans)
    l3 = clean[clean["loan_id"] == "L3"].iloc[0]
    assert l3["borrower_info_parse_fail"]   # flagged
    assert pd.isna(l3["credit_score"])      # null-filled (NaN), not dropped


def test_timezone_assumed_flag(raw_loans, raw_payments):
    clean_l, _ = clean_loans(raw_loans)
    clean_p, _ = clean_payments(raw_payments, clean_l)
    p2 = clean_p[clean_p["payment_id"] == "P2"].iloc[0]
    assert p2["tz_assumed"]  # had no tz in source
    assert str(p2["timestamp"]).endswith("+00:00")  # normalized to UTC


def test_orphan_payment_quarantined(raw_loans, raw_payments):
    clean_l, _ = clean_loans(raw_loans)
    clean_p, quar = clean_payments(raw_payments, clean_l)
    assert "P3" not in set(clean_p["payment_id"])
    assert "orphan_payment" in set(quar["reason"])


def test_null_amount_quarantined(raw_loans, raw_payments):
    clean_l, _ = clean_loans(raw_loans)
    clean_p, quar = clean_payments(raw_payments, clean_l)
    assert "P4" not in set(clean_p["payment_id"])
    assert "null_amount" in set(quar["reason"])


def test_has_timezone_helper():
    assert has_timezone("2024-05-15T14:22:00Z") is True
    assert has_timezone("2024-05-15T14:22:00-05:00") is True
    assert has_timezone("2024-05-15T14:22:00") is False
