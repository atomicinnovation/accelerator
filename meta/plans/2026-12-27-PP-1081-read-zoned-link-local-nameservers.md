---
type: "plan"
id: "2026-12-27-PP-1081-read-zoned-link-local-nameservers"
title: "Read Zoned Link-Local Nameservers Implementation Plan"
date: "2026-12-27T21:05:42+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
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

No `CHANGELOG.md` entry: neither `fetch web metadata` nor the `cli/`
workspace's hickory resolver is in any release (v1.23.0 has no `cli/`
workspace), so the defect never shipped. Both features are already
recorded under `[Unreleased]` / `### Added`.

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
- reqwest 0.13.5's hickory path (`src/dns/hickory.rs`, `new_resolver`)
  falls back to Google's public resolver when `builder_tokio()` fails. So
  on an affected network every other reqwest client in the CLI (the
  Linear, Jira and Shortcut clients, and work-adapters through them; the
  scholarly fetchers; the launcher) quietly resolves
  through public DNS today, and through the network's nameservers after
  the bump. That matters on split-horizon or VPN networks, so the pull
  request says so. The octocrab-based GitHub client never goes through
  hickory, and the web page fetcher resolves only through its own
  `PinnedResolver`, so neither changes.
- CI's runners have no zoned nameserver, so nothing in CI can reproduce the
  defect directly. The guard is what CI can check.

## Desired End State

- `cli/Cargo.toml` pins `hickory-resolver = "=0.26.4"`, and `cli/Cargo.lock`
  resolves `hickory-net`, `hickory-proto` and `hickory-resolver` at 0.26.4,
  `system-configuration` at 0.8.0 (its `-sys` crate stays at 0.6.0),
  `prefix-trie` at 0.10.2 and `core-foundation` only at 0.10.1, and adds
  `array-const-fn-init` 0.1.1, a proc-macro `prefix-trie` 0.10 depends on.
  reqwest stays at `=0.13.5`. The sibling hickory crates follow from
  cargo's resolution of hickory-resolver 0.26.4; the fix itself lives in
  hickory-resolver (`src/system_conf/apple.rs`).
- `tests/integration/deny/test_dns_resolver_release.py` fails, naming
  0.26.4, whenever `cli/Cargo.lock` resolves `hickory-resolver` below that
  release, and passes otherwise. It runs in `test:integration:deny` on every
  machine.
- `cli/deny.toml` has no `core-foundation@0.9.4` skip.
- `licenses/accelerator-third-party-notices.txt` lists the new versions
  and the new `array-const-fn-init` crate (under `License: MIT`, as the
  renderer shows every `MIT OR Apache-2.0` crate).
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
  from `cli/`. cargo-deny reports an unmatched skip as a warning, not an
  error, so `deny:check` still exits 0 with a stale skip; the skip goes in
  the same change and its absence is confirmed by reading the output.
- `array-const-fn-init` 0.1.1 declares its licence in the old slash form
  `MIT/Apache-2.0` and ships `LICENSE-MIT` and `LICENSE-APACHE`. cargo-deny
  and cargo-about read the slash form as `MIT OR Apache-2.0`, both already
  allowed, and the licence-closure set does not change. Accepting a new
  proc-macro crate into the shipped closure is a deliberate part of this
  change, not a side effect.
- hickory's Apple path exposes only `read_system_conf`, which reads the
  live SystemConfiguration store; there is no public parser to feed
  `fe80::1%en0` to. Linux's public `parse_resolv_conf` goes through
  `resolv-conf`, which already reads zones. So no hermetic test of the
  defect itself is possible, and the guard asserts the release instead.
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
notices. The deny skip and the pin comment are the refactor.
The phase leaves every check green, so it merges on its own.

Before any change, capture on the affected machine the evidence the
acceptance criteria ask the pull request to carry: the `scutil --dns`
nameserver lines and the failing runs on unmodified `main`. Redact the
addresses in anything attached, as the research does.

## Phase 1: Move the DNS Resolver to Its Zone-Tolerant Release

### Overview

Add the release-floor guard, move `hickory-resolver` to `=0.26.4`, and bring
the deny configuration and the third-party notices in line.

### Changes Required:

#### 0. Capture the before-evidence (affected machine, no code change)

Into the scratchpad, for the pull request:

- `scutil --dns | grep nameserver`, with the addresses redacted to
  `fe80::1%en0` and a documentation IPv4 address.
- `mise run test:unit:cli --filter 'test(localhost) | test(a_resolved_address_can_then_be_fetched)'`
  showing `4 tests run: 1 passed, 3 failed`.
