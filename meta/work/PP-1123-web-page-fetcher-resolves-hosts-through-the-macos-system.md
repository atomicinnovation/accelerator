---
type: "work-item"
id: "PP-1123"
external_id: "PP-1123"
aliases: ["draft-qb91gv"]
title: "Web Page Fetcher Resolves Hosts Through the macOS System Resolver"
date: "2026-12-30T07:19:34+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-22"
blocked_by: ["work-item:PP-1084"]
relates_to: ["work-item:PP-1081"]
tags: ["cli", "dns", "macos", "research", "security"]
last_updated: "2026-12-30T07:19:34+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1123: Web Page Fetcher Resolves Hosts Through the macOS System Resolver

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

On macOS, the web page fetcher of the research tool should look host names up
through the system resolver that PP-1084 adds, instead of through its own
hickory-dns lookup. The fetcher refuses pages on loopback, private and other
non-public addresses, and that refusal is a security boundary: the URLs it is
given, and the redirects it follows, come from untrusted web content. This item
changes where the addresses come from and must leave the boundary exactly as
strict as it is now.

**Deferred.** 2026-12-30 (UTC): the user decided to defer this item to a later
run. It stays a draft, not yet reviewed, until that run picks it up.

## Context

- 2026-12-30 (UTC): the user decided that the page fetcher keeps its hickory
  lookup in PP-1084, and that a follow-up item, this one, moves it to the macOS
  system resolver, because its address check is a security boundary and deserves
  its own review.

Why move it: hickory-resolver 0.26.4 drops the zone of a link-local IPv6
nameserver. On a Mac whose only nameserver is such an address (shaped like
`fe80::1%en0`) every page fetch fails with `E_WEB_HOST_UNRESOLVED`. PP-1084
fixes this for the other six HTTP clients by asking mDNSResponder, the system
DNS daemon, through Apple's `dns_sd` API, and leaves the page fetcher failing.

### How the boundary works today

| Step | Code | What it guarantees |
|---|---|---|
| Resolve | `DnsHostResolver`, `cli/research-adapters/src/host_resolver.rs` | One lookup per hop, fully qualified, bounded in time, with no shared cache |
| Check | `admitted_addresses`, `cli/research/src/sources/web/fetch.rs` | Every address found must be public, or the whole host is refused; an address literal is checked the same way |
| Classify | `classify_address`, `cli/network/src/host_reach.rs` | Loopback, private, link-local, reserved and unspecified are not public; IPv4 addresses embedded in IPv6 forms are unwrapped first |
| Connect | `HttpPageTransport` and `PinnedResolver`, `cli/research-adapters/src/page_transport.rs` | The client can connect only to the addresses just checked: its only resolver answers with them, and proxies, automatic redirects and idle connections are off |
| Redirect | `fetch_page_metadata` and `redirect_hosts`, `cli/research/src/sources/web/fetch.rs` | Each redirect is a new hop that goes through every step above |

The name is looked up once and the connection uses that answer. A server that
answers a second lookup differently (DNS rebinding) therefore gains nothing,
because there is no second lookup.

### What the system resolver changes

hickory asks the nameservers in the system configuration. The system resolver
also answers `.local` names over multicast DNS, and names that only a VPN's or
another interface's nameservers know (split DNS). Names that are unresolved
today begin to resolve, many of them to addresses inside a private network. The
address check becomes the only thing between those hosts and a page fetch,
where until now a failed lookup also stopped it.

## Requirements

**The address check**

- Every address the client can connect to has been classified by
  `classify_address` in the same hop, before the connection starts. No code path
  connects to an address that has not been.
- There is no gap between the check and the connection: a hop makes one lookup,
  and the connection is pinned to that lookup's answer. Nothing resolves the
  name again, neither the HTTP client, its fallback, nor a retry.
- The page client keeps `PinnedResolver`. It must not take PP-1084's host lookup
  policy as its own lookup, because that would resolve the name a second time,
  unchecked. The system resolver replaces only the lookup inside
  `DnsHostResolver`.
