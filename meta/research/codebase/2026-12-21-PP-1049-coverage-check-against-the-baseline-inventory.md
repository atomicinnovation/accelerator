---
type: "codebase-research"
id: "2026-12-21-PP-1049-coverage-check-against-the-baseline-inventory"
title: "What the coverage check against the baseline inventory can build on"
date: "2026-12-21T09:35:49+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1049"
parent: "work-item:PP-1049"
relates_to: ["codebase-research:2026-12-20-PP-1020-ci-timing-tool", "codebase-research:2026-12-20-PP-1015-ci-experiment-harness-and-ledger", "codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
topic: "What the coverage check against the baseline inventory can build on"
tags: ["research", "codebase", "build-system", "ci", "measurement", "ci-timing", "experiment-ledger", "vcs-history"]
revision: "84d469fcac86a01af7dc2cde5f1ab124c92b74a5"
repository: "accelerator"
last_updated: "2026-12-21T09:35:49+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What the coverage check against the baseline inventory can build on

**Date**: 2026-12-21 09:35 UTC
**Author**: Toby Clemson
**Git Commit**: 84d469fcac86a01af7dc2cde5f1ab124c92b74a5
**Branch**: none (jj workspace `pp-1049`: current `main` plus the work-item commits of PP-1027 and PP-1049)
**Repository**: accelerator

## Research Question

For `meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`, this
document answers:

- How the CI timing tool's record exposes:
  - lanes and test identities;
  - per-OS lane counts;
  - job steps and mise tasks;
  - qualification;
  - each run's commit and event.
- How `measure:` tasks are registered, kept out of `check`, `default` and every
  workflow, and documented.
- How the experiment ledger and its template test work, and what a
  machine-readable "Gate change" template needs.
- How a commit's first-parent diff could be read for the CI-change rule, and
  how commit ancestry could be tested.
- What PP-1027's planned inventory JSON will provide.
- Which existing fixtures and doubles to build on.

## Summary

Almost everything the coverage check needs already exists. It needs three new
things:

- a reader for PP-1027's inventory, which does not exist yet;
- a parser for the extended ledger fields;
- two git/jj queries that no helper answers yet: "is this commit held?" and
  "is A an ancestor of B?".

What already exists:

- **Records.** `record_for` (`tasks/shared/ci_timing/read_path.py:30-43`)
  rebuilds a `CiRunRecord` for one `<run-id>/<attempt>` from its saved copy. It
  fetches only what the copy lacks, and makes no request with `--offline`.
- **Record contents.** The record holds per job: `os`, `steps`
  (`command`), `tasks` (mise task names) and `lanes`. It holds per lane:
  `leaf`, `identities`, `count` and `runner_reported_run`. Every possibly-absent
  value is a `Reading` (`Reported` or `NotReported` with a reason sentence).
- **Run fields.** The run's `head_sha`, `event`, `workflow_path` and
  `qualification` are all there.
- **Wiring.** `counted_refusals()` in `tasks/measure.py` gives the
  `API requests: <n>` line and the refusal-to-exit-1 mapping for free.
- **History reading.**
  `tasks/shared/build_measurement/history.py` already reads "paths a commit
  changes against its first parent, merges included", for both git
  (`diff-tree --diff-merges=first-parent`) and jj
  (`diff --from first_parent(c)`).
- **Test repositories.** `tests/unit/tasks/shared/build_measurement/repositories.py`
  builds hermetic throwaway git and jj repositories, with merges whose first
  parent is known.

Decision-relevant gaps:

- **Branch.** The record keeps no branch. A `main` run is told apart by
  `event == "push"` plus `workflow_path == ".github/workflows/main.yml"`. That
  works because `main.yml` triggers `push` only on `main`.
- **Scheduled runs.** A run of a scheduled workflow is told apart only by its
  `workflow_path`. `runtime-pin-guard.yml` also accepts `workflow_dispatch`, so
  the plan must decide whether a dispatched run of it counts.
- **Multi-line identities.** Vitest identities can contain newlines, because
  titles that span several lines are joined with `\n`. A ledger format with
  "one reference per line", and `--removed <reference>=<commit>`, cannot carry
  such an identity verbatim. The reference form PP-1027 fixes has to handle it.
- **No set reader.** There is no shared "read a run set" function.
  `compare_ci` and `check_ci_accuracy` each loop over `record_for` inline.
- **No schedule fixture.** No saved-copy fixture has `event: schedule`. The
  doubles can synthesise one, through `FixtureRun(event="schedule")` or the
  in-memory `run_record`/`job_record` builders.

## Detailed Findings

### The record (`tasks/shared/ci_timing/record.py`)

**Readings.** A reading is either reported or not reported (`record.py:60-72`).

- Reported: `{"standing": "reported", "value": …}`.
- Not reported: `{"standing": "not reported", "reason": "<sentence>"}`.
- The reason comes from the `NotReportedReason` StrEnum (`record.py:21-57`). Its
  JSON value is a full English sentence, such as `"the job did not run"`.
- `None` is used only for "does not apply". This was decision 14 and D13 of
  the PP-1020 plan.

**Run.** `CiRunRecord` (`record.py:306-326`) holds:

- `schema_version: Literal[1]`;
- `repository`, `run_id`, `attempt`;
- `workflow_path`, `workflow_commit`, `workflow_commit_source`;
- `head_sha`;
- `event`, a `RunEvent` StrEnum of GitHub event names: `push`,
  `pull_request`, `schedule`, `workflow_dispatch` and so on;
- `created_at`, `attempt_started_at`;
- `conclusion`;
- `critical_path`, discriminated by `kind`: `pull request`, `main` or
  `workflow`;
- `qualification`;
- `jobs`.

Two things it does not hold:

- No head branch and no workflow name. `ApiAttempt` reads `head_branch`
  (`api_resources.py:47,69`), but `read_run` does not copy it into the record.
- `provisional` is a property (an awaiting-approval conclusion), not a field.

**Job.** `JobRecord` (`record.py:230-252`) holds:

- `name`, `job_id`;
- `os: Reading[OperatingSystem]`, one of `ubuntu`, `macos` or `macos-intel`;
- `runner_labels`, `cpu_count`;
- `conclusion: Reading[JobConclusion]`;
- `steps: tuple[StepRecord, ...]`, always present;
- `tasks: Reading[tuple[TaskRecord, ...]]`;
- `lanes: Reading[tuple[LaneRecord, ...]]`;
- `rust_cache`, `failure`.

It also has two properties:

- `completed`: the conclusion is reported as success or failure
  (`record.py:95-98, 250-252`).
- `ran` (`record.py:246-248`).

These give the item's "the job completed, whatever its conclusion" rule for
scheduled runs directly.

- **OS** (`reading.py:50-60`) comes from the API runner labels:
  - `ubuntu-*` gives ubuntu.
  - `macos-*-intel` gives macos-intel.
  - Any other `macos-*` gives macos.
  - Otherwise it is not reported, with the reason "no runner label names an
    operating system".
  - The labels are known even for a job that did not run.
- **Steps.** `StepRecord{name, command: Reading[str], execution_seconds}`
  (`record.py:152-155`).
  - `command` is the whole stripped `run:` script, which may span several lines,
    or the `uses:` string (`workflow.py:53-59`).
  - The GitHub-supplied steps ("Set up job", "Complete job", "Post …") are not
    reported, with `GITHUB_SUPPLIED_STEP`.
  - An API step with no matching workflow step is not reported, with
    `NO_WORKFLOW_STEP` (`workflow.py:62-72`).
  - So a check keyed by command can never be one of those steps.
- **Tasks.** `TaskRecord{name, step, finished_in_seconds, outcome, …}`
  (`record.py:164-170`).
  - `name` is the mise task. `step` is the name of the step whose log
    printed its transcript (`task_records.py:43-60`).
  - A task appears only if mise printed a transcript for it.
  - `outcome` is succeeded, failed, skipped or not-run.
  - `tasks` is not reported when the job did not run, has no log, or is
    carried over from an origin that cannot be resolved
    (`reading.py:172-191`).

**Lane.** `LaneRecord{leaf, identities: Reading[tuple[ExecutedTest, ...]],
count: Reading[int], runner_reported_run: Reading[int]}`, with
`ExecutedTest{pass_label: str | None, name: str}` (`record.py:173-182`).

- `lanes_of` (`lanes.py:217-224`) scans the whole job log, not each step.
- Only leaves in `LANE_RUNNERS` (`lanes.py:45-75`) become lanes.
- A leaf with no output attributed to it is omitted. In that case the lane is
  absent, not "not reported".

**How identities are formed** (`runner_reports.py`):

| Runner | Identity | Where |
|---|---|---|
| pytest | node ID | :63-92 |
| nextest | `"<binary> <test>"` | :95-114 |
| libtest | `"<binary source> <test>"` | :117-202 |
| TAP | subtest path joined by `" > "` | :205-271 |
| Playwright | `"[project] › file › titles"`, `(retry #n)` stripped | :274-313 |
| Vitest | `"file > titles"`; **a title spanning several lines is joined with newlines** | :316-369 |

- Visualiser: `pass_label` is `dev-frontend` or `embed-dist`
  (`lanes.py:148-175`). It is the only identity with a non-null
  `pass_label`.
- Single-check leaves (`test:integration:fixture-size`,
  `test:integration:measure`) have identity `name=<leaf>` and count 1
  (`lanes.py:192-198`).
- Retries collapse into one identity, and skipped tests are not named.

**Which count is chosen** (`_identified`, `lanes.py:112-145`):

- **Runner summary present.** `count` and `runner_reported_run` both equal the
  summary. If the number of names differs from it, `identities` become not
  reported, with `PER_TEST_LINES_NOT_RECOGNISED` or
  `REPORTER_NAMES_NO_PASSING_TESTS`. The count is kept. This is the case the
  item describes.
- **No summary, nothing failed.** `count` is the number of identities, and
  `runner_reported_run` is not reported (`NO_RUNNER_SUMMARY`).
- **No summary, a task failed.** `count` is not reported
  (`LANE_DID_NOT_FINISH`). Under the item's rules the lane is then "fallen in
  that run".

### Qualification (`tasks/shared/ci_timing/qualification.py`)

- `qualify` (`:90-96`) gives `qualifying = not reasons`.
- **Run reason.** A run that is not green gives `RED_RESULT`. A run awaiting
  approval gives `AWAITING_APPROVAL`.
- **Per-job reasons.**
  - A required job that did not complete gives `REQUIRED_JOB_DID_NOT_COMPLETE`,
    naming the job.
  - A `macos` job (not `macos-intel`) that ran off 3 CPUs, or with no reported
    CPU count, gives a CPU reason.
- **Required jobs.** These are the `needs` of the job named "CI passed"
  (`:19-35`). A workflow with no such gate gives the single reason
  `"no required-checks gate"`, so a scheduled run never qualifies. This
  matches the item's Technical Notes.
- **Event.** Qualification never looks at `event`. The event only chooses the
  critical-path kind (`job_graph.py:264-280`):
  - `pull_request` with a gate gives `pull request`;
  - `push` with a prerelease job gives `main`;
  - anything else, `schedule` included, gives `workflow`.
- PP-1050 is to change how a `main` run qualifies, judging its prerelease and
  the jobs that prerelease needs. The coverage check reads only the recorded
  `qualification.qualifying`.

### Telling pipelines and scheduled workflows apart

- `main.yml` triggers on `push` to `main` only, and on `pull_request`
  (opened, reopened, synchronize). So:
  - **pull-request pipeline**: `workflow_path == ".github/workflows/main.yml"`
    and `event == "pull_request"`;
  - **`main` pipeline**: the same path and `event == "push"`.
- `runtime-pin-guard.yml` triggers on `schedule` and on `workflow_dispatch`
  with a `maximum-new-issues` input. A run of a scheduled workflow is named by
  its file, through `workflow_path`. Whether a `workflow_dispatch` run of that
  file counts as a "run of the scheduled workflow" is not settled by the item.
- `head_sha` is the commit the item calls "the run's commit". For a
  pull-request run it is the branch head, not the merge commit the workflow was
  read at (`workflow_commit`, source "merge commit";
  `workflow_commit.py:33-55`).

### Reading a set of runs (`read_path.py`, `run_copy.py`, `run_reference.py`)

**Run references.**

- `RunReference.parse` (`run_reference.py:13-29`) accepts `<run-id>` or
  `<run-id>/<attempt>`.
- A bare `<run-id>` costs one more request to learn the latest attempt, or with
  `--offline` uses the latest saved attempt (`:57-86`).

**`record_for(repository, reference, transport, source, *, offline,
signatures)`** (`read_path.py:30-43`) runs three steps:

1. `resolve_attempt`.
2. `fetch_run_copy`, only if the source is writable and not offline.
3. `RunCopy.open`, then `read_run`.

**Copies.**

- Copies live under `.accelerator-measure/ci/<run-id>/attempt-<n>/`, and
  `copy.json` is written last (`run_copy.py:466-479`).
- A copy taken while the run awaited approval (`taken_awaiting_approval`) is
  thrown away and fetched again in full once the run completes
  (`run_copy.py:402-435`). This is the item's "such a copy is incomplete".
- A saved `attempt.json` whose status is `completed` costs no request at all
  (`:417-419`). So a complete set gives `API requests: 0` even without
  `--offline`, which is what the item's criterion requires.

**Copy roots.**

- `_copy_source(copies)` (`measure.py:3944-3948`) makes the default root
  writable and any other `--copies` root read-only.
- An incomplete copy under a read-only root is refused with
  `IncompleteRunCopyError`.

**Missing copy.**

- With `--offline` and no copy, `NoSavedCopyError` names the run: "no saved
  copy of run 7/1 under …; <remedy>" (`run_copy.py:538-562`;
  `test_read_path.py:82-96`).
