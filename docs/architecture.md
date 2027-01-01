# Architecture

Rotessa is one Python package with four layers. The layering exists so that a
rule has exactly one home and a reader can find it without reading everything.

```
specs/      declarations: states, transitions, nothing that can fail slowly
store/      SQL, row mapping, migrations, transactions, the audit chain
domain/     the rules: who can take a visit, what an hour costs, what to record
cli/        argument parsing, formatting, exit codes
```

## Layer contracts

**specs** holds closed sets and the state machines. It imports nothing but
`errors`. Adding a state means adding it here, and the schema test in
`tests/test_schema_enums.py` fails if the database CHECK constraints do not also
allow it.

**store** is the only layer that writes SQL. It exposes one function per
question, returns frozen dataclasses from `store/records.py`, and never decides
a rule. Values are bound; identifiers come from a closed allowlist in
`store/sql.py`; `IN` lists travel as one JSON parameter read with `json_each`.

**domain** is where the product lives. Each service takes a `Database`, a
`Clock` and an `actor`, opens one transaction, applies the rules, writes its
audit entry inside that transaction, and returns a record. It never formats.

**cli** parses arguments into typed values, calls one domain function, and
formats the result as text or JSON. It owns the exit-code contract and nothing
else.

## Transactions

`store/database.py` gives one connection with `BEGIN IMMEDIATE` for the
outermost write and a nested context manager for inner calls, so a repository
method can call another that writes without opening a second transaction. Any
exception rolls the whole outermost block back. The audit entry is written
inside that block, which is why an audit row cannot survive a rolled-back
change.

## Time

Time is minutes from midnight inside a day, and dates for the day itself. A
`Window` is half-open at the end, so a visit ending at 10:00 and one starting at
10:00 do not overlap. `Clock` is injected, so tests run at a fixed instant.

## Money

Every amount is an integer number of USD cents. `money.py` owns parsing,
formatting, allocation and the single rounding rule (half away from zero). The
domain computes a line's amount once, from minutes and an hourly rate, so a line
and its total cannot disagree.

A rate is not a single number on the funder: `funder_rates` holds dated rows and
`store/rates.rate_on` answers what a minute was worth on a given day, falling
back to the funder's own rate before the first scheduled change. Pricing walks
the visits in delivery order, spends the weekly cap in that order, and charges
each visit at its own day's rate, so a mid-period uplift splits the money where
it happened instead of repricing the whole period.

## The rota

`domain/roster.py` turns a plan into visits. `domain/coverage.py` decides who
can take one. They are separate because a visit that exists and has no carer is
a fact the agency must see, and generating visits only when a carer is free
would hide it.

## Credit notes

A credit note is a row in `credit_notes`: amount, day, reason, and who agreed
it. `invoices.credited_cents` is the running total the balance is computed
from, and it is written in the same transaction as the note, so the balance and
the reason can never disagree. Payments answer an invoice; credits correct it.

## Medication

`domain/medication.py` keeps the prescription and the administration apart.
A prescription is a standing instruction with dates; an administration is one
row per medicine per day, and the unique key on `(medication_id, due_on)` makes
a second answer a refusal rather than an overwrite. A dose can point at the
visit that delivered it, and a visit that has not started cannot carry one.

## Audit

`store/audit.py` writes one row per mutation, each hashing the previous row's
hash with its own content. `rotessa audit verify` re-walks the chain and names
the first row that no longer agrees. This is tamper evidence, not prevention:
someone with write access could rebuild the chain, but a casual edit cannot pass
unnoticed.

## Concurrent writes

A coordinator reads a visit, changes something else, and comes back to write.
In between, another coordinator may have moved the same visit. Every write that
starts from a row somebody read carries the `updated_at` it read, and the store
refuses the write when the row has moved since: the second person is told to
read again rather than quietly overwriting the first. The guard is in
`visit_store.update`, because a check in the service would race exactly the way
the two coordinators do.
