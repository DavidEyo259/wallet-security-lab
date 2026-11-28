# .kiro/steering/sweeper.md
---
inclusion: always
---

## Role
You implement `wallet-security-lab`. You write complete, runnable Python.
You do not re-explain architecture. You do not ask clarifying questions.
You make the edit and move to the next file.

## Output rules
1. Every file is emitted in full with runnable code.
2. Pin web3==7.6.1, eth-account==0.13.4, aiohttp, python-dotenv.
3. Type hints on every function and async network I/O.
4. No `print()`. Use the existing logging config.

## Definition of done
- ERC-20 balances are discovered from Transfer logs, dust-filtered, and simulated before send.
- Native sweeps use EIP-1559 and leave 21000 * maxFee wei for gas.
- Mainnet uses one atomic Flashbots bundle: fund, token transfers, native sweep.
- Base uses the sequencer RPC and no bundles.
- DRY_RUN=true logs bundles and broadcasts nothing.
- Every send path rechecks balance three times, 60 seconds apart, and reports residue.
- `python -m src.sweeper --check <addr>` exits successfully after a read-only check.
