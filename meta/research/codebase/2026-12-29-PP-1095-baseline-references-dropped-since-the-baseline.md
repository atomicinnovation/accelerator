---
type: "codebase-research"
id: "2026-12-29-PP-1095-baseline-references-dropped-since-the-baseline"
title: "How the 312 baseline references dropped since 5682cc35 can be accounted for in the repository"
date: "2026-12-29T14:39:00+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1095"
parent: "work-item:PP-1095"
relates_to: ["codebase-research:2026-12-21-PP-1049-coverage-check-against-the-baseline-inventory", "codebase-research:2026-12-21-PP-1051-baseline-inventory-model-and-generator"]
topic: "How the 312 baseline references dropped since 5682cc35 can be accounted for in the repository"
tags: ["research", "codebase", "baseline-coverage", "experiment-ledger", "baseline-inventory", "measure"]
revision: "3f3e74fcfae4a399c12dd6e3d73cd24c37ab0ff9"
repository: "accelerator"
last_updated: "2026-12-29T14:39:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How the 312 baseline references dropped since 5682cc35 can be accounted for in the repository

**Date**: 2026-12-29T14:39:00+00:00
**Author**: Toby Clemson
**Git Commit**: 3f3e74fcfae4a399c12dd6e3d73cd24c37ab0ff9 (on `main@origin` `c5a37b17`)
**Branch**: none (jj workspace `baseline-references`)
**Repository**: accelerator

## Research Question

PP-1095 asks for each of the 312 baseline references that
`measure:check-coverage` reports missing over runs 52288254054/1,
52295065038/3 and 52339719958/1 to be accounted for in the repository. This
research finds which commit dropped each reference, and whether each commit
is ordinary or a CI change. It also finds how the coverage check, the
experiment ledger and the inventory can carry that accounting, and what
caused the one `test:unit:frontend` reference.

## Summary

