# 1 Purpose

Wallet Security Lab is an authorized monitoring and sweep application for Ethereum, Base, and Solana. It reads balances at configured public RPC endpoints, applies per-chain thresholds and sweep economics, prepares or broadcasts native and ERC-20 transactions for approved addresses, and records sweep and treasury activity. It is restricted to explicitly registered addresses and approved collection destinations.

# 2 Architecture

Scouts monitor public GitHub events, public website text, and blockchain balances. The harvester extracts private-key, mnemonic, and Solana keypair candidates for defensive validation; it does not retain extracted secrets or use them for signing. The sweeper prepares and, when live mode is enabled and dry-run is disabled, broadcasts EVM native and ERC-20 transfers. Treasury code maintains an append-only ledger, proceeds splits, a cumulative-gross ladder, thresholds, and sweep queue/tick helpers. The watch list is `CandidateWatchList` in `src/hunter/candidates.py`: it stores SHA-256 candidate digests and timestamps in a process-local dictionary. The Sweeter fleet is an optional derivation-compute offload. `src/sweeter.py` canonicalizes requests to exactly `mnemonic` and `paths`, but its HTTP fallback is to local derivation whenever `SWEETER_URL` or `SWEETER_KEY` is absent or a request fails.

# 3 The flow, end to end

1. `python -m src.main` loads Pydantic settings from `.env` and the process environment, registers SIGINT/SIGTERM, opens SQLite, initializes the schema, and constructs the enabled chain registry and RPC clients.
2. The poll loop iterates Ethereum, Base, and Solana and resolves cold, opex, and float roles from the immutable wallet registry.
3. It checks each public address with the first working configured RPC endpoint. An unavailable or unparseable balance is logged and skipped.
4. Cold and opex balances are checked against the chain threshold. Float addresses are destinations, not sweep sources. Solana balance monitoring is supported; the executable sweep implementation does not broadcast Solana transactions.
5. For an Ethereum-style source, the poll loop estimates gas and reads a gas buffer. If the recovered amount is positive and at least twice the gas cost, it runs the tick and sends a paper or live native transaction through `TransactionSender`.
6. The executable `sweep_address` path rechecks the source balance three times at one-minute intervals and uses the minimum sample. It reads EIP-1559 fees and computes `gas_cost = 21,000 * max_fee_per_gas`.
7. **Funded or self-funded path:** if the source balance is at least `3 * gas_cost`, `prepare_funding_transaction` returns no funding transaction and does not skip the sweep. The native sweep reserves exactly `21,000 * max_fee_per_gas` from the source balance. Ethereum assembles a funding slot only when needed, token transfers first, and native transfer last. Base sends tokens and native transfer as separate raw transactions.
8. **Empty or unfunded gas path:** if the source balance is below `3 * gas_cost`, `prepare_funding_transaction` derives the funder address from `FUNDER_PK` and reads it. If the funder balance is zero or less, it returns `None, True`; `sweep_address` immediately returns `status="skipped"` with `token_count=0` and does not prepare or submit a sweep. If the funder has funds, it signs an exact 21,000-gas EIP-1559 transfer from the funder to the source.
9. On Ethereum, in live mode the assembled bundle is submitted to the Flashbots relay; in dry-run mode it is logged and not sent. On Base, live mode broadcasts token and native raw transactions separately. A live native sweep rechecks the source three times and broadcasts only after recipient assertion.
10. Treasury ledger entries and paper/live transaction hashes are recorded or returned where available. The loop sleeps `POLL_INTERVAL_SECONDS` between complete cycles.

# 4 Every component with the file it lives in

