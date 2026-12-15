---
type: "work-item"
id: "PP-962"
title: "Measure and cite the macOS host settings' effect on the build"
date: "2026-11-02T11:40:46+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-953"
blocked_by: ["work-item:PP-954", "work-item:PP-955", "work-item:PP-958", "work-item:PP-959", "work-item:PP-942"]
blocks: ["work-item:PP-961"]
relates_to: ["work-item:PP-960"]
source: "work-item:PP-960"
tags: ["build-system", "performance", "documentation", "macos"]
last_updated: "2026-12-13T17:04:32+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
external_id: "PP-962"
aliases: ["0370"]
---

# PP-962: Measure and cite the macOS host settings' effect on the build

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

`CONTRIBUTING.md`'s "Faster local builds on macOS" describes two host
settings, the Developer Tools exemption and the IDE exclusions, and what
each costs, but not what each saves. This item, also known as 0370,
measures each setting with `measure:build` on the reference host,
`engywook`. It commits the three condition records, cites the changes in
`CONTRIBUTING.md`, and pins the citation with tests.

The item also produces the closing record of its parent epic, 0361
(PP-953). The `devtools` condition record is 0361's closing record, and
this item runs 0361's closing comparison against 0368 (PP-960)'s baseline,
or against a re-measurement of it if the host has changed. The two jobs
are bundled on purpose: the item is not done until the closing comparison
passes. So it waits until every build-changing child of 0361 has landed or
been abandoned, which makes it, in effect, the epic's last child.

## Context

0368 built `measure:build`, recorded the warm no-op baseline and wrote the
host guidance. It split this measurement out because the condition records
had to wait for its build-changing siblings, while the harness and the
baseline had to land before them. At the time of the split there were three
such siblings: 0362 (PP-954), 0363 (PP-955) and 0367 (PP-959). Three more
were added later: 0366 (PP-958), PP-1011 and 0371 (PP-942).

The research attributed 44–78 CPU-s per run to `syspolicyd` and 270–380
CPU-s to IntelliJ, but never separated their effect by experiment. 0368's
baseline (`devtools` settings, 315.1 s median at `007b2dd6`) is not reused
as any of this item's condition records, because it predates the siblings'
changes.

0362, 0363, 0364 (PP-956), 0365 (PP-957), 0366, 0367 and 0391 (PP-943)
have all landed. 0364, 0365 and 0391 change the build too, but they had
landed before they could be listed here, so they are not blockers. A full
warm no-op record at `b3235cda` (2026-12-04) had a median of 221.1 s,
before 0366 landed. Two more children of 0361 followed. 0371, now done,
fixes `dev:stop` orphaning watcher children. Taking the records after it
means the guidance cites the build as the epic leaves it. PP-1011, still
a draft, lets clippy and pup compile alongside a real frontend build
instead of waiting for it. That changes only runs with a frontend change: a warm no-op run skips
`build:frontend`, so PP-1011 is not build-changing and does not block
this item.

0361's 200 s criterion is judged "once every child's build change has
landed" on a warm no-op `--runs 3` record under `devtools`, taken on the
reference host. That is this item's `devtools` condition record, so one
session serves both purposes. This item changes only documentation and
tests, so the `default` build the record measures is the build 0361 closes
on.

Terms:
- A **condition record** is one of this item's three records.
- A **build-changing** change can alter the tasks a warm no-op `default`
  run runs, or how long they take. Every record here, and 0361's 200 s
  criterion, measure that state. A build-changing child of 0361 is one
  whose change does.
- The **measurement conditions** are the fields of a record's `conditions`
  that `measure:compare-builds` compares: `hostname`, `model`,
  `os_version`, `mise_jobs`, `cache_state`, `mode`, `isolated_tasks` and
  `host_settings`. The first four come from the host. The rest are set by
  the `measure:build` invocation.
- The **exempt set** is the `kTCCServiceDeveloperTool` rows with
  `auth_value` 2 on the host before the `none` settings change. It must
  include Ghostty and IntelliJ IDEA. In 0368's Phase 8 check it held
  Ghostty, IntelliJ IDEA (`com.jetbrains.intellij-EAP`), PyCharm and
  RustRover. That list is what to expect, not the definition. `none` removes
  exactly the exempt set, and `devtools` restores exactly it.
- A **step** is one consecutive pair of condition records: `none` →
  `devtools`, then `devtools` → `devtools+ide-exclusion`.
