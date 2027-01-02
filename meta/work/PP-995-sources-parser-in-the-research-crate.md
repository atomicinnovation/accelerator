---
type: "work-item"
id: "PP-995"
external_id: "PP-995"
aliases: ["draft-4xrpk0"]
title: "Sources Parser in the Research Crate"
date: "2026-11-23T16:12:42+00:00"
author: "Toby Clemson"
producer: "refine-work-item"
status: "done"
kind: "task"
priority: "high"
parent: "work-item:PP-868"
tags: ["research", "visualiser"]
last_updated: "2026-12-17T09:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
blocks: ["work-item:PP-1000"]
relates_to: ["work-item:PP-892", "work-item:PP-864", "work-item:PP-1002", "work-item:PP-924", "work-item:PP-891", "work-item:PP-897", "work-item:PP-994"]
---
# PP-995: Sources Parser in the Research Crate

**Kind**: Task
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

As a maintainer of topic research, I want one reading of the Sources grammar
in `cli/`, so that every Rust consumer — the visualiser first — renders
sources and their tiers the same way.

Two parsers deliver it: the **Sources parser**, which reads a document's
Sources section into structured entries, and the **tier-text parser**, which
it calls for each entry's tier text. Beside the entries, the Sources
parser returns the section's state, the lines it could not read, and the
section's line span. No Rust code parses either today: the
grammar is defined in the citing-once and finding-outputter skills and
implemented only in Python eval tooling. Until Sources rendering
(PP-1000) can call these parsers, a document's Sources show as literal
text.

## Context

Child of PP-868 — Topic-Research Set Detail Page, one of its eight children,
with no blockers.

A Sources entry reads `- [Title](url) — tier text — venue`. Tier text is a
base tier (`tier-1`, `tier-2`, `tier-3`) with an optional parenthesised
suffix whose parts are joined by `; ` in a fixed order: `retracted`,
`withdrawn`, then an `also` list of further tiers joined by `, `. The
citing-once rule defines it and gives worked examples.

An entry may be followed by a metadata block, nested `  - key: value`
lines that belong to the entry above. The venue may be absent. A Sources
section with nothing to cite reads `None found.`. The finding outputter
defines the entry and the block.

The research crate has `enum Tier` with `Display` only. The eval tooling's
`parse_sources` and `TierText.parse` implement the whole grammar in Python.

## Requirements

- Read the Sources section of a document body and return its entries in
  written order, each with its title, URL, optional venue, metadata block
  as key-value pairs in written order, and one of two things for its tier:
  a **parsed tier text**, or the rejected tier text as written.
- Report the section's state with the entries: **absent** when the document
  has no Sources section, **populated** when the section holds at least one
  entry, **declared empty** when it holds a `None found.` line and no entry,
  and **undeclared empty** when it holds neither. Either empty state may
  come with unread lines.
- Report the section's **line span** with the entries, whenever the
  section is not absent: the line of the `## Sources` heading and the line
  after the section's last line. Lines are numbered from 1 within the text
  the parser is given, which knows nothing of frontmatter, and the span's
  end is exclusive.
- Let the line span cut the text it was read from around the section,
  returning the text before the span's lines and the text after them, with
  every line, its line ending included, unchanged. A caller replaces or
  drops the section this way and never counts lines itself. The span
  carries the text it was read from, so it cannot cut any other.
- Return a source listed twice as two entries.
- Attach each metadata block line to the entry above it, under the
  adjacency condition the line rules below give; a block line that fails
  it is an unread line.
- Return no serialisable types: a caller maps the result to its own wire
  shape.
- Report an unread line, and return rejected tier text, as written once a
  trailing carriage return is dropped.
- Return an entry whose tier text is rejected with that text as written in
  place of a parsed tier, so one bad tier does not lose the entry or the
  section.
- Parse tier text into a base tier, a retracted mark, a withdrawn mark, and
  an ordered list of `also` tiers.
- Check tier text for shape only: a base of `tier-1`, `tier-2`, or
  `tier-3`, then an optional suffix of one space, an opening parenthesis,
  parts joined by `; ` in the order `retracted`, `withdrawn`, `also` list,
  and a closing parenthesis. This covers every form the citing-once rule
  defines and the bare and single-mark forms written before it.
- Accept text of that shape as written, even where it breaks the rule's
  constraints; the rule and its evals police those, not the tier-text parser.
- Skip each unread line, as the line rules below define it, and report the
  unread lines as their own list, in written order, each exactly as
  written.
