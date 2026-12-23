---
type: "plan"
id: "2026-12-21-PP-1049-check-coverage-against-the-baseline-inventory"
title: "Check Coverage Against the Baseline Inventory Implementation Plan"
date: "2026-12-21T11:59:22+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1049"
parent: "work-item:PP-1049"
derived_from: ["codebase-research:2026-12-21-PP-1049-coverage-check-against-the-baseline-inventory"]
relates_to: ["work-item:PP-1051", "work-item:PP-1027", "work-item:PP-1020", "work-item:PP-1015"]
tags: ["build-system", "ci", "measurement", "confidence", "baseline-inventory", "coverage"]
revision: "9827e6a3fc87854cc56d815a6a5fbfe8370f30ab"
repository: "accelerator"
last_updated: "2026-12-23T00:07:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Check Coverage Against the Baseline Inventory Implementation Plan

## Overview

PP-1049 builds `measure:check-coverage`, an operator-run task that
judges a named set of CI run attempts against PP-1027's baseline
inventory and the ledger's approved gate changes. It reports every
baseline reference and check that no longer runs, and every lane whose
test count has fallen, unless a gate change or an ordinary removal or
rename accounts for it. With `--mapping` it prints how every baseline
reference and check is accounted for, and with `--json` it prints the
same as one versioned document.

Before the check exists, the item makes the ledger's "Gate change"
template machine-readable, so gate-change items can write entries the
check reads.

It builds on two things that exist or are planned:

- PP-1020's CI timing tool, which rebuilds a run's record from its saved
  copy (`record_for`);
- PP-1051's shared inventory module,
  `tasks/shared/ci_timing/baseline_inventory.py`, which reads the
  inventory and derives a later run's lane references and check keys.

## Current State Analysis

- **Records.** `record_for` (`tasks/shared/ci_timing/read_path.py:30-43`)
  rebuilds a `CiRunRecord` from a saved copy and fetches only what the
  copy lacks. The record holds each job's `os`, `steps`, `tasks`,
  `lanes`, `conclusion` and `ran`/`completed`, and the run's
  `workflow_path`, `head_sha`, `event` and `qualification`
  (`record.py:230-326`). Every value that may be absent is a `Reading`
  with a reason.
- **The inventory module** does not exist in this workspace yet.
  PP-1051's plan fixes its API ("Shared Module API"): `read_inventory`,
  `BaselineInventory` with `tests`, `lanes`, `pipelines`, `checks`,
  `runs` and `runtime_pin_guard_run`, the text forms
  `TestReference.text`/`parse` and `CheckKey.text`/`parse`,
  `lane_references_of(record)`, `check_keys_of(job)`, `Pipeline.of`,
  `attempt_id_of` and `escaped_field`. PP-1049 is built after PP-1051's
  Phase 1 merges, on a branch stacked on PP-1051's.
- **The ledger.** `meta/measurements/PP-1014-experiment-ledger.md:41-50`
  holds a "Gate change" template with three free-text fields.
  `tests/unit/tasks/test_experiment_ledger.py` pins each template's
  top-level bold field names in order (`_FIELD`, line 49) and the `##`
  headings. No gate-change entry exists.
- **History.** `tasks/shared/build_measurement/history.py` has `JjHistory`
  and `GitHistory` with `changed_paths(commit)`, the paths a commit
  changes against its first parent, merges included. Nothing answers
  "is this commit held?" or "is A an ancestor of B?" yet; PP-1051's
  Phase 3 adds both to these adapters (see Dependencies). Their errors
  are `HistoryError`, a `MeasurementRefusedError`, which
  `counted_refusals()` does not map.
- **Task wiring.** `tasks/measure.py:3917-4169` has
  `DEFAULT_CI_REPOSITORY`, `counted_refusals()`, `_signatures`,
  `_copy_source`, `compare_ci` (repeatable run options) and
  `check_ci_accuracy` (per-run refusals collected, exit 1 on failure).
- **Fences.** `tests/unit/tasks/test_mise.py:281-304` and
  `tests/unit/tasks/test_workflows.py:899-941` keep `measure:` tasks out
  of `check`, `default` and every workflow. `TestMeasureNamespaceDocs`
  (`tests/unit/tasks/test_measure.py`, from 1356) asserts the README.
- **Import rules.** `tests/unit/tasks/shared/ci_timing/test_imports.py`
  lets `ci_timing` borrow only `timeline` and `record_model` from
  `build_measurement`, so code that uses the history adapters cannot
  live in `ci_timing`.

## Desired End State

- The ledger's "Gate change" template has seven fields: Gate, Replaced
  by, Baseline references removed, Baseline references replaced, Lanes
  removed from a pipeline, Baseline checks removed and Baseline checks
  moved. Each list field states its item syntax and gives one example
  item, and the template test asserts both.
- A new package, `tasks/shared/baseline_coverage/`, judges coverage
  purely, over the inventory, the parsed ledger, the named commits, the
  records and a history port, and renders the text report, the mapping
  and the JSON document.
- `mise run measure:check-coverage -- --run <id>/<attempt> …` reads the
  committed inventory and ledger by default, prints the report and
  `API requests: <n>`, and exits 1 when coverage is lost.
- `tasks/README.md` documents the task, including how to fetch
  pull-request head commits in a git checkout and in a jj workspace.
- `mise run` exits 0.

### Key Discoveries

- `JobRecord.completed` is true for a success or failure conclusion
  (`record.py:95-98, 250-252`), which is the "completed, whatever its
  conclusion" rule for scheduled runs. `JobRecord.ran` excludes
  `JOB_DID_NOT_RUN` and `AWAITING_APPROVAL`.
- `main.yml` triggers on `push` to `main` and on `pull_request` only;
  `runtime-pin-guard.yml` on `schedule` and `workflow_dispatch`. So a
  run's workflow file plus its event classify it.
- `git rev-list --no-walk --ignore-missing <sha>^{commit}` prints the
  commit when held and nothing when absent, exiting 0 either way.
  `git rev-list -n 1 <A> ^<B>` prints nothing exactly when A is B or an
  ancestor of B. `jj --ignore-working-copy log --no-graph -r
  'present(<sha>)'` and `-r '<A> & ::<B>'` answer the same by empty or
  non-empty stdout. All four exit 0 for both answers, so they fit
  `checked_run` and stay inside the existing read-only subcommand set
  (`log`, `rev-list`). Probed on git 2.56 and jj 0.46.
- Workspaces are non-colocated jj checkouts whose git store is
  `jj git root` (here
  `/Users/tobyclemson/Code/organisations/atomic/company/accelerator/.git`).
  `jj git import` imports `refs/remotes/*` but not `refs/pull/*`.
- `RecordModel` documents follow `record.py:329-347`:
  `model_dump_json(indent=2) + "\n"`, `schema_version: Literal[1]`.
- `check_ci_accuracy` catches `CiTimingRefusedError` per run
  (`measure.py:4148-4159`). That is the model for listing an unreadable
  run as a finding instead of aborting at the first.
- `TestReference.text` and `CheckKey.text` never hold whitespace
  (PP-1051 D9, D10), so a ledger item can be split at spaces.

## What We're NOT Doing

- Building or changing the inventory model, its text forms, or the
  derivation of lane references and check keys. PP-1049 imports them
  from PP-1051's module and never parses the inventory JSON itself.
- Recording the baseline inventory (PP-1027), deciding or recording any
  gate change, or writing any ledger entry.
- Running the coverage check in CI.
- Preserving saved copies past GitHub's log expiry (PP-1029).
- Changing how the CI timing tool reads, records or qualifies a run.
- Classifying a run by branch. The record holds none; `main.yml`'s
  triggers make the event enough.

## Implementation Approach

### Phase order

1. The ledger template, first and alone, so gate-change items can write
   entries before the check exists.
2. The coverage package's foundations: errors, the history port and its
   wiring, the gate-change ledger parser and the named commits.
3. How each run stands, and what each counted run shows.
4. The judgement of references and named commits.
5. The judgement of lane counts.
6. The judgement of checks.
7. The report, the mapping and the JSON document.
8. The task, task-level tests over synthetic saved copies, fences and
   the README.

Each phase adds code that nothing calls until Phase 8, or changes no
behaviour, so each merges on its own with `mise run` green. Phase 1
needs only PP-1051's Phase 1. Phases 2-8 start once PP-1051's Phase 3
has landed on the stack: it provides the ancestry methods on the
history adapters (see Dependencies) and the test-side saved-run builder
(`tests/unit/tasks/shared/baseline_inventory/saved_runs.py`) that
Phase 8's task-level tests write saved copies with.

### Package layout

```
tasks/shared/baseline_coverage/
  __init__.py
  errors.py            refusals, each a CiTimingRefusedError
  places.py            Place, Scope, scheduled-workflow naming
  gate_changes.py      the "Gate change" ledger entries and their parser
  named_commits.py     --removed / --renamed, and their judgement
  commit_history.py    the CommitHistory port
  history_refusals.py  maps HistoryError into UnreadableHistoryError
  wiring.py            live_history(root): the only importer of
                       build_measurement.history and history_refusals
  runs.py              how each run stands
  observations.py      what a run shows, and RunsShown across the set
  accounting.py        Accounting, shared by the judgements
  references.py        the judgement of baseline references
  lane_counts.py       the judgement of lane counts
  checks.py            the judgement of baseline checks
  coverage.py          judge_coverage: the whole judgement, one result
  coverage_report.py   the text report and mapping
  coverage_document.py the versioned JSON document
```

A `test_imports.py` beside its tests, on the pattern of
`ci_timing/test_imports.py`, holds that only `wiring` imports
`history_refusals` or `tasks.shared.build_measurement.history`, that
nothing imports `ci_timing.gh_api` or `ci_timing.wiring`, and that
nothing outside `tasks.shared` is imported.

### Testing seams

- **Pure judgement** takes a `BaselineInventory`, parsed gate changes,
  named commits, `CiRunRecord`s by `AttemptId` and a `CommitHistory`.
  Its unit tests build inventories through PP-1051's model and records
  through `doubles.py`'s builders, extended by a coverage test helper,
  `tests/unit/tasks/shared/baseline_coverage/records.py`, that sets
  `workflow_path`, `event`, `head_sha`, qualification reasons and lane
  identities with `model_copy`. History is a fake `CommitHistory` over a
  small commit graph.
- **Adapters** are tested against real git and jj repositories built by
  `tests/unit/tasks/shared/build_measurement/repositories.py`.
- **The task** is tested over synthetic saved copies written into
  `tmp_path` by PP-1051's saved-run builder and read back through the
  real offline read path (`record_for`, read-only `CopySource`,
  `offline=True`), with real git repositories for history.

## Decisions

**D1 The gate-change item syntax**

Every item is one line, a sub-bullet indented two spaces under its
field. A field with no items holds `none` after its colon; a field with
items holds nothing after its colon. Reference and check key text never
holds whitespace, so each item is split at single spaces:

| Field | Item |
|---|---|
| Baseline references removed | `<reference> <scope>` |
| Baseline references replaced | `<reference> by <replacement> <scope>` |
| Lanes removed from a pipeline | `<lane> on <every run\|some runs> <scope>` |
| Baseline checks removed | `<check key> <scope>` |
| Baseline checks moved | `<check key> to <place> on <os>` |

- `<reference>` and `<replacement>` are `TestReference` text, parsed by
  `TestReference.parse`; the replacement is its leaf, OS and identity.
- `<check key>` is `CheckKey` text, parsed by `CheckKey.parse`.
- `<lane>` is `<leaf>|<os>`, with the leaf written as `escaped_field`
  writes it and refused unless it reads back the same.
- `<scope>` is `everywhere`, or `in ` followed by one or more places
  separated by `, `.
- A scheduled workflow is any workflow file name but `main.yml`, which
  is written as its pipelines.
- `<place>` is a pipeline, `pull request` or `push to main` (the
  `Pipeline` values), or a scheduled workflow by file name, such as
  `runtime-pin-guard.yml`. References and lanes take pipelines only.
- For a reference or lane, `everywhere` means both pipelines. For a
  check it means every place the check ran in at the baseline.
- A reference mapped to several replacements has one item per
  replacement. A check moved to several destinations has one item per
  destination.

**D2 Malformed entries are findings**

An entry with a field missing, an item that does not parse, a reference
or check or lane the inventory does not hold, a replacement without its
leaf, OS or identity, or a scheduled workflow given where only pipelines
are allowed, is listed with the entry's heading, the field, the item
quoted and the problem. It makes the check exit 1. Its well-formed
fields are still applied, so what it fails to account for is reported
as well.

**D3 Classifying runs**

- A run of `.github/workflows/main.yml` with event `pull_request` or
  `push` is a pipeline run, of `Pipeline.of(event)`.
- A run of any other workflow with event `schedule` or
  `workflow_dispatch` is a scheduled-workflow run, named by its file
  name.
- Any other run is listed apart: "not a run of a pipeline or a
  scheduled workflow".

**D4 Counted runs and the inventory's source runs**

- The baseline commit must be held, or the check refuses with
  `BaselineCommitNotHeldError` naming the fetch remedy.
- A run whose commit is not held is listed apart with that reason,
  naming the commit and pointing to the README's fetch commands.
- Ancestry is asked only about commits `has_commit` holds, here and in
  the judgement of named commits, so a commit not held is a reason, not
  a refusal.
- A pipeline run is counted when it qualifies and its commit contains
  the baseline commit. Otherwise it is listed apart with its reasons:
  each recorded non-qualifying reason, and "its commit does not contain
  the baseline commit".
- A scheduled-workflow run whose commit contains the baseline commit is
  counted, and counts for each check a completed job of it ran. When
  some job did not complete, or its conclusion is not reported, the run
  is also listed apart once, naming each check expected in its workflow
  that no completed job ran, and each job that did not complete with
  its conclusion or reason.
- Each of the inventory's source runs counts for what the inventory
  takes from it, whatever its commit, held or not, and whatever its
  qualification, because the baseline was read from it:
  - a lane's `source` for that lane's references and count, in its
    pipeline;
  - each run in the inventory's `runs`, every `check_source` among
    them, for the checks of its pipeline, `Pipeline.of` its event;
  - `runtime_pin_guard_run` for its workflow's checks, under the
    completion rule above.

  For anything else it counts only under the rules above.

  This is not a loosening. The source runs are the inventory's own
  accepted evidence: PP-1051 refuses an unqualified run into the set,
  so every lane source and every run in `runs` already qualified when
  the inventory was built, and the `runtime-pin-guard.yml` run never
  qualifies by design, since qualification judges pipeline runs only.
  Judging them again against today's qualification or history could
  only report the baseline as missing from itself.
- When the set holds no counted run of a place a reference or check
  must be found in, its missing reason is "no counted run of <place> in
  the set", not "not found".

**D5 What a run shows**

- Lanes come from `lane_references_of` over a copy of the record holding
  only its readable jobs: jobs that ran, whose OS and lanes are
  reported. A job that ran with its OS or lanes not reported is a
  reading not reported, and nothing it ran is found.
- A lane's count in the run is not reported, with the leg's reason,
  when any leg's count is not reported, as for a lane cut short.
  Otherwise it is its reference set's size when its references are
  reported. When they are not, and the lane has exactly one leg, it is
  that leg's recorded `count`, read by one named function,
  `sole_leg_count`, with its own test. Several legs with any identities
  not reported give a count not reported: the legs' counts cannot be
  added without double-counting tests that ran on more than one leg, so
  this departs from the work item's "count still compared" on purpose.
  A count not reported makes the lane fallen in that run.
