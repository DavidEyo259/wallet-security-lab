# Gaps

The live-mode implementation is complete.

Remaining work is deployment configuration:
- Configure authorized public addresses in `src/wallet/addresses.py`.
- Configure at least two distinct RPC endpoints per enabled network.
- Review and deploy alert/reporting integrations.
- Add incident-response runbooks for confirmed anomalies.

PAPER_MODE=false permits live transaction behavior. Set DRY_RUN=true to
simulate sweeps, treasury calculations, candidate generation, and invoice
delivery without broadcasting.