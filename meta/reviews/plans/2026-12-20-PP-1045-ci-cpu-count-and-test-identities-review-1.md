---
type: "plan-review"
id: "2026-12-20-PP-1045-ci-cpu-count-and-test-identities-review-1"
title: "Plan Review: CI CPU-Count Reporting and Test-Lane Identities Implementation Plan"
date: "2026-12-20T17:50:55+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-20-PP-1045-ci-cpu-count-and-test-identities"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "portability"]
review_number: 1
review_pass: 3
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-20T18:06:27+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: CI CPU-Count Reporting and Test-Lane Identities Implementation Plan

**Verdict:** COMMENT

The plan is well structured and test-first: the CPU-count contract is modelled
once beside `workflow_model.py`, the invariant is built from small
intention-revealing predicates, zero-tests detection is pinned against real
reporter output before the reporters switch, and the removal of the two
narrower CPU-count tests comes with a per-assertion coverage table. The
weaknesses sit at the edges: the host-task step drags a full
`uv sync --all-groups` into sixteen more jobs (several push-only, on arm64 and
Intel legs), the trigger parser is brittle against valid `on:` shapes, the
contract's production-side constants live only under `tests/`, and a few test
gaps (the no-task path, red-phase claims, the echo path) let mutations slip.

### Cross-Cutting Themes

- **`host:cpu-counts` pulls in every dependency group** (flagged by:
  architecture, portability, correctness) — the task depends on
  `deps:install:python` (`uv sync --all-groups --frozen`), but `tasks/host.py`
  needs only `psutil` and `invoke`, both in the `build` group mise's
  postinstall already installs. Push-only release jobs would sync `dev` on
  platforms that never have, unexercised by the PR run.
- **Trigger parsing is brittle and misplaced** (flagged by: code-quality,
  portability, correctness, test-coverage) — `workflow.get(True)` assumes
  mapping shapes, crashes collection on `on: push` / lists / null, and puts
  GitHub-schema knowledge outside `workflow_model.py`.
- **`LibtestPass` label can drift from its command** (flagged by:
  architecture, code-quality) — the feature-set name is free text beside the
  cargo arguments that choose the features.
- **Placement convention** (flagged by: architecture, correctness) — the end
  state says "straight after mise-action" but the invariant (and two jobs)
  only require "before any other mise task".
- **Reporter constants in `filters.py`** (flagged by: architecture,
  code-quality, standards) — suggestion-level cohesion concern.

### Tradeoff Analysis

- **Single definition vs YAGNI**: architecture wants the contract in
  production code for PP-1020's reader; PP-1020 does not exist yet. Moving the
  printed label (and the pass heading) into the production modules that print
  them, and importing them from the test-support module, satisfies both
  without inventing a module for a reader not yet written.

### Findings

#### Major

- 🟡 **Architecture**: Contract between producer and PP-1020 reader is defined only in a test-support module
  **Location**: Phase 1 §1; Phase 4 §2
  The printed label and the `libtest pass:` heading are production strings, but their single definition sits under `tests/`.
- 🟡 **Architecture** (+ Portability, Correctness): An observability probe puts a full `uv sync --all-groups` on the critical path of every mise job
  **Location**: Phase 1 §3; Performance Considerations
  `host:cpu-counts` depends on `deps:install:python`; it needs only the `build` group.

#### Minor

- 🔵 **Code Quality**: `runs_another_task` wraps a step in a fake job to reuse `tasks_run_by`
  **Location**: Phase 1 §1
- 🔵 **Code Quality**: The contract's step name stays outside the contract module
  **Location**: Phase 1 §1–2
- 🔵 **Code Quality / Correctness / Test Coverage / Portability**: Trigger parsing depends on PyYAML's `on`→`True` quirk and fails on other trigger shapes
  **Location**: Phase 1 §1 (`is_ci_experiment_workflow`)
- 🔵 **Code Quality / Architecture**: `LibtestPass.feature_set` can drift from its command
  **Location**: Phase 4 §2
- 🔵 **Standards**: Captured reporter output lacks the `.version` sidecar used for other captures
  **Location**: Phase 2 §2
- 🔵 **Standards**: Breakage helpers do not follow the `_BAD_*_MUTATIONS` parametrised pattern
  **Location**: Phase 1 §2
- 🔵 **Standards**: Workflow glob `*.y*ml` departs from sibling `*.yml`
  **Location**: Phase 1 §1
