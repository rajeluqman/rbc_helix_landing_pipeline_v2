# Helix Lending v2 — AI Context

> Take-home DE assessment. Local-only pipeline that lands two messy sources
> (`data/loans.csv`, `data/payments.jsonl`) into a queryable star schema, with a
> **smart-sample → sign-off gate → full-run** flow and governance-as-code.

## Stack (locked — ADR-004 boundary)
Local Python + pandas (transforms) · DuckDB + dbt-duckdb (model layer) · custom DQ gate ·
pytest. **No** Spark/Databricks/cloud warehouse/vector-DB. Every dependency costs a
justification (README).

## The two phases (ADR-002 + ADR-003)
1. `python -m src.cli sample` — smart 1% sample (stratified + forced edge overlay) →
   `output/SIGN_OFF_REPORT.md` + hash token. STOP.
2. `python -m src.cli approve --approver "Name"` — hash-bound approval.
3. `python -m src.cli run-full` — gate check → full clean → **full DQ re-run** → land.
   (`all` does all three; `--unattended` bypasses the gate, logged.)

## Model (ADR-001)
Star: `dim_loan` (1/loan_id) + `fact_payment` (1/payment_id) on `loan_sk`. Same definition
for sample and full run. Quarantine-not-drop for every rejected row.

## Architecture of record
`architecture/ADR-001..004`, `architecture/erd.dbml` (paste into dbdiagram.io),
`architecture/REPO_MAP.md` (generated), `debate_log_decision.md` (how decisions were made).

## Gates (code, not vigilance — see tests/GATES.md)
`pytest` · sign-off gate · full DQ gate · `tests/contract_{ri_lineage,schema,doc_reference}.py`
· `scripts/gen_repo_map.py --check` · `dbt test`. CI runs the static ones ($0, no secrets).

## Anti-shortcut rules
Read-before-touch (never edit/assert from memory). Enumerate, don't sample, for "all N"
tasks. Reconcile-before-done: restate the request as a checklist with evidence before
saying done. Run the actual gate; don't declare on a parse-clean.

## House style
Sparse comments — WHY/non-obvious only, not WHAT the code obviously does. Match surrounding
code. Docstring line 1 = the file's purpose (REPO_MAP derives from it).