- Reject text that is not tier text with an error that carries the complete
  input unchanged, so a caller can show it as written.
- Display a parsed tier text as the text it was parsed from.
- Export both parsers from the `research` crate, so other crates call them
  and write none of their own. The two skills remain the grammar's
  definition, and the tier-text parser's test cases include every example
  the citing-once rule gives.
- Leave the crate's existing `Tier` and `Record` types as they are. `Tier`
  is the base tier only; a parsed tier text holds a base tier, the two
  marks, and the `also` tiers.

### Line rules

A line is the text between `\n` characters. A final `\n` ends the last
line and starts no further one, and a lone `\r` is not a line break. The
Sources parser, the tier-text parser's callers, and the line span share
this one rule.

The Sources parser reads lines as follows. Matches are exact: a line that
does not match a rule exactly is an unread line. At most one trailing
carriage return is dropped from a line before matching, so a document with
CRLF line endings reads as one with LF. Nothing else is trimmed: a trailing
space breaks a match.

- The section opens at the first line reading exactly `## Sources` and
  closes at the next `# ` or `## ` heading or the end of the document. A later
  `## Sources` heading starts no second section. A deeper heading inside the
  section is an unread line.
- A line is an **entry** when it reads `- [title](url) — ` followed by
  text. The title is one or more characters and may itself hold brackets,
  so a line may hold several `](` from which the rest still reads as an
  entry. The title ends at the last of them whose tier text parses. If none
  has tier text that parses, it ends at the first of them. A link in the
  venue therefore does not end the title, whether the tier is parsed or
  rejected, unless tier text that parses follows that link. The
  URL is one or more characters, none of them a `)` or whitespace. The tier
  text is the text up to the next ` — ` or the end of the line, taken
  exactly, with no trimming. Anything after that ` — ` is the venue, which
  may itself contain ` — `; nothing after it means no venue.
- A line is a **block line** when it reads two spaces, `- `, a key, `: `,
  and a value. The key is a lowercase letter followed by any number of
  lowercase letters, digits, and underscores (`[a-z][a-z0-9_]*`), and ends
  at the first `: `. The value is the rest of the line, kept as written,
  and holds at least one character that is not whitespace. A block line
  attaches to the entry above it when only that entry's own block lines
  and blank or whitespace-only lines lie between; otherwise it is an
  unread line. A key given twice yields two pairs.
- Blank and whitespace-only lines are ignored. A line reading exactly
  `None found.` is not an unread line; it marks the section declared empty
  when no entry is present.
- Every other line is an **unread line**: skipped, and reported alongside
  the entries as written. This includes a link with no ` — ` after it, a
  nested line that is not `key: value`, and a block line with no entry
  above it.

## Acceptance Criteria

- [x] Given `tier-1`, `tier-2`, and `tier-3`, then each parses to that base
      tier with no marks and no `also` tiers.
- [x] Given `tier-3 (retracted)` and `tier-3 (withdrawn)`, then each parses
      to base `tier-3` with that one mark.
- [x] Given `tier-3 (also tier-1)` and `tier-3 (also tier-2, tier-1)`, then
      each parses to base `tier-3` with its `also` tiers in the order
      written.
- [x] Given `tier-3 (retracted; withdrawn; also tier-1)`, then it parses to
      base `tier-3`, both marks, and `also` tier `tier-1`.
- [x] Given `tier-4`, `tier-3 (unknown)`, `tier-3 (also tier-9)`, and an
      empty string, then each is rejected with an error from which the
      caller recovers the whole input unchanged.
- [x] Each tier text the citing-once rule gives parses as follows: `tier-1`,
      `tier-2`, and `tier-3` to that base alone; `tier-3 (retracted)` to
      base `tier-3`, retracted; `tier-3 (also tier-1)` and
      `tier-3 (also tier-2)` to base `tier-3` with that one `also` tier;
      `tier-3 (also tier-2, tier-1)` to base `tier-3` with `also` tiers
      `tier-2` then `tier-1`; `tier-3 (retracted; also tier-1)` and
      `tier-3 (retracted; also tier-2, tier-1)` to base `tier-3`, retracted,
      with those `also` tiers; and
      `tier-3 (retracted; withdrawn; also tier-1)` to base `tier-3`, both
      marks, and `also` tier `tier-1`.
- [x] Given a Sources section holding
      `- [The Notifier Pattern](https://blog.example/notifier/) — tier-2 — blog.example`,
      then one entry is returned with that title, that URL, base `tier-2`,
      and venue `blog.example`.
