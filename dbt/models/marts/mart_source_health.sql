-- WHAT: Data freshness and completeness summary across source tables.
-- WHY : Business Question #3 — operational observability for the pipeline.
-- GRAIN: 1 row (single summary snapshot).

WITH loan_stats AS (
    SELECT
        COUNT(*)                                        AS loans_row_count,
        MAX(origination_date)                           AS loans_max_origination_date,
        DATEDIFF('day', MAX(origination_date), CURRENT_DATE)
                                                        AS loans_days_since_latest,
        COUNT(CASE WHEN customer_id IS NULL THEN 1 END) AS loans_null_customer_id
    FROM {{ ref('stg_loans') }}
),

payment_stats AS (
    SELECT
        COUNT(*)                                        AS payments_row_count,
        MAX(payment_timestamp)                          AS payments_max_timestamp,
        DATEDIFF('day', CAST(MAX(payment_timestamp) AS DATE), CURRENT_DATE)
                                                        AS payments_days_since_latest,
        COUNT(CASE WHEN tz_assumed = TRUE THEN 1 END)   AS payments_tz_assumed_count
    FROM {{ ref('stg_payments') }}
)

SELECT
    l.loans_row_count,
    l.loans_max_origination_date,
    l.loans_days_since_latest,
    l.loans_null_customer_id,
    p.payments_row_count,
    p.payments_max_timestamp,
    p.payments_days_since_latest,
    p.payments_tz_assumed_count,
    CURRENT_DATE                                        AS snapshot_date
FROM loan_stats l
CROSS JOIN payment_stats p