- The remedy text is fixed in `CopySource.remedy` (`copy_source.py:37-41`) and
  names `measure:ci-run`. That is acceptable for a new task.

**Counting and refusals.**

- `CountingTransport` (`transport.py:15-22`) counts every request.
- `counted_refusals()` (`measure.py:3920-3929`) does three things:
  - wraps the live transport;
  - maps `CiTimingRefusedError` to `Exit(code=1)`;
  - prints `API requests: <n>` to stderr in a `finally`.
- It aborts at the first refused run. `check_ci_accuracy` (`measure.py:4121-4169`)
  instead catches the refusal for each run so it can report every run. The
  coverage check needs both behaviours:
  - exit non-zero naming a run whose copy is missing under `--offline`;
  - list a run whose commit is not held "apart".

**`compare-ci`** (`measure.py:4027-4118`; `comparison.py`):

- It reads each arm through a nested closure over `record_for`
  (`:4093-4104`). There is no shared reader for a set of runs.
- It compares lane counts within a stratum: `_Comparing.lane_count`,
  `comparison.py:468-506`. It does not compare identities.
- Its JSON (`ArmComparison`, `schema_version: Literal[1]`, `comparison.py:178-194`)
  and the text report (`comparison_report.py:91-119`, with `<heading>: none`
  for an empty section) are the house style for a new `--json` document and
  its report.
