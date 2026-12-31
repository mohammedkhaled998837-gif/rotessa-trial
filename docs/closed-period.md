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

The database has no sent-period snapshot. These are event-date reports. Entering a previously missing March receipt in April corrects March under case 11d. A new April event leaves March unchanged. An archived statement remains the record of the exact data available when it was sent.

## Command cases

Baseline 0b0684a. The last column points into tests/test_closed_period.py. The command fixture calls the application entry point with isolated databases. CLI dates name business days. For boundary checks the clock includes the UTC offset.

| Case | Expected by hand | Observed | Verdict | Line |
| --- | --- | --- | --- | --- |
| 1 | 24.00 claim, 39.00 refused. Return 15.00 once. Two claims of 24.00 still due | Excess and repeat refused, 48.00 due | ok | 90 |
| 2 | 10.00 at April 1 midnight. March 0, April 10.00. 24.00 − 10.00 = 14.00 | 0, 10.00, next opening 14.00 | ok | 104 |
| 3 | Future issue, payment, credit, refund, write-off and visit refused. No extra care on invoiced dates | All refused, existing balances 19.00 and 24.00 | ok | 120 |
| 4 | 24 − 10 − 6 + 6 − 14 = 0. Balances 14, 8, 14, 0 | 14, 8, 14, 0. Gross 30 less 6 returned = 24 | ok | 166 |
| 5 | March 24 − 24 = 0. April refund +15, write-off −5 = 10 | March 0, April 10. Cash net −15 | ok | 187 |
| 6 | First funder stays at 24.00 with no rows for second funder | 28 report variants, invoice list and statement unchanged. Second balance 95.00 | ok | 237 |
| 7 | One 5.00 receipt on each Cairo clock-change day. 24 − 5 − 5 = 14.00 | Both repeats refused. Restored balance 14.00. Statement and 12 ledger months identical | ok | 274 |
| 8 | March 1,000 + 500 = 1,500. April −200 − 500 = −700. Close 800 | 1,500 carried forward, −700 change, 800 due | ok | 309 |
| 9 | 30 days at 8% × 30/365 on 1,000 and 800 gives 6.58 and 5.26. A 1,200 replacement carries 1,000 plus 200 new | 30 days, 6.58 and 5.26. Due April 8 and June 7 respectively on the two parts | ok | 338, 352 |
| 10 | 24.00 overdue by one day, then two, until payment | Present both mornings across a database check. Cleared on payment. Earlier close still 24.00 | ok | 392 |
| 11a | December 160.00. January −160 + 160 + 310 = 310.00. Total 470.00 | 160, 310, 470. December statement identical in JSON and CSV | ok | 429 |
| 11b | January 100 + 20 = 120. February −41 incl. −6.83 tax and −34.17 before tax | January 120 incl. 20, February −41 incl. −6.83, close 79. Next 79 credit reverses 13.17 tax | ok | 463 |
| 11c | Q4 and 2026 +160. Q1 and 2027 +310 − 41 = +269. Close 429 | Both pairs +160 and +269. Statement and debt close 429 | ok | 493 |
| 11d | 41 received March 31, typed April 8 after April 6 replacement. 160 − 41 = 119 | March receipts 41, April receipts 0. March and April close 119. Replacement refuses 120 | ok | 512 |

Case 1 uses a separate receipt because the public command rejects paying 39 on a 24 claim. Case 7 uses database backup and restore to a new path. Case 10 uses the overdue invoice list and chases. The quarter and year are exact report windows. The 8% and 20% figures are test inputs from the existing interest and tax examples. No contract defaults change.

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

