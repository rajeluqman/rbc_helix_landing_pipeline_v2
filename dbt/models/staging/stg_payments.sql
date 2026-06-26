-- WHAT: Staging clean payments dari fact_payment (DuckDB landed table).
-- WHY : staging = explicit casting only, no business logic.
-- WHEN: dbt run, upstream dari mart models.

SELECT
    payment_id,
    loan_id,
    loan_sk,
    CAST(amount            AS DOUBLE)                    AS amount,
    CAST(timestamp         AS TIMESTAMPTZ)               AS payment_timestamp,
    payment_method_type,
    payment_method_last_four,
    payment_method_bank,
    metadata_source,
    metadata_user_agent,
    tz_assumed
FROM {{ source('main', 'fact_payment') }}
