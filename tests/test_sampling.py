"""Unit tests for smart sampling — the headline feature, so it gets the most scrutiny."""
from src.sampling.smart_sample import (
    detect_loan_edge_cases,
    detect_payment_edge_cases,
    smart_sample,
    stratified_loan_indices,
)


def test_edge_detection_finds_every_class(raw_loans):
    edges = detect_loan_edge_cases(raw_loans)
    assert len(edges["conflicting_duplicate"]) == 2   # both L5 rows
    assert len(edges["malformed_borrower_info"]) == 1  # L3
    assert len(edges["negative_principal"]) == 1       # L4
    assert len(edges["date_format_variant"]) == 3      # iso, dd-mon, mm/dd


def test_payment_edge_detection(raw_loans, raw_payments):
    valid = set(raw_loans["loan_id"])
    edges = detect_payment_edge_cases(raw_payments, valid)
    assert len(edges["orphan_payment"]) == 1   # P3 -> L999
    assert len(edges["null_amount"]) == 1      # P4
    assert len(edges["missing_timezone"]) == 1 # P2


def test_stratified_allocation_never_exceeds_population(raw_loans):
    idx, report = stratified_loan_indices(raw_loans, rate=0.5, seed=42)
    for stratum, s in report.items():
        assert s["sample"] <= s["population"]


def test_smart_sample_forces_all_edge_cases_in(raw_loans, raw_payments):
    # Even at a tiny rate, every edge class must appear (forced overlay).
    s_loans, s_payments, manifest = smart_sample(raw_loans, raw_payments, rate=0.01, seed=42)
    for cls, cov in manifest["loan_edge_coverage"].items():
        assert cov["in_sample"] == cov["population"], f"{cls} not fully covered"


def test_smart_sample_preserves_referential_integrity(raw_loans, raw_payments):
    # Non-orphan sampled payments must reference a sampled loan (RI preserved by design).
    s_loans, s_payments, _ = smart_sample(raw_loans, raw_payments, rate=1.0, seed=42)
    sampled_loan_ids = set(s_loans["loan_id"])
    non_orphan = s_payments[s_payments["loan_id"].isin(set(raw_loans["loan_id"]))]
    assert non_orphan["loan_id"].isin(sampled_loan_ids).all()


def test_manifest_separates_representative_from_overlay(raw_loans, raw_payments):
    _, _, manifest = smart_sample(raw_loans, raw_payments, rate=0.5, seed=42)
    # The 1% claim integrity: stratified and edge-overlay counts are reported separately.
    assert "stratified_loan_count" in manifest
    assert "edge_overlay_loan_count" in manifest
