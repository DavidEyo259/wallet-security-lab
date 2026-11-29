# 1 Purpose

Wallet Security Lab is an authorized wallet-monitoring and sweep system for Ethereum, Base, and Solana. It reads balances from public RPC endpoints, detects sweepable balances, assembles or broadcasts native and ERC-20 sweeps, and records observations and treasury activity. It exists to operate only against approved, owned addresses; live broadcasting is enabled in the current environment, while transaction recipient and private-key checks remain mandatory.

# 2 Architecture

The system is divided into scouts, a harvester, a sweeper, treasury state, a watch list, and an external Sweeter fleet.

- **Scouts** discover public GitHub events and website text and check registered wallet balances on Ethereum, Base, and Solana.
- **The harvester** extracts Ethereum private-key candidates, BIP39-like phrases, and Solana keypair arrays from supplied text, but extracted values remain simulation candidates only and are never used to sign or broadcast.
- **The sweeper** performs EVM native and ERC-20 sweep preparation and broadcasting. Ethereum can use a Flashbots bundle; Base sends raw transactions directly. Solana is read in the chain registry but the EVM sweep implementation does not broadcast Solana transactions.
- **Treasury** maintains an append-only ledger, split rules, a cumulative-gross ladder, threshold checks, and sweep queue/tick helpers.
- **The watch list** is process-local candidate deduplication. `CandidateWatchList` stores SHA-256 digests plus timestamps in memory; it is neither persisted nor restored across a process restart.
- **The Sweeter fleet** is an optional derivation-compute offload. `src/sweeter.py` canonicalizes the wallet request to exactly `mnemonic` and `paths`, POSTs it with `kind` set to `derive`, and falls back to the supplied local derivation function when `SWEETER_URL` or `SWEETER_KEY` is empty or the HTTP request fails. The implementation as deployed also has no polling or result-digest handling; it returns JSON from the remote `/` response directly.

# 3 The flow, end to end

1. `python -m src.main` loads Pydantic settings from `.env` and the process environment.
2. SQLite memory or file state is opened, the schema is initialized, and the chain registry creates RPC-backed chain access.
3. For every enabled network, the poll loop resolves cold, opex, and float addresses from the immutable wallet registry.
4. The loop checks each role balance through the first working configured RPC endpoint. A failed or unparseable balance returns `None` and is logged as unavailable.
5. Cold and opex balances proceed to threshold and gas checks; float addresses are destinations, not sweep sources.
6. The threshold table requires at least 0.005 ETH on Ethereum, 0.0001 ETH on Base, or 0.1 SOL on Solana.
7. For an EVM source, the system estimates gas and reads the gas price, subtracts both estimated cost and gas buffer, and marks the prospective sweep marginal if the recovered amount is less than twice the gas cost.
8. In the executable `sweep_address` path, `prepare_funding_transaction` compares the source balance with exactly three times `21,000 * max_fee_per_gas`.
9. **Funded/source-can-self-fund path:** if the source balance is at least `3 * gas_cost`, no funding transaction is built. The sweep proceeds with the source's native balance and the 21,000-gas exact native reservation calculation.
10. **Empty/funder-gas path:** if the source cannot cover the threshold, `prepare_funding_transaction` reads the FunderPK address balance. If that gas wallet balance is zero, it returns `skipped` with `token_count: 0` and does not build a funding transaction. If the gas wallet has funds, it builds an exact 21,000-gas EIP-1559 native transfer from the funder to the source.
11. For a sweep address on Ethereum, token transfers are prepared first with sequential nonces, followed by a native transfer. Dry-run mode does not send the bundle; live mode submits the assembled Flashbots bundle. On Base, tokens and native transfer are sent as separate raw transactions.
12. For `native_sweep`, the source balance is rechecked three times at one-minute intervals and the minimum sample is used. It prepares the exact native amount, residue is reported, and it is either paper-hashed or broadcast to the asserted collection destination.
13. Treasury ledger entries and paper/live transaction hashes, where available, are returned or logged. The complete poll loop sleeps `POLL_INTERVAL_SECONDS` between network cycles unless shutdown is requested.

# 4 Every component with the file it lives in