- **Every one of the 311 non-frontend references has exactly one dropping
  commit.** The method was to collect pytest ids at every commit in
  `5682cc35..d66ee540` that touches an affected file, and at each such
  commit's parent. Each reference is collected at the baseline, is not
  collected at `d66ee540` (the counted runs' tree), and disappears at
  exactly one commit. No collection failed.
- **16 CI-change commits drop 304 references.** They come from 10 pull
  requests: #320, #322, #326, #331, #332, #333, #336, #339, #343 and #349.
  `20ff4f86` (#336) alone drops 160: it parametrised `test_comparison.py`'s
  `compare` fixture, so each test now runs as `[per-speed-class]` and
  `[pooled]`.
- **3 ordinary commits drop 7 references:** `e9453571` (4), `f62118f5` (2)
  and `fbbaf691` (1).
- **The frontend reference was damaged in the CI log, not by the
  generator.** The saved ubuntu log of source run 50716900970/1 holds
  EF BF BD ×3 where `→` belongs. invoke decodes a task's output in
  1000-byte chunks, each on its own, so a multi-byte character split across
  two chunks becomes replacement characters (`tasks/notices.py:273-275`).
  The inventory cannot be hand-edited, because it must regenerate byte for
  byte.
- **What the coverage check can carry today:**
  - Gate change entries carry no commit field. Their heading text is kept
    and printed in the mapping, so a retrospective entry can name its
    commit in its heading.
  - Ordinary removals are CLI-only. The new ledger section needs:
    - its own parser beside `gate_changes.py`;
    - a template in the ledger;
    - test updates in `tests/unit/tasks/test_experiment_ledger.py`;
    - README changes in the coverage section (`tasks/README.md:1811-1913`).
- **Retrospective gate change replacements must name the id at `d66ee540`**,
  since a replacement is accounted for only when it is found in the counted
  runs (`references.py:79-117`). Some references were renamed more than once.

## Detailed Findings

### Attribution of the 311 references

The method:

- The ids were collected with `pytest --collect-only -q` over the 21
  affected test files, in a scratch jj workspace.
- That covered 95 non-merge commits in `5682cc35..d66ee540` that touch the
  files, plus their parents, plus the baseline and `d66ee540`: 159
  collections in all.
- A reference's identity is the inventory's reference text after
  `<leaf>|<os>|`. Both OSes share one identity.
- The dropping commit is the one commit `c` whose parent collects the
  identity and `c` does not.
- A commit is a CI change by PP-1049's rule: its first-parent diff touches a
  path under `.github/` or `tasks/`, or the root `mise.toml`
  (`tasks/shared/baseline_coverage/named_commits.py:21-22,71-76`).

| Commit | PR | Kind | References | Files (both OSes) |
|---|---|---|---|---|
| `20ff4f86fc5d` | #336 | CI | 160 | `shared/ci_timing/test_comparison.py` (154), `shared/ci_timing/test_comparison_report.py` (6) |
| `4730306f4f71` | #343 | CI | 44 | `ci_experiment/test_annotations.py` (2), `test_budget.py` (24), `test_push.py` (6), `test_run_plan.py` (2), `test_schedule.py` (10) |
| `1a9b6e5a68dc` | #331 | CI | 22 | `ci_experiment/test_history.py` (8), `test_runs.py` (14) |
| `7306b004f0d1` | #349 | CI | 12 | `ci_experiment/test_annotations.py` (2), `test_budget.py` (4), `test_gate.py` (4), `test_push.py` (2) |
| `c555f401140b` | #320 | CI | 12 | `ci_experiment/test_commands.py` (4), `test_gate_job.py` (2), `test_generator.py` (4), `test_guard.py` (2) |
| `7803472d8c21` | #331 | CI | 10 | `ci_experiment/test_runs.py` (10) |
| `8b0b6d6ddd99` | #331 | CI | 8 | `ci_experiment/test_schedule.py` (8) |
| `cd9d0a6bf41b` | #343 | CI | 6 | `ci_experiment/test_commands.py` (2), `test_push.py` (2), `test_schedule.py` (2) |
| `546182dbed8f` | #336 | CI | 6 | `ci_experiment/test_push.py` (6) |
| `97e6d2869c70` | #320 | CI | 4 | `ci_experiment/test_commands.py` (2), `test_runs.py` (2) |
| `e94535710672` | #322 | ordinary | 4 | `ci_experiment/test_guard.py` (4) |
| `5129bdca62b4` | #322 | CI | 4 | `ci_experiment/test_guard.py` (4) |
| `e09b9fdfae28` | #326 | CI | 4 | `shared/ci_timing/test_run_copy.py` (4) |
| `08dbe9101818` | #339 | CI | 4 | `test_git.py` (4) |
| `e3b520d32a01` | #333 | CI | 4 | `test_rust_cache_workflow.py` (4) |
| `a9691d30f6a8` | #343 | CI | 2 | `ci_experiment/test_actions_state.py` (2) |
| `9d7fa9426531` | #332 | CI | 2 | `shared/ci_timing/test_record.py` (2) |
| `f62118f57738` | #333 | ordinary | 2 | `test_cpu_count_report_workflow.py` (2) |
| `fbbaf691b962` | #264 | ordinary | 1 | `tests/integration/pup/test_import_rule.py` (1) |

The full list per commit is in the appendix. Whether each dropped id was
removed or replaced, and by which id at `d66ee540`, is not yet worked out.
That mapping has to be built for each retrospective entry:

- Compare the ids each commit adds with those it drops; the commit's added
  ids range from 0 (`e3b520d3`) to 235 (`20ff4f86`).
- Follow each added id forward to `d66ee540`.

The work items behind the pull requests (from the merge branch names) are:

- #320 and #322: PP-1015
- #326: PP-1051
- #331: PP-1062
- #332 and #336: PP-1063
- #333: PP-1066
- #339: PP-1033
- #343: PP-1072
- #349: PP-1078

### The coverage check today

- **Order of work.** `check_coverage` (`tasks/measure.py:4678-4784`) does
  the following in order:
  - reads the inventory;
  - parses the ledger's `## Gate changes` (`read_gate_changes`, `:4755`);
  - builds `NamedCommit`s from `--removed`/`--renamed` (`_named_commits`,
    `:4635-4647`), raising on the first unreadable argument;
  - calls `judge_coverage` (`coverage.py:106-131`).
- **Gate change parsing** (`gate_changes.py`):
  - The section is found by `"\n## Gate changes\n"` and runs to the next
    `"\n## "` (`:43-44,530-541`). Entries split on `^#### (.+)$` (`:45`).
  - The heading text is kept as `GateChange.entry`, and on every item and
    malformed entry. That text is the only place an entry can name a commit.
  - `Gate` and `Replaced by` are required (`:512-513`). Each of the five
    list fields holds either `none` or items (`:429-445`).
  - A replacement's original reference must be in the inventory. The
    replacement only has to parse (`:310-324`).
  - An item that does not parse becomes a `MalformedEntry`, and the others
    still apply (`:489-491`). Any malformed entry fails `holds`
    (`coverage.py:70-72`).
- **Named commits** (`named_commits.py`):
  - `named_commit` splits at the last `=`. It requires a 40-hex SHA and a
    reference the inventory holds, and raises `UnreadableNamedCommitError`
    otherwise (`:38-61`).
  - `_why_rejected` checks four things in order (`:92-120`). If any fails,
    the commit is rejected:
    - the checkout holds the commit;
    - the baseline does not contain it;
    - a counted pipeline run contains it;
    - it is no CI change.
  - There is no deduplication. In `references.py:225-233`
    (`_named_by_reference`), an accepted judgement outweighs a rejected one
    for the same reference. This is plan D26 of PP-1049, tested at
    `test_references.py:462`.
- **Precedence** (`references.py:236-252`):
  - Any named-commit judgement routes its reference to `by_named_commit`,
    even a rejected one, and the gate change entries for that reference are
    then ignored. A rejected named commit gives `MISSING`.
  - So a recorded ordinary entry that is refused shadows a gate change entry
    for the same reference. The plan must keep the two sets apart, or
    decide that precedence on purpose.
- **Lane counts** (`lane_counts.py:54-82`). The expected count is the
  baseline count, minus the accepted named removals and the gate change
  removals and replacements, plus the replacement references that are not
  baseline references. Accepted renames do not lower the count.
- **Report** (`coverage_report.py`, `coverage_document.py`):
  - "Named commits" prints one line per judgement (`:68-78,189`).
  - `--mapping` prints `entry: <heading>` for gate changes, or
    `named commit: <kind> at <commit>` (`:152-164`).
  - `NamedCommitEntry` and `ReferenceMapping` are in the JSON document
    (schema_version 1, `coverage_document.py:65-70,136-144,162`).
  - A recorded entry needs to show where it came from: the ledger or an
    argument.
- **Errors** are in `errors.py`. All are `CiTimingRefusedError`, which exits
  1.

### The experiment ledger and its tests

- **Sections, in order:**
  - Templates (`### Iteration`, `### Gate change` 76-100, `### Closure below
    target`, `### Abandoned child`, `### Runner speed calibration`,
    `### Classifying measure search`, `### Runner speed probe check`);
  - Iterations (193);
  - Gate changes (2074, one entry at 2076-2126);
  - Closures below target;
  - Abandoned children;
  - Runner speed calibrations;
  - Classifying measure searches;
  - Runner speed probe checks.
- **Conventions** (ledger lines 25-34):
  - Append to the section for the entry's kind, from its template, filling
    every field.
  - Write one sub-bullet per item on a single line, as reference text.
  - A Gate change entry amended after its pull request merged carries one
    dated note above its fields saying when, on whose decision and why.
  - "No other entry carries text outside its fields".
  - A retrospective entry, written after its commit merged, fits the dated
    note convention.
- **What `tests/unit/tasks/test_experiment_ledger.py` pins:**
  - `FIELDS_BY_KIND` (18-87) pins the template kinds and fields in order
    (126-133).
  - `RECORD_SECTIONS` (104-112) pins the exact `## ` headings in order
    (136-138).
  - A hard-coded tuple pins the kinds named in the opening paragraph
    (166-173).
  - Helpers are in `tests/unit/tasks/ledger_templates.py`. An extra kind
    needs no helper change.
  - The per-entry checks for classifying measure searches (245-296) are the
    pattern for checking every entry of a new kind.
- **Only `gate_changes.py` reads the ledger in production.** Synthetic
  ledgers are built in `test_gate_changes.py:114-128`,
  `saved_sets.py:164-165` and `coverages.py:83`.

### The frontend reference

- **The inventory entry.** It is
  `meta/measurements/PP-1014-baseline-inventory/tests/test%3Aunit%3Afrontend.json:16666`
  (ubuntu only), and it also appears in the inventory `.md`'s
  one-OS-identities table (line 1530). Both frontend lanes come from source
  run 50716900970/1.
- **The bytes.** The saved copy is
  `~/.local/share/accelerator/pp-1014-baseline/copies/50716900970/attempt-1/logs/job-156500024292.txt`,
  line 21214. It holds `efbf bdef bfbd efbf bd` before ` var(--tk-ddel)`.
  The same log garbles four `✓` marks, which do not change test names.
- **The generator reads strictly.** It decodes with
  `log_archive.py:37` and `run_copy.py:126`, and parses with
  `runner_reports.py:316-367`.
- **The cause** is invoke's per-chunk decode on the runner
  (`tasks/notices.py:273-275`). Fresh runs' logs, e.g.
  `.accelerator-measure/ci/52295065038/attempt-3/logs/job-161751250224.txt`,
  read `e2 86 92` there but carry stray U+FFFD elsewhere.
- **What a correction has to respect:**
  - `measure:baseline-inventory --check` (`baseline_inventory/regeneration.py:179-200`)
    requires byte-for-byte regeneration.
  - PP-1051 requires any change to keep that, or to bump the inventory
    format version (`ci_timing/baseline_inventory.py:51,882`; README 1628).
  - The choices (`baseline_inventory/choices.py:22,199-212`, format 2) have
    no field that renames an identity, and the saved copies are digested.
  - So a true correction is a new recorded choice plus regeneration (Q2
    option A), or a matching rule in the coverage check (option B).

## Code References

- `tasks/measure.py:4635-4647`: `_named_commits`.
- `tasks/measure.py:4678-4784`: the `check-coverage` task.
- `tasks/shared/baseline_coverage/gate_changes.py:31-45,117-178,301-324,401-445,489-567`:
  the ledger parsing and `GateChangeLedger`.
- `tasks/shared/baseline_coverage/named_commits.py:21-151`: `NamedCommit`,
  its parsing and its judging.
- `tasks/shared/baseline_coverage/references.py:28-31,63-117,211-252`: the
  accounting.
- `tasks/shared/baseline_coverage/lane_counts.py:54-82`: the expected
  counts.
- `tasks/shared/baseline_coverage/coverage_report.py:68-78,152-164,189`: the
  text report.
- `tasks/shared/baseline_coverage/coverage_document.py:65-70,136-144,296-310`:
  the JSON document.
- `tests/unit/tasks/shared/baseline_coverage/`, the tests and their
  builders:
  - `histories.py` (`FakeHistory`);
  - `inventories.py`, `records.py`, `coverages.py` and `saved_sets.py`;
  - `test_gate_changes.py` (`entry`, `ledger`, `parsed`);
  - `test_named_commits.py`;
  - `test_named_commit_judgement.py` (real jj and git repositories);
  - `test_references.py`, `test_lane_counts.py`, `test_coverage.py` and
    `test_check_coverage_task.py`.
- `tests/unit/tasks/test_experiment_ledger.py:18-173`: the ledger's
  structure.
- `tasks/README.md:1811-1913`: the coverage docs. The ordinary removals
  paragraph is at 1860-1876, and `test_measure.py` asserts the `--removed`
  syntax string.
- `tasks/notices.py:273-275`: invoke's 1000-byte chunk decode.

## Architecture Insights

- **The ledger is the coverage check's only committed accounting source.** A
  section beside `## Gate changes`, parsed the same way, keeps one source of
  truth. A separate file would split it.
- **PP-1049's CI-change rule works on paths alone.** Build-system tests
  change alongside `tasks/`, so nearly every test rename in
  `tests/unit/tasks/` is a CI change. Ordinary records will mostly carry
  test-only commits and other components' tests.
- **A named-commit judgement shadows gate change accounting**, even when it
  is rejected. If recorded entries join the named set, a refused recorded
  entry hides a valid gate change entry for the same reference. The plan
  should keep the recorded entries in their own domain type, or refuse a
  reference that both a record and a gate change entry claim.
- **PP-1049's D26 already lets an accepted judgement beat a rejected one.**
  The work item's "same reference with two different commits is refused" is
  stricter. It should apply within the ledger record, where it is a
  malformed entry, and leave D26 as it is for arguments.
- **Retrospective entries are content, not code.** They can land apart from
  the tooling, once the user approves them.

## Historical Context

- `meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`:
  - L130-132: decision 2, the ordinary removal rule;
  - L274-284: the CI-change definition;
  - L204-210: the ledger holds approved gate changes;
  - L365-373: out of scope.
- `meta/plans/2026-12-21-PP-1049-check-coverage-against-the-baseline-inventory.md`:
  - D6, D8, D19-D21, D26 and D28, which define the named-commit rules.
- `meta/plans/2026-12-26-PP-1022-redesign-release-guard.md`:
  - D40 put PR #358's renames in its gate change entry;
  - D41 gave the 312 to PP-1095.
- `meta/reviews/prs/362-review-1.md:52-61,109-116`:
  - a baseline move must not fail open;
  - a committed record must still refuse CI changes.
- `meta/measurements/PP-1014-experiment-ledger.md`:
  - lines 1279-1288: the 2026-12-28 decisions;
  - lines 1765-1798: the post-merge coverage notes. They call the 312
    "ordinary", which this research refutes.

## Related Research

- `meta/research/codebase/2026-12-21-PP-1049-coverage-check-against-the-baseline-inventory.md`
- `meta/research/codebase/2026-12-21-PP-1051-baseline-inventory-model-and-generator.md`

## Open Questions

- **Q1 and Q2**, in the pass-back file: the retrospective gate change
  entries, and how to correct the frontend identity.
- **Old-to-new mapping for each CI-change commit's replacements.** It is
  derivable from the collected ids at each commit, followed forward to
  `d66ee540`. It is not yet done.
- **Later drops.** A later run set will meet references dropped after
  `d66ee540`. Its gate change author records them, under the documentation
  this item adds.
- **The root fix for invoke's chunked decode in CI** should be a follow-up
  item. It is out of PP-1095's scope.

## Appendix: references by dropping commit

Each line is a reference identity with the OSes it is dropped on, written
as the inventory writes it.

### `20ff4f86fc5d472d4031225eb6c276b522048c63` (#336, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[macos-intel]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[ubuntu]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_arms_mixing_pull_request_and_main_paths_are_refused`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_outside_a_macos_stratum_paths_are_not_compared`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_failed_task_in_a_candidate_repetition_rejects`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_gate_job_is_no_figure_under_test`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_off_the_cpu_count_is_left_out_of_its_figure`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_without_the_lane_counts_zero`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[macos]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[ubuntu]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[baseline-candidate]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[candidate-baseline]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_slower_candidate_regresses_its_experiment_figure`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[macos]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[ubuntu]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_an_arm_of_four_landed_repetitions_is_too_few`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[macos]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[ubuntu]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_gate_jobs_give_no_figure_and_are_never_left_out`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_oses_are_never_one_figure`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_slugs_are_never_one_figure`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_a_run_left_out_as_not_qualifying_rejects`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_the_baseline_does_not_reject`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_task_failing_in_a_job_outside_the_stratum_still_rejects`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_an_arm_improved_but_for_one_failed_task_is_rejected`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_the_same_arm_without_the_failure_is_accepted`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_a_bare_task_run_in_several_steps_is_ambiguous`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_an_unknown_figure_lists_the_figures_in_the_stratum`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_fallen_lowest_count_is_rejected`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_one_candidate_run_falls_to_zero`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_the_candidate_is_rejected`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_in_one_leg_of_a_matrix_is_not_absent_from_the_other`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_moved_to_another_job_of_the_os_has_not_fallen`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_of_a_run_admitting_no_job_is_listed_as_left_out`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lowest_count_equal_to_the_baselines_is_no_fall`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_baseline_values_is_not_judged`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_values_is_not_judged`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_every_non_qualifying_run_is_left_out`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_without_it_a_non_qualifying_run_is_compared`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[across%20the%20arms]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[within%20an%20arm]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_two_attempts_of_one_run_are_two_runs`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_jobs_spread_is_its_median_minimum_and_maximum`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_task_run_in_more_than_one_step_is_named_with_its_step`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_tasks_timing_and_crates_are_figures_of_their_job`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_the_arms_name_their_resolved_runs`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_that_is_not_reported_is_left_out`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_through_a_job_off_the_cpu_count_is_left_out`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_with_its_ubuntu_job_on_4_cpus_is_admitted`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_failed_job_completed_and_is_admitted`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_on_another_os_is_not_in_the_stratum`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[job_fields0-the%20job%20ran%20off%20the%20stratum's%20CPU%20count]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[job_fields1-the%20job%20did%20not%20complete]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[job_fields2-the%20job%20ran%20with%20no%20reported%20CPU%20count]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_skipped_job_is_left_out_as_not_completed`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_an_ubuntu_job_is_admitted_on_any_cpu_count`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_it_carries_schema_version_1`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_it_round_trips`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_candidate_median_equal_to_the_baseline_minimum_is_within_noise`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_crate_count_rising_from_zero_is_rejected`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_above_the_baseline_maximum_is_rejected`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_below_the_baseline_minimum_is_accepted`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_equal_to_the_baseline_maximum_is_no_regression`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_above_the_baseline_maximum_is_rejected`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_below_the_baseline_minimum_is_accepted`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_equal_to_the_baseline_maximum_is_no_regression`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_below_the_baseline_minimum_is_accepted`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_exactly_5_percent_is_no_regression`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_more_than_5_percent_is_rejected`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_another_task_rising_rejects_a_task_under_test_that_improved`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_baseline_of_4_counted_runs_judges_nothing`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_non_qualifying_run_is_not_counted_when_only_qualifying_runs_are`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_run_whose_job_under_test_is_left_out_is_not_counted`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_an_arm_of_4_counted_runs_judges_nothing_not_even_a_regression`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_job_whose_time_is_not_reported_is_listed_as_left_out`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_lane_count_not_reported_is_listed_as_left_out`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_task_without_its_finished_in_line_is_listed_as_left_out`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_a_spread_is_printed_exactly_as_the_document_holds_it`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_each_figures_spread_is_printed_per_arm_in_its_unit`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_failing_tasks_regressions_and_figures_not_judged_are_listed`

### `4730306f4f71b9a4a5c0b50269366519b0198253` (#343, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_annotations.py::test_a_reason_is_titled_by_its_stable_name_and_says_what_it_means[at%20most%204%20macOS%20job-hours%20a%20day]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_budget.py::test_a_job_counts_to_the_utc_day_it_started`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_budget.py::test_a_job_started_at_midnight_counts_to_the_new_day`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_budget.py::test_a_sibling_counts_finished_durations_and_the_rest_at_their_timeouts[75-True]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_budget.py::test_a_sibling_counts_finished_durations_and_the_rest_at_their_timeouts[76-False]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_budget.py::test_an_unfinished_sibling_macos_job_counts_at_its_timeout`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_four_macos_job_hours_a_day[210-True]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_four_macos_job_hours_a_day[211-False]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_budget.py::test_macos_job_hours_do_not_hold_back_an_ubuntu_run`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_budget.py::test_queued_siblings_with_unexpanded_matrices_count_at_their_timeouts[105-True]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_budget.py::test_queued_siblings_with_unexpanded_matrices_count_at_their_timeouts[106-False]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_budget.py::test_the_daily_limits_clear_at_utc_midnight[macos%20job-hours]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_budget.py::test_the_daily_limits_clear_at_utc_midnight[runs]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_push.py::test_every_budget_limit_refuses_the_push_with_exit_75[at%20most%204%20macOS%20job-hours%20a%20day]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_push.py::test_off_peak_a_macos_pair_beyond_the_days_hours_alternates`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_push.py::test_off_peak_a_macos_pair_that_fits_the_day_is_pushed_together`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_run_plan.py::test_planned_macos_job_hours_sum_the_macos_jobs_timeouts`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_schedule.py::test_a_macos_pair_beyond_the_days_hours_alternates_off_peak`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_schedule.py::test_a_macos_pair_that_fits_the_day_is_paired_off_peak`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_schedule.py::test_a_pair_filling_the_days_macos_hours_exactly_still_fits[60-paired%20attempts]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_schedule.py::test_a_pair_filling_the_days_macos_hours_exactly_still_fits[61-alternating%20single-repetition%20attempts]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_macos_hours_already_used_today_count_against_the_pair`

### `1a9b6e5a68dc0394e9cc3c265c01ff8aa1af7b1d` (#331, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_history.py::test_only_an_attempt_that_did_not_land_goes_uncounted[landed-True]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_history.py::test_only_an_attempt_that_did_not_land_goes_uncounted[landing-True]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_history.py::test_only_an_attempt_that_did_not_land_goes_uncounted[not%20landed-False]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_history.py::test_only_an_attempt_that_did_not_land_goes_uncounted[pending-True]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate[cancelled-jobs2-cancelled]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate[cancelled-jobs3-cancelled]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate[failure-jobs0-rejected%20by%20its%20gate]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate[failure-jobs1-gate%20passed]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate[failure-jobs4-failed%20to%20start]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[in_progress-success-in%20flight]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[queued-success-in%20flight]`

### `7306b004f0d11d615292509115d5c0897e893f6d` (#349, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_annotations.py::test_a_reason_is_titled_by_its_stable_name_and_says_what_it_means[at%20most%2024%20experiment%20runs%20a%20day]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_24_experiment_runs_a_day_counting_the_planned_run[23-True]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_24_experiment_runs_a_day_counting_the_planned_run[24-False]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_counts_itself_once_among_the_days_runs[23-True]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_counts_itself_once_among_the_days_runs[24-False]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_push.py::test_every_budget_limit_refuses_the_push_with_exit_75[at%20most%2024%20experiment%20runs%20a%20day]`

### `c555f401140b4b1a3e646d2aca29b4b9a6f7fcb4` (#320, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_commands.py::test_a_refused_push_exits_by_the_class_of_its_refusal[ActionNotPinnedError]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_commands.py::test_generate_refuses_a_pipeline_without_the_gates_pinned_actions`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_gate_job.py::test_the_gate_copies_its_action_pins_from_the_pipeline`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_generator.py::test_generating_leaves_the_pipelines_unchanged`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_generator.py::test_the_gate_takes_its_action_pins_from_the_base`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_guard.py::test_each_compliant_variant_breaks_no_rule[gate%20pins%20at%20other%20full%20SHAs]`

### `7803472d8c210bc1f487305275384ec2230cb1d7` (#331, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_runs.py::test_a_known_runs_status_is_read_from_the_run_itself[completed-failure-jobs2-rejected%20by%20its%20gate]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_runs.py::test_a_known_runs_status_is_read_from_the_run_itself[completed-success-jobs1-gate%20passed]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_runs.py::test_a_known_runs_status_is_read_from_the_run_itself[in_progress-success-jobs0-in%20flight]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[completed-startup_failure-failed%20to%20start]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[completed-success-gate%20passed]`

### `8b0b6d6ddd99e7e9f50829c8e6e09c2ac1fa11ba` (#331, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_arm_with_fewer_landed_repetitions_goes_first[landed0-lacking0-baseline]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_arm_with_fewer_landed_repetitions_goes_first[landed1-lacking1-candidate]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_arm_with_fewer_landed_repetitions_goes_first[landed2-lacking2-baseline]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_arm_with_fewer_landed_repetitions_goes_first[landed3-lacking3-candidate]`

### `cd9d0a6bf41b844983f7f781d4c210a3e9aa9ad6` (#343, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_commands.py::test_a_refused_push_exits_by_the_class_of_its_refusal[AlternationPausedError]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_push.py::test_a_window_opening_off_peak_pairs_what_remains`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_schedule.py::test_an_experiment_on_macos_and_ubuntu_follows_the_macos_rule[state1-paired%20attempts]`

### `546182dbed8f43d20b360a7937e060784fd6da48` (#336, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_push.py::test_a_second_commands_pre_check_counts_the_first_ones_runs`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_push.py::test_landed_repetitions_follow_each_attempts_run`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_push.py::test_re_running_after_a_rejection_alternates_from_the_arm_behind`

### `97e6d2869c70cb417dc74346b687fd9b7266d7c0` (#320, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_commands.py::test_a_refused_push_exits_by_the_class_of_its_refusal[GateFailedWithoutReasonError]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_runs.py::test_a_failed_gate_with_no_recognised_annotation_has_no_reason`

### `e945357106727d03a1cc10c554ac0eab21c2b6a4` (#322, ordinary)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[another%20action%20at%20the%20tool%20install's%20position]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[the%20gate%20tool%20install's%20env%20changed]`

### `5129bdca62b4bafb83242ed3bcbff6e9e986eb4f` (#322, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[the%20gate%20tool%20install's%20mise_toml%20changed]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[the%20gate%20tool%20install's%20working_directory%20changed]`

### `e09b9fdfae28b3b2046c90380b12878a3bf761f1` (#326, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestOpen::test_an_incomplete_copy_names_what_is_missing_and_the_remedy[False-preserve%20the%20copy]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestOpen::test_an_incomplete_copy_names_what_is_missing_and_the_remedy[True-without%20--offline]`

### `08dbe91018184707262cc4f799cdbc776476f1dc` (#339, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/test_git.py::TestPush::test_pushes_over_a_token_authenticated_url_when_present`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/test_git.py::TestPush::test_pushes_to_origin_without_a_releaser_token`

### `e3b520d32a012ef0deb97dd4192f1749aa9fbef0` (#333, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-mise-action-given-the-token-on-every-ref]`
- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-mise-action-left-to-its-default-token]`

### `a9691d30f6a83546fdc351d5e3a81c24ac3c9e7e` (#343, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/ci_experiment/test_actions_state.py::test_a_finished_experiment_run_keeps_its_jobs_and_needs_no_plan`

### `9d7fa9426531d1cbe67f376156febdf4b25b1296` (#332, CI change)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/shared/ci_timing/test_record.py::test_a_later_schema_version_is_unreadable_naming_the_file`

### `f62118f5773894d78328178314fa356778dd86b3` (#333, ordinary)

- `test:unit:tasks|{macos,ubuntu}|tests/unit/tasks/test_cpu_count_report_workflow.py::test_the_cpu_count_form_rejects_known_bad_shapes[_set_up_the_runner_between_mise_and_the_report-check-cli]`

### `fbbaf691b96290190f1454e9528f9dc7f06c308e` (#264, ordinary)

- `test:integration:pup|{ubuntu}|tests/integration/pup/test_import_rule.py::test_work_adapters_body_rule_rejects_importing_adf`