- Checks come from `check_keys_of(job)` for each readable job: one that
  ran (completed, in a scheduled run), whose OS and tasks are reported.
  Each found check names the job that ran it. A job whose OS or tasks
  are not reported is a reading not reported.
- A step whose command is not reported for any reason but
  `GITHUB_SUPPLIED_STEP` is a reading not reported that may hide a
  step-command check on its job's OS.

**D6 The CI-change rule reuses the first-parent diff**

A named commit is a CI change when `changed_paths(commit)` holds a path
whose first component is `.github` or `tasks`, or the path `mise.toml`.
`changed_paths` is the existing `JjHistory`/`GitHistory` method, read
against the first parent, merges included.

**D7 One set of ancestry methods, shared with PP-1051**

`JjHistory` and `GitHistory` answer `has_commit` and `is_ancestor`
through the methods PP-1051's Phase 3 adds to them (see Dependencies).
PP-1049 adds no ancestry adapter of its own. The coverage package reads
them through its own `CommitHistory` port, which adds `changed_paths`.
`history_refusals.RefusingHistory` wraps an adapter and turns
`HistoryError` into `UnreadableHistoryError`, a `CiTimingRefusedError`,
so `counted_refusals()` maps it to exit 1.

**D8 Named commits are full SHAs**

`--removed` and `--renamed` take `<reference>=<commit>`, split at the
last `=` (identities may hold `=`). The commit must match
`COMMIT_SHA_PATTERN`, so no revset or revision expression reaches jj or
git. A malformed argument, or a reference the inventory does not hold,
refuses with `UnreadableNamedCommitError` naming the argument.

**D9 Unreadable runs are findings**

Each run is read through `record_for` in its own `try`. A
`CiTimingRefusedError` (a missing copy under `--offline`, an incomplete
copy in a read-only root, an API failure) lists the run under "Runs not
read" with the error, makes the check exit 1, and the judgement goes on
without it.

**D10 The local repository flag**

The task's `--repository` keeps its meaning in the other CI timing
tasks, the GitHub repository. The local repository whose history is
read is `--checkout`, defaulting to `REPO_ROOT`.

**D11 Exit status**

The check exits 1 when it lists a missing reference, a missing check, a
fallen lane count, a malformed entry or a run not read. Runs listed
apart and checks not run at the baseline alone leave it at 0. Refusals
(no `--run`, an unreadable inventory, ledger or argument, the baseline
commit not held, unreadable history) exit 1 through `counted_refusals()`. Every
path prints `API requests: <n>` to stderr.

---

## Phase 1: The machine-readable "Gate change" template

### Overview

Extends the ledger's "Gate change" template to the seven fields, each
list field with its item syntax and one example item, and pins it in
the template test. This phase is the item's first merge.

### Changes Required

#### 1. Tests first (red)

**File**: `tests/unit/tasks/test_experiment_ledger.py`

- `FIELDS_BY_KIND["Gate change"]` becomes `["Gate", "Replaced by",
  "Baseline references removed", "Baseline references replaced",
  "Lanes removed from a pipeline", "Baseline checks removed",
  "Baseline checks moved"]`. The existing
  `test_each_template_names_the_fields_of_its_kind` then fails.
- `GATE_CHANGE_LIST_FIELDS` lists the five list fields.
- A helper `gate_change_examples() -> dict[str, list[str]]` slices
  `_templates()["Gate change"]` from each `^- \*\*<field>\*\*:` line to
  the next `^- \*\*`, and collects the text of its `^  - ` lines.
- `test_each_gate_change_list_field_gives_one_example_item`, over
  `GATE_CHANGE_LIST_FIELDS`: exactly one example item.
- `test_each_gate_change_list_field_states_its_item_syntax`: the
  field's line (with its continuation lines) holds `none` and the
  field's syntax words from D1: `everywhere` for every field but the
  moves,
  ` by ` for replacements, `every run` and `some runs` for lanes,
  ` to ` and ` on ` for moves.
- `test_the_gate_change_examples_name_tests_and_checks_in_their_text_forms`:
  the first token of each references example, and the replacement
  token, parse with `TestReference.parse`; the first token of each
  checks example parses with `CheckKey.parse`. This ties the template to
  PP-1051's text forms; Phase 2 parses the whole example.

#### 2. The template (green)

**File**: `meta/measurements/PP-1014-experiment-ledger.md`

````markdown
### Gate change

```markdown
#### <gate>: <one-line summary>

- **Gate**: <the gate changed or removed>
- **Replaced by**: <what replaces it>
- **Baseline references removed**: <one item a line, `<reference>
  everywhere` or `<reference> in <pipelines>`, or none>
  - test:unit:tasks|macos|tests/unit/tasks/test_example.py::test_one in pull request
- **Baseline references replaced**: <one item a line per replacement,
  `<reference> by <replacement reference> everywhere` or `... in
  <pipelines>`, or none>
  - test:integration:example|ubuntu|example%20one by test:unit:tasks|ubuntu|tests/unit/tasks/test_example.py::test_two everywhere
- **Lanes removed from a pipeline**: <one item a line, `<leaf>|<os> on
  <every run|some runs> everywhere` or `... in <pipelines>`, or none>
  - test:unit:tasks|macos on some runs in pull request
- **Baseline checks removed**: <one item a line, `<check key>
  everywhere` or `<check key> in <pipelines or scheduled workflow
  files>`, or none>
  - ubuntu|task|lint:example in pull request
- **Baseline checks moved**: <one item a line per destination, `<check
  key> to <pipeline or scheduled workflow file> on <os>`, or none>
  - ubuntu|task|lint:example to runtime-pin-guard.yml on ubuntu
```
````

The ledger keeps its single ```` ```markdown ```` block per kind, so
`_TEMPLATE_BLOCK` still ends at the block's closing fence. The paragraph above `## Templates`
gains one sentence: "In a Gate change entry, replace each list field's
placeholder with nothing and its example with your items, one
sub-bullet each on a single line however long, every test as its
reference text and every check as its key text from
`PP-1014-baseline-inventory.json`; or replace both with `none` after
the colon."

The placeholder lines wrap with a two-space indent that never begins
`- `, so no continuation is read as an item.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter test_experiment_ledger` passes,
      having failed before the template changed.
- [x] `mise run build-system:check` exits 0.
- [x] `mise run` exits 0.

#### Manual Verification

- [x] The rendered ledger shows the seven fields, and each example item
      reads as a sample a gate-change author can copy.

---

## Phase 2: Package foundations, the ledger parser and named commits

### Overview

Creates `tasks/shared/baseline_coverage/` with its errors, places, the
history port and wiring, the gate-change parser and named commits.

### Changes Required

#### 1. Tests first (red)

**File**: `tests/unit/tasks/shared/baseline_coverage/inventories.py` (new)

A test helper that builds small `BaselineInventory`s through PP-1051's
model: `inventory(*, tests, lanes, pipelines, checks, runs, …)` with
defaults for a two-lane, two-pipeline inventory, and
`baseline_test(leaf, name, *oses, source)` that fills the references.
Fixture inventories are always written and read through
`write_inventory`/`read_inventory` where a file is needed.

**File**: `tests/unit/tasks/shared/baseline_coverage/test_gate_changes.py` (new)

- A full entry, with two items in each list field, parses into a
  `GateChange` whose removals, replacements, lane removals, check
  removals and moves equal the expected values; `everywhere` and
  `in pull request, push to main` give the same pipeline scope.
- A ledger with two entries gives both, by heading.
- Every field `none` gives an entry with no mappings.
- Only the `## Gate changes` section is read; the template block under
  `## Templates` is not an entry.
- **The template example**: the ledger built at test time from the
  committed template (the `Gate change` block's text, with each list
  field's placeholder removed and its example sub-bullet kept, under
  `## Gate changes`), read over an inventory built from the examples'
  references and checks, parses with no malformed finding. This reuses
  `gate_change_examples()` from Phase 1's test through a shared helper
  in `tests/unit/tasks/ledger_templates.py`, which both test modules
  import.
- Each of these gives one `MalformedEntry` naming the heading, the
  field and the problem, and the other fields still parse:
  - a field missing;
  - a field with items and text after its colon, or `none` with items;
  - an item with no scope;
  - an unknown place, and a scheduled workflow under references or
    lanes;
  - a reference the inventory does not hold;
  - a check the inventory does not hold;
  - a lane the inventory does not hold;
  - a replacement `by test:unit:tasks|ubuntu` (no identity), and one
    with an unknown OS;
  - `on most runs`;
  - a move with no `on <os>`;
  - an item continued onto a second line.
- `everywhere` for a check resolves to the check's baseline places.
- `main.yml` given as a scheduled workflow is malformed, naming the
  pipelines to write instead.
- Every malformed finding for an item quotes it; a missing field's
  problem is "field missing".
- The ledger's queries, over two entries touching the same reference,
  lane and check: `removals_of`, `replacements_of`,
  `replacements_into(lane, pipeline)`, `lane_removals_of(lane,
  pipeline)`, `check_removals_of` and `moves_of` each give both
  entries' items, each naming its entry. With one entry scoped to pull
  requests and the other to `main`, `lane_removals_of` and
  `replacements_into` for each pipeline give only that entry's items.

**File**: `tests/unit/tasks/shared/baseline_coverage/test_places.py` (new)

- `scheduled_workflow_of` gives the file name of a `.yml` and a `.yaml`
  workflow path, and refuses `main.yml`.
- `baseline_places` with no marker, a marker on one place, and markers
  on every place (empty).
- `baseline_pipelines` of a reference in a pull-request-only lane is the
  pull-request pipeline; in a lane both ran, both.

**File**: `tests/unit/tasks/shared/baseline_coverage/test_named_commits.py` (new)

- `removed("<ref text>=<40 hex>")` parses to a `NamedCommit` with kind
  `REMOVED`, the reference and the commit; `renamed(…)` to `RENAMED`.
- A reference whose identity holds `=` splits at the last `=`.
- No `=`, a short SHA, `main`, uppercase hex, and an unparseable
  reference each raise `UnreadableNamedCommitError` naming the argument.
- A reference the inventory does not hold raises
  `UnreadableNamedCommitError`.

**File**: `tests/unit/tasks/shared/baseline_coverage/test_history_refusals.py` (new)

- `RefusingHistory` over a fake that raises `HistoryError` raises
  `UnreadableHistoryError` with the argv and stderr in its message, for
  each of `has_commit`, `is_ancestor` and `changed_paths`.
- `live_history(root)` gives a `RefusingHistory` over `JjHistory` for a
  jj checkout and over `GitHistory` for a git one, and raises
  `UnreadableHistoryError` for a directory that is neither.

**File**: `tests/unit/tasks/shared/baseline_coverage/test_imports.py` (new)

The import rules in "Package layout".

#### 2. Code (green)

**File**: `tasks/shared/baseline_coverage/errors.py`

Each subclasses `CiTimingRefusedError`, and each message ends with
`; <remedy>`:

- `UnreadableLedgerError`: the ledger is missing or has no
  `## Gate changes` section.
- `UnreadableNamedCommitError`
- `UnreadableHistoryError`
- `BaselineCommitNotHeldError`

**File**: `tasks/shared/baseline_coverage/places.py`

```python
type ScheduledWorkflow = Annotated[
    str, StringConstraints(pattern=r"^[A-Za-z0-9._-]+\.ya?ml$")
]
type Place = Pipeline | ScheduledWorkflow

PIPELINE_WORKFLOW: Final = ".github/workflows/main.yml"

def scheduled_workflow_of(workflow_path: str) -> ScheduledWorkflow: ...
def baseline_places(check: BaselineCheck) -> frozenset[Place]: ...
def baseline_pipelines(
    reference: TestReference, inventory: BaselineInventory
) -> frozenset[Pipeline]: ...
```

`baseline_places` is the check's pipelines and scheduled workflows,
less every place a `NotRun` marker names. `baseline_pipelines` is the
pipelines whose `PipelineInventory.lanes` hold the reference's lane.

**File**: `tasks/shared/baseline_coverage/gate_changes.py`

```python
@dataclass(frozen=True, slots=True)
class ReferenceRemoval:
    reference: TestReference
    pipelines: frozenset[Pipeline]

@dataclass(frozen=True, slots=True)
class ReferenceReplacement:
    reference: TestReference
    replacement: TestReference
    pipelines: frozenset[Pipeline]

@unique
class LaneRemovalExtent(StrEnum):
    EVERY_RUN = "every run"
    SOME_RUNS = "some runs"

@dataclass(frozen=True, slots=True)
class LaneRemoval:
    lane: LaneKey
    extent: LaneRemovalExtent
    pipelines: frozenset[Pipeline]

@dataclass(frozen=True, slots=True)
class CheckRemoval:
    check: CheckKey
    places: frozenset[Place]

@dataclass(frozen=True, slots=True)
class CheckMove:
    check: CheckKey
    destination: Place
    os: OperatingSystem

@dataclass(frozen=True, slots=True)
class GateChange:
    entry: str
    reference_removals: tuple[ReferenceRemoval, ...]
    reference_replacements: tuple[ReferenceReplacement, ...]
    lane_removals: tuple[LaneRemoval, ...]
    check_removals: tuple[CheckRemoval, ...]
    check_moves: tuple[CheckMove, ...]

@dataclass(frozen=True, slots=True)
class MalformedEntry:
    entry: str
    field: str
    problem: str

@dataclass(frozen=True, slots=True)
class GateChangeLedger:
    gate_changes: tuple[GateChange, ...]
    malformed: tuple[MalformedEntry, ...]

    def removals_of(
        self, reference: TestReference
    ) -> tuple[ReferenceRemoval, ...]: ...
    def replacements_of(
        self, reference: TestReference
    ) -> tuple[ReferenceReplacement, ...]: ...
    def replacements_into(
        self, lane: LaneKey, pipeline: Pipeline
    ) -> frozenset[TestReference]: ...
    def lane_removals_of(
        self, lane: LaneKey, pipeline: Pipeline
    ) -> tuple[LaneRemoval, ...]: ...
    def check_removals_of(
        self, check: CheckKey
    ) -> tuple[CheckRemoval, ...]: ...
    def moves_of(self, check: CheckKey) -> tuple[CheckMove, ...]: ...

def parse_gate_changes(
    text: str, inventory: BaselineInventory, *, source: Path
) -> GateChangeLedger: ...
def read_gate_changes(
    path: Path, inventory: BaselineInventory
) -> GateChangeLedger: ...
```

Each item type also carries `entry: str`, its entry's heading.
`everywhere` is resolved when an item is parsed, so the reference,
lane-count and check judgements read scopes only through these
queries.

The parser takes the text between `\n## Gate changes\n` and the next
`\n## `, splits it at `#### ` headings, and reads each field as the
lines from its `- **<field>**:` line to the next top-level bullet.

**File**: `tasks/shared/baseline_coverage/named_commits.py`

```python
@unique
class OrdinaryChange(StrEnum):
    REMOVED = "removed"
    RENAMED = "renamed"

@dataclass(frozen=True, slots=True)
class NamedCommit:
    kind: OrdinaryChange
    reference: TestReference
    commit: str

def named_commit(
    kind: OrdinaryChange, argument: str, inventory: BaselineInventory
) -> NamedCommit: ...
```

