---
type: "work-item"
id: "PP-1081"
external_id: "PP-1081"
aliases: ["draft-89tq9a"]
title: "Host Lookups Fail When a System Nameserver Is a Zoned Link-Local IPv6 Address"
date: "2026-12-27T20:42:16+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "bug"
priority: "high"
parent: "work-item:PP-22"
tags: ["research", "dns", "ipv6", "macos", "testing"]
last_updated: "2026-12-27T22:05:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1081: Host Lookups Fail When a System Nameserver Is a Zoned Link-Local IPv6 Address

**Kind**: Bug
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

On macOS, when the system DNS configuration lists a link-local IPv6
nameserver with a zone suffix (for example `fe80::…%en0`), the research CLI
cannot build its DNS resolver, so every page host lookup fails with
`E_WEB_HOST_UNRESOLVED`, and three `cli/` tests that resolve `localhost` fail
even on unmodified `main`. The error is misattributed: it says the page's
host did not resolve, when no lookup was ever sent. IPv6-first home and
office routers announce exactly such a nameserver, so the research CLI's web
source is unusable for anyone on one. The observed case has the zoned
nameserver first; the defect, and this fix, cover it in any position.

## Context

Terms used here: the **page host** is the name in the URL being fetched; the
**machine** is the computer running the CLI, whose system DNS configuration
supplies the nameservers.

The research CLI's web page source resolves the page host itself, through
`DnsHostResolver` (`cli/research-adapters/src/host_resolver.rs`), so that it
can bound the lookup and reject loopback and private addresses before any
request is sent. The production CLI wires in that same resolver
(`production_web_adapters` in `cli/research-cli/src/main.rs`).
`DnsHostResolver` builds a hickory-dns resolver (`hickory-resolver`
`=0.26.3`) from the machine's system DNS configuration on every lookup.

Observed on macOS 26.3 (Apple Silicon); the machine's resolver configuration
reads (read-only inspection; other details omitted):

```
$ cat /etc/resolv.conf
nameserver fe80::1%en0
nameserver 198.51.100.1

$ scutil --dns
resolver #1
  nameserver[0] : fe80::1%en0
  nameserver[1] : 198.51.100.1
  if_index : 14 (en0)
```

Throwaway probes against the pinned crates on that machine showed:

- `resolv_conf::Config::parse` (0.7.6) reads the zoned address correctly, as
  `V6(fe80::1, Some("en0"))`.
- hickory 0.26.3's `system_conf::read_system_conf()` on macOS fails with
  `failed to parse nameserver address: invalid IP address syntax`, and so
  does `TokioResolver::builder_tokio()`. On Apple targets hickory reads the
  nameservers from SystemConfiguration and parses each with
  `IpAddr::from_str`, which rejects the `%en0` zone; one unparseable
  nameserver fails the whole configuration, the usable IPv4 nameserver
  included.
- A hickory resolver answers `localhost.` with `::1` and `127.0.0.1` without
  querying any nameserver, even when its nameserver list is empty or
  unreachable. The three tests therefore fail only because the resolver
  cannot be built, not because a query fails.
- hickory 0.26.4 (published 2026-11-24) strips the zone on Apple targets and
  skips any nameserver it still cannot parse, with a warning. Under 0.26.4
  on the same machine, `read_system_conf()` yields
  [`fe80::1`, `198.51.100.1`], `localhost.` resolves to
  loopback, and public names resolve in milliseconds. It keeps the zoned
  entry as a bare address, keeps the order SystemConfiguration gives, and
  handles a zoned entry in any position.
- A copy of `cli/` with `hickory-resolver` moved to `=0.26.4` passed all 779
  tests of `research-adapters` and `accelerator-research` on the affected
  machine, the three failing tests included.

`DnsHostResolver` maps the builder failure to `ResolveFailure::Unresolved`,
so every page host fails as unresolved, not only `localhost`. Production
impact is confirmed, not assumed.

## Requirements

Reproduction:

1. On macOS, join a network whose system nameservers include a link-local
   IPv6 address with a zone (`scutil --dns` shows `fe80::…%<interface>`).
2. Run
   `mise run test:unit:cli --filter 'test(localhost) | test(a_resolved_address_can_then_be_fetched)'`,
   or run `accelerator research fetch web metadata http://localhost:<port>/`
   against any local server.

Expected: `localhost` resolves to loopback addresses, and the web source then
rejects it as a loopback page host; public page hosts resolve through the
network's usable nameservers.

Actual: every lookup fails as unresolved. The failing tests (reproduced on
unmodified `main` on 2026-12-27) are:

- `accelerator-research` (`cli/research-cli/tests/fetch_web.rs`):
  `fetch_web::localhost_is_rejected_on_the_address_the_real_resolver_answers`
