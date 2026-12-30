# Case 12. Correcting an invoice on its original terms

## Findings

For invoices built under schema 36, a replacement for exactly the same funder, start date and end date uses the saved tax, retention and weekly cap. The operator can still correct the tax deliberately. A changed quantity uses the original delivery-day hourly rate. A different care period is a new bill.

The first bill for a period uses the terms on the delivery days. Each rate applies to the subtotal of the care it covers. Rounding once per percentage keeps the existing result when the period has a single rate. A change to a weekly limit does not restart the week. The new limit is compared with the minutes already funded for that client since Monday.

Before the first hourly change the original base rate applies. The ordinary funder and carer updates cannot change that base. A new hourly rate that would overlap a bill or pay run is refused, naming the invoice or pay period. The affected interval ends at the next scheduled change. A voided bill or run still protects its days.

## Figures

The baseline is Rotessa 0b0684a with the closed-period changes. Each line is a separate command test in tests/test_own_day_terms.py. Amounts are shown in currency units. The dates in the main examples are December 2026 and January 2027.

| Case | Expected by hand | Observed | Verdict | Line |
| --- | --- | --- | --- | --- |
| Tax | 10 hours × 16.00. December tax zero, January 14%. Correct “Home car” to “Home care” | 160.00, tax 0.00, January difference 0.00 | Accepted | 68 |
| Retention | December 0%, January 10%. 160.00 less 0.00 | 160.00, retained 0.00 | Accepted | 79 |
| Weekly cap | 600 minutes at 16.00/hour. Next month 300 minutes | 600 funded minutes, 160.00 | Accepted | 86 |
| All three | 160.00 withdrawn and 160.00 reissued | 0.00 difference. Another replacement after backdated contract edits still gives 160.00 | Accepted | 93 |
| Hours | 9 × 16.00 after a rise to 20.00 | 144.00. January change −16.00 | Accepted | 111 |
| Carer | 10 × the existing 15.00 fixture rate after a rise to 20.00 | Original and rerun both 150.00 | Accepted | 133 |
| 12a | 10 × 100.00 + 100.00 tax − 100.00 retention. Tax moves from 10% to 20% | Before and after 1,000.00, difference 0.00 | Accepted | 147 |
| 12b | 9 × 100.00 after a rise to 130.00 | 900.00 | Accepted | 166 |
| Manual tax | 160.00 + 14% = 182.40 | 182.40. Reason in display and audit. Next replacement also 182.40 | Accepted | 178 |
| First billing | Late December bill 160.00. January 5 × 16.00 + 11.20 − 8.00 | 160.00 and 83.20 | Accepted | 198 |
| Base edits | Both refused. Original hourly amounts 24.00 and 15.00 before first scheduled rates | Both refused, 24.00 billed and 15.00 payable | Accepted | 222 |
| Backdated rates | No change to previously billed or paid work | Both refused. Withdrawal did not remove the protection | Accepted | 242 |
| Upgrade | First known values 300 minutes, 10% retained, 14% tax. 5 × 24 + 16.80 − 12.00 | 124.80. Earlier history identified as unknown. Second upgrade applied nothing | Accepted | 259 |
| Two rate spans | 80.00 + (80.00 + 11.20 − 8.00) | Both versions 163.20 | Accepted | 310 |
| Midweek cap | 180 minutes already used. 300 − 180 leaves 120 | 300 funded, 180 unfunded, 80.00 | Accepted | 340 |
| Explicit zero tax | Remove 22.40 from 182.40 | 160.00, zero carried to next correction | Accepted | 372 |
| Future cap | 600 until February 1, then zero, then unlimited | 600, 0, unlimited | Accepted | 388 |
| Other periods and owners | Allow November change ending before December, and change for another funder | Both accepted. Original bill still 160.00 | Accepted | 406 |
| Restore and correct | 160 + 22.40 − 16 = 166.40. Then 144 + 20.16 − 14.40 = 149.76 | 166.40 and 149.76, January change −16.64 | Accepted | 415 |
| Same-day changes | Saved 160.00 remains. New care under zero cap costs 0.00 | 160.00 and 0.00 | Accepted | 450 |
| Original manual zero | Zero retained after the default changes to 20% | 0.00 tax, original reason preserved | Accepted | 470 |

## How to read or change terms

- Use `funder retention FUN-001 --percent 10 --from 2027-01-01`. Omitting the start date means today.
- Use `funder cap FUN-001 --from 2027-01-01 --funded-minutes 300`. The alternative `--unlimited` removes the limit. Zero is a limit of zero.
- Use `report contract-terms --as-of 2026-12-07` for a dated view or `funder terms timeline FUN-001` for changes.
- A default change such as `settings set tax.default_bp 1400` starts on the operator's day. To override it on one invoice, use `invoice build` with `--tax-bp` and optionally `--tax-reason`. The reason defaults to “manual tax override”. Omitting the rate preserves a replacement's saved rate, including zero. The invoice details and build audit retain the reason.
- The optional `--description` supplies the words printed beside the funded minutes. To correct delivered time, `visit correct` takes the visit identifier, `--minutes` and `--reason`. The visit must be completed. A live invoice or pay run blocks the change. The existing restriction on voiding a paid run still applies.
- The base hourly rates remain the original agreement. Use the existing `funder rate` and `carer rate` commands for dated changes.

## Migration and boundaries

Schema 36 records existing funder values and any configured default tax on the upgrade's local business day. The audit timestamp remains UTC. The boundary test uses January 1 at 00:01 with a +02:00 offset. Installation, migration and restore report missing pricing history. An existing stored total cannot establish the precise percentages or an unused weekly cap. No rate is inferred from a rounded amount.

