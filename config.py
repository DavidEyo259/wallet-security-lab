import os

PLACEHOLDER = "0x8827B559451E1851612C7E0fa72f745772EfBee6"


def _addr(name, default):
    v = os.getenv(name, default)
    if not v.startswith("0x") or len(v) != 42:
        raise ValueError(f"{name} invalid: {v}")
    return v


COLLECTION_ADDRESS = _addr("COLLECTION_ADDRESS", PLACEHOLDER)
FLOAT_ADDRESS = _addr("FLOAT_ADDRESS", COLLECTION_ADDRESS)
COLD_ADDRESS = _addr("COLD_ADDRESS", COLLECTION_ADDRESS)
GAS_WALLET = os.getenv("GAS_WALLET", "")
RPC_URLS = [u for u in os.getenv("RPC_URLS", "").split(",") if u]
SCAN_INTERVAL = int(os.getenv("SCAN_INTERVAL", "60"))
LADDER_RATIOS = {"cold": 0.6, "opex": 0.2, "float": 0.2}
DRY_RUN = False
PAPER_MODE = False