- `figures.py` is about figure names under test (`job:`, `task:`, `lane:`,
  `critical-path`). It is not needed by the coverage check.

### `measure:` task registration, fences and docs

- **Task module.** `tasks/measure.py` is a single module of about 4,170 lines,
  registered whole at `tasks/__init__.py:71`.
  - Its docstring (lines 1-14) lists the tasks.
  - Each task body starts `del context` and gives every parameter a `help=`
    entry. Tests assert the help keys exactly (`test_measure.py:5078-5083`).
  - Repeatable options use `iterable=[…]`. This is the shape for `--removed`
    and `--renamed`.
  - Positionals use `positional=[…]`. `compare-ci` takes its runs as repeatable
    options; `ci-run` takes one positional.
  - The default repository is `DEFAULT_CI_REPOSITORY` (`measure.py:3917`).
- **`mise.toml` (496-520).** Each `measure:*` entry has:
  - the comment "Deliberately NOT in the aggregate `check`, the bare `default`
    task, or any workflow … See tasks/README.md#the-measure-namespace";
  - `depends = ["deps:install:python"]`;
  - `run = "invoke measure.<name>"`.

  None has a `usage` block, so arguments follow `--`.
- **`tests/unit/tasks/test_mise.py`.**
  - `test_the_measure_module_is_reached_by_at_least_one_task` (281-293) holds
    a hard-coded set of registrations. `measure:check-coverage` is to be added.
  - `test_no_measure_reaching_task_is_in_the_ci_mirror` (296-304) covers
    `check` and `default` automatically for any `invoke measure.*` task.
