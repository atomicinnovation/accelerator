---
type: "pr-review"
id: "326-review-1"
title: "[PP-1051] Build the shared baseline inventory model and its offline generator"
date: "2026-12-22T09:53:49+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:326"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "usability", "documentation"]
review_number: 1
pr_number: 326
tags: []
last_updated: "2026-12-22T09:53:49+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #326 - [PP-1051] Build the shared baseline inventory model and its offline generator

**Verdict:** COMMENT

This is a well-layered, carefully tested change. The persisted contract, the pure assembly core and the thin I/O shell are cleanly separated, invariants are named and enforced on both write and read, and the refactor of `comparison.py` is pinned by a golden taken beforehand. Nothing blocks merging. The findings fall into three areas: modelling the shared contract more precisely before format 1 is released, giving operators remedies they can follow, and closing a few narrow test gaps in the guards the PR advertises.

### Cross-Cutting Themes

- **Tighten the shared contract before format 1 ships** (flagged by: Code Quality, Architecture, Standards, Correctness). `NotRun`'s two nullable venue fields, the hand-parsed `AttemptId` string, figure kinds read from display strings, the duplicated `SetLeftOut`/`LeftOut`, and an inventory that accepts one test split across entries all leave rules implicit in a model PP-1049 will read. These are cheapest to fix while format 1 is unreleased.
- **Remedies an operator can act on** (flagged by: Usability, Documentation, Standards). The missing-copy advice for the default root, the `--check` advice that drops the paths it ran with, the missing-choices message, and the undocumented fixture refresh and digest policy all point the operator at the wrong next step.
- **The format digest guards data, not format** (flagged by: Usability, Documentation). The index digest hashes the expected fixture, so any data refresh trips it. The README does not say whether to re-pin or to bump.
- **One parse, one owner** (flagged by: Architecture, Code Quality, Standards). The workflow YAML is parsed twice and zipped by position, wall-time selection is made in two places, and private constants are copied between modules.

### Tradeoff Analysis

- **Architecture vs Usability**: `measure:baseline-inventory` reads copies strictly offline and read-only, which is the right structural choice, but the shared `CopySource.writable` flag couples that to the wording of the remedy. Keep the offline read, and decouple the remedy from writability.

### Strengths

- ✅ Clean functional core / imperative shell split: `assemble()` is a pure function of choices, records, workflow texts and digests, while I/O stays in `regeneration`, `wiring` and the invoke task.
- ✅ VCS access sits behind a `CommitAncestry` protocol with `wiring` as the single composition root, and `test_imports.py` enforces the boundary. The jj and git adapters are tested against real repositories.
- ✅ Writer and reader share one model whose invariants run in a `model_validator`. Each invariant is a small named rule, and every refusal is a named `CiTimingRefusedError` subclass that ends with a concrete remedy.
- ✅ The text forms of `TestReference` and `CheckKey` are canonical and round-trip exactly. Unicode tables are frozen, and tests cover tabs, newlines, NBSP, U+2028, zero-width characters and every non-canonical escape.
- ✅ The compare-ci golden was committed before the `comparison.py` refactor, so single-set figures reuse the comparison engine instead of forking it. `test_set_figures` pins the equality with the baseline arm.
- ✅ Every inventory invariant is tested twice, through construction and through `parse_inventory(inventory_text(...))`. The byte-for-byte regeneration test and the `--check` tests cover the operator surface.
- ✅ The new task follows the `measure:*` conventions (`counted_refusals`, fenced out of `check`/`default`/workflows, guarded by `test_mise.py`/`test_workflows.py`), and production code is almost free of comments.

### General Findings