**File**: `tasks/shared/baseline_coverage/commit_history.py`

```python
class CommitHistory(Protocol):
    def has_commit(self, commit: str) -> bool: ...
    def is_ancestor(self, ancestor: str, descendant: str) -> bool: ...
    def changed_paths(self, commit: str) -> tuple[str, ...]: ...
```

**File**: `tasks/shared/baseline_coverage/history_refusals.py`

`RefusingHistory(history: CommitHistory)`, delegating each method and
raising `UnreadableHistoryError(...) from error` on `HistoryError`.

**File**: `tasks/shared/baseline_coverage/wiring.py`

`live_history(root: Path) -> CommitHistory`, choosing `JjHistory` or
`GitHistory` by `repository_kind(root)` as `history_of` does, wrapped in
`RefusingHistory`, and turning `NotARepositoryError` into
`UnreadableHistoryError`.

**File**: `tests/unit/tasks/ledger_templates.py` (new) and
`tests/unit/tasks/test_experiment_ledger.py`

Move `LEDGER`, `_section`, `_templates` and `gate_change_examples` into
the shared helper as `LEDGER`, `ledger_section`, `ledger_templates` and
`gate_change_examples`; the template test imports them.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "baseline_coverage or test_experiment_ledger"`
      passes, having failed first.
- [x] `mise run build-system:check` exits 0.
- [x] `mise run` exits 0.

#### Manual Verification

- [x] Each malformed-entry message names the entry heading and the field
      in words a gate-change author can act on.

---

## Phase 3: How each run stands and what it shows

### Overview

Classifies every run in the set (D3, D4) and reads what each counted run
shows (D5).

### Changes Required

#### 1. Tests first (red)

**File**: `tests/unit/tasks/shared/baseline_coverage/records.py` (new)

Builders on `doubles.py`'s `run_record`, `job_record` and `lane_record`:
`pipeline_run(run_id, pipeline, commit, *, jobs, qualifying=True,
reasons=())`, `scheduled_run(run_id, workflow, commit, *, event, jobs)`,
`lane(leaf, *names, count=…, identities_not_reported=None)`,
`job(name, os, *, lanes=(), tasks=(), steps=(), conclusion=…,
os_not_reported=None, tasks_not_reported=None, lanes_not_reported=None)`.

**File**: `tests/unit/tasks/shared/ci_timing/doubles.py`

`run_record` gains keyword-only `workflow_path`, `event`, `head_sha` and
`reasons`, defaulting to today's values so no existing caller changes.

**File**: `tests/unit/tasks/shared/baseline_coverage/test_runs.py` (new)

With a fake `CommitHistory` over a commit graph `B` (baseline), `A`
(before `B`), `L` (after `B`), and `X` (not held):

- A qualifying pull-request run at `L` is counted in the pull-request
  pipeline; a `push` run of `main.yml` at `B` in the `main` pipeline.
- A non-qualifying run at `L` is listed apart with each recorded reason.
- A qualifying run at `A` is listed apart: "its commit does not contain
  the baseline commit".
- A run at `X` is listed apart: "the repository does not hold its
  commit <X>; fetch it as tasks/README.md describes", and the recording
  fake history shows `is_ancestor` was never asked about `X`.
- A `push` run of another workflow is listed apart as neither a
  pipeline nor a scheduled-workflow run.
- A `schedule` run, and a `workflow_dispatch` run, of
  `runtime-pin-guard.yml` at `L` whose jobs all completed (one with a
  failure) count for its checks.
- A scheduled run at `L` with one job cancelled is counted, and also
  listed apart once, naming that job and its conclusion; a job with its
  conclusion not reported is named with the reason.
- A scheduled run at `A` that is not the inventory's
  `runtime_pin_guard_run` is listed apart and counts for no check.
- The inventory's `runtime_pin_guard_run`, a `workflow_dispatch` run at
  `A` with one job completed and one cancelled, counts for the completed
  job's checks and is listed apart for the other's, naming the job.
- A lane source run at `A` counts for its lanes only; a pipeline's check
  source run at `A`, and another run of the inventory's `runs` at `A`,
  count for that pipeline's checks only; each is listed apart for
  everything else.
- A lane source run at `X` still counts for its lanes, and is listed
  apart as not held.
- The baseline commit not held raises `BaselineCommitNotHeldError`.

**File**: `tests/unit/tasks/shared/baseline_coverage/test_observations.py` (new)

- Two ubuntu legs of one leaf give one lane whose references are their
  union and whose count is its size.
- `sole_leg_count`: a single leg with identities
  `PER_TEST_LINES_NOT_RECOGNISED` and count 12 gives 12; a single leg
  whose count is not reported gives that reading; two legs give a
  count not reported, whatever their counts.
- A lane whose single leg has identities `PER_TEST_LINES_NOT_RECOGNISED`
  and count 12 shows references not reported, with the reason, and
  count 12.
- A lane with a leg whose count is `LANE_DID_NOT_FINISH` shows its count
  not reported with that reason.
- A lane with two legs, one with identities not reported, shows its
  count not reported.
- A job whose lanes are `NO_JOB_LOG` shows nothing from that job and one
  reading not reported naming it and the reason; another job's lanes
  are still shown.
- A job whose OS is not reported shows neither its lanes nor its checks,
  with one reading not reported.
- A job whose tasks are not reported shows no checks, with one reading
  not reported, and its lanes are still shown.
- A job that did not run is passed over silently.
- Checks are `check_keys_of` of each readable job, each naming its job;
  the same check in two jobs names both.
- A step with command `NO_WORKFLOW_STEP` is a reading not reported on
  its job's OS; a `GITHUB_SUPPLIED_STEP` step is not.
- In a scheduled run, only completed jobs' checks are shown.
- For every `NotReportedReason`, a record with a job whose OS, tasks or
  lanes carry it is shown without `lane_references_of` or
  `check_keys_of` raising.

**File**: `tests/unit/tasks/shared/baseline_coverage/test_runs_shown.py` (new)

- `runs_shown` places each counted run's `RunShows` under its pipeline
  or scheduled workflow.
- A lane source run's `RunShows` holds only its lanes; a run of the
  inventory's `runs` that is not counted holds only its checks; the
  `runtime_pin_guard_run` holds only its completed jobs' checks.
- A run that is both a lane source and its pipeline's check source,
  before the baseline, appears once, with its lanes and its checks.
- The baseline `main` run, at `B`, counted and a source, appears once
  in `counted`; each reference it ran gives one sighting.
- `sightings_of_reference` draws on counted and source runs of the
  given pipeline only; `sightings_of_check` filters by place and OS and
  names the jobs; `has_counted_run` is false for a place with only
  source runs.
- `lane_counts` gives a later counted run `EXPECTED_COUNT`, and the
  baseline `main` run and an older lane source `BASELINE_COUNT`.
- A scheduled run with one job cancelled names, in
  `checks_not_counted`, each expected check no completed job ran, a
  check moved into its workflow among them; a job with tasks not
  reported does not make it raise.

#### 2. Code (green)

**File**: `tasks/shared/baseline_coverage/runs.py`

```python
@dataclass(frozen=True, slots=True)
class PipelineRun:
    record: CiRunRecord
    pipeline: Pipeline

@dataclass(frozen=True, slots=True)
class ScheduledRun:
    record: CiRunRecord
    workflow: ScheduledWorkflow

@dataclass(frozen=True, slots=True)
class RunApart:
    run: AttemptId
    reasons: tuple[str, ...]
    jobs_not_completed: tuple[str, ...]

@dataclass(frozen=True, slots=True)
class RunStandings:
    counted_pipeline_runs: tuple[PipelineRun, ...]
    counted_scheduled_runs: tuple[ScheduledRun, ...]
    lane_sources: Mapping[LaneKey, PipelineRun]
    check_runs: Mapping[Pipeline, tuple[PipelineRun, ...]]
    runtime_pin_guard: ScheduledRun | None
    apart: tuple[RunApart, ...]

def run_standings(
    records: Sequence[CiRunRecord],
    inventory: BaselineInventory,
    history: CommitHistory,
) -> RunStandings: ...
```

`check_runs` holds, per pipeline, the inventory's `runs` of that
pipeline that the set names, its `check_source` among them.

**File**: `tasks/shared/baseline_coverage/observations.py`

```python
@dataclass(frozen=True, slots=True)
class LaneShown:
    references: Reading[frozenset[TestReference]]
    count: Reading[int]

@dataclass(frozen=True, slots=True)
class ReadingNotReported:
    run: AttemptId
    job: str
    os: OperatingSystem | None
    subject: str
    reason: NotReportedReason

@dataclass(frozen=True, slots=True)
class Sighting:
    run: AttemptId
    place: Place
    os: OperatingSystem
    jobs: tuple[str, ...]

@dataclass(frozen=True, slots=True)
class RunShows:
    run: AttemptId
    lanes: Mapping[LaneKey, LaneShown]
    checks: Mapping[CheckKey, tuple[str, ...]]
    not_reported: tuple[ReadingNotReported, ...]

def sole_leg_count(legs: Sequence[LaneRecord]) -> Reading[int]: ...

def what_run_shows(run: PipelineRun | ScheduledRun) -> RunShows: ...

@unique
class LaneComparison(StrEnum):
    BASELINE_COUNT = "baseline count"
    EXPECTED_COUNT = "expected count"

@dataclass(frozen=True, slots=True)
class ComparedRun:
    shows: RunShows
    answers_for: frozenset[LaneKey]
    compared_with: LaneComparison

@dataclass(frozen=True, slots=True)
class RunsShown:
    counted: Mapping[Place, tuple[RunShows, ...]]
    sources: Mapping[Place, tuple[RunShows, ...]]
    checks_not_counted: Mapping[AttemptId, tuple[CheckKey, ...]]

    def sightings_of_reference(
        self, reference: TestReference, pipeline: Pipeline
    ) -> tuple[Sighting, ...]: ...
    def sightings_of_check(
        self, check: CheckKey, place: Place
    ) -> tuple[Sighting, ...]: ...
    def has_counted_run(self, place: Place) -> bool: ...
    def lane_counts(self, pipeline: Pipeline) -> tuple[ComparedRun, ...]: ...

def runs_shown(
    standings: RunStandings,
    expected_scheduled_checks: Mapping[
        ScheduledWorkflow, frozenset[CheckKey]
    ],
) -> RunsShown: ...
```

Each run appears once. A counted run is in `counted`, showing
everything; a source run that is not counted is in `sources`, its
`RunShows` the union of what its roles count for (D4), so no judgement
re-applies that rule. Any of the inventory's own runs, counted or not,
is compared with baseline counts, since it is the baseline itself.
`answers_for` is every pipeline lane for a counted run and the run's
own lanes for a lane source, so a source run is never judged for a
lane it does not supply.
`checks_not_counted` names, per partly completed scheduled run, each
expected check no completed job ran. `expected_scheduled_checks` is
built in Phase 6 from the inventory and the moves; Phase 3's tests pass
it directly.


`subject` is `"os"`, `"tasks"`, `"lanes"`, `"lane <leaf> identities"`,
`"lane <leaf> count"` or `"step <name> command"`.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter baseline_coverage` passes,
      having failed first.
- [x] Every existing CI timing test still passes:
      `mise run test:unit:tasks --filter ci_timing`.
- [x] `mise run build-system:check` exits 0.
- [x] `mise run` exits 0.

#### Manual Verification

- [x] Each apart reason reads as a sentence an operator can act on.

---

## Phase 4: Baseline references and named commits

### Overview

Judges every baseline reference: still runs, replaced or removed by a
gate change, removed or renamed by a named commit, or missing.

### Changes Required

#### 1. Tests first (red)

**File**: `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py` (new)

Against real git and jj repositories (the `repository` fixture pattern),
with baseline `B`, a later counted run's commit `R` descending from it,
and commits between:

- A commit after `B`, reachable from `R`, changing only `src/x.py`, is
  accepted, with its kind.
- A commit changing `tasks/a.py`, `.github/workflows/main.yml` or
  `mise.toml` is rejected as a CI change, naming the paths.
- A commit changing only `cli/mise.toml` or `cli/tasks/a.rs` is
  accepted.
- A merge whose first-parent diff touches `tasks/` is rejected; a merge
  whose second parent touched `tasks/` but whose first-parent diff does
  not is accepted.
- A commit reachable only from a run listed apart is rejected: "reachable
  only from runs that do not count: <runs>".
- A commit reachable from no run in the set is rejected.
- A commit that is `B` or an ancestor of `B` is rejected: "reachable
  from the baseline commit".
- A commit the repository does not hold is rejected: "not reachable:
  the repository does not hold it".
- With a run in the set whose commit is not held, an accepted
  `--removed` is still judged, and `is_ancestor` is never asked about
  that run's commit.

**File**: `tests/unit/tasks/shared/baseline_coverage/test_references.py` (new)

Over in-memory records and a fake history:

- **Still runs.** A reference found in a counted pull-request run still
  runs, naming the run. A test found on ubuntu only in a pull-request
  run and on macOS only in a `main` run: both references still run,
  each naming its run.
- **Not found.** An identity absent from its lane is missing, "not
  found", with the OSes its test was found on in the set.
- **macOS.** A test found only on ubuntu: its macOS reference is
  missing.
- **Not qualifying.** A reference found only in a non-qualifying run is
  missing, and the run is listed apart.
- **Not reported.** A lane whose identities are not reported in the only
  counted run: each of its references is missing, naming the lane, the
  run and the reason; found in another counted run, it still runs. A
  job whose lanes are not reported: its references are missing with
  that reading.
- **Removed.** An entry removing a reference everywhere: removed by a
  gate change, naming the entry. Removing a macOS reference from pull
  requests only: still runs, naming the entry and the `main` run, when a
  counted `main` run ran it on macOS; otherwise missing.
- **Replaced.** Replaced everywhere and the replacement found: replaced
  by a gate change, naming the entry, the replacement and its run. The
  replacement absent: missing, naming the replacement expected. Two
  replacements found in different counted runs: replaced. One of the two
  absent: missing, naming that one. Replaced in pull requests only with
  the replacement found in a pull-request run: replaced only if a
  counted `main` run still runs the reference; otherwise missing. A
  replacement found in a `main` run only does not satisfy a
  pull-request replacement.
- **Named commits.** An accepted `--removed`: removed by a named
  commit, with the commit. An accepted `--renamed`: renamed by a named
  commit. A rejected one: missing, with the commit's reason, even when
  a counted run still runs the reference.
- **One pipeline.** A reference of a pull-request-only lane removed
  `in pull request`: removed by a gate change. Replaced `in pull
  request` with the replacement found: replaced. Neither needs a
  `main` run.
- **No counted run.** A `main`-only reference with no counted `main`
  run in the set: missing, "no counted run of push to main in the set".
- **Source runs.** A lane source run at a commit before the baseline:
  its lanes' references are found in it; a reference of another lane in
  it is not. With only that run of `main` in the set, a `main`
  reference of another lane is missing, "no counted run of push to main
  in the set".
- Every inventory reference appears in the judgement exactly once.

#### 2. Code (green)

**File**: `tasks/shared/baseline_coverage/named_commits.py`

