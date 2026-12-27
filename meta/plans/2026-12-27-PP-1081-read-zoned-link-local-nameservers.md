---
type: "plan"
id: "2026-12-27-PP-1081-read-zoned-link-local-nameservers"
title: "Read Zoned Link-Local Nameservers Implementation Plan"
date: "2026-12-27T21:05:42+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1081"
parent: "work-item:PP-1081"
derived_from: ["codebase-research:2026-12-27-draft-89tq9a-zoned-link-local-nameserver-resolver"]
tags: ["research", "dns", "ipv6", "macos", "dependencies"]
revision: "b1e8bba88af5ad6f53ec9153543db2e1840bca5f"
repository: "accelerator"
last_updated: "2026-12-27T21:05:42+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Read Zoned Link-Local Nameservers Implementation Plan

## Overview

On macOS, `hickory-resolver` 0.26.3 cannot read a system DNS configuration
that lists a zoned link-local IPv6 nameserver (`fe80::…%en0`), so
`DnsHostResolver` fails every page host lookup with `E_WEB_HOST_UNRESOLVED`
and three `cli/` tests fail on such a network. hickory 0.26.4 strips the
zone and skips any nameserver it still cannot parse. This plan moves the
exact pin to `=0.26.4`, behind a lock-reading guard that fails on any
machine if the resolved release ever drops below 0.26.4, and tidies the
deny skip and third-party notices the bump leaves stale.

## Current State Analysis

- `cli/Cargo.toml:93-100` exact-pins `hickory-resolver = "=0.26.3"` with
  the `tokio` and `system-config` features. Its comment says the pin "moves
  in the same change as reqwest", which is not true here: reqwest `=0.13.5`
  accepts any `0.26` release and stays where it is.
- `cli/research-adapters/src/host_resolver.rs:31` calls
  `TokioResolver::builder_tokio()` on every lookup and maps a builder
  failure to `ResolveFailure::Unresolved`. On the affected machine the
  builder fails, so every page host is reported as unresolved.
- `cli/Cargo.lock:2411-2458` resolves `hickory-net`, `hickory-proto` and
  `hickory-resolver` at 0.26.3. hickory 0.26.3 pulls `system-configuration`
  0.7.0, which uses `core-foundation` 0.9.4.
- `cli/deny.toml:156` skips `core-foundation@0.9.4` for the 0.9/0.10
  straddle that `system-configuration` 0.7 causes. Under 0.26.4 the graph
  carries only `core-foundation` 0.10.1, so the skip matches nothing.
- `licenses/accelerator-third-party-notices.txt:4711, 4738, 4765` list the
  three hickory crates at 0.26.3, and the file also lists
  `core-foundation` 0.9.4, `prefix-trie` 0.8.4 and `system-configuration`
  0.7.0. `notices:check` (in `mise run check` and bare `mise run`) pins the
  file against a fresh render, so it goes red as soon as the lock moves.
- The three failing tests (`cli/research-adapters/tests/host_resolver.rs`
  `localhost_resolves_to_a_loopback_address_carrying_the_port` and
  `a_resolved_address_can_then_be_fetched_from_in_the_same_process`;
  `cli/research-cli/tests/fetch_web.rs`
  `localhost_is_rejected_on_the_address_the_real_resolver_answers`) are
  correct as written. hickory answers `localhost.` without a query, so they
  fail only because the resolver cannot be built.
- CI's runners have no zoned nameserver, so nothing in CI can reproduce the
  defect directly. The guard is what CI can check.

## Desired End State

- `cli/Cargo.toml` pins `hickory-resolver = "=0.26.4"`, and `cli/Cargo.lock`
  resolves `hickory-net`, `hickory-proto` and `hickory-resolver` at 0.26.4,
  `system-configuration` at 0.8.0, `prefix-trie` at 0.10.2 and
  `core-foundation` only at 0.10.1. reqwest stays at `=0.13.5`.
- `tests/integration/deny/test_dns_resolver_release.py` fails, naming
  0.26.4, whenever `cli/Cargo.lock` resolves `hickory-resolver` below that
  release, and passes otherwise. It runs in `test:integration:deny` on every
  machine.