- **`tests/unit/tasks/test_workflows.py`.**
  - `CI_TIMING_TASK_BODIES` (899-905) is keyed on the invoke task bodies.
  - `test_no_workflow_reaches_a_ci_timing_task` (933-941) is the workflow
    fence.
  - `measure.check_coverage.body` is to be added to the set. The README sentence
    about the guard (around 960-968) names the set's purpose.
- **`tasks/README.md`.**
  - "### The measure namespace" (699-729) lists the CI timing tasks in prose
    (704-706).
  - "#### CI timing" (958-1207) opens with "All three …", which is to become
    four. It then has, for each task, a fenced `bash` synopsis and
    bold-lead paragraphs.
  - "The accuracy check." (1166-1194) is the closest model, since it is a check
    that exits 1 on failure.
  - The doc tests in `test_measure.py` (`TestMeasureNamespaceDocs`, from 1356)
    assert literal substrings for each task, for example
    `test_the_accuracy_check_is_documented` (1437-1447). The new task wants
    one too.

### The ledger and its template test

**`meta/measurements/PP-1014-experiment-ledger.md`** (80 lines, no frontmatter):

- `## Templates` holds a `### <kind>` heading for each kind, over a fenced
  ```` ```markdown ```` block whose entry heading is `####`.
- The record sections `## Iterations`, `## Gate changes`,
  `## Closures below target` and `## Abandoned children` are all empty.