- 🔵 **Code Quality**: Private domain constants are copied between modules: `_OS_ORDER`, `_STEP_DID_NOT_RUN`, `_SUCCEEDED` and the "{leaf} on {os}" lane wording each appear in two or three places. Give each one public home.
- 🔵 **Standards**: `CommitSha` constrains commits in the choices format, but the shared model types `baseline_commit` and `InventoryRun.commit` as plain `str`. Move `CommitSha` next to `AttemptId` and use it in both.
- 🔵 **Documentation**: The new compare-ci golden has no documented purpose or refresh procedure for when an output change is intended.
- 🔵 **Architecture**: The committed inventory depends on all of `ci_timing` record-building, with only a manual `--check` as the drift guard. Consider a cheap tripwire, such as recording the record format version in the index.
- 🔵 **Test Coverage**: `jobs_not_run`, `regeneration` and the ~870-line `index_document` have no test module of their own. They are covered indirectly, but a focused test of `_ListedRun.not_run`'s reason precedence would make failures quicker to diagnose.
- 🔵 **Usability**: The task description and help text lead with the ticket ID "PP-1014" rather than saying what the inventory is.

### Additional Findings

- 🔵 `tasks/shared/ci_timing/baseline_inventory.py:693` — Only the over-count direction of the lane-count invariant is tested (Test Coverage)
- 🔵 `tasks/shared/baseline_inventory/index_document.py:69` — The line-break arm of `_cell` escaping is never exercised by a fixture (Test Coverage)
- 🔵 `tests/unit/tasks/shared/baseline_inventory/test_assembly.py:184` — `_shown` re-implements the production `_cell` escaping rule (Test Coverage)
- 🔵 `tasks/shared/baseline_inventory/regeneration.py:65` — No task-level test that a missing saved copy is refused with zero API requests (Test Coverage)
- 🔵 `tasks/measure.py:4238` — Default output directory and the ancestry checkout root are not pinned by a test (Test Coverage)
- 🔵 `tasks/shared/baseline_inventory/figures.py:187` — Critical-path spreads are built from every run, without the 3-CPU stratum filter compare-ci applies (Correctness)
- 🔵 `tasks/shared/baseline_inventory/regeneration.py:55` — Offline-only generator still takes a network `ApiTransport`, so offline-ness rests on `offline=True` (Architecture)
- 🔵 `tasks/shared/ci_timing/baseline_inventory.py:751` — A future-version inventory is refused with 'regenerate' advice rather than a version mismatch (Architecture)
- 🔵 `tasks/shared/baseline_inventory/tests_and_lanes.py:336` — Lane vouching is enforced as a side effect of recomputing the same values (Code Quality)
- 🔵 `tasks/shared/baseline_inventory/figures.py:177` — Which wall time a critical path reports is decided in two places (`figures._wall`, `index_document._wall`) (Code Quality)
- 🔵 `tasks/shared/ci_timing/comparison.py:150` — `SetLeftOut` duplicates `LeftOut`'s fields, joined via `**model_dump()` (Code Quality, Architecture)
- 🔵 `tasks/shared/ci_timing/baseline_inventory.py:296` — The shared contract module also holds a shell tokeniser and a text codec (Code Quality, Architecture)
- 🔵 `tasks/shared/baseline_inventory/choices.py:206` — A missing choices file is reported as 'correct the recorded choices' (Usability)
- 🔵 `tasks/shared/baseline_inventory/choices.py:194` — Only the first schema error of the choices file is reported (Usability)
- 🔵 `tasks/README.md:1252` — Fixture refresh is a two-step ordered procedure, but neither command is given (Usability)
- 🔵 `tasks/README.md:1238` — The hand-written recorded choices file has no documented field meanings or pointer to the fixture example (Documentation)
- 🔵 `tasks/README.md:1260` — Re-check obligation is assigned to a work item (PP-1029) rather than a role (Documentation)
- 🔵 `tasks/shared/ci_timing/baseline_inventory.py:132` — Text-form errors name an internal function (`escaped_field`) instead of stating the escaping rule (Documentation)
- 🔵 `tasks/shared/baseline_inventory/copy_digest.py:4` — `record.json` redefined instead of reusing `ci_timing.record.RECORD_NAME` (Standards)
- 🔵 `tasks/shared/baseline_inventory/index_document.py:89` — 'Attempt order' names two different orderings (numeric here, start-time in `derived_runs`) (Standards)
- 🔵 `mise.toml:526` — Check mode is a `--check` flag rather than a paired `:check` task as elsewhere (Standards)
- 🔵 `tasks/shared/ci_timing/baseline_inventory.py:45` — Model module and generator package share the name `baseline_inventory` (Standards, Architecture)

