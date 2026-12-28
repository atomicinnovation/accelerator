---
type: "plan-validation"
id: "2026-12-27-PP-1081-read-zoned-link-local-nameservers-validation"
title: "Validation Report: Read Zoned Link-Local Nameservers Implementation Plan"
date: "2026-12-27T21:51:12+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
parent: "plan:2026-12-27-PP-1081-read-zoned-link-local-nameservers"
target: "plan:2026-12-27-PP-1081-read-zoned-link-local-nameservers"
tags: ["research", "dns", "ipv6", "macos", "dependencies"]
last_updated: "2026-12-27T21:51:12+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Read Zoned Link-Local Nameservers Implementation Plan

### Implementation Status

✓ Phase 1: Move the DNS Resolver to Its Zone-Tolerant Release - Fully
implemented

### Automated Verification Results

✓ The guard failed against 0.26.3 before the pin moved:
`hickory-resolver ['0.26.3'] rejects zoned link-local nameservers; it must
be at least 0.26.4`
✓ Deny regressions pass: `mise run test:integration:deny` (122 passed)
✓ cargo-deny passes with the skip removed: `mise run deny:check` exits 0
with no `unmatched-skip` warning; before the removal it warned
`skipped crate 'core-foundation = =0.9.4' was not encountered`
✓ Notices match a fresh render: `mise run notices:check` (red after the
lock move, green after `mise run notices:update`)
✓ Resolver tests pass: `mise run test:unit:cli --filter 'binary(host_resolver)'`
(6 passed)
✓ Format, lint and types: `mise run fix && mise run check`
✓ Bare `mise run` exits 0 on the affected network (`test:unit:cli`: 9190
passed, the three formerly failing tests among them)

### Code Review Findings

#### Matches Plan:

- `cli/Cargo.toml` pins `hickory-resolver = "=0.26.4"` with the same
  features, and the comment states the real constraints.
- `cli/Cargo.lock` moves exactly what the plan named: `hickory-net`,
  `hickory-proto`, `hickory-resolver` 0.26.3 to 0.26.4,
  `system-configuration` 0.7.0 to 0.8.0, `prefix-trie` 0.8.4 to 0.10.2,
  adds `array-const-fn-init` 0.1.1 and drops `core-foundation` 0.9.4.
  reqwest stays at 0.13.5.
- `tests/integration/deny/test_dns_resolver_release.py` carries the guard
  and its four self-tests, driven red then green in the planned order.
- `cli/deny.toml` no longer skips `core-foundation@0.9.4`.
- The notices diff touches only the moved crates, adds the
  `array-const-fn-init` block under `License: MIT` and drops
  `core-foundation` 0.9.4.

#### Deviations from Plan:

- The real-lock guard sits above the self-tests in the module rather than
  after them; behaviour is unchanged.
- The manual checks ran `accelerator-research` and `accelerator-work`
  built from this workspace (`cli/target/debug/`), since the installed
  `accelerator` launcher dispatches to the released binaries.
- The `work sync` timing check targeted PP-1081 alone
  (`--target PP-1081`).

#### Potential Issues:

- The `work sync` preview took 3.2 s to 4.8 s across three runs of a debug
  build, under the 5 s bound but with little margin; the time is Linear API
  round trips and debug-build CPU, not a DNS stall.
- As the plan records, the guard checks a release, not the behaviour; a
  later hickory regression in zone handling would pass it.

### Manual Testing Required:

1. On the affected network (done, nameservers `fe80::1%en0`,
   `198.51.100.1` as redacted):
  - [x] The three tests: before `4 tests run: 1 passed, 3 failed`, after
    `4 tests run: 4 passed`
  - [x] `fetch web metadata http://localhost:<port>/`: before
    `E_WEB_HOST_UNRESOLVED`, after
    `E_WEB_HOST_REJECTED: the page's host is a loopback address`
  - [x] `time fetch web metadata https://example.org/`: before
    `E_WEB_HOST_UNRESOLVED`, after exit 0 in 0.11 s
  - [x] `time work sync --push-only --preview --target PP-1081`: exit 0 in
    under 5 s

2. CI:
  - [ ] Linux and macOS `test:unit:cli` still pass the three tests

### Recommendations:

- Let the pull request's required checks confirm the CI regression
  criterion.
