---
type: "work-item"
id: "PP-1077"
external_id: "PP-1077"
aliases: ["draft-t7whcn"]
title: "Promotion Leaves a Draft's ID Stale Outside the Document Type Directories"
date: "2026-12-26T19:48:29+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "bug"
priority: "medium"
parent: "work-item:PP-167"
relates_to: ["work-item:PP-981"]
tags: ["work-items", "sync", "corpus"]
last_updated: "2026-12-26T19:48:29+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1077: Promotion Leaves a Draft's ID Stale Outside the Document Type Directories

**Kind**: Bug
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Promoting a draft work item onto its tracker key rewrites references to the
draft's ID only in files under the configured document type directories.
Any other tracked file that names the draft, such as an entry in
`meta/measurements/` or a pointer in `tasks/README.md`, keeps the `draft-`
ID after promotion, silently, while the documents it relates to move to the
tracker key.

## Context

`accelerator work sync` (and `work create --push`, `work promote`) retire a
draft onto its tracker key. The retirement rewrites every whole-token
occurrence of the draft ID (a distinctive ID shape) in the files under
`work-cli`'s `sync::corpus_roots`, which is
`config::paths::doc_type_dirs`, which walks `catalogue::DOC_TYPES`: work,
plans, validations, prs, decisions, the research and review directories,
and notes. Nothing outside those roots is read.

PR #346 found this when its ledger entry heading, the entry's Work item
field and a `tasks/README.md` pointer all named `PP-1075`, and the PR
described promotion as rewriting them. It would not have: the ledger lives
in `meta/measurements/`, and `tasks/` is outside `meta/` altogether. A
draft that reads one of those files, quoting it, would have had its quote
rewritten, so the trail between them would break with every test passing.
The PR worked around it by giving the ledger entry and the README pointer
IDs that do not depend on the draft.

A stale draft ID still resolves today, because the promoted item keeps the
draft ID in its `aliases`. Readers following one by hand, and tooling that
searches by the current ID, do not see that.

## Requirements

Reproduction:

1. Create a draft work item, giving it a `draft-<x>` ID.
2. Name `draft-<x>` in a file under `meta/measurements/` and in a tracked
   file outside `meta/`, such as `tasks/README.md`, and in a plan under
   `meta/plans/`.
3. Promote the draft onto a tracker key (`accelerator work sync
   --push-only --target draft-<x>`, or `accelerator work promote`).

Expected: either every tracked reference to `draft-<x>` names the new key,
or promotion tells the user which tracked files still name the draft ID
and were not rewritten.

Actual: the plan names the new key; the measurement and the README still
name `draft-<x>`, and promotion says nothing about them.

## Acceptance Criteria

- [ ] Given a draft named in a plan, in a file under `meta/measurements/`
      and in `tasks/README.md`, when it is promoted, then the plan names
      the tracker key, and the other two either name it too or are each
      reported by path as still naming the draft ID.
- [ ] Given a draft named only inside a code span or fenced code block in
      a file outside the document type directories, when it is promoted,
      then that file is unchanged, as inside the corpus.
- [ ] Given a draft named nowhere outside the document type directories,
      when it is promoted, then promotion reports nothing extra.
- [ ] Given a promotion that rewrites files outside the document type
      directories, when it is interrupted, then its recovery restores them
      as it restores corpus files today.

## Open Questions

- Rewrite or report? Rewriting every tracked file widens what promotion
  writes (source, generated fixtures, binary files); reporting keeps
  promotion's write set as it is and leaves the edit to the user. A middle
  option is to rewrite `meta/` in full and report outside it, matching how
  the re-key treats references outside `meta/`.
- Should `meta/measurements/` (and inventories, migrations) become
  registered document types instead, as PP-981 asks for the re-key? That
  would cover the ledger but not `tasks/README.md`.

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- Only tracked files matter; ignored and untracked files are out of
  scope either way.

## Technical Notes

- Roots: `cli/work-cli/src/sync.rs` (`corpus_roots`),
  `cli/config/src/paths.rs` (`doc_type_dirs`),
  `cli/config/src/catalogue.rs` (`DOC_TYPES`).
- Rewrite: `cli/corpus/src/references.rs` (`rewrite_references`,
  `IdShape::Distinctive`), driven from `cli/work/src/retirement.rs`.
- The re-key has the same boundary and its own work item for widening it
  inside `meta/` (PP-981); this item is about promotion.

## Drafting Notes

- Filed as a bug rather than a story: the PR description's claim shows the
  boundary is not what users expect, and nothing tells them where it is.
- Kept both fixes (rewrite and report) open, as the choice changes
  promotion's write set and recovery.
- Priority medium: a stale ID still resolves through `aliases`, so nothing
  is lost, but trails break silently.

## References

- Found in: PR #346 review,
  https://github.com/atomicinnovation/accelerator/pull/346#pullrequestreview-6516694944
- Related: PP-981 (re-key the documents and references that carry a work
  item's ID), PP-167 (work item synchronisation enhancements)
