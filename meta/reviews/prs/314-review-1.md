---
type: "pr-review"
id: "314-review-1"
title: "[PP-1045] Report each CI job's CPU count and name every test in each lane"
date: "2026-12-20T20:01:42+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:314"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "portability"]
review_number: 1
pr_number: 314
tags: []
last_updated: "2026-12-20T20:01:42+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #314 - [PP-1045] Report each CI job's CPU count and name every test in each lane

**Verdict:** COMMENT

This is well-structured, carefully tested CI plumbing. The log-line contract is defined once, `LibtestPass` names the domain concept, and the workflow invariant comes with mutation tests. No lens found a logic error in the production paths. The main gaps are in how durable the guarantees PP-1020 will rely on are. The Vitest name-uniqueness rule is guarded only by a frozen capture. The libtest heading can land after cargo's stderr because it isn't flushed. And the contract line depends on an unrelated Node call succeeding.

### Cross-Cutting Themes

- **The identity guarantees are pinned to snapshots, not to the live suite** (flagged by: Test Coverage, Architecture). Vitest name uniqueness is checked only against a checked-in capture. Playwright and libtest uniqueness rest on the manual Phase 5 checks.
- **The contract line's reliability** (flagged by: Portability, Architecture, Correctness). The Node query runs before anything is printed. The heading isn't flushed. The `(psutil)` label is printed by `getconf` in the shell form. And `test-unit`/`test-integration` report only after several setup steps.
- **A pass's feature set is stated twice** (flagged by: Code Quality, Architecture). It appears both as a label and as cargo flags, and only a test keeps the two in step.
- **`filters.py` cohesion** (flagged by: Architecture, Code Quality, Standards). The module named for filtering now also holds the reporter choice and the pass model.

### Tradeoff Analysis

- **Fail loudly vs. depend on unrelated tools**: Making the report steps unconditional (D4) is sound, but the host form can now also fail on Node. Printing the psutil lines first keeps both properties.

### Strengths

- ✅ `tasks/shared/ci_log_contract.py` defines each label and its parse pattern once. The producers (`host.py`, `run_libtest_pass`), the test invariant and, later, PP-1020's reader all import it, so the writer and the reader can't drift apart.
- ✅ The workflow invariant is a separate model with mutation tests that assert *exactly* which job broke. It covers every job and `ci-experiment/` workflows, replacing checks that named two jobs.
- ✅ `LibtestPass`/`run_libtest_pass` make the pass an explicit domain concept, and the OS-watcher lane now goes through the same heading path.
- ✅ Zero-tests detection now runs against real, version-pinned reporter captures, and a test fails when Vitest or Playwright is bumped without recapturing.
- ✅ Dropping `deps:install:python` is safe (the build group carries psutil and invoke) and a test keeps it from coming back. No `package.json` script or Playwright config sets a competing reporter, so the new flags take effect.
- ✅ `_run_gate` now finds its step by name instead of destructuring a single step, which would have broken now that `ci-passed` has two steps.
- ✅ Shared helpers (`tasks_run_by_step`, `push_branches_of`, `workflow_paths`) replace duplicated constants and `glob("*.yml")` calls that missed `.yaml` files.

### General Findings

- 🔵 **Correctness**: The two existing report steps in `test-unit` and `test-integration` still run after the cache-key step (`uv run … python -m tasks.shared.cache_pins`), rust-cache, and `apt-get install acl`. That satisfies the invariant (before any other *mise task*). It does not satisfy Phase 5's "every job that starts logs the line, including failed jobs": an apt or cache failure in those jobs leaves no CPU line. Move both steps to directly after mise-action, as in the other 14 mise jobs, or narrow the Phase 5 wording. The PR description's "straight after mise-action" is also inaccurate for these two jobs.
- 🔵 **Architecture**: `ci_log_contract` owns the job and pass labels, but not the per-test line formats (the Vitest verbose line and the Playwright list line). PP-1020's reader will have to define those patterns again. Either move at least the Vitest name pattern (now a private regex in the tests) into the contract module, or state that the reporters' native formats belong to PP-1020.
- 🔵 **Test Coverage**: Unique Playwright titles and libtest (pass, path) pairs rest on the manual Phase 2 and Phase 5 checks alone. The risk is lower than for Vitest, because the names carry `file:line:col` and module paths. A `playwright test --list` uniqueness check would still lock the property in.

### Additional Findings