- 🔵 **Standards**: Rewritten deploy-docs test drops its security-rationale comment
  **Location**: Phase 1 §2
- 🔵 **Architecture**: Two placement conventions for the CPU-count step coexist
  **Location**: Desired End State; Phase 1 §3
- 🔵 **Portability**: Shell form depends on an unpinned shell and `getconf`
  **Location**: Phase 1 §1, §3
- 🔵 **Portability**: The stratum key assumes one VM per job
  **Location**: Desired End State
- 🔵 **Test Coverage**: No breakage test covers a job reaching the end without any report
  **Location**: Phase 1 §2
- 🔵 **Test Coverage**: Red-phase criterion includes tests that will not be red, or red for the wrong reason
  **Location**: Phase 1 Success Criteria
- 🔵 **Test Coverage**: Heading-order test bypasses the path cargo output takes to stdout
  **Location**: Phase 4 §1
- 🔵 **Test Coverage**: Trimmed verbose fixture can hide a summary-regex collision
  **Location**: Phase 2 §2
- 🔵 **Correctness**: (pass, test path) is not unique in a pass running several test binaries
  **Location**: Phase 2 §4; Phase 4
- 🔵 **Correctness**: Count check ignores Playwright's / nextest's "flaky" category
  **Location**: Phase 5 step 3; Phase 2 §1

#### Suggestions

- 🔵 **Code Quality**: `npm_script_options`' empty-options guard becomes dead code
- 🔵 **Code Quality / Standards / Architecture**: Reporter constants placed in the selection-focused `filters.py`
- 🔵 **Standards**: Detect mise-action through `workflow_model` rather than the duplicate `_MISE_ACTION`
- 🔵 **Standards**: Step named "CPU counts" (plural) prints a single count in the shell form
- 🔵 **Test Coverage**: Phase 5 named-count check runs only once, by hand
- 🔵 **Correctness**: A reusable-workflow job in an experiment workflow can never satisfy the invariant
- 🔵 **Correctness**: Docker lane runs under a PTY locally, so list output redraws
- 🔵 **Correctness**: End state wording vs enforced rule

### Strengths

- ✅ The CPU-count contract is shared by the invariant and the line tests, following the `rust_cache_rules.py` / `workflow_model.py` split.
- ✅ Small, intention-revealing predicates; pure logic kept apart from file I/O, so the invariant is testable against `tmp_path`.
- ✅ Breakage tests assert the exact list of offending jobs on `copy.deepcopy(wf)`.
- ✅ The removed CPU-count tests come with an accurate per-assertion coverage table.
- ✅ `_run_gate` keeps executing the real gate script; `deploy-docs` test is tightened, not loosened.
- ✅ Phase 2 pins zero-tests detection against real captured output before Phase 3 switches reporters.
- ✅ Reporter chosen in tasks, so CI, `default` and the docker lane print the same.
- ✅ `LibtestPass` makes the pass a domain concept; `flush=True` correctly orders the heading.
- ✅ Rust-cache, annotation and cache-pin rules verified unaffected.

### Recommended Changes

1. **Drop `deps:install:python` from `host:cpu-counts`** (addresses: uv sync on every job) — pin it with a task-graph test; mise's postinstall already provides the `build` group (as `vendor:smoke-runtime` relies on today).
2. **Put the printed strings in production code** (addresses: contract only under tests) — the logical-CPUs label in `tasks/host.py`, the pass heading on `LibtestPass`; the test-support module imports them.
3. **Normalise triggers in `workflow_model.py`** with a parametrised shape test (addresses: trigger parsing).
4. **Tighten Phase 1 tests**: `_BAD_CPU_COUNT_REPORT_MUTATIONS` incl. a gate-job drop, `*.yml`, `index_of_step_using(job, MISE_ACTION)`, `REPORT_STEP_NAME` in the contract module, `tasks_run_by_step`, explicit red list, keep the deploy-docs rationale, `shell: bash` on the shell form.
5. **Phase 2/4**: `.version` sidecars, keep a suite heading in the fixture, check for shared test paths across integration binaries, define run-count categories (flaky), pin `LibtestPass` labels to features, write the marker through `out_stream`.
6. **Wording**: end state placement rule, VM-per-job assumption, inline steps for experiment workflows, piped docker check.

## Per-Lens Results

### Architecture

**Summary**: Fits the codebase's structure; two structural weaknesses — contract defined only under tests, and a full all-groups sync on every mise job.

