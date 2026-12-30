---
type: "plan"
id: "2026-12-30-PP-1084-macos-system-resolver"
title: "macOS HTTP Clients Resolve Hosts Through the System Resolver Implementation Plan"
date: "2026-12-30T02:41:20+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "ready"
work_item_id: "work-item:PP-1084"
parent: "work-item:PP-1084"
derived_from: ["codebase-research:2026-12-30-PP-1084-macos-system-resolver"]
tags: ["cli", "dns", "macos", "http", "reqwest", "clippy"]
revision: "dcb34e72029ad2375aabfea02dd19611d5228846"
repository: "accelerator"
last_updated: "2026-12-30T07:56:35+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# macOS HTTP Clients Resolve Hosts Through the System Resolver Implementation Plan

## Overview

Six reqwest clients in `cli/` move onto one shared host lookup policy. On macOS
the policy installs a resolver over Apple's `dns_sd` API; on every other target
the clients keep reqwest's hickory-dns resolver. A clippy guard keeps later
clients on the policy.

Documents this plan rests on:

| Document | Type |
|---|---|
| `meta/work/PP-1084-macos-http-clients-resolve-hosts-through-the-system-resolver.md` | work item, called "the work item" below |
| `meta/reviews/work/PP-1084-macos-http-clients-resolve-hosts-through-the-system-resolver-review-1.md` | work item review |
| `meta/research/codebase/2026-12-30-PP-1084-macos-system-resolver.md` | codebase research, called "the research" below |
| `meta/decisions/ADR-0069-crate-dependency-rules-for-the-hexagonal-cli-workspace.md` | architecture decision record |

"AC1" to "AC18" are the work item's acceptance criteria in the order it lists
them; the table under "Acceptance criteria" names each one.

## Decisions

### Already made

- 2026-12-29, the user: `dns_sd` on macOS and hickory elsewhere, behind one
  shared host lookup abstraction. This is not reopened.
- 2026-12-30 (UTC), the coordinator, on Q2: option A. CI gains no new macOS
  lint step. `mise run` on a Mac before merge lints the macOS-only code.
- 2026-12-30 07:14 (UTC), the user decided Q4, what happens when one address
  family stays silent: option A. Once one family has an address, wait 2 s for
  the other, then return what was found.
- 2026-12-30 07:15 (UTC), the user decided Q3, whether a hung system DNS daemon
  is an accepted risk: option A, accept it, with no separate thread. Starting a
  lookup, and reading the rest of a message that has begun, are synchronous
  calls on the runtime thread, which neither the lookup bound nor a drop can
  interrupt. Apple's library limits the first wait to 60 s
  (`dnssd_clientstub.c:143`) and the second not at all.
- 2026-12-30 07:17 (UTC), the user decided Q1, whether the page fetcher uses
  the new resolver: option A. It stays out of PP-1084 and gets a follow-up item,
  because its address check is a security boundary and needs its own review.

### Made in this plan

1. **The exported client is a newtype, not an alias.** `http_client::Client`
   and `http_client::blocking::Client` wrap reqwest's clients, implement
   `Deref` and `From`, and have no `Default`. Clippy cannot see a trait-method
   `default()` on an alias, and a source check would miss an inferred
   `Default::default()`. In a probe against reqwest 0.13.5 both
   `Client::default()` and `Client::from(Default::default())` failed to compile
   for the newtype. The cost is one `.map(Client::from)` per site.
2. **The builder comes from `Client::builder()` on that newtype.** Each site
   changes its import and gains the conversion; the rest of its chain stays.
   The trust-roots guard, which looks for the text `Client::builder()`, keeps
   seeing all six clients.
3. **The guard is a second clippy call over `--lib --bins`.** Neither lint can
   exempt test code, and that call compiles none. The two `--all-targets` calls
   (`lint:cli:check` and `lint:server:check`) switch the two lints off.
   Suppressions at the three test sites would be cheaper, but would then fail
   the criterion that a client inside `#[cfg(test)]` passes. The probe showed
   that `#[expect]` is still honoured with the lints switched off, and that
   changing clippy's arguments re-checks the workspace's own crates, not
   third-party ones. That re-check is the cost.
4. **The lookup bound is 8 s.** It must be clearly below the launcher's 10 s
   connect limit, which covers lookup, TCP and TLS together, or the two race and
   a lookup that ran out of time is reported as a slow connection. 8 s leaves 2
   s of margin, twice the 1 s lateness AC5 allows. The research suggested 5 s,
   hickory's per-query timeout, but the daemon may retry and change nameserver
   inside one lookup, so a shorter bound risks failing a slow network that works
   today.
5. **The grace period is 2 s.** The daemon first repeats an
   unanswered unicast query about 1 s after sending it (`uDNS.c:4801-4803`), so
   a 1 s grace would end just as the repeat is answered. One lost packet for
   the IPv4 query would then leave a Mac without IPv6 only addresses it cannot
   reach, where hickory waits and connects. 2 s covers one lost packet and
   still fits the launcher's 3 s help connection.
6. **The two runner checks are ordinary tests, in Phase 1.** They live with the
   test helpers they exercise, in `cli/http-test-support`, and run in
   `test:unit:cli` on the pull request's `macos-latest` leg. They need no FFI,
   because `/usr/bin/dns-sd` makes the lookup. Phase 3 does not start until
   they have passed there.
7. **The clients move, then the resolver is built, then it is switched on.**
   Phase 2 changes no behaviour, Phase 3 adds a resolver nothing installs, and
   Phase 4 switches the lookup in one place. The repository's first
   hand-declared FFI is then reviewed without a behaviour change beside it.
   Phase 3 leaves unused private code between merges, under one
   `expect(dead_code)` that stops compiling as soon as Phase 4 uses it.
8. **The socket stays blocking and is polled before each read.** Apple's
   published source handles a non-blocking socket only at the start of a
   message. If the rest of a message is late, `DNSServiceProcessResult` reports
   the daemon as gone (`dnssd_clientstub.c:1358-1379`).
9. **Phases 4 and 5 share one pull request.** Every push to `main` publishes a
   prerelease, and Phase 5 proves two failure modes of the switch Phase 4 makes.
   Phases 1, 2, 3 and 6 each have their own, and Phase 7 has none.
10. **Everything but the FFI compiles on every target.** Waiting, ordering,
    `localhost` and errors are then tested and linted on Linux, which narrows
    the gap Q2's answer leaves.

## Current State Analysis

- Six production sites build a client with `Client::builder()`, always
  followed by `.tls_certs_only(...)`:
  `cli/linear-client/src/transport.rs:109`,
  `cli/linear-client/src/upload.rs:72`, `cli/jira-client/src/transport.rs:80`,
  `cli/shortcut-client/src/transport.rs:130`,
  `cli/research-adapters/src/transport.rs:66` (async) and
  `cli/launcher/src/launch/outbound/resolve/fetcher.rs:269`. The page fetcher,
  `cli/research-adapters/src/page_transport.rs:54`, is the seventh and stays as
  it is. They share no construction code.
- `cli/clippy.toml` holds two settings and no bans. It governs two lanes:
  `lint:cli:check` (`tasks/lint/cli.py`) and `lint:server:check`
  (`tasks/lint/server.py`), both `--all-targets`.
- Clippy, pup and public-api run on Ubuntu only. `test:unit:cli` and
  `test:integration` run on both `ubuntu-latest` and `macos-latest`.
  `RUNNER_OS` and `CI` reach nextest tests.
- No workspace lint covers `unsafe`. nextest has no kill timeout, so a hung
  test hangs the lane.
- The release cross-build never runs on a pull request.

### Key Discoveries

- These facts were checked with throwaway probes during planning, on macOS 26.3:
  - The binding shown in Phase 3 answered a two-family `.local` name in 3 ms,
    `broadcasthost` in 3 ms, a nonexistent `.invalid` name in 2 ms, and a
    one-family `.local` name in 1.0 s, the grace period the probe used.
  - `AsyncFd::readable_mut` keeps the lookup's future `Send` with only
    `unsafe impl Send` on the query. `readable()` would need `Sync` as well.
  - Clippy's bans report renamed imports, builders held in a variable,
    `ClientBuilder::default()` and overrides set on a policy builder.
  - Clippy warns about a banned path a crate's reqwest lacks, such as
    `reqwest::blocking` in the visualiser's tests. `-D warnings` does not turn
    that into an error; `allow-invalid = true` silences it.
  - `dns-sd -lo -P` registers a name on this machine only.
  - `dns-sd -G` under the deny profile exits with
    `failed -65563 (Service Not Running)`.
  - `dns-sd -G` prints an absent family as an `Add` line that ends in
    `No Such Record`, with a zero address. It flushes each line, so killing it
    loses nothing.
  - A name reached through a CNAME gives only address answers and negatives,
    although `kDNSServiceFlagsReturnIntermediates` is documented as reporting
    each CNAME step. The client library drops them.
  - After `shutdown` on a waiting query's socket the wake-up comes, the first
    `DNSServiceProcessResult` returns -65563 and every later one -65541, and
    `poll` goes on reporting the socket.
  - A label over 63 characters or an empty label makes the start fail at once
    with -65540.
- For a single-label name the daemon tries every search domain before it
  reports "no such record" (`ClientRequests.c:523-535`), so a negative never
  arrives too early.

## Desired End State

- On macOS each of the six clients resolves through mDNSResponder; elsewhere
  nothing changes.
- A production reqwest client made without the policy fails `mise run check`.
- The bare `mise run` exits 0.

### Acceptance criteria

