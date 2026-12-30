---
type: "work-item"
id: "PP-1084"
external_id: "PP-1084"
aliases: ["draft-gkyqkm"]
title: "macOS HTTP Clients Resolve Hosts Through the System Resolver"
date: "2026-12-28T00:08:26+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "medium"
parent: "work-item:PP-860"
relates_to: ["work-item:PP-1081"]
tags: ["cli", "dns", "macos", "http"]
last_updated: "2026-12-30T02:19:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1084: macOS HTTP Clients Resolve Hosts Through the System Resolver

**Kind**: Task
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

On macOS, the CLI's reqwest-based HTTP clients should resolve host names
through the operating system's resolver rather than hickory-dns.
hickory-resolver 0.26.4, in `main` since PP-1081, keeps a zoned link-local IPv6
nameserver as an unroutable bare address, so on a network whose only nameserver
is such an address these clients cannot resolve any host. This item adds a
resolver over Apple's `dns_sd` API, which asks mDNSResponder, the system DNS
daemon that `getaddrinfo` also asks, and so follows per-interface, VPN and
split DNS (different nameservers for different domains), and which, unlike
`getaddrinfo`, can be cancelled. One shared host lookup policy wires it into
every affected client on macOS and leaves hickory-dns in place on every other
platform, and a guard keeps future reqwest clients in `cli/` on that policy.
The web page fetcher keeps its own hickory lookup and is out of scope.

## Context

Every reqwest client in `cli/` except the web page fetcher's (below)
resolves through hickory-dns because the workspace enables reqwest's
`hickory-dns` feature (`cli/Cargo.toml`). The
comment there records why: hickory bypasses `getaddrinfo`, so DNS resolves
in the statically linked musl builds.

PP-1081 moved `hickory-resolver` from 0.26.3 to 0.26.4 so the research CLI's
resolver can be built when the system configuration lists a zoned link-local
IPv6 nameserver. On Apple targets 0.26.4 strips the zone and keeps the
nameserver as a bare address. Without its scope id, macOS cannot route to a
link-local address. The zone (`%en0` in `fe80::1%en0`) names the network
interface the address belongs to; code carries it as a numeric **scope id**.
A throwaway probe on an affected machine, whose system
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

The reqwest clients that resolve through hickory today, called the six
clients below:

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
ranges. `DnsHostResolver` has no fallback, so on a zoned-only network it
fails under 0.26.4 as the six clients do.

### Why not `getaddrinfo`

reqwest's `ClientBuilder::no_hickory_dns()` would also reach the system
resolver, by running `getaddrinfo` on a tokio blocking thread. That call
cannot be cancelled, and dropping a tokio runtime waits for its running
blocking tasks. Five of the six clients are `reqwest::blocking::Client`s,
whose drop joins an internal runtime thread, and `HttpTransport` owns a
runtime with the same wait. A stalled lookup would therefore hold up the
command after its request deadline has passed: a probe measured 5 s. The
launcher drops its client before it starts the sub-binary, so there it would
delay the command itself, not only its exit.

A `dns_sd` lookup is a socket the runtime polls. Dropping it cancels the
query at once, as dropping a hickory lookup does today, and no thread is
left behind.

## Requirements

On 2026-12-29 the user (Toby Clemson, who owns the project and is "the user"
throughout) decided that macOS uses a `dns_sd` resolver, behind a shared
host-lookup abstraction that is wired by platform: hickory on the other
platforms and the custom macOS resolver on macOS.

**Host lookup policy**

- One shared **host lookup policy** makes the choice: a value naming the
  lookup a client uses on the target it is built for (the macOS resolver on
  macOS, hickory-dns elsewhere), and one way of obtaining a reqwest client
  builder, async or blocking, that carries that lookup. What the policy does
  to a builder is driven only by that named value (one `match` on it), so a
  test of the value is also a test of the behaviour. The policy also exports
  the client types the clients use, async and blocking: types of its own that
  wrap reqwest's and have no `Default`.
- The policy hands out the builder, and each of the six clients gets its
  builder from it. A caller never makes a builder for the policy to change,
  so the guard can ban making one at all.
- On every target other than macOS each of those clients keeps resolving
  through reqwest's own hickory-dns resolver exactly as today. The choice is
  keyed on `target_os = "macos"`, so the musl release targets, which are
  `target_os = "linux"`, take the same branch as the Linux build that CI's
  `ubuntu-latest` leg tests.
