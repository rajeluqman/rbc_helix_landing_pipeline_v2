"""Run metrics → output/run_metrics.json.

Consolidates v1's two competing RunMetrics classes into one. v1 shipped both
observability/run_metrics.py (list-based, used) and observability/metrics.py
(dict-based, dead code) — confusing and a maintenance trap. This is the single
source of truth: per-stage rows in/out/quarantined + duration, DQ results,
the sign-off gate decision, and overall status.
"""
import json
import time
import uuid
from datetime import datetime, timezone

from src import config


class RunMetrics:
    def __init__(self, phase: str):
        self.run_id = str(uuid.uuid4())
        self.run_timestamp = datetime.now(timezone.utc).isoformat()
        self.phase = phase  # "sample" | "full"
        self._start = time.time()
        self.stages: list[dict] = []
        self.dq: dict = {}
        self.gate: dict = {}
        self.failures: list[str] = []

    def record(self, stage: str, rows_in: int, rows_out: int, quarantined: int = 0):
        self.stages.append({"stage": stage, "rows_in": rows_in,
                            "rows_out": rows_out, "quarantined": quarantined})

    def record_dq(self, dq_results: dict):
        self.dq = dq_results

    def record_gate(self, gate_info: dict):
        self.gate = gate_info

    def fail(self, stage: str, reason: str):
        self.failures.append(f"{stage}: {reason}")

    def flush(self) -> dict:
        status = "FAILED" if self.failures else "SUCCESS"
        if self.dq and not self.dq.get("overall_passed", True):
            status = "FAILED"
        out = {
            "run_id": self.run_id,
            "run_timestamp": self.run_timestamp,
            "phase": self.phase,
            "duration_sec": round(time.time() - self._start, 2),
            "stages": self.stages,
            "dq": self.dq,
            "gate": self.gate,
            "failures": self.failures,
            "status": status,
        }
        config.OUTPUT_DIR.mkdir(exist_ok=True)
        config.RUN_METRICS_JSON.write_text(json.dumps(out, indent=2))
        return out
