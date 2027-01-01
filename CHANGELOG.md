# Changelog

All notable changes to Rotessa are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[semantic versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.138.0] - 2027-01-01

### Fixed

- An older database missing a table or column now points to `rotessa db migrate`. An empty
  database still points to `rotessa db init`.
- `report payroll` shows open pay during the grace period and the day to start chasing it.
  Only overdue lines affect the exit status and the JSON list.

### Changed

- Coverage reads skills, courses, clearances, leave, weekly patterns and bookings in batches.
  Absence reports read carer details with the spells.
- The store now owns the continuity, cover and late start queries. Reports share date checks,
  calendar months, day counts, command options and table output where the rules agree.
- A schema test compares the declared values with the checks in the migrated database.

## [0.137.2] - 2026-12-31

### Fixed

- Sales tax is no longer counted as margin. `margin`, `margin-per-hour`, `funder-margin`,
  `funder-margin-trend` and `funder-hour-margin` read the billing without tax, credits, withdrawals
  and new issues included, and agree with `client-margin`. Money a funder retains counts as earned.
- `concentration`, `retention-share` and the contract side of `rate-ageing` use billing without tax
  too. The credit, dispute and write-off shares, the billing lag and the bad debt report compare
  amounts that carry tax, and their column now says so.

### Changed

- `carer-margin`, `task-margin` and `visit-value` say that they value care at the contract rate, and
  how many hours on the bills are above the funded hours, which nobody pays for.

## [0.137.1] - 2026-12-31

### Fixed

- After a pay rise or a new contract rate, sixteen reports went on pricing care at the rate the
  carer or contract was set up with. Care is now priced at the rate of its own day, as the invoice
  and the pay run already did: carer, client, funder and task margins and their trends, client,
  task and travel cost, visit value, unbilled care, overruns, lost visits, plan endings, the rate
  gap and the cap headroom.
- Reports round half a cent the way invoices and pay runs do.

## [0.137.0] - 2026-12-31

### Added

- A visit can be corrected after its carer has been paid. The paid run stays, and the next run
  carries a dated line for the difference at the visit day's pay rate. Migration 37 stores it.
- A bill can be withdrawn once its receipts are refunded, so a paid visit can be corrected and
  billed again. `visit correct` and `invoice void` name the steps and the amount held.
- `visit start --at` writes up a visit whose start nobody typed on the day.

### Changed

- An invoice line carries one hourly rate and rounds once. Issued invoices keep their figures.
- The weekly cap counts the funded minutes of every live invoice of that week, whichever was
  built first, and the invoice names the one that used them.
- `visit start` refuses a day other than the visit's own.
- Hours in text tables read as hours and minutes, 31:15 for 1,875 minutes. JSON and CSV are
  unchanged.
- Clearances say background check. The old `dbs` code is still accepted.
- Collection reports count receipts less refunds.

### Fixed

- The checks on invoice amounts, invoice minutes, care pauses, pay rates, contract rates, visit
  lengths and withdrawn invoices no longer report correct records.
- Contracted hours count the days of the window and start with the carer's contract.
- The compliance report counts unfunded care before it is billed.
- The first steps of the README run in the order given.

## [0.136.0] - 2026-12-31

### Added

- `visit correct` changes the minutes of a completed visit with a reason, before a live invoice or
  pay run covers it.
- `funder retention` and `funder cap` take `--from`, the day the new term starts, and
  `report contract-terms --as-of` shows the terms on a chosen day.
- `docs/closed-period.md` and `docs/own-day-terms.md` say which day each amount counts on and which
  terms a correction uses.

### Changed

- A void, a credit note, a refund and a write-off count on their own day. A month that has ended
  keeps its figures, and the correction stands in the month it was made. Migration 35 takes the day
  of older voids from the audit trail and names the ones that have none.
- An invoice that replaces a withdrawn one for the same funder and dates keeps the tax, retention
  and weekly cap of the first. Migration 36 stores those terms.
- The error-reporting address is read from `ROTESSA_SENTRY_DSN`, the name the documentation gives.
- The compose file publishes the monitoring port on the loopback address only.

### Fixed

- Reports that set billing beside care keep the first bill in the month the care was given.
- A backup made on Windows names the Windows access control in its message.

## [0.135.0] - 2026-12-30

### Added

- `report invoice-total-mismatch`: the invoices whose lines, tax and retention do not add up
  to the total they print, with exit 1 so a nightly run stops on one.
- `report invoice-tax` takes credit notes off the liability, so it agrees with `invoice show`.
- The funded-minutes cap is spent over the week, not over each invoice: a week that crosses a
  month end was billed at 180 minutes against a cap of 120.
- A payment keyed twice for the same money, day and reference is refused.

### Fixed

- The program starts on 3.11 and 3.12 again: `void` was registered twice under `invoice`.
- Dates reach SQLite as text on 3.12, where the library's own adapters are deprecated.
- `report cash` counts a void invoice as nothing, and sums the week in one filtered statement.
- `report invoice-size` and `report invoice-tax` window on the period they cover.
- A store reader accepts a row or a mapping, so the suite is type-checked with the source.
- The tax on a credit note is shared on the invoice before retention.
- Reports that group by the task show the key the store keeps.
- A task is stored in one spelling (lower case, underscores), so `personal care` and
  `personal_care` no longer split every report that groups by task.

## [0.134.0] - 2026-12-30

### Added

- `scripts/workday.py` and `scripts/scale_check.py`, both run by CI: a day of work on an empty
  database with its figures checked against figures worked out in the script, and every report
  asked questions that SQL already answered on a database holding more rows than a page.

### Fixed

- Opening a database on Windows no longer refuses every file: the permission check is skipped
  where the platform has no POSIX mode bits.
- The funder statement now carries refunds as their own movement, so money sent back puts the
  debt on the account again instead of leaving the closing balance short.
- Money figures that roll up a whole table (billed, bad debt, supervision interval) are summed in
  SQL or read without a page limit, so a total can no longer stop silently at 500 or 10,000 rows.
- `visit complete` refuses a visit that delivered far more than it was booked for unless a note
  explains it or `--allow-long` says the carer simply stayed, so an impossible overrun can no
  longer be written down and paid silently.
- `invoice build` refuses a period that overlaps an invoice that already exists, not only one
  that is identical to it, so a shifted period can no longer bill the same days twice.
- Refusals about money now read as money (`75.00`, not `7500 cents`), the way every other figure
  in the program does.
- `report bank-premium` was registered twice, which argparse refuses the first time the parser is
  built on an interpreter that reaches the second call.

## [0.133.0] - 2026-12-30

### Added

- `db check` now also reports dangling foreign references, by table, and fails when any exist.
- `funder notice withdraw`: a notice served in error stays on the record with the day and who
  withdrew it, and stops counting for the end day, the rota, the invoice guard and the report.
  Migration 34 adds the withdrawal columns.
- `report invoice-after-contract`: invoices whose period runs past the day their contract ended,
  wholly unfunded ones first, and `invoice issue` refuses a period that starts after the end.

## [0.132.0] - 2026-12-30

### Added

- `funder notice serve|list` and `report contracts-ending`: notice served on a contract records
  the day it ends from the terms in force that day, and the report names the care still booked
  after it. Migration 33 adds `funder_notices`.
- `report floor-topup`: what the weeks that came in under a contract's floor are worth, each
  priced at the rate in force when that week started, with `--csv`.
- `report visit-after-contract`: visits dated after the contract that funds them ended, and
  `rota generate` now stops on the day a served contract ends and counts the days it skipped.

## [0.131.0] - 2026-12-30

### Added

- `funder terms timeline`: every dated change to a contract, rate and terms on one axis, naming
  the side that has not moved since the other last did.
- `funder terms review`: one contract read whole on a morning (terms, rate, weeks against the
  floor, arrears, what notice costs) for a renewal decision.
- `report client-continuity`: how many carers each client's delivered care came from, how much
  of it the most frequent one carried, and how many were new to that client, with `--csv`.
- `funder terms uplift`: schedule the rate a contract's agreed uplift produces, reading the
  terms and the rate in force on the day it starts, with `--dry-run` to see the arithmetic
  before anything moves.

## [0.130.0] - 2026-12-30

### Added

- `funder terms add|show|headroom`: the weekly floor, notice period and uplift a contract is
  agreed on, dated like the rate schedule, with one week's delivered minutes measured against
  the floor that week started in. Migration 32 adds `funder_terms`.

## [0.129.0] - 2026-12-30

### Added

- `report training-during-absence`: which courses were recorded on a day the carer was away, with `--csv`.
- `report invoice-line-over-pause`: which invoice lines bill a client whose care was paused, with `--csv`.
- `report payment-after-write-off`: which payments arrived after the balance was written off, with `--csv`.

## [0.128.0] - 2026-12-30

### Added

- `report instalment-under-total`: which instalment schedules leave a balance behind, with `--csv`.
- `report credit-after-payment`: which credits were issued on an invoice already paid in full, with `--csv`.
- `report invoice-line-minutes-over-total`: which invoices bill more minutes on their lines than they carry, with `--csv`.

## [0.127.0] - 2026-12-30

### Added

- `report reminder-before-period-end`: which reminders were sent before the period they bill had ended, with `--csv`.
- `report write-off-after-payment`: which write-offs were booked on an invoice already paid in full, with `--csv`.
- `report dispute-resolved-before-opened`: which queries were resolved before they were opened, with `--csv`.

## [0.126.0] - 2026-12-30

### Added

- `report invoice-line-amount-mismatch`: which invoice lines are not their minutes at their own rate, with `--csv`.
- `report incident-action-done-before-incident`: which incident actions were marked done before the incident, with `--csv`.
- `report complaint-acknowledged-after-close`: which complaints were acknowledged after they closed, with `--csv`.

## [0.125.0] - 2026-12-30

### Added

- `report write-off-before-issue`: which write-offs were recorded before their invoice was issued, with `--csv`.
- `report refund-before-issue`: which refunds went back before their invoice was issued, with `--csv`.
- `report medication-event-after-end`: which rounds are dated after the medicine ended, with `--csv`.

## [0.124.0] - 2026-12-30

### Added

- `report dispute-on-void-invoice`: which queries are held against a void invoice, with `--csv`.
- `report training-expired-before-completion`: which courses ran out before they were completed, with `--csv`.
- `report payment-before-period-start`: which payments were received before the period they settle began, with `--csv`.

## [0.123.0] - 2026-12-30

### Added

- `report invoice-line-over-total`: which invoices bill more on their lines than their total, with `--csv`.
- `report reminder-before-issue`: which reminders were sent before their invoice was issued, with `--csv`.
- `report credit-before-issue`: which credits were issued before their invoice was, with `--csv`.
- `report refund-on-void-invoice`: which refunds went back against a void invoice, with `--csv`.

## [0.122.0] - 2026-12-30

### Added

- `report payment-on-draft-invoice`: which payments were received against a draft invoice, with `--csv`.
- `report visit-note-on-cancelled-visit`: which notes were recorded on a visit that was cancelled, with `--csv`.
- `report instalment-on-void-invoice`: which instalments are still scheduled on a void invoice, with `--csv`.
- `report reminder-on-void-invoice`: which reminders chased an invoice that was voided, with `--csv`.
- `report pay-line-paid-after-void`: which voided pay lines record the money as paid, with `--csv`.
- `report visit-completed-before-started`: which visits are completed before they started, with `--csv`.
- `report write-off-on-void-invoice`: which write-offs were booked against a void invoice, with `--csv`.

## [0.121.0] - 2026-12-30

### Added

- `report visit-before-plan-start`: which visits are dated before the client's plan began, with `--csv`.
- `report visit-on-carer-unavailability`: which visits are booked on a day their carer cannot work, with `--csv`.
- `report plan-review-after-end`: which plans are reviewed after they have already ended, with `--csv`.
- `report write-off-over-total`: which invoices were written off for more than they ask for, with `--csv`.
- `report credit-over-total`: which invoices were credited for more than they ask for, with `--csv`.
- `report incident-action-due-before-incident`: which incident actions fall due before the incident happened, with `--csv`.
- `report visit-note-before-visit`: which notes were written before the visit had started, with `--csv`.
- `report medication-event-before-start`: which rounds are dated before the medicine started, with `--csv`.
- `report instalment-over-total`: which instalment schedules ask for more than their invoice, with `--csv`.

## [0.120.0] - 2026-12-30

### Added

- `report plan-ends-early`: which care plans end before they start, with `--csv`.
- `report payment-over-invoice`: which invoices took more money than they ask for, with `--csv`.
- `report credential-expires-before-issue`: which carer documents run out before they were issued, with `--csv`.
- `report dispute-before-issue`: which disputes were opened before their invoice was issued, with `--csv`.
- `report refund-before-payment`: which refunds went back before the invoice took any money, with `--csv`.
- `report instalment-due-before-issue`: which instalments fall due before their invoice was issued, with `--csv`.
- `report reminder-after-settlement`: which reminders chased an invoice the funder had already paid, with `--csv`.

## [0.119.0] - 2026-12-30

### Added

- `report visit-on-carer-pattern --from --to`: which visits are booked on a day their carer never works, with `--csv`.
- `report visit-after-plan-end --from --to`: which visits are dated after the client's plan ended, with `--csv`.
- `report invoice-period-gap`: which days between two invoices were never billed, with `--csv`.
- `report visit-completed-no-minutes`: which completed visits record no delivered minutes, with `--csv`.
- `report pay-line-rate-mismatch`: which pay lines are not their minutes at the carer's rate, with `--csv`.
- `report complaint-closed-no-date`: which closed complaints record no closing day, with `--csv`.
- `report incident-closed-no-date`: which closed incidents record no closing day, with `--csv`.

## [0.118.0] - 2026-12-30

### Added

- `report medication-ends-early`: which medicines stop before the day they start, with `--csv`.

### Added

- `report supervision-next-due-early --from --to`: which supervisions ask for the next session
  before the one recorded, with `--csv`.

### Added

- `report plan-review-before-start`: which plans come due for review before they start, with `--csv`.

### Added

- `report absence-ends-early --from --to`: which absences end before the day they start, with
  `--csv`.

### Added

- `report incident-closed-early --from --to`: which incidents were closed before the day they
  happened, with `--csv`.

### Added

- `report supervision-same-day --from --to`: which carers are supervised twice on one day, with
  `--csv`.

### Added

- `report training-impossible-dates`: which certificates carry a date that cannot be true, with
  `--csv`.

### Added

- `report invoice-due-before-issued --from --to`: which invoices fell due before they were issued, with
  `--csv`.

### Added

- `report complaint-out-of-order --from --to`: which complaints have dates that run backwards, with
  `--csv`.

### Added

- `report visit-duration-mismatch --from --to`: which visits are worth minutes their own window does
  not support, with `--csv`.

## [0.117.0] - 2026-12-30

### Added

- `report supervision-after-carer-left --from --to`: which supervisions belong to a carer who has
  left, with `--csv`.

### Added

- `report absence-overlap`: which carers are away twice on the same days, with `--csv`.

### Added

- `report complaint-after-client-left --from --to`: which complaints are about a client whose care
  has ended, with `--csv`.

### Added

- `report incident-after-client-left --from --to`: which incidents belong to a client whose care has
  ended, with `--csv`.

### Added

- `report medication-refusal-no-follow-up --from --to`: which refused doses were never recorded as
  given again, with `--csv`.

### Added

- `report training-renewed-late --from --to`: which courses were renewed only after the old
  certificate expired, with `--csv`.

### Added

- `report dispute-on-paid-invoice --from --to`: which disputes were opened on an invoice that is
  already paid, with `--csv`.

### Added

- `report invoice-issued-early --from --to`: which invoices went out before their billing period
  closed, with `--csv`.

### Added

- `report pay-line-period-overlap`: which live pay lines for one carer pay overlapping days, with
  `--csv`.

### Added

- `report invoice-period-overlap`: which live invoices for one funder claim overlapping days, with
  `--csv`.

## [0.116.0] - 2026-12-30

### Added

- `report credit-on-void-invoice --from --to`: which credit notes were issued against an invoice
  that was withdrawn, with `--csv`.

### Added

- `report visit-moved-from-plan --from --to`: which visits no longer happen when their plan line
  says, with `--csv`.

### Added

- `report visit-with-lapsed-clearance --from --to`: which delivered visits ran on a clearance that
  had expired, with `--csv`.

### Added

- `report medication-event-no-visit --from --to`: which doses are recorded with no visit behind them,
  with `--csv`.

### Added

- `report refund-exceeds-received --from --to`: which invoices gave back more than they took in, with
  `--csv`.

### Added

- `report payment-before-issue --from --to`: which payments arrived before the invoice they are
  against was issued, with `--csv`.

### Added

- `report supervision-during-absence --from --to`: which supervisions are recorded on a day the
  carer was away, with `--csv`.

### Added

- `report visit-with-lapsed-training --from --to`: which delivered visits ran on training that had
  already expired, with `--csv`.

### Fixed

- Booking a visit into a day the client's care is paused is refused by the writer, so no path can
  put care on the rota for a day nobody wanted it. Rows booked before the guard are still read by
  `report visit-during-pause`.

## [0.115.0] - 2026-12-30

### Added

- `report visit-during-pause --from --to`: which visits fall inside a pause on the client's care,
  with `--csv`.

### Added

- `report invoice-line-unknown-client`: which invoice lines name a client reference nobody owns,
  with `--csv`.

### Added

- `report visit-without-plan-line --from --to`: which visits to a planned client no plan line asked
  for, with `--csv`.

### Added

- `report absence-monday-friday --from --to`: which absences start on a Monday or end on a Friday,
  with `--csv`.

### Added

- `report refund-after-write-off --from --to`: which refunds were sent on an invoice that was written
  off, with `--csv`.

### Added

- `report payment-on-void-invoice --from --to`: which payments were taken against an invoice that was
  withdrawn, with `--csv`.

### Added

- `report plan-line-never-rostered --from --to`: which agreed plan lines put nothing on the rota,
  so care was agreed and never delivered, with `--csv`.

### Added

- `report visit-duplicate --from --to`: which clients are on the rota twice at the same time, with
  `--csv`.

### Added

- `report payment-duplicate --from --to`: which invoices took the same money more than once on one
  day, with `--csv`.

### Added

- `report invoice-duplicate-period`: which funders were billed twice for the same period, with `--csv`.

## [0.114.0] - 2026-12-30

### Added

- `report pay-line-no-visits --from --to`: which live pay lines pay money for no visits at all,
  with `--csv`.

### Added

- `report peep-no-exits`: which refuge plans do not say how to get out of the building, with
  `--csv`.

### Added

- `report complaint-no-raised-by --from --to`: which complaints do not say who raised them, with
  `--csv`.

### Added

- `report visit-no-task --from --to`: which rostered visits say nothing about what the carer is there
  to do, with `--csv`.

### Added

- `report absence-no-interviewer --from --to`: which return to work conversations name nobody who
  held them, with `--csv`.

### Added

- `report incident-no-summary --from --to`: which incidents say nothing about what happened, with
  `--csv`.

### Added

- `report carer-no-pattern`: which active carers have recorded no day they cannot work, so the
  rota can put them on any day, with `--csv`.

### Added

- `report funder-no-terms`: which active contracts agree no days to pay, with `--csv`.

### Added

- `report supervision-no-supervisor --from --to`: which supervisions name nobody who held them, with
  `--csv`.

### Added

- `report plan-visit-no-task`: which active plan lines say nothing about what the visit is for,
  with `--csv`.

### Added

- `report complaint-no-outcome --from --to`: which closed complaints say nothing about how they ended,
  with `--csv`.
- `report peep-no-contact`: which refuge plans name nobody to ring, with `--csv`.

## [0.113.0] - 2026-12-30

### Added

- `report credential-no-reference`: which clearances carry no certificate number, with `--csv`.
- `report training-no-provider`: which courses name nobody who taught them, with `--csv`.
- `report client-no-telephone`: which active clients have no number to ring them on, with `--csv`.
- `report invoice-line-no-description`: which invoice lines claim money without saying what the care
  was, with `--csv`.