- The policy has the same public surface on every target; the macOS resolver
  is not public. Its home is a new `technical-library` crate, named for
  outbound HTTP client construction (for example `http-client`) so the
  duplicated TLS setup can join it later. It holds only the policy for now,
  its cargo-public-api snapshot pins that, and it is registered through the
  plain library crate checklist in `tasks/README.md`.

**The macOS resolver**

- It looks names up with `DNSServiceGetAddrInfo` through an in-house binding
  to the system library, with no new third-party dependency.
- It asks for IPv4 and IPv6 addresses together and is complete when both
  families have been answered, whether with addresses or with none. Some
  names never get an answer for one family (a `.local` name with only an IPv4
  address does not), so once one family has an address the lookup waits a
  short fixed grace period for the other, never past the lookup bound, and
  then succeeds with what it found (pending the user's decision, see Open
  Questions). It returns the IPv6 addresses first, the order hickory gives
  today, and keeps the scope id of a link-local address. It fails when neither
  family has an address.
- **No lookup waiting for an answer can delay teardown.** Dropping a client
  or transport cancels its outstanding lookups and returns promptly.
- It has its own time bound, because the system gives no answer at all for
  some names. Reaching the bound fails the lookup, which the client reports
  as a connection failure. That is accurate: no request has been sent, so
  the tracker clients rightly treat a first attempt as not applied.
- It answers `localhost` and every name under it (`foo.localhost`) with the
  loopback addresses itself, whatever their case and with or without a
  trailing dot, without the system daemon, as hickory does. A sandbox that blocks the
  daemon's socket may still hand commands an HTTP proxy at `localhost`, and
  every client would fail there if `localhost` needed the daemon.
- When the daemon is absent or its socket is denied, any other lookup fails
  with an error; it does not panic or fall back to hickory or a public
  nameserver.
- All `unsafe` code is confined to one module, and every `unsafe` block
  states why it is sound.

**Lookup policy guard**

- A **lookup policy guard** fails when production code in `cli/` makes a
  reqwest client without the policy. Production code means the `src/`
  trees of the `cli/` crates outside `#[cfg(test)]` items; `tests/`,
  examples, benches and the visualiser's test-only use are excluded, and so
  is the policy's own implementation. The guard runs in a CI lane on every
  pull request. A guard built on clippy does not see code compiled only on
  macOS there, because that lane runs on Linux; see Open Questions.
- Every way of starting a client or builder outside the policy is
  rejected: `Client::builder()`, `ClientBuilder::new()`,
  `ClientBuilder::default()`, `Client::new()`, `Client::default()` and
  the free `get` functions, async and blocking.
- Every DNS-affecting builder call outside the policy is rejected, on a
  builder the policy handed out as on any other:
  `dns_resolver`, `resolve`, `resolve_to_addrs`, `hickory_dns` and
  `no_hickory_dns`. On such a builder they would override the policy's
  lookup.
- The web page fetcher's builder in `page_transport.rs` is the one
  named exemption, and it is visible at that site (an `#[expect]` naming the
  clippy lints concerned, with its reason), not a rule keyed on the file
  name.
- The mechanism is clippy's `disallowed-methods` and `disallowed-types` in
  `cli/clippy.toml`, run by the existing `cli:check` lint lane. That lane's
  present clippy call covers `--all-targets`, so it would also flag test code,
  and neither lint can exempt tests. The two lints are therefore enforced by a
  clippy call of their own over libraries and binaries alone, and switched off
  in the calls that cover test targets. Clippy matches resolved paths, so
  renamed imports and local bindings need no extra work. A fixture check against reqwest 0.13.5 showed the method bans
  flagging every form but the two `default()` ones, which are trait methods,
  and bans on the `Client` and `ClientBuilder` types flagging those. The
  clients therefore name their client type through the policy, whose types have
  no `Default`: `default()` on them, named or inferred, does not compile.

**Bundled trust roots guard**

- `tests/integration/deny/test_bundled_trust_roots.py` already fails when a
  production client in `cli/` is built without the bundled trust roots. It
  finds clients by the text `Client::builder()`, so moving their construction
  could leave them unchecked. It must go on checking each of the six clients
  and the page fetcher, and the change to it, if any, lands in the same step
  as the first client that moves.

