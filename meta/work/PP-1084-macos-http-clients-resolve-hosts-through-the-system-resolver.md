---
type: "work-item"
id: "PP-1084"
external_id: "PP-1084"
aliases: ["draft-gkyqkm"]
title: "macOS HTTP Clients Resolve Hosts Through the System Resolver"
date: "2026-12-28T00:08:26+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-860"
relates_to: ["work-item:PP-1081"]
tags: ["cli", "dns", "macos", "http"]
last_updated: "2026-12-28T02:10:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1084: macOS HTTP Clients Resolve Hosts Through the System Resolver

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

On macOS, the CLI's reqwest-based HTTP clients that do not need a
bounded lookup (one capped in time) should resolve host names through the
operating system's resolver rather than hickory-dns. hickory's macOS
configuration reader keeps a zoned link-local IPv6 nameserver as an
unroutable bare address, so on a network whose only nameserver is such an
address these clients cannot resolve any host once hickory-resolver 0.26.4
(PP-1081) is in the build. macOS's own resolver handles scoped, VPN and
split DNS correctly. Only the web page fetcher, which needs a bounded
lookup, keeps hickory, and it stays unable to resolve on such networks
until upstream hickory fixes the scope id (see Out of scope). All the
affected clients apply one shared host lookup policy, and a guard keeps
every future reqwest client in `cli/` on it. A system lookup must not be
able to hold up the command's exit: today's hickory lookups are cancelled
when a client is dropped, and a blocking `getaddrinfo` is not (see
Shutdown risk).

## Context

Every reqwest client in `cli/` resolves through hickory-dns because the
workspace enables reqwest's `hickory-dns` feature (`cli/Cargo.toml`). The
comment there records why: hickory bypasses `getaddrinfo`, so DNS resolves
in the statically linked musl builds.

PP-1081 (PR #355, open when this item was drafted) moves
`hickory-resolver` from 0.26.3 to 0.26.4 so the research CLI's resolver can
be built when the system configuration lists a zoned link-local IPv6
nameserver. On Apple targets 0.26.4 strips the zone and keeps the
nameserver as a bare address. Without its scope id, macOS cannot route to a
link-local address. A throwaway probe on an affected machine, whose system
configuration read (documentation addresses substituted):

```
$ scutil --dns
resolver #1
  nameserver[0] : fe80::1%en0
  nameserver[1] : 198.51.100.1
  if_index : 14 (en0)
```

showed hickory 0.26.4's `read_system_conf()` yield [`fe80::1`,
`198.51.100.1`], and a query sent to the bare `fe80::1` fail with
`No route to host` in about 1 ms. On that machine the IPv4 nameserver
answers, so lookups still succeed. On a network whose **only** nameserver
is a zoned link-local address, the two hickory versions differ:

- Under 0.26.3 the system configuration fails to load, and reqwest
  0.13.5's hickory resolver (`src/dns/hickory.rs`, `new_resolver`) falls
  back to Google public DNS, so these clients resolve.
- Under 0.26.4 the configuration loads with one unroutable nameserver, the
  fallback never runs, and every lookup fails.

The reqwest clients that resolve through hickory today:

| Client | Builder |
|---|---|
| Linear API | `cli/linear-client/src/transport.rs` |
| Linear uploads | `cli/linear-client/src/upload.rs` |
| Jira | `cli/jira-client/src/transport.rs` |
| Shortcut | `cli/shortcut-client/src/transport.rs` |
| Scholarly sources (`HttpTransport`) | `cli/research-adapters/src/transport.rs` |
| Launcher binary fetcher | `cli/launcher/src/launch/outbound/resolve/fetcher.rs` |

`cli/work-adapters` builds no client of its own; it reaches the trackers
through the Linear, Jira and Shortcut clients. The GitHub client uses
octocrab, not this reqwest stack, and is unaffected. The visualiser server
uses reqwest only in its tests.

The web page fetcher (`cli/research-adapters/src/page_transport.rs`) is
the exception. Its client resolves nothing itself: `PinnedResolver` answers
only with the addresses that `DnsHostResolver`
(`cli/research-adapters/src/host_resolver.rs`) found through a hickory
lookup capped in time, and then checked against loopback and private
ranges. `DnsHostResolver` builds its resolver with
`TokioResolver::builder_tokio()` and has no fallback, so on a network whose
only nameserver is a zoned link-local address it gets the same unroutable
bare nameserver under 0.26.4. `getaddrinfo` cannot be capped in time short
of abandoning a thread, which is why that path uses hickory.

