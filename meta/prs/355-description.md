---
type: "pr-description"
id: "355"
title: "[PP-1081] Read zoned link-local nameservers by moving to hickory-resolver 0.26.4"
date: "2026-12-27T21:52:58+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1081"
parent: "work-item:PP-1081"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/355"
pr_number: 355
tags: ["research", "dns", "ipv6", "macos", "dependencies"]
revision: "988be2eaf65c14ce3a03b54663bd309913156344"
repository: "accelerator"
last_updated: "2026-12-27T22:05:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1081] Read zoned link-local nameservers by moving to hickory-resolver 0.26.4

## Summary

On macOS, when the system DNS configuration lists a link-local IPv6
nameserver with a zone (for example `fe80::1%en0`, which IPv6-first home and
office routers announce), `hickory-resolver` 0.26.3 cannot read the
configuration at all. The research CLI's resolver is never built, so every
web fetch fails with `E_WEB_HOST_UNRESOLVED` for every page host, and three
`cli/` tests fail on unmodified `main`. On such a network the research CLI's
web source cannot be used, and `mise run` cannot go green. This PR moves
the exact pin to the 0.26.4 patch release, which strips the zone and skips
any nameserver it still cannot parse.

## Changes

- `cli/Cargo.toml`: `hickory-resolver` `=0.26.3` → `=0.26.4`, features
  unchanged. The pin comment now gives the real constraints. It no longer
  claims the pin moves together with reqwest.
- `cli/Cargo.lock`: `cargo update -p hickory-resolver --precise 0.26.4`
  moved only hickory-resolver's own dependencies:
  - `hickory-net`, `hickory-proto` and `hickory-resolver` 0.26.3 → 0.26.4
  - `system-configuration` 0.7.0 → 0.8.0 (`-sys` stays at 0.6.0)
  - `prefix-trie` 0.8.4 → 0.10.2
  - adds `array-const-fn-init` 0.1.1, a new transitive proc-macro crate
    that `prefix-trie` 0.10 needs (licence `MIT/Apache-2.0`, already
    allowed)
  - drops `core-foundation` 0.9.4
  - reqwest stays at `=0.13.5`
- `tests/integration/deny/test_dns_resolver_release.py` (new): a guard that
  runs in `test:integration:deny` on every machine. It fails, naming 0.26.4,
  if `cli/Cargo.lock` resolves any `hickory-resolver` below that release.
  It compares releases with the `semver` library the toolchain already
  has. Its self-tests cover comparing versions as numbers (`0.26.10` sorts
  after `0.26.4`), a pre-release falling below its final release, and
  reporting every copy below the floor in release order.
- `cli/deny.toml`: removes the `core-foundation@0.9.4` bans skip. Nothing
  in the graph matches it any more, and cargo-deny was reporting an
  `unmatched-skip` warning.
- `licenses/accelerator-third-party-notices.txt`: regenerated. Only the
  crates listed above change, plus the new `array-const-fn-init` block.
- `meta/`: the work item, codebase research, plan with its Decision Log,
  reviews and validation report, and the Linear sync state for PP-1081.
- `.gitignore`: ignores raw LLVM coverage profiles (`*.profraw`). Stray
  coverage files appeared in this workspace while the change was made,
  and the pattern keeps them out of the change.

### Why the bump is safe