- A **subject** is the wall-clock, or one tracked process by its record
  key: `syspolicyd`, `XprotectService`, `ide` or `fsnotifier`.
- A change is **within noise** when the later median falls inside the
  earlier record's minimum–maximum range, and **beyond noise** when it
  falls outside it. With one run there is no range, and the verdict is
  `unjudged`. Records that pass the record bar have three runs, so they
  never produce `unjudged`. The **noise words** are "within noise",
  "beyond noise" and "not distinguishable from noise".
- `compare_records` sorts each subject's change into one kind, deciding in
  this order:
  1. **tracked differently**: the two records track the process by
     different patterns, so it is not compared;
  2. **change in presence**: the process's `presence.standing` is not
     `measured` in at least one of the records (it is `absent`, or
     `flagged` as absent in some runs or unreadable). A process whose
     standing is `absent` in both records is the special case **absent
     from both**;
  3. **change from idle**: measured in both, with an earlier median of
     0.0 CPU-seconds. The report gives it with "no ratio from zero", plus a
     noise verdict;
  4. **measured change**: measured in both, with an earlier median above
     0.0. The report gives it in seconds, as a ratio, and with a noise
     verdict.
- `commit.matched` is true when the checkout was at the recorded commit at
  both the start and the end of the session. A **fetch failure** is a
  failed download from GitHub releases or the RustSec database, listed in
  the record's `fetch_failures`.
- **TCC** is macOS's privacy-permission store. Its system database holds
  the Developer Tools list as `kTCCServiceDeveloperTool` rows, with
  `auth_value` 2 for an allowed app.
- The **record bar** is `jq -e '.fetch_failures == [] and .commit.matched
  and (.runs | length) == 3 and .conditions.cache_state == "warm-no-op"
  and .conditions.mode == "full" and ([.summary.processes | to_entries[] |
  select(.key != "XprotectService") | .value.presence.standing] |
  all(. == "measured"))'`. A record is **clean** when it passes it.
- The **stop case** is the outcome Requirement 1 defines, when a clean
  baseline cannot be taken at `007b2dd6`.
- The **three folders** are the ones `CONTRIBUTING.md` names:
  `cli/target`, `cli/visualiser/frontend/node_modules` and
  `docs-site/node_modules`.

## Requirements

