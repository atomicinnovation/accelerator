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
last_updated: "2026-12-23T12:00:49+00:00"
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
- [ ] `mise run` exits 0, with the calibration report goldens unchanged.

## Dependencies

- Blocked by: none
- Blocks: none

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
- Plan: `meta/plans/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
- Related: PP-1063
