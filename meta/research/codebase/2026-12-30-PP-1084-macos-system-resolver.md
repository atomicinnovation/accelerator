---
type: "codebase-research"
id: "2026-12-30-PP-1084-macos-system-resolver"
title: "What the macOS dns_sd resolver and shared host lookup policy must fit into"
date: "2026-12-30T02:31:27+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1084"
parent: "work-item:PP-1084"
relates_to: ["codebase-research:2026-12-27-draft-89tq9a-zoned-link-local-nameserver-resolver"]
topic: "What the macOS dns_sd resolver and shared host lookup policy must fit into"
tags: ["research", "codebase", "dns", "macos", "reqwest", "hickory", "http-clients"]
revision: "af0250cc708274dd1bc2d27029bdfcd50900cf56"
repository: "accelerator"
last_updated: "2026-12-30T02:31:27+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What the macOS dns_sd resolver and shared host lookup policy must fit into

**Date**: 2026-12-30T02:31:27+00:00
**Author**: Toby Clemson
**Git Commit**: af0250cc708274dd1bc2d27029bdfcd50900cf56 (empty change on
7049d8b7)
**Branch**: `system-resolver` workspace
**Repository**: accelerator

## Research Question

PP-1084 moves six reqwest clients on macOS to a `dns_sd` resolver behind one
shared host lookup policy, and leaves hickory-dns elsewhere. That choice is
made. What must the plan know about the client construction sites, the
workspace's rules, the locked libraries, client teardown, existing tests, and
the facts the item wants confirmed first?

This document does not repeat the item. It records what was verified, what the
item does not say, and where the evidence disagrees with it.

**Evidence.** Library claims come from the locked sources: reqwest 0.13.5,
hyper-util 0.1.20, hickory-resolver and hickory-net 0.26.4, tokio 1.53.3.
"Probe" means a throwaway program outside the repository, built with those
versions and run on macOS 26.3. Apple claims cite the published
mDNSResponder-2881.120.11 source, which is not proof of what a given macOS
ships; one difference is noted below. No CI experiment was run.

## Summary

- **The design works.** In the probe a `dns_sd` resolver served blocking and
  async clients, reached a listener at a `.local` name hickory could not
  resolve, and let a client drop in under 1 ms with a lookup outstanding.
  `getaddrinfo` held the same drop for 4.5 s.
- **A `.local` name with addresses in one family never completes.** The daemon
  sends no negative for the other family, so the item's rule (complete when
  both families are answered, fail at the bound) fails a host whose address is
  already known. hickory returns the family it has. This needs a decision
  (Q4).
- **The first criterion should not use the runner's own `.local` name.** On
  GitHub's macOS runners that name often does not resolve. A name registered
  with the system's `dns-sd` tool, in both families, avoids it.
- **An existing guard will fail and the item does not mention it.**
  `tests/integration/deny/test_bundled_trust_roots.py` finds clients by the
  text `Client::builder()` and requires at least six.
- **The guard's mechanism does not give the test exemption by itself.** Clippy
  runs with `--all-targets` and flags reqwest use in test code. Three existing
  test sites would fail.
- **hickory's event exists**: `querying: <name> <type>` at DEBUG from
  `hickory_net::xfer::dns_handle`. It does not appear for `localhost` or
  `.invalid`, nor to a thread-local subscriber watching a blocking client.
- **`sandbox-exec` works on the current `macos-latest` image**, and the deny
  profile works on macOS 26.3, if it names the `/private/var/run` path.

## Detailed Findings

### 1. The six clients and what they share

| Client | Site | Kind | Deadlines at the builder |
|---|---|---|---|
| Linear API | `cli/linear-client/src/transport.rs:109` | blocking | `timeout` from `TransportConfig`, 30 s |
| Linear uploads | `cli/linear-client/src/upload.rs:72` | blocking | `timeout` 60 s |
| Jira | `cli/jira-client/src/transport.rs:80` | blocking | 30 s, as Linear |
| Shortcut | `cli/shortcut-client/src/transport.rs:130` | blocking | 30 s, as Linear |
| Launcher fetcher | `cli/launcher/src/launch/outbound/resolve/fetcher.rs:269` | blocking | `connect_timeout` 10 s and `timeout` 300 s; for help 3 s and 5 s |
| Scholarly sources | `cli/research-adapters/src/transport.rs:66` | async | none; `within` bounds the exchange, 30 s |

