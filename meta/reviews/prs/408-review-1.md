---
type: "pr-review"
id: "408-review-1"
title: "[PP-1132] Ship Node 26.15.1 with the design crawl's browser driver"
date: "2026-12-31T18:10:00+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:408"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["security", "correctness", "compatibility", "test-coverage"]
review_number: 1
pr_number: 408
tags: []
last_updated: "2026-12-31T18:10:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #408 - [PP-1132] Ship Node 26.15.1 with the design crawl's browser driver

**Verdict:** COMMENT

No critical or major finding: this is safe to merge once the open checks are green. The shipped Node is the one that the Node project signed, the pins can be reproduced, and the start-failure path is sound. There are seven minor findings and one suggestion, mostly at the edges of an update and in how the new error reaches the user. None has to be corrected before the merge.

### Cross-Cutting Themes

- **The edges of the new error path** (flagged by: compatibility, correctness, test coverage). The executor finds the right cause, but the skill's text, the documentation page and the tests do not yet carry it all the way to the user.
- **What survives an update** (flagged by: compatibility, security). A daemon from before the update, and the user's own `NODE_OPTIONS`, both reach past the new pin.

### Strengths

- ✅ The digests hold. Node's `SHASUMS256.txt` for 26.15.1 has a good signature by `890C08DB8579162FEE0DF9DB8BEAB4DFCF555EF4`, a key that the README of `nodejs/node` lists under "Release keys". The key was taken from `nodejs/release-keys`, not from our keyring. All four Node archives match the list.
- ✅ A fresh assembly for this review, from GitHub's source archive of this version and empty folders, gives all eight digests of `pins.toml`. The `node` in each driver is byte for byte the one in Node's signed archive.
- ✅ CI is an independent second machine for Linux x64: the design-automation lane got `digest-mismatch`, built both archives itself, accepted them against the pins and passed 39 of 39, none skipped.
- ✅ 26.15.1 is the newest 26 and in LTS. Node's announcement of 17 December names it as the correction of CVE-2026-143945.
- ✅ A child that has ended is never signalled, a published record wins over an ended child, and the message holds only the log's path.
- ✅ The description is open about the blind pin guard and about what only `main` and the first prerelease can prove.

### General Findings

