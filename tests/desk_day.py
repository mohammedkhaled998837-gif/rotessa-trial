"""The initial operator instant for the test desk."""

import os

STAMP = "2026-03-02T09:00:00Z"


def after_care() -> None:
    """Advance the seeded desk past its dated March invoices and later receipts."""
    os.environ["ROTESSA_NOW"] = "2026-12-31T09:00:00Z"
