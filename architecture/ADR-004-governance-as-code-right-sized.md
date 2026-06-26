# ADR-004 — Governance-as-code, right-sized

**Status:** Accepted · **Owner:** @scope-guardian + @data-architect · **Date:** 2026-06-25

## Context
The pattern is ported from a larger governed project (gates, contracts, hooks, repo-map,
ADR coupling). The assessment brief explicitly warns against padding. So the question is
not "port everything" but "what earns its place at 10k rows."

## Decision
Keep the **pattern**, trim the **volume**. Each kept piece must catch a real failure mode
in *this* data:

| Piece | Kept? | Why it earns its place |
|---|---|---|
| 4 ADRs | ✅ | One per real decision (model, sampling, gate, this). No padding ADRs. |
| RI / lineage contract (`tests/contract_ri_lineage.py`) | ✅ | 100+ orphans + conflicting dups ARE the assessment; this proves quarantine-not-drop worked and `fact → dim` resolves. |
| Schema contract (`tests/contract_schema.py`) | ✅ | Mixed casing / embedded JSON / mixed dates = live shape-drift risk; this is the contract that the messy source got normalized. |
| Doc-reference contract (`tests/contract_doc_reference.py`) | ✅ (light) | Cheap staleness guard: every model a doc names must exist. Earns place by automation, not importance. |
| Static CI (`.github/workflows/ci.yml`) | ✅ | $0, no secrets: lint + py_compile + pytest + dbt parse. Engineering hygiene. |
| Pre-edit governance hook (`.claude/hooks/`) | ✅ (minimal) | Demonstrates "gates not vigilance" — warns before edits to governed files. |
| Auto-generated REPO_MAP | ✅ (minimal) | One cheap navigation read; generated, CI-checked so it can't drift. |
| 7-agent cabinet, 11 ADRs, full coupling matrix | ❌ | Over-engineering for two tables. Cut. |

## Recorded dissent
@scope-guardian would cut further (to 1 ADR + CI). The hook + REPO_MAP are kept as a
deliberate *showcase* of the governance mindset, with this ADR as the honest accounting of
that trade-off. See `debate_log_decision.md`.

## Consequence
Governance here is a demonstration of method, sized down to what 10k rows justifies — and
the sizing decision is itself documented, not hidden.
