---
type: "pr-description"
id: "262"
title: "[PP-995] Parse a research document's Sources section in the research crate"
date: "2026-11-24T14:08:30+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-995"
parent: "work-item:PP-995"
relates_to: ["work-item:PP-868", "work-item:PP-1000", "work-item:PP-994"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/262"
pr_number: 262
tags: ["research", "visualiser", "sources", "tier-text"]
revision: "b6cd12a52405f370b57511a2b89703fdd865ab42"
repository: "accelerator"
last_updated: "2026-12-29T22:11:02+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-995] Parse a research document's Sources section in the research crate

## Summary

Adds `research::topic::sources_section`, a parser that reads the `## Sources`
section of a finding or level note into structured cited sources, each with
its title, URL, tier text, venue and metadata block. It also reports the lines
it could not read and the span of lines the section occupies, so a caller can
cut the body around the section without counting lines itself. The
visualiser's Sources rendering (PP-1000, #311) is the first consumer; this PR
ships the library only, with no caller of its own.

## Changes

- `TierText` (`sources_section/tier_text.rs`) parses tier text such as
  `tier-3 (retracted; withdrawn; also tier-2, tier-1)` into a base `Tier`,
  `retracted` and `withdrawn` marks and the `also` tiers. It checks shape and
  canonical order only, so `parse(s)?.to_string() == s` for every accepted
  input; anything else is rejected as `NotTierText`, carrying the whole input.
- `SourcesSection::parse` reads the first exactly named `## Sources` heading
  up to the next level-one or level-two heading, and yields one of four
  states: `Absent` (no section), `DeclaredEmpty` (`None found.` and no
  entries), `UndeclaredEmpty` (neither entries nor `None found.`) or
  `Populated` (at least one entry).
- `CitedSource` reads `- [title](url) — tier — venue`. The title ends at the
  last `](` followed by valid tier text, or at the first that yields an entry
  when none is, so titles may hold brackets and venues may hold links or the
  `—` separator, whether the tier is valid or not. A tier that is not tier text
  keeps its entry as `TierReading::Rejected` with the text as written.
- Metadata block lines (`  - key: value`, lower-snake keys) attach to the
  entry above. Blank lines keep that adjacency; prose, an unread link line or
  `None found.` breaks it, and a detached block line is reported unread.
- `UnreadLine` reports every non-blank line the parser could not read, with
  its line number, as written and in order.
- `LineSpan` runs from the heading to the first line after the section,
  trailing blank lines included. It borrows the body it was read from, so
  `split` takes no argument, cannot cut a different body, and returns the text
  before and after the section as written. Line numbering and byte offsets
  share one rule in `sources_section/lines.rs`, so the two cannot disagree;
  CRLF documents read as their LF twins.
- A contract test reads every Sources section in the research-topic evals and
  allows no unread line and no rejected tier.
- The public-API snapshot gains 124 lines: 123 under
  `research::topic::sources_section`, and `Tier::named` under
  `research::sources::record`. Nothing existing changes.
- PP-1000 follows the parser: its server step names `LineSpan::split`
  instead of `remove_from`, so the structured Sources render where the literal
  section sat, and its rendering table uses the four states.

## Context

- Work item: `meta/work/PP-995-sources-parser-in-the-research-crate.md`
- Plan: `meta/plans/2026-11-24-PP-995-sources-parser-in-the-research-crate.md`
- Validation:
  `meta/validations/2026-11-24-PP-995-sources-parser-in-the-research-crate-validation.md`
  (result: pass; it describes the first version, before the review changes)
- Review: `meta/reviews/prs/262-review-1.md`
- This PR is the bottom of a stack: #265, #271, #293, #296, #299, #304 and
  #311 build on it.

## Testing

- [x] `mise run test:unit:cli --filter 'binary_id(research::tier_text) |
      binary_id(research::tier) | binary_id(research::sources_section) |
      binary_id(research::sources_section_corpus)'` — 63 of 63 pass
- [x] `mise run public-api:check` — the snapshot is current
- [x] `mise run cli:check` — rustfmt and clippy clean
- [x] `mise run check` and `mise run pup:check` pass on this branch, rebased
      onto `main`
- [x] `mise run` exits 0 end to end at the top of the stack (#311), which
      contains this branch
- [x] Every PP-995 acceptance criterion maps to a named test against public
      exports only, including the citing-once worked example read whole and
      every tier text the citing-once rule produces
- [x] Edge cases: CRLF bodies, a lone or doubled `\r`, sections that run to
      the end of the file with and without a final newline, a heading with
      nothing under it, duplicate sections and near-miss headings, duplicate
      keys and entries, and a link in the venue beside a rejected or missing
      tier
- [x] The contract test fails against two deliberately broken parsers, one
      misreading metadata keys and one ending the span a line early
- [x] The same contract test, pointed once at the real findings under
      `meta/research/topics/`, passes. No document there or in the evals has a
      section after its Sources, so the test appends one to cover the
      after-text

## Notes for Reviewers

- `TierText` deliberately accepts text of the right shape that breaks the
  citing-once rule, such as `tier-1 (retracted)` or `tier-3 (also tier-3)`.
  Enforcing the rule is the writer's job; the reader's job is to round-trip
  what was written.
- A title stays ambiguous when a link in the venue is itself followed by valid
  tier text, as in `… — tier-2 — see [x](url) — tier-1`: the title then ends
  at the later link. PP-995 states the rule.
- `SourcesSection` borrows the body it was parsed from. #311 builds on that,
  and narrows the span to end at the last source line.
- The reader does not know about fenced code blocks: a `# ` or `## ` line or an
  entry-shaped line inside a fence counts as structure. The Sources grammar
  does not define fences.
- Whichever of this PR and PP-1002's lands second regenerates the public-API
  snapshot with `mise run public-api:update`.