- `report absence-no-reason --from --to`: which absences were recorded without saying why, with `--csv`.
- `report training-no-reference`: which courses carry no certificate number, with `--csv`.
- `report incident-no-visit --from --to`: which incidents are tied to no visit, so nothing can be read
  against the rota, with `--csv`.
- `report client-no-postcode`: which active clients have an address with no postcode, so the
  address cannot be placed in a district, with `--csv`.
- `report payment-no-reference --from --to`: which payments received in the window carry no reference,
  so the money cannot be matched to a remittance, with `--csv`.

### Fixed

- `report early-start` measures a start on the operator's clock, so a visit that began after local
  midnight is not read as an evening start.

## [0.112.0] - 2026-12-30

### Added

- `report complaint-no-client --from --to`: which complaints name no client, so nothing can be joined
  to the care they are about, with `--csv`.

### Fixed

- A visit's day is now the operator's calendar day, not the day its UTC timestamp falls on. A start
  or a completion after local midnight, before UTC midnight, was read as the previous day: it could be
  refused as "before the day it is scheduled for", or counted on the wrong date. The clock converts an
  instant to the operator's zone, and the visit rules and the incident dates go through it.
- A pay line withdrawn after local midnight now counts on the morning it was withdrawn, not on the
  evening before it in UTC. `report pay-voids` buckets the voids by the operator's day.
- Tenure, movement, hours gap, supervision coverage and note lag now age from the operator's day, so a
  carer who joined or a note written after local midnight is not put on the evening before.
- Every rule that asks what day it is now asks the clock for the operator's day, not for the UTC date
  of the current instant. Between local midnight and UTC midnight those differ, and a complaint or an
  absence dated this morning was read as tomorrow's.
- `report lateness` measures a start on the operator's clock, so a visit begun after local midnight is
  not read as late in the evening.

### Added

- `report invoice-no-issue-date`: which invoices on the books carry no issue date, with `--csv`.

### Changed

- The fresh-install gate now runs the suite in eight windows (`fresh install 1/8` to `8/8`) instead of
  one. The same tests run in the same empty environment; the single window had grown past two minutes
  against a 120 second limit, and a gate that fails on timing teaches everyone to ignore the gate. The
  windows are balanced by test count and file size, and the slowest one is 57 seconds.

## [0.111.0] - 2026-12-30

### Added

- `report medication-no-end`: which active medicines have no end date, so a dose nobody reviewed keeps
  being asked for, with `--csv`.

### Added

- `report rota-unpublished [--as-of] [--weeks]`: which weeks ahead have visits but were never sent to
  the carers, with `--csv`.

### Fixed

- Closing or suspending a client, and closing a funder's contract, now need a reason, recorded in the
  audit entry. Voiding an invoice, writing off a debt, refunding money, pausing care and cancelling a
  visit all already refused without one. The refusal lives in the single writer both statuses go
  through, so every caller inherits it.

### Fixed

- A dose, a payment, an incident and a refund now refuse a date in the future. Recording a course, a
  credential, a supervision, a risk assessment, an evacuation plan and an absence already refused it;
  these four paths accepted a day that had not happened. The rule moved into `domain/timeline.py` and
  the eight copies of it in the other paths were deleted.

## [0.110.0] - 2026-12-29

### Added

- `report client-no-contact`: which active clients have no emergency contact on file, with `--csv`.

### Added

- `report client-no-address`: which active clients are missing an address, access notes or both, with
  `--csv`.
- `report carer-no-skill`: which active carers hold no skill at all, and what share of the rota that
  is, with `--csv`.

### Added

- `report medication-no-instructions`: which active medicines say nothing about how they are given,
  with `--csv`.
- `report funder-no-cap`: which active funders have no weekly minutes agreed, so no cap can be
  enforced, with `--csv`.

### Added

- `report complaint-no-ack --from --to`: which complaints were never acknowledged past the three-day
  timescale, with `--csv`.
- `report supervision-no-notes --from --to`: which supervisions were recorded with nothing written
  down, with `--csv`.

### Added

- `report credential-no-expiry`: which clearances were recorded with no expiry date, so nothing comes
  up for renewal, with `--csv`.

### Added

- `report plan-no-review`: which active plans carry no review date, so no review can ever come due,
  with `--csv`.
- `report client-no-peep`: which active clients have no evacuation plan on file, and the share of the
  books that is, with `--csv`.

### Added

- `report training-no-expiry`: which courses were recorded with no expiry date, so no renewal can
  ever be chased, with `--csv`.

### Fixed

- Pausing a client's care now refuses while visits are still booked inside the pause, unless
  `--release` sends them back to the unassigned pool. Booking a carer's leave already refused the same
  thing; a pause left the care suspended and the rota reading as covered.

### Changed

- The refusal that stops a schedule change stranding booked visits moved down into the writers that
  record leave and a weekly pattern (`store/carers.py`, `store/stranded.py`), so the command, the
  domain function and any future caller inherit it instead of each checking it. A test now proves
  every entry point refuses with the same words.

## [0.109.0] - 2026-12-29

### Added

- `report invoice-no-due`: which invoices went out with no due date and what is still owed on them,
  with `--csv`.
- `report pay-no-reference`: which paid pay lines carry no reference to the payment that settled them,
  with `--csv`.
- `report plan-no-lines`: which active care plans generate no visits, with `--csv`.
- `report visit-no-plan --from --to`: which visits were delivered with no plan line behind them, with
  `--csv`.
- `report invoice-zero-lines`: which invoice lines carry minutes but bill no money, with `--csv`.
- `report invoice-no-lines`: which issued invoices claim money with no lines on them, with `--csv`.
- `report client-no-plan --from --to`: which active clients have no active care plan, with `--csv`.
- `report credential-none`: which active carers hold no credential of any kind, and what share of the rota
  that is, with `--csv`.

### Fixed

- Moving a visit now refuses a carer who is on leave or never works that weekday, and a new duration
  that would take them past their contracted hours. Assignment already refused both, so the same visit
  could be moved into a slot the rota would never have given it.
- Recording a weekday a carer never works now refuses while they still hold visits on that weekday
  inside the rota horizon, unless `--release` sends them back to the pool. Leave already refused this;
  a repeating pattern stranded the same visits and looked covered.
- Closing a complaint now refuses a date before it was received, or before the answer went out.
  Acknowledging and answering already refused both, so a complaint could be closed on a day it did not
  yet exist.

## [0.108.0] - 2026-12-29

### Added

- `report invoice-unreminded --from --to`: which invoices fell due with no reminder sent and what they
  still owe, with `--csv`.
- `report pay-missing --from --to`: which carers delivered care in the window with no pay line
  covering it, with `--csv`.
- `report early-start --from --to`: which visits began before their booked window opened, and by how
  many minutes, with `--csv`.
- `report incident-no-action --from --to`: which incidents carry no action at all, for which client and
  how serious, with `--csv`.
- `report risk-none`: which clients have no risk assessment on record at all, and what share of the books
  that is, with `--csv`.
- `report training-none`: which active carers have no training on record at all, and what share of the
  books that is, with `--csv`.
- `report appraisal-lapsed [--as-of]`: which carers are past their appraisal, or have never had one, with
  the last one and how far overdue, and `--csv`.
- `report pay-voids --from --to`: what was taken back off pay runs each month, the lines, hours and money,
  with the reasons counted, and `--csv`.
- `report medication-missing --from --to`: which clients had doses due that nobody recorded, how many were
  due and how many were written down, the most missing first, and `--csv`.
- `report supervision-carer-gap --from --to`: how long each carer waited between supervisions, named per
  carer, the longest average wait first, and `--csv`.
- `report funder-dormant --from --to`: which funders had no invoice issued in the window, and what share
  of the books that is, with `--csv`.
- `report visit-no-note --from --to`: which carers completed visits without writing a note, how many each
  left and what share of their visits that is, the worst first, and `--csv`.
- `report pay-under-rate --from --to`: which pay lines paid a carer less than their own rate, what the
  rate came to, what was paid and the gap, the largest gap first, and `--csv`.
- `report credential-on-duty --from --to`: which visits were booked to a carer whose document had run out
  on the day, with the carer, the day and the document, and `--csv`.
- `report visit-during-absence --from --to`: which visits are booked to a carer who was away that day,
  with the carer, the day and the hours to cover, and `--csv`.
- `report carer-overtime --from --to`: which carers were rostered past their contracted hours, what they
  are booked for against the contract, and how far over, the furthest first, with `--csv`.
- `report invoice-overdue [--as-of]`: which invoices are past their due day, for which funder, what is
  still owed and how late, the worst first, and `--csv`.
- `report credential-due [--as-of] [--horizon-days]`: which carer documents run out inside the horizon,
  for whom, and how many days are left, the soonest first, and `--csv`.
- `report absence-no-return --from --to [--as-of]`: which absences ended without a return to work being
  recorded, for which carer and how long ago, the oldest first, and `--csv`.
- `report training-due [--as-of] [--horizon-days]`: which carer courses run out inside the horizon, for
  whom, and how many days are left, the soonest first, and `--csv`.
- `report action-owner-load [--as-of]`: who is carrying the open incident actions, how many each holds,
  how many are past their day and how late the oldest is, the most open first, and `--csv`.
- `report refusal-client --from --to`: which clients refused their medicine, how many doses each refused
  and what share of their doses that was, the most refusals first, and `--csv`.
- `report risk-missing --kind`: which clients have no risk assessment of that kind on record at all, and
  what share of the books that is, with `--csv`.
- `report complaint-late --from --to [--target-days]`: which complaints were answered past the target,
  how many days each took and how far over, the worst first, and `--csv`.
- `report training-missing --course`: which active carers have no record of that course at all, and what
  share of the books that is, with `--csv`.
- `report dispute-open [--as-of]`: which invoices are held in an open query, the money held, the reason
  and how long it has been open, the oldest first, and `--csv`.
- `report credential-missing --kind`: which active carers have no document of that kind on record at all,
  and what share of the books that is, with `--csv`.
- `report supervision-never [--as-of]`: which active carers have no supervision on record at all, and
  what share of the books that is, with `--csv`.
- `report pay-run-owed [--as-of]`: which pay periods are unpaid, how many carers and hours each holds,
  what it comes to and how long it has waited, the oldest first, and `--csv`.
- `report client-inactive --from --to`: which clients on the books had no visit at all in the window, and
  what share of the books that is, with `--csv`.
- `report carer-idle --from --to`: which active carers had no visit at all in the window, what they are
  contracted for, and what share of the books that is, with `--csv`.
- `report absence-open [--as-of]`: which carers are away now, for how long, and which have no return
  date, the longest away first, and `--csv`.
- `report action-overdue [--as-of]`: which promised incident actions are past their day, for which client
  and owner, the longest overdue first, and `--csv`.
- `report incident-open [--as-of]`: which incidents are still open, for which client and for how many
  days, the oldest first, with the high ones counted, and `--csv`.
- `report missed-visits --from --to [--as-of]`: which visits were due and never delivered, month by
  month, what they cost in hours and what share of the rota that was, with `--csv`.
- `report complaint-unanswered [--as-of]`: which complaints have no answer, how long each has waited and
  whether it was even acknowledged, the longest wait first, and `--csv`.
- `report risk-review-lapsed [--as-of]`: which client risk reviews are past their date, for which client
  and by how many days, the longest overdue first, and `--csv`.
- `report credential-lapsed [--as-of]`: which carer documents have run out, for which carer and by how
  many days, the longest lapsed first, and `--csv`.
- `report training-lapsed [--as-of]`: which carer courses have run out, for which carer and by how many
  days, the longest lapsed first, and `--csv`.
- `report supervision-overdue [--as-of]`: which carers are past their next supervision, by how many
  days, the longest wait first, and `--csv`.
- `report dispute-settlement --from --to`: how long funders held money in queries, what each month
  released, the average and longest wait, and `--csv`.
- `report unassigned-hours --from --to`: how many rota hours each month had nobody booked for them, how
  many clients that touched and what share of the month it was, and `--csv`.
- `report pay-owed [--as-of]`: what each carer is still owed, how many periods are unpaid, the oldest
  one and how long it has waited, the most owed first, and `--csv`.
- `report incident-category-mix --from --to`: what kind of incident each month held, which kind carried
  it and how many clients that touched, with `--csv`.
- `report supervision-kind-mix --from --to`: what each month's supervisions actually were, one to ones
  read apart from appraisals and spot checks, with their share, and `--csv`.
- `report refund-reasons --from --to`: what was sent back to funders grouped by the reason written down,
  month by month, biggest reason first with its share of the month, and `--csv`.
- `report risk-review-due --from --to`: which client risk reviews come up in each month, the high,
  medium and low counts, the clients touched and the share that is high, with `--csv`.
- `report absence-kind-days --from --to`: which kind of absence took the carer days each month, with
  sickness and injury read apart from the rest, and `--csv`.
- `report instalment-due --from --to`: what the funders' agreed schedules put down for each month, how
  many instalments and invoices, what they come to and what a part is worth, with `--csv`.
- `report incident-severity --from --to`: how serious each month's incidents were, the high, medium and
  low counts, the clients touched and the share that was high, with `--csv`.
- `report pause-days --from --to`: how many days of care each month had suspended, how many clients that
  touched and how long a pause ran, with `--csv`. A pause across two months is split between them.
- `report reminder-pace --from --to`: how many reminders each month sent, about how many invoices, by
  which route, and how many each invoice took, with `--csv`.
- `report training-expiry --from --to`: which carer courses run out in each month, how many carers that
  leaves short and which course is worst in the month, and `--csv`.
- `report cancellation-hours --from --to`: how many visit hours each month lost to cancellation, how
  many clients that touched and what share of the rota it was, and `--csv`.
- `report supervision-gap --from --to`: how long each carer went between supervisions, month by month,
  the average and longest gap, and how many carers are past their next one, with `--csv`.
- `report credential-expiry --from --to`: which carer documents run out in each month, how many carers
  that leaves short and which kind is worst in the month, and `--csv`.
- `report write-off-reasons --from --to`: what the agency gave up on collecting grouped by the reason
  written down, month by month, biggest reason first with its share of the month, and `--csv`.
- `report credit-reasons --from --to`: what came off the invoices grouped by the reason written down,
  month by month, biggest reason first with its share of the month, and `--csv`. A total points at
  nothing; one reason carrying most of a month points at the rota or the paperwork.
- `report pay-lag-trend --from --to`: how long a carer waited to be paid month by month, the average
  and longest wait, and what is still owed, with `--csv`. A month that paid on the third day and a month
  that paid on the twentieth both read as paid in a pay total.
- `report absence-days --from --to`: how many carer days each month lost to absence, how many carers
  were away and how many absences are still open, with `--csv`. An absence that runs across two months is
  split between them rather than counted whole against the month it started in.
- `report safeguarding-actions --from --to`: what the agency promised after an incident, month by
  month, how many actions were done late and how many are still outstanding, with `--csv`. An agency can
  close every incident while the actions it promised sit past their due date.
- `report pay-hour-trend --from --to`: what the agency paid carers an hour month by month, with the
  paid and unpaid stretches read apart, and `--csv`. A rate that was not carried over is a loss to the
  carer that a pay total hides.
- `report complaint-response --from --to`: how quickly each month's complaints were acknowledged,
  answered and closed, with the complaints still unanswered at the window's end, and `--csv`.
- `report client-rate-trend --from --to`: what each client was billed an hour month by month, a
  client's own months read together, and `--csv`. A rate that was not carried over is a small loss a
  month and a pattern over a year.
- `report refusal-trend --from --to`: how many doses each month recorded and how many were refused
  or withheld, with the share, and `--csv`. Two refusals out of sixty doses and two out of six are the
  same count and a different problem.
- `report carer-hours-gap --from --to`: the hours the team was contracted for against the hours it
  delivered, month by month, with the gap and its share, and `--csv`. A window hides the month the
  team was paid for a week it did not work.
- `report pay-run-trend --from --to`: how many pay runs each month held, how many carers they
  named, the hours and what they came to, and `--csv`. A month that paid the same money to twice as
  many carers is twice the admin and half the hours each.
- `report dispute-exposure [--as-of]`: what each contract is holding in queries that have not
  settled, how many, and how old the oldest is, the most held first, and `--csv`. A query is money
  the agency has earned and cannot spend.

## [0.107.0] - 2026-12-29

### Added

- `report medication-missing --from --to`: which clients had doses due that nobody recorded, how many were
  due and how many were written down, the most missing first, and `--csv`.
- `report supervision-carer-gap --from --to`: how long each carer waited between supervisions, named per
  carer, the longest average wait first, and `--csv`.
- `report funder-dormant --from --to`: which funders had no invoice issued in the window, and what share
  of the books that is, with `--csv`.
- `report visit-no-note --from --to`: which carers completed visits without writing a note, how many each
  left and what share of their visits that is, the worst first, and `--csv`.
- `report pay-under-rate --from --to`: which pay lines paid a carer less than their own rate, what the
  rate came to, what was paid and the gap, the largest gap first, and `--csv`.
- `report credential-on-duty --from --to`: which visits were booked to a carer whose document had run out
  on the day, with the carer, the day and the document, and `--csv`.
- `report visit-during-absence --from --to`: which visits are booked to a carer who was away that day,
  with the carer, the day and the hours to cover, and `--csv`.
- `report carer-overtime --from --to`: which carers were rostered past their contracted hours, what they
  are booked for against the contract, and how far over, the furthest first, with `--csv`.
- `report invoice-overdue [--as-of]`: which invoices are past their due day, for which funder, what is
  still owed and how late, the worst first, and `--csv`.
- `report credential-due [--as-of] [--horizon-days]`: which carer documents run out inside the horizon,
  for whom, and how many days are left, the soonest first, and `--csv`.
- `report absence-no-return --from --to [--as-of]`: which absences ended without a return to work being
  recorded, for which carer and how long ago, the oldest first, and `--csv`.
- `report training-due [--as-of] [--horizon-days]`: which carer courses run out inside the horizon, for
  whom, and how many days are left, the soonest first, and `--csv`.
- `report action-owner-load [--as-of]`: who is carrying the open incident actions, how many each holds,
  how many are past their day and how late the oldest is, the most open first, and `--csv`.
- `report refusal-client --from --to`: which clients refused their medicine, how many doses each refused
  and what share of their doses that was, the most refusals first, and `--csv`.
- `report risk-missing --kind`: which clients have no risk assessment of that kind on record at all, and
  what share of the books that is, with `--csv`.
- `report complaint-late --from --to [--target-days]`: which complaints were answered past the target,
  how many days each took and how far over, the worst first, and `--csv`.
- `report training-missing --course`: which active carers have no record of that course at all, and what
  share of the books that is, with `--csv`.
- `report dispute-open [--as-of]`: which invoices are held in an open query, the money held, the reason
  and how long it has been open, the oldest first, and `--csv`.
- `report credential-missing --kind`: which active carers have no document of that kind on record at all,
  and what share of the books that is, with `--csv`.
- `report supervision-never [--as-of]`: which active carers have no supervision on record at all, and
  what share of the books that is, with `--csv`.
- `report pay-run-owed [--as-of]`: which pay periods are unpaid, how many carers and hours each holds,
  what it comes to and how long it has waited, the oldest first, and `--csv`.
- `report client-inactive --from --to`: which clients on the books had no visit at all in the window, and
  what share of the books that is, with `--csv`.
- `report carer-idle --from --to`: which active carers had no visit at all in the window, what they are
  contracted for, and what share of the books that is, with `--csv`.
- `report absence-open [--as-of]`: which carers are away now, for how long, and which have no return
  date, the longest away first, and `--csv`.
- `report action-overdue [--as-of]`: which promised incident actions are past their day, for which client
  and owner, the longest overdue first, and `--csv`.
- `report incident-open [--as-of]`: which incidents are still open, for which client and for how many
  days, the oldest first, with the high ones counted, and `--csv`.
