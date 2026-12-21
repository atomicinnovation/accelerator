---
type: "pr-review"
id: "317-review-1"
title: "[PP-1047] Run dev binaries from claimed copies, not cargo's output path"
date: "2026-12-21T00:35:55+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:317"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "documentation"]
review_number: 1
pr_number: 317
tags: ["pp-1047", "build-system", "test-infrastructure"]
last_updated: "2026-12-21T00:35:55+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #317 - [PP-1047] Run dev binaries from claimed copies, not cargo's output path

**Verdict:** COMMENT

The fix itself is sound. `copy_through_uplift_gap` copies from an open file while cargo unlinks and re-hard-links the path, so a successful copy always holds one complete build. Each claim lands in its own `mkdtemp` directory, and failures surface as one clean "not built: <path>" line on both the task side and the pytest side. The main weakness is the AST guard that is meant to stop new readers appearing. It only recognises a reader when the binary name is a string literal and the root has one of six variable names, so the forms this codebase actually used to build such paths (`CLI_TARGET_DIR / "debug" / LAUNCHER.name`, a loop over binary names, `Path(__file__).resolve().parents[n]`) pass it unnoticed. The README also states the invariant more broadly than the guard enforces it. None of this blocks merging.

### Cross-Cutting Themes

- **The guard's coverage is narrower than its stated purpose** (flagged by: test-coverage, correctness, architecture, code-quality). It recognises roots by a fixed list of names, needs every segment of the path to be a literal, does not track annotated aliases, does not unwrap `Path(...)` or `.joinpath`, and scans only `tests/` and `tasks/test/`. Its fixture `other_roots.source` explicitly records `CLI_TARGET_DIR / "debug" / LAUNCHER.name` as allowed. Since PP-1016 and PP-1041 are expected to rely on this guard, closing the non-literal-name gap matters most.
- **Override and lookup knowledge is copied in several places** (flagged by: architecture, code-quality, test-coverage, standards). Which `ACCELERATOR_*_BIN` variable overrides which binary is written out in about six places. `research_guard()` appears twice, and the pair of tests for "claimed when not overridden, used as given when overridden" appears five times.
- **Two claim stores with different safety guarantees** (flagged by: architecture, code-quality). `ClaimedBinaries` gives every claim a fresh directory and never overwrites one. `claim_artefact` still copies into a single shared flat directory.
- **The invariant as written vs as enforced** (flagged by: documentation, architecture). The README and the module docstring say nothing runs from `cli/target/debug/`, but operator-run evals still do, through `Toolchain.debug`. The work item, the validation and this PR all record that as an accepted limitation; the README does not.

### Tradeoff Analysis

- **Guard precision vs recall**: matching only literal binary names keeps the visualiser and other non-dev binaries from being flagged, but it misses `LAUNCHER.name` and variable names. If the guard flags any rooted `cli/target/debug/<non-literal>`, the recall gap closes, and the visualiser still passes because it is written as a literal outside `DEV_BUILD_NAMES`.

### Strengths

- ✅ One shared core (`tasks/shared/dev_binary_claims.py`) replaces several duplicated copy-and-retry paths. Dependencies point the right way: tests depend on `tasks/shared`, never the reverse.
- ✅ Retry and copy are correct. The loop retries only on `FileNotFoundError` and waits on a monotonic clock. Because cargo hard-links rather than rewriting, a successful copy is never torn, and a retry after `copystat` truncates and rewrites the destination.
- ✅ Each claim gets its own `mkdtemp` directory, so concurrent claimers and the two pytest stores cannot overwrite one another.
- ✅ `ClaimRefusedError` is turned into the right failure at each boundary: invoke `Exit` with no traceback, and `pytest.fail`.
- ✅ `Toolchain.resolved(root, resolve)` passes binary resolution in as a function, and `Toolchain.debug` becomes a one-line special case of it.
- ✅ Testing is strong: an injected `Clock` makes the timeout deterministic, a real invoke subprocess proves Exit happens with no traceback, the guard's fixtures are pinned to exact line numbers, and `TooFewSourcesScannedError` stops a broken scan from passing silently.
- ✅ `assert_claimed_copy_of` checks outside-`cli/target`, executable and byte-identical, and each check catches a different regression.
- ✅ The README explains why the claim exists as well as how it works, and the uplift-gap explanation now lives in one module docstring.