- Polling entrypoint and poll loop: `src/main.py`
- CLI full scan entrypoint: `src/scanner.py`
- Sweep and recipient CLI: `src/sweeper.py`
- Sweeter derivation offload and local fallback: `src/sweeter.py`
- Validated Pydantic environment settings: `src/config/settings.py`
- Legacy static configuration constants: `config.py`
- Ethereum/Base/Solana chain registry and balance access: `src/blockchain/chains.py`
- Persistent RPC retry and endpoint access: `src/blockchain/rpc.py`
- Native paper/live sender and nonce persistence: `src/blockchain/tx.py`
- EVM raw transaction signer: `src/blockchain/signer.py`
- EVM exact gas funding and pending nonce: `src/gas_station.py`
- Flashbots bundle assembly and relay POST: `src/bundle.py`
- ERC-20 discovery and transfer construction: `src/tokens.py`
- Immutable network and wallet-role registry: `src/wallet/addresses.py`
- Float/opex-only in-memory key store: `src/wallet/keystore.py`
- Scout orchestrator: `src/monitor/__init__.py`
- GitHub public-event scout: `src/scout/github.py`
- Public website scout: `src/scout/web.py`
- Blockchain balance scout: `src/scout/blockchain.py`
- Candidate extraction: `src/hunter/extract.py`
- Candidate generators: `src/hunter/patterns.py`
- Candidate validation and address derivation: `src/hunter/validate.py`
- Precision extraction gates and rejection metrics: `src/hunter/gates.py`
- Candidate checksum and process-local watch list: `src/hunter/candidates.py`
- Blocklist data: `src/hunter/data/blocklist.txt`
- Sweep priority queue: `src/sweep/queue.py`
- Chain threshold and marginal checks: `src/sweep/thresholds.py`
- Verify/top-up/send/ledger sweep tick: `src/sweep/tick.py`
- Cumulative-gross ladder and disarm rules: `src/treasury/ladder.py`
- Append-only SQLite ledger: `src/treasury/ledger.py`
- Treasury proceeds split: `src/treasury/split.py`
- Invoice rendering and send helper: `src/invoice/render.py`, `src/invoice/send.py`
- SQLite schema and connection: `src/db/schema.py`, `src/db/connection.py`
- JSON logging and redaction: `src/utils/logging.py`
- Retry/backoff helpers: `src/utils/retry.py`
- UTC clock: `src/utils/clock.py`
- Container deployment: `docker-compose.yml`, `Dockerfile`
- Deployment and restore scripts: `scripts/install.sh`, `scripts/deploy_pull.sh`, `scripts/verify.sh`
- Systemd units: `deploy/wallet-sweep.service`, `deploy/wallet-sweep-pull.timer`, `deploy/wallet-sweep-pull.service`

# 5 Config surface

The Pydantic settings keys and defaults are:

| Key | Purpose | Default |
|---|---|---|
| `APP_ENV` | Application mode: `development`, `testing`, or `production` | `development` |
| `LOG_LEVEL` | JSON logger level | `INFO` |
| `ENABLED_NETWORKS` | Comma-separated or JSON-array networks: `ethereum`, `base`, `solana` | empty set |
| `ETHEREUM_RPC_URLS` | Ethereum RPC endpoints | empty tuple |
| `BASE_RPC_URLS` | Base RPC endpoints | empty tuple |
| `SOLANA_RPC_URLS` | Solana RPC endpoints | empty tuple |
| `POLL_INTERVAL_SECONDS` | Seconds between complete poll cycles | `30` |
| `REQUEST_TIMEOUT_SECONDS` | RPC HTTP timeout | `15` |
| `MAX_CONCURRENT_REQUESTS` | Reserved request concurrency setting | `10` |
| `MAX_RETRIES` | RPC retry count | `3` |
| `MAX_RESPONSE_BYTES` | Maximum response size for scans | `1048576` |
| `LIVE_MODE` | Allows live sweep entrypoints | `true` |
| `DRY_RUN` | When true, no transactions are broadcast | `true` |
| `PAPER_MODE` | Paper/simulation mode flag | `true` |
| `OPEX_SOL_ADDRESS` | Optional validated Solana opex address | unset |
| `FUNDER_PK` | Private key for source-gas funding transactions | unset |
| `SWEEP_PK` | Private key corresponding to the sweep source address | unset |
| `SWEEP_DESTINATION` | Reserved sweep destination setting | unset |
| `COLLECTION_ADDRESS` | Approved EVM collection/recipient address | `0x49Eb27684C16AeA6aB4F38b4B65CBC2521AaD5c4` |
| `DUST_THRESHOLD` | Conservative dust threshold in configured base units | `0` |
| `GAS_RESERVE` | Gas reserve in configured base units | `0` |
| `PER_TX_CAP` | Per-transaction cap in configured base units | `0` |
| `MIN_SWEEP_WEI` | Minimum native ERC sweep value in wei | `0` |
| `MIN_USD` | Minimum USD value for sends when price is positive | `0` |
| `ETH_USD_PRICE` | ETH/USD price used by optional sweep gate | `0` |
| `REBROADCAST_BLOCKS` | Rebroadcast window | `25` |
| `MAINNET_RPC_URL` | Optional direct Ethereum RPC override | unset |
| `SWEETER_URL` | Optional Sweeter base URL | unset |
| `SWEETER_KEY` | Optional Sweeter bearer key | unset |