1. Read the host's four host conditions (`hostname -s`, `sysctl -n
   hw.model`, `sw_vers -productVersion`, `mise settings get jobs`) and
   compare them with 0368's baseline (`engywook`, `Mac16,5`, 26.3, 8). If
   any differs, re-measure the baseline commit `007b2dd6` under `devtools`
   before the condition records, following `tasks/README.md`'s steps for
   re-measuring the baseline. Like each condition record, the session
   follows a reboot and a capture (Requirement 4), with the host in its
   `devtools` state. Commit that record. It is then the baseline for
   Requirement 9, in place of 0368's.

   It is the stop case when two attempts at `007b2dd6` fail for the same
   cause, and that cause is one a retake cannot fix. Such causes include:
   - the launcher release that the commit pins is no longer published;
   - an advisory published since the baseline fails `deny:check`;
   - a pinned toolchain or package can no longer be fetched.

   In the stop case, record the cause and the failing output in 0361's
   Technical Notes under "Closing comparison". The item then stays open,
   and nothing from it merges, until 0361's owner decides how 0361's 200 s
   criterion is judged. The rest of the work may be prepared meanwhile.
2. Before choosing the commit, build a list in two parts, and record when
   each part was taken and the query that produced it:
   - **0361's children**, each marked build-changing or not with a
     one-line reason. Add every open build-changing child to `blocked_by`,
     and wait for it. A blocker marked not build-changing discharges its
     edge. Taking this part fixes the set of children for this item. A
     build-changing child added to 0361 later needs its own closing
     comparison before 0361 can close, owned by that child;
   - **open build-changing work outside 0361**: open Linear issues tagged
     `build-system` that are not children of 0361, and open pull requests
     that touch `mise.toml` or `tasks/`. Each item is marked build-changing
     or not with a one-line reason. Each build-changing item is either
     added to this item's `blocks`, as 0369 (PP-961) is, so it merges only
     after the closing comparison, or deliberately included. An included item is
     added to `blocked_by` and must land first, like a child of 0361.

   Once every blocker has cleared, update each entry's status to landed
   (with its merge commit), abandoned or not build-changing. That updated
   list goes in the pull request's description.
3. Take three warm no-op records with `mise run measure:build -- --runs 3
   --keep --host-settings <label>`, at one commit on `main` of which every
   landed build-changing child's merge commit is an ancestor. Take them in
   the order `none`, `devtools`, `devtools+ide-exclusion`, after any
   re-measured baseline. For each condition: change the settings, reboot,
   open Ghostty and IntelliJ IDEA on the repository, take the capture
   (Requirement 4), then run. The three conditions:
   - `none`: the exempt set removed from Developer Tools, and none of the
     three folders excluded in IntelliJ IDEA;
   - `devtools`: the exempt set restored, and none of the three folders
     excluded;
   - `devtools+ide-exclusion`: the exempt set, and the three folders marked
     Excluded in IntelliJ IDEA.

   IntelliJ IDEA excludes `cli/target` by itself when `cli/` is attached
   as a Cargo project. For `none` and `devtools`, detach it, or turn off
   that automatic exclusion, so that `cli/target` is indexed.
4. Capture the exempt set, with its capture time (`date -u`), before any
   reboot or session, a re-measured baseline's included. Then, after each
   reboot and before each session of a committed condition record or of a
   re-measured baseline, capture:
   - the capture time (`date -u`) and the boot time (`sysctl
     kern.boottime`);
   - the `kTCCServiceDeveloperTool` rows, with `client` and `auth_value`;
   - IntelliJ IDEA's excluded folders for the repository, including any it
     added by itself.

   When the session ends, add the run id of the record it produced to the
   capture.

   Put the exempt set, and one capture per committed record, in the pull
   request's description, together with Requirement 2's list. Captures from
   sessions that were retaken are not needed.
5. Retake a record under any of the retake conditions in `tasks/README.md`'s
   "Taking a baseline or condition record", or when it is not clean. A
   retake happens at the same commit, after a fresh reboot and capture.
6. Check comparability with `mise run measure:compare-builds -- <none>
   <devtools>` and `… <devtools> <devtools+ide-exclusion>`. Each must name
   exactly `host_settings` as differing. Commit the three records.
7. Add `### Measured effect` under `CONTRIBUTING.md`'s "Faster local builds
   on macOS", built from the two comparison reports:
   - the host (`engywook`, Apple M4 Max, its macOS version) and the
     commit's first 8 characters;
   - a table with one row per step and subject. Its first column is the
     step, exactly `none → devtools` or `devtools →
     devtools+ide-exclusion`. Its second column is the subject, exactly
     `wall-clock` or the process's record key. The remaining columns hold
     the change, as follows:
     - a measured change: the report's text from the first median through
       the ratio, for example `315.1 s → 267.7 s, -47.4 s (×0.850)`;
     - a change from idle: the report's text from the first median through
       the signed seconds, for example `0.0 s → 3.2 s, +3.2 s`, and the
       words "from idle", with no ratio;
     - absent from both: the words "not running under either setting";
     - any other change in presence: each label's standing in words, in
       the step's order (for example "ran under `none`, not under
       `devtools`"), with no ratio and no noise words;
     - for a measured change or a change from idle within noise, the words
       "not distinguishable from noise on the reference host". No other row
       carries any noise words;
   - a sentence saying the second step is the IDE exclusion's effect "on
     top of the exemption";
   - the three record paths, each as a list item `` `<label>`: `<path>` ``;
   - a sentence saying the ratios "carry over to other Macs" but the
     absolute seconds do not;
   - a pointer to `mise run measure:build -- --host-settings <label>` for
     measuring another Mac.
8. Add three tests to `tests/unit/tasks/test_contributing.py`, as the
   Acceptance Criteria describe, that check the section against the
   committed records.
