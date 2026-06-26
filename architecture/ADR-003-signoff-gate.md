# ADR-003 — Sign-off gate between sample and full run

**Status:** Accepted (with recorded dissent) · **Owner:** @senior-data-engineer · **Date:** 2026-06-25

## Context
Phase 1 produces a sample profile a human should review before the (at-scale: expensive)
full run proceeds. This is governance-as-code: the gate is enforced by the pipeline, not
by anyone remembering to look.

## Decision
A **hash-bound, fail-closed** gate:
- Phase 1 writes `SIGN_OFF.required` carrying a **SHA-256 of the report**.
- Approval (`approve --approver <name>` or `run-full --approve`) writes `SIGN_OFF.approved`
  echoing that exact hash.
- Phase 2 runs only if the approved hash matches the required hash. Mismatch / missing
  token / missing report → hard fail.
- Re-running Phase 1 changes the hash and **auto-invalidates** a prior approval.
- `--unattended` bypasses the gate for CI but is logged as `GATE BYPASSED` in
  `run_metrics.json` — never silent.

## Scope (binding, per @data-quality-steward)
Approval certifies **pipeline logic** behaved correctly on a sample that provably covers
every edge class. It does **NOT** certify the full population is clean. Therefore **Phase 2
always re-runs the full DQ gate** (decision D4) — the sample never substitutes for it.

## Recorded dissent
@scope-guardian VETOED this as ceremony for a 40-second idempotent local run. Honored on
framing (README states it's a demonstration, not a cost necessity), overridden on removal
(it's the exact "sampling strategy" capability the v1 retro named as missing). Full
argument: `debate_log_decision.md`.

## Consequences
- The gate is a real audit artifact: an approval is tied to the specific report reviewed.
- If this were pure cost-optimization at this scale, the gate would be a README footnote.
