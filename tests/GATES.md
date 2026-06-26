# Gates — what blocks what, and why

Governance here is **code, not vigilance**. Every claim of "it works" is backed by a gate
that runs. This is the index.

| Gate | Command | Blocks | Proves |
|---|---|---|---|
| Unit + e2e tests | `pytest -q` | CI | transform decisions, sampling coverage, gate binding, star-model invariants |
| Sign-off gate | `src.cli run-full` | the full run | a human approved the *specific* sample report (hash-bound, fail-closed) — ADR-003 |
| Full DQ gate | inside `run-full` | landing | completeness/uniqueness/RI on the FULL data (sample never substitutes) — D4 |
| RI / lineage contract | `python tests/contract_ri_lineage.py` | CI (post-run) | every fact resolves to a dim; grain unique; quarantine ran — ADR-004 |
| Schema contract | `python tests/contract_schema.py` | CI (post-run) | messy source normalized to the exact expected shape — ADR-004 |
| Doc-reference contract | `python tests/contract_doc_reference.py ...` | CI | no doc names a file/model that doesn't exist |
| REPO_MAP freshness | `python scripts/gen_repo_map.py --check` | CI | the navigation index can't drift from the code |
| dbt tests | `dbt test` | model layer | not_null / unique on keys + marts (23 tests) |

## The two-phase flow
```
sample  ─►  SIGN_OFF_REPORT.md  ─►  approve (hash-bound)  ─►  run-full (re-runs full DQ)  ─►  land
                                   └─ re-running sample auto-invalidates a prior approval ─┘
```
