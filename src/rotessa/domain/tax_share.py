"""The tax that comes off with a credit note.

The arithmetic lives here rather than beside the invoice builder because the reports need it too,
and a report that imports the builder closes a circle: the builder reads the store, and the store
reads the reports.
"""

from __future__ import annotations

from rotessa.money import round_half_away


def tax_after_credits(*, basis_cents: int, tax_cents: int, credited_cents: int) -> int:
    """The tax still standing once credit notes have reduced an invoice.

    A credit note is raised on the gross amount, because that is what the funder
    was asked for. The tax inside it has to come off with it, in the same
    proportion, or a fully credited invoice still reports a tax liability it no
    longer has. The share is rounded once, the same way every other money figure
    in the tool is.

    The basis is the invoice before retention: its subtotal plus its tax. A
    retention is money the funder holds back and pays later, not a discount, so
    it does not change the tax the invoice charged, and sharing the tax on the
    net total would quietly make a credited invoice give back more tax than it
    ever charged.
    """
    if tax_cents <= 0 or credited_cents <= 0:
        return tax_cents
    if credited_cents >= basis_cents:
        return 0
    return tax_cents - round_half_away(tax_cents * credited_cents, basis_cents)