### General Findings

- 🔵 **Test Coverage**: The claiming branch of `accelerator_env()` (claim `accelerator` always, and `accelerator-corpus` only when `corpus_bin=True`) has no unit test. The autouse `overlay_binaries_stubbed` fixture forces every unit test down the override branch.
- 🔵 **Architecture**: `dev_binary_claims.py` holds both the framework-free core and the invoke adapter (`claim_or_exit` with its `_TASK_CLAIMS` singleton), while the pytest adapter lives in `tests/support/artefacts.py`. Consider moving the invoke adapter next to its only consumer, `tasks/test/helpers.py`.

### Additional Findings

- 🔵 `tests/unit/tasks/cargo_output_readers.py:256` — Annotated assignments (`X: Path = REPO_ROOT / ...`) are not tracked as aliases (test-coverage)
- 🔵 `tests/unit/tasks/cargo_output_readers.py:98` — No fixture covers lambda, keyword-only, vararg or `async def` parameter shadowing (test-coverage)
- 🔵 `tasks/README.md:635` — "the guard's message format" now reads as the new cargo-output-reader guard rather than the cargo cache guard (documentation)
- 🔵 `tasks/shared/dev_binary_claims.py:99` — `overridden_or_claimed` returns `str` while the claims return `Path`, so conformance takes a different route from the other suites (code-quality)
- 🔵 `tests/integration/evals/test_work_skill_eval_contract.py:156` — `work` names both the binary and the YAML `work:` snippet in the same module (code-quality)
- 🔵 `tests/integration/hooks/test_research_guard_registration.py:189` — The new tests leave out the `-> None` and parameter annotations their sibling tests carry (standards)
- 🔵 `tests/unit/tasks/test_cargo_output_readers.py:85` — `test_the_visualiser_lane_is_not_a_reader` adds nothing over the tree-wide test and scans the whole tree again (test-coverage)
- 🔵 `meta/work/PP-1047-lanes-that-run-dev-binaries-from-cargo-s-output-path-fail.md:442` — The Technical Notes still describe the `task-built-<bin>` naming the code no longer uses, and the exempt set leaves out `claimed_copies.py` (documentation)


## Inline Comments

### `tests/unit/tasks/fixtures/cargo-output-readers/other_roots.source:4-6` — Guard is blind to cargo-output paths whose binary name is not a literal
**Severity**: major | **Confidence**: high | **Lens**: test-coverage

🟡 **Test Coverage / Correctness**: the guard does not see cargo-output paths whose binary name is not a string literal.

This fixture records `CLI_TARGET_DIR / "debug" / LAUNCHER.name`, `f"{REPO_ROOT}/cli/target/debug/{binary}"` and `os.path.join(REPO_ROOT, "cli/target/debug", binary)` as *not* readers. That happens because `_is_a_dev_build_binary` needs the last segment to be a literal. These are the forms real readers in this repo used: before this PR, `Toolchain.debug` built `debug / LAUNCHER.name` and `debug / _subbinary(...)`, and `artefacts.py` built `CLI_TARGET_DIR / "debug" / binary`. A future suite, such as the PP-1016 or PP-1041 work, could bring the race back by looping over `DEV_BUILD_NAMES`, and the guard would stay green.

**Suggestion**: treat any rooted path whose directory resolves to `cli/target/debug` and whose last segment is not a constant (a Name, Attribute, Call or FormattedValue) as a reader, then move these three lines into a reader fixture. The visualiser still passes, because it is written as a literal outside `DEV_BUILD_NAMES`.

---

### `tests/unit/tasks/cargo_output_readers.py:12-20` — Guard recognises repository roots only by a fixed list of names
**Severity**: minor | **Confidence**: medium | **Lens**: architecture