| Reports | How to read them | Source under src/rotessa |
| --- | --- | --- |
| `billing-hours`, `unbilled-care` | Compare delivered and claimed minutes. A credit changes only money | store/billing_reports.py:23,84 |
| `margin`, `margin-per-hour` | First billing and pay accrual follow the care period. Pay withdrawals and reruns keep their posting dates | domain/money_figures.py:124, store/ledger.py:69 |
| `client-margin`, `client-margin-trend`, `client-hour-margin` | Client lines against the estimated pay for delivered care | store/billing_reports.py:122,137 |
| `funder-margin`, `funder-margin-trend`, `funder-hour-margin` | Contract totals against the estimated pay for delivered care | store/billing.py:352,374 |
| `client-billing`, `client-billing-trend`, `client-concentration` | Compare line amounts with billed minutes and client shares | store/billing_reports.py:84 |
| `funder-rate-trend`, `client-rate-trend`, `rate-drift`, `rate-ageing` | Billed amounts and hours or the rate they relate to. Rate ageing also has a carer view | store/billing_reports.py:137,147, domain/rate_ageing.py:95 |
| `billing-lag` | Group by care month and measure from period end to actual issue. A replacement adds a wait. A credit or withdrawal adjusts only money | domain/billing_lag.py:68, store/billing_reports.py:188 |
| `unfunded` including `--by-client` and `--by-month`, `unfunded-cost`, `unfunded-share` | Signed minutes beyond the cap, their estimated value and share of delivered care | store/billing_reports.py:39, domain/money_groups.py:212 |
| `carer-margin`, `task-margin`, `visit-value`, `rate-gap` | Estimates from visits and contract rates, already grouped by care dates. Visit value uses the booked duration of completed visits | domain/carer_margin.py:71, domain/task_margin.py:68, domain/visit_value.py:74, domain/rate_gap.py:77 |
| `pay-per-delivered-hour`, `unit-cost` | Pay movements against delivered minutes | domain/pay_per_delivered_hour.py:72, domain/unit_cost.py:70 |

The text heading and both levels of help identify the basis. CSV and JSON keep their column
and field names. Time in a text hours column uses hours and minutes. For example, -0.05 is
a reduction of five minutes.

The visit record holds the latest delivered minutes for the next invoice and pay run.
An edit before the first bill or run corrects that delivery. Once a covering bill or run
has been withdrawn, the comparison keeps the original minutes and posts the change on the
correction date. The audit entry records the before and after counts. Older entries use the
recorded UTC date when there is no local day. See domain/visits.py:263 and store/visits.py:308.

### Reports that keep event dates

- `invoice-lag` measures documents issued in the window. It has no revenue or hours column.
  `funder-dormant` also uses actual issue activity. See domain/invoice_lag.py:77 and domain/funder_dormant.py:57.
- Statements, invoice history, ageing, tax, invoice size, debt, cash, collection and funder
  concentration use the dated events in store/ledger.py:109. The first issue creates debt.
  A receipt affects balances on its bank date. A dispute reduces collectable debt only while open.
- Payroll owed uses the payout date. An unpaid 15.00 run paid on 30 April still appears on
  29 April. A future payout is refused. See domain/payroll.py:185.
- The compliance check is a current operational count, including drafts. It carries no income
  figure. See domain/compliance.py:110 and domain/money_reports.py:35.

### Cross-month examples

| Check | Expected and observed | Evidence |
| --- | --- | --- |
| March care, April issue and credit | 55 minutes delivered and billed in March. Statements close at 0.00 and 16.00. March pay 13.75, margin 8.25, hourly margin 9.00 | scripts/workday.py:174, tests/test_closed_period.py:731 |
| Year end | Care comparisons show November 160.00, December 0.00, January -160 + 160 + 310 = 310.00. Statements keep December's 160.00 | tests/test_closed_period.py:429 |
| Cap of 30 on 60 minutes, April withdrawal | March +30, April -30. At 24.00 per hour the value changes by +12.00 and -12.00 | tests/test_unfunded_report.py:55,111 and tests/test_closed_period.py:830 |
| 60 minutes corrected to 55 | March keeps 60. April records -5 delivered and -60 billed. May adds 55 billed. Net billing is 24 - 24 + 22 = 22.00 | tests/test_closed_period.py:850 |
| Invoice without a pricing record | March 24.00. April -24 + 22 = -2.00. Statement closes at 22.00 | tests/test_closed_period.py:916 |
| Rejected dispute | Before rejection 24 - 9 = 15.00. From 19 April the full 24.00 is collectible | tests/test_money_end_to_end.py:261 |
| Payment on 30 April | 15.00 on 29 April, zero on 30 April | tests/test_cli.py:231 |

## Report audit

Locations below refer to the original 0b0684a files under src/rotessa. The purpose of using original line numbers is to identify conditions that have since disappeared.