The page fetcher (`cli/research-adapters/src/page_transport.rs:54`) is the only
other production builder. A search for every form of reqwest construction in
`cli/` found no seventh.

**Nothing about construction is shared today.** Each site installs the ring
provider, starts with `.tls_certs_only(bundled_trust_roots())`, then sets its
own deadlines and redirect policy. `install_crypto_provider` and
`bundled_trust_roots` are copied per crate (Linear's upload module and the page
fetcher borrow the roots from their crate's transport module). The three
tracker clients share only values, through `TransportConfig`
(`cli/tracker-support/src/transport.rs:20-40`). `HttpTransport` also sets
`pool_max_idle_per_host(0)`, and the launcher sets `https_only`.

So a policy that returns a plain reqwest `ClientBuilder` fits every site: only
the first expression changes, and the rest of each chain stays.

**One wiring for both kinds.** reqwest converts an async `ClientBuilder` into a
blocking one (`src/blocking/client.rs:1249`) with the same 30 s default timeout
that `ClientBuilder::new()` has. The policy can configure the async builder
once and convert it.

**The lookup bound against these deadlines.** The launcher's
`connect_timeout` covers the whole connect future: lookup, TCP and TLS
(reqwest `src/connect.rs:904-953`). With a bound of exactly 10 s, its own 10 s
limit races the lookup's. A bound comfortably below 10 s (5 s matches hickory's
per-query timeout) keeps the lookup's error the one reported. The fetcher
retries any send error (`fetcher.rs:317`) up to three attempts, so its worst
case is three bounds plus backoff.

### 2. Where the policy belongs, and the rules that constrain it

A new `technical-library` crate is the only home the rules allow:

- `lint:crate-dependencies` (`tasks/lint/crate_dependencies.py:56-78`,
  ADR-0069) lets an adapter and the launcher depend on a technical library, and
  lets a technical library depend only on the kernel and other technical
  libraries. An adapter may not use another context's adapter, so no client
  crate can host the policy.
- `tracker-support` is ruled out too: `cli/pup.ron:356` forbids it `reqwest`
  and `tokio`, and the launcher and research crates could not reach it.

Registration touches more than the README's seven points
(`tasks/README.md:3272-3344`). For a crate called `http-client`:

| Place | Change |
|---|---|
| `cli/Cargo.toml` members, `Cargo.lock` | add the crate; clippy runs `--locked` |
| `tests/unit/tasks/test_crate_dependencies.py` | a row in `_EXPECTED_DECLARATIONS` |
| `cli/pup.ron` | its own rule, and its name in the one-line alternation at `:646` |
| `tests/integration/pup/test_import_rule.py` | a violation and a compliant control |
| `tasks/public_api.py` `_PINNED_CRATES` | pin it; the item asks for a snapshot |
| `cli/work-cli/tests/provider_isolation.rs:26` | add to `PERMITTED_HTTP_CRATES` |
| `tests/integration/deny/test_bundled_trust_roots.py` | see below |

**The bundled-roots guard.** `test_bundled_trust_roots.py` matches
`Client::builder()` and requires `.tls_certs_only(` on the next line. After the
change only the page fetcher and the policy's own implementation match, so:

- `test_the_scan_finds_the_clients_it_guards` fails, since it wants at least
  six;
- the policy's own `Client::builder()` is reported, as it sets no roots;
- the six real clients are no longer checked at all.

The scan has to recognise the policy's constructor and exempt the policy crate.
This is security behaviour, so it should change in the same step as the first
client, test first.

**pup.** Nine rules deny `^reqwest`. A crate could obtain a client by naming
the new crate instead, so those rules should deny it as well. The
crate-dependency lint already stops domain crates. `pup:check` runs on Linux
only, so it never sees imports in the macOS module.