**Findings**: major ×2 (contract location; uv sync), minor ×2 (placement conventions; LibtestPass label drift), suggestion ×1 (filters.py cohesion). Bodies as summarised above.

### Code Quality

**Summary**: Well structured for maintainability; small frictions only.

**Findings**: minor ×4 (fake-job wrapper; step name outside contract; trigger parsing; LibtestPass drift), suggestion ×2 (dead guard in `npm_script_options`; reporter constants placement).

### Test Coverage

**Summary**: Strong, test-first, with stricter replacements; narrow gaps.

**Findings**: minor ×5 (no-task path untested; one trigger shape; red-phase criterion; echo path bypassed; trimmed fixture), suggestion ×1 (re-runnable Phase 5 check).

### Correctness

**Summary**: Core logic holds; risks at edges.

**Findings**: minor ×4 (push-only all-groups sync; trigger parser crash; multi-binary identity; flaky category), suggestion ×3 (reusable workflow jobs; docker PTY; end-state wording).

### Standards

**Summary**: Follows house conventions closely; small consistency slips.

**Findings**: minor ×5 (`.version` sidecars; mutation pattern; glob; deploy-docs rationale; — ), suggestion ×3 (mise-action helper; reporter constants; plural step name).

### Portability

**Summary**: Portable enough for GitHub-hosted ubuntu/macOS VMs; three implicit assumptions.

**Findings**: minor ×3 (shell form unpinned shell/getconf; VM-per-job; all-groups install on arm64/Intel legs), suggestion ×1 (trigger parsing in `workflow_model`).

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-20T17:59:19+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Architecture**: Contract defined only in a test-support module — Partially resolved (label moved to `tasks/host.py`, but the pattern stayed under `tests/` and `tasks/shared` cannot import task modules)
- 🟡 **Architecture/Portability/Correctness**: Full `uv sync --all-groups` on every mise job — Resolved
- 🔵 **Code Quality/Correctness/Test Coverage/Portability**: Trigger parsing — Resolved (`push_branches_of`, shape table)
- 🔵 **Code Quality**: Fake-job wrapper — Resolved (`tasks_run_by_step`)
- 🔵 **Code Quality**: Step name outside contract — Resolved (`REPORT_STEP_NAME`)
- 🔵 **Code Quality/Architecture**: `LibtestPass` label drift — Resolved by a cross-check test (constructors declined)
- 🔵 **Standards**: `.version` sidecars — Partially resolved (cited a non-existent file name)
- 🔵 **Standards**: `_BAD_*_MUTATIONS` pattern — Resolved
- 🔵 **Standards**: `*.y*ml` glob — Resolved, then reopened as `.yaml` coverage
- 🔵 **Standards**: deploy-docs rationale — Resolved
- 🔵 **Architecture/Correctness**: Placement convention — Resolved
- 🔵 **Portability**: Shell form shell/getconf — Resolved (`shell: bash`)
- 🔵 **Portability**: VM-per-job — Resolved
- 🔵 **Test Coverage**: No-task path breakage — Resolved
- 🔵 **Test Coverage**: Red-phase criterion — Partially resolved (filter missed one test)
- 🔵 **Test Coverage**: Echo path — Resolved
- 🔵 **Test Coverage**: Trimmed fixture — Resolved
- 🔵 **Correctness**: Multi-binary identity — Resolved (Phase 2 check, report-back)
- 🔵 **Correctness**: Flaky category — Resolved

### New Issues Introduced
- 🟡 **Architecture**: Log-line contract sits in task modules and tests, which PP-1020's reader in `tasks/shared` cannot import cleanly
- 🟡 **Correctness**: Phase 5 "identical counts vs parent" cannot hold for `test:unit:tasks`, which this PR changes
- 🔵 **Correctness**: Red-check filter does not select the host-task-form test
- 🔵 **Correctness**: Relative `ACCELERATOR_VISUALISER_BIN` resolves under the frontend directory
- 🔵 **Correctness**: A conditional (`if:`/`continue-on-error`) report step satisfies the invariant
- 🔵 **Correctness**: More push-only and approval-gated jobs than listed
- 🔵 **Test Coverage**: Form and name invariants cover `main.yml` only
- 🔵 **Test Coverage / Code Quality / Correctness**: Experiment selection only on the exact pattern; `.yaml` missed
- 🔵 **Test Coverage**: `test:integration:visualiser-os-watcher` has no pass heading
- 🔵 **Test Coverage**: build-group-only claim has no local test (backstop not stated)
- 🔵 **Test Coverage**: `flush=True` not test-driven
- 🔵 **Standards**: duplicate `_MISE_ACTION` and inline workflow globs; `shell: bash` unexplained; libtest label not a constant
- 🔵 **Code Quality**: reporter+selection composition duplicated; old ad-hoc trigger parse left behind; docstring restates code
- 🔵 **Portability**: Vitest captures without `CI`; Phase 5 script in a session scratchpad

