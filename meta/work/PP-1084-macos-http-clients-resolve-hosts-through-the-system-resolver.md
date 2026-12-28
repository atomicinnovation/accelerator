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
last_updated: "2026-12-28T01:05:00+00:00"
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
lookup, keeps hickory. All the affected clients apply one shared host
lookup policy, and a guard keeps every future reqwest client in `cli/` on
it.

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
ranges. `getaddrinfo` cannot be capped in time short of abandoning a
thread, which is why that path uses hickory.

reqwest 0.13.5 offers `ClientBuilder::no_hickory_dns()` on both its async
and blocking builders. It turns hickory off for that client, which then
resolves through `getaddrinfo` on a blocking thread. On macOS that goes to
the system resolver (mDNSResponder).

## Requirements

- On macOS, each client in the Context table resolves host names through
  the system resolver, not hickory-dns.
- On every other target each of those clients keeps resolving through
  hickory-dns exactly as today. The choice is keyed on
  `target_os = "macos"`, so the musl release targets, which are
  `target_os = "linux"`, take the same branch as the Linux build CI tests.
- The choice is made by one shared **host lookup policy**: a value naming
  the lookup a client uses on the target it is built for (the system
  resolver on macOS, hickory-dns elsewhere), and one function that applies
  that value to a reqwest client builder. Every client in the Context table
  is built through that function.
- A **lookup policy guard** fails when production code in `cli/` makes a
  reqwest client without applying the policy. Production code means the
  `src/` trees of the `cli/` crates outside `#[cfg(test)]` items; `tests/`,
  examples, benches and the visualiser's test-only use are excluded. The
  guard is a test in the `cli/` workspace, run by `mise run test:unit:cli`
  on both CI runners, and it analyses each function body, following local
  bindings and renamed imports of reqwest's types.
  - `Client::builder()` and `ClientBuilder::new()`, async and blocking,
    comply when the policy's apply function is called on the builder
    before `build()` and no DNS-affecting call follows it. The
    DNS-affecting calls are `dns_resolver`, `resolve`,
    `resolve_to_addrs`, `hickory_dns` and `no_hickory_dns`.
  - `Client::new()`, `Client::default()` and the free `get` functions,
    async and blocking, take no builder, so the guard rejects them
    outright.
  - The web page fetcher's builder in `page_transport.rs` is the one
    named exemption.
- The web page fetcher keeps its bounded hickory lookup through
  `DnsHostResolver` and `PinnedResolver` on every target, macOS included,
  and `DnsHostResolver` is unchanged.
- Any shared crate introduced for the policy holds only the policy.
- The `cli/Cargo.toml` comment on reqwest's `hickory-dns` feature is updated
  to say that macOS builds turn it off per client and why.

Out of scope:

- Linux handling of zoned nameservers in `/etc/resolv.conf` (as in
  PP-1081).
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
- [ ] Given the production source of `cli/`, when the lookup policy guard
  runs, then it passes for the six builders in the Context table and the
  exempted web page fetcher; it is red against the pre-change source; and
  its own fixture tests show it failing for each recognised way of making a
  client that does not apply the policy, including a builder that applies
  the policy and then sets its own resolver, a builder held in a local
  variable, and a renamed import; and passing for the compliant forms of
  the last two.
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
  existing tests in `cli/research-adapters/tests/host_resolver.rs` and
  `cli/research-adapters/tests/bounded.rs` run, then they pass unchanged.
- [ ] Given the pull request's diff, when it is reviewed, then it shows no
  change to `cli/research-adapters/src/host_resolver.rs`, no move of
  `install_crypto_provider` or `bundled_trust_roots`, no changed request
  timeout, and any new crate exports only the host lookup policy.
- [ ] Given `cli/Cargo.toml`, when a reader opens the reqwest declaration,
  then its comment states that hickory-dns is kept for musl and turned off
  per client on macOS, with the reason.
