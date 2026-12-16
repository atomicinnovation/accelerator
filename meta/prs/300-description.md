---
type: "pr-description"
id: "300"
title: "[PP-962] Measure the macOS host settings' effect on the build and cite it"
date: "2026-12-16T17:06:05+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "work-item:PP-962"
parent: "work-item:PP-962"
relates_to: ["work-item:PP-953", "work-item:PP-960", "work-item:PP-961", "work-item:PP-1011"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/300"
pr_number: 300
tags: ["build-system", "performance", "documentation", "macos", "measurement"]
revision: "490a50895877f8b25cb324e2def6f32afe17cde0"
repository: "accelerator"
last_updated: "2026-12-16T17:06:05+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-962] Measure the macOS host settings' effect on the build and cite it

## Summary

`CONTRIBUTING.md`'s "Faster local builds on macOS" said what the Developer
Tools exemption and the IDE exclusions cost, but not what they save. This PR
commits three `measure:build` condition records taken on `engywook` (`none`,
`devtools`, `devtools+ide-exclusion`, all at `f693fb1e65` on `main`), cites
the measured change of each step in a new `### Measured effect` subsection,
and pins every cited figure to the records with tests.

It also runs 0361 (PP-953)'s closing comparison: the `devtools` record
against PP-960's baseline reports `conditions match`, and the warm no-op
median fell from **315.1 s to 189.6 s (×0.602)**. Whether that meets 0361's
200 s criterion is 0361's verdict, not this PR's.

The headline result: the Developer Tools exemption cut the warm no-op
wall-clock from 361.1 s to 189.6 s (×0.525). The IDE exclusions, on top of
it, cut the IDE's own CPU time by ×0.558 but left the wall-clock within
noise.

## Changes

### Records (`meta/measurements/`)

- Three condition records, the bottom commit of the stack (`rzplollw`),
  whose parent is `f693fb1e65` on `main`. They share that `commit.id`, are
  on AC Power, and each passes the record bar.

### The citation and its tests

- `CONTRIBUTING.md`: a `### Measured effect` subsection under "Faster local
  builds on macOS" with the host, chip, OS and commit; a ten-row table of
  the two steps' wall-clock and per-process changes; the three records; and
  how to measure another Mac. The section lead-in is reconciled with it.
- `tests/support/measured_effect.py`: a checker that reads the section,
  loads the cited records, runs `compare_records` over each step and cuts
  the expected cell from `comparison_report`'s own line. It distinguishes a
  measured change, a change from idle and a change in presence, applies the
  noise phrase exactly where the report judges a change within noise, and
  raises `UncitableChangeError` on unjudged, tracked-differently or unknown
  kinds, or on a drifted report format.
- `tests/unit/tasks/test_measured_effect.py`: 81 tests for the checker.
- `tests/unit/tasks/test_contributing.py`: the three tests the work item
  names (`test_the_measured_effect_cites_three_condition_records`,
  `test_every_cited_change_matches_the_comparison`,
  `test_the_measured_effect_points_at_measure_build`), as thin assertions
  over the committed records.

### Work items, plan and records of the process (`meta/`)

- PP-962: revised through its second review, then closed (`done`).
- PP-953 (0361): a `### Closing comparison` subsection with both records'
  paths, the median and its change, and the work item and merge behind each
  task added to or removed from the `default` task set.
- PP-1011: closed with the evidence for its last acceptance criteria (its
  PR #297 has merged; this commit was left local and belongs here because
  PP-962's list relies on PP-1011 being landed).
- The research, plan, plan review, work-item review and validation report
  for PP-962.
- Requirement 2's hold on PP-906, PP-994, PP-1002, PP-131 and PP-804: added
  in `lpqsnvpz`, released in `ozvkznuy` after the closing comparison.

## Context

- Work item: `meta/work/PP-962-measure-and-cite-the-macos-host-settings-effect-on-the-build.md`
- Parent epic: `meta/work/PP-953-speed-up-the-full-build-without-losing-confidence.md`
- Plan: `meta/plans/2026-12-16-PP-962-measure-and-cite-the-macos-host-settings-effect.md`
- Validation: `meta/validations/2026-12-16-PP-962-measure-and-cite-the-macos-host-settings-effect-validation.md` (result `pass`)
- Baseline: PP-960's `meta/measurements/build_2026-11-01T143523Z_engywook_warm-no-op_devtools.json`.
  No re-measured baseline was taken: the four host conditions matched on the
  day.

## Evidence

### Build-changing work (Requirement 2)

0361's owner decided at about 03:25
UTC to HOLD BACK all five build-changing entries outside 0361 (PP-906,
PP-994, PP-1002, PP-131 and PP-804). The edits are in jj change `lpqsnvpz`
("Hold back the build-changing work outside 0361 until PP-962's closing
comparison"), Decision Log D10. PP-962's stale `blocked_by` entries are
kept, as the plan says.

Rule applied (Requirement 2): a change is build-changing when it can alter
the tasks a warm no-op `default` run runs, or how long they take; a change to
`mise.toml` or `tasks/` is build-changing unless its reason shows the task
set and timing are unchanged.

#### Part 1: 0361's children

Taken: 2026-12-16 03:15:49 UTC.

Queries:

- `grep -l 'parent: "work-item:PP-953"' meta/work/*.md` in
  `workspaces/build-system` at `main` = `b9589bc152` (#297), reading each
  item's `status`.
- `jj log -r '007b2dd6::main & merges()'` for the merge commits.
- Not yet cross-checked against Linear: the Linear query failed (see Part 2).

| Child | Status | Build-changing? | Reason | Merge commit(s) |
|---|---|---|---|---|
| 0362 (PP-954) | done, landed | yes | changes the bootstrap test suites that every `default` run executes | `65db177eda` (#214) |
| 0363 (PP-955) | done, landed (both halves) | yes | changes the Rust test and coverage lanes. Phase 1 and Phases 2 to 4 all came in through #216 (commits `b6dacc12d9` "Reach the log rotation cap…" through `a135e2425b` "Fail the cli coverage lane below a coverage floor") | `a0d7750472` (#216) |
| 0364 (PP-956) | done, landed | yes | parallelises the serial test suites | `e1f83907bc` (#221), `929fae79d1` (#225), `2b3aa94f66` (#230), `a646f52775` (#232), `a977ac8883` (#238), `52f5d20f8d` (#239), `c953c272b5` (#241) |
| 0365 (PP-957) | done, landed | yes | builds the VCS test fixtures once per test run | `a635bb892d` (#247), `a89415bf1e` (#249), `ef01bc7bcd` (#253) |
| 0366 (PP-958) | done, landed | yes | cuts Rust compile cost | `4c04de11e6` (#292) |
| 0367 (PP-959) | done, landed | yes | stops the build rebuilding unchanged inputs | `cc223ea9b9` (#277) |
| 0368 (PP-960) | done, landed | yes, marginally | after the baseline it added `measure:compare-builds` and isolated/cold modes; the `default` task set is unchanged, but `test:unit:tasks` gained the tests for them | `8ffa9822b2` (#177); the baseline `007b2dd6` was taken by 0368 itself |
| 0370 (PP-962) | this item | no | changes only documentation and tests (as the work item says) | (none) |
| 0371 (PP-942) | done, landed | yes | changes the `dev:stop` teardown that every warm no-op `default` run's dev integration suite exercises | `6691e8e547` (#294) |
| 0391 (PP-943) | done, landed | yes | shortens the slowest cli unit tests | `55faf52b12` (#270) |
| PP-1011 | done, landed | no | it changes only runs that rebuild the frontend, and a warm no-op run skips `build:frontend` (marked so in PP-962) | `d543f16bed` (#295), `b9589bc152` (#297) |

There are no open children, so nothing is added to PP-962's `blocked_by` from
this part. Every build-changing child has landed.

##### Merges on `main` since the baseline that belong to no child

These are the three merges the plan asks to attribute. All three are
ancestors of `main` (`b9589bc152`), so whatever they change is in the
measured build.

| Merge | Work item | Build-changing? | Reason |
|---|---|---|---|
| `287b6279ba` (#240, `cut-ci-contention`) | none | no | it changes only `.github/workflows/main.yml` (cancels superseded CI runs, adds a single "CI passed" gate) and one assertion in `tests/unit/tasks/test_workflows.py` |
| `36e3d7471f` (#227, `vitest-after-rust-unit-lanes`) | none | yes | `mise.toml`: `test:unit:frontend` gains `wait_for` on the Rust unit lanes, which changes how `default` schedules its work. Landed. |
| `5f1c8e7140` (#291, `settle-cli-test-build`) | none | yes | `tasks/test/cli.py` settles the cli test build before the shared fixtures are built; it also moves serde/serde_json past advisories (`cli/Cargo.lock`) and stops fixture git's background maintenance. Landed. |

#### Part 2: open build-changing work outside 0361

##### Open pull requests touching `mise.toml` or `tasks/`

Taken: 2026-12-16 03:14:34 UTC.

Queries:

- `gh pr list --state open --limit 200 --json number,title,headRefName,author,files,url`
- then, for every open PR,
  `gh api --paginate "repos/{owner}/{repo}/pulls/<n>/files?per_page=100" --jq '.[].filename'`
  filtered on `^(mise\.toml$|tasks/)`.

The second query is needed because `gh pr list --json files` stops at 100
files. That truncation is why the research's preview ("no open PR touches
`mise.toml` or `tasks/`") was wrong. Each file list is the PR's diff against
its own base branch, and several PRs are stacked.

| PR | Work item | Base | Touches | Build-changing? | Changes the report or `conditions`/`host`? | Reason | Recommend |
|---|---|---|---|---|---|---|---|
| #264 `PP-906-escape-linear-bound-markdown` | PP-906 (parent PP-167) | `main` | `tasks/lint/config_test_support.py` | yes | no | it widens the `lint:config-test-support:check` guard to a second crate. That lint is cheap, but the PR (154 files) adds `work-adapters` test-support and Rust tests that `test:unit:cli` runs on every warm no-op run | **held back** |
| #271 `PP-994-generic-set-model-indexing-and-api` | PP-994 (parent PP-868) | #265's branch | `tasks/README.md`, `tasks/lint/crate_dependencies.py`, `tasks/lint/store_duplication.py`, `tasks/public_api.py` | yes | no | it adds `declarations`, `design-declarations` and `research-declarations` crates to `public-api:check`'s list (`public-api:check` is in `default`), plus new crates and tests | **held back** |
| #296 `PP-1002-topic-view` | PP-1002 (parent PP-868) | #293's branch | `mise.toml` (only the description of `eval:ask-and-report`), `tasks/README.md`, `tasks/eval/ask_and_report/*`, `tasks/lint/crate_dependencies.py`, `tasks/public_api.py` | yes | no | it adds `views` and `unicode-text` to `public-api:check` and `research-views` as an adapter, plus new crates and tests. Its `mise.toml` edit alone would not be build-changing | **held back** |
| #262 `PP-995-research-sources-parser` | PP-995 | `main` | none | out of scope | no | touches neither `mise.toml` nor `tasks/` | none |
| #265 `PP-996-library-links-by-document-id` | PP-996 | #262's branch | none | out of scope | no | touches neither `mise.toml` nor `tasks/` | none |
| #293 `PP-999-set-page-reference-design` | PP-999 | #271's branch | none | out of scope | no | touches neither `mise.toml` nor `tasks/`, but it is stacked on #271, so it cannot merge before #271 does | none |

No open PR touches `tasks/measure.py`, `tasks/shared/build_measurement/` or
the record schema. So no entry is marked as changing `measure:compare-builds`'
report or the record's `conditions` or `host` fields, and no `relates_to`
edge is needed.

##### Open Linear issues tagged `build-system` that are not children of 0361

First attempt: at 2026-12-16 03:13:21 UTC,
`accelerator linear search --label build-system --limit 250` failed with
`E_TOKEN_CMD_FAILED`, because 1Password was locked.

Second attempt: at 2026-12-16 03:27:14 UTC, with 1Password unlocked, the
same query failed with `E_SEARCH_UNKNOWN_LABEL: no team in scope carries
label "build-system"`. Linear has no such label. The catalogue lists none,
and synced issues carry no labels: `accelerator linear show PP-131` gives
`labels: null`. The tag exists only in `meta/work/`.

The query that replaced it was taken at 2026-12-16 03:27:45 UTC:

- `accelerator linear search --state <S> --limit 250` for each open state:
  - Backlog: 588 issues
  - Todo: 9
  - In Progress: 9
  - In Review: 0

  That makes 606 open issues.
- Each identifier was matched against `meta/work/<id>-*.md`. 321 open
  issues have no local work item.
- The ones from the accelerator era (PP-7xx and above) were read with
  `accelerator linear show <id>`. Older ones belong to other projects
  (Infrablocks, Logicblocks, 'derivative' and so on).

Result:

- PP-806 to PP-859 are Linear duplicates of local items left by the
  re-key. Each one's description opens with the local item's alias: for
  example, PP-859 "# 0274" is local PP-804 (alias 0274). Of these, only
  PP-859, the duplicate of PP-804, is tagged `build-system` locally. It is
  held through PP-804, and it has no local work item to edit.
- PP-1004 to PP-1009 and PP-940 have no local item, and none is
  build-system work:
  - PP-1004: activity rows
  - PP-1005: Linear rewrite audit
  - PP-1006 to PP-1009: doc-type declarations
  - PP-940: a skill check
- PP-705 to PP-711 are other projects' work: competitor analysis, and the
  Infrablocks and Logicblocks GHA migrations.
- The open local items tagged `build-system` outside 0361 are PP-131,
  PP-804 and PP-961, as in the earlier preview.

So no new entry was found. In Linear, PP-906, PP-994 and PP-1002 are In
Progress, and PP-131, PP-804 and PP-961 are in Backlog.

| Item | Status | Build-changing? | Changes the report or `conditions`/`host`? | Reason | Decision |
|---|---|---|---|---|---|
| PP-961 (0369) | draft | yes | no | it makes `default` mirror CI, changing `default`'s task set | already held: PP-962 `blocks` it, and it has `blocked_by: PP-962` |
| PP-131 | draft, not started | yes, if done | no | moving pyrefly from `strict` to the `all` preset changes `types:check`, which `default` runs | **held back** |
| PP-804 (Linear duplicate PP-859) | draft, not started | yes, if done | no | moving every `gh` call in `tasks/` into one shared module refactors build-system code and its tests | **held back** |

##### Edits made (change `lpqsnvpz`)

- PP-962 `blocks`: add PP-906, PP-994, PP-1002, PP-131 and PP-804, keeping
  PP-961.
- Each of those work items gets `blocked_by: work-item:PP-962`.
- All five are Toby Clemson's, so there was no other author to tell.
- PP-962's Dependencies section names the five held-back items.
- PP-962's stale `blocked_by` entries (PP-954, PP-955, PP-958, PP-959 and
  PP-942) stay, by the owner's decision.
- Each pull request has a work item, so no hold comment was needed on
  #264, #271 or #296.

The hold ended when the closing comparison ran on 2026-12-16: at close-out
the five `blocked_by: work-item:PP-962` entries and their `blocks` entries
on PP-962 were removed (change `ozvkznuy`). PP-962 still blocks PP-961.
Because the hold was added and released within this PR, the five held-back
work items show no net change in its diff.

#### Second outside-work query (Phase 4, step 1, just before the commit was chosen)

Taken: 2026-12-16 08:32:57 UTC, with `~/pp-962-evidence/outside-work-query.sh`
from the workspace root. Output saved to
`~/pp-962-evidence/outside-work-query-2.txt`.

Result: nothing new.

- Open PRs touching `mise.toml` or `tasks/`: #296 (PP-1002), #271 (PP-994)
  and #264 (PP-906), all held back. The touched files are the same as in
  Part 2.
- Open local `build-system` items outside 0361: PP-131, PP-804 (both held
  back) and PP-961 (already held). PP-953 is listed too, because it is 0361
  itself and not its own child.
- Open Linear issues with no local work item: PP-705 to PP-711, PP-806 to
  PP-859, PP-940 and PP-1004 to PP-1009. All of these were judged in Part 2.
  The only one that is build-system work is PP-859, the duplicate of PP-804,
  which is held through PP-804.

### Exempt set

The `kTCCServiceDeveloperTool` rows with `auth_value` 2, captured before any
reboot or session:

```text
captured: Wed Dec 16 09:48:00 UTC 2026
com.ScooterSoftware.BeyondCompare|2
com.anthropic.claudefordesktop|2
com.apple.Terminal|2
com.googlecode.iterm2|2
com.jetbrains.CLion|2
com.jetbrains.PhpStorm|2
com.jetbrains.WebStorm|2
com.jetbrains.datagrip|2
com.jetbrains.dataspell|2
com.jetbrains.dotmemory|2
com.jetbrains.dottrace|2
com.jetbrains.fleet|2
com.jetbrains.gateway|2
com.jetbrains.goland|2
com.jetbrains.intellij|2
com.jetbrains.intellij-EAP|2
com.jetbrains.mps|2
com.jetbrains.pycharm|2
com.jetbrains.rider|2
com.jetbrains.rubymine|2
com.jetbrains.rustrover|2
com.jetbrains.space.desktop|2
com.mitchellh.ghostty|2
```

`com.jetbrains.intellij-EAP` keeps its grant in every condition. System
Settings > Privacy & Security > Developer Tools does not list it, so it
cannot be turned off there, and no IntelliJ IDEA EAP app is installed, so no
process can use it. `none` therefore turns off 22 of the 23 exempt apps
(plan Decision Log D11).

### Captures, one per committed record

All three records are at `f693fb1e65` on `main`, on `engywook` on AC Power.

**Screenshot timing.** The screenshots were not taken between each capture
and its session, as the work item asks. By file birth time, in UTC:

- `none-project-structure.png` at 11:36:12 and `none-cargo.png` at
  12:05:46, after the `none` session started at 10:50:42, in the same boot.
- `devtools-project-structure.png` at 13:38:35 and `devtools-cargo.png` at
  13:38:42, after the `devtools` session started at 13:09:14, in the same
  boot.
- `devtools+ide-exclusion-project-structure.png` at 14:06:05, in voided
  attempt 2's boot (13:41:31), before the kept session's reboot at
  14:24:28. It shows the same condition's exclusions, not the kept boot.

The evidence that each condition held is its capture, taken after the
reboot and before the session. For `devtools+ide-exclusion` that is the
kept capture's `.iml` `excludeFolder` lines; IDE exclusions persist across
reboots. 0361's owner signed off this timing on 2026-12-16.

#### `none`: `build_2026-12-16T105042Z_engywook_warm-no-op_none`

```text
captured: Wed Dec 16 10:30:06 UTC 2026
kern.boottime: { sec = 1797414674, usec = 301330 } Wed Dec 16 09:51:14 2026
com.ScooterSoftware.BeyondCompare|0
com.anthropic.claudefordesktop|0
com.apple.Terminal|0
com.googlecode.iterm2|0
com.jetbrains.CLion|0
com.jetbrains.PhpStorm|0
com.jetbrains.WebStorm|0
com.jetbrains.datagrip|0
com.jetbrains.dataspell|0
com.jetbrains.dotmemory|0
com.jetbrains.dottrace|0
com.jetbrains.fleet|0
com.jetbrains.gateway|0
com.jetbrains.goland|0
com.jetbrains.intellij|0
com.jetbrains.intellij-EAP|2
com.jetbrains.mps|0
com.jetbrains.pycharm|0
com.jetbrains.rider|0
com.jetbrains.rubymine|0
com.jetbrains.rustrover|0
com.jetbrains.space.desktop|0
com.mitchellh.ghostty|0
      <excludeFolder url="file://$MODULE_DIR$/.venv" />
ghostty: 1.4.0
intellij: IU-263.9005.22
TERM_PROGRAM=ghostty
run id: build_2026-12-16T105042Z_engywook_warm-no-op_none
```

**[screenshot, see "Screenshots to attach" below]** `none-project-structure.png` (Project Structure: no folder but
`.venv` excluded) and `none-cargo.png` (Cargo tool window: no Cargo project
attached).

#### `devtools`: `build_2026-12-16T130914Z_engywook_warm-no-op_devtools`

```text
captured: Wed Dec 16 13:09:01 UTC 2026
kern.boottime: { sec = 1797426015, usec = 517852 } Wed Dec 16 13:00:15 2026
com.ScooterSoftware.BeyondCompare|2
com.anthropic.claudefordesktop|2
com.apple.Terminal|2
com.googlecode.iterm2|2
com.jetbrains.CLion|2
com.jetbrains.PhpStorm|2
com.jetbrains.WebStorm|2
com.jetbrains.datagrip|2
com.jetbrains.dataspell|2
com.jetbrains.dotmemory|2
com.jetbrains.dottrace|2
com.jetbrains.fleet|2
com.jetbrains.gateway|2
com.jetbrains.goland|2
com.jetbrains.intellij|2
com.jetbrains.intellij-EAP|2
com.jetbrains.mps|2
com.jetbrains.pycharm|2
com.jetbrains.rider|2
com.jetbrains.rubymine|2
com.jetbrains.rustrover|2
com.jetbrains.space.desktop|2
com.mitchellh.ghostty|2
      <excludeFolder url="file://$MODULE_DIR$/.venv" />
ghostty: 1.4.0
intellij: IU-263.9005.22
TERM_PROGRAM=ghostty
run id: build_2026-12-16T130914Z_engywook_warm-no-op_devtools
```

**[screenshot, see "Screenshots to attach" below]** `devtools-project-structure.png` and `devtools-cargo.png`.

#### `devtools+ide-exclusion`: `build_2026-12-16T142637Z_engywook_warm-no-op_devtools+ide-exclusion`

```text
captured: Wed Dec 16 14:26:29 UTC 2026
kern.boottime: { sec = 1797431068, usec = 370574 } Wed Dec 16 14:24:28 2026
com.ScooterSoftware.BeyondCompare|2
com.anthropic.claudefordesktop|2
com.apple.Terminal|2
com.googlecode.iterm2|2
com.jetbrains.CLion|2
com.jetbrains.PhpStorm|2
com.jetbrains.WebStorm|2
com.jetbrains.datagrip|2
com.jetbrains.dataspell|2
com.jetbrains.dotmemory|2
com.jetbrains.dottrace|2
com.jetbrains.fleet|2
com.jetbrains.gateway|2
com.jetbrains.goland|2
com.jetbrains.intellij|2
com.jetbrains.intellij-EAP|2
com.jetbrains.mps|2
com.jetbrains.pycharm|2
com.jetbrains.rider|2
com.jetbrains.rubymine|2
com.jetbrains.rustrover|2
com.jetbrains.space.desktop|2
com.mitchellh.ghostty|2
      <excludeFolder url="file://$MODULE_DIR$/.venv" />
      <excludeFolder url="file://$MODULE_DIR$/cli/target" />
      <excludeFolder url="file://$MODULE_DIR$/cli/visualiser/frontend/node_modules" />
      <excludeFolder url="file://$MODULE_DIR$/docs-site/node_modules" />
ghostty: 1.4.0
intellij: IU-263.9005.22
TERM_PROGRAM=ghostty
run id: build_2026-12-16T142637Z_engywook_warm-no-op_devtools+ide-exclusion
```

**[screenshot, see "Screenshots to attach" below]** `devtools+ide-exclusion-project-structure.png` (the three
folders Excluded). `devtools+ide-exclusion-cargo.png` is optional: the
requirement asks for the Cargo screenshot only for `none` and `devtools`.

#### Voided `devtools+ide-exclusion` attempts

Their captures are left out, as the work item allows; they are named here so
the record set is explained.

- Attempt 1, `build_2026-12-16T134712Z_engywook_warm-no-op_devtools+ide-exclusion`:
  `failed_tasks` was `["test:integration:research"]`. In run 3 only,
  `test_lexer_differential.py::test_no_string_the_guard_passes_smuggles_anything`
  raised `FileNotFoundError` for `cli/target/debug/accelerator-research`,
  which looks like a race with a parallel task replacing the binary. Not
  clean, so retaken.
- Attempt 2, `build_2026-12-16T140812Z_engywook_warm-no-op_devtools+ide-exclusion`:
  passed the record bar, but ran in the same boot as attempt 1 (boot 13:41:31
  UTC), so its caches were warmer than the other conditions'. Voided and
  retaken after a fresh reboot (plan Decision Log D12).

### Comparability

- `none → devtools`: first line
  `conditions differ: host_settings (none → devtools)`.
- `devtools → devtools+ide-exclusion`: first line
  `conditions differ: host_settings (devtools → devtools+ide-exclusion)`.

### 0361's closing comparison

```text
conditions match
previous: build_2026-11-01T143523Z_engywook_warm-no-op_devtools (3 runs)
current: build_2026-12-16T130914Z_engywook_warm-no-op_devtools (3 runs)
wall-clock: 315.1 s → 189.6 s, -125.4 s (×0.602), beyond noise
syspolicyd: 0.3 s → 1.7 s, +1.4 s (×5.219), beyond noise
XprotectService: 0.0 s → 0.0 s, +0.0 s (no ratio from zero), within noise
ide: 558.9 s → 167.0 s, -391.9 s (×0.299), beyond noise
fsnotifier: 1.9 s → 0.6 s, -1.3 s (×0.335), beyond noise
task set: added lint:corpus-identity:check, test:integration:design-automation, test:integration:eval-fixtures, test:integration:evals, test:integration:release-guard; removed build:cli:corpus:dev, build:cli:research:dev, build:cli:vcs:dev
units compiling: 50 → 2, -48 (×0.040)
units checking: 45 → 46, +1 (×1.022)
units documenting: 17 → 17, +0 (×1.000)
units total: 112 → 65, -47 (×0.580)
```

The attribution of each added or removed task is in PP-953's Technical
Notes under "Closing comparison".

### Screenshots to attach

> **Placeholder: the author must attach these before review.** They are in
> `~/pp-962-evidence/` on `engywook`. See "Screenshot timing" above for when
> each was taken.

- [ ] `none-project-structure.png`: Project Structure, no folder but `.venv`
  excluded.
- [ ] `none-cargo.png`: Cargo tool window, no Cargo project attached.
- [ ] `devtools-project-structure.png`: Project Structure, no folder but
  `.venv` excluded.
- [ ] `devtools-cargo.png`: Cargo tool window, no Cargo project attached.
- [ ] `devtools+ide-exclusion-project-structure.png`: Project Structure,
  `cli/target`, `cli/visualiser/frontend/node_modules` and
  `docs-site/node_modules` excluded.

## Testing

- [x] `mise run check` exits 0.
- [x] `mise run test:unit:tasks --filter measured_effect`: 81 passed.
- [x] `mise run test:unit:tasks --filter contributing`: 8 passed, including
  the three named tests.
- [x] `mise run test:unit:tasks --filter committed_build_record`: 26 passed
  (the new records are read by the existing committed-record tests).
- [x] Bare `mise run` exited 0 at the end of the plan's Phase 7.
- [x] Each record passes the record bar, and `f693fb1e65` is on `main`'s
  ancestry.
- [x] Re-running the closing comparison reproduces its saved output byte for
  byte.
- [ ] The screenshots are attached (author, see above).

## Notes for Reviewers

- **Most of the diff is data.** The three records are about 15,800 lines;
  the plan, research and reviews about 3,600. The code to review is
  `tests/support/measured_effect.py`, its tests, `test_contributing.py` and
  the `CONTRIBUTING.md` subsection.
- **Keep the commit order.** The records commit must stay a direct child of
  `f693fb1e65`, the commit the records name, so merge without rebasing that
  commit (a merge commit keeps it as is).
- **Accepted deviations**, each in the plan's Decision Log:
  `com.jetbrains.intellij-EAP` keeps its grant under `none` (D11); the kept
  `devtools+ide-exclusion` record is the third attempt (D12); the screenshots
  were taken after the sessions started, and one in an earlier boot of the
  same condition, signed off by 0361's owner.
- **Citation cells may carry trailing text.** The checker requires a cell to
  start with the report's figure and to have the required and none of the
  forbidden phrases; anything after that is allowed, by design (D2).
- **This PR also closes PP-953.** Its local target, children, kept tests
  and kept `default` closure are met. Its criterion that no pull-request
  CI job exceeds 12 minutes is not (integration macOS median 26.6 min,
  integration ubuntu 19.9, unit macOS 18.6), so it moves to a new epic,
  PP-1014, which relates to PP-953.
- **After merge:** PP-961 is still blocked by PP-962 and can now start.

https://claude.ai/code/session_01HEhrwWEkmiFwNJz1ywBP7s