| | The work item's criterion | Phase |
|---|---|---|
| AC1 | a registered `.local` name is reached | 4 |
| AC2 | the lookup named matches `RUNNER_OS` | 4 |
| AC3 | hickory is used on Linux | 2, 4 |
| AC4 | a stalled lookup does not delay teardown | 4 (blocking), 5 (`HttpTransport`) |
| AC5 | the lookup bound is a connection failure | 3 |
| AC6 | absent names and families answer quickly | 3 |
| AC7 | supplied answers; the last case is a silent family | 3 |
| AC8 | a one-family `.local` name is reached | 4 |
| AC9 | behaviour with the daemon denied | 5 |
| AC10 | the lookup policy guard | 6 |
| AC11 | the trust-roots guard keeps its clients | 2, then every phase |
| AC12 | six builders come from the policy | 2 |
| AC13 | a Mac on a zoned-only network | 7, manual |
| AC14 | the page fetcher's tests are unchanged | every phase |
| AC15 | limits on the diff | every phase, checked in 7 |
| AC16 | both darwin triples link | 4 |
| AC17 | the Cargo comment and the changelog | 4 |
| AC18 | `mise run` exits 0 | 7 |

## What We're NOT Doing

- Moving the page fetcher to the new resolver. A follow-up item covers it.
- Guarding against a hung daemon.
- Adding a macOS lint step to CI.
- Handling zoned nameservers on Linux.
- Moving or merging `install_crypto_provider` or `bundled_trust_roots`.
- Changing any request timeout.
- Adding a third-party crate.

## Implementation Approach

Each phase is one agent's work and leaves `main` releasable. The order is: prove
the runner, move the clients, build the resolver, switch the lookup, prove the
hard cases, guard, close. Phase 6 needs only Phase 2, so it can go ahead if
Phase 3 waits.

"The pull request" means the one that carries the phase in question. AC13's
evidence goes on the one for Phases 4 and 5, whenever it is run, and the rest of
Phase 7's on the one for Phase 6. AC12, AC14 and AC15 are read against the
combined diff of all of them.

Rules for every phase:

- Red, green, refactor. Run each new test and see it fail for the stated reason
  before writing the code that passes it. Where a phase names a **red
  baseline**, make that edit, keep the failing output for the pull request, and
  undo it.
- No real network address, host name or resolver address goes in a file, a test
  name or a pull request. Use `fe80::1%en0` and `198.51.100.1`.
- Tests call `no_proxy()` unless a proxy is the subject, and any wait that
  could hang has its own limit.
- Each phase adds its tests to two new overrides in `cli/.config/nextest.toml`
  and leaves the existing ones alone. One covers every test that reaches the
  system's DNS daemon and ends it after 60 s
  (`slow-timeout = { period = "30s", terminate-after = 2 }`), as a backstop for
  a call that nothing in the process can interrupt. The other puts the tests
  that measure real time in the `real-time` group, with no retries.
- A phase ends with the bare `mise run` exiting 0 on a Mac, and with the pull
  request's CI green.

---

## Phase 1: Prove what the macOS runner allows

### Overview

Two facts decide how the later tests are written. Does `macos-latest` answer a
`.local` name registered on it? Does the profile that denies the daemon work
there? This phase answers both with tests of new test-support helpers. No
production code changes.

### Changes Required

#### 1. Helpers over the system's `dns-sd` tool

**Files**: `cli/http-test-support/src/system_dns.rs` (new, declared in `lib.rs`
under `#[cfg(target_os = "macos")]`),
`cli/http-test-support/tests/system_dns.rs` (new, macOS-only)

```rust
pub enum FamilyAnswer {
    Addresses(Vec<IpAddr>),
    NoSuchRecord,
    Silent,
}

pub enum SystemLookup {
    Heard { ipv4: FamilyAnswer, ipv6: FamilyAnswer },
    Refused(i32),
}

pub fn system_lookup(name: &str, wait: Duration) -> SystemLookup;

pub fn denied_the_daemon(program: &Path) -> Option<Command>;

pub struct RegisteredHost { /* name, registering children */ }

impl RegisteredHost {
    pub fn at(addresses: &[IpAddr]) -> Self;
    pub fn name(&self) -> &str;
}
```

- `system_lookup` runs `/usr/bin/dns-sd -G v4v6 <name>`, which never exits by
  itself, kills it after `wait`, and reads its output. An IPv6 address is
  printed with a `%<0>` suffix, and a failure as `failed -65563 (...)`. An
  `Add` line ending in `No Such Record` is a negative, not an address. `Silent`
  means that no line came for that family. It counts only when a control lookup
  of a `.invalid` name, over the same wait, was answered; otherwise
  `system_lookup` panics and prints what the control got.
- `RegisteredHost::at` starts one `/usr/bin/dns-sd -lo -P <service>
  _accelerator._tcp local 9 <name> <address>` per address and waits until
  a lookup returns every address, panicking after 10 s with the last lookup and
  what the registering `dns-sd` printed. A refused lookup is repeated only once
  its wait has passed. These lookups need no control, because silence here only
  means another try. Each child enters
  the `RegisteredHost` as soon as it starts, so that a panic while waiting still
  stops it: dropping a `Child` alone does not. The name and service carry the
  process ID and a counter, because nextest runs tests in parallel processes.
  `Drop` kills and reaps the children.
- `denied_the_daemon` returns a command that runs `program` through
  `sandbox-exec` under this profile:

  ```
  (version 1)
  (allow default)
  (deny network-outbound (literal "/private/var/run/mDNSResponder"))
  ```

  The path must be the `/private` one. A rule for `/var/run/mDNSResponder` is
  accepted and blocks nothing.
- `sandbox-exec` can fail inside another sandbox, such as an agent's. If a
  profile of `(allow default)` alone also fails, `denied_the_daemon` prints that
  reason and returns `None`, and the caller skips. When `CI` is set it panics
  instead. Phase 5 uses the same function.

The crate stays std-only, as its pup rule requires, and its public API is
already exempt from pinning.

#### 2. Tests, written first

- `a_name_registered_in_both_families_is_answered_in_both`
- `a_name_registered_with_an_ipv4_address_alone_is_met_with_silence_for_ipv6`:
  `Silent`, not `NoSuchRecord`
- `a_local_name_nobody_registered_is_met_with_silence` (3 s)
- `a_nonexistent_unicast_name_is_told_apart_from_silence`: a `.invalid` name
  gives `NoSuchRecord`
- `denying_the_daemons_socket_refuses_a_lookup`: `dns-sd -G v4v6 broadcasthost`
  gives `Refused(-65563)` with the profile and an address without it. The second
  half is the control that proves the first, and the hosts file answers it, so
  the test needs no network.
- `a_registration_that_fails_says_what_the_daemon_answered`: registering a name
  under the profile fails with the daemon's code from both the lookup and the
  registration
- `a_lookup_that_never_asked_is_not_mistaken_for_silence`: with the lookup and
  its control both suspended before they start `dns-sd`, the helper panics

### If a check fails on the runner

Do not change the runner's configuration or add retries. Record the job link.
Phase 2 is unaffected and can proceed.

| Failing check | Change to the plan before Phase 3 starts |
|---|---|
| The registered name is not answered | AC1 and AC8 cannot run in CI. Take the change to those criteria to the user. The proposal: keep both tests, run them on a developer's Mac before merge, and attach the output. |
| The unregistered name is answered, refused or reported absent | AC4 and AC5 need another silent name. Look one up with the FFI-free helper before writing them; if there is none, supply silent answers through the `Answers` trait for AC5, and take AC4 to the user. |
| The control lookup is not answered, so silence proves nothing | The run is no evidence either way. If it happens on both runs, find out from the printed control lookup whether the daemon stalls there or `.invalid` goes unanswered; if the latter, choose another control name before Phase 3. |
| The IPv4-only name gets a negative for IPv6 | AC8 needs another silent family, or cannot run in CI. Take it to the user as for AC1. |
| The denied lookup is not refused | AC9 cannot run in CI. Take it to the user as for AC1. |

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:cli --filter 'package(http-test-support)'` passes on
  a Mac
- [x] The same tests pass in the `test-unit` job on `macos-latest`, on two runs
  of the job
- [x] `mise run` exits 0

#### Manual Verification

- [x] The outcome of each check on `macos-latest` is written in the pull
  request description

---

## Phase 2: One policy crate supplies all six clients

### Overview

A new technical library, `cli/http-client`, hands out the builder and client
types. All six clients use it. hickory-dns still resolves everywhere, so
behaviour does not change.

### Changes Required

#### 1. The crate

**Files**: `cli/http-client/Cargo.toml`, `src/lib.rs`, `src/blocking.rs`

```rust
#[derive(Debug, Clone)]
pub struct Client(reqwest::Client);

impl Client {
    pub fn builder() -> reqwest::ClientBuilder {
        reqwest::ClientBuilder::new()
    }
}