- Polling entrypoint and loop: `src/main.py`
- CLI scanner: `src/scanner.py`
- Native/ERC-20 sweep CLI: `src/sweeper.py`
- Derivation offload and local fallback: `src/sweeter.py`
- Pydantic environment settings: `src/config/settings.py`
- Legacy static environment constants: `config.py`
- Chain registry and balance access: `src/blockchain/chains.py`
- RPC client, endpoint rotation, retry, and throttling: `src/blockchain/rpc.py`
- Native transaction sender, nonce, paper/live send branches: `src/blockchain/tx.py`
- EVM raw transaction signing: `src/blockchain/signer.py`
- Exact gas funding and pending nonce: `src/gas_station.py`
- Flashbots bundle assembly and relay: `src/bundle.py`
- ERC-20 discovery and transfer construction: `src/tokens.py`
- Immutable wallet-role and network registry: `src/wallet/addresses.py`
- Float/opex private-key loader: `src/wallet/keystore.py`
- Monitor orchestrator: `src/monitor/__init__.py`
- GitHub, web, and blockchain scouts: `src/scout/github.py`, `src/scout/web.py`, `src/scout/blockchain.py`
- Freshness reporting: `src/scout/freshness.py`
- Candidate extraction and validation: `src/hunter/extract.py`, `src/hunter/patterns.py`, `src/hunter/validate.py`
- Precision gates and rejection metrics: `src/hunter/gates.py`
- Candidate checksum/deduplication/watch list: `src/hunter/candidates.py`
- Blocklist: `src/hunter/data/blocklist.txt`
- Sweep queue and tick: `src/sweep/queue.py`, `src/sweep/tick.py`
- Per-chain thresholds: `src/sweep/thresholds.py`
- Treasury ledger and split: `src/treasury/ledger.py`, `src/treasury/split.py`
- Treasury ladder: `src/treasury/ladder.py`
- Invoice rendering and send: `src/invoice/render.py`, `src/invoice/send.py`
- Telegram alerts: `src/alerts/telegram.py`
- Reporting audit/export placeholders: `src/reporting/audit.py`, `src/reporting/export.py`
- SQLite connection and schema: `src/db/connection.py`, `src/db/schema.py`
- JSON logging and redaction: `src/utils/logging.py`
- Retry/backoff and UTC clock: `src/utils/retry.py`, `src/utils/clock.py`
- Container deployment: `docker-compose.yml`, `Dockerfile`
- Deployment scripts: `scripts/install.sh`, `scripts/deploy_pull.sh`, `scripts/verify.sh`
- Systemd units: `deploy/wallet-sweep.service`, `deploy/wallet-sweep-pull.service`, `deploy/wallet-sweep-pull.timer`

# 5 Config surface

Pydantic settings read these keys:

| Key | What it does | Default |
|---|---|---|
| `APP_ENV` | Application mode: development, testing, or production | `development` |
| `LOG_LEVEL` | JSON logger level | `INFO` |
| `ENABLED_NETWORKS` | Comma-separated or JSON-array enabled networks | empty set |
| `ETHEREUM_RPC_URLS` | Ethereum HTTP/WS RPC endpoints; entries must be absolute and distinct | empty tuple |
| `BASE_RPC_URLS` | Base HTTP/WS RPC endpoints; entries must be absolute and distinct | empty tuple |
| `SOLANA_RPC_URLS` | Solana HTTP/WS RPC endpoints; entries must be absolute and distinct | empty tuple |
| `POLL_INTERVAL_SECONDS` | Seconds between complete poll cycles, constrained to 0-3600 | `30` |
| `REQUEST_TIMEOUT_SECONDS` | RPC timeout in seconds, constrained to 0-300 | `15` |
| `MAX_CONCURRENT_REQUESTS` | RPC concurrency setting, constrained to 1-100 | `10` |
| `MAX_RETRIES` | RPC retry count, constrained to 0-10 | `3` |
| `MAX_RESPONSE_BYTES` | Maximum response size for scans | `1048576` |
| `LIVE_MODE` | Allows live sweep entrypoints | `true` |
| `DRY_RUN` | When true, no transaction is broadcast | `true` |
| `PAPER_MODE` | Paper/simulation mode flag | `true` |
| `OPEX_SOL_ADDRESS` | Optional validated Solana opex address | unset |
| `FUNDER_PK` | Private key for the source-gas funding wallet | unset |
| `SWEEP_PK` | Private key for the EVM source wallet; its address must match the sweep address | unset |
| `SWEEP_DESTINATION` | Optional sweep destination setting; sweep code primarily uses `COLLECTION_ADDRESS` | unset |
| `COLLECTION_ADDRESS` | Approved EVM recipient; validated as a 20-byte address | `0x49Eb27684C16AeA6aB4F38b4B65CBC2521AaD5c4` |
| `DUST_THRESHOLD` | Conservative dust threshold in smallest configured units | `0` |
| `GAS_RESERVE` | Gas reserve in smallest configured units | `0` |
| `PER_TX_CAP` | Per-transaction cap in smallest configured units | `0` |
| `MIN_SWEEP_WEI` | Minimum native ERC sweep amount in wei | `0` |
| `MIN_USD` | Minimum USD value used only when the configured ETH/USD price is positive | `0` |
| `ETH_USD_PRICE` | ETH/USD reference used with `MIN_USD` | `0` |
| `REBROADCAST_BLOCKS` | Rebroadcast window | `25` |
| `MAINNET_RPC_URL` | Optional direct Ethereum RPC override | unset |

