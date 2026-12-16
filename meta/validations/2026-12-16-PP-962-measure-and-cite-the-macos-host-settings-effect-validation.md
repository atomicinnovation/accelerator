---
type: "plan-validation"
id: "2026-12-16-PP-962-measure-and-cite-the-macos-host-settings-effect-validation"
title: "Validation Report: Measure and Cite the macOS Host Settings' Effect, and Run 0361's Closing Comparison Implementation Plan"
date: "2026-12-16T16:49:00+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-16-PP-962-measure-and-cite-the-macos-host-settings-effect"
tags: ["build-system", "performance", "documentation", "macos", "measurement"]
last_updated: "2026-12-16T16:59:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Measure and Cite the macOS Host Settings' Effect, and Run 0361's Closing Comparison

Scope: the jj stack `rzplollw` (records, parent `f693fb1e65` on `main`) to
`xulmksor` (Phase 7), with `@` empty on top; cumulative diff
`jj diff --from f693fb1e65 --to @`. Operator evidence read from
`~/pp-962-evidence/`.

The result was first `partial`, only because two operator-owned success
criteria were open (host restore, and the PR description). Every code, record
and documentation change is complete and verified, and no implementation
defect was found. The open items were resolved or handed to the pull request
the same day (see Resolution), so the result is now `pass`.

### Implementation Status

✓ Phase 1: The citation checker. Fully implemented
(`tests/support/measured_effect.py`, `tests/unit/tasks/test_measured_effect.py`,
81 tests)
✓ Phase 2: Preflight and the build-changing work list. Fully implemented
(evidence files present; dependency edits in `lpqsnvpz`)
✓ Phase 3: Re-measured baseline. Correctly skipped (host conditions matched
on the day)
✓ Phase 4: The three condition records. Fully implemented
✓ Phase 5: Verify and commit the records. Fully implemented; the user
confirmed the host restore
✓ Phase 6: Cite the measured effect. Fully implemented
✓ Phase 7: Closing comparison. Fully implemented; the "PR description holds
the evidence" box is ticked when the PR is raised

### Automated Verification Results

✓ `mise run check` exits 0
✓ `mise run test:unit:tasks --filter measured_effect`: 81 passed
✓ `mise run test:unit:tasks --filter contributing`: 8 passed
✓ `mise run test:unit:tasks --filter committed_build_record`: 26 passed
✓ `accelerator corpus frontmatter validate` passes for every changed file
under `meta/work/`, `meta/plans/` and `meta/research/`, 0361 included
✓ Each record passes the work item's record bar (`jq -e …` prints `true`)
✓ All three records share `commit.id`
`f693fb1e65320fc817b8054fb77f5368acbd80f8`, and
`jj log -r 'f693fb1e65 & ::main'` prints it
✓ `jj log -r 'rzplollw-'` is `f693fb1e65`; `jj diff -r rzplollw --name-only`
lists only the three `meta/measurements/` records
✓ `jj log -r 'rzplollw::@'` shows records → PP-1011 close → second review →
research and plan → Phase 1 → dependency edits → plan ticks → Phase 6 →
Phase 7 → `@`, with no bookmarks
✓ Re-running the closing comparison reproduces
`~/pp-962-evidence/compare-closing.txt` byte for byte
✓ Re-running each task's `diff_lines` query and `roots(<c>:: &
first_ancestors(main))` reproduces every candidate and merge cited in 0361
- `mise run` (bare) not re-run here; it exited 0 at the end of Phase 7

### Code Review Findings

#### Matches Plan:

- The support module follows the plan's shape: `faster_local_builds_in`,
  `MeasuredEffect.of`, `Citation.of` matching on `MeasuredChange`,
  `ChangeFromIdle` and `ChangeInPresence`, an `UncitableChangeError` for
  unjudged, tracked-differently and unhandled kinds, and a drifted report
  format. Each expected cell is cut from `comparison_report`'s own line.
- No comments in the new module or its tests.
- `test_contributing.py` has the three named tests as thin assertions over
  the committed records. `HEADING` is gone, and `_host_settings_prose` is
  built on `faster_local_builds_in` (D13).
- `CONTRIBUTING.md`'s `### Measured effect` holds everything Requirement 7
  lists: host `engywook`, Apple M4 Max, macOS 26.3, commit `f693fb1e`; a
  ten-row table whose cells match both saved step reports (the second step's
  wall-clock and its `XprotectService` change from idle carry the noise
  phrase, and no other row carries noise words); "on top of the exemption";
  "carry over to other Macs"; three `` `<label>`: `<path>` `` items; and the
  `mise run measure:build -- --host-settings <label>` pointer. The takeaway
  sentence gives no figures and agrees with the wall-clock rows. The lead-in
  is reconciled (D14).
- Records: labels `none`, `devtools`, `devtools+ide-exclusion`;
  `started_at` 10:50:42, 13:09:14 and 14:26:37 UTC, in order; all on
  `AC Power`; `commit.matched` true; host readings `engywook`,
  `Apple M4 Max`, `26.3`.
- Both step reports open with `conditions differ: host_settings (…)` naming
  only `host_settings`. The closing comparison opens with
  `conditions match`.
- 0361's `### Closing comparison` gives both paths, the `commit.id`, the
  first line, the median 189.6 s, the change
  `315.1 s → 189.6 s, -125.4 s (×0.602), beyond noise`, and one item per
  added or removed task. Those are exactly the five added and three removed
  tasks the report lists, each with its work item, commit and merge, and the
  other candidates each with a reason. The earlier "0370 adds …" sentence
  now points to the subsection. `last_updated` is bumped.
