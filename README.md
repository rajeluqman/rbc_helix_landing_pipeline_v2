# Helix Lending — Data Engineering Pipeline (v2)

A small, production-shaped pipeline that lands two messy sources
(`data/loans.csv`, `data/payments.jsonl`) into a queryable **star schema**, with a
**smart-sample → human sign-off → full-run** flow and **governance enforced as code**.

> **What's new vs a straight pipeline.** The headline is a two-phase design: Phase 1
> validates the logic on a *provably edge-complete* 1% sample and emits a sign-off report;
> Phase 2 runs the full data only after a hash-bound approval, and re-runs the full DQ gate
> regardless. This is the production pattern for an at-scale lending ledger, demonstrated at
> small scale. See [`debate_log_decision.md`](debate_log_decision.md) for how (and why) this
> was decided — including an agent that **vetoed** the feature and how the veto was resolved.

---

## How to run

```bash
bash setup.sh                                   # venv + deps
source .venv/bin/activate

# two-phase, the intended flow:
python -m src.cli sample                        # Phase 1 -> output/SIGN_OFF_REPORT.md, STOP
#   ... a human reviews output/SIGN_OFF_REPORT.md ...
python -m src.cli approve --approver "Your Name"
python -m src.cli run-full                      # Phase 2 -> full DQ re-run -> land

# or all at once (demo / CI), auto-approval is logged honestly:
python -m src.cli all --approver "Your Name"

cd dbt && DBT_PROFILES_DIR=. dbt build && cd ..  # 5 models + 23 tests
pytest -q                                        # 22 unit + e2e tests
```

Outputs in `output/`: `helix.duckdb`, `dim_loan.parquet`, `fact_payment.parquet`,
`SIGN_OFF_REPORT.md`, `sample_profile.json`, `run_metrics.json`.

---

## Architecture & choices (and why)

### Modeling — star schema (ADR-001)
`dim_loan` (grain = 1 row/`loan_id`) + `fact_payment` (grain = 1 row/`payment_id`), joined on
surrogate key `loan_sk`. Chosen over:
- **One Big Table:** ~7.5× redundancy (avg payments/loan) and breaks SCD2 history tracking.
- **Snowflake:** extra joins buy nothing at 10k rows; query simplicity is the constraint.

SCD2-ready columns (`loan_sk`, `is_current`, `valid_from`, `valid_to`) are present;
population is deferred (see "more time").

### Smart sampling (ADR-002) — the "1%" is honest
A naive random 1% would contain ≈0 of the classes that matter (orphans ~0.34%, conflicting
dups ~0.3%) — a sign-off based on it would lie about the full run. "Smart" = two separated parts:
1. **Stratified draw** — proportional 1% across `product_type × status`, largest-remainder
   rounding (the *representative* part).
2. **Edge-case overlay** — every failure class forced in deterministically (the *coverage*
   part): conflicting-duplicate loans, malformed JSON, negative principal, each date format;
   orphan / null-amount / both-timezone payments.

The report keeps them **separate** so the representative-% claim isn't contaminated.
Referential integrity is preserved in the sample: payments **follow** the sampled loans
rather than being sampled independently. Deterministic (`seed=42`) so a sign-off is reproducible.

### Sign-off gate (ADR-003) — hash-bound, fail-closed
Phase 1 writes a SHA-256 of the report into `SIGN_OFF.required`; approval must echo that hash;
Phase 2 runs only on a match. Re-running the sample **auto-invalidates** a prior approval.
`--unattended` bypasses for CI but logs `GATE BYPASSED`. The gate certifies **logic**, not
cleanliness — so **Phase 2 always re-runs the full DQ gate**.

### Engine & orchestration
DuckDB + dbt-duckdb for the model layer; pandas for transforms — right-sized for 10k rows;
Spark/warehouse would be over-engineering. Orchestration is a clean two-phase CLI; a real DAG
(Airflow/Dagster) is noted under "more time".

### DQ — custom gate (a "data contract")
Freshness, completeness, uniqueness, referential integrity. Severity matrix: completeness /
uniqueness / RI are **CRITICAL** (on clean data these are post-clean invariants — a failure
means the cleaning is broken); freshness is **WARNING** (source is historical). Bad rows are
**quarantined, never dropped** — in regulated lending a dropped row is a lost audit artifact.

---

## Data model (ERD)

Paste [`architecture/erd.dbml`](architecture/erd.dbml) into <https://dbdiagram.io/> to render.
Sample:

```dbml
Table dim_loan {
  loan_sk    varchar [pk, note: 'md5(loan_id), SCD2-ready']
  loan_id    varchar [unique, not null]
  product_type varchar [note: 'personal|auto|mortgage|student']
  principal_amount decimal
  origination_date date [note: '3 source formats; MM/DD/YYYY data-proven']
  status     varchar
  credit_score integer [note: 'from borrower_info JSON; null if parse failed']
  borrower_info_parse_fail boolean
  is_current boolean
}

Table fact_payment {
  payment_id varchar [pk]
  loan_id    varchar [not null]
  loan_sk    varchar [not null, note: 'FK -> dim_loan.loan_sk']
  amount     double
  timestamp  timestamptz [note: 'normalized to UTC; tz_assumed flags inferred']
  tz_assumed boolean
}

Table quarantine {
  source varchar
  row_id varchar
  reason varchar [note: 'conflicting_duplicate|negative_principal|orphan_payment|null_amount']
  raw_data varchar [note: 'full original row — audit trail, never dropped']
}

Ref: fact_payment.loan_sk > dim_loan.loan_sk
```

---

## Data dictionary decisions (the dictionary is partial — these are resolved by the data)

1. **`origination_date` format** — three formats present. The slash format is **MM/DD/YYYY**,
   proven by rows whose second segment exceeds 12 (can only be days). Not an assumption.
2. **Missing timezone (~20% of payments)** — assume **UTC**, flag `tz_assumed=True` so
   downstream can caveat. Timestamps normalized to UTC.
3. **Conflicting duplicate `loan_id`** — **quarantine both**. No reliable timestamp exists to
   pick a winner; silently dropping a version of a loan record is a compliance risk.
4. **Orphan payments** — quarantine, exclude from `fact_payment`. RI enforced at the gate.
5. **Malformed `borrower_info` JSON** — null-fill the 4 derived columns + flag
   `borrower_info_parse_fail=True` so analysts know nulls are DQ artifacts, not missing data.

---

## Latest run (real numbers)

| stage | rows in | rows out | quarantined |
|---|---:|---:|---:|
| ingest | — | 84,816 | — |
| clean_loans | 10,030 | 9,979 | 37 |
| clean_payments | 74,786 | 74,428 | 328 |

DQ (full): completeness ✅ · uniqueness ✅ · referential_integrity ✅ · freshness ⚠️ (historical).
dbt: 5 models, 23 tests pass. pytest: 22 pass.

---

## Observability
- Structured JSON logs (one event/line) — `src/observability/logging_config.py`.
- `output/run_metrics.json` — per-stage rows in/out/quarantined, duration, DQ result, the
  **gate decision**, overall status. (v1 shipped two competing metrics classes; v2 has one.)
- Lineage: `architecture/erd.dbml` + `architecture/REPO_MAP.md` (generated).

## Governance as code (right-sized — ADR-004)
Every "it works" is backed by a gate that runs — see [`tests/GATES.md`](tests/GATES.md):
pytest · sign-off gate · full DQ gate · RI/lineage + schema + doc-reference contracts ·
REPO_MAP freshness · dbt tests. CI (`.github/workflows/ci.yml`) runs the static ones ($0,
no secrets). Scope was deliberately trimmed for 10k rows; the trimming is documented, not hidden.

## Known limitations
1. **Full reload only** — no incremental/CDC ingestion; every run reprocesses everything.
2. **SCD2 columns present but not populated** — no historical status transitions yet.
3. **Single-machine DuckDB** — at 100× volume the transform layer would move to a warehouse.
4. **Freshness always WARNs** — source is historical; needs a separate extract-date watermark.
5. **Sample rates are estimates** — true population rates are only known after the full run
   (by design — ADR-003); the report says so explicitly.

## What I'd do with more time
- Incremental ingestion (watermark/CDC); populate SCD2 with a merge/upsert.
- Reconcile the sample's *projected* DQ rates against the *actual* full-run rates and append
  the delta to the report — closes the loop on "is the sampling actually representative".
- Swap dbt-duckdb → dbt-snowflake (drop-in); PII masking on borrower fields before any cloud.
- Promote the CLI to an Airflow/Dagster DAG with the sign-off as a real task dependency.

## Dependencies (each justified)
`duckdb` (embedded SQL engine) · `dbt-duckdb` (tested/documented model layer) · `pandas`
(in-memory transforms at 10k rows) · `pyarrow` (Parquet) · `pytest` (tests). No cloud, no Spark.

## Repo guide
`src/` pipeline · `tests/` tests + contracts + GATES.md · `dbt/` model layer · `architecture/`
ADRs + ERD + REPO_MAP · `output/` deliverable data · `AI_LOG.md` · `JOURNEY_LOG.md` (build
narrative) · `debate_log_decision.md` (decisions).
