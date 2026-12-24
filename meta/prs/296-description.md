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
revision: "36cf836f25be351ccf340f5e9707832b87d3c1e1"
repository: "accelerator"
last_updated: "2026-12-16T00:02:42+00:00"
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
`consultable`, `synthesise`, `finalise`, `ask` and `report`, described
below, with a Migrations entry in the CHANGELOG.

## Changes

- **Decision records.**
  - ADR-0081: a set's owning context presents it as a set page document,
    with at most one view per set type.
  - ADR-0082: research documents are recognised only at their exact names.
    It defines its six unrecognised reasons.

  Both are accepted and record their decision makers. The set-member API
  spec (`meta/specs/2026-11-24-set-member-api.md`) gains a "Set views"
  section, with an example document that a test compares whole against
  the served form. PP-1002 is restated as the topic page, and PP-1001 as
  the generic renderer that will draw any set page document. PP-1000 is
  re-scoped so its Sources reach the page as a block from `research-views`,
  since ADR-0081's fence forbids the server a research crate. The approved
  export (`view-research-set.jsx`) gains the labels "No outline.md" and
  "No brief.md" and three new fixture states, and the author approved its
  wording.
- **Breaking: research documents are read only at their exact name.**
  - `conduct` stops with `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` when a
    finding, level note or report is named right except for its
    extension's case, such as `07-a-web.MD`. It names each entry and its
    remedy: rename it to the lower-case name, or, when that name is
    already taken, remove it or merge it into that entry. A directory at
    the exact name counts as taking it.
  - `conduct` stops with `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` when the
    outline is present but not recognised. It only warns about an
    unrecognised brief, and then researches only `web`. Both checks run
    before any spawn or manifest edit.
  - `counts` and `consultable` refuse a set holding a misnamed entry with
    the same coded line. So `synthesise`, `finalise`, `ask` and `report`
    stop, rather than write or answer without the entry.
  - `consultable` gains a `documents` gate, after status and freshness,
    so `ask` and `report` are refused while the brief or outline is
    unread.
  - The freshness check reads `manifest.md` and `synthesis.md` only when
    the set root's listing holds that exact name, so a case-insensitive
    volume reads no `Synthesis.md` as the synthesis.
  - A brief or outline whose stem differs in case, such as `Outline.md`,
    is now misnamed rather than silently read on macOS.
- **`unicode-text`.** A new utility crate holds the NFKC fold and the
  hidden-character test. `research-adapters` and `research-views` both
  delegate to it.
- **Research rules (`research`).** The rules the page needs, each tested
  against domain states:
  - Frontmatter is translated once, into `StoredValue`s read through named
    `Fields`. The round planner reads through the same `Fields`, so a
    quoted `depth: "3"` means the same to `conduct` and to the page.
  - The manifest's standing is judged as trusted or untrusted, along with
    whether the synthesis or a report is stale.
  - Each member's recognition is judged by its kind and its place, with a
    reason for each unrecognised one. Level notes are joined to their
    finding, or marked orphaned.
  - `RoundDocuments` chooses the brief and outline a round plans from,
    and `OutlineText::read` decides which outline text is read.
  - One wording for an unread document (`UnreadDocument::cause` and
    `fix`) and one rename-or-merge remedy (`NameRemedy`) serve the CLI,
    the gate and the page alike.
  - The outline's rounds, items and ticks; focus areas and where each
    finding belongs; pair states; finding order; and line ranges.
  - Each finding's depth and each level note's level, each report's
    coverage, the set's title, and the member the set opens on.
  - `TopicReading::of` composes all of these and adds no rule of its own.
    Each `MemberReading` carries its own role, trust-filtered status,
    coverage, staleness and day, so the page never looks a fact up by
    path. The reading also carries the set's finding count and whether
    the outline is present, not yet written, or missing beside findings.
- **The set page document (`corpus::set::page`).** Header, marks, banner,
  sections, groups, entries, tokens and the open-member presentation, plus
  the `SetPresenter` port, whose contract its rustdoc states. It knows
  nothing of research. A new `DocTypeCatalogue::from_set_declaration`
  finds a set type from its declaration, and refuses a declaration paired
  with two set types.
- **The topic page (`research-views`).** `topic_page` lays the reading
  out as the approved export does, with its `RSET_LABELS` wording, and
  decides only wording and tone. A label table (`labels.tsv`) pins the
  wording. A source scan checks that no source of the crate holds layout
  text or reads frontmatter. Two wordings go beyond the export:
  - a misnamed extension names its fix, "extension in the wrong case;
    rename it to cost.md";
  - a missing brief or outline says that one named in another letter case
    cannot be shown.
- **The `views` assembly.** A new `views` crate, with its own
  `views-assembly` role, hands the server every context's presenters. The
  crate-dependency lint and pup let only composition roots depend on it,
  and `views` assembles only `corpus` and the presenter crates.
- **The fence.** `doc_type_declarations_are_single_source` now checks
  that no source under `cli/visualiser/server/src`, and no shipped
  dependency table in its manifest (build and target-specific ones
  included), names a research or design crate, with no exemption.
  `cli-test-support`'s source scan reads code outside comments and
  literals.
