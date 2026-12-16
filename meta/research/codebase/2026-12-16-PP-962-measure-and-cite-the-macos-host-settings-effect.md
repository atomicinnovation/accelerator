---
type: "codebase-research"
id: "2026-12-16-PP-962-measure-and-cite-the-macos-host-settings-effect"
title: "Measure and cite the macOS host settings' effect, and run 0361's closing comparison (PP-962)"
date: "2026-12-16T01:17:14+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-962"
parent: "work-item:PP-962"
relates_to: ["codebase-research:2026-10-28-full-build-duration-contention-and-slowness", "codebase-research:2026-10-30-PP-960-build-performance-measurement-harness", "codebase-research:2026-12-06-PP-958-cut-rust-compile-cost", "codebase-research:2026-12-12-PP-942-dev-stack-teardown-orphans-watcher-children"]
topic: "Measure and cite the macOS host settings' effect, and run 0361's closing comparison (PP-962)"
tags: ["research", "codebase", "build-system", "performance", "macos", "measurement", "documentation", "contributing"]
revision: "894c4b0138d6fce1494eec1f989b9cfb4a0a337a"
repository: "accelerator"
last_updated: "2026-12-16T01:17:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Measure and cite the macOS host settings' effect, and run 0361's closing comparison (PP-962)

**Date**: 2026-12-16T01:17:14+00:00
**Author**: Toby Clemson
**Git Commit**: 894c4b0138d6fce1494eec1f989b9cfb4a0a337a
**Branch**: working copy on top of `main` (`b9589bc152`)
**Repository**: accelerator

## Research Question

What does the codebase offer for PP-962 (0370)? The item takes three
warm no-op `measure:build` condition records (`none`, `devtools`,
`devtools+ide-exclusion`) on `engywook`. It cites them under a new
`### Measured effect` in `CONTRIBUTING.md`, and pins the citation with three
tests in `tests/unit/tasks/test_contributing.py`. It also runs epic 0361
(PP-953)'s closing comparison against 0368 (PP-960)'s baseline. The
research covers:

- how the harness names, gates and stamps a record;
- the exact text the comparison report renders, and how it sorts each change;
- what the existing tests and helpers provide;
- what state the repository is in for choosing the commit and taking the
  records.

## Summary

- **The tooling is done.** `measure:build` (with `--runs`, `--keep` and a
  closed `--host-settings` enum), `measure:compare-builds`, `compare_records`
  and `comparison_report` all exist and are tested. The item adds only
  records, a `CONTRIBUTING.md` subsection, three tests, and a section in
  0361's work item.
- **No re-measured baseline is needed today.** `engywook`'s four host
  conditions match 0368's baseline: `engywook`, `Mac16,5`, `26.3`, `8`. The
  operator must re-read them on the day.
- **All blockers have cleared.** Every child of 0361 is `done`, and each has
  a merge commit on `main`. The open pull requests do not touch `mise.toml`
  or `tasks/`. Locally, the only open `build-system` work outside 0361 is
  PP-131, PP-804 and PP-961, which is already held.
- **The commit must be chosen with jj's rules in mind.** The record's
  `commit.id` is the first ancestor of `first_parent(@)` that changes
  anything outside `meta/measurements/`. `commit.matched` needs `@` to be
  clean outside `meta/measurements/`. Three consequences follow:
  - the sessions must run from a fresh `jj new <main commit>`;
  - kept records can pile up in `@` without moving `commit.id`;
  - the `CONTRIBUTING.md` and test edits must go in a later change.

  Today `@` sits on two unmerged `meta/work` commits, so a session started
  now would record a commit that is not on `main`.
- **The test can take its expected strings from the report.** The report's
  per-subject lines have a fixed format, `<subject>: <figure>`, so the new
  test can derive each expected cell from `comparison_report`. When the two
  records' labels differ, each side is named by its quoted label (`'none'`),
  and the verdict reads `conditions differ: host_settings (none → devtools)`.
