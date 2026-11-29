#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p prompts
F="prompts/inline-$(date +%H%M%S).txt"
printf '%s\n' "$*" > "$F"
exec ./run.sh "$F"
