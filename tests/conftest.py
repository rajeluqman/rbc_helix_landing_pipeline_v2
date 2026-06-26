"""Shared fixtures — a tiny in-memory dataset that deliberately contains every edge class."""
import pandas as pd
import pytest


@pytest.fixture
def raw_loans():
    # 8 rows: clean x2, each date format, malformed JSON, negative principal, conflicting dup pair.
    return pd.DataFrame([
        {"loan_id": "L1", "customer_id": "C1", "product_type": "PERSONAL",
         "principal_amount": "10000.00", "interest_rate": "7.5", "term_months": "36",
         "origination_date": "2023-05-03", "origination_channel": "Web", "status": "Active",
         "borrower_info": '{"credit_score": 700, "employment": "salaried", "annual_income": 80000, "years_employed": 5}'},
        {"loan_id": "L2", "customer_id": "C2", "product_type": "auto",
         "principal_amount": "20000", "interest_rate": "5.0", "term_months": "60",
         "origination_date": "22-Jan-2025", "origination_channel": "branch", "status": "closed",
         "borrower_info": '{"credit_score": 650, "employment": "self", "annual_income": 60000, "years_employed": 3}'},
        {"loan_id": "L3", "customer_id": "C3", "product_type": "mortgage",
         "principal_amount": "$250,000", "interest_rate": "4.2", "term_months": "360",
         "origination_date": "08/19/2020", "origination_channel": "web", "status": "active",
         "borrower_info": "NOT VALID JSON {{{"},   # malformed
        {"loan_id": "L4", "customer_id": "C4", "product_type": "student",
         "principal_amount": "-500", "interest_rate": "3.0", "term_months": "120",
         "origination_date": "2021-11-16", "origination_channel": "web", "status": "default",
         "borrower_info": '{"credit_score": 600, "employment": "student", "annual_income": 0, "years_employed": 0}'},  # negative principal
        # conflicting duplicate pair (same id, different principal)
        {"loan_id": "L5", "customer_id": "C5", "product_type": "personal",
         "principal_amount": "15000", "interest_rate": "6.0", "term_months": "48",
         "origination_date": "2022-01-01", "origination_channel": "web", "status": "active",
         "borrower_info": '{"credit_score": 680, "employment": "salaried", "annual_income": 70000, "years_employed": 4}'},
        {"loan_id": "L5", "customer_id": "C5", "product_type": "personal",
         "principal_amount": "16000", "interest_rate": "6.0", "term_months": "48",
         "origination_date": "2022-01-01", "origination_channel": "web", "status": "active",
         "borrower_info": '{"credit_score": 680, "employment": "salaried", "annual_income": 70000, "years_employed": 4}'},
    ])


@pytest.fixture
def raw_payments():
    return pd.DataFrame([
        {"payment_id": "P1", "loan_id": "L1", "amount": 300.0,
         "timestamp": "2024-03-15T14:22:00-05:00", "payment_method_type": "ACH",
         "payment_method_details_last_four": "1234", "payment_method_details_bank": "Helix",
         "metadata_source": "mobile_app", "metadata_user_agent": "HelixApp/3.2"},
        {"payment_id": "P2", "loan_id": "L1", "amount": 300.0,
         "timestamp": "2024-04-15T14:22:00", "payment_method_type": "ACH",   # no tz
         "payment_method_details_last_four": "1234", "payment_method_details_bank": "Helix",
         "metadata_source": None, "metadata_user_agent": None},
        {"payment_id": "P3", "loan_id": "L999", "amount": 100.0,   # orphan
         "timestamp": "2024-05-15T14:22:00Z", "payment_method_type": "card",
         "payment_method_details_last_four": "9999", "payment_method_details_bank": "Other",
         "metadata_source": "web", "metadata_user_agent": "x"},
        {"payment_id": "P4", "loan_id": "L2", "amount": None,   # null amount
         "timestamp": "2024-06-15T14:22:00Z", "payment_method_type": "card",
         "payment_method_details_last_four": "0000", "payment_method_details_bank": "Other",
         "metadata_source": "web", "metadata_user_agent": "x"},
    ])