- **Noise ranges are likely to be wide.** Under the same `devtools` label,
  `syspolicyd`'s median ranges from 0.3 to 92 CPU-s across the committed
  records, and `ide`'s from 167 to 559 CPU-s. Expect several cells to read
  "not distinguishable from noise".
- **Git commands are blocked here.** This workspace is a pure jj repository,
  and the git-guard hook refuses the `git log -S` and `git merge-base
  --is-ancestor` that the item prescribes. The jj equivalents were checked
  and work; they are listed under Closing comparison below.

## Detailed Findings

### The `measure:build` harness

- **Task wrapper.**
  - `tasks/measure.py:3705-3772` defines
    `build(context, runs=3, keep=False, host_settings="unspecified",
    ide_pattern=None, isolate=None, cache_state="warm-no-op")`.
  - `mise.toml:465-468` registers it, `run = "invoke measure.build"`, with no
    `usage` block. Arguments pass after `--`: `mise run measure:build --
    --runs 3 --keep --host-settings none`.
  - It is deliberately in neither `check` nor `default` (`mise.toml:462-464`).
- **Validation** (`tasks/shared/build_measurement/settings.py`).
  - `--host-settings` is a closed enum: `HostSettings` at
    `measured_build.py:38-43` allows `unspecified | none | devtools |
    devtools+ide-exclusion`, and an unknown label is refused (`settings.py:111-118`).
  - `--runs` must be ≥ 1 (`settings.py:183-184`).
  - With no `--isolate`, the scope is `FullBuild`, so `mode` is `full`
    (`settings.py:141-150`).
  - `--cache-state` defaults to `warm-no-op`.
- **`conditions`** (`measured_build.py:69-99`).
  - The fields are `hostname, model, os_version, mise_jobs, cache_state, mode,
    isolated_tasks, host_settings`, in declaration order.
  - The first three are copied from `host`, and `mise_jobs` from `mise.jobs`.
  - The validator `_copies_agree` (`measured_build.py:307-323`) rejects a
    record whose copies disagree.
- **`host`** (`host.py:40-47`, `observed_build_host` at `host.py:99-111`).
  - `hostname` comes from `scutil --get LocalHostName`, `model` from
    `sysctl -n hw.model`, `chip` from `machdep.cpu.brand_string` (giving
    "Apple M4 Max"), and `os_version` from `sw_vers -productVersion`.
  - `power.source` comes from `pmset -g ps`.
  - A failed read becomes `NoReading`, which renders as "no reading from …".
- **`commit`** (`session.py:247-251`, `provenance.py:23-34`,
  `history.py:27-60`).
  - `JjHistory.first_parent_chain` runs `jj log -r "first_ancestors(first_parent(@)) ~ root()"`.
  - `measured_commit` returns the first commit in that chain whose diff
    touches a path outside `meta/measurements/`.
  - `matched_at_start` / `matched_at_end` hold when `jj diff --from <commit>
    --to @ --name-only`, minus `meta/measurements/`, is empty.
    `matched = at_start and at_end is True` (`measured_build.py:115-132`).
- **`run_id` and file names** (`record.py:27-42`).
  - The form is `build_<UTC %Y-%m-%dT%H%M%SZ>_<hostname>_<cache_state>_<host_settings>`.
  - Only the hostname is sanitised, so the third record's file is
    `build_<ts>_engywook_warm-no-op_devtools+ide-exclusion.json`.
  - The kept copy goes to `meta/measurements/<run_id>.json`
    (`record.py:81-82`). It is written only with `--keep` and no
    `fetch_failures` (`record.py:108-109`). It is a hard link, and an
    existing file raises `KeptRecordExistsError` (`record.py:85-97`).
- **Tracked processes** (`tracked_processes.py:20-31`).
  - The keys are `syspolicyd`, `XprotectService`, `ide` (matching `idea`
    and `rustrover`) and `fsnotifier`.
  - Presence (`across_runs.py:151-171`) is `absent` (not seen in any run),
    `flagged` (`absent-in-some-runs` / `unreadable`) or `measured`.
  - `cpu_seconds` is present only when the presence is `measured`.
