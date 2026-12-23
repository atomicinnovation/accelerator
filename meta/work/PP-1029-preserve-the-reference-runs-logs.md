---
type: "work-item"
id: "PP-1029"
external_id: "PP-1029"
aliases: ["draft-c3fa56"]
title: "Preserve the reference runs' logs"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "task"
priority: "high"
parent: "work-item:PP-1014"
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1027"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "measurement", "deadline"]
last_updated: "2026-12-22T19:45:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1029: Preserve the reference runs' logs

**Kind**: Task
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

GitHub keeps a public repository's logs for 90 days. The research's reference runs, which judge [1], [2] and the CI timing tool's accuracy, start expiring in mid-February 2027. Read them into tool records, or archive them under `meta/`, before then.

## Context

Child of PP-1014, group "Tooling and preconditions". Research ranked-list
reference: Reference runs appendix. See the epic for the targets, decision
rule and
guardrails this item is judged by.

## Requirements

- Cover every run ID in the research's "Reference runs" appendix,
  including the November prerelease failures.
- Finish before the earliest log expires (mid-February 2027).
- Cover every run PP-1027's inventory names (the set, the runs left out
  and the `runtime-pin-guard.yml` run) and the saved listings, pull
  requests, experiment jobs pages and read log beside them, in PP-1027's
  copies root, keeping their digests. The deadline is set by the oldest
  run named, about 90 days after it.
- The copies root is `~/.local/share/accelerator/pp-1014-baseline/copies`
  on the operator's machine, sealed read-only with its `SHA256SUMS`
  beside it. Its oldest run is the `runtime-pin-guard.yml` run
  `50624496037/1`, created on 2026-12-20, so the baseline part must finish
  before about 2027-03-20.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Every reference run's log is preserved as a tool record or an archive under `meta/` before it expires.
- [ ] The CI timing tool's accuracy check can run against the preserved
      copies.

## Open Questions

- None yet.

## Dependencies

- Blocked by: none
- Blocks: none

## Drafting Notes

- Not blocked by the CI timing tool: archiving under `meta/` is the fallback if the tool is not ready in time.

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
