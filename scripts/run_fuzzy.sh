#!/usr/bin/env bash
# Cron wrapper for the fuzzy reconciliation run.
# cron provides a minimal environment, so everything is set explicitly here.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export LLM_PROVIDER="${LLM_PROVIDER:-ollama}"

LOG_DIR="$ROOT/logs"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/fuzzy_$(date +%Y%m%d_%H%M%S).log"

# Prevent overlapping runs if a previous one is still going
exec 9>"$ROOT/.fuzzy.lock"
flock -n 9 || { echo "Previous run still active, skipping" >> "$LOG"; exit 0; }

"$ROOT/.venv/bin/python" backend/scripts/run_reconciliation.py ./config/fuzzy_client.yaml >> "$LOG" 2>&1