**cargo-deny** needs nothing. Its `reqwest` entry concerns `base64` only. The
crate needs `reqwest`, `tokio` and `libc` (the last two for macOS), all already
locked, so no package but the new crate appears. `tokio` becomes a direct
dependency of the launcher's graph but is already there through reqwest.

**public-api.** The snapshot is rendered on Linux and will name reqwest types,
which the README accepts for a crate whose surface is a dependency's type.
reqwest is pinned exactly, so the snapshot moves only on a deliberate bump.

**Unsafe code.** No lint in the workspace requires `// SAFETY:` comments. The
restriction lint `clippy::undocumented_unsafe_blocks`, enabled in the new crate
alone, would enforce the item's rule on a Mac. The edition is 2021
(`cli/Cargo.toml:59`), so a plain `extern "C"` block compiles.

### 3. The guard, tried against a fixture

A small crate with `disallowed-methods` and `disallowed-types` on the blocking
types, run through `cargo clippy --all-targets`, showed:

- `Client::builder()` through the policy's type alias **is** flagged, because
  the method path resolves.
- `Alias::default()` is **not** flagged, as the item says. Nor is a bare
  `Default::default()` whose type is inferred to be the client. The proposed
  source check for `default()` on the exported name would miss that second
  form.
- Code under `#[cfg(test)]` **is** flagged. Neither lint has an "allow in
  tests" setting.

Two consequences:

- **Prefer a newtype to an alias.** If the policy exports its client type as a
  small struct with `Deref` to the reqwest client and no `Default`, both
  `default()` forms fail to compile and the extra source check is not needed.
  The cost is one conversion after `.build()` at each site and a slightly
  larger snapshot. The plan should compare the two.
- **The existing lane cannot pass a test's own client as it stands.**
  `tasks/lint/cli.py:7` runs `--workspace --all-targets`, and `cli/clippy.toml`
  covers the visualiser too. These sites would fail:
  `cli/research-adapters/tests/bounded.rs:53`,
  `cli/visualiser/server/tests/common/mod.rs:12-14` and
  `cli/visualiser/server/src/server.rs:914`. Either the lints run in a second
  clippy call over `--lib --bins`, which gives the item's scoping exactly and
  costs lane time, or the three sites carry a suppression, which is cheaper but
  then fails the criterion that a client inside `#[cfg(test)]` passes.

### 4. How the locked libraries behave

**Resolver precedence** (reqwest `src/async_impl/client.rs:426-445`). Building
starts from hickory, replaces it with `dns_resolver` if one is set, then wraps
the result in any `resolve` overrides. The hickory resolver object is created
either way but reads no configuration until its first lookup, so replacing it
costs nothing.

**The trait** (`src/dns/resolve.rs`). `resolve` returns a boxed
`Future + Send`. A future holding a `DNSServiceRef` and the callback's context
pointer is not `Send` without an `unsafe impl`, which needs its own
justification. Port 0 in an answer is replaced by the URL's port, and
`set_port` leaves a scope id intact (hyper-util `connect/http.rs:993`).

**IP literals never reach the resolver** (hyper-util `connect/http.rs:540`), so
it need not handle them.

**Address order.** hyper-util prefers the first address's family and starts the
other after 300 ms (`connect/http.rs:231`). `connect_timeout` is also divided
by the number of addresses in a family (`:754`).

**Errors.** reqwest wraps a resolver failure so that `is_connect()` and
`is_dns()` are both true. There is a trap: `is_timeout()` walks the error chain
and is true for any `io::Error` of kind `TimedOut` (`src/error.rs:119-149`).
The probe confirmed it:

| Error the resolver returns at its bound | `is_connect` | `is_timeout` |
|---|---|---|
| `io::ErrorKind::TimedOut` | true | **true** |
| a plain error of its own | true | false |

The criterion wants the second. tokio's `Elapsed` converts into the first
through `io::Error`, so the resolver needs its own error type. The tracker
clients check `is_timeout()` first when wording a failure
(`cli/linear-client/src/transport.rs:357`), so the wrong kind would also change
the user's message.

