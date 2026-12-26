---
type: "work-item"
id: "PP-1065"
external_id: "PP-1065"
aliases: ["draft-qxnmja"]
title: "Tidy the runner speed calibration's structural seams"
date: "2026-12-23T12:00:49+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "low"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1063"]
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-26T19:04:25+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1065: Tidy the runner speed calibration's structural seams

**Kind**: Task
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

The first review of PR #332 (the runner speed probe and calibration, part
of PP-1063) raised five structural findings that were deferred rather
than folded into the PR. None changes a calibration's result; each makes
the code harder to extend once within-class judging adds more readers of
class spans and repetition types.

## Context

PR #332 landed the runner speed probe, the v2 CI run record and the
`measure:calibrate-speed` task. Its review response fixed the contained
findings and deferred these because each is a refactor across modules,
not a local fix. The plan's Decision Log (D29, D30) records why some of
these placements were chosen in the first place.

## Requirements

- Move the calibration value types (`Span`, `EntryClass`,
  `CalibrationOutcome`, `CalibrationEntry`) out of
  `tasks/shared/ci_timing/calibration_file.py` into a domain module, so
  the TOML persistence depends on the domain rather than the reverse.
- Compute a job's execution time less its probe step in one place; today
  `reading.py` (`_probe_free`, over a reading) and `job_graph._GraphJob`
  (over a float, zero when the job did not run) each subtract it.
- Bridge the harness's `Arm` and the comparison's `Arm` in one place
  rather than through `str()` at two sites in `tasks/measure.py`, within
  the rule that `tasks/measure.py` imports only `calibration_runs` and
  `refusals` from the harness.
- Make `RunnerSpeedNotProbedError` name the arm and the revision whose
  `main.yml` it read, and replace its free-form advice suffix, which must
  begin with `"; "`, with a typed refusal.
- Replace the run, job, repetition and arm fields repeated across the four
  calibration repetition types with one shared value.
- Build a workload's checksum in one place: `workload_checksum` and
  `measure_workload` in `tasks/shared/runner_speed_probe.py` each assemble
  the checksummed parts, one from units it runs itself and the other from
  the digests the task computed to check its workers.
- From the review of PR #336 (within-class judging and the top-up):
  - Build `compare_arms`'s left-out list from one sink in the order it is
    found, not from the gathering's and the placement's lists spliced at
    a saved index.
  - Give `compare_arms` and `compare_arms_pooled` one admission preamble
    (the refusals, admitted runs and the critical-path kind check).
  - Work out the A/A decision and the top-up cap once, in the target
    policy, rather than again in `push._announce_the_target`.
  - Give a speed class a value type of its own instead of a bare `str`.
  - Drop `ClassCounts.count`, `ClassCounts.class_to_top_up` and
    `ClassCounts.unplaced_reasons`, which only tests read, testing
    through the public counts instead.
  - Name a runner-label left-out's job label and the calibrated label,
    list the runs and jobs judged in each class in the report and the
    document, and count the speed left-outs by reason even when a class
    is judged.
  - Print an advisory line for a class too thin to judge whose figure
    looks regressed.
  - Carry the not-landing count across a re-run of push, or say in
    `RepetitionsNotLandingError` that a re-run starts it again.
  - Leave out, rather than fail on, a job whose reported runner speed
    lacks the entry's classifying part, naming the job and the part.

## Acceptance Criteria

- [ ] Given the calibration file module, when its imports are listed, then
  it imports the value types from a domain module and defines none of them.
- [ ] Given a job with a probe step, when its record and its critical path
  are both built, then both subtract the probe step through one function.
- [ ] Given `tasks/measure.py`, when it is searched, then no harness arm is
  converted with `str()`, and its harness imports are unchanged.
- [ ] Given a push refused because a job does not probe its runner, when
  the refusal is printed, then it names the arm and the revision read.
- [ ] Given the four repetition types, when they are read, then their
  place in the experiment (run, job, repetition, arm) is one field.
- [ ] Given the probe, when a workload's checksum is computed with or
  without a measurement, then one function assembles its parts.
- [ ] Given `compare_arms`, when it builds the left-out list, then one
  list is appended to in the order entries are found.
- [ ] Given the pooled and per-class comparisons, when read, then their
  admission preamble is one function.
- [ ] Given push, when it announces the target, then the A/A decision and
  cap come from the chosen target policy.
- [ ] Given a runner-label left-out, when reported, then it names the
  job's label and the calibrated label.
- [ ] Given a job whose speed lacks the classifying part, when placed,
  then it is left out naming the part, and compare-ci does not fail.
- [ ] `mise run` exits 0, with the calibration report goldens unchanged.

## Dependencies

- Blocked by: none
- Blocks: none
- Related: draft-g3rqsw searched for a classifying measure, built from
  the probe's recorded figures, to replace the classifying part, and found
  none that qualifies. The ubuntu calibration, its report and its goldens
  stay unchanged, so this item's classifying-part requirement and goldens
  criterion stand; draft-awnxed, which takes the search over, may change
  them.

## Assumptions

- Within-class judging is the next consumer of these types, so the work is
  worth doing before or alongside it rather than never.

## Drafting Notes

- Grouped the five findings into one task because each is small and they
  share a reviewer and module area; any can be split out if one grows.
- Priority is low because no finding changes a result or a refusal's
  outcome.

## References

- Review: `meta/reviews/prs/332-review-1.md`
- Review: `meta/reviews/prs/334-review-1.md`, whose structural remainder
  is the checksum's assembly
- Review: `meta/reviews/prs/336-review-1.md`, whose deferred findings are
  the PR #336 group above
- Plan: `meta/plans/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
- Related: PP-1063
