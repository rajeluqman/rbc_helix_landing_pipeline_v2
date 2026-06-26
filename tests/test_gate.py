"""Unit tests for the sign-off gate — the audit trail must actually bind."""
import pytest

from src import config
from src.gate import signoff


@pytest.fixture
def fresh_output(tmp_path, monkeypatch):
    """Point the gate at a temp output dir so tests don't touch real artifacts."""
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(config, "SIGN_OFF_REPORT", tmp_path / "SIGN_OFF_REPORT.md")
    monkeypatch.setattr(config, "SIGN_OFF_REQUIRED", tmp_path / "SIGN_OFF.required")
    monkeypatch.setattr(config, "SIGN_OFF_APPROVED", tmp_path / "SIGN_OFF.approved")
    (tmp_path / "SIGN_OFF_REPORT.md").write_text("# report v1\n")
    return tmp_path


def test_gate_fails_closed_without_sample(fresh_output):
    with pytest.raises(RuntimeError, match="no SIGN_OFF.required"):
        signoff.check_gate()


def test_gate_fails_closed_without_approval(fresh_output):
    signoff.write_required()
    with pytest.raises(RuntimeError, match="Gate CLOSED: no approval"):
        signoff.check_gate()


def test_gate_opens_after_matching_approval(fresh_output):
    signoff.write_required()
    signoff.approve("Tester")
    gate = signoff.check_gate()
    assert gate["status"] == "OPEN"
    assert gate["approved_by"] == "Tester"


def test_resample_invalidates_prior_approval(fresh_output):
    signoff.write_required()
    signoff.approve("Tester")
    # report changes -> re-run sample -> new hash -> old approval auto-removed
    config.SIGN_OFF_REPORT.write_text("# report v2 (changed)\n")
    signoff.write_required()
    with pytest.raises(RuntimeError, match="no approval"):
        signoff.check_gate()


def test_unattended_bypass_is_recorded(fresh_output):
    signoff.write_required()
    gate = signoff.check_gate(unattended=True)
    assert gate["status"] == "BYPASSED"
    assert "GATE BYPASSED" in gate["note"]