**Proxies.**

- hyper-util is built without `client-proxy-system` (the lockfile gives it no
  `system-configuration` dependency), so clients read `HTTP_PROXY`,
  `HTTPS_PROXY`, `ALL_PROXY` and `NO_PROXY`, and never the macOS proxy
  settings.
- The proxy's own host is looked up by the same connector and so by the
  client's resolver (reqwest `src/connect.rs:783-891`). The target's name is
  then sent to the proxy and not looked up locally. This is why `localhost`
  must work without the daemon.
- `localhost` is not exempt from a proxy unless `NO_PROXY` lists it.

**`localhost` subdomains.** hickory answers every name under `localhost.`
itself (`caching_client.rs:139`), and mDNSResponder rewrites them to
`localhost`; the probe got loopback for `foo.localhost`. The item's rule names
`localhost` alone. Covering its subdomains, a trailing dot and upper case keeps
today's behaviour under a sandbox.

**hickory's fallback** (reqwest `src/dns/hickory.rs`, `new_resolver`). Google
DNS is used only when the system configuration cannot be read. An unroutable
nameserver is a successful read, so 0.26.4 never falls back: the item's account
is right. The message about it goes through the `log` crate, not `tracing`.
hickory asks for AAAA and A together and, if one fails, returns the other
(`lookup_ip.rs`, `multi_lookup`).

### 5. The `dns_sd` binding

**One family can stay silent.** The probe registered a `.local` name for this
machine only, with an IPv4 address and no IPv6 one:

- the IPv4 answer came within milliseconds and the IPv6 answer never came, even
  with `kDNSServiceFlagsReturnIntermediates`;
- a request through the resolver ran to its deadline, though the address was
  known;
- `getaddrinfo` succeeded for the same name after 5 s.

With both families registered the lookup finished in 5 ms. `broadcasthost`, the
item's one-family case, does get its negative, so that criterion would pass and
hide the problem. A `.local` responder that does not say "no such record" would
behave as the probe did. Whether the daemon also goes silent when a unicast
server ignores AAAA queries was not tested; hickory copes with that case today.

The item's rules leave three choices:

- fail at the bound, as written;
- at the bound, return whatever was found;
- once a family has addresses, give the other a short, fixed grace period and
  then return.

The third is recommended and is Q4. It still satisfies "it still waits for the
second family", with a test that supplies that family within the grace period.

**tokio's `AsyncFd`.** In 1.53.3 every safe constructor (`new`,
`with_interest`, `try_new`, `try_with_interest`) is deprecated as unsound
(`src/io/async_fd.rs:908-952`). The workspace denies warnings, so the resolver
must use `unsafe fn register_with_interest` (`:267`). Its contract is that the
descriptor stays open and unchanged while registered. A type that owns the
`DNSServiceRef`, implements `AsRawFd`, and deallocates in its own `Drop` meets
it: `AsyncFd` deregisters first and drops the owner second (`:978`). The order
the item warns about then holds by construction. The probe used this shape.

**A false wake-up can block the runtime thread.** `DNSServiceProcessResult`
reads with a blocking `recv`. On an empty blocking socket it would hang the
runtime, and neither the bound nor a drop could interrupt it. Apple's code
returns success on `EWOULDBLOCK` when the socket is non-blocking
(`dnssd_clientstub.c:1337`). So either make the socket non-blocking after
starting the lookup, or `poll` it with a zero timeout before each call.

**Reading answers.** A negative carries error -65554
(`kDNSServiceErr_NoSuchRecord`) and an address whose `sa_family` names the
family it answers. Hold the lookup's answers as a plain type fed one event at a
time. The criterion that supplies answers in place of the daemon's then needs
no FFI and can run on Linux too, if the type is not itself macOS-only.

**An absent daemon.** The published source retries with 1 s sleeps only on
Windows; elsewhere a failed connect returns at once
(`dnssd_clientstub.c:861-908`). The item says a few 1 s retries. Older macOS
releases may differ. Nothing in the design depends on it.

