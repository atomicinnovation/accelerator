---
type: "pr-description"
id: "383"
title: "[PP-1084] Share one HTTP client builder, and add a macOS resolver no client uses yet"
date: "2026-12-30T08:27:55+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1084"
parent: "work-item:PP-1084"
relates_to: ["work-item:PP-1081"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/383"
pr_number: 383
tags: ["cli", "dns", "macos", "http", "ffi"]
revision: "32d6ff5604b59fc2f004fe9df35c127f93a7ed18"
repository: "accelerator"
last_updated: "2026-12-30T08:27:55+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1084] Share one HTTP client builder, and add a macOS resolver no client uses yet

## Summary

The CLI's HTTP clients on macOS are moving from hickory-dns to the system's own
name lookup. This PR carries two phases of that work. Phase 2 makes all six
clients start from one new crate, `http-client`, and changes no behaviour.
Phase 3 adds the macOS resolver over Apple's `dns_sd` API, with its tests.

**No client uses the resolver yet**: every client still resolves through
hickory-dns on every platform. **PP-1084 stays open.** Phase 4 switches macOS
over.

The resolver holds the repository's first hand-declared FFI. All of its `unsafe`
code is in one file, `cli/http-client/src/system_resolver/daemon.rs`.

## How to read this PR

The two phases are in separate commits, in this order. They share a PR only
because macOS CI runners are scarce.

1. **Phase 2**, from "Add an http-client crate that hands out HTTP clients" to
   "Mark the http-client phase of the system resolver plan as done".
2. **Phase 3**, whose code is in three commits:
   - "Gather a host lookup's answers by address family": the rules for when a
     lookup has heard enough, with no FFI
   - "Resolve hosts through the system behind reqwest's resolver trait":
     `localhost`, the time limit and the log line
   - "Ask the system's DNS daemon for a host's addresses": **all the `unsafe`
     code**
3. The other commits change only documents and the Linear sync record.

## Changes

**Phase 2, no change in behaviour**

- `http_client::Client` and `http_client::blocking::Client` wrap reqwest's
  clients and hand out the builder. They have no `Default`, because reqwest's
  would skip the shared builder.
- The Linear (two), Jira, Shortcut, scholarly and launcher clients change one
  import and gain `.map(Client::from)`. Their time limits, redirect rules and
  trusted roots are untouched. The web page fetcher keeps its own builder,
  because it may reach only addresses its admission check vetted.
- A crate that may not name reqwest may not name `http-client` either.
- The trust-roots guard now names the exact seven files it must find, and also
  sees `ClientBuilder::new()`.

**Phase 3, built but not installed**

- The resolver asks for IPv4 and IPv6 and returns IPv6 first. Once one family
  has an address, it waits 2 s for the other. A whole lookup gets 8 s.
- It answers `localhost` and names under it without the daemon.
- A failed lookup is logged at debug level with its cause. It is never an I/O
  timeout, which reqwest would report as a timed-out request.
- On other targets a stand-in fails every lookup, so the code around the FFI is
  still linted and tested on Linux.
- `tokio`'s minimum version rises to 1.53.3, which is already the locked one. No
  third-party crate is added.

## The `unsafe` code

`lib.rs` denies `unsafe_code`, and only `mod daemon` allows it. Clippy's
`undocumented_unsafe_blocks` is denied too, so every block has a `// SAFETY:`
comment.

Two rules carry most of the argument:

- **One owner.** A `Query` alone owns the `dns_sd` service and the inbox that
  the callback writes to. Both live until its `drop`.
- **One user at a time.** The callback runs only inside
  `DNSServiceProcessResult`, which is called only through `&mut Query`.

| Where | What is `unsafe` | Why it is sound |
|---|---|---|
| `extern "C"` | Four `dns_sd` functions, declared by hand | Checked by eye against Apple's `dns_sd.h` |
| `Daemon::ask` | `AsyncFd::register_with_interest` | The socket must stay open while registered. Only dropping the `Query` closes it, and `AsyncFd` owns the `Query` and deregisters first. tokio's safe constructors are deprecated. |
| `impl Send for Query` | Moving two raw pointers between threads | Neither is tied to a thread, and `dns_sd` asks only that no two threads use one service at once |
| `Query::start` | `DNSServiceGetAddrInfo` | The pointers are valid for the call, and the inbox outlives the service |
| `Query::start` | `Box::from_raw` when the start fails | A failed start leaves no service that could use the inbox |
| `Query::inbox` | A `&mut` to the inbox | The borrow of the `Query` keeps the callback from running meanwhile |
| `Query::drain` | `DNSServiceProcessResult` | The service is live, and `&mut self` shows that no other reference to the inbox exists |
| `has_something_to_read` | `libc::poll` | It gets one valid `pollfd` |
| `as_raw_fd` | `DNSServiceRefSockFD` | The service is live, and the call only reads |
| `Query::drop` | `DNSServiceRefDeallocate`, then `Box::from_raw` | The service goes first, so nothing can call back into a freed inbox |
| `deliver` | The callback's context as a `&mut Inbox` | It is the inbox given at the start, with no other reference |
| `deliver` | Calling `socket_address` | Only for the two codes with which `dns_sd` defines the address |
| `socket_address` | Reading the family | Null is ruled out first |
| `socket_address` | Copying a `sockaddr_in` or `sockaddr_in6` (two blocks) | The family says which is there. The copy does not assume alignment. |

Two more blocks are in the tests: one calls the callback directly, the other
calls `libc::shutdown` on a waiting lookup's socket.

**Not proved by a test**: the soundness of `Send`, the order in which `AsyncFd`,
the service and the inbox go, and the match between the declarations and Apple's
header. They rest on reading the code. Nothing ran under a sanitiser or Miri.

**Accepted risk**: the socket stays blocking, because Apple's library takes a
message whose rest is late on a non-blocking one for a daemon that has gone. A
daemon that hangs while a lookup starts, or partway through a message, therefore
blocks the runtime thread. The user accepted this on 2026-12-30.

## What failing tests proved

Each line of the resolver below was broken on purpose, and the named test
failed.

| Broken on purpose | Test that failed |
|---|---|
| No `poll` before a read | `a_false_wake_up_does_not_block` |
| Reading on after an error | `a_daemon_that_goes_away_fails_the_lookup_at_once` |
| Address read beside an error that leaves it undefined | `the_callback_translates_each_kind_of_answer` (crashed with SIGSEGV) |
| Scope id of a link-local address dropped | `the_callback_translates_each_kind_of_answer` |
| "Added" flag ignored | `the_callback_translates_each_kind_of_answer`, `an_absent_family_is_reported_within_one_second` |
| `kDNSServiceFlagsReturnIntermediates` left out | `an_absent_name_is_reported_within_two_seconds`, `an_absent_family_is_reported_within_one_second` |
| An answer that promises more delivered at once | `an_answer_that_promises_more_is_held_for_the_next` |
| No limit on holding such an answer | `an_answer_is_delivered_although_the_promised_next_never_comes` |
| A failure does not release a held answer | `a_failure_releases_an_answer_held_for_more` |
| Failure carried as an I/O timeout | `an_unanswered_name_is_a_connection_failure_at_the_bound` |

The answer rules in `answers.rs` were tested the same way: address order,
duplicates, withdrawals, absent families, the 2 s wait, and a failure after an
address was found.

### Output of the red baselines

These are the baselines the plan asks for. Process IDs and backtrace notes are
left out.

<details>
<summary>Phase 2: the shared builder without hickory-dns</summary>

```
FAIL    [  0.053s] hickory_lookup a_client_resolves_through_hickory
  panicked at http-client/tests/hickory_lookup.rs:65:5:
  []
Summary [  0.058s] 1 test run: 0 passed, 1 failed
```

</details>

<details>
<summary>Phase 2: each client without its bundled trust roots</summary>

```
# one run for each file, each ending in "1 failed"
AssertionError: reqwest clients built without `.tls_certs_only(bundled roots)`
as the first builder call trust the host store:
  ['jira-client/src/transport.rs:80']
  ['launcher/src/launch/outbound/resolve/fetcher.rs:269']
  ['linear-client/src/transport.rs:109']
  ['linear-client/src/upload.rs:72']
  ['research-adapters/src/page_transport.rs:54']
  ['research-adapters/src/transport.rs:66']
  ['shortcut-client/src/transport.rs:130']
```

</details>

<details>
<summary>Phase 3: no <code>poll</code> before a read</summary>

```
FAIL    [  1.088s] daemon::tests::a_false_wake_up_does_not_block
  reading ended although nothing had been sent: Timeout
TIMEOUT [ 60.018s] daemon_tests::an_absent_family_is_reported_within_one_second
Summary [ 60.551s] 7/9 tests run: 5 passed, 1 failed, 1 timed out
```

</details>

<details>
<summary>Phase 3: no stop at the first read error</summary>

```
FAIL    [  1.231s] daemon::tests::a_daemon_that_goes_away_fails_the_lookup_at_once
  the lookup ended: Timeout
Summary [  1.269s] 9 tests run: 8 passed, 1 failed
```

</details>

<details>
<summary>Phase 3: the failure carried as <code>io::ErrorKind::TimedOut</code></summary>

```
FAIL    [  1.016s] daemon_tests::an_unanswered_name_is_a_connection_failure_at_the_bound
  reqwest::Error { kind: Request, source: hyper_util::client::legacy::Error(
    Connect, ConnectError("dns error", DnsError { inner: Custom {
      kind: TimedOut, error: Unanswered } })) }
Summary [  1.230s] 9 tests run: 8 passed, 1 failed
```

</details>

<details>
<summary>Phase 3: without <code>kDNSServiceFlagsReturnIntermediates</code></summary>

```
FAIL    [  2.037s] daemon_tests::an_absent_family_is_reported_within_one_second
  assertion failed: started.elapsed() < Duration::from_secs(1)
FAIL    [  8.011s] daemon_tests::an_absent_name_is_reported_within_two_seconds
  left: Err(Unanswered)
  right: Err(NoAddress)
Summary [  8.235s] 9 tests run: 7 passed, 2 failed
```

</details>

## Testing

Run on a Mac, after the rebase onto `main`:

- [x] `mise run test:unit:cli --filter 'package(http-client) or
  package(http-test-support)'`: 72 passed, none skipped
- [x] `mise run fix` and `mise run check` exit 0
- [x] The bare `mise run` exits 0
- [ ] `test-unit` passes in CI on `ubuntu-latest` and `macos-latest`
- [ ] `check-cli` passes in CI. It alone lints the Linux build of the resolver.

## Notes for Reviewers

- **Where to look hardest**: `daemon.rs`, above all `drain`, `inbox`, `drop` and
  the declarations. CI has no macOS lint step, so only a Mac lints that file.
- **After a failure**: a lookup that fails keeps its service until it is dropped,
  and never reads it again. Apple's library slows down a caller that keeps
  reading a failed service.
- **The 100 ms limit** on an answer that promises more is not in the original
  plan. Apple's library drops alias steps, so what was promised may never come.
- **Unused code**: the resolver's constructor carries `expect(dead_code)`, which
  stops compiling once Phase 4 uses it.
- **Linear sync record**: the update to `last-sync.json` covers PP-1084 alone.
- The plan's Decision Log, D8 to D25, gives the reason for each choice.

## Context

- Work item:
  `meta/work/PP-1084-macos-http-clients-resolve-hosts-through-the-system-resolver.md`
- Plan: `meta/plans/2026-12-30-PP-1084-macos-system-resolver.md`, Phases 2 and 3
- Phase 1, which proved the test methods on the macOS runner: #378
