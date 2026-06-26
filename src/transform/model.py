"""Star-schema model build (ADR-001): dim_loan + fact_payment.

Grain: dim_loan = 1 row/loan_id; fact_payment = 1 row/payment_id.
The model definition is identical for the sample run (Phase 1) and the full run
(Phase 2) — sampling only changes the row count fed in, never the shape (ADR-002 D1).
"""
import pandas as pd


def build_dim_loan(loans_clean: pd.DataFrame) -> pd.DataFrame:
    # dim_loan is already shaped by clean_loans (SCD2 cols added there). Copy to protect source.
    return loans_clean.copy()


def build_fact_payment(payments_clean: pd.DataFrame, dim_loan: pd.DataFrame) -> pd.DataFrame:
    # Orphans already excluded in clean_payments. Pull surrogate key into the fact.
    sk_map = dim_loan[["loan_id", "loan_sk"]].drop_duplicates(subset=["loan_id"])
    fact = payments_clean.merge(sk_map, on="loan_id", how="left")
    col_order = [
        "payment_id", "loan_id", "loan_sk", "amount", "timestamp",
        "payment_method_type", "payment_method_last_four", "payment_method_bank",
        "metadata_source", "metadata_user_agent", "tz_assumed",
    ]
    return fact[col_order].reset_index(drop=True)