- 🔵 `.github/workflows/main.yml:839` — The shell-form label says `(psutil)` but the value comes from `getconf`. The contract key names an implementation that one producer doesn't use, and on non-POSIX runners the shell form isn't guaranteed. Record the getconf/psutil equivalence next to the contract, or name the concept instead (Architecture, Portability)
- 🔵 `tasks/shared/ci_log_contract.py:3` — The contract reports host logical CPUs, not the job's cgroup or affinity allowance. That is correct only for GitHub-hosted runners with one VM per job; say so next to the contract (Portability)
- 🔵 `tests/unit/tasks/shared/test_ci_log_contract.py:1` — The contract patterns are tested only against lines that match. Add lines that must not match, such as `physical cores (psutil): 4` and `logical CPUs (psutil): unknown`, and the exact shell-form line (Test Coverage)
- 🔵 `tasks/test/filters.py:58` — `filters.py` now also holds the reporter choice and `LibtestPass`. Consider a `tasks/test/lanes.py` later (Architecture, Code Quality, Standards)
- 🔵 `tasks/test/e2e.py:86` — The Docker lane puts the reporter flag inside the base command string, while the host lane passes it as an argument (Code Quality)
- 🔵 `tests/unit/tasks/cpu_count_report.py:21` — `MAIN_WORKFLOW` is a filename here but a full `Path` in the test module; consider `MAIN_WORKFLOW_FILENAME` (Code Quality, Standards)
- 🔵 `tests/unit/tasks/cpu_count_report.py:1` — The module name breaks the `<topic>_rules.py` pattern of `rust_cache_rules.py` (Standards)
- 🔵 `tests/unit/tasks/test_cargo_and_node_lanes.py:120` — The name `cargos` would read better as `cargo_arguments` (Standards)

---
*Review generated by /accelerator:review-pr*

## Inline Comments

### `tests/unit/tasks/test_cargo_and_node_lanes.py:461-468` — Unique Vitest names are only checked against a frozen capture
**Severity**: major | **Confidence**: high | **Lens**: Test Coverage + Architecture

🟡 **Test Coverage** (also raised by Architecture)

`test_vitest_s_verbose_reporter_names_each_parametrised_case_apart` checks name uniqueness only inside the checked-in `vitest-verbose-some-ran.txt` capture. The capture does not change when the frontend suite changes. If someone removes `%s` from one of the four `it.each` titles fixed in this PR, or adds a new `it.each` without a placeholder, no automated test fails.

**Impact**: "Names are unique per test" is the identity rule PP-1020's timing tool relies on. After this PR, only the manual Phase 5 log inspection protects it, so a later regression would merge two tests' timings under one name without anyone noticing.

**Suggestion**: Add a guard that runs against the live suite. One option is a check that collects the suite (for example `vitest list --json`) and asserts the names are distinct. A lighter option is a lint that rejects `it.each`/`test.each` titles with no `%`/`$` placeholder. Then rename or drop the fixture-only test so it does not claim protection it doesn't give. Alternatively, have PP-1020's reader reject duplicate identities within a lane, so the consumer enforces the rule.

---

### `tasks/test/filters.py:181` — libtest pass heading is not flushed before cargo starts
**Severity**: minor | **Confidence**: medium | **Lens**: Correctness

🔵 **Correctness**

`print(test_pass.heading)` has no `flush=True`. In CI, stdout is a pipe and nothing sets `PYTHONUNBUFFERED`, so the heading stays in Python's buffer. It is written out only when invoke next writes and flushes `sys.stdout`, which happens on cargo's first stdout chunk. Cargo's `Compiling …` and `Running unittests src/lib.rs (…)` lines go to stderr, which invoke flushes straight away. In the merged job log those lines therefore appear *before* the heading.

**Impact**: Test result lines go to stdout, so they still follow the right heading. But a reader that splits the log at `libtest pass:` lines puts each pass's `Running …` binary line in the previous pass, or before the first heading.

**Suggestion**: `print(test_pass.heading, flush=True)`. The `_echoing` tests can't catch this because capsys doesn't buffer, so pin it with a test that asserts the flush, for example through a spy on `sys.stdout.flush`.

---

### `tasks/host.py:24-30` — The contract line depends on the Node subprocess succeeding first
**Severity**: minor | **Confidence**: medium | **Lens**: Portability + Architecture

🔵 **Portability** (also raised by Architecture)

`cpu_counts` runs `node -p …availableParallelism()` and builds the whole map before it prints anything. The `logical CPUs (psutil): <n>` line that the CI contract needs therefore only appears if Node is installed and prints an integer. This step now runs in every job that sets up mise. Today mise-action installs the full `[tools]` set, so the problem doesn't show. But if a job narrows that set, or `node` fails, the step fails with `UnexpectedExit`/`ValueError` and the contract line is never written. The cause would have nothing to do with CPUs.

**Suggestion**: Print the psutil and `os` counts before querying Node. Alternatively, run the Node query with `warn=True` and report `unknown` when it fails, the same way `_shown` already handles a missing physical count.

---

### `tests/unit/tasks/cpu_count_report.py:58-62` — has_the_right_form and reports_cpu_counts normalise `run` differently
**Severity**: minor | **Confidence**: medium | **Lens**: Correctness + Code Quality

