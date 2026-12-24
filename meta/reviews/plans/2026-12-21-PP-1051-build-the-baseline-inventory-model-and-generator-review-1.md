---
type: "plan-review"
id: "2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator-review-1"
title: "Plan Review: Build the Baseline Inventory Model and Generator Implementation Plan"
date: "2026-12-21T10:44:13+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "compatibility"]
review_number: 1
review_pass: 3
tags: ["build-system", "ci", "measurement", "baseline-inventory"]
last_updated: "2026-12-21T11:53:32+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Build the Baseline Inventory Model and Generator Implementation Plan

**Verdict:** REVISE

The plan is well phased and holds up in several places. The shared module lands first. The comparison refactor sits behind a golden captured beforehand. The D9 text form is injective and strictly canonical. Most of the plan's claims about the code are correct. However, D12 assumes that aggregate mise tasks appear in a job's `tasks`, and real logs never show them, so every `mise run test:unit` or `mise run cli:check` step would become a command-keyed check. Beyond that, the shared API leaves out the key-derivation rule that PP-1049 needs, and versions the JSON together with the index. Several refusal fixture cases cannot be built through the real read path, the git-only ancestry adapter fails in jj workspaces, and the Phase 2 task-level golden names a figure that the copies do not hold.

### Cross-Cutting Themes

- **Aggregate tasks never appear in `tasks`** (flagged by: test-coverage, correctness): D12 and the fixture model input that mise never prints.
- **Check-key derivation outside the shared module** (flagged by: architecture, compatibility): PP-1049 must apply exactly the same rule to later records.
- **One format version for both files** (flagged by: architecture, compatibility, code-quality, standards): a cosmetic change to the index forces a JSON version bump. The constant and the `Literal` are two separate sources of truth.
- **Invariants only in the generator, and duplicated facts** (flagged by: architecture, code-quality, correctness): `read_inventory` accepts a document that contradicts itself. The baseline count is stored once per pipeline.
- **Unreachable refusal fixture cases** (flagged by: code-quality, test-coverage, correctness, architecture): `lanes.py` makes count and reference mismatches impossible from copies.
- **Private helpers in the record-building code** (flagged by: architecture, code-quality): the OS-of-labels rule and matrix instance expansion are private, and the plan forbids touching them.
- **`TestReference` pytest collection, `RunAttempt` name clash, `@unique`** (flagged by: standards, compatibility, code-quality, architecture).

### Tradeoff Analysis

- **Minimal Phase 1 API vs a contract PP-1049 can actually use**: moving check-key derivation and the invariants into the shared module enlarges Phase 1. However, it is the only way PP-1049 can avoid re-implementing them, so this review prefers enlarging it.

### Findings

#### Critical

- 🔴 **Correctness / Test Coverage**: Aggregate tasks that only list dependencies never appear in a job's `tasks`, so `mise run test:unit` and `mise run cli:check` become step-command checks
  **Location**: D12; Phase 4 attribution table; Phase 8 fixture
  `TaskRecord`s come only from mise-prefixed log lines. Aggregates with no `run:` print none, and the saved pull-request log has no `[test:unit]` line.

#### Major

- 🟡 **Architecture / Compatibility**: The check-key derivation rule is not in the shared module
  **Location**: Shared Module API; Phase 4
- 🟡 **Architecture / Compatibility**: One format version couples the JSON contract to the layout of the index
  **Location**: D22; Phase 8 digest table
- 🟡 **Compatibility**: The format version is written twice, so a bump can leave the JSON unchanged
  **Location**: Shared Module API
- 🟡 **Architecture / Code Quality**: The shared model stores lane facts several times, and only the generator enforces the invariants
  **Location**: Shared Module API; Phase 5
- 🟡 **Code Quality / Test Coverage / Correctness**: Four refusal fixture cases cannot be produced through the real read path
  **Location**: Phase 8 "One case per refusal"
- 🟡 **Correctness / Test Coverage**: The identities-not-reported refusal covers only one of several not-reported lane shapes
  **Location**: Phase 5 refusals
- 🟡 **Correctness**: "Baseline count equals the runner's count, per lane" contradicts D4's union over legs
  **Location**: D4; Phase 5
- 🟡 **Correctness**: The task-level golden names `job:Check cli`, which neither saved copy holds
  **Location**: Phase 2
- 🟡 **Correctness / Test Coverage**: Not-run reasons can state false facts. Three reasons are untested, and `AWAITED_APPROVAL` is unreachable under D14
  **Location**: D13; Phase 4
- 🟡 **Correctness**: `test-e2e`'s `runs-on` cannot be read, which contradicts the Phase 4 manual check
  **Location**: Phase 4
