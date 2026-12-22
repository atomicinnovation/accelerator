---
type: "work-item"
id: "PP-1058"
external_id: "PP-1058"
aliases: ["draft-4yt6wq"]
title: "Judge runs of the workflows an experiment moves pipeline jobs into"
date: "2026-12-22T11:09:14+00:00"
author: "Toby Clemson"
producer: "accelerator-work"
status: "draft"
kind: "task"
priority: "medium"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1049", "work-item:PP-1022"]
source: "work-item:PP-1049"
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-22T11:09:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1058: Judge runs of the workflows an experiment moves pipeline jobs into

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Let `measure:check-coverage` count a pipeline's runs from a workflow other
than `main.yml`, so a CI-speed experiment that moves pipeline jobs into
another `pull_request` or `push` workflow can be judged. Today such a gate
change cannot be written in the ledger and every moved test and check is
reported missing.

## Context

PP-1049 counts a run for a pipeline only when its workflow path is
`.github/workflows/main.yml` with a `pull_request` or `push` event
(`tasks/shared/baseline_coverage/runs.py`). Any other run that is not a
`schedule` or `workflow_dispatch` run is listed apart. `Place` and
`CheckMove.destination` share this two-way model of a place: a pipeline, or
a scheduled workflow's file. The baseline inventory assigns pipelines by
event alone and records no workflow path for pipeline runs, so the fixed
path is a rule the coverage check applies that neither the inventory nor
the shared model states.

The rule fails safe: coverage is reported lost, never silently held. But
it blocks every experiment that splits the pipeline across workflows or
renames `main.yml` until `runs.py`, `places.py` and the ledger grammar are
reworked. PP-1022 (redesign or remove release-guard) may move jobs between
workflows, so it is the first experiment likely to meet this.

Raised as a major architecture finding on PR #327's review
(`meta/reviews/prs/327-review-1.md`); widening the rule there would have
changed what counts as a pipeline run, so it was left for this item.

## Requirements

- Make the set of workflows whose runs count for a pipeline data rather
  than a constant: either the inventory records it, or a gate change names
  the workflows an experiment adds to a pipeline.
- Classify runs against that set, so a run of a named workflow counts for
  its pipeline under the same qualification and baseline-ancestry rules a
  `main.yml` run does.
- Let a gate change move a test or check into a named pipeline workflow
  and have the move judged against that workflow's counted runs.
- Keep runs of any workflow not named listed apart with their reason.

## Acceptance Criteria

- [ ] A gate change naming a second `pull_request` workflow lets a set
      whose moved jobs run only there keep coverage, with each moved test
      or check found in that workflow's counted run.
- [ ] Without that gate change, the same set reports the moved tests and
      checks missing, and the other workflow's runs listed apart.
- [ ] The README's "What counts" and the ledger's Gate change template say
      how to name a pipeline workflow.

## Open Questions

- Should the inventory record the pipeline workflows it read, or should
  only gate changes name new ones?

## Dependencies

- Blocked by: none
- Blocks: none

## References

- Review: `meta/reviews/prs/327-review-1.md`
- Plan: `meta/plans/2026-12-21-PP-1049-check-coverage-against-the-baseline-inventory.md`