Environment keys read outside Pydantic settings:

| Key | What it does | Default |
|---|---|---|
| `SWEETER_URL` | Sweeter derivation base URL; absent values trigger local derivation | unset |
| `SWEETER_KEY` | Sweeter bearer key; absent values trigger local derivation | unset |
| `BASE_RPC_URL` | Legacy or CLI Base RPC single endpoint | unset |
| `SWEEP_PK` | Legacy fallback for the source signing key | unset |
| `WALLET_FLOAT_ETH_PRIVATE_KEY`, `WALLET_FLOAT_BASE_PRIVATE_KEY`, `WALLET_FLOAT_SOL_PRIVATE_KEY` | In-memory float private keys | unset |
| `WALLET_OPEX_ETH_PRIVATE_KEY`, `WALLET_OPEX_BASE_PRIVATE_KEY`, `WALLET_OPEX_SOL_PRIVATE_KEY` | In-memory opex private keys | unset |
| `WALLET_COLD_ETH_PRIVATE_KEY`, `WALLET_COLD_BASE_PRIVATE_KEY`, `WALLET_COLD_SOL_PRIVATE_KEY` | Forbidden cold-key variables; presence is rejected | unset |
| `WATCH_ONLY_ETH_ADDRESS`, `WATCH_ONLY_BTC_ADDRESS` | Example public watch addresses; BTC is not an active chain | zero/placeholder values in `.env.example` |
| `RPC_URLS` | Legacy `config.py` RPC list | empty |
| `SCAN_INTERVAL` | Legacy `config.py` polling interval | `60` |
| `GAS_WALLET` | Legacy gas-wallet address string | empty |
| `FLOAT_ADDRESS`, `COLD_ADDRESS` | Legacy static recipient constants | `COLLECTION_ADDRESS` |
| `LIVE_TRANSACTIONS_ACKNOWLEDGED` | Deployment preflight live-mode acknowledgment key | `false` |

An enabled network requires at least one configured RPC endpoint.

# 6 Endpoints the fleet exposes and the payload contract

The Sweeter fleet exposes `GET /health`, bot-facing `POST /units`, `GET /units/{unit_id}`, `GET /units/{unit_id}/result`, `GET /metrics`, `GET /fleet`, static dashboard routes, and worker-facing fleet control endpoints. Bot-facing unit submission requires `Authorization: Bearer <site-key>`.

The fleet unit contract is:

```json
{
  "kind": "sha256_stretch",
  "payload": {
    "text": "<input>",
    "rounds": 1
  },
  "expected_digest": "<hex result>",
  "ttl": 30
}
```

`POST /units` returns `{"unit_id":"<uuid>","queued":true}`. Status returns `{"unit_id":"<uuid>","state":"<state>","result_digest":"<digest>"}`. Result returns `{"unit_id":"<uuid>","digest":"<digest>","expected_digest":"<digest>"}`. Unknown kinds return 422.

The wallet-side `src/sweeter.py` does not implement that unit contract. It POSTs `{"kind":"derive","payload":{"mnemonic":"<mnemonic>","paths":["<derivation path>"]}}` to `SWEETER_URL + "/"`; it sends no `ttl` or `expected_digest` and does not poll unit status or verify a result digest.

# 7 Economics

The executable sweep path requires the source to hold at least `3 * (21,000 * max_fee_per_gas)` before skipping funding. At or above that balance it is considered able to self-fund and no funding transfer is built. `native_sweep_value` reserves exactly `21,000 * max_fee_per_gas`.

- Ethereum threshold: 0.005 ETH. Its $15 value is a reference only.
- Base threshold: 0.0001 ETH. Its $0.20 value is a reference only.
- Solana threshold: 0.1 SOL. The fee reference is 5,000 lamports.
- BSC 0.40 and Arbitrum 0.60 are indicative historical references only; neither chain is active.
- A poll-loop prospective recovery is marginal when `recovered < 2 * gas_cost`.
- USD references and `MIN_USD` do not change the per-chain threshold decisions.
- Below $25 cumulative gross, every proceeds cent goes to float.
- At or above $25 cumulative gross, the permanent split is 60% cold, 20% opex, and 20% float.
- The ladder ratios are implemented in `config.py` as cold 0.6, opex 0.2, and float 0.2.
- Ladder phases: native only below $25; float armed and token sweeps at $25-$60; proxies at $60-$150; concurrency doubled at $150-$400; second region above $400.
- Phase increases have a six-hour cooldown. Immediate disarm occurs below $10 float, after three losing sweeps, when daily opex exceeds 25% of treasury, or when RPC error rate exceeds 10%.

