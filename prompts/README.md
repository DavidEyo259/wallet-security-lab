# Phases

go-live.txt is one run, eight stages. Stages are ordered so a cutoff
leaves a green tree, not a half-written file.

Run:   ./run.sh
Retry: ./run.sh prompts/go-live.txt

If the run cuts off, do not re-run from stage 1. Read PROGRESS.md,
commit, then continue with --resume=<hash> from the last message.

agents-addendum.md is appended to AGENTS.md by stage 8. Keep it there.