**No way to swap the daemon in a test.** The published source reads a
`DNSSD_UDS_PATH` environment variable, but the macOS 26.3 library ignored it in
the probe. `sandbox-exec` remains the way to cut the daemon off, and a hung
daemon cannot be simulated.

**Linking.** ziglang's `libSystem.tbd` in the local package cache exports
`DNSServiceGetAddrInfo`. The cross-build criterion still has to prove the link.

### 6. Runtimes and teardown

| | Blocking clients (five) | `HttpTransport` |
|---|---|---|
| Runtime | a `current_thread` runtime on reqwest's own thread, IO and time enabled (`blocking/client.rs:1419-1470`) | its own `current_thread` runtime (`bounded.rs:13`) |
| At the deadline | the caller stops waiting; the request task sees its reply channel close and drops the request (`forward`, `:1531`) | `within` drops the exchange inside `block_on` |
| On drop | closes the channel, then **joins** the thread (`:1402`), which drops the runtime | `client` drops, then `runtime`, in field order (`transport.rs:47-51`) |
| What can delay it | only a running blocking task | the same |

A `dns_sd` lookup is part of the request future, so it is freed with it and no
extra shutdown code is needed. In the probe, with a nonexistent `.local` name
and a 500 ms deadline:

| | Request ended | Drop took |
|---|---|---|
| blocking, `dns_sd` | 507 ms, timeout | 0.2 ms |
| blocking, `getaddrinfo` | 502 ms, timeout | 4.5 s |
| async, `dns_sd` | 504 ms | 0.1 ms |
| async, `getaddrinfo` | 504 ms | 4.5 s |

The criterion's 1 s limit separates them clearly. The one wait left is the
synchronous start of a lookup against a hung daemon, which is Q3.

### 7. Tests: what to reuse, and the traps

**Reuse**

- `cli/http-test-support`: `MockHTTPServer::start_on` takes any address,
  including `[::]:0`, and `hits` shows a request arrived. Its `base_url` holds
  the bound address, so a test must build the URL from its own host name and
  `address().port()`.
- `cli/config-adapters/tests/runner.rs:728`: a test that re-runs its own binary
  with `--exact` and an environment flag. The sandbox test can run itself under
  `sandbox-exec` the same way.
- `cli/launcher/tests/common/mod.rs:308` (`within`): fails a test that hangs.
- `cli/research-adapters/tests/http_transport.rs` and the three clients'
  `tests/transport.rs` already cover timeouts and redirects, and should pass
  unchanged.
- `cli/research-adapters/tests/page_transport_proxy.rs`: why a test that sets
  proxy variables sits alone in its binary.

**Traps on both platforms**

- Proxy variables on a developer's machine divert test requests. Call
  `no_proxy()` unless the proxy is the subject.
- A blocking client works on another thread, so a thread-local `tracing`
  subscriber sees nothing. Use an async client on a `current_thread` runtime,
  or a global subscriber (nextest runs each test in its own process).

**Traps on macOS**

- A name registered for a test needs **both** address families, and must be
  unique per process, as nextest runs tests in parallel.
- `/usr/bin/dns-sd -lo -P <service> _x._tcp local <port> <host> <address>`,
  once per family, registers a name on this machine only. In the probe a
  `dns_sd` client reached a listener through it and hickory failed. As a child
  process it needs no FFI in the test, so the criterion that keeps `unsafe` to
  one module holds. The test must wait for registration and stop the children.
- With the name pointing at loopback, a loopback listener is enough. A wildcard
  listener can raise the macOS firewall prompt on a developer's Mac.
- The sandbox rule must name `/private/var/run/mDNSResponder`. A rule for
  `/var/run/mDNSResponder` is accepted and blocks nothing. The item's
  requirement for a control lookup would catch this.
- `sandbox-exec` may fail inside another sandbox, such as an agent's.
- `example.com` is a real lookup, so that test depends on the network.

**Traps on Linux**

- hickory logs nothing for `localhost`, and `.invalid` never reaches its query
  step. Use a `.test` name.