9. Run 0361's closing comparison: `mise run measure:compare-builds --
   <baseline> <devtools>`, where `<baseline>` is
   `meta/measurements/build_2026-11-01T143523Z_engywook_warm-no-op_devtools.json`,
   or the record from Requirement 1 if one was taken. Its first line must
   report no differing condition. In 0361's Technical Notes, under
   "Closing comparison", record:
   - the baseline's path and the `devtools` record's path;
   - the `devtools` record's median wall-clock and the report's median
     wall-clock change;
   - each task added to or removed from the `default` task set, with the
     work item and merge commit that added or removed it. The operator
     traces these, because the report lists only task names: with `git log
     -S '<task name>' <baseline commit>..<commit> -- mise.toml tasks/`,
     taking the work item from the commit.

## Acceptance Criteria

- [ ] Given the three condition records, then:
      - they are labelled `none`, `devtools` and `devtools+ide-exclusion`;
      - they share one `commit.id` on `main`, of which the merge commit of
        every entry marked landed and build-changing in Requirement 2's
        list is an ancestor;
      - each passes the record bar.
- [ ] Given the pull request's description, then it holds Requirement 2's
      updated list, with the time each part was taken and its query. Every
      build-changing child of 0361 is marked landed or abandoned. Every
      build-changing item outside 0361 is either in this item's `blocks`
      or marked landed, as a deliberately included item.
- [ ] Given a re-measured baseline from Requirement 1, if one was taken,
      then its `commit.id` starts with `007b2dd6`, it is labelled
      `devtools`, it passes the record bar, it is committed under
      `meta/measurements/`, and it is the baseline cited in 0361's
      "Closing comparison".
- [ ] Given the pull request's description, then it holds the exempt set,
      which includes Ghostty and IntelliJ IDEA, and one capture per
      committed record. Each capture names its record's run id, and its
      times are ordered as follows: the previous record's `started_at`,
      then its own boot time, then its own capture time, then its record's
      `started_at`. The first capture's boot time comes after the exempt
      set's capture time. Excluded folders are judged on the three folders
      only, whoever excluded them. In each capture:
      - for `none`: no `kTCCServiceDeveloperTool` row with `auth_value` 2
        for any member of the exempt set, and none of the three folders
        excluded;
      - for `devtools`, and for a re-measured baseline: every member of the
        exempt set with `auth_value` 2, and none of the three folders
        excluded;
      - for `devtools+ide-exclusion`: those rows, and all three folders
        excluded.
- [ ] Given each step's pair of condition records, when
      `measure:compare-builds` compares them, then it names exactly
      `host_settings` as differing.
- [ ] Given `CONTRIBUTING.md`, when a contributor reads "Measured effect",
      then it holds everything Requirement 7 lists.
- [ ] Given `tests/unit/tasks/test_contributing.py`, then:
      - `test_the_measured_effect_cites_three_condition_records` checks
        that each `` `<label>`: `<path>` `` item names a file under
        `meta/measurements/` whose `conditions.host_settings` is that
        label; that exactly three items appear, labelled `none`,
        `devtools` and `devtools+ide-exclusion`; that the three records
        share one `commit.id`; that the
        section contains that id's first 8 characters and the records'
        `host.hostname`, `host.chip` and `host.os_version`; and that it
        contains "on top of the exemption" and "carry over to other Macs";
      - `test_every_cited_change_matches_the_comparison` runs
        `compare_records` over each step's records, and renders each
        comparison with `comparison_report`. It checks that the table's
        (step, subject) pairs are exactly those the two comparisons
        produce, each in one row. For each subject, it finds that row and
        checks it against the subject's kind of change:
        - a measured change: the row holds the report's text from the
          first median through the ratio;
        - a change from idle: the row holds the report's text from the
          first median through the signed seconds, the words "from idle",
          and no `×`;
        - absent from both: the row shows "not running under either
          setting";
        - any other change in presence: the row names both labels in the
          step's order, each beside its own standing as `compare_records`
          gives it, with no `×` and no noise words.

        "Not distinguishable from noise on the reference host" appears in a
        row exactly when the report judges that change within noise, and no
        other noise words appear in any row. The
        test fails, naming the subject, on a subject tracked differently,
        on an `unjudged` verdict, or on any kind it does not handle;
      - `test_the_measured_effect_points_at_measure_build` checks that the
        section contains `mise run measure:build -- --host-settings`.
- [ ] Given the change, then the three tests pass and `mise run` exits 0.
- [ ] Given the baseline from Requirement 9 and the `devtools` condition
      record, when `measure:compare-builds` compares them, then its first
      line reports no differing condition. And 0361's "Closing comparison"
      gives both records' paths, the `devtools` record's median wall-clock,
      the median wall-clock change, and the work item and merge commit
      behind each task added to or removed from the `default` task set.
      Those tasks are exactly the ones the report lists as added or
      removed.
- [ ] Given the stop case, then 0361's "Closing comparison" records the
      cause and the failing output of both attempts. The closing-comparison
      criterion stays unmet, nothing from this item has merged, and the
      item stays open.

## Open Questions

- In the stop case only: how is 0361's 200 s criterion judged without a
  comparable baseline? 0361's owner decides this, and records the decision
  in 0361. Outside the stop case there are no open questions.

## Dependencies

- Blocked by: 0362 (PP-954), 0363 (PP-955), 0366 (PP-958), 0367
  (PP-959) and 0371 (PP-942), all done. PP-1011 blocked this
  item until it was marked not build-changing: it changes nothing a warm
  no-op run does.
  Abandoning a blocker, or marking it not build-changing in Requirement 2's
  list, discharges its edge: the item no longer waits on it. Any
  build-changing child of 0361 that is open when Requirement 2's list is
  taken becomes a blocker too, and so does any outside work that list
  deliberately includes.
- Blocked by, in the stop case only: the decision by 0361's owner, Toby
  Clemson, recorded in 0361, on how its 200 s criterion is judged. That
  decision also says when 0369 may merge, because the closing comparison
  0369 waits for will not run.
- Blocks: 0369 (PP-961), which merges only after the closing comparison,
  because it changes the `default` build. 0369 is not a child of 0361, so
  its change is deliberately outside the closing record. Requirement 2
  adds any other open build-changing work outside 0361 to `blocks` in the
  same way, unless that work is deliberately included.
- Gates: the parent epic 0361 (PP-953), as its child. 0361 cannot close
  without this item's `devtools` record and closing comparison.
- Resources:
  - the reference host `engywook`, with Ghostty and IntelliJ IDEA
    installed and both allowed under Developer Tools, on AC power, with
    automatic macOS and background security updates paused for the
    sessions;
  - an operator who can change its Developer Tools settings and reboot it,
    three or four times;
  - a terminal with Full Disk Access, set up before the first capture, to
    read the system TCC database;
  - the host to itself for the sessions: no commits and no heavy builds in
    any other workspace of the repository.
- External: GitHub releases and the RustSec advisory database. A fetch
  failure voids the record, and it is retaken at the same commit. A
  re-measured baseline also needs everything `007b2dd6` pins to still be
  fetchable. In particular, its launcher release must stay published
  until 0361 closes, as `tasks/README.md` requires.
- Related: 0368 (PP-960), which built `measure:build`,
  `measure:compare-builds` and the host guidance this item cites into.

## Assumptions

- Ratios between the conditions carry over to other Macs; absolute
  figures do not.
- The guidance targets JetBrains IDEs, the only IDEs observed.

## Technical Notes

- A reboot follows every settings change, so a capture taken after the
  reboot shows the settings in force for the whole session, and no app can
  be running with a setting from before. The full order is: capture the
  exempt set; then, if needed, reboot, capture and take the re-measured
  baseline, with the host still in its `devtools` state; then take the
  three condition records, `none` first.
- Capture the TCC rows with `sqlite3 "/Library/Application
  Support/com.apple.TCC/TCC.db" "select client, auth_value from access
  where service = 'kTCCServiceDeveloperTool'"`, from a terminal with Full
  Disk Access.
