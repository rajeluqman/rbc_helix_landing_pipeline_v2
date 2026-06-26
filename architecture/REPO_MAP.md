# REPO_MAP — generated index (do not edit by hand)

> Run `python scripts/gen_repo_map.py` to regenerate. CI checks freshness.

| file | purpose |
|---|---|
| `src/cli.py` | Two-phase pipeline CLI (ADR-002 + ADR-003). |
| `src/config.py` | Central config — paths + constants for the whole pipeline. |
| `src/dq/checks.py` | Data-quality gate. Runs on CLEAN data, so these are post-clean invariants: |
| `src/gate/signoff.py` | Sign-off gate (ADR-003) — hash-bound, fail-closed. |
| `src/ingest/load_loans.py` | Bronze ingest for loans.csv — load everything as string, defer typing to clean. |
| `src/ingest/load_payments.py` | Bronze ingest for payments.jsonl — flatten nested JSON to columns, defer typing. |
| `src/observability/logging_config.py` | Structured JSON logging. One line per event, machine-parseable, extra= fields preserved. |
| `src/observability/run_metrics.py` | Run metrics → output/run_metrics.json. |
| `src/profiling/report.py` | Generate SIGN_OFF_REPORT.md + sample_profile.json from the Phase-1 sample. |
| `src/sampling/smart_sample.py` | Smart sampling (ADR-002) — Phase 1's core. |
| `src/transform/clean_loans.py` | Clean loans: normalize, parse, quarantine-not-drop. |
| `src/transform/clean_payments.py` | Clean payments: normalize nested fields, UTC timestamps, quarantine orphans + nulls. |
| `src/transform/model.py` | Star-schema model build (ADR-001): dim_loan + fact_payment. |
| `tests/conftest.py` | Shared fixtures — a tiny in-memory dataset that deliberately contains every edge class. |
| `tests/contract_doc_reference.py` | Doc-reference contract (ADR-004) — lightweight staleness guard. |
| `tests/contract_ri_lineage.py` | Referential-integrity / lineage contract (ADR-004). |
| `tests/contract_schema.py` | Schema contract (ADR-004). |
| `tests/test_e2e.py` | End-to-end on a small fixture: smart sample -> clean -> DQ -> star model. |
| `tests/test_gate.py` | Unit tests for the sign-off gate — the audit trail must actually bind. |
| `tests/test_sampling.py` | Unit tests for smart sampling — the headline feature, so it gets the most scrutiny. |
| `tests/test_transforms.py` | Unit tests for transformation logic — the decisions that need defending. |
| `scripts/gen_repo_map.py` | Generate architecture/REPO_MAP.md — a derived file->purpose index. |
| `dbt/models/marts/mart_delinquency.sql` | WHAT: 30-day delinquency rate by loan product type. |
| `dbt/models/marts/mart_payment_anomaly.sql` | WHAT: Loans with payment patterns inconsistent with their loan terms. |
| `dbt/models/marts/mart_source_health.sql` | WHAT: Data freshness and completeness summary across source tables. |
| `dbt/models/staging/stg_loans.sql` | WHAT: Staging clean loans dari dim_loan (DuckDB landed table). |
| `dbt/models/staging/stg_payments.sql` | WHAT: Staging clean payments dari fact_payment (DuckDB landed table). |
