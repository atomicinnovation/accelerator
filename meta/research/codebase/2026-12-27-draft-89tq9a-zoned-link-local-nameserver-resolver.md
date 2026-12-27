---
type: "codebase-research"
id: "2026-12-27-draft-89tq9a-zoned-link-local-nameserver-resolver"
title: "Why the research CLI's DNS resolver fails on a zoned link-local IPv6 nameserver, and how to fix it"
date: "2026-12-27T21:00:26+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1081"
parent: "work-item:PP-1081"
topic: "Why the research CLI's DNS resolver fails on a zoned link-local IPv6 nameserver, and how to fix it"
tags: ["research", "codebase", "research-adapters", "research-cli", "hickory", "dns", "ipv6", "macos"]
revision: "b1e8bba88af5ad6f53ec9153543db2e1840bca5f"
repository: "accelerator"
last_updated: "2026-12-27T21:00:26+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Why the research CLI's DNS resolver fails on a zoned link-local IPv6 nameserver, and how to fix it

**Date**: 2026-12-27T21:00:26+00:00
**Author**: Toby Clemson
**Git Commit**: b1e8bba88af5ad6f53ec9153543db2e1840bca5f (`main@origin`)
**Branch**: `ipv6-resolver` workspace, based on `main@origin`
**Repository**: accelerator

## Research Question

For work item PP-1081: how is the research CLI's DNS host resolver
built? Why does it fail on a macOS network whose system nameservers include
a zoned link-local IPv6 address (`fe80::…%en0`)? Is production affected, or
only the tests? What are the candidate fixes?

## Summary

- **Root cause (high confidence, reproduced):** `DnsHostResolver` builds a
  hickory resolver from the machine's system DNS configuration on every
  lookup (`TokioResolver::builder_tokio()`). In `hickory-resolver` 0.26.3 on
  Apple targets, `read_system_conf` parses every SystemConfiguration
  `ServerAddresses` entry with `IpAddr::from_str`. That rejects the `%en0`
  zone, and the `?` fails the whole configuration, the usable IPv4
  nameserver included. The builder error becomes `ResolveFailure::Unresolved`,
  and then `E_WEB_HOST_UNRESOLVED`, for **every** page host. No DNS query is
  ever sent.
- **Production is affected.** On the affected machine, the `main` build of
  `accelerator-research fetch web metadata https://example.org/` fails in
  45 ms with `E_WEB_HOST_UNRESOLVED`. The same command built against
  hickory 0.26.4 prints the page's metadata in 165 ms. The DOI fetch's
  redirect-host resolution goes through the same resolver, and there a
  resolve failure silently ends the chain.
- **Only the research web source is affected.** The CLI's other HTTP
  clients (scholarly APIs, launcher, Jira, Linear, Shortcut) resolve
  through reqwest's own hickory resolver. reqwest falls back to Google
  public DNS when the system configuration cannot be read, which hides the
  defect there. octocrab does not use reqwest.
- **The tests are not wrong.** A hickory resolver answers `localhost.` from
  its built-in local names, without querying any nameserver. The three
  tests fail only because the resolver cannot be built. Once it can be
  built, they pass on any network.
