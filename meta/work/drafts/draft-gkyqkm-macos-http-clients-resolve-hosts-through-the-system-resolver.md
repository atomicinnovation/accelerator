---
type: "work-item"
id: "draft-gkyqkm"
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
last_updated: "2026-12-28T00:25:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-gkyqkm: macOS HTTP Clients Resolve Hosts Through the System Resolver

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

On macOS, the CLI's reqwest-based HTTP clients that do not need a
time-bounded host lookup should resolve host names through the operating
system's resolver rather than hickory-dns. hickory's macOS configuration
reader keeps a zoned link-local IPv6 nameserver as an unroutable bare
address, so on a network whose only nameserver is such an address these
clients cannot resolve any host once hickory-resolver 0.26.4 (PP-1081) is
in the build. macOS's own resolver handles scoped, VPN and split DNS
correctly. Only the web page fetcher, which needs a lookup bounded in time,
keeps hickory.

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
- The web page fetcher keeps its time-bounded hickory lookup through
  `DnsHostResolver` and `PinnedResolver` on every target, macOS included.
- The research CLI's `DnsHostResolver` is unchanged.
- The choice of resolver per target is made by one shared lookup policy
  that every client in the Context table applies to its builder, and a
  guard fails when a reqwest client builder in `cli/` production code,
  other than the web page fetcher's, does not apply it.
- Any shared crate introduced for the policy holds only the policy. The
  TLS setup each client crate duplicates (`install_crypto_provider`,
  `bundled_trust_roots`) stays where it is.
- A request's time to return to its caller stays capped by the request
  timeout its client already sets. A `getaddrinfo` call that outlives that
  timeout is not cancelled; its blocking thread finishes on its own (see
  Assumptions).
- The `cli/Cargo.toml` comment on reqwest's `hickory-dns` feature is updated
  to say that macOS builds turn it off per client and why.

## Acceptance Criteria

- [ ] Given a client built through the shared lookup policy on macOS, when
  it requests a host name that the macOS system resolver answers and
  hickory-dns cannot, then the request reaches a local listener. Evidence:
  a test on CI's `macos-latest` runner that fails before the change.
- [ ] Given the same test on CI's `ubuntu-latest` runner, when it runs,
  then it asserts that the policy selects hickory-dns for that target and
  that a client built through it still resolves `localhost` through
  hickory. The test asserts the expectation for the target it runs on, so
  one test covers both runners.
- [ ] Given the production source of `cli/`, when the guard runs on any
  runner, then it fails if any reqwest client builder other than the web
  page fetcher's does not apply the shared lookup policy, and it passes
  for all six builders in the Context table. Evidence: the guard's failing
  output against the pre-change source.
- [ ] Given a macOS machine whose only system nameserver is a zoned
  link-local IPv6 address (shaped like `fe80::1%en0`) and a build that
  carries hickory-resolver 0.26.4, when `accelerator work sync --preview`
  runs against the configured Linear team, then it lists that team's
  issues; and on the pre-change build of the same commit it fails with a
  host-resolution error. Evidence attached to the pull request: the
  machine's `scutil --dns` output (addresses substituted) and both runs'
  output.
- [ ] Given the web page fetcher on CI's `macos-latest` runner, when its
  existing tests in `cli/research-adapters/tests/host_resolver.rs` and
  `cli/research-adapters/tests/bounded.rs` run, then they pass unchanged,
  and the guard above confirms the fetcher's builder is the one exempted.
- [ ] Given `cli/Cargo.toml`, when a reader opens the reqwest declaration,
  then its comment states that hickory-dns is kept for musl and turned off
  per client on macOS, with the reason.
- [ ] `mise run` exits 0.

## Open Questions

- Which host name does the first criterion's test use? hickory reads
  `/etc/hosts`, so a hosts entry does not separate the two resolvers. A
  name answered only by mDNSResponder, such as the runner's own
  `<hostname>.local`, is the leading candidate; planning confirms it on
  `macos-latest` without changing the runner's system or network
  configuration.