- Capture the excluded folders with `grep -h excludeFolder` over the
  project's `.idea/*.iml` and module `.iml` files, and confirm in IntelliJ
  IDEA's Project Structure, which also shows exclusions it adds by itself.
  The criteria judge only the three folders. Exclusions the IDE adds to
  other folders are allowed in every condition.
- Keep IntelliJ IDEA open on the repository for every condition, or its
  CPU never shows. Run on AC power: `--keep` warns about battery, and the
  record holds `host.power.source`, but the record bar does not check it.
- At about 221 s a run, a warm `--runs 3` session takes roughly 15
  minutes. With a reboot per condition, the three records take about an
  hour of operator time. A re-measured baseline (Requirement 1) adds one
  more session.
- The settings are measured cumulatively (neither, then the exemption, then
  both), not as a 2×2 grid. So the effect of the IDE exclusion without the
  exemption is not isolated.
- The comparison report renders a measured change as `315.1 s → 267.7 s,
  -47.4 s (×0.850), beyond noise`, a change from idle with `(no ratio from
  zero)`, and a process absent from both records as `did not run in any
  'none' or 'devtools' run`. These figures illustrate the format only. The
  test takes its expected strings from `comparison_report`, so that it
  checks against what the report prints, not against a copy of its
  formatting.
- The record cannot show whether the exemption is in force:
  `XprotectService` is `measured` at 0.0 CPU-s in the existing `devtools`
  records, not absent. Hence the settings captures. Under `devtools`, that
  makes the second step's `XprotectService` row a change from idle.