- 🟡 **Correctness**: `shlex` treats newlines as whitespace, so splitting at newlines loses command keys
  **Location**: D12
- 🟡 **Architecture / Code Quality**: The OS-of-labels rule and the matrix instance expansion are private in modules the plan forbids changing
  **Location**: What We're NOT Doing; D13
- 🟡 **Architecture**: The git-only ancestry adapter breaks in non-colocated jj workspaces, and `checked_run` drops exit codes
  **Location**: Phase 3
- 🟡 **Code Quality**: `RunAttempt` clashes with `api_resources.RunAttempt`
  **Location**: Shared Module API
- 🟡 **Standards**: The generator's placement rests on a wrong analogy with `tasks/ci_experiment/`
  **Location**: Key Discoveries; Phase 3
- 🟡 **Standards**: `TestReference` lacks `__test__ = False`
  **Location**: Shared Module API
- 🟡 **Test Coverage**: The pull-request evidence check is tested in Phase 3, whose code cannot perform it
  **Location**: Phase 3; Phase 7
- 🟡 **Test Coverage**: `SavedRun` cannot save concurrency holder lookups
  **Location**: Phase 3
- 🟡 **Test Coverage**: Task-level criteria are checked against a golden the code generated itself
  **Location**: Phase 7; Phase 8

#### Minor

- 🔵 Collection ordering is unspecified for several tuples, and the `None` and `""` pass labels tie (compatibility, correctness)
- 🔵 `C*` escaping depends on Python's Unicode database version (correctness)
- 🔵 Encoding tests miss non-ASCII line breaks and malformed escapes (test-coverage)
- 🔵 `figure_text` has no direct pins (test-coverage)
- 🔵 The harness check is vacuously true when no harness job is listed (correctness)
- 🔵 `Pipeline.of` and `read_inventory` raise generic errors (compatibility, correctness)
- 🔵 `workflow_text` is a property (correctness)
- 🔵 `record_for` needs signatures, which `InventorySources` omits (code-quality)
- 🔵 Stratum sections must not render lane or critical-path spreads (correctness)
- 🔵 `golden_records()` misses some `_gather` branches (test-coverage)
- 🔵 No import-boundary test for the new package (standards, architecture)
- 🔵 `@unique` is missing; the version default is not tied to the constant (standards)
- 🔵 Snippet lines exceed 80 columns; the mise comment form differs (standards)
- 🔵 `format_version` vs `schema_version` (standards)
- 🔵 Nullable arm in `_Comparing`; undefined `PipelineFigures` and `InventoryIndex`; flag argument `check`; anonymous tuples (code-quality)
- 🔵 Queue admission sits outside `set_figures` (architecture)
- 🔵 `--check` side-effect and permutation tests (test-coverage)

### Strengths

- ✅ The shared module lands first and alone. Every later phase adds code nothing calls yet.
- ✅ The D9 encoding is injective and strictly canonical, and it is pinned literally and by a subprocess argv round trip.
- ✅ The compare-ci golden is captured at task and record level before `comparison.py` changes.
- ✅ The versioned-document recipe from `record.py` is reused faithfully. Named errors follow the `CiTimingRefusedError` convention.
- ✅ Ancestry goes through a port, with real git repositories in tests.
- ✅ Regeneration goes through `fetch_run_copy` and `record_for(..., offline=True)` from a read-only root.

### Recommended Changes

1. Attribute steps through `TaskRecord.step` and key a `mise run`-only step that recorded no task (addresses: aggregate tasks).
2. Move `is_test_task`, step attribution and `check_keys_of(job)` into the shared module (addresses: check-key derivation).
3. Version the JSON and the index separately. Tie the JSON's `Literal` to its constant with a test (addresses: format version findings).
4. Store each lane's count and source once. Enforce the invariants in a model validator in the shared module (addresses: invariants, unreachable refusals).
5. Limit Phase 8 refusal cases to shapes a copy can produce, and define a refusal for every not-reported lane shape (addresses: refusals, D4).
6. Fix the golden figure, D13's reasons and basis, OS resolution laziness and `shlex` newline handling.
7. Add `JjAncestry` chosen by `repository_kind`. Expose `operating_system_of` and the job instances additively. Rename `RunAttempt`. Add `__test__ = False` and `@unique`. Move the generator under `tasks/shared/`.

## Per-Lens Results

### Architecture

**Summary**: The layering is mostly sound. There are four structural problems: key derivation sits outside the shared module, the ancestry adapter is git-only, one version covers both files, and the invariants are enforced only by the generator.

**Findings**: majors on key derivation, the jj adapter, the version coupling, the invariants and private helpers. Minors on the `RunAttempt` clash, private escaping, the import boundary, the not-reported refusal and queue admission. One suggestion on a structurally offline transport.