🔵 **Architecture / Code Quality / Correctness**: the guard finds repository roots by matching a fixed list of names.

A path only counts as rooted if it starts from `REPO_ROOT`, `_REPO_ROOT`, `REPO`, `_REPO`, `CLI_DIR` or `CLI_TARGET_DIR`, from a `repo_root()` call, or from a local alias of one of those. The idiom that actually defines a root, `Path(__file__).resolve().parents[n]`, is not recognised, and there are 66 uses of it under `tests/`. For example, `tests/integration/deny/test_bundled_trust_roots.py:26` binds `_CLI = Path(__file__).resolve().parents[3] / "cli"`, so `_CLI / "target/debug/accelerator"` there would pass.

**Suggestion**: recognise `Path(__file__).resolve().parents[k]` (and chains of `.parent`) as a root by its structure, keep the name list as a fallback, and add a fixture line that uses an unlisted alias.

---

### `tests/unit/tasks/cargo_output_readers.py:191-208` — Pathlib wrappers and joinpath forms go undetected; aliases are never dropped
**Severity**: minor | **Confidence**: medium | **Lens**: test-coverage

🔵 **Test Coverage / Correctness**: common pathlib forms are not recognised.

`_constructed_path` handles `/`, `os.path.join` and f-strings that begin with a root. These all evaluate to `None`:
- `Path(REPO_ROOT) / "cli/target/debug/accelerator"`
- `Path(REPO_ROOT, "cli/target/debug/accelerator")`
- `REPO_ROOT.joinpath("cli", "target", "debug", "accelerator")`
- `str(REPO_ROOT) + "/cli/target/debug/accelerator"`

Separately, `_aliases_in` never drops an alias when the same name is later reassigned to something that is not a root. After `root = tmp_path`, `root` still counts as the repository, which can produce false positives.

**Suggestion**: unwrap `Path(...)` and `PurePath(...)` calls whose first argument is rooted, handle `.joinpath`, drop an alias when its name is reassigned to a non-root, and add one fixture line for each form.

---

### `tasks/README.md:617-619` — README states the invariant more broadly than the code and the guard hold it
**Severity**: minor | **Confidence**: medium | **Lens**: documentation

🔵 **Documentation / Architecture**: the invariant is stated more broadly than it holds.

"Nothing runs a dev-build binary from `cli/target/debug/` itself" is not quite true. `Toolchain.debug` still resolves through `cargo_output_path`, and the operator-run evals use it (`tasks/eval/ask_and_report/orchestration.py:150`, `tasks/eval/citing_once/runs.py:226`). The guard also scans only `tests/` and `tasks/test/`. The work item, the validation and the PR record this as an accepted limitation, but someone debugging an intermittent ENOENT in an eval would read this paragraph as saying the race cannot happen. The module docstring in `dev_binary_claims.py` makes the same absolute claim.

**Suggestion**: narrow the wording to the test lanes ("No test lane runs…") and add one sentence naming the operator-eval exception.

---

### `tasks/eval/toolchain.py:35-46` — Toolchain.resolved can produce a session_env the bootstrap refuses
**Severity**: minor | **Confidence**: medium | **Lens**: correctness

🔵 **Correctness**: a `Toolchain` resolved to claimed copies has a `session_env` that the bootstrap will refuse.

`session_env()` exports `ACCELERATOR_ALLOW_UNVERIFIED_LAUNCHER=1` and `ACCELERATOR_LAUNCHER_BIN=<launcher>`. `bin/accelerator`'s `dev_launcher_contained` (line 230) refuses any launcher that is not inside `${plugin_root}/cli/target/`, and a launcher from `claim_task_built` sits in a temporary directory. Nothing breaks today, because `test_reference_corpus` runs `toolchain.launcher` directly. But moving the operator evals onto claimed copies through `resolved`, the obvious follow-up to the accepted limitation, would make every session started through the bootstrap fail with "ACCELERATOR_LAUNCHER_BIN refused".

**Suggestion**: make this constraint visible where the value is built. For example, `session_env` could refuse a launcher outside `plugin_root / "cli/target"`, or claimed toolchains could use a type that has no `session_env`.

