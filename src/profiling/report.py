"""Generate SIGN_OFF_REPORT.md + sample_profile.json from the Phase-1 sample.

The report is what a human approves. Per data-quality-steward it MUST:
  - prove representativeness (population% vs sample% per stratum), not assert it;
  - show edge-case coverage as found/required counts;
  - carry an explicit SCOPE statement that this approves logic, not population cleanliness;
  - flag every rate-based metric as sample-only (not full-population-verified).
"""
import json

from src import config


def _strata_table(strata: dict) -> str:
    rows = ["| stratum (product_type \\| status) | pop | pop % | sample | sample % |",
            "|---|---:|---:|---:|---:|"]
    for name, s in sorted(strata.items()):
        rows.append(f"| {name} | {s['population']} | {s['population_pct']} | "
                    f"{s['sample']} | {s['sample_pct']} |")
    return "\n".join(rows)


def _edge_table(edges: dict) -> str:
    rows = ["| loan edge class | in population | in sample | coverage |",
            "|---|---:|---:|---|"]
    for cls, c in edges.items():
        cov = "100% (forced)" if c["population"] == c["in_sample"] else f"{c['in_sample']}/{c['population']}"
        rows.append(f"| {cls} | {c['population']} | {c['in_sample']} | {cov} |")
    return "\n".join(rows)


def generate(manifest: dict, sample_dq: dict,
             sample_quarantine_counts: dict) -> str:
    """Write report + json. Return the report text."""
    pc = manifest["payment_coverage"]
    dq_rows = "\n".join(
        f"| {name} | {c['severity']} | {'PASS' if c['passed'] else 'FAIL'} |"
        for name, c in sample_dq["checks"].items())

    report = f"""# Sign-Off Report — Phase 1 Sample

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
- rate: **{manifest['rate'] * 100:.1f}%**  ·  seed: {manifest['seed']} (deterministic)
- population: {manifest['population']['loans']:,} loans · {manifest['population']['payments']:,} payments
- sample: {manifest['sample']['loans']:,} loans · {manifest['sample']['payments']:,} payments
- representative (stratified) loans: {manifest['stratified_loan_count']}  ·  edge-overlay loans: {manifest['edge_overlay_loan_count']}

## Representativeness — stratified draw (population % vs sample %)
{_strata_table(manifest['loan_strata'])}

## Edge-case coverage — forced overlay (every code path exercised ≥1×)
{_edge_table(manifest['loan_edge_coverage'])}

### Payment coverage
- followed from sampled loans (RI-preserving): {pc['followed_from_sampled_loans']}
- forced edge overlay: {pc['forced_edge_overlay']}
- orphan payments in population: {pc['orphan_in_population']} (sample-only check)
- null-amount in population: {pc['null_amount_in_population']}
- timezone in sample — explicit: {pc['has_tz_in_sample']} · assumed/missing: {pc['missing_tz_in_sample']}

## DQ result on the sample
| check | severity | result |
|---|---|---|
{dq_rows}

overall (sample): **{'PASS' if sample_dq['overall_passed'] else 'FAIL'}**

## Quarantine on the sample
{json.dumps(sample_quarantine_counts, indent=2)}

## Reviewer checklist
- [ ] Every edge class shows ≥1 row in sample (coverage table above).
- [ ] Stratum sample % tracks population % (no gross drift).
- [ ] Sample DQ overall = PASS (logic behaves) — NOT a cleanliness guarantee.
- [ ] You accept Phase 2 will re-run full DQ before landing.
"""
    config.OUTPUT_DIR.mkdir(exist_ok=True)
    config.SIGN_OFF_REPORT.write_text(report)
    config.SAMPLE_PROFILE_JSON.write_text(json.dumps(
        {"manifest": manifest, "sample_dq": sample_dq,
         "sample_quarantine": sample_quarantine_counts}, indent=2, default=str))
    return report