Additional keys read outside Pydantic settings are:

| Key | Purpose | Default |
|---|---|---|
| `BASE_RPC_URL` | Legacy Base RPC single-endpoint override | unset |
| `SWEEP_PK` | Legacy fallback source private key if Settings has no value | unset |
| `WALLET_FLOAT_<ETH,BASE,SOL>_PRIVATE_KEY` | Float private key loaded only in memory | unset |
| `WALLET_OPEX_<ETH,BASE,SOL>_PRIVATE_KEY` | Opex private key loaded only in memory | unset |
| `WALLET_COLD_<ETH,BASE,SOL>_PRIVATE_KEY` | Forbidden cold-key variables; presence is rejected | unset |
| `RPC_URLS` | Legacy `config.py` RPC list | empty |
| `SCAN_INTERVAL` | Legacy `config.py` poll interval | `60` |
| `GAS_WALLET` | Legacy gas-wallet setting | empty |
| `WATCH_ONLY_ETH_ADDRESS` | Example public watch address; it is not a registered wallet key | zero address in `.env.example` |
| `WATCH_ONLY_BTC_ADDRESS` | Example public watch address; BTC is not an enabled chain | example Bitcoin address |
| `FLOAT_ADDRESS`, `COLD_ADDRESS` | Legacy `config.py` recipient constants | collection address |

RPC endpoints must be absolute HTTP(S)/WS(S) URLs and distinct within each list. A network enabled in `ENABLED_NETWORKS` requires at least one endpoint.

# 6 Endpoints the fleet exposes and the payload contract

The Sweeter fleet exposes `GET /health`, bot-facing `POST /units`, `GET /units/{unit_id}`, `GET /units/{unit_id}/result`, `GET /metrics`, `GET /fleet`, static dashboard routes, and worker-facing fleet control endpoints. Bot-facing unit submissions require `Authorization: Bearer <site-key>`.

The bot unit contract is:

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

`POST /units` returns `{"unit_id":"<uuid>","queued":true}`. Unit status is `{"unit_id":"<uuid>","state":"<state>","result_digest":"<digest>"}`. Unit result is `{"unit_id":"<uuid>","digest":"<digest>","expected_digest":"<digest>"}`. An unknown kind returns 422.

The current wallet-side `src/sweeter.py` does not implement this unit contract exactly. It sends a request to `SWEETER_URL + "/"` containing `{"kind":"derive","payload":{"mnemonic":"<mnemonic>","paths":["<derivation path>"]}}`, with no `ttl` or `expected_digest` field. Therefore this offload is not compatible with the documented Sweeter `POST /units` endpoint as implemented.

# 7 Economics

The executable sweep path starts funding only after it sees that the source has less than `gas_cost * 3`, where `gas_cost = 21,000 * max_fee_per_gas`. If the source is above or at that threshold, it self-funds by retaining the source native value and no funding transaction is built.

- Ethereum threshold: 0.005 ETH. Its USD reference is $15 but the USD figure does not gate sends.
- Base threshold: 0.0001 ETH. Its USD reference is $0.20 and is not used to gate sends.
- Solana threshold: 0.1 SOL; the chain registry records a 5,000-lamport fee reference.
- A prospective EVM recovery is marginal if `recovered < 2 * gas_cost`.
- BSC 0.40 and Arbitrum 0.60 are indicative historical references only; neither chain is active.
- Under $25 cumulative gross, split proceeds place 100% in float.
- At and above $25 cumulative gross, proceeds permanently split 60% cold, 20% opex, and 20% float.
- The ladder is 0: native only below $25; 1: float armed and token sweeps at $25-$60; 2: proxies at $60-$150; 3: concurrency doubled at $150-$400; 4: second region above $400.
- Ladder increases have a six-hour cooldown. Immediate disarm occurs below $10 float, after three losing sweeps, if daily opex exceeds 25% of treasury, or when the RPC error rate is above 10%.

# 8 Safety

Both live broadcast paths assert the recipient against `COLLECTION_ADDRESS`.