- **Fetch failures** (`fetch_failures.py:20-24`).
  - Each one is `{run, task, external_input, line}`, with `external_input`
    one of `launcher-release`, `advisory-database` or `npm-registry`.

### The comparison: `compare_records` and `comparison_report`

- **Entry point** (`tasks/measure.py:3775-3811`). `compare_builds` reads
  both records with `read_record`, then prints
  `comparison_report(compare_records(previous, current, tasks=...))`. It
  exits 0 whenever both records parse.
- **Signature** (`comparison.py:311-342`). `compare_records(previous,
  current, *, tasks=()) -> RecordComparison`. `RecordComparison`
  (`comparison.py:130-144`) carries:
  - `differing_conditions`, `wall_clock`, `processes`;
  - `tasks_added` / `tasks_removed`, `named_tasks`, `unit_totals`;
  - the run ids, run counts and labels.
- **Change kinds** (frozen dataclasses, `comparison.py:39-84`).
  - `MeasuredChange(name, previous_median, current_median, noise)`, with
    `.seconds` and `.ratio`;
  - `ChangeFromIdle(name, current_median, noise)`;
  - `ChangeInPresence(name, previous, current)`;
  - `TrackedDifferently(name, previous_patterns, current_patterns)`;
  - `FigureOnOneSide`, used only for a named task's nextest phase.
  - `Noise` is `within | beyond | unjudged` (`comparison.py:26-30`).
- **How a process change is sorted** (`comparison.py:197-223`). The checks
  run in this order:
  1. different patterns give `TrackedDifferently`;
  2. either side not `Measured` gives `ChangeInPresence`;
  3. a previous median of exactly 0.0 gives `ChangeFromIdle`;
  4. anything else gives `MeasuredChange`.

  Processes are listed in the previous record's `tracked_processes` order,
  then any new ones (`comparison.py:226-230`). The wall-clock always goes
  through `spread_change` (`comparison.py:328-332`).
- **Noise** (`comparison.py:152-157`). The verdict is `UNJUDGED` when the
  *previous* record has one run. It is `WITHIN` when `previous.min ≤
  current.median ≤ previous.max`, and `BEYOND` otherwise. A
  `ChangeFromIdle` gets a verdict too.
- **Rendering** (`comparison_report.py`). The line order is: the verdict, the
  two records, the wall-clock, each process, the task set, the named tasks,
  then the units (`comparison_report.py:260-270`). Format strings:
  - verdict: `conditions match` or `conditions differ: <field> (<prev> →
    <cur>)`, with several joined by `; ` (`comparison_report.py:65-93`);
  - side names: `previous` / `current` when the labels are equal, otherwise
    the quoted label (`'none'`, `'devtools'`), and the record lines read
    `previous ('none'): <run id> (3 runs)` (`comparison_report.py:44-62,
    96-108`);
  - `MeasuredChange`: `f"{prev:.1f} s → {cur:.1f} s, {seconds:+.1f} s
    (×{ratio:.3f}), {noise}"` (`comparison_report.py:162-167`);
  - `ChangeFromIdle`: `f"0.0 s → {cur:.1f} s, {seconds:+.1f} s (no ratio
    from zero), {noise}"` (`comparison_report.py:168-173`);
  - noise: `within noise`, `beyond noise`, or `no spread to judge noise (1
    run)` (`comparison_report.py:111-114`);
  - presence:
    - `measured in every 'x' run` and `flagged <caveats> in the 'x' record`;
    - `did not run in any 'a' or 'b' run` when both sides are absent;
    - otherwise the two sides joined by `; ` (`comparison_report.py:117-145`);
  - per-subject line: `f"{name}: {figure}"`, and for the wall-clock
    `wall-clock: …`;
  - `TrackedDifferently`: `"<name>: not compared, tracked by different
    patterns (…)"` (`comparison_report.py:180-199`);
  - task set: `task set: added a, b; removed c` or `task set: unchanged`
    (`comparison_report.py:202-211`);
  - units: `units compiling|checking|documenting|total: …`
    (`comparison_report.py:236-257`).