impl From<reqwest::Client> for Client { /* … */ }
impl Deref for Client { type Target = reqwest::Client; /* … */ }
```

`blocking::Client` has the same shape, and its builder is
`crate::Client::builder().into()`, so there is one wiring for both kinds.
reqwest's conversion keeps the blocking default timeout.

Its tests need `rustls` and `webpki-root-certs` as dev-dependencies: without an
installed crypto provider no client builds.

Registration, all in this phase:

- [x] `cli/Cargo.toml` members, and `Cargo.lock` through `cargo metadata
  --manifest-path cli/Cargo.toml --format-version 1`
- [x] inherited manifest fields, `[lints] workspace = true`, and
  `role = "technical-library"`
- [x] a row in `_EXPECTED_DECLARATIONS`,
  `tests/unit/tasks/test_crate_dependencies.py`
- [x] a `cli/pup.ron` rule denying `^std::process` and `^hickory_resolver`, and
  `http_client` in the alternation at `cli/pup.ron:646`
- [x] `"^http_client(::|$)"` beside each of the nine `"^reqwest(::|$)"` denials
  in `cli/pup.ron`. Otherwise a crate forbidden a transport could name this one.
- [x] a violation and a compliant control in
  `tests/integration/pup/test_import_rule.py`, for the crate's own rule and for
  one of the nine
- [x] `_PINNED_CRATES` in `tasks/public_api.py`, with the snapshot made by
  `mise run public-api:update` and read before it is committed. Add the crate
  to the passage in `tasks/README.md` that lists pinned crates exposing a
  dependency's types: handing out reqwest's builder is its purpose, and reqwest
  is pinned exactly.
- [x] `cli/work-cli/tests/provider_isolation.rs`: `http-client` joins
  `PERMITTED_HTTP_CRATES`, and the scan also treats `http_client` as naming a
  transport, with a test that an unlisted crate naming it is reported

#### 2. The trust-roots guard, in the same commit as the first client

**File**: `tests/integration/deny/test_bundled_trust_roots.py`

Test first:

- `test_the_scan_finds_the_clients_it_guards` asserts the exact set of files:
  the six and `page_transport.rs`. "At least six" would hide a lost client.
- A new case shows a builder from `ClientBuilder::new()` without the roots is
  reported. The pattern gains that form.
- The scan excludes `cli/http-client/src`, by name and with the reason: the
  policy hands out a builder that its caller gives roots to. A test shows that
  only that directory is excluded.

Then, for each of the seven files in turn, remove `.tls_certs_only(...)`, see
the guard name that file, and restore it.

#### 3. The six clients

At each site the import changes and one conversion is added:

```rust
use http_client::blocking::Client;

let client = Client::builder()
    .tls_certs_only(bundled_trust_roots())
    // the site's own deadlines and redirect policy, unchanged
    .build()
    .map(Client::from)
    .map_err(/* unchanged */)?;
```

`cli/research-adapters/src/transport.rs` imports `http_client::Client`. Each of
the five crates gains `http-client = { path = "../http-client" }` and keeps
`reqwest`.

#### 4. The hickory test (AC3)

**File**: `cli/http-client/tests/hickory_lookup.rs`

`a_client_resolves_through_hickory` and
`a_blocking_client_resolves_through_hickory` each request a `.test` name of
their own under a `tracing` subscriber for the whole process, because a blocking
client works on a thread of its own. They assert an event with target
`hickory_net::xfer::dns_handle` that contains the name. The request itself may
fail. `localhost` and `.invalid` log nothing.

**Red baseline**: `no_hickory_dns()` in the policy.

### Success Criteria

#### Automated Verification

- [x] The three clients' `tests/transport.rs`, and `http_transport.rs`,
  `page_transport.rs` and `host_resolver.rs` in `cli/research-adapters/tests/`,
  pass with no edit
- [x] `mise run test:integration:deny` passes
- [x] `mise run test:integration:pup`, `mise run public-api:check` and
  `mise run deny:check` pass
- [x] `cli/Cargo.lock` gains one `[[package]]` entry, `http-client`
- [x] `mise run` exits 0

#### Manual Verification

- [x] The diff shows six builders from the policy, no changed timeout, and no
  change to `host_resolver.rs` or `page_transport.rs`
- [x] The snapshot shows only the two client types

---

## Phase 3: The system resolver, built but not installed

### Overview

`http-client` gains the `dns_sd` resolver and the tests that drive it directly.
No client uses it, so no behaviour changes. It starts after Phase 1's checks
have passed on `macos-latest`.

### Changes Required

#### 1. Module layout

```
cli/http-client/src/
├── lib.rs                      Client
├── blocking.rs
├── system_resolver.rs          the Resolve implementation, localhost, bounds
└── system_resolver/
    ├── answers.rs              gathering answers and LookupFailure, no FFI
    ├── daemon.rs               macOS only, and the only `unsafe`
    └── unsupported.rs          every other target: starting a lookup fails,
                                and its `Daemon` is an enum with no variants
```

`lib.rs` carries `#![deny(unsafe_code)]` and
`#![deny(clippy::undocumented_unsafe_blocks)]`. Only `mod daemon` has
`#[allow(unsafe_code)]`, so the compiler enforces "one module".

Nothing but tests uses the resolver yet, so its constructor is declared as:

```rust
#[cfg_attr(
    not(test),
    expect(dead_code, reason = "no client installs the resolver yet")
)]
pub const fn production() -> Self
```

One expectation on the whole module does not work: on macOS rustc reports it as
unfulfilled. On Linux nothing but tests constructs an `Answer`, so that enum has
an expectation of its own on every target but macOS.

Dependencies: workspace `tokio`, and `libc` under
`[target.'cfg(target_os = "macos")'.dependencies]`, and `tracing`.
Dev-dependencies add tokio's `test-util` feature, which brings no package. The
workspace's `tokio` requirement rises from `1` to the locked `1.53.3`, the first
1.53 release with `register_with_interest`. The comments on `tokio` and `libc`
in `cli/Cargo.toml` each speak of two consumers; correct both here.

#### 2. Gathering answers

```rust
pub enum Answer {
    Address(SocketAddr),
    Withdrawn(SocketAddr),
    NoAddress(Family),
    MorePromised(Family),
}

pub trait Answers {
    fn next_batch(
        &mut self,
    ) -> impl Future<Output = Result<Vec<Answer>, LookupFailure>> + Send;
}

pub async fn gather(
    mut answers: impl Answers + Send,
    patience: Patience,
) -> Result<Vec<SocketAddr>, LookupFailure> {
    let started = Instant::now();
    let mut found = Found::default();
    while !found.complete() || found.promised_at().is_some() {
        let give_up = patience.runs_out_at(started, &found);
        match timeout_at(give_up, answers.next_batch()).await {
            Ok(Ok(batch)) => {
                batch.into_iter().for_each(|answer| found.record(answer));
            }
            Ok(Err(failure)) if !found.has_address() => return Err(failure),
            Ok(Err(_)) | Err(_) => break,
        }
    }
    match (found.has_address(), found.complete()) {
        (true, _) => Ok(found.into_addresses()),
        (false, true) => Err(LookupFailure::NoAddress),
        (false, false) => Err(LookupFailure::Unanswered),
    }
}
```

- `Found` keeps the two families apart and returns IPv6 first. A family is
  answered once it has given an address or a negative.
- The daemon can report one address on two interfaces, and hyper-util divides
  `connect_timeout` by the number of addresses, so `into_addresses` returns each
  once. `Found` keeps every report until then: a withdrawal removes one report,
  and the address stays while another interface still offers it.
- A family whose last report is withdrawn counts as unanswered again. When
  neither family has an address left, the grace period no longer applies, and
  it starts afresh with the next address.
- A failure never discards an address already found: the lookup fails only when
  neither family has one. `Daemon` therefore hands over the answers it read
  before a failure first, and the failure on the next call.
- `Patience::runs_out_at` holds the whole of the grace rule. `Found` keeps the
  time since which it has had an address.
- An answer that came with `kDNSServiceFlagsMoreComing` is recorded at once and
  followed by `MorePromised`. An open promise keeps an otherwise complete lookup
  waiting for 100 ms at most, and the family's next answer closes it.
- `LookupFailure` has three variants: `NoAddress`, `Unanswered` and
  `Unavailable`. The last carries the cause as text: the daemon's code, the
  operating system error behind a failed registration, or "unsupported target".
  `daemon.rs`, `unsupported.rs` and the tests all construct it. A variant that
  one target alone constructed would be dead code on the others, and Linux would
  report that only in CI.
- `SystemResolver` emits one `tracing` debug event with the host name and the
  failure. None of the six clients prints the cause inside a reqwest error, so
  without it a denied daemon and an absent name look alike.
- `LookupFailure` implements `Display` and `Error` by hand and never wraps an
  `io::Error`. reqwest's `is_timeout()` is true for any `io::Error` of kind
  `TimedOut` in the chain, and tokio's `Elapsed` converts to one. The tracker
  clients would then report a timed-out request.
- Production patience is three named constants: `LOOKUP_BOUND`, 8 s,
  `SECOND_FAMILY_GRACE`, 2 s, and `PROMISE_LIMIT`, 100 ms (D27).

#### 3. The binding

The planning probe compiled and ran one query for both families. The binding
now asks for each family with a query of its own (D28). `read_answers` leaves a
failure in the inbox, behind the answers read before it, and `take_batch` is
asked before each wait, because a failed socket may never wake the task again.
Every `unsafe`
block, and the `unsafe impl`, gains a `// SAFETY:` comment, in the style of
`cli/launcher/src/launch/outbound/resolve/ownership/accounts.rs`.

```rust
struct Query {
    service: ServiceRef,
    inbox: *mut Inbox,
}

unsafe impl Send for Query {}

impl Drop for Query {
    fn drop(&mut self) {
        unsafe {
            DNSServiceRefDeallocate(self.service);
            drop(Box::from_raw(self.inbox));
        }
    }
}

pub struct Daemon([AsyncFd<Query>; 2]);

impl Daemon {
    pub fn ask(host: &CStr) -> Result<Self, LookupFailure> {
        Ok(Self([
            Self::ask_for(Family::Ipv6, host)?,
            Self::ask_for(Family::Ipv4, host)?,
        ]))
    }

    fn poll_next_batch(
        &mut self,
        context: &mut Context<'_>,
    ) -> Poll<Result<Vec<Answer>, LookupFailure>> {
        loop {
            if let Some(batch) = self.take_batch() {
                return Poll::Ready(batch);
            }
            let mut asleep = true;
            for query in &mut self.0 {
                if let Poll::Ready(ready) = query.poll_read_ready_mut(context) {
                    let mut ready = ready
                        .map_err(|error| LookupFailure::unavailable(&error))?;
                    ready.get_inner_mut().read_answers();
                    ready.clear_ready();
                    asleep = false;
                }
            }
            if asleep {
                return Poll::Pending;
            }
        }
    }
}
```