- Fields are written `- **Label**: <placeholder>`. Continuation lines are
  indented two spaces, and nested sub-bullets are allowed. The Iteration
  template's per-arm run IDs are already sub-bullets (lines 28-30).
- The "Gate change" template (lines 43-50) has the fields Gate, Replaced by
  and "Baseline tests its replacements cover", all free prose.

**`tests/unit/tasks/test_experiment_ledger.py`**:

- `FIELDS_BY_KIND` (9-40) lists each kind's fields, exactly and in order.
  "Gate change" is `["Gate", "Replaced by", "Baseline tests its replacements
  cover"]`.
- `_FIELD = ^- \*\*(?P<name>[^*]+)\*\*:` (49) matches top-level bullets only,
  so sub-bullets are not counted as fields.
- `_TEMPLATE_BLOCK` (50-52) ends at the first ```` ``` ```` at column 0. **A
  nested fence inside a template would cut it short.**
- `_templates()` (61-67) maps each kind to its block.
- `test_the_records_follow_the_templates_in_a_section_per_kind` (80-82) pins
  the `##` headings exactly. **A new `##` heading, such as one for item syntax,
  breaks it.** Syntax notes therefore belong inside the template or under a
  `###` heading.

**What a machine-readable "Gate change" template needs.** These follow from the
test's mechanics and PP-1015's D25 ("a template's fields are its fenced block's
bold-named bullets, in order"):

- Keep each field as a top-level `- **Field**:` bullet, so `_FIELD` still finds
  exactly the seven fields: Gate, Replaced by, Baseline references removed,
  Baseline references replaced, Lanes removed from a pipeline, Baseline checks
  removed and Baseline checks moved.
- Put each field's items on indented sub-bullets (`  - <item>`), or `none`.
  That is "one item per line" and is invisible to `_FIELD`.
- State the syntax and one example item in the template beside each field. The
  syntax can go on the field's own line, after the colon, with the example as
  the sole sub-bullet. A new test can then slice from `^- \*\*<Field>\*\*:` to
  the next `^- \*\*` in `_templates()["Gate change"]`, collect the `^  - ` lines,
  and feed them to the coverage check's parser. That is the item's
  "example extracted at test time" criterion.
- The item syntax must delimit the reference, made of leaf, OS and identity,
  from the pipeline list and, for replacements, from the replacement's leaf, OS
  and identity. Identities contain spaces and `>`, `›`, `[`, `]`, `::` and
  `/`, and Vitest identities can contain newlines. A form that quotes the
  identity, such as a JSON string or backticks with a stated escape rule, or
  that refers to a reference id PP-1027 assigns, avoids ambiguity. This is for
  the plan, and depends on PP-1027's reference form.
- "Nothing validates the ledger's shape but its unit test" (PP-1015 D24). So
  the parser and the template test together are the whole contract.

### First-parent diffs and commit ancestry

**Existing adapters** (`tasks/shared/build_measurement/history.py`):

- `GitHistory.changed_paths(commit)` runs `git diff-tree -r --root
  --no-commit-id --name-only --diff-merges=first-parent <commit> -z`
  (lines 71-80). This is exactly the item's "against its first parent,
  including a merge commit". Root commits are handled by `--root`.
- `JjHistory.changed_paths(commit)` runs `jj --ignore-working-copy diff --from
  first_parent(<c>) --to <c> --name-only` (lines 45-54). This works on jj
  0.43, the version here.
- Both adapters sit behind the `History` Protocol
  (`build_measurement/provenance.py:9-12`). They share the
  `HistoryCommandRunner` seam with `checked_run`, which raises `HistoryError`
  naming the argv and stderr.
- `history_of(root)` (`build_measurement/wiring.py:36-43`) chooses jj or git
  through `repository_kind` (`tasks/shared/repository.py:20-27`).
- Two cautions:
  - `HistoryError` subclasses `MeasurementRefusedError`, not
    `CiTimingRefusedError`, so `counted_refusals` will not map it.
  - The Protocol also demands `first_parent_chain` and
    `working_copy_changes`, which the coverage check does not need. A narrower
    protocol of its own, reusing the adapters' commands, may fit better.

**Not answered anywhere yet:**

- **Is a commit held?** Nothing answers this today.
  - With git, `git cat-file -e <sha>^{commit}` answers it.
  - With jj, `jj log -r <sha>` fails with "Revision … doesn't exist".
  - `JjExperimentRepository.resolve` (`tasks/ci_experiment/vcs.py:146-158`) is
    the nearest example: it refuses unless the revision names exactly one
    commit.
- **Is A an ancestor of B?** No git ancestry query exists in `tasks/`.
  - With git, `git merge-base --is-ancestor A B` exits 0 or 1.
  - With jj, `JjExperimentRepository.descends_from` (`vcs.py:178-180`) tests
    that the revset `<A> & ::<B>` is non-empty.
- The item's "contains" (ancestor or itself) and "reachable from X and not
  from the baseline commit" both reduce to these two queries.

**The workspaces are jj workspaces with no `.git` of their own.**

- `repository_kind` sees `.jj` only, so `history_of` picks `JjHistory`.
- Pull-request head commits fetched with `git fetch origin
  'refs/pull/*/head:…'` into the colocated repository may need `jj git import`
  before jj sees them. `jj git fetch` does not fetch `refs/pull/*`.
- The README instruction for operators should name the exact commands for both
  kinds of repository.

**Read-only guard.** `test_the_adapters_only_issue_read_only_commands`
(`test_history.py:144-169`) allows only these subcommands: `log`, `diff`,
`rev-list`, `diff-tree` and `ls-files`. Adding `cat-file` or `merge-base` to
those adapters means widening it.

### What PP-1027's inventory JSON will provide

PP-1027 has been amended in this workspace (Requirements "Where and how",
criteria 10-12). `meta/measurements/PP-1014-baseline-inventory.json` is a
versioned document holding:

- the baseline commit, the baseline `main` run, and every run in the set by
  `<run-id>/<attempt>`, with its event and commit;
- every baseline test entry, with its leaf, identity, OSes and references. Each
  reference names the run it was taken from, and references are unique across
  the inventory;
- for each pipeline, each lane it runs by leaf and OS, with:
  - its baseline count;
  - the run that count comes from (the baseline `main` run, or the lane's
    baseline pull-request run);
  - a mark if only some of that pipeline's runs ran it;
- the baseline pull-request run of each lane that only pull-request runs ran;
- every baseline check at PP-1049's unit:
  - keyed by OS plus either a mise task that is not a `test:*` leaf, or a step
    command for a step that runs no mise task;
  - with the pipelines and scheduled workflows, by file, it ran in;
  - with the jobs that ran it;
  - with a not-run marker and reason (`approve-release`, `release`,
    `build-docs`, `deploy-docs`);
- the checks of `runtime-pin-guard.yml`, from its latest run before the
  baseline `main` run.

What it does not fix yet:

- The exact JSON field names.
- The textual form of a reference. PP-1049 must use that form in the ledger and
  in `--removed`/`--renamed`.
- Which steps key a check by command. PP-1027 leaves this to its plan.

The same applies to the identity rule as the shared contract. PP-1049's parser
should be written against PP-1027's model, ideally importing it, so a drift
shows up as a test failure.

### Fixtures and doubles to build on

**`tests/unit/tasks/fixtures/ci-timing/`:**

- `copies/pull-request/` (run 49881498629, `pull_request`), `copies/main/`
  (48501144593, `push`) and `copies/experiment/` (`workflow_dispatch`) hold raw
  API answers. `saved_fixture_copy` (`doubles.py:361-408`) turns them into
  copies.
- `layout-v1/` holds full saved copies with `record.json`, including one taken
  awaiting approval (`7/attempt-2`), pinned by `TestLayoutVersion1`.
- `record-example.json` shows every `Reading` shape: lane identities not
  reported while the count is kept, a job with OS, tasks and lanes not
  reported, and GitHub-supplied steps.
- There is **no `schedule` copy**.

**`tests/unit/tasks/shared/ci_timing/doubles.py`:**

- `RecordedTransport` (55-90).
- `FixtureRun` (280-340), whose `event` can be `"schedule"`. Several runs can
  share one transport.
- The in-memory builders `lane_record`, `job_record`, `task_record` and
  `run_record` (416-587).
  - `run_record` fixes `event=PULL_REQUEST` and has no `head_sha`,
    `workflow_path` or qualification-reasons parameters, so it needs extending
    for pipeline, scheduled and commit-ancestry cases.

**Task-level pattern** (`TestCompareCiTask`, `test_measure.py:4682-4956`):

- monkeypatch `measure_module.record_for` with a stub that returns in-memory
  records by reference;
- monkeypatch `measure_module.REPO_ROOT` and `ci_timing_wiring.live_transport`;
- assert `capsys.readouterr().err == "API requests: N\n"`;
- test offline by fetching once and rerunning with a silent transport.

**Repositories for ancestry and first-parent tests:**

- `tests/unit/tasks/shared/build_measurement/repositories.py`:
  - `GitRepository` and `JjRepository`, each with `commit(files, msg) -> sha`,
    `checkout` and `merge(left, right)`, where `left` is the first parent;
  - `isolate` and `hermetic_environment`.
- `test_history.py` gives a fixture parametrised over jj and git (37-41), and an
  unknown-sha case (`"0"*40`, 129-137) to model "commit not held".

## Code References

- `tasks/shared/ci_timing/record.py:21-72` - `NotReportedReason`, `Reported`, `NotReported`, `Reading`
- `tasks/shared/ci_timing/record.py:152-182` - `StepRecord`, `TaskRecord`, `ExecutedTest`, `LaneRecord`
- `tasks/shared/ci_timing/record.py:230-252` - `JobRecord`, `ran`, `completed`
- `tasks/shared/ci_timing/record.py:286-347` - `Qualification`, `CiRunRecord`, `record_text`, `parse_record`, `write_record`
- `tasks/shared/ci_timing/reading.py:50-60,155-212,236-275` - OS from labels, `job_record`, `read_run`
- `tasks/shared/ci_timing/lanes.py:45-75,112-145,192-224` - lane runners, count choice, single checks, `lanes_of`
- `tasks/shared/ci_timing/runner_reports.py:63-369` - identity per runner
- `tasks/shared/ci_timing/qualification.py:19-96` - required jobs, reasons, `qualify`
- `tasks/shared/ci_timing/workflow.py:43-72` - step command and not-reported steps
- `tasks/shared/ci_timing/read_path.py:10-43` - `record_for`
- `tasks/shared/ci_timing/run_copy.py:402-435,538-566` - refetch rules, `RunCopy.open`
- `tasks/shared/ci_timing/run_reference.py:13-86` - reference parsing, attempt resolution
- `tasks/shared/ci_timing/comparison.py:178-194,468-506` - `ArmComparison` JSON, lane counts
- `tasks/measure.py:3917-3948,4027-4169` - `DEFAULT_CI_REPOSITORY`, `counted_refusals`, `_copy_source`, `compare_ci`, `check_ci_accuracy`
- `mise.toml:496-520` - CI timing `measure:` registrations
- `tests/unit/tasks/test_mise.py:249-304` - measure registration set and the `check`/`default` fence
- `tests/unit/tasks/test_workflows.py:899-998` - `CI_TIMING_TASK_BODIES` workflow fence
- `tasks/README.md:699-729,958-1207` - measure namespace, CI timing docs
- `tests/unit/tasks/test_measure.py:1348-1447,4682-4956` - doc tests, compare-ci task tests
- `meta/measurements/PP-1014-experiment-ledger.md:41-50` - Gate change template
- `tests/unit/tasks/test_experiment_ledger.py:9-82` - template field test
- `tasks/shared/build_measurement/history.py:27-93` - `JjHistory`/`GitHistory` first-parent `changed_paths`
- `tasks/shared/build_measurement/wiring.py:36-43`, `tasks/shared/repository.py:20-27` - choosing the history adapter
- `tasks/ci_experiment/vcs.py:146-191` - jj `resolve`, `descends_from`, `paths_changed`
- `tests/unit/tasks/shared/build_measurement/repositories.py:14-104` - hermetic git/jj test repos
- `tests/unit/tasks/shared/ci_timing/doubles.py:55-90,280-340,416-587` - transport, `FixtureRun`, record builders
- `.github/workflows/main.yml` (`on:`), `.github/workflows/runtime-pin-guard.yml` (`on:`) - triggers

## Architecture Insights

- **Rebuild records; never read them.** Every CI timing task rebuilds records
  from saved copies, and `record.json` is never an input (PP-1020 decision 4,
  D12). `parse_record` exists but only a round-trip test calls it. The coverage
  check should take run references and call `record_for`, as the item says.
- **Two layers.** `tasks/shared/ci_timing/` is pure apart from one transport
  adapter, guarded by `test_imports.py`. The task wiring lives in
  `tasks/measure.py`, and report text lives in sibling `*_report.py` modules.
  A coverage module would follow the same split: a pure judgement over the
  inventory, ledger entries, records and a history port, plus a report module
  and a thin task. Local git/jj access is a new port, which matters because
  `ci_timing` is guarded as pure.
- **Not reported is first-class.** Every rule in the item about values not
  reported maps one-to-one onto a `NotReported` reading at a known place: job
  `os`, `tasks` and `lanes`; lane `identities` and `count`; step `command`. The
  reason sentence is available to print.
- **Schema rule.** An additive field with a default keeps version 1. A breaking
  change bumps the version (`tasks/README.md:918-922`). The coverage check's
  `--json` document follows the `ArmComparison` pattern
  (`schema_version: Literal[1]`, `model_dump_json(indent=2)`).

## Historical Context

- `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md`, Decision Log
  from line 2075. The relevant entries are:

  | Entry | Decision |
  |---|---|
  | D1 | Requests counted at one transport |
  | D12 | Records rebuilt from copies |
  | D13 | `Reading` |
  | D25-D33 | Identity rule; the visualiser `pass_label`; Playwright identity without line numbers; a single check is a lane |
  | D29 | Identities dropped when names and summary disagree |
  | D51-D52, D83 | Qualification; required jobs are the gate's `needs` |
  | D81 | A run awaiting approval is read provisionally |
  | D85-D87 | `tasks`/`lanes` as Readings; values not reported are left out with their reason |
  | D94 | Layout 1 pinned by golden copies |

  The plan defers gate-change mappings to "recording ledgers (PP-1015,
  PP-1027)" and never mentions coverage.