| Original location | Decision | Reason |
| --- | --- | --- |
| domain/statement.py:95–145, domain/invoice_history.py:75–126, store/ledger.py:28 | Changed | Same signed movements and dates. Opening includes everything earlier, even for a partial first month |
| store/billing_reports.py:30,52,71,104 | Changed | First bills follow the care period for minutes and rates. Withdrawals, credits and replacements count on their own dates |
| store/billing_reports.py:132,134,143,148 | Changed | Monthly tax uses dated credit notes. The difference between successive cumulative tax amounts preserves rounding across months |
| store/billing_reports.py:169,196 | Changed | Issue lag and invoice size retain the original issue. Corrections contribute signed money in their own windows |
| store/billing_reports.py:357,435 | Changed | Window and weekly totals include withdrawals and credits on their event days |
| store/billing.py:302,376,396 | Changed | Ageing uses dated payments, holds and corrections. Funder totals and monthly totals feed concentration, margin, shares and rates |
| store/payments.py:69,152,167,184 | Changed | Collection uses receipt dates. Days to pay and payment behaviour follow settlement. A refund in a later period leaves the original settlement in place |
| store/retention.py:17,34 | Changed | The held sum reverses on withdrawal. The earlier held balance survives |
| domain/money_figures.py:145, domain/money_views.py:75 | Changed | Margin and monthly cash use net billing. Pay cost and cash transfers use separate dated entries |
| domain/invoice_lag.py:75, domain/invoice_unreminded.py:60 | Changed | Only issued claims measure lag. A later payment or chase cannot change earlier unpaid work |
| store/instalments.py:87, store/disputes.py:105 | Changed | Due schedules use debt at the requested close. Disputes resolved later remain open at the earlier close |
| store/billing.py:208,264,278,330 | Left current credit total for live balances | Current invoice amount, allocation and dashboard include recorded reductions on exact replacements. Historical ageing reads dated entries |
| store/billing.py:132,416,453,470,489 | Left | Active duplicate guard, duplicate and overlapping period checks, issue before period close and due before issue are current validity checks |
| store/billing_reports.py:223,225,252,274,295,320,342,385,419 | Left | Gap, line total, price, minutes, paused client, contract end, overlap guard and total mismatches check currently valid documents |
| store/credits.py:115,153, store/write_offs.py:104,163, store/payments.py:277 | Left | Over-total and after-payment exception lists inspect live claims. They do not sum event revenue |
| store/instalments.py:132,169, store/reminders.py:90 | Left | Live schedule and reminder exceptions. Cancelled schedules are removed by the existing command |
| domain/invoice_no_due.py:20,53,61, domain/invoice_no_issue_date.py:19,51,60, domain/invoice_no_lines.py:20,52 | Left | Missing fields on active invoices are work queues |
| domain/money_groups.py:231 | Changed | Signed minutes beyond the cap feed the client, funder, monthly, value and coverage reports |
| domain/money_reports.py:41 | Left | The operational compliance check includes drafts and shows the current quantity beyond the cap |
| cli/render/billing.py:47,55,110 | Left current credits | Invoice detail shows the current document. Refunds, write-offs and net paid now appear separately |
| domain/payments.py:37,47,201, domain/refunds.py:73 | Command checks | State transitions and refund eligibility use current amounts. Late receipts can predate a known withdrawal |

Credit-over-total, credit-share, credit-trend, debt-movement and their renderers also have fields named credited_cents. They display calculated report values. The invoice running total is a different field.

Overlapping reports kept include invoice-lag and billing-lag, collection-rate and funder-collection, credits by month and credit-trend, write-offs by month and write-off-trend, pay-lag and pay-lag-trend, and the statement, invoice history and debt movement views of the same entries.

## Existing tests with changed figures

Each row identifies one test by the location of its changed assertion under tests/. The issue remains dated when a fixture sets the state to void without supplying a date. A missing date never creates a reversal.