---

### `tasks/test/helpers.py:38-40` — accelerator_env now performs a claim with side effects; its claiming branch has no unit test
**Severity**: minor | **Confidence**: medium | **Lens**: architecture

🔵 **Architecture / Test Coverage**: `accelerator_env()` has changed from building a dict to performing a claim with side effects.

It now copies binaries into a store that lives for the whole process, may block for up to 5 s, and raises invoke's `Exit` on failure, including when it is called from pytest (`test_claimed_binaries.py`). To keep it away from the real `cli/target/`, every task unit test now goes through an autouse environment stub. As a result, the claiming branch (claim `accelerator` always, and `accelerator-corpus` only when `corpus_bin=True`) has no unit test.

**Suggestion**: inject the claim function, for example `accelerator_env(*, corpus_bin=False, claim=claim_or_exit)`. Tests can then pass a recorder and assert which binaries are claimed, and pytest callers can pass `claim_task_built`.

---

### `tests/support/claimed_copies.py:16-19` — Byte-identity check races a cached claim against cargo's current output
**Severity**: minor | **Confidence**: medium | **Lens**: correctness

🔵 **Correctness**: the byte-identity check compares a claim cached earlier in the process with cargo's *current* output.

`claimed` usually comes from a `ClaimedBinaries` store, which keeps one copy per process, and module fixtures may have taken that copy minutes before this assertion runs. If anything relinks `cli/target/debug/<bin>` with different bytes in between (a narrower `-p` selection, or different feature unification in the shared target directory), the assertion fails even though the claim is correct. That would be a new intermittent failure.