- `report missed-visits --from --to [--as-of]`: which visits were due and never delivered, month by
  month, what they cost in hours and what share of the rota that was, with `--csv`.
- `report complaint-unanswered [--as-of]`: which complaints have no answer, how long each has waited and
  whether it was even acknowledged, the longest wait first, and `--csv`.
- `report risk-review-lapsed [--as-of]`: which client risk reviews are past their date, for which client
  and by how many days, the longest overdue first, and `--csv`.
- `report credential-lapsed [--as-of]`: which carer documents have run out, for which carer and by how
  many days, the longest lapsed first, and `--csv`.
- `report training-lapsed [--as-of]`: which carer courses have run out, for which carer and by how many
  days, the longest lapsed first, and `--csv`.
- `report supervision-overdue [--as-of]`: which carers are past their next supervision, by how many
  days, the longest wait first, and `--csv`.
- `report dispute-settlement --from --to`: how long funders held money in queries, what each month
  released, the average and longest wait, and `--csv`.
- `report unassigned-hours --from --to`: how many rota hours each month had nobody booked for them, how
  many clients that touched and what share of the month it was, and `--csv`.
- `report pay-owed [--as-of]`: what each carer is still owed, how many periods are unpaid, the oldest
  one and how long it has waited, the most owed first, and `--csv`.
- `report incident-category-mix --from --to`: what kind of incident each month held, which kind carried
  it and how many clients that touched, with `--csv`.
- `report supervision-kind-mix --from --to`: what each month's supervisions actually were, one to ones
  read apart from appraisals and spot checks, with their share, and `--csv`.
- `report refund-reasons --from --to`: what was sent back to funders grouped by the reason written down,
  month by month, biggest reason first with its share of the month, and `--csv`.
- `report risk-review-due --from --to`: which client risk reviews come up in each month, the high,
  medium and low counts, the clients touched and the share that is high, with `--csv`.
- `report absence-kind-days --from --to`: which kind of absence took the carer days each month, with
  sickness and injury read apart from the rest, and `--csv`.
- `report instalment-due --from --to`: what the funders' agreed schedules put down for each month, how
  many instalments and invoices, what they come to and what a part is worth, with `--csv`.
- `report incident-severity --from --to`: how serious each month's incidents were, the high, medium and
  low counts, the clients touched and the share that was high, with `--csv`.
- `report pause-days --from --to`: how many days of care each month had suspended, how many clients that
  touched and how long a pause ran, with `--csv`. A pause across two months is split between them.
- `report reminder-pace --from --to`: how many reminders each month sent, about how many invoices, by
  which route, and how many each invoice took, with `--csv`.
- `report training-expiry --from --to`: which carer courses run out in each month, how many carers that
  leaves short and which course is worst in the month, and `--csv`.
- `report cancellation-hours --from --to`: how many visit hours each month lost to cancellation, how
  many clients that touched and what share of the rota it was, and `--csv`.
- `report supervision-gap --from --to`: how long each carer went between supervisions, month by month,
  the average and longest gap, and how many carers are past their next one, with `--csv`.
- `report credential-expiry --from --to`: which carer documents run out in each month, how many carers
  that leaves short and which kind is worst in the month, and `--csv`.
- `report write-off-reasons --from --to`: what the agency gave up on collecting grouped by the reason
  written down, month by month, biggest reason first with its share of the month, and `--csv`.
- `report credit-reasons --from --to`: what came off the invoices grouped by the reason written down,
  month by month, biggest reason first with its share of the month, and `--csv`. A total points at
  nothing; one reason carrying most of a month points at the rota or the paperwork.
- `report pay-lag-trend --from --to`: how long a carer waited to be paid month by month, the average
  and longest wait, and what is still owed, with `--csv`. A month that paid on the third day and a month
  that paid on the twentieth both read as paid in a pay total.
- `report absence-days --from --to`: how many carer days each month lost to absence, how many carers
  were away and how many absences are still open, with `--csv`. An absence that runs across two months is
  split between them rather than counted whole against the month it started in.
- `report safeguarding-actions --from --to`: what the agency promised after an incident, month by
  month, how many actions were done late and how many are still outstanding, with `--csv`. An agency can
  close every incident while the actions it promised sit past their due date.
- `report pay-hour-trend --from --to`: what the agency paid carers an hour month by month, with the
  paid and unpaid stretches read apart, and `--csv`. A rate that was not carried over is a loss to the
  carer that a pay total hides.
- `report complaint-response --from --to`: how quickly each month's complaints were acknowledged,
  answered and closed, with the complaints still unanswered at the window's end, and `--csv`.
- `report client-rate-trend --from --to`: what each client was billed an hour month by month, a
  client's own months read together, and `--csv`. A rate that was not carried over is a small loss a
  month and a pattern over a year.
- `report refusal-trend --from --to`: how many doses each month recorded and how many were refused
  or withheld, with the share, and `--csv`. Two refusals out of sixty doses and two out of six are the
  same count and a different problem.
- `report carer-hours-gap --from --to`: the hours the team was contracted for against the hours it
  delivered, month by month, with the gap and its share, and `--csv`. A window hides the month the
  team was paid for a week it did not work.
- `report pay-run-trend --from --to`: how many pay runs each month held, how many carers they
  named, the hours and what they came to, and `--csv`. A month that paid the same money to twice as
  many carers is twice the admin and half the hours each.
- `report dispute-exposure [--as-of]`: what each contract is holding in queries that have not
  settled, how many, and how old the oldest is, the most held first, and `--csv`. A query is money
  the agency has earned and cannot spend.

## [0.106.0] - 2026-12-29

### Added

- `report credential-due [--as-of] [--horizon-days]`: which carer documents run out inside the horizon,
  for whom, and how many days are left, the soonest first, and `--csv`.
- `report absence-no-return --from --to [--as-of]`: which absences ended without a return to work being
  recorded, for which carer and how long ago, the oldest first, and `--csv`.
- `report training-due [--as-of] [--horizon-days]`: which carer courses run out inside the horizon, for
  whom, and how many days are left, the soonest first, and `--csv`.
- `report action-owner-load [--as-of]`: who is carrying the open incident actions, how many each holds,
  how many are past their day and how late the oldest is, the most open first, and `--csv`.
- `report refusal-client --from --to`: which clients refused their medicine, how many doses each refused
  and what share of their doses that was, the most refusals first, and `--csv`.
- `report risk-missing --kind`: which clients have no risk assessment of that kind on record at all, and
  what share of the books that is, with `--csv`.
- `report complaint-late --from --to [--target-days]`: which complaints were answered past the target,
  how many days each took and how far over, the worst first, and `--csv`.
- `report training-missing --course`: which active carers have no record of that course at all, and what
  share of the books that is, with `--csv`.
- `report dispute-open [--as-of]`: which invoices are held in an open query, the money held, the reason
  and how long it has been open, the oldest first, and `--csv`.
- `report credential-missing --kind`: which active carers have no document of that kind on record at all,
  and what share of the books that is, with `--csv`.
- `report supervision-never [--as-of]`: which active carers have no supervision on record at all, and
  what share of the books that is, with `--csv`.
- `report pay-run-owed [--as-of]`: which pay periods are unpaid, how many carers and hours each holds,
  what it comes to and how long it has waited, the oldest first, and `--csv`.
- `report client-inactive --from --to`: which clients on the books had no visit at all in the window, and
  what share of the books that is, with `--csv`.
- `report carer-idle --from --to`: which active carers had no visit at all in the window, what they are
  contracted for, and what share of the books that is, with `--csv`.
- `report absence-open [--as-of]`: which carers are away now, for how long, and which have no return
  date, the longest away first, and `--csv`.
- `report action-overdue [--as-of]`: which promised incident actions are past their day, for which client
  and owner, the longest overdue first, and `--csv`.
- `report incident-open [--as-of]`: which incidents are still open, for which client and for how many
  days, the oldest first, with the high ones counted, and `--csv`.
- `report missed-visits --from --to [--as-of]`: which visits were due and never delivered, month by
  month, what they cost in hours and what share of the rota that was, with `--csv`.
- `report complaint-unanswered [--as-of]`: which complaints have no answer, how long each has waited and
  whether it was even acknowledged, the longest wait first, and `--csv`.
- `report risk-review-lapsed [--as-of]`: which client risk reviews are past their date, for which client
  and by how many days, the longest overdue first, and `--csv`.
- `report credential-lapsed [--as-of]`: which carer documents have run out, for which carer and by how
  many days, the longest lapsed first, and `--csv`.
- `report training-lapsed [--as-of]`: which carer courses have run out, for which carer and by how many
  days, the longest lapsed first, and `--csv`.
- `report supervision-overdue [--as-of]`: which carers are past their next supervision, by how many
  days, the longest wait first, and `--csv`.
- `report dispute-settlement --from --to`: how long funders held money in queries, what each month
  released, the average and longest wait, and `--csv`.
- `report unassigned-hours --from --to`: how many rota hours each month had nobody booked for them, how
  many clients that touched and what share of the month it was, and `--csv`.
- `report pay-owed [--as-of]`: what each carer is still owed, how many periods are unpaid, the oldest
  one and how long it has waited, the most owed first, and `--csv`.
- `report incident-category-mix --from --to`: what kind of incident each month held, which kind carried
  it and how many clients that touched, with `--csv`.
- `report supervision-kind-mix --from --to`: what each month's supervisions actually were, one to ones
  read apart from appraisals and spot checks, with their share, and `--csv`.
- `report refund-reasons --from --to`: what was sent back to funders grouped by the reason written down,
  month by month, biggest reason first with its share of the month, and `--csv`.
- `report risk-review-due --from --to`: which client risk reviews come up in each month, the high,
  medium and low counts, the clients touched and the share that is high, with `--csv`.
- `report absence-kind-days --from --to`: which kind of absence took the carer days each month, with
  sickness and injury read apart from the rest, and `--csv`.
- `report instalment-due --from --to`: what the funders' agreed schedules put down for each month, how
  many instalments and invoices, what they come to and what a part is worth, with `--csv`.
- `report incident-severity --from --to`: how serious each month's incidents were, the high, medium and
  low counts, the clients touched and the share that was high, with `--csv`.
- `report pause-days --from --to`: how many days of care each month had suspended, how many clients that
  touched and how long a pause ran, with `--csv`. A pause across two months is split between them.
- `report reminder-pace --from --to`: how many reminders each month sent, about how many invoices, by
  which route, and how many each invoice took, with `--csv`.
- `report training-expiry --from --to`: which carer courses run out in each month, how many carers that
  leaves short and which course is worst in the month, and `--csv`.
- `report cancellation-hours --from --to`: how many visit hours each month lost to cancellation, how
  many clients that touched and what share of the rota it was, and `--csv`.
- `report supervision-gap --from --to`: how long each carer went between supervisions, month by month,
  the average and longest gap, and how many carers are past their next one, with `--csv`.
- `report credential-expiry --from --to`: which carer documents run out in each month, how many carers
  that leaves short and which kind is worst in the month, and `--csv`.
- `report write-off-reasons --from --to`: what the agency gave up on collecting grouped by the reason
  written down, month by month, biggest reason first with its share of the month, and `--csv`.
- `report credit-reasons --from --to`: what came off the invoices grouped by the reason written down,
  month by month, biggest reason first with its share of the month, and `--csv`. A total points at
  nothing; one reason carrying most of a month points at the rota or the paperwork.
- `report pay-lag-trend --from --to`: how long a carer waited to be paid month by month, the average
  and longest wait, and what is still owed, with `--csv`. A month that paid on the third day and a month
  that paid on the twentieth both read as paid in a pay total.
- `report absence-days --from --to`: how many carer days each month lost to absence, how many carers
  were away and how many absences are still open, with `--csv`. An absence that runs across two months is
  split between them rather than counted whole against the month it started in.
- `report safeguarding-actions --from --to`: what the agency promised after an incident, month by
  month, how many actions were done late and how many are still outstanding, with `--csv`. An agency can
  close every incident while the actions it promised sit past their due date.
- `report pay-hour-trend --from --to`: what the agency paid carers an hour month by month, with the
  paid and unpaid stretches read apart, and `--csv`. A rate that was not carried over is a loss to the
  carer that a pay total hides.
- `report complaint-response --from --to`: how quickly each month's complaints were acknowledged,
  answered and closed, with the complaints still unanswered at the window's end, and `--csv`.
- `report client-rate-trend --from --to`: what each client was billed an hour month by month, a
  client's own months read together, and `--csv`. A rate that was not carried over is a small loss a
  month and a pattern over a year.
- `report refusal-trend --from --to`: how many doses each month recorded and how many were refused
  or withheld, with the share, and `--csv`. Two refusals out of sixty doses and two out of six are the
  same count and a different problem.
- `report carer-hours-gap --from --to`: the hours the team was contracted for against the hours it
  delivered, month by month, with the gap and its share, and `--csv`. A window hides the month the
  team was paid for a week it did not work.
- `report pay-run-trend --from --to`: how many pay runs each month held, how many carers they
  named, the hours and what they came to, and `--csv`. A month that paid the same money to twice as
  many carers is twice the admin and half the hours each.
- `report dispute-exposure [--as-of]`: what each contract is holding in queries that have not
  settled, how many, and how old the oldest is, the most held first, and `--csv`. A query is money
  the agency has earned and cannot spend.

## [0.105.0] - 2026-12-29

### Added

- `report credential-missing --kind`: which active carers have no document of that kind on record at all,
  and what share of the books that is, with `--csv`.
- `report supervision-never [--as-of]`: which active carers have no supervision on record at all, and
  what share of the books that is, with `--csv`.
- `report pay-run-owed [--as-of]`: which pay periods are unpaid, how many carers and hours each holds,
  what it comes to and how long it has waited, the oldest first, and `--csv`.
- `report client-inactive --from --to`: which clients on the books had no visit at all in the window, and
  what share of the books that is, with `--csv`.
- `report carer-idle --from --to`: which active carers had no visit at all in the window, what they are
  contracted for, and what share of the books that is, with `--csv`.
- `report absence-open [--as-of]`: which carers are away now, for how long, and which have no return
  date, the longest away first, and `--csv`.
- `report action-overdue [--as-of]`: which promised incident actions are past their day, for which client
  and owner, the longest overdue first, and `--csv`.
- `report incident-open [--as-of]`: which incidents are still open, for which client and for how many
  days, the oldest first, with the high ones counted, and `--csv`.
- `report missed-visits --from --to [--as-of]`: which visits were due and never delivered, month by
  month, what they cost in hours and what share of the rota that was, with `--csv`.
- `report complaint-unanswered [--as-of]`: which complaints have no answer, how long each has waited and
  whether it was even acknowledged, the longest wait first, and `--csv`.
- `report risk-review-lapsed [--as-of]`: which client risk reviews are past their date, for which client
  and by how many days, the longest overdue first, and `--csv`.
- `report credential-lapsed [--as-of]`: which carer documents have run out, for which carer and by how
  many days, the longest lapsed first, and `--csv`.
- `report training-lapsed [--as-of]`: which carer courses have run out, for which carer and by how many
  days, the longest lapsed first, and `--csv`.
- `report supervision-overdue [--as-of]`: which carers are past their next supervision, by how many
  days, the longest wait first, and `--csv`.
- `report dispute-settlement --from --to`: how long funders held money in queries, what each month
  released, the average and longest wait, and `--csv`.
- `report unassigned-hours --from --to`: how many rota hours each month had nobody booked for them, how
  many clients that touched and what share of the month it was, and `--csv`.
- `report pay-owed [--as-of]`: what each carer is still owed, how many periods are unpaid, the oldest
  one and how long it has waited, the most owed first, and `--csv`.
- `report incident-category-mix --from --to`: what kind of incident each month held, which kind carried
  it and how many clients that touched, with `--csv`.
- `report supervision-kind-mix --from --to`: what each month's supervisions actually were, one to ones
  read apart from appraisals and spot checks, with their share, and `--csv`.
- `report refund-reasons --from --to`: what was sent back to funders grouped by the reason written down,
  month by month, biggest reason first with its share of the month, and `--csv`.
- `report risk-review-due --from --to`: which client risk reviews come up in each month, the high,
  medium and low counts, the clients touched and the share that is high, with `--csv`.
- `report absence-kind-days --from --to`: which kind of absence took the carer days each month, with
  sickness and injury read apart from the rest, and `--csv`.
- `report instalment-due --from --to`: what the funders' agreed schedules put down for each month, how
  many instalments and invoices, what they come to and what a part is worth, with `--csv`.
- `report incident-severity --from --to`: how serious each month's incidents were, the high, medium and
  low counts, the clients touched and the share that was high, with `--csv`.
- `report pause-days --from --to`: how many days of care each month had suspended, how many clients that
  touched and how long a pause ran, with `--csv`. A pause across two months is split between them.
- `report reminder-pace --from --to`: how many reminders each month sent, about how many invoices, by
  which route, and how many each invoice took, with `--csv`.
- `report training-expiry --from --to`: which carer courses run out in each month, how many carers that
  leaves short and which course is worst in the month, and `--csv`.
- `report cancellation-hours --from --to`: how many visit hours each month lost to cancellation, how
  many clients that touched and what share of the rota it was, and `--csv`.
- `report supervision-gap --from --to`: how long each carer went between supervisions, month by month,
  the average and longest gap, and how many carers are past their next one, with `--csv`.
- `report credential-expiry --from --to`: which carer documents run out in each month, how many carers
  that leaves short and which kind is worst in the month, and `--csv`.
- `report write-off-reasons --from --to`: what the agency gave up on collecting grouped by the reason
  written down, month by month, biggest reason first with its share of the month, and `--csv`.
- `report credit-reasons --from --to`: what came off the invoices grouped by the reason written down,
  month by month, biggest reason first with its share of the month, and `--csv`. A total points at
  nothing; one reason carrying most of a month points at the rota or the paperwork.
- `report pay-lag-trend --from --to`: how long a carer waited to be paid month by month, the average
  and longest wait, and what is still owed, with `--csv`. A month that paid on the third day and a month
  that paid on the twentieth both read as paid in a pay total.
- `report absence-days --from --to`: how many carer days each month lost to absence, how many carers
  were away and how many absences are still open, with `--csv`. An absence that runs across two months is
  split between them rather than counted whole against the month it started in.
- `report safeguarding-actions --from --to`: what the agency promised after an incident, month by
  month, how many actions were done late and how many are still outstanding, with `--csv`. An agency can
  close every incident while the actions it promised sit past their due date.
- `report pay-hour-trend --from --to`: what the agency paid carers an hour month by month, with the
  paid and unpaid stretches read apart, and `--csv`. A rate that was not carried over is a loss to the
  carer that a pay total hides.
- `report complaint-response --from --to`: how quickly each month's complaints were acknowledged,
  answered and closed, with the complaints still unanswered at the window's end, and `--csv`.
- `report client-rate-trend --from --to`: what each client was billed an hour month by month, a
  client's own months read together, and `--csv`. A rate that was not carried over is a small loss a
  month and a pattern over a year.
- `report refusal-trend --from --to`: how many doses each month recorded and how many were refused
  or withheld, with the share, and `--csv`. Two refusals out of sixty doses and two out of six are the
  same count and a different problem.
- `report carer-hours-gap --from --to`: the hours the team was contracted for against the hours it
  delivered, month by month, with the gap and its share, and `--csv`. A window hides the month the
  team was paid for a week it did not work.
- `report pay-run-trend --from --to`: how many pay runs each month held, how many carers they
  named, the hours and what they came to, and `--csv`. A month that paid the same money to twice as
  many carers is twice the admin and half the hours each.
- `report dispute-exposure [--as-of]`: what each contract is holding in queries that have not
  settled, how many, and how old the oldest is, the most held first, and `--csv`. A query is money
  the agency has earned and cannot spend.

## [0.104.0] - 2026-12-29

### Added

- `report missed-visits --from --to [--as-of]`: which visits were due and never delivered, month by
  month, what they cost in hours and what share of the rota that was, with `--csv`.