- `accelerator research fetch web metadata http://localhost:<port>/` against a
  local server (for example `python3 -m http.server`), failing with
  `E_WEB_HOST_UNRESOLVED`.
- `time accelerator research fetch web metadata https://example.org/`, failing
  with `E_WEB_HOST_UNRESOLVED`.

#### 1. The release check and its self-tests (red, then green)

**File**: `tests/integration/deny/test_dns_resolver_release.py` (new)

Two red-green pairs. First the two release-comparison self-tests, turned
green by `_release_key` and `_rejects_zoned_nameservers`; then the
lock-reading and rejecting-copies self-tests, turned green by
`_resolved_releases` and `_rejecting_releases`. Each fails first because
its helpers do not exist.

```python
def test_an_earlier_release_rejects_zoned_nameservers() -> None:
    for release in ("0.26.3", "0.26.4-alpha.1"):
        assert _rejects_zoned_nameservers(release), release


def test_later_releases_read_zoned_nameservers() -> None:
    for release in ("0.26.4", "0.26.10", "0.27.0", "0.26.4+build.1"):
        assert not _rejects_zoned_nameservers(release), release


def test_only_the_resolver_crate_is_read_from_the_lock() -> None:
    lock = """
[[package]]
name = "hickory-proto"
version = "0.26.4"

[[package]]
name = "hickory-resolver"
version = "0.26.3"
"""

    assert _resolved_releases(lock) == {"0.26.3"}


def test_every_copy_below_the_floor_is_reported() -> None:
    releases = {"0.26.10", "0.26.3", "0.25.2"}

    assert _rejecting_releases(releases) == ["0.25.2", "0.26.3"]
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

_DNS_RESOLVER = "hickory-resolver"
_ZONE_TOLERANT_RELEASE = "0.26.4"


def _release_key(release: str) -> tuple[tuple[int, ...], bool]:
    version = release.partition("+")[0]
    numbers, pre_release_marker, _ = version.partition("-")
    is_final = not pre_release_marker
    return tuple(int(part) for part in numbers.split(".")), is_final


def _rejects_zoned_nameservers(release: str) -> bool:
    return _release_key(release) < _release_key(_ZONE_TOLERANT_RELEASE)


def _rejecting_releases(releases: set[str]) -> list[str]:
    return sorted(
        filter(_rejects_zoned_nameservers, releases), key=_release_key
    )


def _resolved_releases(lock_text: str) -> set[str]:
    return {
        package["version"]
        for package in tomllib.loads(lock_text)["package"]
        if package["name"] == _DNS_RESOLVER
    }
```

`0.26.10` is in the self-tests because a string comparison would order it
before `0.26.4`. A pre-release sorts before its final release, as semver
orders them, so `0.26.4-alpha.1` is rejected; build metadata after `+` is
ignored. That pre-release ordering is why the key is `_release_key` and
not a copy of `test_vcs_library_graph.py`'s `_version_key`, which drops it.
The test names describe behaviour; the floor itself appears only in
`_ZONE_TOLERANT_RELEASE` and the test bodies.

#### 2. The guard over the real lock (red against 0.26.3)

**File**: `tests/integration/deny/test_dns_resolver_release.py`

Add `from pathlib import Path` and the lock it reads beside the other
module constants:

```python
_CLI_LOCK = Path(__file__).resolve().parents[3] / "cli" / "Cargo.lock"
```

