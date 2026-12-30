---
type: "pr-review"
id: "383-review-1"
title: "[PP-1084] Share one HTTP client builder, and add a macOS resolver no client uses yet"
date: "2026-12-30T08:59:27+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:383"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "safety", "compatibility"]
review_number: 1
pr_number: 383
tags: ["cli", "dns", "macos", "http", "ffi"]
last_updated: "2026-12-30T08:59:27+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #383 - [PP-1084] Share one HTTP client builder, and add a macOS resolver no client uses yet

**Verdict:** COMMENT

Both phases are in good shape, and nothing here is critical. I found no `unsafe` operation that misbehaves on current macOS, and no change of behaviour in the six clients. Two points are major. The safety comment on the callback claims more than Apple's header promises. And the one call that stops the resolver from hanging its thread is not held by any test. No client uses the resolver yet, so both can be settled before Phase 4.

Counts: 0 critical, 2 major, 10 minor, 8 suggestions.

### Cross-Cutting Themes

- **What the header promises and what the library does** (flagged by: safety, compatibility): reading the address beside "no such record" relies on observed behaviour, but the comment and the description call it defined.
- **The 100 ms hold sits outside `gather`** (flagged by: correctness, safety, architecture): `gather` cannot see an answer held in the inbox, so it can lose one at its deadline.
- **Lines that keep the resolver safe but that no test holds** (flagged by: test coverage): clearing readiness, releasing the service, the start of the 2 s wait, and the failed start.

### The two decisions already made

- **The 2 s wait**: nothing found changes its basis. The comment about withdrawal concerns a lookup that no longer has any address.
- **The hung daemon**: nothing found changes its basis. A daemon that refuses the connection is a different case, and a probe under a sandbox got -65563 in about 1 ms, with no blocking.

### Strengths

- ✅ Ownership is simple and right. `AsyncFd` deregisters before the `Query` drops, and the service goes before the inbox. That holds on every path, including a lookup dropped at any await.
- ✅ The `Send` claim is sound: the callback runs only inside `DNSServiceProcessResult`, which needs `&mut Query`. `Sync` is neither claimed nor needed.
- ✅ The four declarations, the callback type and all the constants match `dns_sd.h`.
- ✅ Link-local addresses keep their scope. A probe confirmed that `dns_sd` puts the interface in the scope of an address such as `fe80::1%en0`, and leaves other addresses unscoped.
- ✅ Polling before each read, and stopping at the first error, prevents both a blocked read and a busy loop on a dead socket.
- ✅ The six client changes are one import and one conversion each. reqwest's own conversion keeps the 30 s blocking default. Timeouts, redirects, roots, proxies and user agent are as before.
- ✅ Other targets get only a small stand-in, with no new third-party crate. CI's Linux lint, unit and integration jobs pass.
- ✅ The answer rules are tested on paused time, on every target, with both limits checked.

### General Findings

- 🔵 **Test Coverage** (minor): Existing tests pin most of the six clients' settings, but not all. From reading: the Linear upload timeout is checked only as a constant, and the launcher's 3 s connect timeout and its `https_only` setting after a redirect have no test that would fail without them. These gaps are older than this PR, but Phase 4 changes all six clients again, so it is worth closing them first.

### Additional Findings