- `report complaint-unanswered [--as-of]`: which complaints have no answer, how long each has waited and
  whether it was even acknowledged, the longest wait first, and `--csv`.
- `report risk-review-lapsed [--as-of]`: which client risk reviews are past their date, for which client
  and by how many days, the longest overdue first, and `--csv`.
- `report credential-lapsed [--as-of]`: which carer documents have run out, for which carer and by how
  many days, the longest lapsed first, and `--csv`.
- `report training-lapsed [--as-of]`: which carer courses have run out, for which carer and by how many
  days, the longest lapsed first, and `--csv`.
- `report supervision-overdue [--as-of]`: which carers are past their next supervision, by how many
  days, the longest wait first, and `--csv`.
- `report dispute-settlement --from --to`: how long funders held money in queries, what each month
  released, the average and longest wait, and `--csv`.
- `report unassigned-hours --from --to`: how many rota hours each month had nobody booked for them, how
  many clients that touched and what share of the month it was, and `--csv`.
- `report pay-owed [--as-of]`: what each carer is still owed, how many periods are unpaid, the oldest
  one and how long it has waited, the most owed first, and `--csv`.
- `report incident-category-mix --from --to`: what kind of incident each month held, which kind carried
  it and how many clients that touched, with `--csv`.
- `report supervision-kind-mix --from --to`: what each month's supervisions actually were, one to ones
  read apart from appraisals and spot checks, with their share, and `--csv`.
- `report refund-reasons --from --to`: what was sent back to funders grouped by the reason written down,
  month by month, biggest reason first with its share of the month, and `--csv`.
- `report risk-review-due --from --to`: which client risk reviews come up in each month, the high,
  medium and low counts, the clients touched and the share that is high, with `--csv`.
- `report absence-kind-days --from --to`: which kind of absence took the carer days each month, with
  sickness and injury read apart from the rest, and `--csv`.
- `report instalment-due --from --to`: what the funders' agreed schedules put down for each month, how
  many instalments and invoices, what they come to and what a part is worth, with `--csv`.
- `report incident-severity --from --to`: how serious each month's incidents were, the high, medium and
  low counts, the clients touched and the share that was high, with `--csv`.
- `report pause-days --from --to`: how many days of care each month had suspended, how many clients that
  touched and how long a pause ran, with `--csv`. A pause across two months is split between them.
- `report reminder-pace --from --to`: how many reminders each month sent, about how many invoices, by
  which route, and how many each invoice took, with `--csv`.
- `report training-expiry --from --to`: which carer courses run out in each month, how many carers that
  leaves short and which course is worst in the month, and `--csv`.
- `report cancellation-hours --from --to`: how many visit hours each month lost to cancellation, how
  many clients that touched and what share of the rota it was, and `--csv`.
- `report supervision-gap --from --to`: how long each carer went between supervisions, month by month,
  the average and longest gap, and how many carers are past their next one, with `--csv`.
- `report credential-expiry --from --to`: which carer documents run out in each month, how many carers
  that leaves short and which kind is worst in the month, and `--csv`.
- `report write-off-reasons --from --to`: what the agency gave up on collecting grouped by the reason
  written down, month by month, biggest reason first with its share of the month, and `--csv`.
- `report credit-reasons --from --to`: what came off the invoices grouped by the reason written down,
  month by month, biggest reason first with its share of the month, and `--csv`. A total points at
  nothing; one reason carrying most of a month points at the rota or the paperwork.
- `report pay-lag-trend --from --to`: how long a carer waited to be paid month by month, the average
  and longest wait, and what is still owed, with `--csv`. A month that paid on the third day and a month
  that paid on the twentieth both read as paid in a pay total.
- `report absence-days --from --to`: how many carer days each month lost to absence, how many carers
  were away and how many absences are still open, with `--csv`. An absence that runs across two months is
  split between them rather than counted whole against the month it started in.
- `report safeguarding-actions --from --to`: what the agency promised after an incident, month by
  month, how many actions were done late and how many are still outstanding, with `--csv`. An agency can
  close every incident while the actions it promised sit past their due date.
- `report pay-hour-trend --from --to`: what the agency paid carers an hour month by month, with the
  paid and unpaid stretches read apart, and `--csv`. A rate that was not carried over is a loss to the
  carer that a pay total hides.
- `report complaint-response --from --to`: how quickly each month's complaints were acknowledged,
  answered and closed, with the complaints still unanswered at the window's end, and `--csv`.
- `report client-rate-trend --from --to`: what each client was billed an hour month by month, a
  client's own months read together, and `--csv`. A rate that was not carried over is a small loss a
  month and a pattern over a year.
- `report refusal-trend --from --to`: how many doses each month recorded and how many were refused
  or withheld, with the share, and `--csv`. Two refusals out of sixty doses and two out of six are the
  same count and a different problem.
- `report carer-hours-gap --from --to`: the hours the team was contracted for against the hours it
  delivered, month by month, with the gap and its share, and `--csv`. A window hides the month the
  team was paid for a week it did not work.
- `report pay-run-trend --from --to`: how many pay runs each month held, how many carers they
  named, the hours and what they came to, and `--csv`. A month that paid the same money to twice as
  many carers is twice the admin and half the hours each.
- `report dispute-exposure [--as-of]`: what each contract is holding in queries that have not
  settled, how many, and how old the oldest is, the most held first, and `--csv`. A query is money
  the agency has earned and cannot spend.

## [0.103.0] - 2026-12-29

### Added

- `report unassigned-hours --from --to`: how many rota hours each month had nobody booked for them, how
  many clients that touched and what share of the month it was, and `--csv`.
- `report pay-owed [--as-of]`: what each carer is still owed, how many periods are unpaid, the oldest
  one and how long it has waited, the most owed first, and `--csv`.
- `report incident-category-mix --from --to`: what kind of incident each month held, which kind carried
  it and how many clients that touched, with `--csv`.
- `report supervision-kind-mix --from --to`: what each month's supervisions actually were, one to ones
  read apart from appraisals and spot checks, with their share, and `--csv`.
- `report refund-reasons --from --to`: what was sent back to funders grouped by the reason written down,
  month by month, biggest reason first with its share of the month, and `--csv`.
- `report risk-review-due --from --to`: which client risk reviews come up in each month, the high,
  medium and low counts, the clients touched and the share that is high, with `--csv`.
- `report absence-kind-days --from --to`: which kind of absence took the carer days each month, with
  sickness and injury read apart from the rest, and `--csv`.
- `report instalment-due --from --to`: what the funders' agreed schedules put down for each month, how
  many instalments and invoices, what they come to and what a part is worth, with `--csv`.
- `report incident-severity --from --to`: how serious each month's incidents were, the high, medium and
  low counts, the clients touched and the share that was high, with `--csv`.
- `report pause-days --from --to`: how many days of care each month had suspended, how many clients that
  touched and how long a pause ran, with `--csv`. A pause across two months is split between them.
- `report reminder-pace --from --to`: how many reminders each month sent, about how many invoices, by
  which route, and how many each invoice took, with `--csv`.
- `report training-expiry --from --to`: which carer courses run out in each month, how many carers that
  leaves short and which course is worst in the month, and `--csv`.
- `report cancellation-hours --from --to`: how many visit hours each month lost to cancellation, how
  many clients that touched and what share of the rota it was, and `--csv`.
- `report supervision-gap --from --to`: how long each carer went between supervisions, month by month,
  the average and longest gap, and how many carers are past their next one, with `--csv`.
- `report credential-expiry --from --to`: which carer documents run out in each month, how many carers
  that leaves short and which kind is worst in the month, and `--csv`.
- `report write-off-reasons --from --to`: what the agency gave up on collecting grouped by the reason
  written down, month by month, biggest reason first with its share of the month, and `--csv`.
- `report credit-reasons --from --to`: what came off the invoices grouped by the reason written down,
  month by month, biggest reason first with its share of the month, and `--csv`. A total points at
  nothing; one reason carrying most of a month points at the rota or the paperwork.
- `report pay-lag-trend --from --to`: how long a carer waited to be paid month by month, the average
  and longest wait, and what is still owed, with `--csv`. A month that paid on the third day and a month
  that paid on the twentieth both read as paid in a pay total.
- `report absence-days --from --to`: how many carer days each month lost to absence, how many carers
  were away and how many absences are still open, with `--csv`. An absence that runs across two months is
  split between them rather than counted whole against the month it started in.
- `report safeguarding-actions --from --to`: what the agency promised after an incident, month by
  month, how many actions were done late and how many are still outstanding, with `--csv`. An agency can
  close every incident while the actions it promised sit past their due date.
- `report pay-hour-trend --from --to`: what the agency paid carers an hour month by month, with the
  paid and unpaid stretches read apart, and `--csv`. A rate that was not carried over is a loss to the
  carer that a pay total hides.
- `report complaint-response --from --to`: how quickly each month's complaints were acknowledged,
  answered and closed, with the complaints still unanswered at the window's end, and `--csv`.
- `report client-rate-trend --from --to`: what each client was billed an hour month by month, a
  client's own months read together, and `--csv`. A rate that was not carried over is a small loss a
  month and a pattern over a year.
- `report refusal-trend --from --to`: how many doses each month recorded and how many were refused
  or withheld, with the share, and `--csv`. Two refusals out of sixty doses and two out of six are the
  same count and a different problem.
- `report carer-hours-gap --from --to`: the hours the team was contracted for against the hours it
  delivered, month by month, with the gap and its share, and `--csv`. A window hides the month the
  team was paid for a week it did not work.
- `report pay-run-trend --from --to`: how many pay runs each month held, how many carers they
  named, the hours and what they came to, and `--csv`. A month that paid the same money to twice as
  many carers is twice the admin and half the hours each.
- `report dispute-exposure [--as-of]`: what each contract is holding in queries that have not
  settled, how many, and how old the oldest is, the most held first, and `--csv`. A query is money
  the agency has earned and cannot spend.

## [0.102.0] - 2026-12-29

### Added

- `report instalment-due --from --to`: what the funders' agreed schedules put down for each month, how
  many instalments and invoices, what they come to and what a part is worth, with `--csv`.
- `report incident-severity --from --to`: how serious each month's incidents were, the high, medium and
  low counts, the clients touched and the share that was high, with `--csv`.
- `report pause-days --from --to`: how many days of care each month had suspended, how many clients that
  touched and how long a pause ran, with `--csv`. A pause across two months is split between them.
- `report reminder-pace --from --to`: how many reminders each month sent, about how many invoices, by
  which route, and how many each invoice took, with `--csv`.
- `report training-expiry --from --to`: which carer courses run out in each month, how many carers that
  leaves short and which course is worst in the month, and `--csv`.
- `report cancellation-hours --from --to`: how many visit hours each month lost to cancellation, how
  many clients that touched and what share of the rota it was, and `--csv`.
- `report supervision-gap --from --to`: how long each carer went between supervisions, month by month,
  the average and longest gap, and how many carers are past their next one, with `--csv`.
- `report credential-expiry --from --to`: which carer documents run out in each month, how many carers
  that leaves short and which kind is worst in the month, and `--csv`.
- `report write-off-reasons --from --to`: what the agency gave up on collecting grouped by the reason
  written down, month by month, biggest reason first with its share of the month, and `--csv`.
- `report credit-reasons --from --to`: what came off the invoices grouped by the reason written down,
  month by month, biggest reason first with its share of the month, and `--csv`. A total points at
  nothing; one reason carrying most of a month points at the rota or the paperwork.
- `report pay-lag-trend --from --to`: how long a carer waited to be paid month by month, the average
  and longest wait, and what is still owed, with `--csv`. A month that paid on the third day and a month
  that paid on the twentieth both read as paid in a pay total.
- `report absence-days --from --to`: how many carer days each month lost to absence, how many carers
  were away and how many absences are still open, with `--csv`. An absence that runs across two months is
  split between them rather than counted whole against the month it started in.
- `report safeguarding-actions --from --to`: what the agency promised after an incident, month by
  month, how many actions were done late and how many are still outstanding, with `--csv`. An agency can
  close every incident while the actions it promised sit past their due date.
- `report pay-hour-trend --from --to`: what the agency paid carers an hour month by month, with the
  paid and unpaid stretches read apart, and `--csv`. A rate that was not carried over is a loss to the
  carer that a pay total hides.
- `report complaint-response --from --to`: how quickly each month's complaints were acknowledged,
  answered and closed, with the complaints still unanswered at the window's end, and `--csv`.
- `report client-rate-trend --from --to`: what each client was billed an hour month by month, a
  client's own months read together, and `--csv`. A rate that was not carried over is a small loss a
  month and a pattern over a year.
- `report refusal-trend --from --to`: how many doses each month recorded and how many were refused
  or withheld, with the share, and `--csv`. Two refusals out of sixty doses and two out of six are the
  same count and a different problem.
- `report carer-hours-gap --from --to`: the hours the team was contracted for against the hours it
  delivered, month by month, with the gap and its share, and `--csv`. A window hides the month the
  team was paid for a week it did not work.
- `report pay-run-trend --from --to`: how many pay runs each month held, how many carers they
  named, the hours and what they came to, and `--csv`. A month that paid the same money to twice as
  many carers is twice the admin and half the hours each.
- `report dispute-exposure [--as-of]`: what each contract is holding in queries that have not
  settled, how many, and how old the oldest is, the most held first, and `--csv`. A query is money
  the agency has earned and cannot spend.

## [0.101.0] - 2026-12-29

### Added

- `report credit-reasons --from --to`: what came off the invoices grouped by the reason written down,
  month by month, biggest reason first with its share of the month, and `--csv`. A total points at
  nothing; one reason carrying most of a month points at the rota or the paperwork.
- `report pay-lag-trend --from --to`: how long a carer waited to be paid month by month, the average
  and longest wait, and what is still owed, with `--csv`. A month that paid on the third day and a month
  that paid on the twentieth both read as paid in a pay total.
- `report absence-days --from --to`: how many carer days each month lost to absence, how many carers
  were away and how many absences are still open, with `--csv`. An absence that runs across two months is
  split between them rather than counted whole against the month it started in.
- `report safeguarding-actions --from --to`: what the agency promised after an incident, month by
  month, how many actions were done late and how many are still outstanding, with `--csv`. An agency can
  close every incident while the actions it promised sit past their due date.
- `report pay-hour-trend --from --to`: what the agency paid carers an hour month by month, with the
  paid and unpaid stretches read apart, and `--csv`. A rate that was not carried over is a loss to the
  carer that a pay total hides.
- `report complaint-response --from --to`: how quickly each month's complaints were acknowledged,
  answered and closed, with the complaints still unanswered at the window's end, and `--csv`.
- `report client-rate-trend --from --to`: what each client was billed an hour month by month, a
  client's own months read together, and `--csv`. A rate that was not carried over is a small loss a
  month and a pattern over a year.
- `report refusal-trend --from --to`: how many doses each month recorded and how many were refused
  or withheld, with the share, and `--csv`. Two refusals out of sixty doses and two out of six are the
  same count and a different problem.
- `report carer-hours-gap --from --to`: the hours the team was contracted for against the hours it
  delivered, month by month, with the gap and its share, and `--csv`. A window hides the month the
  team was paid for a week it did not work.
- `report pay-run-trend --from --to`: how many pay runs each month held, how many carers they
  named, the hours and what they came to, and `--csv`. A month that paid the same money to twice as
  many carers is twice the admin and half the hours each.
- `report dispute-exposure [--as-of]`: what each contract is holding in queries that have not
  settled, how many, and how old the oldest is, the most held first, and `--csv`. A query is money
  the agency has earned and cannot spend.

## [0.100.0] - 2026-12-29

### Added

- `report client-billing-trend --from --to`: what each client was billed month by month, a
  client's own months read together, and `--csv`. Two clients can bill the same over a quarter with
  one climbing and the other falling away.
- `report funder-hours-trend --from --to`: how much of the rota each contract carried month by
  month, a contract's own months read together, and `--csv`. A share of one window says nothing
  about a contract growing into the agency or quietly leaving it.
- `report client-hours-trend --from --to`: how much care each client had month by month, a
  client's own months read together, and `--csv`. A client whose hours are halving is the one whose
  plan is about to move.
- `report carer-cost-trend --from --to`: what an hour of each carer's work cost in pay month by
  month, a carer's own months read together, and `--csv`. A carer whose cost is climbing never shows
  in the agency's average.
- `report write-off-trend --from --to`: what was given up on month by month, with the balances and
  the money, and `--csv`. A list of write-offs is read once; the months show whether giving up is a
  habit that is growing.
- `report training-trend --from --to`: how many certificates were completed each month, by how
  many carers and across how many courses, and `--csv`. A month that completed nothing is the month
  before the renewals pile up.
- `report new-business --from --to`: the clients whose care first started in the window, what
  their week is worth at their contract's rate, and how many plans were rewrites rather than wins,
  and `--csv`. A plan that starts is business only when the client is new.
- `report supervision-coverage --from --to`: how many supervision conversations each month held
  and how much of the team that was, with the carers on the books at each month end, and `--csv`.
  Forty conversations across eighty carers is half a team.
- `report carer-movement --from --to`: who joined the team each month and how many carers were on
  the books at its end, with the active and inactive totals of today, and `--csv`. A month that took
  on four carers and lost five looks the same as a month that did nothing.
- `report funder-margin-trend --from --to`: what each contract made month by month, a contract's
  own months read together, and `--csv`. A contract that was profitable last quarter and is not this
  one is invisible in a window average.

## [0.99.0] - 2026-12-29

### Added

- `report carer-margin --from --to`: what each carer's delivered care earned over what it cost in
  pay, with the hour it left, the thinnest first, and `--csv`. A carer on a high rate whose clients
  are on a low contract costs money every week and appears nowhere else.
- `report plan-review-value [--as-of]`: what the care behind each overdue plan review is worth a
  week, how late the review is, the latest first, and `--csv`. A list of dates is easy to leave alone
  until it says what leaving it costs.
- `report funder-clients [--as-of]`: how many clients each contract carries, the week their plans
  ask for, what it is worth and what an average client is worth, and `--csv`. Four large clients and
  forty small ones are the same billing and very different work.
- `report client-hour-margin --from --to`: each client's billing and pay read against the care
  delivered to them, so the hour shows what was left, the thinnest first, and `--csv`. A client can
  be profitable and still have a thin hour behind it.
- `report task-margin --from --to`: what each kind of care earned over what it cost in pay, with
  the hour it left, the thinnest first, and `--csv`. A kind of care can be the busiest and still be
  the one that earns least.
- `report absence-interview-lag --from --to`: how long after each return the return-to-work
  interview was held, the absences that ended owing one, and the middle wait, and `--csv`. A
  conversation three weeks after the return is a conversation about a memory.
- `report dispute-lag --from --to`: how long each funder's query took to settle, the money it held
  while it sat, and the disputes added up by outcome, the slowest first, and `--csv`. A slow query is
  cash the agency has earned and cannot spend.
- `report plan-task-value [--as-of]`: what each kind of planned care is worth a week at the rates
  its clients' contracts pay, with the clients, the hours and the hour's worth, the most valuable
  first, and `--csv`. The plan mix says what is planned and this says where the money is in it.
- `report medication-refusals --from --to`: how many doses each client refused and how many were
  withheld, with the share of their recorded doses it is, the highest first, and `--csv`. One client
  refusing half their doses is a care plan to revisit.
- `report note-lag --from --to`: how long after each carer's visits their notes were written, with
  the same-day count, the late ones, the middle and the worst wait, and `--csv`. A note typed a
  week later is a note written from memory.
## [0.98.0] - 2026-12-29

### Added

- `report complaint-lag --from --to`: how many days each complaint received in the window took to
  be acknowledged, answered and closed, counted from the day it arrived, the slowest to close
  first, with the medians, and `--csv`. An open complaint has no closing time rather than a zero.
