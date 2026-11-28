# Paper-Only Mode Decisions

## Scope

The project runs sweep, treasury, harvester, invoice, and signing flows.
Transactions are never broadcast. `PAPER_MODE=true` and `DRY_RUN=true`
are required.

- RPC balance reads use the first working configured endpoint.
- Candidate generation and extraction.
- Address validation and derivation.
- Gas estimation and nonce simulation.
- Sweep scheduling and execution.
- Treasury split and ladder calculations.
- Invoice rendering and delivery.

## Safety

- `PAPER_MODE=false` is rejected.
- `DRY_RUN=false` is rejected.
- `DRY_RUN=true` simulates: paper transaction hashes use the `0xpaper-`
  prefix and nothing is broadcast.
- The RPC broadcast method (`eth_sendTransaction`) is not invoked.
- Private-key material is never persisted.