**Documentation**

- The `cli/Cargo.toml` comment on reqwest's `hickory-dns` feature is updated
  to say that hickory-dns is kept for musl and replaced per client by the
  `dns_sd` resolver on macOS, and why.
- `CHANGELOG.md` says that macOS now resolves through the system resolver, and
  that a Jira site or release mirror configured with a partial host name of
  several labels needs its full name.

Out of scope:

- Linux handling of zoned nameservers in `/etc/resolv.conf` (as in
  PP-1081).
- The web page fetcher. `DnsHostResolver` and `PinnedResolver` are unchanged
  on every target, so page fetches still fail on a macOS network whose only
  nameserver is a zoned link-local address. The macOS resolver makes a
  later fix possible (see Open Questions).
- Moving or merging the TLS setup each client crate duplicates
  (`install_crypto_provider`, `bundled_trust_roots`).
- Adding or changing any client's request timeout.
- The GitHub client (octocrab), the visualiser server's test-only reqwest
  use, and `cli/work-adapters`, which builds no client of its own.

## Acceptance Criteria

"Red" below means the new test or guard run against the clients as they
are before this change, that is with each builder left on reqwest's
default lookup, unless the criterion names another baseline. "The macOS
resolver" is the `dns_sd` resolver the policy installs on macOS.

- [ ] Given a client built through the host lookup policy on CI's
  `macos-latest` runner, when it requests a host name that the macOS system
  resolver answers and hickory-dns cannot (a `.local` name the test registers
  with the system daemon, on that machine only, with an IPv4 and an IPv6
  loopback address), then the request reaches a listener bound to a loopback
  address the name is registered with, from both a blocking and an async
  client. The test is red before the change.
- [ ] Given CI's `ubuntu-latest` runner, when the policy is asked which
  lookup it uses, then it names hickory-dns; on `macos-latest` it names the
  macOS resolver. The expectation is taken from the CI leg (`RUNNER_OS`),
  not from the build's `cfg`, so a wrong `cfg` predicate fails the test.
  When neither `RUNNER_OS` nor `CI` is set (a developer machine) the test
  skips, saying why; when `CI` is set and `RUNNER_OS` is missing or not
  one of `macOS` and `Linux`, it fails.
- [ ] Given CI's `ubuntu-latest` runner, when a client is built through the
  policy, then it resolves through hickory-dns, shown by an event that hickory
  itself logs through `tracing` while the client makes a request, not by the
  policy's own named value. If planning finds no such event, it revises this
  criterion before implementation starts. The test is red when the policy turns
  hickory off on every target.
- [ ] Given `macos-latest` and a lookup of a name that nothing answers (a
  nonexistent `.local` name), when the request's 500 ms deadline passes and
  the client is dropped, then the request has ended with a timeout no
  earlier than that deadline, which shows the lookup was still waiting, and
  the drop returns within 1 s, both for a blocking client built through the
  policy and for `HttpTransport`. The test is red with `no_hickory_dns()` in
  place of the macOS resolver, where the drop waits about 5 s for `getaddrinfo`.
- [ ] Given the macOS resolver with a short lookup bound supplied by the
  test, when it looks up a name that nothing answers, then the lookup fails no
  earlier than that bound and at most 1 s after it, and the client reports
  a connection failure (`is_connect()`), not a request timeout. The
  production bound is a single named constant of at most 10 s.
- [ ] Given `macos-latest`, the real system DNS daemon and the production
  lookup bound, when the macOS resolver looks up a nonexistent name outside
  `.local`, then it fails within 2 s; and when it looks up a name with
  addresses in one family only (such as `broadcasthost`, which every macOS
  hosts file gives an IPv4 address alone), then it returns them within 2 s.
  The test is red without the flag that makes the daemon report absent names
  and families.
