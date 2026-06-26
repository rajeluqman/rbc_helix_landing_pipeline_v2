# Cabinet Debate Context — Helix Lending v2 (RBC take-home)

You are a cabinet member debating the **v2** design of a take-home DE assessment.
Argue from YOUR role only. Be concrete, cite trade-offs, take a position. Do NOT
write code. Output: your POSITION, your KEY ARGUMENTS, and any VETO/CONDITION you raise.

## The assessment (Helix Lending)
Two messy sources, local-only, ~4-5h budget. Deliver pipeline + DQ + observability +
tests + README + AI_LOG. Free choice of modeling/orchestration but MUST justify.
Hard warning in the brief: **do not pad with busywork — they will notice.**
- `loans.csv` ~10,030 rows: mixed casing, mixed date formats (MM/DD/YYYY proven by data),
  embedded JSON in `borrower_info`, 32 conflicting-duplicate loan_id pairs, negative principals.
- `payments.jsonl` ~74,786 rows: nested payment_method/metadata, ~20% missing timezone,
  253 orphan payments (loan_id not in loans), null amounts.

## v1 (already submitted, solid baseline)
Star schema (dim_loan + fact_payment, grain = 1 row/payment_id), justified vs OBT & snowflake.
Python+pandas transforms, DuckDB + dbt-duckdb model layer, custom DQ gate (freshness,
completeness, uniqueness, RI), quarantine-not-drop, structured JSON logging, run_metrics.json,
lineage doc. 5 data-dictionary decisions data-proven.

## v2 proposal (what we're debating)
Infra UNCHANGED from RBC: local Python + pandas + DuckDB + dbt-duckdb. No cloud/Spark/S3.
Two NEW headline features:
1. **Smart stratified sampling → sign-off gate → full process.** Phase 1: take a 1%
   *stratified* sample (by product_type x status x tz-variant) that ALSO guarantees inclusion
   of every edge-case class (conflicting dups, orphans, malformed JSON, each date format).
   Run it through staging, profile it, project to full-run, emit SIGN_OFF_REPORT.md. STOP.
   Phase 2: refuses to run until a human approves (file token `output/SIGN_OFF.approved`
   or `--approve` CLI flag), THEN processes the full dataset.
2. **Governance-as-code, right-sized:** ~5 ADRs mapping real decisions, 3 contract gates
   (schema, referential-integrity/lineage, doc-reference), a pre-edit governance hook,
   an auto-generated REPO_MAP, static-only CI. Ported in PATTERN from a larger project,
   deliberately trimmed to what earns its place at 10k rows.

## The contested questions (answer the ones in YOUR lane)
Q1. At 10k/75k rows the FULL run takes ~40s. Does sample-first + sign-off EARN its place,
    or is it ceremony / padding the brief warns against? When does it become real value?
Q2. What makes the sampling "smart" and defensible? Stratify on what? How do we PROVE the
    sample's edge-case coverage and bias properties rather than just asserting "1%"?
Q3. Does the governance port (ADRs, contracts, hook, REPO_MAP, CI) cross from
    "production mindset" into "over-engineering for 10k rows"? Where exactly is the line?
Q4. Sign-off gate mechanism: file-token + CLI flag — auditable enough? Failure modes?
Q5. Carry v1's star schema forward unchanged, or does sampling/sign-off change the model?