- `assert_recipient` validates both addresses and rejects a mismatch with `Sweep recipient must match COLLECTION_ADDRESS`.
- `broadcast_raw_transaction` performs the assertion before `send_raw_transaction`.
- `sweep_address` asserts the destination after resolving it and asserts again before submitting an Ethereum bundle.
- The native and Base paths use the collection destination; mismatched destinations are rejected before raw broadcast.
- Live sending also requires `LIVE_MODE=true` when `DRY_RUN=false`. The current Pydantic paper validator is commented out, so operational flag checks in the sweep entrypoints are authoritative.
- Candidate dedupe uses trimmed SHA-256 digests and a process-local dictionary; a repeated digest is not re-returned.
- Mnemonic candidates require BIP39 English words, wallet context within three lines, valid BIP39 checksum bits, and absence from the blocklist.
- Ethereum keys require `0x` prefix or a private-key label.
- The blocklist is loaded from `src/hunter/data/blocklist.txt`.
- The keystore rejects any configured cold-key environment variable and holds only float/opex private keys in memory.

# 9 Deployment

The wallet repository uses `docker-compose.yml` to build the application, mount `./data` and `./logs`, load `.env`, run `python -m src.main`, and keep restart policy at `restart: "no"`; it does not declare a healthcheck or publish port 8080. The operational health endpoint is on the separate Sweeter service at `http://localhost:8080/health`, which returns `{"status":"ok","queue_depth":...}`.

The Sweeter Compose service has a healthcheck, binds port 8080, persists `/app/data` in `orchestrator-data`, and uses `restart: unless-stopped` for the server and worker. The wallet Compose service does not have the same restart policy.

The current public tunnel was `https://rom-self-occur-screen.trycloudflare.com`, with a Sweeter site key, in the older completed document. Quick Tunnel URLs are ephemeral. `scripts/live.sh` replaces stale `cloudflared` processes, starts a new `cloudflared tunnel --url http://localhost:8080`, redistributes a new host/key, and rewrites `/tmp/live.env` and `LIVE.md`; the tunnel URL and key therefore must be treated as replaceable session outputs. Rotating or restarting CloudShell is not guaranteed to preserve a tunnel.

# 10 Test inventory

The suite currently collects **131 tests** and a full run passes **131/131**.

Coverage includes settings and live/dry-run gates, Ethereum/Base/Solana addresses and registry behavior, RPC retries and round-robin behavior, transactions and nonce state, recipient assertions, native and ERC-20 sweep integration, exact 21,000-gas self-funding and the empty-gas-wallet skip path, treasury split and ladder, queue, thresholds, tick behavior, ledger and SQLite schema, keystore/cold-key isolation, candidate extraction and precision gates, blocklist/checksum/deduplication/watch behavior, GitHub and ratelimit behavior, logging/redaction, shutdown, and the Sweeter fleet payload/fallback contract.

# 11 Known limits and open work

- No funded FunderPK or live sweep source key is guaranteed to be present in the environment; the source-gas-wallet empty path skips.
- CloudShell and its `/tmp` environment are fragile; processes and local files outside durable repository state can disappear between sessions.
- The process-local watch list is reset on restart and has no database-backed persistence.
- Main and scanner use `connect()` with the default in-memory SQLite path, so those run observations are not persisted unless the connection API is given a file path; the wallet Compose volume is mounted but no SQLite database path setting is implemented.
- The Docker Compose wallet service uses `restart: "no"`.
- The current Pydantic paper-only model validator is commented out; live/dry-run behavior depends on entrypoint guards and the `.env` values.
- The `src/sweeter.py` offload is not compatible with the deployed Sweeter `/units` contract: it posts `kind=derive` with mnemonic/paths to `/` instead of submitting `sha256_stretch` to `/units` with `ttl` and `expected_digest`.
- Solana native balance monitoring is implemented, but the executable `sweep_address` path supports Ethereum and Base only.
- Reporting/audit/export helpers remain incomplete and several ledger replays remain process or module dependent.

# 12 Restore procedure

After a session restart, run these exact repository commands:

```bash
cd ~/wallet-security-lab
docker compose up -d --build
docker compose ps
docker compose logs --tail=20
curl -fsS http://localhost:8080/health
```

Restore the Sweeter fleet separately:

```bash
cd ~/sweeter
docker compose --profile production up -d --build
docker compose --profile production ps
curl -fsS http://localhost:8080/health
```

Start or rotate the Quick Tunnel only after the Sweeter health endpoint is healthy:

```bash
cd ~/sweeter
./scripts/live.sh
```

Restore the wallet `.env` and private-key material from the approved secrets process; never reconstruct secrets from shell history or source control. Preserve both data volumes and verify the effective collection recipient equals the approved address before any live operation.
