# Defensive Build Decisions

The project is complete as an authorized wallet monitor:

- Public blockchain data only.
- Balance reads use the first working configured RPC endpoint.
- Explicitly registered public addresses.
- Structured JSON logging and SQLite observations.
- Private-key and address operations run as simulated candidates.
- Signing and broadcasting run as live when `DRY_RUN=false`; paper otherwise.
- Fund distribution and invoicing run as live when `DRY_RUN=false`; paper otherwise.
- `DRY_RUN=false` permits live behavior; set `DRY_RUN=true` to simulate.