---
*Review generated by /accelerator:review-pr*

Posted: https://github.com/atomicinnovation/accelerator/pull/326#pullrequestreview-6457339059

Findings dropped on verification:

- Code Quality, `tasks/shared/baseline_inventory/jobs_not_run.py:144`: "A missed step lookup surfaces as an opaque RuntimeError". Dropped because it cannot happen. A step only has a `Reported` command when `Workflow.steps_mapped` matched it by `display_name` in the same workflow (GitHub-supplied and unmatched steps get `NotReported`), so `next(...)` always finds the step.

## Inline Comments

### `tasks/measure.py:4182-4194` — Missing-copy remedy for the default root says 'preserve the copy again' instead of 'fetch it'
**Severity**: major | **Confidence**: high | **Lens**: Usability, Standards

🟡 **Usability, Standards**

`_inventory_sources` always builds `CopySource(..., writable=False)`, even for the default `.accelerator-measure/ci/` root that `measure:ci-run` fills. `CopySource.remedy` picks its advice from `writable`. So when a run named in the choices has no saved copy, the operator is told `preserve the copy under …/.accelerator-measure/ci again`. The sibling tasks say `run measure:ci-run without --offline to fetch it` for the same situation.

The helper also departs from the siblings' argument handling. `_copy_source` and `_signatures` test `is None` and own the default-root logic. This tests truthiness (`if copies`, `if choices`) and rebuilds `REPO_ROOT / CI_COPIES_ROOT` inline. The `--copies` help text is worded differently from the other `measure:*` tasks too.

**Impact**: When the real inventory is first recorded, the likeliest failure is a run that has not been fetched yet. The message assumes the copy once existed and gives no next step.

**Suggestion**: Keep the read offline, but choose the remedy by root rather than by writability. For example, let `CopySource` carry its remedy text, or add a `_read_only_copy_source(copies)` beside `_copy_source` that keeps the `ci-run` advice for the default root. Use `is None` checks, and share the `--copies` help wording the way `_SIGNATURES_HELP` is shared.

---

### `tasks/shared/baseline_inventory/tests_and_lanes.py:315` — No test refuses a lane whose count differs from the runner's when both are reported
**Severity**: major | **Confidence**: high | **Lens**: Test Coverage

🟡 **Test Coverage**

`_refuse_unvouched_leg` refuses when `count != runner_count or count != distinct`. Every test leg is built by `set_records.lane()`, which sets `count == runner_reported_run == len(names)`. The refusal tests cover a NotReported count or runner count, and repeated identities (the `count != distinct` arm). No test has two *reported* values that differ while `count == distinct`. The task-level "runner printed no summary" case makes the runner count NotReported, so it does not reach this arm either. Deleting `count != runner_count or` would leave the suite green.

**Impact**: The PR lists "a count that differs from … the runner's count" as a guarded invariant. This clause is what would catch a runner summary that miscounts, such as one counting a rerun twice.

**Suggestion**: Add a case to `TestLanesARecordCannotVouchFor`. For example, `lane(UNIT, "a", "b").model_copy(update={"runner_reported_run": Reported(value=3)})` should raise `LaneCountMismatchError` matching `counts 2 tests, its runner 3`.

---

### `tasks/shared/ci_timing/baseline_inventory.py:509-516` — NotRun stores its venue as two nullable fields checked at run time, though Venue exists
**Severity**: major | **Confidence**: high | **Lens**: Code Quality

🟡 **Code Quality**

