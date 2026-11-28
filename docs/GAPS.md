# Gaps

The paper-only implementation is complete.

Remaining defensive work:
- Configure authorized public watch-only addresses in `src/wallet/addresses.py`.
- Configure at least two distinct RPC endpoints per enabled network.
- Review and deploy alert/reporting integrations.
- Add incident-response runbooks for confirmed anomalies.

PAPER_MODE=true and DRY_RUN=true are required. Private-key and live-broadcast
configuration is rejected.