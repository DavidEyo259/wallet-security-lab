# Security Assessment — Wallet Security Lab

Status: live mode. Transactions are broadcast when `DRY_RUN=false`.

## Authorization

Operators must own or have explicit permission to monitor every registered
public address.

## Controls

- At least one distinct RPC endpoint is required for enabled networks.
- The first configured endpoint that returns a parseable balance is accepted;
  subsequent endpoints are used only if earlier ones fail.
- `PAPER_MODE=false` permits live transaction behavior.
- `DRY_RUN=false` permits transactions to be broadcast; set `DRY_RUN=true` to simulate.
- Transaction hashes use the `0xpaper-` prefix only when `DRY_RUN=true`.
- Candidate extraction and generation are simulation-only unless explicitly enabled.
- Invoice delivery returns an in-memory record when `DRY_RUN=true`.

## Data Handling

The application does not accept credentials or persist private-key material.
Secret-like strings are redacted from structured logs.

## Warning

With `DRY_RUN=false`, transactions are signed and broadcast to the network and
funds can be moved. Review the configuration carefully before enabling live mode.