- Only the policy and the answer-collecting type run there. Clippy, pup and
  public-api skip the macOS module (Q2).

### 8. The three facts to confirm before implementation

**1. Does `macos-latest` answer its own `.local` name? Not reliably, so do not
depend on it.**

- `macos-latest` is macOS 26 on arm64 (image 20261215.0569.1 in this
  repository's job 162941580648). Seventeen recent macOS job logs hold no
  evidence about the name itself.
- runner-images #12562 (open) shows the same step resolving the name on one
  runner and failing on the next. #14568 (open) reports about 35 s stalls on
  every macOS 15 instance tried.
- In #14409 (2026-07-21, open) a contributor to the images reproduced the stall
  and put it down to local network privacy on "macOS 15+". #10924, the request
  for that permission on runners, was closed as not fixable.
- Those reports use `getaddrinfo` with a canonical name, or `ping`, not
  `dns_sd`, and the detailed ones are for macOS 15.

The stalls suggest a nonexistent `.local` name also stalls there, which is what
the teardown criterion needs. **Still open:** whether a name registered with
`dns-sd -lo` is answered on the runner, since the privacy rule might cover it.
*Smallest check:* one `macos-latest` step that registers a name in both
families, runs `dns-sd -G v4v6 <name>` for 3 s, and does the same for a
nonexistent `.local` name.

**2. Does `sandbox-exec` work there? Yes; the deny profile is not yet proven
there.**

- fencesandbox/fence ran `sandbox-exec -p '(version 1)(allow default)'` in a
  passing `macos-latest` job on 2026-12-15 (run 49613617164, image
  `macos-26-arm64` 20261207.0551.1).
- On macOS 26.3 this profile made `dns_sd` fail at once with -65563
  (`kDNSServiceErr_ServiceNotRunning`), while hickory in the same process still
  resolved `localhost` and `example.com`:

  ```
  (version 1)
  (allow default)
  (deny network-outbound (literal "/private/var/run/mDNSResponder"))
  ```

*Smallest check:* in the same step, run `dns-sd -G v4v6 example.com` under that
profile and expect -65563.

**3. Which event does hickory emit? Settled.** `querying: <name> <type>` at
DEBUG, target `hickory_net::xfer::dns_handle` (hickory-net
`src/xfer/dns_handle.rs:63`), once per family, before anything is sent, so no
answer is needed. The code is not platform-specific, and no crate in `cli/`
sets a compile-time log limit. The probe saw it from a blocking client under a
global subscriber and from an async one under a thread-local subscriber. Assert
on the target and the looked-up name.

Both checks fit one throwaway job. Alternatively the plan can write those two
tests first and let the pull request's first run settle them.

### 9. The zoned-only network criterion

**What it needs**

- A Mac, or a macOS virtual machine, whose system DNS list holds only zoned
  link-local IPv6 addresses.
- Working routes to Linear apart from DNS. The network need not be IPv6-only: a
  dual-stack one qualifies if the router advertises its link-local address as
  the DNS server and DHCPv4 offers none. That is simpler, because Linear then
  need not be reachable over IPv6.
- A configured Linear team with an issue not yet in `meta/work/`, its
  credentials, and two builds: this change and its base commit.
- A router whose router advertisements and DHCP options can be edited. A small
  Linux box running `radvd` with an `RDNSS` entry for its own link-local
  address, and a DHCP server with no DNS option, would do. This was not tried.

**How to recognise one.** hickory reads the global DNS entry in
SystemConfiguration (`system_conf/apple.rs`), so that is the list to test. This
prints counts only and never an address:

```bash
echo 'show State:/Network/Global/DNS' | scutil | awk '
  /ServerAddresses :/ { in_list = 1; next }
  in_list && /}/ { in_list = 0 }
  in_list { total++; if ($3 ~ /^[Ff][Ee]80:.*%/) zoned++ }
  END { print "nameservers=" total+0, "zoned link-local=" zoned+0 }'
```

The network qualifies when both counts are equal and above zero. The filter was
tested on made-up input only; this machine's settings were not read.

**Two symptoms confirm it.** `dscacheutil -q host -a name example.com` answers,
so the system resolver works, while the base build fails with a connection
error. If both fail, the network has no working DNS and proves nothing. If both
work, another nameserver is present, often from a VPN or DHCPv4.

**Evidence.** The criterion asks for the machine's `scutil --dns` output with
addresses substituted. That output also holds search domains and VPN names,
which need substituting too.

## Code References

- `cli/Cargo.toml:77-87` - reqwest pin, and the comment to update
- `cli/linear-client/src/transport.rs:348-369` - `NotSent` and message wording
- `cli/research-adapters/src/bounded.rs:13-32` - runtime and `within`
- `cli/launcher/src/launch/outbound/resolve/fetcher.rs:262-283` - builder
- `cli/launcher/src/launch/outbound/tls.rs:10-21` - the launcher's TLS setup
- `cli/pup.ron:646` - the crate alternation
- `cli/process/src/lib.rs:85-124` - in-house per-OS FFI
- `tasks/lint/cli.py:7` - clippy's `--all-targets`
- `tests/integration/deny/test_bundled_trust_roots.py:27-74` - the scan

## Where the evidence disagrees with the item

1. **Own `.local` name** (Assumptions, Dependencies, first criterion). The item
   assumes the runner answers it. Use the registered name from the start.
2. **Completion rule** (Requirements). It fails a reachable one-family `.local`
   host at the bound. See Q4.
3. **Guard mechanism** (Requirements). The existing lane as it runs today would
   flag test code, which the item excludes.
4. **`default()` check** (Open Questions). A source check on the exported name
   misses an inferred `Default::default()`.
5. **Absent daemon** (Assumptions). The published source returns at once on
   macOS; the 1 s retries are Windows-only.
6. **`localhost`** (Requirements). hickory and the daemon also answer its
   subdomains.

The bundled-roots guard is an omission rather than a contradiction.

## Architecture Insights

- Boundaries here are held by many small source and graph checks. Moving a
  construction site means finding every check keyed on its old text.
- The policy fits the technical-library role as ADR-0069 defines it: an I/O
  primitive belonging to no context.
- Keeping the answer-collecting logic free of FFI leaves the part most likely
  to be wrong (completion, order, scope ids) testable and linted on Linux.

## Historical Context

- `meta/research/codebase/2026-12-27-draft-89tq9a-zoned-link-local-nameserver-resolver.md`
  - the PP-1081 research. It noted that reqwest's fallback was hiding the
  zoned nameserver from these six clients.
- `meta/decisions/ADR-0069-crate-dependency-rules-for-the-hexagonal-cli-workspace.md`
  - crate roles and their enforcement.
- `meta/reviews/work/PP-1084-macos-http-clients-resolve-hosts-through-the-system-resolver-review-1.md`
  - the item's review, ending at COMMENT.

## Related Research

- `meta/research/codebase/2026-08-17-PP-740-provider-client-crates-over-the-tracker-port.md`
- `meta/research/codebase/2026-10-06-PP-881-crate-dependencies-adr-0069.md`

External sources: runner-images issues
[#12562](https://github.com/actions/runner-images/issues/12562),
[#14568](https://github.com/actions/runner-images/issues/14568),
[#14409](https://github.com/actions/runner-images/issues/14409) and
[#10924](https://github.com/actions/runner-images/issues/10924);
[fence run 49613617164](https://github.com/fencesandbox/fence/actions/runs/49613617164);
[mDNSResponder-2881.120.11](https://github.com/apple-oss-distributions/mDNSResponder/tree/mDNSResponder-2881.120.11).

## Open Questions

For the user:

- Q4 (new): what a lookup does when one address family has answered and the
  other stays silent.
- Q1 to Q3 stand as the item records them, each with a default.

For planning:

- A newtype or an alias for the exported client type.
- A second clippy call over libraries and binaries, or suppressions at three
  test sites.
- The lookup bound, strictly below 10 s.
- When to run the two remaining `macos-latest` checks.