- **Upstream has fixed it in 0.26.4** (published 2026-11-24): the zone is
  stripped and unparseable entries are skipped with a warning (hickory-dns
  PRs #3668 and #3765). reqwest 0.13.5 accepts `hickory-resolver = "0.26"`,
  so moving the exact pin to `=0.26.4` needs no reqwest change. With the
  pin moved, a copy of `cli/` passed all 779 tests of `research-adapters`
  and `accelerator-research` on the affected machine, the three failing
  tests included.
- **Recommended fix:** move the pin to `=0.26.4`. Remove the now-unused
  `core-foundation@0.9.4` deny skip, regenerate the third-party notices,
  and add a lock-reading guard in the style of
  `tests/integration/deny/test_vcs_library_graph.py` so the minimum version
  cannot regress unnoticed.

## Detailed Findings

### The evidence: the machine's resolver configuration

Read-only inspection, nameserver lines only. The addresses throughout this
document are redacted: the real link-local address (whose interface
identifier derives from the router's MAC address) is shown as `fe80::1%en0`,
and the router's private IPv4 address as the documentation address
`198.51.100.1`. Their form and order are as observed.

```
$ cat /etc/resolv.conf
nameserver fe80::1%en0
nameserver 198.51.100.1

$ scutil --dns
resolver #1
  nameserver[0] : fe80::1%en0
  nameserver[1] : 198.51.100.1
  if_index : 14 (en0)
  reach    : 0x00020002 (Reachable,Directly Reachable Address)
```

macOS 26.3, Apple Silicon. The router announces its link-local address as
the DNS server, which is typical of IPv6-first home routers (RDNSS or
DHCPv6).

### How the resolver is built

- `cli/research-adapters/src/host_resolver.rs:20-46`: `DnsHostResolver`.
  `lookup_name` returns `None` for a host with no ASCII form, which gives
  `ResolveFailure::Refused` (line 29). Otherwise, inside `bounded_lookup`,
  it calls `TokioResolver::builder_tokio()` (line 31), which reads the system
  configuration through the `system-config` feature. It then applies
  `resolver_opts(within)` (`timeout = within`, `attempts = 1`, lines 77-82),
  builds, and calls `lookup_ip`. **A failure at any of these three steps
  becomes `ResolveFailure::Unresolved`** (lines 31-39).
- `host_resolver.rs:50-54`: names are made fully qualified so no search
  domain is appended.
- `host_resolver.rs:66-73` and `cli/research-adapters/src/bounded.rs:20-31`:
  the whole lookup runs on a fresh current-thread runtime under
  `tokio::time::timeout`, so it is bounded as a whole.
- A new resolver is built for each lookup, so no state is shared across
  researcher processes. That also means the system configuration is re-read
  every time.

### How the web source uses it

- `cli/research-cli/src/main.rs:573-578`: `production_web_adapters()` wires
  `DnsHostResolver` with `HttpPageTransport`. Two commands use it: `fetch web
  metadata` (`main.rs:408`, then `web_command.rs:24-41`) and the DOI fetch's
  tie to the publisher page (`main.rs:442`, then `fetch_command.rs:261-283`).
- `cli/research/src/sources/web/fetch.rs`:
  - `LOOKUP_CAP` is 5 s (line 29).
  - `admitted_addresses` (lines 325-348) maps `Unresolved` to
    `WebFailure::Unresolved` and `Refused` to `WebFailure::Refused` (lines
    332-337). It then classifies every address and rejects loopback,
    private, link-local, reserved and unspecified reach as
    `WebFailure::HostRejected`.
  - `fetch_page_metadata` (lines 229-258) resolves on every redirect hop.
  - `redirect_hosts` (lines 266-312) ends the DOI chain silently on any
    failure.
- `cli/research-adapters/src/page_transport.rs:54-63, 122-159`: each request
  builds a reqwest client whose only resolver is `PinnedResolver`. It
  answers the admitted name with the admitted addresses and nothing else,
  so reqwest's built-in hickory never resolves for the web source. All of
  the web source's DNS goes through `DnsHostResolver`.
- The `test-loopback` stand-in (`cli/research-cli/src/loopback.rs:181-215`)
  intercepts only the one name in `ACCELERATOR_RESEARCH_TEST_RESOLVE`, and
  passes every other host to the real `DnsHostResolver`.
  `cli/research-cli/tests/support/mod.rs:580` removes that variable for
  `fetch_web.rs:137-149`, so
  `localhost_is_rejected_on_the_address_the_real_resolver_answers`
  exercises the real resolver end to end.

### Why it fails: hickory 0.26.3's Apple system-configuration reader

`hickory-resolver-0.26.3/src/system_conf/apple.rs` reads
`State:/Network/Global/DNS` from SystemConfiguration. For each entry in
`ServerAddresses`:

```rust
let addr = IpAddr::from_str(&Cow::from(&*n))
    .map_err(|e| format!("failed to parse nameserver address: {e}"))?;
```

`IpAddr::from_str("fe80::1%en0")` fails, because std
parses no zone. The `?` returns from `read_system_conf`, so nothing is
configured. The probe reproduced it on the affected machine:

```
hickory read_system_conf error: failed to parse nameserver address: invalid IP address syntax
builder_tokio error: protocol error: failed to parse nameserver address: invalid IP address syntax
```

In the same probe, `resolv_conf::Config::parse` (0.7.6) read the zoned
address fine (`V6(fe80::1, Some("en0"))`). The Apple path
does not use `resolv-conf`, though.

**On Linux,** `system_conf/unix.rs` reads `/etc/resolv.conf` through
`resolv-conf` and maps each `ScopedIp` to `IpAddr` with
`NameServerConfig::udp_and_tcp(ip.into())` (line 62). `From<ScopedIp> for
IpAddr` (`resolv-conf-0.7.6/src/ip.rs:106-113`) drops the scope. So on Linux
the resolver **does build**. The link-local entry is kept without its
scope and the other nameservers still answer. That was inferred from the
code; there was no Linux machine on such a network to try it on. Linux is
not affected by the build failure.

### Why the three tests fail, and why they will be network-independent once it builds

Probe resolvers built from explicit nameserver lists with hickory 0.26.3
gave:

| Nameservers | `localhost.` | `example.org.` |
|---|---|---|
| none | `[::1, 127.0.0.1]` in 0.1 ms | `NoConnections` |
| `192.0.2.1` (unreachable) | `[::1, 127.0.0.1]` in 0.02 ms | `Timeout` |
| `198.51.100.1` (router) | `[::1, 127.0.0.1]` in 0.05 ms | 4 addresses |

hickory answers `localhost.` from its built-in local names (RFC 6761)
before it queries any nameserver. So
`localhost_resolves_to_a_loopback_address_carrying_the_port`,
`a_resolved_address_can_then_be_fetched_from_in_the_same_process` and
`localhost_is_rejected_on_the_address_the_real_resolver_answers` depend on
the network only through whether the resolver can be built. They do not
need to be rewritten to use a controlled resolver.

Reproduced on unmodified `main`:

```
$ mise run test:unit:cli --filter 'test(localhost) | test(a_resolved_address_can_then_be_fetched)'
  PASS research::web_fetch localhost_is_resolved_like_any_name_and_rejected_on_its_address
  FAIL accelerator-research::fetch_web localhost_is_rejected_on_the_address_the_real_resolver_answers
  FAIL research-adapters::host_resolver a_resolved_address_can_then_be_fetched_from_in_the_same_process
  FAIL research-adapters::host_resolver localhost_resolves_to_a_loopback_address_carrying_the_port
  Summary 4 tests run: 1 passed, 3 failed
```

### Production impact

The production impact was reproduced with the `main` build of the research
binary on the affected machine:

```
$ accelerator-research fetch web metadata https://example.org/
E_WEB_HOST_UNRESOLVED: the page's host did not resolve       (0.045 s)
```

The 45 ms runtime shows that no query was attempted. With hickory 0.26.4
(see below), the same command prints
`{"status":"ok","metadata":{"accessed":"2026-12-27"}}` in 0.165 s. So
`/research-topic`'s web profile, and DOI publisher-page ties, fail for every
page on such networks. The error message also blames the page host when the
real fault is the machine's resolver configuration.

### The CLI's other HTTP clients

There is exactly one reqwest in `cli/Cargo.lock` (0.13.5), so its
`hickory-dns` feature is unified into every reqwest client in the
workspace. The production clients that don't override DNS are:

- `research-adapters/src/transport.rs:66-71`, for OpenAlex, arXiv and
  Crossref
- `launcher/src/launch/outbound/resolve/fetcher.rs:269-276`
- `jira-client/src/transport.rs:80-89`
- `linear-client/src/transport.rs:109-118` and `src/upload.rs:72-82`
- `shortcut-client/src/transport.rs:130-139`

reqwest builds its resolver with `new_resolver()` in
`reqwest-0.13.5/src/dns/hickory.rs:56-68`. That calls `builder_tokio()` and,
**on failure, falls back to `ResolverConfig::udp_and_tcp(&GOOGLE)`** with a
debug log. So today these clients work on the affected network by querying
Google public DNS, which ignores local DNS: split-horizon names and
networks that block outbound public DNS would fail. After the bump they
will read the machine's nameservers. `github/src/octocrab_client.rs` uses
octocrab 0.54.1, which depends on hyper rather than reqwest, and is
unaffected.

### hickory 0.26.4 and the patched copy

- `hickory-resolver-0.26.4/src/system_conf/apple.rs` (downloaded from
  crates.io and inspected) splits each entry at `%` and keeps the base
  address. Anything that still does not parse is logged with `warn!` and
  skipped (`continue`). This comes from upstream PR #3668 ("skip nameservers
  with unparseable IPs instead of failing the whole load", merged
  2026-05-14) and PR #3765 ("parse scoped link-local nameservers on macOS",
  merged 2026-07-01). Issue #3713, still open, tracks carrying a scope id
  in `NameServerConfig`.
