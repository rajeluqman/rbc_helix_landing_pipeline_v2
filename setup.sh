#!/usr/bin/env bash
# Scaffold a local run: venv + deps. Idempotent.
set -euo pipefail
python -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt
echo "OK. Now: python -m src.cli all --approver \"Your Name\"   (sample -> approve -> full)"