- **Live output.** Running `mise run measure:compare-builds --` on the
  baseline and the 2026-12-04 record gives:

  ```
  conditions match
  previous: build_2026-11-01T143523Z_engywook_warm-no-op_devtools (3 runs)
  current: build_2026-12-04T121353Z_engywook_warm-no-op_devtools (3 runs)
  wall-clock: 315.1 s → 221.1 s, -94.0 s (×0.702), beyond noise
  syspolicyd: 0.3 s → 52.3 s, +52.0 s (×163.344), beyond noise
  XprotectService: 0.0 s → 0.0 s, +0.0 s (no ratio from zero), within noise
  ide: 558.9 s → 305.4 s, -253.5 s (×0.546), beyond noise
  fsnotifier: 1.9 s → 0.6 s, -1.3 s (×0.320), beyond noise
  task set: added build:cli:work:dev, lint:corpus-identity:check, ...
  units compiling: 50 → 2, -48 (×0.040)
  ...
  ```

  This confirms the work item's Technical Notes. The second step's
  `XprotectService` cell will be a change from idle, as long as the
  `devtools` record measures it at 0.0, as every committed `devtools` record
  does. In the first step, a `none` record whose `XprotectService` is above
  0.0 and a `devtools` record at 0.0 give a `MeasuredChange` with `×0.000`.
  If `XprotectService` is absent in either record, the change is a
  `ChangeInPresence`. The record bar allows that, because it exempts
  `XprotectService`.

### What the citation's tests can build on

- **The current file** (`tests/unit/tasks/test_contributing.py`, 45 lines).
  - It imports only `repo_root` from `tasks.shared.sources`.
  - `HEADING = "## Faster local builds on macOS"`.
  - `_host_settings_prose()` (lines 7-11) slices from the heading to the next
    `\n## ` and collapses whitespace. A new `###` subsection inside the H2
    falls inside that slice, so the existing five tests in
    `TestHostSettingsGuidance` (lines 15-44) keep passing. The flattened
    prose is no good for checking table rows, though, so the new tests need
    their own subsection slicer: from `### Measured effect` to the next `\n#`
    heading, failing when the heading is missing or appears twice.
- **Reading records.**
  - `tasks.shared.build_measurement.record` provides `read_record(path)`
    (`record.py:61-72`) and `parse_record(text, source=...)`
    (`record.py:49-58`).
  - `tasks.shared.paths` provides `REPO_ROOT` and
    `MEASUREMENTS_RELATIVE = Path("meta")/"measurements"`.
  - `test_record.py:593-597` already parses every committed `build_*.json`,
    so the three new records are covered for readability automatically.
- **Comparison imports.** `from
  tasks.shared.build_measurement.comparison import compare_records,
  MeasuredChange, ChangeFromIdle, ChangeInPresence, TrackedDifferently,
  Noise`, plus `from tasks.shared.build_measurement.comparison_report import
  comparison_report`.
- **How the expected strings can be derived.** Find the report line for each
  subject, `<name>: `, then:
  - for a `MeasuredChange`, take the text up to and including the `)` that
    closes `(×…)`;
  - for a `ChangeFromIdle`, take the text before ` (no ratio from zero)`;
  - for a `ChangeInPresence`, take everything after `<name>: `.

  `change.noise is Noise.WITHIN` decides whether "not distinguishable from
  noise on the reference host" must appear. `TrackedDifferently`, `UNJUDGED`
  and any unknown kind must fail, naming the subject.
