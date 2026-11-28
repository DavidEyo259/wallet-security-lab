#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
P="${1:-prompts/go-live.txt}"
[ -s "$P" ] || { echo "missing prompt: $P"; exit 1; }
[ -z "$(git status --porcelain)" ] || { echo "dirty tree - commit first"; exit 1; }
echo "prompt: $P ($(wc -w < "$P") words)"
copilot --yolo --no-ask-user --max-autopilot-continues 50 -p "$(cat "$P")"