- 🔵 `cli/http-client/src/system_resolver/daemon.rs:351` — `PROMPTLY` is 1 s of real time with no retry. A longer limit, about 10 s, would catch the same hangs and tolerate a busy runner (Test Coverage, minor)
- 🔵 `cli/http-client/src/system_resolver/daemon.rs:137-143` — No test runs the failed start, which has an `unsafe` block of its own. The plan notes that a label over 63 characters is refused with -65540, so a test needs no sandbox (Test Coverage, suggestion)
- 🔵 `cli/http-client/src/system_resolver/daemon.rs:293-295` — An error for one family ends the lookup if it is read alone, but not if an address is read with it. Not shown to happen with the real daemon (Correctness, suggestion)
- 🔵 `cli/http-client/tests/blocking_client.rs:36-42` — The `Debug` comparison does not see the blocking timeout, roots, `https_only`, read timeout or pool limits, so it does not prove that nothing changed (Test Coverage, suggestion)
- 🔵 `cli/http-client/src/system_resolver/unsupported.rs:15-19` — `match *self {}` would let the compiler prove that `next_batch` cannot run (Code Quality, suggestion)
- 🔵 `cli/http-client/src/system_resolver/answers.rs:138-144` — `Found::is_empty` means "no address", so a lookup can be both empty and complete; `has_address` would read better (Code Quality, suggestion)
- 🔵 `cli/http-client/src/system_resolver/answers.rs:44-51` — Clearer field names on `Patience` could replace its three comments (Code Quality, suggestion)
- 🔵 `cli/http-client/src/system_resolver/daemon.rs:368-374` — `on_a_runtime` is written twice in the crate (Code Quality, suggestion)
- 🔵 `cli/pup.ron:516` — The rule name mentions hickory only, but the rule also denies spawning (Code Quality, suggestion)

### What was checked

The 34 `http-client` tests pass on a Mac at this commit. Two of the sequences below were reproduced, and three lines were removed or changed to see whether a test failed, all in a scratch copy. The three macOS CI jobs had not started when this was written. Nothing ran under a sanitiser or Miri, and no lookup was tried with search domains, a VPN or a network with only link-local nameservers.

## Inline Comments

### `cli/http-client/src/system_resolver/daemon.rs:261-263` — The header leaves the address undefined for `NO_SUCH_RECORD` too
**Severity**: major | **Confidence**: high | **Lens**: safety, compatibility

This contract says `address` is valid with `NO_SUCH_RECORD`, and that `dns_sd` leaves it undefined for other errors. Apple's `dns_sd.h` promises less for `DNSServiceGetAddrInfoReply`: "Other parameters are undefined if errorCode is nonzero". It makes no exception for -65554. `deliver` therefore reads through a pointer that the documented API does not promise is valid. The PR description's `unsafe` table repeats the claim.

In practice it works. A small C probe on this macOS got a non-null address of the right family with every -65554 answer.

**Impact**: The soundness of this read rests on observed behaviour, but the comment presents it as a guarantee. If a macOS release passed a stale, non-null pointer here, the read would be undefined behaviour and could crash the CLI. The null check would not catch that.

**Suggestion**: At least correct the comment and the description: the header leaves `address` undefined with any error, and reading it with `NO_SUCH_RECORD` relies on what Apple's library does. Record that reliance in the Decision Log. To stay inside the documented API, start one lookup per family, so that the lookup itself says which family is absent.

---

### `cli/http-client/src/system_resolver/daemon.rs:97-98` — Removing `clear_ready` hangs the runtime thread, and every test still passes
**Severity**: major | **Confidence**: high | **Lens**: test coverage

`clear_ready()` is what makes the loop wait after the first answer. I removed it in a scratch copy of the crate, and all 28 unit tests passed. I then asked for `broadcasthost`, took its answers and kept waiting under a 500 ms tokio timeout. With the call, the timeout fired at 500 ms. Without it, the thread was still stuck after 5 s: the socket always looks ready, so the loop never yields and no timeout can end it.

The code is right today. The gap is that nothing holds it there. In my run, no daemon test had to wait again after a read.

**Impact**: A later edit could hang a client whenever one family answers and the other stays silent. Neither the 8 s bound nor a drop could stop it. Phase 4 plans a one-family `.local` test that should cover this, but the FFI code merges first.

**Suggestion**: Add a test here that drains `broadcasthost`, then asserts that a further `next_batch()` ends at a short `timeout`. Run it through `in_the_background`, so that a hang fails the test. It needs no registered name.

---

