# purpose

Wallet Security Lab is an authorized, watch-only monitoring and sweep application for Ethereum, Base, and Solana. It discovers public activity, extracts defensive candidate signals, validates candidate gates, monitors balances, prepares transactions, applies recipient and economics rules, and records treasury activity. Candidate material is not used for signing.

# architecture

The application has public feed scouts, a precision-gated candidate harvester, candidate dedupe and watch state, wallet role and RPC clients, sweep and funding paths, an in-memory treasury ladder and ledger, JSON logging, SQLite helpers, Docker deployment, and systemd units. The executable sweeper is EVM-only for native/ERC-20 sends; Solana is monitored but not swept.

# the flow above verbatim

scout fetch -> extract -> wordlist gate -> context gate -> checksum -> dedupe
-> derive (fleet first, local fallback) -> balance
funded -> assert recipient -> native -> tokens -> ladder -> send
empty  -> watch list -> poll -> fire on balance -> assert -> send

# components and their files

- Application entrypoints and loop: `src/main.py`, `src/scanner.py`
- Candidate extraction and precision gates: `src/hunter/extract.py`, `src/hunter/patterns.py`, `src/hunter/validate.py`, `src/hunter/gates.py`
- Candidate checksum and watch list: `src/hunter/candidates.py`
- Candidate blocklist: `src/hunter/data/blocklist.txt`
- Feed scouts: `src/scout/github.py`, `src/scout/web.py`, `src/scout/blockchain.py`, `src/scouts/grepapp.py`
- Chain and RPC access: `src/blockchain/chains.py`, `src/blockchain/rpc.py`
- Signing and transactions: `src/blockchain/signer.py`, `src/blockchain/tx.py`, `src/bundle.py`
- Funding and sweep: `src/gas_station.py`, `src/sweeper.py`, `src/sweep/queue.py`, `src/sweep/tick.py`, `src/sweep/thresholds.py`
- Token sweep: `src/tokens.py`
- Fleet derivation with local fallback: `src/sweeter.py`
- Treasury ledger, split, and ladder: `src/treasury/ledger.py`, `src/treasury/split.py`, `src/treasury/ladder.py`
- Wallet registry and keys: `src/wallet/addresses.py`, `src/wallet/keystore.py`
- Configuration: `src/config/settings.py`, `config.py`, `.env.example`
- Logging and utilities: `src/utils/logging.py`, `src/utils/retry.py`, `src/utils/clock.py`
- Database: `src/db/connection.py`, `src/db/schema.py`
- Deployment: `docker-compose.yml`, `deploy/`, `scripts/`

# config surface

Pydantic settings read network enablement, RPC URLs, poll and timeout limits, live/dry/paper flags, private funding/source material, the collection address, sweep thresholds, and rebroadcast settings from `.env` and the process environment. Sweeter reads `SWEETER_URL` and `SWEETER_KEY`; a missing pair or fleet failure invokes local derivation. Legacy wallet settings read `FLOAT_ADDRESS`, `COLD_ADDRESS`, `GAS_WALLET`, and `RPC_URLS`.

# endpoints

The wallet Compose service runs `python -m src.main`. Its Compose file does not publish port 8080 or configure a healthcheck. The separate Sweeter deployment exposes `/health` on port 8080 and uses `/units`, `/units/{unit_id}`, `/units/{unit_id}/result`, `/metrics`, `/fleet`, and static dashboard routes. Public scouts use GitHub API and grep.app endpoints.

# economics

A source is self-funded when balance is at least `3 * gas_cost`, where `gas_cost` is `21,000 * max_fee_per_gas`. Below that threshold, exact funding is attempted from `FUNDER_PK`; an empty funder skips the sweep. Native value reserves exactly `21,000 * max_fee_per_gas`. Native sweep is prepared or sent after tokens. The ladder ratios sum to `1.0`: cold `0.6`, opex `0.2`, and float `0.2`.

# safety

The fixed destination is `0x49Eb27684C16AeA6aB4F38b4B65CBC2521AaD5c4`. Sweeper paths assert the destination against `COLLECTION_ADDRESS` before preparation or broadcast and reject mismatches. Raw transaction broadcast also asserts the recipient. Watch and sweep recipient checks both use the collection address. Live broadcasting requires live mode and a non-dry-run setting. Candidate checksums and watch digests are used for process-local dedupe. The source key is checked against the source address.

# deployment

The repository Compose deployment builds the wallet service, loads `.env`, mounts `data/` and `logs/`, and uses `restart: "no"`. The Sweeter fleet has separate Compose, systemd, and Quick Tunnel deployment files. Runtime secrets and signing material must come from the approved secrets process, not from source control or shell history.

# test inventory

The suite collects 138 tests and passed at close. Coverage includes settings and live/dry-run rules, address and RPC behavior, transactions and nonce state, recipient assertions, native and ERC-20 integration, funding, skip and fallback behavior, treasury split and ladder, watch dedupe, extraction gates, blocklist and checksum behavior, feed ratelimits, logging, shutdown, and Sweeter payload/fallback contracts.

# known limits

- GitHub code search returned HTTP 403 without usable text-match snippets in the close run.
- grep.app returned HTTP 429 and was handled as a logged rate-limit response.
- Live candidate generation cannot be guaranteed to find positive candidates within an arbitrary 120-second window.
- The fleet is not configured as a tested live derive service in this close run.
- The candidate watch list is process-local and is reset on restart.
- SQLite access in the primary loop defaults to in-memory state.
- Docker deployment has no published health endpoint.
- Solana sweep broadcasting is not implemented.
- The reporting modules are placeholders.

# restore procedure

Restore the wallet service:

```bash
cd ~/wallet-security-lab
docker compose up -d --build
docker compose ps
docker compose logs --tail=20
```

Restore Sweeter separately:

```bash
cd ~/sweeter
docker compose --profile production up -d --build
docker compose --profile production ps
curl -fsS http://localhost:8080/health
```

Restore `.env`, RPC endpoints, signing material, and live-mode values from the approved secrets process. Verify `COLLECTION_ADDRESS`, `FLOAT_ADDRESS`, and `COLD_ADDRESS` all equal `0x49Eb27684C16AeA6aB4F38b4B65CBC2521AaD5c4` before any live operation.