🔵 **Correctness** (also raised by Code Quality)

`reports_cpu_counts` compares `step['run'].strip()`, but `has_the_right_form` compares the unstripped `step['run']`. A report written as a block scalar (`run: |`, which leaves a trailing newline) is recognised as a report but then judged to have the wrong form. This fails safe, as the PR notes, but the failure message names the wrong cause.

**Suggestion**: Normalise in one place, for example with a `_command_of(step)` helper that returns `step.get('run', '').strip()`, and use it in both predicates.

---

### `tests/unit/tasks/cpu_count_report.py:65-74` — jobs_with_the_wrong_cpu_count_form also flags jobs with no report at all
**Severity**: minor | **Confidence**: medium | **Lens**: Code Quality

🔵 **Code Quality**

When a job has no reporting step, `any(...)` iterates nothing and returns `False`, so the job is listed as having the *wrong form*. If a report step is missing, both `jobs_without_an_early_cpu_count_report` and this function flag the job, and the form test's message points at the wrong problem.

**Suggestion**: Check form only for jobs that have a report step, so that a missing report is reported once, by the right test.

---

### `tests/unit/tasks/cpu_count_report.py:77-81` — Experiment-workflow detection misses push triggers without a literal ci-experiment/ branch
**Severity**: minor | **Confidence**: medium | **Lens**: Correctness

🔵 **Correctness**

`is_ci_experiment_workflow` only holds workflows whose `push.branches` contains a literal string starting with `ci-experiment/`. These workflows also run on a `ci-experiment/…` push but aren't held:

- a bare `on: push` (`push_branches_of` returns `()`)
- a glob such as `'**'` or `'ci-*'`
- a `branches-ignore` filter

**Impact**: An experiment workflow written in one of these shapes could leave out the CPU-count report and the invariant would not catch it.

**Suggestion**: Either state the rule narrowly ("push filters that name `ci-experiment/`"), or broaden it. For example, hold any workflow whose push trigger has no `branches` filter, or a pattern that `fnmatch`-matches a sample such as `ci-experiment/x`.

---

### `tasks/test/unit.py:41-57` — A pass's feature set is written twice: in its label and in its cargo flags
**Severity**: minor | **Confidence**: medium | **Lens**: Code Quality + Architecture

🔵 **Code Quality** (also raised by Architecture)

Each `LibtestPass` names its feature set as a label (`"dev-frontend"`) and then again in the `CargoCommand` flags (`--no-default-features --features dev-frontend`). For `embed-dist`, the feature set comes from `Cargo.toml`'s defaults instead. Production code does not enforce that label and flags agree. Only `test_each_libtest_pass_is_named_for_the_features_it_builds` keeps them in step, and it does so by re-implementing cargo's feature resolution.

**Suggestion**: This is acceptable for now because the test pins it. If more passes are added, let the pass build its own flags from the feature set (for example `LibtestPass.with_features("dev-frontend", ("--lib",))` and `LibtestPass.with_default_features("embed-dist", …)`), so there is one source of truth.

---

### `tasks/test/integration.py:101` — Re-indented string literal now exceeds the 80-column limit
**Severity**: minor | **Confidence**: medium | **Lens**: Standards

🔵 **Standards**

Wrapping the command in `LibtestPass(...)` adds four spaces of indent. That pushes `"the_os_watcher_reports_a_write_under_a_registered_directory",` to 82 columns. Ruff's E501 exempts single-token lines, so `build-system:check` won't flag it.

**Suggestion**: Split the implicit concatenation one segment further, for example `"the_os_watcher_reports_a_write_"` `"under_a_registered_directory"`.

---

### `tests/unit/tasks/test_cpu_count_report_workflow.py:215-216` — Not-held workflow test passes vacuously if the file is renamed or removed
**Severity**: minor | **Confidence**: medium | **Lens**: Test Coverage

🔵 **Test Coverage**

`assert WORKFLOWS / "runtime-pin-guard.yml" not in _held_workflows()` still passes if that workflow is renamed or deleted. The negative half of the selection rule would then go untested without anyone noticing.

**Suggestion**: Build a non-experiment workflow in `tmp_path`, as the sibling positive test does. At minimum, assert that the file exists first.

---

### `tests/unit/tasks/test_host_cpu_counts.py:54-55` — Dropping deps:install:python is pinned only on its negative side
**Severity**: minor | **Confidence**: medium | **Lens**: Test Coverage

🔵 **Test Coverage**

The test asserts that `deps:install:python` is no longer in `host:cpu-counts`'s closure. Nothing checks the other half of the claim: that mise's postinstall (`uv sync --only-group build`) still installs everything `invoke host.cpu-counts` needs at import time. The unit suite always runs with every group installed. If `psutil` leaves the `build` group, or the `tasks` package gains a top-level import from the `dev` group, the first step of 16 CI jobs fails and this suite stays green.

