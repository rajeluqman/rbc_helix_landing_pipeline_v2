# Journey Log — how Helix Lending v2 was built

> Chronological record of the build, including the prompts that shaped it. Use this to walk
> an interviewer through *process*: not just what exists, but the order and reasoning that
> produced it. (For the design debate, see `debate_log_decision.md`. For AI honesty, see
> `AI_LOG.md`.)

---

## Step 0 — Inputs read before any building (read-before-touch)
Three sources were scanned first:
- **The assessment** (`helix_lending_de_assessment`): two messy sources, local-only, 4–5h
  budget, mandatory AI_LOG, explicit warning against padding.
- **v1** (`rbc_takehome_work`): an already-solid submission — star schema, DuckDB+dbt, custom
  DQ, quarantine-not-drop, observability, 5 data-proven dictionary decisions.
- **The governance project** whose structure was to be ported (ADRs, contract gates, hooks,
  REPO_MAP, cabinet agents).

**Decision:** v2 does not rebuild v1. It keeps v1's proven core and adds what v1's own
retrospective said was missing — a sampling strategy — plus governance-as-code, right-sized.

---

## Step 1 — Plan, then forced decisions (Prompts 1–2)
**Prompt:** "Scan my repos, brief the plan, then build a v2 with this project's infra but the
other project's gates/structure; use 1% smart sampling into staging + a sign-off gate before
the full run."

Before writing code, three forks were put to the owner:
1. **Governance depth** → *right-sized* (port the pattern, not the volume) + showcase agents.
2. **Sign-off mechanism** → *file-token + `--approve`, hash-bound*.
3. **Push strategy** → *build local, review, then push*.

Rationale captured so the build had a spec, not vibes.

---

## Step 2 — Cabinet debate BEFORE code (the expensive thinking, done once)
Four agents argued the contested design from fixed roles (full transcript:
`debate_log_decision.md`). Key outcomes:
- **data-architect:** carry v1's star schema unchanged; sampling is operational, not modeling.
  CONDITION: forced edge-case inclusion must be deterministic, or the sample misrepresents the
  full run.
- **senior-data-engineer:** make "smart" provable (stratified + separated edge overlay);
  gate must be hash-bound and fail closed.
- **data-quality-steward:** a sample proves logic, not cleanliness → Phase 2 must re-run full DQ.
- **scope-guardian:** **VETOED** the sign-off gate as ceremony for a 40s run.

**Adjudication:** keep the gate, re-framed honestly as an at-scale pattern; honor the veto on
framing, override it on removal; record the dissent. This became the build spec.

---

## Step 3 — Build core (ported, lightly improved)
Ported v1's ingest / clean / model / DQ / observability. One real cleanup: v1 shipped **two**
competing `RunMetrics` classes (one dead); v2 consolidated to one that also records the gate
decision. DQ severity aligned to the debate's matrix (RI is CRITICAL on clean data — a
remaining orphan means the quarantine step is broken).

## Step 4 — Build the headline features
- `src/sampling/smart_sample.py` — stratified proportional draw + forced edge overlay, RI
  preserved by following sampled loans; manifest separates representative vs overlay counts.
- `src/gate/signoff.py` — SHA-256 hash-bound, fail-closed, re-sample auto-invalidates approval,
  `--unattended` bypass logged.
- `src/profiling/report.py` — turns the manifest + sample DQ into `SIGN_OFF_REPORT.md` with the
  steward's mandatory scope disclaimer.
- `src/cli.py` — two-phase CLI: `sample` / `approve` / `run-full` / `all`.

## Step 5 — Verify by running, not by reading (reconcile-before-done)
- Phase 1: sampled 183 loans (100 stratified + 83 edge overlay) / 1,265 payments.
- Gate test: `run-full` without approval → **fails closed** (correct).
- Approve → `run-full` → **gate OPEN** → landed dim_loan 9,979 / fact_payment 74,428
  (reconciles exactly to v1).
- Audit test: re-running `sample` removed the prior approval token (hash binding works).
- dbt: 5 models built, 23 tests pass.

## Step 6 — Tests (22) and the `None`-vs-`NaN` catch
Unit tests for transforms, sampling coverage, and gate binding; one e2e on a fixture that
contains every edge class. One test failed at runtime (`is None` vs pandas `NaN`) — fixed to
`pd.isna`. Logged in AI_LOG as a wrong-but-plausible trap.

## Step 7 — Governance, right-sized (ADR-004)
4 ADRs (one per real decision) · 3 contract gates (RI/lineage, schema, doc-reference) · a
minimal pre-edit hook · generated REPO_MAP (CI-checked) · static CI ($0) · 4 slim agents ·
GATES.md · CLAUDE.md. The doc-reference contract immediately caught that `ci.yml` didn't exist
yet — gate over prose, working as intended.

## Step 8 — Docs + ad-hoc
README (with the ERD/DBML sample) · `architecture/erd.dbml` (dbdiagram.io-ready) · AI_LOG ·
this journey log · the interview playbook.

## Step 9 — Final full-suite verification (all green together)
`cli all` (landed 9,979 / 74,428) · pytest 22 ✅ · 3 contracts ✅ · REPO_MAP fresh ✅ ·
`dbt build` 28 ✅.

---

## The discipline that ran through all of it
1. **Read-before-touch** — every ported file was read fresh, not reproduced from memory.
2. **Enumerate, don't sample** — edge counts come from scanning the data, not estimates.
3. **Reconcile-before-done** — nothing was "done" on a parse-clean; every claim has a gate
   that was actually run.
4. **Debate before build** — the costly reasoning happened once, up front, on the strong model.
