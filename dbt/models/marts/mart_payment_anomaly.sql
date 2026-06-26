-- WHAT: Loans with payment patterns inconsistent with their loan terms.
-- WHY : Business Question #2 — flag data quality / fraud / system issues.
-- GRAIN: 1 row per loan_id that triggers at least one rule.
-- RULES:
--   R1_OVERPAY          : total paid > 101% of full expected repayment
--   R2_PRE_ORIGINATION  : earliest payment before loan origination date
--   R3_POST_TERMINATION : payment after expected end date for closed/charged-off loans
--   R4_AMOUNT_OUTLIER   : single payment > 3x monthly schedule OR any payment <= 0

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
        CASE
            WHEN (interest_rate / 100.0) / 12.0 = 0
                THEN principal_amount / NULLIF(term_months, 0)
            ELSE
                principal_amount
                * ((interest_rate / 100.0) / 12.0)
                / (1.0 - POWER(1.0 + (interest_rate / 100.0) / 12.0, -term_months))
        END                                                      AS scheduled_monthly_payment,
        -- Expected loan end date
        CAST(origination_date AS TIMESTAMP)
            + INTERVAL '1 month' * term_months                   AS expected_end_ts
    FROM {{ ref('stg_loans') }}
),

payment_agg AS (
    SELECT
        loan_id,
        SUM(amount)              AS total_paid,
        MIN(payment_timestamp)   AS first_payment_ts,
        MAX(payment_timestamp)   AS last_payment_ts,
        MAX(amount)              AS max_single_payment,
        MIN(amount)              AS min_single_payment
    FROM {{ ref('stg_payments') }}
    GROUP BY loan_id
),

loan_flags AS (
    SELECT
        l.loan_id,
        l.customer_id,
        l.product_type,
        l.scheduled_monthly_payment,
        l.term_months,
        l.origination_date,
        l.status,
        -- R1: Overpay — paid more than 101% of total expected
        CASE
            WHEN p.total_paid > (l.scheduled_monthly_payment * l.term_months * 1.01)
            THEN TRUE ELSE FALSE
        END                                                      AS rule_r1_overpay,
        -- R2: Pre-origination payment
        CASE
            WHEN p.first_payment_ts < CAST(l.origination_date AS TIMESTAMP)
            THEN TRUE ELSE FALSE
        END                                                      AS rule_r2_pre_origination,
        -- R3: Post-termination payment on closed/charged-off loan
        CASE
            WHEN l.status IN ('closed', 'charged_off')
             AND p.last_payment_ts > l.expected_end_ts
            THEN TRUE ELSE FALSE
        END                                                      AS rule_r3_post_termination,
        -- R4: Single payment outlier — >3x monthly or <= 0
        CASE
            WHEN p.max_single_payment > (l.scheduled_monthly_payment * 3)
              OR p.min_single_payment <= 0
            THEN TRUE ELSE FALSE
        END                                                      AS rule_r4_amount_outlier
    FROM loan_schedule l
    INNER JOIN payment_agg p ON p.loan_id = l.loan_id
)

SELECT
    loan_id,
    customer_id,
    product_type,
    rule_r1_overpay,
    rule_r2_pre_origination,
    rule_r3_post_termination,
    rule_r4_amount_outlier,
    (
        CAST(rule_r1_overpay         AS INTEGER)
      + CAST(rule_r2_pre_origination AS INTEGER)
      + CAST(rule_r3_post_termination AS INTEGER)
      + CAST(rule_r4_amount_outlier  AS INTEGER)
    )                                                            AS total_rules_triggered
FROM loan_flags
WHERE
       rule_r1_overpay
    OR rule_r2_pre_origination
    OR rule_r3_post_termination
    OR rule_r4_amount_outlier
ORDER BY total_rules_triggered DESC, loan_id