- [ ] `mise run` exits 0.

## Open Questions

- Which host name does the first criterion's test use? hickory reads
  `/etc/hosts`, so a hosts entry does not separate the two resolvers. A
  name answered only by mDNSResponder, such as the runner's own
  `<hostname>.local`, is the leading candidate. Planning confirms it on
  `macos-latest` before implementation starts, without changing the
  runner's system or network configuration. If no such name resolves
  there, the policy installs its own system-resolver `Resolve` on macOS
  (`getaddrinfo` through `std::net::ToSocketAddrs` on a blocking thread)
  in place of `no_hickory_dns()`, and planning rewrites the first
  criterion before implementation starts as: given a client built through
  the policy on `macos-latest`, when it requests `localhost`, then the
  addresses it connects with are those `ToSocketAddrs` returns and the
  lookup went through the policy's resolver, red while the builder is left
  on reqwest's default lookup.
- Where does the host lookup policy live: a small new crate, or an
  existing crate every client already depends on? Planning decides.

## Dependencies

- Blocked by: none to start. Closing the fourth criterion needs
  hickory-resolver 0.26.4 in the build: PP-1081 merged, or this branch
  stacked on it.
- Blocks: none.
- Release order: this item should ship in the same release as PP-1081, or
  before it. If PP-1081 is released first, the regression on networks
  whose only nameserver is a zoned link-local address is accepted for that
  window (see Drafting Notes).
- External: reqwest `=0.13.5` (`no_hickory_dns()`), hickory-resolver
  0.26.4's macOS configuration reader, and upstream hickory issue #3713
  (keep the scope id of a link-local nameserver). This item does not wait
  for #3713; when it ships, it is the trigger to reassess whether macOS
  still needs its own lookup.
- CI: the `macos-latest` and `ubuntu-latest` legs of
  `.github/workflows/main.yml`, which already run the `cli/` unit tests on
  both runners. The first criterion also relies on the `macos-latest`
  image answering the chosen name through mDNSResponder; if an image
  update stops that, the test fails rather than passing vacuously.
- Verification of the fourth criterion needs a macOS machine on a network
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
  per-request deadline, and the launcher fetcher through
  `attempt_timeout`. Those deadlines include host resolution, so moving
  the lookup to the system resolver leaves the caller's wait bounded.
  Losing the **bounded lookup**, a time bound on the resolution itself, is
  acceptable for these clients, because they talk to trusted, configured
  service hosts, not to arbitrary page hosts.
- macOS builds are dynamically linked against the system libraries, so
  `getaddrinfo` there reaches the system resolver. The musl concern in
  `cli/Cargo.toml` applies only to the Linux builds.
- macOS's system resolver answers through a zoned link-local nameserver,
  keeping its scope, where hickory 0.26.4 cannot. The fourth criterion
  verifies this; planning can check it early on the affected network with
  `dscacheutil -q host -a name <host>`, which asks the system resolver.

## Technical Notes

- On macOS the policy's apply function can call `no_hickory_dns()` behind
  `#[cfg(target_os = "macos")]`; that covers the first two requirements.
  A builder that sets its own `dns_resolver`, as the web page fetcher
  does, is unaffected both by reqwest's `hickory-dns` feature and by
  `no_hickory_dns()`.
- reqwest's blocking client drives an internal runtime. Its `getaddrinfo`
  lookups run on that runtime's blocking threads, so a lookup that hangs
  past the request's cap leaves a thread behind until it returns. This is
  the cost the Assumptions accept.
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

## References

- Related: PP-1081 (Host Lookups Fail When a System Nameserver Is a Zoned
  Link-Local IPv6 Address), PR #355
- Parent: PP-860
- Upstream: hickory-dns issue #3713
- reqwest 0.13.5 `src/dns/hickory.rs` (`new_resolver` Google fallback) and
  `ClientBuilder::no_hickory_dns`