| File and line | Previous expectation | Calculation and corrected expectation |
| --- | --- | --- |
| test_billing_hours.py:85 | 0 minutes | March 31 issue 120 minutes, no dated withdrawal, 120 |
| test_billing_lag.py:102 | Empty | March 31 to April 10 = 10 days. One issue of 240.00 |
| test_cash.py:332 | March 0 | March +24.00, April −24.00, sum 0 |
| test_cash.py:606 | No March revenue | March +24.00, April −24.00, sum 0 |
| test_cash.py:648 | March weeks 24.00 | Two March issues of 24.00 = 48.00. April −24.00 |
| test_client_billing.py:131 | Empty | One March client line for 240.00, no dated reversal |
| test_client_billing_trend.py:96 | Empty | February 28 issue of 200.00, no dated reversal |
| test_concentration.py:130 | 24.00 | 24.00 + 90.00 = 114.00 |
| test_dso.py:228 | March settlement | April 1 − March 9 = 23 days. March empty, one April settlement |
| test_dso.py:267 | March CSV settlement | Same 23 days, average and maximum in April |
| test_dso.py:343 | March 12.00 and 50% | March 0 / 24 = 0%. April collects 12.00 |
| test_dso.py:363 | March 100% | March 0 / 24 = 0%. September 1 collects 24.00 |
| test_dso.py:375 | Empty | March billed +24.00, April −24.00 |
| test_dso.py:400 | Funder CSV March 12.00 and 50% | April 1 receipt excluded. March 0 / 24 = 0% |
| test_dso.py:423 | Monthly rate March 50% | April 1 receipt excluded. March 0 / 24 = 0% |
| test_dso.py:449 | Monthly CSV March 12.00 and 50% | April 1 receipt excluded. March 0 / 24 = 0% |
| test_invoice_size.py:75 | Zero invoices, zero average | 240.00 / 1 = 240.00 |
| test_invoice_tax.py:105 | Empty | 200.00 + 40.00 = 240.00, no dated reversal |
| test_invoice_tax.py:151 | 54.00 from running credit alone | 60.00 until dated. With March 25 note, 60 − (33 / 330 × 60) = 54.00 |
| test_payment_behaviour.py:56 | March early | April 1 − April 8 = −7 days. March empty |
| test_payment_behaviour.py:71 | March late | April 18 − April 8 = +10 days. March empty |
| test_payment_behaviour.py:87 | March on time | April 8 − April 8 = 0. March empty |
| test_payment_behaviour.py:121 | CLI March early | April 1 is seven days early. March empty, April one early |
| test_statement.py:123 | Zero through April 1 | March +24.00 through April 1. April 20 −24.00 leaves 0 by April 30 |

## Additional checks and limits

- The migration fixture starts at schema 34 with two issued invoices of 160.00 each. Only one withdrawal matches the audit trail. December shows 320.00 and January −160.00, with the other withdrawal explicitly undated. A second migration changes nothing.
- The credit rounding example uses two notes of 0.02 against 120.00 including 20.00 tax. Cumulative tax reduction rounds from 0 to 0.01 in the second month. Reading only that month gives the same answer.
- A 24.00 invoice split in two still shows 12.00 scheduled at March close after full payment in April. An April hold of 5.00 against 24.00 leaves 19.00 collectible on April 30 after a May resolution.
- Payroll is a separate account. The existing first pay-period accrual uses the period start. A withdrawal and replacement use their posting dates. Paid amounts use paid_on. On one hour at the existing fixture rate, March cost is 15.00, April withdrawal −15.00, May rerun 15.00 and June paid 15.00. The unpaid columns in pay trends show signed changes. Pay-run-owed shows the balance at close.
- The overdue visit check reads the domain list on two mornings because that list has no direct command. Creation, completion and the database check use application commands. An unresolved visit remains present until completion.
- Exact matching does not infer links across split or merged care periods. An undated withdrawal needs evidence before it can enter a month's totals. A statement can carry a negative balance while ageing lists only debts due.

## Where to trace the amounts

The following locations refer to this revision under src/rotessa.

