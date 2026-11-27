# Live-Mode Decisions

## Scope

The project runs sweep, treasury, harvester, invoice, and signing flows.
Transactions are broadcast only when `DRY_RUN=false`; set `DRY_RUN=true`
to simulate.

- RPC balance reads use the first working configured endpoint.
- Candidate generation and extraction.
- Address validation and derivation.
- Gas estimation and nonce simulation.
- Sweep scheduling and execution.
- Treasury split and ladder calculations.
- Invoice rendering and delivery.

## Safety

- `PAPER_MODE=false` permits live transaction behavior.
- `DRY_RUN=false` permits transactions to be broadcast.
- `DRY_RUN=true` simulates: paper transaction hashes use the `0xpaper-`
  prefix and nothing is broadcast.
- The RPC broadcast method (`eth_sendTransaction`) is invoked only when
  `DRY_RUN=false`.
- Private-key material is never persisted.