- The tests tie "Measured effect" to the comparison report's format and to
  the record's `conditions` and `host` fields. A later change to either
  must update the section and its tests together.
- Check ancestry with `git merge-base --is-ancestor <merge> <commit>` for
  each landed child.

## Drafting Notes

- Split from 0368's Requirement 9 and Phase 10 of its plan, at the
  operator's request, so 0368 could close before its siblings landed.
- Added 0366 as a blocker, so the cited figures describe the build the epic
  leaves rather than one already superseded. For the same reason, added
  PP-1011 and 0371 once they became children of 0361.
- Later dropped PP-1011 as a blocker. Once reframed, it changes only runs
  with a frontend change, and every record here is warm no-op. Narrowed
  the build-changing definition to the warm no-op state for the same
  reason, so PP-1011 owes no closing comparison of its own.
- Made the `devtools` record double as 0361's closing record, since both
  are the same measurement. 0361's criterion reads "once every child's
  build change has landed", so this item, a child, can supply it.
- Kept the closing comparison here rather than in a sibling task, at the
  operator's choice. In the stop case the whole item waits on 0361's
  decision, rather than shipping the citation alone.
- Placed the closing comparison in 0361's Technical Notes, as the epic is
  where its 200 s criterion is judged. Whether the median is under 200 s is
  0361's acceptance, not this item's.
- Requirement 5 and the record bar defer to `tasks/README.md`'s retake list
  rather than restate it, since a restated copy had drifted. The bar is the
  plan's check for a condition record, plus the warm no-op conditions.
  `commit.matched` stays, because the list does not cover it.
- Moved the re-measurement of a drifted host from Assumptions into
  Requirement 1, triggered by any of the four host conditions, so the
  closing comparison names its baseline in every case.
- Proved each setting with a reboot after every change, and ordered each
  capture between its boot and its record's `started_at`. App start times
  were rejected as evidence, because a removed TCC row leaves no
  timestamp.
- Defined the exempt set as the allowed rows present before `none`, and
  required it to include the terminal and the IDE, so `devtools` restores
  what `none` removed and cannot be a no-op.
- Made Requirement 2's list of 0361's children an artefact in the pull
  request, so the blocker set can be checked and is frozen at a known
  moment.
- Detached the Cargo project for `none` and `devtools` rather than
  allowing the IDE's automatic `cli/target` exclusion, so the IDE
  exclusion step measures what the guidance asks contributors to change.
- Bounded the check on outside work to `build-system` issues and pull
  requests that touch `mise.toml` or `tasks/`, so the check has an end.
- Asked for a table with fixed step and subject names, and took the kinds
  of change and their order from `compare_records`, so the test can tie
  each figure to its row.
- The RUSTSEC-2026-0414 fix (`56cba4e8de`) is an ancestor of `007b2dd6`, so
  that advisory does not fail `deny:check` at the baseline commit. Only
  advisories published since then could.
- Kept the priority at medium, though this item gates the high-priority
  epic's close, because nothing can start until its blockers land.

## References

- Split from: 0368 (PP-960)
- Parent: 0361 (PP-953)
- Plan: `meta/plans/2026-10-30-PP-960-build-performance-measurement-harness.md`
  (Phase 10, where this item is 0370). This item supersedes Phase 10's
  steps and criteria. Phase 10's "Requirement 9" is 0368's, not this
  item's.
- Procedures: `tasks/README.md`, "Taking a baseline or condition record",
  including its steps for re-measuring the baseline
- Extends: `CONTRIBUTING.md`, "Faster local builds on macOS"
- Baseline: `meta/measurements/build_2026-11-01T143523Z_engywook_warm-no-op_devtools.json`
- Latest full warm no-op record before refinement:
  `meta/measurements/build_2026-12-04T121353Z_engywook_warm-no-op_devtools.json`
- Source: `meta/research/codebase/2026-10-28-full-build-duration-contention-and-slowness.md`
- Review: `meta/reviews/work/PP-962-measure-and-cite-the-macos-host-settings-effect-on-the-build-review-1.md`
- Related: 0362 (PP-954), 0363 (PP-955), 0364 (PP-956), 0365 (PP-957),
  0366 (PP-958), 0367 (PP-959), 0369 (PP-961), 0371 (PP-942), 0391
  (PP-943), PP-1011
