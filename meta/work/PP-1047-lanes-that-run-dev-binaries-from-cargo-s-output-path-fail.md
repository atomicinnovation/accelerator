---
type: "work-item"
id: "PP-1047"
external_id: "PP-1047"
aliases: ["draft-bp3vee"]
title: "Lanes that run dev binaries from cargo's output path fail during concurrent builds"
date: "2026-12-20T19:43:36+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "bug"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1041", "work-item:PP-1024"]
relates_to: ["work-item:PP-954", "work-item:PP-1016", "work-item:PP-1021", "work-item:PP-1027", "work-item:PP-1029", "work-item:PP-1020", "work-item:PP-1015"]
tags: ["build-system", "ci", "flakes"]
last_updated: "2026-12-21T00:20:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1047: Lanes that run dev binaries from cargo's output path fail during concurrent builds

**Kind**: Bug
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

Integration lanes that run a dev binary straight from **cargo's output
path**, `cli/target/debug/<bin>`, fail intermittently with "No such file or
directory" during the bare `mise run`. A sibling lane's `cargo build` briefly
removes the binary at that path. The repository already has the remedy
(claiming a private copy of the binary), but some **readers** (code that
runs or copies a binary from cargo's output path) never adopted it: the
research and conformance lanes, one hooks test, the evals contract test, the
eval-fixtures toolchain, and the `accelerator_env()` overlay that test tasks hand to their child
processes. Every intermittent red in the full local run erodes trust in the
"done means `mise run` is green" contract that the parent epic, PP-1014,
exists to protect.

## Context

At the end of every build, including a no-op one, cargo *uplifts* each
binary: it unlinks the file in `cli/target/debug/` and hard-links it again
from `cli/target/debug/deps/`. For a few milliseconds the path does not
exist. This item calls that window the **uplift gap**.

During the bare `mise run`, two lanes call `cargo build` from pytest through
`tests/support/artefacts.py` `build_launcher()`, which runs
`_cargo_build(dev_build_command(DEV_BUILD), …)`:

- `test:integration:entrypoint`, from the `launcher_bin` fixture
  (`tests/integration/entrypoint/test_accelerator_entrypoint.py:80`);
- `test:integration:skill-invocation`
  (`tests/integration/skill-invocation/test_skill_invocation_conformance.py:81`).

Any lane running alongside them that executes a binary from cargo's output
path can hit the gap. `tests/support/artefacts.py:1-8` and
`tests/integration/entrypoint/test_built_artefacts.py:1-7` document both the
problem and the remedy. The **claim helpers** `claim_artefact` and
`claim_task_built` in `tests/support/artefacts.py` copy the binary into a
per-process temporary directory. They retry through the gap for up to
`CLAIM_TIMEOUT_SECONDS` (5 seconds), then fail with
"not built: <cargo output path>". `claim_task_built` also refuses a binary
missing from `DEV_BUILD_NAMES` (`tasks/shared/dev_builds.py`).
`test_claiming_retries_while_the_uplift_path_is_absent`
(`tests/integration/entrypoint/test_built_artefacts.py:32`) already proves
the retry by simulating the gap with a patched copy. In the hooks lane, only
the `conftest.py` fixtures use the helpers
(`tests/integration/hooks/conftest.py:20`). One hooks test still reads cargo's
output path (see the reader inventory below).

The failure was seen four times on 2026-12-20, in full local runs on a macOS
arm64 machine (Apple M4 Max, 16 cores) running other work at the same time.
Once it failed two runs in a row. The failing lanes were the research lane
(`accelerator-research`) and the conformance lane (`accelerator-corpus`,
`accelerator`). Each failed with "No such file or directory" while a
pytest-driven build was running. The per-run logs were not kept. The bug is
present on `main`. It has not yet appeared in `main` CI logs, but CI runs
`mise run test:integration` as one job, so the same overlap can happen there.

## Requirements

Reproduction (forced). The binary stays absent for the whole run, and the
suite runs without mise, so `build:cli:dev` cannot put the binary back:

1. Run `mise run build:cli:dev`.
2. Move `cli/target/debug/accelerator-research` aside.
3. Run `uv run pytest tests/integration/research`.
4. Move the binary back.

Actual on `main`: the tests fail at once with "No such file or directory" for
`cli/target/debug/accelerator-research`. This shows the lane executes cargo's
output path directly.

Expected after the fix: the suite fails only after `CLAIM_TIMEOUT_SECONDS`,
with "not built: " followed by the absolute path of
`cli/target/debug/accelerator-research`. This shows the lane
reads through a claim, which waits out any gap shorter than the timeout.

The same steps reproduce the conformance failure with `uv run invoke
test.integration.conformance`, once with `accelerator-corpus` moved aside
and once with `accelerator` moved aside. Actual on `main`: the task exits
non-zero, and the conformance tests it runs fail at once with "No such file
or directory" naming `cli/target/debug/accelerator-corpus` or
`cli/target/debug/accelerator` respectively.

Supporting evidence (stress, not a closing criterion). This widens the real
race rather than forcing it. Run `mise run build:cli:dev` in a loop in one
shell. Each iteration is a no-op dev build, which uplifts all four binaries
involved (listed under "The fix" below). In another shell, alternate
`uv run pytest tests/integration/research` and `uv run invoke
test.integration.conformance`, up to 320 runs. Record the number of runs and
the number of "No such file or directory" failures, on `main` and after the
fix, in the implementation's notes. Proof of the fix rests on the forced
reproduction and the simulated-gap tests, not on this.

The real trigger is the bare `mise run`, where a pytest-driven build's uplift
gap overlaps a lane starting up.

The **reader inventory** (readers of cargo's output path to migrate,
verified on `main`). A reader is counted per binary it resolves:

- `tests/integration/research/test_lexer_differential.py:36-41` and
  `tests/integration/research/test_profile_invocations.py:20-25` default
  `ACCELERATOR_RESEARCH_BIN` to `cli/target/debug/accelerator-research`.
- `tests/integration/hooks/test_research_guard_registration.py:21-22`
  defines constants `BUILT_LAUNCHER` and `BUILT_RESEARCH` holding cargo's
  output paths. It runs `BUILT_RESEARCH` directly and copies `BUILT_LAUNCHER`
  with `shutil.copy2`, without retrying.
- `tests/integration/conformance/test_conformance.py:74-77` defaults
  `ACCELERATOR_BIN` to `cli/target/debug/accelerator`.
- `tests/integration/evals/test_work_skill_eval_contract.py:27-30` defaults
  `ACCELERATOR_WORK_BIN` to `cli/target/debug/accelerator-work`.
- **The `accelerator_env()` overlay** (`tasks/test/helpers.py:35-48`)
  defaults `ACCELERATOR_BIN` to cargo's output path for the launcher and,
  with `corpus_bin=True`, `ACCELERATOR_CORPUS_BIN` to the one for
  `accelerator-corpus`. The conformance, visualiser and runtime-tree tasks in
  `tasks/test/integration.py` pass this overlay to their child processes.
  Those tasks need no change of their own once the overlay is fixed.
- **The eval-fixtures toolchain**
  (`tests/integration/eval-fixtures/test_reference_corpus.py:29`) is
  `Toolchain.debug(REPO_ROOT)`. `Toolchain.debug` (`tasks/eval/toolchain.py:34`)
  builds every binary path from `root / "cli/target/debug"`, and the lane runs
  `accelerator-corpus` (:57) and `accelerator-research` (:83) in place, and
  the launcher through the preflight checks. The suite gets its `Toolchain`
  from a new claimed construction instead, whose binaries are claimed copies.
  The lane has no override today and does not gain one.

Not readers, checked on 2026-12-20:

- `tests/unit/tasks/test_ask_and_report_runs.py:14` also builds
  `Toolchain.debug(REPO_ROOT)`, but executes none of its binaries: the only
  test that uses it, `test_only_errored_sessions_are_planned_again_and_none_moves_yet`,
  runs only `git` (verified by recording every `subprocess.run` the test
  makes). The guard still reports the construction, so the test re-roots its
  toolchain at a stand-in root (`tmp_path`), which keeps it honest about
  running nothing.
- `tasks/test/e2e.py:28` (`CLI_TARGET_DIR / "debug/accelerator-visualiser"`)
  names a binary outside `DEV_BUILD_NAMES`. No pytest-driven build uplifts
  it, so it is outside this bug, and outside the guard by rule (below), not by
  an allowlist entry.

The fix:

- Every reader in the reader inventory runs a claimed copy rather than
  cargo's output path. Each reader gets its binary through its own named
  lookup (a fixture or function) that a new test calls directly. It returns
  the claimed path for one binary. For the overlay, the lookup is
  `accelerator_env()` itself, and its test reads each variable from the
  mapping it returns. For the eval-fixtures toolchain, it is the claimed
  `Toolchain` construction, and its test reads each binary field. Every
  binary involved (`accelerator`, `accelerator-research`,
  `accelerator-corpus`, `accelerator-work`, and the toolchain's
  `accelerator-vcs` and `accelerator-migrate`) is already in
  `DEV_BUILD_NAMES`.
- The overlay calls a new **task-side claim**. The task-side claim does the
  same copy-and-retry as the pytest-side helpers, but on timeout it raises
  invoke's `Exit` with a non-zero code rather than calling `pytest.fail`.
  The task-side claim is the third claim helper, alongside `claim_artefact`
  and `claim_task_built`. The copy-and-retry core, the task-side claim,
  `CLAIM_TIMEOUT_SECONDS` and the mapping from a binary name to cargo's
  output path all move to one module under `tasks/shared/`. That module
  takes the target directory and the timeout as parameters, defaulting to
  `cli/target/` and `CLAIM_TIMEOUT_SECONDS`, so tests can point it at an
  empty temporary directory. The pytest-side helpers and the invoke tasks
  both use it, and callers name a binary, not a path. `tasks/shared/` is
  outside the directories the guard (below) scans.
- **Processes and lifetimes.** The *task process* is the Python process
  running an invoke task. It calls the overlay, so it holds the claim. The
  *child* is the process the task process starts through `context.run`. The
  claimed copy must survive the child's exit. The task-side claim owns its
  temporary directory and removes it when the task process exits, as
  `tests/support/artefacts.py` does for pytest.
- An override (`ACCELERATOR_BIN`, `ACCELERATOR_CORPUS_BIN`,
  `ACCELERATOR_RESEARCH_BIN`, `ACCELERATOR_WORK_BIN`) already set in the
  environment of the process running a reader is used as given, and is
  neither copied nor claimed. Under `invoke test.integration.conformance`,
  the overlay claims the binaries and sets the variables. The conformance
  tests then see the claimed paths as overrides and use them as given.
- A guard test scans `tests/` and `tasks/test/` for expressions naming
  cargo's output path for a **dev-build binary**, one in `DEV_BUILD_NAMES`
  (the binaries a pytest-driven dev build uplifts). Here that means a path
  that goes through `target/debug`, ends in a dev-build binary's name, and is
  rooted at a **repository root name**: `REPO_ROOT`, `repo_root()`,
  `CLI_DIR`, `CLI_TARGET_DIR`, or a local alias of one of these. The guard
  also reports a `Toolchain.debug(<repository root name>)` call, since every
  binary it resolves is a dev-build binary under cargo's output path. A path
  naming a binary outside `DEV_BUILD_NAMES` (such as
  `accelerator-visualiser`) does not count, and the guard takes the dev-build
  names as a parameter defaulting to `DEV_BUILD_NAMES`, so adding a name
  there brings that binary's paths into scope. A path with any other root (a
  temporary directory, a function parameter, a `/workspace/` literal in a
  test double) does not count. A
  search of `tests/` and `tasks/test/` on 2026-12-20 found that every
  `target/debug` match not rooted at a repository root name is one of these
  or prose in a docstring, so the guard's findings cover the whole reader
  inventory. In the repository scan, such expressions are allowed only in
  `tests/support/artefacts.py` and in data fixtures under
  `tests/unit/tasks/fixtures/`. Everywhere else they fail the guard. The
  guard's own unit tests keep their fixture sources as files under
  `tests/unit/tasks/fixtures/`, never inline in a test module. Each fixture
  file has a neutral suffix, not `.py`, so ruff neither lints nor formats it
  and pytest never collects it. The tests pass each fixture to the guard as
  source text with a nominal path.