- [x] Given an entry with no venue, `- [T](https://a.example/) — tier-1`,
      then the entry is returned with no venue.
- [x] Given an entry followed by `  - doi: 10.7717/peerj.4375` and
      `  - accessed: 2026-10-24`, then the entry carries those two pairs in
      that order, and the next entry carries none of them.
- [x] Given a Sources section reading `None found.`, then no entries are
      returned and the section is reported declared empty; given a document
      with no Sources section, then no entries are returned and the section
      is reported absent; given a section with one entry, then it is
      reported populated.
- [x] Given a Sources section listing the same title and URL twice, then two
      entries are returned.
- [x] Given three entries whose second reads `— tier-4 —`, then three
      entries are returned in order, the second carrying `tier-4` as written
      in place of a parsed tier text.
- [x] Given a Sources section with a blank line after the heading, between
      two entries, and before the next heading, then both entries are
      returned and no unread line is reported.
- [x] Given a Sources section holding `None found.` and one entry, then the
      entry is returned, the section is reported populated, and no unread line
      is reported.
- [x] Given `- [T](https://a.example/)` with nothing after the link, then no
      entry is returned for it and it is reported as an unread line.
- [x] Given `- [T](https://a.example/) — blog.example`, then an entry is
      returned carrying `blog.example` as written in place of a parsed tier text,
      with no venue.
- [x] Given `- [T](https://a.example/) — tier-2 — Journal — Series B`, then
      the venue is `Journal — Series B`.
- [x] Given an entry followed by `  - pdf_url: https://a.example/x.pdf`, then
      the entry carries key `pdf_url` with value `https://a.example/x.pdf`.
- [x] Given an entry, the line `Some prose.`, then `  - doi: 10.1/x`, then
      the entry carries no pair and the unread lines are exactly
      `Some prose.` then `  - doi: 10.1/x`, in that order, leading spaces
      included.
- [x] Given entry A, then `- [B](https://b.example/)`, then
      `  - doi: 10.1/b`, then A carries no pair and both later lines are
      unread.
- [x] Given `- [T](https://a.example/) —  tier-1`, with two spaces after the
      dash, then an entry is returned carrying ` tier-1` as written in place
      of a parsed tier.
- [x] Given an entry followed by `  - DOI: 10.1/x`, `  - Published Date: 2019`,
      and `  - doi: `, then all three are unread lines.
- [x] Given an entry followed by `  - journal_ref: Phys. Rev.: A 12`, then
      the entry carries key `journal_ref` with value `Phys. Rev.: A 12`.
- [x] Given an entry followed by two `  - doi: …` lines, then it carries two
      `doi` pairs in written order.
- [x] Given a document with two `## Sources` sections, then only the first
      is read; given a heading `## sources` or `## Sources and notes`, then
      the section is reported absent.
- [x] Given `- [T](https://a.example/) — tier-1 — `, with nothing after the
      second dash, then the entry has base `tier-1` and no venue; given
      `- [T](https://a.example/) — `, then it is an unread line.
- [x] Given an entry followed by `  - not a pair`, then that line is reported
      as an unread line.
- [x] Given a `## Sources` section with one entry and a `### Notes` line,
      followed by a `## Appendix` section holding a line of the entry shape,
      then one entry is returned and `### Notes` is the only unread line.
- [x] Given `tier-3 (retracted; withdrawn)` and
      `tier-3 (withdrawn; also tier-1)`, then the first parses to base
      `tier-3` with both marks, and the second to base `tier-3`, withdrawn,
      with `also` tier `tier-1`.
- [x] An integration test under the `research` crate's own `tests/`
      directory, compiled against the crate's public exports alone, parses a
      document body into entries, unread lines, a section state, and a
      line span, and parses a tier text; the public-API snapshot shows both parsers, and
      its diff holds additions only, with the lines for `Tier` and `Record`
      unchanged. This item adds no dependency edge between crates.
- [x] Given `tier-1 (retracted)`, `tier-3 (also tier-3)`, and
      `tier-3 (also tier-1, tier-2)`, then each is accepted and parses to
      the base, marks, and `also` tiers as written.
- [x] Given `tier-3 ()`, `tier-3 (withdrawn; retracted)`,
      `tier-3 (also tier-1; retracted)`, `tier-3 (retracted; retracted)`,
      `tier-3(retracted)`, `tier-3 (retracted;withdrawn)`,
      `tier-3 (also tier-2,tier-1)`, `tier-3  (retracted)`, `tier-3 (also)`,
      `tier-3 (retracted) x`, `Tier-1`, and ` tier-1 `, then each is rejected
      with an error from which the caller recovers the whole input
      unchanged, surrounding spaces included.
