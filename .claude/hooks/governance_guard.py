#!/usr/bin/env python3
"""Pre-edit governance hook (ADR-004) — "gates not vigilance", minimal edition.

Claude Code calls this before Write/Edit. It does not block; it surfaces the ADR that
governs the file being touched, so a change to a governed surface can't happen without the
contract being in view. Reads the tool-call JSON on stdin; prints guidance to stderr.

Wire it in .claude/settings.json under hooks.PreToolUse (matcher: Write|Edit).
"""
import json
import sys

# governed path fragment -> the doc that must be honored
GOVERNED = {
    "src/transform/": "ADR-001 (model grain) — don't change grain/keys without the ADR.",
    "src/sampling/": "ADR-002 (smart sampling) — keep stratified + edge-overlay separated.",
    "src/gate/": "ADR-003 (sign-off gate) — keep it hash-bound and fail-closed.",
    "dbt/models/": "ADR-001 — staging = cast/rename only; business logic lives in marts.",
    "requirements.txt": "ADR-004 boundary — no Spark/warehouse/vector-DB deps.",
}


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    path = (payload.get("tool_input", {}) or {}).get("file_path", "")
    for frag, note in GOVERNED.items():
        if frag in path:
            print(f"GOVERNANCE: {path} is governed. {note}", file=sys.stderr)
            break
    return 0  # advisory only — never blocks


if __name__ == "__main__":
    sys.exit(main())