- **Visualiser server.**
  - Each index entry holds its frontmatter as one typed state, from which
    the served `frontmatter` and `frontmatterState` keys are derived.
  - A set is snapshotted for its owning context under the index's read
    locks.
  - A registry maps each set type to its presenter.
  - The new route returns 400 for an unknown type, and 404 for a type
    that is not a set type, an unknown set, or a view the type does not
    present.
  - A member body the view read carries that body's etag, so a renderer
    can drop replacements whose lines no longer match `/api/docs`.
  - `set.views` is always present, ordered by name, and `[]` for a set
    type with no view.
- **Frontend contract.** `types.ts` types the set page document. Every
  type is `Page`-prefixed, spans and blocks are tagged by `kind` like the
  rest of the API, and each open enumeration's known values are exported
  as constants. The server-contract test pins both the keys and every
  served value. No renderer is added; that is PP-1001.
- **Skill, eval and docs.**
  - The `research-topic` skill relays the two new stops and the
    unread-brief warning, refuses `ask` and `report` at the documents
    gate, and points that refusal at `conduct` and `synthesise` before the
    retry. Its `conduct` precondition matches `outline.md` in any letter
    case, so Linux and macOS behave alike.
  - The eval harness accepts as findings exactly the files the CLI
    accepts. The G5 scenarios cover the documents gate on an unread
    outline and an unread brief (131 sessions in all).
  - The research CLI reference, `tasks/README.md` (with "Presenting a set
    as a view" as its own procedure) and the CHANGELOG describe all of
    this.
- **Validation follow-ups.** The plan validation passed. It found three
  small issues, each fixed in its own commit, test first.
- **Review response.** PR review 1 (`meta/reviews/prs/296-review-1.md`,
  COMMENT) left 10 inline findings and about 45 more in its body. Every
  inline thread is answered and resolved. Of the rest, 25 are fixed, each
  in its own commit, test first where behaviour changed. Those left are
  listed under Notes for Reviewers. CodeQL alert #37 was a false positive
  on a test-only assertion and is dismissed.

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
- PR review: `meta/reviews/prs/296-review-1.md` (COMMENT, addressed as
  above)
- Decisions: ADR-0081, ADR-0082; spec
  `meta/specs/2026-11-24-set-member-api.md` ("Set views")
- Stacked on #293 (PP-999, the approved reference design), which is
  stacked on #271 (PP-994), which is stacked on #265.
- Follow-up: PP-1001 builds the generic set page renderer that draws this
  document.

## Testing

- [x] `mise run` exits 0 end to end at the PR head, after the review
      response. It ran 9357 cli tests, 6304 task tests, 2812 frontend
      unit tests, 361 e2e tests and 205 eval-fixture tests.
- [x] `mise run test:integration:pup` passes (179), with probes for each
      new import rule, `unicode_text`'s environment denial among them.
      This lane is not part of the default task.
- [x] Each review fix ran its own crate's tests and lints before it was
      committed, and each public-API snapshot diff was read before it was
      updated.
- [ ] The live `mise run eval:ask-and-report` passed all 125 sessions
      before the review response. It has not been re-run since; the six
      new G5 unread-brief sessions and the changed documents-refusal
      wording are untested against a live model.
- [x] Before the review response, headless skill runs (`claude -p`) and a
      dev-server run against a copy of the eval project checked the
      `conduct` stop, the documents gate's refusal, `set.views`, the
      served topic page and a design inventory's 404.
- [x] The spec's example document is compared whole with its served form
      by a test.
- [ ] CI on the new head.
- [ ] Browser rendering of the page waits for PP-1001's renderer.

## Notes for Reviewers

- **Size.** There are about 32,800 added lines over 165 commits, too many
  for GitHub's diff view. A large share are meta documents (plan, ADRs,
  reviews, research) and test files and fixtures. The commits follow the
  plan's phases in order, then the review response, so reading phase by
  phase is the easiest route.
- **Where to look hardest:**
  - The exact-name rule (ADR-0082). It changes what `conduct`, `counts`,
    `consultable`, `ask` and `report` accept.
  - The split between `TopicReading::of`, which composes rules, and
    `topic_page`, which only words them. The page may choose how to show
    a fact but never work one out.
  - The fence and the `views` assembly, which keep the server free of any
    research crate.
  - The set page wire, now tagged by `kind`, with a body etag. It is
    unreleased, so this is the last cheap moment to change its shape.
- **Known divergences:**
  - The approved export's view 7 still words a misnamed report as "name
    not accepted for a report…", while the page names its rename.
  - The page cannot see a brief or outline named in another letter case
    (ADR-0082); it says so rather than claiming the document is absent.
- **Review findings left unfixed, by choice:**
  - `conduct` reports its stops one kind at a time.
  - The unread-brief warning has no stable code; the skill matches its
    prose.
  - A contrived case words its remedy imperfectly: an `outline.md` with
    `kind: brief` beside an `outline.MD` with `kind: outline`.
  - Some 404 bodies are a sentence, others a bare identifier.
  - Smaller refactors: a `ManifestStanding::trusted()` accessor, a long
    `round_readings` expression, a shared "describe it" fallback, the
    `unicode_text` module name, and the duplicated `UnicodeTables`
    adapter.
- **Robustness notes from the validation, not fixed here:**
  - A hand-titled round heading such as `## Round 2 — Scoping` folds into
    the round before it. The template writes only the bare form.
  - A blank `kind` reads as "not a member kind" rather than "no kind".
  - The fence's source scanner misreads `'\''`, `br"…"` and nested block
    comments.
  - Some pup "reads no world" rules still allow `std::io`.
