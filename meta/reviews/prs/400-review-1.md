---
type: "pr-review"
id: "400-review-1"
title: "[PP-1132] Let the design-automation lane build a runtime that no release has"
date: "2026-12-31T00:08:58+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:400"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "security", "test-coverage", "code-quality"]
review_number: 1
pr_number: 400
tags: ["build-system", "design-automation", "ci", "security"]
last_updated: "2026-12-31T00:08:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #400 - [PP-1132] Let the design-automation lane build a runtime that no release has

**Verdict:** COMMENT

**Safe to merge: yes**, once the final commits are pushed and their checks pass. This review covers that final version. The head on GitHub (`8aa48667`) still holds the temporary commit "Run the proof on macOS too" in `.github/workflows/main.yml`, which must not be merged.

I found no way for the lane to use a built or restored archive that differs from its pin, and no way for one to reach a release. Findings: 0 critical, 1 major, 12 minor, 2 suggestions. The major one is about the error text of a failed build. It blocks nothing now, but should be corrected before the pin change of pull request 2.

### Cross-Cutting Themes

- **What the daemon's Node inherits** (Correctness, Security, Test Coverage): the binary is the driver's own, but `NODE_OPTIONS` and, on `main`, the job token come along from the environment.
- **Sources that say nothing** (Correctness, Code Quality): exported trees, a kept archive that is passed over, and a build failure without a server's name each leave the reader guessing.

### Strengths

- ✅ Both digests are compared before a built archive is kept, and again at every run before anything is unpacked or executed. The build itself executes nothing from the archives (`run_smoke=False`).
- ✅ Only the launcher's structured `digest-mismatch` starts a build. The other causes, plain text, other JSON and no output all fail the lane with the launcher's text.
- ✅ The release tasks pass the same arguments, in the same order, to the same functions. The one difference is that `pins_path=PINS_TOML`, the default before, is now written out. A test holds each argument for all four platforms.
- ✅ `resolveNode` has no default, so a suite that forgets it fails instead of testing the wrong Node.
- ✅ The CI proof holds: the logs of the four jobs show two builds and two cache hits, 39 of 39 tests each, and digests equal to `pins.toml`.

### General Findings

- 🔵 **Correctness**: after a build, the lane keeps testing its own archives even when a release has them, so the launcher's download is not used again until the pins change. The bytes are the same, and D4 accepts this. The README should say it where it lists the order.
- 🔵 **Checks**: "Check documentation site" fails on a new advisory for `js-yaml` (GHSA-2xrw-5p2q-h55j), not on this change. `CI passed` fails with it, and `prerelease` needs that job on `main` too.

### Additional Findings

- 🔵 `tasks/test/integration.py:327-332` — **On `main`, the lane's processes get the job token** (Security, minor). The integration step sets `GH_TOKEN` in a job with `actions: write`, and `MISE_GITHUB_TOKEN` stays set there. The vendored Node, `playwright-core` and Chromium inherit both. The exposure is older than this pull request and the plan leaves it to PP-1127; new is that the driver's own `node` now runs with it. The lane needs no token, so `_lane_environment` could blank `JOB_TOKEN_VARIABLES`.
- 🔵 `tasks/test/runtime_trees.py:164` — **A kept archive that differs from its pin is passed over without a word** (Correctness, minor). It is not used, which is right. But a damaged or changed CI entry leaves no trace, and because an entry is never overwritten, every later run repeats the fallback. One line naming the two digests would show it.
- 🔵 `tasks/test/runtime_trees.py:222` — **A reported folder that does not exist is not tested** (Test Coverage, minor). Without `or not reported[artifact].is_dir()`, all tests pass (tried).
- 🔵 `tasks/test/runtime_trees.py:135-137` — **The working folder's place is not pinned** (Test Coverage, suggestion). The last step is a rename, so the folder must be on the same disk. Without `dir=CLI_TARGET_DIR`, all tests pass (tried).
- 🔵 the launcher's trees in the same cache entry — **Restored trees are not checked file by file** (Security, suggestion). The launcher checks their signed description, not their contents. This is older than this pull request and accepted in the plan. The new archives do not have this gap.