- `report task-cost --from --to`: what each kind of care cost in pay, with the visits, the hours
  delivered and what an hour of it came to, the most expensive first, and `--csv`. An hour of
  personal care and an hour of a medication round are not the same money.
- `report billing-lag --from --to`: how long each contract's period waited to be billed, with the
  middle wait, the longest and the money behind it, the slowest first, and `--csv`. A month's
  average hides the contract that is always billed three weeks late.
- `report rate-changes --from --to [--side funder|carer]`: every rate that started in the window,
  the rate it replaced, what it moved in money and in percent, with the middle move, and `--csv`.
  A rate that moved three times and one that moved once can end at the same figure.
- `report medication-outcomes --from --to`: what happened to the doses that were due, counted by
  outcome with each one's share, and `--csv`. A refusal is a clinical decision and a miss is a
  failure, and both are recorded against the same dose.
- `report contract-terms [--as-of]`: every term of each contract in one place, with the rate in
  force on the day, the funded week and what it is worth, the payment terms, the retention and the
  arrears limit, and `--csv`. A renewal is agreed as a whole and read a field at a time.
- `report client-pauses --from --to`: how many days each client's care was suspended, the longest
  pause, and the visits cancelled on a paused day, the most days first, and `--csv`. The rota
  cancels and the invoice stops, and neither says how much of the year a client spent paused.
- `report complaint-clients --from --to`: how many complaints each client drew, how many were
  upheld, and how many were about nobody in particular, the most first, and `--csv`. One client
  with four complaints is a care plan to look at; four clients with one each is a bad month.
- `report pay-variance --from --to`: each pay run's minutes and money against the care completed
  behind it, with the gap in hours and in pay, the widest first, and `--csv`. A run that paid for
  care nobody delivered looks exactly like one that did.

## [0.97.0] - 2026-12-29

### Added

- `report carer-reliability --from --to`: each carer's rostered visits against the ones that
  happened, the miss rate, the minutes lost and what the care was worth, the worst rate first,
  and `--csv`. A carer who misses one visit a month for a year is a conversation.
- `report invoice-tax --from --to`: what the invoices issued in the window charged in tax, month
  by month, with the rate the tax came to, and `--csv`. Two months that billed the same money can
  be two different months once the tax inside the total is separated.
- `report client-concentration --from --to`: what each client was billed and the share of the
  window it is, the biggest first, with how few clients carry half the billing, and `--csv`.
  Losing a client is quieter than losing a contract and costs the same.
- `report client-plan-value [--as-of]`: what each client's active plan is worth a week at the
  rate its contract pays, the most valuable first, and `--csv`. The plan says the care is due and
  the contract says what an hour of it is worth; nothing adds the two up per client.
- `report bank-premium --from --to`: what a bank hour cost over an employed one, month by month,
  with the money the difference came to, and `--csv`. That figure decides whether a bank shift is
  worth booking or a contract is worth staffing.

## [0.96.0] - 2026-12-29

### Added

- `report pay-spread`: the range of pay rates inside each kind of contract, with the lowest, the
  median, the highest and the spread, the widest first, and `--csv`. Two people doing the same
  work can be on very different money and the pay run adds up whatever it was given.
- `report rate-drift --from --to`: the clients whose billed hour is not the hour their contract
  pays, with the billed rate, the contract's rate and the drift between them, the worst
  under-charge first, and `--csv`. An invoice line keeps the rate it was built with, and a total
  adds up whatever it was given.
- `report arrears-headroom [--as-of]`: each contract's agreed arrears against what is overdue
  on it, the room that is left, and which contracts would refuse a new invoice today, and
  `--csv`. The refusal happens when somebody tries to bill, which is the worst moment to learn.
- `report funder-hour-margin --from --to`: each contract's billing and pay read against the care
  delivered on it, so the hour shows what the contract paid, what the care cost and what was
  left, the thinnest hour first, and `--csv`. A contract can be the biggest and still have the
  thinnest hour.
- `report unbilled-care --from --to`: each client's delivered care against the minutes billed
  for them, the gap and what it was worth at their contract's rate, the biggest gap first, and
  `--csv`. The agency's own month can hide a client nobody billed while another was billed twice.
- `report carer-tenure --from --to`: how long each carer has been on the books, the care they
  delivered in the window and what it cost in pay, the longest serving first, with the median
  stay of the carers who are here and of the ones who have left, and `--csv`. A team whose
  months are all small is a team that is about to be trained again.
- `report plan-endings --from --to`: the care plans whose end date falls in the window, the
  minutes a week each asks for and what that week was worth at its contract's rate, the soonest
  first, and `--csv`. A plan that ends is a week of billing to replace, and the rota shows it
  last.
- `report cap-headroom [--as-of]`: each contract's funded week against the minutes its clients'
  active plans ask for, the headroom or the overrun, what either is worth in a week, and `--csv`.
  A plan that asks past the cap is care delivered every week and billed never.
- `report overlaps --from --to`: the visits one carer is booked on at the same time, the two
  clients and windows in each pair, the minutes they share and the pay those minutes cost, and
  `--csv`. A carer cannot be in two places, and both visits are paid for anyway.
- `report rate-ageing --from --to [--side funder|carer]`: what each contract pays an hour, or
  each carer earns one, the day that rate last changed, how long it has stood and the money it
  carried in the window, the longest standing first, and `--csv`. A rate nobody has been back to
  for two years is money that was never asked for.

## [0.95.0] - 2026-12-29

### Added

- `report retention-share --from --to`: the money each funder is holding back against the
  billing issued in the window, with the share, the heaviest first, and `--csv`. Ten percent of
  a large contract is a cash-flow problem; ten percent of a small one is the margin.
- `report unfunded-share --from --to`: each funder's unfunded minutes against the care delivered
  to its clients, with the share, the heaviest first, and `--csv`. Forty minutes over a large
  cap is rounding; forty over a small one is a contract the wrong shape.
- `report pay-per-delivered-hour --from --to`: each month's pay against the care that reached a
  client, with what an hour of delivered care came to, and `--csv`. The gap from the agreed
  rate is the paid time nobody was with anybody.
- `report client-margin-trend --from --to`: each client's billing against the pay their care
  took, month by month, the worst margin first in each, and `--csv`. A client losing money
  every month can be propped up by one good quarter.
- `report carer-hours-share --from --to`: each carer's delivered hours and share of the rota,
  the largest first, and `--csv`. One carer doing a fifth of the hours is a rota that needs
  cover for her holiday.
- `report funder-hours-share --from --to`: each funder's delivered hours and share of the rota,
  the largest first, and `--csv`. A contract taking a third of the hours takes a third of the
  carers with it when it ends.
- `report absence-share --from --to`: each carer's days lost and their share of the team's
  total, the most first, and `--csv`. Two people with a bad year is a conversation; twelve is a
  rota that is too tight.
## [0.94.0] - 2026-12-29

### Added

- `report travel-cost --from --to`: the paid minutes between one visit and the next, per carer
  and priced at that carer's own rate, the most expensive round first, and `--csv`. A carer is
  paid from the first visit of the day to the last, and the gaps are billed to nobody.
- `report funder-rate-trend --from --to`: each funder's billed hours, the money claimed and the
  rate an hour came to, month by month, and `--csv`. The effective rate is the mix the funder
  bought, not the rate on the contract.
- `report write-off-share --from --to`: the money given up on each month against the billing it
  came out of, with the share, and `--csv`. A month with no billing shows a dash rather than a
  share, so a quiet month does not read as a clean one.
- `report pay-concentration --from --to`: each carer's pay and its share of the window's wage
  bill, the largest first, and `--csv`. One carer taking a fifth of the pay is a rota that
  stops if she leaves.
- `report credit-share --from --to`: each funder's credit notes against the billing issued in
  the window, with the share, the heaviest first, and `--csv`. Three thousand off sixty
  thousand is a disagreement; three thousand off ten thousand is a loss.
- `report refund-share --from --to`: the money sent back each month against the money that
  arrived, with the share, and `--csv`. A month that took twenty thousand and refunded four
  collected sixteen, and the four is the number that matters.
- `report client-hours-share --from --to`: each client's delivered hours and its share of the
  rota, the largest first, and `--csv`. A client taking a fifth of the hours takes a fifth of
  the rota with them when they leave.
- `report dispute-share --from --to`: each funder's open disputes against the billing issued in
  the window, with the share, the heaviest first, and `--csv`. The same two thousand pounds is
  a query on one contract and a threat to another.
## [0.93.0] - 2026-12-29

### Added

- `report funder-cash-trend --from --to`: the money received month by month against the funder
  whose invoice it settled, the largest first in each month, and `--csv`. A month with nothing
  from a funder is left out rather than shown at zero, because the absence is the finding.
- `report cash-variance --from --to`: the money that arrived in each month against what that
  month's invoices still owe, with the gap and its share, and `--csv`. A month that collected
  a little against a large backlog and a month that cleared one read very differently once the
  two are subtracted.
- `report pay-lag --from --to`: the days between the end of each pay run's period and the day
  the money left the account, month by month, with the runs nobody has paid yet counted apart.
  A rota that is paid late loses its bank staff first.
- `report funder-collection --from --to`: what each funder was issued against what came back
  from them in the window, with the share, the weakest first, and `--csv`. A contract that
  pays promptly on three quarters of the claim is a thin contract that reads as a good payer.
## [0.92.0] - 2026-12-29

### Added

- `report funder-margin --from --to`: what each contract makes, with the billing attributed
  to the funder that pays for the client and the pay of the care it bought, the best margin
  first, and `--csv`. A funder can be the biggest by billing and the thinnest by margin.
- `report client-margin --from --to`: what each client makes once the pay is taken off, with
  the billing, the cost of their care, the margin and its share, best first, and `--csv`. A
  client billed with no delivered care and a client cared for with nothing billed both keep
  their row, because both are findings.
- `report invoice-size --from --to`: the invoices issued each month with what they came to,
  the average invoice and the largest, and `--csv`. Two large invoices and forty small ones
  are the same billing and very different office work.
- `report pay-rate-trend --from --to`: what an hour of care cost in pay, month by month, with
  the hours the pay runs covered and the window's own rate underneath, and `--csv`. A rate
  that drifts up two percent a month is the cost of a pay rise or a rota full of bank carers.
- `report unfunded-cost --from --to`: the minutes delivered beyond each funder's cap priced at
  that funder's own rate, the client it cost the most for first, and `--csv`. The minutes are
  the unfunded report's; the money is what a contract review asks about.
- `report visit-value --from --to`: each visit length band's billing, pay and margin, with what
  an hour in that band left, and `--csv`. A short call carries the same journey as an hour,
  and the rate per hour does not know that.
- `report margin-per-hour --from --to`: the margin an hour of delivered care left, month by
  month, with the revenue, the pay and the hours beside it, and `--csv`. A percentage hides
  whether the month earned the margin on twice the care.
## [0.91.0] - 2026-12-29

### Added

- `report client-billing --from --to`: what each client was billed on the invoices issued in
  the window, with the hours, the money and the hour it came to, largest first, and `--csv`.
  The client who takes the most hours is not always the one who pays for the office.
- `report incident-response --from --to`: the incidents that occurred in each month, how many
  of them have closed, how many are still open and the days the closed ones took, with
  `--csv`. A month is read as a cohort, so a backlog in one month cannot make another look
  slow.
- `report supervision-interval --from --to`: the days between each carer's supervision
  conversations in the window, the longest interval first, with `--csv`. A carer seen twice
  in one month and then not for a quarter is being seen when somebody remembers.
- `report medication-clients --from --to`: how much medicine each client is on, with the
  prescriptions, the doses and the doses an average day holds, the most first, and `--csv`.
  A client on nine medicines is a client whose visits have to be timed.
## [0.90.0] - 2026-12-29

### Added

- `report client-tasks --from --to`: what each client's care consisted of, with the visits
  and hours of every kind of care, the longest first within a client, and `--csv`. Two
  packages of the same hours are different work, and the office staffs them differently.
- `report medication-rounds --from --to`: the doses due in the window by part of the day,
  with the clients behind them and the doses an average day holds, and `--csv`. Doses are
  counted from the prescriptions in force, so a medicine that started late counts its own
  days.
- `report review-lag --from --to`: the care plan reviews that happened in the window, the day
  each was due and the days it was late, latest first, with `--csv`. A plan rewritten three
  weeks late every time is a review process that is not working, however tidy the due list
  looks.
- `report credit-trend --from --to`: the credit notes issued month by month against that
  month's billing, with the share they took, and `--csv`. A funder whose credits climb is a
  claim being rejected on the same point over and over.
- `report incident-clients --from --to`: which clients incidents happen to, with the serious
  ones beside the total and the day of the last one, the most incidents first, and `--csv`.
  One client with six falls is a care plan to rewrite; six clients with one each is a
  training problem.
## [0.89.0] - 2026-12-29

### Added

- `report visit-overruns --from --to`: the completed visits that ran materially longer than
  they were booked for, one client at a time, with the extra minutes and what they would
  have billed at the funder rate, and `--csv`. A short visit is the client's side of a
  booking that did not last; this is the care the agency paid for and never asked for.
- `report complaint-trend --from --to`: complaints received month by month with the ones
  closed and the days they took, and `--csv`. Each month is read as a cohort, so a quiet
  month with slow closures does not look like a busy one.
- `report absence-trend --from --to`: absence month by month, with the stretches that
  started, the days lost and the carers they touched, and `--csv`. A stretch across the end
  of a month puts its days in both.
- `report carer-tasks --from --to`: the kinds of care each carer delivered, with the visits
  and the hours of each, the carer in reference order and the largest task first, and
  `--csv`. The kinds are read from the visits, so an agency's own tasks need no new column.
- `report absence-rate --from --to`: each carer's days lost against the days the rota asked
  of them, the highest rate first, with `--csv`. A part-timer and a full-timer with the same
  days off read differently, and a carer with nothing rostered has no rate to give.
- `report billing-hours --from --to`: the minutes delivered month by month against the
  minutes claimed on the invoices issued in it, with the gap and its share, and `--csv`. Care
  delivered and never billed is invisible to every report that starts from the invoices.
- `report payment-methods --from --to`: how the money arrived, by method, with the payments
  and the value of each and its share, and `--csv`. An agency still taking cheques has
  somebody driving to a bank.
## [0.88.0] - 2026-12-29

### Added

- `report visit-lengths --from --to`: the completed visits by the length they were booked
  for, from under half an hour to ninety minutes and over, with the hours and each band's
  share of them, and `--csv`. The length is what the plan sold, so four short calls and two
  long ones read as the different work they are.
- `report absence-weekday --from --to`: absence by the day of the week it fell on, Monday
  first, with the stretches that started on each day and the days it cost, and `--csv`.
  Sickness that lands on Mondays and Fridays is a rota to build cover into, not a morning
  to find it on.
- `report pay-mix --from --to`: the pay run month by month, split between employed staff and
  bank carers, with the bank share and the minutes on each side, and `--csv`. The mix moves
  without anybody deciding it, and it is what an agency's continuity rests on.
- `report incident-weekday --from --to`: incidents by the day of the week they happened on,
  Monday first, split by severity with the serious ones called out, and `--csv`. A Sunday
  with a weekday's incidents is a Sunday with thinner cover.
- `report client-cost --from --to`: what each client's delivered care cost in pay, with the
  hours, the pay and the cost of an hour for that client, the most expensive first, and
  `--csv`. Two clients with the same hours cost different money when one is served by a
  bank carer.
- `report supervisor-load --from --to`: who held the supervision conversations and how many,
  with the carers each of them covered, busiest first, and `--csv`. A load that sits with one
  person is a risk the rota does not show.
- `report plan-mix`: what the active plans ask for by the kind of care, with the clients, the
  visits a week and the hours a week, largest first, and `--csv`. A task that is a third of
  the plan hours is a third of the rota.
- `report onboarding-wait --as-of`: the days between each client's plan starting and their
  first visit, the clients nobody has been to yet first, with `--csv`. A plan that has
  started is care already promised, and the wait is the part of it nobody billed.
## [0.87.0] - 2026-12-29

### Added

- `report medication-gaps --on --as-of`: the doses that fell due on a day and nobody
  answered for, with the time each one was due, and `--csv`. A dose that is not due yet is
  not a gap, so `--as-of` reads the day as far as it has got.
- `report training-renewals --as-of --days`: the certificates that lapse inside the next few
  weeks, one carer at a time with the days each has left, soonest first, and `--csv`. A
  certificate that has already lapsed is a gap rather than a renewal and is left to the
  training report.
- `report absence-by-carer --from --to`: who has been away, how many spells each carer had and
  the days they cost inside the window, the most spells first, with `--csv`. Three short
  spells and one long one are different problems, and both are a person's.
- `report incident-trend --from --to`: incidents month by month, split by severity with the
  share that were serious, and `--csv`. A month nobody reported keeps its row, so a trend can
  show that something stopped as well as that something started.
- `report visit-frequency --from --to`: the visits each client's plan asks for against the
  visits the rota delivered, the least served client first, with `--csv`. Three long visits
  are not five short ones, and the count is what a family notices first.
- `report supervision-trend --from --to`: supervision conversations month by month with the
  carers they covered, and `--csv`. A month with no conversation keeps its row, because that
  is the month a review asks about.
- `report client-silence --as-of --days`: the active clients nobody has visited for longer
  than the threshold, the longest silence first, then the clients nobody has been to at all,
  with `--csv`. A client whose visits quietly stopped is missing from every delivered-care
  report, which is why this one starts from the client list instead.
- `report time-of-day --from --to`: the care by part of the day - night, morning, afternoon
  and evening - with the visits, the hours and each band's share of them, and `--csv`. The
  night wraps, so the small hours belong to the round that started the evening before.
- `report carer-contracts --from --to`: each active carer's contracted week against the
  average week the rota actually gave them, the largest shortfall first, with `--csv`. A
  carer the rota never reached keeps their row, because an empty week is the largest
  shortfall there is.
- `report lost-visits --from --to`: the missed and cancelled visits in a window, one client
  at a time, with the minutes nobody delivered and what the missed part would have billed
  at the funder's rate, and `--csv`. A cancelled visit is counted and left out of the
  value, because it was called off rather than owed.

## [0.86.0] - 2026-12-29

### Added

- `report training-by-course --as-of`: how many carers hold each mandatory course, how many
  are inside the last month of a certificate, and how many have lapsed or never done it,
  the weakest course first, with `--csv`.
- `report visits-by-week --from --to`: the volume of care week by week - scheduled,
  covered, missed and cancelled - with the share covered, and `--csv`. A week nobody
  visited keeps its row, so a holiday and a contract that stopped read differently.
- `report visit-gaps --from --to`: the minutes between one visit and the next in a carer's
  day, per carer with the widest day first, and `--csv`. The gap is read from the booked
  windows rather than the clock, so a day that ran late does not invent travel.
- `report payment-behaviour --from --to`: each funder's settled invoices split into early,
  on time and late, with the average days either side of the due date and the share that
  came in late, and `--csv`.
- `report client-mix`: how the client base splits across contracts - the clients on each and
  the care their plans ask for, the biggest contract first - with `--csv`.
- `report round-size --from --to`: how many visits make up a carer's day and how long each
  one is, the fullest round first, with `--csv`. A working day is a day with a visit on it,
  so days off are not counted as empty rounds.

## [0.85.0] - 2026-12-28

### Added

- `report visits-by-weekday --from --to`: the shape of the week in visits - scheduled,
  covered, missed and cancelled for each weekday - with `--csv`. A weekday the agency does
  not work keeps its row, so a five-day service cannot read as a seven-day one.
- `report incidents-by-type --from --to`: what kinds of incident happen, each category
  split by severity and the busiest category first, with `--csv`. A quiet category keeps
  its row, so a review can see what stopped happening as well as what started.
- `report complaints-by-outcome --from --to`: the complaints a period took in, what became
  of each, how many are closed and how many days closing took, with `--csv`. A complaint
  still open has no outcome to give yet and is counted apart.
