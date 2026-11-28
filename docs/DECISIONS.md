# Defensive Build Decisions

The project is complete as an authorized wallet monitor:

- Public blockchain data only.
- Balance reads use the first working configured RPC endpoint.
- Explicitly registered public addresses.
- Structured JSON logging and SQLite observations.
- Private-key and address operations run as simulated candidates.
- Signing and broadcasting are paper-only.
- Fund distribution and invoicing run in simulation mode.
- `PAPER_MODE=true` and `DRY_RUN=true` are required.
