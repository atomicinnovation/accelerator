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
last_updated: "2026-12-28T00:08:26+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-gkyqkm: macOS HTTP Clients Resolve Hosts Through the System Resolver

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

On macOS, the CLI's reqwest-based HTTP clients that do not need a bounded
lookup should resolve host names through the operating system's resolver
rather than hickory-dns. hickory's macOS configuration reader keeps a zoned
link-local IPv6 nameserver as an unroutable bare address, so on a network
whose only nameserver is such an address these clients cannot resolve any
host, where they resolved before PP-1081. macOS's own resolver handles
scoped, VPN and split DNS correctly. Only the web page fetcher, which needs
a bounded lookup, keeps hickory.

## Context

Every reqwest client in `cli/` resolves through hickory-dns because the
workspace enables reqwest's `hickory-dns` feature (`cli/Cargo.toml`). The
comment there records why: hickory bypasses `getaddrinfo`, so DNS resolves
in the statically linked musl builds.

PP-1081 (PR #355) moved `hickory-resolver` to 0.26.4 so the research CLI's
resolver can be built when the system configuration lists a zoned
link-local IPv6 nameserver. On Apple targets 0.26.4 strips the zone and
keeps the nameserver as a bare address. Without its scope id, macOS cannot
route to a link-local address. A throwaway probe on an affected machine,
whose system configuration read (documentation addresses substituted):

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
is a zoned link-local address, they do not:

- Under hickory 0.26.3 the system configuration failed to load, and
  reqwest 0.13.5's hickory resolver (`src/dns/hickory.rs`, `new_resolver`)
  fell back to Google public DNS, so these clients resolved.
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
(`cli/research-adapters/src/host_resolver.rs`) found through a bounded
hickory lookup and then checked against loopback and private ranges.
`getaddrinfo` cannot be bounded short of abandoning a thread, which is why
that path uses hickory.

reqwest 0.13.5 offers `ClientBuilder::no_hickory_dns()` on both its async
and blocking builders. It turns hickory off for that client, which then
resolves through `getaddrinfo` on a blocking thread. On macOS that goes to
the system resolver (mDNSResponder).

## Requirements

- On macOS, each client in the Context table resolves host names through
  the system resolver, not hickory-dns.
- On every other target, including the musl Linux builds, each of those
  clients keeps resolving through hickory-dns exactly as today.
- The web page fetcher keeps its bounded hickory lookup through
  `DnsHostResolver` and `PinnedResolver` on every target, macOS included.
- The research CLI's `DnsHostResolver` is unchanged.
- The choice of resolver per target is made in one place, or in one
  idiom repeated at every builder, so a new reqwest client in `cli/` follows
  it without its author having to rediscover this defect.
- reqwest's per-request timeouts, which these clients already set, still
  bound every request, the system lookup included.
- The `cli/Cargo.toml` comment on reqwest's `hickory-dns` feature is updated
  to say that macOS builds turn it off per client and why.
- The change is test-driven.

## Acceptance Criteria

- [ ] Given a macOS build, when each client in the Context table is built,
  then it resolves through the system resolver. Evidence: a test, run on
  the macOS CI runner, that fails before the change for every listed client.
- [ ] Given a Linux build (CI's `ubuntu-latest` runner), when each client in
  the Context table is built, then it still resolves through hickory-dns.
  Evidence: the same test, run on the Linux runner, passes before and after
  the change.
- [ ] Given a macOS machine whose only system nameserver is a zoned
  link-local IPv6 address (shaped like `fe80::1%en0`), when
  `accelerator work sync --preview` runs against the configured Linear
  team, then it reaches Linear and no host-resolution error is reported.
  Evidence: the command's output from such a machine, attached to the pull
  request.
- [ ] Given the web page fetcher on macOS, when it fetches a page, then the
  page host is still looked up through `DnsHostResolver` within its bound,
  and the client still connects only to the addresses `PinnedResolver`
  admits. Evidence: the existing tests in
  `cli/research-adapters/tests/host_resolver.rs` and
  `cli/research-adapters/tests/bounded.rs` pass unchanged.
- [ ] Given `cli/Cargo.toml`, when a reader opens the reqwest declaration,
  then its comment states that hickory-dns is kept for musl and turned off
  per client on macOS, with the reason.
- [ ] `mise run` exits 0.

## Open Questions

- Where does a shared helper live, given the Linear, Jira, Shortcut,
  research and launcher crates each keep their own copy of the TLS setup
  today (`install_crypto_provider`, `bundled_trust_roots`)? Planning
  decides between a small shared crate and the same `cfg` idiom repeated
  at each builder.
- How can a test observe which resolver a reqwest client uses? reqwest's
  builder exposes no getter. Options include wrapping the per-target choice
  in a small domain type that the test inspects, or a behavioural test with
  a name only the system resolver answers. Planning picks one that meets
  the first two criteria.

## Dependencies

- Blocked by: none. PP-1081 has made the change that exposes this defect;
  this item does not wait on it to merge.
- Blocks: none.
- External: reqwest `=0.13.5` (`no_hickory_dns()`), hickory-resolver
  0.26.4's macOS configuration reader, and upstream hickory issue #3713
  (keep the scope id of a link-local nameserver). If #3713 ships, hickory
  could route to the zoned nameserver itself, but this item does not wait
  for it.
- Verifying the third criterion needs a macOS machine on a network whose
  only nameserver is a zoned link-local IPv6 address. An IPv6-only router
  that announces its link-local address as the DNS server provides one.
  Owner: Toby Clemson.

## Assumptions

- Accepting a lookup that cannot be bounded is acceptable for these clients.
  They talk to trusted, configured service hosts, not to arbitrary page
  hosts, and reqwest's request timeout still caps each request. Only the
  web page fetcher needs the bound.
- macOS builds are dynamically linked against the system libraries, so
  `getaddrinfo` there reaches the system resolver. The musl concern in
  `cli/Cargo.toml` applies only to the Linux builds.

## Technical Notes

- `no_hickory_dns()` behind `#[cfg(target_os = "macos")]` at each builder,
  or one shared function that applies it, satisfies the requirement. A
  builder that sets its own `dns_resolver`, as the web page fetcher does,
  is unaffected by the feature either way.
- reqwest's blocking client drives an internal runtime. Its `getaddrinfo`
  lookups run on that runtime's blocking threads, so a lookup that hangs
  past the request timeout leaves a thread behind until it returns. This is
  the cost the Assumptions accept.

## Drafting Notes

- Parented under PP-860 (Rust CLI Consolidation and Hardening), not PP-22
  as PP-1081 is: the change spans the tracker clients and the launcher as
  well as the research crates, and PP-22 owns only topic research.
- Kind is `task`: the user-visible behaviour on a normal network does not
  change. Only the resolver path on macOS does.
- Scope is macOS only, per the decision of 2026-12-28. Linux handling of
  zoned nameservers in `/etc/resolv.conf` stays out of scope, as in PP-1081.
- Treated the scholarly `HttpTransport` as one of the clients to move. It
  sets a per-request deadline but does not bound the lookup itself, so it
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