- [ ] Given the macOS resolver and answers supplied by the test in place of
  the daemon's, then:
  - when one family has addresses and the other has none, it returns those
    addresses as soon as both families are answered;
  - when the first family is answered with no more answers flagged as
    coming, it still waits for the second family;
  - when both families have no address, it fails without waiting for the
    lookup bound;
  - when IPv4 addresses arrive before IPv6 ones, it returns the IPv6
    addresses first;
  - when an answer is a link-local IPv6 address, it returns the address
    with its scope id;
  - when one family has addresses and the other is never answered, it returns
    those addresses once the grace period has passed, before the lookup bound
    (pending the user's decision, see Open Questions).
- [ ] Given `macos-latest`, the real system DNS daemon and a `.local` name the
  test registers with an IPv4 address alone, when a client built through the
  policy requests it, then the request reaches a loopback listener no earlier
  than the grace period and at most 1 s after it (pending the user's decision,
  see Open Questions).
- [ ] Given an automated test on `macos-latest` that runs a process under a
  `sandbox-exec` profile denying only the system DNS daemon's socket, and
  that shows a direct `dns_sd` lookup failing there with
  `kDNSServiceErr_ServiceNotRunning`, when a client built through the policy
  requests `localhost`, or a name under it such as `foo.localhost`, then the
  request reaches a loopback listener within 1 s; and when it requests `example.com`, which a hickory lookup in the
  same process still resolves, then it fails with a connection failure
  within 1 s and does not panic.
- [ ] Given the lookup policy guard:
  - its fixtures show it failing for every rejected form in the Requirements,
    async and blocking, including `ClientBuilder::default()`, `default()` on
    the client type name the policy exports, a resolver override set on a
    builder the policy handed out, a builder held in a local variable, and a
    renamed import; and passing for the compliant forms of the last two;
  - its fixtures for the scoping rules show it failing for a second
    non-compliant builder in `page_transport.rs`, for a file named
    `page_transport.rs` in another crate, and for a non-compliant client in
    a non-test item beside a `#[cfg(test)]` one; and passing for a
    non-compliant client inside a `#[cfg(test)]` item;
  - run on the pre-change source, it reports each of the six builders in
    the Context table, by file, not merely a failure overall;
  - run on the post-change source, it passes, and putting
    reqwest's own `Client::builder()` back in any one of the six files makes
    it fail naming that file;
  - outside the policy's own crate, the page fetcher's file is the only
    production file that suppresses the guard's lints, and it does so with
    `#[expect]`, which fails if it stops matching;
  - the output of the pre-change run, of the six reversions and of the
    search for suppressions is attached to the pull request.
- [ ] Given the bundled trust roots guard, when it runs after the six clients
  have moved, then it names each of the six files and `page_transport.rs` as a
  client it checked, and it fails when any one of them stops setting the
  bundled roots. It holds at every step of the change, not only at the end.
- [ ] Given the pull request's diff, when it is reviewed, then each of the
  six files in the Context table obtains its builder from the policy.
- [ ] Given a macOS machine whose only system nameserver is a zoned link-local
  IPv6 address (shaped like `fe80::1%en0`), when
  `accelerator work sync --preview` from a build with this change runs
  against a configured Linear team that has at least one issue not yet in
  `meta/work/`, then it exits 0 and lists that issue; and the same command from
  a build of the change's base commit on `main`, which carries hickory-resolver
  0.26.4, fails with a connection error. Evidence attached to the pull request:
  the machine's `scutil --dns` output (addresses substituted) and both runs'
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
  timeout; any new crate's cargo-public-api snapshot shows only the host lookup
  policy; `cli/Cargo.lock` gains no package but the new crate; and every
  `unsafe` block the change adds is in the macOS resolver's module and carries
  a `// SAFETY:` comment.
- [ ] Given both darwin release triples (`aarch64-apple-darwin` and
  `x86_64-apple-darwin`), when the launcher is cross-compiled with the
  release's `cargo zigbuild` command before merge, then both builds link.
  Evidence attached to the pull request.
- [ ] Given `cli/Cargo.toml`, when a reader opens the reqwest declaration,
  then its comment states that hickory-dns is kept for musl and replaced
  per client by the `dns_sd` resolver on macOS, with the reason; and
  `CHANGELOG.md` has the entry the Requirements describe.
- [ ] `mise run` exits 0 on a macOS machine, the one place clippy checks
  the macOS-only code, since CI lints `cli/` on Linux alone. Its closing
  output is attached to the pull request.

## Open Questions

None blocks planning. They are the user's, and the default stated applies
unless the user says otherwise.

- Should the web page fetcher's `DnsHostResolver` also use the macOS
  resolver? Default: no, as a follow-up item, because it vets addresses
  before connecting and that security check deserves its own review.
- Is a hung system DNS daemon an accepted risk (see Assumptions)? Default:
  yes.
- What should a lookup do when one address family has answered and the other
  stays silent? Default: wait a short fixed grace period for the other, then
  return what was found. The alternatives are to return it only at the lookup
  bound, or to fail there.

Settled:

- 2026-12-30 (UTC), by the coordinator: CI gains no lint step for the
  macOS-only code. `cli:check` runs on Linux alone, so clippy sees neither the
  macOS resolver nor a client built only on macOS; `mise run` on a macOS
  machine before merge covers it.
- 2026-12-30 (UTC), in planning: the policy exports client types of its own
  with no `Default`, so `default()` on them fails to compile and needs no
  source check. A source check on the name would have missed a
  `Default::default()` whose type is inferred.

## Dependencies

- Blocked by: none. PP-1081 is done, so `main` already carries
  hickory-resolver 0.26.4.
- Blocks: none.
- Release order: hickory-resolver 0.26.4 has shipped in prereleases since
  v1.24.0-pre.144 and in no stable release. This item should land before the
  stable 1.24.0. If 1.24.0 is released first, the regression on networks
  whose only nameserver is a zoned link-local address is accepted for that
  window (see Drafting Notes).
- External:
  - Apple's `dns_sd` API (`DNSServiceGetAddrInfo`), part of the system
    library, and the mDNSResponder daemon that answers it.
  - reqwest `=0.13.5` (`dns_resolver`, `Resolve`) and tokio's `net` feature
    (`AsyncFd`), which the workspace already enables.
  - The zig toolchain behind the release's `cargo zigbuild`, whose own
    `libSystem.tbd` must export the `dns_sd` functions, as it does today. A
    toolchain update that dropped them would break the darwin builds.
  - hickory-resolver 0.26.4, which stays the lookup on every other target
    and for the web page fetcher. Its issue #3713 (keep the scope id of a
    link-local nameserver) is open with no owner. This item does not wait
    for it, and its fix would not remove the need for the macOS resolver,
    because hickory would still not follow split DNS or answer `.local`
    names.