- `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`, D24 and
  D25 (2219-2246): the ledger's shape is validated only by its unit test, and a
  template's fields are its bold-named bullets in order.
- `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`:
  - Confidence principles (163-200): gate change, lane, coverage criterion, and
    the user's 21 December removal rule ("never by hand mapping").
  - The acceptance criterion at 585-594.
  - The PP-1049 ordering at 646-649.

## Related Research

- `meta/research/codebase/2026-12-20-PP-1020-ci-timing-tool.md`
- `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`

## Open Questions

- **Reference text form.** PP-1027 has not fixed how a reference (leaf, OS and
  identity) is written as text. Identities contain spaces and `>`, `›` and `/`,
  and Vitest identities can contain newlines. The ledger's "one item per line"
  and `--removed <reference>=<commit>` need a form that quotes or escapes the
  identity, or an id PP-1027 assigns. This needs agreeing with PP-1027's plan.
- **Dispatched scheduled-workflow runs.** Does a `workflow_dispatch` run of
  `runtime-pin-guard.yml` (or of a future scheduled workflow) count as a "run
  of the scheduled workflow"? The record distinguishes it by `event`; the item
  says only "run on a schedule, named by its file".
- **Which pipeline a run belongs to.** The record has no branch. Classifying a
  run relies on `main.yml` pushing only on `main`. If a later workflow change
  widens the push trigger, the classification would need `head_branch` added to
  the record, an additive field that keeps version 1.
- **Pull-request head commits in jj workspaces.** In a jj workspace, which has
  no `.git` of its own, the operator's fetch of `refs/pull/*/head` needs an
  import step before jj resolves those commits. The plan should fix the
  documented commands and test the "not held" path for both adapters.
- **Shape of the inventory JSON.** Exact field names await PP-1027's plan.
  Reusing one model between PP-1027's generator and PP-1049's reader would make
  drift in the shared contract fail a test.
