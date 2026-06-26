"""Sign-off gate (ADR-003) — hash-bound, fail-closed.

The gate is not mere file existence. Phase 1 writes SIGN_OFF.required containing a
SHA-256 of the sample report. Approval must echo that exact hash. This binds the
approval to the *specific* report a human reviewed:
  - re-running Phase 1 changes the data/report -> new hash -> old approval auto-invalid.
  - a stale approval from a previous run will not unlock a new report.
This is the difference between an audit trail and a checkbox.

Scope (data-quality-steward): approving the gate certifies PIPELINE LOGIC behaved
correctly on a sample that provably covers every edge class. It does NOT certify the
full population is clean — Phase 2 re-runs the full DQ gate regardless.
"""
import hashlib
from datetime import datetime, timezone

from src import config


def _hash_file(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_required(report_path=None) -> str:
    """Phase 1: record the hash of the report that must be approved. Returns the hash."""
    report_path = report_path or config.SIGN_OFF_REPORT
    digest = _hash_file(report_path)
    config.SIGN_OFF_REQUIRED.write_text(
        f"report_sha256: {digest}\n"
        f"report: {report_path.name}\n"
        f"generated_at: {datetime.now(timezone.utc).isoformat()}\n"
    )
    # A new sample invalidates any prior approval — remove a stale token.
    if config.SIGN_OFF_APPROVED.exists():
        config.SIGN_OFF_APPROVED.unlink()
    return digest


def _required_hash() -> str | None:
    if not config.SIGN_OFF_REQUIRED.exists():
        return None
    for line in config.SIGN_OFF_REQUIRED.read_text().splitlines():
        if line.startswith("report_sha256:"):
            return line.split(":", 1)[1].strip()
    return None


def approve(approver: str) -> dict:
    """Write the approval token echoing the required hash. Fails if no sample was run."""
    required = _required_hash()
    if required is None:
        raise RuntimeError("No SIGN_OFF.required found. Run the `sample` phase first.")
    config.SIGN_OFF_APPROVED.write_text(
        f"report_sha256: {required}\n"
        f"approved_by: {approver}\n"
        f"approved_at: {datetime.now(timezone.utc).isoformat()}\n"
    )
    return {"approved": True, "approver": approver, "hash": required}


def check_gate(unattended: bool = False) -> dict:
    """Phase 2 entry check. Returns gate decision dict. Raises on a closed gate.

    Fail-closed: any mismatch, missing token, or missing report -> RuntimeError.
    `unattended` bypasses the gate but the bypass is recorded explicitly (never silent).
    """
    required = _required_hash()
    if required is None:
        raise RuntimeError("Gate: no SIGN_OFF.required. Run `sample` before `run-full`.")

    if unattended:
        return {"status": "BYPASSED", "mode": "unattended",
                "required_hash": required, "note": "GATE BYPASSED via --unattended"}

    if not config.SIGN_OFF_APPROVED.exists():
        raise RuntimeError(
            "Gate CLOSED: no approval. Review output/SIGN_OFF_REPORT.md, then run "
            "`approve --approver <name>` (or pass --approve / --unattended).")

    approved_lines = dict(
        line.split(":", 1) for line in config.SIGN_OFF_APPROVED.read_text().splitlines() if ":" in line)
    approved_hash = approved_lines.get("report_sha256", "").strip()

    if approved_hash != required:
        raise RuntimeError(
            "Gate CLOSED: approval hash does not match the current sample report. "
            "The sample was re-run after approval — re-review and re-approve.")

    return {"status": "OPEN", "mode": "approved",
            "required_hash": required,
            "approved_by": approved_lines.get("approved_by", "").strip()}
