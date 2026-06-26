"""End-to-end on a small fixture: smart sample -> clean -> DQ -> star model.

Proves the phases compose and the grain/RI invariants hold on modeled output.
"""
from src.dq.checks import run_all_checks
from src.sampling.smart_sample import smart_sample
from src.transform.clean_loans import clean_loans
from src.transform.clean_payments import clean_payments
from src.transform.model import build_dim_loan, build_fact_payment


def test_e2e_sample_to_star_model(raw_loans, raw_payments):
    # Phase-1 style: sample, then run the SAME clean/model the full run uses.
    s_loans, s_payments, manifest = smart_sample(raw_loans, raw_payments, rate=1.0, seed=42)

    loans_clean, loans_q = clean_loans(s_loans)
    payments_clean, payments_q = clean_payments(s_payments, loans_clean)

    dq = run_all_checks(loans_clean, payments_clean)
    assert dq["overall_passed"], dq  # CRITICAL checks pass on clean data

    dim_loan = build_dim_loan(loans_clean)
    fact_payment = build_fact_payment(payments_clean, dim_loan)

    # Grain: dim_loan unique on loan_id; fact_payment unique on payment_id.
    assert dim_loan["loan_id"].is_unique
    assert fact_payment["payment_id"].is_unique

    # Referential integrity: every fact row resolves to a dim row (surrogate key present).
    assert fact_payment["loan_sk"].notna().all()
    assert set(fact_payment["loan_id"]).issubset(set(dim_loan["loan_id"]))

    # Quarantine-not-drop: bad rows preserved, not lost.
    assert not loans_q.empty
    assert not payments_q.empty