- `cli/deny.toml` has no `core-foundation@0.9.4` skip.
- `licenses/accelerator-third-party-notices.txt` lists the new versions.
- `CHANGELOG.md` records the fix under `[Unreleased]` / `### Fixed`.
- On a macOS machine with a zoned link-local nameserver, the three tests
  pass, `localhost` is rejected as a loopback page host, and public page
  hosts resolve.
- Bare `mise run` exits 0, on the affected network included.

### Key Discoveries:

- `tests/integration/deny/test_bundled_trust_roots.py:96-131` reads
  `cli/Cargo.lock` with `tomllib` and proves its check against an inline
  lock. The guard follows that shape, which also gives the strict-TDD red
  step against 0.26.3.
- `tests/integration/deny/test_vcs_library_graph.py:253-264` asserts lock
  versions with a message naming the expected release; it compares
  versions numerically through `_version_key` (line 240), which a
  string comparison would get wrong for `0.26.10`.
- `test:integration:deny` runs `uv run pytest tests/integration/deny -v`
  (`tasks/test/integration.py:171-173`) and is exempt from `--filter`, so
  the guard is run alone with `uv run pytest` while iterating and through
  the whole lane for verification.
- `tasks/deny.py` runs `cargo deny check advisories licenses bans sources`
  from `cli/`; cargo-deny reports an unmatched skip, which is why the skip
  goes in the same change.
- `tests/integration/deny/test_licence_closure.py` compares the set of
  licence identifiers in `cli/licence-audit/new-trees.txt` with the live
  closure, not the bytes. The new crate versions keep MIT and Apache-2.0,
  so the stale hickory 0.25.2 snapshot in that file does not need
  regenerating.

## What We're NOT Doing

- No change to `DnsHostResolver` or to the three tests. They keep
  exercising the real system-configured resolver.
- No nameserver list of our own built from SystemConfiguration, and no
  fallback resolver when the configuration cannot be read.
- No scope id carried to the link-local nameserver; hickory's
  `NameServerConfig` holds a bare address.
- No Linux-specific handling of zoned nameservers in `/etc/resolv.conf`.
- No reqwest upgrade.
- No regeneration of `cli/licence-audit/new-trees.txt`.
- No cargo-deny version ban; `cli/deny.toml` has no version-requirement
  bans today and the lock-reading guard is the established pattern.

## Implementation Approach

One phase, driven red-green-refactor. The guard's own self-tests come first
and drive its two helpers. Its assertion over the real lock is then written
against 0.26.3 and fails, which is the captured red step. Moving the pin
turns it, and on the affected machine the three tests, green. The notices
check goes red with the lock move and is turned green by regenerating the
notices. The deny skip, the pin comment and the changelog are the refactor.
The phase leaves every check green, so it merges on its own.

Before any change, capture on the affected machine the evidence the
acceptance criteria ask the pull request to carry: the `scutil --dns`
nameserver lines and the failing runs on unmodified `main`. Redact the
addresses in anything attached, as the research does.

## Phase 1: Move the DNS Resolver to Its Zone-Tolerant Release

### Overview

Add the release-floor guard, move `hickory-resolver` to `=0.26.4`, and bring
the deny configuration, the third-party notices and the changelog in line.

### Changes Required:

#### 0. Capture the before-evidence (affected machine, no code change)

Into the scratchpad, for the pull request:

- `scutil --dns | grep nameserver`, with the addresses redacted to
  `fe80::1%en0` and a documentation IPv4 address.
- `mise run test:unit:cli --filter 'test(localhost) | test(a_resolved_address_can_then_be_fetched)'`
  showing `4 tests run: 1 passed, 3 failed`.
- `accelerator research web metadata http://localhost:<port>/` against a
  local server (for example `python3 -m http.server`), failing with
  `E_WEB_HOST_UNRESOLVED`.
- `time accelerator research web metadata https://example.org/`, failing
  with `E_WEB_HOST_UNRESOLVED`.

#### 1. The release check and its self-tests (red, then green)

**File**: `tests/integration/deny/test_dns_resolver_release.py` (new)

Write the self-tests first; they fail because the helpers do not exist.

```python
def test_a_release_before_0_26_4_rejects_zoned_nameservers() -> None:
    assert _rejects_zoned_nameservers("0.26.3")


def test_releases_from_0_26_4_read_zoned_nameservers() -> None:
    for release in ("0.26.4", "0.26.10", "0.27.0"):
        assert not _rejects_zoned_nameservers(release), release


def test_the_resolved_releases_are_read_from_the_lock() -> None:
    lock = """
[[package]]
name = "hickory-proto"
version = "0.26.4"

[[package]]
name = "hickory-resolver"
version = "0.26.3"
"""

    assert _resolved_releases(lock) == {"0.26.3"}
```

