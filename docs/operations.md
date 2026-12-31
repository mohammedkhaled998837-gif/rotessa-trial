# Operations

## Where the database lives

`ROTESSA_DB`, else `--db`, else `$XDG_DATA_HOME/rotessa/rotessa.db`
(`~/.local/share/rotessa/rotessa.db` when `XDG_DATA_HOME` is unset). The file is
created `0600` and tightened on open if it is wider.

## First run

```bash
export ROTESSA_DB=/var/lib/rotessa/rotessa.db
export ROTESSA_ACTOR=coordinator
rotessa db init
rotessa diag health
```

`db init` applies every migration in one transaction each. Running it again is
safe: applied versions are recorded and skipped.

## Backup

```bash
rotessa db backup /var/backups/rotessa-$(date +%F).db
```

The copy is taken through SQLite's backup API, so it is consistent even while
the desk is in use. The tool refuses to overwrite an existing file, and writes
the copy `0600`.

A backup nobody has opened is a hope. Check it before you need it:

```bash
rotessa diag verify-backup /var/backups/rotessa-2026-03-31.db
```

That opens the copy read-only, reports its schema version, its SQLite integrity
and whether its audit chain still verifies, and exits non-zero if the file is
not something you should restore.

## Restore

```bash
rotessa db backup /var/backups/before-restore.db      # always take one first
rotessa db restore /var/backups/rotessa-2026-12-27.db --force
rotessa db check
```

Restore verifies the source's integrity and schema version before touching the
live file, and refuses a backup from a newer build.

## What `db check` looks at

```bash
rotessa db check
rotessa db check --json
```

After a restore, check that the highest applied schema version matches this
build, SQLite reports `ok` for database integrity, the audit chain verifies
and every declared foreign key points to an existing record. `db check` exits
with 0 when all four checks pass and 1 when any of them fails.

For example, a visit that refers to a missing client produces
`references: 1 dangling, visits (1)`. The table named in the output holds the
broken reference. In JSON, `references.dangling` gives the total number of
violations and `references.by_table` gives the count for each affected table.
Keep a failed restore out of use until you have checked the backup.

## Health and metrics

```bash
rotessa diag health     # exit 0 healthy, 1 degraded
rotessa diag metrics    # counters for a monitoring system
```

`diag health` checks the schema version, that the database answers, and that the
audit chain still verifies. The image uses this command for its health check.
Docker Compose probes `/healthz` instead.

## The audit trail

```bash
rotessa audit verify
rotessa audit show --limit 50
```

Every mutation records the actor, the action and the entity. `audit verify`
returns exit 1 and names the first broken entry if a row was edited or removed.

## A rota week

```bash
rotessa rota generate CLI-0001 --from 2026-03-02 --to 2026-03-15
rotessa rota cover --from 2026-03-02 --to 2026-03-15
rotessa visit day --on 2026-03-02
```

`rota cover` exits 1 when it could not place every visit, and prints the reason
for each one it left uncovered. Nothing is silently dropped.

When a carer goes on leave, record it with `--release` so the visits already
assigned to them go back to the unassigned pool:

```bash
rotessa carer leave CAR-0001 --from 2026-03-09 --to 2026-03-13 \
    --reason "annual leave" --release
rotessa rota cover --from 2026-03-09 --to 2026-03-13
```

## Clearances

A clearance is recorded once with the day it was issued and the day it lapses.
Renewing it is a second record with a later issue date; the one it replaces
stays in the history.

```bash
rotessa credential add CAR-0001 --kind background-check --issued 2024-01-10 --expires 2027-01-09 \
    --reference BC-77123
rotessa credential list CAR-0001
rotessa credential expiring --within 30      # lapsed, missing, or lapsing soon
```

Use `background-check` for a background check. The older `dbs` spelling still
works and remains the stored value and the code in JSON and CSV.

`credential expiring` exits 1 when something has already lapsed, so a weekly
check fails loudly instead of waiting to be read. A lapsed background check or right-to-work
record takes the carer out of `rota cover` and refuses `visit assign` for them
with the date it lapsed; record the renewed clearance and the visit can be
assigned again. Only those two clearances block work: a lapsed first-aid
certificate is reported and chased, and it does not leave a client unvisited.

`report compliance` carries the same three counts, so the inspection page shows
clearances beside cover, medication and reviews.

## Returned medicine

```bash
rotessa medicine return CLI-0001 --medicine "Amlodipine 5mg" --quantity 28 \
    --on 2026-03-02 --reason "prescription stopped" \
    --received-by "Bellfield Pharmacy" --method pharmacy
rotessa medicine returns CLI-0001                 # the trail for one client
rotessa medicine disposal --from 2026-03-01 --to 2026-03-31   # what left the building
```

A stopped prescription leaves stock behind, and the agency is responsible for it
until somebody else signs for it. The row is written once and never edited: a
correction is a second row with its own reason, because a disposal log that can
be rewritten is not a log. Every return names the person who took it, and the
disposal log is what an inspection reads for a period. The pack carries
`medicine_returns.csv`.

## The evacuation plan

```bash
rotessa client peep CLI-0001 --exits "front door, then the ramp to the car park" \
    --key "key safe by the door, 1234" --lives-alone \
    --contact-name "Ruth Mensah" --contact-phone "07700 900123" \
    --mobility "walks with a frame, cannot manage the step at the back"
rotessa client show CLI-0001            # the plan sits under the client's own record
rotessa report peep --as-of 2026-03-16  # exits 1 while any active client has none or a stale one
```

A plan is replaced when it is reviewed rather than appended to: a carer reads one
route out of the building, and a stale one beside it is a route somebody might
take. A year is how long it stays current, and a client who lives alone cannot
have a plan without somebody to ring. `report compliance` counts the active
clients with no plan and the ones whose plan has aged out, so the inspection page
carries the gap without listing the people.

## The training matrix

```bash
rotessa training add CAR-0001 --course safeguarding --completed 2026-03-02 \
    --expires 2027-03-02 --provider "in-house"
rotessa training matrix --as-of 2026-03-16      # every carer against every course
rotessa training renewals --within 60           # certificates about to lapse
rotessa report training --as-of 2026-03-16      # exits 1 while anything is missing or lapsed
```

Four courses are mandatory for every active carer: safeguarding, moving and
handling, medication and first aid. The matrix keeps "never done" apart from
"lapsed", because a rota cannot tell them apart and an inspection can. A renewal
is a new completion date on the same course: the older row stays as the history
and the newer one decides what the carer holds. `training renewals` is the list a
manager diarises, and it is separate from the report because a certificate that
lapses in six weeks is not a failure today.

### One reason per uncovered visit

```bash
rotessa report uncovered --from 2026-03-16 --to 2026-03-22   # exits 1 while anything is uncovered
```

A rota that cannot be filled does not need four reasons for one visit; it needs
the reason that, if it went away, would fill it. So the refusals behind a visit
are tallied by cause (skill, training, clearance, leave, busy, hours, paused) and
the most common one speaks for the visit, with the number of carers behind it:
`2 of 2 carers: lacks the skill moving_and_handling`. `report compliance` carries
the same count as one figure, `visits_blocked_by_training`, so a page can say how
many visits a lapsed or missing certificate kept off the rota without naming them.

### What a lapsed certificate does to the rota

A visit line asks for a skill, and the skill is only worth asking for if the
course behind it is current. `visit assign` and `rotessa report cover` both
refuse a carer whose mandatory certificate has lapsed or was never recorded, and
the reason names the course and the day it ran out:

```
that carer cannot be sent to a client: the moving_and_handling certificate lapsed on 2026-02-25
```

The link lives in the domain (`rotessa.domain.training.requirement`), so every
path that puts a carer on a visit reads it: assignment, cover, and the proposals
that name who could take an uncovered visit. A skill with no course behind it
(`personal care`, `dementia`) is not gated, because there is nothing to evidence.

## Absence and the return to work

```bash
rotessa absence add CAR-0001 --kind sickness --from 2026-03-02 --reason "flu"
rotessa absence close ABS-0001 --on 2026-03-12 --interviewed-on 2026-03-12 \
    --interviewed-by "practice lead"
rotessa report absence --as-of 2026-03-16        # exits 1 while an interview is owed
```

A week or more away cannot be closed without a return-to-work interview, and the
refusal says how long the carer was away and what is missing. An absence typed in
from a paper file arrives already closed, so `absence interview` records the
conversation on it afterwards; the two paths reach the same row, and neither will
record a second interview over the first. A carer with three absences in a year
is reported as a pattern even when each one was short, because that is the half
of sickness management an inspection reads next.

## Supervision

Every active carer is entitled to a supervision, and the register keeps the day
it happened and the day the next one falls due. The rhythm is a default: a
conversation every eight weeks, an appraisal yearly, a probation meeting every
four weeks, a spot check every twelve.

```bash
rotessa supervision add CAR-0001 --kind one_to_one --held 2026-03-02 \
    --supervisor "practice lead" --notes "moved to fortnightly evenings"
rotessa supervision list CAR-0001
rotessa supervision due --as-of 2026-03-16        # exits 1 while anything is missing or late
rotessa report supervision --within 30            # the same answer, on the reporting surface
```

A carer with nothing on record is reported as missing rather than refused: the
agency adopting the tool has a paper file, and the report is how the file gets
typed in. `--next` records the date the two of them actually agreed, because the
report chases what was written down and not what a formula assumed. Recording
the same kind twice for the same day is refused, since a second conversation is
a new date rather than a second row on the same one.

## Paying the carers

```bash
rotessa pay run --from 2026-03-01 --to 2026-03-08
rotessa pay paid --from 2026-03-01 --to 2026-03-08 --on 2026-03-12 --reference BACS-77
rotessa report payroll --as-of 2026-04-30     # exits 1 while a run is unpaid
```

A pay run is a calculation until `pay paid` records that the money left the
account. A paid run cannot be voided: money that has gone out is corrected, not
withdrawn. `report payroll` chases anything unpaid past fourteen days.

## Writing a balance off

```bash
rotessa invoice write-off INV-2026-00001 --amount 4.00 --reason "rounding, not pursued"
rotessa invoice write-offs INV-2026-00001
rotessa report write-offs --from 2026-03-01 --to 2026-03-31
```

A write-off is the third answer to a balance, beside a credit note and a void. A
credit says part of the claim was never owed; a void withdraws the claim; a
write-off says the claim stood and the agency decided not to collect the rest.
It cannot exceed what is still owed and it needs a reason, because the reason is
the record an auditor reads. Clearing the balance exactly moves the invoice to
`written_off`, which is deliberately not `paid`: nobody paid it.

The list answers what was given up on; the same money added up by reason answers why:

```bash
rotessa report write-offs --from 2026-03-01 --to 2026-03-31 --by-reason
rotessa report write-offs --from 2026-03-01 --to 2026-03-31 --by-reason --csv
```

The reasons are compared without their case, so "Not pursued" and "not pursued" are
one line rather than two halves of the same decision, and the biggest reason is the
first line because that is the conversation.

## Money in and out, week by week

```bash
rotessa report cash --from 2026-03-01 --to 2026-03-31
```

The reports above answer what is owed; this one answers what moved, a week at a time:
invoiced, received, refunded and the net. An empty week stays in the table, because a
gap in a cash view is a fact somebody has to explain.

A month is the unit a board reads and a bank statement is reconciled against, and the
same movements are offered in it:

```bash
rotessa report cash --from 2026-01-01 --to 2026-06-30 --by-month
rotessa report cash --from 2026-01-01 --to 2026-06-30 --by-month --csv
```

Both views count the same three movements from the same stores, so a month and the
weeks inside it always add up to the same money.

How the arguments end is a different question from what is being held right now:

```bash
rotessa report dispute-outcomes --from 2026-01-01 --to 2026-06-30
rotessa report dispute-outcomes --from 2026-01-01 --to 2026-06-30 --by-funder
```

A settlement is counted in the month it was decided, not the month the argument opened,
because a period's outcomes are the decisions that period made. Accepting a query is
money conceded and rejecting one holds the claim, so the two sides stay apart, and the
average days open says how long an argument runs either way. `--by-funder` names the
contract manager who queries everything.

Days to pay is one number, and it averages an early payer with a late one into something
that describes neither:

```bash
rotessa report payment-behaviour --from 2026-01-01 --to 2026-06-30
```

Each funder's settled invoices split into early, on time and late against the due date,
with the average days either side and the share that came in late. It is counted on the day
the last payment arrived, and an invoice still open has no behaviour to report yet.

Days to pay says how long a funder takes once they have the invoice; the other half of
the wait is how long the agency took to ask:

```bash
rotessa report invoice-lag --from 2026-01-01 --to 2026-06-30
```

Each funder's invoices are read for the days between the end of the period they cover and
the day they were issued, with the slowest beside the average. The window is the issue
date, so a period billed late belongs to the month the bill went out. A draft has no lag
yet - it is waiting, not late - and it is counted on its own line. A negative figure is
an invoice issued before its period had ended.

What could still fail to arrive is the other figure a board asks for:

```bash
rotessa report bad-debt --from 2026-01-01 --to 2026-06-30 --as-of 2026-06-30
```

Three kinds of trouble are counted separately - balances written off, money held in
disputes and debt more than ninety days late - because a write-off is a decision, a
dispute is an argument and old debt is a chase. They share one denominator, the billing
of the period, so the exposure reads as a share rather than as a number nobody can size.

`--by-funder` splits the same exposure, because a total says how exposed the agency is
and a per-funder figure says which contract is the exposure.

Whether the agency is growing or shrinking is the other question a board asks, and it is
not a status field: a client's care has a history of plans, so the roster is rolled
forward from the care's own dates:

```bash
rotessa report client-movement --from 2026-01-01 --to 2026-06-30
rotessa report client-movement --from 2026-01-01 --to 2026-06-30 --csv
```

A client is on the books on a day when their care started on or before it and has not
ended before it. The opening figure is the day before the month starts, so care that
begins on the first is counted as a start rather than as somebody who was already there.
An open plan means the care has not ended, whatever an older version said, and the
closing figure of one month is the opening figure of the next.

How much the plans themselves move is a quality signal rather than a money one:

```bash
rotessa report plan-churn --from 2026-01-01 --to 2026-06-30
```

Every version of a plan is a rewrite: somebody decided the care was not right as written.
The window is the day each version starts, so a plan rewritten in April belongs to April.
One rewrite is a change of need; three in a quarter is either a client whose needs are not
settling or a plan that was written badly the first time, and the share at the bottom says
how much of the window's writing was rewriting rather than arriving.

A contract review asks what became of the complaints a quarter took in:

```bash
rotessa report complaints-by-outcome --from 2026-01-01 --to 2026-06-30
```

Each outcome with the complaints that ended with it and the days closing took, and the
share of the window's complaints that are closed underneath. The window is the day a
complaint arrived, so a complaint raised in March and closed in June belongs to March; one
still open has no outcome to give yet and is counted apart rather than as a failure.

A pattern belongs to a person rather than to the team:

```bash
rotessa report absence-by-carer --from 2026-01-01 --to 2026-06-30
```

Each carer who was away with the number of spells and the days they cost inside the window,
the most spells first. Three short spells in a quarter is a different conversation from one
long one, and both are a supervisor's; the days counted are only the ones inside the window.

The reasons behind the absences are the pattern a rota is planned against:

```bash
rotessa report absence-reasons --from 2026-01-01 --to 2026-06-30
```

Each kind of absence with the days it cost and the carers it took, then the reasons people
actually wrote down. Only the days that fall inside the window are counted, so an absence
that started before the window or has not ended yet is counted for its part rather than
dropped or counted whole. A team whose sickness days climb has a rota problem before it has
a staffing crisis, and a team where everything is "other" has a recording problem.

An adherence share is what a review reads; the doses themselves are what a carer can act on:

```bash
rotessa report medication-gaps --on 2026-06-30
rotessa report medication-gaps --on 2026-06-30 --as-of 12:00
```

Every dose that fell due on the day with no answer recorded against it, earliest first, with
the client and the medicine. A dose that is not due yet is not a gap, so `--as-of` reads the
day only as far as it has got, which is what a coordinator checking at lunchtime wants.

The trend is the other half of the mix, because a category that holds steady in a month that
was twice as busy is a different story:

```bash
rotessa report incident-trend --from 2026-01-01 --to 2026-12-31
```

Each month's incidents split by severity with the share that were serious, earliest first. A
month nobody reported keeps its row, so a trend can show that something stopped as well as
that something started.

A safeguarding review reads the mix rather than the list of what is still open:

```bash
rotessa report incidents-by-type --from 2026-01-01 --to 2026-06-30
```

Each category with its low, medium and high incidents, the busiest category first, and the
share of the window's incidents that were serious underneath. A category that grows month
on month is a training question before it is a reportable one, and a quiet category keeps
its row so a review can see what stopped happening as well as what started.

What the care consisted of is the other thing a contract review asks for:

```bash
rotessa report task-mix --from 2026-01-01 --to 2026-06-30
rotessa report task-mix --from 2026-01-01 --to 2026-06-30 --csv
```

Each task's minutes and visits, the biggest share of the care first, read from completed
visits only: a visit that did not happen delivered no care, and a mix that counted the
plan rather than the delivery would be a different report. A contract that turns out to
be mostly one task is priced for the wrong thing.

How the care itself is spread over the contracts is the shape a new one is priced against:

```bash
rotessa report client-mix
```

Each contract with the clients on it and the care their plans ask for, the biggest first,
and the average care a client on it carries underneath. It says whether the agency is one
contract with a lot of small plans or a few contracts with heavy ones, which is a different
question from what the billing is concentrated in.

A rota is built on a map before it is built on a spreadsheet:

```bash
rotessa report client-density
```

The active clients grouped by the outward part of their postcode - the part that means a
neighbourhood rather than a street - with the care each area's plans ask for. Two clients in
the same district can share a carer's morning and two forty minutes apart cannot, however
well the skills match. A client with no postcode keeps its own row, because it is a client
the rota cannot place.

Minutes can be satisfied by the wrong rota, so the visits are counted as well:

```bash
rotessa report visit-frequency --from 2026-01-01 --to 2026-06-30
```

The visits each client's plan asks for each week against the visits the rota delivered, the
least served client first. Three long visits instead of five short ones add up to the same
care on paper and are a different service to live through, and the count is the number a
family notices first.

Utilisation asks the carer's question; a family asks the client's:

```bash
rotessa report client-delivery --from 2026-01-01 --to 2026-06-30
```

Each active client's planned minutes against the care the rota delivered, the worst served
first. The plan side is the active version's weekly minutes times the weeks the window
touches, so a window that starts mid-week counts that week once rather than by days, and a
client whose plan asks for nothing is left out rather than shown as a zero.

The care that did not happen has a price, and the office quotes it in reviews:

```bash
rotessa report lost-visits --from 2026-03-01 --to 2026-03-31
```

Each client's missed and cancelled visits with the minutes, the largest loss first, and
what the missed minutes would have billed at their funder's hourly rate. Cancelled visits
are counted but not priced: they were called off, not owed.

A contract is minutes a week, and only the rota decides whether they happen:

```bash
rotessa report carer-contracts --from 2026-03-01 --to 2026-03-31
```

Each active carer's contracted week against the average week the rota gave them, the
largest shortfall first, with the team's total shortfall underneath. Weeks are counted by
their Monday, so a four-week window is four weeks however the dates fall, and a carer with
nothing rostered keeps their row.

A plan that has started is care already promised, and the first visit is when it starts
being delivered:

```bash
rotessa report onboarding-wait
```

The days between each client's plan start and their first completed visit, the clients
nobody has been to yet first. A plan that has not started is left out: nothing is late yet.

The work the agency has promised is not the work it delivered, and it is worth knowing
before quoting for another client:

```bash
rotessa report plan-mix
```

Every active plan's week by the kind of care it asks for, with the clients behind each, the
visits a week and the hours a week, the largest first.

Supervision sits with whoever holds it:

```bash
rotessa report supervisor-load --from 2026-01-01 --to 2026-06-30
```

Each supervisor's conversations in the window and the carers they covered, busiest first,
with a conversation whose supervisor was not recorded named as such.

Which clients take the most pay to serve is a contract question:

```bash
rotessa report client-cost --from 2026-03-01 --to 2026-03-31
```

Each client's delivered hours, the pay those visits took at each carer's own rate, and the
cost of an hour for that client, the most expensive first. Only completed visits count, so
a client nobody has been to is the silence report's finding rather than a line at zero.

Incidents have a day of the week as well as a month:

```bash
rotessa report incident-weekday --from 2026-01-01 --to 2026-06-30
```

Incidents by the day they happened, Monday first, with the serious ones beside the total.
A Monday spent writing up the weekend counts on the weekend, and a quiet day keeps its row.

How much of the pay run goes to bank staff is a choice that drifts:

```bash
rotessa report pay-mix --from 2026-01-01 --to 2026-06-30
```

Each month's pay split between employed staff and bank carers, with the bank share and the
minutes on each side. A month with no pay keeps its row, and a month of nothing but bank
staff reads as 100% bank rather than as an empty line.

Absence has a shape in the week as well as a reason:

```bash
rotessa report absence-weekday --from 2026-01-01 --to 2026-06-30
```

Days lost by the weekday they fell on, Monday first, with the stretches that started on
each day. A stretch across a weekend puts its days on the weekend, and an absence still
open is counted to the end of the window.

Which clients carry the medicine is a question about their visits as much as their health:

```bash
rotessa report medication-clients --from 2026-03-01 --to 2026-03-31
```

Each client's prescriptions, the doses they add up to and the doses an average day holds,
the most first. A medicine that started halfway through the window contributes only its own
days.

The diary question is who is due; the practice question is how far apart the conversations
actually fall:

```bash
rotessa report supervision-interval --from 2026-01-01 --to 2026-12-31
```

Each carer's conversations in the window, the average days between them and the day of the
last one, the longest interval first. A carer with one conversation has no interval and
shows a dash rather than a perfect record.

Whether the office is closing incidents faster than it used to:

```bash
rotessa report incident-response --from 2026-01-01 --to 2026-12-31
```

The incidents that occurred in each month, how many of those have closed, how many are still
open and the days the closed ones took. Each month is read as a cohort, so a backlog in one
month does not make another look slow.

