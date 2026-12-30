---
type: "pr-review"
id: "383-review-2"
title: "[PP-1084] Share one HTTP client builder, and add a macOS resolver no client uses yet"
date: "2026-12-30T11:24:00+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:383"
relates_to: ["pr-review:383-review-1"]
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "safety", "compatibility", "documentation"]
review_number: 2
pr_number: 383
tags: ["cli", "dns", "macos", "http", "ffi"]
last_updated: "2026-12-30T11:24:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #383 - [PP-1084] Share one HTTP client builder, and add a macOS resolver no client uses yet

**Verdict:** COMMENT

This is a narrow second review of the changes from 56fb1650 to d1fadfad. I found no fault in the code. The `unsafe` blocks are sound with two services in one lookup, and I could not make a wait spin, outlast its bound or lose an address it had received. What is left is three statements in the documents that are out of date, and one small change in behaviour that is not written down.

Counts: 0 critical, 0 major, 2 minor, 2 suggestions.

### Strengths

- ✅ **Each query keeps to its own inbox.** Every start allocates its own inbox and passes only that pointer. The two services share no connection, so reading one cannot write to the other's inbox.
- ✅ **Nothing leaks when the second start fails.** I limited the process's open files so that the first query started and the second did not. Over 20 tries, every descriptor was released.
- ✅ **A drop during a wait is clean.** About 400 lookups were dropped at different moments, some on another thread and some with their runtime. The descriptor counts I took afterwards were unchanged. The same runs passed under Guard Malloc, which stops a program that touches freed memory.
- ✅ **The waits end.** 200,000 random sequences on paused time never outlasted 8 s, never ended early while a family was missing, and never lost an address. A socket kept busy with messages that the library drops did not hold a lookup past its bound.
- ✅ **An answer sent just before the daemon goes away is kept**, in 500 runs out of 500.
- ✅ **Old and new agree.** Twenty names, ten times each, gave the same addresses with the family order unchanged, and the slowest new lookup took under 5 ms.

### What was checked

- The 44 `http-client` tests pass at this head on a Mac.
- I broke eleven lines on purpose in a scratch copy: seven in the binding and four in the answer rules. The suite caught all eleven. Ten rows of the description name the right tests; the other is the first finding.
- With the stand-in resolver selected in place of the macOS one, the library passes clippy on a Mac. That is not a Linux build.

**Not checked**: a daemon that hangs or restarts, search domains, a VPN, a network with only link-local nameservers, a real host whose address is withdrawn, and other macOS versions. The claim that the daemon already splits a two-family request comes from the plan and was not read in Apple's source. AddressSanitizer and Miri were not run. CI has not run on this head because of the known conflict.

## Inline Comments

### `meta/prs/383-description.md:156` — The test named for reading the address beside "no such record" does not fail for that
**Severity**: minor | **Confidence**: high | **Lens**: documentation

This row says that reading the address beside "no such record" made `the_callback_translates_each_kind_of_answer` crash. I put that read back in a scratch copy. That test passed. The one that crashed with SIGSEGV was `an_absent_record_is_of_the_family_asked_for_whatever_comes_with_it`, and it was the only one of the 37 unit tests to fail.

At this head the named test only passes "no error" and a live address, so it cannot fail for this.

**Impact**: The row is the evidence for the main `unsafe` change made after the first review, and it points at the wrong test. The change itself is well held by the other test.

**Suggestion**: Name `an_absent_record_is_of_the_family_asked_for_whatever_comes_with_it` in this row.

---

### `meta/plans/2026-12-30-PP-1084-macos-system-resolver.md:748-750` — The plan says these tests allow 1 s, but they now allow 10 s
**Severity**: minor | **Confidence**: high | **Lens**: documentation

Test 20 is described as "`gather` fails within 1 s", and test 19, just above, as "returns within 1 s". Both wait for `PROMPTLY`, which this response raised from 1 s to 10 s in `daemon.rs`.

**Impact**: The plan claims a tighter check than the tests make. A lookup that took 5 s to notice a lost daemon would pass.

**Suggestion**: Change both limits in the plan to 10 s.

---

### `cli/http-client/src/system_resolver/daemon.rs:332-334` — "More coming" beside "no such record" is now ignored, and D28 does not say so
**Severity**: suggestion | **Confidence**: medium | **Lens**: compatibility

The old callback kept the "more coming" flag for "no such record" too, and held that answer for up to 100 ms. This one drops the flag. `dns_sd.h` leaves the flags undefined beside an error, so dropping it is the safe choice, but it is a change in behaviour.

Sequence, with a stand-in for the daemon's socket: IPv6 is absent, IPv4 is absent with "more coming", and `198.51.100.1` follows 20 ms later on the IPv4 query. The old code returned the address. This code returns `NoAddress` at once.

I did not see the real daemon do this: none of the absent answers in my probes had the flag, and old and new gave the same result for all 20 names I compared.

**Suggestion**: Keep the code. Add this to the costs in D28, which now says only that "the answers are the same".

---

### `meta/plans/2026-12-30-PP-1084-macos-system-resolver.md:616-617` — Production patience is now three constants, not two
**Severity**: suggestion | **Confidence**: high | **Lens**: documentation

This says that production patience is `LOOKUP_BOUND` and `SECOND_FAMILY_GRACE`. `SystemResolver::production()` now takes a third, `PROMISE_LIMIT`, 100 ms. D27 records it, but this list does not.

**Suggestion**: Say "three named constants" and add it.

---

## Per-Lens Results

### Correctness

**Summary**: No defect. Both queries are polled before the lookup sleeps, each socket is emptied before its readiness is cleared, and every deadline is capped by the whole-lookup bound.

**Comments**: none.

**General Findings**: none.

### Safety

**Summary**: No defect. Each query alone owns its service and inbox, deregisters before it is dropped, and releases the service before the inbox. A failed second start or registration drops the first query normally.

**Comments**: none.

**General Findings**: none.

### Compatibility

**Summary**: Each call names one documented protocol. The one difference from the old behaviour concerns a flag that the header leaves undefined.

**Comments**: 

- `cli/http-client/src/system_resolver/daemon.rs:332-334`, "More coming" beside "no such record" is now ignored, and D28 does not say so (suggestion, medium confidence)

**General Findings**: none.

### Documentation

**Summary**: The `SAFETY` comments, the D26 to D29 quotes and the test count hold. Three statements do not.

**Comments**: 

- `meta/prs/383-description.md:156`, The test named for reading the address beside "no such record" does not fail for that (minor, high confidence)
- `meta/plans/2026-12-30-PP-1084-macos-system-resolver.md:748-750`, The plan says these tests allow 1 s, but they now allow 10 s (minor, high confidence)
- `meta/plans/2026-12-30-PP-1084-macos-system-resolver.md:616-617`, Production patience is now three constants, not two (suggestion, high confidence)

**General Findings**: none.
