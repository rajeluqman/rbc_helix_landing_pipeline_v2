# ADR-002 — Smart sampling: validate on a 1% sample before the full run

**Status:** Accepted · **Owner:** @senior-data-engineer + @data-architect · **Date:** 2026-06-25

## Context
The full run is cheap *here* (~40s, 10k/75k rows). At the real lending-ledger scale this
demonstrates (millions of rows, warehouse compute), profiling and processing the entire
table before you trust the logic is slow and expensive. The production pattern is to
validate logic on a small, representative, edge-complete sample first.

## Decision
Phase 1 processes a **1% sample**, profiles it, and emits a sign-off report (ADR-003).
"Smart" = two clearly separated parts:
1. **Stratified draw** — proportional 1% across `product_type × status`, largest-remainder
   rounding. The *representative* part (unbiased distribution).
2. **Edge-case overlay** — every known failure class forced in deterministically
   (conflicting-duplicate loans, malformed JSON, negative principal, each date format;
   orphan/null/tz-variant payments). The *coverage* part (every code path exercised ≥1×).

The two are reported separately in `SIGN_OFF_REPORT.md` so the "1% representative" claim
is not contaminated by the forced rows. Referential integrity is preserved in the sample:
payments are drawn by **following** the sampled loans, not sampled independently (which
would make almost all of them orphans).

## Why not naive random 1%
The classes that matter are sub-1% (orphans ~0.34%, conflicting dups ~0.3%). A random 1%
sample would contain ≈0 of them, and a sign-off based on it would be a lie about the full
run. Forced overlay guarantees the *pattern* is seen; the report is explicit that rates
are sample-only estimates (the *true* rate is a full-population fact — see ADR-003 + D4).

## Consequences
- Deterministic (seed=42) so a sign-off is reproducible.
- At 10k rows this is a **demonstrated pattern, not a cost necessity** — stated plainly in
  the README. @scope-guardian's dissent on this is recorded in `debate_log_decision.md`.
