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
revision: "9240492f615b5af6754df188383dc47cc59b9c5d"
repository: "accelerator"
last_updated: "2026-12-30T13:00:46+00:00"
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

The two phases are in separate commits, in this order, and the changes made
after the reviews follow them. The phases share a PR only because macOS CI
runners are scarce.

1. **Phase 2**, from "Add an http-client crate that hands out HTTP clients" to
   "Mark the http-client phase of the system resolver plan as done".
2. **Phase 3**, whose code is in three commits:
   - "Gather a host lookup's answers by address family": the rules for when a
     lookup has heard enough, with no FFI
   - "Resolve hosts through the system behind reqwest's resolver trait":
     `localhost`, the time limit and the log line
   - "Ask the system's DNS daemon for a host's addresses": **all the `unsafe`
     code**
3. **After the first review**, seven commits from "Pin what a waiting DNS lookup
   must do and release" on. Three change how the resolver works: when the 2 s
   wait counts, what happens to an address that promises more, and one query for
   each address family.
4. **After the second review**, which found no fault in the code, only tests and
   documents change.
5. The other commits change only documents and the Linear sync record.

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

- The resolver asks for IPv4 and IPv6, each with a query of its own, and returns
  IPv6 first. Once one family has an address, it waits 2 s for the other. A
  whole lookup gets 8 s.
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
  the callback writes to. Both live until its `drop`. A lookup has two, one for
  each address family.
- **One user at a time.** The callback runs only inside
  `DNSServiceProcessResult`, which is called only through `&mut Query`.

| Where | What is `unsafe` | Why it is sound |
|---|---|---|
| `extern "C"` | Four `dns_sd` functions, declared by hand | Checked by eye against Apple's `dns_sd.h` |
| `Daemon::ask_for` | `AsyncFd::register_with_interest` | The socket must stay open while registered. Only dropping the `Query` closes it, and `AsyncFd` owns the `Query` and deregisters first. tokio's safe constructors are deprecated. |
| `impl Send for Query` | Moving two raw pointers between threads | Neither is tied to a thread, and `dns_sd` asks only that no two threads use one service at once |
| `Query::start` | `DNSServiceGetAddrInfo` | The pointers are valid for the call, and the inbox outlives the service |
| `Query::start` | `Box::from_raw` when the start fails | A failed start leaves no service that could use the inbox |
| `Query::inbox` | A `&mut` to the inbox | The borrow of the `Query` keeps the callback from running meanwhile |
| `Query::drain` | `DNSServiceProcessResult` | The service is live, and `&mut self` shows that no other reference to the inbox exists |
| `has_something_to_read` | `libc::poll` | It gets one valid `pollfd` |
| `as_raw_fd` | `DNSServiceRefSockFD` | The service is live, and the call only reads |
| `Query::drop` | `DNSServiceRefDeallocate`, then `Box::from_raw` | The service goes first, so nothing can call back into a freed inbox |
| `deliver` | The callback's context as a `&mut Inbox` | It is the inbox given at the start, with no other reference. This relies on the context being passed back beside an error too: see below. |
| `deliver` | Calling `socket_address` | Only when there is no error, the one case in which `dns_sd.h` defines the address |
| `socket_address` | Reading the family | Null is ruled out first |
| `socket_address` | Copying a `sockaddr_in` or `sockaddr_in6` (two blocks) | The family says which is there. The copy does not assume alignment. |

Three more blocks are in the tests: one calls the callback directly, one calls
`libc::shutdown` on a waiting query's socket, and one asks `libc::fcntl` whether
a dropped query's socket is closed.

**What Apple's header leaves undefined**: it says that every parameter but the
error is "undefined if errorCode is nonzero", and "no such record" is such an
error. An earlier version read the address beside it to learn which family was
absent, and called that defined. It was not. Now each family has a query of its
own, which says which family is absent, and nothing but the code is read. One
reliance is left: the callback uses its `context` beside an error, because there
is no other way to the inbox. The header describes the context as the pointer
that was passed.

**Not proved by a test**: the soundness of `Send`, the order in which `AsyncFd`,
the service and the inbox go, and the match between the declarations and Apple's
header. They rest on reading the code. Nothing ran under a sanitiser or Miri.

**Accepted risk**: the socket stays blocking, because Apple's library takes a
message whose rest is late on a non-blocking one for a daemon that has gone. A
daemon that hangs while a lookup starts, or partway through a message, therefore
blocks the runtime thread. The user accepted this on 2026-12-30.

## What failing tests proved

Each line of the resolver below was broken on purpose, and the named test
failed. The rows about the "added" flag, the scope id,
`kDNSServiceFlagsReturnIntermediates`, reading on after an error and the I/O
timeout come from before the first review, and were not repeated after it.

The tests in the first two rows, and two others that could hang, fail after 5 s.
A lookup gives up at 8 s anyway, so the limit is below that. With a limit of
10 s, a lookup that took 7 s to notice a lost daemon passed. With 5 s it fails.