reqwest 0.13.5 offers `ClientBuilder::no_hickory_dns()` on both its async
and blocking builders. It turns hickory off for that client, which then
resolves through hyper-util's `GaiResolver`: `getaddrinfo` run through
tokio's `spawn_blocking`. On macOS that goes to the system resolver
(mDNSResponder).

### Shutdown risk

A `getaddrinfo` call on a tokio blocking thread cannot be cancelled, and
dropping a tokio runtime waits for its running blocking tasks
(`BlockingPool::drop` calls `shutdown(None)` in tokio 1.54.1). A request
deadline returns control to the caller, but tearing the client down does
not:

- Five of the six clients are `reqwest::blocking::Client`s. Dropping one
  joins its internal runtime thread (`InnerClientHandle::drop` in reqwest
  0.13.5), and that thread then drops its tokio runtime, which waits for
  any lookup still running.
- The scholarly `HttpTransport` owns a `current_thread` runtime
  (`cli/research-adapters/src/transport.rs`), dropped normally, with the
  same wait.

So with `no_hickory_dns()` alone, a stalled system lookup holds up the drop
of the client or transport until `getaddrinfo` gives up on its own, which
can stretch the command's exit past every request deadline, including the
launcher's 5 s help path. Today's hickory lookups are async tasks, cancelled
when the runtime drops, so this is a regression the change would introduce.
The design must bound it; see the Requirements and the first Open Question.

## Requirements

- On macOS, each client in the Context table resolves host names through
  the system resolver, not hickory-dns.
- On every other target each of those clients keeps resolving through
  hickory-dns exactly as today. The choice is keyed on
  `target_os = "macos"`, so the musl release targets, which are
  `target_os = "linux"`, take the same branch as the Linux build that CI's
  `ubuntu-latest` leg tests.
- The choice is made by one shared **host lookup policy**: a value naming
  the lookup a client uses on the target it is built for (the system
  resolver on macOS, hickory-dns elsewhere), and one way of obtaining a
  reqwest client builder that carries that lookup. What the policy does to
  a builder is driven only by that named value (one `match` on it), so a
  test of the value is also a test of the behaviour. Every client in the
  Context table gets its builder through the policy. Whether the policy
  hands out the builder (preferred: it reduces the guard to path bans) or
  decorates one the caller made is a planning choice.
- **No system lookup can delay teardown.** On macOS, dropping a client or
  transport in the Context table returns promptly while a system lookup is
  stalled: neither the blocking client's internal runtime thread nor an
  owned runtime such as `HttpTransport`'s waits for an outstanding
  `getaddrinfo`. The mechanism is a planning choice among the options in
  the first Open Question.
- A **lookup policy guard** fails when production code in `cli/` makes a
  reqwest client without the policy. Production code means the `src/`
  trees of the `cli/` crates outside `#[cfg(test)]` items; `tests/`,
  examples, benches and the visualiser's test-only use are excluded. The
  guard runs in a CI lane on every pull request.
  - Every way of starting a client or builder outside the policy is
    rejected: `Client::builder()`, `ClientBuilder::new()`,
    `ClientBuilder::default()`, `Client::new()`, `Client::default()` and
    the free `get` functions, async and blocking.
  - Every DNS-affecting builder call outside the policy is rejected
    wherever it appears, before or after the policy is applied:
    `dns_resolver`, `resolve`, `resolve_to_addrs`, `hickory_dns` and
    `no_hickory_dns`. reqwest stores the resolver overrides on the
    builder's configuration whatever their position and applies them at
    build time, so call order does not make them safe.
  - Because every start of a builder is banned at its source, a builder
    returned unbuilt from a function or passed to a helper needs no
    separate rule; if planning keeps a source analyser, it states how such
    a builder is treated.
  - The web page fetcher's builder in `page_transport.rs` is the one
    named exemption, and it is visible at that site (for example an
    `#[expect(clippy::disallowed_methods)]` with its reason), not a rule
    keyed on the file name.
  - Preferred mechanism: clippy's `disallowed-methods` (and, where a form
    is a trait method such as `Default::default` that a method path does
    not match, `disallowed-types`) in `cli/clippy.toml`. Clippy matches
    resolved paths, so renamed imports and local bindings need no extra
    work, and it runs in the existing `cli:check` lint lane. Planning
    confirms that each rejected form above fires on a fixture; any form
    clippy cannot express falls back to the policy handing out the builder
    plus a type ban, or to a source guard. A source guard, if kept, is a
    `tasks/lint/` lane under `check`, alongside the repo's other
    structural guards, unless planning records why a unit test is better.