- [x] Every accepted tier text in the criteria above renders back from its
      parsed value to the identical text.
- [x] Given a Sources section holding two entries, a line of prose between
      them, and a block line before the first entry, then both entries are
      returned and the two other lines are reported as unread, each as
      written.
- [x] Given `- [A [draft]](https://a.example/) — tier-1`, then the entry's
      title is `A [draft]`; given `- [](https://a.example/) — tier-1`,
      `- [T]() — tier-1`, `- [T](https://a.example/x_(y)) — tier-1`, and
      `- [T](https://a.example/a b) — tier-1`, then each is an unread line.
- [x] Given an entry followed by `  - doi2: 10.1/x`, then the entry carries
      key `doi2`; given `  - _doi: 10.1/x`, `  - 2doi: 10.1/x`, and
      `  - doi:   ` with only spaces after the colon, then each is an
      unread line.
- [x] Given `- [T](https://a.example/) — tier-2 — see [x](https://b.example/)`,
      then one entry is returned with title `T`, URL `https://a.example/`,
      and venue `see [x](https://b.example/)`.
- [x] Given
      `- [T](https://a.example/) — tier-2 — see [x](https://b.example/) — p. 4`,
      then one entry is returned with title `T`, URL `https://a.example/`,
      base `tier-2`, and venue `see [x](https://b.example/) — p. 4`; given
      the same line with `tier-4`, then the entry differs only in carrying
      `tier-4` as written in place of a parsed tier.
- [x] Given a document with CRLF line endings holding a Sources section of
      two entries, a block line, and a line of prose, then its entries,
      unread lines, section state, and line span equal those of the same
      document with LF endings, and the reported prose line holds no
      carriage return; given a heading `## Sources ` with a trailing
      space, then the section is reported absent.
- [x] Given a document of ten lines whose `## Sources` heading is line 4
      and whose next `## ` heading is line 8, then the span runs from line 4
      up to, not including, line 8; given the Sources section runs to the
      end of the document, then the span's end is line 11, whether or not
      the document ends in a final newline; given a section holding only
      `None found.`, then a span is reported for it; given no Sources
      section, then no span is reported.
- [x] Given the ten-line document whose span runs from line 4 to line 8,
      when the span cuts the document around the section, then the text
      before is lines 1 to 3 and the text after is lines 8 to 10, each as
      written; given the same document with CRLF line endings, then both
      keep every line's `\r\n` ending.
- [x] Given a line of prose in a Sources section ending `\r\r\n`, then the
      reported unread line ends in exactly one carriage return.
- [x] Given a `## Sources` heading with nothing under it, then the section
      is reported undeclared empty, with no entries and no unread lines.
- [x] Given a Sources section holding `None found.` and a line of prose,
      then the section is reported declared empty and the prose is the one
      unread line; given a section holding only ` None found.`, with a
      leading space, then that line is unread and the section is reported
      undeclared empty.
- [x] Given an entry, a blank line, a line of two spaces, then
      `  - doi: 10.1/x`, then the entry carries the `doi` pair and no unread
      line is reported.

## Open Questions

- None.

## Dependencies

- Blocked by: nothing.
- Blocks: PP-1000, Sources rendering in the visualiser,
  which renders what this parser returns.
- Informs, does not block: PP-994, whose member API shape takes the entry
  shape as an input. The entry shape in Requirements is settled for that
  purpose.
- Upstream definitions: the citing-once skill (PP-892) for tier text, and
  the finding-outputter skill for the entry and the metadata block, which
  PP-936 added. A
  change to either must change these parsers and the Python eval parser by
  hand; nothing enforces it. The Python parser is looser, so it is no
  oracle for what these parsers reject: it accepts any `; `-separated
  suffix parts in any order (`tier-3 (unknown)`,
  `tier-3 (withdrawn; retracted)`, `tier-3 (also tier-9)`, `tier-3 ()`)
  and an empty block-line value, an empty title or URL, and a key that
  starts with a digit or an underscore. The two also differ on purpose in
  five places: a document with CRLF line endings is read here and yields
  no section there, a rejected tier keeps its entry here and its line
  matches no entry there,
  unread lines are reported here and fail there, a block line separated
  from its entry is unread here and attaches there, and an entry ending in
  ` — ` has no venue here and is no entry there. Those cases apart, the
  Python parser is expected to accept every tier text and line these
  criteria accept; no criterion depends on that. Where the two disagree, this item's rules win for the Rust
  parsers. Porting the Python test cases is not part of this task.