| Broken on purpose | Test that failed |
|---|---|
| No `poll` before a read | `a_false_wake_up_does_not_block` |
| Reading on after an error | `a_daemon_that_goes_away_fails_the_lookup_at_once` |
| Not clearing the socket's readiness after a read | `a_lookup_waits_again_once_it_has_read_everything` |
| Watching one query's socket only | the same test, `an_absent_family_is_reported_within_one_second`, `an_absent_name_is_reported_within_two_seconds` |
| `dns_sd` service not released | `dropping_a_query_closes_its_socket` |
| Failed start treated as a start | `a_name_the_daemon_refuses_fails_at_the_start` |
| Failure delivered before answers already read | `answers_read_before_a_failure_are_delivered_first` |
| Address read beside "no such record" | `an_absent_record_is_of_the_family_asked_for_whatever_comes_with_it`, with a bad pointer (crashed with SIGSEGV) |
| The two families' queries swapped | `an_absent_family_is_reported_within_one_second` |
| Scope id of a link-local address dropped | `the_callback_translates_each_kind_of_answer` |
| "Added" flag ignored | `the_callback_translates_each_kind_of_answer`, `an_absent_family_is_reported_within_one_second` |
| `kDNSServiceFlagsReturnIntermediates` left out | `an_absent_name_is_reported_within_two_seconds`, `an_absent_family_is_reported_within_one_second` |
| A promise of more ignored | `a_promised_address_is_waited_for`, `a_promise_that_is_not_kept_is_soon_given_up_on` |
| The wait for a promise counted from the last answer of either family | `an_old_promise_does_not_delay_a_late_second_family` |
| The 2 s wait started again by each address | `a_later_address_does_not_extend_the_grace_period` |
| The 2 s wait kept after the only address is withdrawn | `the_grace_period_starts_afresh_once_the_only_address_is_withdrawn` |
| Failure carried as an I/O timeout | `an_unanswered_name_is_a_connection_failure_at_the_bound` |

The answer rules in `answers.rs` were tested the same way: address order,
duplicates, withdrawals, absent families, the 2 s wait, and a failure after an
address was found.

### Output of the red baselines

These are the baselines the plan asks for, from when each phase was built.
Process IDs and backtrace notes are left out. The blocking client's own hickory
test, added after the first review, failed alone when only the blocking builder
went without hickory-dns.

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

Run on a Mac, on the code as it stands after the second review:

- [x] `mise run test:unit:cli --filter 'package(http-client)'`: 44 passed, none
  skipped
- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0 at the top
  of the stack, #390, which holds this PR's commits. Only the stack's PR
  descriptions changed after that run
- [ ] `test-unit` passes in CI on `ubuntu-latest` and `macos-latest`, on #390
- [ ] `check-cli` passes in CI, on #390. It alone lints the Linux build of the
  resolver.

No lookup was tried with search domains, a VPN or a network with only link-local
nameservers.

## Notes for Reviewers

- **Stacked, and merged together through #390.** #388, #386, #380, #385, #389,
  #383, #387 and #390 are stacked in this order on #384. This PR sits on #389
  and holds the commits below it until they merge. #390 is merged with a merge
  commit, which brings all eight to `main`.
- **Where to look hardest**: `daemon.rs`, above all `poll_next_batch`, `drain`,
  `inbox`, `drop` and the declarations. CI has no macOS lint step, so only a Mac
  lints that file.
- **After a failure**: a lookup that fails keeps its service until it is dropped,
  and never reads it again. Apple's library slows down a caller that keeps
  reading a failed service.
- **Two queries for each lookup** cost a second socket and a second start of a
  few milliseconds. In Apple's published source the daemon already runs a
  request for both families as two separate queries, so the answers are the
  same, with one exception. The callback now ignores a "more coming" flag beside
  "no such record", because the header leaves it undefined there. An address that
  followed such an answer within 100 ms is now missed if the other family has
  already answered. No probe of the real daemon showed that flag there.
- **The 100 ms limit** on waiting for what an answer promised is not in the
  original plan. Apple's library drops alias steps, so what was promised may
  never come. The address itself is recorded at once, so it cannot be lost.
- **The launcher's help fetch** gives a connection 3 s, less than the lookup's
  8 s. From Phase 4, a help host that nobody answers for is reported as a slow
  connection.
- **Unused code**: the resolver's constructor carries `expect(dead_code)`, which
  stops compiling once Phase 4 uses it.
- **Linear sync record**: the update to `last-sync.json` covers PP-1084 alone.
- The plan's Decision Log, D8 to D29, gives the reason for each choice. D26 to
  D29 come from the first review.

## Context

- Work item:
  `meta/work/PP-1084-macos-http-clients-resolve-hosts-through-the-system-resolver.md`
- Plan: `meta/plans/2026-12-30-PP-1084-macos-system-resolver.md`, Phases 2 and 3
- Phase 1, which proved the test methods on the macOS runner: #378
