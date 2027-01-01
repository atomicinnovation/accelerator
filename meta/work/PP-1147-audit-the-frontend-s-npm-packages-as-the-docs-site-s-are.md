---
type: "work-item"
id: "PP-1147"
external_id: "PP-1147"
aliases: ["draft-rtx49b"]
title: "Audit the frontend's npm packages as the docs site's are"
date: "2027-01-01T16:04:30+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "medium"
relates_to: ["work-item:PP-1053"]
tags: ["dependencies", "security", "frontend", "ci"]
last_updated: "2027-01-01T16:04:30+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1147: Audit the frontend's npm packages as the docs site's are

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

No check of ours audits `cli/visualiser/frontend/package-lock.json`. Extend
the npm audit that guards `docs-site` to the frontend, so an advisory there
is seen by us and not only, perhaps, by Dependabot.

## Context

`docs:audit:check` fails on high and critical advisories in `docs-site`, with
dated ignores in `docs-site/audit-ignores.toml`. Nothing does the same for
the frontend, whose bundle we ship inside the visualiser.

On 2027-01-01 `npm audit` reports a high advisory in the frontend:
`parse5`, GHSA-wp8c-jm64-5g84, through the development dependency `jsdom`
26. It is a denial of service in the test environment and is not shipped.
Dependabot shows no open alert for it. PP-1053 settled the same advisory in
the docs site.

## Requirements

- Audit the frontend lock with the same rules as the docs lock: high and
  critical advisories fail, and an ignore needs a reason and a review date.
- Use the parser and the ignore rules in `tasks/shared/npm_audit.py` for
  both.
- Settle the `parse5` advisory first, by an update or a dated ignore.

## Acceptance Criteria

- [ ] Given a high advisory in the frontend lock, when the new check runs,
  then it fails and names the advisory and the package.
- [ ] Given the same advisory with a dated ignore that has not lapsed, when
  the check runs, then it passes.
- [ ] Given the lock on `main`, when the check runs in CI, then it passes.

## Open Questions

- Should the check block pull requests, as the docs audit does, or run on a
  schedule? An advisory can appear without any change of ours and stop all
  work.
- Should development packages count? The bundle ships only production
  packages, and production alone has no advisory today.

## Dependencies

- Blocked by: nothing.
- Blocks: nothing.

## Assumptions

- The check needs the network, so it stays out of `mise run check`, as
  `docs:check` does.

## Drafting Notes

- This is a proposal. Nothing of it is built.

## References

- Related: PP-1053