- No ordering constraint: PP-754 (platform-gating of Unix-specific code) and
  PP-801 (unify the tracker client interfaces) are drafts that touch the
  same crates; whichever lands second adapts.
- CI: the `macos-latest` and `ubuntu-latest` legs of
  `.github/workflows/main.yml`, which already run the `cli/` unit tests on
  both runners. The first criterion also relies on the `macos-latest`
  image answering a `.local` name the test registers through mDNSResponder; if
  an image update stops that, the test fails rather than passing vacuously.
- The first step of the implementation confirms, by ordinary tests in the pull
  request's own CI, that the `macos-latest` image answers that name and that
  `sandbox-exec` with the deny profile works there. hickory does log an event
  the Linux criterion can observe. The `dscacheutil` check in the Assumptions
  runs as soon as a zoned-only network is available; whether one is available today is not recorded, and this item
  cannot close without it.
- Affected users: on macOS, anyone whose Jira site or release mirror is
  configured with a partial host name (see Assumptions).
- Follow-on work with no item yet: the web page fetcher on the macOS resolver
  (see Open Questions), which would need the resolver exposed to
  `research-adapters`, and moving the duplicated TLS setup into the new
  crate.
- Verification on a zoned-only network needs a macOS machine whose only
  nameserver is a zoned link-local IPv6 address (an IPv6-only router that
  announces its link-local address as the DNS server, or a macOS virtual
  machine on such a network), a configured Linear team with valid
  credentials, and Linear's API being up. The criterion is not waived.
  Owner: Toby Clemson.

## Assumptions

- The system DNS daemon, mDNSResponder, is running and responsive. Starting
  a lookup is a short synchronous exchange with it, and Apple's client
  library would wait up to 60 s in that exchange for a daemon that accepts
  the connection and then hangs. The lookup bound and prompt teardown do not
  cover that case. It is accepted because such a machine has no working name
  resolution for any program. An absent daemon is accepted for the same
  reason. Apple's published source then fails the start of a lookup at once,
  as it does for a denied socket; its 1 s retries are for Windows only.
- Following per-interface, VPN and split DNS is mDNSResponder's own
  behaviour. Beyond the zoned-only and `.local` criteria it is relied on and
  not separately verified.