- Probe with 0.26.4 on the affected machine: `read_system_conf()` gives
  `[fe80::1, 198.51.100.1]`. `localhost.` resolves to
  loopback in 0.04 ms, `example.org.` in 12 ms and `github.com.` in 7 ms.
  The unscoped link-local entry causes no noticeable delay.
- The patched copy: `cli/` was copied to the scratchpad, the pin was set to
  `=0.26.4` and `cargo update -p hickory-resolver --precise 0.26.4` was run.
  The lock then moved `hickory-net`, `hickory-proto` and `hickory-resolver`
  to 0.26.4, `system-configuration` 0.7.0 to 0.8.0,
  and `prefix-trie` 0.8.4 to 0.10.2, and added `array-const-fn-init`
  0.1.1, a proc-macro `prefix-trie` 0.10 needs. `core-foundation` is left
  only at 0.10.1. Then
  `cargo nextest run -p research-adapters -p accelerator-research --all-features`
  ran 779 tests: 779 passed, 1 skipped, the three formerly failing tests
  included.

## Candidate Fixes

1. **Move `hickory-resolver` to `=0.26.4` (recommended).** This is a
   one-line pin change plus the lockfile, and reqwest stays at `=0.13.5`.
   The same change also needs to:
   - remove `{ crate = "core-foundation@0.9.4", … }` from `cli/deny.toml:156`,
     which no longer matches anything because system-configuration 0.8 uses
     core-foundation 0.10. cargo-deny reports a skip that matches nothing.
   - regenerate `licenses/accelerator-third-party-notices.txt`, which lists
     hickory 0.26.3 (lines 4711, 4738, 4765) and ships in the release.
     `cli/licence-audit/new-trees.txt` still carries a stale hickory 0.25.2
     snapshot.
   - reword the pin comment in `cli/Cargo.toml:93-96`. It says the pin
     "moves in the same change as reqwest". It moves with the hickory
     version reqwest *resolves*, which is not always a reqwest bump.

   Advantages: it fixes the research resolver and gives the other clients
   real local DNS. It adds no code of ours and one transitive crate
   (`array-const-fn-init`, `MIT/Apache-2.0`). Disadvantages: the
   bare link-local address stays in the list. It is harmless where another
   nameserver answers, as measured, but it is unscoped, so on a network
   whose only nameserver is the zoned one, lookups fail. The fix also lives upstream, so it
   needs a regression guard.
