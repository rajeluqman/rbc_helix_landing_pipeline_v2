"""Central config — paths + constants for the whole pipeline.

One place for every path so nothing is hardcoded across modules.
v2 adds the sampling rate and the sign-off gate artifact paths.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "output"
DUCKDB_PATH = OUTPUT_DIR / "helix.duckdb"

LOANS_RAW = DATA_DIR / "loans.csv"
PAYMENTS_RAW = DATA_DIR / "payments.jsonl"

# Natural keys (also the dedup keys).
LOAN_NATURAL_KEY = "loan_id"
PAYMENT_NATURAL_KEY = "payment_id"

# --- v2: smart sampling (ADR-002) ---
# Phase 1 processes this fraction of loans as a stratified sample, then forces in
# every known edge-case class on top. See src/sampling/smart_sample.py.
SAMPLE_RATE = 0.01
SAMPLE_SEED = 42  # deterministic sampling so a sign-off is reproducible

# --- v2: sign-off gate artifacts (ADR-003) ---
SIGN_OFF_REPORT = OUTPUT_DIR / "SIGN_OFF_REPORT.md"
SIGN_OFF_REQUIRED = OUTPUT_DIR / "SIGN_OFF.required"   # written by Phase 1, carries report hash
SIGN_OFF_APPROVED = OUTPUT_DIR / "SIGN_OFF.approved"   # written on approval, must echo the same hash
SAMPLE_PROFILE_JSON = OUTPUT_DIR / "sample_profile.json"
RUN_METRICS_JSON = OUTPUT_DIR / "run_metrics.json"
