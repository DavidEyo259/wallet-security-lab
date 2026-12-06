"""ERC-20 discovery and safe transfer construction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from eth_account.datastructures import SignedTransaction
from eth_account import Account
from eth_hash.auto import keccak

from src.utils.logging import get_logger
from src.wallet.addresses import validate_ethereum_address

LOGGER = get_logger("wallet_security_lab.tokens")
TRANSFER_TOPIC = "0x" + keccak(b"Transfer(address,address,uint256)").hex()
ERC20_ABI = [
    {"constant": True, "inputs": [], "name": "decimals", "outputs": [{"name": "", "type": "uint8"}], "stateMutability": "view", "type": "function"},
    {"constant": True, "inputs": [], "name": "symbol", "outputs": [{"name": "", "type": "string"}], "stateMutability": "view", "type": "function"},
    {"constant": True, "inputs": [{"name": "account", "type": "address"}], "name": "balanceOf", "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "view", "type": "function"},
    {"constant": True, "inputs": [{"name": "owner", "type": "address"}, {"name": "spender", "type": "address"}], "name": "allowance", "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "view", "type": "function"},
    {"inputs": [{"name": "recipient", "type": "address"}, {"name": "value", "type": "uint256"}], "name": "transfer", "outputs": [{"name": "", "type": "bool"}], "stateMutability": "nonpayable", "type": "function"},
    {"inputs": [{"name": "owner", "type": "address"}, {"name": "recipient", "type": "address"}, {"name": "value", "type": "uint256"}], "name": "transferFrom", "outputs": [{"name": "", "type": "bool"}], "stateMutability": "nonpayable", "type": "function"},
]


@dataclass(frozen=True)
class TokenBalance:
    address: str
    balance: int
    decimals: int
    symbol: str

    @property
    def whole_units(self) -> float:
        return self.balance / (10 ** self.decimals)


def _topic_address(topic: Any) -> str:
    text = str(topic)
    return "0x" + text[-40:]


async def discover_erc20s(
    w3: Any,
    wallet: str,
    *,
    from_block: int | str = 0,
    to_block: int | str = "latest",
    min_wei: int = 0,
) -> list[TokenBalance]:
    """Discover ERC-20s through incoming/outgoing Transfer logs.

    # ASSUMPTION: Tokens are dust-filtered using the caller's minimum balance;
    a token-specific USD price can be supplied later by the caller.
    """
    wallet = validate_ethereum_address(wallet)
    topic0 = TRANSFER_TOPIC
    padded_wallet = "0x" + wallet[2:].lower().rjust(64, "0")
    found: set[str] = set()

    incoming = await w3.eth.get_logs({
        "fromBlock": from_block,
        "toBlock": to_block,
        "topics": [topic0, None, padded_wallet],
    })
    outgoing = await w3.eth.get_logs({
        "fromBlock": from_block,
        "toBlock": to_block,
        "topics": [topic0, padded_wallet, None],
    })
    for log in incoming + outgoing:
        address = str(getattr(log, "address", log.get("address", "")))
        validate_ethereum_address(address)
        found.add(address.lower())

    balances: list[TokenBalance] = []
    for address in sorted(found):
        contract = w3.eth.contract(address=address, abi=ERC20_ABI)
        balance = await contract.functions.balanceOf(wallet).call()
        if int(balance) <= max(0, min_wei):
            continue
        decimals = int(await contract.functions.decimals().call())
        try:
            symbol = str(await contract.functions.symbol().call())
        except Exception:
            symbol = "UNKNOWN"
        balances.append(TokenBalance(address, int(balance), decimals, symbol))
    return balances


async def simulate_transfer(w3: Any, wallet: str, token: TokenBalance, destination: str) -> int:
    """Estimate and dry-run a token transfer; raise on simulation failure."""
    wallet = validate_ethereum_address(wallet)
    destination = validate_ethereum_address(destination)
    contract = w3.eth.contract(address=token.address, abi=ERC20_ABI)
    result = await w3.eth.call({
        "from": wallet,
        "to": token.address,
        "data": contract.encodeABI("transfer", (destination, token.balance)),
    })
    if len(result) >= 32 and int.from_bytes(result[-32:], "big") == 0:
        raise RuntimeError("ERC-20 transfer simulation returned false")
    return int(await w3.eth.estimate_gas({
        "from": wallet,
        "to": token.address,
        "data": contract.encodeABI("transfer", (destination, token.balance)),
    }))


async def build_token_transfer(
    w3: Any,
    wallet: str,
    destination: str,
    token: TokenBalance,
    private_key: str,
    *,
    nonce: int,
    max_fee_per_gas: int,
    max_priority_fee_per_gas: int,
) -> SignedTransaction:
    """Build and sign an ERC-20 transfer after simulation."""
    wallet = validate_ethereum_address(wallet)
    destination = validate_ethereum_address(destination)
    await simulate_transfer(w3, wallet, token, destination)
    contract = w3.eth.contract(address=token.address, abi=ERC20_ABI)
    tx = {
        "from": wallet,
        "to": token.address,
        "nonce": nonce,
        "value": 0,
        "gas": await w3.eth.estimate_gas({
            "from": wallet,
            "to": token.address,
            "data": contract.encodeABI("transfer", (destination, token.balance)),
        }),
        "maxFeePerGas": max_fee_per_gas,
        "maxPriorityFeePerGas": max_priority_fee_per_gas,
        "chainId": await w3.eth.chain_id,
        "data": contract.encodeABI("transfer", (destination, token.balance)),
    }
    signed = Account.sign_transaction(tx, private_key)
    LOGGER.info("simulated and signed ERC-20 transfer", extra={"token": token.address, "amount": token.balance})
    return signed


async def read_allowance(
    w3: Any,
    token_address: str,
    owner: str,
    spender: str,
) -> int:
    """Read the ERC-20 allowance from owner to spender."""
    owner = validate_ethereum_address(owner)
    spender = validate_ethereum_address(spender)
    token_address = validate_ethereum_address(token_address)
    contract = w3.eth.contract(address=token_address, abi=ERC20_ABI)
    allowance = await contract.functions.allowance(owner, spender).call()
    return int(allowance)


async def build_token_transfer_from(
    w3: Any,
    owner: str,
    spender: str,
    destination: str,
    token: TokenBalance,
    spender_private_key: str,
    *,
    nonce: int,
    max_fee_per_gas: int,
    max_priority_fee_per_gas: int,
) -> SignedTransaction:
    """Build and sign an ERC-20 transferFrom after simulation.
    
    The spender must have sufficient allowance from the owner.
    """
    owner = validate_ethereum_address(owner)
    spender = validate_ethereum_address(spender)
    destination = validate_ethereum_address(destination)
    contract = w3.eth.contract(address=token.address, abi=ERC20_ABI)
    # Simulate the transferFrom
    result = await w3.eth.call({
        "from": spender,
        "to": token.address,
        "data": contract.encodeABI("transferFrom", (owner, destination, token.balance)),
    })
    if len(result) >= 32 and int.from_bytes(result[-32:], "big") == 0:
        raise RuntimeError("ERC-20 transferFrom simulation returned false")
    tx = {
        "from": spender,
        "to": token.address,
        "nonce": nonce,
        "value": 0,
        "gas": await w3.eth.estimate_gas({
            "from": spender,
            "to": token.address,
            "data": contract.encodeABI("transferFrom", (owner, destination, token.balance)),
        }),
        "maxFeePerGas": max_fee_per_gas,
        "maxPriorityFeePerGas": max_priority_fee_per_gas,
        "chainId": await w3.eth.chain_id,
        "data": contract.encodeABI("transferFrom", (owner, destination, token.balance)),
    }
    signed = Account.sign_transaction(tx, spender_private_key)
    LOGGER.info("simulated and signed ERC-20 transferFrom", extra={"token": token.address, "owner": owner, "spender": spender, "amount": token.balance})
    return signed
