---
type: "work-item"
id: "draft-r2yg4q"
title: "Make the cargo cache self-correcting"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:draft-6vrc83", "work-item:draft-6aywba", "work-item:draft-24edks", "work-item:draft-rwj4sv", "work-item:draft-1ph14y"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "caching", "rust", "urgent"]
last_updated: "2026-12-16T23:01:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-r2yg4q: Make the cargo cache self-correcting

**Kind**: Story
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

The rust-cache key does not hash `cli/Cargo.toml`'s `[profile.*]` sections
and an exact hit is never re-saved, so since 12 December every pull
request restores a full match and recompiles 120–670 third-party crates
per Rust lane. Key the cache on the profile sections, purge the stale
`main` entries, and flag a full match that recompiles third-party crates.
Urgent; may merge before the CI timing tool, judged against the reference
runs. Expected saving: 1.5–3.5 min ubuntu and 5–9 min macOS on
`build:cli:dev` and the unit cli build; about 1–1.5 min on other Rust
jobs.

## Context

Child of PP-1014, group "Stage 1: tuning what exists". Research
ranked-list
reference: [1]. See the epic for the targets, decision rule and
guardrails this item is judged by.

## Requirements

- Key over the profile sections (or move them where rust-cache hashes
  them).
- Purge the stale `main` entries once.
- A CI guard fails or warns when a full match recompiles third-party
  crates.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] Given a full-match restore, each task compiles no more third-party
      crates than the research's fresh-key reference run (epic criterion).
- [ ] The guard flags a full match that recompiles third-party crates.

## Open Questions

- None yet.

## Dependencies

- Blocked by: A writable Actions cache (organisation Actions budget).
- Blocks: draft-6vrc83, draft-6aywba, draft-24edks, draft-rwj4sv,
  draft-1ph14y

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
