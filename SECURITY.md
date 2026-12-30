# Security

## Reporting

Report a vulnerability privately to the maintainer rather than in a public
issue. Include the version (`rotessa version`), the command, and what you
observed. A first response is targeted within five working days.

## Dependency audit scope

The audit covers the runtime set: what `pip install rotessa` pulls in, which is
`structlog` and its own requirements. It is run by `pip-audit` through
`scripts/audit_runtime.py` in CI, and it fails the build when an advisory lands on something a user installs.

The development toolchain (`pytest`, `ruff`, `mypy`, `pylint`, `vulture`,
`codespell`, `hypothesis`, `pip-audit` and their transitive packages) is out of
scope: none of it reaches a user's machine, and an advisory there with no fixed
release for Python 3.10 would keep the build red for reasons no user carries.
Advisories against the runtime set are fixed by upgrading, or skipped in one line
with the reason and the CVE written beside it. `continue-on-error` is never used
to hide one.


## What Rotessa holds

- Client names, addresses and telephone numbers.
- Care plans, which are health information.
- Visit records, including who delivered care to whom and when.
- Funder rates and carer pay rates.

## How it is protected

| Surface | Measure |
| --- | --- |
| Database file | created `0600`, and tightened on open if it is wider |
| Backups | written `0600`, never overwritten by the tool |
| Secrets | read from the environment only; never stored in the database |
| SQL | values always bound; identifiers only from closed allowlists |
| Audit | append-only table with a hash chain; `rotessa audit verify` re-walks it |
| Container | runs as a non-root user with a healthcheck |

## What it does not do

- **No authentication.** `--actor` is attribution, not proof of identity. Rotessa
  assumes it runs on a machine and filesystem that only authorised staff reach,
  and that the operating system decides who that is. Do not expose it as a
  network service without putting an authenticated layer in front of it.
- **No encryption at rest.** Use an encrypted volume if the disk is not trusted.
- **No redaction.** A backup contains everything the live database does.

## Monitoring access

The HTTP service has no sign-in. Anyone who can reach it can see database
integrity, schema versions and audit status at `/healthz`, readiness at
`/readyz` and aggregate client, carer, visit and invoice figures at `/metrics`.
These include missed visits and the total amount owed. All three endpoints
are read-only.

Compose publishes `127.0.0.1:8080:8080`. Processes on the host and containers
on the same Docker network can still reach the service. Keep the container's
listener on `0.0.0.0`. To share monitoring, use an authenticated HTTPS proxy
on the host. For an off-host proxy, restrict inbound traffic to that proxy,
replace the loopback address in the Compose port mapping with the host's
private IP and run `docker compose up -d`. A mapping of `8080:8080` publishes
on all interfaces and lets anyone with network access bypass the proxy.

## Data minimisation

Rotessa stores what a rota and an invoice need. It does not store clinical notes
beyond the visit outcome line, and it does not store payment card details: a
payment is an amount, a date, a method and a reference.
