-- WHAT: 30-day delinquency rate by loan product type.
-- WHY : Business Question #1 — which products have highest delinquency?
-- GRAIN: 1 row per product_type.
-- LOGIC:
--   scheduled_monthly_payment = P*r/(1-(1+r)^-n)  [amortization formula]
--     fallback when r=0: P/n
--   installments_due = LEAST(term_months, months elapsed since origination)
--   expected_paid_to_date = scheduled_monthly_payment * installments_due
--   delinquent_30d = actual_paid < (expected_paid - 1 scheduled payment)
--     [i.e. short by more than one full month]

WITH loan_schedule AS (
    SELECT
        loan_id,
        customer_id,
        product_type,
        principal_amount,
        interest_rate,
        term_months,
        origination_date,
        status,
        -- Monthly rate (decimal)
        (interest_rate / 100.0) / 12.0                                  AS monthly_rate,
        -- Amortisation payment; fallback to simple when rate=0
        CASE
            WHEN (interest_rate / 100.0) / 12.0 = 0
                THEN principal_amount / NULLIF(term_months, 0)
            ELSE
                principal_amount
                * ((interest_rate / 100.0) / 12.0)
                / (1.0 - POWER(1.0 + (interest_rate / 100.0) / 12.0, -term_months))
        END                                                              AS scheduled_monthly_payment,
        -- How many installments should have been paid by today
        LEAST(
            term_months,
            GREATEST(0, DATEDIFF('month', origination_date, CURRENT_DATE))
        )                                                                AS installments_due
    FROM {{ ref('stg_loans') }}
),

loan_expected AS (
    SELECT
        loan_id,
        customer_id,
        product_type,
        scheduled_monthly_payment,
        installments_due,
        scheduled_monthly_payment * installments_due                    AS expected_paid_to_date
    FROM loan_schedule
),

loan_actual AS (
    SELECT
        loan_id,
        SUM(amount)  AS actual_paid_to_date
    FROM {{ ref('stg_payments') }}
    GROUP BY loan_id
),

loan_flags AS (
    SELECT
        e.loan_id,
        e.customer_id,
        e.product_type,
        e.scheduled_monthly_payment,
        e.installments_due,
        e.expected_paid_to_date,
        COALESCE(a.actual_paid_to_date, 0.0)                            AS actual_paid_to_date,
        -- Delinquent when actual is short by more than 1 full monthly payment
        CASE
            WHEN e.installments_due = 0 THEN FALSE   -- loan not yet due
            WHEN COALESCE(a.actual_paid_to_date, 0.0)
                 < (e.expected_paid_to_date - e.scheduled_monthly_payment)
            THEN TRUE
            ELSE FALSE
        END                                                              AS is_delinquent_30d
    FROM loan_expected e
    LEFT JOIN loan_actual a ON a.loan_id = e.loan_id
)

SELECT
    product_type,
    COUNT(DISTINCT loan_id)                                              AS total_loans,
    COUNT(DISTINCT CASE WHEN is_delinquent_30d THEN loan_id END)        AS delinquent_loans,
    ROUND(
        COUNT(DISTINCT CASE WHEN is_delinquent_30d THEN loan_id END)
        * 1.0
        / NULLIF(COUNT(DISTINCT loan_id), 0),
        4
    )                                                                    AS delinquency_rate_30d,
    CURRENT_DATE                                                         AS snapshot_date
FROM loan_flags
GROUP BY product_type
ORDER BY delinquency_rate_30d DESC NULLS LAST