`NotRun` records where a check did not run as `pipeline: Pipeline | None` plus `scheduled_workflow: str | None`. The rule "exactly one of the two" is enforced only at run time, in `_refuse_malformed_checks`. The generator already models the concept as `Venue` (`jobs_not_run.py`), but that type stops at the edge of the shared model. Readers have to work around the two fields: `index_document._not_run_text` uses `not_run.pipeline or not_run.scheduled_workflow`, and `checks._not_run_order` puts a `None` pipeline last.

**Impact**: This is the contract PP-1049 reads. Every reader must know the hidden either/or rule, and changing the shape after format 1 is released needs a version bump.

**Suggestion**: Before format 1 ships, make the venue a discriminated union in the model, as `CheckSubject` already is. For example, `PipelineVenue | ScheduledWorkflowVenue` with `Field(discriminator="kind")`, built from the generator's `Venue`. The run-time check then goes away.

---

### `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py:308-311` — The index 'format' digest pins the fixture's content, so a data-only refresh looks like a format change
**Severity**: major | **Confidence**: high | **Lens**: Usability, Documentation

🟡 **Usability, Documentation**

`test_the_index_format_is_the_expected_indexs_digest` pins `[index]` to the SHA-256 of the committed `expected/PP-1014-baseline-inventory.md` bytes. That is the rendered fixture, not the format. Any fixture refresh that changes the expected index fails this test with no format change at all: new copies, edited choices, a new copy digest. This PR has already had to re-pin format 1 in place for that reason (D64). `tasks/README.md` says only that "a change to the index alone bumps `INDEX_FORMAT_VERSION`. Each bump adds its entry to `format-digests.toml`". It does not say what each digest hashes, how to recompute it, or that a data-only change is re-pinned rather than bumped.

**Impact**: The next maintainer who follows the documented refresh steps hits a bare assertion failure. They are pushed either into a needless version bump or into a quiet re-pin that undermines the guard.

**Suggestion**: Better, derive the index digest from something that depends only on the format, such as a minimal canonical inventory rendered by `index_document`. At minimum, give the assertion a message that prints the new digest and states the re-pin-vs-bump policy, and document both digests' inputs in the README's "Baseline inventory" section.

---

### `tasks/shared/baseline_inventory/workflow_jobs.py:108-115` — Workflow parsed twice and the two parses zipped by position
**Severity**: minor | **Confidence**: high | **Lens**: Architecture, Code Quality

🔵 **Architecture, Code Quality**

`workflow_jobs` loads the text with `yaml.safe_load` and with `Workflow.parse`, then pairs raw jobs and steps with the parsed `WorkflowJob`/`WorkflowStep` by position (`zip(..., strict=True)`). The aim is to reach `if`, `runs-on` and `environment`. `WorkflowJobSpec` repeats much of `WorkflowJob` (key, listed names, needs, steps, instances). `Workflow.parse` preserves order today, so this works. But it relies on an unstated invariant of `ci_timing.workflow`. `strict=True` catches a length mismatch but not a reorder, which would silently pair a condition or runner with the wrong job or step.

**Suggestion**: Expose `condition`, `runs_on` and `environment` on `WorkflowJob`/`WorkflowStep`, as this PR already did for `command` and `job_instances`, and build the specs from that one parse. Failing that, match by job `key` rather than by position.

---

### `tasks/shared/baseline_inventory/figures.py:110-127` — Stratum figures are selected by parsing their display strings
**Severity**: minor | **Confidence**: high | **Lens**: Architecture

🔵 **Architecture**

`_is_stratum_figure` decides which figures belong in a stratum section by splitting `str(figure)` on `:` and checking the prefix against `_STRATUM_FIGURE_KINDS`. The spreads hold typed `Figure` values (`JobFigure`, `TaskFigure`, `CratesFigure`, …). The left-out entries go through the same filter on `SetLeftOut.figure`, which is already flattened to `str | None`, so `str(None)` gets compared against the kinds.