- Each of the six clients already sets a **request deadline**, capping how
  long one request can keep its caller waiting, host resolution included.
  The lookup bound (at most 10 s) is no longer than any of them except on
  the launcher's help path, which allows 3 s to connect and 5 s in all per
  request, and there the shorter limit cancels the lookup.
- macOS's system resolver answers through a zoned link-local nameserver,
  keeping its scope, where hickory 0.26.4 cannot. The zoned-only criterion
  verifies this; planning can check it early on the affected network with
  `dscacheutil -q host -a name <host>`, which asks the system resolver.
- The `macos-latest` runner answers a `.local` name that a test registers with
  the system's `dns-sd` tool on that machine only, as a developer machine did
  in a probe. The runner's own `<hostname>.local` is not relied on: public
  reports show runners failing to resolve it. The first step of the
  implementation confirms the registered name on the runner, without changing
  the runner's configuration.
- A name of several labels that does not resolve as given no longer has the
  machine's search domains tried after it on macOS, as hickory does. That is
  macOS's own behaviour. Only a Jira site or a release mirror configured
  with a partial name could notice, and it needs its full name instead.

## Technical Notes

**Size**: L — a new crate holding the policy and the repository's first hand-declared FFI, six client call sites across five crates, a guard with fixtures, and the library crate registration

Suggested order, each step reviewable alone: the checks of what the CI runner
allows, the policy crate with the six clients on it (hickory-dns still in
place everywhere), the macOS resolver, then the guard.

How `dns_sd` behaves, from the macOS SDK's `dns_sd.h`, Apple's published
mDNSResponder source and throwaway probes on macOS 26. The probes were a
short C program calling `DNSServiceGetAddrInfo` for both families on public,
nonexistent and `.local` names, with and without each flag, and under
`sandbox-exec` with the daemon's socket denied:

- Without `kDNSServiceFlagsReturnIntermediates` a name or family that does
  not exist gets no answer at all, so the lookup would always run to its
  bound. With it, each family gets a "no such record" answer.
- `kDNSServiceFlagsMoreComing` clearing does not mean the lookup is
  complete: the two families can arrive in separate batches. The lookup is
  complete when IPv4 and IPv6 have each had an answer or a negative.
  Request both families explicitly; with neither, the daemon chooses which
  to look up and the resolver cannot tell what to wait for.
- A nonexistent `.local` name gets no answer even with that flag, so the
  resolver needs its own bound.
- A `.local` name registered with an IPv4 address alone gets its IPv4 answer
  within milliseconds and no IPv6 answer or negative at all, even with that
  flag. `broadcasthost` does get its negative, so it does not show this case.
- `/etc/hosts` is answered (`broadcasthost`, in every macOS hosts file, is).
  A trailing dot is accepted. The daemon applies search domains to a
  single-label name only, where hickory also tries them for a longer name
  that does not resolve.
- The daemon answers `localhost`, but only while its socket can be reached;
  `getaddrinfo` and hickory both answer it without the daemon or a
  nameserver. A sandbox that denies the socket makes the call fail at once
  with `kDNSServiceErr_ServiceNotRunning`.
- Starting a lookup is a short synchronous exchange over a Unix socket,
  about 1 ms to 4 ms in the probes. Apple's client library waits up to 60 s
  in that exchange for a hung daemon (see Assumptions).

Points the FFI must respect:

- `AsyncFd` must be created inside the future, since it needs a running
  reactor, and must be dropped before `DNSServiceRefDeallocate`, which
  closes the socket.
- No panic may unwind through the callback.
- tokio 1.53.3 deprecates every safe `AsyncFd` constructor, so the binding
  registers through the `unsafe` one.
- `DNSServiceProcessResult` reads with a blocking `recv`, so it must be called
  only once the socket is known to be readable.
- The resolver's own failure must not be an `io::Error` of kind `TimedOut`,
  which reqwest reports as a request timeout.
- hyper-util tries the family of the first address returned first and starts
  the other after 300 ms, so the order the resolver returns matters.

Existing code the change meets:

- A builder's `dns_resolver` replaces the `hickory-dns` feature's resolver,
  so `no_hickory_dns()` is not needed beside it. The blocking builder takes
  `Arc<R>` with a sized `R`, not `Arc<dyn Resolve>`.
