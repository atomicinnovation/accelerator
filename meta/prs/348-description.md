---
type: "pr-description"
id: "348"
title: "[PP-1043] Close the E1 spike: what release-guard costs on ubuntu and macOS"
date: "2026-12-27T03:52:25+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1043"
parent: "work-item:PP-1043"
relates_to: ["work-item:PP-1022", "work-item:PP-1015", "work-item:PP-1014"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/348"
pr_number: 348
tags: ["build-system", "ci", "performance", "release-guard", "experiments"]
revision: "619d7c91d4dee764e31cf0deef8f982bc1215ace"
repository: "accelerator"
last_updated: "2026-12-27T03:52:25+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1043] Close the E1 spike: what release-guard costs on ubuntu and macOS

## Summary

This closes the E1 spike (PP-1043). E1 measured what
`test:integration:release-guard` costs the `test-integration` job on
ubuntu and on 3-CPU macOS. The spike was re-scoped to the build that
`main` ships after PR #335. Its findings size PP-1022's options (b), (d),
(e) and (f) without another experiment. The PR changes only `meta/`
records: the work item and its findings, the PP-1014 experiment ledger's
E1 iterations, a link from PP-1022, and a re-check of PP-1015's Phase 9
validation. No code, workflow or gate changes.

## Changes

- **Findings** (`meta/work/PP-1043-…-e1.md`, "After PR #335"):
  - **ubuntu, without the lane** (`e1-release-guard-ubuntu-without-lane`):
    accepted in both speed classes. The job is about 30% shorter without
    the lane: fast class 342 → 239 s, slow class 427 → 297 s. That is
    about 2 runner-minutes per pull-request run.
  - **ubuntu diagnostics** (`e1-release-guard-ubuntu-2`):
    - the two release builds are about 95% of the lane
    - third-party crates restore warm
    - the binary phase is 4–8% of `build-default`
    - most of the time goes to compiling workspace crates, which favours
      option (b)
  - **macOS, 3 CPUs** (`e1-release-guard-macos-6`, 8 repetitions per
    arm):
    - release-guard takes a median 594.9 s, 85–86% of a 690.5 s job
    - the builds are 97% of the lane
    - release-guard ends the job a median 69 s after the last other
      task
    - `measure:compare-ci` rejected the comparison because the
      candidate's runners were slower (single-core probe 20% slower),
      not because of the candidate
    - no macOS run without the lane was made, so the macOS saving is a
      labelled estimate
  - **Ruled-out macOS slugs.** Flakes ruled out `-3`, `-4` and `-5`.
    PRs #344 and #345 (PP-1073, PP-1074) have since fixed them. In
    `-6` the daemon flake came back as 30 s timeouts.
  - A short S1–S3 summary for PP-1022 opens the section.
- **Ledger** (`meta/measurements/PP-1014-experiment-ledger.md`):
  - one iteration per E1 slug: `ubuntu`, `macos`, `ubuntu-2`,
    `ubuntu-without-lane`, and `macos-3` to `-6`, with run IDs
  - the ruled-out slugs' Decision fields now read "diagnostic, not for
    merge", as Requirement 4 asks
- **PP-1022** links to the post-#335 findings.
- **Validation**: a re-check of the PP-1015 plan's Phase 9 (the part
  PP-1043 owns) at close, with result pass.
- **PP-1043**: all six current acceptance criteria are ticked, and the
  status is `done`.
- **Merges with `main`**: the stack merges `main` in three times, the
  last up to PR #347. `last-sync.json` was resolved with the
  coordinator's merge script, so all 476 items are kept.

## Context

- Work item: `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`
- Plan: `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`,
  Phase 9
- Validation: `meta/validations/2026-12-20-PP-1015-ci-experiment-harness-and-ledger-validation.md`
- Feeds: PP-1022 (redesign or remove release-guard); epic PP-1014

## Testing

- [x] `mise run fix && mise run check` exits 0
- [x] Bare `mise run` exits 0 (790.6 s)
- [x] `accelerator corpus frontmatter validate` passes on the work item and
      the validation report
- [x] After the merge, the ledger keeps every iteration from both sides,
      in order

## Notes for Reviewers

- **Acceptance criteria kept as history.** The thin-LTO criteria are
  kept unticked, as history. The re-scope after PR #335 replaced them
  with the six current criteria.
- **macOS slug.** The macOS criterion names `e1-release-guard-macos-3`.
  The judged run is `-6`, a re-run of the same experiment after `-3` to
  `-5` were ruled out.
- **macOS savings are estimates.** What options (d), (e) and (f) would
  save on macOS is estimated, not measured: at least the 69 s overrun,
  plus the contention the lane causes. A macOS run without the lane
  would measure it, if PP-1022 needs the figure.
- **Open flake.** The design-automation daemon flake still recurs on
  macOS as 30 s timeouts.