```python
@dataclass(frozen=True, slots=True)
class NamedCommitJudgement:
    named: NamedCommit
    accepted: bool
    reason: str | None

def judge_named_commits(
    named: Sequence[NamedCommit],
    standings: RunStandings,
    all_runs: Sequence[CiRunRecord],
    baseline_commit: str,
    history: CommitHistory,
) -> tuple[NamedCommitJudgement, ...]: ...

def is_ci_change(paths: Iterable[str]) -> bool: ...
```

**File**: `tasks/shared/baseline_coverage/accounting.py`

```python
@unique
class Accounting(StrEnum):
    STILL_RUNS = "still runs"
    REPLACED_BY_GATE_CHANGE = "replaced by a gate change"
    REMOVED_BY_GATE_CHANGE = "removed by a gate change"
    MOVED_BY_GATE_CHANGE = "moved by a gate change"
    REMOVED_BY_NAMED_COMMIT = "removed by a named commit"
    RENAMED_BY_NAMED_COMMIT = "renamed by a named commit"
    NOT_RUN_AT_BASELINE = "not run at the baseline"
    MISSING = "missing"
```

**File**: `tasks/shared/baseline_coverage/references.py`

```python
@dataclass(frozen=True, slots=True)
class ReplacementSighting:
    replacement: TestReference
    sightings: tuple[Sighting, ...]

@dataclass(frozen=True, slots=True)
class ReferenceJudgement:
    reference: TestReference
    accounting: Accounting
    sightings: tuple[Sighting, ...]
    entries: tuple[str, ...]
    replacements: tuple[ReplacementSighting, ...]
    named_commit: NamedCommitJudgement | None
    reasons: tuple[str, ...]
    found_on: tuple[OperatingSystem, ...]

def judge_references(
    inventory: BaselineInventory,
    ledger: GateChangeLedger,
    named: Sequence[NamedCommitJudgement],
    shown: RunsShown,
) -> tuple[ReferenceJudgement, ...]: ...
```

The rule, per reference:

1. Named by a commit: accepted gives the named-commit accounting;
   rejected gives missing with the commit's reason.
2. Otherwise `removed` is the union of the scopes `ledger.removals_of`
   gives, `replaced` the union of those `ledger.replacements_of` gives,
   and `residual` its `baseline_pipelines` less both. For each pipeline
   in `replaced`, every replacement whose item includes it must be
   found in a counted run of that pipeline, or the reference is missing
   naming each replacement not found.
3. If `residual` holds both pipelines, the reference must be sighted in
   either; if one, in that one. A sighting is from a counted run or its
   lane source run of that pipeline. With neither a counted run of a
   needed pipeline nor the lane's source run of it in the set, the
   reason is "no counted run of <pipeline> in the set". If `residual` is empty, nothing more is needed.
4. The accounting is replaced by a gate change when any replacement was
   required and found, else removed by a gate change when `residual` is
   empty, else still runs, naming any entry that removed it somewhere.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter baseline_coverage` passes,
      having failed first.
- [x] `mise run build-system:check` exits 0.
- [x] `mise run` exits 0.

#### Manual Verification

- [x] The rule above reads the same as the work item's "What the
      coverage check decides" for references; any divergence is a test
      gap to fix before merging.

---

## Phase 5: Lane counts

### Overview

Compares each lane's count in each counted pipeline run with its
expected count for that run's pipeline.

### Changes Required

#### 1. Tests first (red)

**File**: `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py` (new)

- **The worked example.** A lane with baseline count 10 and three
  entries, each everywhere: one removing one of its references, one
  replacing another with a replacement in another lane, one replacing a
  reference of another lane with a new replacement in this lane; plus an
  accepted `--removed` and a `--renamed` reference. The expected count
  is 8 in both pipelines; a run counting 8 passes; one counting 7 is
  fallen, naming the lane, its OS, the run, 7 and 8.
- Two entries mapping the same new replacement identity into the lane
  add it once. A replacement that is itself a baseline reference is not
  added.
- A rejected `--removed` does not lower the expected count.
- A pull-request-only removal of a macOS reference lowers the expected
  count by one for pull-request runs and not for `main` runs. A
  pull-request-only replacement raises its own lane's expected count
  for pull-request runs only.
- A pull-request-only lane with baseline count N: a counted
  pull-request run counting N-1 is fallen.
- A pull-request run that did not run a lane the pull-request pipeline
  ran: the lane is fallen at count 0, unless an entry lists the lane
  removed from pull requests. Listed `some runs`: a run without it is
  not listed, a run with it below expected is. Listed `every run`: a run
  with it below expected is not listed. A lane whose `ran_only_in` is
  not empty: a run without it is not listed.
- A lane whose count is not reported in a counted run is fallen in that
  run, with the reason.
- A lane source run before the baseline: its lanes are compared with
  their baseline counts, even when an entry maps a new replacement into
  the lane; other lanes in it are not compared.
- A lane not in the run's pipeline in the inventory is not compared.
- The baseline `main` run, with an entry mapping a new replacement into
  one of its lanes, is compared with the baseline count and passes.
- A counted run with a job on the lane's OS whose lanes are not
  reported: each pipeline lane on that OS absent from the run is fallen
  with that reason, whether or not an entry lists it `some runs`, unless
  an entry removes it `every run` or its `ran_only_in` is not empty.
- A run of the inventory's `runs` that is no lane's source and is not
  counted: no lane is fallen in it, since it answers for no lane.
  A lane absent from a run is compared only when the run's
  `answers_for` holds it: every pipeline lane for a counted run, its
  own lanes for a lane source.

#### 2. Code (green)

**File**: `tasks/shared/baseline_coverage/lane_counts.py`

```python
@dataclass(frozen=True, slots=True)
class FallenLane:
    lane: LaneKey
    run: AttemptId
    pipeline: Pipeline
    count: Reading[int]
    expected: int

def expected_count(
    lane: LaneKey,
    pipeline: Pipeline,
    inventory: BaselineInventory,
    ledger: GateChangeLedger,
    named: Sequence[NamedCommitJudgement],
) -> int: ...

def fallen_lanes(
    inventory: BaselineInventory,
    ledger: GateChangeLedger,
    named: Sequence[NamedCommitJudgement],
    shown: RunsShown,
) -> tuple[FallenLane, ...]: ...
```

`expected_count` is the baseline count, less the set of the lane's
references that `ledger.removals_of` or `ledger.replacements_of` covers
in the pipeline or an accepted `--removed` names, plus the set
`ledger.replacements_into(lane, pipeline)` gives, less baseline
references. A run that counts only as the lane's source is the baseline
itself, so it is compared with the baseline count.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter baseline_coverage` passes,
      having failed first.
- [x] `mise run build-system:check` exits 0.
- [x] `mise run` exits 0. (Exited 0 on 2026-12-22, in 700.6 s, once
      the stack was rebased onto the `main` holding the parse5 fix.)

#### Manual Verification

- [x] The worked example's arithmetic matches the work item's criterion
      by hand.

---

## Phase 6: Baseline checks

### Overview

Judges every baseline check: still runs, removed or moved by a gate
change, not run at the baseline, or missing.

### Changes Required

#### 1. Tests first (red)

**File**: `tests/unit/tasks/shared/baseline_coverage/test_checks.py` (new)

Where a case says a run is listed apart naming a check, it asserts on
`runs_shown(standings, expected_scheduled_checks(...)).checks_not_counted`.

- A check no counted run of its places ran on its OS is missing.
- Removed from everywhere it ran: removed by a gate change. Removed from
  pull requests only: still runs, naming the entry and the `main` run,
  when a counted `main` run ran it; otherwise missing.
- Moved to `runtime-pin-guard.yml`: moved by a gate change when a
  counted run of that workflow ran it; otherwise missing, naming where
  it was expected. Moved from ubuntu to macOS: moved when a counted run
  ran it on macOS; otherwise missing naming macOS. Moved to a scheduled
  workflow plus `main`: missing unless counted runs of both ran it.
  Moved to `policy-schedule.yml`: moved when a counted run of that
  workflow ran it; a run of it whose job running the check did not
  complete is listed apart naming the check.
- A check marked not run, and run by nothing in the set: not run at the
  baseline, with the marker's reason and place, never missing. A check
  run in pull requests and marked not run on `main`, removed from pull
  requests: removed by a gate change.
- A check whose mise task now runs in a differently named job on the
  same OS still runs, naming the new job. A step-command check is
  matched by its command and is missing when the command differs in
  every counted run.
- A check found only on another OS, with no entry, is missing.
- A scheduled run whose job running the check completed with a failure:
  the check still runs. A scheduled run whose job running the check did
  not complete: it does not count for that check, and is listed apart
  naming the check and the job. No counted scheduled run:
  each scheduled-workflow check is missing, "no counted run of
  runtime-pin-guard.yml in the set".
- A scheduled run in which the job running check A completed and the
  job running check B did not: A still runs in it; the run is listed
  apart for B, with the job.
- A check source run before the baseline: the checks the inventory takes
  from it are found in it, and no reference or lane count is. Another
  run of the inventory's `runs` before the baseline, holding a check
  the check source run lacks: the check still runs, found in it.
- A missing check lists each reading not reported that could hide it:
  a job on its OS, or of unknown OS, with tasks not reported; for a
  step-command check, a step on its OS with command not reported.
- Every inventory check appears in the judgement exactly once.
- `expected_scheduled_checks`: the inventory's `runtime-pin-guard.yml`
  checks, plus a check moved into `policy-schedule.yml`, less one
  removed from `runtime-pin-guard.yml`.

**File**: `tests/unit/tasks/shared/baseline_coverage/test_coverage.py` (new)

- `holds` is false for a coverage with only a missing reference, only a
  missing check, only a fallen lane, only a malformed entry, or only a
  run not read, one case each.
- `holds` is true with only runs listed apart and a check not run at
  the baseline.
- `judge_coverage` over records and a fake history: a job with tasks
  not reported in a source run reaches `not_reported`; a check moved
  into a scheduled workflow whose job running it did not complete
  leaves that run listed apart naming it; a rejected `--removed` does
  not lower the expected count; a malformed entry and an `UnreadRun`
  reach `malformed` and `unread`, and `holds` is false. The moved check
  is named in `checks_not_counted` for that run, which the report's
  `Runs listed apart` reads.

#### 2. Code (green)

**File**: `tasks/shared/baseline_coverage/checks.py`

```python
@dataclass(frozen=True, slots=True)
class CheckJudgement:
    check: CheckKey
    accounting: Accounting
    sightings: tuple[Sighting, ...]
    entries: tuple[str, ...]
    destinations_not_found: tuple[CheckMove, ...]
    not_run: tuple[NotRun, ...]
    reasons: tuple[str, ...]

def expected_scheduled_checks(
    inventory: BaselineInventory, ledger: GateChangeLedger
) -> Mapping[ScheduledWorkflow, frozenset[CheckKey]]: ...

def judge_checks(
    inventory: BaselineInventory,
    ledger: GateChangeLedger,
    shown: RunsShown,
) -> tuple[CheckJudgement, ...]: ...
```

The rule, per check, with `places` its `baseline_places`:

1. `places` empty: not run at the baseline, with its markers.
2. Any move: moved by a gate change when every destination was found in
   a counted run of its place on its OS; otherwise missing, naming each
   destination not found.
3. Otherwise `removed` is the union of the places
   `ledger.check_removals_of` gives, and `residual` is `places` less `removed`.
   `residual` empty: removed by a gate change. Otherwise it must be
   found on its OS in a counted run of a place in `residual` (a check
   source run counting for it), or it is missing; found, it still runs,
   naming any removing entry.

**File**: `tasks/shared/baseline_coverage/coverage.py`

```python
@dataclass(frozen=True, slots=True)
class UnreadRun:
    run: str
    error: str

@dataclass(frozen=True, slots=True)
class Coverage:
    inventory: BaselineInventory
    standings: RunStandings
    unread: tuple[UnreadRun, ...]
    malformed: tuple[MalformedEntry, ...]
    named_commits: tuple[NamedCommitJudgement, ...]
    references: tuple[ReferenceJudgement, ...]
    checks: tuple[CheckJudgement, ...]
    fallen: tuple[FallenLane, ...]
    not_reported: tuple[ReadingNotReported, ...]
    checks_not_counted: Mapping[AttemptId, tuple[CheckKey, ...]]

    @property
    def holds(self) -> bool: ...

def judge_coverage(
    inventory: BaselineInventory,
    ledger: GateChangeLedger,
    named: Sequence[NamedCommit],
    records: Sequence[CiRunRecord],
    unread: Sequence[UnreadRun],
    history: CommitHistory,
) -> Coverage: ...
```

`holds` is false when any reference or check is missing, any lane is
fallen, any entry is malformed or any run was not read (D11).

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter baseline_coverage` passes,
      having failed first.
- [x] `mise run build-system:check` exits 0.
- [x] `mise run` exits 0. (Exited 0 on 2026-12-22, in 700.6 s, once
      the stack was rebased onto the `main` holding the parse5 fix.)

#### Manual Verification

- [x] The check rule reads the same as the work item's "Checks"
      paragraph.

---

## Phase 7: The report, the mapping and the JSON document

### Overview

Renders a `Coverage` as the text report, the text mapping and the
versioned JSON document.

### Changes Required

#### 1. Tests first (red)

**File**: `tests/unit/tasks/shared/baseline_coverage/test_coverage_report.py` (new)

- A literal golden report, for a coverage holding one of each finding,
  with these sections in order, each `<heading>: none` when empty, as
  `comparison_report.py` does:
  - the header, naming the inventory, its baseline commit and the
    ledger;
  - `Runs counted`;
  - `Runs listed apart`, each with its reasons, and for a scheduled run
    the checks it does not count for and the jobs;
  - `Runs not read`;
  - `Malformed gate-change entries`, as `<entry>: <field>: <problem>`;
  - `Named commits`, each kind, reference, commit, and accepted or the
    reason;
  - `Readings not reported`;
  - `Missing references`, with reasons and the OSes found on;
  - `Missing checks`, with reasons;
  - `Fallen lane counts`, as `<leaf> on <os> in run <run>: <count>
    below <expected>`, or `not reported (<reason>)`;
  - `Checks not run at the baseline`, with each marker's reason;
  - `Coverage: holds`, or `Coverage: lost` followed by the number of
    missing references, missing checks, fallen lanes, malformed entries
    and runs not read.
- Within each section, items sort by reference or key text, then
  pipeline, scheduled workflow and OS in their declared orders; the
  fixture holds two values in each multi-valued field to pin that, and
  a different number of each finding, so the tally pins each count.
- With the mapping, a literal golden `Mapping` section follows: every
  reference, then every check, once, each with its accounting and the
  runs and OSes where it still runs (and jobs, for checks), or the
  entry, replacements or commit that accounts for it. A fixture
  exercising every `Accounting` shows each.
- A reference removed from pull requests only and run by a counted
  `main` run is `still runs`, naming that run and that entry.

**File**: `tests/unit/tasks/shared/baseline_coverage/test_coverage_document.py` (new)

- `coverage_document(coverage, sources, mapping=True)` has `schema_version: 1`,
  lists exactly the inventory's references and checks, each once, by
  text form, with the same accounting as the text mapping.
- Built from the golden report's all-sections fixture, with and
  without the mapping, each section's items equal the text report's;
  without the mapping, `mapping` is `null`.
- `parse_coverage_document(coverage_document_text(…))` round-trips, and
  `schema_version: 2` is refused.

#### 2. Code (green)

**File**: `tasks/shared/baseline_coverage/coverage_report.py`

`coverage_report(coverage, sources, *, mapping: bool) -> str`, where
`sources` is a `CoverageSources(inventory: Path, ledger: Path)`,
defined in `coverage.py`, that the header names; `coverage_document`
takes it too.

**File**: `tasks/shared/baseline_coverage/coverage_document.py`

A frozen strict `RecordModel` tree, `CoverageDocument` with
`schema_version: Literal[1] = 1`, holding every section of the text
report as fields, references and checks by their text forms, readings
not reported with their reason text, and `mapping: CoverageMapping |
None`. `coverage_document_text(document) -> str` is
`model_dump_json(indent=2) + "\n"`, and
`parse_coverage_document(text) -> CoverageDocument` is
`CoverageDocument.model_validate_json`, raising pydantic's
`ValidationError` for another `schema_version`.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter baseline_coverage` passes,
      having failed first.
