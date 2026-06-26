# ADR-001 — Star schema over OBT and snowflake

**Status:** Accepted · **Owner:** @data-architect · **Date:** 2026-06-25

## Context
Two sources (loans, payments) must land as a queryable model answering: 30-day
delinquency by product, payment-vs-terms anomalies, source health. Free choice of
modeling, but it must be justified.

## Decision
Model as a **star schema**: `dim_loan` (grain = 1 row / loan_id) + `fact_payment`
(grain = 1 row / payment_id), joined on a surrogate key `loan_sk`.

## Alternatives considered
- **One Big Table (OBT):** repeats every loan attribute across all its payments
  (~7.5× payments/loan = 7.5× redundancy) and breaks SCD2 — a changed loan attribute
  can't be tracked without duplicating the flat row. Rejected.
- **Snowflake (further-normalized dims):** extra joins (dim_borrower, dim_product) buy
  nothing at 10k rows; query simplicity is the constraint, not storage. Rejected.

## Consequences
- Clean grain, SCD2-ready columns (`loan_sk`, `is_current`, `valid_from`, `valid_to`)
  on `dim_loan` (population deferred — see README "more time").
- **Binding for v2:** the sample run (Phase 1) and full run (Phase 2) use the *same*
  model definition. Sampling changes row count, never grain or shape. See ADR-002.