**Suggestion**: Assert that `psutil` and `invoke` are in `pyproject.toml`'s `build` group, and that the postinstall syncs that group. Alternatively, import `tasks` in a subprocess where only the build group is installed.

---

## Per-Lens Results

### Architecture

**Summary**: The structure is sound. One shared contract module serves every producer and the future reader. The workflow rule moved from a test that named two jobs to a model that covers every job. `LibtestPass` makes the pass concept explicit. The gaps: the contract module only partly owns the log contract, the `(psutil)` label is tied to one implementation, and several producer facts are written by hand and kept in step only by tests.

**Comments**: ci_log_contract owns only the labels, not the per-test line formats (minor; kept as a general finding). The `(psutil)` label is printed by `getconf` (minor; kept as an additional finding). The feature set is written twice, at filters.py:161 (suggestion; merged into unit.py:41). `filters.py` cohesion (suggestion; additional). The Node call runs before the contract line, at host.py:24 (suggestion; merged).

**General Findings**: Name uniqueness has no ongoing check (minor; merged into the Vitest uniqueness inline comment).

### Code Quality

**Summary**: The code is well structured, with clear domain names. The remaining issues are minor: the feature set is written twice, the predicates normalise `run` inconsistently and double-report, and `filters.py` keeps growing.

**Comments**: The feature set is written twice, at unit.py:41-57 (minor; kept). The capsys draining in the heading test, at test_cargo_and_node_lanes.py:140 (minor; **dropped**, see below). The wrong-form function also flags jobs with no report, at cpu_count_report.py:65-74 (minor; kept). `filters.py` cohesion (suggestion; additional). The Docker reporter is placed inside the base string, at e2e.py:86 (suggestion; additional). `MAIN_WORKFLOW` holds different types, at cpu_count_report.py:21 (suggestion; additional).

### Test Coverage

**Summary**: Coverage is strong, including mutation tests, feature-set derivation and version-pinned captures. The main gap is that Vitest name uniqueness is checked only against a frozen capture.

**Comments**: The Vitest uniqueness check uses only a frozen capture, at test_cargo_and_node_lanes.py:461-468 (major; kept). The not-held test passes vacuously, at test_cpu_count_report_workflow.py:215 (minor; kept). Only the negative side of the dependency drop is pinned, at test_host_cpu_counts.py:54 (minor; kept). The contract patterns are tested only on lines that match, at test_ci_log_contract.py (suggestion; additional).

**General Findings**: Playwright and libtest uniqueness rest on manual checks (minor; kept).

### Correctness

**Summary**: The production changes contain no logic errors. The reporter flags take effect, the dependency drop is safe, and the refactor preserves the selection and environment behaviour. The remaining concerns are edge cases in the invariant and how the heading is ordered against cargo's stderr.

**Comments**: Experiment-workflow detection is too narrow, at cpu_count_report.py:77-81 (minor; kept). The predicates normalise `run` differently, at cpu_count_report.py:58-62 (suggestion; kept, merged with Code Quality). The heading isn't flushed, at filters.py:181 (minor; kept, verified: no PYTHONUNBUFFERED, and run_cargo does not hide output).

**General Findings**: test-unit and test-integration report only after setup steps (minor; kept).

### Standards

**Summary**: The PR follows the project's conventions closely. One line now runs past 80 columns, and a few names are unclear.

**Comments**: A line runs to 82 columns, at integration.py:101 (minor; kept, but the claim that it is the only such line under tasks/test was wrong: e2e.py:140 and helpers.py:14 also exceed 80, and both predate this PR). `MAIN_WORKFLOW` holds different types (suggestion; additional). The module name doesn't follow the `_rules.py` pattern (suggestion; additional). The name `cargos` (suggestion; additional). `filters.py` cohesion (suggestion; additional).

### Portability

**Summary**: The CI plumbing is mostly portable. The shell form uses POSIX `getconf` under bash, in ubuntu-only jobs. Three things are worth making visible: the contract line depends on Node, the CPU-count contract assumes GitHub-hosted runners with one VM per job, and the shell form's POSIX assumption isn't enforced.

**Comments**: The contract line depends on Node, at host.py:24-30 (minor; kept). The shell form is POSIX-only and the invariant doesn't check runs-on, at main.yml:839 (suggestion; additional). The count is host CPUs, not the job's allowance, at ci_log_contract.py:3 (minor; additional).

### Dropped as incorrect

- Code Quality, test_cargo_and_node_lanes.py:140: the heading test "silently relies" on the heading being the last line printed before the cargo run. That reliance is the property the test is meant to pin (heading immediately before its pass). Draining capsys at each run is also what stops a missing heading from borrowing the previous one. It is not a defect.

---
*Review generated by /accelerator:review-pr*