- [x] `mise run build-system:check` exits 0.
- [x] `mise run` exits 0. (Exited 0 on 2026-12-22, in 700.6 s, once
      the stack was rebased onto the `main` holding the parse5 fix.)

#### Manual Verification

- [x] The golden report reads clearly to someone deciding a gate
      change, without the code beside it.

---

## Phase 8: The task, saved-copy tests, fences and the README

### Overview

Wires `measure:check-coverage`, proves every acceptance criterion that
runs the task over synthetic saved copies through the real offline read
path, fences the task, and documents it.

### Changes Required

#### 1. Tests first (red)

**File**: `tests/unit/tasks/test_measure.py`, a `TestCheckCoverageTask`
class beside `TestCheckCiAccuracyTask`

Each test:

- writes synthetic saved copies with PP-1051's `saved_run` into a
  `tmp_path` copies root;
- builds a real git repository with `GitRepository`, whose commits the
  runs' `head_sha`s name (a baseline commit, later commits, a commit
  that changes `tasks/`, and so on);
- writes a fixture inventory with `write_inventory` and a fixture ledger
  holding gate-change entries in the template's syntax;
- calls `measure_module.check_coverage` with `--copies`, `--inventory`,
  `--ledger` and `--checkout`, monkeypatching
  `ci_timing_wiring.live_transport` with a transport that fails on any
  request unless the test says otherwise.

The scenarios:

- Every reference, check and lane still runs or is accounted for, by
  every kind of accounting: exit 0, `Coverage: holds`, stderr
  `API requests: 0`.
- One of each failure (a missing reference, a missing check, a fallen
  lane, a malformed entry): exit 1, each in the report.
- Runs listed apart and a check not run at the baseline only: exit 0.
- `--offline` with every copy saved: completes, `API requests: 0`.
  `--offline` with one copy missing: exit 1, the run named under "Runs
  not read", `API requests: 0`.
- A complete set without `--offline`: `API requests: 0`. A run with no
  saved copy, with a `RecordedTransport` answering it: it is read and
  the request count is the tool's.
- A run whose commit the repository does not hold: listed apart with
  that reason. `--removed` naming a commit not held: missing as not
  reachable.
- `--mapping` prints every reference and check once; `--json` prints a
  document with `schema_version: 1`; `--mapping --json` holds both.
- With no `--inventory` or `--ledger`, the task reads
  `meta/measurements/PP-1014-baseline-inventory.json` and
  `meta/measurements/PP-1014-experiment-ledger.md` under
  `REPO_ROOT` (monkeypatched to a temporary tree holding both).
- No `--run`, an unreadable inventory, an unreadable ledger, a
  malformed `--removed`, and a baseline commit the checkout does not
  hold each exit 1 with the named error, and stderr holds its remedy:
  the `--run` hint, and for the baseline commit the README fetch
  pointer.
- A run with a job whose tasks are not reported: the report lists it
  under `Readings not reported`.
- The task's help keys are exactly its parameters.

**File**: `tests/unit/tasks/test_mise.py`

`measure:check-coverage` joins the set in
`test_the_measure_module_is_reached_by_at_least_one_task`.

**File**: `tests/unit/tasks/test_workflows.py`

`measure.check_coverage.body` joins `CI_TIMING_TASK_BODIES`.

**File**: `tests/unit/tasks/test_measure.py`

In `TestMeasureNamespaceDocs`, `test_the_coverage_check_is_documented`
asserts the README holds `mise run measure:check-coverage`,
`--removed '<leaf>|<os>|<identity>=<commit>'`, `--mapping`,
`jj git import` and `refs/pull/*/head`.

#### 2. Code (green)

**File**: `tasks/measure.py`

```python
@task(
    name="check-coverage",
    iterable=["run", "removed", "renamed"],
    help={
        "run": (
            "A run to judge: <run-id>, or <run-id>/<attempt>. Repeat once "
            "per run."
        ),
        "removed": (
            "A baseline reference an ordinary commit removed: "
            "<reference>=<commit>. Repeatable."
        ),
        "renamed": (
            "A baseline reference an ordinary commit renamed: "
            "<reference>=<commit>. Repeatable."
        ),
        "inventory": (
            "The baseline inventory (default "
            "meta/measurements/PP-1014-baseline-inventory.json)."
        ),
        "ledger": (
            "The experiment ledger whose gate changes apply (default "
            "meta/measurements/PP-1014-experiment-ledger.md)."
        ),
        "checkout": (
            "The jj or git checkout whose history is read (default the "
            "working repository)."
        ),
        "offline": "Read saved copies only; make no request.",
        "copies": (
            "Read a preserved copies root instead of "
            ".accelerator-measure/ci/; it is never written to."
        ),
        "signatures": _SIGNATURES_HELP,
        "repository": (
            f"The repository the runs belong to (default "
            f"{DEFAULT_CI_REPOSITORY})."
        ),
        "mapping": (
            "Also print how every baseline test and check is accounted "
            "for."
        ),
        "json": "Print the versioned coverage document as JSON instead.",
    },
)
def check_coverage(
    context: Context,
    run: list[str] | None = None,
    removed: list[str] | None = None,
    renamed: list[str] | None = None,
    inventory: str | None = None,
    ledger: str | None = None,
    checkout: str | None = None,
    offline: bool = False,
    copies: str | None = None,
    signatures: str | None = None,
    repository: str = DEFAULT_CI_REPOSITORY,
    mapping: bool = False,
    json: bool = False,
) -> None:
    """Check a set of CI runs still covers the PP-1014 baseline inventory.

    Rebuilds each run's record from its saved copy, fetching what a copy
    lacks unless --offline, applies the ledger's gate changes and the
    named ordinary removals and renames, and lists every baseline test
    or check that no longer runs and every lane whose count fell. Exits
    1 when coverage is lost.
    """
    del context
    with counted_refusals() as transport:
        if not run:
            raise NoRunsNamedError
        sources = CoverageSources(
            inventory=_measurement(inventory, INVENTORY_FILE_NAME),
            ledger=_measurement(ledger, LEDGER_FILE_NAME),
        )
        baseline = read_inventory(sources.inventory)
        gate_changes = read_gate_changes(sources.ledger, baseline)
        named = [
            *(
                named_commit(OrdinaryChange.REMOVED, each, baseline)
                for each in removed or ()
            ),
            *(
                named_commit(OrdinaryChange.RENAMED, each, baseline)
                for each in renamed or ()
            ),
        ]
        records, unread = _records_and_unread(
            run, repository, transport, _copy_source(copies),
            offline=offline, signatures=_signatures(signatures),
        )
        coverage = judge_coverage(
            baseline,
            gate_changes,
            named,
            records,
            unread,
            baseline_coverage_wiring.live_history(
                Path(checkout) if checkout else REPO_ROOT
            ),
        )
        print(
            coverage_document_text(
                coverage_document(coverage, sources, mapping=mapping)
            )
            if json
            else coverage_report(coverage, sources, mapping=mapping),
            end="",
        )
        if not coverage.holds:
            raise Exit(code=1)
```

`_records_and_unread` reads each run with `record_for` in its own `try`,
as `check_ci_accuracy` does, giving `UnreadRun(reference, str(error))`
for a `CiTimingRefusedError`. `_measurement(path, name)` is
`Path(path)` when given, else `REPO_ROOT / MEASUREMENTS_RELATIVE / name`,
with `INVENTORY_FILE_NAME` from PP-1051's module and
`MEASUREMENTS_RELATIVE` as `measure.py` already imports it.
`LEDGER_FILE_NAME` is `"PP-1014-experiment-ledger.md"`, in
`gate_changes.py`. `NoRunsNamedError` joins `errors.py`, its remedy
"name at least one run with --run <run-id>[/<attempt>]". The module docstring's task list gains
`check-coverage`.

**File**: `mise.toml`

```toml
# Deliberately NOT in the aggregate `check`, the bare `default` task, or any
# workflow: an operator-run judgement of named CI runs against the baseline
# inventory, reading GitHub and the local history.
# See tasks/README.md#the-measure-namespace.
[tasks."measure:check-coverage"]
description = "Check named CI runs still cover the PP-1014 baseline inventory, applying the ledger's gate changes (network unless --offline, gh auth)"
depends = ["deps:install:python"]
run = "invoke measure.check-coverage"
```

**File**: `tasks/README.md`

- "### The measure namespace" names `measure:check-coverage` with the
  other CI timing tasks.
- "#### CI timing" opens with the right count of tasks, and gains a
  `##### Coverage against the baseline inventory` subsection at its
  end, after PP-1051's `##### Baseline inventory`, giving:
  - the command, with `--run`, `--removed`, `--renamed`, `--mapping`,
    `--json`, `--offline`, `--copies`, `--inventory`, `--ledger` and
    `--checkout`;
  - its inputs and their defaults, and that the inventory is read only
    through PP-1051's module;
  - the counting rules in brief: counted pipeline runs, scheduled runs
    and `workflow_dispatch` runs of them, and the inventory's source
    runs;
  - the gate-change item syntax, by reference to the ledger template;
  - the CI-change rule for `--removed`/`--renamed`, with a quoted
    example, `--removed '<leaf>|<os>|<identity>=<commit>'`, since
    reference text holds `|`;
  - the exit status (D11) and `API requests: <n>`;
  - that a gate-change author names later runs, since the inventory's
    source runs vouch for the baseline itself;
  - fetching pull-request head commits before running it. In a git
    checkout:

    ```bash
    git fetch origin '+refs/pull/*/head:refs/remotes/origin/pull/*'
    ```

    In a jj workspace, which has no `.git` of its own:

    ```bash
    git --git-dir="$(jj git root)" fetch origin \
      '+refs/pull/*/head:refs/remotes/origin/pull/*'
    jj git import
    ```

    `jj git fetch` does not fetch `refs/pull/*`, and `jj git import`
    makes the fetched commits visible to jj's revsets.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "baseline_coverage or test_mise or test_workflows or MeasureNamespaceDocs or CheckCoverageTask or test_experiment_ledger"`
      passes, having failed first.