```python
def test_the_dns_resolver_reads_zoned_nameservers() -> None:
    releases = _resolved_releases(_CLI_LOCK.read_text())

    assert releases, f"{_DNS_RESOLVER} is no longer in cli/Cargo.lock"
    rejecting = _rejecting_releases(releases)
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
**Changes**: confirm the diff moves `hickory-net`, `hickory-proto` and
`hickory-resolver` to 0.26.4, `system-configuration` 0.7.0 to 0.8.0
(`system-configuration-sys` stays at 0.6.0), `prefix-trie` 0.8.4 to 0.10.2,
adds `array-const-fn-init` 0.1.1, and drops `core-foundation` 0.9.4. reqwest
must stay at 0.13.5. Nothing outside hickory-resolver's dependency closure
may change; anything that does means `--precise` widened, so stop and
narrow it.

The guard now passes. On the affected machine, the three tests pass:
`mise run test:unit:cli --filter 'test(localhost) | test(a_resolved_address_can_then_be_fetched)'`
reports `4 tests run: 4 passed`.

#### 4. Regenerate the third-party notices (red, then green)

`mise run notices:check` now fails on the stale versions. Run
`mise run notices:update` and confirm the diff to
`licenses/accelerator-third-party-notices.txt` changes only the entries
for the crates that moved in step 3, drops `core-foundation` 0.9.4 and adds
an `array-const-fn-init` block with `License: MIT`. The renderer resolves an
`OR` expression to the first licence in `cli/about.toml`'s accepted order,
so this crate, like the hickory crates, `prefix-trie` and
`system-configuration` at their new versions, shows MIT alone.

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

### Success Criteria:

#### Automated Verification:

- [x] The guard fails against 0.26.3 before step 3, naming 0.26.4:
  `uv run pytest tests/integration/deny/test_dns_resolver_release.py -v`
- [x] The guard and every other deny regression pass after step 3:
  `mise run test:integration:deny`
- [x] cargo-deny passes with the skip removed: `mise run deny:check`
  exits 0, and its output carries no `unmatched-skip` warning (cargo-deny
  reports an unmatched skip as a warning, so the exit code alone cannot
  show it)
- [x] The notices match a fresh render: `mise run notices:check`
- [x] The resolver's existing bounded-lookup, fully-qualified-name and
  refused-unasked tests pass:
  `mise run test:unit:cli --filter 'binary(host_resolver)'`
- [x] Format, lint and types pass across all components: `mise run check`
- [x] Bare `mise run` exits 0 (on the affected network this also runs the
  three formerly failing tests)

#### Manual Verification:

On the macOS machine whose system nameservers include a zoned link-local
address, captured with redacted addresses and attached to the pull request
beside the before-evidence:

- [x] `mise run test:unit:cli --filter 'test(localhost) | test(a_resolved_address_can_then_be_fetched)'`
  reports `4 tests run: 4 passed`.
- [x] `accelerator research fetch web metadata http://localhost:<port>/`
  against a local server fails with
  `E_WEB_HOST_REJECTED: the page's host is a loopback address`.
- [x] `time accelerator research fetch web metadata https://example.org/`
  exits 0, prints the page's metadata and completes in under 2 s.
- [x] `time accelerator work sync --push-only --preview` exits 0 in under
  5 s. Before the bump this reqwest client resolved through reqwest's
  Google fallback; the timing shows only that the network's nameservers
  answer without a stall. The pull request states that every reqwest
  client now resolves through the network's nameservers on such a
  network.
- [ ] CI's Linux and macOS `test:unit:cli` runs still pass the three tests.

---

## Testing Strategy

### Unit Tests:

- The guard's self-tests: 0.26.3 and the pre-release `0.26.4-alpha.1`
  reject zoned nameservers; 0.26.4, a later two-digit patch (`0.26.10`), a
  later minor (`0.27.0`) and a release with build metadata do not; the
  resolved releases are read for `hickory-resolver` only, not for its
  sibling crates; and every resolved copy below the floor is named, not
  just the lowest or highest.

### Integration Tests:

- The guard over the real `cli/Cargo.lock`, which fails if the resolver
  is missing from the lock or below 0.26.4.
- The three existing real-resolver tests, unchanged. They fail only on a
  network with a zoned nameserver, which CI does not have, so in CI they
  pass with or without the fix and are not regression coverage for it.

### What no automated test covers:

The guard checks the resolved release, not the behaviour. hickory exposes
no public seam that parses a macOS nameserver list (see Key Discoveries),
so reading a zoned link-local nameserver is verified by hand on the
affected machine. A later hickory release that regressed zone handling
would pass the guard; the manual evidence is what shows the fix.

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

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Fix the defect by moving to hickory's zone-tolerant patch release

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - build the resolver's nameserver list ourselves from
    SystemConfiguration, skipping zoned entries
  - fall back to a fixed resolver when the system configuration cannot be
    read
- **Why**: hickory 0.26.4 already strips the zone and skips unparseable
  nameservers, sits within the `0.26` range reqwest `=0.13.5` accepts, and
  needs no code of our own.
- **Cost**: the fix is hickory's behaviour, so no hermetic test can show
  it; a later hickory regression would pass the guard. Every reqwest
  client now resolves through the network's nameservers on an affected
  network, where it used to fall back to Google public DNS.
- **Enforced at**: `cli/Cargo.toml` — `hickory-resolver = { version = "=0.26.4", features = [`
- **Pinned by**: `tests/integration/deny/test_dns_resolver_release.py::test_the_locked_dns_resolver_is_at_least_the_zone_tolerant_release`

### D2: Guard the release floor by reading the lock, not by a cargo-deny ban

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a version-requirement ban in `cli/deny.toml`
  - no guard, relying on the exact pin
- **Why**: CI's runners have no zoned nameserver, so only the resolved
  release can be checked on every machine, and lock-reading pytest guards
  are the established pattern; `cli/deny.toml` has no version bans.