- The web page fetcher keeps its bounded hickory lookup through
  `DnsHostResolver` and `PinnedResolver` on every target, macOS included,
  and `DnsHostResolver` is unchanged.
- The policy most likely lives in a new `technical-library` crate, since no
  existing crate is a dependency of all six clients (the launcher depends
  only on `kernel`). It is named for outbound HTTP client construction
  (for example `http-client`), so the duplicated TLS setup can join it
  later, registered through the plain library crate checklist in
  `tasks/README.md`, and holds only the policy for now; its
  cargo-public-api snapshot pins that.
- The `cli/Cargo.toml` comment on reqwest's `hickory-dns` feature is updated
  to say that macOS builds turn it off per client and why.

Out of scope:

- Linux handling of zoned nameservers in `/etc/resolv.conf` (as in
  PP-1081).
- The web page fetcher on a macOS network whose only nameserver is a zoned
  link-local address. It stays unable to resolve there until upstream
  hickory issue #3713 (keep the scope id of a link-local nameserver) lands;
  this item does not fix it.
- Moving or merging the TLS setup each client crate duplicates
  (`install_crypto_provider`, `bundled_trust_roots`).
- Adding or changing any client's request timeout.
- The GitHub client (octocrab), the visualiser server's test-only reqwest
  use, and `cli/work-adapters`, which builds no client of its own.

## Acceptance Criteria

"Red" below means the new test or guard run against the clients as they
are before this change, that is with each builder left on reqwest's
default lookup.

- [ ] Given a client built through the host lookup policy on CI's
  `macos-latest` runner, when it requests a host name that the macOS system
  resolver answers and hickory-dns cannot, then the request reaches a
  listener bound to the wildcard address. The test is red before the
  change.
- [ ] Given CI's `ubuntu-latest` runner, when the policy is asked which
  lookup it uses, then it names hickory-dns; on `macos-latest` it names the
  system resolver. The expectation is taken from the CI leg (`RUNNER_OS`),
  not from the build's `cfg`, so a wrong `cfg` predicate fails the test.
  When neither `RUNNER_OS` nor `CI` is set (a developer machine) the test
  skips, saying why; when `CI` is set and `RUNNER_OS` is missing or not
  one of `macOS` and `Linux`, it fails.
- [ ] Given CI's `ubuntu-latest` runner, when a client is built through the
  policy, then it resolves through hickory-dns, shown by an observation
  planning chooses (a name the two resolvers answer differently on the
  runner, or a seam in the policy that reports the lookup installed on the
  built builder). The test is red when the policy turns hickory off on
  every target.
- [ ] Given the policy on CI's `macos-latest` runner and a system lookup
  that does not return (simulated, for example a stub lookup that blocks),
  when a client built through the policy is dropped with that lookup
  outstanding, then the drop returns within a bound planning sets, well
  under the launcher's 5 s help deadline, for both a blocking client and
  `HttpTransport`. The test is red while the lookup runs on the runtime's
  blocking pool, as it does with `no_hickory_dns()` alone.
- [ ] Given the lookup policy guard:
  - its fixtures show it failing for every rejected form in the
    Requirements, async and blocking, including `ClientBuilder::default()`,
    a resolver override set before the policy is applied, one set after
    it, a builder held in a local variable, and a renamed import; and
    passing for the compliant forms of the last two;
  - its fixtures for the scoping rules show it failing for a second
    non-compliant builder in `page_transport.rs`, for a file named
    `page_transport.rs` in another crate, and for a non-compliant client in
    a non-test item beside a `#[cfg(test)]` one; and passing for a
    non-compliant client inside a `#[cfg(test)]` item;
  - run on the pre-change source, it reports each of the six builders in
    the Context table, by file, not merely a failure overall;
  - run on the post-change source, it passes, and it shows that it saw
    every construction site: the six clients obtain their builders through
    the policy, and the page fetcher's exemption is an `#[expect]` (which
    fails if it stops matching) or, for a source guard, the guard reports
    exactly seven recognised sites by file, six compliant and one exempt.
- [ ] Given a macOS machine whose only system nameserver is a zoned
  link-local IPv6 address (shaped like `fe80::1%en0`) and a build that
  carries hickory-resolver 0.26.4, when `accelerator work sync --preview`
  runs against the configured Linear team, then it lists that team's
  issues; and the same command on a build that carries hickory-resolver
  0.26.4 without this change (the PP-1081 tip) fails with a
  host-resolution error. Evidence attached to the pull request: the
  machine's `scutil --dns` output (addresses substituted) and both runs'
  output.
