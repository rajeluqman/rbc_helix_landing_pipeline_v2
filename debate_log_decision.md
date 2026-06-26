# Cabinet Debate & Decision Log — Helix Lending v2

> How the v2 design was decided. Four AI agents argued from fixed roles; a human
> (the candidate) adjudicated. This is not decoration — one agent **vetoed a
> headline feature** and the veto changed the design. The disagreement is the point:
> a design that survives a hostile reviewer is stronger than one nobody challenged.

**Method.** Each agent received the same context brief
([`architecture/_DEBATE_CONTEXT.md`](architecture/_DEBATE_CONTEXT.md)) and argued
only from its lane. Models were routed by job: reasoning/veto roles on a stronger
model, implementation/monitoring roles on a cheaper one (see "Model routing" below).

| Agent | Role | Model | Stance summary |
|-------|------|-------|----------------|
| @data-architect | Model owner, ultimate veto | Opus | Carry v1 star schema unchanged; sampling is operational, not modeling. CONDITION on edge-case inclusion. |
| @scope-guardian | Anti-padding, hard veto | Sonnet | **VETO** sign-off gate as ceremony at 40s runtime; cut most governance. |
| @senior-data-engineer | Implementation reality | Sonnet | Build it, but "smart" must be provable and the gate must fail closed. |
| @data-quality-steward | DQ correctness | Sonnet | Sample-first OK for signal, NOT for sign-off; Phase 2 must re-run full DQ. |

---

## The central conflict

@scope-guardian's veto, verbatim in spirit:

> "Sign-off gates exist to prevent an expensive/destructive irreversible action. A
> 40-second idempotent local re-run has none of those properties. There is nothing
> to 'approve' — if the full run is wrong you just run it again, for free. The
> reviewer's first reaction will be 'why does a 10k-row CSV need a human approval
> gate' — that question alone sinks it."

This is correct **on cost** and cannot be hand-waved away. A human gate over a
sub-minute, idempotent, zero-cost run is not justified by *this* dataset's economics.

## The resolution (human adjudication)

The feature is **KEPT but re-framed and re-scoped** — the veto was honored where it
was right (the framing) and overridden where the candidate disagreed (cutting it
entirely). Three moves make it defensible:

1. **Honest framing, not pretend-cost.** The sign-off gate is documented
   (ADR-003) as a **demonstrated production pattern for the real lending ledger**
   (millions of rows, warehouse compute that costs real money and takes real time),
   built and proven at small scale. The README states plainly: *at 10k rows this is
   a demonstration, not a cost necessity.* That sentence disarms the reviewer's
   "why?" — we asked it first and answered it. A reviewer who sees the candidate
   pre-empt their own objection trusts the rest more, not less.

2. **The gate approves LOGIC, not cleanliness** (@data-quality-steward). Sign-off
   means "the parsers, schema, quarantine, and RI logic behaved correctly on a
   sample that provably contains every edge class" — it does **not** certify the
   full population is clean. That is a real, non-ceremonial thing to approve.

3. **Phase 2 re-runs the full DQ gate** (@data-quality-steward, non-negotiable).
   The sample is never trusted for population-scale facts (orphan rate, dup rate,
   null rate). This removes the corner-cutting failure mode and means the gate adds
   a checkpoint without removing any safety.

Why override the "cut it entirely" half of the veto: the candidate's own v1 AI_LOG
named "a missing Sampling Strategy agent" as the #1 thing to add at scale. Building
exactly that, then having a scope agent attack it and surviving the attack with a
re-scope, is a *stronger* portfolio signal than never building it. The veto is
preserved in this log on purpose.

---

## Locked decisions

### D1 — Model: carry v1 star schema forward UNCHANGED
**Owner:** @data-architect (no veto). Grain stays `1 row / payment_id` on
`fact_payment`, `1 row / loan_id` on `dim_loan`. Sampling is a row-count filter, not
a re-grain — it produces no new entity, key, or SCD change. **CONDITION (binding):**
Phase 1 (sample) and Phase 2 (full) MUST share identical model + contract
definitions — same DDL, same tables, no second physical copy of the truth.

### D2 — "Smart" sampling = stratified draw + forced edge-case overlay
**Owners:** @senior-data-engineer + @data-architect.
- **Stratified draw:** proportional allocation across `product_type × status ×
  tz_variant` (has_tz / missing_tz), largest-remainder rounding so cells sum to
  exactly the 1% budget. NOT equal-per-stratum (that breaks bias claims).