**Impact**: The committed index now depends on the `__str__` spelling in `ci_timing/figures.py`, which is a display concern. Renaming a prefix, or adding a figure kind, would silently change which figures appear in the inventory, and no type error would catch it.

**Suggestion**: Filter the spreads by type, e.g. `isinstance(figure, JobFigure | TaskFigure | CratesFigure)`. Consider keeping `SetLeftOut.figure` typed internally and stringifying only at the `LeftOut` persistence boundary.

---

### `tasks/shared/ci_timing/baseline_inventory.py:701-706` — The model accepts one test split across several BaselineTest entries
**Severity**: minor | **Confidence**: medium | **Lens**: Correctness

🔵 **Correctness**

`_refuse_references_that_do_not_sum` checks each `BaselineTest` separately: its references must match its leaf and test, and its `oses` must match its references. Nothing refuses two entries with the same `(leaf, test)`, for example one holding the ubuntu reference and another the macOS one. `_refuse_duplicate_references` checks references, not tests, so such an inventory passes every invariant.

**Impact**: A reader answering "which platforms does this test run on" from `BaselineTest.oses` gets part of the answer. `read_inventory` is meant to refuse exactly this kind of hand-edited or corrupted file, and PP-1049 relies on it.

**Suggestion**: Add `_repeated((test.leaf, test.test) for test in inventory.tests)` beside `_refuse_repeated_lanes`, and refuse with `_does_not_sum`.

---

### `tasks/shared/baseline_inventory/choices.py:152-158` — A run repeated within the recorded choices is not refused up front
**Severity**: minor | **Confidence**: high | **Lens**: Correctness

🔵 **Correctness**

`RecordedChoices` refuses a run that is in both `the_set` and `runs_left_out`. It does not refuse a run listed twice in `the_set` (a tuple), twice in `runs_left_out`, or a `runtime_pin_guard_run` that is also left out. A run repeated in `the_set` is refused only much later, by `set_figures` → `_refuse_repeated_runs`, whose message says "name each run attempt once, in one arm". There are no arms here. A repeated left-out run is never refused, and it shows up twice in the index.

**Suggestion**: Extend the validator with a duplicate check over `(*the_set, *(e.run for e in runs_left_out), runtime_pin_guard_run)`, raising `IncompleteRecordedChoicesError` that names the repeated run.

---

### `tasks/shared/baseline_inventory/regeneration.py:126-131` — The --check remedy drops the --copies/--choices/--output the check ran with
**Severity**: minor | **Confidence**: high | **Lens**: Usability, Documentation

🔵 **Usability, Documentation**

`StaleBaselineInventoryError` always says `run mise run measure:baseline-inventory without --check and commit both files`. The README's fixture refresh runs the task with all three paths pointed at `tests/unit/tasks/fixtures/baseline-inventory/`. Followed literally after a fixture check fails, the remedy runs against the default choices (which do not exist yet) and writes to `meta/measurements/` instead of the stale file's directory. Separately, the model's `_REGENERATE` advice ("regenerate the inventory from its saved copies and recorded choices") does not name the task.

**Suggestion**: Pass the effective sources and output directory in, so the message shows the exact command to rerun. Have `_REGENERATE` name `mise run measure:baseline-inventory`.

---

### `tasks/shared/ci_timing/baseline_inventory.py:48-58` — AttemptId is a formatted string that is split by hand in several places
**Severity**: minor | **Confidence**: high | **Lens**: Architecture, Code Quality, Standards

🔵 **Architecture, Code Quality, Standards**

`AttemptId` is a pattern-constrained `str` (`"<run>/<attempt>"`), although `ci_timing` already models this identity as `RunReference`/`RunAddress`. The model offers `attempt_id`/`attempt_id_of` to build the string but nothing to read it back. So `regeneration._address` and `index_document._attempt_order` each do `run.split("/")` themselves, and `comparison._reference` builds the same text separately.

**Impact**: The run-attempt identity has no single owner in the contract PP-1049 reads. Sorting the raw strings would be wrong (`"100/1" < "99/1"`), so every caller that orders attempts must remember to parse first.