- One non-public address among those found refuses the whole host, as today.
- When the system resolver returns one address family because the other stayed
  silent (PP-1084's grace period), only the returned addresses are checked and
  pinned. An answer that arrives later is discarded and never connected to.
- A redirect gets a new lookup, a new check and a new pin, for a page fetch and
  for the redirect chain that `redirect_hosts` follows alike.
- The scope id that the system resolver keeps on a link-local address does not
  change its classification: the address is refused.

**Names that begin to resolve**

- `.local` names, VPN names and other split-DNS names are looked up like any
  other and judged on their addresses alone. No name is trusted for its form or
  for the resolver that answered it.
- Such a name on a loopback, private, link-local, carrier-grade NAT or other
  reserved address is refused, with `E_WEB_HOST_REJECTED` where it was
  `E_WEB_HOST_UNRESOLVED`. The message still names no URL, host or address.
- `localhost` and names under it, which PP-1084's resolver answers itself with
  loopback addresses, are refused.
- Names stay fully qualified. mDNSResponder adds the machine's search domains
  to a single-label name, so the trailing dot that `lookup_name` adds must reach
  it; `wiki` must never become a host in the machine's own domain.

**Platforms and fallback**

- The system resolver is used on macOS only (`target_os = "macos"`). Every other
  target keeps the present hickory lookup, with its options, unchanged. The musl
  release builds need it, because hickory bypasses `getaddrinfo`.
- There is no fallback between resolvers. When the system daemon is absent or
  its socket is denied, the host is unresolved. Asking hickory or a public
  nameserver instead could give a different answer from the one the system
  would give.
- The lookup stays within the bound each hop passes to it, and a stalled lookup
  delays neither the fetch's deadline nor the command's exit.

**Access to the resolver**

- PP-1084 keeps its macOS resolver private to its HTTP client crate. This item
  exposes the smallest lookup that `research-adapters` needs, without making the
  `dns_sd` binding public or letting other code get a client that skips the
  lookup policy. The crate's public API snapshot shows the addition.
- PP-1084's lookup policy guard keeps `page_transport.rs` as its one exemption.

**Review**

- The change has a review of its own for the security boundary, separate from
  the ordinary code review, against the list in this section.

Out of scope:

- Changing which addresses count as public, unless the planning check below
  finds one that the move newly exposes.
- An allow list for private or internal pages.
- The six clients PP-1084 moves, and Linux handling of zoned nameservers.

## Acceptance Criteria

- [ ] Given CI's `macos-latest` runner and a `.local` name the test registers
  with the system daemon on that machine only, with loopback addresses, when
  `DnsHostResolver` looks it up, then it returns those addresses with the port
  asked for. The test is red before the change, where hickory cannot resolve the
  name.
- [ ] Given the same registered name and a listener on its loopback address,
  when a page on that name is fetched through the production resolver and
  transport, then the fetch fails with `E_WEB_HOST_REJECTED` and the listener
  receives no connection.
- [ ] Given a public page that redirects to the same registered name, when it is
  fetched, and when its redirect chain is followed, then the listener receives
  no connection; the fetch fails with `E_WEB_HOST_REJECTED`, and the chain does
  not name the host.
- [ ] Given a resolver that answers a name with a public address the first time
  and a loopback address every later time, when a page on that name is fetched,
  then the resolver is asked exactly once for the hop, and the only addresses
  the transport is given are those of the first answer. Given a redirect back to
  the same name, then the second hop is refused and no request is sent for it.
- [ ] Given the production page client pinned to a listener's address, when it
  requests a name that the system resolver would answer with another
  listener's address, then only the pinned listener receives a connection. This
  runs on both `macos-latest` and `ubuntu-latest`.
- [ ] Given a table of system resolver answers supplied by the test, when each
  is put through the lookup and the check, then every one of these is refused
  with no request sent: IPv4 and IPv6 loopback; each RFC 1918 range; IPv6
  unique-local; IPv4 link-local, including the cloud metadata address;
  `fe80::1` with a scope id and without; carrier-grade NAT; unspecified;
  multicast; the IPv4-mapped, 6to4, Teredo and `64:ff9b::/96` forms of a
  private IPv4 address; and a public address together with any one of the
  above, in either order and in either family.
- [ ] Given an answer in which one family is public and the other family's
  private answer arrives after the lookup has returned, when the page is
  fetched, then only the public addresses are pinned and the late address is
  never connected to.
- [ ] Given `macos-latest`, when `localhost`, `foo.localhost` and `LOCALHOST.`
  are fetched, then each is refused and a listener on loopback receives no
  connection.
- [ ] Given a single-label name, when it is looked up on macOS, then the name
  handed to the system resolver is fully qualified (`wiki.`), so no search
  domain is appended. The test is red when the trailing dot is dropped.
- [ ] Given `macos-latest` and a process under a sandbox profile that denies
  only the system DNS daemon's socket, when a page on a public name is fetched,
  then it fails with `E_WEB_HOST_UNRESOLVED` within 1 s, although a hickory
  lookup in the same process still resolves the name.
- [ ] Given `macos-latest` and a name nothing answers, when it is looked up with
  a bound of 500 ms, then the lookup is unresolved no earlier than the bound and
  at most 1 s after it, and nothing is left that delays the process's exit.
- [ ] Given CI's two runners, when the test asks which lookup the page fetcher
  uses, then it is the system resolver on `macos-latest` and hickory on
  `ubuntu-latest`, with the expectation taken from `RUNNER_OS` and not from the
  build's `cfg`.
- [ ] Given the pull request's diff, when it is reviewed, then the existing
  tests of the boundary are neither removed nor weakened: those in
  `cli/research/tests/web_fetch.rs`,
  `cli/research-adapters/tests/page_transport.rs`,
  `cli/research-adapters/tests/host_resolver.rs` and `cli/network` pass
  unchanged on both runners. Any test that has to change is listed in the pull
  request with its reason.
- [ ] Given each of these deliberate weakenings, applied one at a time, when the
  tests run, then at least one fails: checking only the first address; checking
  no address of a redirect; handing the page client the system resolver in place
  of `PinnedResolver`; and falling back to hickory when the system lookup fails
  on macOS. The results are attached to the pull request.
- [ ] Given a macOS machine whose only nameserver is a zoned link-local IPv6
  address, when a public page is fetched with a build that has this change, then
  its metadata is returned; and a build of the change's base commit fails with
  `E_WEB_HOST_UNRESOLVED`. Evidence with addresses substituted is attached to
  the pull request.
- [ ] Given the pull request, when it is merged, then it carries the result of
  the separate security review, with every finding fixed or accepted by the
  user.
- [ ] `mise run` exits 0 on a macOS machine, and its closing output is attached
  to the pull request.

## Open Questions

Both are the user's. Neither blocks the item while it is deferred; the default
applies unless the user says otherwise.

- Is it acceptable that an internal page on a **public** address becomes
  reachable by its name? Some organisations number internal hosts from public
  ranges, or route a public address through a VPN. Split DNS then resolves the
  internal name, and the check admits it, because the address is public. Such a
  host can already be fetched today by its address or through any name in public
  DNS. Default: accept it, state it in `CHANGELOG.md`, and keep the check on
  addresses alone. The alternative is to refuse names that only a VPN's or
  another interface's nameservers answer; whether `dns_sd` can tell which
  answered is not known.
- Should `.local` names be refused before any lookup? Looking one up sends the
  name, which untrusted content may have chosen, to the local network, and the
  error then tells a host that exists from one that does not. A page fetch
  should not normally succeed there, since such hosts have private addresses.
  Default: look them up like any other name, so one rule covers every name.

## Dependencies

- Blocked by: PP-1084, which adds the macOS system resolver, its crate and the
  lookup policy guard.
- Blocks: none.
- External: Apple's `dns_sd` API and the mDNSResponder daemon; hickory-resolver,
  which stays the lookup on the other targets.
- CI: the `macos-latest` and `ubuntu-latest` legs that run the `cli/` unit
  tests, and PP-1084's finding on whether the macOS image answers a `.local`
  name that a test registers.
- Verification on a zoned-only network needs a macOS machine on such a network.
  Owner: Toby Clemson.

## Assumptions

- PP-1084 lands as its item describes: a cancellable `dns_sd` lookup with its
  own time bound, which answers `localhost` itself, keeps scope ids and returns
  one family after a grace period (2 s, decided by the user on 2026-12-30 UTC)
  when the other stays silent. If it lands differently, this item is corrected
  before planning.
- "As strict as before" means that no address the fetcher refuses today becomes
  one it connects to, by any name or redirect. It does not mean that the same
  names fail with the same error.

## Technical Notes

- `DnsHostResolver::resolve` receives the time bound for each hop. The system
  resolver has a bound of its own, and the shorter must win. Check that the 2 s
  grace period fits inside the hop's lookup bound, so that a host with one
  silent family is not reported as unresolved.
- `SocketAddr::new(address, port)` drops a scope id. A link-local address is
  refused anyway, but the check should see the address the resolver returned.
- To check in planning: on an IPv6-only network with NAT64, whether the `dns_sd`
  lookup returns synthesised IPv6 addresses, and under which prefix.
  `classify_address` unwraps the well-known `64:ff9b::/96` and refuses the
  local-use `64:ff9b:1::/48`, but an operator's own prefix inside `2000::/3`
  hides the embedded IPv4 address, so a private one would count as public. The
  same is possible today with a nameserver that synthesises. If the move makes
  it more likely, refusing it belongs in this item.
- To check in planning: how each lookup treats `/etc/hosts`. mDNSResponder
  answers from it. Whatever it returns goes through the same check.
- The loopback seam in `cli/research-cli/src/loopback.rs` wraps the production
  resolver and transport for integration tests. It replaces an admitted
  stand-in address after the check, so a test of the boundary must not go
  through it.
- The first acceptance criteria can reuse the `.local` registration and the
  sandbox profile of PP-1084's tests.

## Drafting Notes

- Parented under PP-22 (Topic Research Skillset), as PP-1081 is, because only
  the research crates change behaviour. PP-1084 itself is under PP-860.
- Kind is `task`, as PP-1084's is, although it also closes the zoned-only
  failure for page fetches.
- The deliberate weakenings are named in a criterion because the existing tests
  mostly use a fake resolver and a fake transport, and would pass if the
  production wiring lost the pin.
- Addresses here are documentation or well-known ones, not from any machine.

## References

- Source: `meta/work/PP-1084-macos-http-clients-resolve-hosts-through-the-system-resolver.md`
- Related: PP-1081 (zoned link-local nameservers), PP-736 (address
  classification of navigation URLs)
- RFC 6052 (IPv6 addressing of IPv4/IPv6 translators)
