---
type: "work-item"
id: "PP-1013"
external_id: "PP-1013"
aliases: ["draft-nsr207"]
title: "Retire the Previous Release's arXiv Lock and Queue Listing"
date: "2026-12-08T00:19:12+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "low"
parent: "work-item:PP-891"
tags: ["research", "research-cli", "queue"]
last_updated: "2026-12-08T00:19:12+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1013: Retire the Previous Release's arXiv Lock and Queue Listing

**Kind**: Task
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

Every arXiv call still takes the previous release's `arxiv.lock` and lists
its `arxiv-queue/` directory, so that release and this one never overlap
unsafely during an upgrade. Nothing names when that stops; this task removes
it once no such release can still be running.

## Context

PP-891 moved arXiv's queue and pacing state to
`<paths.tmp>/research/services/arxiv/`. To keep the upgrade overlap safe,
the composition root passes `PreviousRelease::arxiv_layout` on every arXiv
call: the gate takes the legacy `arxiv.lock` as a companion lock, so the two
releases keep one arXiv connection at a time, and the queue lists the legacy
`arxiv-queue/` read-only, so a ticket the earlier release issued is refused
with `E_ARXIV_TICKET_MISMATCH` rather than joining afresh. The plan says only
that "a later release retires the companion lock", which no release or work
item names.

## Requirements

- Remove `PreviousRelease`, the companion `arxiv.lock`, and the listing of
  the legacy `arxiv-queue/` from the research adapters and the composition
  root.
- Remove the tests that pin the overlap: the upgrading-queue and
  companion-lock tests in `research-adapters`, the CLI overlap tests in
  `arxiv_queue.rs`, and the `legacy-arxiv-queue` fixture.
- Update the research docs' Limits: drop the overlap bullet and
  "`arxiv.lock` stays … until a later release stops taking it", and keep the
  legacy files listed only as leftovers that can be deleted.

## Acceptance Criteria

- [ ] Given a project holding a legacy `arxiv.lock`, when an arXiv call
      runs, then it neither opens nor locks `arxiv.lock`.
- [ ] Given a legacy `arxiv-queue/` holding a ticket, when that ticket is
      presented to `fetch arxiv`, then the call joins afresh rather than
      exiting 2 with `E_ARXIV_TICKET_MISMATCH`, and `arxiv-queue/` is never
      listed.
- [ ] Given the research docs, when the Limits are read, then they mention
      the earlier layout only as files that can be deleted.
- [ ] `mise run` exits 0.

## Open Questions

- Which stable release is the first that may drop the overlap: the next
  stable release that includes PP-891, or one release after it?

## Dependencies

- Blocked by: the first stable release that includes PP-891.

## Assumptions

- No supported upgrade path skips from a release before per-service state
  (1.24.0-pre.105 and earlier) straight past the next stable release while
  an older session still runs.

## Technical Notes

- `cli/research-adapters/src/services.rs` (`PreviousRelease`,
  `ServiceAdapters::of`), `cli/research-adapters/src/pacing.rs` (companion
  locks), `cli/research-cli/src/main.rs` (the arXiv arm of `source_call`).

## Drafting Notes

- Treated as a task: removal of upgrade scaffolding, no new user-facing
  behaviour.
- "No session of an earlier release can still be running" is read as "after
  the next stable release", which is a judgement about upgrade cadence.

## References

- Source: PR #258 review (P-services-02),
  `meta/plans/2026-11-21-PP-891-tier-doi-links-by-venue-not-resolver.md`
- Related: PP-891