# 8 Safety

The recipient is asserted on both executable sweep paths. `assert_recipient` validates recipient and collection addresses and rejects a mismatch with `Sweep recipient must match COLLECTION_ADDRESS`. `broadcast_raw_transaction` asserts before raw broadcast. `sweep_address` asserts the resolved destination before preparation and asserts it again before Ethereum bundle submission. The native and Base paths use the collection destination and reject mismatches before broadcast.

Live sending requires `LIVE_MODE=true` when `DRY_RUN=false`. The Pydantic paper-only model validator is commented out, so entrypoint and mode checks are authoritative. Candidate dedupe trims values, computes SHA-256, and drops repeated digests only within the process. Mnemonic candidates require BIP39 English words, wallet context within three lines, valid BIP39 checksum bits, and absence from `src/hunter/data/blocklist.txt`. Ethereum private-key candidates require the required key or label format. The keystore rejects configured cold-key environment variables and holds only float/opex private keys in memory.

# 9 Deployment

`docker-compose.yml` builds the wallet service, loads `.env`, mounts `./data` and `./logs`, runs `python -m src.main`, and sets `restart: "no"`. It does not declare a healthcheck or publish port 8080.

The separate Sweeter Compose deployment serves health on `http://localhost:8080/health`, binds port 8080, persists `/app/data` in `orchestrator-data`, and uses `restart: unless-stopped` for its server and worker. The last known public Quick Tunnel link was `https://rom-self-occur-screen.trycloudflare.com`. Quick Tunnel URLs are ephemeral; restarting or rotating CloudShell or `cloudflared` can replace the URL. `scripts/live.sh` stops stale `cloudflared` processes, starts `cloudflared tunnel --url http://localhost:8080`, rewrites `/tmp/live.env` and `LIVE.md`, and returns a new host/key, so the deployed link and key must be treated as replaceable session outputs.

# 10 Test inventory

The suite currently collects and passes **131 tests**.

Coverage includes settings and live/dry-run gates, Ethereum/Base/Solana address validation and registry behavior, RPC retry and round-robin behavior, transactions and nonce state, both recipient assertions, native and ERC-20 sweep integration, exact 21,000-gas funding, self-funding and the empty-funder skip path, treasury split and ladder, queue and tick behavior, thresholds, ledger and SQLite schema, keystore cold-key isolation, extraction precision gates, blocklist and checksum/deduplication/watch behavior, GitHub and ratelimit behavior, logging/redaction, shutdown, and Sweeter payload/fallback contract.

# 11 Known limits and open work

- No funded `FUNDER_PK` or live sweep source key is guaranteed to exist.
- CloudShell and `/tmp` state are fragile; processes and local state outside durable repository storage can disappear between sessions.
- The watch list is process-local and is reset on restart; it has no database persistence.
- `main.py` and `scanner.py` open the default in-memory SQLite connection, so those run observations are not persisted unless a file path is supplied. The Docker volume exists, but no database-path setting is implemented.
- The wallet Compose service uses `restart: "no"`.
- The Pydantic paper-only validator is commented out.
- `src/sweeter.py` posts `kind=derive` to `/` instead of submitting a `sha256_stretch` unit to `/units`; it is not compatible with the fleet unit contract.
- Solana balance monitoring is implemented, but `sweep_address` supports only Ethereum and Base.
- Reporting/audit/export modules remain incomplete, and several ledger replay states remain process or module dependent.

# 12 Restore procedure

After a session restart, restore the wallet service from the repository:

```bash
cd ~/wallet-security-lab
docker compose up -d --build
docker compose ps
docker compose logs --tail=20
```

Restore the Sweeter fleet separately:

```bash
cd ~/sweeter
docker compose --profile production up -d --build
docker compose --profile production ps
curl -fsS http://localhost:8080/health
```

Start or rotate the Quick Tunnel only after Sweeter is healthy:

```bash
cd ~/sweeter
./scripts/live.sh
```

Restore `.env`, RPC credentials, signing material, and live mode values from the approved secrets process. Never reconstruct private keys from shell history or source control. Preserve the data volume and independently verify the effective recipient is `0x49Eb27684C16AeA6aB4F38b4B65CBC2521AaD5c4` before any live operation.