2. **A guard so the minimum cannot regress.** Add it alongside fix 1. The
   precedent is `tests/integration/deny/test_vcs_library_graph.py:56-58,
   188-195, 253-264`, which regex-parses `cli/Cargo.lock` and asserts gix
   and jj-lib resolve to their pinned release lines. It runs under
   `test:integration:deny` on every machine.
   `tests/integration/deny/test_bundled_trust_roots.py:96-131` shows the
   `tomllib` lock-parsing variant, with an inline-lock negative self-test.
   That self-test is the natural way to show the guard failing against
   0.26.3, which strict TDD needs. `cli/deny.toml` has no version-requirement
   bans today, so a cargo-deny ban would be a new pattern.
3. **Build the nameserver list ourselves (fallback only).** Read
   SystemConfiguration, or `resolv-conf` on Linux, in our own code. Skip or
   strip zoned entries, and pass the result to
   `TokioResolver::builder_with_config`. A test could supply the list, so
   the defect would be reproducible on CI. But it duplicates hickory's
   platform code, adds Apple-specific code to `research-adapters`, and
   `system-configuration` would become a direct dependency. Only worth it
   if the patch release is rejected.
4. **Fall back when the system configuration cannot be read.** Either
   build with an empty nameserver list (`localhost` still resolves, and
   everything else fails), or use a public resolver as reqwest does. The
   first only makes the tests pass; production stays broken. The second
   leaks every researched page host to a third party and ignores local DNS.
   Both are rejected.
5. **Resolve `localhost` without the resolver, or point the tests at a
   controlled resolver.** This makes the tests green and leaves production
   broken. It would also weaken the property
   `localhost_is_rejected_on_the_address_the_real_resolver_answers` pins:
   names are always resolved, never guessed (`fetch.rs:321-324`). Rejected.
6. **Preserve the scope id and query the link-local nameserver properly.**
   hickory's `NameServerConfig` holds a bare `IpAddr`. Upstream issue #3713
   is open. Not possible today.

## Code References

- `cli/research-adapters/src/host_resolver.rs:20-46`: `DnsHostResolver`;
  `builder_tokio()` at line 31, with every failure mapped to `Unresolved`.
- `cli/research-adapters/src/host_resolver.rs:66-82`: `bounded_lookup`
  and `resolver_opts`.
- `cli/research-adapters/src/bounded.rs:20-31`: the whole-lookup timeout.
- `cli/research-adapters/src/page_transport.rs:54-63, 122-159`: the
  `PinnedResolver`-only reqwest client.