## Inline Comments

Line numbers are those of the reviewed version, `a30d7cea`.

### `tasks/test/runtime_trees.py:186-189` — A failed build does not say which server or check failed

**Severity**: major | **Confidence**: high | **Lens**: Code Quality

The failure is reduced to `{error}`. For two likely failures that text is not enough to act on:

- An `httpx` transport error carries only the low-level text, for example "nodename nor servname provided", without the URL. The build contacts several hosts.
- `_run_cosign` in `tasks/shared/vendor/npm.py` captures cosign's output and returns only the exit code. An unreachable Sigstore and a forged provenance both read "SLSA provenance verification failed".

**Impact**: the lane still fails, so nothing unsafe passes. But the first real use is the next pin change, and a person reading the red job cannot tell an outage from a supply-chain alarm.

**Suggestion**: add the error's type and, for an `httpx.RequestError`, its request URL. Let the cosign runner return its stderr so that `verify_slsa` can quote it. Best done before the pin change of pull request 2.

---

### `skills/design/inventory-design/scripts/playwright/supervised-daemon.js:420` — `NODE_OPTIONS` still reaches the driver's Node

**Severity**: minor | **Confidence**: high | **Lens**: Correctness, Test Coverage

`execArgv: []` stops the test runner's command-line options, but the daemon's environment starts from `...process.env`, so an exported `NODE_OPTIONS` applies to the driver's Node. The real executor clears the environment and passes an allowlist without it (`DAEMON_ENV_ALLOWLIST` in `cli/design-adapters/src/process.rs`).

**Impact**: with `NODE_OPTIONS` set in a shell, the lane tests the driver under options users never get. Once the runner is on Node 22 and the driver on 26, an option that only one of them accepts stops every daemon at start-up. CI does not set it. The new test's name, "no option of the test runner's Node reaches the named Node", promises more than it checks.

**Suggestion**: add `NODE_OPTIONS: undefined` after `...process.env`, and a test that sets it.

---

### `skills/design/inventory-design/scripts/playwright/daemon-runtime.test.js:35` — The check cannot tell the two Nodes apart today, and does not cover `playwright-core`

**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage, Correctness

**Test Coverage**: `mise.toml` and `pins.toml` both name 22.23.4. If `resolveNode: requireNode` became `() => process.execPath` here, this test would still pass. In `test-run.js` the same slip passes whatever the versions are, because that suite never checks its Node. The wiring is right today; what is missing is a guard. One shared object with `resolveNode` and `resolveRuntime`, used by both suites and by `run-browser-warm-up.js`, would put all three under the warm-up's launch-recording test.

**Correctness**: the driver's other half has no such check. If a change bumps `playwright` in `package.json` and leaves the driver's digest alone, the lane tests the old `playwright-core` and can pass. The fault then shows only on `main`, when the rebuilt driver differs from its pin. This gap is older than this pull request. `ping` already returns `res.playwright`, so it can be compared with `package.json` here.

---

### `tasks/test/runtime_trees.py:160-161` — Exported trees are used without a message, and their guards are not tested

**Severity**: minor | **Confidence**: high | **Lens**: Correctness, Test Coverage

This is the one source that neither the lane nor the launcher compares with the pins, and also the one the lane does not announce. If the two variables still name an older runtime, the `ping` test catches a different Node, but nothing catches an older Chromium or `playwright-core`. The README records the silence; it is still the case where a line in the log matters most.

Three changes also survive the unit tests: `driver and browser` to `driver or browser` (an unset variable then becomes the current folder), dropping `trees.exist()`, and looking for kept archives first. I ran the first two.

**Suggestion**: `_announce("the folders in ACCELERATOR_TREE_DRIVER and ACCELERATOR_TREE_BROWSER, not compared with the pins")`, and cases for one variable set, one folder missing, and both sources present.