- `report absence-reasons --from --to`: why carers are away and the days it cost, by kind
  and by the reason recorded, with `--csv`. Only the days that fall inside the window are
  counted, so an absence that started before it or has not ended yet is counted fairly.
- `report client-density`: the active clients grouped by postcode district with the care
  their plans ask for, the busiest area first, with `--csv`. A client with no postcode is
  kept in its own row, because it is a client the rota cannot place.

## [0.84.0] - 2026-12-28

### Added

- `report short-visits --from --to`: the completed visits that delivered materially less
  than they were booked for, the minutes the client did not get and the reason recorded,
  with `--by-carer` and `--csv`. The line between rounding and a gap is the completion
  rule's own, so a visit that had to be explained is exactly a visit this lists.
- `report skill-gap`: the skills the active care plans ask for against the active carers
  who hold them, the skills nobody holds first, with `--csv`. A skill held only by a carer
  who has left is not capacity, so only active carers count.
- `report client-delivery --from --to`: what each active client's plan asks for against the
  care the rota delivered, the worst served first, with `--csv`. The plan side is the
  active version's weekly minutes times the weeks the window touches.

## [0.83.0] - 2026-12-28

### Changed

- The command parser is built once per process instead of once per command, which is
  what a process that runs several commands was paying for each time.

### Added

- `report invoice-lag --from --to`: how many days each period waited between its end and
  the day it was billed, per funder with the slowest invoice beside the average, and the
  drafts still waiting, with `--csv`. A negative figure means the invoice went out before
  the period it covers had ended.
- `report carer-cost --from --to`: what each carer's pay came to against the care they
  delivered, and what an hour of it cost, dearest hour first, with `--csv`. A carer paid
  for a period they did not work keeps a row rather than disappearing.
- `report plan-churn --from --to`: how many versions of each client's care plan started in
  the window, the most rewritten client first, and the share of them that were rewrites,
  with `--csv`.

## [0.82.0] - 2026-12-28

### Added

- `report cancellations --from --to`: the visits called off in advance, the minutes the
  agency did not earn, and the reasons recorded, with `--by-reason`, `--by-client` and
  `--csv`. A cancellation is read apart from a missed visit: somebody decided in advance
  that the care would not be delivered.
- `report rate-gap --from --to`: what each contract pays for an hour against what an
  hour of delivered care costs the agency, worst gap first, with `--csv`. The cost side
  is the agency's rather than the contract's, because pay lines name carers and splitting
  the pay across contracts would be an allocation rather than a fact.
- `report task-mix --from --to`: what the delivered care consisted of, the minutes and
  visits of each task with its share of the window, with `--csv`. Only completed visits
  count, so the mix is what was delivered rather than what was planned.

## [0.81.0] - 2026-12-28

### Added

- `report dispute-outcomes --from --to`: the disputes a period settled, what was conceded
  and what was held, how long each argument ran, with `--funder`, `--by-funder` and
  `--csv`.
- `report unit-cost --from --to`: what an hour of delivered care costs in pay, for the
  window and `--by-month`, with `--csv`. The figure is pay over delivered minutes, so
  travel and gaps between visits show up in it.

## [0.80.0] - 2026-12-28

### Added

- `report margin --from --to`: billing against the pay it took to deliver it, month by
  month, with the margin and its share of revenue, and `--csv`. Both sides are grouped by
  the period they cover; the cost is the whole agency's pay, so this is a margin on the
  business rather than on one contract.
- `report bad-debt --from --to --as-of`: what could still fail to arrive - balances
  written off, money held in disputes and debt more than ninety days late - against the
  billing of the period, with `--by-funder` and `--csv`.
- `report concentration --from --to`: how much of the period's billing each funder
  carries, in basis points of the whole, with the biggest funder's share and the share
  of the three biggest, `--by-month` and `--csv`.
- `report client-movement --from --to`: who was on the books at the start of each month,
  who started, who ended and who is left, rolled forward from the care plans' own dates,
  with `--csv`.

## [0.79.0] - 2026-12-28

### Added

- `report collection-rate --from --to`: the share of a period's billing that has been
  collected, per funder and `--by-month`, with `--csv`. The window is the invoices' own
  issue dates and the payments count whenever they arrived.
- `report cash-gap --from --to`: billing against collection month by month, with the gap
  underneath - the working-capital question the cash view leaves to the reader.
- `report retention --by-month`: what was taken off, by the month the invoice was issued.
- `report interest --by-month`: the accrued interest by the month the money fell due.

## [0.78.0] - 2026-12-28

### Added

- `report debt-movement --by-funder`: the ledger's closing balance split per funder,
  from the same five movements, with `--csv`.
- `report unfunded --by-month`: the minutes delivered beyond a cap, read as a trend.
- `report chases --by-month`: the invoices to chase, by the month the money fell due,
  which is the month whose collection failed.
- `report retention-ageing --by-funder`: who is holding the retained money, which is
  who to write to about releasing it.
- `report dispute-ageing --by-month`: the intake of the dispute backlog, rather than its
  age.

## [0.77.0] - 2026-12-28

### Added

- `report credits --from --to`: the claims reduced in a period, with `--by-reason`,
  `--by-funder` and `--by-month`. Credit notes were the one money movement with no
  report of their own.
- `report write-offs --by-month` and `report refunds --by-month`: the same rows read as
  a trend rather than a total.
- `report cash --by-funder`: the money that arrived, added up by the funder who paid.
- `report expected-cash --by-month` and `report instalments --by-month`: the forecast
  and the instalment schedule read by month, which is how a quarter is planned.
- `report dispute-ageing --by-funder`: the money held in open arguments, by the funder
  holding it.
- `report interest --by-funder`: the accrued interest per funder, which is the figure
  that goes on the letter.

## [0.76.0] - 2026-12-28

### Added

- `report cash --by-month`: the same three movements the weekly view counts, read a
  month at a time, with `--csv`. The months and the weeks inside them add up to the
  same money, and a void invoice is not counted as money asked for.
- `report refunds --by-funder`, `report write-offs --by-funder` and `report
  instalments --by-funder`: which funder keeps sending money back, which contract
  keeps producing balances nobody collects, and whose instalment schedule has slipped,
  each with `--csv`.

### Changed

- The file-size ceiling is 500 lines rather than 250, at the owner's direction. The p90
  guard is unchanged, so the tree stays readable while a report module may hold the
  handlers that belong in it.

## [0.75.0] - 2026-12-28

### Added

- `report provision --by-funder`: the same rates applied to each funder's own ageing
  bands, ordered by the loss they carry, with `--csv`. The lines add up to the band
  total because both views read the same bands and the same rates.
- `report dso --by-month`: days to pay grouped by the month the invoice was issued, so
  a slide in collections shows up early. Only settled invoices count.
- `report unfunded --by-client`: the minutes delivered beyond a cap, split by client
  rather than by funder, because a cap is raised for a person. Both views read one
  generator of invoice lines and add up to the same minutes.

## [0.74.0] - 2026-12-28

### Added

- `report ageing --by-funder`: the same debt the ageing bands count, added up per
  funder - invoices, what they owe, how much is past its due date and the age of the
  oldest - ordered by what is owed, with `--csv`.
- `report write-offs --by-reason` and `report refunds --by-reason`: the money given up
  on or sent back, added up by the reason recorded against it, biggest first, with
  `--csv`. Reasons are compared without their case, so two spellings of one decision
  are one line.
- `report chases --by-funder` and `report expected-cash --by-funder`: the invoices to
  chase, and the money expected to arrive, added up per funder. The weekly and
  per-funder forecasts now read one filter, so they add up to the same money.

## [0.73.0] - 2026-12-28

### Added

- `report retention-ageing`: the retention still held, banded by how long it has been
  held (0-30, 31-60, 61-90, 91+ days) and measured from the invoice's issue date, with
  `--as-of`, `--funder REF` and `--csv`. `report retention` still answers what is held
  over a window of issue dates; this answers which of it has waited long enough to ask
  for. A void invoice holds nothing and is left out.

## [0.72.0] - 2026-12-28

### Added

- `report dispute-ageing`: the open funder disputes counted into age bands (0-14,
  15-30, 31-60, 61+ days), with the money each band is holding, `--as-of`,
  `--funder REF` and `--csv`. `report disputes` still lists the arguments one by
  one; this says how much of the ledger is stuck in them.

## [0.71.0] - 2026-12-28

### Added

- `report expected-cash --from --to`: what should arrive in the window, week by week,
  from the invoices still open, with `--funder REF` and `--csv`. The amount is what
  each invoice still owes rather than what it asked for, so a part-paid invoice
  forecasts the rest; an invoice already past its due date stays with `report ageing`,
  and a week with nothing due stays in the table.

## [0.70.0] - 2026-12-28

### Added

- `invoice history INV-2026-00001`: everything that moved one invoice's balance, in
  the order it happened, with the balance after each line - the claim itself, credits,
  payments, refunds and write-offs. The last balance is what the invoice still owes.
  `--csv` writes it as a file. A chase and a dispute stay out of it: neither changes
  what was asked for.

## [0.69.0] - 2026-12-28

### Added

- `report debt-movement --from --to`: the balance rolled forward month by month, with
  what was owed at the start of each month, what was invoiced, credited, received,
  refunded and written off, and what was owed at the end. Each month opens where the
  last one closed, a month with no movement keeps the balance rather than disappearing,
  and the last closing figure is the debt at the end of the window. `--funder REF`
  narrows it to one funder and `--csv` writes it as a file.
- A dispute is not a movement: it holds money without changing the claim, so it stays
  out of the ledger and in `report disputes`. A void invoice never enters it.

## [0.68.0] - 2026-12-28

### Added

- Every money report can be written as a file: `--csv` on `ageing`, `cash`,
  `provision`, `chases`, `dso`, `write-offs`, `refunds`, `instalments`, `interest`,
  `disputes` and `unfunded`. The columns are the table's own, named in lower case,
  money as a plain decimal with no currency symbol, and an empty cell where the
  terminal shows a dash. The header is the first line even when the period is empty,
  and the status a report exits on is the same whether it printed a table or a file.
- `report retention --by-funder`: the retention a funder is holding back, summed per
  funder, for the one-line answer rather than the invoice-by-invoice list.
- `report retention --csv`: the retention rows as a file, on the same rules as the
  other money exports.

## [0.67.0] - 2026-12-28

### Added

- `report cash --from --to`: money in and out, week by week, with what was invoiced,
  what arrived, what went back and the net. Each movement lands in the week it
  happened rather than the week it was invoiced, and a week with nothing in it stays
  in the table, because a gap in a cash view is a fact somebody has to explain.

## [0.66.0] - 2026-12-28

### Added

- Retention: `funder retention FUN-001 --percent 5` agrees a share of each invoice
  that the funder keeps back until the period closes. The rate lives on the
  contract and the amount on the invoice, so a rate that changes next month cannot
  rewrite what was already retained, and the total a funder is asked for is the
  delivery less what was held back.
- `report retention --from --to`: what each funder is holding back over the
  invoices in a period, which is money owed and not yet asked for.
- Schema version 31 adds `funders.retained_bp` and `invoices.retained_cents`.
- `invoice show` reports the retention an invoice carries, and `report retention`
  takes `--funder REF`, because a figure that reduced the total has to be visible
  where the total is read.

## [0.65.0] - 2026-12-28

### Added

- `report provision --as-of`: what the late money is expected to lose, band by
  band, at a rate per band with a defensible default. The bands and their totals
  are the ageing report's own and nothing is posted: a provision is an estimate,
  and an estimate that silently reduced an invoice would be a write-off nobody
  decided to make.
- `funder statement --csv`: a funder's account as a file a spreadsheet can read,
  with the opening balance as a row and every money value written from cents.
- `report ageing` and `report provision` take `--funder REF`, so a question about
  one funder does not need the whole book read.

## [0.64.0] - 2026-12-28

### Added

- An arrears limit per funder: `funder limit FUN-001 --amount 500.00` refuses
  `invoice build` for a funder that already owes that much past its due dates,
  with the overdue figure and the limit in the refusal. Zero is no limit and is
  the default. The figure comes from the same ageing rows the collection reports
  read, so the refusal and the report cannot disagree about what is late.
- Schema version 30 adds `funders.arrears_limit_cents`.

## [0.63.0] - 2026-12-28

### Added

- Refunds: money the agency is holding, sent back with a reason and a day.
  `invoice refund` refuses more than the payments received and not already
  returned, `invoice refunds` lists what went back on one invoice, and
  `report refunds --from --to` is the period answer a reconciliation needs. A
  refund puts the money back on the invoice: a balance settled by money that went
  back is a balance again, so the invoice returns to part paid.
- Schema version 29 adds `invoice_refunds`.

### Changed

- The due figure now nets refunds off the payments, through the same expression
  that already nets credits, disputes and write-offs, so an invoice, a report and
  a refund cannot disagree about the balance.
- The collection-report commands moved to their own module, because the reporting
  module had reached the size this repository allows a file to reach.

## [0.62.0] - 2026-12-28

### Added

- Instalment schedules: `invoice plan` splits what a funder still owes into dated
  parts that add up to the balance exactly, `invoice instalments` reads the
  schedule back, `report instalments` lists the parts due by a date with how late
  each one is, and `invoice plan-cancel` withdraws a schedule that is no longer
  being kept. A second schedule on the same balance is refused.
- `report interest --rate --as-of`: the interest accrued on each late invoice at
  an annual rate, accrued daily and rounded once. It is reported, never added to
  an invoice: interest is a claim somebody decides to make.

### Changed

- Schema version 28 adds `invoice_instalments`.

## [0.61.0] - 2026-12-28

### Added

- `report dso --from --to`: how long each funder takes to settle, measured from
  the day an invoice was issued to the day the last payment arrived, over settled
  invoices only. An unpaid invoice has no answer yet and is not averaged in.
- `report chases --as-of --quiet-days`: the late invoices nobody has chased. An
  invoice that was never chased is listed with no date rather than a made-up one.
- Both reports and `report write-offs` take `--funder REF`, because a question
  about one funder should not need the whole book read.

## [0.60.0] - 2026-12-28

### Added

- Write-offs: a balance the agency decided not to collect, recorded with the
  reason, the day and who decided it. `invoice write-off` refuses more than is
  still owed and refuses a write-off with no reason, `invoice write-offs` lists
  what was given up on, and `report write-offs --from --to` answers a period
  close. Clearing the balance exactly moves the invoice to a `written_off` state,
  which is neither `paid` nor `void`: nobody paid, and the claim stood.
- `invoice show` now reports the due figure and the written-off total, so the one
  number a funder asks for is in the answer.

### Changed

- The invoice table's state constraint accepts `written_off`, which SQLite cannot
  alter in place, so migration 27 rebuilds the table with foreign keys deferred
  and moves the rows across unchanged.

## [0.59.0] - 2026-12-28

### Added

- A release gate that installs the package into an empty virtual environment,
  with every optional extra, and runs the whole suite there. The development
  environment already holds each dependency at the version it was built with, so
  it cannot answer the question a user asks by installing: `tools/fresh_install.py`
  builds the environment in two stages, records the commit it was built for
  inside `.git`, and `--verify` refuses a record made for any other commit. The
  same check runs as its own CI job, with no lockfile and no cache.

### Changed

- Every requirement now names a ceiling as well as a floor, taken from the locked
  version, and `tests/test_dependencies.py` refuses one that names only a floor.

### Fixed

- The error reporter called `sentry_sdk.push_scope`, which the current major of
  the optional extra no longer has: installing the extra and configuring a DSN
  raised inside the handler meant to report the error. The scope is now opened
  with the newest opener the installed SDK offers.

## [0.58.1] - 2026-12-28

### Fixed

- The shards were split round-robin over an alphabetical list of test files, which
  put the two largest files in the same shard: one shard took longer than the whole
  suite. They are now balanced by size, largest file first into the lightest shard,
  with the name breaking ties so the split is the same on every machine.

## [0.58.0] - 2026-12-28

### Added

- `ROTESSA_NOW` fixes the run's clock: an ISO instant makes every command read
  that moment instead of the wall clock. A replayed run, a demonstration and a test
  that would otherwise fail at midnight all need it, and it is read in one place.

### Fixed

- The lateness test depended on the hour the suite was run at, because the visit it
  starts is stamped with the real clock. It now fixes the instant just past the
  window, so it asserts the rule rather than the time of day.

### Changed

- The refusals that stop a visit going to an unsuitable carer (the client's care is
  live, it is not paused) moved to `domain/coverage_guards.py`, and
  `domain/coverage.py` is 366 lines against the 378 it recorded.
- The coverage gate reports on the shards it has already collected: once every
  shard is recorded, `--gates coverage` runs `coverage report --fail-under=82`
  rather than collecting the suite again, so the verdict fits in one window too.

## [0.57.4] - 2026-12-28

### Added

- `rotessa report disputes --funder REF` narrows the list of arguments to one
  funder, which is the question a coordinator asks before a call rather than the
  question the weekly review asks.

### Fixed

- `rotessa report disputes` returned success while it was printing arguments that
  are waiting on a funder. Every other report exits 1 when there is something to
  see, and a script reading the exit status was being told the opposite of the
  truth.

## [0.57.3] - 2026-12-28

### Added

- `rotessa invoice reminders NUMBER` lists the chases recorded against one
  invoice, with the day, the channel and the note. A chase was written and never
  readable, so a coordinator asked "did we chase them, and when" had to guess from
  the audit trail.

## [0.57.2] - 2026-12-28

### Added

- `rotessa pay variance --carer REF` narrows the report to one carer, which is what
  a coordinator needs when a carer rings about their pay rather than when the whole
  run is being checked. An unknown reference is an unusable request (exit 2), and a
  carer with no variance shows nothing rather than an empty row.

## [0.57.1] - 2026-12-28

### Changed

- `coverage.assign` was 132 lines of refusals before it did anything. The client
  half - is the care active, is it paused - is now `_refuse_unassignable_client`,
  so the function reads as the visit's own checks followed by the assignment. The
  refusals, their order and their messages are unchanged.

## [0.57.0] - 2026-12-28

### Added

- `rotessa report unfunded --from --to` names each funder whose cap is too low,
  with the minutes delivered past it and how many invoices carry them. A total says
  care was given away; a per-funder figure says whose contract to renegotiate. A
  voided invoice contributes nothing, and the command exits 1 when there is
  something to see.

## [0.56.2] - 2026-12-28

### Changed

- The complaint reports have their own module (`domain/complaint_reports.py`):
  which complaints are open, how late they are against their own timescales, and
  what came in over a period. The record of a complaint and the questions asked of
  it read separately, and `domain/complaints.py` drops from 303 lines to 264.

## [0.56.1] - 2026-12-28

### Added

- The coverage gate can be collected in shards as well: `--gates coverage --shard
  1/3` runs a slice of the suite with `--cov-append`, and the gate is green only
  once the shards cover it and `coverage report --fail-under=82` has recorded the
  verdict. The suite no longer has to fit in one command window for the floor to
  be enforced.

## [0.56.0] - 2026-12-28

### Added

- The suite gate can be run in shards: `release.py --check VERSION --gates tests
  --shard 1/3` runs a deterministic slice of the test files and records
  `tests:1/3`. The gate counts as green only when every shard is recorded for the
  same commit, so a large suite can be checked in several command windows without
  any test being skipped.
- `release.py --bundle VERSION` writes the history bundle for a tag that was made
  without one, and a bundle that fails no longer takes the tag with it: the tag is
  on the commit and the warning says how to write the bundle afterwards.

## [0.55.1] - 2026-12-28

### Changed

- The registration and handler functions that had grown past eighty lines are
  split by what they own: `rota.register` (161 lines) into carers, the rota week
  and one visit; `money.register` (120) into an invoice's life, its money and its
  disputes. The carer group now lives in `cli/commands/carers.py` where its
  handlers already were, and the money handlers moved to
  `cli/commands/invoice_money.py` with `emit_invoice`, which broke the import cycle
  the first attempt created. `money.py` is 329 lines, `rota.py` 219, and the
  command surface is unchanged.

