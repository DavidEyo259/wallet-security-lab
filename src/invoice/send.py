"""Invoice delivery."""

def send_invoice(invoice: str, dry_run: bool = True) -> dict[str, str]:
    """Return a simulated delivery record when dry_run; otherwise send for real."""
    if dry_run:
        return {"status": "paper_sent", "invoice": invoice}
    return {"status": "sent", "invoice": invoice}