- Where does the shared lookup policy live: a small new crate, or an
  existing crate every client already depends on? Planning decides.

## Dependencies

- Blocked by: none.
- Blocks: none.
- Release order: this item should ship in the same release as PP-1081, or
  before it. If PP-1081 is released first, the regression on networks
  whose only nameserver is a zoned link-local address is accepted for that
  window (see Drafting Notes).
- External: reqwest `=0.13.5` (`no_hickory_dns()`), hickory-resolver
  0.26.4's macOS configuration reader, and upstream hickory issue #3713
  (keep the scope id of a link-local nameserver). If #3713 ships, hickory
  could route to the zoned nameserver itself, but this item does not wait
  for it.
- CI: the `macos-latest` and `ubuntu-latest` legs of
  `.github/workflows/main.yml`, which already run the `cli/` unit tests on
  both runners.
- Verification of the fourth criterion needs a macOS machine on a network
  whose only nameserver is a zoned link-local IPv6 address (an IPv6-only
  router that announces its link-local address as the DNS server provides
  one), a build carrying hickory-resolver 0.26.4 (PP-1081 merged, or this
  branch stacked on it), a configured Linear team with valid credentials,
  and Linear's API being up. Owner: Toby Clemson.

## Assumptions

- Losing the time bound on the lookup itself is acceptable for these
  clients. They talk to trusted, configured service hosts, not to arbitrary
  page hosts, and reqwest's request timeout still caps how long the caller
  waits. This rests on reqwest's documented timeout behaviour, which covers
  the whole request including resolution, so no dedicated test is required
  for it.
- macOS builds are dynamically linked against the system libraries, so
  `getaddrinfo` there reaches the system resolver. The musl concern in
  `cli/Cargo.toml` applies only to the Linux builds.

## Technical Notes

- `no_hickory_dns()` behind `#[cfg(target_os = "macos")]`, applied by the
  shared lookup policy, satisfies the requirement. A builder that sets its
  own `dns_resolver`, as the web page fetcher does, is unaffected both by
  reqwest's `hickory-dns` feature and by `no_hickory_dns()`.
- reqwest's blocking client drives an internal runtime. Its `getaddrinfo`
  lookups run on that runtime's blocking threads, so a lookup that hangs
  past the request timeout leaves a thread behind until it returns. This is
  the cost the Assumptions accept.

## Drafting Notes

- Parented under PP-860 (Rust CLI Consolidation and Hardening), not PP-22
  as PP-1081 is: the change spans the tracker clients and the launcher as
  well as the research crates, and PP-22 owns only topic research.
- Kind is `task`, not `bug`: the defect it closes is introduced by
  PP-1081, which has not been released, so no released build exhibits it.
- Scope is macOS only, per the decision of 2026-12-28. Linux handling of
  zoned nameservers in `/etc/resolv.conf` stays out of scope, as in PP-1081.
- Release order is recorded as prose, not a `blocks` edge, at the user's
  direction. The regression window is judged acceptable if it occurs
  because networks whose only nameserver is a zoned link-local address are
  uncommon, and PP-1081 fixes the more common case of a zoned nameserver
  alongside a routable one.
- Treated the scholarly `HttpTransport` as one of the clients to move. It
  sets a per-request deadline but does not cap the lookup itself, so it
  does not need hickory.
- The probe output uses documentation addresses only (`fe80::1%en0`,
  `198.51.100.1`), not the affected network's addresses.

## References

- Related: PP-1081 (Host Lookups Fail When a System Nameserver Is a Zoned
  Link-Local IPv6 Address), PR #355
- Parent: PP-860
- Upstream: hickory-dns issue #3713
- reqwest 0.13.5 `src/dns/hickory.rs` (`new_resolver` Google fallback) and
  `ClientBuilder::no_hickory_dns`
