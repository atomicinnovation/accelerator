---
type: "work-item"
id: "PP-1068"
external_id: "PP-1068"
aliases: ["draft-mekanc"]
title: "Size the runner-speed probe's workload for Intel macOS runners"
date: "2026-12-24T14:32:04+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "low"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1063"]
tags: []
last_updated: "2026-12-26T19:04:25+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1068: Size the runner-speed probe's workload for Intel macOS runners

**Kind**: Task
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

The runner-speed probe that PP-1063 added to every measured `main.yml` job
runs one workload on every runner. On the one Intel macOS job it takes 55 to
64 s, far over the 20 s macOS budget (PP-1063 D83) and at the probe's 60 s deadline, so an
Intel reading can come back "not measured". Give Intel macOS runners a
workload sized for them, keeping the step within its budget, without
touching the ubuntu calibration.

## Context

PP-1063 Phase 3's manual check read the probe's step times from two `main`
runs after PR #334 (51522550007 and 51498542558). Ubuntu steps took 8 to
16 s, within their 20 s budget, and `macos-latest` steps 9 to 13 s, within
the macOS budget, now 20 s (PP-1063 D83). The one `macos-15-intel` job, `Smoke vendored runtime (darwin-x64,
macos-15-intel)`, took 55 s and 64 s: still measured and within the step's
2-minute timeout, but over the 20 s macOS budget and at the probe's 60 s
deadline, past which the probe prints `runner speed: not measured (...)`
and exits 0.

The user accepted the miss for now: nothing depends on Intel macOS readings
today. No experiment runs on Intel macOS, no calibration entry exists for
the `macos-intel` stratum, and compare-ci judges an uncalibrated stratum as
one class, so a not-measured Intel reading only leaves that job out of a
per-class comparison.

## Requirements

- On `macos-15-intel` runners the probe step takes at most the macOS budget
  (20 s, PP-1063 D83) on a typical runner, well inside the 60 s deadline.
- The workload that Intel macOS runs is sized for those runners, for
  example a per-stratum workload, and the probe's checksum covers which
  workload ran, so a reading from one workload is never compared with a
  reading from another.
- The ubuntu workload and its checksum are unchanged, so the committed
  ubuntu calibration in `tasks/shared/ci_timing/runner_speed_calibration.toml`
  stays valid with no recalibration.
- The `macos-latest` workload's time stays within its 20 s budget.

## Acceptance Criteria

- [ ] Given a `main` run after the change, when its `macos-15-intel` job's
      probe step is read with `measure:ci-run`, then the step takes at most
      20 s and the job's runner speed is reported.
- [ ] Given the same run, when its ubuntu jobs' probe lines are read, then
      each carries the checksum the committed ubuntu calibration entry was
      calibrated on, and `measure:compare-ci` on ubuntu sets no
      `recalibration_needed` for an entry on another probe.
- [ ] Given a probe line from the Intel workload and one from another
      workload, when the record is read, then their checksums differ.

## Open Questions

- Is a smaller workload for Intel enough, or should the probe pick its
  workload from the runner (OS and architecture) at run time?

## Dependencies

- Blocked by: none
- Blocks: any calibration of the `macos-intel` stratum
- Related: draft-g3rqsw searched for a classifying measure to replace
  the ubuntu calibration's classifying part and found none that
  qualifies, so the committed ubuntu calibration this item must keep valid
  is still PP-1063's; draft-awnxed, which takes the search over, may
  change the probe, its checksum and that calibration.

## Assumptions

- Intel macOS runners stay a single-job stratum with no experiment on them
  until this lands; if one is planned, the priority rises.

## Technical Notes

- The probe's contract, workload and task live in `tasks/shared/ci_log_contract.py`,
  `tasks/shared/runner_speed_probe.py` and `host:runner-speed` (PP-1063 D1).
- Decisions D5 (60 s deadline), D43 (unit sizes), D44 (ubuntu budget) and D83
  (macOS budget) in the PP-1063 plan set the current sizing.

## Drafting Notes

- Created autonomously during the PR #336 review from the coordinator's
  brief; the user accepted the Intel budget miss and asked for this
  follow-up. Kind task and low priority were given in the brief.

## References

- Plan: `meta/plans/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
  (Phase 3, Manual Verification)
- Related: PP-1063, PP-1014