---

### `tasks/test/runtime_trees.py:96-105` — Nothing checks that assembly reads the folder that was verified

**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

The `Assembly` stand-in ignores the values of `inputs`, `staging` and `pins`. With `inputs=work / "staging"` passed to `assemble_archives`, all unit tests still pass (tried).

**Impact**: this path normally runs only for a pin that no release has, so a slip here first shows during a pin change.

**Suggestion**: let the stand-in's `verify_inputs` write a marker into `inputs`, let `assemble_archives` require it, and assert that both got the lane's pins file.

---

### `tasks/test/runtime_trees.py:36-37` — The folders CI keeps are not tied to these two

**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

`test_workflows.py` compares the cache's paths with literals, and the lane's tests replace `BUILT_ARCHIVES`. If a folder is renamed here, all tests still pass (tried).

**Impact**: CI would quietly stop keeping the runtime, and each run would download or rebuild it.

**Suggestion**: derive the expected paths in `test_workflows.py` from the two constants.

---

### `tasks/test/runtime_trees.py:147-154` — No test puts another line before the launcher's envelope

**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

Every stderr in the tests has at most one line. With `continue` changed to `return None`, all tests pass (tried).

**Impact**: after such a slip, one warning printed before the envelope would turn `digest-mismatch` into a refusal, and a new pin could not be tested.

**Suggestion**: add a case with a warning line before the envelope that expects a build, and a refusal whose JSON object has no `cause`.

---

### `tasks/test/integration.py:319` — The floor is 38, but the lane runs 39 cases

**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

The comment calls this today's executed total. The two suites declare 39 cases, and all four proof jobs report 39. The gap is older than this pull request.

**Impact**: any one case can vanish and the lane stays green, including the `ping` test that now proves the driver's Node.

**Suggestion**: raise it to 39.

---

### `tasks/README.md:3413-3415` — The advice on a differing digest leads in a circle

**Severity**: minor | **Confidence**: high | **Lens**: Code Quality

This says not to copy the built digest into `pins.toml`, and to follow "Refreshing the anchors" instead. Step 3 of that procedure says to assemble locally and copy each digest into `pins.toml`. The text does not say what makes one right and the other wrong.

**Suggestion**: name the condition: change the pin only when an assembly made independently, on another machine, gives the same digest.

---

### `tasks/README.md:3421-3425` — Two of the four platforms are never built by the lane, and the text does not say so

**Severity**: minor | **Confidence**: high | **Lens**: Correctness

The text names only the new macOS pin. The lane runs on Linux x64 and macOS arm64, so it never tests a pin for macOS x64 or Linux arm64. Those are first compared on `main`, by `prerelease:prepare`; `assemble-runtime` and `smoke-runtime` run before it and compare nothing with the pins. The plan says this, the README does not.

**Impact**: someone who runs the lane on a Mac, as advised, can believe that all pins are proved.

**Suggestion**: add one sentence: compare the digests of the other two platforms with an independent assembly before the merge.

---

## Per-Lens Results

Each finding is given in full above; this lists what each lens concluded.

### Correctness

The choice of source, the digest checks and the extraction from the release tasks are sound. The gaps are `NODE_OPTIONS`, the unchecked `playwright-core` version, sources that print nothing, and the two platforms the README leaves out.

### Security

No critical or major problem. Digests are compared before use, a pull request's cache entry cannot reach `main`, and no release job reads these folders. The job token on `main` and the launcher's restored trees are older matters that the plan records.

### Test Coverage

The build trigger, both digest refusals, the kept-archive check and each argument of the release tasks are held by tests. Several branches of `runtime_trees.py` survive a change, and the runtime floor is one too low.

### Code Quality

The module boundaries and names are clear, and the lane and the release share one assembly and one digest check. A failed build's text is too thin, and the README's advice on a differing digest leads in a circle. This lens also noted that `CLAUDE.md` still says ~325 MB; the plan leaves that out on purpose, because it is the size on disk.