Whether incidents belong to a client or to the team is a question only the client answers:

```bash
rotessa report incident-clients --from 2026-01-01 --to 2026-06-30
```

Each client's incidents with the serious ones beside the total and the day of the last one,
the most incidents first. One client with six falls is a care plan to rewrite; the same six
across six clients is a training problem.

Credits that climb every month are a billing process to fix, not a one-off argument:

```bash
rotessa report credit-trend --from 2026-01-01 --to 2026-12-31
```

The credit notes issued in each month, the money given back and the share of that month's
billing it took. A credit is counted in the month it was issued, which is when the money
was given up.

A review that happened late is a different fact from a review that is due:

```bash
rotessa report review-lag --from 2026-01-01 --to 2026-12-31
```

Every plan review that was actually done in the window, the day it was due and the days it
was late, latest first. A review counts when the plan that replaced it started, so the lag
is measured to the day somebody decided what the client needs now.

Whether the days lost are spread across the team or sitting with two people:

```bash
rotessa report absence-share --from 2026-01-01 --to 2026-12-31
```

Each carer's days lost and their share of the team's total, the most first. Two people with a
bad year is a conversation; twelve is a rota that is too tight.

A contract carries carers as well as money:

```bash
rotessa report funder-hours-share --from 2026-01-01 --to 2026-06-30
```

Each funder's delivered hours and its share of the rota, the largest first. A funder taking a
third of the hours takes a third of the carers with them when the contract ends.

A carer doing a fifth of the hours is a carer whose holiday is a rota problem:

```bash
rotessa report carer-hours-share --from 2026-01-01 --to 2026-06-30
```

Each carer's visits, delivered hours and share of the window's care, the largest first. The
hours are the minutes actually delivered, so a carer whose visits were cut short carries less
of the rota than their diary said.

A margin that is fine over six months can hide a client losing money every month:

```bash
rotessa report client-margin-trend --from 2026-01-01 --to 2026-06-30
```

Each client's billing against the pay their care took, month by month, the worst margin first
in each month. A client billed with no delivered care and a client cared for with nothing
billed both keep their row.

The rate the agency pays and the rate the care costs are two different numbers:

```bash
rotessa report pay-per-delivered-hour --from 2026-01-01 --to 2026-12-31
```

Each month's pay against the care that actually reached a client, with what an hour of
delivered care came to. The difference from the agreed rate is the paid time nobody was with
anybody.

Forty minutes over a cap of two thousand and forty over two hundred are the same minutes:

```bash
rotessa report unfunded-share --from 2026-01-01 --to 2026-06-30
```

Each funder's unfunded minutes against the care delivered to its clients in the window, with
the share, the heaviest first. A funder with no delivered care in the window has no share.
The first issued bill records minutes by month of care. A later void reverses them when
posted, and a replacement adds its minutes on issue. The same dates apply to
`rotessa report unfunded` and `rotessa report unfunded-cost`.

Money a funder keeps back reads differently against a large contract and a small one:

```bash
rotessa report retention-share --from 2026-01-01 --to 2026-06-30
```

Each funder's retained money against the billing issued in the window, with the share, the
heaviest first. The retained figure is what is still held on the last day of the window. Retention
is taken before tax, so the billing beside it is without tax.

Two thousand pounds in dispute is a query on one contract and a threat to another:

```bash
rotessa report dispute-share --from 2026-01-01 --to 2026-06-30
```

Each funder's open disputes against the billing issued in the window, with the share, the
heaviest first. The disputed money is what is still open on the last day of the window.

A client can be a fifth of the rota, and their review takes that with them:

```bash
rotessa report client-hours-share --from 2026-01-01 --to 2026-06-30
```

Each client's visits, delivered hours and share of the window's care, the largest first. The
hours are the minutes actually delivered, so a client whose plan was not met carries less of
the rota than the plan says.

Money that comes in and goes straight back out is a billing problem, not a collection one:

```bash
rotessa report refund-share --from 2026-01-01 --to 2026-12-31
```

Each month's refunds against the money that arrived in it, with the share. A month with no
receipts keeps its row and shows a dash rather than a clean sheet.

The same pounds of credit say different things against different contracts:

```bash
rotessa report credit-share --from 2026-01-01 --to 2026-06-30
```

Each funder's credit notes against the billing issued in the window, with the share, the
heaviest first. A funder with credits and no billing in the window has no share to give and
shows a dash.

An agency whose rota stops when one carer leaves is a risk the payroll total hides:

```bash
rotessa report pay-concentration --from 2026-01-01 --to 2026-06-30
```

Each carer's pay in the window and its share of the whole wage bill, the largest first. The
figure comes from the live pay lines, so it is what was actually paid for the periods inside
the window.

Money given up on reads against the billing it came out of:

```bash
rotessa report write-off-share --from 2026-01-01 --to 2026-12-31
```

Each month's write-offs, the billing behind them and the share they took. Two thousand pounds
written off in a month that billed forty thousand is a different month from the same two
thousand in a month that billed four hundred.

The rate a contract pays is not the rate it actually comes to:

```bash
rotessa report funder-rate-trend --from 2026-01-01 --to 2026-12-31
```

Each funder's billed hours, the money claimed and what an hour came to, month by month. The
rate is read from the invoice lines, so a funder paying one rate for personal care and another
for a night call shows the mix it bought.

The minutes between visits are paid and billed to nobody:

```bash
rotessa report travel-cost --from 2026-03-01 --to 2026-03-31
```

Each carer's working days, visits and the minutes between their visits, priced at that
carer's own rate, the most expensive round first. The gap is read from the booked windows,
because that is what the rota pays for.

A contract that pays promptly on three quarters of the claim is a thin contract:

```bash
rotessa report funder-collection --from 2026-01-01 --to 2026-06-30
```

Net billing and receipts less refunds for each funder in the window, with the share,
weakest first. Both sides are read from the window's own dates, so a contract can look
under-collected in one month and over-collected in the next.

A rota that is paid late loses its bank staff first, and nobody writes that down:

```bash
rotessa report pay-lag --from 2026-01-01 --to 2026-12-31
```

The days between the end of each pay run's period and the day the money left the account,
month by month, with the runs nobody has paid yet counted separately rather than as a zero.

Whether a month cleared the backlog or fell behind it:

```bash
rotessa report cash-variance --from 2026-01-01 --to 2026-12-31
```

The money that arrived in each month against what that month's invoices still owe, with the
gap and its share. The two sides are read from their own dates, because the money that
arrived in a month is not the money owed on that month's invoices.

Which contract is actually paying, month by month:

```bash
rotessa report funder-cash-trend --from 2026-01-01 --to 2026-12-31
```

The money received in each month against the funder whose invoice it settled, the largest
first in each month. A month with nothing from a funder is left out rather than shown at
zero, because the absence is the finding.

A margin on a month hides how much care earned it; the hour does not:

```bash
rotessa report margin-per-hour --from 2026-01-01 --to 2026-12-31
```

Each month's revenue, pay and delivered hours, with what an hour left after the pay. A month
that delivered twice the care at the same percentage earned twice as much, and this is where
that reads.

Which length of visit pays is a pricing question the rate per hour hides:

```bash
rotessa report visit-value --from 2026-03-01 --to 2026-03-31
```

Each length band's visits, what their booked time is worth at the funder's rate, what it cost in pay
and what the margin came to an hour. The line underneath says how many hours on the bills are above
the funded hours, which nobody pays for. A fifteen minute call carries the same journey and handover
as an hour, and this is where that shows.

Care given beyond a cap is money the agency paid and never asked for:

```bash
rotessa report unfunded-cost --from 2026-01-01 --to 2026-06-30
```

Each client's minutes beyond their funder's cap, priced at that funder's own rate, the client
it cost the most for first. The minutes are the unfunded report's; the money is what a
contract review needs to see.

What an hour of care costs in pay is a month-by-month figure, not one for the year:

```bash
rotessa report pay-rate-trend --from 2026-01-01 --to 2026-12-31
```

Each month's pay, the hours it paid for and the rate that came out of them, with the window's
own rate underneath. A month with no pay has no rate and shows a dash rather than a perfect
one.

The shape of the invoices themselves is office work, not money:

```bash
rotessa report invoice-size --from 2026-01-01 --to 2026-12-31
```

The invoices issued in each month, what they came to, the average invoice and the largest.
Two large invoices and forty small ones are the same billing and different work, and a month
where the invoices halve in size is a month somebody changed how periods are cut.

The same subtraction one client at a time is the contract review's first page:

```bash
rotessa report client-margin --from 2026-01-01 --to 2026-06-30
```

Each client's billing against the pay their care took, with the margin and its share, best
first. A client with billing and no delivered care, or care and nothing billed, keeps their
row: both are findings.

Which contract earns its keep is a different question from what the month made:

```bash
rotessa report funder-margin --from 2026-01-01 --to 2026-06-30
```

Each funder's billing against the pay of the care delivered to its clients, with the margin
and its share, best first. The billing is without sales tax in every margin report.
The first bill and the cost of visits use the month of care.
Later corrections count when posted.

What each client is worth is a different question from what they cost:

```bash
rotessa report client-billing --from 2026-01-01 --to 2026-06-30
```

Each client's billed hours, amount and effective hourly rate by month of care, largest
first. Withdrawals and replacements adjust hours and money when posted. Credits adjust money.

What a client's package actually consists of:

```bash
rotessa report client-tasks --from 2026-03-01 --to 2026-03-31
```

Every client's kinds of care with the visits and hours of each, longest first within a
client, read from the delivered visits so the agency's own tasks need no new column.

The medicine round is the work that decides how the morning is staffed:

```bash
rotessa report medication-rounds --from 2026-03-01 --to 2026-03-31
```

The doses due in the window by part of the day, with the clients behind each round and the
doses an average day holds. A prescription that started halfway through contributes only
its own days.

How the money arrives is a cost of its own:

```bash
rotessa report payment-methods --from 2026-01-01 --to 2026-06-30
```

Each way of paying that the window used, with the payments, the value and the share of the
receipts, largest first. A method that has fallen to a handful of cheques is a method the
office can stop offering.

Care delivered and never billed costs the agency the pay and returns nothing, and no ageing
report can show it because there is no debt to age:

```bash
rotessa report billing-hours --from 2026-01-01 --to 2026-12-31
```

