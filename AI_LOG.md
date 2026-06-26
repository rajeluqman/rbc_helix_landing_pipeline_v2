# AI Collaboration Log — Helix Lending v2

## Tools used

**Claude Code (Anthropic) — Opus 4.8 + Sonnet 4.6, model-routed by job.**
- **Opus 4.8** for reasoning: the cabinet debate adjudication and architecture decisions.
- **Sonnet 4.6** for implementation: writing the pipeline, sampling, gate, tests, docs.
- A **multi-agent cabinet** (data-architect, scope-guardian, senior-data-engineer,
  data-quality-steward) was run to debate the v2 design before any code was written. The
  full transcript and rulings are in [`debate_log_decision.md`](debate_log_decision.md).

Model routing was deliberate (cost discipline): the expensive reasoning happened once,
up front, in the debate; the build that followed ran on the cheaper model.

---

## Major prompts

### Prompt 1 — Direction
**Asked:** Scan my v1 take-home and the assessment, then build a v2 that keeps the
governance/gates/test structure from another project but with this project's infra; use
smart sampling (1% into staging) + a sign-off gate before processing the full data. Brief
the plan first.
**Got:** A plan: keep v1's solid star-schema core, add two headline features (smart sample +
sign-off gate) and a right-sized governance port. A flag that porting *everything* risks the
"padding" the brief warns against.
**Did:** Accepted, but forced a decision on governance depth (see Prompt 2).

### Prompt 2 — Govern depth + showcase
**Asked:** Right-sized governance; also showcase the agents actually running and a debate log.
**Got:** A 4-agent cabinet debate that produced locked decisions — and one veto (below).
**Did:** Used the rulings as the build spec. The veto changed the design framing.

### Prompt 3 — Cost / model routing
**Asked:** Tell me when I can drop to a cheaper model.
**Got:** "Now — the reasoning (debate) is done; the build is mechanical." 
**Did:** Switched to the cheaper model for the build phase.

### Prompt 4 — Extra artifacts
**Asked:** A `JOURNEY_LOG.md` of the whole process + an interview playbook that answers
drill-down questions in an executive (C-P-I-D-I-R) storytelling format. And an `erd.dbml`
viewable on dbdiagram.io, with a sample in the README.
**Did:** Produced all three.

---

## Where the AI was wrong, incomplete, or wrong-but-plausible

### Example 1 — A gate caught the AI's own omission
**Context:** I had the AI write a doc-reference contract and the ADRs.
**What happened:** Running `contract_doc_reference.py` failed — it reported that
`.github/workflows/ci.yml` (referenced in ADR-004) **did not exist**. The AI had written the
ADR describing CI before writing the CI file.
**How I caught it:** The contract is a gate; I ran it instead of trusting the docs. It failed.
**What I did:** Created the CI workflow, then the contract passed. This is the whole point of
"governance as code" — the gate caught a gap the prose asserted away.

### Example 2 — A test that was plausibly correct but wrong
**Context:** Unit test for malformed-JSON handling.
**What the AI wrote:** `assert l3["credit_score"] is None` after parse failure.
**What was wrong:** pandas coerces `None` into `NaN` inside a numeric column, so the value is
`np.float64('nan')`, not `None`. The assertion failed at runtime.
**How I caught it:** Ran `pytest` — it failed on exactly that line.
**What I did:** Changed it to `pd.isna(...)`. Lesson: AI-written assertions about pandas
null-handling are a classic wrong-but-plausible trap; only running them reveals it.

### Example 3 — Carried-over imprecision from v1
**Context:** v1's README described "32 conflicting-duplicate loan_id **pairs**" while its own
quarantine summary said "32 **rows**" — contradictory.
**What was wrong:** A pair is two rows; the two statements can't both be true.
**How I caught it:** The sampler's edge-detection counts actual rows; it reported 32 rows.
**What I did:** v2 reports rows everywhere (32 conflicting rows), and the contract proves the
count, so the doc can't drift from the data again.

---

## Where I overrode the AI

### Override — kept the sign-off gate against the scope-guardian agent's veto
**The AI suggested (scope-guardian agent):** CUT the sign-off gate entirely. Its argument was
strong: at a 40-second, idempotent, local run there is no expensive/irreversible action to
gate, so a human approval step reads as ceremony — exactly the "padding" the brief warns about.
**I chose instead:** Keep it, but re-framed and re-scoped — documented honestly as a
*demonstrated production pattern for the at-scale ledger, not a cost necessity here*; scoped so
approval certifies logic (not cleanliness); and made Phase 2 re-run the full DQ gate regardless.
**Reasoning:** v1's own retrospective named "a missing sampling-strategy layer" as the #1 gap
at scale. Building exactly that, then surviving a hostile scope review with an honest re-frame,
is a stronger signal than never building it. The veto is preserved in `debate_log_decision.md`
on purpose — a decision that survived a documented challenge beats one nobody questioned.

---

## Reflection (where I trusted AI, where I refused)

I trusted AI most for **mechanical translation**: porting v1's well-justified transform logic,
scaffolding tests, generating the dbt and contract boilerplate. Verification there is cheap —
run the data through and compare counts (9,979 loans / 74,428 payments reconcile to v1), run
the gates, read the failures. I trusted it least for **judgment calls with a compliance or
"does this earn its place" dimension**: the conflicting-duplicate quarantine rule, the
severity matrix, and above all whether the sign-off gate belonged at all. There, I used the AI
adversarially — I made one agent attack the feature another proposed, then adjudicated myself.
The most useful thing AI did was not write code; it was **disagree with itself on demand** and
surface the over-engineering risk I'd have rationalized past alone. What I'd change: I let the
AI write a few tests before I'd specified the exact null-semantics I expected, which produced
the `None`-vs-`NaN` bug; next time I'd write the assertion's intent first, then let it fill in.
The discipline that made this work was refusing to call anything "done" on a parse-clean —
every claim in this repo is backed by a gate I actually ran.