**Suggestion**: Keep the string as the JSON form, but add the inverse beside `attempt_id`, e.g. `run_and_attempt(attempt) -> tuple[int, int]` or `RunReference.parse`. Route `_address`, `_attempt_order` and `comparison._reference` through it.

## Per-Lens Results

The raw output from each lens reviewer is preserved below. Findings marked dropped above were excluded from the posted review.

### Architecture

**Summary**: The PR is cleanly layered: the persisted contract is in `ci_timing/baseline_inventory.py`, the generator is a functional core behind a thin imperative shell, and VCS access sits behind a `CommitAncestry` protocol whose boundary a test enforces. The concerns are seams, not broken boundaries.

**Comments**:
- minor/high `tasks/shared/baseline_inventory/workflow_jobs.py:108-115`: a second workflow model built by re-parsing the YAML and zipping by position (posted)
- minor/high `tasks/shared/baseline_inventory/figures.py:110-127`: stratum figures selected by parsing display strings (posted)
- suggestion/medium `tasks/shared/ci_timing/comparison.py:150-155`: `SetLeftOut` duplicates `LeftOut` (deferred)
- minor/high `tasks/shared/ci_timing/baseline_inventory.py:48-58`: `AttemptId` re-parsed in several places (posted, merged)
- minor/high `tasks/shared/baseline_inventory/regeneration.py:55-75`: the offline-only generator still takes an `ApiTransport` (deferred)
- suggestion/medium `tasks/shared/ci_timing/baseline_inventory.py:296-362`: the contract module also holds command parsing and record derivation (deferred)
- suggestion/medium `tasks/shared/ci_timing/baseline_inventory.py:751-760`: a future-version inventory gets "regenerate" advice (deferred)

**General Findings**: the generator package and the model module share the name `baseline_inventory`; the committed inventory has only a manual drift check against `ci_timing` changes.

### Code Quality