Then the minimum to pass them:

```python
"""Regression: the DNS resolver can read a zoned link-local nameserver.

hickory-resolver releases before 0.26.4 reject a macOS system nameserver
such as `fe80::1%en0`, and with it the whole system configuration, so every
host lookup fails. CI's runners have no such nameserver, so the resolved
release is what can be asserted on every machine.
"""

import tomllib
from pathlib import Path

_CLI_LOCK = Path(__file__).resolve().parents[3] / "cli" / "Cargo.lock"
_DNS_RESOLVER = "hickory-resolver"
_ZONE_TOLERANT_RELEASE = "0.26.4"


def _release_key(release: str) -> tuple[int, ...]:
    return tuple(
        int(part) for part in release.split("-", maxsplit=1)[0].split(".")
    )


def _rejects_zoned_nameservers(release: str) -> bool:
    return _release_key(release) < _release_key(_ZONE_TOLERANT_RELEASE)


def _resolved_releases(lock_text: str) -> set[str]:
    return {
        package["version"]
        for package in tomllib.loads(lock_text)["package"]
        if package["name"] == _DNS_RESOLVER
    }
```

`0.26.10` is in the self-test because a string comparison would order it
before `0.26.4`.

#### 2. The guard over the real lock (red against 0.26.3)

**File**: `tests/integration/deny/test_dns_resolver_release.py`

```python
def test_the_dns_resolver_reads_zoned_nameservers() -> None:
    releases = _resolved_releases(_CLI_LOCK.read_text())
    rejecting = sorted(filter(_rejects_zoned_nameservers, releases))

    assert releases, f"{_DNS_RESOLVER} is no longer in cli/Cargo.lock"
    assert not rejecting, (
        f"{_DNS_RESOLVER} {rejecting} rejects zoned link-local nameservers; "
        f"it must be at least {_ZONE_TOLERANT_RELEASE}"
    )
```

Run `uv run pytest tests/integration/deny/test_dns_resolver_release.py -v`
and capture the failure, which names `['0.26.3']` and 0.26.4, for the pull
request.

#### 3. Move the pin (green)

**File**: `cli/Cargo.toml`
**Changes**: `hickory-resolver = { version = "=0.26.4", … }`, features
unchanged. Then, from `cli/`:

```sh
cargo update -p hickory-resolver --precise 0.26.4
```

**File**: `cli/Cargo.lock` (generated)
**Changes**: confirm the diff moves exactly `hickory-net`, `hickory-proto`
and `hickory-resolver` to 0.26.4, `system-configuration` 0.7.0 to 0.8.0
(and its `-sys` crate if it moves), `prefix-trie` 0.8.4 to 0.10.2, and drops
`core-foundation` 0.9.4. reqwest must stay at 0.13.5. Anything else moving
means `--precise` widened; stop and narrow it.

The guard now passes. On the affected machine, the three tests pass:
`mise run test:unit:cli --filter 'test(localhost) | test(a_resolved_address_can_then_be_fetched)'`
reports `4 tests run: 4 passed`.

#### 4. Regenerate the third-party notices (red, then green)

`mise run notices:check` now fails on the stale versions. Run
`mise run notices:update` and confirm the diff to
`licenses/accelerator-third-party-notices.txt` changes only the entries
for the crates that moved in step 3.

#### 5. Refactor: the deny skip and the pin comment

**File**: `cli/deny.toml`
**Changes**: delete the `core-foundation@0.9.4` entry (line 156) from
`[bans] skip`. Nothing else in the skip list changes.

**File**: `cli/Cargo.toml`
**Changes**: reword the pin comment so it states the real constraints, not
a lockstep with reqwest that no longer holds:

```toml
# The DNS resolver behind the web page transport's bounded lookups, which
# std's getaddrinfo cannot bound short of abandoning a thread. Exact-pinned
# within the range reqwest's hickory-dns feature accepts, so one copy enters
# the graph. Releases before 0.26.4 cannot read a macOS system configuration
# that lists a zoned link-local nameserver.
hickory-resolver = { version = "=0.26.4", features = [
    "tokio",
    "system-config",
] }
```

