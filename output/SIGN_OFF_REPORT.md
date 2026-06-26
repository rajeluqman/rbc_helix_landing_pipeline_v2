# Sign-Off Report — Phase 1 Sample

> **Action required:** review this report, then approve to unlock the full run:
> `python -m src.cli approve --approver "<your name>"`
> Approval is bound to this report's content hash — re-running the sample invalidates it.

## Scope of this sign-off (read first)
Approving this gate certifies that the **pipeline logic** (parsers, normalization,
quarantine, referential-integrity handling) behaved correctly on a sample that
**provably contains every known edge class**. It does **NOT** certify that the full
population is clean. All rate-based metrics below are **sample-only estimates**;
Phase 2 re-runs the full DQ gate on the complete dataset regardless of this approval.

## Sampling parameters
- rate: **1.0%**  ·  seed: 42 (deterministic)
- population: 10,030 loans · 74,786 payments
- sample: 183 loans · 1,265 payments
- representative (stratified) loans: 100  ·  edge-overlay loans: 85

## Representativeness — stratified draw (population % vs sample %)
| stratum (product_type \| status) | pop | pop % | sample | sample % |
|---|---:|---:|---:|---:|
| auto | active | 1248 | 12.443 | 13 | 13.0 |
| auto | charged_off | 327 | 3.26 | 3 | 3.0 |
| auto | closed | 602 | 6.002 | 6 | 6.0 |
| auto | default | 310 | 3.091 | 3 | 3.0 |
| mortgage | active | 1282 | 12.782 | 13 | 13.0 |
| mortgage | charged_off | 304 | 3.031 | 3 | 3.0 |
| mortgage | closed | 608 | 6.062 | 6 | 6.0 |
| mortgage | default | 316 | 3.151 | 3 | 3.0 |
| personal | active | 1251 | 12.473 | 13 | 13.0 |
| personal | charged_off | 313 | 3.121 | 3 | 3.0 |
| personal | closed | 608 | 6.062 | 6 | 6.0 |
| personal | default | 325 | 3.24 | 3 | 3.0 |
| student | active | 1313 | 13.091 | 13 | 13.0 |
| student | charged_off | 289 | 2.881 | 3 | 3.0 |
| student | closed | 611 | 6.092 | 6 | 6.0 |
| student | default | 323 | 3.22 | 3 | 3.0 |

## Edge-case coverage — forced overlay (every code path exercised ≥1×)
| loan edge class | in population | in sample | coverage |
|---|---:|---:|---|
| conflicting_duplicate | 32 | 32 | 100% (forced) |
| malformed_borrower_info | 45 | 45 | 100% (forced) |
| negative_principal | 5 | 5 | 100% (forced) |
| date_format_variant | 3 | 3 | 100% (forced) |

### Payment coverage
- followed from sampled loans (RI-preserving): 1235
- forced edge overlay: 30
- orphan payments in population: 100 (sample-only check)
- null-amount in population: 75
- timezone in sample — explicit: 1008 · assumed/missing: 257

## DQ result on the sample
| check | severity | result |
|---|---|---|
| freshness | WARNING | FAIL |
| completeness | OK | PASS |
| uniqueness | OK | PASS |
| referential_integrity | OK | PASS |

overall (sample): **PASS**

## Quarantine on the sample
{
  "conflicting_duplicate": 32,
  "negative_principal": 5,
  "orphan_payment": 173,
  "null_amount": 13
}

## Reviewer checklist
- [ ] Every edge class shows ≥1 row in sample (coverage table above).
- [ ] Stratum sample % tracks population % (no gross drift).
- [ ] Sample DQ overall = PASS (logic behaves) — NOT a cleanliness guarantee.
- [ ] You accept Phase 2 will re-run full DQ before landing.