### `cli/http-client/src/system_resolver/daemon.rs:88-101` — An answer held for more is lost if time runs out during the hold
**Severity**: minor | **Confidence**: high | **Lens**: correctness, safety, architecture

An answer that promises more stays in the inbox for up to 100 ms. If `gather` reaches its deadline in that time, it drops this future and never looks in the inbox.

Sequence: IPv6 stays silent; at 7.95 s `198.51.100.1` arrives with the "more coming" flag, and the alias step that follows is dropped by the library; at 8 s the lookup returns `Unanswered`. I reproduced this in a scratch copy, with a held answer and a 50 ms bound. A second family's address can be lost in the same way at the end of the 2 s wait. The 100 ms also restarts on every wake-up, so it is not a strict maximum.

**Impact**: A host whose address was received is reported as unanswered. The window is narrow, but D24 was added to prevent this loss and does not list it as a cost.

**Suggestion**: Let `gather` take what is still held before it decides. Moving the hold into `gather`, beside `bound` and `grace`, would do that and would also let CI lint and test the rule on Linux. If the window is acceptable, add it to D24's costs.

---

### `cli/http-client/src/system_resolver/answers.rs:101-103` — The 2 s limit still applies after the only address is withdrawn
**Severity**: minor | **Confidence**: high | **Lens**: correctness

`give_up` is shortened when the first address arrives, and is not restored if that address is withdrawn.

Sequence: `198.51.100.1` arrives at 0 s and is withdrawn at 0.1 s; a replacement would arrive at 3.1 s. In a scratch copy this returned `Unanswered` after 2 s, although the bound is 8 s. `a_withdrawn_address_is_not_returned` misses it, because its address and withdrawal are in one batch.

This does not question the 2 s wait itself. That decision covers a lookup where one family has an address, and here neither has. The plan does say that a shortened wait stays shortened, but not that a lookup with no address can then fail 6 s early.

**Impact**: A rare lookup fails early, and its message says that nobody answered in time.

**Suggestion**: Keep the two deadlines apart, and apply the shorter one only while an address is held. If the early failure is intended, say so in D14 and in the comment on `grace`.

---

### `cli/http-client/src/system_resolver.rs:22-24` — 10 s is not the shortest connect timeout a client sets
**Severity**: minor | **Confidence**: high | **Lens**: test coverage, correctness

The launcher's help fetcher sets 3 s (`HELP_CONNECT_TIMEOUT` in `fetcher.rs`), and it is one of the six clients. So the comment is wrong, and `the_lookup_bound_is_clearly_below_ten_seconds` hard-codes the same figure as `shortest_connect_timeout` and passes. The plan knows about the 3 s: it uses it when it sets the 2 s wait.

**Impact**: From Phase 4, a help lookup that nobody answers will end as a 3 s connect timeout, which is the outcome this comment says the bound prevents.

**Suggestion**: Name 10 s as the launcher's normal connect timeout, and say that the help fetcher's 3 s is an exception. Rename the variable in the test. No test pins the lower side of either production value, so also assert that `SECOND_FAMILY_GRACE` is above 1 s and below 3 s, which is what the plan relies on.

---

### `cli/http-client/src/system_resolver/daemon.rs:205-215` — No test notices a service that is never released
**Severity**: minor | **Confidence**: high | **Lens**: test coverage

I removed `DNSServiceRefDeallocate` from `drop` in a scratch copy, and all 28 unit tests passed. The description says that the order of release is not proved by a test, but not that the release itself is unproved.

**Impact**: Without it, each lookup would leak a socket and leave its query running in the system's daemon.

**Suggestion**: Start a `Daemon` for the unregistered name, keep its raw descriptor, drop it, and assert that `fcntl(fd, F_GETFD)` fails with `EBADF`. nextest gives each test its own process, so the number is unlikely to be reused.

---

### `cli/http-client/tests/hickory_lookup.rs:60-71` — Only the async client is shown to use hickory-dns, but five of the six clients are blocking
**Severity**: minor | **Confidence**: high | **Lens**: test coverage

