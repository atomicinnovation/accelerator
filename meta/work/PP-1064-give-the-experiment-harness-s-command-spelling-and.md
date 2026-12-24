---
type: "work-item"
id: "PP-1064"
external_id: "PP-1064"
aliases: ["draft-55azre"]
title: "Give the experiment harness's command spelling and repetition model homes of their own"
date: "2026-12-23T04:35:47+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "low"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1062"]
tags: ["build-system", "ci", "experiments"]
last_updated: "2026-12-23T04:35:47+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1064: Give the experiment harness's command spelling and repetition model homes of their own

**Kind**: Task
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

The review of PR #331 (PP-1062) found two structural strains in the CI
experiment harness that the PR did not take on. The CLI spelling of the
`ci-experiment:push` commands the harness prints is split across two
modules, and `tasks/ci_experiment/history.py` has grown several
responsibilities. Neither causes a defect today; both make the next
change harder than it needs to be.

## Context

- `ExperimentSettings.new_slug_command` and `PUSH_COMMAND` in
  `tasks/ci_experiment/design.py` spell out push flags, while
  `ExperimentRequest.short_form` in `tasks/ci_experiment/push.py`
  spells out the others. A flag renamed in `commands.push` has to be
  changed in both places, and nothing checks that they agree.
- `tasks/ci_experiment/history.py` holds the experiment record's trailer
  parsing, attempt standing, per-repetition judging (`RepetitionJobs`,
  the outcome types, `RepetitionTally`, `AttemptRepetitions`) and the
  failed-repetition refusal's wording.

## Requirements

- Build every `ci-experiment:push` command the harness prints in one
  place that owns the flag spelling.
- Move the per-repetition model out of `history.py` into a module of its
  own, leaving `history.py` with the attempt history.

## Acceptance Criteria

- [ ] Every push command the harness prints (the short form, the
      raised-target form and the new-slug form) is built by one unit,
      and a test pins each form.
- [ ] The repetition judging and its outcome types live outside
      `history.py`, and `history.py` imports them.
- [ ] No printed output changes.

## Dependencies

- Related: PP-1062

## Drafting Notes

- Deferred from the review of PR #331 as structural follow-up, kept low
  priority because neither strain causes a defect.

## References

- Review: `meta/reviews/prs/331-review-1.md`
