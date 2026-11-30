#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p prompts
F="prompts/inline-$(date +%H%M%S).txt"
cat > "$F" <<'PRE'
RULES
- First line of output: the file you will edit. Then edit it.
- Never open with find, git status, or more than one file read.
- The deliverable is a diff. Empty diff means the run failed.
- Never offer an alternative. Do the asked thing.
- If unsure, still make the edit. Explain after, not instead.
- .venv/bin/python for every python call. pytest only.
- cd ~/wallet-security-lab before every command.

TASK
PRE
printf '%s\n' "$*" >> "$F"
exec ./run.sh "$F"