What each part must get right:

| Trap | What the code does |
|---|---|
| Every safe `AsyncFd` constructor is deprecated in tokio 1.53.3, and warnings are denied | `register_with_interest`. Its contract, that the descriptor stays open while registered, holds because `Query` owns the service. |
| `AsyncFd` must go before the service closes the socket | `AsyncFd` owns the `Query`: it deregisters first and drops its owner second. |
| A false wake-up would block the runtime thread in `recv` | `read_answers` calls `poll` with a zero timeout before every `DNSServiceProcessResult`, and repeats the `poll` on `EINTR`. The socket stays blocking (decision 8). |
| A daemon that goes away reports `POLLHUP`, perhaps without `POLLIN`, on every `poll`, while the wake-up for it comes once | Any reported event means "read", so the lookup fails at once and not at the bound. |
| The drain must end, or it spins the runtime thread where neither the bound nor a drop can stop it | `read_answers` stops when `poll` reports no event, when `poll` fails, or at the first error from `DNSServiceProcessResult`. It records either error in the inbox and never reads that service again: Apple's library sleeps 1 s per call after 1,000 such reads. |
| A failed start leaves no service to deallocate | `Query::start` builds a `Query` only on success, and frees the inbox itself on failure. |
| Readiness is edge-triggered | `read_answers` drains the socket before `clear_ready`. Without `clear_ready` the loop never waits again. |
| The header leaves every other parameter undefined beside an error | "No such record" is an error too, so the callback reads only the code. The query's own family says which one is absent. |
| The future must be `Send` | `poll_read_ready_mut`, not `readable`. `Query` is sound to send because its callback runs only inside `DNSServiceProcessResult`, which needs `&mut Query`. |
| `AsyncFd` needs a running reactor | `Daemon::ask` is called inside the future `resolve` returns, never in `resolve` itself. |
| No panic may unwind into C | The callback only copies values into the inbox: no indexing, no `unwrap`, no formatting. It is `extern "C"`, so a panic that slipped through would abort rather than unwind. |
| Absent names are never reported by default | The lookup starts with `kDNSServiceFlagsReturnIntermediates`, and each query names its family. |
| `kDNSServiceFlagsMoreComing` clearing does not mean the lookup is complete | The callback passes the flag on as `MorePromised`, and `gather` waits for what was promised, so a family's later addresses are not cut off. It waits for 100 ms at most: the library drops CNAME steps, so what the flag promised may never arrive. `gather` decides completeness by family. |
| The callback's address can be null | A null address, one of another family, or any error but "no such record", is a failure. The callback stores which, and `take_batch` turns it into text. A lookup that a system policy denies does not come here: the published library drops that answer, so it ends at the bound. |
| The callback's address is valid only during the call | It is copied by family with `read_unaligned`, keeping `sin6_scope_id`. |

Starting a query is synchronous, 1 ms to 4 ms in probes, and a lookup starts
two.

#### 4. Tests, in the order to write them

The answer rules, in `answers.rs`, on every target, with a scripted `Answers`
and paused time:

1. `both_families_are_returned_ipv6_first`, with IPv4 arriving first
2. `the_second_family_is_waited_for_after_the_first_batch_ends`
3. `a_family_without_addresses_completes_the_lookup_at_once`
4. `two_families_without_addresses_fail_before_the_bound`
5. `a_silent_daemon_fails_the_lookup_at_the_bound`
6. `a_silent_second_family_is_given_up_on_after_the_grace_period`, and
   `a_later_address_does_not_extend_the_grace_period`
7. `the_grace_period_never_outlasts_the_bound`
8. `a_link_local_address_keeps_its_scope_id`
9. `a_withdrawn_address_is_not_returned`, and its family is waited for again;
   `the_grace_period_starts_afresh_once_the_only_address_is_withdrawn`
10. `an_address_withdrawn_on_one_interface_is_kept_for_another`
11. `an_address_reported_twice_is_returned_once`
12. `a_daemon_error_fails_the_lookup`
13. `a_daemon_error_keeps_an_address_already_found`

Four more cover a promise of more: `a_promised_address_is_waited_for`,
`a_promise_that_is_not_kept_is_soon_given_up_on`,
`an_old_promise_does_not_delay_a_late_second_family` and
`an_address_that_promised_more_is_kept_at_the_bound`.

The resolver, in `system_resolver.rs`, on every target:

14. `localhost_and_names_under_it_are_loopback_without_the_daemon`:
    `localhost`, `LOCALHOST`, `localhost.` and `foo.localhost`, but not
    `notlocalhost` or `localhost.example`
15. `a_name_the_daemon_cannot_carry_is_refused`: an interior NUL
16. `the_lookup_bound_is_clearly_below_the_launchers_connect_timeout` and
    `the_grace_period_outlasts_a_repeat_but_not_a_connection_for_help`
17. `the_failure_is_not_an_io_timeout`: walks the error's source chain
18. `a_failed_lookup_is_logged_with_its_cause`: a thread-local subscriber

The binding, in `daemon.rs`, macOS only. Tests 19 to 21 measure from another
thread, so that a hang fails the test. They allow 5 s. That tolerates a busy
runner, and stays clearly below 8 s, when a lookup gives up anyway: noticing a
lost daemon only then would be no use.

19. `a_false_wake_up_does_not_block`: start a query for an unregistered `.local`
    name and call `read_answers` directly, with nothing to read. It returns
    within 5 s. Red without the `poll`.
20. `a_daemon_that_goes_away_fails_the_lookup_at_once`: call `libc::shutdown` on
    a waiting query's descriptor. `gather` fails within 5 s, with a bound far
    longer. Red without the stop at the first read error.
21. `answers_read_before_a_failure_are_delivered_first`, by putting both in the
    inbox. The failure follows without another wake-up.
22. `the_callback_translates_each_kind_of_answer`: call it directly with an
    inbox and a constructed `sockaddr`. The cases are an IPv4 address, a
    link-local IPv6 address with a scope id, an address without the add flag,
    and a promise of more. Two more cover errors:
    `an_absent_record_is_of_the_family_asked_for_whatever_comes_with_it`, which
    passes an unreadable address, and `the_callback_records_what_went_wrong`.

Three more pin what the binding must not lose:
`a_lookup_waits_again_once_it_has_read_everything`, red without `clear_ready`;
`dropping_a_query_closes_its_socket`, red without `DNSServiceRefDeallocate`; and
`a_name_the_daemon_refuses_fails_at_the_start`.

The resolver against the real daemon, inside the crate because it is private,
macOS only:

23. `an_unanswered_name_is_a_connection_failure_at_the_bound` (AC5): a real
    client over the resolver with a short bound. It fails no earlier than the
    bound and at most 1 s after it. `is_connect()` is true and `is_timeout()`
    false. Red with `io::ErrorKind::TimedOut`.
24. `an_absent_name_is_reported_within_two_seconds` (AC6): a nonexistent
    `.invalid` name fails with `NoAddress`.
25. `an_absent_family_is_reported_within_one_second` (AC6): `broadcasthost`
    answers. The limit is below the grace period, which would otherwise hide a
    lost negative. 24 and 25 use the production patience, and each is red
    without `kDNSServiceFlagsReturnIntermediates`.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:cli --filter 'package(http-client)'` passes on a Mac
- [ ] The same tests pass in CI on both runners
- [ ] `check-cli` passes on Ubuntu, which alone lints the Linux build
- [x] `mise run public-api:check` passes with the snapshot unchanged
- [x] `grep -rn 'unsafe' cli/http-client/src` finds code in `daemon.rs` only,
  and the lint attributes in `lib.rs` and `system_resolver.rs`
- [x] `mise run` exits 0

#### Manual Verification

- [ ] Each red baseline's failing output is attached to the pull request
- [x] Every `// SAFETY:` comment is read against tokio's contract and Apple's
  `dns_sd.h`

---

## Phase 4: macOS clients use the system resolver

### Overview

The policy gains `HostLookup` and installs Phase 3's resolver on macOS. This
phase changes behaviour for all six clients at once.

### Changes Required

#### 1. The policy

```rust
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum HostLookup {
    SystemResolver,
    HickoryDns,
}

impl HostLookup {
    pub const fn for_this_target() -> Self {
        if cfg!(target_os = "macos") {
            Self::SystemResolver
        } else {
            Self::HickoryDns
        }
    }

    fn installed_on(self, builder: ClientBuilder) -> ClientBuilder {
        match self {
            Self::SystemResolver => {
                builder.dns_resolver(Arc::new(SystemResolver::production()))
            }
            Self::HickoryDns => builder,
        }
    }
}
```

`Client::builder()` is the only caller of `installed_on`, and makes no choice of
its own:

```rust
HostLookup::for_this_target().installed_on(reqwest::ClientBuilder::new())
```

The macOS resolver is not public. With a wrong predicate on Linux every lookup
fails loudly through `unsupported.rs`; it does not fall back to hickory.

The `expect(dead_code)` on `SystemResolver::production` now fails to compile and
is removed. The one on `Answer` stays, for the targets where nothing constructs
one. Check the `check-cli` job.

#### 2. Tests, in the order to write them

In `cli/http-client/tests/`, through real clients:

1. `the_lookup_matches_the_ci_runner` (AC2), every target. The expectation
   comes from `RUNNER_OS`. With neither `RUNNER_OS` nor `CI` set it skips and
   says why. With `CI` set and `RUNNER_OS` missing or unknown, it fails.
   Red with the predicate inverted and `RUNNER_OS=macOS` set, since a
   developer's Mac would otherwise skip it.
