---
type: "work-item"
id: "draft-1ph14y"
title: "Build once and fan out, or share compiles"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:draft-r2yg4q", "work-item:draft-6aywba", "work-item:draft-69g05w", "work-item:draft-bq6fn3", "work-item:draft-0fgbcx"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "caching", "artefacts", "sccache"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-1ph14y: Build once and fan out, or share compiles

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Build the debug cli and server binaries once and pass them as artefacts to
integration shards, E2E and visual regression, or share compiles through a
remote cache such as sccache on Cloudflare R2. Removes 4–6 duplicate debug
builds, adding a serial build step of about 3–4 min.

## Context

Child of PP-1014, group "Stage 2: restructuring jobs, builds and caches".
Research ranked-list
reference: [17]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- sccache on R2 needs a Cloudflare account, an owner for its bill and CI
  secrets.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Duplicate debug builds are removed and the critical path falls,
      shown by the decision rule.

## Open Questions

- None yet.

## Dependencies

- Blocked by: draft-r2yg4q, draft-6aywba, draft-69g05w, draft-bq6fn3,
  draft-0fgbcx, The cache-plan decision on sccache on R2.
- Blocks: none

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
