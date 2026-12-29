---
type: "pr-description"
id: "370"
title: "[PP-1095] Account for the baseline references dropped since the baseline"
date: "2026-12-29T19:47:23+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1095"
parent: "work-item:PP-1095"
relates_to: ["work-item:PP-1014", "work-item:PP-1022", "work-item:PP-1049", "work-item:PP-1051"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/370"
pr_number: 370
tags: ["build-system", "baseline-coverage", "experiment-ledger", "baseline-inventory", "measure"]
revision: "1e59321b365c1ae02d670493b015d8b896d2347d"
repository: "accelerator"
last_updated: "2026-12-29T22:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1095] Account for the baseline references dropped since the baseline

## Summary

`measure:check-coverage` reported `Coverage: lost` with 312 baseline references missing over PR #358's runs, none of them touched by any gate change in progress. This PR accounts for every one of them in the repository, so the check reports `Coverage: holds` over the same three runs with no `--removed` or `--renamed` arguments. 304 were dropped by 16 CI-change commits and get retrospective gate change entries; 7 were renamed by 3 ordinary commits and go in a new ledger section the check now reads; 1 was a misread in the runner's log, corrected through the inventory's recorded choices.

On 2026-12-29 the user approved the 16 retrospective gate change entries as they are (option A), including the D26 judgement calls listed under "Approving the retrospective gate change entries" below.

## Changes

- **Ordinary change records in the ledger.** The experiment ledger gains a `## Ordinary removals and renames` section, one entry per commit (heading `<12-char SHA>: <subject>`, Commit field with the full SHA, per-OS references removed or renamed). `measure:check-coverage` reads it with no argument needed, judging each record by the rules `--removed`/`--renamed` already follow (checkout holds the commit, baseline does not contain it, a counted run does, no CI path), plus one more: the commit must touch the reference's test file. A record no counted run reaches yet is "not applied" rather than rejected. `--removed`/`--renamed` stay and add to the records; the same claim counts once, a conflicting one is refused naming the record.
- **One ledger grammar.** `ledger_entries.py` holds the entry grammar shared by `## Gate changes` and the new section; `experiment_ledger.py` reads both sections as one ledger. `gate_changes.py` now reads through it.
- **The report.** Each named commit shows its verdict (accepted, rejected, not applied, with reason) and its origin (an argument or the record it is in); malformed entries name their section; `--mapping` names the record a commit is in. The coverage JSON document is now `schema_version` 2.
- **Named commit judgement.** A rejected commit names the rule it breaks, and a jj commit's changed paths include both sides of a move.
- **Inventory misread correction.** The recorded choices (format 3) gain `misread_identities`: the run, lane, identity as read, identity as it ran, and cause. The generator applies them before deriving anything, refusing one its lane does not report or whose leg also reports the real identity. The ubuntu `code-syntax.test.ts > … > .hljs-diff-deleted → var(--tk-ddel)` entry, whose arrow the runner's log damaged to three U+FFFD, is corrected and the inventory regenerated (index format 3); `measure:baseline-inventory --check` stays exact against the sealed copies.
- **Ledger content.** The 16 retrospective gate change entries, each with a dated note of the user's decision, and the 3 ordinary records; the ledger's opening paragraph widens its convention (D27) so an entry recorded after its commit merged carries that note and names its commit in its heading. `release-guard-canary-ubuntu`'s notes record the post-merge check holding.
- **Docs.** `tasks/README.md`'s coverage section documents the new section, that records are per OS, how they combine with the arguments, and that a gate change's author records any ordinary removals and renames the check lists. The `mise.toml` task description says the records apply.
- **Work item, plan, validation.** PP-1095's research, plan (with Decision Log), reviews and validation, and the work item marked done. On 2026-12-29 the user decided (option A) that the "If the baseline moves…" criterion is not applicable, its text unchanged: the baseline did not move, the references were recorded instead (decision 6, option A of Q1).

## Approving the retrospective gate change entries

Each entry lists exactly the baseline references whose pytest ids are collected at its commit's first parent but not at the commit, every commit touches a CI path, every replacement is collected at `d66ee540`, and no reference appears twice. Counts are per OS references, both OSes together (all in `test:unit:tasks`):

1. `97e6d2869c70` (#320) Name a gate that failed without a reason as reaching no verdict: 0 removed, 4 replaced
2. `c555f401140b` (#320) Run only the verified action refs in the experiment gate: 6 removed, 6 replaced
3. `5129bdca62b4` (#322) Install the gate's tools from a config the gate writes itself: 0 removed, 4 replaced
4. `e09b9fdfae28` (#326) Tell the operator to fetch a copy missing from the default root with measure:ci-run: 0 removed, 4 replaced
5. `1a9b6e5a68dc` (#331) Count a repetition as landed only when its own jobs succeeded: 10 removed, 12 replaced (by 14 ids)
6. `9d7fa9426531` (#332) Record the runner-speed probe and keep it out of the judged timings: 0 removed, 2 replaced
7. `8b0b6d6ddd99` (#331) Print landed and pending repetitions apart under one meaning each: 8 removed, 0 replaced
8. `7803472d8c21` (#331) Give a run listed in flight a type of its own: 2 removed, 8 replaced
9. `e3b520d32a01` (#333) Hand mise the job token in main.yml and withdraw its copy off main: 4 removed, 0 replaced
10. `20ff4f86fc5d` (#336) Judge experiment arms within each runner speed class: 0 removed, 160 replaced (by 314 ids)
11. `546182dbed8f` (#336) Top up the speed class an experiment is thinnest in: 0 removed, 6 replaced
12. `08dbe9101818` (#339) Read finalise's push outcome per ref instead of failing blind: 0 removed, 4 replaced
13. `4730306f4f71` (#343) Remove the CI experiment harness's daily macOS job-hours limit: 32 removed, 12 replaced
14. `cd9d0a6bf41b` (#343) Push macOS experiments as single-repetition attempts at any time of day: 0 removed, 6 replaced
15. `a9691d30f6a8` (#343) Fetch jobs only for runs in flight and stop reading job timings: 0 removed, 2 replaced
16. `7306b004f0d1` (#349) Raise the CI experiment harness's daily experiment-run limit to 60: 0 removed, 12 replaced

Total: 62 removed and 242 replaced, 304 references. The other 8: ordinary records `e94535710672` (#322, 4 renamed), `f62118f57738` (#333, 2 renamed) and `fbbaf691b962` (#264, 1 renamed, `test:integration:pup`), and the frontend misread.

### Judgement calls to check (D26)

D26 reads a dropped test's successor from its commit's diff: a test whose def or parameter the diff rewrites in place has a successor (followed to its id at `d66ee540`); a test the diff deletes, or whose cases it replaces with new data, is recorded as removed. The calls a reviewer could reasonably make differently:

- **`1a9b6e5a68dc`, the queued in-flight case.** `test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[queued-success-in flight]` is recorded **removed**: the commit dropped both the `queued` and `in_progress` cases, and its new test covers `in_progress` only. The `in_progress` case is **replaced by two successors**, `test_an_in_flight_run_listed_or_polled_reads_no_jobs[in_progress-listed]` and `[in_progress-polled]`. The 4 cases of `test_history.py::test_only_an_attempt_that_did_not_land_goes_uncounted` are recorded removed.
- **`8b0b6d6ddd99`, 4 re-parametrised cases recorded as removed.** `test_the_arm_with_fewer_landed_repetitions_goes_first` became `test_the_arm_with_fewer_repetitions_landed_or_pending_goes_first` with wholly new case data, so its 4 old cases (8 references) are recorded removed, not replaced.
- **`20ff4f86fc5d`, splits and merged successors.** Each of `test_comparison.py`'s 77 tests per OS is replaced by its `[per speed class]` and `[pooled]` ids. In `test_comparison_report.py`, `test_failing_tasks_regressions_and_figures_not_judged_are_listed` is replaced by two successors (`test_failing_tasks_are_listed` and `test_a_judged_classs_regressions_and_figures_not_judged_are_listed`), and `test_a_spread_is_printed_exactly_as_the_document_holds_it` is replaced by that same `test_a_judged_classs_…` test, which the diff rewrote in its place. `test_it_carries_schema_version_1` is replaced by `test_it_carries_schema_version_2`.
- **`7803472d8c21`.** `test_a_known_runs_status_is_read_from_the_run_itself[in_progress-success-jobs0-in flight]` is recorded removed, since the in-flight case moved to a type of its own; the other cases are replaced by their renumbered or re-keyed ids.
- **`e94535710672` recorded as ordinary (D28, the user's Q3 decision).** Its 4 renames of the gate guard's tests are an ordinary record by PP-1049's per-commit rule, though its PR #322 also holds the CI change `5129bdca62b4`.

## Context

- Work item: `meta/work/PP-1095-account-for-the-baseline-references-ordinary-commits.md`
- Plan: `meta/plans/2026-12-29-PP-1095-account-for-baseline-references-dropped-since-the-baseline.md` (D26–D28 hold the calls above)
- Validation: `meta/validations/2026-12-29-PP-1095-account-for-baseline-references-dropped-since-the-baseline-validation.md`
- Unblocks PP-1022's `measure:check-coverage` criterion and every later gate change's coverage check.

## Testing

- [x] `mise run measure:check-coverage -- --run 52288254054/1 --run 52295065038/3 --run 52339719958/1`, after rebasing onto `main` with #366–#369, reports `Coverage: holds` with no `--removed` or `--renamed`
- [x] `mise run measure:baseline-inventory -- --copies ~/.local/share/accelerator/pp-1014-baseline/copies --check` exits 0
- [x] Unit tests cover each record rule: malformed, baseline already contains the commit, checkout lacks it (record not applied, argument rejected), no counted run contains it, record and argument counted once, a reference recorded twice listed as malformed, an argument contradicting a record refused, per-OS scope, a CI-change record rejected naming its CI paths, and a CI change with no gate change entry still reported missing even when recorded as ordinary
- [x] The generator keeps the arrow when fed the misread report
- [x] `mise run fix && mise run check` and the full `mise run` exit 0
- [x] The user approved the 16 retrospective gate change entries (2026-12-29, option A)

## Notes for Reviewers

- The coverage JSON document moved to `schema_version` 2, the inventory choices to format 3 and the inventory index to format 3; the committed inventory and fixtures are regenerated with them.
- The root cause of the misread, invoke's per-chunk decode of the runner's log, is left to a separate item.
- The first review (`meta/reviews/prs/370-review-1.md`) found the misread check's UTF-8 width test inverted. On the coordinator's decision of 2026-12-29 (D29, superseding D21) a correction now needs a character at least as long in UTF-8 as its U+FFFD span: `→` split after its second byte, as 2 U+FFFD, is accepted, and one byte in place of 3 is refused. The test-file rule reads every leaf but `test:unit:frontend` as pytest, so a record for a Rust or Playwright test is always rejected (D13). On 2026-12-29 the user decided (option A) to merge with that limit and fix it in a separate follow-up item, which teaches the rule the nextest and Playwright identity layouts and refuses an unknown layout with an "unknown test layout" reason.
- The rebase onto `main` conflicted only in the ledger, beside PP-1022's post-merge comparison notes from #369; both sides were kept.
