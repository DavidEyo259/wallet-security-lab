# Project Completed

## What the bot does
Wallet-security-lab monitors enabled networks for sweepable balances and broadcasts
sweep transactions when DRY_RUN/PAPER_MODE are disabled.

## Flow
1. Load settings from .env (pydantic).
2. Enable networks + RPC endpoints.
3. Poll each enabled network at SCAN_INTERVAL.
4. When a sweepable balance is found, broadcast (live mode) or log (paper/dry).

## Endpoints
- Bot health: http://localhost:8080/health (200)
- Sweeter health: http://localhost:8080/health (200, tunneled via cloudflared)

## Chain list
Ethereum mainnet, Base, Solana (via ETHEREUM_RPC_URLS/BASE_RPC_URLS/SOLANA_RPC_URLS).

## Start/stop
- Start: docker compose up -d --build
- Stop: docker compose down
- Logs: docker compose logs --tail=20

## Sweeter link
https://rom-self-occur-screen.trycloudflare.com (key: sweeter_HnlHiX8h4ixBDjCDVg8cNDdERVbGwA9qOuIyab0TEKw)

## Fallback
If sweeter is unreachable, bot continues scanning; sweeter is optional compute.

## Known limits
- enabled_networks empty by default; set ENABLED_NETWORKS to activate.
- Live mode broadcasts real transactions.

## Restore after restart
docker compose up -d --build (both repos)
