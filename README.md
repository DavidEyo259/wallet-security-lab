# Wallet Security Lab

An authorized wallet-security monitoring project.

This application:
- Uses public blockchain RPC data.
- Runs sweep, treasury, harvester, invoice, and signing flows; transactions are
  broadcast only when `DRY_RUN=false`.
- Reads balances from the first working configured RPC endpoint.
- Monitors only explicitly registered public addresses.
- Never extracts, accepts, stores, derives, or signs private keys.
- Broadcasts transactions when `DRY_RUN=false`; set `DRY_RUN=true` to simulate.

Use it only for addresses you own or have explicit permission to monitor.
Do not put credentials, private keys, or seed phrases in source files or
commit local `.env` files.