**Summary**: Mostly small pure functions over frozen dataclasses, with careful named refusals and injected ports. The risks are in the shared contract (`NotRun`'s venue, `AttemptId`) and in duplicated domain logic.

**Comments**:
- major/high `tasks/shared/ci_timing/baseline_inventory.py:509-516`: `NotRun` venue held in two nullable fields (posted)
- minor/high `tasks/shared/baseline_inventory/tests_and_lanes.py:336-359`: vouching enforced as a side effect of recomputation (deferred)
- minor/medium `tasks/shared/baseline_inventory/workflow_jobs.py:88-115`: the workflow is parsed twice and zipped (posted, merged)
- minor/high `tasks/shared/baseline_inventory/index_document.py:89-91`: `AttemptId` split by hand (posted, merged)
- minor/high `tasks/shared/baseline_inventory/figures.py:177-184`: the wall-time choice is made in two places (deferred)
- minor/medium `tasks/shared/baseline_inventory/jobs_not_run.py:144-158`: opaque `RuntimeError` on a missed step lookup (DROPPED: unreachable, see above)
- suggestion/medium `tasks/shared/ci_timing/baseline_inventory.py:296-362`: mixed concerns in the contract module (deferred, merged)
- suggestion/medium `tasks/shared/ci_timing/comparison.py:150-155`: `SetLeftOut`/`LeftOut` duplication (deferred, merged)

**General Findings**: private domain constants are copied between modules.

### Test Coverage

**Summary**: Unusually strong testing: parametrised round-trips, every invariant refused both through construction and through parse, byte-for-byte goldens, and history adapters tested against real repositories. A few narrow branches survive mutation.

**Comments**:
- major/high `tasks/shared/baseline_inventory/tests_and_lanes.py:315`: no test for a reported count that differs from the runner's (posted; verified, the existing task test makes the runner count NotReported)
- minor/high `tasks/shared/ci_timing/baseline_inventory.py:693`: only the over-count direction is tested (deferred)
- minor/high `tasks/shared/baseline_inventory/index_document.py:69`: the line-break escaping arm is unexercised (deferred)
- minor/high `tests/unit/tasks/shared/baseline_inventory/test_assembly.py:184-187`: `_shown` re-implements `_cell` (deferred)
- minor/high `tasks/shared/baseline_inventory/regeneration.py:65-75`: no task-level test that a missing copy is refused (deferred)
- minor/medium `tasks/measure.py:4238-4242`: the default output dir and the ancestry root are not pinned (deferred)

**General Findings**: `jobs_not_run`, `regeneration` and `index_document` have no test module of their own.

### Correctness

**Summary**: Holds up well. The text forms are canonical, the invariant errors pass through pydantic unwrapped, and precedence and ordering are deterministic. Three low-to-medium issues remain.

**Comments**:
- minor/medium `tasks/shared/baseline_inventory/figures.py:187-223`: critical-path spreads ignore the 3-CPU stratum (deferred)
- minor/medium `tasks/shared/ci_timing/baseline_inventory.py:701-706`: one test may be split across entries (posted)
- minor/high `tasks/shared/baseline_inventory/choices.py:152-158`: a repeated run in the choices is not refused up front (posted)

### Standards

**Summary**: Largely follows the build-system's conventions, with a handful of small local inconsistencies.

**Comments**:
- minor/high `tasks/shared/baseline_inventory/copy_digest.py:4`: `RECORD_NAME` is redefined (deferred)
- minor/high `tasks/shared/baseline_inventory/index_document.py:89-91`: "attempt order" names two orderings (deferred)
- minor/medium `tasks/shared/baseline_inventory/regeneration.py:50-52`: `AttemptId` split by hand (posted, merged)
- minor/medium `tasks/measure.py:4182-4194`: `_inventory_sources` departs from the sibling helpers (posted, merged with usability)
- suggestion/low `mise.toml:526-529`: a `--check` flag instead of a paired `:check` task (deferred)
- suggestion/medium `tasks/shared/ci_timing/baseline_inventory.py:45-46`: the model module and the package share a name (deferred)

**General Findings**: `CommitSha` is applied in choices but not in the shared model.

### Usability

**Summary**: The operator surface is mostly well made (defaults, help, `API requests: 0`, an offline `--check`). The friction shows when following a given remedy.

**Comments**:
- major/high `tasks/measure.py:4186-4188`: the missing-copy remedy says "preserve the copy again" (posted, merged)
- minor/high `tasks/shared/baseline_inventory/regeneration.py:126-131`: the stale-file remedy drops flags (posted, merged)
- minor/high `tasks/shared/baseline_inventory/choices.py:206-213`: a missing choices file is reported as "correct" (deferred)
- suggestion/medium `tasks/shared/baseline_inventory/choices.py:194-203`: only the first schema error is reported (deferred)
- minor/high `tasks/README.md:1252-1258`: the fixture refresh commands are not given (deferred)
- minor/medium `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py:308-311`: the index digest pins content (posted, merged)

**General Findings**: the ticket ID leads the task description.

### Documentation

**Summary**: The new README section is accurate against the code. The gaps are in maintainer and operator workflows: the digest policy, the choices fields, and remedies that point at the defaults.

**Comments**:
- major/high `tasks/README.md:1255-1258`: the refresh steps omit the index digest re-pin (posted, merged onto the test file)
- minor/medium `tasks/README.md:1238-1241`: the choices fields are undocumented (deferred)
- minor/high `tasks/shared/baseline_inventory/regeneration.py:126-131`: the stale remedy drops flags (posted, merged)
- minor/medium `tasks/shared/ci_timing/baseline_inventory.py:132-135`: the text-form errors name an internal function (deferred)
- minor/medium `tasks/README.md:1260-1263`: the re-check is assigned to a work item (deferred)

**General Findings**: the compare-ci golden has no documented refresh procedure.

---
*Review generated by /accelerator:review-pr*