- **Synthetic records for TDD.**
  `tests/unit/tasks/shared/build_measurement/compared_records.py` supplies:
  - `record(...)`, `processes(...)`, `NONE_RUN_ID` and `DEVTOOLS_RUN_ID`;
  - `doubles.py`, which supplies `measured_build`, `run_figures`,
    `task_figures` and `REFERENCE_HOST`.

  These can drive the failure paths that the committed records never reach.
  Review 2's last pass of PP-962 suggests extracting a row-checking helper
  and testing it on such inputs, rather than leaving those paths to code
  review alone, because of the TDD rule.
- **Existing tests to copy from.**
  `tests/unit/tasks/shared/build_measurement/test_comparison_report.py`
  holds a golden-string test (`_WORKED_EXAMPLE`, line 327), and
  `test_comparison.py` builds records the same way.

### `CONTRIBUTING.md` and `tasks/README.md`

- **The section today.** `CONTRIBUTING.md:36` opens "## Faster local builds
  on macOS".
  - Lines 40-47 cover the Developer Tools exemption.
  - Lines 48-52 cover the IDE exclusions of the three folders.
  - Lines 54-61 give the costs: security, and file watching through
    `fsnotifier` (IJPL-2175).
  - It has no subsections and no figures, only "should".
  - `### Measured effect` fits after line 61, before `## Linting, formatting,
    and type-checking` at line 63.
  - `tasks/README.md:876-877` links to the section's anchor.
- **"Taking a baseline or condition record"** (`tasks/README.md:868-900`).
  This is a bullet list under `#### Build timing` → `### The measure
  namespace`, not a heading of its own.
  - **Labels (871-877).** The values are `none`, `devtools` and
    `devtools+ide-exclusion`. Without one, the record says `unspecified` and
    compares with no other record.
  - **Sessions (878-881).** Keep the IDE open. Take `none` first, since
    undoing the exemption can need a reboot. Run nothing heavy elsewhere.
  - **Retake list, verbatim (885-888):** "retake on any fetch failure, or
    when `syspolicyd`, `ide` or `fsnotifier` in the record's
    `summary.processes` is `absent`, or `flagged` as `absent-in-some-runs`
    or `unreadable`. `XprotectService` is exempt: under the Developer Tools
    exemption it is expected not to run."
  - **Re-measuring the baseline (889-892).** Run `jj new <commit>` without
    `--keep`, go back to the current checkout, and copy the run directory's
    `record.json` to `meta/measurements/<run id>.json`.
  - **Before pushing (893-897).** Compare a kept record with the previous
    kept record of the same condition. A condition's first record, which
    `none` and `devtools+ide-exclusion` both are, skips this.
  - **Launcher release (898-900).** The baseline commit's launcher release
    must stay published.
  - **Comparing records (802-816).** Line 809 reads "a baseline-to-final
    comparison must show none differing."

### Repository and host state on 2026-12-16

- **Host conditions now.** `hostname -s` gives `engywook`, `sysctl -n
  hw.model` gives `Mac16,5`, `sw_vers -productVersion` gives `26.3`, and
  `mise settings get jobs` gives `8`. These equal the baseline's
  `conditions`, so Requirement 1's re-measurement is not triggered as of
  now.
