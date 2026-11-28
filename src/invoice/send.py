"""Invoice delivery."""

def send_invoice(invoice: str, dry_run: bool = True) -> dict[str, str]:
    """Return a simulated delivery record; live delivery is disabled."""
    return {"status": "paper_sent", "invoice": invoice}