- `cli/research/src/sources/web/fetch.rs:29, 34-55, 216-258, 266-348`:
  `LOOKUP_CAP`, the `HostResolver` port, per-hop resolution, failure mapping
  and address admission.
- `cli/research-cli/src/main.rs:408, 442, 573-593`: the production wiring
  and the `test-loopback` selection.
- `cli/research-cli/src/loopback.rs:181-215`: the stand-in resolver, which
  delegates every other host to the real one.
- `cli/research-cli/tests/fetch_web.rs:137-149` and
  `cli/research-cli/tests/support/mod.rs:580`: the end-to-end localhost test
  through the real resolver.
- `cli/research-adapters/tests/host_resolver.rs:40-51, 86-113`: the two
  failing adapter tests.
- `cli/Cargo.toml:76-100`: the reqwest and hickory pins and their comments.
- `cli/deny.toml:113, 156`: `multiple-versions = "deny"` and the
  `core-foundation@0.9.4` skip.
- `tests/integration/deny/test_vcs_library_graph.py:56-58, 188-195,
  253-264`: the lock-reading release-line guard precedent.
- `licenses/accelerator-third-party-notices.txt:4711, 4738, 4765`: hickory
  0.26.3 entries.
- External: `hickory-resolver-0.26.3/src/system_conf/apple.rs` (the failing
  parse), `hickory-resolver-0.26.4/src/system_conf/apple.rs` (the fix),
  `hickory-resolver-0.26.x/src/system_conf/unix.rs:58-63` (Linux, scope
  dropped), `resolv-conf-0.7.6/src/ip.rs:106-113`, and
  `reqwest-0.13.5/src/dns/hickory.rs:56-68` (the Google fallback).

## Architecture Insights

- The web source is built as a port and adapters. `HostResolver` and
  `PageTransport` are ports in `research`, and `DnsHostResolver` and
  `HttpPageTransport` are adapters in `research-adapters`. Pinning the
  transport to admitted addresses makes `DnsHostResolver` the only place
  where the web source resolves names. That is good for SSRF defence, and
  it is also why one configuration-read failure takes out the whole source.
- Building a resolver per lookup means the system configuration is re-read
  on every call. A network change mid-session is picked up, and a bad entry
  fails every call.
- The repo deliberately avoids `getaddrinfo` twice: in the launcher, for
  musl static builds (reqwest `hickory-dns`), and in the research resolver,
  for a bounded lookup. Both now depend on hickory's per-platform
  system-configuration readers, so hickory's platform bugs are this repo's
  bugs.
- The research resolver fails closed (no fallback DNS), while reqwest fails
  open (Google DNS). The difference is why only the research source broke.

## Historical Context

- `meta/plans/2026-10-24-PP-936-structured-source-metadata.md` (around
  L1333-1369, L1801): introduced `DnsHostResolver`, chose hickory for the
  bounded lookup over `getaddrinfo`, and exact-pinned it to the version
  reqwest resolves so one copy enters the graph.
- `meta/reviews/plans/2026-10-24-PP-936-structured-source-metadata-review-1.md`
  (L78-81, L392, L626-665, L688): the debate over hickory versus std, and
  the whole-lookup timeout fix.
- `meta/plans/2026-07-03-PP-185-launcher-and-git-style-dispatch.md`
  (L273-293): why reqwest's `hickory-dns` feature is on (musl), and why
  reqwest is exact-pinned.
- `meta/prs/171-description.md` (L74, L125): hickory pinned to reqwest's
  version; deny advisory carve-outs.
- No ADR in `meta/decisions` covers DNS resolution.

## Related Research

- `meta/research/codebase/2026-10-24-PP-936-structured-source-metadata.md`
- `meta/research/codebase/2026-07-03-PP-185-launcher-and-git-style-dispatch.md`

## Open Questions

- **Linux on a zoned link-local network:** the resolver builds there, per
  the code, but whether the unscoped link-local entry delays lookups was
  not measured. That is for a follow-up item if it matters.
- **Exact deny lane output after removing the skip:** the patched copy ran
  only the two crates' test suites, not `test:integration:deny`, the
  licence audit or the full `mise run`. Planning should include running
  them.
- **Logging:** 0.26.4 logs skipped nameservers with `warn!` through
  `tracing`. Whether the research CLI's subscriber surfaces that on stderr,
  where it would disturb byte-exact stderr assertions, was not checked. The
  zone-stripped entry is not skipped, so the warning is not expected on this
  network.