- `research-adapters` (`cli/research-adapters/tests/host_resolver.rs`):
  `host_resolver::localhost_resolves_to_a_loopback_address_carrying_the_port`
- `research-adapters` (`cli/research-adapters/tests/host_resolver.rs`):
  `host_resolver::a_resolved_address_can_then_be_fetched_from_in_the_same_process`

Requirements for the fix:

- The fix moves `hickory-resolver` from `=0.26.3` to `=0.26.4`, a patch
  release within the `0.26` range reqwest `0.13.5` already accepts, so
  reqwest stays where it is. The same change removes the
  `core-foundation@0.9.4` skip from `cli/deny.toml`, which the upgrade
  leaves unused, and regenerates the shipped third-party notices, which
  list hickory 0.26.3.
- The research CLI's resolver is built from the machine's system DNS
  configuration also when that configuration contains a nameserver with a
  zone suffix. Which nameservers hickory keeps, and in what order, is
  hickory 0.26.4's behaviour (see Context) and is not re-specified here.
- On such a machine, public page hosts resolve and `localhost` resolves to
  loopback addresses.
- The three tests above keep exercising the real system-configured resolver
  and are not rewritten to avoid it. They pass on any network once the
  resolver can be built, because `localhost` is answered without a query.
- The resolver keeps its existing guarantees: each lookup is bounded as a
  whole by the caller's limit (`LOOKUP_CAP`, 5 s, in production); names are
  looked up fully qualified; and page hosts with no ASCII form are refused
  without any DNS query being sent ("refused unasked" in the existing
  tests).
- A guard that runs on any machine fails if the `hickory-resolver` version
  resolved in `cli/Cargo.lock` is ever below 0.26.4, so the defect cannot return unnoticed on networks CI does
  not have.
- The fix is test-driven: the three tests above are the failing tests on an
  affected machine, and the guard is shown failing against 0.26.3 before the
  pin moves.

Alternative, only if the patch release is rejected in planning: build the
resolver's nameserver list ourselves from SystemConfiguration, skipping
zoned entries, driven by tests that supply the list. That route would need
its own criteria and is not what this item delivers.

Out of scope:

- Querying a link-local nameserver with its scope id preserved: hickory's
  nameserver configuration holds a bare IP address, and carrying a scope is
  an open upstream design question.
- Linux-specific handling of zoned nameservers in `/etc/resolv.conf`, where
  hickory takes a different path; any defect there is a follow-up item.
- Upgrading reqwest.
- Making unrelated tests independent of the machine's network.

## Acceptance Criteria

- [x] Given a macOS machine whose system nameservers are
  [`fe80::…%en0`, an IPv4 address], when
  `mise run test:unit:cli --filter 'test(localhost) | test(a_resolved_address_can_then_be_fetched)'`
  runs, then the three tests named in Requirements run and pass. Evidence:
  the `scutil --dns` nameserver lines, the failing summary from unmodified
  `main` and the passing summary after the change, both captured on that
  machine and attached to the pull request.
- [x] Given that same machine, when
  `accelerator research fetch web metadata http://localhost:<port>/` runs
  against a local server, then it fails with
  `E_WEB_HOST_REJECTED: the page's host is a loopback address`, not
  `E_WEB_HOST_UNRESOLVED`. Evidence attached as above.
- [x] Given that same machine, when
  `accelerator research fetch web metadata https://example.org/` runs, then
  it exits 0, prints the page's metadata and completes in under 2 s, measured
  with `time`; a lookup stalled on the bare link-local nameserver would
  push it past that. Evidence attached as above.
- [x] Given that same machine, when a command that uses one of the CLI's
  other reqwest-based clients against a public host runs (for example
  `accelerator work sync --push-only --preview`), then it exits 0 in under
  5 s, measured with `time`. Evidence attached as above.
- [x] Given CI's Linux and macOS runners, which have no zoned nameserver,
  when `test:unit:cli` runs, then the three tests still pass. This is a
  regression check only, not verification of the fix.
- [x] Given `cli/Cargo.lock` resolving `hickory-resolver` to 0.26.3, when
  the dependency guard runs on any machine (CI included), then it fails
  naming the minimum 0.26.4; and given 0.26.4, it passes. Evidence: the
  guard's failing output against 0.26.3, captured before the pin moves and
  attached to the pull request.
- [x] The existing bounded-lookup, fully-qualified-name and refused-unasked
  tests in `cli/research-adapters/tests/host_resolver.rs` still pass.
- [x] `mise run` exits 0.

## Open Questions

- Does Linux show a related failure, where hickory reads `/etc/resolv.conf`
  through `resolv-conf` and converts the scoped address to a bare `IpAddr`,
  dropping the zone? Out of scope here; answering it decides whether a
  follow-up item is raised and linked to this one.

## Dependencies

- Blocked by: none. hickory 0.26.4 is already published, no upstream
  release is awaited, and the codebase research that chose the patch
  release is complete (see References).