2. `a_registered_local_name_is_reached` (AC1), macOS, blocking and async, with
   `RegisteredHost` on `127.0.0.1` and `::1` and a `MockHTTPServer`. Build the
   URL from the registered name and `address().port()`. Red on Phase 2's
   policy.
3. `an_ipv4_only_local_name_is_reached_after_the_grace_period` (AC8), macOS: the
   request arrives no earlier than 2 s and at most 3 s after it is sent. The
   constant is private, so the test states the 2 s itself.
4. `dropping_a_blocking_client_abandons_its_lookup` (AC4, first half), macOS:
   a 500 ms deadline, an unregistered `.local` name, a timeout no earlier than
   500 ms, and a drop within 1 s. **Red baseline**: `no_hickory_dns()` in
   place of the resolver, where the drop takes about 5 s.

Phase 2's two hickory tests become `#[cfg(not(target_os = "macos"))]`. Repeat
their red baseline there.

#### 3. Documentation

- `cli/Cargo.toml:77-82`: hickory-dns is kept for musl, where `getaddrinfo`
  does not resolve in a static build. On macOS the `dns_sd` resolver replaces
  it per client, because hickory loses a link-local nameserver's zone and does
  not follow split DNS.
- `cli/research-adapters/src/transport.rs:43-44`: the comment on `HttpTransport`
  says the client's resolver is bound to one runtime. That is now true of
  hickory only.
- `CHANGELOG.md`, `[Unreleased]`, `### Breaking`: macOS resolves through the
  system resolver, so a Jira site or release mirror configured with a partial
  host name of several labels needs its full name. Names under `.local` now
  follow macOS's own rules, which look on the local network first, so a site
  that an ordinary nameserver serves under `.local` can be slower to reach or
  fail. hickory asks the nameserver for such names today.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:cli --filter 'package(http-client)'` passes on a Mac,
  and in CI on both runners
- [ ] `mise run public-api:check` passes; the snapshot adds `HostLookup` alone
- [ ] `mise run test:integration:deny` passes
- [ ] `check-cli` passes on Ubuntu, the only place the Linux `dead_code` rule
  shows
- [ ] `mise run build:cli:cross-compile` links for `aarch64-apple-darwin` and
  `x86_64-apple-darwin` (AC16); its output is attached to the pull request
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] Each red baseline's failing output is attached to the pull request
- [ ] The `http-test-support` and `http-client` tests have passed once on a
  `macos-15-intel` runner, from a temporary branch that is not merged. The
  probes and `macos-latest` cover macOS 26 on arm64 only, and AC16 proves that
  the Intel build links, not that it runs. A failure that the older system
  explains is recorded and taken to the user.

---

## Phase 5: Prove teardown and a denied daemon

### Overview

Two criteria need more machinery than a client in a test: the scholarly
transport's own runtime, and a process without the daemon. Any production change
here is a fix that a failing test asks for.

### Changes Required

#### 1. `HttpTransport` teardown (AC4, second half)

**File**: `cli/research-adapters/tests/lookup_teardown.rs` (new, macOS only)

`dropping_the_transport_abandons_its_lookup`: a 500 ms budget and an endpoint at
an unregistered `.local` name. `send` returns `Response::TimedOut` no earlier
than 500 ms, and dropping the transport takes less than 1 s. `HttpTransport`
offers no `no_proxy()`, so the test clears the proxy variables first and is the
only one in its binary. Edition 2021 lets it call `std::env::remove_var` without
the `unsafe` block `page_transport_proxy.rs` has, which AC15 would forbid here.
**Red baseline**: `no_hickory_dns()` in the policy.

#### 2. The denied daemon (AC9)

**File**: `cli/http-client/tests/denied_daemon.rs` (new, macOS only, one test
per binary)

The outer test runs its own binary again through Phase 1's `denied_the_daemon`
with `--exact <name> --nocapture` and an environment flag, as
`cli/config-adapters/tests/runner.rs:728` does. It limits the wait to
20 s, below nextest's own limit, and reports the child's output on failure. It
starts the child in its own process group and kills the group at the limit with
`rustix`, which needs no `unsafe`, so that no `dns-sd` is left behind.

Inside the sandbox, in order:

1. `system_lookup("example.com")` is `Refused(-65563)`, so the profile works.
2. A hickory lookup of `example.com` succeeds, so the network works. Use
   `hickory-resolver` as a dev-dependency; it is already locked.
3. Blocking and async clients reach a loopback listener at `localhost` and at
   `foo.localhost`, each within 1 s.
4. A request to `example.com` fails with `is_connect()` within 1 s.

`example.com` is a real lookup, so the test needs the network. Record that in
`tasks/README.md` under "System prerequisites", with `sandbox-exec`,
`/usr/bin/dns-sd` and when these tests skip.

**Red baseline**: remove the `localhost` rule. Step 3 fails.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:cli --filter 'binary(lookup_teardown) +
  binary(denied_daemon)'` passes on a Mac and on `macos-latest`
- [ ] `mise run` exits 0

#### Manual Verification

- [ ] Both red baselines' output is attached to the pull request

---

## Phase 6: A guard keeps new clients on the policy

### Overview

Clippy rejects a production reqwest client made without the policy.

### Changes Required

#### 1. The bans

**File**: `cli/clippy.toml`

- `disallowed-types`: `Client` and `ClientBuilder` in `reqwest` and
  `reqwest::blocking`.
- `disallowed-methods`, in both: `Client::builder`, `Client::new`,
  `ClientBuilder::new`, the free `get`, and `ClientBuilder`'s `dns_resolver`,
  `resolve`, `resolve_to_addrs`, `hickory_dns` and `no_hickory_dns`.
- Each entry gives a `reason` naming `http_client`. Every
  `reqwest::blocking` entry, and both `hickory_dns` ones, set
  `allow-invalid = true`, because the visualiser's own reqwest has neither
  feature. That setting also hides a misspelt path, so the fixtures below
  exercise every entry.

#### 2. The lane

**Files**: `tasks/lint/http_clients.py` (new), `tasks/lint/cli.py`,
`tasks/lint/server.py`, `tasks/lint/__init__.py` (the import and `__all__`),
`tasks/__init__.py`, `mise.toml`, `tasks/README.md`

`lint:http-clients:check` runs through `run_cargo`, holding the frontend lock
and depending on `deps:install:rust-components` and `build:frontend:stub`:

```
cargo clippy --workspace --lib --bins --all-features --keep-going --locked
    -- -D warnings
```

`--keep-going` makes one run report every offending crate.

It joins `cli:check` and `lint:check`, so CI's existing `check-cli` job runs it.
The checks in `tasks/lint/cli.py` and `tasks/lint/server.py` add
`-A clippy::disallowed_methods -A clippy::disallowed_types` after `-D warnings`.
The two `fix` tasks pass the same `-A` flags: the workspace denies warnings, so
a ban reported in test code would stop clippy fixing that crate.

It is a separate task because the tests of `lint:cli:check` allow it one cargo
call. Tests to change first:

- `tests/unit/tasks/test_lint.py`: the argument lists of both existing checks
  and both fixes, and a class for the new one, including that it never passes
  `--all-targets` or `-A`
- `tests/support/stub_gated_tasks.py`, and
  `_FAILING_COMMAND_FAILS_THE_TASK` in
  `test_stub_gated_tasks_hold_the_exchange_lock.py`
- `_CLI_CHECK_GATES` in `tests/unit/tasks/test_mise.py`, whose comment calls
  every entry a Python guard

Statements that become untrue: "one workspace-wide pass" in `tasks/README.md`
and in the `lint:cli:check` description in `mise.toml`. Say there and for
`lint:server:check` that the client bans are enforced by
`lint:http-clients:check`, over `--lib --bins` because clippy cannot exempt
tests.

#### 3. The page fetcher's exemption

**File**: `cli/research-adapters/src/page_transport.rs`

Drop `use reqwest::Client;`, write `reqwest::Client::builder()` in the
statement, and put this on that `let` alone:

```rust
#[expect(
    clippy::disallowed_methods,
    clippy::disallowed_types,
    reason = "this client may reach only the addresses admission vetted"
)]
let client = reqwest::Client::builder()
```

The text still matches the trust-roots scan. A second builder in the file is
still rejected. The policy crate suppresses both lints for itself with one
attribute at the top of `cli/http-client/src/lib.rs`, away from the lines a
rollback of Phase 4 would change.

#### 4. Fixtures

**File**: `tests/integration/deny/test_http_client_guard.py` (new). The lane
`test:integration:deny` gains a dependency on `deps:install:rust-components`.
The lane now compiles, so correct what says otherwise: the `test-integration`
cache comment in `.github/workflows/main.yml`, the lane's description in
`mise.toml` and in its task, and its reason in `_LANES_NEEDING_NO_DEV_BUILD`
(`tests/unit/tasks/test_mise.py`).

Each case writes a small workspace into a temporary directory, with the real
`cli/clippy.toml` and `cli/Cargo.lock` copied in, the real `cli/http-client` as
a path dependency and the real reqwest. `cargo metadata --offline` first fits
the copied lockfile to the fixture, since the lane's own `--locked` would refuse
it; then the lane's clippy arguments run with `--offline`. Cases share a target
directory; a first build took 5 s on a developer's Mac. Take the arguments from
`tasks/lint/http_clients.py`, so the fixture cannot drift from the lane.

A rejected case asserts the lint and the banned path that clippy reports with
`--message-format=json`, not only a failure. Both lints fire on
`Client::builder()`, so a misspelt method ban would otherwise hide behind the
type ban.

Rejected, async and blocking:

- `Client::builder()`, `ClientBuilder::new()`, `ClientBuilder::default()`,
  `Client::new()`, `Client::default()` and `get`