If `blocking::Client::builder()` stopped starting from the shared builder, or gained `.no_hickory_dns()`, every test would still pass. The builder comparison in `blocking_client.rs` cannot see it, because reqwest's `Debug` output shows neither the resolver nor, for the blocking builder, the total timeout.

**Impact**: The claim that lookups do not change is tested for one client of six. Phase 4 will install the resolver at the point this test does not cover.

**Suggestion**: Add a blocking case here. A blocking client works on its own thread, so use `set_global_default` and not `with_default`. nextest runs each test in its own process, so the two cases will not clash.

---

### `cli/http-client/src/system_resolver/daemon.rs:293-295` — An unreadable address is reported as "dns_sd error 0"
**Severity**: minor | **Confidence**: high | **Lens**: code quality

This arm also takes the case where `dns_sd` reports success but the address is null or of an unknown family. The failure then reads `dns_sd error 0`.

**Impact**: Zero is the library's success code, so the one log line for the failed lookup points away from the cause.

**Suggestion**: Give the case its own `Fault` variant, with a message such as "dns_sd gave an address that could not be read". `the_callback_translates_each_kind_of_answer` expects the code 0 today and would change with it.

---

### `cli/http-client/src/system_resolver/answers.rs:91-104` — No test shows that the 2 s wait runs from the first address
**Severity**: minor | **Confidence**: high | **Lens**: test coverage

`give_up` is only ever lowered, so the wait starts when the first address arrives. No test sends a second batch while the other family is still silent. I made the wait restart on each batch in a scratch copy, and all 13 tests in this file passed.

**Impact**: A host whose IPv4 addresses arrive in several batches could wait up to 8 s for a silent IPv6 answer, with the suite green.

**Suggestion**: Add a case where a second IPv4 address arrives 1 s after the first, and assert that the lookup took `PATIENCE.grace`.

---

### `cli/http-client/src/lib.rs:17-19` — The doc comment states a guarantee the type does not give
**Severity**: minor | **Confidence**: high | **Lens**: code quality

The comment says that the builder came from `Client::builder`, but the public `From<reqwest::Client>` accepts any reqwest client. `blocking.rs` repeats the sentence.

**Impact**: A maintainer could take a `Client` as proof that the shared lookup applies. It is not, at least until Phase 6 adds its guard.

**Suggestion**: Say that the conversion trusts its caller to have started from `Client::builder`, or drop the first sentence and keep the reason for having no `Default`.

---

## Per-Lens Results

### Architecture

**Summary**: Sound. One small crate owns how a client looks up a host, the resolver is private, and the FFI sits behind a narrow trait.

**Strengths**: Every rule that denies reqwest also denies `http_client`, and a test keeps later rules in step.

**Comments**:

- `cli/http-client/src/system_resolver/daemon.rs:88-101`, An answer held for more is lost if time runs out during the hold (minor, high confidence)

**General Findings**: none.

### Code Quality

**Summary**: Readable and well factored, with small faults in one message, one doc comment and some names.

**Strengths**: Each `unsafe` block is small and justified on its own terms, and failures are typed.

**Comments**:

- `cli/http-client/src/system_resolver/daemon.rs:293-295`, An unreadable address is reported as "dns_sd error 0" (minor, high confidence)
- `cli/http-client/src/lib.rs:17-19`, The doc comment states a guarantee the type does not give (minor, high confidence)
- `cli/http-client/src/system_resolver/unsupported.rs:15-19`, `match *self {}` would let the compiler prove that `next_batch` cannot run (suggestion, not posted inline)
- `cli/http-client/src/system_resolver/answers.rs:138-144`, `Found::is_empty` means "no address", so a lookup can be both empty and complete; `has_address` would read better (suggestion, not posted inline)
- `cli/http-client/src/system_resolver/answers.rs:44-51`, Clearer field names on `Patience` could replace its three comments (suggestion, not posted inline)
- `cli/http-client/src/system_resolver/daemon.rs:368-374`, `on_a_runtime` is written twice in the crate (suggestion, not posted inline)
- `cli/pup.ron:516`, The rule name mentions hickory only, but the rule also denies spawning (suggestion, not posted inline)