- **Forced edge-case overlay (separate set, unioned in):** every conflicting-dup
  loan_id pair (32/32), orphan payments, ≥1 row per date-format variant, ≥1
  malformed-JSON `borrower_info`, null amounts, negative principals. Each tagged
  `sample_reason = 'edge_case'` vs `'stratified'`.
- **Provable, not asserted:** `SIGN_OFF_REPORT.md` carries a population% vs sample%
  table per stratum cell (flag drift) AND an edge-case coverage checklist (found /
  required, e.g. 32/32 dup pairs, 4/4 date formats). Representative-sample stats and
  edge-case-overlay stats are reported **separately** so the 1% claim isn't a lie by
  omission.

### D3 — Sign-off gate: hash-bound file token + `--approve`, fail closed
**Owner:** @senior-data-engineer.
- Phase 1 writes `output/SIGN_OFF.required` containing a **content hash** of the
  sample report. Phase 2 requires `output/SIGN_OFF.approved` carrying the **same
  hash** — not mere file existence. Stale/mismatched hash = hard fail.
- `--approve` is sugar for the same hash-validated path (one code path, two entries).
- Re-running Phase 1 regenerates the hash and auto-invalidates an old approval
  (correct behavior: approval does not survive a sample re-roll).
- **CI / non-interactive:** `--unattended` escape hatch, logged explicitly as
  `GATE BYPASSED` in `run_metrics.json` — never silent.

### D4 — Phase 2 ALWAYS re-runs the full DQ gate
**Owner:** @data-quality-steward (veto honored). Sample sign-off approves code
correctness only. Population rates (orphan ~0.34%, dup ~0.3%) are sub-1% — a sample
can show zero by chance. Re-running full DQ costs ~40s; refusing to, to "save" 40s,
is corner-cutting. Non-negotiable.

### D5 — Severity matrix (CRITICAL blocks; quarantine-not-drop always)
**Owner:** @data-quality-steward.
- **CRITICAL (block run):** unparseable borrower_info JSON; orphan payment (RI
  fail); negative principal; conflicting-duplicate loan_id.
- **HIGH (quarantine, continue):** null payment amount; unresolved ambiguous date;
  missing timezone (~20%).
- **WARNING (log, continue):** mixed casing; cosmetic drift; freshness on historical
  data.
- Quarantine-not-drop is mandatory: in regulated lending a dropped row is a lost
  audit-trail artifact. Bad rows are isolated and visible, never deleted.

### D6 — Governance: right-sized (partial concession to @scope-guardian)
- **ADRs (4, each a real decision):** ADR-001 star schema (vs OBT/snowflake);
  ADR-002 smart sampling; ADR-003 sign-off gate (incl. the recorded veto);
  ADR-004 governance-as-code scope. No padding ADRs.
- **Contract gates kept (load-bearing per @data-architect):** referential-integrity
  / lineage gate (253 orphans + 32 dup pairs ARE the assessment) and schema gate
  (mixed casing / embedded JSON / mixed dates = live shape-drift risk). Doc-reference
  gate kept lightweight (earns place by automation, cheap staleness guard).
- **Kept as showcase, minimal:** governance pre-edit hook + auto-generated
  REPO_MAP + static-only CI ($0). These demonstrate the "gates not vigilance"
  philosophy; documented as pattern-port, deliberately trimmed for 10k rows.

---

## Recorded dissent (preserved on purpose)

@scope-guardian maintains that the sign-off gate and the hook/REPO_MAP are
over-engineering for 10k rows and would cut them to 1 ADR + CI. The candidate
overrode this on portfolio-signal grounds (D3 framing) but records the dissent so a
live reviewer can see the trade-off was made with eyes open, not missed. **If this
were a pure cost-optimization exercise rather than a capability demonstration, the
scope-guardian wins and the gate becomes a README footnote.**

---

## Model routing (cost discipline)

Reasoning/veto roles (@data-architect) ran on Opus; implementation/monitoring roles
(@scope-guardian, @senior-data-engineer, @data-quality-steward) on Sonnet. The
architecture decisions above are the expensive part — once locked here, the **build**
(writing code, tests, docs against these decisions) is mechanical and runs on the
cheaper model. Thinkers use the strong model; implementers use the cheap one.
