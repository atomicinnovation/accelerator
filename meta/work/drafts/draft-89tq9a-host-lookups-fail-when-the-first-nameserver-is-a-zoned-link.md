---
type: "work-item"
id: "draft-89tq9a"
title: "Host Lookups Fail When the First Nameserver Is a Zoned Link-Local IPv6 Address"
date: "2026-12-27T20:42:16+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "bug"
priority: "high"
parent: "work-item:PP-22"
tags: ["research", "dns", "ipv6", "macos", "testing"]
last_updated: "2026-12-27T20:42:16+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-89tq9a: Host Lookups Fail When the First Nameserver Is a Zoned Link-Local IPv6 Address

**Kind**: Bug
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

On a macOS network whose resolver lists a link-local IPv6 nameserver with a
zone suffix (for example `fe80::…%en0`), the research CLI cannot resolve any
host: every `research web` lookup fails with `E_WEB_HOST_UNRESOLVED`, and
three `cli/` tests that resolve `localhost` fail even on unmodified `main`.
IPv6-first home and office routers announce exactly such a nameserver, so web
research silently stops working for anyone on one.

## Context

The research CLI's web page source resolves a page's host itself, through
`DnsHostResolver` (`cli/research-adapters/src/host_resolver.rs`), so that it
can bound the lookup and reject loopback and private addresses before any
request is sent. `DnsHostResolver` builds a hickory-dns resolver
(`hickory-resolver` `=0.26.3`, pinned with reqwest's `hickory-dns` feature)
from the host's system DNS configuration on every lookup.

On the network where this was found, the system resolver configuration reads
(read-only inspection; other details omitted):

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

A throwaway probe against the same pinned crates showed:

- `resolv_conf::Config::parse` (0.7.6) reads the zoned address correctly, as
  `V6(fe80::1, Some("en0"))`.
- hickory's `system_conf::read_system_conf()` on macOS fails with
  `failed to parse nameserver address: invalid IP address syntax`, and so
  does `TokioResolver::builder_tokio()`. On Apple targets hickory reads the
  nameservers from SystemConfiguration and parses each with
  `IpAddr::from_str`, which rejects the `%en0` zone; one unparseable
  nameserver fails the whole configuration, the usable IPv4 nameserver
  included.

`DnsHostResolver` maps the builder failure to `ResolveFailure::Unresolved`,
so the failure surfaces as "the page's host did not resolve" for every host,
not only `localhost`.

## Requirements

Reproduction:

1. On macOS, join a network whose first system nameserver is a link-local
   IPv6 address with a zone (`scutil --dns` shows `fe80::…%<interface>`).
2. Run `mise run test:unit:cli --filter 'test(localhost)'`, or run
   `accelerator research web metadata http://localhost:<port>/…` against any
   local server, or fetch any public page through the research CLI.

Expected: `localhost` resolves to loopback addresses (and is then rejected as
loopback by the web source); public hosts resolve through the network's
nameservers.

Actual: every lookup fails as unresolved. The failing tests are
`accelerator-research::fetch_web::localhost_is_rejected_on_the_address_the_real_resolver_answers`,
`research-adapters::host_resolver::localhost_resolves_to_a_loopback_address_carrying_the_port`
and
`research-adapters::host_resolver::a_resolved_address_can_then_be_fetched_from_in_the_same_process`.

Requirements for the fix:

- The research CLI's host resolver resolves hosts on networks whose first
  nameserver is a zoned link-local IPv6 address, on IPv4-only networks, and
  on dual-stack networks.
- An unusable nameserver in the system configuration does not stop the
  resolver from using the usable ones.
- The three tests above pass regardless of the developer's network: their
  outcome must not depend on which nameservers the machine running them has.
- The resolver keeps its existing guarantees: each lookup is bounded as a
  whole, names are looked up fully qualified, and hosts with no ASCII form
  are refused unasked.
- The fix is test-driven: a failing test that reproduces the zoned
  link-local nameserver case without depending on the host's network comes
  first.

## Acceptance Criteria

- [ ] Given a system DNS configuration whose first nameserver is
  `fe80::…%<interface>` and whose second is an IPv4 address, when the
  research CLI resolves a host, then the resolver is built and the lookup is
  answered rather than failing as unresolved.
- [ ] Given a system DNS configuration with only IPv4 nameservers, when the
  research CLI resolves a host, then it resolves exactly as it does today.
- [ ] Given any developer network, when
  `mise run test:unit:cli --filter 'test(localhost)'` runs, then
  `localhost_is_rejected_on_the_address_the_real_resolver_answers`,
  `localhost_resolves_to_a_loopback_address_carrying_the_port` and
  `a_resolved_address_can_then_be_fetched_from_in_the_same_process` pass.
- [ ] A test exercises the zoned link-local nameserver case with a
  controlled configuration, so it fails before the fix and passes after it
  on any machine, including CI's Linux and macOS runners.
- [ ] The existing bounded-lookup, fully-qualified-name and refused-unasked
  tests in `cli/research-adapters/tests/host_resolver.rs` still pass.
- [ ] `mise run` exits 0.

## Open Questions

- Does the same failure occur on Linux, where hickory reads `/etc/resolv.conf`
  through `resolv-conf` and converts the scoped address to a plain `IpAddr`,
  dropping the zone? A link-local nameserver without its scope id cannot be
  reached, but the IPv4 nameserver may still answer.
- Is there a hickory release after 0.26.3 that accepts zoned nameservers on
  Apple targets, and can it move in step with reqwest's pin?

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- The production research CLI is affected, not only the tests: it uses the
  same `DnsHostResolver` (`production_web_adapters` in
  `cli/research-cli/src/main.rs`). If research shows otherwise, this becomes
  a test-only task.
- The fix keeps resolving through hickory with a bounded lookup rather than
  returning to `getaddrinfo`, which the resolver deliberately avoids because
  it cannot be bounded.

## Technical Notes

- Failure point: `TokioResolver::builder_tokio()` in
  `cli/research-adapters/src/host_resolver.rs`, which calls hickory's Apple
  `read_system_conf` (`hickory-resolver-0.26.3/src/system_conf/apple.rs`).
- `hickory-resolver` is exact-pinned in `cli/Cargo.toml` to the version
  reqwest's `hickory-dns` feature resolves; a version change moves with
  reqwest.

## Drafting Notes

- Classified as a bug rather than a test-reliability task because the
  probe shows the production resolver cannot be built on the affected
  network, so web research fails for every host, not only in tests.
- Parented under PP-22 (Topic Research Skillset), which owns the research
  CLI's web source, rather than PP-1024 or PP-1014, which cover CI flakes and
  CI feedback; the failure is network-dependent rather than flaky in CI.
- Priority high: on an affected network the research CLI's web source is
  wholly unusable.
- "Regardless of the developer's network" is read as: no test's pass or fail
  depends on the nameservers of the machine running it.

## References

- Related: PP-22
- Code: `cli/research-adapters/src/host_resolver.rs`,
  `cli/research-adapters/tests/host_resolver.rs`,
  `cli/research-cli/tests/fetch_web.rs`