- Requirement 2's dependency edits: PP-962 `blocks` PP-961, PP-906, PP-994,
  PP-1002, PP-131 and PP-804, and each of the five new ones carries
  `blocked_by: work-item:PP-962`. No entry changes the report or the
  `conditions`/`host` fields, so no `relates_to` edge was needed.
- Capture times are ordered as the acceptance criteria require. The exempt
  set was captured at 09:48:00, and then for each record: boot, capture,
  `started_at` (09:51:14 < 10:30:06 < 10:50:42; 13:00:15 < 13:09:01 <
  13:09:14; 14:24:28 < 14:26:29 < 14:26:37), each after the previous
  record's `started_at`. All three captures show Ghostty 1.4.0, IntelliJ
  IDEA IU-263.9005.22 and `TERM_PROGRAM=ghostty`, and the TCC rows and
  `.iml` exclusions each condition requires.

#### Deviations from Plan:

- `com.jetbrains.intellij-EAP` keeps its Developer Tools grant under
  `none`. It cannot be removed in System Settings and no EAP app is
  installed (D11, accepted by the owner, disclosed in the PR draft). Strictly,
  the acceptance criterion for `none` reads "no row with `auth_value` 2 for
  any member of the exempt set", so the PR description must carry this
  explanation.
- The kept `devtools+ide-exclusion` record is the third attempt. The first
  was not clean; the second was voided by the operator because it shared a
  boot with the first (D12).
- Three tests were added beyond the plan's list, and two names were
  shortened to fit 80 columns (Phase 1 notes).
- IntelliJ IDEA release (`com.jetbrains.intellij`) used in place of the EAP
  build the plan first assumed.

#### Potential Issues:

- **Low: screenshot timing.** The Project Structure and Cargo screenshots
  were not taken between capture and session. By file birth time, in UTC:
  - `none-project-structure.png` was taken at 11:36:12 and
    `none-cargo.png` at 12:05:46. The session started at 10:50:42, and
    these are in the same boot.
  - `devtools-project-structure.png` was taken at 13:38:35 and
    `devtools-cargo.png` at 13:38:42. The session started at 13:09:14, and
    these are in the same boot.
  - `devtools+ide-exclusion-project-structure.png` was taken at 14:06:05,
    during voided attempt 2's boot (13:41:31). That is before the kept
    session's reboot at 14:24:28, so it is not from the kept record's boot.

  The work item asks for these screenshots after each reboot and before
  each session. The substance holds: each kept capture's `.iml`
  `excludeFolder` lines, taken before its session, show the right
  exclusions, and IDE exclusions persist across reboots. Recommended fix:
  in the PR description, say when each screenshot was taken. For
  `devtools+ide-exclusion`, rely on the kept capture's `.iml` lines, or
  say that the screenshot comes from the earlier boot in the same
  condition.
- **Low: stale plan note.** Phase 4's implementation note says
  `devtools+ide-exclusion-project-structure.png` "was not in the evidence
  folder at the end of Phase 5". The file is now present (and shows `.venv`,
  `cli/target`, `cli/…/frontend/node_modules` and `docs-site/node_modules`
  excluded). Recommended fix: update the note when the plan is next touched.
- **Observation: citation cell suffix.** `Citation.miscitations` checks that
  a cell starts with the report's figure and has the required and no
  forbidden phrases, so trailing text that is neither is accepted. This is
  deliberate (D2). It is not a defect.
- PP-962's own `status` is still `draft` and its acceptance-criteria boxes
  are unticked. Transition it when the PR merges.

### Manual Testing Required:

1. Host restore (Phase 5):
   - [x] Ghostty auto-update checks resumed
   - [x] IntelliJ IDEA plugin updates resumed
   - [x] The rest of `host-before.txt` confirmed (macOS updates and
     JetBrains Toolbox are reported restored; Ghostty's Full Disk Access
     and the Cargo project attachment are returned to their recorded state)

2. Pull request (Phase 7):
   - [ ] Post the description from `~/pp-962-evidence/pr-description-evidence.md`,
     with Requirement 2's list, the exempt set and the three captures, in
     the order the acceptance criteria require
   - [ ] Attach `none-project-structure.png`, `none-cargo.png`,
     `devtools-project-structure.png`, `devtools-cargo.png` and
     `devtools+ide-exclusion-project-structure.png`, noting their timing
     (see Potential Issues)
   - [ ] Confirm the held-back items' authors have been told

### Recommendations:

- Close the two open operator items, then tick them in the plan and set the
  plan's `status` to `done`.
- Add the screenshot-timing note to the PR description.
- Correct the stale Phase 4 note about the missing screenshot.
- After merge, unblock PP-961, PP-906, PP-994, PP-1002, PP-131 and PP-804,
  and move PP-962 to done.

### Resolution

Resolved with the user on 2026-12-16, after the report above was written:

- **Host restore**: done. The user confirmed it; Ghostty and IntelliJ IDEA
  pick up their restored update settings when reopened. Phase 5's box is
  ticked.
- **Screenshot timing**: signed off by the user. The plan's Phase 4 notes
  and `~/pp-962-evidence/pr-description-evidence.md` state when each
  screenshot was taken, and name the kept captures' `.iml` lines as the
  evidence for `devtools+ide-exclusion`.
- **Stale Phase 4 note**: replaced by the screenshot-timing note.
- **Pull request description**: handed to the pull request. Phase 7's box
  stays open until the pull request is raised with the drafted evidence
  and the screenshots.
- **Close-out**: the plan and PP-962 are `done`. The hold on PP-906,
  PP-994, PP-1002, PP-131 and PP-804 ended with the closing comparison, so
  their `blocked_by: work-item:PP-962` entries and PP-962's matching
  `blocks` entries are removed, and D10 is marked discharged. PP-962 still
  blocks PP-961. PP-962's acceptance-criteria boxes are left as they were.