- **Cost**: the guard checks a version, not the behaviour.
- **Enforced at**: `tests/integration/deny/test_dns_resolver_release.py` — `_ZONE_TOLERANT_RELEASE = semver.Version.parse("0.26.4")`
- **Pinned by**:
  - `tests/integration/deny/test_dns_resolver_release.py::test_an_earlier_release_rejects_zoned_nameservers`
  - `tests/integration/deny/test_dns_resolver_release.py::test_every_copy_below_the_floor_is_reported_in_release_order`

### D3: Order a pre-release before its final release in the floor check

- **Decided in**: plan
- **Status**: superseded by D6
- **Alternatives**: reuse `test_vcs_library_graph.py`'s `_version_key`,
  which drops the pre-release marker
- **Why**: `0.26.4-alpha.1` predates the fix and must be rejected, as
  semver orders it.
- **Cost**: a second version key in the deny tests.
- **Enforced at**: `tests/integration/deny/test_dns_resolver_release.py` — `def _release_key(release: str) -> tuple[tuple[int, ...], bool]:`
- **Pinned by**: `tests/integration/deny/test_dns_resolver_release.py::test_an_earlier_release_rejects_zoned_nameservers`

### D4: Accept `array-const-fn-init` into the shipped closure

- **Decided in**: plan
- **Status**: active
- **Alternatives**: hold hickory at 0.26.3 to keep the closure unchanged
- **Why**: `prefix-trie` 0.10, which hickory 0.26.4 pulls in, depends on
  this proc-macro; its `MIT/Apache-2.0` licence is already allowed.
- **Cost**: one more third-party crate in the build and the notices.
- **Enforced at**: `licenses/accelerator-third-party-notices.txt` — `array-const-fn-init 0.1.1`
- **Pinned by**: `mise run notices:check`

### D5: Drop the `core-foundation@0.9.4` bans skip

- **Decided in**: plan
- **Status**: active
- **Alternatives**: leave the skip, which cargo-deny only warns about
- **Why**: under hickory 0.26.4 the graph carries `core-foundation` 0.10.1
  alone, so the skip matches nothing and a stale skip would hide a future
  straddle.
- **Cost**: a straddle that returns fails `deny:check` until a skip is
  added back.
- **Enforced at**: `cli/deny.toml` — `{ crate = "base64@0.22.1", reason = "base64 0.22/0.23 straddle (reqwest 0.13 vs hyper-util, jsonwebtoken)" },`
- **Pinned by**: `mise run deny:check`

### D6: Compare releases with the semver library

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D3
- **Alternatives**: keep the hand-written `_release_key`
- **Why**: `semver` is already a toolchain dependency the tests use, and
  it orders pre-releases among themselves, which the hand-written key
  treated as equal.
- **Cost**: the guard depends on a library rather than on code it shows.
- **Enforced at**: `tests/integration/deny/test_dns_resolver_release.py` — `return semver.Version.parse(release) < _ZONE_TOLERANT_RELEASE`
- **Pinned by**:
  - `tests/integration/deny/test_dns_resolver_release.py::test_an_earlier_release_rejects_zoned_nameservers`
  - `tests/integration/deny/test_dns_resolver_release.py::test_every_copy_below_the_floor_is_reported_in_release_order`

### D7: Take hickory 0.26.4's macOS configuration reader as it is

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - drop scope-less link-local nameservers ourselves, and fall back to a
    fixed resolver when none remain
  - resolve through the system's `getaddrinfo` in the reqwest clients
    that need no bounded lookup
- **Why**: the reported network, which lists an IPv4 nameserver beside
  the zoned one, works under 0.26.4 with no code of ours; the other
  cases were found in review and are raised with the owner.
- **Cost**: 0.26.4's reader changes more than zone parsing. It keeps the
  zone-stripped `fe80::…` without its scope id, which macOS cannot route
  to (`No route to host`), and it does not check that any usable
  nameserver remains. On a network whose only nameserver is a zoned
  link-local address, `builder_tokio()` now succeeds, reqwest's Google
  fallback no longer runs, and the reqwest clients that used to resolve
  through Google DNS fail. It also applies the dynamic store's
  `ServerPort` to every nameserver, so a VPN's local DNS proxy on another
  port is now queried there, and it skips an unparseable nameserver
  instead of failing the whole configuration, so a list that is entirely
  unparseable builds a resolver with no nameservers rather than falling
  back.
- **Enforced at**: `cli/Cargo.toml` — `hickory-resolver = { version = "=0.26.4", features = [`
- **Pinned by**: none; CI's runners have no zoned nameserver.
