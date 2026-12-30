# Exit codes and error codes

## Exit statuses

| Status | Meaning |
| --- | --- |
| 0 | the request was answered in full |
| 1 | a usable request produced a negative or partial answer |
| 2 | the request could not be used at all |

A negative answer is a real answer: `rota cover` exits 1 when it could not place
every visit, `report missed` exits 1 when there are missed visits, `audit
verify` exits 1 when the chain is broken. A script can therefore treat 1 as
"look at this" and 2 as "this did not run".

## Error codes

Every failure prints `code: <code>` on stderr, and the same code in the JSON body
when `--json` is used. Codes are stable; messages are not.

| Code | Status | Raised when |
| --- | --- | --- |
| `input.invalid` | 2 | a value is malformed, out of range, or missing a required field |
| `lookup.not_found` | 2 | a referenced record does not exist |
| `lookup.duplicate` | 2 | a natural key already exists |
| `state.conflict` | 2 | the change contradicts another record's state, such as an overlapping visit |
| `state.transition_forbidden` | 2 | the state machine forbids the move |
| `rule.violated` | 2 | a domain rule forbids the operation |
| `limit.exceeded` | 2 | a configured ceiling would be passed |
| `storage.failure` | 2 | the database or a file could not be read or written |
| `config.invalid` | 2 | configuration is missing or unusable |
| `environment.unsupported` | 2 | the runtime cannot support the command |
| `answer.negative` | 1 | the request was valid and the honest answer is no |
| `internal.unexpected` | 2 | a failure with no more specific home |
