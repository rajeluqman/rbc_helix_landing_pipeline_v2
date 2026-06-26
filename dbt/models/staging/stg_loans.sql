-- WHAT: Staging clean loans dari dim_loan (DuckDB landed table).
-- WHY : staging = explicit casting + rename only, no business logic.
-- WHEN: dbt run, upstream dari all mart models.

SELECT
    loan_id,
    customer_id,
    product_type,
    CAST(principal_amount AS DECIMAL(18,2))  AS principal_amount,
    CAST(interest_rate    AS DOUBLE)          AS interest_rate,
    CAST(term_months      AS INTEGER)         AS term_months,
    CAST(origination_date AS DATE)            AS origination_date,
    origination_channel,
    status,
    CAST(credit_score     AS INTEGER)         AS credit_score,
    employment,
    annual_income,
    years_employed,
    borrower_info_parse_fail,
    loan_sk,
    is_current,
    valid_from,
    valid_to
FROM {{ source('main', 'dim_loan') }}
