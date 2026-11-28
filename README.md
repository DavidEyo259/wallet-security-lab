# Wallet Security Lab

An authorized wallet-security monitoring project.

This application:
- Uses public blockchain RPC data.
- Runs watch-only, treasury, scanner, harvester, invoice, and paper-simulation
  flows; transactions are never broadcast.
- Reads balances from the first working configured RPC endpoint.
- Monitors only explicitly registered public addresses.
- Never extracts, accepts, stores, derives, or signs private keys.
- Requires `PAPER_MODE=true` and `DRY_RUN=true`; live broadcast is disabled.

Use it only for addresses you own or have explicit permission to monitor.
Do not put credentials, private keys, or seed phrases in source files or
commit local `.env` files.