**General Findings**: none.

### Test Coverage

**Summary**: Strong for new FFI code, but a few resolver lines and client settings could break with every test green.

**Strengths**: The answer rules are deterministic, and the trust-roots guard now names its exact seven files.

**Comments**:

- `cli/http-client/src/system_resolver/daemon.rs:97-98`, Removing `clear_ready` hangs the runtime thread, and every test still passes (major, high confidence)
- `cli/http-client/src/system_resolver.rs:22-24`, 10 s is not the shortest connect timeout a client sets (minor, high confidence)
- `cli/http-client/src/system_resolver/daemon.rs:205-215`, No test notices a service that is never released (minor, high confidence)
- `cli/http-client/tests/hickory_lookup.rs:60-71`, Only the async client is shown to use hickory-dns, but five of the six clients are blocking (minor, high confidence)
- `cli/http-client/src/system_resolver/answers.rs:91-104`, No test shows that the 2 s wait runs from the first address (minor, high confidence)
- `cli/http-client/src/system_resolver/daemon.rs:351`, `PROMPTLY` is 1 s of real time with no retry. A longer limit, about 10 s, would catch the same hangs and tolerate a busy runner (minor, not posted inline)
- `cli/http-client/src/system_resolver/daemon.rs:137-143`, No test runs the failed start, which has an `unsafe` block of its own. The plan notes that a label over 63 characters is refused with -65540, so a test needs no sandbox (suggestion, not posted inline)
- `cli/http-client/tests/blocking_client.rs:36-42`, The `Debug` comparison does not see the blocking timeout, roots, `https_only`, read timeout or pool limits, so it does not prove that nothing changed (suggestion, not posted inline)

**General Findings**: the settings of the six clients that no test pins (minor).

### Correctness

**Summary**: Sound on its main paths: every wait has a limit, faults follow the answers read before them, and no readiness event is lost.

**Strengths**: tokio ignores a clear that carries an old tick, so data that arrives during a drain still wakes the task.

**Comments**:

- `cli/http-client/src/system_resolver/daemon.rs:88-101`, An answer held for more is lost if time runs out during the hold (minor, high confidence)
- `cli/http-client/src/system_resolver/answers.rs:101-103`, The 2 s limit still applies after the only address is withdrawn (minor, high confidence)
- `cli/http-client/src/system_resolver.rs:22-24`, 10 s is not the shortest connect timeout a client sets (minor, high confidence)
- `cli/http-client/src/system_resolver/daemon.rs:293-295`, An error for one family ends the lookup if it is read alone, but not if an address is read with it. Not shown to happen with the real daemon (suggestion, not posted inline)

**General Findings**: none.

### Safety

**Summary**: No operation is unsound given how `dns_sd` is observed to behave. One stated contract is not true against the header.

**Strengths**: Dropping the lookup at any await releases the socket, the service and the inbox.

**Comments**:

- `cli/http-client/src/system_resolver/daemon.rs:261-263`, The header leaves the address undefined for `NO_SUCH_RECORD` too (major, high confidence)
- `cli/http-client/src/system_resolver/daemon.rs:88-101`, An answer held for more is lost if time runs out during the hold (minor, high confidence)

**General Findings**: none.

### Compatibility

**Summary**: The client moves change no behaviour, non-macOS builds are unaffected, and the declarations match the header.

**Strengths**: The conversion to a blocking builder is reqwest's own and keeps its defaults.

**Comments**:

- `cli/http-client/src/system_resolver/daemon.rs:261-263`, The header leaves the address undefined for `NO_SUCH_RECORD` too (major, high confidence)

**General Findings**: none.

---
*Review generated by /accelerator:review-pr*
