---
type: "pr-description"
id: "296"
title: "[PP-1002] Serve a topic-research set's topic page as a set page document"
date: "2026-12-15T00:50:05+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1002"
parent: "work-item:PP-1002"
relates_to: ["work-item:PP-1001", "work-item:PP-1000", "work-item:PP-994", "work-item:PP-999"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/296"
pr_number: 296
tags: ["research", "visualiser", "research-crate", "topic-research", "corpus", "set-model"]
revision: "83d8edfa554cf5a7ab3b0e3c89c4b25a53c33cde"
repository: "accelerator"
last_updated: "2026-12-15T21:04:05+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1002] Serve a topic-research set's topic page as a set page document

## Summary

A topic-research set page shows more than its list of members. It shows
the outline's rounds and focus areas, each focus area's findings and
level notes, which pairs are researched, outstanding or skipped, findings
the outline no longer names, members that were not recognised, and
whether the manifest can be trusted. Every one of those facts is a
research rule.

The visualiser can now serve that page without knowing the set's type and
without writing any of those rules itself. The research domain composes a
**topic reading** of the set (`research::topic::reading::TopicReading`).
A new adapter, `research-views`, lays the reading out as a **set page
document**: the page's layout and wording as data, modelled in
`corpus::set::page`. The visualiser serves any set's views at
`GET /api/sets/{type}/{setId}/views/{name}` and links them from
`set.views`. It reaches the research presenter only through a `views`
assembly crate, and a fence test keeps the server from naming any research
or design crate.

Along the way, every reader of a topic-research set now judges a
document's name the same way: only at its exact name, with a lower-case
`.md` extension. This is a **breaking change** for `conduct`, `counts`,
`ask` and `report`, described below.

## Changes

- **Decision records.**
  - ADR-0081: a set's owning context presents it as a set page document.
  - ADR-0082: research documents are recognised only at their exact names.

  Both are accepted. The set-member API spec
  (`meta/specs/2026-11-24-set-member-api.md`) gains a "Set views"
  section, with an example document that a test compares whole against
  the served form. PP-1002 is restated as the topic page, and PP-1001 as
  the generic renderer that will draw any set page document. The approved
  export (`view-research-set.jsx`) gains the labels "No outline.md" and
  "No brief.md" and three new fixture states, and the author approved its
  wording.
- **Breaking: research documents are read only at their exact name.**
  - `conduct` stops with `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` when a
    finding, level note or report is named right except for its
    extension's case, such as `07-a-web.MD`. It names each entry and its
    remedy: rename it to the lower-case name, or, when that name is
    already used, remove it or merge it into that entry.
  - `conduct` stops with `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` when the
    outline is present but not recognised. It only warns about an
    unrecognised brief. Both checks run before any spawn or manifest
    edit.
  - `consultable` gains a `documents` gate, after status and freshness,
    so `ask` and `report` are refused while the brief or outline is
    unread.
  - `counts` refuses a set holding a misnamed file with the same
    `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` line, so `synthesise`,
    `finalise` and `report` stop rather than count without it.
  - A brief or outline whose stem differs in case, such as `Outline.md`,
    is now misnamed rather than silently read on macOS.
- **`unicode-text`.** A new utility crate holds the NFKC fold and the
  hidden-character test. `research-adapters` and `research-views` both
  delegate to it.
- **Research rules (`research`).** The rules the page needs, each tested
  against domain states:
  - Frontmatter is translated once, into `StoredValue`s read through named
    keys.
  - The manifest's standing is judged as trusted or untrusted, along with
    whether the synthesis or a report is stale.
  - Each member's recognition is judged by its kind and its place, with a
    reason for each unrecognised one. Level notes are joined to their
    finding, or marked orphaned.
  - `RoundDocuments` chooses the brief and outline a round plans from.
  - The outline's rounds, items and ticks; focus areas and where each
    finding belongs; pair states; finding order; and line ranges.
  - Each finding's depth and each level note's level, each report's
    coverage, the set's title, and the member the set opens on.
  - `TopicReading::of` composes all of these and adds no rule of its own.
    The reading also carries the set's finding count (D83) and whether
    the outline is present, not yet written, or missing beside findings
    (D84), so the page never works either out.
- **The set page document (`corpus::set::page`).** Header, marks, banner,
  sections, groups, entries, tokens and the open-member presentation, plus
  the `SetPresenter` port. It knows nothing of research. A new
  `DocTypeCatalogue::from_set_declaration` finds a set type from its
  declaration, and refuses a declaration paired with two set types.
- **The topic page (`research-views`).** `topic_page` lays the reading
  out as the approved export does, with its `RSET_LABELS` wording, and
  decides only wording and tone. A label table (`labels.tsv`) pins the
  wording. A source scan checks that the crate holds no layout text and
  reads no frontmatter.
- **The `views` assembly.** A new `views` crate, with its own
  `views-assembly` role, hands the server every context's presenters. The
  crate-dependency lint and pup let only composition roots depend on it,
  and `views` assembles only `corpus` and the presenter crates.
- **The fence.** `doc_type_declarations_are_single_source` now checks
  that no source under `cli/visualiser/server/src`, and nothing in its
  manifest, names a research or design crate, with no exemption.
  `cli-test-support`'s source scan reads code outside comments and
  literals.
- **Visualiser server.**
  - The index keeps each entry's frontmatter as the corpus parsed it
    (`ParsedFrontmatter`).
  - A set is snapshotted for its owning context under the index's read
    locks.
  - A registry maps each set type to its presenter.
  - The new route returns 400 for an unknown type, and 404 for a type
    that is not a set type, an unknown set, or a view the type does not
    present.
  - `set.views` is always present, ordered by name, and `[]` for a set
    type with no view.
- **Frontend contract.** `types.ts` types the set page document, and the
  server-contract fixture pins `set.views` and the view link's keys. No
  renderer is added; that is PP-1001.
- **Skill, eval and docs.**
  - The `research-topic` skill relays the two new stops and the
    unread-brief warning, and refuses `ask` and `report` at the documents
    gate.
  - The eval harness accepts as findings exactly the files the CLI
    accepts, and a new G5 scenario covers the documents gate (125
    sessions in all).
  - The research CLI reference, `tasks/README.md` and the CHANGELOG
    describe all of this.
- **Validation follow-ups.** The plan validation passed. It found three
  small issues, each now fixed in its own commit, test first:
  - a misnamed report is now judged against every entry in `reports/`,
    directories included;
  - the skill's stop rows no longer claim nothing was researched on a
    continued run, and they quote the CLI's remedies;
  - a stale comment in `frontmatter.rs` is corrected.

## Context

- Work item: `meta/work/PP-1002-derived-set-response-for-topic-research.md`
  (status `done`; all 23 acceptance criteria ticked, each matched to the
  test that pins it)
- Research:
  `meta/research/codebase/2026-12-12-PP-1002-derived-set-response-for-topic-research.md`
- Plan: `meta/plans/2026-12-12-PP-1002-topic-view-for-topic-research-sets.md`
  (status `done`; 92 logged decisions, D1–D92)
- Plan reviews: `meta/reviews/plans/2026-12-12-PP-1002-topic-view-for-topic-research-sets-review-1.md`
  (APPROVE) and `-review-2.md` (COMMENT, every finding resolved)
- Validation:
  `meta/validations/2026-12-12-PP-1002-topic-view-for-topic-research-sets-validation.md`
  (result: pass)
- Decisions: ADR-0081, ADR-0082; spec
  `meta/specs/2026-11-24-set-member-api.md` ("Set views")
- Stacked on #293 (PP-999, the approved reference design), which is
  stacked on #271 (PP-994), which is stacked on #265.
- Follow-up: PP-1001 builds the generic set page renderer that draws this
  document.

## Testing

- [x] `mise run` exits 0 end to end (881 s) at `b3b91e07`, the PR head,
      and changes no file. It ran 9344 cli tests, 6234 task tests, 2812
      frontend unit tests, 361 e2e tests and 198 eval-fixture tests.
- [x] `mise run test:integration:pup` passes (178), with probes for each
      new import rule. This lane is not part of the default task.
- [x] The live `mise run eval:ask-and-report` passed all 125 sessions,
      the new G5 documents-gate scenario among them.
- [x] Headless skill runs (`claude -p`):
  - with `kind` removed from the sample's `outline.md`, `conduct` relayed
    the coded line, spawned nothing and changed no file;
  - `ask` printed the documents gate's refusal exactly as the template
    words it.
- [x] Against a copy of the eval project, run through the dev server:
  - the topic set's `set.views` linked `…/views/topic`, which served ten
    findings under six focus areas;
  - the level notes `1.md` then `2-1.md` appeared under their finding;
  - the header showed a "Synthesised" mark and no stale mark;
  - a design inventory's set carried `"views": []`, and its `topic` view
    answered 404;
  - editing a finding's `question` moved it to the unmatched findings on
    the next request.
- [x] The spec's example document was compared key by key with three
      served documents, and a test compares it whole.
- [x] Before each Phase 5–10 commit landed, the public-API snapshot diff
      was read; every change was additions only.
- [ ] CI: on `884bc866` every check passed except `Run unit tests
      (macos-latest)`, which GitHub cancelled after 15 minutes before its
      runner started a single step. The run on the new head re-runs it.
- [ ] Browser rendering of the page waits for PP-1001's renderer.

## Notes for Reviewers

- **Size.** There are about 30,500 added lines over 126 commits, too many
  for GitHub's diff view. About 9,600 are meta documents (plan, ADRs,
  reviews, research) and about 8,900 are test files and fixtures. Much of
  the roughly 9,900 lines of Rust source is in-file unit tests. The
  commits follow the plan's phases in order, so reading phase by phase is
  the easiest route.
- **Where to look hardest:**
  - The exact-name rule (ADR-0082). It changes what `conduct`, `counts`,
    `ask` and `report` accept.
  - The split between `TopicReading::of`, which composes rules, and
    `topic_page`, which only words them. The author ruled that the page
    may choose how to show a fact but never work one out (D83). The page
    still words three section counts as the length of a list the reading
    carries, which the validation judged to be showing a fact, not
    working one out.
  - The fence and the `views` assembly, which keep the server free of any
    research crate.
- **Known divergences, left for follow-ups:**
  - The gate's freshness check still reads `manifest.md` and
    `synthesis.md` by path, whatever their `kind`.
  - The planner reads a finding's `depth` only from an integer stamp,
    where the reading also accepts a quoted number.
- **Robustness notes from the validation, not fixed here:**
  - A hand-titled round heading such as `## Round 2 — Scoping` folds into
    the round before it. The template writes only the bare form.
  - A blank `kind` reads as "not a member kind" rather than "no kind".
  - The fence's source scanner misreads `'\''`, `br"…"` and nested block
    comments.
  - Some pup "reads no world" rules still allow `std::io` or `std::env`.
  - A few comments restate their code.
