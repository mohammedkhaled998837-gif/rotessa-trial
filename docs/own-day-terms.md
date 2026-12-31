# Correcting an invoice on its original terms

## Which terms a correction uses

For invoices built under schema 36, a replacement for exactly the same funder, start date and end date uses the saved tax, retention and weekly cap. The operator can still correct the tax deliberately. A changed quantity uses the original delivery-day hourly rate. A different care period is a new bill.

The first bill for a period uses the terms on the delivery days. Each rate applies to the subtotal of the care it covers. Rounding once per percentage keeps the existing result when the period has a single rate. A change to a weekly limit does not restart the week. The new limit is compared with the minutes already funded for that client since Monday.

Before the first hourly change the original base rate applies. The ordinary funder and carer updates cannot change that base. A new hourly rate that would overlap a bill or pay run is refused, naming the invoice or pay period. The affected interval ends at the next scheduled change. A voided bill or run still protects its days.

New invoices group each client's visits by hourly rate and separate funded from unfunded minutes.
Multiply funded minutes by the rate and divide by 60. Round once per line to the nearest cent,
with a half cent rounded up. Unfunded minutes cost zero. A week runs Monday through Sunday.
Live invoices, including drafts for later dates, keep their funded minutes. The pricing
notice names the other invoices when a shared week leaves minutes unfunded.
Previously issued lines retain their original daily rounding and presentation.

## How to read or change terms

- Use `funder retention FUN-001 --percent 10 --from 2027-01-01`. Omitting the start date means today.
- Use `funder cap FUN-001 --from 2027-01-01 --funded-minutes 300`. The alternative `--unlimited` removes the limit. Zero is a limit of zero.
- Use `report contract-terms --as-of 2026-12-07` for a dated view or `funder terms timeline FUN-001` for changes.
- A default change such as `settings set tax.default_bp 1400` starts on the operator's day. To override it on one invoice, use `invoice build` with `--tax-bp` and optionally `--tax-reason`. The reason defaults to “manual tax override”. Omitting the rate preserves a replacement's saved rate, including zero. The invoice details and build audit retain the reason.
- The optional `--description` supplies the words printed beside the funded minutes. To correct delivered time, `visit correct` takes the visit identifier, `--minutes` and `--reason`. The visit must be completed. A live invoice or an unpaid run blocks the change. A paid run stays intact. The next run ending on or after the correction day includes the difference as a separate line, dated on the correction day and priced at the original delivery rate.
- The base hourly rates remain the original agreement. Use the existing `funder rate` and `carer rate` commands for dated changes.

## Migration and boundaries

Schema 36 records existing funder values and any configured default tax on the upgrade's local business day. The audit timestamp remains UTC. Installation, migration and restore report missing pricing history. An existing stored total cannot establish the precise percentages or an unused weekly cap. No rate is inferred from a rounded amount.

An older invoice without saved terms can be read, but automatic replacement is refused. Establish the original agreement before withdrawing such an invoice. The implementation does not reconstruct legacy terms or infer replacement links for split or combined care periods. Payment due dates, interest, contractual minimums and uplifts keep their existing rules.
