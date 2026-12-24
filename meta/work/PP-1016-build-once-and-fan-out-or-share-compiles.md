---
type: "work-item"
id: "PP-1016"
external_id: "PP-1016"
aliases: ["draft-1ph14y"]
title: "Build once and fan out, or share compiles"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:PP-1039", "work-item:PP-1021", "work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1015", "work-item:PP-1063"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "caching", "artefacts", "sccache"]
last_updated: "2026-12-20T16:27:54+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1016: Build once and fan out, or share compiles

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

- For shared compiles, try sccache's free GitHub Actions backend first, as
  an experiment. Move to sccache on Cloudflare R2, at about $2–6 a month,
  only if that backend reaches its limits; R2 then needs a Cloudflare
  account, an owner for its bill and CI secrets.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Duplicate debug builds are removed and the critical path falls,
      shown by the decision rule.

## Open Questions

- None yet.

## Dependencies

- Blocked by: PP-1039, PP-1021, PP-1020, PP-1027,
  PP-1015.
- Blocks: none
- Inherits from PP-1015: whichever of PP-1017, PP-1016 and PP-1028
  first opts in to saving runs PP-1015's live opt-in saving check, that
  every entry its runs save has a key under the experiments' prefix; a
  child that adds a cache mechanism extends PP-1015's guard cache rule
  and the harness's cache rewriting to cover it.
- Coupled: PP-1050 judges a `main` run on its `prerelease` and every job it
  needs. A shared build job the prerelease needs, directly or through a check,
  becomes judged, and renaming or splitting `prerelease` drops `main` runs to
  the whole-run judgement, where a run awaiting approval never qualifies. Keep
  a `prerelease` job whose needs closure is the merge target and runs green on
  `main`, or change qualification with it.

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
