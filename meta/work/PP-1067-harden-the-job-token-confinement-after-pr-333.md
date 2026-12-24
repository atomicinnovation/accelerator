---
type: "work-item"
id: "PP-1067"
external_id: "PP-1067"
aliases: ["draft-2k5jcs"]
title: "Harden the Job Token Confinement After PR #333"
date: "2026-12-24T00:01:09+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "low"
parent: "work-item:PP-1014"
relates_to: ["work-item:PP-1066"]
tags: ["ci", "security", "github-actions"]
last_updated: "2026-12-24T00:01:09+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1067: Harden the Job Token Confinement After PR #333

**Kind**: Task
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

PR #333 hands mise the job token on every ref, withdraws mise's copy off
`main`, and keeps the token out of git's config after every checkout. Its
review left three structural follow-ups that were out of that PR's scope:
the release job's exposure to a shared rate-limit budget, one rule that
reports two different failures, and a generator that checks arms by form
rather than by the invariant's reachability analysis.

## Context

Since PR #333, pull-request mise installs draw on the same
per-repository job-token REST budget (1,000 requests an hour) as `main`'s
push run, including the `release` job. That job calls the GitHub API in
its finalise and prerelease steps, between steps that cannot be undone: a
403 after the stable cut is finalised and before the post-stable
prerelease leaves a half-finalised release. The plan's rate-limit response
covers re-running failed CI jobs, not this case.

The workflow invariant in `tests/unit/tasks/job_token_rules.py` reports
both "a later step reads mise's exported copy" and "a step passes the
token on" under one rule, `JOB_TOKEN_READABLE_OFF_MAIN`, so a finding does
not say which happened.

The ci-experiment generator refuses an arm whose mise step exports a token
off `main` unless the canonical withdrawal follows it straight away. That
is a form check; the invariant evaluates `if:` reachability over every
later step. Arms only get the semantic check when the test suite renders
them, not at generation time.

## Requirements

1. Before the release job's first irreversible step, fail early when the
   job token's remaining REST budget is below what one release needs, or
   document and verify a recovery procedure for a release that stops
   between its stable finalise and its post-stable prerelease.
2. Split `JOB_TOKEN_READABLE_OFF_MAIN` into one rule for reading mise's
   exported copy and one for passing the token on to later steps, with
   the fixtures re-pointed at the rule each one exercises.
3. Run the job-token invariant's reachability check over each generated
   experiment workflow when it is generated, refusing an arm it finds
   exposed, so arms get the same analysis `main.yml` gets.

## Acceptance Criteria

- [ ] Given the job token has fewer requests left than one release needs,
      when the release job starts, then it fails before its first
      irreversible step, naming the remaining budget; or the plan holds a
      recovery procedure for a half-finalised release that has been
      exercised once.
- [ ] Given a later step that reads mise's exported copy off `main`, when
      the invariant runs, then it reports the reading rule and not the
      passing-on rule; and given a step that writes the token to
      `$GITHUB_ENV` or `$GITHUB_OUTPUT`, it reports the passing-on rule.
- [ ] Given an arm whose withdrawal is in canonical form but which adds a
      later step that reads the token off `main`, when an experiment is
      generated from it, then generation is refused naming that step.

## Open Questions

- Should the semantic check at generation time move the invariant out of
  `tests/` into `tasks/ci_experiment/`, or should the generator call a
  shared module both import?

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- The release budget guard can read the budget with the job token itself
  (`gh api rate_limit` does not count against the limit).

## Technical Notes

- Release job: `.github/workflows/main.yml`, job `release`, steps
  "Finalise stable release" to "Finalise post-stable prerelease".
- Invariant: `tests/unit/tasks/job_token_rules.py`; generator refusal:
  `tasks/ci_experiment/generator.py`, `JobTokenNotWithdrawnError`.

## Drafting Notes

- Grouped three review follow-ups in one task because each is small and
  they share the job-token confinement as their subject; split them if
  any grows.
- Kept priority low: the release case needs a cold pull-request burst past
  break-even in the same hour as a release, and the other two are
  internal quality.

## References

- Review: `meta/reviews/prs/333-review-1.md`
- Plan: `meta/plans/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`
- Related: PP-1066