### Code Quality

**Summary**: The plan is well layered. Its risks are the `RunAttempt` name clash, duplicated facts in the document, private record-building rules, and unreachable refusal cases.

**Findings**: majors as above. Minors on `TestReference` collection, the version, the nullable arm, `checks.py` scope, undefined types, the flag argument, and the signatures input. A suggestion on `FixtureRun` reuse.

### Test Coverage

**Summary**: TDD is strong at unit level. There is one critical (aggregate tasks), and there are gaps in reachable refusals, not-reported shapes, the evidence-check phase, concurrency lookups, tautological expectations and NotRun reasons.

### Correctness

**Summary**: The encoding is sound. There is one critical (aggregates). Majors cover the unreachable refusals, not-reported shapes, D4 runner count, the golden figure, D13 reasons, `test-e2e` runs-on and `shlex` newlines.

### Standards

**Summary**: The plan mostly follows conventions. Majors cover generator placement and `TestReference` collection. Minors cover `schema_version`, the version default, `@unique`, line width, the import fence and the docs slice.

### Compatibility

**Summary**: The contract is mostly coherent. Majors cover key derivation, the double-written version and the index/JSON version coupling. Minors cover ordering, the per-pipeline not-run marker, `TestReference` and generic exceptions.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues

- 🔴 **Correctness / Test Coverage**: Aggregate tasks never appear in `tasks` — Resolved (attribution through `TaskRecord.step`)
- 🟡 **Architecture / Compatibility**: Check-key derivation outside the shared module — Resolved for jobs that ran; never-run steps still keyed in the generator (raised again below)
- 🟡 **Architecture / Compatibility**: One version for both files — Resolved (D22 per-file versions)
- 🟡 **Compatibility**: Version written twice — Resolved (`get_args` pin)
- 🟡 **Architecture / Code Quality**: Duplicated lane facts, invariants only in the generator — Partially resolved (`BaselineLane`, validator; gaps raised below)
- 🟡 **Code Quality / Test Coverage / Correctness**: Unreachable refusal fixture cases — Resolved
- 🟡 **Correctness / Test Coverage**: Not-reported lane shapes — Partially resolved (D23 too broad, raised below)
- 🟡 **Correctness**: D4 runner count — Resolved
- 🟡 **Correctness**: Golden figure `job:Check cli` — Resolved (`job:CI passed`, Verdict-line guard)
- 🟡 **Correctness / Test Coverage**: NotRun reasons — Partially resolved (precedence still wrong, raised below)
- 🟡 **Correctness**: `test-e2e` runs-on — Resolved (lazy `os_of`)
- 🟡 **Correctness**: shlex newlines — Resolved
- 🟡 **Architecture / Code Quality**: Private record-building rules — Resolved (`operating_system_of`, `job_instances`)
- 🟡 **Architecture**: git-only ancestry — Resolved (`JjAncestry`)
- 🟡 **Code Quality**: `RunAttempt` clash — Resolved (`AttemptId`)
- 🟡 **Standards**: Placement — Resolved (`tasks/shared/baseline_inventory/`)
- 🟡 **Standards**: `TestReference` collection — Resolved
- 🟡 **Test Coverage**: Evidence check phase, holder lookups, self-generated golden — Resolved / Resolved / Partially resolved
- 🔵 Most minors resolved: ordering, ucd_3_2_0, encoding tests, `figure_text` pins, harness vacuity, `workflow_text`, signatures, stratum figures, golden branches, import fence, `@unique`, mise comment

### New Issues Introduced

- 🟡 **Correctness**: D23 refused every real run, because skipped jobs have `JOB_DID_NOT_RUN` lanes
- 🟡 **Code Quality / Correctness / Compatibility**: `check_keys_of` raised for skipped jobs (empty labels), and was undefined for not-reported `tasks`
- 🟡 **Correctness**: CONDITION_NOT_MET chosen whenever an `if:` exists
- 🟡 **Correctness**: shlex without `whitespace_split` splits `test:unit` at `:`
- 🟡 **Correctness**: Ancestry adapters' exit-status contract wrong for `cat-file -e` and jj revsets
- 🟡 **Architecture**: Validator accepted references with no lane, and repeated lane and check keys
- 🟡 **Architecture**: Never-run step keys derived outside the shared module
- 🟡 **Standards**: `ancestry.py` mixed port and adapters, defeating the import fence
- 🟡 **Compatibility**: Digest table over fixture output forced schema bumps for content changes
- 🟡 **Test Coverage**: Per-run CPU and Rust-cache state undriven; fixture lacked a not-reported lane value with its contract bug
- 🔵 Minors: `NotRun` scheduled workflow and step, `lane_sources()` naming, dependency-task split, `choices.py` `@unique` and version tie, `_copy_source` writability, `MEASUREMENTS_RELATIVE`, 80-column snippets, left-out interleaving, matrix-leg spread wording, duplicate identities in a leg, `always()` and listed-name matching