The report compares delivered and billed minutes by month of care. A first invoice
for March issued on 1 April counts against March's hours. The statement starts
showing the debt on 1 April. Later voids and replacement bills count when posted.
See [the report list](closed-period.md#reports-by-month-of-care).

Days lost say how much absence there was; the rate says whose:

```bash
rotessa report absence-rate --from 2026-01-01 --to 2026-12-31
```

Each carer's days lost against the days the rota asked of them, the highest rate first. A
carer with nothing rostered in the window has no rate and shows a dash rather than a
perfect record.

Who does which kind of care is the question a rota asks when somebody is away:

```bash
rotessa report carer-tasks --from 2026-03-01 --to 2026-03-31
```

Every carer's tasks in the window with the visits and hours of each, longest first within a
carer, so it is plain who can do the medication round and who has never done one.

Absence in the month is the number a review reads:

```bash
rotessa report absence-trend --from 2026-01-01 --to 2026-12-31
```

Days lost, the stretches that started and the carers touched, month by month, with a quiet
month keeping its row. A spell is counted in the month it started; its days are counted
where they fell.

Whether complaints are climbing, and whether they are answered faster than last year:

```bash
rotessa report complaint-trend --from 2026-01-01 --to 2026-12-31
```

Complaints received in each month, how many of those have closed, and the days they took.
Reading a month as a cohort keeps the arrivals and the closures about the same complaints.

Care that ran over is care nobody billed:

```bash
rotessa report visit-overruns --from 2026-03-01 --to 2026-03-31
```

Completed visits that delivered materially more than they were booked for, one client at a
time, with the extra minutes and what they would have billed at the funder's rate. The line
between rounding and an overrun is the completion rule's line, read the other way round.

The length of a visit is the unit the office sells, and it decides how much of a round is
travel and handovers:

```bash
rotessa report visit-lengths --from 2026-03-01 --to 2026-03-31
```

Completed visits by the length they were booked for, shortest band first, with the hours
and each band's share of them. A band nobody booked keeps its row.

Staffing the shape of the day is a separate question from staffing the week:

```bash
rotessa report time-of-day --from 2026-03-01 --to 2026-03-31
```

Visits and hours by part of the day, night first, with each band's share of the month's
care. A band with no visits keeps its row, and a cancelled visit is left out because
nobody went.

A client whose visits quietly stopped is in no delivered-care report at all, so the
question is asked from the client list instead:

```bash
rotessa report client-silence --days 21
```

Every active client nobody has been to see for longer than the threshold, the longest
silence first. The clients nobody has visited at all come after them: a first visit still
to happen is a gap, but the office knows about it.

Whether the agency is keeping up with its own conversations is a monthly question:

```bash
rotessa report supervision-trend --from 2026-01-01 --to 2026-06-30
```

Each month's supervision conversations with the carers they covered, earliest first. A month
with no conversation keeps its row, because that is the month a review asks about, and the
line underneath says what the window came to.

The list a supervisor actually diarises is the certificates falling due:

```bash
rotessa report training-renewals --as-of 2026-06-30 --days 45
```

Each carer whose certificate lapses inside the window, with the day it lapses and the days
left, soonest first. A certificate that has already lapsed is a gap rather than a renewal and
belongs to the training report; this list is what can still be booked in time.

An inspection asks the courses one at a time rather than the carers:

```bash
rotessa report training-by-course --as-of 2026-06-30
```

Each mandatory course with the carers current on it, the ones inside the last month of a
certificate, and the ones lapsed or never done, the weakest course first. A course nobody
is current on is a service that cannot be delivered, however good the rota looks.

The rota fails upstream of an uncovered visit, and that is where the skills are read:

```bash
rotessa report skill-gap
```

Every skill an active care plan line asks for, the number of lines asking for it, and the
active carers who hold it, the skills nobody holds first. A skill held only by a carer who
has left is not capacity, so only active carers count; a skill held by one carer is
capacity only until that carer is on leave, which is what the lines per carer says.

A visit that happened and stopped early is the harder one to see, and it has its own
report:

```bash
rotessa report short-visits --from 2026-01-01 --to 2026-06-30
rotessa report short-visits --from 2026-01-01 --to 2026-06-30 --by-carer
```

The line between rounding and a gap is the completion rule's own - a visit that had to be
explained is exactly a visit this lists - so the reason somebody wrote down is beside the
minutes the client did not get. `--by-carer` names the carer at the top of the list, which
is a supervision conversation rather than a billing one.

A visit that was called off in advance is not a missed one, and the minutes are the
money the agency did not earn:

```bash
rotessa report cancellations --from 2026-01-01 --to 2026-06-30
rotessa report cancellations --from 2026-01-01 --to 2026-06-30 --by-reason
```

A cancellation is read twice: as revenue at risk, which is the minutes, and as a sign
about the plan, which is the reason somebody wrote down. `--by-client` says which client
calls visits off every week, which is the conversation about the plan; a visit cancelled
with nothing written down says so rather than disappearing.

A month can be well covered and still have had a bad week inside it:

```bash
rotessa report visits-by-week --from 2026-01-01 --to 2026-06-30
```

Each week's scheduled, covered, missed and cancelled visits with the share somebody was on,
Monday first. A week nobody visited keeps its row, so a holiday and a contract that stopped
read differently, and the line underneath says what the window came to.

The week has a shape, and the rota is built around it:

```bash
rotessa report visits-by-weekday --from 2026-01-01 --to 2026-06-30
```

Scheduled, covered, missed and cancelled for each weekday, Monday first, with the share
somebody was on underneath. The same agency can be comfortably staffed on a Wednesday and
short every Monday, and only a weekday view says so. A weekday the agency does not work
keeps its row, so a five-day contract cannot read as a seven-day one.

A margin says whether the work pays; it does not say whether the agency survives
losing one funder. That is a separate question about the same billing:

```bash
rotessa report concentration --from 2026-01-01 --to 2026-06-30
rotessa report concentration --from 2026-01-01 --to 2026-06-30 --by-month
```

The window is the invoices' own issue dates, so an invoice issued in April for March's
care is April's revenue. Sales tax is left out. Each funder's share is integer basis points of the window's
billing, and the two figures underneath are the biggest funder's share and the share of
the three biggest together - the two numbers a board asks for when one contract has
quietly grown. `--by-month` reads the same shares a month at a time and keeps a month
with nothing in it, because a share that disappears from a trend is a month somebody has
to explain.

The same question asked of a person rather than a contract is the carer's cost:

```bash
rotessa report carer-cost --from 2026-01-01 --to 2026-06-30
```

Each carer's pay against the care they delivered, and what an hour of it cost, dearest
hour first. A carer whose visits are short and far apart costs more per delivered hour
than one with a full round, which is a rota question rather than a pay one. A carer who
was paid for a period they did not work keeps a row, because that is the row somebody
wants to see.

Which contract is the thin one is the two figures read against each other:

```bash
rotessa report rate-gap --from 2026-01-01 --to 2026-06-30
```

Each funder's contracted hourly rate is set against what an hour of delivered care costs
the agency, worst gap first, and the line underneath says how many contracts pay less
than an hour costs. The cost side is the agency's, not the contract's: pay lines name
carers rather than funders, so splitting the pay across contracts would be an allocation
rather than a fact. A contract that took no delivery in the window is left out.

How many visits make up a day is what a coordinator can actually move:

```bash
rotessa report round-size --from 2026-01-01 --to 2026-06-30
```

Each carer's working days, the visits on them and the minutes an average visit came to, the
fullest round first. Six visits is six doorsteps, six sets of notes and five journeys, and a
round of two visits a day is a different job from a round of six at the same hours. A
working day is a day with a visit on it, so days off are not counted as empty rounds.

The time a carer spends between visits is paid for and is not in any delivered minute:

```bash
rotessa report visit-gaps --from 2026-01-01 --to 2026-06-30
```

Each carer's working days, their visits and the minutes between the booked windows, the
widest day first. It is the travel and the waiting, and it is what separates a rota that
fits a round together from one that sends a carer across town twice. The gap is read from
the booked windows rather than the clock, so a day that ran late does not invent travel.

What an hour of care costs to deliver is the figure a rate negotiation starts from:

```bash
rotessa report unit-cost --from 2026-01-01 --to 2026-06-30
rotessa report unit-cost --from 2026-01-01 --to 2026-06-30 --by-month
```

It is pay over delivered minutes, not pay over paid minutes, so travel and the gaps
between visits show up in it - a rota that looks cheap per paid hour can still cost more
per hour of care. `--by-month` reads the same figure a month at a time and keeps a month
that was paid for and not delivered, because that is the month somebody has to explain.

What is left after the carers are paid is the figure the agency is judged on:

```bash
rotessa report margin --from 2026-01-01 --to 2026-06-30
rotessa report margin --from 2026-01-01 --to 2026-06-30 --csv
```

Both sides are grouped by the month of the period they cover rather than the month they
were written, because a month's margin is about the care delivered in it. The cost is
the whole agency's pay for those periods: the pay lines name carers rather than funders,
so this is a margin on the business and not on one contract, and splitting it by funder
would be an allocation rather than a fact.

The subtraction the cash view leaves to the reader is its own report, because it is
the working-capital question:

```bash
rotessa report cash-gap --from 2026-01-01 --to 2026-06-30
```

Collected cash equals receipts less refunds in the window. The gap shows how
much of the month's billing the agency funded itself.

Which funder the money came from is the third way to read the same month:

```bash
rotessa report cash --from 2026-03-01 --to 2026-03-31 --by-funder
```

The funder totals add up to the received figure the weekly view shows, because both
read the payments table; a test holds that, so a month that comes in short can be
read straight down to the funder who did not pay.

## Why the balance is what it is

```bash
rotessa report debt-movement --from 2026-01-01 --to 2026-06-30
rotessa report debt-movement --from 2026-01-01 --to 2026-06-30 --funder FUN-001 --csv
```

The ageing report says what is owed now and the cash report says what arrived; this
one says why the balance moved, month by month: what was owed at the start, what was
invoiced, credited, received, refunded and written off, and what was owed at the end.
Each month opens where the last one closed, so the last closing figure is the debt,
and a month with no movement stays in the table with its balance carried forward.

An open dispute reduces the collectible amount until settlement.
Withdrawal reverses the original claim on the withdrawal date. Receipts and
refunds keep their own dates.

How the closing figure is spread across funders is the next question, and the same
five movements answer it:

```bash
rotessa report debt-movement --from 2026-01-01 --to 2026-12-31 --by-funder
```

The funders add up to the closing figure the report shows, because both read the same
union of movements.

## What should arrive, week by week

```bash
rotessa report expected-cash --from 2026-04-01 --to 2026-04-30
rotessa report expected-cash --from 2026-04-01 --to 2026-04-30 --funder FUN-001 --csv
```

The cash report reads the past and the ageing report reads what is late; this one
reads forwards. Each week in the window shows how many invoices fall due and what
they still owe, so a part-paid invoice forecasts the rest and a settled one is not
in the list at all. An invoice already past its due date is not here either: it was
expected before the window opened, and `report ageing` is where it belongs.

Weeks with nothing due stay in the table. A forecast with a hole in it is a week
somebody plans around and then has to explain.

A quarter is planned from the same invoices read a month at a time, and the
instalments that have come due read the same way:

```bash
rotessa report expected-cash --from 2026-04-01 --to 2026-06-30 --by-month
rotessa report instalments --as-of 2026-05-01 --by-month
```

The same forecast adds up per funder when the question is who is about to pay:

```bash
rotessa report expected-cash --from 2026-04-01 --to 2026-04-30 --by-funder
```

Both views read the same filter, so the weeks and the funders always add up to the
same money.

## Retention a funder holds back

```bash
rotessa funder retention FUN-001 --percent 5
rotessa report retention --from 2026-03-01 --to 2026-03-31
```

A retention is a contract term: the funder pays most of an invoice and keeps a
percentage until the period closes. The rate lives on the funder and the amount on
each invoice, so a rate that changes next month cannot rewrite what was already
retained. The report says what each funder is sitting on, because that money is owed
and not yet asked for, and the invoice alone does not say it.

The report answers what is held over a window of issue dates. When the question is
which of it has been held long enough to write about, ask for the age instead:

```bash
rotessa report retention-ageing --as-of 2026-04-30
rotessa report retention-ageing --as-of 2026-04-30 --funder FUN-001 --csv
```

The bands run from thirty days to ninety and beyond, measured from the day the
invoice was issued, because that is the day the money should have arrived. A void
invoice holds nothing and is not in the bands.

`--by-funder` reads the same held money the other way, because releasing it means
writing to somebody: the totals add up to what the bands hold.

`--by-month` reads what was taken off, by the month the invoice was issued: a month
that retained more than its neighbours is a month of heavier billing rather than a
change in the rate.

## What the late money is expected to lose

```bash
rotessa report provision --as-of 2026-04-30
rotessa report provision --as-of 2026-04-30 --rate-61-90 25 --funder FUN-001
```

The provision applies a rate to each ageing band and adds the result, so the figure
an agency puts aside for debts that will not arrive is one command rather than a
spreadsheet. The bands and their totals are the ageing report's own, and nothing is
posted: a provision is an estimate, and an estimate that silently reduced an invoice
would be a write-off nobody decided to make.

The same rates applied to each funder's own bands answer the question a board asks
next, which is whose debt this is:

```bash
rotessa report provision --as-of 2026-06-30 --by-funder
rotessa report provision --as-of 2026-06-30 --by-funder --csv
```

The lines add up to the band total, because both views read the same bands and the
same rates; a per-funder breakdown that did not add up would be a second provision
nobody reconciles.

A funder's statement can be handed to their finance team as a file:

```bash
rotessa funder statement FUN-001 --from 2026-03-01 --to 2026-03-31 --csv > march.csv
```

## When a funder stops paying

```bash
rotessa funder limit FUN-001 --amount 500.00    # refuse new invoices past 500 owed
rotessa funder limit FUN-001 --amount 0         # remove the limit
```

The limit is what one funder may owe past its due dates before `invoice build`
refuses another period, with the overdue figure and the limit in the refusal. Zero
is no limit, which is the default: a refusal nobody agreed to is worse than a debt.
The figure comes from the same ageing rows the collection reports read, so the
refusal and the report cannot disagree.

## Chasing money

```bash
rotessa report ageing --as-of 2026-04-30        # what is late, by lateness
rotessa report chases --as-of 2026-04-30        # late and quiet for a fortnight
rotessa report dso --from 2026-01-01 --to 2026-03-31   # how long each funder takes
```

`report ageing` answers what is owed now, `report chases` answers who has gone
quiet (an invoice never chased is listed with no date rather than a guess), and
`report dso` answers how long a funder usually takes, measured from the day the
invoice was issued to the day the last payment arrived, over settled invoices
only. All three take `--funder REF` when the question is about one funder.

How much of a period's billing has actually been collected is the figure a board
reads first:

```bash
rotessa report collection-rate --from 2026-03-01 --to 2026-03-31
rotessa report collection-rate --from 2026-03-01 --to 2026-03-31 --csv
```

Each issue, withdrawal, credit, receipt and refund counts on its own date.
The collection rate compares receipts less refunds with net billing for the
window. Returning money on a withdrawn bill and collecting it on its replacement
counts the money once.

`--by-month` reads the same rate month by month, which is whether the agency is getting
better at collecting rather than who pays.

Read by the month the money fell due, the same interest says where the letters should
start:

```bash
rotessa report interest --as-of 2026-06-30 --rate 8 --by-month
```

Interest is charged against the funder who owes the money, so the accrued figure is
also offered per funder, which is what goes on the letter:

```bash
rotessa report interest --as-of 2026-06-30 --rate 8 --by-funder
```

Whether paying slowly is getting worse is a different question from who pays slowly,
and the days-to-pay figure answers it by the month the invoice was issued:

```bash
rotessa report dso --from 2026-01-01 --to 2026-06-30 --by-month
```

Only settled invoices count, so a month that has barely been paid yet is not read as
a month that paid badly.

Read by the month the money fell due, the same rows say which month's collection
failed, which is the question a post-mortem asks:

```bash
rotessa report chases --as-of 2026-04-30 --by-month
```

When there are more invoices to chase than one sitting can hold, the same rows add
up per funder, so the first call goes to the funder holding the most:

```bash
rotessa report chases --as-of 2026-04-30 --by-funder
```

Refunds take the same treatment by reason, which is what a month of returns is
usually reviewed for:

```bash
rotessa report refunds --from 2026-03-01 --to 2026-03-31 --by-reason
```

The ageing report can also add the same debt up per funder, which is the shape a
finance meeting asks for:

```bash
rotessa report ageing --as-of 2026-04-30 --by-funder
rotessa report ageing --as-of 2026-04-30 --by-funder --csv
```

Each line is one funder with the number of invoices, what they owe, how much of it
is past its due date and the age of the oldest, ordered by what is owed. A funder
with nothing outstanding is not a line at all, and the command still exits non-zero
while anything is overdue.

Any of the money reports can be written as a file instead of a table, which is what
a credit controller wants at month end:

```bash
rotessa report cash --from 2026-03-01 --to 2026-03-31 --csv > cash.csv
rotessa report chases --as-of 2026-04-30 --csv > chases.csv
rotessa report dso --from 2026-01-01 --to 2026-03-31 --csv > dso.csv
```

`--csv` is on `cash`, `provision`, `chases`, `dso`, `write-offs`, `refunds` and
`instalments`. The columns are the table's own, named in lower case, money as a
plain decimal with no currency symbol, and an empty cell where the terminal shows a
dash: a file that opens in a spreadsheet should not carry a dash a spreadsheet would
read as text. The header is always the first line, even when the report has no rows,
so a file for a quiet month is still a file with columns.

## When a funder cannot pay at once

```bash
rotessa invoice plan INV-2026-00001 --instalments 3 --first 2026-04-15 --every 30
rotessa invoice instalments INV-2026-00001
rotessa report instalments --as-of 2026-05-20
rotessa invoice plan-cancel INV-2026-00001 --reason "paid in full"
```

A schedule is a record of what the funder agreed to: the parts add up to the
balance exactly, the dates run from the first one at the gap given, and a second
schedule on the same balance is refused. Payments still settle the invoice as one
claim, because splitting a payment across parts is arithmetic the funder's own
statement does not do.

Interest is calculated, never charged:

```bash
rotessa report interest --as-of 2026-04-30 --rate 8.25
```

That lists the interest that has accrued on each late invoice at an annual rate,
rounded once per invoice. Nothing is added to an invoice until somebody decides to
claim it.

## Money going back

```bash
rotessa invoice refund INV-2026-00001 --amount 6.00 --reason "paid twice"
rotessa invoice refunds INV-2026-00001
rotessa report refunds --from 2026-03-01 --to 2026-03-31
```

A refund returns money the agency is holding: it may not exceed the payments
received and not already returned, it needs a reason, and it puts the money back
on the invoice, because a balance that was settled by money that went back is a
balance again. It is not a credit note, which says the claim was never owed, and
not a void, which withdraws it.

## How long each rate has stood

```bash
rotessa report rate-ageing --from 2026-03-01 --to 2026-03-31
rotessa report rate-ageing --from 2026-03-01 --to 2026-03-31 --side carer --csv
```

A rate is dated, so the day it last changed is a fact the records hold. It is also the fact
that goes missing: the invoice keeps coming, the pay run keeps running, and nobody notices that
the hour has been worth the same for two years.

The report reads one side of the agency at a time. `--side funder` is what each contract pays an
hour against the billing that ran through it in the window; `--side carer` is what each carer
earns against the pay their delivered care carried. A contract or a carer with no change on
record has never been repriced, so the age is shown as unknown rather than as zero, and those
rows sit after the dated ones.

The longest standing rate comes first, because that is the one worth opening, and the money
beside it says whether it is worth opening at all.

## The terms a contract is agreed on

```bash
rotessa funder terms add FUN-001 --from 2026-04-01 --minimum-minutes 900 --notice-days 28 --uplift 2.5
rotessa funder terms show FUN-001
rotessa funder terms show FUN-001 --on 2026-04-01
rotessa funder terms headroom FUN-001 --week 2026-04-06
```

A contract is not only a rate. The funder agrees a floor on the minutes it will pay for in a
week, the notice either side owes before the contract ends, and the uplift the next review
carries. The rate schedule already knew what an hour is worth; these are the numbers that say
how much care has to happen and what leaving costs.

Terms are dated the way rates are. `terms add` writes a new set starting on a day, `terms show`
reads the schedule or, with `--on`, the single set in force that day, and a renegotiation is a
new row rather than an edit, so the terms a past week was measured against do not move when the
contract is renegotiated. Two sets cannot start on the same day, because "the terms in force"
would stop being a fact, and neither the floor nor the notice may be negative.

`terms headroom` puts one week's delivered minutes against the floor that week started in. It
counts the minutes that were actually delivered for the funder's clients, not the minutes that
were booked, so a cancelled visit does not count towards a floor the agency still has to meet.
A week that clears the floor reports no shortfall; a week short of it reports the minutes owed,
which is the number a funder asks about before it renews.

## Putting the agreed uplift onto the rate

```bash
rotessa funder terms uplift FUN-001 --from 2026-04-01 --dry-run
rotessa funder terms uplift FUN-001 --from 2026-04-01
```

The uplift sits on the terms and the money sits on the rate schedule, so an agreement
becomes a price only when one is put onto the other. `--dry-run` prints the arithmetic and
writes nothing; without it the new rate is scheduled from that day, exactly as a hand-entered
rate would be, which means the same audit entry and the same refusal of a second rate on a
day that already has one.

The new rate is the old one raised by the agreed basis points, rounded half up to the penny.
The plan reads the contract as it stands on the morning it starts: the uplift from the terms
in force that day and the rate in force that day, so applying a rise twice does not compound
a rate that was never agreed to.

A contract whose terms carry no uplift is refused rather than repriced by zero, and so is a
day the contract had no terms at all. Both are the desk saying it does not know what the
contract agreed, which is the one thing worth knowing before an hour's price moves.

## How many carers a client's care arrives with

```bash
rotessa report client-continuity --from 2026-03-01 --to 2026-03-31
rotessa report client-continuity --from 2026-03-01 --to 2026-03-31 --csv
```

Continuity is the thing home care sells and the rota quietly spends. Nobody books a client onto
six carers; it happens a week at a time, and by the time it is visible the client has already
told somebody.

The report counts delivered visits, so a planned visit nobody attended neither breaks nor makes
continuity, and it counts each carer once per client however many visits they did. The share is
how much of that client's care the most frequent carer carried, and a carer counts as new when
the first care they ever delivered for that client falls inside the window, which is what
separates a carer the client knows from one who walked in for the first time.

Clients with the most new carers come first, because that is the care that is changing under
them.

## Invoices that bill past the end of their contract

```bash
rotessa report invoice-after-contract --from 2026-04-01 --to 2026-06-30
rotessa report invoice-after-contract --from 2026-04-01 --to 2026-06-30 --csv
```

An invoice period comes from the month, not from the contract, so a final invoice can bill weeks
nobody is paying for. `invoice issue` now refuses the plain case: a period that starts after the
day the contract ended is not issued at all, with a hint to void it or bill the days that were
covered.

The report finds the rest, including the periods that only straddle the end. A period that starts
before the end and finishes after it bills some days the contract covers and some it does not,
which is a correction rather than a cancellation, and the days-after column says how many are in
the wrong half. Wholly unfunded invoices come first and void ones are left out: nothing will be
collected on those, so billing them past the end is history rather than a decision.

## Visits dated after the contract that funds them ended

```bash
rotessa report visit-after-contract --from 2026-04-01 --to 2026-06-30
rotessa report visit-after-contract --from 2026-04-01 --to 2026-06-30 --csv
```

Serving notice gives a contract an end day. The rota is built from care plans, which know
nothing about contracts, so the days after the end are exactly the days nobody is paying for
unless somebody looks.

The generator now stops on that day: `rota generate` counts the days past the contract's end as
`after_contract` and writes nothing for them, the same way it treats a pause. The report is the
other half, for the visits that were already on the rota when notice was served.

A visit after the end is not automatically wrong. A local authority sometimes covers a client
directly once the contract ends, and the care still has to happen. What the report separates is
care that is funded from care being delivered on hope, and the delivered minutes beside each row
say how much of the latter has already happened.

## Withdrawing a notice

```bash
rotessa funder notice withdraw FUN-001 --on 2026-04-03
rotessa funder notice list FUN-001
```

Notice served in error happens: the wrong contract, a date agreed and then unagreed, a funder who
came back before the period ran. The notice stays on the record, because it was served and the
journal says so, and the withdrawal is written beside it with the day and who did it.

A withdrawn notice stops counting everywhere the notice counted: the end day the contract was
working to, the days the rota skips, the invoice guard, and the report of contracts ending. That
is the point of withdrawing rather than deleting: one record decides all four.

Withdrawing nothing is refused rather than ignored, and so is withdrawing before the day the
notice was served, because a command that quietly does nothing is how a desk ends up believing it
is covered. Once a notice is withdrawn the contract can be served again on a later day.

## Serving notice on a contract

```bash
rotessa funder notice serve FUN-001 --on 2026-04-01 --note "moved to in-house care"
rotessa funder notice list FUN-001
rotessa report contracts-ending --from 2026-04-01 --to 2026-06-30 --csv
```

The terms say how much notice either side owes before a contract ends. Serving it is the act
that starts the clock: the contract ends the number of days the terms in force that day owe,
counted from the day notice was served, and both days are written down with the notice.

Because the end day is stored rather than recomputed, renegotiating the notice period afterwards
cannot move a contract that is already ending. That is the point: a contract being wound down
has a date, and the date does not change because somebody signed a new term.

Notice is served once. Serving it again while one is running is refused, because two end days on
one contract means the desk does not know which one it is working to.

`report contracts-ending` lists the contracts whose notice period ends in a window, soonest
first, with the clients still attached and the visits still booked for days the contract will no
longer cover. That last number is the work: care booked past the end date is care the rota will
keep delivering unless somebody moves it.

## A contract's rate and terms on one axis

```bash
rotessa funder terms timeline FUN-001
rotessa funder terms timeline FUN-001 --json
```

A rate change and a renegotiation are separate records in separate tables, and between them
they answer one question: is this contract being kept up to date? A rate that has moved twice
while the floor has not moved at all, or terms rewritten without the price following, is
obvious once the two are read in one list and invisible while they are read apart.

Entries are oldest first, so the last line is the contract as it stands. The footer names the
side that has not moved since the other last did, and stays quiet when neither lags, including
when only one side is on the record at all: a contract with no rate changes yet is not stale,
it is new.

## Reading a contract whole before renewing it

```bash
rotessa funder terms review FUN-001 --as-of 2026-04-01 --weeks 8
rotessa funder terms review FUN-001 --as-of 2026-04-01 --weeks 8 --json
```

Every fact about a contract has its own command: the terms, the rate, the weeks that came in
under the floor, what is overdue, what notice costs. The renewal conversation needs them in one
place and read from one morning, so this is a read that puts them together and writes nothing.

The window is whole weeks counted back from the week of `--as-of`, so a review on a Thursday
reads complete weeks rather than a half one that would always look short. A week before the
contract's terms start is not in the window at all: there was no floor to be under yet.

A contract with no terms agreed is reported as having none, and the review still prints the
rate, the arrears and the weeks it could read. That is the case worth catching before the
meeting: a contract nobody wrote a floor for has nothing to renew against.

## What a week under the floor is worth

```bash
rotessa report floor-topup --from 2026-03-01 --to 2026-03-31
rotessa report floor-topup --from 2026-03-01 --to 2026-03-31 --csv
```

A funder that agrees a weekly floor is agreeing to pay for those minutes whether or not the
agency delivered them. Where the delivered minutes fall short, the difference is money the
contract allows the agency to bill, and nobody bills it because nobody adds it up.

Each week is priced at the rate in force on the day that week started, not the rate today, so a
rise that arrived mid-window is not applied to weeks that ran before it. Minutes are priced at
the hourly rate rounded half up to the penny, and the total is the sum of the priced weeks
rather than a rounded total, so the figure matches the lines a person would actually bill.

Weeks that met their floor are not in the report. A week with no terms in force is not either:
there was no floor to be under, and inventing one would be worse than leaving it out.

## Which contracts came in under their floor

```bash
rotessa report contract-week --week 2026-04-06
rotessa report contract-week --week 2026-04-06 --csv
```

A funder agrees a floor on the minutes it will pay for in a week, and the desk books care
against it. Nothing compares the two on its own, so a week can come in under the floor for
months with no trace but the money that never arrived.

The report reads the terms in force at the start of the week, not the terms as they stand now,
so a contract renegotiated in June is still judged against what it owed in March. It counts
minutes that were delivered, not minutes that were booked: a planned visit nobody attended is
not care the floor was met with.

Rows are ordered by shortfall, largest first, because the worst contract is the one to open. A
contract with no terms agreed for that week is not in the report at all, which is itself worth
noticing: it means nobody has written the floor down yet.

## Visits one carer is booked on twice

```bash
rotessa report overlaps --from 2026-03-01 --to 2026-03-31
```

The rota is built one visit at a time, so two visits can land on the same carer with windows
that overlap. The carer cannot keep both: one starts late or is missed, and both are paid for.
Each visit looks right on its own, which is why the report reads them against each other.

A pair is read from the booked windows, because that is what the carer was told to do. Only the
states where somebody was expected count: a planned visit nobody is on is a gap in the rota, and
the uncovered report is where that belongs. The minutes are what the two windows share, priced at
the carer's rate on the day, so the figure is what the clash costs rather than what it bills.

## How much of a funded week is unbooked

```bash
rotessa report cap-headroom --as-of 2026-03-31
```

A contract funds a number of hours a week. The plans of its clients ask for some of them, and
the difference is care the agency is already paid to provide and nobody has booked. In the other
direction, a plan that asks for more than the cap is care that will be delivered and cannot be
billed, week after week, before anybody is even rostered.

The report reads the active plan of each client, because a superseded version is what the care
used to be. A contract with no fixed week shows a dash rather than a headroom: nothing is being
used up, so there is nothing to measure it against.

`rotessa report unfunded` answers the other question, which is what the care past the cap came
to once it had been delivered. This one is the week ahead of that.

## Care that ends in the window

```bash
rotessa report plan-endings --from 2026-04-01 --to 2026-06-30
rotessa report plan-endings --from 2026-04-01 --to 2026-06-30 --csv
```

A plan carries the day its care ends. Until that day it is a row nobody looks at: the rota fills
the week and the invoice bills it, so the first sign that a client's care is over is a visit
nobody is on.

The report reads the end dates ahead of time and prices them, at the minutes a week the plan
asks for and the rate its contract pays. That is what has to be replaced, which is a different
question from how many plans are closing.

A client whose plan was rewritten appears once per version, because each version carries its own
end date. A plan with no end date is care with no end in sight and is not in the list.

## How long the carers have stayed

```bash
rotessa report carer-tenure --from 2026-03-01 --to 2026-03-31
```

The rota says who is working and the pay run says what the work cost. Neither says how long the
person doing it has been here, and that is what a rota's resilience rests on.

The stay is counted from the day the carer was taken on to the last day of the window, and the
work is the care they delivered in it, priced at the rate in force on each delivery day. A carer
who has left is kept in the list: their stay is the number the agency is trying to lengthen, and
a median that only counts the people still here flatters it.

Two medians are printed for that reason, one for each group, because a team of four long servers
and a queue of leavers average into a figure that describes neither.

## Care nobody billed

```bash
rotessa report unbilled-care --from 2026-03-01 --to 2026-03-31
```

Every money report starts from the invoices, so care that was delivered and never billed is
invisible to all of them: it costs the carer's pay and returns nothing, and no ageing report can
show it because there is no debt to age.

The hours report asks the same question about the agency's month. This asks it about a client,
because the agency's own month can hide a client nobody billed while another was billed twice.

The two sides are read from their own dates: care is delivered on the day of the visit and is
billed on the invoice that covers it, which is issued later. So a window read this way is a
comparison rather than a reconciliation, and the gap is a lead to follow rather than a loss
already taken. A client billed for more minutes than were delivered is not in the list: that is a
different question, and the billing hours report is where it belongs.

## What an hour of a contract leaves

```bash
rotessa report funder-hour-margin --from 2026-03-01 --to 2026-03-31
rotessa report funder-hour-margin --from 2026-03-01 --to 2026-03-31 --csv
```

The margin report says what each contract made over a window, and the hour report says what the
agency's own hour left. Neither answers the question a renewal asks: this contract is big, but is
its hour thin?

The figures are the margin report's own, read against the care delivered to that contract's
clients, so the two reports cannot disagree about the money. Only the denominator is new.

A contract with no care delivered in the window has no hour to divide by and shows a dash rather
than a zero, and those contracts sit after the ones with an hour to read.

## How close a contract is to its arrears limit

```bash
rotessa report arrears-headroom --as-of 2026-03-31
```

A contract can carry a figure a funder may owe before a new invoice is refused. The refusal
happens when somebody tries to bill, which is the worst moment to find out: the work is done and
the period is closed.

The report reads the same ageing rows the refusal reads, so the two cannot disagree about what is
late. The room beside each contract is what may still fall overdue before the next invoice is
turned away, and a contract with no agreed limit shows a dash rather than a figure: nothing is
being measured, so there is no room to run out of.

## Clients billed off their contract's rate

```bash
rotessa report rate-drift --from 2026-03-01 --to 2026-03-31
```

Compare funded charges with the value of the same minutes at their delivery-day rates.
Unfunded minutes and later credits do not change the contractual hourly rate.
The report keeps the original care period and dates subsequent adjustments separately.

## How wide the pay rates run

```bash
rotessa report pay-spread
rotessa report pay-spread --csv
```

A pay rate is agreed with a carer rather than with a team, so two people doing the same work can
be on very different money, and nothing in the pay run says so: it adds up whatever it was given.

Employed staff and bank staff are read apart, because the two are paid on different terms and
mixing them makes a spread that belongs to neither. The median sits beside the two ends so a
single high rate at one end is not mistaken for a whole team on it.

## Which carer's visits happen

```bash
rotessa report carer-reliability --from 2026-03-01 --to 2026-03-31
```

The absence report says who was away and the missed-visit report says which visits were not done.
Neither says who the misses belong to, and the two answers are different problems: one carer
missing a visit a month for a year is a conversation, and misses spread evenly are a rota that is
too tight.

A visit counts against the carer it was given to, and only in the states where somebody was
expected, so a planned visit nobody is on is a gap in the rota rather than a carer's miss. The
value beside each miss is what the client's contract pays for that care, which is what the agency
did not earn.

## What a bank hour costs over an employed one

```bash
rotessa report bank-premium --from 2026-01-01 --to 2026-06-30
```

The pay mix says how much of the wage bill went to bank staff, and the pay rate trend says what an
hour of paid care cost. Neither says what the bank hours cost over the employed ones.

Both sides are read from the pay mix, so the two reports cannot disagree about the money. A month
with no hours on one side has no premium to show rather than a premium of zero, and the money the
difference came to is shown beside it: the premium is a rate, and what it cost is the bill.

## What each client's week is worth

```bash
rotessa report client-plan-value --as-of 2026-03-31
rotessa report client-plan-value --as-of 2026-03-31 --csv
```

The plan says what care a client is due and the contract says what an hour of it is worth, so the
two together are the value of the week the agency has agreed to deliver. Nothing adds that up per
client: the rota works a week at a time and the invoice works a month at a time.

The figure is the plan as written, not the care delivered. What arrived is a different question,
and the client delivery report answers it. A plan that has ended is not worth a week and is not in
the book.

## How much of the billing one client carries

```bash
rotessa report client-concentration --from 2026-03-01 --to 2026-03-31
```

The concentration report asks this about a funder, and a funder is a contract: losing one is a
negotiation. A client is a person, and losing one is quieter. A book where a tenth of the clients
carry half the billing loses half its money one discharge at a time.

The shares compare clients' billed minutes and money by month of care. A later
correction changes the shares in the month it is posted.

## What the invoices charged in tax

```bash
rotessa report invoice-tax --from 2026-01-01 --to 2026-06-30
```

The billing reports read the totals, and a total carries its tax inside it without saying so. Two
months that billed the same money can be two different months for the agency: the one that charged
tax collected money that belongs to somebody else, and the one that charged none kept all of it.

The rate is the tax over the subtotal, so it can be read against whatever the contract says the
charge should be. A month that billed nothing has no rate rather than a rate of zero, and a void
invoice charged nothing at all and is left out.

## How long a complaint takes to answer

```bash
rotessa report complaint-lag --from 2026-01-01 --to 2026-06-30
```

The complaints report says which are open and what is late, and the outcomes report says how a
period's complaints ended. Neither says how long the ones that finished took, which is the figure
a funder asks for and the one the agency can move.

Every step is counted from the day the complaint was received, because that is the clock the
complainant is watching. A step that has not happened is shown as a dash and left out of the
median: an open complaint that has waited three weeks is not a complaint that closed in three
weeks.

## What each kind of care costs

```bash
rotessa report task-cost --from 2026-03-01 --to 2026-03-31
```

The task mix says what the delivered care consisted of and the unit cost says what an hour costs on
average. Neither says which kinds of care are the expensive ones: an hour of personal care and an
hour of a medication round can be paid at very different rates, and the average hides both.

The minutes are the care that reached a client and the pay is those minutes at the rate of the
carer who delivered them, so the figure is the one the pay run is built from rather than a
negotiated rate. A visit that delivered no care costs nothing and is not in the list.

## How long a period waits to be billed

```bash
rotessa report billing-lag --from 2026-01-01 --to 2026-06-30
```

The invoice lag report says how long the agency takes to bill, month by month. A month is the
agency's own habit, and it hides the contract that is always late: one funder's invoices are built
the day the period closes and another's wait three weeks, and the agency's average is neither.

Billing lag groups amounts by month of care. The wait runs from the end of the period
to the actual issue date. A void or credit changes the amount when posted and adds no
wait. A replacement has its own issue date and wait. The separate invoice lag report
counts documents by issue date.

## The rate changes made in a window

```bash
rotessa report rate-changes --from 2026-01-01 --to 2026-12-31
rotessa report rate-changes --from 2026-01-01 --to 2026-12-31 --side carer --csv
```

The rate ageing report says how long each rate has stood and the rate trend says what an hour was
worth month by month. Neither says what was agreed: a rate that moved three times in a year and a
rate that moved once can end at the same figure, and the negotiation behind them is a different
story.

Each change is read against the rate in force the day before it, because that is what it replaced.
A first rate on a contract has nothing behind it, and it is shown without a change rather than as a
rise from zero.

## What happened to the doses

```bash
rotessa report medication-outcomes --from 2026-03-01 --to 2026-03-31
```

The medication gaps report says which doses nobody answered for. This says what the answers were: a
refusal is a clinical decision and a miss is a failure, and both are recorded against the same dose
in the same way, so the mix only appears when the outcomes are counted apart.

Every dose counted here has an outcome recorded against it. A dose with nothing recorded is a gap
rather than an outcome, and the gaps report is where it belongs.

## Every term of a contract in one place

```bash
rotessa report contract-terms --as-of 2026-03-31
rotessa report contract-terms --as-of 2026-03-31 --csv
```

A funder's terms are spread over four places: the rate on the funder, the funded week on the funder,
the retention and the arrears limit set through their own commands, and the rate schedule underneath
them all. Nobody reads them together, and a contract is agreed or renewed as a whole.

The rate shown is the one in force on the day asked for, so a rate that was scheduled and has not
started yet reads as the old rate. A contract with no fixed week has no week to price, and the
funded total only adds up the ones that do.

## How long a client's care was paused

```bash
rotessa report client-pauses --from 2026-01-01 --to 2026-12-31
```

A pause is a stretch of days when a client's care is suspended: a hospital stay, a holiday, a family
taking over. The rota cancels the visits and the invoice stops billing them, and neither says how
much of the year a client spent paused.

The days are counted inside the window only, so a pause that straddles its start or its end counts
for the part that falls inside. The visits beside them are the ones actually cancelled on a paused
day, which is what the pause cost the rota rather than what it might have cost.

## Which clients the complaints are about

```bash
rotessa report complaint-clients --from 2026-01-01 --to 2026-06-30
```

The complaints report says what is open and the outcomes report says how a period's complaints
ended. Neither says who they were about, and the two answers lead to different work: one client
with four complaints is a care plan to look at, and four clients with one each is a bad month.

A complaint raised about nobody in particular names no client, so it is counted apart rather than
dropped. The number that is not about a client is part of the picture, and it is printed beside the
rest.

## What a pay run paid for against the care behind it

```bash
rotessa report pay-variance --from 2026-01-01 --to 2026-06-30
```

A pay run is built from the visits behind it, and then it is a figure on its own: the minutes it
paid for and the money it moved. Nothing compares the two afterwards, so a run that paid for care
nobody delivered looks exactly like a run that did.

The delivered side is the care completed for that carer inside the run's own period, priced at the
rate in force on each delivery day, which is how the run was built. A gap is a lead rather than an
accusation: travel and waiting are paid and not delivered, and a run can be right with a gap. A run
that paid less than the care behind it is not in the list.

## How late the notes are written

```bash
rotessa report note-lag --from 2026-03-01 --to 2026-03-31
```

The notes report says which visits have nothing written about them. It says nothing about the ones
that do, and a note typed a week later is a note written from memory: the detail that mattered has
gone and the record says the visit was fine.

The lag runs from the visit's own day to the day its first note was recorded, so a note written the
same day is zero and one written the next morning is one. A visit with no note has no lag: it is
counted apart, because a missing note is a different problem and the notes report is where it
belongs.

## Which clients refuse their medicine

```bash
rotessa report medication-refusals --from 2026-03-01 --to 2026-03-31
```

The medication gaps report says which doses nobody answered for and the outcomes report says what
the answers were across the agency. Neither says who the refusals belong to, and a refusal is a
conversation with a person: one client refusing half their doses is a care plan to revisit, and a
handful of refusals spread across the book is a different month.

A refusal is counted where the outcome says so. A dose withheld is a clinical decision or a supply
problem rather than a refusal, and it is counted beside the refusals rather than inside them.

## What the planned care is worth by kind

```bash
rotessa report plan-task-value --as-of 2026-03-31
```

The plan mix says what the active plans ask for and the client plan value says what each client's
week is worth. Neither says which kinds of care the money is in, and that is the question a contract
is renegotiated with: an hour of personal care and an hour of a medication round are planned in the
same table, and the book's shape is still not the same.

The value is the plan as written, at the rate the client's contract pays, so it is the week the
agency has agreed to deliver. A client with no active plan is not in the book, and a plan that has
been superseded is history rather than an agreement.

## How long a funder's query takes to settle

```bash
rotessa report dispute-lag --from 2026-01-01 --to 2026-06-30
```

The dispute ageing report says how long the open ones have been open, and the outcomes report says
how a period's disputes ended. Neither says how long the ones that settled took, which is the figure
that decides whether a query is a conversation or a habit.

The lag runs from the day the funder opened the query to the day it was resolved. While it is open
the money is claimed and not owed, so a slow query is cash the agency has earned and cannot spend,
and the amount held is printed beside the days.

## How long after a return the interview happens

```bash
rotessa report absence-interview-lag --from 2026-01-01 --to 2026-06-30
```

The absence report says who is away now and which absences still owe an interview. It says nothing
about the ones that were held, and a conversation held three weeks after the return is a conversation
about a memory rather than about what happened.

The lag runs from the day the absence ended to the day the interview was held. An absence that has
not ended has no interview to have, and one that ended with nothing recorded is counted apart rather
than as a lag of zero.

## What each kind of care earns

```bash
rotessa report task-margin --from 2026-03-01 --to 2026-03-31
```

The task cost report prices the delivered care in pay and the task mix says what the care consisted
of. Neither puts the two sides of the same hour together, and a kind of care can be the busiest and
still be the one that earns least over what it costs to deliver.

The value is the delivered minutes at the rate the client's contract pays and the cost is the same
minutes at the carer's rate, so the two sides are the same care read twice rather than two different
measures. All delivered care is valued, also above the funded hours, and the line underneath says how
many hours on the bills nobody pays for. The thinnest hour comes first.

## What an hour of a client's care leaves

```bash
rotessa report client-hour-margin --from 2026-03-01 --to 2026-03-31
```

The client margin report says what each client made over a window and the hour report says what the
agency's own hour left. Neither answers the question a care plan review asks: this client is
profitable, but is the hour behind it thin?

The figures are the client margin report's own, read against the care delivered to that client, so the
two reports cannot disagree about the money. A client with no care delivered in the window has no hour
to divide by and shows a dash, and those clients sit after the ones with an hour to read.

## How many clients a contract carries

```bash
rotessa report funder-clients --as-of 2026-03-31
```

The funder hours share says how much of the rota a contract carries and the client concentration
report says how much of the billing one client is. Neither says how a contract's money is spread
inside it: a contract of four large clients and one of forty small ones are the same billing and very
different work.

The value is the plan as written at the contract's rate, so it is the week the agency has agreed to
deliver. A contract with clients but no plan lines keeps its row with nothing planned, because that is
a finding rather than a gap in the report.

## What an overdue review is worth

```bash
rotessa report plan-review-value --as-of 2026-03-31
```

The reviews report lists the care plan reviews that are due. A list of dates is easy to leave alone,
because nothing on it says what it costs to leave it: the money is in the care the plan still asks
for, week after week, on an agreement nobody has looked at since.

The value is the plan as written at the contract's rate and the lateness runs from the day the review
fell due to the day the report is asked for. A plan with no review date is not overdue, and it is not
in the list.

## What each carer's work earns

```bash
rotessa report carer-margin --from 2026-03-01 --to 2026-03-31
```

The carer cost report says what a carer's hour costs and the carer hours share says how much of the
rota each one carries. Neither says what a carer's own work earns: a carer on a high rate whose
clients are on a low contract can cost the agency money every week and never appear anywhere.

The value is the delivered minutes at the rate the client's contract pays and the cost is the same
minutes at the carer's rate, so both sides are the same care read twice. All delivered care is
valued, also above the funded hours, and the line underneath says how many hours on the bills nobody
pays for. The thinnest hour comes first, and a carer who delivered nothing in the window is not in the list.

## What each client was billed month by month

```bash
rotessa report client-billing-trend --from 2026-01-01 --to 2026-06-30
```

The client billing report gives one window as a single figure per client. A window is the wrong shape
for a client whose care is growing or shrinking: two clients can bill the same over a quarter with one
of them climbing and the other falling away.

The first bill follows the month of care. Corrections appear in the month they
are posted. A month with no activity has no row.

## How much of the rota a contract carried, month by month

```bash
rotessa report funder-hours-trend --from 2026-01-01 --to 2026-06-30
```

The funder hours share gives a contract's share of one window. A share of one window says nothing
about a contract that is growing into the agency or one that is quietly leaving it, and both are
visible only when the months are read apart.

The hours are the care delivered to each contract's clients in the month it was delivered, so a
month is the month the care happened rather than the month it was invoiced.

## How much care each client had, month by month

```bash
rotessa report client-hours-trend --from 2026-01-01 --to 2026-06-30
```

The client hours share gives a client's share of one window. A client whose hours are halving is
visible only when the months are read apart, and that is the client whose care plan is about to be
reviewed or whose package is about to move.

The hours are the care delivered in the month it was delivered, so a month is the month the care
happened rather than the month it was invoiced.

## What was given up on, month by month

```bash
rotessa report write-off-trend --from 2026-01-01 --to 2026-06-30
```

The write-offs report lists the balances a period gave up on and why. A list is read once and
forgotten; the month-by-month figure is what shows whether giving up is a habit that is growing or a
bad quarter that has passed.

The month is the month the balance was written off, which is the day the decision was taken rather
than the day the invoice was issued.

## How much training was completed, month by month

```bash
rotessa report training-trend --from 2026-01-01 --to 2026-06-30
```

The training renewals report looks forward at the certificates that are about to lapse and the course
mix says how many carers hold each one. Neither says how much training the agency actually got
through, and a month that completed nothing is the month before the renewals pile up.

The month is the month the certificate was completed, and a certificate is counted once however many
carers share the course.

## What care the agency won

```bash
rotessa report new-business --from 2026-01-01 --to 2026-06-30
```

The client movement report says who is on the books month by month and the plan churn report says how
often a plan is rewritten. Neither says what the agency actually won: a plan that starts is either a
new client or a rewritten version of one it already had, and only the first is business.

A client whose earliest plan starts inside the window is new. The value is that plan's week at the
contract's rate, so the figure is what the win is worth rather than what it billed. Rewritten plans
are counted beside the wins rather than inside them.

## How much of the team was supervised, month by month

```bash
rotessa report supervision-coverage --from 2026-01-01 --to 2026-06-30
```

The supervision report says which carers are missing a conversation or have one falling due, and the
supervision trend counts the conversations a month. Neither says how much of the team that is: forty
conversations across forty carers is a covered team, and forty across eighty is half of one.

The carers are the ones on the books at the end of the month, counted from the day each was taken on,
because a carer who joined in March was not covered in January and should not be counted there.

## Who joined the team, month by month

```bash
rotessa report carer-movement --from 2026-01-01 --to 2026-06-30
```

The carer tenure report says how long each carer has stayed and the utilisation report says how much
of the contracted week the team is working. Neither says whether the team is growing: a month that
took on four carers and lost five looks the same as a month that did nothing.

A carer joins on the day the record was created, which is a date the agency has. There is no date a
carer left, only the status, so the leavers are counted as a figure of today rather than a month: the
report says which month each carer joined and how many were on the books at each month end.

## What each contract made, month by month

```bash
rotessa report funder-margin-trend --from 2026-01-01 --to 2026-06-30
```

The funder margin report gives one window per contract and the margin report gives the agency's own
month. Neither shows a contract that was profitable last quarter and is not this one: the window
averages the two together and the agency's month buries it in the other contracts.

The first bill and pay for delivered care share a care month. Later corrections appear
in the months they were posted.

## What an hour of each carer's work cost, month by month

```bash
rotessa report carer-cost-trend --from 2026-01-01 --to 2026-06-30
```

The carer cost report gives one window per carer and the pay rate trend gives the agency's own month.
Neither shows a carer whose cost is climbing while the agency's average sits still, which is what a
rate change and a heavier round look like together.

The pay is the delivered minutes at the carer's rate in force on each delivery day, which is the way
the pay run is built, and the hours are the same minutes, so the two are one figure read twice.

## What is held in open queries

```bash
rotessa report dispute-exposure --as-of 2026-03-31
```

The dispute ageing report bands the open queries by how long they have been open and the dispute
share says what part of a funder's billing is in an argument. Neither says what a contract is holding
back today, which is the figure a collection conversation starts with.

A query is open while nothing has been resolved against it. The money is claimed and not owed until
it settles, so it is cash the agency has earned and cannot spend, and the oldest one says how long
that has been true.

## How much pay the agency ran, month by month

```bash
rotessa report pay-run-trend --from 2026-01-01 --to 2026-06-30
```

The pay mix says how a month's wage bill splits between employed and bank staff and the pay rate trend
says what an hour cost. Neither says how big the run itself was: a month that paid the same money to
twice as many carers is a month with twice the admin and half the hours each.

The month is the month a pay period starts in, which is the month the run belongs to in every other
money report, and the carers are the ones the month's runs named.

## The contracted hours against the delivered ones

```bash
rotessa report carer-hours-gap --from 2026-01-01 --to 2026-06-30
```

This report and `utilisation` prorate weekly contracted minutes by the number of days
in the window, divided by seven. Count from the carer's joining day and round to
whole minutes for each carer and month. In text, 31:15 means 31 hours and 15 minutes.

## How often medicine was refused, month by month

```bash
rotessa report refusal-trend --from 2026-01-01 --to 2026-06-30
```

The medication refusals report says which clients refused a dose in one window and the outcomes
report says what the answers were across the agency. Neither shows whether refusing is getting more
common: a month with two refusals out of sixty doses and a month with two out of six are the same
count and a different problem.

Every recorded dose is the denominator, so a month that recorded fewer doses cannot look better by
being quiet. A withheld dose is counted beside the refusals rather than inside them.

## What the schedules put down, month by month

```bash
rotessa report instalment-due --from 2026-01-01 --to 2026-06-30
```

The instalment list shows the parts of one invoice's schedule and the arrears report shows what is late.
Neither shows the month the schedules land in: a month with six instalments due on one day is a month
the bank has to cover, and a schedule spread over a quarter is the same money with room around it.

An instalment is read against the month it falls due in, and the invoices figure is how many schedules
touch the month, so a month with many small parts is not read as a bigger month than it is.

## How serious each month's incidents were

```bash
rotessa report incident-severity --from 2026-01-01 --to 2026-06-30
```

The incident list shows what happened and the incident state counts show what is still open. Neither
says how serious the month was: twenty slips and twenty safeguarding concerns are the same count and a
different inspection, and a month whose share of high incidents doubled is the month to look at.

An incident is read against the month it happened in, and the share is of that month's incidents, so a
busy month is not read as a worse one.

## Days of care suspended, month by month

```bash
rotessa report pause-days --from 2026-01-01 --to 2026-06-30
```

The pause list shows who is suspended now and the rota shows what is left to fill. Neither says how much
of a month went by with care suspended: three one-week pauses and one three-week pause look the same in
a list of names, and only one of them is a month of lost hours.

Days are counted inside the month they fall in, so a pause that runs from January into February is split
between the two rather than counted whole against the month it started in.

## How hard unpaid invoices were chased, month by month

```bash
rotessa report reminder-pace --from 2026-01-01 --to 2026-06-30
```

The reminder list shows what went out and the aged debt report shows what is still owed. Neither shows
the pace: a month that sent forty emails about nine invoices is a month of pressure, and a month that
sent nine letters about forty invoices is a month of waiting, and both read as one number of reminders.

A reminder is read against the month it was sent in, the invoice count is the distinct invoices chased,
and the route split says whether the agency was writing or calling.

## Which carer courses run out, month by month

```bash
rotessa report training-expiry --from 2026-01-01 --to 2026-06-30
```

The training list shows what each carer has done and the training compliance report shows who is short
of a course now. Neither shows the month a batch runs out together: a month with a dozen refreshers in
it is a month of booking trainers, and a month where most of them are the same course is one booking
away from being closed.

## Visit hours lost to cancellation, month by month

```bash
rotessa report cancellation-hours --from 2026-01-01 --to 2026-06-30
```

The cancellation list shows what was called off and the visit state counts show how many visits were
cancelled. Neither says what it cost in hours: twenty five-minute calls and four two-hour calls are the
same count and a different week for the rota. Hours are the cancelled visits' own planned minutes, and
the share is of every visit due that month.

## How long carers went between supervisions

```bash
rotessa report supervision-gap --from 2026-01-01 --to 2026-06-30
```

The supervision list shows who was seen and when, and the supervision due report shows who is next.
Neither shows the gap: a carer seen twice in one week and then not for four months reads as two
supervisions in a list, and the four months are the part a commissioner asks about.

A gap is measured between two supervisions of the same carer and is read against the month of the later
one, so a long silence shows up in the month it ended. The last line counts the carers whose next
supervision was due before the window ended.

## Which carer documents run out, month by month

```bash
rotessa report credential-expiry --from 2026-01-01 --to 2026-06-30
```

The credential list shows what each carer holds and the compliance pack shows what has already lapsed.
Neither shows the month a batch of documents runs out together: a month with nine renewals in it is a
month of chasing, and a carer with two documents expiring in the same week cannot be rostered if one of
them is missed.

Documents are counted against the month they expire in, and a carer is counted once for each month they
appear in, so the carer figure is people to chase rather than documents to chase.

## What was written off, by reason

```bash
rotessa report write-off-reasons --from 2026-01-01 --to 2026-06-30
```

The write-off list shows what was given up and the aged debt report shows what is still owed. Neither
groups the write-offs by reason: a month where most of the money went for one reason is a month that
points at the funder, the paperwork or the rota, and the total alone points at nothing.

Each reason is read against the month it was written off in, biggest first inside the month, and the
share is of that month's whole write-off so a reason's growth shows even when the total is flat.

## What came off the invoices, by reason

```bash
rotessa report credit-reasons --from 2026-01-01 --to 2026-06-30
```

The credit note list shows what was written off and the tax report shows what the reductions did to the
tax. Neither groups them by reason: a month where most of the money came off for one reason is a month
that points at the rota, the funder or the paperwork, and a total alone points at nothing.

Each reason is read against the month it was issued in, biggest first inside the month, and the share is
of that month's whole reduction so a reason's growth shows even when the total is flat.

## How long a carer waited to be paid, month by month

```bash
rotessa report pay-lag-trend --from 2026-01-01 --to 2026-06-30
```

The unpaid pay report shows what is still owed and the pay run trend shows how much was run. Neither
says how long the wait was: a month that paid on the third day and a month that paid on the twentieth
both read as paid, and only one of them is a carer looking for another job.

The wait is counted from the end of the period the money was for to the day it left the account, so a
fortnightly period paid a week late shows as seven days rather than as nothing. A line with no payment
date has no wait to measure and is counted as still owed instead.

## Which plans can never come up for review

```bash
rotessa report plan-no-review
```

The review lag and review value reports both read a review date. A plan written without one is never
due: the client's needs change, the plan is not looked at, and the review reports say everything is
up to date because nothing is late.

## Which clients have no evacuation plan

```bash
rotessa report client-no-peep
```

A PEEP is the page a fire officer asks for: how this person leaves the building, and who helps. The
client reports count the clients, and nothing counts the ones whose plan is missing, because a missing
document is not a row anywhere.

## Which active clients have no plan

```bash
rotessa report client-no-plan --from 2026-01-01 --to 2026-06-30
```

The plan value report prices the plans that exist and the review reports chase the ones that are
overdue. A client with no plan at all appears in neither: their care is being delivered, the rota was
written from something, and there is no document saying what was agreed, so nothing can be reviewed,
priced or defended when the funder asks.

A client counts when their care is active and no plan of theirs is active.

## Which carers hold no credential

```bash
rotessa report credential-none
```

The expiring and lapsed reports both read the credentials that exist. A carer with no credential row
at all is invisible to them: nothing is expiring and nothing has lapsed, so the compliance reports
read clean while the carer has never had a background check or a right-to-work recorded.

## Which weeks were never sent to the carers

```bash
rotessa report rota-unpublished --as-of 2026-03-16 --weeks 4
```

Publishing a week is the step that tells the carers what they are doing. Until it happens the rota
exists in the office and nowhere else, and the reports that read the diary read it as covered. Nothing
counts the weeks still waiting, so a fortnight can go out with nobody told and the file looks ready.

## Which clients have no number

```bash
rotessa report client-no-telephone
```

A coordinator rings the client to check a change, a carer rings to say they are late, and the office
rings when a visit is missed. The number is optional on the client record, so a client can be active,
rostered and billed with nothing to ring.

## Which clients have nobody to ring

```bash
rotessa report client-no-contact
```

A client record carries contacts: family, a neighbour, a social worker, and one of them marked as the
person to call in an emergency. Nothing counts the clients with none, because an absent contact is not
a row: the file looks complete, and the first time somebody needs to ring, there is no number.

## Which clients a carer cannot find or get in to

```bash
rotessa report client-no-address
```

An address is what a new carer is sent, and the access notes are how they get through the door. Both
are optional on the client record, so a client can be active, planned, rostered and billed with
neither: the visit happens because somebody already knows the way, and the first carer who does not is
the one who finds out.

## Which carers hold no skill

```bash
rotessa report carer-no-skill
```

Every visit that needs a skill is matched against what the carer holds, and the cover run refuses a
carer who lacks one. A carer with no skill recorded is refused by every such visit and can only take
the ones that ask for nothing, which is a rota slot nobody noticed they were losing.

## Which medicines never run out

```bash
rotessa report medication-no-end
```

A medicine is recorded with the day it starts and, when the surgery says so, the day it stops. One
with no end date stays in force for ever: it keeps appearing in every round, the carer keeps being
asked for a dose nobody has reviewed, and the medication reports count it as live care.

## Which medicines say nothing about how they are given

```bash
rotessa report medication-no-instructions
```

A medicine row carries the name, the dose, the route and the minute it is due. The instructions are
what the carer reads at the door: with food, crush it, leave it in the box, ring the surgery if it is
refused. A dose with no instructions is a task with no guidance, and the medication reports count it
as care that was covered.

## Which funders have no weekly cap

```bash
rotessa report funder-no-cap
```

The cap headroom report measures each client's week against the funder's cap. A funder with no cap set
is not in it: there is no number to measure against, so nothing is over, and care can be booked past
what anybody agreed to pay for.

## Which absences say nothing about why

```bash
rotessa report absence-no-reason --from 2026-01-01 --to 2026-06-30
```

An absence is a period a carer did not work, and the reason is what makes it readable afterwards: sick,
a family emergency, an unauthorised day off. The reason is optional on the record, so an absence can sit
in the file with nothing beside it, and the reports that count kinds of absence count it as nothing.

## Which complaints name no client

```bash
rotessa report complaint-no-client --from 2026-01-01 --to 2026-06-30
```

A complaint is raised about care: a late carer, a missed visit, a hurtful word. The client it concerns
is what makes it possible to look at the visits, the carer and the plan afterwards. A complaint with no
client on it is a note in a file: it cannot be joined to anything, and the client reports never see it.

## Which complaints were never acknowledged

```bash
rotessa report complaint-no-ack --from 2026-01-01 --to 2026-06-30
```

A complaint is answered by an outcome and closed by a decision, and both reports read the answer.
Acknowledgement is the step before: the person who complained is told it was received and when to
expect an answer. A complaint answered without ever being acknowledged looks handled in the file and
felt ignored to the person who raised it.

## Which supervisions say nothing

```bash
rotessa report supervision-no-notes --from 2026-01-01 --to 2026-06-30
```

A supervision row says the conversation happened and when the next one is due. The notes are what the
conversation was about: a worry about a client, a carer's own stress, an agreement to change a shift.
A supervision with no notes is a box ticked, and every report that counts supervisions reads it as a
conversation the agency can point to.

## Which courses carry no certificate number

```bash
rotessa report training-no-reference
```

A course is recorded with the certificate that proves it. The number is what an inspector checks when
the paper is in a folder, and what a re-booking asks for. A course with no number is a claim the agency
cannot evidence, and every report that counts training counts it as done.

## Which courses name no provider

```bash
rotessa report training-no-provider
```

A training record says what the carer was taught, when, and by whom. The provider is who an inspector
rings when the certificate is queried, and it is what a re-booking needs. A course with no provider is a
claim with no source behind it.

## Which clearances carry no number

```bash
rotessa report credential-no-reference
```

A background check or a right-to-work has a number on it, and the number is what an inspector asks for when
the certificate itself is in a folder somewhere. A clearance recorded without one cannot be checked
against the issuing body, so the file says the carer is cleared and nothing can prove it.

## Which clearances can never come up for renewal

```bash
rotessa report credential-no-expiry
```

The expiring and lapsed reports both read an expiry date. A background check or a right-to-work written down
without one never appears in either: the clearance looks valid for ever, the renewal diary stays
empty, and the file cannot say when it runs out.

## Which courses can never come due

```bash
rotessa report training-no-expiry
```

The expiring and lapsed reports both read an expiry date. A course written down without one never
expires, so it never appears in either: the carer looks trained for good, the renewal diary stays
empty, and the file cannot answer when the certificate runs out.

## Which pay runs cannot be matched to the bank

```bash
rotessa report pay-no-reference
```

Recording a pay run as paid is the claim that the money left the account. A run marked paid with no
reference is a claim nobody can check later: the bank line has no partner in the file, so a
reconciliation has to be rebuilt from memory, and a carer who says they were never paid cannot be
answered either way.

## Which plans generate no visits

```bash
rotessa report plan-no-lines
```

A plan is what the rota is written from: each line is a weekly visit the client is entitled to. A
plan with no lines is a document that agrees to nothing, so the client has a plan on file, the plan
reports count them, and no visit is ever generated from it.

## Which visits have no plan line

```bash
rotessa report visit-no-plan --from 2026-01-01 --to 2026-06-30
```

The unbilled care report counts the minutes nobody invoiced. It cannot see the visit that has no plan
line at all: nobody agreed to it, so there is no funded minutes figure to measure it against, and it
reads as ordinary care in every report that counts visits.

## Which invoice lines bill nothing

```bash
rotessa report invoice-zero-lines
```

A funded line with zero value needs checking. Minutes beyond the cap are free and are excluded.

## Which invoice lines describe nothing

```bash
rotessa report invoice-line-no-description
```

A line says which client, what care, how many visits and minutes, and at what rate. The description is
the "what care" part, and it is what a funder's finance team reads before they pay. A line with no
description is a number with a client reference beside it.

## Which invoices say nothing about when they went out

```bash
rotessa report invoice-no-issue-date
```

An issued invoice carries the day it went out: it is what the ageing runs from, what the reminder
timeline is measured against, and what a funder's finance team asks for when the number is queried. An
invoice in an issued state with no issue date is on the books and undated.

## Which invoices name no day to pay them by

```bash
rotessa report invoice-no-due
```

Every ageing, chase and cash report reads a due date. An invoice with no due date is invisible to all
of them: it is not late, it is not in the aged debt, and no reminder is ever due, while the funder
holds a document that asks for money and names no day.

## Which invoices say nothing about what they claim

```bash
rotessa report invoice-no-lines
```

An invoice is raised from the visits a period delivered. One that went out with no lines has a total
nobody can check, a funder who cannot reconcile it, and a dispute waiting to happen: the amount is on
the document and the reason is not.

An invoice counts when it has been issued and holds no lines at all.

## Which invoices were never chased

```bash
rotessa report invoice-unreminded --from 2026-01-01 --to 2026-01-31
```

The reminder pace report counts how often reminders go out and the invoice overdue report says what
is late. Neither names the invoice nobody wrote to the funder about: it fell due, it still owes
money, and the file holds no reminder at all, so the chase depends on somebody remembering.

An invoice counts when it fell due inside the window, still owes money on the last day of the
window, and has no reminder recorded against it.

## Which carers have no pay line

```bash
rotessa report pay-missing --from 2026-01-01 --to 2026-01-31
```

The unpaid pay report counts the periods nobody has paid, and what each carer is owed counts the
money waiting in lines that exist. Neither can see the carer with no line at all: their visits are
in the diary, the hours were delivered and billed to the funder, and the pay run never picked them
up, so there is no unpaid line to count and no amount to chase.

A carer counts when they have completed visits in the window and no live pay line whose period
overlaps it.

## Which visits began before their window opened

```bash
rotessa report early-start --from 2026-01-01 --to 2026-06-30
```

The late start report is the visit that started after its window closed. This is the other side: the
carer who arrived early and started the clock before the agency had told the funder the care would
begin. The care happened, but the visit as recorded does not match the window the funder agreed to
pay for, and nothing lists it.

A visit counts when a start was recorded before the window opened and the visit was not missed or
cancelled, because those are already in the missed report.

## Which payments cannot be matched to a remittance

```bash
rotessa report payment-no-reference --from 2026-01-01 --to 2026-06-30
```

A funder pays three invoices with one transfer and sends a remittance advice listing them. The
reference on each payment is what ties the money to the advice. A payment with no reference is in the
bank and unaccounted for: somebody opens the statement and guesses, and a wrong guess leaves one
client's invoice unpaid while another is credited twice.

## Which carers the rota can put on any day

```bash
rotessa report carer-no-pattern
```

A carer's pattern is the days they are never available: a school run, a second job, a day they keep
for their own family. The rota reads it before it offers a visit, so a carer with no pattern on file
can be put on any day of the week, and the first time anybody finds out about the school run is the
morning the visit is missed.

## Which contracts agree no time to pay

```bash
rotessa report funder-no-terms
```

Payment terms are the number of days a funder has before an invoice is late. Every report that chases
money, ages debt or argues an arrears limit counts from the due date, and the due date is the issue
date plus these days. Terms of zero are allowed on the record and mean the invoice is due the day it
is issued, which is not a term anybody agreed: it is the field left as it came.

## Which supervisions name nobody who held them

```bash
rotessa report supervision-no-supervisor --from 2026-01-01 --to 2026-06-30
```

A supervision record is the agency's evidence that a carer was seen, by whom, and when. The name is
what makes it evidence: an inspector asks who held the conversation, and a carer asking for support
asks for the same person again. The field is free text, so a session can be logged with it empty and
still count as done.

## Which standing visits say nothing about what they are for

```bash
rotessa report plan-visit-no-task
```

A care plan is a list of visits, and each visit carries the task: personal care, medication, a meal.
The task is what the rota hands the carer, what the invoice line is described by and what an
inspection reads to know the care was agreed. A plan line with no task is a visit somebody is sent to
without being told what to do.

## Which complaints do not say who raised them

```bash
rotessa report complaint-no-raised-by --from 2026-01-01 --to 2026-06-30
```

A complaint is answered to somebody: a client, a daughter, a social worker. The raised-by field is
who that is, and it decides who gets the reply and whose name goes in the file. A complaint logged
with the concern and nobody attached to it gets answered into the air.

## Which closed complaints say nothing about how they ended

```bash
rotessa report complaint-no-outcome --from 2026-01-01 --to 2026-06-30
```

A complaint is closed when the office has answered it: what was wrong, what was done, and what the
person was told. The outcome field is that answer. A complaint closed with nothing in it says a
family raised a concern and somebody decided it was over, which is the first thing an inspection asks
for and the last thing anybody can reconstruct from memory.

## Paused days refuse visits

Recording a pause refuses to leave booked visits inside it. The other direction is refused too: the
writer that creates a visit refuses one whose day falls inside a pause on that client, so no command
can book care for a day nobody wanted it. A visit that was already there from before the guard is
still found by `report visit-during-pause`.

## Which visits fall inside a pause

```bash
rotessa report visit-during-pause --from 2026-01-01 --to 2026-06-30
```

A pause is the client's care being suspended: hospital, a holiday, a family stay. Pausing a client
refuses to leave booked visits inside the pause, so a visit that falls inside one was booked after
the pause was recorded. It still goes to a carer, it is still delivered if the carer turns up at a
door nobody answers, and it is still billed unless somebody catches it.

## Which invoice lines name a client nobody owns

```bash
rotessa report invoice-line-unknown-client
```

The line carries the client reference as text, not as a link. A line written with a reference no
client record answers to is money claimed for a client the office cannot find: the funder queries it,
the visit it covers is never matched to anybody's record, and the report that prices the plan counts
a client that does not exist.

## Which doses have no visit behind them

```bash
rotessa report medication-event-no-visit --from 2026-01-01 --to 2026-06-30
```

A dose is given during a visit, and the visit is who was there, when, and what the carer saw. A dose
recorded with no visit on it says medicine was given and gives nobody to ask about it: the record
cannot be checked against the rota, and the visit it happened in cannot be found. On a medicines audit
that is the first thing that gets pulled.

## Which credits went against a withdrawn invoice

```bash
rotessa report credit-on-void-invoice --from 2026-01-01 --to 2026-06-30
```

A void invoice asks for nothing, so a credit against it reduces nothing. The note still goes on the
ledger: the funder is told a further reduction of a claim that does not exist, and the credit total the
year-end reads is larger than the money ever owed.

## Which invoices gave back more than they took in

```bash
rotessa report refund-exceeds-received --from 2026-01-01 --to 2026-06-30
```

A refund returns money the funder paid. Sending back more than was received is paying out money the
agency never had: it happens when a refund is keyed twice, when a credit is refunded as well as
applied, or when the wrong invoice is picked. The funder is quids in and nobody notices until the bank
reconciliation.

## Which money arrived before the invoice

```bash
rotessa report payment-before-issue --from 2026-01-01 --to 2026-06-30
```

Money keyed against an invoice that did not exist yet is either a payment put on the wrong invoice or
an issue date recorded later than the invoice went out. Either way the cash arrives before the claim:
the ageing report has nothing to age it against, and the funder's statement and the invoice history
disagree by a few days.

## Which supervisions were held while the carer was away

```bash
rotessa report supervision-during-absence --from 2026-01-01 --to 2026-06-30
```

A supervision is a conversation with a carer who is at work. A session recorded on a day the carer was
signed off sick, or on leave, is a record of a conversation that cannot have happened that day.
Sometimes it is a date keyed wrong; sometimes the supervision was never held and the record was
written to close the gap.

## Which visits no longer match their plan line

```bash
rotessa report visit-moved-from-plan --from 2026-01-01 --to 2026-06-30
```

A visit generated from a plan line carries that line's window and length. When the rota moves the
visit, the plan still says the original: the client is told one time, the carer is sent at another,
and the invoice is described by the plan. The report lists both sides rather than calling the visit
wrong, because the move is often right and the plan is simply stale.

## Which visits ran on a clearance that had lapsed

```bash
rotessa report visit-with-lapsed-clearance --from 2026-01-01 --to 2026-06-30
```

A background check certificate has an expiry on the record, and the rule is that nobody works with vulnerable
adults on a lapsed one. A visit delivered after that date is care given by somebody the file says is
not cleared to give it. The clearance reports say a certificate has lapsed and the rota says the visit
happened; this joins the two.

## Which visits ran on training that had expired

```bash
rotessa report visit-with-lapsed-training --from 2026-01-01 --to 2026-06-30
```

Training carries an expiry, and the expiry is the date the agency says the carer is still competent to
do the thing. A visit delivered after that date is care given by somebody the records say is out of
date. The rota cannot see it and the training reports only say a certificate lapsed, so this joins the
two: for each delivered visit, the course whose record in force that day had already expired.

## Which visits to a planned client no plan line asked for

```bash
rotessa report visit-without-plan-line --from 2026-01-01 --to 2026-06-30
```

A client with an active plan has agreed visits: that weekday, that window, that task. A visit that
carries no plan line is care somebody added by hand. Sometimes that is right, and the plan should
have said so; often it is a workaround that never went back into the plan, and it is invisible to
every report that prices the plan and to the review that decides what the care should be.

## Which absences bracket the weekend

```bash
rotessa report absence-monday-friday --from 2026-01-01 --to 2026-06-30
```

An absence that starts on a Monday and one that ends on a Friday are the shape of a long weekend: the
days either side are booked off and the weekend sits in the middle. Some of them are real illness and
some are not, and a report cannot tell which. What it can do is count them, so a manager looking at a
carer's record sees the pattern rather than six unrelated spells off.

## Which refunds went out on a written-off invoice

```bash
rotessa report refund-after-write-off --from 2026-01-01 --to 2026-06-30
```

Writing an invoice off is the agency deciding not to collect the rest of it. Sending money back on
the same invoice is the opposite decision taken on the same debt, and the two together are a ledger
nobody can read: the funder was told the balance was gone and then handed cash.

## Which money was taken against a withdrawn invoice

```bash
rotessa report payment-on-void-invoice --from 2026-01-01 --to 2026-06-30
```

The report compares all receipts with all refunds on each withdrawn invoice.
It lists receipts dated in the window when money remains unmatched. A receipt
entered after withdrawal with an earlier bank date can already be applied to
a live replacement for the same funder and period. Check its carried amount.

## Which agreed care never reached the rota

```bash
rotessa report plan-line-never-rostered --from 2026-01-01 --to 2026-06-30
```

A plan line is the agreement that a visit happens on that weekday, in that window, for that long. If
no visit was ever generated from it inside a window that contains the weekday, the care was agreed
and never rostered: nobody was sent, nobody delivered it, and nobody billed it. A line whose weekday
does not fall inside the window is not counted, because a Monday visit in a three-day week is not
missing.

## Which clients are on the rota twice at once

```bash
rotessa report visit-duplicate --from 2026-01-01 --to 2026-06-30
```

Two visits for the same client at the same time on the same day is care that was put on twice: a plan
generated it and somebody added it by hand, or the generator ran twice. Both of them go to a carer,
both of them are delivered if the carer turns up, and both of them are billed.

## Which invoices took the same money twice

```bash
rotessa report payment-duplicate --from 2026-01-01 --to 2026-06-30
```

Two payments of the same amount on the same day against one invoice are either two transfers that
really happened or the same one keyed twice. The bank statement is the only thing that can tell them
apart, and by the time anybody looks the funder has been credited twice and the invoice shows paid
when it is not.

## Which supervisions belong to a carer who has left

```bash
rotessa report supervision-after-carer-left --from 2026-01-01 --to 2026-06-30
```

A supervision is a conversation with a carer on the books. When the carer has left, the session may be
a record of their last week that nobody wrote up at the time, and it may also be a date keyed wrong.
Either way the supervision reports count it as support delivered against a roster the carer is no
longer on.

## Which reminders chased an invoice the funder had already paid

```bash
rotessa report reminder-after-settlement --from 2026-03-01 --to 2026-03-31
```

A reminder asks for money that is owed. One sent after the payments add up to the invoice total chases a
funder who has already paid, which reads to them as an agency that does not know its own ledger.

## Which instalments fall due before their invoice was issued

```bash
rotessa report instalment-due-before-issue --from 2026-03-01 --to 2026-03-31
```

An instalment is a share of an invoice, and its due day comes after the invoice was issued. One due
before that day asks the funder for money against a bill they have not received: the collection report
counts it as due and the reminder chases it.

## Which refunds went back before the invoice took any money

```bash
rotessa report refund-before-payment --from 2026-03-01 --to 2026-03-31
```

A refund returns money the funder has already paid. One dated before the first receipt on its invoice
returns money that never arrived: the refund reads as settled and the cash report counts it, while the
funder's payment is still out there.

## Which disputes were opened before their invoice was issued

```bash
rotessa report dispute-before-issue --from 2026-03-01 --to 2026-03-31
```

A funder queries an invoice after it arrives. A dispute dated before the invoice was issued is a date
keyed in the wrong box: the query reads as answered before it could have been raised, and the money it
holds leaves the due figure on a day the funder never saw the bill.

## Which carer documents run out before they were issued

```bash
rotessa report credential-expires-before-issue --from 2026-03-01 --to 2026-03-31
```

A document is issued on one day and runs out on a later one. A record whose expiry is before its issue
date is a date keyed in the wrong box: the clearance reads as current while it has in fact already
lapsed, and the carer keeps working on it.

## Which invoices took more money than they ask for

```bash
rotessa report payment-over-invoice --from 2026-03-01 --to 2026-03-31
```

An invoice asks for a total and the payments settle it. Money received past that total is money the
funder does not owe: a payment keyed against the wrong invoice, a duplicate receipt, or a settlement of
the following month's invoice entered on this one. The invoice reads as settled either way, so nothing
prompts anybody to look.

## Which visits are completed before they started

```bash
rotessa report visit-completed-before-started --from 2026-03-01 --to 2026-03-31
```

A visit starts when the carer arrives and is completed when they leave. A record whose completion is
before its start says the carer left before they arrived, and every length worked out from the two is a
negative number of minutes.

## Which write-offs were booked against a void invoice

```bash
rotessa report write-off-on-void-invoice --from 2026-03-01 --to 2026-03-31
```

A void invoice is one the agency withdrew: nothing is owed on it, so nothing can be given up on it
either. A write-off against one adds a loss to the books that the debt never carried.

## Which instalments are still scheduled on a void invoice

```bash
rotessa report instalment-on-void-invoice --from 2026-03-01 --to 2026-03-31
```

A void invoice is one the agency withdrew: nothing is owed on it. An instalment still scheduled against
it is a collection the ledger will chase, and the funder is asked for money on a bill that no longer
exists.

## Which reminders chased an invoice that was voided

```bash
rotessa report reminder-on-void-invoice --from 2026-03-01 --to 2026-03-31
```

A void invoice is one the agency withdrew. A reminder about one chases a funder for money the agency has
already said it is not owed.

## Which voided pay lines record the money as paid

```bash
rotessa report pay-line-paid-after-void --from 2026-03-01 --to 2026-03-31
```

A voided line is one the agency withdrew: it should not be paid. A line that carries both a void and a
payment day says the money left the account anyway, and the pay report counts it while the pay run does
not.

## Which payments arrived after the balance was written off

```bash
rotessa report payment-after-write-off --from 2026-03-01 --to 2026-03-31
```

A write-off says the agency will not collect the rest. Money that arrives afterwards is money the books
already treated as lost: either the write-off was premature or the receipt is keyed against the wrong
invoice.

## Which invoice lines bill a client whose care was paused

```bash
rotessa report invoice-line-over-pause --from 2026-03-01 --to 2026-03-31
```

Check the delivery dates behind the funded lines. A pause in the same month is harmless
when all the care took place outside it. The report counts the funded minutes in the pause.

## Which courses were recorded on a day the carer was away

```bash
rotessa report training-during-absence --from 2026-03-01 --to 2026-03-31
```

A course is sat on a day the carer is at work. One recorded on a day they were away is either a date
keyed in the wrong box or training somebody else attended, and the record says the carer was in two
places on the same day.

## Which invoices bill more minutes on their lines than they carry

```bash
rotessa report invoice-line-minutes-over-total --from 2026-03-01 --to 2026-03-31
```

Compare funded line minutes with the billed minutes on the invoice. The unfunded lines
show delivered time outside the cap and add nothing to billed minutes.

## Which credits were issued on an invoice already paid in full

```bash
rotessa report credit-after-payment --from 2026-03-01 --to 2026-03-31
```

A credit concedes part of a bill the funder owes. One issued on a bill already paid in full concedes
money the agency is holding, so it becomes a refund owed back.

## Which instalment schedules leave a balance behind

```bash
rotessa report instalment-under-total --from 2026-03-01 --to 2026-03-31
```

The instalments are the schedule the funder agreed to settle an invoice by, so they add up to its total.
A schedule that adds up to less leaves a balance nobody has a day to collect on: the collection report
stops at the last instalment and the rest is never chased.

## Which queries were resolved before they were opened

```bash
rotessa report dispute-resolved-before-opened --from 2026-03-01 --to 2026-03-31
```

A query is opened when the funder raises it and resolved when they release the money. A record whose
resolution comes first says the funder answered before they asked, and the days-to-settle report counts
a negative number.

## Which write-offs were booked on an invoice already paid in full

```bash
rotessa report write-off-after-payment --from 2026-03-01 --to 2026-03-31
```

A write-off says the agency gave up on money it could not collect. One booked on an invoice that was
already paid in full writes off a debt that no longer exists, and the loss lands on a month whose cash
already arrived.

## Which reminders were sent before the period they bill had ended

```bash
rotessa report reminder-before-period-end --from 2026-03-01 --to 2026-03-31
```

An invoice bills a period of care, and a reminder asks for that money once the care is done. One sent
while the period is still running chases a funder for care that has not been delivered yet, and the
funder answers with a figure that is still moving.

## Which complaints were acknowledged after they closed

```bash
rotessa report complaint-acknowledged-after-close --from 2026-03-01 --to 2026-03-31
```

A complaint is acknowledged when the agency first answers the person who raised it. One acknowledged
after it was closed says the file was finished before anybody replied, and the response-time report
counts a reply that came after the case was already shut.

## Which incident actions were marked done before the incident

```bash
rotessa report incident-action-done-before-incident --from 2026-03-01 --to 2026-03-31
```

An action is the thing the agency did about an incident, so it cannot be done before the incident
existed. One marked done earlier is a date keyed in the wrong box, and the safeguarding trail shows work
completed before there was anything to act on.

## Which invoice lines are not their minutes at their own rate

```bash
rotessa report invoice-line-amount-mismatch --from 2026-03-01 --to 2026-03-31
```

Each new funded line has one client and one hourly rate. Multiply its minutes by that
rate and divide by 60, rounding once to cents with half cents rounded up. Unfunded
lines must have zero value. Older combined lines use the original daily charges
where the stored terms and visit history support them.

## Which invoices do not add up to their own total

```bash
rotessa report invoice-total-mismatch --from 2026-03-01 --to 2026-03-31
```

An invoice prints its lines, its tax and what was retained, then a total. When the lines plus the tax
less what was retained is not that total, the page is wrong on its face: the funder pays the total and
the books carry a different figure. Each row gives the stored subtotal, the sum of the invoice's own
lines, the tax, the retention, the total and the difference, so a retention entered after the total was
stamped shows up as the gap it is. The command exits 1 when any invoice is out, so a nightly run can
stop on it.

## Which rounds are dated after the medicine ended

```bash
rotessa report medication-event-after-end --from 2026-03-01 --to 2026-03-31
```

A medicine runs until the day it ends. A round dated after that asks a carer to give something the
prescriber has already stopped, and the medicine report counts a dose that should never have been on the
sheet.

## Which refunds went back before their invoice was issued

```bash
rotessa report refund-before-issue --from 2026-03-01 --to 2026-03-31
```

A refund returns money the funder paid on an invoice they have. One dated before the invoice went out
returns money against a bill nobody has seen, and the cash report counts a return of money that was never
owed.

## Which write-offs were recorded before their invoice was issued

```bash
rotessa report write-off-before-issue --from 2026-03-01 --to 2026-03-31
```

A write-off says the agency gave up on part of an invoice the funder has. One dated before the invoice
went out gives up on a debt that was never asked for, and the loss lands in the month before the charge
that caused it.

## Which payments were received before the period they settle began

```bash
rotessa report payment-before-period-start --from 2026-03-01 --to 2026-03-31
```

An invoice bills a period of care and is settled after that care was delivered. Money received before
the period began settles a bill for work that had not been done: either the period on the invoice is
wrong or the receipt belongs to a different invoice.

## Which courses ran out before they were completed

```bash
rotessa report training-expired-before-completion --from 2026-03-01 --to 2026-03-31
```

A course is taken on one day and runs out on a later one. A record whose expiry is before the day it was
completed is a date keyed in the wrong box: the training reads as current on the day the carer sat it,
and the clearance it stands for was already lapsed.

## Which queries are held against a void invoice

```bash
rotessa report dispute-on-void-invoice --from 2026-03-01 --to 2026-03-31
```

A void invoice is one the agency withdrew: nothing is owed on it, so nothing can be queried on it
either. A dispute against one holds back money that is not being asked for, and the open-query total
reads as a funder withholding a debt that no longer exists.

## Which refunds went back against a void invoice

```bash
rotessa report refund-on-void-invoice --from 2026-03-01 --to 2026-03-31
```

The report lists refunds dated in the window if the withdrawn invoice's
receipts and refunds do not balance. A full refund before withdrawal clears
this check even when the original receipt is in another month.

## Which credits were issued before their invoice was

```bash
rotessa report credit-before-issue --from 2026-03-01 --to 2026-03-31
```

A credit concedes part of an invoice the funder has received. One dated before the invoice went out
reduces a bill nobody has seen: the funder is told a charge was dropped before it was made.

## Which reminders were sent before their invoice was issued

```bash
rotessa report reminder-before-issue --from 2026-03-01 --to 2026-03-31
```

A reminder asks a funder for money on an invoice they have received. One sent before the invoice went out
chases a bill nobody has: the funder answers that they have nothing to pay, and the agency's own chase
record is wrong from the first line.

## Which invoices bill more on their lines than their total

```bash
rotessa report invoice-line-over-total --from 2026-03-01 --to 2026-03-31
```

The lines are the invoice: their amounts add up to the total the funder is asked for. Lines that add up
to more bill for care nobody claimed, and the funder's own addition of the page disagrees with the figure
at the bottom of it.

## Which payments were received against a draft invoice

```bash
rotessa report payment-on-draft-invoice --from 2026-03-01 --to 2026-03-31
```

A draft is an invoice the agency has not sent: the figures can still change, and the funder has never
seen it. Money received against one is money paid for a bill nobody was given, and the receipt
disappears from the ledger the moment the draft is rebuilt.

## Which notes were recorded on a visit that was cancelled

```bash
rotessa report visit-note-on-cancelled-visit --from 2026-03-01 --to 2026-03-31
```

A note is the record of a call that happened. A note on a cancelled visit says the carer was there on a
day the rota says nobody went, so either the cancellation was wrong or the note was keyed against the
wrong visit.

## Which rounds are dated before the medicine started

```bash
rotessa report medication-event-before-start --from 2026-03-01 --to 2026-03-31
```

A medicine runs from the day it starts. An event dated before that is a round recorded for a medicine
the client was not on yet: the round sheet asks a carer to give something that is not due.

## Which instalment schedules ask for more than their invoice

```bash
rotessa report instalment-over-total --from 2026-03-01 --to 2026-03-31
```

The instalments are the schedule the funder agreed to settle an invoice by, so they add up to its total.
A schedule that adds up to more asks the funder for money the invoice does not.

## Which incident actions fall due before the incident happened

```bash
rotessa report incident-action-due-before-incident --from 2026-03-01 --to 2026-03-31
```

An action is the thing the agency said it would do about an incident, so its day comes after the
incident. One due before it is a date keyed in the wrong box, and the safeguarding trail shows work done
out of order.

## Which notes were written before the visit had started

```bash
rotessa report visit-note-before-visit --from 2026-03-01 --to 2026-03-31
```

A note is the record of what happened on a call, so it is written after the call began. One written
before the carer arrived is a note keyed against the wrong visit, and the care file then says the carer
saw something they could not have seen yet.

## Which plans are reviewed after they have already ended

```bash
rotessa report plan-review-after-end --from 2026-03-01 --to 2026-03-31
```

The review is the conversation that decides whether the care carries on. A review due after the plan's
last day is a review nobody will hold: the plan has already run out, so the review is never chased.

## Which invoices were written off for more than they ask for

```bash
rotessa report write-off-over-total --from 2026-03-01 --to 2026-03-31
```

A write-off says the agency will not collect part of an invoice. More given up than the invoice asks for
is money written off that was never owed: the loss reads larger than the debt.

## Which invoices were credited for more than they ask for

```bash
rotessa report credit-over-total --from 2026-03-01 --to 2026-03-31
```

A credit concedes part of an invoice. Conceding more than the invoice asks for gives away money the
funder never owed, and the invoice settles below zero.

## Which visits are dated before the plan began

```bash
rotessa report visit-before-plan-start --from 2026-03-01 --to 2026-03-31
```

The plan is what agrees the care, and its first day is the first day the agency is covered. A visit
before it is care nobody agreed to: the carer is paid for it, and the funder is asked to pay for days
their plan had not started.

## Which visits are booked on a day their carer cannot work

```bash
rotessa report visit-on-carer-unavailability --from 2026-03-01 --to 2026-03-31
```

Unavailability is the carer telling the agency about days they cannot work that are not part of their
weekly pattern: a hospital appointment, a funeral, a week away. A visit assigned inside one of those
blocks is a booking the carer has already said they cannot do, and it is missed before anybody hears of
it.

## Which care plans end before they start

```bash
rotessa report plan-ends-early --from 2026-03-01 --to 2026-03-31
```

A plan says which days it covers, and every visit is priced against it. A plan whose end is before its
start covers no days at all: the rota cannot put a visit inside it, and the funder is told care was
agreed for a stretch that runs backwards.

## Which closed incidents record no closing day

```bash
rotessa report incident-closed-no-date --from 2026-03-01 --to 2026-03-31
```

An incident is closed when the agency has done what it said it would. The day it closed is what the
funder's notification and the follow-up review are counted from, so a closed incident with no such day
reads as finished while nothing dates the finish.

## Which closed complaints record no closing day

```bash
rotessa report complaint-closed-no-date --from 2026-03-01 --to 2026-03-31
```

Closing a complaint is the moment the clock stops: the response time, the report to the funder and the
pattern of repeat complaints are all counted from the day it closed. A closed complaint with no such
day cannot be counted, so the file reads as handled while nothing dates it.

## Which pay lines are not their minutes at the carer's rate

```bash
rotessa report pay-line-rate-mismatch --from 2026-03-01 --to 2026-03-31
```

The check adds the daily charges at each day's pay rate, rounding each day to cents.
It checks a correction line separately against the original visit rate and signed minutes.
For an imported line with no visit detail it uses the rate at the end of the pay period.

## Which completed visits record no delivered minutes

```bash
rotessa report visit-completed-no-minutes --from 2026-03-01 --to 2026-03-31
```

A visit is completed when the carer has been and gone. The delivered minutes are what the pay run and
the funder's invoice are worked out from, so a completed visit that records none is a visit nobody can
be paid for and nobody can be billed for.

## Which days between two invoices were never billed

```bash
rotessa report invoice-period-gap
```

A funder is billed for every day of care. Two consecutive invoices that leave days between them are
days nobody claimed: the visits were delivered, the carer was paid, and the money was never asked for.
The gap is invisible in the invoice list, which only shows what was billed.

## Which visits are dated after the plan ended

```bash
rotessa report visit-after-plan-end --from 2026-01-01 --to 2026-06-30
```

The plan is the agreement that says what care the client gets and until when. A visit dated after it
ended is care nobody has agreed to: it goes to a carer, it is delivered, and the funder is asked to pay
for a plan that closed. Sometimes a new plan was written and the visits were never moved onto it.

## Which visits are booked on a day the carer never works

```bash
rotessa report visit-on-carer-pattern --from 2026-01-01 --to 2026-06-30
```

The pattern is the carer telling the agency which days they cannot work: a school run, a second job, a
day kept for their own family. A visit assigned on one of those days is a booking the carer has already
said they cannot do, and the first anybody hears of it is the morning it is missed.

## Which medicines stop before they start

```bash
rotessa report medication-ends-early
```

A medicine runs from the day it is prescribed to the day the course ends. One that stops before it
starts covers no days at all, so the round report never asks for it and the gap report never sees it
missing, while the record still reads as a medicine the client is on.

## Which supervisions ask for the next session too early

```bash
rotessa report supervision-next-due-early --from 2026-01-01 --to 2026-06-30
```

A supervision sets the day the next one falls due. A record that asks for the next session before the
one it belongs to has happened is a keying slip: the carer shows as overdue the day the session is
logged, and the interval report reads a gap that never existed.

## Which plans come due for review before they start

```bash
rotessa report plan-review-before-start
```

A review is a look at care that has been running. One due before the plan starts asks the office to
review care nobody has received yet: the review pack lists it, the client is rung about a plan that has
not begun, and the date the review should have been on is not recorded anywhere.

## Which absences end before they start

```bash
rotessa report absence-ends-early --from 2026-01-01 --to 2026-06-30
```

A spell off runs from the first day to the last. One that ends before it starts is a keying slip: the
days it covers come out negative, the absence rate divides by a number that cannot be, and the rota
refuses bookings on days the carer was never away.

## Which incidents were closed before they happened

```bash
rotessa report incident-closed-early --from 2026-01-01 --to 2026-06-30
```

An incident is closed after it is dealt with, and it is dealt with after it happens. A closure dated
before the incident is a keying slip: the response time reads as negative, the incident counts as
closed while it is still open, and the safeguarding pack shows a case resolved before anybody knew
about it.

## Which carers were supervised twice in a day

```bash
rotessa report supervision-same-day --from 2026-01-01 --to 2026-06-30
```

A carer is supervised once a session at a time. Two on one day is either the same conversation keyed
twice or a second session that was never meant to count. The coverage report then shows the carer as
seen twice as often as they were, and the next session falls due early.

## Which certificates carry a date that cannot be true

```bash
rotessa report training-impossible-dates
```

A certificate is earned on a day and expires after it. One dated ahead of today was booked in as if it
had already happened, and one that expires on or before the day it was earned is a typo in one of the
two boxes. Either way the due and lapsed reports read it as cover.

## Which invoices fell due before they were issued

```bash
rotessa report invoice-due-before-issued --from 2026-01-01 --to 2026-06-30
```

The due date is the issue date plus the funder's terms, so it can never come first. An invoice that
falls due before it went out was keyed by hand or issued against terms that changed afterwards: the
ageing report puts it straight into arrears and the chase goes out the day the invoice does.

## Which complaints have dates that run backwards

```bash
rotessa report complaint-out-of-order --from 2026-01-01 --to 2026-06-30
```

A complaint is received, acknowledged, answered and closed, in that order. A record whose answer comes
before its acknowledgement, or whose closure comes before its answer, is a set of dates keyed in the
wrong boxes: the response-time report reads a negative number and the acknowledgement it counts was
never sent.

## Which visits carry minutes their window does not support

```bash
rotessa report visit-duration-mismatch --from 2026-01-01 --to 2026-06-30
```

The window is the time available. A 60-minute visit fits a two-hour window.
Only a booking longer than its window is flagged.

## Which carers are away twice

```bash
rotessa report absence-overlap
```

A carer is away once at a time. Two spells that overlap are a record keyed twice, or an open spell
nobody closed before the next one started. Either way the absence rate counts those days twice, the
return to work interview comes due against the wrong spell, and the rota refuses a booking that was
never the problem.

## Which complaints are about a client who has left

```bash
rotessa report complaint-after-client-left --from 2026-01-01 --to 2026-06-30
```

A complaint is answered to somebody and closed with an outcome. When the client has left the books the
complaint may still be the thing that ended the care, and it may also be keyed against a client the
family no longer recognises. The complaints reports are read by the day the concern came in, so
nothing in them says the care is over.

## Which incidents belong to a client who has left

```bash
rotessa report incident-after-client-left --from 2026-01-01 --to 2026-06-30
```

An incident is a record of something that happened during care. When the client has left the books the
incident still matters: it may be a safeguarding matter that outlives the contract, and it may also be
a record keyed against the wrong client. Either way somebody has to look at it, and the incident
reports are read by date rather than by whose care is still running.

## Which refusals nobody went back to

```bash
rotessa report medication-refusal-no-follow-up --from 2026-01-01 --to 2026-06-30
```

A refused dose is a clinical event: the person said no, and somebody has to decide whether that is the
illness, the medicine or a change to report. The record shows the refusal and the note; what it cannot
show is whether anybody followed it up. A refusal with no later dose of the same medicine recorded as
given is a medicine that stopped and nobody wrote down why.

## Which certificates were renewed late

```bash
rotessa report training-renewed-late --from 2026-01-01 --to 2026-06-30
```

A renewal is meant to land before the certificate it replaces expires, so the carer is never out of
date. When it lands after, there is a gap: for those days the carer was working on training the file
says had lapsed, and nobody was told. The gap is the number an inspection asks for, and each
certificate on its own looks fine.

## Which disputes stand against a paid invoice

```bash
rotessa report dispute-on-paid-invoice --from 2026-01-01 --to 2026-06-30
```

A dispute is money the funder is holding back while they query it. On an invoice already paid there is
nothing left to hold back: either the payment landed against the wrong invoice, or the invoice was
settled with the argument still standing. The dispute then sits open against a debt of zero, and the
exposure report counts money at risk when none is.

## Which invoices went out before the period closed

```bash
rotessa report invoice-issued-early --from 2026-01-01 --to 2026-06-30
```

An invoice is the claim for a period that has been worked. Issuing it before the period ends bills
days that have not happened yet: the visits behind them are still moving, the minutes are a guess, and
the funder is asked for a number the agency will have to credit back.

## Which pay lines pay the same days

```bash
rotessa report pay-line-period-overlap
```

Two live lines for the same fortnight are refused by the table itself. Two lines whose periods only
overlap, a week inside a fortnight, are allowed, and they pay the same visits twice: the run adds up
both lines and the carer is paid for hours they worked once.

## Which invoices claim the same days

```bash
rotessa report invoice-period-overlap
```

Two invoices for the same fortnight are caught by the duplicate report. Two invoices whose periods
only overlap, a fortnight billed inside a month, are the same money claimed twice with different
boundaries: neither invoice looks wrong on its own, and the funder pays one and queries the other
weeks later.

## Which periods were billed twice

```bash
rotessa report invoice-duplicate-period
```

A period is billed once. Two live invoices for the same fortnight are either a re-issue that never
voided the first, or a billing run that was made twice, and both ask the funder for the same money.
The second one is usually the one the funder queries, weeks later, after the first has been paid.

## Which pay lines pay for nothing

```bash
rotessa report pay-line-no-visits --from 2026-01-01 --to 2026-06-30
```

A pay line is what a carer is paid for the visits they delivered. One that carries money and zero
visits is a payment nothing supports: a hand adjustment, a duplicated period, or a rate applied to a
run that was never worked. It is small money and easy to miss, and it is the kind of line a payroll
audit finds a year later.

## Which refuge plans do not say how to get out

```bash
rotessa report peep-no-exits
```

A personal emergency evacuation plan exists for one reason: to tell a carer how to get a person out of
the building when they cannot use the stairs or cannot be woken. The exits field is that answer. The
record can be written, reviewed and filed with it empty, and the plan then says who to ring about an
evacuation nobody has described.

## Which refuge plans name nobody to ring

```bash
rotessa report peep-no-contact
```

A personal emergency evacuation plan is written for the night something goes wrong: where the exits
are, how to get out, and who to ring. The contact is the part a carer reaches for at three in the
morning, and it is optional on the record, so a plan can be signed off and filed with an empty name
and an empty number.

## Which clients cannot be placed

```bash
rotessa report client-no-postcode
```

A postcode is what turns a street into a district: it is how the rota decides which carer is close
enough, how the office argues a travel time, and how a new carer checks they are going to the right
place. A client with an address and no postcode is written down but not placed, so the report counts
only clients who have a street to look up.

## Which rostered visits say nothing about what the carer is there to do

```bash
rotessa report visit-no-task --from 2026-01-01 --to 2026-06-30
```

The task is the line a carer reads on their phone in the morning: personal care, medication, a meal.
It is what the invoice line is described by and what the plan agreed. A visit can be generated from a
plan line with no task, or written straight onto the rota by hand, and it arrives with nothing on it.

## Which return to work conversations name nobody

```bash
rotessa report absence-no-interviewer --from 2026-01-01 --to 2026-06-30
```

A return to work interview is the record that somebody sat with a carer after a spell off and asked
how they were. The notes say what was discussed; the name says who did it. Notes with no name are a
conversation the agency cannot attribute: an inspector asks who carried it out and the file cannot
say.

## Which incidents say nothing about what happened

```bash
rotessa report incident-no-summary --from 2026-01-01 --to 2026-06-30
```

An incident record is read months later by somebody who was not there: the safeguarding lead, the
funder, an inspector. The summary is the sentence that tells them what happened. The field is free
text, so an incident can be logged with a category, a severity and a date and nothing else.

## Which incidents are tied to no visit

```bash
rotessa report incident-no-visit --from 2026-01-01 --to 2026-06-30
```

An incident happens during care: a fall at the morning call, a refusal at bedtime. Linking it to the
visit is what lets the office look at who was there, what the window was and what the carer wrote. An
incident with no visit on it cannot be read against the rota at all.

## Which incidents carry no action

```bash
rotessa report incident-no-action --from 2026-01-01 --to 2026-06-30
```

The safeguarding actions report counts what was promised and the owner load says who is carrying it. Neither
sees the incident that carried nothing: an incident written up and left with no action is a record that says
the agency decided to do nothing, and no action report can count a decision that was never written.

An incident counts when it happened in the window and the action record holds nothing for it.

## Which clients have no risk assessment

```bash
rotessa report risk-none
```

The risk review due report counts what comes up and the missing report asks after one kind. A client with no
assessment of any kind is the case those reports cannot see: every kind is missing, so nothing is overdue,
and the file reads as complete.

A client counts when the desk still holds them and the risk record holds nothing for them.

## Which carers have no training at all

```bash
rotessa report training-none
```

The training expiry report counts renewals and the missing report asks after one course. A carer with
nothing at all on the training record is a different problem: they read as complete in every per-course
check, and no report asks the question the other way round.

A carer counts when they are active on the books and the training record holds nothing for them.

## Which carers are past an appraisal

```bash
rotessa report appraisal-lapsed --as-of 2026-03-31
```

The supervision reports count one-to-ones and spot checks with the rest. An appraisal is the annual
conversation a carer is entitled to, and it is the one that goes missing when a team is busy: a carer whose
last appraisal was due two years ago reads as supervised in every other report.

A carer is past their appraisal when the day their latest appraisal said the next was due has passed, and
counted as never appraised when no appraisal is on record.

## What was taken back off pay runs

```bash
rotessa report pay-voids --from 2026-01-01 --to 2026-06-30
```

The pay variance report says how the pay run moved and the pay run owed report says what is unpaid. Neither
shows the money withdrawn: a period voided and re-run is a correction, and a period voided with no re-run is
a carer who lost a week, and the two read the same in a total.

A withdrawn line is read against the month it was withdrawn in, and the reasons are counted so a month of
corrections can be told from a month of mistakes.

## Which doses had no record

```bash
rotessa report medication-missing --from 2026-01-01 --to 2026-06-30
```

The medication gaps report counts the days a client's round went unrecorded and the refusal reports say what
happened to the doses that were written down. Neither puts the two together per client: a client with nine
doses due and four recorded has five mornings with nothing written, and the round total hides which client.

A dose is expected for every day a prescription covers, and recorded when an event exists for that client on
that day. Missing is what is left.

## How long each carer waited between supervisions

```bash
rotessa report supervision-carer-gap --from 2026-01-01 --to 2026-06-30
```

The supervision gap report gives the month's average and the overdue report names who is late now. Neither
names the carer whose waits are longest: one carer seen every ten weeks is a carer nobody is supporting, and
a team average of four weeks hides them.

Gaps are measured between two supervisions of the same carer and read against the window, so a carer with one
supervision in it has no gap to measure and is listed with none.

## Which funders went quiet

```bash
rotessa report funder-dormant --from 2026-01-01 --to 2026-06-30
```

The funder collection report says how much of what was billed came back and the new business report says who
arrived. Neither says who went quiet: a funder with no invoice for a quarter is income that stopped without
anybody recording it, and the agency's total can look steady because another funder grew.

A funder counts as dormant when the desk still holds them and no invoice was issued to them in the window.

## Which visits were finished with no note

```bash
rotessa report visit-no-note --from 2026-01-01 --to 2026-06-30
```

The notes report counts what was written and the visit overruns report says where the time went. Neither
says who is not writing: a carer who completes every visit and notes none is a care record that cannot
answer a family's question, and a count of notes hides it.

A visit counts when it was completed in the window and carries no outcome note, read per carer so the share
is of that carer's own completed visits.

## Which pay lines paid under the rate

```bash
rotessa report pay-under-rate --from 2026-01-01 --to 2026-06-30
```

The pay variance report says how the pay run moved and the pay rate trend says what the agency paid an hour.
Neither finds the line paid short: a period paid at last year's rate, or a minute count typed wrong, is money
the carer did not get, and it disappears inside a monthly average.

A line is short when its money is less than its own minutes at the carer's recorded pay rate. The gap is
counted against the rate, not against another line.

## Which visits went to a lapsed document

```bash
rotessa report credential-on-duty --from 2026-01-01 --to 2026-06-30
```

The lapsed report says what has run out now and the rota is built a week at a time. Neither joins the two: a
visit given to a carer whose background check expired in March is care delivered by someone who should not have been on
the rota, and the file reads clean because nobody looked on the day.

A visit counts when it is live in the window, a carer is booked on it, and a document of that carer had
expired on or before the visit's day and was still the latest record of its kind.

## Which visits are booked to an absent carer

```bash
rotessa report visit-during-absence --from 2026-01-01 --to 2026-06-30
```

The rota is built from the plan and the absence list is kept beside it, so the two can disagree: a visit
left with a carer who went off sick is cover nobody arranged, and a family finds out on the day.

A visit counts when it is live in the window, a carer is booked on it, and an absence of that carer covers
the visit's day.

## Which carers are over their contract

```bash
rotessa report carer-overtime --from 2026-01-01 --to 2026-06-30
```

The carer contracts report says what each carer is contracted for and the carer hours share report says how
the hours split between them. Neither says who is over: a carer three weeks over contract is a cost the
agency did not plan and a carer heading for a resignation, and a share of the team's hours hides it.

Hours are the visits booked to the carer in the window, read against the contract scaled to the window's
weeks, and only the carers over their contract are listed.

## Which invoices are past their due day

```bash
rotessa report invoice-overdue --as-of 2026-03-31
```

The aged debt report bands the money owed and the arrears headroom report says how much is left before a
funder's cap. Neither names the invoice: a funder holding one invoice for ninety days is a call to make, and
the same money spread across four invoices is a normal month.

An invoice is counted when its due day is on or before the day the report is run and money is still due on
it, and the wait runs from the due day.

## Which documents run out soon

```bash
rotessa report credential-due --as-of 2026-03-31 --horizon-days 30
```

The credential expiry report counts a month's renewals and the lapsed report names what has already gone.
The carer whose right to work ends in nine days sits between them: not lapsed, so the lapsed report is
silent, and a monthly count does not say who to chase.

A document is due when its expiry falls after the day the report is run and no later than the horizon, read
from the latest record of that kind for the carer. The horizon defaults to 30 days.

## Which absences ended with no return recorded

```bash
rotessa report absence-no-return --from 2026-01-01 --to 2026-06-30 --as-of 2026-07-01
```

The return to work report says who was talked to and the absence interview lag says how long that took. The
one nobody arranged sits between them: an absence that ended a month ago with no return date recorded is a
carer back on the rota with nothing written down, and a lag report cannot see it because it has no end.

An absence counts when it ended inside the window and no return to work day is recorded against it.

## Which courses run out soon

```bash
rotessa report training-due --as-of 2026-03-31 --horizon-days 30
```

The training expiry report counts a month's renewals and the lapsed report names what has already gone. The
carer who needs booking this week sits between them: a course expiring in nine days is not lapsed yet, and a
monthly count does not say who to ring.

A course is due when its expiry falls after the day the report is run and no later than the horizon, read
from the latest record of that course for the carer. The horizon defaults to 30 days.

## Who is carrying the open actions

```bash
rotessa report action-owner-load --as-of 2026-03-31
```

The safeguarding actions report counts what was promised and the action overdue report names each late one.
Neither says who is behind: an owner with six outstanding actions is a manager with no time to manage, and
the same six spread across six people is a fortnight of work.

An action counts as open when it has no done date as of the day the report is run, and it is counted against
its owner whether or not its day has passed.

## Which clients refused their medicine

```bash
rotessa report refusal-client --from 2026-01-01 --to 2026-06-30
```

The refusal trend says how many doses a month recorded and how many were refused. It does not say who: a
client who refuses half their doses is a conversation with the prescriber, and a client with one refusal in
sixty is a bad morning, and both read as the same count in a month.

A refusal is a recorded dose with the refused outcome, read against the day it was due, and the share is of
every dose recorded for that client in the window.

## Which clients have no assessment of a kind

```bash
rotessa report risk-missing --kind falls
```

The risk review due report says when reviews come up and the lapsed report names the ones past their date.
Neither finds the client who was never assessed: a client with no moving and handling assessment is not
overdue, because nothing was ever due, and the reports read as a complete file.

A client counts when the desk still holds them and no assessment of the kind names them.

## Which complaints were answered late

```bash
rotessa report complaint-late --from 2026-01-01 --to 2026-06-30 --target-days 28
```

The complaint response report gives a month's average and the unanswered report names the ones with no
answer at all. Neither names the complaint answered on day forty: an average of nine days hides it, and it
is the one a commissioner asks about by date.

A complaint is late when its answer came more than the target days after it was received, and the days over
are counted from the target. The target defaults to 28 days and can be set on the command line.

## Which carers have no record of a course

```bash
rotessa report training-missing --course safeguarding
```

The training expiry report says when courses run out and the lapsed report names the ones already past.
Neither finds the carer who never did it: a carer with no safeguarding course on record is not expired,
because nothing was ever recorded, and the reports read as a compliant team.

A carer counts when they are active on the books and no record of the course names them.

## Which invoices are held in a query

```bash
rotessa report dispute-open --as-of 2026-03-31
```

The dispute exposure report says what each contract is holding and the settlement report says how long the
cleared ones waited. Neither names the invoice: an invoice held for four months is money the agency has
earned and cannot spend, and a total by funder does not say which invoice to chase.

A query counts as open when it has no resolution on or before the day the report is run, and the wait runs
from the day it was opened.

## Which carers have no document of a kind

```bash
rotessa report credential-missing --kind background-check
```

The credential expiry report says when documents run out and the lapsed report names the ones already past.
Neither finds the carer who never had one: a carer with no right to work on record is not expired, because
nothing was ever recorded, and the reports read as a clean file.

A carer is counted when they are active on the books and hold no document of the kind asked for.

## Which carers have never been supervised

```bash
rotessa report supervision-never --as-of 2026-03-31
```

The supervision gap report measures the waits between supervisions and the overdue report names the carers
past their next one. Neither finds the carer who has never been seen: a carer with no supervision on record
is not overdue, because nothing was ever due, and the two reports read as a clean team.

A carer is counted when they are active on the books and no supervision in the last two years names them.

## Which pay periods are unpaid

```bash
rotessa report pay-run-owed --as-of 2026-03-31
```

The unpaid pay report counts the periods and the pay lag trend says how long paid ones took. Neither shows
the shape: four periods waiting two days each is a normal week, and one period waiting two months is money a
carer is asking about, and both read as a count of unpaid periods.

A period is read from its own end date to the day the report is run, and only counted once it has ended, so
the period still being worked is not counted as owed.

## Which clients had nothing

```bash
rotessa report client-inactive --from 2026-01-01 --to 2026-06-30
```

The client billing report says what each client brought in and the client silence report says who has not
been heard from. Neither names the client with a live agreement and no care delivered: a client with a
contract and no visits for a month is income that has stopped without anybody recording it.

A client is inactive when the desk still holds them and no visit in the window names them, whatever became
of the visit, so a client whose visits were all cancelled counts as inactive.

## Which active carers had nothing

```bash
rotessa report carer-idle --from 2026-01-01 --to 2026-06-30
```

The carer hours report says how much each carer delivered and the unassigned hours report says what nobody
was booked for. Neither names the carer who was available and had nothing: a carer with no visits for a
month is someone the agency keeps on the books and does not use, or someone about to leave.

A carer is idle when they are active on the books and no visit in the window names them, whatever became
of the visit, so a carer whose only work was cancelled still counts as idle.

## Which carers are away now

```bash
rotessa report absence-open --as-of 2026-03-31
```

The absence days report says how many days a month lost and the absence kind report says what took them.
Neither names the carer who is away today: a carer off for three weeks changes tomorrow's rota, and a count
of open absences does not say who to cover for.

An absence is open when it has no end date as of the day the report is run, and the days run from the day
it started.

## Which promised actions are past their day

```bash
rotessa report action-overdue --as-of 2026-03-31
```

The safeguarding actions report counts how many were done late and how many are outstanding. Neither names
the action or the person who owns it: an outstanding action four months past its day is a line an inspector
reads out, and an owner with three of them is a conversation to have.

An action counts as overdue when it has no done date and its due day is before the day the report is run.

## Which incidents are still open

```bash
rotessa report incident-open --as-of 2026-03-31
```

The incident list shows what was written down and the severity report says how serious the months were.
Neither names the incident nobody closed: an open safeguarding concern from four months ago is the first
thing an inspection asks for, and a count of open incidents does not say which.

An incident counts as open when it has no closing date on or before the day the report is run, and the
wait runs from the day it happened.

## Which visits were due and never delivered

```bash
rotessa report missed-visits --from 2026-01-01 --to 2026-06-30 --as-of 2026-07-01
```

The visit state counts say how many visits were completed and the cancellation report says what was
called off. Neither shows the visit nobody turned up for and nobody cancelled: a planned visit whose day
has passed without a completion is care that did not happen.

A visit counts as missed when its day is before the day the report is run and it was neither completed
nor cancelled. Hours are its own planned minutes, and the share is of every visit due that month.

## Which complaints have no answer

```bash
rotessa report complaint-unanswered --as-of 2026-03-31
```

The complaint response report says how quickly a month answered and the complaints list shows what is
open. Neither names the complaint nobody replied to: one four months old with no answer is the one a
commissioner asks for by date, and a count of unanswered complaints does not say which.

A complaint counts as unanswered when it has no response date on or before the day the report is run, and
the wait runs from the day it was received.

## Which client risk reviews are past their date

```bash
rotessa report risk-review-lapsed --as-of 2026-03-31
```

The risk review due report says how many reviews each month brings and the risk list shows what each
client has assessed. Neither names the client whose review is months late: a high risk reviewed four
months ago is the one an inspection asks about, and a count of reviews due does not say which.

An assessment counts as past its review when the review was due on or before the day the report is run,
read from the latest assessment of that kind for the client, so a review already done is not counted.

## Which carer documents have run out

```bash
rotessa report credential-lapsed --as-of 2026-03-31
```

The credential expiry report says when documents run out and the compliance pack shows what has lapsed.
Neither names the carer and the document: a carer whose right to work ran out last month is a placement
that has to stop, and a count of lapsed documents does not say who to stand down.

A document counts as lapsed when its expiry is on or before the day the report is run, read from the
latest record of that kind for the carer, so a renewal already in hand is not counted.

## Which carer courses have run out

```bash
rotessa report training-lapsed --as-of 2026-03-31
```

The training expiry report says when courses run out and the training compliance report says who is short
of one now. Neither names the carer and the course: a carer whose first aid lapsed in March is a rostering
problem in April, and a count of lapsed courses does not say who to book.

A course counts as lapsed when its expiry is on or before the day the report is run, read from the latest
record of that course for the carer, so a refresher already done is not counted.

## Which carers are past their next supervision

```bash
rotessa report supervision-overdue --as-of 2026-03-31
```

The supervision gap report says how long the team went between supervisions and the supervision due list
shows who is next. Neither names the carer who has been waiting longest: one carer three months past a
one-to-one is a conversation to have this week, and a count of overdue carers does not say which.

Each carer is read against the day their last supervision said the next one was due, taken from the
latest supervision on record, so a carer seen since is not counted for the gap before it.

## How long funders held money in queries

```bash
rotessa report dispute-settlement --from 2026-01-01 --to 2026-06-30
```

The dispute exposure report says what is held today and the dispute list says what is open. Neither says
how the held money ends: a query answered in nine days is a funder doing its job, and one held for four
months is money the agency earned and could not spend.

A dispute is read against the month it was resolved in, and the wait runs from the day it was opened, so
a month that cleared old queries shows the long waits it cleared rather than hiding them.

## Rota hours nobody was booked for, month by month

```bash
rotessa report unassigned-hours --from 2026-01-01 --to 2026-06-30
```

The unassigned list shows what is open today and the rota gap report compares the plan with what was
delivered. Neither says how the month went: a month that filled everything by the end of it reads the same
in a list of open visits as a month that never filled a third of its hours.

Hours are the unassigned visits' own planned minutes, read against the month the visit is due in, and the
share is of every visit due that month so a bigger month is not read as a worse one.

## What each carer is still owed

```bash
rotessa report pay-owed --as-of 2026-03-31
```

The unpaid pay report counts the periods nobody has paid yet and the pay lag trend says how long a paid
period took. Neither names the carer: a carer with four unpaid periods is a complaint waiting to happen
and a carer with one is a queue, and the total reads the same.

Owed money is read per carer against the day the report is run, and the wait is counted from the end of
the oldest unpaid period, so a period left behind stands out from one that closed last week.

## What kind of incident each month held

```bash
rotessa report incident-category-mix --from 2026-01-01 --to 2026-06-30
```

The incident list shows what happened and the severity report says how serious the month was. Neither
says what kind: falls and medication errors are both incidents in a count, and a month whose medication
errors doubled is a month to look at the round, not at the floors.

An incident is read against the month it happened in, and a category is counted with the clients it
touched, so one client with four incidents is not read as four clients.

## What the month's supervisions were

```bash
rotessa report supervision-kind-mix --from 2026-01-01 --to 2026-06-30
```

The supervision gap report says how long carers went between supervisions. It does not say what they
were: an appraisal and a one-to-one are both a supervision in a count, and a month of appraisals is a
month with no practice talked through.

A supervision is read against the month it was held in, and the share is of that month's supervisions,
so a busy month is not read as a better one.

## What was sent back to funders, by reason

```bash
rotessa report refund-reasons --from 2026-01-01 --to 2026-06-30
```

The refund list shows what went back and the cash variance report shows what the bank did with it.
Neither groups the refunds by reason: money sent back for a double payment is a paperwork slip and money
sent back because a funder disputed the hours is a rota problem, and the total does not tell them apart.

Each reason is read against the month the money went back in, biggest first inside the month, and the
share is of that month's whole refund.

## Which risk reviews come up, month by month

```bash
rotessa report risk-review-due --from 2026-01-01 --to 2026-06-30
```

The risk list shows what each client has assessed and the review due report shows what is late today.
Neither shows the month a batch comes up: a month with nine reviews due is a month of visits to book, and
a month where most of them are high risks is a month where a late review is an inspection finding.

An assessment is read against the month its review falls due in, so the figure is work to plan rather
than work already done.

## Which kind of absence took the days

```bash
rotessa report absence-kind-days --from 2026-01-01 --to 2026-06-30
```

The absence days report says how many days a month lost and the absence trend says whether it is getting
worse. Neither says what took them: a month of sickness is a month to look at the work, and a month of
unpaid leave is a month somebody planned, and both read as the same days lost.

Days are counted inside the month they fall in, so an absence across two months is split between them,
and an absence still open is counted up to the end of the month being read.

## Carer days lost to absence, month by month

```bash
rotessa report absence-days --from 2026-01-01 --to 2026-06-30
```

The absence list shows who is away now and the return to work report shows who was talked to. Neither
says how much of a month the rota lost: a month with three short absences and a month with one long one
look the same in a list of names, and only one of them is a cover problem.

Days are counted inside the month they fall in, so an absence that runs from January into February is
split between the two rather than counted whole against the month it started in. An absence still open
is counted up to the end of the month being read.

## Promised safeguarding actions and their pace

```bash
rotessa report safeguarding-actions --from 2026-01-01 --to 2026-06-30
```

An incident report shows what happened and the incident list shows what is still open. Neither shows the
actions: an agency can close every incident while the actions it promised sit past their due date, and a
month where most actions were done late is the finding a commissioner writes up.

An action counts as late when it was done after the day it was due, and as outstanding when it has no
done date at all. Actions are read against the month their incident happened, so a month's promises stay
together and a late action shows up where it was made.

## What the agency paid an hour, month by month

```bash
rotessa report pay-hour-trend --from 2026-01-01 --to 2026-06-30
```

The pay run trend shows how much the agency ran by month. It does not show the hour behind that money:
a month whose paid hour fell because a rate was not carried over, or because a stretch was paid at an
old figure, is a real loss to the carer and a real risk to the agency, and it is invisible in a total.

The hour is the pay lines' own money over their own minutes, split by whether the money has left the
account, so an unpaid stretch does not hide behind a paid one. A month with nothing paid has no hour to
read. The last line is what the window paid and what it still owes.

## How quickly complaints were acknowledged and answered

```bash
rotessa report complaint-response --from 2026-01-01 --to 2026-06-30
```

The complaints list shows what is open now and the complaint outcome report shows what closed. Neither
shows the pace: a month that took nine days to acknowledge a complaint is the thing a commissioner asks
about, and a pace that drifts out over three months is invisible in a list of open items.

Every figure is counted off the complaint's own dates, so a complaint with no answer yet counts as
received and not as answered, and a month's mean is over the complaints that reached that step. The
last line counts the complaints received in the window that still have no answer.

## What each client was billed an hour, month by month

```bash
rotessa report client-rate-trend --from 2026-01-01 --to 2026-06-30
```

The rate drift report compares the billed hour with the contract's hour in one window and the funder
rate trend shows what a contract's hour was worth. Neither shows a client whose billed hour has been
slipping: a rate that was not carried over, or a line typed at last year's figure, is a small loss a
month and a pattern over a year.

The hour is the invoice lines' own money over their own minutes, so it is what was billed rather than
what was agreed, and a month with no minutes billed has no hour to read.

## Complaints

```bash
rotessa complaint add CMP-001 --raised-by "Ruth Mensah" --received 2026-03-02 \
    --summary "the carer arrived forty minutes late and did not ring"
rotessa complaint acknowledge CMP-0001 --on 2026-03-03
rotessa complaint respond CMP-0001 --outcome "the office now rings ahead"
rotessa complaint close CMP-0001
rotessa report complaints --as-of 2026-04-30     # exits 1 when a timescale ran out
```

Three days to acknowledge and twenty-eight to answer. The tool records the truth
rather than refusing a late answer: the report is what shows the lateness, and
closing needs the answer to be written first.

## Incident follow-up

```bash
rotessa incident action INC-0001 --text "review the night-time check" \
    --owner coordinator --due 2026-03-09
rotessa incident done INC-0001 INA-0001
rotessa incident close INC-0001 --note "family meeting held"
rotessa report incidents --as-of 2026-04-30     # exits 1 when one is late
```

An incident closes only when it has at least one action and every action is
done: a closed incident is the claim that the agency dealt with it. `report
incidents` lists what is still open, how long it has been open, and how many
actions are past their due date.

## Door notes and emergency contacts

```bash
rotessa client access CLI-0001 --notes "key safe behind the bin store, 1234" --pets "Bramble"
rotessa client contact CLI-0001 --name "Ruth Mensah" --phone "07700 900123" --emergency
rotessa report access            # exits 1 while any active client is missing one
```

The day sheet carries the door note and the pets, and the pack carries both plus
the emergency contact on `clients.csv`. `report access` is the weekly check that
nobody is on the rota without a way in and a number to ring.

## A visit that ran short

```bash
rotessa visit complete VST-0001 --minutes 20 --note "client asked to stop after breakfast"
```

A visit that delivered materially less than it was booked for needs the sentence
the funder will ask for: more than 15 minutes and more than a tenth short. Five
minutes short is rounding and closes without a note, and a visit that ran over
closes without ceremony.

## Weekly caps and delivered minutes

In the README example the first visit on 2 March was entered as 60 minutes.
Check the visit ID against the signed sheet before making a correction on a live rota.

```bash
rotessa funder cap FUN-001 --from 2026-04-01 --funded-minutes 300
visit_id=$(rotessa visit day --on 2026-03-02 --json | python -c 'import json, sys
print(json.load(sys.stdin)[0]["id"])')
rotessa visit correct "$visit_id" --minutes 55 --reason "Signed sheet shows 55 minutes"
```

The cap is five hours per client per week starting on 1 April. Use `--unlimited`
in place of `--funded-minutes 300` to remove a cap from the chosen date.
The March visit keeps its March terms.

Only completed visits can be corrected. Supply the corrected total minutes and a reason.
Read the refusal before voiding anything. It lists the covering invoice and unpaid
run to withdraw. Correct the visit, then rebuild the withdrawn documents. Leave a paid
run in place. The next pay run ending on or after the correction day includes a
separate signed line for the difference at the visit day's pay rate. The audit
entry keeps both minute counts.

### Writing up a visit that was not started in time

A visit starts on its scheduled day. When the care was given and nobody typed the start,
enter the time it began. The time belongs to the visit's own day and cannot be in the future:

```bash
rotessa visit start "$visit_id" --at 09:05
rotessa visit complete "$visit_id" --minutes 50
```

### Correcting a visit after the funder has paid

1. Read the amount held in the refusal from `visit correct` or `invoice void`.
   Use `invoice refund` for the receipts still held. This includes part payments
   and excludes previous refunds. A partial refund leaves the invoice locked.
2. Withdraw the bill with `invoice void` and a reason. Withdraw any covering
   unpaid pay run too.
3. Use `visit correct` with the signed total minutes. Use `invoice build` for
   the same funder and dates, then `invoice issue` with the new number.
4. Record the receipt against the replacement using `invoice pay`. Check the
   new amount due first. The refund and new receipt default to the day of entry.

For 50 minutes at 24.00, refund the original 20.00. Correcting to 60 minutes
produces a 24.00 bill. A new receipt of 20.00 leaves 4.00 due. In the reverse
case refund 24.00 and record 20.00 on the replacement, returning 4.00 overall.

Credit notes and write-offs remain on the old invoice and reduce the replacement
for the same funder and dates. Check the carried amount before recording a receipt.
A refund can reopen a written-off balance. A final write-off with no money to
refund cannot be reversed here. Review `invoice write-offs` with accounts.

A dispute and an instalment schedule stay on the original invoice. Review
`invoice disputes` and use `invoice settle` for the agreed outcome before
withdrawing. Cancel the old schedule with `invoice plan-cancel` before withdrawal.
The checks for credits, write-offs, disputes and instalments on withdrawn invoices
still show those records when present.

## Visits with no note

```bash
rotessa report notes --from 2026-03-01 --to 2026-03-31
```

Every completed visit in the period with nothing written about it. The note is
the half of the record an inspection reads, so this is a gap to close rather
than a judgement about a carer.

## Late starts

```bash
rotessa report lateness --from 2026-03-01 --to 2026-03-31
```

A visit that began after its window closed, worst first. It is separate from the
missed report on purpose: the care happened, so this is a question about whether
the round is realistic rather than a care failure.

## Pausing a client's care

```bash
rotessa client pause CLI-0001 --from 2026-03-16 --to 2026-03-23 --reason "admitted to St James"
rotessa client pauses CLI-0001
```

A pause is not a plan change and not a cancellation: the plan is still what the
client needs, there is simply nobody at home. The rota generates nothing inside
the pause, reports how many visits it skipped, and a visit that lands inside one
is refused with the reason and the day care resumes.

## Checking a pay run against the visits behind it

```bash
rotessa pay variance --from 2026-03-01 --to 2026-03-31
rotessa pay variance --from 2026-03-01 --to 2026-03-31 --carer CAR-0001
```

A pay line records what was decided, not a live total, so a visit recorded after
the run leaves the agency owing a carer money or having paid too much. The report
shows the minutes and the money either way, pays nothing, and exits 1 when there is
something to see. `--carer` narrows it to the person who rang.

## Chasing an unpaid invoice

```bash
rotessa invoice remind INV-2026-00001 --channel email --on 2026-03-10
```

A draft has not been sent and a paid invoice is settled, so only an issued or
part-paid invoice can be chased. One reminder per invoice per day, enforced by
the database rather than by a check that two coordinators could both pass.

## One transfer covering several invoices

```bash
rotessa invoice allocate --funder FUN-001 --amount 400.00 --reference "BACS 4471"
```

A funder's finance team pays the month in one transfer. The money is spread
across that funder's oldest unpaid invoices, oldest due date first, which is the
same order the ageing report uses: the two cannot disagree about which invoice
was settled first. A disputed amount is not available to be paid, because the
funder is still holding it, and a payment larger than the whole outstanding
balance is refused rather than part-applied.

## Minutes delivered beyond a funder's cap

```bash
rotessa report unfunded --from 2026-03-01 --to 2026-03-31
rotessa report unfunded --from 2026-03-01 --to 2026-03-31 --by-client
```

The funded cap is per funder per week, and the minutes past it are delivered and
not charged. The report names the funder whose cap is too low, which is the
conversation that changes it, rather than only the total the agency gave away. A
voided invoice contributes nothing, and the command exits 1 when there is
something to see.

`--by-client` splits the same minutes by client instead, because a cap is raised for
a person rather than for a funder: it names the plan that needs the conversation.
Both views read the same invoice lines, so they add up to the same minutes.

`--by-month` reads the same minutes as a trend, which is the question a contract
review starts with: is the gap growing?

## What the corrections were for

```bash
rotessa report credits --from 2026-03-01 --to 2026-03-31
rotessa report credits --from 2026-01-01 --to 2026-06-30 --by-month
```

A credit note says part of a claim was never owed, and the reason on it is the
correction's own account of itself. Added up by reason, a period of corrections says
what keeps going wrong rather than which invoices it went wrong on; added up by
month, it says when. Both can be written as a file with `--csv`.

`--by-funder` is the third reading: a funder whose invoices keep being corrected is a
billing problem rather than a collections one, and that is the line that says so.

## Which funder the money is going back to

```bash
rotessa report refunds --from 2026-03-01 --to 2026-03-31 --by-funder
rotessa report write-offs --from 2026-03-01 --to 2026-03-31 --by-funder
rotessa report instalments --as-of 2026-04-30 --by-funder
```

Refunds by reason say what the money went back for; by funder they say who keeps
sending it back. Write-offs by funder say which contract keeps producing balances
nobody collects. Instalments by funder say whose schedule has slipped, which is a
phone call rather than a report.

Both also read by month, which is how a trend is read rather than a total:

```bash
rotessa report write-offs --from 2026-01-01 --to 2026-06-30 --by-month
rotessa report refunds --from 2026-01-01 --to 2026-06-30 --by-month
```

A month that carries more write-offs than its neighbours is a month where a decision
was taken, and a month with more refunds is a month where something was billed twice.

## A funder queries part of an invoice

```bash
rotessa invoice dispute INV-2026-00001 --amount 9.00 --reason "three visits queried"
rotessa invoice disputes INV-2026-00001
rotessa invoice settle dsp-01H... --outcome accepted
rotessa invoice settle dsp-01H... --outcome rejected --note "visits held against the plan"
```

A funder who queries part of an invoice has not paid it and has not refused it.
The disputed money leaves the due figure so the ageing report stops chasing it,
and it stays on the invoice so the claim is still visible. An invoice with an
open dispute is never paid, however the rest of the balance adds up.

The list exits 1 while anything is still waiting on a funder, like every other
report here, so a script can tell "nothing to chase" from "chase these".

Settling is the only thing that moves the money for good. Accepted means the
funder was right: the amount becomes a credit note through the same path as any
other credit, so the invoice cannot be credited twice for one argument. Rejected
means the claim stands and the money is owed again. A settled dispute is closed
for good; a new query is a new dispute.

## How much of the ledger is stuck in an argument

```bash
rotessa report dispute-ageing
rotessa report dispute-ageing --as-of 2026-04-30 --funder FUN-001 --csv
```

`report disputes` lists the arguments one by one, which is what somebody working
them needs. This counts the same rows into age bands, because an argument open for
two months is money the agency can neither bill nor chase, and the count says how
much of the ledger is held that way. A settled dispute leaves the bands: it has
become a credit or gone back to being owed.

`--by-funder` reads the same arguments the other way, because a backlog is worked by
ringing somebody: it says who is holding the money, and the totals add up to what the
bands show.

`--by-month` reads the intake rather than the age: which months the arguments came in,
which is the difference between a backlog being worked and one being fed.

## What chases an invoice has had

```bash
rotessa invoice reminders INV-2026-00001
```

The day, the channel and the note for every reminder recorded against one invoice,
oldest first, so "did we chase them, and when" is a question with an answer.

## Why one invoice is what it is

```bash
rotessa invoice history INV-2026-00001
rotessa invoice history INV-2026-00001 --csv
```

`invoice show` says what is owed now; this says how the figure got there. The claim
comes first, then every movement that changed it in the order it happened - credits,
payments, refunds, write-offs - with the balance after each line. The last balance is
what the invoice still owes, which is the check that makes the list worth reading.

A chase is not in the list: it asks for money rather than changing the claim, and the
reminders have their own command. Neither is a dispute, which holds money without
changing what was asked for.

## Publishing the week

```bash
rotessa rota publish --week 2026-03-02 --note "week 12 sent to carers"
```

Once a week is published, `visit move` and `visit cancel` inside it are refused
until the caller passes `--after-publish`, which records that the carer has been
told about the change. Publishing twice, publishing an empty week, or publishing
a week that does not start on a Monday is refused.

## A carer's weekly pattern

```bash
rotessa carer pattern CAR-0001 --weekday tue --note "college day"
rotessa carer patterns CAR-0001
```

Leave is a period and it is booked; a pattern repeats every week. The rota
reads both, and the refusal on an uncovered visit says which one it hit:
`unavailable: flu` for booked leave, `never works Tuesdays: college day` for a
pattern.

## Closing a contract

```bash
rotessa funder status FUN-001 --status closed
```

A contract cannot be closed while it still has active clients, or while one of
its invoices is still a draft: both are care or money that would be left
hanging. The final invoice for care already delivered is still allowed after the
contract closes, because that is the ordinary end of a contract rather than an
exception to it.

## Risks

```bash
rotessa risk add CLI-0001 --kind moving_and_handling --level high \
    --assessment "needs the hoist; trained carers only" --assessed 2026-01-05
rotessa risk list CLI-0001
rotessa risk reviews --as-of 2026-03-16   # reviews whose date has passed, exits 1
```

A high handling risk is a rota rule, not just a note: every visit to that client
requires the handling skill, and a carer without it is refused with the reason.

## Visit notes

```bash
rotessa visit note VST-0001 --text "left at 10:20, front door unlocked on arrival"
rotessa visit notes VST-0001
```

A note is a report of care delivered, so a visit that has not started is
refused. Nothing is edited afterwards: a correction is another note, and the
pack carries both in the order they were written.

## The inspection pack

```bash
rotessa report pack --from 2026-03-01 --to 2026-03-31 --out ~/packs/march
```

Eighteen CSV files and a manifest: `compliance.csv`, `cover.csv`, `missed.csv`,
`clients.csv`, `medication.csv`, `incidents.csv`, `incident_actions.csv`,
`complaints.csv`, `pay_lines.csv`, `notes.csv`, `risks.csv`, `pauses.csv`,
`reminders.csv`, `clearances.csv`, `absences.csv`, `trainings.csv`, `medicine_returns.csv` and `supervisions.csv`. The manifest records the
period, the tool version, the schema version and a SHA-256 for every file, so a
pack can be shown to be the one that was taken. A directory that already holds
files is refused; `--force` writes into it and leaves anything else in there
alone.

## Month end

```bash
rotessa invoice build --funder FUN-001 --from 2026-03-01 --to 2026-03-31
rotessa invoice issue INV-2026-00001
rotessa pay run --from 2026-03-01 --to 2026-03-31
rotessa report cover --from 2026-03-01 --to 2026-03-31
```

A period can be invoiced once and a pay period run once. Both refuse to repeat,
because a duplicate invoice or a double pay run is the expensive mistake.

## Running as a service

```bash
rotessa serve --host 127.0.0.1 --port 8080
```

The service has no sign-in. See [monitoring access](../SECURITY.md#monitoring-access)
before sharing these three read-only endpoints with other machines.

| Endpoint | Answers | Status |
| --- | --- | --- |
| `/healthz` | database integrity, schema version, audit chain | 200 healthy, 503 not |
| `/readyz` | whether the schema matches this build | 200 ready, 503 not |
| `/metrics` | the same counters as `diag metrics`, in Prometheus text | 200 |

A supervisor should watch `/healthz`, not the process being alive: a container
that answers but cannot read its database is the failure that matters. Three
consumers already use these endpoints, so none of them is decoration:

- `docker-compose.yml` health check probes `/healthz` every 30 seconds and
  marks the container unhealthy after three failures;
- the `service` job in CI starts the server on a scratch database and fails the
  build if `/healthz`, `/readyz` or `/metrics` stops answering;
- `tests/test_service.py` drives the same handler, including a real socket and
  a deliberately tampered audit chain that must return 503.

## The month end

```bash
rotessa invoice build --funder FUN-001 --from 2026-03-01 --to 2026-03-31
rotessa invoice issue INV-2026-00001 --on 2026-03-31
rotessa pay run --from 2026-03-01 --to 2026-03-31
rotessa funder statement FUN-001 --from 2026-03-01 --to 2026-03-31
```

The statement is the one to send: it shows what was claimed, what was credited,
what came back, and the balance carried in from earlier periods.

## The morning check

Two commands answer "what needs a person today", and both exit non-zero when
something does, so a shell script or a cron job fails loudly instead of quietly:

```bash
rotessa rota gaps --from 2026-03-02 --to 2026-03-02   # visits with no carer
rotessa med due --on 2026-03-02                       # doses with no answer
```

## Every command

The parser is the authority: this list is checked against it in the test
suite, so a command that is here and not accepted, or accepted and not
here, fails the build.

### absence

- `rotessa absence add`
- `rotessa absence close`
- `rotessa absence due`
- `rotessa absence interview`
- `rotessa absence list`

### audit

- `rotessa audit show`
- `rotessa audit verify`

### carer

- `rotessa carer add`
- `rotessa carer leave`
- `rotessa carer list`
- `rotessa carer pattern`
- `rotessa carer patterns`
- `rotessa carer rate`
- `rotessa carer rates`
- `rotessa carer skill`

### client

- `rotessa client access`
- `rotessa client add`
- `rotessa client contact`
- `rotessa client contacts`
- `rotessa client list`
- `rotessa client pause`
- `rotessa client pauses`
- `rotessa client peep`
- `rotessa client show`
- `rotessa client status`

### complaint

- `rotessa complaint acknowledge`
- `rotessa complaint add`
- `rotessa complaint close`
- `rotessa complaint list`
- `rotessa complaint respond`
- `rotessa complaint show`

### credential

- `rotessa credential add`
- `rotessa credential expiring`
- `rotessa credential list`

### db

- `rotessa db backup`
- `rotessa db check`
- `rotessa db init`
- `rotessa db migrate`
- `rotessa db restore`

### diag

- `rotessa diag health`
- `rotessa diag metrics`
- `rotessa diag verify-backup`

### funder

- `rotessa funder add`
- `rotessa funder cap`
- `rotessa funder list`
- `rotessa funder rate`
- `rotessa funder rates`
- `rotessa funder statement`
- `rotessa funder status`

### incident

- `rotessa incident action`
- `rotessa incident close`
- `rotessa incident done`
- `rotessa incident list`
- `rotessa incident reopen`
- `rotessa incident report`
- `rotessa incident show`

### invoice

- `rotessa invoice allocate`
- `rotessa invoice build`
- `rotessa invoice credit`
- `rotessa invoice credits`
- `rotessa invoice dispute`
- `rotessa invoice disputes`
- `rotessa invoice issue`
- `rotessa invoice list`
- `rotessa invoice pay`
- `rotessa invoice remind`
- `rotessa invoice reminders`
- `rotessa invoice settle`
- `rotessa invoice show`
- `rotessa invoice void`

### med

- `rotessa med add`
- `rotessa med adherence`
- `rotessa med due`
- `rotessa med list`
- `rotessa med record`
- `rotessa med stop`

### medicine

- `rotessa medicine disposal`
- `rotessa medicine return`
- `rotessa medicine returns`

### pay

- `rotessa pay paid`
- `rotessa pay run`
- `rotessa pay variance`
- `rotessa pay void`

### plan

- `rotessa plan add`
- `rotessa plan history`
- `rotessa plan line`
- `rotessa plan review`
- `rotessa plan show`

### report

- `rotessa report absence`
- `rotessa report access`
- `rotessa report ageing`
- `rotessa report disputes`
- `rotessa report complaints`
- `rotessa report compliance`
- `rotessa report continuity`
- `rotessa report cover`
- `rotessa report incidents`
- `rotessa report lateness`
- `rotessa report missed`
- `rotessa report notes`
- `rotessa report pack`
- `rotessa report payroll`
- `rotessa report peep`
- `rotessa report reviews`
- `rotessa report supervision`
- `rotessa report training`
- `rotessa report uncovered`
- `rotessa report unfunded`
- `rotessa report utilisation`

### risk

- `rotessa risk add`
- `rotessa risk list`
- `rotessa risk reviews`

### rota

- `rotessa rota cover`
- `rotessa rota gaps`
- `rotessa rota generate`
- `rotessa rota propose`
- `rotessa rota publish`

### serve

- `rotessa serve`

### settings

- `rotessa settings list`
- `rotessa settings set`

### supervision

- `rotessa supervision add`
- `rotessa supervision due`
- `rotessa supervision list`

### training

- `rotessa training add`
- `rotessa training list`
- `rotessa training matrix`
- `rotessa training renewals`

### version

- `rotessa version`

### visit

- `rotessa visit alternatives`
- `rotessa visit assign`
- `rotessa visit cancel`
- `rotessa visit complete`
- `rotessa visit correct`
- `rotessa visit day`
- `rotessa visit miss`
- `rotessa visit move`
- `rotessa visit note`
- `rotessa visit notes`
- `rotessa visit start`

### Top-level

- `rotessa version` - the version this build reports
- `rotessa serve` - the long-running process: metrics and the health endpoint