- **`main`** is `b9589bc152` (2026-12-16, PR #297, PP-1011). `@` is
  `894c4b0138`, which sits on `02582ead32` ("Revise PP-962 through its
  second review") and `d99b639927` ("Close PP-1011 …"). Both change
  `meta/work/`. A session from here would record `02582ead32`, which is not
  on `main`. It must start from `jj new <chosen main commit>`.
- **0361's children and their merge commits** (`jj log -r '007b2dd6::main &
  merges()'`). All are `done`:

  | Child | Merge commit(s) |
  |---|---|
  | 0362 (PP-954) | `65db177eda` (#214) |
  | 0363 (PP-955) | `a0d7750472` (#216) |
  | 0364 (PP-956) | several, `e1f83907bc` (#221) to `c953c272b5` (#241) |
  | 0365 (PP-957) | `a635bb892d` (#247), `a89415bf1e` (#249), `ef01bc7bcd` (#253) |
  | 0391 (PP-943) | `55faf52b12` (#270) |
  | 0367 (PP-959) | `cc223ea9b9` (#277) |
  | 0366 (PP-958) | `4c04de11e6` (#292) |
  | 0371 (PP-942) | `6691e8e547` (#294) |
  | PP-1011 | `d543f16bed` (#295), `b9589bc152` (#297) |

  The PP-955 plan (lines 1571-1573) says 0363 counts as landed only once
  both of its halves have landed. Also confirm the `cut-ci-contention`
  (#240), `vitest-after-rust-unit-lanes` (#227) and `settle-cli-test-build`
  (#291) merges, which are not obviously tied to a child.
- **Outside work, as a preview, not the item's recorded list.**
  - No open pull request (#262, #264, #265, #271, #293, #296) touches
    `mise.toml` or `tasks/`.
  - The open local work items tagged `build-system` outside 0361 are
    PP-131, PP-804 and PP-961. PP-961 already has `blocked_by: [PP-953,
    PP-962]`.
  - The Linear query has not been run.
- **Stale edges.** PP-962's `blocked_by` still lists PP-954, PP-955, PP-958,
  PP-959 and PP-942, all `done`, and their `blocks` still point back at it.
  The PP-960 plan (L4126-4144) notes a gotcha: `accelerator work update
  --remove` leaves `blocked_by: []`, which the validator rejects, so the
  emptied key has to be deleted by hand.

### Closing comparison

- **Where it goes.** 0361 (`meta/work/PP-953-…md`) has its 200 s criterion
  at L94-99, and its Technical Notes (L137-144) name the baseline and say
  "0370 adds the comparison to these notes under 'Closing comparison'".
  There is no such heading yet: Technical Notes runs L130-144, straight into
  Drafting Notes at L146.
- **Preview of the task-set change.** This compares the baseline with
  `build_2026-12-15T093201Z_engywook_cold_devtools.json` at `9ef62df3`. That
  record is cold, so the real list will come from the `devtools` condition
  record.
  - Added: `lint:corpus-identity:check`, `test:integration:design-automation`,
    `test:integration:eval-fixtures`, `test:integration:evals` and
    `test:integration:release-guard`.
  - Removed: `build:cli:corpus:dev`, `build:cli:research:dev` and
    `build:cli:vcs:dev`.
  - `build:cli:work:dev` appeared in the 2026-12-04 record and was gone
    again by 2026-12-15.
- **The jj commands in place of `git log -S` and `git merge-base
  --is-ancestor`.**
  - To find the commits behind a task:
    `jj log -r "007b2dd6..<commit> & diff_lines(substring:'\"<task>\"', 'mise.toml' | 'tasks/')"`.
    `diff_lines` matches added or removed lines, which makes it closer to
    `git log -G` than to `-S`, so it lists more candidates. `exact:` matches
    nothing, because it compares whole lines.
  - To find a commit's merge on `main`: `jj log -r "roots(<c>:: &
    first_ancestors(main))"`.
  - To check ancestry: `jj log -r '<merge> & ::<commit>'` returns the merge
    when it is an ancestor, and nothing otherwise.
- **Preview attribution** (commit, then its merge on `main`).
  - `5b2e77f507` → `4c04de11e6` (PP-958) removes the `build:cli:*:dev`
    tasks.
  - `1211c7b51e` → `f4a4acb5db` (0319) adds `lint:corpus-identity:check`.
  - `851da91e3f` → `ef01bc7bcd` (PP-957) for
    `test:integration:design-automation`.
  - `eee70078b9` → `1ed15f8980` (0281) for `test:integration:eval-fixtures`.
  - `bf058acf84` → `c30aae5164` (0218) for `test:integration:release-guard`.

  Several added tasks come from work outside 0361. That is expected, because
  the task set is reported, not matched (PP-960 Req 7). Each task returned
  2–4 candidate commits.

### What the existing records say about noise

These are the full-mode `devtools` records, all on `engywook`:

| Record | Commit | Runs | Wall (s) | syspolicyd (CPU-s) | ide (CPU-s) |
|---|---|---|---|---|---|
| 2026-11-01 (baseline) | 007b2dd6 | 3 | 315.1 | 0.3 | 558.9 |
| 2026-11-15 | 664138fa | 3 | 256.6 | 31.8 | 278.8 |
| 2026-11-16 ×2 | 8d7966fb | 5 | 225.3 / 228.1 | 92.0 / 91.6 | 167.0 / 196.2 |
| 2026-11-17 ×2 | 902556ac / 399edd36 | 5 | 274.3 / 276.7 | 1.9 / 2.1 | 332.3 / 281.7 |
| 2026-12-04 | b3235cda | 3 | 221.1 | 52.3 | 305.4 |
| 2026-12-15 (cold) | 9ef62df3 | 3 | 480.2 | 16.2 | 452.1 |

`syspolicyd` swings two orders of magnitude under one label. The 2026-12-04
record's spread runs from 31.8 to 101.5. The label is self-declared, and
`XprotectService` sits at 0.0 in every one of these records, so a record
cannot show whether the exemption is in force. That is why the item asks for
the TCC and IDE captures. Expect wide minimum–maximum ranges, and so some
"within noise" verdicts in the table.

## Code References

- `tasks/measure.py:3705-3772`: the `build` invoke task and its flags.
- `tasks/measure.py:3775-3811`: the `compare_builds` invoke task.
- `mise.toml:465-473`: the `measure:build` and `measure:compare-builds`
  registrations.
- `mise.toml:867-869`: the `default` task's dependencies.
- `tasks/shared/build_measurement/settings.py:111-196`: label, cache state,
  scope and runs validation.
- `tasks/shared/build_measurement/measured_build.py:38-43`: the
  `HostSettings` enum.
- `tasks/shared/build_measurement/measured_build.py:69-132`:
  `MeasurementConditions`, `differences` and `CommitMatch`.
- `tasks/shared/build_measurement/host.py:40-111`: the host description
  sources.
- `tasks/shared/build_measurement/history.py:27-60`: `JjHistory`, the
  first-parent chain and the working-copy diff.
- `tasks/shared/build_measurement/provenance.py:23-34`: `measured_commit`
  skips commits that touch only `meta/measurements/`.
- `tasks/shared/build_measurement/record.py:27-112`: `run_id`,
  `read_record`, `parse_record`, `kept_path` and the kept-copy rules.
- `tasks/shared/build_measurement/tracked_processes.py:20-31`: the tracked
  process patterns.
- `tasks/shared/build_measurement/across_runs.py:42-58, 151-171`: presence
  standing.
- `tasks/shared/build_measurement/comparison.py:26-84`: the change kinds and
  `Noise`.
- `tasks/shared/build_measurement/comparison.py:152-230`: noise,
  classification and process order.
- `tasks/shared/build_measurement/comparison.py:311-342`: `compare_records`.
- `tasks/shared/build_measurement/comparison_report.py:44-270`: every
  rendered line.
- `tests/unit/tasks/test_contributing.py:1-45`: the existing host-settings
  guidance tests.
- `tests/unit/tasks/shared/build_measurement/compared_records.py:10-91`:
  record builders for the comparison tests.
- `tests/unit/tasks/shared/build_measurement/doubles.py:64-150`:
  `measured_build`, `run_figures` and `task_figures`.
- `tests/unit/tasks/shared/build_measurement/test_record.py:44-54, 593-601`:
  committed records are parsed, and the baseline must be present.
- `tests/unit/tasks/shared/build_measurement/test_comparison_report.py:327`:
  the golden report test.
- `CONTRIBUTING.md:36-61`: the section to extend.
- `tasks/README.md:802-816, 868-900`: the comparison semantics and the
  record procedure.

## Architecture Insights

- **The harness reports; it never gates.** `compare-builds` always exits 0,
  so every pass or fail decision rests on the operator's reading of the first
  line and on the new tests. Exactly `host_settings` must differ for each
  step, and nothing may differ for the closing comparison.
- **Provenance is tied to the jj working copy, and is tolerant of records.**
  Because `measured_commit` skips changes that touch only
  `meta/measurements/`, all three kept records can pile up in one working
  copy and still share one `commit.id`. This is what makes "three records at
  one commit" achievable without a commit dance. The documentation and test
  change must not be in `@` while a session runs, or `commit.matched` fails.
- **One vocabulary for the section and its test.** The item asks the table
  cells to copy the report's own text. The test then derives its
  expectations from `comparison_report` instead of restating the format. A
  future change to the report's format, or to `conditions` / `host`, breaks
  the test on purpose, which is why the item's Requirement 2 coordination
  rule exists.
- **Comparing by label changes the presence text.** A presence cell quotes
  the label, e.g. `measured in every 'none' run; …`, not
  `previous`/`current`, because the two steps' records always carry
  different labels.

## Historical Context

- `meta/work/PP-953-speed-up-the-full-build-without-losing-confidence.md`:
  the 200 s criterion is at L94-99, and the closing-comparison rule at
  L109-113 and L137-144.
- `meta/work/PP-960-build-performance-measurement-and-host-guidance.md`:
  - Req 5 (L163-170) sets the labels and which records to keep.
  - Req 7 (L172-186) sets comparability.
  - L336-342 says the launcher release must stay published.
- `meta/plans/2026-10-30-PP-960-build-performance-measurement-harness.md`:
  - Phase 10 (L3888-3966), which PP-962 supersedes;
  - Phase 8's TCC check (L4262-4266): Ghostty, `com.jetbrains.intellij-EAP`,
    PyCharm and RustRover;
  - Phase 5's baseline notes (L4126-4144): an earlier attempt on battery was
    discarded;
  - the as-built `ChangeFromIdle` rendering at L4290, which differs from the
    design text at L3789.
- `meta/reviews/work/PP-962-…-review-2.md`: the final pass is COMMENT with
  no majors. Its open minors include:
  - the three meanings of "condition";
  - the held-back PR with no work item, which has no valid state;
  - the TDD-versus-review tension over the test's failure paths;
  - `git log -S` having no zero-hit path and returning non-merge commits.
- `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
  (L423-431): `syspolicyd` took 44–78 CPU-s and IntelliJ 272–384 CPU-s per
  run, "observed but not separated out by experiment". It puts run-to-run
  noise at about ±15%.

## Related Research

- `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- `meta/research/codebase/2026-10-30-PP-960-build-performance-measurement-harness.md`
- `meta/research/codebase/2026-12-06-PP-958-cut-rust-compile-cost.md`
- `meta/research/codebase/2026-12-12-PP-942-dev-stack-teardown-orphans-watcher-children.md`

## Open Questions

- **The VCS commands.** Requirement 9 and the Technical Notes prescribe
  `git log -S` and `git merge-base --is-ancestor`, which this jj-only
  workspace's hook refuses. Should the plan switch to the jj forms above?
  `diff_lines` behaves like `-G`, so it returns more candidates. Or should
  the item's text be amended?
- **The plan's split of work.** Most of the item is operator work: reboots,
  TCC changes, IDE setup, captures and Linear queries. Only Requirements 6
  to 9's file changes can be automated. The plan should split the operator
  steps from the TDD code steps.
- **Ordering.** The `CONTRIBUTING.md` table cannot be written until the
  records exist. The three tests can be developed first, against synthetic
  records through a helper, and then pointed at the committed records.
- **Edge cases if the conditions do not show the expected effect.** If the
  `none` record's `XprotectService` is absent, or `flagged` in some runs, its
  first-step cell is a change in presence. The item's tests handle that, but
  the prose may want a word on it. `Absent` in both records renders as `did
  not run in any 'none' or 'devtools' run`.
- **Stop case.** No stop case is expected today: the host conditions match.
  Recheck right before the sessions.