- [ ] Given the web page fetcher on CI's `macos-latest` runner, when its
  existing tests run, then they pass unchanged: the pinning tests in
  `cli/research-adapters/tests/page_transport.rs`
  (`a_request_pinned_to_the_mock_reaches_it_under_any_name`,
  `the_pinned_resolver_answers_only_its_own_name`) as the evidence that the
  page client still resolves only through `PinnedResolver`, and
  `cli/research-adapters/tests/host_resolver.rs` for `DnsHostResolver`.
- [ ] Given the pull request's diff, when it is reviewed, then it shows no
  change to `cli/research-adapters/src/host_resolver.rs`, no move of
  `install_crypto_provider` or `bundled_trust_roots`, and no changed request
  timeout; and any new crate's cargo-public-api snapshot shows only the
  host lookup policy.
- [ ] Given `cli/Cargo.toml`, when a reader opens the reqwest declaration,
  then its comment states that hickory-dns is kept for musl and turned off
  per client on macOS, with the reason.
- [ ] `mise run` exits 0.

## Open Questions

- **For the user and planning: how is the shutdown risk bounded?** Planning
  chooses, and the user confirms, before implementation starts. Options:
  - A system-resolver `Resolve` installed by the policy on macOS that runs
    `getaddrinfo` on a detached `std::thread` feeding a oneshot, awaited
    under a timeout; on timeout or drop the thread is abandoned, not
    joined. It bounds the lookup itself as well, and the runtime has no
    blocking task to wait for. Cost: a thread per lookup, and abandoned
    threads under repeated stalls until each `getaddrinfo` returns.
  - `shutdown_background` or `shutdown_timeout` on runtimes the code owns.
    That covers `HttpTransport`, but the blocking reqwest client's internal
    runtime is not ours to shut down, so the five blocking clients would
    also need another option (or to move to an async client on an owned
    runtime).
  - Accept the risk: the wait at teardown is bounded only by the system
    resolver's own timeout. This needs the user's explicit acceptance and
    would replace the teardown requirement and criterion with a recorded
    risk.
  - Another approach planning finds, provided it meets the teardown
    requirement.
- Which host name does the first criterion's test use? hickory reads
  `/etc/hosts`, so a hosts entry does not separate the two resolvers. A
  name answered only by mDNSResponder, such as the runner's own
  `<hostname>.local`, is the leading candidate. Planning confirms it on
  `macos-latest` before implementation starts, without changing the
  runner's system or network configuration. If no such name resolves
  there, planning rewrites the first criterion before implementation
  starts as: given a client built through the policy on `macos-latest`,
  when it requests `localhost`, then the addresses it connects with are
  those `getaddrinfo` returns and the lookup went through the policy's
  system resolver. `localhost` resolves the same through both resolvers, so
  that version is red only through a seam that records which resolver
  answered, which is weaker evidence than the name-based test.
- Where does the host lookup policy live? The Requirements record a new
  `technical-library` crate as the likely home; planning confirms it.

## Dependencies

- Blocked by: none to start. Closing the sixth criterion needs
  hickory-resolver 0.26.4 in the build: PP-1081 merged, or this branch
  stacked on it.
- Blocks: none.
- Release order: this item should ship in the same release as PP-1081, or
  before it. If PP-1081 is released first, the regression on networks
  whose only nameserver is a zoned link-local address is accepted for that
  window (see Drafting Notes).
- External: reqwest `=0.13.5` (`no_hickory_dns()`, `dns_resolver`),
  tokio's runtime shutdown behaviour, hickory-resolver 0.26.4's macOS
  configuration reader, and upstream hickory issue #3713 (keep the scope id
  of a link-local nameserver). This item does not wait for #3713; when it
  ships, it is the trigger to reassess whether macOS still needs its own
  lookup and whether the web page fetcher can resolve on zoned-only
  networks.
- CI: the `macos-latest` and `ubuntu-latest` legs of
  `.github/workflows/main.yml`, which already run the `cli/` unit tests on
  both runners. The first criterion also relies on the `macos-latest`
  image answering the chosen name through mDNSResponder; if an image
  update stops that, the test fails rather than passing vacuously.