It is a patch release within the `0.26` range that reqwest 0.13.5's
`hickory-dns` feature already accepts, so only one copy of the resolver
is in the graph, and reqwest does not move. The fix is upstream
(hickory-dns PRs #3668 and #3765). We change no code, and
`DnsHostResolver` keeps its bounded lookups, fully qualified names and
"refused unasked" behaviour. Its tests pass unchanged.

### Behaviour change for every reqwest client that does not set its own resolver

Every reqwest client in the CLI that does not set its own resolver
resolves through the same hickory pin: the Linear, Jira and Shortcut
clients (and work-adapters through them), the scholarly API fetchers
(OpenAlex, arXiv, Crossref) and the launcher. The GitHub client uses
octocrab, which does not go through hickory, so it is not affected. The
research web-page fetcher resolves only through its own `PinnedResolver`,
never through reqwest's resolver, so it gains the fix but no fallback
changes for it. When reqwest 0.13.5 cannot read the system configuration, it
falls back to Google's public DNS. So on an affected network those clients
have been resolving through Google public DNS. After the bump they resolve
through the system's own nameservers. On networks where the system DNS is
the right answer (split-horizon DNS, VPNs, corporate resolvers) this is a
fix. But anyone on such a network has been getting public answers until
now, and will notice the change.

hickory 0.26.4's macOS configuration reader changes more than zone
parsing, and every hickory-backed client takes all of it:

- It keeps the zone-stripped link-local address without its scope id
  (upstream issue #3713), and macOS cannot route to an unscoped link-local
  address: a probe querying a scope-less `fe80::1` fails at once with
  `No route to host`. Where another nameserver is listed, as on the
  validated network, hickory moves on to it. On a network whose **only**
  nameserver is a zoned link-local address, the configuration now loads
  with that one unroutable nameserver, so reqwest's Google fallback no
  longer runs, and the reqwest clients above can go from resolving
  through Google DNS to failing with an unresolved host. The research
  resolver is no worse off there, since it failed already. No test
  network of that shape was available; whether to handle the case is
  with the owner.
- It reads the dynamic store's `ServerPort` and applies it to every
  nameserver, so a VPN client with a local DNS proxy on a port other than
  53 is now queried on that port.
- It skips a nameserver it cannot parse, with a warning, where 0.26.3
  failed the whole configuration. A list that is entirely unparseable
  therefore builds a resolver with no nameservers, and reqwest's fallback
  no longer catches it. A probe shows such a resolver builds, then fails
  every lookup with `NoConnections`.

## Context

- Work item: `meta/work/PP-1081-host-lookups-fail-when-the-first-nameserver-is-a-zoned-link.md`
- Plan: `meta/plans/2026-12-27-PP-1081-read-zoned-link-local-nameservers.md`
- Research: `meta/research/codebase/2026-12-27-draft-89tq9a-zoned-link-local-nameserver-resolver.md`
- Validation: `meta/validations/2026-12-27-PP-1081-read-zoned-link-local-nameservers-validation.md`

No CHANGELOG entry. Neither the `cli/` workspace's hickory resolver nor
`fetch web metadata` is in any release, so the defect never shipped.

## Testing

Run on macOS on a network whose system nameservers include a zoned
link-local address. The addresses below are replaced with documentation
placeholders.

```
$ scutil --dns | grep nameserver
  nameserver[0] : fe80::1%en0
  nameserver[1] : 198.51.100.1
```

- [x] The guard fails against 0.26.3 before the pin moves:
  `AssertionError: hickory-resolver ['0.26.3'] rejects zoned link-local nameservers; it must be at least 0.26.4`
- [x] `mise run test:unit:cli --filter 'test(localhost) | test(a_resolved_address_can_then_be_fetched)'`:
  before, `4 tests run: 1 passed, 3 failed`; after, `4 tests run: 4 passed`.
  These three now pass:
  - `fetch_web::localhost_is_rejected_on_the_address_the_real_resolver_answers`
  - `host_resolver::localhost_resolves_to_a_loopback_address_carrying_the_port`
  - `host_resolver::a_resolved_address_can_then_be_fetched_from_in_the_same_process`
- [x] `accelerator-research fetch web metadata http://localhost:<port>/`
  against a local server: before, `E_WEB_HOST_UNRESOLVED: the page's host did not resolve`;
  after, `E_WEB_HOST_REJECTED: the page's host is a loopback address`
- [x] `time accelerator-research fetch web metadata https://example.org/`:
  before, `E_WEB_HOST_UNRESOLVED` (exit 1); after, exit 0 in 0.11 s,
  `{"status":"ok","metadata":{"accessed":"2026-12-27"}}`
- [x] `time accelerator-work sync --push-only --preview --target PP-1081`
  (Linear client): exit 0, 3.2 s to 4.8 s over three runs, under the 5 s
  bound. Most of that is Linear round trips and a debug build. No DNS
  stalls.
- [x] `mise run test:integration:deny` (126 passed), `mise run deny:check`
  (exit 0, no `unmatched-skip` warning), `mise run notices:check`
- [x] `mise run test:unit:cli --filter 'binary(host_resolver)'` (6 passed)
- [x] `mise run fix && mise run check`
- [x] Bare `mise run` exits 0 on the affected network (`test:unit:cli`:
  9190 passed)
- [ ] CI's Linux and macOS `test:unit:cli` still pass the three tests
  (regression check only; CI runners have no zoned nameserver)

## Notes for Reviewers

**What no automated test covers.** The guard checks which release is
resolved, not the behaviour. hickory has no public way to parse a macOS
nameserver list, so no hermetic test can read `fe80::1%en0`. CI runners
have no zoned nameserver, so the three tests pass there with or without
this fix. What shows the fix works is the manual evidence above. A future
hickory release that broke zone handling again would still pass the guard.

The zone-stripped link-local address stays in hickory's nameserver list as
a bare address, without its scope id (upstream issue #3713). Lookups did
not slow down, because the IPv4 nameserver answers. Linux handling of
zoned nameservers in `/etc/resolv.conf` is out of scope.

**No `builder_tokio()` test.** Whether hickory can build a resolver from
the system configuration depends on the machine's network at the time:
on a Mac with no active network the dynamic store has no DNS entry and
`builder_tokio()` fails. A test of it would fail for a developer working
offline without saying anything about this change.