- 🔵 **Security**: the assembly for this review did not run on independent hardware: the author's assemblies used the same machine. For macOS x64 and Linux arm64, the build on `main` (`assemble-runtime` with the check in "Prepare prerelease") is therefore the first independent one. It fails closed, so a wrong pin blocks releases and ships nothing.
- 🔵 **Compatibility**: Playwright 1.64.1, the pinned version, names "latest 22.x, 24.x or 26.x" as supported, and macOS 14 or later. No use of an API that Node 23 to 26 removed was found in the executor, the daemon or `playwright-core`. One known effect: with a very short timeout, `playwright-core` can cause a `TimeoutNegativeWarning` on newer Nodes (playwright #45118). It goes to the daemon's log and harms nothing.
- 🔵 **Compatibility**: both macOS files carry `minos 13.5`, and both Linux files need `libatomic.so.1` and at most glibc 2.28, as documented. In Node 26, macOS x64 is a "Tier 2" platform, "until early 2028"; it was Tier 1 in Node 22. This is worth a line for the next move.
- 🔵 **Documentation**: the public site is built only by a stable release, so users of a prerelease do not find the new limits there, only in the changelog of the repository. The work item says so; the description does not.
- 🔵 **Correctness**: the two commits named under "How to go back" revert cleanly on this version, and `pins.toml` is then the one of `main`. This is right after a prerelease. After a stable release the changelog section has been renamed, so the revert would remove lines from a published section: keep those and add a new entry instead.

## Inline Comments

### `pins.toml:47` — A daemon from before the update is still used, and hides the new diagnosis

**Severity**: minor | **Confidence**: high | **Lens**: Compatibility, Security

`Launcher::launch` reuses a live daemon after a check of its pid and start time only, and the state folder depends on the repository and the browser. Neither knows the driver. So after an update, a daemon that still runs keeps serving on Node 22.23.4 until it has been idle for 10 minutes.

**Impact**:
- The crawl works, but on the old Node, and `ping` answers `v22.23.4`. The description's check after the merge ("`executor ping` gives `v26.15.1`") can fail for this reason alone.
- On a Linux without `libatomic`, the old daemon is reused and the new client then fails in the loader. The launcher has already been replaced by the client, so nobody reads that error, and `runtime-libraries-missing` is never given. `daemon-stop` uses the same client and fails too.

A crawl stops its daemon at its end, so the window is small and closes by itself.

**Suggestion**: record the driver's folder in the daemon's state and do not reuse a daemon of another driver. This can be a follow-up. For this pull request, a sentence in the changelog is enough, and the check after the merge should start in a repository where no daemon runs.

---

### `pins.toml:47` — A user's `NODE_OPTIONS` can stop the Node 26 client

**Severity**: minor | **Confidence**: medium | **Lens**: Compatibility

The daemon gets an environment from an allowlist, but `ExecClient` in `cli/design-adapters/src/process.rs` starts the bundled Node with the caller's whole environment, `NODE_OPTIONS` included. Node's own lists of the options that `NODE_OPTIONS` accepts differ: 22.23.4 lists `--experimental-transform-types` and `--experimental-default-type`, and 26.15.1 does not. Node refuses to start with an option that it does not accept there. This comes from reading both versions' `cli.md`; it was not run.

**Impact**: a user who exports such an option for a project of their own could crawl before. Now the daemon starts, but each client command ends with an error, so `hybrid` falls back to code only and `runtime` stops.

**Suggestion**: `command.env_remove("NODE_OPTIONS")` in `ExecClient::run`, with a test that sets a removed option. Our bundled Node has no reason to obey options meant for the user's Node.

---

### `cli/design/src/executor/launch.rs:147-148` — The log is classified after its lock is released

**Severity**: minor | **Confidence**: high | **Lens**: Correctness

`launch` releases the lock and only then reads the bootstrap log in `classify_start_failure`. Every spawn empties the same file under that lock. A second call that takes the lock between these two lines empties the log before the first call reads it. The order is older than this change, but the log now decides between `daemon-ended-at-start` and a downgrade, and an immediate end makes overlapping starts more likely.

**Impact**: two overlapping calls on a host without `libatomic` can give one of them exit 1 and `daemon-ended-at-start` instead of exit 3 and `runtime-libraries-missing`. The window is very short.

**Suggestion**:

```rust
let failure = self.classify_start_failure(failure);
self.lock.release();
Err(failure)
```

---

### `CHANGELOG.md:381-383` — The skill does not pass on what this entry promises

**Severity**: minor | **Confidence**: high | **Lens**: Compatibility

The entry says that on an older macOS the crawl reports that the daemon ended as it started, and names the log. Step 5 of `skills/design/inventory-design/SKILL.md` maps every error that is not a downgrade to `executor-ping-failed`. So a `hybrid` crawl prints "Playwright executor is unhealthy ... Run `accelerator design executor ping` manually to diagnose", with neither the cause nor the log.

**Impact**: a user on macOS 13.0 to 13.4 whose Node cannot start loses the browser crawl and does not learn why, unless they run `ping`. The table in the description has the same promise.

**Suggestion**: let Step 5 print the envelope's `message` beside the notice, and give it as the reason when a `runtime` crawl stops. Or say here that `accelerator design executor ping` shows the message.

---

### `docs-site/src/content/docs/design.md:223-224` — The new outcome is missing from the description of a failed start

**Severity**: minor | **Confidence**: high | **Lens**: Compatibility

This paragraph says that when the runtime cannot start, the executor downgrades and names a reason of `notify-downgrade`. For an end that the loader check does not know, it exits 1 with `daemon-ended-at-start` instead. That is the expected path on a macOS before 13.5. `daemon-start-timeout` had this gap already.

**Suggestion**: add one sentence: after any other failed start, the executor exits 1 with `daemon-ended-at-start` or `daemon-start-timeout`, and the message names the log.

---

### `cli/design-cli/tests/executor_runtime.rs:558-565` — The marker behind "restart in a new terminal" is not checked

**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

The test checks the exit code and the downgrade line, but not that the executor recorded the host-condition marker. No test covers the `markers.write` call in `act_on` for a failed start.

**Impact**: if that write were lost, or were made for an unknown cause too, every test would still pass. The documentation about the terminal session would then be wrong, and an unknown failure could suppress later crawls.

**Suggestion**: `assert_eq!(runtime.marker_reason()?.as_deref(), Some("runtime-libraries-missing"));` here, and `None` in the macOS test.

---

### `cli/design-adapters/src/process.rs:420-431` — No test shows that other handoff errors are still reported

**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

`hand_over` may ignore only `BrokenPipe`. Only that case is tested, so `Err(_) => Ok(())` would pass the whole suite and hide a real write failure behind a later timeout.

**Suggestion**: a second test that passes a file opened read-only, such as `File::open("/dev/null")`, as `write_end`, and expects an error.

---

### `cli/design-cli/tests/executor_runtime.rs:582` — The elapsed-time assertion can only fail on a slow machine

**Severity**: suggestion | **Confidence**: medium | **Lens**: Test Coverage

The launcher gives `daemon-start-timeout` after 30 seconds, so the assertion above already proves that the end was noticed in time, and the unit test in `launch.rs` proves that it was noticed at once. The 35-second check adds a way to fail under load and no protection. It does mirror an acceptance criterion, so keeping it is defensible.

**Suggestion**: remove `started`, `START_BOUND` and this assertion.

---

## Per-Lens Results

### Security

**Summary**: No finding from the code. The new Node passes the existing checks, which fail closed: a signature against a committed keyring and a list of fingerprints, a digest matched by exact file name, and reviewed archive digests checked again before signing.

**Comments**: `pins.toml:47` (A daemon from before the update is still used, and hides the new diagnosis)

### Correctness

**Summary**: The detection of the child's end, the broken pipe and the order ready, ended, timed out hold together. No path signals a reaped pid or keeps the lock. One short race: the log is read after its lock is released.

**Comments**: `cli/design/src/executor/launch.rs:147` (The log is classified after its lock is released)

### Compatibility

**Summary**: The protocol and the state files do not change, and the new error is additive. The gaps are at the edges of an update: a daemon from before it, `NODE_OPTIONS`, and the texts about the new error.

**Comments**: `pins.toml:47` (A daemon from before the update is still used, and hides the new diagnosis); `pins.toml:47` (A user's `NODE_OPTIONS` can stop the Node 26 client); `CHANGELOG.md:381` (The skill does not pass on what this entry promises); `docs-site/src/content/docs/design.md:223` (The new outcome is missing from the description of a failed start)

### Test Coverage

**Summary**: The three outcomes, the rule not to signal and the release of the lock are asserted against an injected clock, and the real path runs through the compiled program. The marker and the other handoff errors are not covered.

**Comments**: `cli/design-cli/tests/executor_runtime.rs:558` (The marker behind "restart in a new terminal" is not checked); `cli/design-adapters/src/process.rs:420` (No test shows that other handoff errors are still reported); `cli/design-cli/tests/executor_runtime.rs:582` (The elapsed-time assertion can only fail on a slow machine)