- each of the five overrides, on a builder from the policy
- a builder held in a variable, and a renamed import
- `default()` on `http_client::Client`, and `Client::from(Default::default())`:
  assert the compiler's own error codes, E0599 and E0283
- a second builder beside an exempted one in `page_transport.rs`
- a `page_transport.rs` in another crate
- a client beside a `#[cfg(test)]` item

Accepted: a policy client, one held in a variable, one through a renamed import,
and a raw client inside a `#[cfg(test)]` item.

Two more tests:

- `test_only_the_page_fetcher_suppresses_the_guard` scans every `src/` tree and
  member manifest in `cli/` for `disallowed_methods`, `disallowed_types` and the
  groups that hold them, `clippy::style` and `clippy::all`. Outside
  `http-client` it finds `page_transport.rs` alone, and there only inside
  `#[expect]`.
- `test_every_ban_has_a_rejected_fixture` compares the paths in
  `cli/clippy.toml` with those clippy reported across the fixtures.

#### 5. Evidence

In a throwaway jj workspace under the scratch directory, not in the repository:

1. Create it at the parent of Phase 2's first commit, copy in the new
   `cli/clippy.toml`, and run the lane's command. It must name each of the six
   files.
2. Create it at this phase's head. For each of the six files, put
   `reqwest::Client::builder()` or `reqwest::blocking::Client::builder()` back,
   run the command, check that it names that file, and restore it.
3. Attach both outputs, and the output of the suppression search, to the pull
   request. Remove absolute paths. Run `jj abandon` on each workspace's
   working-copy commit, then `jj workspace forget`, so no stray commit is left.

### Success Criteria

#### Automated Verification

- [ ] `mise run lint:http-clients:check` exits 0
- [ ] `mise run test:integration:deny` passes on both runners
- [ ] `mise run test:unit:tasks` passes
- [ ] `cli/research-adapters/tests/page_transport.rs` and `host_resolver.rs`
  pass with no edit
- [ ] `mise run check` and `mise run` exit 0

#### Manual Verification

- [ ] The pre-change output names six files, and each of the six reversions
  names its own
- [ ] The time `check-cli` gains is in the pull request description

---

## Phase 7: Zoned-only network and closing checks

### Overview

This phase changes no code. The user runs the one criterion no runner can
(AC13), and the work item is checked as a whole. The run needs nothing later
than Phase 5, so it can take place from that branch as soon as a network is at
hand.

### Steps for the agent

1. Read the finished diff against AC12, AC14 and AC15.
2. Confirm that the follow-up item for the page fetcher exists. It is raised
   apart from this plan.
3. Run the bare `mise run` on a Mac and attach its closing output (AC18) to the
   pull request for Phase 6.

### Steps for the user: a Mac on a zoned-only network (AC13)

You need a Mac, or a macOS virtual machine, on a network that offers only a
zoned link-local IPv6 nameserver; two checkouts, this change and its base
commit; and a project configured for Linear, with working credentials and one
issue that is not in its `meta/work/`. Disconnect any VPN.

**Before joining that network**, build both checkouts and allow their local
launchers:

```bash
CHANGED=/path/to/this-change
BASE=/path/to/base-commit
for checkout in "$CHANGED" "$BASE"; do
  (cd "$checkout/cli" && cargo build -p accelerator -p accelerator-work)
  touch "$checkout/.accelerator-dev-launcher"
done
```

**On that network**, in the same terminal, run the steps below. None prints a
real address.

1. Check that the network qualifies. Both counts must be equal and above zero:

   ```bash
   echo 'show State:/Network/Global/DNS' | scutil | awk '
     /ServerAddresses :/ { in_list = 1; next }
     in_list && /}/ { in_list = 0 }
     in_list { total++; if ($3 ~ /^[Ff][Ee]80:.*%/) zoned++ }
     END { print "nameservers=" total+0, "zoned link-local=" zoned+0 }'
   ```

2. Check that macOS itself resolves. The count must be above zero:

   ```bash
   dscacheutil -q host -a name example.com | grep -c 'address:'
   ```

   Zero means the network has no working DNS, and the test proves nothing.

3. Print the resolver list with every address replaced. Search domains and VPN
   names are left out:

   ```bash
   scutil --dns | awk '
     /^resolver #/ { print; next }
     /nameserver\[/ {
       zoned = ($3 ~ /^[Ff][Ee]80:.*%/)
       print "  " $1 " : " (zoned ? "fe80::1%en0" : "198.51.100.1")
     }'
   ```

4. Run both builds from the Linear project, with `ISSUE` set to the issue that
   is not in `meta/work/`:

   ```bash
   cd /path/to/linear-project
   ISSUE=PP-0000
   redact() {
     sed -E \
       -e 's/([0-9]{1,3}\.){3}[0-9]{1,3}/<address>/g' \
       -e 's/[0-9A-Fa-f]{0,4}(:[0-9A-Fa-f]{0,4}){2,7}(%[A-Za-z0-9]+)?/<address>/g'
   }
   preview() {
     output=$(mktemp)
     ACCELERATOR_ALLOW_UNVERIFIED_LAUNCHER=1 \
     ACCELERATOR_LAUNCHER_BIN="$1/cli/target/debug/accelerator" \
     ACCELERATOR_WORK_BIN="$1/cli/target/debug/accelerator-work" \
       "$1/bin/accelerator" work sync --preview >"$output" 2>&1
     echo "exit=$?"
     redact <"$output"
     echo "lines naming the issue: $(grep -c "$ISSUE" "$output")"
     rm -f "$output"
   }
   echo 'this change:'; preview "$CHANGED"
   echo 'base commit:'; preview "$BASE"
   ```

   This change must print `exit=0` and name the issue. The base commit
   must print a non-zero exit and a connection error. If both succeed, another
   nameserver is present: repeat step 1.

5. Read the output of steps 1 to 4. The preview lists issue titles, so remove
   any that should not be public. Then attach it to the pull request.
6. Remove the markers:

   ```bash
   rm "$CHANGED/.accelerator-dev-launcher" "$BASE/.accelerator-dev-launcher"
   ```

The redaction and the step 3 filter were tested on made-up input only. This
criterion is not waived: the work item stays open until it has been run. The
user owns it.

### Success Criteria

#### Automated Verification

- [ ] The bare `mise run` exits 0

#### Manual Verification

- [ ] The user's run of steps 1 to 5 is attached to the pull request
- [ ] AC12, AC14 and AC15 are confirmed against the diff
- [ ] The follow-up item for the page fetcher exists

---

## Testing Strategy

- **Rules without the daemon**: the answer and `localhost` tests, on every
  target, with paused time.
- **The real daemon**: names registered on the machine through `dns-sd`,
  loopback listeners only. A wildcard listener can raise the macOS firewall
  prompt.
- **The real absence of the daemon**: a process under `sandbox-exec`. A hung
  daemon cannot be simulated.
- **The guards**: real clippy and real reqwest against fixtures.

If a macOS test hangs, look first for a missing address family in a registered
name, then for a read without the `poll`.

## Performance Considerations

- A lookup starts with two exchanges of 1 ms to 4 ms with the daemon, which has
  its own cache.
- A host with one silent address family costs 2 s per new connection.
- The guard re-checks the workspace's own crates once more in `check-cli` and
  in a local `mise run check`. Alternating between the two calls repeats that
  each time.

## Migration Notes

There is no data to migrate. Reverting Phases 5 and 4 together returns macOS to
hickory-dns for all six clients without touching a call site. Phase 5's tests
require the system resolver, so Phase 4 cannot be reverted alone. Phases 2, 3
and 6 can stay, once Phase 3's `expect(dead_code)` is back, which the revert
does. The change should land before the
stable 1.24.0, as the work item records.

## References

- Work item: `meta/work/PP-1084-macos-http-clients-resolve-hosts-through-the-system-resolver.md`
- Codebase research: `meta/research/codebase/2026-12-30-PP-1084-macos-system-resolver.md`
- Architecture decision record:
  `meta/decisions/ADR-0069-crate-dependency-rules-for-the-hexagonal-cli-workspace.md`