#### 6. Changelog

**File**: `CHANGELOG.md`
**Changes**: add under `## [Unreleased]` / `### Fixed`:

```markdown
- **Web research works on networks that announce a zoned link-local IPv6
  nameserver.** On macOS, when the system DNS configuration listed a
  nameserver such as `fe80::1%en0`, as IPv6-first routers do,
  `accelerator research web metadata` and the DOI fetch's publisher-page
  tie failed every page with `E_WEB_HOST_UNRESOLVED` without sending a
  query. The resolver now reads such a configuration and resolves through
  the network's nameservers. The CLI's other HTTP clients, which fell back
  to a public resolver on such a network, now use the network's
  nameservers too.
```

### Success Criteria:

#### Automated Verification:

- [ ] The guard fails against 0.26.3 before step 3, naming 0.26.4:
  `uv run pytest tests/integration/deny/test_dns_resolver_release.py -v`
- [ ] The guard and every other deny regression pass after step 3:
  `mise run test:integration:deny`
- [ ] cargo-deny passes with the skip removed and reports no unmatched
  skip: `mise run deny:check`
- [ ] The notices match a fresh render: `mise run notices:check`
- [ ] The resolver's existing bounded-lookup, fully-qualified-name and
  refused-unasked tests pass:
  `mise run test:unit:cli --filter 'binary(host_resolver)'`
- [ ] Format, lint and types pass across all components: `mise run check`
- [ ] Bare `mise run` exits 0 (on the affected network this also runs the
  three formerly failing tests)

#### Manual Verification:

On the macOS machine whose system nameservers include a zoned link-local
address, captured with redacted addresses and attached to the pull request
beside the before-evidence:

- [ ] `mise run test:unit:cli --filter 'test(localhost) | test(a_resolved_address_can_then_be_fetched)'`
  reports `4 tests run: 4 passed`.
- [ ] `accelerator research web metadata http://localhost:<port>/` against
  a local server fails with
  `E_WEB_HOST_REJECTED: the page's host is a loopback address`.
- [ ] `time accelerator research web metadata https://example.org/` exits
  0, prints the page's metadata and completes in under 2 s.
- [ ] `time accelerator work sync --push-only --preview` exits 0 in under
  5 s.
- [ ] CI's Linux and macOS `test:unit:cli` runs still pass the three tests.

---

## Testing Strategy

### Unit Tests:

- The guard's self-tests: a release before 0.26.4 rejects zoned
  nameservers; 0.26.4, a later two-digit patch (`0.26.10`) and a later
  minor (`0.27.0`) do not; the resolved releases are read for
  `hickory-resolver` only, not for its sibling crates.

### Integration Tests:

- The guard over the real `cli/Cargo.lock`, which fails if the resolver
  is missing from the lock or below 0.26.4.
- The three existing real-resolver tests, unchanged, which pass on any
  network once the resolver can be built.

### Manual Testing Steps:

1. Capture the before-evidence (step 0) on the affected machine.
2. After step 3, rerun the same commands and the `work sync` preview.
3. Attach both sets, with addresses redacted, to the pull request.

## Performance Considerations

hickory 0.26.4 keeps the zone-stripped link-local address in the nameserver
list. The probe resolved public names in 7 to 12 ms with it present, and the
under-2 s and under-5 s manual criteria confirm no lookup stalls on it.

## Migration Notes

None. The change is a dependency patch release with no configuration or
data to migrate. Rolling back is reverting the pin, lock, notices and deny
skip together, which the guard would then flag.

## References

- Original work item:
  `meta/work/PP-1081-host-lookups-fail-when-the-first-nameserver-is-a-zoned-link.md`
- Work item review:
  `meta/reviews/work/draft-89tq9a-host-lookups-fail-when-the-first-nameserver-is-a-zoned-link-review-1.md`
- Codebase research:
  `meta/research/codebase/2026-12-27-draft-89tq9a-zoned-link-local-nameserver-resolver.md`
- Lock-reading guard precedents:
  `tests/integration/deny/test_bundled_trust_roots.py:96-131`,
  `tests/integration/deny/test_vcs_library_graph.py:240-264`
- Upstream: hickory-dns PRs #3668 and #3765 (in 0.26.4); issue #3713
  (scope ids).