- [x] `mise run check` exits 0.
- [x] `mise run` exits 0.
      (The bare `mise run` exited 0 on 2026-12-22, in 700.6 s, with the
      stack rebased onto PP-1051's branch, which holds the `main` with
      PP-1053's parse5 fix. No test failed and no file changed.)
- [x] `uv run invoke --help measure.check-coverage` lists every flag.

#### Manual Verification

- [x] With the network off, run the task over a scratch copies root and
      inventory written by the scenario tests' builders with
      `--offline`; it completes and prints `API requests: 0`.
      (Run through `mise run measure:check-coverage` over a set written by
      `saved_sets.saved_set`; the host's network was not switched off, and
      `API requests: 0` shows no request was made.)
- [x] In this jj workspace, run the README's jj fetch commands, then
      `jj log -r 'present(<a pull-request head sha>)'` shows the commit.
      (Run, verbatim, in a throwaway non-colocated `jj git clone` of the
      GitHub repository rather than this workspace, so nothing real
      changed: PR #280's head `8fc9e4b9…`, held by no branch, was absent
      before, still absent after the `git --git-dir="$(jj git root)"
      fetch` alone, and shown after `jj git import`. The git-checkout
      command was run in a throwaway full `git clone`: the head was
      absent before and held after. Here, `jj git root` resolves to the
      backing repository's `.git`, and a read-only
      `jj --ignore-working-copy log -r 'present(…)'` answers. Both clones
      were deleted.)
- [x] Once PP-1027 has committed the real inventory, and within about
      90 days of its earliest baseline run (or from PP-1029's preserved
      copies with `--copies`), run
      `mise run measure:check-coverage -- --run <baseline main> --run <each other lane source run> --run <each check source run> --run <the runtime-pin-guard.yml run>`
      with no path arguments: no missing reference, no missing check,
      no fallen lane, each not-run check listed as not run at the
      baseline, exit 0. This is the work item's first acceptance
      criterion. (Run on 2026-12-23 against PP-1027's committed
      inventory, format 2, offline from the operator's sealed copies:
      `--run 50716900970/1 --run 51046993132/7 --run 50624496037/1`,
      every source run the inventory names, reported `Coverage: holds`,
      the `release:` checks as not run at the baseline,
      `API requests: 0`, and exited 0.)

---

## Testing Strategy

### Unit tests

- **Template**: the seven fields, one example per list field, its stated
  syntax, and the examples parsed through PP-1051's text forms; then the
  whole example parsed by the ledger parser over a fixture inventory.
- **Parser**: every malformed shape names the entry and field.
- **Judgement**: each work-item criterion as a named test over
  in-memory records, fixture inventories built through PP-1051's model,
  and a fake history; named commits over real repositories.
- **Report and document**: literal goldens, the JSON round trip, and
  text-to-JSON parity on the mapping.

### Integration and task tests

- The task over synthetic saved copies written by PP-1051's saved-run
  builder and read through `record_for` with a read-only source, real
  git repositories, fixture inventories written with `write_inventory`,
  and fixture ledgers in the template's syntax.
- The `API requests` count, offline and online.
- The fences and the README assertions.

### Manual testing steps

1. Copy the template example into a scratch ledger's `## Gate changes`
   and run the task over a fixture inventory holding its references and
   checks; no malformed entry is listed.
2. Break one item and see the entry and field named.
3. In a jj workspace, fetch a pull request's head with the README
   commands and see the run counted rather than listed apart as not
   held.

## Performance Considerations

The real inventory holds about 20,000 identities per OS. Judgement is
set membership per reference across counted runs, linear in references
times runs. History calls are a few per run and per named commit, each
one subprocess. Rebuilding records from copies dominates, as for
`compare-ci`.

## Migration Notes

- The ledger's "Gate change" section is empty, so the template change
  migrates nothing.
- The coordinator records, in the items named in the work item's
  "Coordination actions", that gate-change entries use the new fields.
- PP-1051's shared module and the record fields it reads are a shared
  contract: a change on either side needs this check's tests run with
  it.

## Dependencies

- **PP-1051 Phase 1**, the shared inventory module, before Phase 1.
- **PP-1051 Phase 3**, before Phases 2-8: the test-side saved-run
  builder, and the ancestry methods below, which both items share
  instead of each adding an adapter.

### The ancestry methods PP-1051's Phase 3 must provide

On `JjHistory` and `GitHistory` in
`tasks/shared/build_measurement/history.py`, with no second adapter
anywhere:

- `has_commit(commit: str) -> bool`: true exactly when the repository
  holds the commit.
- `is_ancestor(ancestor: str, descendant: str) -> bool`: true exactly
  when `ancestor` is `descendant` or one of its ancestors through any
  parent, so a merge's second parent is an ancestor of the merge.
- Both take full commit SHAs, run through the adapter's existing `run`
  (`checked_run` by default), and answer both ways with exit 0 by
  whether stdout is empty, using only the read-only subcommands the
  adapters already issue (`log` for jj, `rev-list` for git): the
  commands in Key Discoveries.
- Any failing command, including a root that is not a repository,
  raises `HistoryError`. PP-1051 maps it to its own
  `UnreadableAncestryError` in its wiring; PP-1049 maps it to
  `UnreadableHistoryError` in `RefusingHistory`.
- Tested in `tests/unit/tasks/shared/build_measurement/test_history.py`
  over the existing jj and git `repository` fixture: a held commit, a
  well-formed absent SHA, ancestor, self, a merge's second parent, a
  sibling branch, a non-repository root raising `HistoryError`, and
  `test_the_adapters_only_issue_read_only_commands` calling both
  methods with its allowed subcommand set unchanged.

## References

- Work item: `meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`
- Codebase research: `meta/research/codebase/2026-12-21-PP-1049-coverage-check-against-the-baseline-inventory.md`
- PP-1051 plan, "Shared Module API", D9-D13, D18 and Migration Notes:
  `meta/plans/2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator.md`
  (in the `pp-1051` workspace)
- PP-1020 plan, Decision Log D12, D13, D29, D51-D52, D85-D87:
  `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md`
- PP-1015 plan, D24-D25: `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
- Patterns: `tasks/measure.py:3920-4169` (`counted_refusals`,
  `compare_ci`, `check_ci_accuracy`);
  `tasks/shared/build_measurement/history.py`;
  `tasks/shared/ci_timing/comparison_report.py` (report sections);
  `tests/unit/tasks/shared/build_measurement/repositories.py`;
  `tests/unit/tasks/shared/ci_timing/doubles.py:416-587`.

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: A gate change's list fields hold one-line sub-bullet items, split at spaces

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - keep "Baseline tests its replacements cover" as free prose
  - a structured block (YAML or a table) inside each entry
- **Why**: reference and check key text never holds whitespace, so a
  single line split at spaces is enough to parse, and an entry still
  reads as the ledger's other bold-field bullets. Each list field states
  its item syntax in its placeholder and gives one example item, so an
  author copies a sample that parses.
- **Cost**: a long reference makes a long line that must not wrap; an
  item continued onto a second line is malformed.
- **Enforced at**:
  - `meta/measurements/PP-1014-experiment-ledger.md` — `- **Baseline references replaced**: <one item a line per replacement,`
  - `meta/measurements/PP-1014-experiment-ledger.md` — `list field's placeholder with nothing and its example with your items, one`
  - `tests/unit/tasks/test_experiment_ledger.py` — `GATE_CHANGE_SYNTAX_WORDS = {`
- **Pinned by**:
  - `tests/unit/tasks/test_experiment_ledger.py::test_each_gate_change_list_field_gives_one_example_item`
  - `tests/unit/tasks/test_experiment_ledger.py::test_each_gate_change_list_field_states_its_item_syntax`

### D2: The template test parses the examples' tests and checks at their token positions

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: find the replacement as the token after the first
  `by` anywhere in the item
- **Why**: a reference written with an unescaped space splits into two
  tokens and its first half still parses; requiring `by` as the second
  token catches it, as a mutation of the example showed.
- **Cost**: only the reference and check tokens are parsed until the
  gate-change parser reads whole items; the lane example is not checked
  against `LaneKey` here.
- **Enforced at**: `tests/unit/tasks/test_experiment_ledger.py` — `assert by == "by"`
- **Pinned by**: `tests/unit/tasks/test_experiment_ledger.py::test_the_gate_change_examples_name_tests_and_checks_in_their_text_forms`

### D3: A malformed gate-change entry is a finding, and its well-formed fields still apply

- **Decided in**: plan
- **Status**: active
- **Alternatives**: refuse the whole ledger at the first malformed entry
- **Why**: an author sees every problem of every entry in one run, and
  what a malformed entry fails to account for is still reported.
- **Cost**: the judgement runs over a ledger known to be wrong, so its
  other findings may be noise until the entry is fixed.
- **Enforced at**: `tasks/shared/baseline_coverage/gate_changes.py` — `self.malformed.append(MalformedEntry(self.entry, name, problem))`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_gate_changes.py::test_a_malformed_field_is_named_and_the_others_still_parse`

### D4: The well-formed items of a malformed field apply; a continued item does not

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - drop every item of a field that holds a malformed item
  - apply the first line of an item continued onto a second line
- **Why**: one bad item should not hide what its siblings account for;
  a continued item's first line may parse to a narrower meaning than its
  author wrote, such as a scope cut short.
- **Cost**: a field can be partly applied, so the report must be read
  with its malformed findings.
- **Enforced at**: `tasks/shared/baseline_coverage/gate_changes.py` — `if lines.continued:`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_gate_changes.py::test_the_well_formed_items_of_a_malformed_field_still_apply`
  - `tests/unit/tasks/shared/baseline_coverage/test_gate_changes.py::test_an_item_continued_onto_a_second_line_is_not_applied`

### D5: A check's everywhere is resolved to its baseline places when the item is parsed

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep `everywhere` as a marker the judgements resolve
- **Why**: the judgements read scopes only through the ledger's queries,
  so no judgement re-derives what everywhere means.
- **Cost**: the parser needs the inventory, so a ledger cannot be parsed
  without one.
- **Enforced at**: `tasks/shared/baseline_coverage/gate_changes.py` — `check.key, _places(scope, baseline_places(check)), entry`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_gate_changes.py::test_everywhere_for_a_check_is_every_place_it_ran_at_the_baseline`

### D6: main.yml is written as its pipelines, never as a scheduled workflow

- **Decided in**: plan
- **Status**: active
- **Alternatives**: accept `main.yml` as a place meaning both pipelines
- **Why**: one spelling per place keeps scopes comparable, and the
  pipelines are what the inventory records.
- **Cost**: an author who writes `main.yml` gets a malformed finding.
- **Enforced at**: `tasks/shared/baseline_coverage/places.py` — `if name == _PIPELINE_WORKFLOW_NAME:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_places.py::test_the_pipelines_workflow_is_no_scheduled_workflow`

### D7: A lane item's leaf is read back with unquote and must be as escaped_field writes it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - import PP-1051's private `_unescaped`
  - parse the lane as a test reference with a dummy name
- **Why**: only `escaped_field` is public; decoding with `unquote` and
  comparing with `escaped_field`'s output refuses every non-canonical
  spelling, malformed escapes included, without reaching into PP-1051's
  internals.
- **Cost**: two decoders of the same form exist; they agree only through
  the round-trip check.
- **Enforced at**: `tasks/shared/baseline_coverage/gate_changes.py` — `canonical = f"{escaped_field(leaf)}|{os}"`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_gate_changes.py::test_a_malformed_field_is_named_and_the_others_still_parse`

### D8: The coverage check reads history through PP-1051's adapters, refusing as UnreadableHistoryError

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - an ancestry adapter of the coverage package's own
  - reuse PP-1051's `live_ancestry`, which lacks `changed_paths`
- **Why**: one set of ancestry methods serves both items; the coverage
  package's own port adds `changed_paths`, and its refusal is a
  `CiTimingRefusedError` that `counted_refusals()` maps to exit 1.
- **Cost**: two thin wrappers over the same adapters, one per package.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/history_refusals.py` — `class RefusingHistory:`
  - `tasks/shared/baseline_coverage/wiring.py` — `return RefusingHistory(JjHistory(root) if kind.is_jj else GitHistory(root))`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_history_refusals.py::test_a_history_that_cannot_be_read_is_refused_naming_the_command`
  - `tests/unit/tasks/shared/baseline_coverage/test_imports.py::test_only_wiring_imports_the_history_adapters_and_their_refusals`

### D9: A named commit is a full SHA after the argument's last equals sign

- **Decided in**: plan
- **Status**: active
- **Alternatives**: accept any revision and resolve it through jj or git
- **Why**: identities may hold `=`, and a full SHA keeps every revset or
  revision expression away from jj and git.
- **Cost**: an operator must look up the full SHA.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/named_commits.py` — `text, separator, commit = argument.rpartition("=")`
  - `tasks/shared/baseline_coverage/named_commits.py` — `if not re.fullmatch(COMMIT_SHA_PATTERN, commit):`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_named_commits.py::test_a_reference_holding_an_equals_sign_splits_at_the_last_one`
  - `tests/unit/tasks/shared/baseline_coverage/test_named_commits.py::test_an_unreadable_argument_is_refused_naming_it`

### D10: A run is classified by its workflow file and event, never by branch

- **Decided in**: plan
- **Status**: active
- **Alternatives**: classify by the run's branch as well
- **Why**: `main.yml` triggers only on `push` to `main` and on
  `pull_request`, so the event names the pipeline; the record holds no
  branch.
- **Cost**: a future trigger on `main.yml` would be read as a pipeline
  run until the rule changes.
- **Enforced at**: `tasks/shared/baseline_coverage/runs.py` — `def _classified(record: CiRunRecord) -> ClassifiedRun | None:`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_runs.py::test_a_push_run_of_another_workflow_is_apart_as_no_run_of_a_place`
  - `tests/unit/tasks/shared/baseline_coverage/test_runs.py::test_a_scheduled_run_whose_jobs_all_completed_is_counted`

### D11: Ancestry is asked only about held commits; a baseline not held refuses

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let ancestry fail on a commit not held and refuse
  the whole check
- **Why**: a pull request's head is often not fetched; naming it among
  the runs listed apart, with the fetch remedy, lets the rest of the
  set be judged. Without the baseline commit nothing can be judged.
- **Cost**: a run not fetched counts for nothing until it is fetched.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/runs.py` — `if not self.history.has_commit(record.head_sha):`
  - `tasks/shared/baseline_coverage/runs.py` — `raise BaselineCommitNotHeldError(`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_runs.py::test_a_run_whose_commit_is_not_held_is_apart_and_its_ancestry_unasked`
  - `tests/unit/tasks/shared/baseline_coverage/test_runs.py::test_the_baseline_commit_not_held_is_refused_naming_the_remedy`

### D12: The inventory's source runs count for what the inventory takes from them, whatever their commit or qualification

- **Decided in**: plan
- **Status**: active
- **Alternatives**: judge source runs by the counted-run rules alone
- **Why**: the baseline was read from them; judging them again against
  today's qualification or history could only report the baseline as
  missing from itself.
- **Cost**: a set made only of source runs judges the baseline against
  itself, so it passes trivially for what they supply.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/runs.py` — `lane_sources={`
  - `tasks/shared/baseline_coverage/observations.py` — `def _source_runs(`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_runs.py::test_the_inventorys_source_runs_before_the_baseline_keep_their_roles`
  - `tests/unit/tasks/shared/baseline_coverage/test_runs_shown.py::test_each_source_run_not_counted_shows_only_what_it_counts_for`

### D13: A scheduled run counts for what its completed jobs ran, and is listed apart for the rest

- **Decided in**: plan
- **Status**: active
- **Alternatives**: count a scheduled run only when every job completed
- **Why**: scheduled workflows never qualify, and a failed job still ran
  its checks; a cancelled job's checks are named, not silently lost.
- **Cost**: the same run is both counted and listed apart.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/observations.py` — `if job.ran and (job.completed or not scheduled)`
  - `tasks/shared/baseline_coverage/runs.py` — `for job in jobs_not_completed(record)`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_runs.py::test_a_scheduled_run_with_jobs_not_completed_is_counted_and_apart_once`
  - `tests/unit/tasks/shared/baseline_coverage/test_observations.py::test_a_scheduled_run_shows_only_its_completed_jobs_checks`
  - `tests/unit/tasks/shared/baseline_coverage/test_runs_shown.py::test_a_partly_completed_scheduled_run_names_the_checks_it_does_not_count`

### D14: A lane of several legs with identities not reported has no count

- **Decided in**: plan
- **Status**: active
- **Alternatives**: add the legs' recorded counts
- **Why**: a test that ran on more than one leg would be counted twice.
- **Cost**: such a lane is fallen in that run, though its tests may all
  have run.
- **Enforced at**: `tasks/shared/baseline_coverage/observations.py` — `def sole_leg_count(legs: Sequence[LaneRecord]) -> Reading[int]:`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_observations.py::test_several_legs_give_no_count_whatever_their_counts`
  - `tests/unit/tasks/shared/baseline_coverage/test_observations.py::test_several_legs_one_without_identities_leave_the_lane_uncounted`

### D15: A lane shown names the jobs that ran it, so a reference sighting names its jobs

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep `LaneShown` to references and count, as the
  plan drew it, and give reference sightings no jobs
- **Why**: `Sighting.jobs` is filled for checks; leaving it always empty
  for references would make the report name a run but not where in it
  a test ran.
- **Cost**: one more field on `LaneShown`.
- **Enforced at**: `tasks/shared/baseline_coverage/observations.py` — `jobs=tuple(dict.fromkeys(leg.job for leg in lane_legs)),`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_observations.py::test_the_legs_of_one_lane_are_joined_and_counted_once_each`
  - `tests/unit/tasks/shared/baseline_coverage/test_runs_shown.py::test_the_counted_baseline_main_run_is_shown_once`

### D16: The standings carry each pipeline's baseline lanes, and the runs shown carry their compared runs

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - pass the inventory to `runs_shown` as well
  - derive `lane_counts` on each call from fields the plan listed
- **Why**: a counted run answers for every lane its pipeline ran at the
  baseline, which only the inventory knows; carrying it on
  `RunStandings` keeps `runs_shown(standings, expected_scheduled_checks)`
  as the plan and later phases call it, and the comparisons are worked
  out once.
- **Cost**: `RunStandings` holds one piece of the inventory beside how
  runs stand, and `RunsShown` gains a `compared_runs` field the plan did
  not list.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/runs.py` — `pipeline_lanes: Mapping[Pipeline, frozenset[LaneKey]]`
  - `tasks/shared/baseline_coverage/observations.py` — `compared_runs: Mapping[Pipeline, tuple[ComparedRun, ...]]`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_runs.py::test_the_standings_name_the_lanes_each_pipeline_ran_at_the_baseline`
  - `tests/unit/tasks/shared/baseline_coverage/test_runs_shown.py::test_the_inventorys_own_runs_are_compared_with_baseline_counts`

### D17: Runs are listed in the order the operator named them

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: list the inventory's own runs in the inventory's order
- **Why**: counted runs already follow the set's order; one order for
  every list keeps the report predictable.
- **Cost**: none beyond the choice.
- **Enforced at**: `tasks/shared/baseline_coverage/runs.py` — `run for attempt, run in by_attempt.items() if attempt in inventory_runs`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_runs_shown.py::test_each_source_run_not_counted_shows_only_what_it_counts_for`

### D18: A source run not counted reports readings only for the lanes it supplies

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: report every reading not reported in a source run
- **Why**: a source run counts only for what the inventory takes from
  it, so a reading of another lane could hide nothing the judgement
  asks of it.
- **Cost**: a reading not reported in a source run is not listed when it
  concerns a lane that run does not supply.
- **Enforced at**: `tasks/shared/baseline_coverage/observations.py` — `_what_run_shows(source.run, source.lanes or None)`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_runs_shown.py::test_a_source_run_reports_no_reading_of_lanes_it_does_not_supply`

### D19: A named commit is a CI change when its first-parent diff touches `.github/`, `tasks/` or the root `mise.toml`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: diff a merge against every parent
- **Why**: the first-parent diff is what the commit brought to the line
  the runs were built from, and `changed_paths` already reads it, merges
  included.
- **Cost**: a merge that brings a CI change from its second parent is
  judged by what it brought, so the same CI change can be accepted
  through a merge whose first parent already held it.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/named_commits.py` — `_CI_DIRECTORIES: Final = frozenset({".github", "tasks"})`
  - `tasks/shared/baseline_coverage/named_commits.py` — `return path in _CI_FILES or PurePosixPath(path).parts[0] in _CI_DIRECTORIES`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_a_commit_changing_ci_is_rejected_naming_the_paths`
  - `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_a_commit_changing_paths_only_named_like_ci_is_accepted`
  - `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_a_merge_is_judged_by_its_first_parent_diff`

### D20: A named commit must be reached from a counted pipeline run; a scheduled run does not reach it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: accept a commit reached from any counted run,
  scheduled runs included
- **Why**: the work item asks for a counted pipeline run's commit, and a
  reference is only ever found in pipeline runs, so a scheduled run
  shows nothing about whether the test it removed is gone.
- **Cost**: a counted scheduled run is named among the "runs that do not
  count" in the rejection, though it counts for checks.
- **Enforced at**: `tasks/shared/baseline_coverage/named_commits.py` — `attempt_id_of(run.record) for run in standings.counted_pipeline_runs`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_a_commit_reached_only_by_a_scheduled_run_is_rejected`

### D21: A CI change's rejection names only the CI paths, read by a private helper in place of `is_ci_change`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a public `is_ci_change(paths) -> bool`, as the plan
  drew it, with the reason naming every changed path
- **Why**: the reason must name the paths that make it a CI change, which
  a boolean cannot give; nothing outside the judgement asks the question.
- **Cost**: none beyond the plan's signature changing.
- **Enforced at**: `tasks/shared/baseline_coverage/named_commits.py` — `if ci_paths := _ci_paths_among(self.history.changed_paths(commit)):`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_a_commit_changing_ci_is_rejected_naming_the_paths`

### D22: A gate change's scope is read within the pipelines the reference ran in at the baseline

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: require a replacement in every pipeline its item
  names, as rule 2 reads literally
- **Why**: `everywhere` means both pipelines, so a reference of a
  pull-request-only lane replaced everywhere would otherwise need its
  replacement in a `main` run that never ran the reference.
- **Cost**: an item naming a pipeline the reference never ran in is
  silently narrowed rather than reported.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/references.py` — `if removal.pipelines & pipelines`
  - `tasks/shared/baseline_coverage/references.py` — `if replacement.pipelines & pipelines`
  - `tasks/shared/baseline_coverage/references.py` — `residual = pipelines.difference(`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_references.py::test_a_pull_request_only_reference_replaced_everywhere_needs_no_main_run`
  - `tests/unit/tasks/shared/baseline_coverage/test_references.py::test_a_removal_from_a_pipeline_the_reference_never_ran_in_is_not_named`

### D23: A reference still needed in both pipelines still runs when sighted in either

- **Decided in**: plan
- **Status**: active
- **Alternatives**: require a sighting in each pipeline the reference
  ran in at the baseline
- **Why**: the work item asks only that a counted run ran it; a test
  that a pull request ran on ubuntu and `main` ran on macOS is found on
  both OSes, as each pipeline's matrix allows.
- **Cost**: a reference that stopped running in one pipeline, with no
  entry saying so, is not reported while the other still runs it.
- **Enforced at**: `tasks/shared/baseline_coverage/references.py` — `if residual and not sightings:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_references.py::test_each_os_of_a_test_is_found_in_whichever_pipeline_ran_it`

### D24: A replacement must be found in a counted run; the residual reference may be sighted in a source run

- **Decided in**: plan
- **Status**: active
- **Alternatives**: accept a replacement sighted in a source run too
- **Why**: a replacement is new since the baseline, so only a run after
  it can show it; a source run counts only for what the inventory took
  from it.
- **Cost**: none beyond the choice.
- **Enforced at**: `tasks/shared/baseline_coverage/references.py` — `counted = {shows.run for shows in self.shown.counted.get(pipeline, ())}`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_references.py::test_a_reference_replaced_in_pull_requests_must_still_run_on_main`
  - `tests/unit/tasks/shared/baseline_coverage/test_references.py::test_a_lane_source_run_before_the_baseline_answers_only_for_its_lanes`

### D25: A missing reference names each reading not reported that could hide it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: name only that the reference was not found
- **Why**: a job whose OS or lanes, or a lane whose identities, are not
  reported on the reference's OS could have run it unseen; naming the
  run, job and reason tells the operator which copy to look at.
- **Cost**: a reference can carry several reasons, one per reading.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/references.py` — `subjects = {"os", "lanes", f"lane {lane.leaf} identities"}`
  - `tasks/shared/baseline_coverage/references.py` — `if reading.subject in subjects and reading.os in (lane.os, None)`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_references.py::test_a_lane_whose_tests_are_not_reported_leaves_its_references_missing`
  - `tests/unit/tasks/shared/baseline_coverage/test_references.py::test_a_job_whose_lanes_are_not_reported_leaves_its_references_missing`
  - `tests/unit/tasks/shared/baseline_coverage/test_references.py::test_a_job_whose_os_is_not_reported_leaves_its_references_missing`
  - `tests/unit/tasks/shared/baseline_coverage/test_references.py::test_a_missing_reference_names_no_reading_that_could_not_hide_it`
  - `tests/unit/tasks/shared/baseline_coverage/test_references.py::test_a_lane_source_run_not_reporting_its_lane_names_that_reading`

### D26: An accepted named commit outweighs a rejected one naming the same reference

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: let the first or last argument naming a reference win
- **Why**: an operator may name several commits for one reference while
  finding the right one; any accepted commit accounts for it, whatever
  the order of the arguments.
- **Cost**: the rejected commit's reason is not shown on that reference.
- **Enforced at**: `tasks/shared/baseline_coverage/references.py` — `if judgement.accepted or reference not in by_reference:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_references.py::test_an_accepted_named_commit_outweighs_a_rejected_one`

### D27: `Accounting` gains a member only when a judgement's test demands it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: define every accounting the plan lists in this phase,
  `moved by a gate change` and `not run at the baseline` included
- **Why**: only checks are moved or not run at the baseline, so no
  reference judgement can give either, and no test here demands them.
- **Cost**: the check judgement adds the two members it gives.
- **Enforced at**: `tasks/shared/baseline_coverage/accounting.py` — `class Accounting(StrEnum):`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_references.py::test_every_inventory_reference_is_judged_exactly_once`

### D28: A lane's expected count follows the gate changes and accepted removals of its pipeline, never a rename

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - subtract a `--renamed` reference as well
  - add every replacement mapped into the lane, baseline references
    included
- **Why**: a renamed test still runs and still counts, so a rename that in
  fact removed a test shows as a fallen count; a replacement that is
  already a baseline reference is already in the baseline count, and one
  identity mapped in by several entries runs once.
- **Cost**: a lane whose count rose for reasons no entry names is not
  reported, since only a fall is.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/lane_counts.py` — `if judgement.accepted and judgement.named.kind is OrdinaryChange.REMOVED`
  - `tasks/shared/baseline_coverage/lane_counts.py` — `added = ledger.replacements_into(lane, pipeline) - baseline_references`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_the_worked_example_expects_eight_in_either_pipeline`
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_new_replacement_named_by_two_entries_is_added_once`
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_replacement_that_is_a_baseline_reference_is_not_added`
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_rejected_removal_does_not_lower_the_expected_count`
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_pull_request_only_removal_lowers_only_pull_request_counts`
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_removal_on_one_os_does_not_lower_the_lane_on_another`

### D29: A run the inventory was read from is compared with the baseline count

- **Decided in**: plan
- **Status**: active
- **Alternatives**: compare every run with the expected count
- **Why**: the inventory's own runs are the baseline, so a gate change
  made since cannot show in them; comparing them with the expected count
  would report a lane a new replacement raised as fallen in the baseline
  itself.
- **Cost**: none beyond the choice.
- **Enforced at**: `tasks/shared/baseline_coverage/lane_counts.py` — `if compared.compared_with is LaneComparison.BASELINE_COUNT:`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_the_baseline_main_run_is_compared_with_baseline_counts`
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_lane_source_run_is_compared_with_baseline_counts_for_its_lanes`

### D30: A lane absent from a run counts zero unless it is removed from or run by only some of the pipeline's runs

- **Decided in**: plan
- **Status**: active
- **Alternatives**: compare only the lanes a run ran
- **Why**: a lane that stops running loses all its tests at once, which
  is the largest fall there is; an entry listing it `every run` takes it
  out of the comparison, and `some runs` or a lane the inventory marks as
  run by only some runs is compared only where it ran.
- **Cost**: an entry is needed for every lane a pipeline stops running,
  even when its references are accounted for elsewhere.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/lane_counts.py` — `return Reported(value=0)`
  - `tasks/shared/baseline_coverage/lane_counts.py` — `removal.extent is LaneRemovalExtent.EVERY_RUN`
  - `tasks/shared/baseline_coverage/lane_counts.py` — `if self.ledger.lane_removals_of(lane, pipeline):`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_lane_the_run_did_not_run_is_fallen_at_zero`
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_lane_removed_from_some_runs_may_be_absent_but_not_fall`
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_lane_removed_from_every_run_is_not_compared`
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_lane_that_ran_only_in_some_runs_may_be_absent_but_not_fall`

### D31: An absent lane a reading not reported could hide is fallen with that reading's reason

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - only a job on the lane's OS whose lanes are not reported hides it, as
    the plan listed
  - count a hidden lane zero, as an absent one
- **Why**: a job whose OS is not reported could have run any lane, as
  the reference judgement already holds; naming the reading tells the
  operator which copy to look at, and a `some runs` entry cannot excuse a
  lane that may have run unseen.
- **Cost**: one unreadable job leaves every absent lane of the run fallen,
  and only the first reading that could hide a lane is named.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/lane_counts.py` — `_READINGS_HIDING_A_LANE = frozenset({"os", "lanes"})`
  - `tasks/shared/baseline_coverage/lane_counts.py` — `if (hidden := _hiding_reading(compared, lane)) is not None:`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_job_whose_lanes_are_not_reported_leaves_lanes_on_its_os_fallen`
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_job_whose_os_is_not_reported_leaves_every_absent_lane_fallen`
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_job_whose_lanes_are_not_reported_hides_no_lane_on_another_os`
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_lane_whose_count_is_not_reported_hides_no_absent_lane`
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_lane_hidden_by_a_reading_falls_even_when_removed_from_some_runs`
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_hidden_lane_removed_from_every_run_is_not_fallen`
  - `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_hidden_lane_that_ran_only_in_some_runs_is_not_fallen`

### D32: A lane whose count is not reported is fallen in that run

- **Decided in**: plan
- **Status**: active
- **Alternatives**: pass over a lane whose count is not reported
- **Why**: a count that cannot be read cannot show the lane kept its
  tests, and the reason tells the operator why.
- **Cost**: a lane cut short by an unrelated failure is reported as
  fallen.
- **Enforced at**: `tasks/shared/baseline_coverage/lane_counts.py` — `return isinstance(count, NotReported) or count.value < expected`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_lane_counts.py::test_a_lane_whose_count_is_not_reported_is_fallen_with_the_reason`

### D33: A check not run anywhere at the baseline is not run at the baseline, whatever the set shows

- **Decided in**: plan
- **Status**: active
- **Alternatives**: judge it as still runs when a run in the set happens
  to run it
- **Why**: a not-run marker means the check is not expected to run, so
  nothing in the set can make it missing, and nothing need account for
  it.
- **Cost**: a check that starts running again after the baseline is still
  reported as not run at the baseline.
- **Enforced at**: `tasks/shared/baseline_coverage/checks.py` — `return self._not_run_at_baseline(check)`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_checks.py::test_a_check_not_run_at_the_baseline_is_never_missing`

### D34: A moved check is judged by its destinations alone, each on the move's OS

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - also require it, or accept it, where it ran at the baseline
  - match a destination on the check's baseline OS
- **Why**: a move says where the check runs now; a move to another OS is
  only kept when the check runs there, and a move to a schedule plus
  `main` needs both.
- **Cost**: a check moved but also still running where it was is missing
  until every destination runs it.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/checks.py` — `if moves := self.ledger.moves_of(check.key):`
  - `tasks/shared/baseline_coverage/checks.py` — `return move.check.model_copy(update={"os": move.os})`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_checks.py::test_a_check_moved_to_a_schedule_plus_main_needs_both`
  - `tests/unit/tasks/shared/baseline_coverage/test_checks.py::test_a_check_moved_to_another_os_is_found_only_on_that_os`

### D35: A move's destination must be found in a counted run; a source run does not show it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: accept a destination sighted in one of the inventory's
  source runs too
- **Why**: a move is new since the baseline, so only a run after it can
  show the check at its destination; a source run counts only for what
  the inventory took from it, as a replacement must be found in a counted
  run.
- **Cost**: none beyond the choice.
- **Enforced at**: `tasks/shared/baseline_coverage/checks.py` — `if sighting.run in counted`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_checks.py::test_a_moved_check_seen_only_in_a_source_run_is_not_moved`

### D36: The scheduled checks expected of a workflow follow the moves into and out of it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: expect only the inventory's checks of the workflow,
  less removals, plus moves into it, as the plan's test reads
- **Why**: a check moved out of `runtime-pin-guard.yml` is no longer
  expected there, so a partly completed run of it must not be listed
  apart for it; a check moved in is expected on the move's OS, the key
  its run would show.
- **Cost**: none beyond the choice.
- **Enforced at**: `tasks/shared/baseline_coverage/checks.py` — `if moves := ledger.moves_of(check.key):`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_checks.py::test_the_expected_scheduled_checks_follow_the_moves_and_removals`
  - `tests/unit/tasks/shared/baseline_coverage/test_checks.py::test_a_check_moved_out_of_a_scheduled_workflow_is_expected_where_it_went`

### D37: A check removal's scope is read within the places the check ran in at the baseline

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: name every removing entry, whatever places it names
- **Why**: as for references, an entry removing a check from a place it
  never ran in accounts for nothing, so naming it would mislead.
- **Cost**: an item naming a place the check never ran in is silently
  passed over rather than reported.
- **Enforced at**: `tasks/shared/baseline_coverage/checks.py` — `if removal.places & places`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_checks.py::test_a_removal_from_a_place_the_check_never_ran_in_is_not_named`

### D38: A missing check names each reading not reported that could hide it

- **Decided in**: plan
- **Status**: active
- **Alternatives**: name only that the check was not found
- **Why**: a job of unknown OS, or one on the check's OS with tasks not
  reported, could have run any check unseen, and a step on its OS with
  command not reported could have run a step-command check; naming each
  tells the operator which copy to look at.
- **Cost**: a check can carry several reasons, one per reading.
- **Enforced at**: `tasks/shared/baseline_coverage/checks.py` — `def _could_hide(reading: ReadingNotReported, check: CheckKey) -> bool:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_checks.py::test_a_missing_check_names_each_reading_that_could_hide_it`

### D39: Coverage holds unless something is missing, fallen, malformed or not read

- **Decided in**: plan
- **Status**: active
- **Alternatives**: also fail on runs listed apart, or on checks not run
  at the baseline
- **Why**: runs listed apart and checks not run at the baseline are
  information; only a loss the ledger and named commits do not account
  for, or a ledger or run that cannot be read, should fail the check.
- **Cost**: a set made mostly of runs listed apart can hold while
  showing little.
- **Enforced at**: `tasks/shared/baseline_coverage/coverage.py` — `def holds(self) -> bool:`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_coverage.py::test_coverage_does_not_hold_with_any_one_loss`
  - `tests/unit/tasks/shared/baseline_coverage/test_coverage.py::test_runs_apart_and_checks_not_run_at_the_baseline_leave_it_holding`

### D40: The coverage lists every reading not reported of every run shown, once

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: list only the readings a missing reference or check
  names
- **Why**: a reading not reported is the tool's own gap, worth reporting
  whatever it hid; the judgements already name the readings that bear on
  each loss.
- **Cost**: the report may list readings that hid nothing.
- **Enforced at**: `tasks/shared/baseline_coverage/coverage.py` — `def _readings_not_reported(`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_coverage.py::test_a_reading_not_reported_in_a_source_run_is_listed`

### D41: The text report is rendered from the JSON document

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: render the text report and build the document each
  straight from the `Coverage`, sorting twice
- **Why**: the document must hold everything the text prints, in the
  same order; rendering the text from it makes that true by
  construction, with one place that sorts and selects.
- **Cost**: the text report builds a pydantic tree it then discards.
- **Enforced at**: `tasks/shared/baseline_coverage/coverage_report.py` — `document = coverage_document(coverage, sources, mapping=mapping)`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_coverage_document.py::test_each_section_holds_the_text_reports_items`
  - `tests/unit/tasks/shared/baseline_coverage/test_coverage_document.py::test_the_documents_mapping_accounts_as_the_text_mapping_does`

### D42: A source run not otherwise counted is listed under "Runs counted", marked as counting only for what the inventory takes from it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: list counted runs only, leaving a source run that
  does not contain the baseline commit under "Runs listed apart" alone
- **Why**: such a run counts for its lanes and checks (D12), so listing it
  apart and nowhere else would tell the reader it showed nothing. A
  counted run that is also listed apart, as a scheduled run with a job
  not completed, is counted once.
- **Cost**: a source run before the baseline appears in both sections.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/coverage_document.py` — `if apart.run in sources and apart.run not in attempts`
  - `tasks/shared/baseline_coverage/coverage_report.py` — `counted += ", only for what the inventory takes from it"`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_coverage_report.py::test_the_report_lists_every_finding_by_section`
  - `tests/unit/tasks/shared/baseline_coverage/test_coverage_document.py::test_a_counted_source_run_listed_apart_is_counted_once`

### D43: Counted pipeline runs are listed before counted scheduled runs

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: one list of counted runs in the order the operator
  named them, as D17 keeps elsewhere
- **Why**: the standings keep counted pipeline and scheduled runs apart,
  each in the operator's order; carrying the set's whole order into
  them for one section is not worth a new field.
- **Cost**: a scheduled run named before a pipeline run is listed after
  it under "Runs counted".
- **Enforced at**: `tasks/shared/baseline_coverage/coverage_document.py` — `*standings.counted_scheduled_runs,`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_coverage_report.py::test_the_report_lists_every_finding_by_section`

### D44: Judged items sort by text, then place and OS; runs, readings and malformed entries keep the order given

- **Decided in**: plan
- **Status**: active
- **Alternatives**: sort every section, runs and readings included
- **Why**: references, checks, named commits, fallen lanes, sightings and
  not-run markers are looked up by subject, so a stable sort lets two
  reports be compared; runs follow the operator's order (D17), readings
  the runs they come from, and malformed entries the ledger.
- **Cost**: none beyond the choice.
- **Enforced at**: `tasks/shared/baseline_coverage/coverage_document.py` — `def _place_order(place: Place) -> tuple[int, str]:`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_coverage_report.py::test_the_report_lists_every_finding_by_section`
  - `tests/unit/tasks/shared/baseline_coverage/test_coverage_document.py::test_fallen_lanes_are_listed_by_leaf_before_their_os`

### D45: The document tallies the losses beside `holds`, and the text prints them after "Coverage: lost"

- **Decided in**: plan
- **Status**: active
- **Alternatives**: print only whether coverage holds
- **Why**: the counts tell the operator at a glance how much is lost and
  of which kind, before reading the sections.
- **Cost**: a fixed wording, "missing references 2", with no plural
  forms.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/coverage_document.py` — `class Losses(RecordModel):`
  - `tasks/shared/baseline_coverage/coverage_report.py` — `def _verdict(holds: bool, losses: Losses) -> str:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_coverage_document.py::test_the_document_names_its_sources_and_tallies_the_losses`

### D46: A moved check's destinations not found are carried by its reasons alone

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a `destinations_not_found` field in the check's
  mapping, beside the reasons
- **Why**: each destination not found already has its reason, naming the
  place and OS; a second field would print the same twice.
- **Cost**: a reader of the JSON finds the destinations in reason text,
  not in a structured field.
- **Enforced at**: `tasks/shared/baseline_coverage/coverage_document.py` — `class CheckMapping(RecordModel):`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_coverage_report.py::test_the_mapping_follows_the_report_and_shows_every_accounting`

### D47: The golden reports are fixture files

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: literal strings in the test module, as the plan
  describes
- **Why**: report lines run past the 80-column limit ruff holds test code
  to; the CI timing tool's goldens are fixture files for the same reason.
- **Cost**: the expected report sits apart from the test that reads it.
- **Enforced at**: `tests/unit/tasks/shared/baseline_coverage/test_coverage_report.py` — `GOLDEN = REPO_ROOT / "tests/unit/tasks/fixtures/baseline-coverage"`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_coverage_report.py::test_the_report_lists_every_finding_by_section`

### D48: A run that cannot be read is a finding, and the judgement goes on without it

- **Decided in**: plan
- **Status**: active
- **Alternatives**: refuse the whole check at the first run that cannot be
  read
- **Why**: a missing copy or a failed request names one run; the rest of
  the set can still be judged, and the run is listed under "Runs not read"
  so the check still exits 1.
- **Cost**: what only that run would have shown is reported as missing or
  fallen beside it.
- **Enforced at**: `tasks/measure.py` — `unread.append(UnreadRun(run, str(error)))`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_check_coverage_task.py::TestCheckCoverageTask::test_offline_a_run_with_no_copy_is_not_read`

### D49: The local history is named by `--checkout`; `--repository` stays the GitHub repository

- **Decided in**: plan
- **Status**: active
- **Alternatives**: read `--repository` as a local path
- **Why**: `--repository` names the GitHub repository in every other CI
  timing task, so it keeps that meaning here.
- **Cost**: one more flag.
- **Enforced at**: `tasks/measure.py` — `Path(checkout) if checkout else REPO_ROOT`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_check_coverage_task.py::TestCheckCoverageTaskRefusals::test_a_baseline_commit_the_checkout_lacks_is_refused`

### D50: The task's tests live in their own module beside the coverage package

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a `TestCheckCoverageTask` class in
  `tests/unit/tasks/test_measure.py`, as the plan placed it
- **Why**: PP-1051's task tests sit beside their package in
  `test_baseline_inventory_task.py`, and `test_measure.py` already runs to
  over 5,000 lines; the class names keep the plan's `CheckCoverageTask`
  filter.
- **Cost**: the task's tests are not beside the other CI timing tasks'.
- **Enforced at**: `tests/unit/tasks/shared/baseline_coverage/test_check_coverage_task.py` — `class TestCheckCoverageTask:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_check_coverage_task.py::TestCheckCoverageTask::test_the_baseline_set_still_covers_itself`

### D51: The task's tests assemble their inventory from the saved runs with PP-1051's assembly

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - build the inventory by hand with the coverage tests' `inventory()`
    builder, matching the saved runs' identities
  - write the inventory's JSON as a fixture file
- **Why**: the inventory is then what the generator would write from the
  same copies, so the saved runs and the inventory cannot drift apart, and
  the set read back alone covers itself.
- **Cost**: the task's tests depend on PP-1051's assembly and its test
  scenario's runs and recorded choices; PP-1051's `fixture_run` builder is
  made public so a test can answer a run with no saved copy, or save one
  without a job's log.
- **Enforced at**:
  - `tests/unit/tasks/shared/baseline_coverage/saved_sets.py` — `assembled = assemble(`
  - `tests/unit/tasks/shared/baseline_inventory/saved_runs.py` — `def fixture_run(run: SavedRun) -> FixtureRun:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_check_coverage_task.py::TestCheckCoverageTask::test_the_baseline_set_still_covers_itself`

### D52: `sole_leg_count` refuses several legs that all report their identities

- **Decided in**: validation
- **Status**: active
- **Alternatives**: give a count not reported for several legs whatever
  their identities, as the plan's D5 reads
- **Why**: a lane whose legs all report their identities is counted by
  its reference set's size, so the only caller never asks; raising marks
  a call that would be a defect rather than inventing a reason for it.
- **Cost**: the public function's contract is narrower than the plan
  drew it.
- **Enforced at**: `tasks/shared/baseline_coverage/observations.py` — `raise ValueError("a lane of several legs is counted by its references")`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_observations.py::test_several_legs_give_no_count_whatever_their_counts`

### D53: A lane source run also counts for its pipeline's checks

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: count a lane source for its lanes only, as Phase 3's
  test list words it
- **Why**: PP-1051 lists every lane source among the inventory's `runs`,
  and D4 counts each run in `runs` for its pipeline's checks; the plan's
  two statements conflict, and D4 is the rule.
- **Cost**: a lane source before the baseline can vouch for a check of
  its pipeline as well as for its lanes.
- **Enforced at**: `tasks/shared/baseline_coverage/runs.py` — `run for attempt, run in by_attempt.items() if attempt in inventory_runs`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_runs.py::test_the_inventorys_source_runs_before_the_baseline_keep_their_roles`
  - `tests/unit/tasks/shared/baseline_coverage/test_runs_shown.py::test_each_source_run_not_counted_shows_only_what_it_counts_for`

### D54: A `--run` that does not parse is a run not read, not a refusal

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: refuse the whole check, as D11's "unreadable
  argument" could be read to ask
- **Why**: each run is read in its own `try`, and an unparseable
  reference is a `CiTimingRefusedError` like any other unreadable run, so
  the rest of the set is still judged and the check still exits 1.
- **Cost**: a typo in one `--run` shows as a finding rather than a
  refusal before any run is read.
- **Enforced at**: `tasks/measure.py` — `RunReference.parse(run),`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_check_coverage_task.py::TestCheckCoverageTask::test_a_run_that_does_not_parse_is_not_read`

### D55: A run attempt named more than once is refused

- **Decided in**: PR #327 review
- **Status**: active
- **Alternatives**: drop repeated records by attempt and judge each once
- **Why**: `measure:compare-ci` refuses a repeated run attempt; judging
  one twice doubled the fallen lane counts and the losses in the
  versioned document while the exit status stayed right.
- **Cost**: the refusal comes after the runs are read, so a repeated
  `--run` may still make requests.
- **Enforced at**: `tasks/shared/baseline_coverage/coverage.py` — `_refuse_repeated_attempts(records)`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_coverage.py::test_a_run_attempt_given_twice_is_refused_naming_it`

### D56: Ledger items are trimmed, and text after an entry's fields is its own problem

- **Decided in**: PR #327 review
- **Status**: active
- **Alternatives**: end the field at the blank line and ignore the text
- **Why**: a trailing space made a valid item malformed, and prose after
  the last field was reported as that field's last item continuing, so
  the message named the wrong item and cause and dropped a valid item.
  Reporting the text keeps a stray item from being silently ignored.
- **Cost**: a rationale written after the fields makes the entry
  malformed; it belongs above the first field.
- **Enforced at**: `tasks/shared/baseline_coverage/gate_changes.py` — `entry.fields and after_blank and _is_unindented(line)`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_gate_changes.py::test_text_after_an_entrys_fields_is_reported_as_outside_them`
  - `tests/unit/tasks/shared/baseline_coverage/test_gate_changes.py::test_an_item_with_trailing_spaces_applies_as_written_without_them`

### D57: A rejected named commit's reason names the commit and its remedy

- **Decided in**: PR #327 review
- **Status**: active
- **Alternatives**: keep the diagnoses and leave remedies to the README
- **Why**: the reason also appears under Missing references, where
  "not reachable" did not say it was about the commit; every refusal
  names its remedy, and the README says "contains", not "reachable".
- **Cost**: longer reason lines in the report.
- **Enforced at**: `tasks/shared/baseline_coverage/named_commits.py` — `_why_rejected`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py`

### D58: The verdict is the report's last line, after the mapping

- **Decided in**: PR #327 review
- **Status**: active
- **Alternatives**: keep the verdict before the mapping
- **Why**: with `--mapping` the verdict sat mid-output; the last line is
  where an operator looks for it.
- **Cost**: none beyond the golden fixture.
- **Enforced at**: `tasks/shared/baseline_coverage/coverage_report.py` — `yield _verdict(document.holds, document.losses)`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_coverage_report.py::test_the_mapping_comes_before_the_verdict_and_shows_every_accounting`

### D59: What an unreported reading could hide is decided by its typed subject

- **Decided in**: PR #327 review
- **Status**: active
- **Alternatives**: keep matching the subject's display text
- **Why**: three modules compared copies of the text `observations.py`
  built for display, so rewording it would have silently changed which
  losses are explained. The subjects are now value types, and
  `ReadingNotReported` answers whether it could hide a lane, a reference
  or a check.
- **Cost**: none; the report and document text are unchanged.
- **Enforced at**: `tasks/shared/baseline_coverage/observations.py` — `could_hide_lane`, `could_hide_reference_in`, `could_hide_check`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_observations.py::test_each_reading_subject_is_described_in_the_report_s_words`
  - `tests/unit/tasks/shared/baseline_coverage/test_checks.py::test_a_missing_check_names_no_reading_of_lanes`

### D60: A pipeline run is still a `main.yml` run

- **Decided in**: PR #327 review
- **Status**: active
- **Alternatives**: make the pipeline workflows data, named by the
  inventory or a gate change
- **Why**: the rule fails safe, and widening it changes what counts as a
  pipeline run; PP-1058 takes it on before an experiment moves pipeline
  jobs into another workflow.
- **Cost**: until PP-1058, such an experiment cannot keep coverage.
- **Enforced at**: `tasks/shared/baseline_coverage/runs.py` — `record.workflow_path == PIPELINE_WORKFLOW`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_runs.py`