- Library crate checklist: `tasks/README.md`, "Registering a library crate"
- Local builds: `CONTRIBUTING.md`, "Local development"
- [mDNSResponder-2881.120.11](https://github.com/apple-oss-distributions/mDNSResponder/tree/mDNSResponder-2881.120.11):
  `mDNSShared/dnssd_clientstub.c` and `mDNSShared/ClientRequests.c`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Observe the system's lookup by reading `dns-sd` output

- **Decided in**: plan
- **Status**: active
- **Alternatives**: call `dns_sd` through FFI in the test helpers
- **Why**: the runner is proved before any FFI is written, and the helper
  stays independent of the resolver it later checks.
- **Cost**: the helper depends on the format of a tool's printed output.
- **Enforced at**: `cli/http-test-support/src/system_dns.rs` — `const DNS_SD: &str = "/usr/bin/dns-sd";`
- **Pinned by**: `cli/http-test-support/tests/system_dns.rs::a_nonexistent_unicast_name_is_told_apart_from_silence`

### D2: Panic on `dns-sd` output the helper cannot read

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: ignore such a line, which leaves the family `Silent`
- **Why**: the tests assert silence, so a line skipped because its format
  changed would make them pass for the wrong reason.
- **Cost**: a new kind of answer line fails every test that meets it.
- **Enforced at**: `cli/http-test-support/src/system_dns.rs` — `panic!("unrecognised dns-sd answer: {line}");`
- **Pinned by**: `cli/http-test-support/src/system_dns.rs::an_answer_it_cannot_read_is_not_mistaken_for_silence`

### D3: nextest ends a daemon test after 60 s

- **Decided in**: plan
- **Status**: active
- **Alternatives**: rely on each test's own limits
- **Why**: a call into the daemon can block where the process cannot
  interrupt it, and nextest has no kill timeout by default.
- **Cost**: a very slow machine could end a test that would have passed.
- **Enforced at**: `cli/.config/nextest.toml` — `slow-timeout = { period = "30s", terminate-after = 2 }`
- **Pinned by**: none; a test of it would have to hang

### D4: Wait for a registration with lookups that double in length

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: one lookup of the full 10 s; many lookups of one length
- **Why**: a lookup lasts as long as it is told to, so a short first one keeps
  a registration near 250 ms, and longer ones allow for a busy machine.
- **Cost**: a slow registration can wait up to twice as long as it needed.
- **Enforced at**: `cli/http-test-support/src/system_dns.rs` — `wait = (wait * 2).min(remaining);`
- **Pinned by**: none; the tests only show that a registered name is answered

### D5: Without a working sandbox, skip on a developer's machine and fail in CI

- **Decided in**: plan
- **Status**: active
- **Alternatives**: always fail; always skip
- **Why**: `sandbox-exec` cannot run inside another sandbox, such as an
  agent's, but a skip in CI would leave the denied daemon unproved unseen.
- **Cost**: a local run can pass without having tested the denied daemon.
- **Enforced at**: `cli/http-test-support/src/system_dns.rs` — `if let Err(reason) = sandboxing_works() {`
- **Pinned by**: `cli/http-test-support/tests/system_dns.rs::a_machine_that_cannot_sandbox_skips_locally_and_fails_in_ci`

### D6: Count silence only when a control lookup was answered

- **Decided in**: review of the pull request
- **Status**: active
- **Alternatives**: require the `...STARTING...` banner, which `dns-sd` does not
  flush into a pipe until an answer arrives; trust empty output
- **Why**: a `dns-sd` that never asked the daemon prints nothing, exactly like
  one that nobody answered, so a stalled machine passed the silence tests.
- **Cost**: each `system_lookup` starts a second `dns-sd`, and a silence test
  fails if `.invalid` is not answered. A stall of the one lookup while its
  control is answered still reads as silence.
- **Enforced at**: `cli/http-test-support/src/system_dns.rs` — `if answer.has_silence() {`
- **Pinned by**: `cli/http-test-support/src/system_dns.rs::a_lookup_that_never_asked_is_not_mistaken_for_silence`

### D7: Repeat a refused registration lookup after its wait, not at once

- **Decided in**: review of the pull request
- **Status**: active
- **Alternatives**: panic on the first refusal; repeat without a pause, which
  starts `dns-sd` back to back for 10 s
- **Why**: a daemon that is restarting refuses for a moment, and the pause keeps
  the doubling of D4 for lookups that end early.
- **Cost**: a daemon that always refuses is reported only after 10 s.
- **Enforced at**: `cli/http-test-support/src/system_dns.rs` — `thread::sleep(wait.saturating_sub(started.elapsed()));`
- **Pinned by**: `cli/http-test-support/src/system_dns.rs::a_refused_lookup_is_not_repeated_until_its_wait_has_passed`

### D8: Wrap reqwest's client in a type of its own

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a type alias, with a source check for `default()`
- **Why**: reqwest's `Default` would skip the shared builder, and neither
  clippy nor a source check sees an inferred `Default::default()` on an alias.
- **Cost**: each caller converts what it built with `.map(Client::from)`, which
  accepts a client that did not come from the shared builder.
- **Enforced at**: `cli/http-client/src/lib.rs` — `pub struct Client(reqwest::Client);`
- **Pinned by**: `cli/http-client/tests/fixtures/public-api.txt`, which lists no
  `Default`

### D9: Report only hickory's query lines when its lookup is not seen

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: print the whole captured log
- **Why**: hickory also logs the nameservers it uses, and a failure's output
  ends up in CI logs and pull requests.
- **Cost**: a failure says that no query was made, but not why.
- **Enforced at**: `cli/http-client/tests/hickory_lookup.rs` — `.filter(|line| line.contains("hickory_net::xfer::dns_handle"))`
- **Pinned by**: none

### D10: A crate denied reqwest is denied http-client too

- **Decided in**: plan
- **Status**: active
- **Alternatives**: deny reqwest alone, and rely on the crate dependency lint
- **Why**: a crate could otherwise obtain a transport by naming this one, which
  the dependency lint allows an adapter or a technical library to do.
- **Cost**: each such rule names two crates.
- **Enforced at**:
  - `tests/integration/pup/test_import_rule.py` — `assert denying_reqwest <= denying_http_client`
  - `cli/work-cli/tests/provider_isolation.rs` — `["reqwest", "http_client"].into_iter().find(|client| {`
- **Pinned by**:
  - `tests/integration/pup/test_import_rule.py::test_every_rule_denying_reqwest_denies_the_shared_http_client`
  - `cli/work-cli/tests/provider_isolation.rs::a_planted_http_client_import_outside_a_provider_crate_is_caught`

### D11: The trust-roots scan leaves out http-client's own source

- **Decided in**: plan
- **Status**: active
- **Alternatives**: have the shared builder set the roots, which would move
  each crate's trust setup
- **Why**: the crate hands out a builder without roots, and the scan holds each
  caller to naming them.
- **Cost**: a client built inside `http-client` itself is not checked.
- **Enforced at**: `tests/integration/deny/test_bundled_trust_roots.py` — `and not path.is_relative_to(_SHARED_BUILDER)`
- **Pinned by**: `tests/integration/deny/test_bundled_trust_roots.py::test_the_scan_leaves_out_only_the_shared_builder`

### D12: Pin at the policy that clients keep honouring proxy variables

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: rely on the clients' own tests, none of which sets a proxy
- **Why**: every client now starts from one builder, so one `no_proxy()` there
  would cut all six off from a user's proxy with every other test green.
- **Cost**: one more test binary, since the variable is process-wide.
- **Enforced at**: `cli/http-client/src/lib.rs` — `ClientBuilder::new()`
- **Pinned by**: `cli/http-client/tests/environment_proxy.rs::both_kinds_of_client_go_through_the_proxy_the_environment_names`

### D13: Keep the rules for a lookup's answers apart from the FFI

- **Decided in**: plan
- **Status**: active
- **Alternatives**: decide in the `dns_sd` callback when a lookup is complete
- **Why**: CI lints on Linux only, so waiting, ordering and scope ids are
  linted and tested there, with a scripted daemon and paused time.
- **Cost**: a trait with one real implementation on each target.
- **Enforced at**: `cli/http-client/src/system_resolver/answers.rs` — `pub trait Answers {`
- **Pinned by**: none; `check-cli` compiles the file on Linux

### D14: Stop waiting for a silent family 2 s after the other has an address

- **Decided in**: plan; confirmed by the user on 2026-12-30 (UTC)
- **Status**: superseded by D26
- **Alternatives**: return what was found at the lookup's bound; fail the lookup
- **Why**: the daemon can leave a family unanswered for ever, although the
  host's address is known.
- **Cost**: a host with a silent family costs the grace period for each
  connection, and an answer later than that is lost.
- **Enforced at**: `cli/http-client/src/system_resolver/answers.rs` — `give_up = give_up.min(Instant::now() + patience.grace);`
- **Pinned by**:
  - `cli/http-client/src/system_resolver/answers.rs::a_silent_second_family_is_given_up_on_after_the_grace_period`
  - `cli/http-client/src/system_resolver/answers.rs::the_grace_period_never_outlasts_the_bound`

### D15: Use an address already found when the daemon then fails

- **Decided in**: plan
- **Status**: active
- **Alternatives**: fail the lookup
- **Why**: the address is good, and failing would refuse a host that can be
  reached.
- **Cost**: the failure is not reported, and the other family's addresses are
  missing from that connection.
- **Enforced at**: `cli/http-client/src/system_resolver/answers.rs` — `Ok(Err(failure)) if !found.has_address() => return Err(failure),`
- **Pinned by**: `cli/http-client/src/system_resolver/answers.rs::a_daemon_error_keeps_an_address_already_found`

### D16: Give a host lookup 8 s in all

- **Decided in**: plan
- **Status**: active
- **Alternatives**: 5 s, hickory's limit for one query; 10 s, the most allowed
- **Why**: it stays clearly below the launcher's 10 s connect limit, so a lookup
  that ran out of time is not reported as a slow connection, and leaves the
  daemon time to retry.
- **Cost**: a host nobody answers for holds each attempt for 8 s.
- **Enforced at**: `cli/http-client/src/system_resolver.rs` — `const LOOKUP_BOUND: Duration = Duration::from_secs(8);`
- **Pinned by**: `cli/http-client/src/system_resolver.rs::the_lookup_bound_is_clearly_below_the_launchers_connect_timeout`

### D17: Answer `localhost` and names under it without the daemon

- **Decided in**: plan
- **Status**: active
- **Alternatives**: ask the daemon, which also answers them; cover `localhost`
  alone
- **Why**: hickory answers all of them itself today, and a sandboxed program
  that is denied the daemon may still need a local proxy.
- **Cost**: a hosts-file entry that points one of these names elsewhere is
  ignored.
- **Enforced at**: `cli/http-client/src/system_resolver.rs` — `if names_this_machine(host) {`
- **Pinned by**: `cli/http-client/src/system_resolver.rs::localhost_and_names_under_it_are_loopback_without_the_daemon`

### D18: Carry a lookup's cause as text, never as an I/O error

- **Decided in**: plan
- **Status**: active
- **Alternatives**: wrap the `io::Error`, or tokio's `Elapsed`, as the source
- **Why**: reqwest calls any failure with a timed-out I/O error in its chain a
  request timeout, and the tracker clients would then say so.
- **Cost**: a caller cannot match on the cause, only print it.
- **Enforced at**: `cli/http-client/src/system_resolver/answers.rs` — `impl Error for LookupFailure {}`
- **Pinned by**: `cli/http-client/src/system_resolver.rs::the_failure_is_not_an_io_timeout`

### D19: Log each failed lookup at debug level

- **Decided in**: plan
- **Status**: active
- **Alternatives**: rely on the error handed to reqwest
- **Why**: none of the clients prints the cause inside a reqwest error, so a
  denied daemon and an absent name would look alike.
- **Cost**: a debug log names the hosts that could not be found.
- **Enforced at**: `cli/http-client/src/system_resolver.rs` — `tracing::debug!(host, %failure, "host lookup failed");`
- **Pinned by**: `cli/http-client/src/system_resolver.rs::a_failed_lookup_is_logged_with_its_cause`

### D20: Fail every lookup on a target without `dns_sd`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: compile the resolver on macOS alone; fall back to hickory
- **Why**: the code around the FFI is then linted on Linux, and installing the
  resolver on the wrong target is noticed at once.
- **Cost**: a stand-in module that no shipped client reaches.
- **Enforced at**: `cli/http-client/src/system_resolver/unsupported.rs` — `LookupFailure::unavailable(&"this target has no dns_sd")`
- **Pinned by**: `cli/http-client/src/system_resolver/unsupported.rs::asking_fails_and_says_why`

### D21: Declare `dns_sd` by hand, in one module

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a third-party binding; `getaddrinfo` on a thread, which can
  hold a client's teardown for seconds
- **Why**: four functions are needed, and the compiler refuses `unsafe`
  everywhere else in the crate.
- **Cost**: the declarations are checked against Apple's header by eye.
- **Enforced at**:
  - `cli/http-client/src/lib.rs` — `#![deny(unsafe_code)]`
  - `cli/http-client/src/system_resolver.rs` — `#[allow(unsafe_code)]`
- **Pinned by**: none; the compiler enforces it

### D22: Keep the daemon's socket blocking, and poll it before each read

- **Decided in**: plan
- **Status**: active
- **Alternatives**: make the socket non-blocking
- **Why**: Apple's library takes a message whose rest is late on a non-blocking
  socket for a daemon that has gone.
- **Cost**: a daemon that stops partway through a message blocks the runtime
  thread, a risk the user accepted on 2026-12-30 (UTC).
- **Enforced at**: `cli/http-client/src/system_resolver/daemon.rs` — `while self.has_something_to_read()? {`
- **Pinned by**: `cli/http-client/src/system_resolver/daemon.rs::a_false_wake_up_does_not_block`

### D23: Never read from a service that has failed

- **Decided in**: plan
- **Status**: active
- **Alternatives**: read until `poll` reports nothing
- **Why**: `poll` goes on reporting the socket of a daemon that has gone, so
  the loop would hold the runtime thread where no time limit could end it.
- **Cost**: none known; a failed service never recovers.
- **Enforced at**: `cli/http-client/src/system_resolver/daemon.rs` — `return Err(Fault::Daemon(code));`
- **Pinned by**: `cli/http-client/src/system_resolver/daemon.rs::a_daemon_that_goes_away_fails_the_lookup_at_once`

### D24: Hold an answer that promises more for 100 ms at most

- **Decided in**: implementation
- **Status**: superseded by D27
- **Alternatives**: hold it until the next answer or a failure, as the plan had
  it; never hold one, which can cut off a family's later addresses
- **Why**: in Apple's published source an address that a CNAME step follows
  carries the flag, and the library then drops that step. If the other family
  stays silent, the address would be held until the lookup's bound and lost,
  although the host can be reached.
- **Cost**: such an answer comes 100 ms late, and a daemon that pauses for
  longer between two answers has them delivered apart.
- **Enforced at**: `cli/http-client/src/system_resolver/daemon.rs` — `const PROMISE_LIMIT: Duration = Duration::from_millis(100);`
- **Pinned by**: `cli/http-client/src/system_resolver/daemon.rs::an_answer_is_delivered_although_the_promised_next_never_comes`

### D25: Expect the dead code on the resolver's constructor, not its module

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the plan's one expectation on the whole module, which rustc
  reports as unfulfilled on macOS; `allow(dead_code)`, which nothing would
  remove once a client installs the resolver
- **Why**: an unused constructor is the one item nothing else reaches, so the
  expectation holds now and stops compiling when it is first called.
- **Cost**: `Answer` needs an expectation of its own on targets other than
  macOS, where nothing constructs one.
- **Enforced at**: `cli/http-client/src/system_resolver.rs` — `expect(dead_code, reason = "no client installs the resolver yet")`
- **Pinned by**: none; the compiler enforces it

### D26: Count the 2 s wait only while an address is held

- **Decided in**: implementation, after the review of pull request #383
- **Status**: active
- **Supersedes**: D14, whose 2 s wait the user confirmed on 2026-12-30 (UTC) and
  which stays as it was
- **Alternatives**: keep a shortened wait short once its only address has been
  withdrawn, as the plan had it; let the first wait resume when a replacement
  arrives
- **Why**: the wait is for a second family once the first has an address. With
  none left there is no first family, and the lookup failed up to 6 s before
  its bound.
- **Cost**: as in D14. Each new first address starts another 2 s, within the
  lookup's bound.
- **Enforced at**: `cli/http-client/src/system_resolver/answers.rs` — `.then(|| self.has_address_since.unwrap_or_else(Instant::now));`
- **Pinned by**:
  - `cli/http-client/src/system_resolver/answers.rs::a_silent_second_family_is_given_up_on_after_the_grace_period`
  - `cli/http-client/src/system_resolver/answers.rs::a_later_address_does_not_extend_the_grace_period`
  - `cli/http-client/src/system_resolver/answers.rs::the_grace_period_starts_afresh_once_the_only_address_is_withdrawn`
  - `cli/http-client/src/system_resolver/answers.rs::the_grace_period_never_outlasts_the_bound`

### D27: Record an answer at once, and wait 100 ms at most for what it promised

- **Decided in**: implementation, after the review of pull request #383
- **Status**: active
- **Supersedes**: D24
- **Alternatives**: hold the answer back in the binding, as D24 did; ask the
  binding for what it still holds when time runs out
- **Why**: an answer held back was lost when the lookup's bound, or the 2 s
  wait, ended first. Recorded at once it cannot be lost, and the rule is tested
  on paused time and linted on Linux.
- **Cost**: a lookup whose last promise is not kept takes 100 ms longer. The
  100 ms starts again with each promise, within the lookup's bound. Addresses
  that come more than 100 ms after a promise are missed.
- **Enforced at**:
  - `cli/http-client/src/system_resolver/answers.rs` — `while !found.complete() || found.promised_at().is_some() {`
  - `cli/http-client/src/system_resolver.rs` — `const PROMISE_LIMIT: Duration = Duration::from_millis(100);`
- **Pinned by**:
  - `cli/http-client/src/system_resolver/answers.rs::a_promised_address_is_waited_for`
  - `cli/http-client/src/system_resolver/answers.rs::a_promise_that_is_not_kept_is_soon_given_up_on`
  - `cli/http-client/src/system_resolver/answers.rs::an_old_promise_does_not_delay_a_late_second_family`
  - `cli/http-client/src/system_resolver/answers.rs::an_address_that_promised_more_is_kept_at_the_bound`

### D28: Ask for each address family with a query of its own

- **Decided in**: implementation, after the review of pull request #383
- **Status**: active
- **Alternatives**: one query for both families, reading the address beside "no
  such record" to learn which is absent, as the plan had it. Apple's
  library passes one, but `dns_sd.h` calls the parameters "undefined if errorCode
  is nonzero", so the read has no documented basis.
- **Why**: a query for one family says by itself which family is absent. The
  daemon already runs a request for both as two separate queries, each with its
  own search domains (`ClientRequests.c`, `GetAddrInfoClientRequestStart`), so
  the answers are the same, but for the flag described under the cost.
- **Cost**: a lookup holds two sockets and starts with two exchanges of a few
  milliseconds. A daemon that is slow to take a query can now hold the thread
  in each of two starts, which is within the risk the user accepted on
  2026-12-30 (UTC): one that hangs fails the first start, and no second
  follows. The callback still relies on its `context` beside an
  error: the same sentence covers it, but no other way to the inbox exists, and
  the header describes it as the pointer that was passed. The "more coming" flag
  beside an error is now ignored, because the header leaves it undefined there
  too. An address that followed such an answer within 100 ms was returned
  before, and is missed now if the other family has already answered. No probe
  of the real daemon showed that flag beside "no such record".
- **Enforced at**:
  - `cli/http-client/src/system_resolver/daemon.rs` — `pub struct Daemon([AsyncFd<Query>; 2]);`
  - `cli/http-client/src/system_resolver/daemon.rs` — `inbox.answers.push(Answer::NoAddress(inbox.family));`
- **Pinned by**:
  - `cli/http-client/src/system_resolver/daemon.rs::an_absent_record_is_of_the_family_asked_for_whatever_comes_with_it`
  - `cli/http-client/src/system_resolver.rs::an_absent_family_is_reported_within_one_second`

### D29: Let a lookup for the launcher's help outlast its connect timeout

- **Decided in**: implementation, after the review of pull request #383
- **Status**: active
- **Alternatives**: a bound below the 3 s that the help fetch gives a
  connection; a bound of its own for that client
- **Why**: a bound that short would fail slow networks for every client (D16),
  and help is a convenience that the launcher gives up on quickly.
- **Cost**: from Phase 4, a help fetch whose host nobody answers for is reported
  as a slow connection after 3 s, not as a failed lookup.
- **Enforced at**: `cli/http-client/src/system_resolver.rs` — `const LOOKUP_BOUND: Duration = Duration::from_secs(8);`
- **Pinned by**: none
