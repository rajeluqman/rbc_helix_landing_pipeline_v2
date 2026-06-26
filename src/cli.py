"""Two-phase pipeline CLI (ADR-002 + ADR-003).

    python -m src.cli sample                      # Phase 1: sample -> profile -> SIGN_OFF_REPORT, STOP
    python -m src.cli approve --approver "Name"   # record hash-bound approval
    python -m src.cli run-full [--unattended]     # Phase 2: gate check -> full run -> land
    python -m src.cli all --approver "Name"       # demo/CI: sample + auto-approve + full (logged)

Phase 1 and Phase 2 share identical clean/model/DQ definitions (ADR-001 D1) — sampling
only changes the row count fed in, never the shape.
"""
import argparse
import time

import duckdb
import pandas as pd

from src import config
from src.dq.checks import run_all_checks
from src.gate import signoff
from src.ingest.load_loans import load_loans_raw
from src.ingest.load_payments import load_payments_raw
from src.observability.logging_config import get_logger
from src.observability.run_metrics import RunMetrics
from src.profiling import report as report_mod
from src.sampling.smart_sample import smart_sample
from src.transform.clean_loans import clean_loans
from src.transform.clean_payments import clean_payments
from src.transform.model import build_dim_loan, build_fact_payment

log = get_logger("helix.pipeline")


def _quarantine_counts(loans_q: pd.DataFrame, payments_q: pd.DataFrame) -> dict:
    out = {}
    for df in (loans_q, payments_q):
        if not df.empty:
            for reason, n in df["reason"].value_counts().items():
                out[reason] = int(n)
    return out


def _land(dim_loan, fact_payment, loans_q, payments_q):
    config.OUTPUT_DIR.mkdir(exist_ok=True)
    con = duckdb.connect(str(config.DUCKDB_PATH))
    con.register("dim_loan_df", dim_loan)
    con.register("fact_payment_df", fact_payment)
    con.execute("CREATE OR REPLACE TABLE dim_loan AS SELECT * FROM dim_loan_df")
    con.execute("CREATE OR REPLACE TABLE fact_payment AS SELECT * FROM fact_payment_df")
    quarantine = pd.concat([loans_q, payments_q], ignore_index=True)
    quarantine["raw_data"] = quarantine["raw_data"].astype(str)
    con.register("quarantine_df", quarantine)
    con.execute("CREATE OR REPLACE TABLE quarantine AS SELECT * FROM quarantine_df")
    con.close()
    dim_loan.to_parquet(config.OUTPUT_DIR / "dim_loan.parquet", index=False)
    fact_payment.to_parquet(config.OUTPUT_DIR / "fact_payment.parquet", index=False)


# --- Phase 1 -----------------------------------------------------------------

def phase_sample() -> dict:
    m = RunMetrics(phase="sample")
    log.info("PHASE 1 sample start")
    try:
        loans_raw = load_loans_raw()
        payments_raw = load_payments_raw()
        m.record("ingest", 0, len(loans_raw) + len(payments_raw))

        s_loans, s_payments, manifest = smart_sample(
            loans_raw, payments_raw, config.SAMPLE_RATE, config.SAMPLE_SEED)
        m.record("smart_sample", len(loans_raw) + len(payments_raw),
                 len(s_loans) + len(s_payments))
        log.info("sampled", extra={"loans": len(s_loans), "payments": len(s_payments)})

        loans_clean, loans_q = clean_loans(s_loans)
        payments_clean, payments_q = clean_payments(s_payments, loans_clean)
        m.record("clean", len(s_loans) + len(s_payments),
                 len(loans_clean) + len(payments_clean),
                 len(loans_q) + len(payments_q))

        dq = run_all_checks(loans_clean, payments_clean)
        m.record_dq(dq)

        report_mod.generate(manifest, dq, _quarantine_counts(loans_q, payments_q))
        digest = signoff.write_required()
        log.info("PHASE 1 done — sign-off required",
                 extra={"report": str(config.SIGN_OFF_REPORT), "hash": digest[:12]})
        return m.flush()
    except Exception as exc:
        m.fail("sample", str(exc))
        log.error("PHASE 1 failed", extra={"error": str(exc)})
        m.flush()
        raise


def phase_approve(approver: str) -> dict:
    res = signoff.approve(approver)
    log.info("approved", extra=res)
    return res


# --- Phase 2 -----------------------------------------------------------------

def phase_full(unattended: bool = False) -> dict:
    m = RunMetrics(phase="full")
    log.info("PHASE 2 full start")
    try:
        gate = signoff.check_gate(unattended=unattended)
        m.record_gate(gate)
        log.info("gate", extra=gate)
        if gate["status"] == "BYPASSED":
            log.error("GATE BYPASSED — unattended mode", extra=gate)

        t0 = time.time()
        loans_raw = load_loans_raw()
        payments_raw = load_payments_raw()
        m.record("ingest", 0, len(loans_raw) + len(payments_raw))

        loans_clean, loans_q = clean_loans(loans_raw)
        m.record("clean_loans", len(loans_raw), len(loans_clean), len(loans_q))
        payments_clean, payments_q = clean_payments(payments_raw, loans_clean)
        m.record("clean_payments", len(payments_raw), len(payments_clean), len(payments_q))

        # Phase 2 ALWAYS re-runs full DQ (D4) — the sample sign-off never substitutes.
        dq = run_all_checks(loans_clean, payments_clean)
        m.record_dq(dq)
        if not dq["overall_passed"]:
            m.fail("dq_gate", "CRITICAL DQ failure on full data")
            raise RuntimeError("Full-run DQ gate: CRITICAL failure. See run_metrics.json.")

        dim_loan = build_dim_loan(loans_clean)
        fact_payment = build_fact_payment(payments_clean, dim_loan)
        m.record("model", len(loans_clean) + len(payments_clean),
                 len(dim_loan) + len(fact_payment))

        _land(dim_loan, fact_payment, loans_q, payments_q)
        log.info("PHASE 2 landed",
                 extra={"duration_sec": round(time.time() - t0, 2),
                        "dim_loan": len(dim_loan), "fact_payment": len(fact_payment)})
        return m.flush()
    except Exception as exc:
        m.fail("full", str(exc))
        log.error("PHASE 2 failed", extra={"error": str(exc)})
        m.flush()
        raise


def main(argv=None):
    p = argparse.ArgumentParser(description="Helix Lending two-phase pipeline")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sample", help="Phase 1: smart sample -> sign-off report")
    ap = sub.add_parser("approve", help="record hash-bound approval")
    ap.add_argument("--approver", required=True)
    rf = sub.add_parser("run-full", help="Phase 2: gate check -> full run")
    rf.add_argument("--unattended", action="store_true", help="bypass gate (logged)")
    al = sub.add_parser("all", help="sample + auto-approve + full (demo/CI)")
    al.add_argument("--approver", default="auto (cli all)")

    args = p.parse_args(argv)
    if args.cmd == "sample":
        phase_sample()
    elif args.cmd == "approve":
        phase_approve(args.approver)
    elif args.cmd == "run-full":
        phase_full(unattended=args.unattended)
    elif args.cmd == "all":
        phase_sample()
        phase_approve(args.approver)
        phase_full()


if __name__ == "__main__":
    main()