### Assessment

All the new majors were fixed in the plan after this pass:
- D23 applies only to jobs that ran.
- `check_keys_of` returns `()` for jobs that did not run, and raises `JobTasksNotReportedError`.
- D13's precedence lists CANCELLED and NOT_LISTED first, then NEEDED (status functions excepted), CONDITION_NOT_MET only for skipped jobs, then SKIPPED. Jobs are matched by listed names.
- `shlex` uses `whitespace_split`.
- Git uses `rev-parse --verify --quiet`, and jj answers by stdout.
- The validator adds lane-key and check-key uniqueness, references-in-lanes and one-sided `NotRun`.
- `workflow_step_checks` is shared.
- `ancestry_adapters.py` is split off.
- The `[inventory]` digest is now over `model_json_schema()`.
- There is a `pipeline_jobs` test, and the fixture adds a `NO_RUNNER_SUMMARY` lane.
- The minors listed were applied.

Pass 3 will confirm.

## Re-Review (Pass 3) — 2026-12-21

**Verdict:** COMMENT

All six lenses were re-run. This is the final pass.

### Previously Identified Issues

- 🟡 **Correctness**: D23 refused every real run — Resolved (only jobs that ran)
- 🟡 **Code Quality / Correctness / Compatibility**: `check_keys_of` on skipped jobs and not-reported `tasks` — Resolved
- 🟡 **Correctness**: CONDITION_NOT_MET precedence — Resolved
- 🟡 **Correctness**: shlex splitting `test:unit` at `:` — Resolved (`whitespace_split`)
- 🟡 **Correctness**: Ancestry adapters' exit-status contract — Resolved
- 🟡 **Architecture**: Validator gaps — Resolved
- 🟡 **Architecture**: Never-run step keys outside the shared module — Resolved (`workflow_step_checks`)
- 🟡 **Standards**: Port and adapters in one module — Resolved (`ancestry_adapters.py`)
- 🟡 **Compatibility**: Digest over fixture output — Resolved (digest over `model_json_schema()`)
- 🟡 **Test Coverage**: Per-run CPU and cache state, not-reported fixture lane — Resolved

### New Issues Introduced

- 🟡 **Architecture / Compatibility**: The rule that turns a record into lane references and counts (D4 union across legs) lived only in the generator, though PP-1049 must apply it to later runs — fixed: shared `lane_references_of(record)` and `JobLanesNotReportedError`, which the generator builds on.
- 🟡 **Test Coverage**: Two validator invariants (reference leaf and identity match their test; every run named is in `runs`) had no breaking test — fixed: cases added.
- 🟡 **Correctness**: `RunAncestry.commit` was never tied to the run's `head_sha` — fixed by cutting the field; `confirm_ancestry` takes each run's commit from its record.
- 🟡 **Compatibility**: A JSON format bump could make the committed real inventory unreadable with nothing failing — fixed: the task test reads the committed inventory whenever it exists.
- 🔵 Fixed minors: `mise_run_invocations`, `MiseRunInvocations` and `is_test_task` made private (architecture, code-quality, compatibility); whitespace read from the frozen Unicode database, with a U+180E pin (compatibility, correctness); choices commits constrained to full SHAs (correctness); `ran_only_in` and `lane_sources_beyond_baseline()` follow `runs` order (code-quality, test-coverage); Key Discoveries' `NO_RUNNER_SUMMARY` wording and the per-run lane listing corrected (correctness).
- 🔵 Open minors, accepted: validator errors named for reading rather than for the invariant, and invariant errors lacking the source path (architecture, code-quality); `NotRun` reason-to-field pairing unchecked (code-quality); "check" used for subject, key and check (code-quality); no `step_ran` predicate (code-quality); `.text` rather than `__str__` on the text forms — kept, since the codebase's `__str__` forms are dataclasses, not pydantic models (standards); task tests outside `test_measure.py`, README `#####` heading and namespace intro list (standards); `CheckKey.parse` refusal cases, more D12 tokeniser rows, `Pipeline.of(PULL_REQUEST)` (test-coverage); schema digest does not cover validator invariants (compatibility); step-command keys change with cosmetic edits (architecture); no fence against `ci_timing` importing the generator (architecture); no `NotRun` reason for a not-run job listed with another conclusion, left-out macOS jobs with unreported CPU count, two attempts of one run in the set, task arguments read as names (correctness).

### Assessment

No critical or major finding remains. The plan is ready for implementation; the open minors can be taken during implementation or left.