- Wire shape: PP-1000 has not settled how sources reach the frontend.
  These parsers return no serialisable types; the visualiser server maps
  the result. They do return the section's line span, which PP-1000's
  server uses to render the structured Sources where the literal section
  sat in the body it serves: it passes that body to the parser and cuts
  it around the section through the span, so no second reading of the
  section boundary or of lines is written.
- Shared file: the derived set response (PP-1002) also changes the
  `research` crate's public-API snapshot; whichever lands second
  regenerates it.
- Unread lines: PP-1000 shows them in a collapsed notice, so the
  report has a consumer; it needs each line as written, in order.
- Related, still draft: PP-924 adds metadata keys. The Sources parser needs
  no change provided its keys match `[a-z][a-z0-9_]*` and its values stay
  on one line, as the finding-outputter skill requires today. PP-924 does
  not yet record this condition.
- Related, still draft: PP-891 and PP-897 change which tier a source is
  given, not the grammar.

## Assumptions

- Three rules were the drafting agent's calls, confirmed by the author on 2026-11-23:
  blank lines are ignored, a link with no tier segment is an unread line,
  and a block line separated from its entry is unread.
- Both parsers live in the `research` crate's `topic` module, beside
  `Outline`, and reuse `Tier` from `sources::record`. The visualiser
  server does not depend on `research` today; the dependency lint permits
  that edge, and the derived set response (PP-1002) adds it.
- The Python eval parser stays as it is: eval tooling does not call Rust.

## Technical Notes

**Size**: M — two pure parsers, the section and the tier text, beside an
existing type, with examples already written in the skills and a reference
implementation of both to compare against.

- Module and types, in `research::topic::sources_section`:
  - `SourcesSection::parse(body)` returns a `SourcesSection`, an enum of
    `Absent`, `DeclaredEmpty { span, unread }`,
    `UndeclaredEmpty { span, unread }`, and
    `Populated { span, entries, unread }`, so a span exists only with a
    section and entries only with a populated one.
  - `CitedSource` is an entry: title, URL, optional venue, block lines,
    and a `TierReading`, either `Parsed(TierText)` or `Rejected(String)`.
  - `UnreadLine` holds a line number and the line as written.
  - `LineSpan` borrows the body it was read from and holds `start` and an
    exclusive `end`; `LineSpan::split()` returns that body's text before
    and after the section. `SourcesSection` borrows the body through it.
  - `tier_text::TierText::parse(text)` is the tier-text parser; its base
    and `also` tiers are `sources::record::Tier`.
  - A private `lines` module holds the line rule, shared by the parser
    and `LineSpan`: split with `split_inclusive('\n')`, strip the `\n`,
    then at most one `\r`. `str::lines()` would strip a second `\r` from
    a line ending `\r\r\n`, and `split('\n')` yields an empty last line.
  - Parsers are inherent `parse` methods, as elsewhere in the crate, not
    `FromStr`.
- `sources::tier` already holds the OpenAlex and arXiv classifiers, and
  `research::sources` is about fetching works, hence the `topic` home.
- Integration tests go in `cli/research/tests/sources_section.rs` and
  `cli/research/tests/tier_text.rs`, as table loops, one file per module.
- `enum Tier { One, Two, Three }` with `Display` is in
  `cli/research/src/sources/record.rs:10-24`; `Record` carries separate
  `retracted` and `withdrawn` booleans (`record.rs:56-58`).
- The reference implementation is in `tasks/eval/documents/sources.py`:
  `TierText.parse` at lines 17-49, the entry and metadata-block patterns at
  lines 7-11, and `sources_section` and `parse_sources` at lines 68-100. Its
  tests are in `tests/unit/tasks/test_citing_once_rule.py`.
- The entry and the metadata block are defined in
  `skills/research/outputters/finding-outputter/SKILL.md:80-154`.
- The grammar is in `skills/research/outputters/citing-once/SKILL.md:25-30`
  and `:64-80`, with a worked example at `:158-181`.
- `research` may import only std, `kernel::Error`, `network`, and itself
  (`cli/pup.ron:99-114`), which a pure parser satisfies.
- Exporting the parser changes the public-API snapshot at
  `cli/research/tests/fixtures/public-api.txt`, which PP-1002 also
  changes; every derive on a new public type adds lines to it.

## Drafting Notes

