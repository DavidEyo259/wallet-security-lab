#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

install -d -m 0755 /opt/wallet-security-lab
install -d -m 0755 /var/lib/wallet-security-lab

cp docker-compose.yml /opt/wallet-security-lab/docker-compose.yml
cp -R data deploy src /opt/wallet-security-lab/
install -m 0600 .env /opt/wallet-security-lab/.env

grep -qx 'DRY_RUN=true' /opt/wallet-security-lab/.env
grep -qx 'LIVE_TRANSACTIONS_ACKNOWLEDGED=false' /opt/wallet-security-lab/.env

install -m 0644 deploy/wallet-sweep.service /etc/systemd/system/wallet-sweep.service
install -m 0644 deploy/wallet-sweep-pull.service /etc/systemd/system/wallet-sweep-pull.service
install -m 0644 deploy/wallet-sweep-pull.timer /etc/systemd/system/wallet-sweep-pull.timer
systemctl daemon-reload
echo "Installed dry-run deployment units. Enable explicitly with: systemctl enable --now wallet-sweep.service"