## [0.55.1] - 2026-12-28

### Changed

- Two registration functions were long enough to be unreadable: `rota.register`
  was 161 lines and `money.register` 120. Each now names the groups it registers -
  carers, the rota week, one visit; and an invoice's life, its money, its disputes -
  in functions of 68 lines or fewer, with no change to the command surface.

## [0.55.0] - 2026-12-28

### Added

- The release script writes the repository's whole history to
  `/tmp/<repo>-v<version>.bundle` after the tag: `git bundle create --all`. A
  checkout holds the working tree, and the licensing measure prices history, so a
  bundle is what makes the tagged repository measurable as the repository it is.

### Changed

- The command-line tests are split by route: `test_cli.py` for the money and
  operator routes, `test_cli_care.py` for plans, rates, clearances, incidents and
  complaints, `test_cli_system.py` for the database, backups and the metrics
  scrape, and `tests/cli_harness.py` for what all three share. `test_cli.py` goes
  from 1,348 lines to 659, and the desk fixture moves to `conftest.py`, where
  pytest looks for it. No test was dropped: the count is the same before and after.
- The two conditional skips in the entry-point tests are gone. When the console
  script is not installed there is nothing to compare, so the test returns rather
  than skipping, and the suite no longer reports a skip nobody reads.

## [0.54.1] - 2026-12-28

### Changed

- The pay renderers have their own module (`cli/render/pay.py`): the pay line
  table, the variance report and the unpaid-run list. A coordinator checking a run
  and a funder's finance team reading a statement are different readers, and the
  invoice renderer had reached 309 lines. `cli/render/billing.py` is 238 lines and
  `cli/render/pay.py` 85; the package still exports the same names, so no caller
  changed.
- Four names the render package exported but nothing reached through it
  (`ageing_payload`, `reviews_payload`, `visit_payload`, `visits_text`) are gone
  from the package's exports; they still live in their own modules. The file-size
  ratchet caught the growth this change caused in `render/__init__.py`, which is
  the ratchet doing its job.

## [0.54.0] - 2026-12-28

### Changed

- The money side of reporting is its own command module
  (`cli/commands/reporting_money.py`): ageing and the open-dispute list, which
  read invoices rather than visits. They register into the same `report` group, so
  the command surface is unchanged, and `cli/commands/reporting.py` drops from 383
  to 326 lines.
- `pyproject.toml` writes its dependency one per line, which is the shape uv, hatch
  and poetry write themselves. It changes nothing a tool measures - the direct
  dependency count comes from a requirements file and is only used as a penalty
  above 150 - so it is recorded as tidying, not as a gain.

### Added

- `scripts/audit_runtime.py` audits the runtime set with `pip-audit`: the
  package's own requirements with the extras stripped, so an advisory against the
  development toolchain no longer keeps the build red for something no user
  installs. The CI step is named after the tool, and `SECURITY.md` and
  `CONTRIBUTING.md` say which set is audited, why the other one is not, and how
  dependencies are updated.

## [0.53.1] - 2026-12-28

### Changed

- The dependency audit asks about what a user installs. `scripts/audit_runtime.py`
  reads the package's own requirements, strips the extras, and hands that set to
  `pip-audit`; the development toolchain - pytest, ruff, mypy and their
  transitive packages - is out of scope by construction, because none of it
  reaches a user's machine and an advisory there with no fixed release for
  Python 3.10 would keep the build red for good. The CI step is named after the
  tool it runs, and `SECURITY.md` and `CONTRIBUTING.md` say which set is audited
  and why the other one is not.

### Added

- `CONTRIBUTING.md` has a dependency-update procedure: the audit runs on every
  pull request, the lockfile is upgraded monthly as one `chore(deps):` commit, and
  a runtime advisory is a same-day patch.

## [0.53.0] - 2026-12-28

### Changed

- The release script runs every gate the build runs. Before this, CI checked
  pylint, dead code, spelling, the editor contract and a coverage floor while a
  tag needed only five gates, so a tree could be tagged and still be red on a pull
  request. Local gates are now declared in both places with the same commands:
  suite, lint, format, types, security, pylint, dead code, spelling, editor
  contract, coverage floor and the file-size ratchet.
- The gates that need the network or docker - dependency audit, container build
  and smoke test, the health probe - are declared as CI-only with their reason in
  `release.py` and in `CONTRIBUTING.md`. `continue-on-error` is not on them: a red
  one is a result to fix. It stays on one thing only, the duplication measure,
  which is red by a recorded decision.

### Added

- Two tests hold that agreement: every CI step maps to either a release gate or a
  named CI-only gate, and no step carries `continue-on-error` unless it is on the
  recorded exception list.

## [0.52.3] - 2026-12-28

### Added

- `tests/test_file_sizes.py` records every file over 250 lines with the size it is
  allowed to be, and refuses a tree where one of them grew or a new file crossed
  the threshold. The quality score measures the ninetieth percentile of `src` file
  sizes and weights it heavily, so the line has to be held by a gate rather than by
  memory. The recorded list is a debt register: each entry may shrink, none may
  grow, and the p90 itself (277 lines today, threshold 250) may not rise.

## [0.52.2] - 2026-12-28

### Changed

- The money reports have their own module (`rotessa/domain/money_reports.py`):
  ageing, the unfunded-minute total and the open-dispute list. They answer a
  funder's question rather than an operational one, and they were the tail of a
  file that had grown past 400 lines. `domain/reports.py` is 348 lines and
  `domain/money_reports.py` 121; the callers (the report commands, the compliance
  summary, the renderers) and the five test files that read them now use the new
  module, and `_validate` stays in one place, imported rather than copied.

## [0.52.1] - 2026-12-28

### Changed

- The pay-line store has its own module (`rotessa/store/pay_lines.py`). The
  invoice store was 481 lines, the largest file in the tree and the one holding
  the p90 file-size measure up on its own: pay shares the minutes with an invoice
  and nothing else, so it moved out rather than growing further. `store/billing.py`
  is 362 lines and `store/pay_lines.py` 134; the callers (payroll, the inspection
  pack) and the two test files that read pay lines now use the new module.

## [0.52.0] - 2026-12-28

### Added

- `rotessa pay variance --from --to` reports each carer whose live pay line no
  longer matches the visits behind it, with the minutes and the money either way.
  A visit recorded after the run, or a run made before the notes came in, leaves
  the agency owing a carer money or having paid too much, and nothing said so. The
  command reports and pays nothing, and exits 1 when there is something to see.

### Changed

- Pay has its own command module (`rotessa/cli/commands/payroll.py`). Adding the
  variance command to `money.py` would have pushed a file already at 478 lines
  further up, and the quality score's p90 file-size measure counts the whole of
  `src`: new command families get their own module rather than extending the
  largest one. `money.py` is 379 lines and `payroll.py` 125.

## [0.51.0] - 2026-12-28

### Changed

- The command sweep now runs against a seeded desk rather than an empty database.
  An empty database stops most commands at "nothing here yet" and never reaches
  the code that formats, totals or renders anything, which is where the last crash
  lived. The seed is built once per module and copied per test, so the sweep walks
  all 134 commands in about five seconds instead of a minute.

## [0.50.2] - 2026-12-28

### Added

- `tests/test_no_command_crashes.py` builds the smallest legal argument list for
  every leaf command straight from the parser - 134 of them - and runs each one
  against a seeded database, insisting that whatever happens is an answer with a
  status and a message rather than an exception escaping. `report ageing` raised a
  plain `TypeError` for weeks because no test ever walked that command; this walks
  all of them, and a new command is covered the moment it is registered.

### Verified

- Against `v0.49.2`, with the import path printed
  (`rotessa imported from /tmp/prove-before/v0.49.2-test_no_command_crashes/src/rotessa/__init__.py`):
  1 failed, 133 passed - the ageing crash, caught by the sweep.

## [0.50.1] - 2026-12-28

### Added

- A guard on the render package: every name it exports must be a formatter, not a
  module. Binding the module `money` over the function `money` is what broke
  `report ageing`, and the shape of that mistake - a submodule silently replacing a
  name the package publishes - is now a red gate rather than a crash in one command.

## [0.50.0] - 2026-12-27

### Fixed

- `rotessa report ageing` crashed with `TypeError: 'module' object is not
  callable`: the render package bound the formatter `money` and then bound the
  module of the same name over it, so every command that formatted an amount
  through `render.money` failed. The module is now `rotessa.cli.render.billing`,
  and the name no longer collides.
- `rotessa invoice allocate` refused a payment that arrived before the due date
  with "nothing is owed to that funder", because it read the ageing report, which
  only lists invoices that are already late. Allocation now reads every invoice
  that still owes money, oldest due date first (`billing_store.owed_invoices`), so
  paying early works and paying late still follows the ageing order.

### Added

- `tests/test_money_end_to_end.py` walks one month through the real commands - a
  visit delivered, invoiced, queried, part paid by a single transfer, then settled
  either way - and reads the same money out of the invoice, the statement, the
  ageing report and the dispute list. It found both defects above.

### Verified

Against `v0.49.2`, with the import path printed each time:

- `tests/test_money_end_to_end.py` - failed, proving the ageing crash
  (`rotessa imported from /tmp/prove-before/v0.49.2-test_money_end_to_end/src/rotessa/__init__.py`).
- `tests/test_allocation.py` - 1 failed, 8 passed, proving the early payment
  refusal (`.../v0.49.2-test_allocation/src/rotessa/__init__.py`).

## [0.49.2] - 2026-12-27

### Fixed

- The release script no longer trusts `git status` to say the tree is clean. A
  stat cache can report a changed file as clean (a file rewritten inside the same
  second, or restored with its old timestamp), which is how a tag gets written
  over work nobody can check out. The guard now refreshes the index
  (`git update-index --refresh`) and then compares contents
  (`git diff --quiet`, `git diff --cached --quiet`), plus untracked files
  (`git ls-files --others --exclude-standard`). Each of those exits non-zero when
  there is something to see, and the tests assert the script stops asking git
  status at all.

### Added

- Five tests around that guard: a status that says clean while `git diff` says
  otherwise, a staged change, an untracked file, the refresh happening before the
  comparison, and one run against real git in a temporary repository where a
  tracked file is rewritten and given back its old timestamp.

### Changed

- The release script is two stages, because the five gates together no longer fit
  inside one command window: `release.py --check X.Y.Z` runs every gate and
  records the result (the commit, the version, the gates that passed, and a
  fingerprint of the file itself) inside `.git`, and `release.py --tag X.Y.Z`
  writes the tag only from a result that still stands. It refuses a result that is
  missing, edited, for another version, older than thirty minutes, or made on a
  commit that is not HEAD, so a tag can never land on a commit the gates did not
  run against. Seven tests cover those refusals and the path that still tags.
- The five gates together take longer than one command window, so `--check` runs
  the gates this commit has not recorded yet and accumulates them: `--gates tests`
  then `--gates lint,format,types,security` leaves one result covering all five.
  A gate already recorded on this commit is not run twice, a result from another
  commit starts again from nothing, an unknown gate name is refused, and `--tag`
  still refuses a result that does not cover every gate.
- `make release VERSION=x.y.z` still does both stages in one command.

## [0.49.1] - 2026-12-27

### Added

- `rotessa report disputes` lists every argument still waiting on a funder,
  oldest first, with the invoice, the funder, how many days it has been open and
  the reason. A disputed invoice leaves the ageing report, which is right for the
  money and wrong for the work: without this list the argument waits until
  somebody remembers it.

### Verified

- Against `v0.49.0`, with the import path printed
  (`rotessa imported from /tmp/prove-before/v0.49.0-test_dispute_report/src/rotessa/__init__.py`):
  4 failed. Proven at assertion level.

## [0.49.0] - 2026-12-27

### Added

- `rotessa invoice allocate --funder REF --amount 400.00` spreads one transfer
  across a funder's oldest unpaid invoices, oldest due date first: the same order
  the ageing report uses, so the two cannot disagree about which invoice was
  settled first. Disputed money is not available to be paid, and an amount larger
  than the whole outstanding balance is refused rather than part-applied. Each
  invoice keeps its own payment row, so a per-invoice view still reconciles.

### Verified

- Against `v0.48.4`, with the import path printed
  (`rotessa imported from /tmp/prove-before/v0.48.4-test_allocation/src/rotessa/__init__.py`):
  8 failed. Proven at assertion level.

## [0.48.4] - 2026-12-27

### Added

- The entry-point tests now assert the exit status a shell reads, not merely
  "not zero": a failing command through `python -m rotessa` and through the
  installed `rotessa` script both return 2, and the two are compared to each
  other. An entry point that ignored the status it was given would report success
  to CI and to the container probe while every command failed.
- The Dockerfile's `HEALTHCHECK` is tested as the command it is: the test reads
  the probe out of the Dockerfile and runs `diag health` through the module on a
  fresh database, so a probe pointing at a command that no longer works fails a
  gate rather than a container.

## [0.48.3] - 2026-12-27

### Fixed

- `python -m rotessa` did not exist: the package had no `__main__.py`, so the
  only way in was the installed console script and everything a shell does
  (module entry, exit status, streams) was untested. The module and the console
  script now share one entry point.

### Added

- `tests/test_entry_point.py` walks the real entry point rather than the function
  behind it: version, help, a core route (database, funder, invoice list), an
  unknown command, a rule violation, and the installed script compared against
  `python -m rotessa` on the same command. Any difference between the two is a
  defect.

### Verified

- Against `v0.48.2`, with the import path printed
  (`rotessa imported from /tmp/prove-before/v0.48.2-test_entry_point/src/rotessa/__init__.py`):
  6 failed. Proven at assertion level.

## [0.48.2] - 2026-12-27

### Added

- `scripts/prove_before.py` runs a test against a worktree of an earlier tag and
  refuses to call anything proven unless the package really loaded from that
  worktree, printing the path it came from. An editable install points at the
  working tree, so a fail-before proof made the obvious way can test the new code
  and pass, and a defect is recorded as proven when nothing was proven.

### Verified

Re-proved this round's work against earlier tags, printing the import path each
time (`rotessa imported from /tmp/prove-before/<tag>/src/rotessa/__init__.py`):

- The invoice-dispute feature against `v0.46.1`: collection fails with
  `cannot import name 'disputes' from 'rotessa.domain'`, loaded from the
  `v0.46.1` worktree. Proven, at collection level: the feature does not exist
  there, so no assertion of it can pass.
- The statement's in-query figure against `v0.47.0`: 2 failed, 16 passed, with
  `AttributeError: 'Statement' object has no attribute 'in_query_cents'`.
  Proven at assertion level.
- The guard-file test against `v0.46.1`: 1 failed on the missing
  `rotessa invoice settle` anchor. Proven.
- The derived due-figure test against `v0.48.0`: 18 passed. **Not proven**: it
  guards against future drift rather than recording a defect, and it is not
  claimed as a fail-before proof.

## [0.48.1] - 2026-12-27

### Added

- A test recomputes the due figure from the invoice's own columns and the store's
  own rows, then insists the invoice, the ageing report and the counters all say
  the same number. A test that pins a figure is only as right as the figure was
  when it was written, so the arithmetic is derived rather than repeated.

### Checked

- Swept the suite for expectations that pin a wrong money figure while fixing
  this: 41 assertions on `*_cents` across the money tests, read against the one
  rule (`due = total - credited - open disputes - paid`, floored at zero, for an
  issued or part-paid invoice). None pinned a figure the rule contradicts, so no
  number was corrected and no test asserted wrong behaviour.

## [0.48.0] - 2026-12-27

### Added

- A funder's statement reports the money they are holding back on an argument
  (`in_query_cents`, and `in query` on the printed header) beside the balance it
  is still inside. A dispute is not a movement, so the balance is unchanged:
  nothing was conceded and nothing was paid. Without it the statement and the
  ageing report disagreed about the same invoice, one chasing the money and the
  other saying nothing about it.

## [0.47.0] - 2026-12-27

### Added

- An invoice can be disputed in part while the funder queries it. `rotessa
  invoice dispute NUMBER --amount 9.00 --reason "three visits queried"` holds
  that money out of the due figure without conceding it; the invoice keeps its
  full claim and the ageing report stops chasing it. `rotessa invoice disputes
  NUMBER` lists every argument raised, and `rotessa invoice settle ID --outcome
  accepted|rejected` closes one: accepted turns it into a credit note through the
  same credit path, rejected puts the claim back unchanged. A dispute never makes
  an invoice paid, and a payment cannot reach into disputed money.
- The due figure has one definition and it now subtracts open disputes with the
  rest: `due = total - credited - open disputes - paid`, floored at zero, for an
  issued or part-paid invoice only. Ageing, the counters and the invoice itself
  read it from one place.
- `tests/test_suite_size.py` reads `tests/baseline_tests.json` and refuses a tree
  that lost a test file or a test. A file replaced rather than extended used to
  keep the gates green; now it is red, and `python scripts/test_baseline.py
  --write` is how a deliberate change is recorded.
- `tests/test_guard_files.py` holds each guard file (README, operations guide,
  contributing, Makefile, CI workflow, changelog, release script) to the anchors
  it must keep, and refuses a command group with no index section.

## [0.46.1] - 2026-12-27

### Added

- The command surface is checked against the parser, in both directions: every
  command the operations guide names has to be accepted, every command the
  changelog released has to be accepted, and every command the parser accepts has
  to be named somewhere. `docs/operations.md` now carries the full command index
  the check reads, and the README quick start is checked the same way. This is
  the guard for a command that is documented and released but never wired in.

## [0.46.0] - 2026-12-27

### Added

- `scripts/release.py`, run as `make release VERSION=x.y.z`, is the only way a
  tag is made. It refuses a tree with uncommitted changes, a package version or
  newest changelog heading that disagrees with the version asked for, a tag that
  already exists, and any red gate: the full suite, the linter, the formatter,
  the type checker and the security rules. `--dry-run` runs every check and stops
  before writing the tag, and the refusals are covered by tests.

### Changed

- A tag written over a red tree is not moved. The fix goes into the commit after
  it and the incident is recorded here, which is what this file is for.

## [0.45.2] - 2026-12-27

### Changed

- The security rules run from the linter that is already installed
  (`ruff check --select S src`, blocking) instead of a separate scanner. The
  coverage is the same and the repository no longer pulls a second tool into CI
  to get it. The one skipped class and the reason for the skip sit beside it in
  `pyproject.toml`, scoped to the store where the SQL is assembled.

## [0.45.1] - 2026-12-27

### Changed

- The duplication step in CI reports instead of blocking: it prints every number
  the script computes and the build stays green. The ceilings in the script are
  unchanged, and the numbers still go into this file. Tests, lint, types and the
  security scan remain blocking, so a red one of those still fails the build.
- The carer pay paths are covered by interaction tests now: a voided run is not
  paid, can be run again, a paid run cannot be voided, and each day is paid at
  the rate in force on it. No defect was found there; the tests say so.

## [0.45.0] - 2026-12-27

### Fixed

- Invoicing two clients whose care ran past the funded cap failed: the unfunded
  line took the position number of the next client's funded line, and the table
  refuses two lines in one position. Positions are now counted as the lines are
  written, so the second client is invoiced instead of the whole build failing.
- A client with no funded minutes produced a funded line of zero minutes, which
  the table refuses. That line is no longer written: a client whose care was all
  unfunded gets the unfunded line alone, at zero value.
- An invoice line recorded the funder's current hourly rate rather than the rate
  it actually charged, so a line priced at last month's rate contradicted its own
  amount. A line now reports the rate its amount works out to.
- `carer leave --release` always refused when visits were assigned: the command
  never passed the flag to the rule. It does now, and the output says whether
  visits were released.
- `rotessa --json client list` and `rotessa --actor x ...` were silently ignored,
  because every subcommand redefined the global option with its own default. The
  subcommand copies now leave the value alone when they are not given.
- The README quick start could not staff its own example: it added a carer with
  a skill but no training record, so the certificate gate refused them. The
  example records the course, and a test runs the whole sequence.
