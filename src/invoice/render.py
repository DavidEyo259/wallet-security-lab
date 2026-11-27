"""Invoice renderer."""

def render_invoice(address: str, amount: str, chain: str) -> str:
    """Render a clearly labeled invoice."""
    return f"INVOICE\nChain: {chain}\nAddress: {address}\nAmount: {amount}\n"