- Blocks: no work item. As a consequence, though, on an affected macOS
  network `mise run` fails on unmodified `main`, so work done on such a
  network cannot reach the definition of done until this is fixed.
- External: `hickory-resolver`, exact-pinned in `cli/Cargo.toml` within
  the `0.26` range reqwest `=0.13.5`'s `hickory-dns` feature accepts, so
  reqwest stays where it is. The lockfile update also moves `hickory-net`
  and `hickory-proto` to 0.26.4, `system-configuration` to 0.8.0 and
  `prefix-trie` to 0.10.2. It adds one crate, `array-const-fn-init` 0.1.1
  (a proc-macro `prefix-trie` 0.10 needs, `MIT/Apache-2.0`), and removes
  the `core-foundation` 0.9.4 package; the move to `core-foundation` 0.10
  alone makes the `core-foundation@0.9.4` skip in `cli/deny.toml` unused.
- Affected consumers: the CLI's other HTTP clients share the pin through
  reqwest's `hickory-dns` feature. On affected machines they will read the
  machine's nameservers instead of falling back to a public resolver. That
  is expected and wanted: they follow the network's DNS like the research
  resolver does.
- Other macOS changes in hickory 0.26.4's configuration reader, which
  every hickory-backed client takes: it keeps the zone-stripped link-local
  address without its scope id, which macOS cannot route to; it applies
  the dynamic store's `ServerPort` to every nameserver, so a VPN's local
  DNS proxy on a port other than 53 is now queried on that port; and it
  skips a nameserver it cannot parse, where 0.26.3 failed the whole
  configuration. On a network whose only nameserver is a zoned link-local
  address the configuration now loads with that one unroutable
  nameserver, so reqwest's Google fallback no longer runs and its clients
  can fail where they used to resolve. Whether to handle that case is a
  follow-up decision raised in review of PR #355.
- Verification of the first three criteria needs a macOS machine on a
  network that announces a zoned link-local nameserver. The author's network
  does (owner: Toby Clemson); any IPv6-first home router that advertises
  its link-local address as the DNS server is a fallback. CI (`.github/workflows/main.yml`, `ubuntu-latest` and
  `macos-latest`) provides only the regression check.

## Assumptions

- The fix keeps resolving through hickory with a bounded lookup rather than
  returning to `getaddrinfo`, which the resolver deliberately avoids because
  it cannot be bounded.
- The bare link-local address hickory 0.26.4 keeps does not slow lookups
  noticeably, because the remaining nameservers answer; the probe saw public
  names resolve in 7 to 12 ms under 0.26.4, and the third and fourth
  criteria check it on the affected machine.

## Technical Notes

- Failure point: `TokioResolver::builder_tokio()` in
  `cli/research-adapters/src/host_resolver.rs`, which calls hickory's Apple
  `read_system_conf` (`hickory-resolver-0.26.3/src/system_conf/apple.rs`).
- Upstream: hickory-dns PR #3668 (skip unparseable nameservers on Apple
  targets) and PR #3765 (strip the zone from link-local nameservers), both
  in 0.26.4; issue #3713 tracks carrying a scope id.
- reqwest's own hickory resolver, used by the CLI's other HTTP clients,
  falls back to a public resolver when the system configuration cannot be
  read, so those clients are not affected in the same way.

## Drafting Notes

- Classified as a bug rather than a test-reliability task because the
  probe shows the production resolver cannot be built on the affected
  network, so web research fails for every page host, not only in tests.
- Parented under PP-22 (Topic Research Skillset), which owns the research
  CLI's web source, rather than PP-1024 or PP-1014, which cover CI flakes and
  CI feedback; the failure is network-dependent rather than flaky in CI.
- Priority high: on an affected network the research CLI's web source is
  wholly unusable.
- Chose the hickory patch release over a fix of our own: it is published,
  within reqwest's range, and the patched copy passed both crates' suites
  on the affected machine. The criteria therefore assert on outcomes and on
  the minimum version, not on hickory's internal nameserver handling.

## References

- Related: PP-22
- Codebase research: `meta/research/codebase/2026-12-27-draft-89tq9a-zoned-link-local-nameserver-resolver.md`
- Reviews: `meta/reviews/work/draft-89tq9a-host-lookups-fail-when-the-first-nameserver-is-a-zoned-link-review-1.md`
- Code: `cli/research-adapters/src/host_resolver.rs`,
  `cli/research-adapters/tests/host_resolver.rs`,
  `cli/research-cli/tests/fetch_web.rs`, `cli/research-cli/src/main.rs`
- Upstream: https://github.com/hickory-dns/hickory-dns/pull/3668,
  https://github.com/hickory-dns/hickory-dns/pull/3765,
  https://github.com/hickory-dns/hickory-dns/issues/3713