### Assessment
Two majors (below the REVISE threshold of three) and a set of minors. All were
addressed in the plan: the log-line contract moved to
`tasks/shared/ci_log_contract.py`; Phase 5 compares test IDs for
`test:unit:tasks`; report steps must be unconditional; form/name invariants
cover every held workflow; selection is by `ci-experiment/` prefix over
`.yml` and `.yaml`; the os-watcher lane prints its pass heading; `flush=True`
dropped; sidecar names, filter, absolute path, `CI=1`, docstring and
`npm_script_options(reporter, selection)` fixed. Declined: `LibtestPass`
named constructors (the cross-check test already guards drift) and moving
the reporter constants out of `filters.py` (recorded as deliberate).

## Re-Review (Pass 3) — 2026-12-20T18:06:27+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Architecture**: Log-line contract placement — Resolved (`tasks/shared/ci_log_contract.py`)
- 🟡 **Correctness**: Phase 5 identical counts for `test:unit:tasks` — Resolved (test-ID comparison)
- 🔵 **Correctness**: Red-check filter — Resolved
- 🔵 **Correctness**: Relative visualiser binary path — Resolved
- 🔵 **Correctness**: Conditional report step — Resolved
- 🔵 **Correctness**: Unlisted push-only / approval-gated jobs — Resolved
- 🔵 **Test Coverage**: Form/name invariants `main.yml`-only — Resolved
- 🔵 **Test Coverage/Code Quality/Correctness**: Exact-pattern selection and `.yaml` — Resolved
- 🔵 **Test Coverage**: os-watcher pass heading — Resolved
- 🔵 **Test Coverage**: build-group backstop — Resolved (stated)
- 🔵 **Test Coverage**: `flush=True` — Resolved (dropped)
- 🔵 **Standards**: duplicates, `shell: bash`, libtest constant, sidecar names — Resolved
- 🔵 **Code Quality**: composition, trigger parse, docstring — Resolved
- 🔵 **Portability**: Vitest `CI`, scratchpad script — Resolved

### New Issues Introduced
No majors or criticals. Minors and suggestions, all addressed in the plan
after this pass unless marked declined:
- 🔵 **Test Coverage**: Form rule had no known-bad cases — fixed (`jobs_with_the_wrong_cpu_count_form` + `_BAD_CPU_COUNT_FORM_MUTATIONS`)
- 🔵 **Test Coverage**: Host test could not tell logical from physical — fixed (distinct patched counts)
- 🔵 **Test Coverage**: Vitest captures stdout only — fixed
- 🔵 **Test Coverage**: Mutators raise in red — fixed (stated; verified after green)
- 🔵 **Test Coverage**: Heading/command pairing — fixed
- 🔵 **Code Quality/Architecture**: Heading-then-run duplicated for os-watcher — fixed (`run_libtest_pass`)
- 🔵 **Code Quality**: Libtest contract landed in Phase 1 — fixed (moved to Phase 4)
- 🔵 **Code Quality/Standards**: npm composition claim and naming — fixed (`test_script_arguments`, both call sites)
- 🔵 **Standards**: New tests in the release-concurrency file — fixed (`test_cpu_count_report_workflow.py`)
- 🔵 **Architecture**: Fail-hard step on release path — fixed (trade-off stated)
- 🔵 **Portability**: Windows claim unproven — fixed (shell form Linux/macOS only)
- 🔵 **Correctness**: `None` mise index — fixed (`sets_up_mise_before`)
- 🔵 **Correctness**: Merge-ref baseline — fixed
- 🔵 **Correctness**: Only `mise run` spelling recognised — declined, house spelling stated
- 🔵 **Correctness**: Shell form can print no number — declined, the work item fixes the form and `getconf` is present on the supported runners
- 🔵 **Architecture/Code Quality**: `LibtestPass` constructors; reasons in invariant output; reporter constants module — declined (test guards drift; mutation tests name the job; placement deliberate)

### Assessment
The plan is implementation-ready. Remaining items were minor and have been
folded in or consciously declined.