- Decomposed from PP-868 on 2026-11-23 after its stress test agreed the
  split.
- The rejection and round-trip criteria were added during decomposition;
  PP-868 required only that the rule's examples pass.
- Widened on 2026-11-23, at the author's direction, from tier text to the
  whole Sources section, so one crate owns the Sources grammar and the set
  page builds none of it. The title and size changed with it, and the file was
  renamed on promotion.
- The tier-text parser checks shape only and the Sources parser is lenient
  on the section, decided on
  2026-11-23: rule-breaking text of the right shape is accepted, so
  `tier-1 (retracted)` reads as a retracted `tier-1` source with no warning.
  Strict shape is what lets round-trip hold for every accepted text.
- Returning a rejected tier as written, not failing the entry, was agreed
  with the author on 2026-11-23; the Python reference fails instead.
- A second review on 2026-11-23 added the line rules. Of the rules it took
  from the Python reference, one still holds: the section closes at the
  next `## ` heading. The other two were superseded by the third review.
- A third review on 2026-11-23 added the section state, the exact-match
  rule, and the adjacency rule for block lines. It replaced two rules of
  the second review: `None found.` now marks the section declared empty,
  where it had been ignored, and a block line separated from its entry is
  now unread, where it had attached to the most recent entry.
- A fourth review on 2026-11-23 restored `(url)` in the entry shape, where
  a path rewrite had left `(drafts/url)`; named the parsed tier text as
  what an entry carries; placed the export test inside the crate; and
  added criteria for an empty section, `None found.` beside prose, and
  blank lines before a block line. The author then confirmed the token
  rules: what a title, a URL, a key, and a value may hold, and that one
  trailing carriage return is dropped and nothing else trimmed. A URL
  holding a `)` therefore makes its line unread, a limit the Python
  reference shares. The line span was added the same day, at the author's
  direction, so that PP-1000 can hide the literal section.
- A re-review on 2026-11-23 settled the title rule where a venue holds a
  markdown link (the line is an entry, as the Python pattern reads it),
  stated the value rule as "at least one", numbered the span from 1 with
  an exclusive end, and said what "as written" means for a CRLF line.
- A review on 2026-11-23 enumerated the rule's examples in the criteria,
  narrowed the Summary to Rust consumers, and replaced "no other Rust code
  parses tier text", which was already true, with the export criterion.
- Decided with the author on 2026-11-24, after codebase research
  (`meta/research/codebase/2026-11-24-PP-995-sources-parser-in-the-research-crate.md`):
  a line is the text between `\n` characters, losing at most one trailing
  `\r`; the line span counts lines of the text given and removes the
  section itself; and the parsers live in `research::topic::sources_section`,
  with the section state modelled as an enum.
- Decided with the author on 2026-11-24, after the first review of PR #262:
  a level-one heading closes the section as a level-two heading does, as
  it does in Markdown.
- Decided with the author on 2026-11-24, after the first review of PR #262:
  the line span cuts the text around the section with `split` alone and
  no longer removes it. PP-1000, the only consumer, renders the structured
  Sources in place, and no other story needs the section gone.
- Closed on 2026-12-17. Its plan's validation (2026-11-24, pass) mapped
  every acceptance criterion to a named test. The later decision to drop
  `remove_from` changed no criterion.
- Decided with the author on 2026-12-29, after the second review of
  PR #262: tier text decides where a title ends. The last `](` whose tier
  text parses ends it, and the first `](` that reads as an entry ends it
  when none does. The earlier rule, the last `](` that reads as an entry,
  took a link in the venue for the entry's own.
- Decided with the author on 2026-12-29, after the second review of
  PR #262: the section has four states, not three. A section with neither an
  entry nor `None found.` is undeclared empty, where it had been present,
  and a section with entries is populated, so each state's name says whether
  there are sources to show.
- Decided with the author on 2026-12-29, after the second review of
  PR #262: the line span borrows the body it was read from, and `split`
  takes no body. A span given another body had returned a wrong cut with no
  error.

## References

- Parent: PP-868
- Related: PP-892 (defines the citing-once rule and the `also` suffix),
  PP-864 (introduced tier text), PP-1000 (the consumer), PP-1002
  (shares the public-API snapshot), PP-994 (its member API shape takes
  this parser's entry shape as an input), PP-924, PP-891, PP-897
- Python reference: `tasks/eval/documents/sources.py`
- `skills/research/outputters/citing-once/SKILL.md`
- `skills/research/outputters/finding-outputter/SKILL.md`