- `tests/integration/deny/test_launcher_feature_graph.py` requires
  hickory-resolver in the launcher's graph on every release triple, darwin
  included, so the reqwest feature stays on.
- `cli/work-cli/tests/provider_isolation.rs` lists the crates that may name
  reqwest (`PERMITTED_HTTP_CRATES`); a new crate must be added.
- `public-api:check` and `cli:check` run on `ubuntu-latest` only, so a
  macOS-only public item would not appear in the snapshot, and a clippy ban
  would not see a client built in macOS-only code.
- The closest in-house models for per-OS code and C pointers are
  `cli/process/src/lib.rs` and
  `cli/launcher/src/launch/outbound/resolve/ownership/accounts.rs`.
- The zig toolchain's own `libSystem.tbd` exports `DNSServiceGetAddrInfo`,
  so the darwin cross-builds should link it without a macOS SDK.

## Drafting Notes

- 2026-12-30 (UTC): corrected where the codebase research contradicted the
  item: the runner's own `.local` name, a silent address family, the guard's
  treatment of test code, `default()` on the exported client type, the absent
  daemon and the names under `localhost`. The bundled trust roots guard, which
  the item had not mentioned, was added.
- 2026-12-29: the user decided on a `dns_sd` resolver on macOS behind a shared
  host-lookup abstraction wired by platform, hickory elsewhere. It settles how
  a stalled lookup is kept from delaying teardown. Not chosen: `getaddrinfo` on
  a detached thread (leaks a thread per stalled lookup), patching hickory (its
  scope-id fix would still leave split DNS and `.local` unsolved, and its
  maintainers do not plan either), and c-ares (no split DNS, and a C build for
  every release target).
- Findings from stress-testing the item on 2026-12-30 (UTC) against the
  macOS SDK, Apple's source and probes are in the macOS resolver's
  requirements, the criteria, the Assumptions and the Technical Notes. The
  ones that changed the design: absent names are never answered by default,
  the two address families can arrive apart, `localhost` must not need the
  daemon, and starting a lookup is synchronous.
- Parented under PP-860 (Rust CLI Consolidation and Hardening), not PP-22
  as PP-1081 is: the change spans the tracker clients and the launcher as
  well as the research crates, and PP-22 owns only topic research.
- Kind is `task`, not `bug`: the defect it closes came with PP-1081, which
  has shipped in prereleases only.
- Scope is macOS only, per Toby Clemson's decision of 2026-12-28. Linux
  handling of zoned nameservers in `/etc/resolv.conf` stays out of scope,
  as in PP-1081.
- Release order is recorded as prose, not a `blocks` edge, at Toby
  Clemson's direction. If the stable release comes first, the regression
  window is judged acceptable, for two reasons: networks whose only
  nameserver is a zoned link-local address are uncommon, and PP-1081 fixes
  the more common case of a zoned nameserver alongside a routable one.
- Treated the scholarly `HttpTransport` as one of the clients to move. It
  sets a request deadline and vets no addresses, so it does not need
  hickory.
- The probe output uses documentation addresses only (`fe80::1%en0`,
  `198.51.100.1`), not the affected network's addresses.

## References

- Codebase research:
  `meta/research/codebase/2026-12-30-PP-1084-macos-system-resolver.md`
- Related: PP-1081 (Host Lookups Fail When a System Nameserver Is a Zoned
  Link-Local IPv6 Address), PR #355
- Parent: PP-860
- Upstream: hickory-dns issues #3713 (scope id) and #2251 (split DNS)
- Apple `dns_sd.h` in the macOS SDK (`DNSServiceGetAddrInfo`,
  `DNSServiceRefSockFD`, `DNSServiceProcessResult`,
  `DNSServiceRefDeallocate`), and `mDNSShared/dnssd_clientstub.c` and
  `mDNSShared/ClientRequests.c` in Apple's mDNSResponder source
- reqwest 0.13.5 `src/dns/hickory.rs` (`new_resolver` Google fallback),
  `src/dns/resolve.rs` (`Resolve`), `src/async_impl/client.rs` (resolver
  precedence and overrides applied at build time) and
  `src/blocking/client.rs` (`InnerClientHandle::drop` joins the runtime
  thread)
- tokio 1.53.3 `src/runtime/blocking/pool.rs` (`BlockingPool::drop` waits
  for blocking tasks) and `src/io/async_fd.rs`