- Tests come first. Each reader's named lookup is first extracted as a
  refactor that still returns cargo's output path. Its new test then fails
  on the "outside `cli/target/`" assertion, not on a missing name. The guard
  test is red on `main` before the fix.

## Acceptance Criteria

- [x] Given each reader in the reader inventory, for each binary it resolves
      (the hooks test for both the launcher and `accelerator-research`, the
      overlay with `corpus_bin=True` for both of its variables, the
      eval-fixtures toolchain for its launcher, `accelerator-corpus` and
      `accelerator-research`), and with the
      test unsetting the relevant override variables first, when a new test
      calls that reader's named lookup, then the returned path is outside
      `cli/target/`, is byte-identical to what it copied from cargo's output
      path for that binary, and has its executable bit set. Before the fix,
      each of these tests fails on that path assertion.
      *Evidence*: `assert_claimed_copy_of` (`tests/support/claimed_copies.py`,
      which checks a claim against the source and digest recorded when it was
      copied, so a later relink of cargo's output cannot fail it; pinned by
      `tests/unit/tasks/test_claimed_copies.py`) in
      `test_without_an_override_the_guard_is_a_claimed_copy` (the research
      suites' shared `research_guard()`),
      `test_the_launcher_is_a_claimed_copy` and
      `test_the_research_guard_is_a_claimed_copy` (hooks),
      `test_without_an_override_the_launcher_is_a_claimed_copy` (conformance),
      `test_the_overlay_hands_over_claimed_copies_of_the_dev_build`,
      `test_without_an_override_the_work_binary_is_a_claimed_copy` and
      `test_the_reference_toolchain_runs_claimed_copies_of_the_dev_build`.

- [x] Given unit tests over fixture sources, when the guard runs on them, then
      it reports each of these forms naming cargo's output path, rooted at
      each repository root name: a string literal, a `/`-joined path, a join
      split into segments (`"cli" / "target" / "debug" / …`), an
      `os.path.join` call, an f-string, and any of these rooted at a local
      alias (`repo = repo_root()`), and a `Toolchain.debug(...)` call given a
      repository root name or its alias. It also reports a path into
      `cli/target/debug/` whose binary name is known only at run time
      (`LAUNCHER.name`, `{binary}`, a variable), roots reached from
      `Path(__file__)` through `.parents[n]` or `.parent`, the `Path(...)`,
      `.joinpath(...)` and string-concatenation forms, and annotated aliases;
      a name rebound to something other than a root stops counting as one.
      It reports none of them when given
      the nominal path `tests/support/artefacts.py` or a path under
      `tests/unit/tasks/fixtures/`. It reports none with any other root:
      `tmp_path`, a function parameter such as `root`, or a `/workspace/`
      string literal. It reports no repository-rooted path naming a binary
      outside the dev-build names (`CLI_TARGET_DIR /
      "debug/accelerator-visualiser"`), and reports that same path once the
      guard is given dev-build names that include `accelerator-visualiser`.
      *Evidence*: `tests/unit/tasks/test_cargo_output_readers.py`
      (`test_every_form_of_cargos_output_path_is_reported_once_at_its_line`,
      `test_the_claim_helpers_and_guard_fixtures_are_exempt`,
      `test_paths_rooted_elsewhere_or_rebound_away_are_not_readers`,
      `test_a_binary_outside_the_dev_build_is_not_a_reader`,
      `test_the_dev_build_decides_which_binaries_are_readers`), fixtures under
      `tests/unit/tasks/fixtures/cargo-output-readers/`.

- [x] Given the source tree on `main`, when the guard runs, then it reports
      exactly these ten findings, one per path expression or
      `Toolchain.debug` call, by file and the line where it starts:
      `tests/integration/research/test_lexer_differential.py:40`,
      `tests/integration/research/test_profile_invocations.py:24`,
      `tests/integration/hooks/test_research_guard_registration.py:21`,
      `tests/integration/hooks/test_research_guard_registration.py:22`,
      `tests/integration/conformance/test_conformance.py:76`,
      `tests/integration/evals/test_work_skill_eval_contract.py:29`,
      `tests/integration/eval-fixtures/test_reference_corpus.py:29`,
      `tests/unit/tasks/test_ask_and_report_runs.py:14`,
      `tasks/test/helpers.py:35` and `tasks/test/helpers.py:44`. It does not
      report `tasks/test/e2e.py:28`. After the fix, it reports nothing.
      *Evidence*: the guard's real-tree test landed in plan Phase 2 pinning
      the ten findings and shrank each phase;
      `test_the_tree_holds_no_reader_of_cargos_output_path` and
      `test_the_visualiser_lane_is_not_a_reader` now pass on the tree.

- [x] Given a copy that raises `FileNotFoundError` on its first attempts and
      then succeeds, when the task-side claim runs, then it returns a copy of
      the binary. This mirrors
      `test_claiming_retries_while_the_uplift_path_is_absent`
      (`tests/integration/entrypoint/test_built_artefacts.py`).
      *Evidence*: `tests/unit/tasks/shared/test_dev_binary_claims.py`
      `test_a_source_absent_for_a_moment_is_still_copied`.

- [x] Given a copy that always raises `FileNotFoundError` and a shortened
      timeout, when the task-side claim runs, then a unit test sees it raise
      invoke's `Exit` with a non-zero code and a message containing
      "not built: " followed by the absolute path of the missing binary. A
      subprocess test runs a task that claims from an empty temporary target
      directory with a shortened timeout. It sees a non-zero exit code and no
      "Traceback (most recent call last)" on stderr. No test touches the real
      `cli/target/`.
      *Evidence*: `test_a_binary_never_built_exits_naming_cargos_output_path`
      and `test_a_task_claiming_an_unbuilt_binary_exits_without_a_traceback`
      (`tests/unit/tasks/shared/test_dev_binary_claims.py`), both against a
      temporary target directory.

- [x] Given the forced reproduction in Requirements, after the fix, every
      failing test in the research suite with `accelerator-research` absent
      reports "not built: " followed by the absolute path of cargo's output.
      The research lookup runs in fixture setup, not at import, and the first
      test that needs the binary takes at least `CLAIM_TIMEOUT_SECONDS`
      (5 seconds), shown by `pytest --durations=0`. The conformance task,
      with `accelerator-corpus` absent and again with `accelerator` absent,
      fails in the overlay before any test runs: it prints one "not built: "
      message and exits non-zero without printing a Python traceback. No
      output contains "No such file or directory".
      *Evidence*: Implementation Notes, forced reproductions: research 7
      failures each "not built: ", first setup 5.06 s; conformance one
      "not built: " line per binary, non-zero, no traceback, no test run.

- [x] Given a task process that claims through the task-side claim and starts
      a child through `context.run`, when the child exits, then the claimed
      copy still exists, checked by the task process before it returns.
      *Evidence*: `test_a_claimed_copy_outlives_the_command_that_ran_it`.

- [x] Given a task process that claims through the task-side claim, prints
      the claimed path and then waits on stdin, when a test sees the path
      exist, releases stdin and waits for the process to exit, then the path
      is gone.
      *Evidence*: `test_claimed_copies_are_removed_when_the_process_exits`.

- [x] Given an override variable set to a stub path, when the reader resolves
      its binary, then the resolved path equals the stub path and no claim
      helper is called. The pairs checked are: `ACCELERATOR_RESEARCH_BIN`
      through each of the two research modules, `ACCELERATOR_BIN` through
      the conformance test and through the overlay, `ACCELERATOR_CORPUS_BIN`
      through the overlay with `corpus_bin=True`, and `ACCELERATOR_WORK_BIN`
      through the evals contract test. The hooks test and the eval-fixtures
      toolchain have no override today and do not gain one.
      *Evidence*: `test_an_overridden_guard_is_used_without_claiming` (both
      research modules), `test_an_overridden_launcher_is_used_without_claiming`
      (conformance), `test_the_overlay_hands_over_overridden_binaries_without_claiming`
      (`tests/unit/tasks/test_accelerator_env.py`, both variables) and
      `test_an_overridden_work_binary_is_used_without_claiming` (evals).

- [x] Given three bare `mise run`s in a row on a developer machine doing
      other work, no lane fails with "No such file or directory" for a
      `cli/target/debug/` binary. A run counts only if it reached every
      integration lane. A run that stopped early on an unrelated flake is run
      again, up to six runs in total, and the lanes that caused reruns are
      recorded. This is a smoke check of the real trigger. The forced
      reproduction and the simulated-gap tests carry the proof.
      *Evidence*: Implementation Notes, smoke runs: three consecutive bare
      `mise run`s reaching all thirteen integration lanes, exit 0 (368 s,
      487 s, 320 s), no reruns.

- [x] When this item lands, its implementer records in PP-1024's Requirements
      whether PP-1024's "lexer-differential control" and "entrypoint cold cache"
      flakes were this failure. A flake counts as this failure only if a CI
      log cited by the PP-1014 research, or that log's archived copy
      (PP-1029), shows "No such file or directory" for a `cli/target/debug/` binary. A
      flake with no such evidence stays on PP-1024's list, marked as possibly
      this failure.
      *Evidence*: PP-1024 Requirements record both flakes as possibly this
      failure; no cited CI log shows the error and PP-1029 has archived none.

- [x] `mise run check` exits 0.
      *Evidence*: validation report
      `meta/validations/2026-12-20-PP-1047-claim-dev-binaries-out-of-cargos-output-path-validation.md`
      (pass); a bare `mise run` also exited 0 in 329 s.

## Open Questions

None. Decided (coordinator, 2026-12-21): this bug is outside PP-1014's
tooling gate (the CI timing tool PP-1020, the baseline inventory PP-1027 and
the experiment harness PP-1015). It is a test-reliability fix, makes no
timing claim and is not on the research's ranked list, so it may merge
without waiting for them.

## Dependencies

- Blocked by: none (decided by the coordinator, 2026-12-21). In PP-1014, the improvements from the research's ranked
  list wait until PP-1027 has recorded the baseline: every test and the lane
  it runs in, taken from named CI runs. The only exceptions are the cargo
  cache fix (PP-1039) and the prerelease race fix (PP-1033). The baseline
  exists to account for tests that move or disappear, and to measure time
  saved. This bug is not on the ranked list. It moves and removes no test,
  only adds tests, and makes no timing claim, so it does not wait. If it
  lands before PP-1027 records the baseline, the baseline includes its new
  tests.
- Blocks: PP-1041 (parallelise the serial suites). PP-1041 runs the
  skill-invocation, entrypoint and conformance suites in parallel. Each
  parallel worker that builds opens another uplift gap, and conformance is
  one of the readers, so PP-1041 makes this failure more likely. The edge is
  recorded here as `blocks`, the canonical side.
- Blocks: PP-1024 (recurring flakes), but only its "lexer-differential
  control" and "entrypoint cold cache" flakes. PP-1024 names them without a
  cause, and the lexer differential suite is in the reader inventory. The
  reconciliation criterion above settles whether they are this failure, so
  work on those two flakes waits for this item. When PP-1024 is split, this
  edge moves to the child that owns those two flakes. The reconciliation
  needs the reference-run logs, which expire from mid-February 2027 unless
  PP-1029 has preserved them.
- Related: PP-1021 (shard the integration job). Each shard has its own
  `cli/target/`, so sharding does not add overlap, but each shard still runs
  several lanes together.
- Related: PP-1016 (build once and fan out). If lanes stop building from
  pytest, the trigger goes away, but the claim stays as protection against
  the next lane that builds. When PP-1016 and PP-1041 change how tests find
  binaries, they must go through the claim helpers or the guard fails.
- The reader inventory and the guard's ten expected findings are pinned to
  `main` as of 2026-12-20. If PP-1016, PP-1041 or another item changes those
  readers first, re-derive both before implementing.
- Related: PP-954 (done). It introduced `claim_artefact` and
  `claim_task_built`, which this item extends with a task-side claim.

## Assumptions

- The uplift gap is the only cause of these failures. Every failure named a
  `cli/target/debug/` binary and overlapped a pytest-driven build.
- The gap stays milliseconds long under the Rust toolchain pinned in
  `mise.toml`. A toolchain bump that changed how cargo uplifts binaries could
  make `CLAIM_TIMEOUT_SECONDS` too short.
- Stub launchers that `test_accelerator_entrypoint.py` writes at
  `cli/target/debug/accelerator` under a temporary root are not readers of
  cargo's output, and stay as they are.

## Technical Notes

- `claim_artefact` calls `pytest.fail` on timeout, so the `accelerator_env()`
  overlay cannot use it as it stands. The task-side claim should share the
  copy-and-retry logic with the pytest helpers, so both sides keep one
  definition of the gap. The claimed copy must live for the whole child
  process, so its directory must outlive the `context.run` call.
- `claim_task_built` and `claim_artefact` each copy a binary into a
  directory of its own in a `ClaimedBinaries` store, so no claim replaces
  another of the same name, `build_launcher()`'s memoised `accelerator`
  included. Migrated readers should use `claim_task_built`, not
  `claim_artefact`, for binaries that `build:cli:dev` produced.
- The guard exempts the two claim helpers, `tests/support/artefacts.py` and
  `tests/support/claimed_copies.py`, and its own fixtures under
  `tests/unit/tasks/fixtures/`.
- Removing the `cargo build` calls from the entrypoint and skill-invocation
  lanes would stop those two lanes opening the gap. It would not protect
  against the next lane that builds, so claiming stays the fix.
- The task-side claim is in scope. This item is not to be split.

## Drafting Notes

- Filed as a bug, not added to PP-1024: PP-1024 lists named flakes from the
  CI research, and this one was found later in local runs and has a known fix.
- Priority high because it breaks the definition of done for every change,
  and because it can fail a CI integration job.
- The investigation named the research lanes, the conformance lane and the
  `ACCELERATOR_CORPUS_BIN` default in the `accelerator_env()` overlay. A
  search of the repository added the hooks guard-registration test, the evals
  contract test and the overlay's default `ACCELERATOR_BIN`.
- The forced reproduction keeps the binary absent rather than restoring it
  within a time window, so it is deterministic on both sides. Tolerance of a
  short gap is proven by the simulated-gap tests, not by a manual race. The
  stress run is supporting evidence only: a race that may not reproduce on
  demand cannot be a closing criterion.
- The guard stays in this item rather than a follow-up: its expected findings
  on `main` are what prove the reader inventory complete.
- Treating this bug as outside PP-1014's baseline gate is a reading of the
  epic, recorded under Dependencies. The coordinator confirmed it on
  2026-12-21.
- PP-1021 was downgraded from Blocks to Related, because shards do not share
  a target directory.
- The guard's scope is the dev-build binaries, `DEV_BUILD_NAMES`, because
  only those are uplifted by a pytest-driven dev build. The visualiser path in
  `tasks/test/e2e.py:28` is therefore out of scope by rule rather than by an
  allowlist entry, and a guard test proves both that such a path is not
  reported and that adding its name to the dev-build names would report it.
- The eval-fixtures lane is in scope: it runs `accelerator-corpus` and
  `accelerator-research` in place through `Toolchain.debug(REPO_ROOT)`, a
  construction a path-expression guard cannot see, so the guard also reports
  `Toolchain.debug(<repository root>)` and `Toolchain` gains a claimed
  construction.
- `tests/unit/tasks/test_ask_and_report_runs.py:14` was checked and runs no
  binary; it is a guard finding rather than a reader, and is re-rooted at a
  stand-in root.
- The "exactly eight findings" criterion became ten, for the two
  `Toolchain.debug(REPO_ROOT)` constructions.
- The guard's fixture sources use a neutral suffix rather than `.py`, so they
  are neither linted nor collected.

## Implementation Notes

- Forced reproduction (research), with `accelerator-research` moved aside:
  7 failures and errors, each reading "not built: " and the absolute path of
  cargo's output; the first setup took 5.06 s; no output contained "No such
  file or directory".
- Forced reproduction (conformance): with `accelerator-corpus` aside, and
  again with `accelerator` aside, the lane printed one "not built: " line,
  exited non-zero, printed no traceback and ran no test.
- Stress run: `mise run build:cli:dev` looped (9,226 builds, all exit 0)
  while the research and conformance lanes alternated. Its two-hour budget
  ended the run at 162 runs, 81 of each lane, short of 320. Every run exited
  0, and none printed "No such file or directory".
- Smoke runs: three consecutive bare `mise run`s on a busy machine, each
  reaching all thirteen integration lanes, exited 0 in 368 s, 487 s and
  320 s. None printed "No such file or directory", so no run was repeated
  and no lane caused a rerun.
- PP-1024's "lexer-differential control" and "entrypoint cold cache" flakes
  stay on its list, marked as possibly this failure: no CI log cited by the
  PP-1014 research shows "No such file or directory" for a
  `cli/target/debug/` binary, and PP-1029 has archived no copies.

### Accepted limitations

- Evals run by operators still build their toolchain with `Toolchain.debug`,
  which resolves to cargo's output path, so an operator-run eval keeps the
  race (plan decision D19's recorded cost).
- A task process killed by a signal leaves its claimed copies in the
  temporary directory, as the pytest-side claims already do.
- Moving the operator evals onto claimed copies needs more than
  `Toolchain.resolved`: `session_env()` exports the launcher as
  `ACCELERATOR_LAUNCHER_BIN`, and `bin/accelerator`'s `dev_launcher_contained`
  refuses any launcher outside `<plugin root>/cli/target/`, where a claimed
  copy never is. The bootstrap's containment rule must change first, or a
  session started through the bootstrap fails with
  "ACCELERATOR_LAUNCHER_BIN refused". Nothing runs that way today:
  `test_reference_corpus` runs `toolchain.launcher` directly.

## References

- Parent: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Related: `meta/work/PP-1024-fix-recurring-flakes-and-schedule-time-driven-checks.md`
- Related: `meta/work/PP-954-make-the-bootstrap-test-suites-fast-and-hermetic.md`
  (introduced the claim helpers)
- Related: `meta/work/PP-1027-record-the-ci-baseline-inventory.md`,
  `meta/work/PP-1029-preserve-the-reference-runs-logs.md`,
  `meta/work/PP-1021-shard-the-integration-job.md`,
  `meta/work/PP-1041-parallelise-the-serial-suites.md`,
  `meta/work/PP-1016-build-once-and-fan-out-or-share-compiles.md`
- Research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  (flake list)
- Code: `tests/support/artefacts.py`, `tasks/shared/dev_builds.py`,
  `tasks/test/helpers.py`,
  `tests/integration/entrypoint/test_built_artefacts.py`