- Verification of the sixth criterion needs a macOS machine on a network
  whose only nameserver is a zoned link-local IPv6 address (an IPv6-only
  router that announces its link-local address as the DNS server, or a
  macOS virtual machine on such a network), a configured Linear team with
  valid credentials, and Linear's API being up. The criterion is not
  waived. Owner: Toby Clemson.

## Assumptions

- Every client in the Context table already sets a **request deadline**,
  capping how long one request can keep its caller waiting: the Linear,
  Jira and Shortcut transports through reqwest's `timeout`, Linear uploads
  through `UPLOAD_TIMEOUT`, the scholarly `HttpTransport` through its
  per-request deadline, and the launcher fetcher through the builder's
  `.timeout(limits.total)` (300 s, or 5 s on the help path) and, on the
  streaming path, the per-request `.timeout(limits.idle_timeout)`. Those
  deadlines include host resolution, so they bound how long a request
  keeps its caller waiting. They do not bound teardown: with
  `getaddrinfo` on a blocking thread, dropping the client waits for the
  lookup (see Shutdown risk), which the teardown requirement addresses.
- Losing hickory's time bound on the resolution itself is acceptable for
  these clients only if teardown is bounded, because they talk to trusted,
  configured service hosts, not to arbitrary page hosts.
- macOS builds are dynamically linked against the system libraries, so
  `getaddrinfo` there reaches the system resolver. The musl concern in
  `cli/Cargo.toml` applies only to the Linux builds.
- macOS's system resolver answers through a zoned link-local nameserver,
  keeping its scope, where hickory 0.26.4 cannot. The sixth criterion
  verifies this; planning can check it early on the affected network with
  `dscacheutil -q host -a name <host>`, which asks the system resolver.

## Technical Notes

- `no_hickory_dns()` behind `#[cfg(target_os = "macos")]` selects the
  system resolver but, on its own, leaves the Shutdown risk in place: the
  lookup runs on `spawn_blocking`, and the runtime's drop waits for it,
  in the blocking clients' internal runtime and in `HttpTransport`'s owned
  one alike. A policy that installs its own `dns_resolver` on macOS (the
  first option in the first Open Question) replaces `no_hickory_dns()`
  there, since a builder's `dns_resolver` takes precedence over the
  `hickory-dns` feature. The web page fetcher already sets its own
  `dns_resolver` and is unaffected either way.
- If planning finds the guard substantially larger than the per-client
  change, it can be split into its own task under PP-860, provided the
  release order above still holds for the resolver change.

## Drafting Notes

- Parented under PP-860 (Rust CLI Consolidation and Hardening), not PP-22
  as PP-1081 is: the change spans the tracker clients and the launcher as
  well as the research crates, and PP-22 owns only topic research.
- Kind is `task`, not `bug`: the defect it closes is introduced by
  PP-1081, which has not been released, so no released build exhibits it.
- Scope is macOS only, per Toby Clemson's decision of 2026-12-28. Linux
  handling of zoned nameservers in `/etc/resolv.conf` stays out of scope,
  as in PP-1081.
- Release order is recorded as prose, not a `blocks` edge, at Toby
  Clemson's direction. If PP-1081 ships first, the regression window is
  judged acceptable, for two reasons: networks whose only nameserver is a
  zoned link-local address are uncommon, and PP-1081 fixes the more common
  case of a zoned nameserver alongside a routable one.
- Treated the scholarly `HttpTransport` as one of the clients to move. It
  sets a request deadline but needs no bounded lookup, so it does not need
  hickory.
- The probe output uses documentation addresses only (`fe80::1%en0`,
  `198.51.100.1`), not the affected network's addresses.
- Review of PR #356 found that the original Assumption (request deadlines
  keep the caller's wait bounded) does not hold at teardown. The Shutdown
  risk, the teardown requirement and criterion, and the first Open
  Question record it; the bounding mechanism is left to planning and the
  user.

## References

- Related: PP-1081 (Host Lookups Fail When a System Nameserver Is a Zoned
  Link-Local IPv6 Address), PR #355
- Parent: PP-860
- Upstream: hickory-dns issue #3713
- reqwest 0.13.5 `src/dns/hickory.rs` (`new_resolver` Google fallback),
  `ClientBuilder::no_hickory_dns`, `async_impl/client.rs` (resolver
  overrides applied at build time) and `blocking/client.rs`
  (`InnerClientHandle::drop` joins the runtime thread)
- tokio 1.54.1 `runtime/blocking/pool.rs` (`BlockingPool::drop` waits for
  blocking tasks)
