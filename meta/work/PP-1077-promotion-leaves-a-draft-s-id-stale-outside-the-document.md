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
last_updated: "2026-12-27T12:00:00+00:00"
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

Inside those directories it errs the other way: it rewrites every
occurrence, including prose that records the time before promotion, quotes
a command that was run, or quotes a name as it was, so those records come
to say things that were never true.

## Context

`accelerator work sync` (and `work create --push`, `work promote`) retire a
draft onto its tracker key. The retirement rewrites every whole-token
occurrence of the draft ID (a distinctive ID shape) in the files under
`work-cli`'s `sync::corpus_roots`, which is
`config::paths::doc_type_dirs`, which walks `catalogue::DOC_TYPES`: work,
plans, validations, prs, decisions, the research and review directories,
and notes. Nothing outside those roots is read.

PR #346 found this when its ledger entry heading, the entry's Work item
field and a `tasks/README.md` pointer all named `draft-g3rqsw`, and the PR
described promotion as rewriting them. It would not have: the ledger lives
in `meta/measurements/`, and `tasks/` is outside `meta/` altogether. A
draft that reads one of those files, quoting it, would have had its quote
rewritten, so the trail between them would break with every test passing.
The PR worked around it by giving the ledger entry and the README pointer
IDs that do not depend on the draft.

A stale draft ID still resolves today, because the promoted item keeps the
draft ID in its `aliases`. Readers following one by hand, and tooling that
searches by the current ID, do not see that.

PR #349 found the second defect. Its sync promoted six drafts to PP-1073 to
PP-1078, and the rewrite reached historical and quoted prose: this item's
own evidence above came to say the PR #346 ledger heading named `PP-1075`
(it named `draft-g3rqsw`, which is the point of the evidence); a plan's
step 0 told the reader to promote `--target PP-1075` and to "Rewrite every
`PP-1075` reference"; its append-only decision log said
`--target PP-1075` had timed out and quoted `id: "PP-1075"` before the key
existed; a validation recorded that every reference "still names
`PP-1075`, as promotion is pending"; PR descriptions said PP-1075, PP-1076
and PP-1077 "are still drafts"; and the merged PRs' recorded titles no
longer matched their titles on GitHub. A success-criterion grep was
rewritten in two of its three alternatives, so it no longer checked what
its criterion stated. `rewrite_references` replaces every whole-token
occurrence of a distinctive ID anywhere in the body, code spans and fenced
blocks included. Separately, a path to a draft written relative to the
repository root from inside `meta/work/drafts/` was rewritten as
`meta/work/drafts/../PP-1075-...md`, which resolves but matches no other
spelling. PR #349 restored the historical statements by hand.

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

Reproduction of the over-rewrite:

1. Create a draft work item `draft-<x>` and a plan whose body says
   "`accelerator work sync --target draft-<x>` timed out; the item is still
   `draft-<x>`", and whose frontmatter `parent` is `work-item:draft-<x>`.
2. Promote the draft.

Expected: the `parent` link names the new key; the quoted command and the
statement of what the item was then still name `draft-<x>`.

Actual: both name the new key, so the plan says a command was run against
a key that did not yet exist.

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
- [ ] Given a draft named in historical or quoted prose in a corpus file (a
      code span quoting a command that was run, a quoted title or field
      value, a statement of the state before promotion), when it is
      promoted, then that prose still names the draft ID, while live
      references in the same file (typed links in frontmatter, paths to
      the moved file) name the tracker key.
- [ ] Given a corpus file under `meta/work/drafts/` that names a draft's
      path relative to the repository root, when the draft is promoted,
      then the path is rewritten to `meta/work/<key>-<slug>.md`, with no
      `drafts/../` segment.

## Open Questions

- Rewrite or report? Rewriting every tracked file widens what promotion
  writes (source, generated fixtures, binary files); reporting keeps
  promotion's write set as it is and leaves the edit to the user. A middle
  option is to rewrite `meta/` in full and report outside it, matching how
  the re-key treats references outside `meta/`.
- Should `meta/measurements/` (and inventories, migrations) become
  registered document types instead, as PP-981 asks for the re-key? That
  would cover the ledger but not `tasks/README.md`.
- How does promotion tell a live reference from historical or quoted
  prose? Candidates: rewrite only typed links, paths and headings, and
  report other prose mentions for the user to judge; skip code spans and
  fenced blocks; or skip documents whose status marks them as records (a
  merged PR's description, an append-only decision log). Widening the
  rewrite outside the directories, as the first defect suggests, would
  spread the over-rewrite unless this is settled first.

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
- The second acceptance criterion's "as inside the corpus" assumes code
  spans are skipped there; `rewrite_references` does not skip them today.

## Drafting Notes

- Filed as a bug rather than a story: the PR description's claim shows the
  boundary is not what users expect, and nothing tells them where it is.
- Kept both fixes (rewrite and report) open, as the choice changes
  promotion's write set and recovery.
- Priority medium: a stale ID still resolves through `aliases`, so nothing
  is lost, but trails break silently.
- Extended on 2026-12-27 with the over-rewrite rather than filed
  separately: both defects are one decision about what promotion
  rewrites, and fixing either alone makes the other worse or leaves it
  open.

## References

- Found in: PR #346 review,
  https://github.com/atomicinnovation/accelerator/pull/346#pullrequestreview-6516694944
- Over-rewrite found in: PR #349 review,
  https://github.com/atomicinnovation/accelerator/pull/349#pullrequestreview-6519439456
- Related: PP-981 (re-key the documents and references that carry a work
  item's ID), PP-167 (work item synchronisation enhancements)
