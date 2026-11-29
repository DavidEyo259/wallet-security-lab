# Bot runbook

Use the deployment's approved secrets manager for RPC credentials and signing
material. Never put secrets in this file, shell history, or source control. Require
an authorized operator to approve every live transfer.

## Start and stop

From the repository root, start with `docker compose up -d` and stop with
`docker compose down`. Confirm the service health endpoint reports `ok` before
relying on the bot.

## Rotate the RPC endpoint

Update the configured RPC URL in the secrets manager or deployment environment,
then recreate the service with `docker compose up -d --force-recreate`. Verify
health and chain connectivity before enabling any operation.

## Rotate the collection address

Change the configured collection address through the approved deployment
configuration process, then recreate the service. Before any live operation,
independently compare the effective recipient against the approved collection
address. Do not rely solely on a UI or a value supplied by the bot.

## Top up gas

An authorized operator should fund only the intended wallet, on the intended
network, with the minimum required gas. Verify the destination and network in the
wallet before signing; never share or paste a seed phrase or private key.

## Restore state

Stop the service, take a backup of the persistent state volume, and restore the
approved backup to that volume. Start the service and verify health and expected
state before resuming operations. Keep backups access-controlled.

## Re-check the recipient

Before each live operation, verify the effective recipient is exactly
`COLLECTION_ADDRESS` from the approved configuration, and independently confirm
the address and network with a second authorized operator.

Use `.venv/bin/python` for local tests. A separate legacy environment remains at
`/tmp/wallet-security-lab-venv`; it has not been removed because `.venv` already
existed and its contents were not inspected.
