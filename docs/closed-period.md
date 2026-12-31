# Closed periods and corrections

## Reading the figures

Use the day of the event for statements, tax, debt, cash and collections. [Care comparisons](#reports-by-month-of-care) use the care period for the first bill. The CLI includes both dates entered. The query starts at the first day and stops before midnight following the last day. All arithmetic below uses integer cents internally.

| Event | Business day | Effect on debt | Effect on billed revenue |
| --- | --- | --- | --- |
| Issue | invoice issued_on | + amount | + amount |
| Void | invoice voided_on | − original amount | − original amount |
| Credit note | note issued_on | − amount | − amount |
| Payment | received_on | − amount | 0 |
| Refund | refunded_on | + amount | 0 |
| Write-off | written_off_on | − amount | 0 |

The statement shows gross issues and withdrawals separately. Debt movement shows issues less voids, with credits in their own column. Cash and revenue reports subtract both withdrawals and credits from issues. Cash received is gross and cash net deducts refunds. Line revenue excludes tax. An invoice-level credit without a unique client appears once under "Unallocated". Issue counts and issue delays use new issues only.

A void with no recorded day leaves the dated issue in place. Schema 35 uses the UTC date from the matching invoice.void audit entry. It never substitutes a service date, an issue date or a last update. The migration output, invoice and funder statement identify the invoice and say "day of void not recorded". An undated balance of credits alone supplies no date for a tax adjustment.

Ageing takes the balance at the requested close, excluding amounts held in disputes still open then. A replacement is matched by funder and identical care period after a dated withdrawal. The surviving principal keeps the original due date. An increase gets the replacement due date. A payment on the old version counts once, including a receipt entered later with a bank date before the void. The payment remains in the original invoice's history.

The database has no sent-period snapshot. These are event-date reports. Entering a previously missing March receipt in April corrects March, because the money arrived in March. A new April event leaves March unchanged. An archived statement remains the record of the exact data available when it was sent.

## Reports by month of care

An invoice for March first issued on 1 April goes beside March's work in the reports below.
The statement closes March at zero. At 24.00 per hour, 55 minutes cost 22.00.
The 1 April issue and 2 April credit of 6.00 leave 16.00 due at the April close.
The credit reduces April revenue by 6.00 and changes no minutes.

Invoice and pay periods use their first day. A period spanning two months is kept together.
An original invoice has one set of totals for its entire period. Use separate monthly periods
when monthly detail is needed. A void reverses the original on the withdrawal day.
A replacement counts on its own issue day, even if its care period is unchanged.
The pricing record identifies the replaced invoice. For older records the same funder and
exact period must have an earlier dated withdrawal. An unknown withdrawal date stays unknown.

| Reports | How to read them |
| --- | --- |
| `billing-hours`, `unbilled-care` | Compare delivered and claimed minutes. A credit changes only money |
| `margin`, `margin-per-hour` | First billing and pay accrual follow the care period. Pay withdrawals and reruns keep their posting dates |
| `client-margin`, `client-margin-trend`, `client-hour-margin` | Client lines against the estimated pay for delivered care |
| `funder-margin`, `funder-margin-trend`, `funder-hour-margin` | Contract totals against the estimated pay for delivered care |
| `client-billing`, `client-billing-trend`, `client-concentration` | Compare line amounts with billed minutes and client shares |
| `funder-rate-trend`, `client-rate-trend`, `rate-drift`, `rate-ageing` | Billed amounts and hours or the rate they relate to. Rate ageing also has a carer view |
| `billing-lag` | Group by care month and measure from period end to actual issue. A replacement adds a wait. A credit or withdrawal adjusts only money |
| `unfunded` including `--by-client` and `--by-month`, `unfunded-cost`, `unfunded-share` | Signed minutes beyond the cap, their estimated value and share of delivered care |
| `carer-margin`, `task-margin`, `visit-value`, `rate-gap` | Estimates from visits and contract rates, already grouped by care dates. Visit value uses the booked duration of completed visits |
| `pay-per-delivered-hour`, `unit-cost` | Pay movements against delivered minutes |

The text heading and both levels of help identify the basis. CSV and JSON keep their column
and field names. Time in a text hours column uses hours and minutes. For example, -0:05 is
a reduction of five minutes.

The visit record holds the latest delivered minutes for the next invoice and pay run.
An edit before the first bill or run corrects that delivery. Once a covering bill or run
has been withdrawn, or the carer has been paid, the comparison keeps the original minutes and posts the change on the
correction date. The audit entry records the before and after counts. Older entries use the
recorded UTC date when there is no local day.

### Reports that keep event dates

- `invoice-lag` measures documents issued in the window. It has no revenue or hours column.
  `funder-dormant` also uses actual issue activity.
- Statements, invoice history, ageing, tax, invoice size, debt, cash, collection and funder
  concentration use the dated events. The first issue creates debt.
  A receipt affects balances on its bank date. A dispute reduces collectable debt only while open.
- Payroll owed uses the payout date. An unpaid 15.00 run paid on 30 April still appears on
  29 April. A future payout is refused.
- The compliance check is a current operational count, including drafts. It carries no income
  figure.