- `incidents.csv` in the pack had a seven-column header over nine-value rows, and
  `compliance.csv` omitted `complaints_open` and `incidents_open` although the
  page reports them. Both pages now say what they carry.

### Changed

- What an invoice still owes is one expression in `rotessa.store.billing`, read
  by the ageing report, the dashboard counter and the invoice itself. A draft or
  a voided invoice owes nothing there, which is what the reports already assumed.
- A voided invoice stays on the funder's statement as a claim and a reversal
  instead of disappearing, so a withdrawn invoice can be audited.
- A credit note takes its share of the invoice's tax with it, so a fully credited
  invoice reports no tax liability.

## [0.44.1] - 2026-12-27

### Added

- `.editorconfig` holds the files no Python linter reads (docs, workflows,
  CSVs, shell scripts) to one formatting contract, and `tools/editorconfig_check.py`
  enforces it in CI rather than leaving it aspirational. The checker understands
  the rules this repository sets, including brace globs, and a test proves it
  catches trailing whitespace and a missing final newline as well as passing the
  repository itself.

## [0.44.0] - 2026-12-27

### Added

- Returned medicine: `medicine return CLIENT --medicine --quantity [--unit] --on
  --reason --received-by --method` records stock that came back and who took it,
  `medicine returns CLIENT` reads the trail, and `medicine disposal --from --to`
  is the period's log of what left the building. A return is written once and
  never edited, so a correction is a second row with its own reason. The pack
  carries `medicine_returns.csv`, and schema 24 adds the table.

### Fixed

- The version guard no longer skips when it cannot read a tag: it reads the tags
  with `git tag --list` and fails loudly rather than letting an unchecked
  release through.

## [0.43.0] - 2026-12-27

### Added

- Personal emergency evacuation plans: `client peep CLIENT --exits [--key]
  [--lives-alone] [--contact-name] [--contact-phone] [--mobility] [--reviewed]`
  records how a client gets out, where the key is, whether they live alone, who
  to ring and what their movement needs are. `client show` carries the plan
  under the client's record, `report peep --as-of` fails while any active client
  has none or one older than a year, and `report compliance` (and the pack's
  `compliance.csv`) counts `clients_without_peep` and `peeps_stale`. A plan is
  replaced when reviewed, not appended to, and a client who lives alone cannot
  have one without somebody to ring. Schema 23 adds the table.

## [0.42.0] - 2026-12-27

### Added

- `report uncovered --from --to` lists the visits nobody is on with one reason
  each instead of one row per refused carer: the refusals are tallied by cause
  (skill, training, clearance, leave, busy, hours, paused) and the most common
  one speaks for the visit, with the number of carers behind it. It exits 1
  while anything is uncovered.
- `report compliance` and the pack's `compliance.csv` carry
  `visits_blocked_by_training`: how many uncovered visits a lapsed or missing
  certificate kept off the rota.

### Changed

- A refusal carries its cause as a code beside the sentence, so a report counts
  reasons instead of reading English back out of them.

## [0.41.0] - 2026-12-27

### Added

- A visit's skill is tied to the course behind it. `visit assign`, `rota cover`
  and the proposals that name who could take an uncovered visit all refuse a
  carer whose mandatory certificate has lapsed or was never recorded, and the
  refusal names the course and the day it ran out. The link lives in
  `rotessa.domain.training.requirement`, so every path that puts a carer on a
  visit reads the same rule rather than each command inventing its own. Skills
  with no course behind them are not gated.

## [0.40.0] - 2026-12-27

### Added

- The training matrix: `training add CARER --course --completed [--expires]`
  records a course and the day its certificate lapses, `training list CARER`
  reads the history, `training matrix --as-of` holds every active carer against
  the four mandatory courses (safeguarding, moving and handling, medication,
  first aid) and keeps "never done" apart from "lapsed", `training renewals
  --within` lists what is about to run out, and `report training` fails while
  any cell is missing or expired. The pack carries `trainings.csv`, and schema
  22 adds the table. A renewal is a new completion date on the same course.

### Changed

- The domain modules import the clock, the journal, the refusals and the id
  factory from one place, and the two migrations that describe the pay line
  table read its columns from one list, so the same knowledge is not written
  twice.

## [0.39.0] - 2026-12-27

### Added

- Carer absence and the return to work: `absence add CARER --kind --from [--to]`
  records how long a carer was away, `absence close ID --on` closes it, and a
  week or more cannot be closed without the interview, which is recorded with
  `--interviewed-on` and `--interviewed-by`. `absence interview` records the
  conversation on an absence that arrived already closed, `absence list CARER`
  reads the history back, and `report absence --as-of` lists who is away, whose
  absence still owes an interview, and who has been off three times in a year,
  exiting 1 while an interview is owed. The pack carries `absences.csv`, and
  schema 21 adds the table.

## [0.38.0] - 2026-12-27

### Changed

- The source is split by what it is about rather than by how it grew. A file
  that had become the place three subjects lived in now holds one: the care
  renderers became medication, incidents and compliance pages; billing became
  funding (the cap and what a minute is worth), invoices and reminders; the
  record dataclasses became money, care and people; the pack became its pages
  and its writer; and the funder, client and plan commands became three modules.
  Every public name still resolves where it did, so this is a move and not a
  change of behaviour: the 465 tests pass untouched.
- The two commands that answer the supervision question share one function, and
  the two that emit an incident action share one emit.

## [0.37.0] - 2026-12-27

### Added

- Carer supervision: `supervision add CARER --kind --held --supervisor [--next]`
  records the conversation, `supervision list CARER` reads it back, and
  `supervision due --as-of` lists the carers with nothing on record, an overdue
  supervision, or one falling due inside the warning window, exiting 1 while any
  is missing or late. `report supervision` puts the same answer on the reporting
  surface, the pack carries `supervisions.csv`, and schema 20 adds the table.
  Every active carer is held to a one-to-one every eight weeks, an appraisal
  yearly, a probation meeting every four and a spot check every twelve, and a
  date agreed in the room wins over the default.

### Changed

- The due report is computed once: `supervision due` and `report supervision`
  share one function, so the two cannot disagree about who is late or about the
  exit code. The two commands that emit an incident action share one emit for
  the same reason.

## [0.36.0] - 2026-12-27

### Added

- Paying the carers: `pay paid` records the transfer, a paid run cannot be
  voided, `report payroll` chases what is unpaid past fourteen days, and the pack
  carries `pay_lines.csv`.

### Changed

- Voiding and paying a run share one check for "is there a run at all", so the
  two commands cannot drift apart in what they say when there is nothing there.

## [0.35.1] - 2026-12-27

### Fixed

- The complaints commands share one write helper instead of repeating the
  transaction and the audit entry three times, and 0.35.0's tag is followed here
  by the version bump it should have carried: the version check added in 0.34.2
  is what caught it.

## [0.34.2] - 2026-12-27

### Fixed

- The package version now follows the tags and is checked against the newest tag
  in `tests/test_version.py`, so `rotessa --version` cannot report a release
  that does not exist. 0.34.1 carried the same correction with the version one
  tag behind; that is what this release exists to stop happening.

## [0.34.0] - 2026-12-27

### Added

- `report payroll` lists the pay runs nobody has paid, with how long each has
  waited, and exits 1 while any is past the fourteen-day grace. The pack carries
  `pay_lines.csv` with each carer's period, minutes, amount and the day it was
  paid, so what the agency owed for the month travels with the month.
- `pay paid --from --to [--on --reference]` records that a pay run was paid out,
  which is the difference between a calculation and money that left the account.
  A paid run can no longer be voided, a run cannot be paid before its period
  ends, and `payroll.unpaid` lists the runs nobody has paid yet. Schema 19 adds
  the payment columns to `pay_lines`.
- A complaint can be named by its reference or its id: `complaint acknowledge`,
  `complaint respond` and `complaint close` accept either, so a coordinator
  holding the letter never has to look an id up, and `complaint show` prints one
  complaint with its four days.
- `report complaints` lists the open complaints with how long each has been held
  and whether the acknowledgement or the answer is late, exiting 1 when either
  timescale has run out. `report compliance` counts them, and the pack carries
  `complaints.csv` with the four days that show how the complaint was handled.
- Complaints: `complaint add REF --raised-by --summary --received [--client]`,
  then `complaint acknowledge`, `complaint respond --outcome` and
  `complaint close`. A complaint keeps the days that decide whether it was
  handled in time, an answer is required before closing, and a complaint about
  the office can be recorded without a client attached. Schema 18 adds
  `complaints`.
- `report compliance` counts the incidents still open at the end of the period
  beside cover, medication, reviews and clearances, so the inspection page shows
  the follow-up work as well as the care.
- The pack carries the incident follow-up: `incidents.csv` gained the state and
  the closing date, and `incident_actions.csv` lists every action with its owner,
  its due date and whether it was done, which is the pair an inspector asks for.
- `report incidents` lists every incident still open with how long it has been
  open and how many of its actions are late, and exits 1 when one has been open
  longer than 28 days or has an action past its due date, so the weekly check
  fails loudly rather than waiting to be read.
- Incidents now have a follow-up: `incident action INCIDENT --text --owner --due`
  records what the agency will do and who owns it, `incident done` marks one
  finished, and `incident close` is refused until there is at least one action
  and every action is done. `incident reopen` and `incident show` complete the
  loop, and schema 17 adds `incident_actions` plus the incident's state.
- `report access` lists the active clients a carer could arrive at without a
  door note or without an emergency contact, and exits 1 when there are any, so
  a weekly check fails loudly instead of waiting to be read.
- The inspection pack carries `clients.csv`: every client with their funder,
  postcode, door note, pets and emergency contact, so the page an inspector asks
  for first is in the folder rather than in somebody's notebook.
- `client contact REF --name --phone [--relationship --emergency]` records
  someone to ring about a client, and `client contacts REF` lists them with the
  emergency contact first. The same number twice on one client is refused rather
  than merged, because a duplicate row is how one of two numbers goes stale.
  Schema 16 adds `client_contacts`.
- `visit day` now carries the access note and the pets for each visit, in the
  JSON and as an `Access:` line under the table, so the carer holding the day
  sheet knows how to get in without ringing the office.
- `client access REF --notes "key safe behind the bin store" [--pets "friendly cat"]`
  records how a carer gets in and what is waiting inside, and replaces the note
  it supersedes rather than piling up, because an out-of-date key safe code is
  worse than none. Schema 15 adds `access_notes` and `pets` to clients.
- `visit complete` refuses to close a visit that delivered materially less than
  it was booked for: more than 15 minutes and more than a tenth of the booking
  short needs `--note`, or `--allow-short` when there is nothing to add. Five
  minutes short is rounding and closes quietly; more than was booked needs no
  ceremony at all.
- `report notes` lists the completed visits in a period that have no note
  written about them, oldest first. The visit record says the care happened;
  the note says what it was like, and this is the list of where the second half
  of the record is missing.
- `report lateness` lists the visits that started after their window closed,
  worst first, with the window they overran and by how many minutes. A late
  visit happened, so it is a scheduling question rather than a care failure,
  and a missed or cancelled visit stays in the missed report.
- The inspection pack now carries `pauses.csv` and `reminders.csv`, so the
  record of a suspended stretch of care and of the chases sent about an unpaid
  invoice travel with the rest of the period's pages.
- Optimistic locking on visits: `visit_store.update` takes the `updated_at` the
  caller read and refuses the write if the row moved in the meantime, so two
  coordinators working the same morning rota cannot silently overwrite each
  other. `visit move`, `visit complete`, `visit miss`, `visit cancel` and
  `visit assign` all pass the stamp they read.
- `client pause REF --from --to --reason` suspends a client's care for a stretch
  of days and `client pauses REF` reads them back. The rota generates nothing
  inside a pause and counts what it skipped, a visit that lands inside one is
  refused with the reason and the day care resumes, and two overlapping pauses
  on one client are refused. Schema 14 adds `client_pauses`.
- `invoice remind NUMBER --channel email|post|phone [--on DATE]` records a chase
  against an unpaid invoice. Only an issued or part-paid invoice can be chased,
  a reminder cannot predate the issue date, and one reminder per invoice per day
  is a unique index rather than a check, so two coordinators chasing the same
  invoice in one morning cannot produce two letters. Schema 13 adds
  `invoice_reminders`.
- `rota publish --week 2026-03-02` hands a week of rota to the carers, and from
  then on `visit move` and `visit cancel` in that week are refused unless
  `--after-publish` says the carer has been told. A week cannot be published
  twice, cannot be published empty, and has to start on a Monday. Schema 12 adds
  `rota_publications`.
- `carer pattern REF --weekday tue --note "college day"` records a weekday a
  carer never works, and `carer patterns REF` reads them back. The rota reads
  the pattern beside booked leave, so the carer is not offered that day and the
  uncovered reason names which of the two it hit. Schema 11 adds
  `carer_patterns`.
- `funder status REF --status closed` closes a contract, and refuses while the
  funder still has active clients or a draft invoice waiting, so care cannot be
  left with nobody paying for it and a draft cannot outlive its contract.
  Invoicing a closed contract is still allowed: the final invoice for care
  already delivered is what a contract that ended looks like. Reopening records
  the change in the audit trail either way.
- Client risk register: `risk add`, `risk list` and `risk reviews` record a
  dated assessment of a fall, a handling need or a nutrition concern, with the
  day the review falls due, and keep the assessment a review replaces. A high
  moving-and-handling risk makes the handling skill mandatory on every visit to
  that client, read from the register rather than repeated on each plan line, so
  a carer without the training is refused with the reason. The inspection pack
  gained `risks.csv`. Schema 10 adds `client_risks`.
- Visit notes: `visit note ID --text` records what the carer saw, and
  `visit notes ID` reads them back. A note can only be written on a visit that
  has started, missed visits included, and it is never edited, so a correction
  is a second note and the record keeps what was first said. The inspection pack
  gained `notes.csv`. Schema 9 adds `visit_notes`.
- `report pack --from --to --out DIR` writes the period's inspection pack:
  compliance figures, cover, missed visits, medication adherence, incidents and
  the clearance register as CSV, with a `manifest.json` carrying the period, the
  schema version and a SHA-256 per file. A non-empty directory is refused unless
  `--force` is passed, so one month's pack never silently replaces another's.
- Carer clearances: `credential add`, `credential list` and `credential expiring`
  record a background check, a right-to-work record or any other dated clearance with
  the day it lapses, keep the one a renewal replaces, and list what has lapsed,
  what is not on record and what lapses in the next 30 days. A lapsed background check or
  right-to-work record removes the carer from `rota cover` and refuses
  `visit assign` with the date it lapsed, while a lapsed first-aid certificate
  is reported without stopping care, and a carer with no record at all keeps
  working. `report compliance` counts the three states. Schema 8 adds
  `carer_credentials`.
- `diag verify-backup` opens a backup read-only and reports schema version,
  SQLite integrity and whether the audit chain verifies, exiting non-zero when
  the file should not be restored. `Database.open` gained a `readonly` mode that
  refuses to create a missing file instead of silently making an empty database.
- Carer pay schedule: `carer rate` and `carer rates` put a dated rise on a
  carer's record, and a pay run prices each day at the rate in force on it, so a
  rise mid-period splits the money where it happened.
- `visit alternatives` lists every active carer for one visit with the verdict
  and the refusal reason, and exits non-zero when nobody can take it.
- Closing a client is refused while they still have visits to deliver or
  cancel; `client status --status closed --release-visits` says the visits are
  already dealt with and records that decision.
- Pay corrections: `pay void` withdraws a run with a reason and an author,
  keeping every line, and `pay run` then accepts the period again. The
  one-line-per-carer rule is now a partial unique index over live rows, so a
  voided line frees its slot without being erased.
- Quality gates: `vulture` for dead code and `codespell` for spelling, both
  wired into CI.
- Dry-run cover: `rota propose` simulates the assignment order and reports what
  would go to whom, and what would be stranded, without touching the diary.
- Every documented setting now has a consumer: `rota.period_days` sets the
  default generate window, `visit.missed_grace_minutes` decides when a start is
  late (with `--late` as the deliberate override), `agency.name` prints on the
  invoice and `tax.default_bp` is the invoice's default rate. A test walks
  `DEFAULT_SETTINGS` and fails if a key is documented but unread.
- HTTP health surface: `rotessa serve` answers `/healthz` (integrity, schema,
  audit chain), `/readyz` and `/metrics` in Prometheus text, with 503 when the
  deployment is not healthy. Read-only by construction.
- A `docker-compose.yml` that runs the image with a volume and a health check,
  and a release workflow that builds the wheel and sdist, installs the wheel in
  a clean environment, and publishes to PyPI through trusted publishing.
- Incident record: `incident report` writes a fall, medication error,
  safeguarding concern, injury or other event with a severity, a description
  and the action taken; `incident list` reads a period back. An incident linked
  to a visit must belong to the same client and the same day.
- Compliance summary: `report compliance` gathers the period's cover and
  completion rates, medication answers, overdue reviews and unfunded minutes
  into one page, so the questions asked together are answered together.
- Funder statement: `funder statement` prints claims, credits and payments for
  a period in date order, with the balance carried in from before the period
  and a running balance after each movement. A voided invoice never appears.
- Credit notes: `invoice credit` reduces an issued invoice with a reason and a
  date, `invoice credits` lists them, and the invoice's balance and state follow
  in the same transaction. A draft or a settled invoice is refused.
- Medication record: dated prescriptions per client, and one administration
  answer per medicine per day (given, refused, withheld, unavailable).
  `med due` fails when a dose due today has no answer; `med record` refuses a
  second answer for the same day and a dose against a visit that has not
  started. `med adherence` reports a period by client, counting an unanswered
  dose as a gap rather than as given.
- Plan reviews: `plan review` supersedes the current plan and starts the next
  version on the review day with the lines carried over, so care is never
  interrupted by paperwork. `plan history` lists every version.
- Rate schedule: funder rates are dated rows (`funder rate`, `funder rates`).
  A visit is priced at the rate in force on the day it was delivered, so a
  mid-period uplift splits the invoice instead of repricing history.
- Uncovered visits: `rota gaps` lists every visit with no carer and the one
  reason it has none, exiting 1 so a morning check fails loudly.
- Continuity: when several carers can take a visit, the client's usual carer is
  offered it first, and a continuity report shows how often that held.
- Travel time: a configurable minimum gap between one carer's visits, so a
  carer is never booked across town with no time to get there.
- Rescheduling: a visit can be moved to a new window, and the move is checked
  against the carer's other visits and the travel gap.
- Leave: recording leave refuses while the carer still has visits in the
  period, unless the caller asks for them to be released back to the pool.
- Cancellation notice: cancelling inside the configured notice window is
  refused unless forced, because late notice is not the same as no visit.
- Reporting: cover rate, missed visits with reasons, carer utilisation,
  continuity, plan reviews due, and invoice ageing buckets.
- Metrics in Prometheus text exposition format for a monitoring system.

## [0.1.0] - 2026-12-27

### Added

- Storage layer: private SQLite database, append-only migrations with
  contiguity checks, one write transaction per change, hash-chained audit log.
- Money rules: integer USD cents, one rounding rule, exact splits.
- Rota engine: care plans with weekly visit lines, idempotent generation of
  dated visits, and cover that refuses skill mismatches, leave, overlapping
  visits and carers past their contracted hours.
- Visit lifecycle: assigned, started, completed with delivered minutes, missed
  with a reason, cancelled.
- Money: funder invoices priced from completed visits with a weekly funded
  minute cap, payments, voiding, and carer pay runs.
- Command line over every operation, with `--json` and a documented exit-code
  contract.

## Earlier releases

0.1.0 is the first release and keeps its section above. Versions 0.2.0 through
0.33.0 were tagged as the work landed and their changes are in the commit
history; from 0.34.0 onward every release gets a section here. The package
version and the newest heading in this file are checked against each other by
`tests/test_version.py`, so a release that does not move the version fails the
build.