An older invoice without saved terms can be read, but automatic replacement is refused. Establish the original agreement before withdrawing such an invoice. The implementation does not reconstruct legacy terms or infer replacement links for split or combined care periods. Payment due dates, interest, contractual minimums and uplifts keep their existing rules.

## Changes and related calculations

All paths below are relative to src/rotessa. Lines refer to this working copy.

| Path | Decision and reason |
| --- | --- |
| store/schema_v36.py:8,20,28,39 and store/migrations.py:141,209 | Added dated funder changes, default tax changes, invoice snapshots and the migration baseline |
| cli/commands/system.py:101–113,122,138,250,272 and store/settings.py:99–122 | Changed to record the operator's business day. Upgrades show known values' start dates and missing history |
| store/pricing.py:19,31,67,76,90,112,119,128,137,157 | Added schedule lookup, exact replacement match, snapshot storage and upgrade warnings |
| cli/commands/money.py:57–63,244–254,335,377 | Changed to preserve an omitted tax flag and an explicit zero as distinct inputs. Dispute responses include saved terms |
| domain/billing.py:32–108,124–129,160 | Changed to save the draft, terms and reason together. The description changes wording only |
| domain/funding.py:107–175,195–256,275–320 | Changed weekly allocation and tax and retention bases. The hourly rate still uses each delivery day |
| cli/commands/invoice_money.py:210,228,240 and cli/render/billing.py:59–60,108–115 | Changed invoice detail to show saved terms, replacement link, manual reason and missing history |
| cli/commands/funders.py:83–92,203,246,251,272,301 and domain/arrears.py:58,85,100 | Changed contract commands to date the two independent terms and record changes in the journal |
| cli/render/parties.py:30 and store/parties.py:112–120 | Changed funder listing to display the terms in force |
| domain/contract_terms.py:76, domain/cap_headroom.py:109, domain/contract_timeline.py:47,89 | Changed the dated contract report, cap headroom and timeline to use the agreement history |
| domain/funder_no_cap.py:44, domain/funder_no_terms.py:46, domain/roster.py:219, cli/commands/funder_no_cap.py:22, cli/commands/funder_no_terms.py:24 | Changed operational checks to use effective caps, including future and unlimited changes |
| store/parties.py:33,218 and store/carers.py:25 | Removed both base rates from ordinary updates. Agreed caps and retention require dated edits once work or history exists |
| store/rates.py:83–111,129 and domain/payroll.py:61,254–307 | Added the overlap check on scheduled rates. Kept delivery-day pay pricing. The pay run now reads and writes under one transaction |
| cli/commands/rota.py:116, cli/commands/visits.py:73 and domain/visits.py:263–302 | Added a reasoned correction of completed minutes, with invoice and pay-run checks and an audit entry |
| domain/floor_topup.py:75 and domain/uplift.py:56,67 | Left existing dated rate and term lookups in place. Neither applies a new default to a replacement invoice |
| domain/billing.py:229 | Left payment terms in place. They determine the due date. The earlier debt-age rule for replacements is unchanged |

The contract timeline and the as-of contract report both show agreement information. One shows each change and the other shows a single day. Both remain available.

## Existing tests

The tests below previously applied a later retention agreement to March care. For a percentage beginning in April, the correct March withholding is 0.00. The positive retention tests now explicitly date the agreement to March 2. The positive checks remain in place. The new independent test at tests/test_own_day_terms.py:388 covers the zero result before the first agreement.

| Path | Arithmetic or migration expectation |
| --- | --- |
| tests/test_invoice_retention_line.py:38 | 24.00 + 4.80 tax − 2.40 retention = 26.40. The printed invoice must still show the withholding |
| tests/test_retention.py:59 | 24.00 × 5% = 1.20 retained. Net 22.80 |
| tests/test_retention.py:102 | One agreement and one invoice retain 1.20 for the funder |
| tests/test_retention.py:152 | Filtering to the same funder retains the same 1.20 |
| tests/test_retention.py:180 | Shared held-invoice fixture. Each invoice holds 1.20. Tests at 197,207,216,225,267,277 check age bands, other funder, void and reconciliation. The other funder and withdrawn balance each hold zero |
| tests/test_retention.py:236 | One invoice contributes 1.20 to the ageing report |
| tests/test_retention.py:290,305 | The funder total and its CSV each cover the same 1.20 |
| tests/test_retention.py:323,340 | March and its CSV contain the same 1.20 |
| tests/test_closed_period.py:571 | A schema 34 database now applies exactly [35, 36]. The second migration still applies nothing. All prior void-day and amount checks remain |

## Files changed in part two

| Directory | Files |
| --- | --- |
| docs | own-day-terms.md |
| src/rotessa/cli/commands | funder_no_cap.py, funder_no_terms.py, funders.py, invoice_money.py, money.py, rota.py, system.py, visits.py |
| src/rotessa/cli/render | billing.py, parties.py |
| src/rotessa/domain | arrears.py, billing.py, cap_headroom.py, contract_terms.py, contract_timeline.py, funder_no_cap.py, funder_no_terms.py, funding.py, payroll.py, roster.py, visits.py |
| src/rotessa/store | carers.py, migrations.py, parties.py, pricing.py, rates.py, schema_v36.py, settings.py |
| tests | test_closed_period.py, test_invoice_retention_line.py, test_own_day_terms.py, test_retention.py |