| Path | Check |
| --- | --- |
| store/schema_v6.py:22, store/schema_v35.py:7–19, store/migrations.py:137 | The old timestamp belongs to a pay line. Version 35 adds the invoice day and matches audit entries by action, entity and ID |
| store/records/_money.py:79–87, domain/payments.py:55,110–125,297 | Unknown withdrawal date, late bank receipt, overpayment guard and new void day |
| store/ledger.py:20,35,109,151,172,185,198,214 | Six signed events, shared date window, monthly and funder balances, carried reductions and historical debt |
| domain/statement.py:92–140, domain/invoice_history.py:62, cli/render/billing.py:236,284,323 | Running statement, invoice movements and notices in JSON, text and CSV |
| store/billing_reports.py:23,39,55,84,122,137,147,156,188,215,375,458 | Minutes, proportional tax rounding, client and funder amounts, issue counts and signed billing |
| store/billing.py:266,323,352,374, store/payments.py:56, domain/money_reports.py:80,207 | Current balances, ageing, signed revenue, settlement and funder breakdown |
| store/credits.py:60,73, store/refunds.py:72,126, store/write_offs.py:63,77, store/retention.py:12,27 | Dated notes, refunds, losses and retention |
| store/pay_lines.py:115,209, domain/money_figures.py:124 | Payroll owed at close and dated costs in margin |
| cli/commands/money_views.py:182,220,292,326, cli/commands/cash.py:220 | Funder scope, closing date, retention and monthly days to pay |
| domain/visits.py:140,228,235,341, domain/billing.py:214, domain/disputes.py:76,145, domain/payroll.py:186, domain/write_offs.py:53 | Future dates, invoiced care and overdue work |

## Files changed in the first part

The new files are this document, store/schema_v35.py and tests/test_closed_period.py. All other entries are edits.

| Directory | Files |
| --- | --- |
| docs | closed-period.md |
| src/rotessa/cli | context.py |
| src/rotessa/cli/commands | cash.py, invoice_money.py, money.py, money_views.py, pay_run_trend.py, system.py |
| src/rotessa/cli/render | billing.py, billing_lag.py, pay_hour_trend.py, pay_lag_trend.py, pay_run_trend.py |
| src/rotessa/domain | billing.py, billing_lag.py, carer_cost.py, cash.py, collection_reports.py, credit_share.py, credit_trend.py, debt_movement.py, disputes.py, funder_dormant.py, invoice_history.py, invoice_lag.py, invoice_unreminded.py, money_figures.py, money_groups.py, money_reports.py, money_views.py, pay_concentration.py, pay_hour_trend.py, pay_lag.py, pay_lag_trend.py, pay_mix.py, pay_per_delivered_hour.py, pay_rate_trend.py, pay_run_trend.py, payment_behaviour.py, payment_on_void_invoice.py, payments.py, payroll.py, statement.py, unit_cost.py, visits.py, write_offs.py |
| src/rotessa/store | billing.py, billing_reports.py, credits.py, disputes.py, instalments.py, ledger.py, migrations.py, pay_lines.py, payments.py, refunds.py, reminders.py, retention.py, schema_v35.py, write_offs.py |
| src/rotessa/store/records | _money.py |
| tests | test_billing_hours.py, test_billing_lag.py, test_cash.py, test_client_billing.py, test_client_billing_trend.py, test_closed_period.py, test_concentration.py, test_dso.py, test_invoice_size.py, test_invoice_tax.py, test_payment_behaviour.py, test_statement.py |

## Files changed for care comparisons and dated checks

Paths are relative to the project root. The five new tests are in test_closed_period.py.

| Directory | Files |
| --- | --- |
| Root | README.md |
| docs | closed-period.md, operations.md |
| scripts | workday.py |
| src/rotessa/cli | context.py, main.py |
| src/rotessa/cli/commands | common.py, reporting_money.py |
| src/rotessa/cli/render | base.py, billing_hours.py, billing_lag.py, carer_margin.py, client_billing.py, client_billing_trend.py, client_hour_margin.py, client_rate_trend.py, funder_hour_margin.py, funder_rate_trend.py, margin_per_hour.py, pay_per_delivered_hour.py, task_margin.py, unbilled_care.py |
| src/rotessa/domain | billing_hours.py, billing_lag.py, carer_margin.py, client_billing.py, client_billing_trend.py, client_concentration.py, client_margin.py, client_margin_trend.py, funder_margin.py, funder_margin_trend.py, margin_per_hour.py, money_figures.py, money_groups.py, money_views.py, pay_per_delivered_hour.py, rate_ageing.py, rate_gap.py, task_margin.py, unbilled_care.py, unfunded_share.py, unit_cost.py, visits.py |
| src/rotessa/store | billing.py, billing_reports.py, ledger.py, visits.py |
| tests | baseline_tests.json, test_cli.py, test_closed_period.py, test_invoice_line_no_description.py, test_invoice_no_due.py, test_invoice_no_issue_date.py, test_invoice_no_lines.py, test_invoice_zero_lines.py, test_money_end_to_end.py, test_timeline.py, test_unfunded_report.py |
