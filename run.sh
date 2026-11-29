#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
P="${1:?usage: ./run.sh prompts/file.txt}"
[ -s "$P" ] || { echo "missing prompt: $P"; exit 1; }
git add "$P" 2>/dev/null || true
git commit -q -m "prompt: $(basename "$P" .txt)" 2>/dev/null || true
exec "${AGENT_BIN:-copilot}" --yolo --no-ask-user --max-autopilot-continues 50 -p "$(cat "$P")"