**Suggestion**: either compare against what was copied at claim time (the store could record the source's inode or mtime), or limit this helper to outside-`cli/target`, executable and regular file, and check byte-identity only in a test that takes a fresh claim.

---

### `tests/support/artefacts.py:37-45` — Two claim stores with different overwrite guarantees
**Severity**: minor | **Confidence**: medium | **Lens**: architecture

🔵 **Architecture / Code Quality**: two claim strategies now sit side by side.

`ClaimedBinaries` gives each claim a fresh directory and never overwrites one. `claim_artefact` still copies into one shared `_ARTEFACTS/<name>` and overwrites it on every call. Only `_cargo_build`'s `_CLAIMED` memo prevents an overwrite, and a direct caller (`test_built_artefacts.py:51`) can still replace a binary that another module already holds. The docstring this PR removed warned about exactly that hazard.

**Suggestion**: back `claim_artefact` with a `ClaimedBinaries`-style store that gives each claim its own directory, so that `_ARTEFACTS` and `_CLAIMED` can be removed.

---

### `tests/unit/tasks/shared/test_dev_binary_claims.py:22` — 5 s start-up handshake may flake under a loaded bare mise run
**Severity**: minor | **Confidence**: medium | **Lens**: test-coverage

🔵 **Test Coverage**: a 5 s handshake for a cold-starting child interpreter could flake when the machine is loaded.

`HANDSHAKE_TIMEOUT` bounds how long the child has to start, import `invoke` and `tasks.shared`, and report its claim. The other subprocess tests in this file allow `timeout=60`, and this lane runs alongside cargo builds and Playwright in a bare `mise run`. A raised bound only makes a failing run slower; a passing run takes the same time.

**Suggestion**: use the same generous bound (for example 60 s) for the start-up handshake.

---

### `tests/integration/research/test_profile_invocations.py:48-51` — Lookups and the binary-to-override mapping are copied across suites
**Severity**: suggestion | **Confidence**: medium | **Lens**: code-quality

🔵 **Architecture / Code Quality / Test Coverage / Standards**: the lookups are duplicated, and so is the mapping from each binary to its override variable.

`research_guard()` is identical here and in `test_lexer_differential.py`. Which `ACCELERATOR_*_BIN` variable overrides which binary is written out separately in `helpers.py`, `test_conformance.py`, `test_work_skill_eval_contract.py`, both research suites and `Toolchain.session_env`. The pair of tests for "claimed when not overridden, used as given when overridden" is repeated in five modules. The lookups are also public here, while `test_conformance.py` keeps `_launcher` private.

**Suggestion**: give each dev-build binary its override variable in one place (for example on the binary model in `tasks/shared/dev_builds.py`), move the named lookups into `tests/support/`, and test the override contract once there.

---

## Per-Lens Results

### Architecture

**Summary**: The invariant now lives in a shared core with task and pytest adapters, and dependencies point the right way. The main weakness is the guard, which identifies roots by name and covers less of the tree than the README claims. Smaller cohesion issues: `accelerator_env` now does I/O, there are two claim strategies, and the override mapping is copied across files.
**Comments**: guard roots by name (cargo_output_readers.py:12-20); guard scope vs documented invariant (cargo_output_readers.py:30, merged into README:617); accelerator_env now has side effects (helpers.py:38-40); two claim strategies (artefacts.py:37-45); override mapping copied (test_profile_invocations.py:48-51).
**General Findings**: the invoke adapter and the `_TASK_CLAIMS` singleton live in the core module (suggestion).

### Code Quality

**Summary**: Clean, testable design with a well-named core and conversion of failures at each boundary. Maintenance issues: roots found by a list of names, duplicated lookup/fixture/test blocks, and mixed `str`/`Path` returns.
**Comments**: guard roots by name (merged); duplicated research_guard and its tests (merged into test_profile_invocations.py:48); `str`/`Path` mix (dev_binary_claims.py:99-104, deferred); `work` names two things (test_work_skill_eval_contract.py:156, deferred); two claim stores (merged).

### Test Coverage

**Summary**: The core is well tested: a fake clock, a real invoke subprocess, cleanup on exit, and a claimed-copy check for each reader. The guard's fixtures record as allowed the non-literal forms this codebase actually used.
**Comments**: guard blind to non-literal names (other_roots.source:4-6, major); pathlib forms (cargo_output_readers.py:191-208); annotated aliases (256-262, deferred); no lambda fixture (98-99, deferred); 5 s handshake (test_dev_binary_claims.py:22); duplicated override tests (merged); redundant visualiser test (test_cargo_output_readers.py:85, deferred).
**General Findings**: the claiming branch of `accelerator_env` has no unit test (merged into helpers.py:38).

### Correctness

**Summary**: The claim mechanism is sound: copies read from an open file, cargo hard-links on uplift, a retry rewrites the destination, and each claim has its own directory. Edge cases: a cached claim against a live byte comparison, the bootstrap refusing a resolved toolchain's `session_env`, and guard gaps.
**Comments**: byte-identity race (claimed_copies.py:16-19); Toolchain.resolved and session_env (toolchain.py:35-46); guard misses non-literal names and never drops aliases (merged).
**General Findings**: a claimed launcher's `launcher_id` changes per process (dropped as unverified; see below).

### Standards

**Summary**: Follows conventions closely: placement, `Error` suffixes, domain naming and comment discipline are all right. Small inconsistencies within files.
**Comments**: missing annotations on new tests (deferred); lookup visibility mixed (merged); test_claimed_binaries placement (dropped); `_TASK_CLAIMS` placement (dropped).

### Documentation

**Summary**: Mostly accurate. The README overstates the invariant, one "the guard" reference has become ambiguous, and the closed work item's Technical Notes describe the earlier design.
**Comments**: README:617-619 (inline); README:635 (deferred); work item :442 (deferred).

### Dropped during verification

- Correctness (launcher_id per process): version-claim files are written only for relocated retention roots, and it was not shown that any lane running the claimed launcher shares such a root. Speculative; not posted.
- Standards (test_claimed_binaries.py lives in the conformance lane): the conformance lane carries the `build:cli:dev` edge the test needs, so the placement is deliberate. Only a naming suggestion would remain.
- Standards (`_TASK_CLAIMS` declared mid-module): it must follow the `ClaimedBinaries` class it instantiates. A cosmetic nit.

---
*Review generated by /accelerator:review-pr*
