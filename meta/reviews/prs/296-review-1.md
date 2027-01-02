---
type: "pr-review"
id: "296-review-1"
title: "[PP-1002] Serve a topic-research set's topic page as a set page document"
date: "2026-12-15T09:04:44+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:296"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "correctness", "code-quality", "test-coverage", "compatibility", "standards", "documentation", "usability"]
review_number: 1
pr_number: 296
tags: []
last_updated: "2026-12-15T09:04:44+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #296 - [PP-1002] Serve a topic-research set's topic page as a set page document

**Verdict:** COMMENT

This is a carefully built, well-guarded change. The research domain composes
the facts in `TopicReading::of`. `research-views` words them as a
corpus-owned set page document. The server stays a generic shell, fenced off
from every research crate by the lint, pup and a fence test. The rules were
traced through their edge cases and hold, and the tests are behavioural and
table-driven. The serious gaps are at the edges of the breaking exact-name
rule rather than in its core:

- `synthesise` silently drops a misnamed finding, and the CHANGELOG points
  users at that path.
- The topic page cannot see a case-variant brief or outline.

There is also some repeated rule and wording code that will drift.

### Cross-Cutting Themes

- **The exact-name rule's reach beyond `conduct`** (flagged by: usability,
  documentation, compatibility, correctness). Only `conduct` names a
  misnamed entry and its fix.
  - `synthesise` cites around a misnamed entry and re-stamps the counts
    without it.
  - `counts`, the freshness gate and `finalise` report a lower count with no
    reason.
  - The topic page shows a case-variant `Outline.md` as absent.
  - The skill's `outline.md` precondition behaves differently on Linux and
    macOS.
  - There is no Migrations entry, and the CHANGELOG's only remedy for stale
    counts is the one that loses data.
- **One fact stored three ways in `IndexEntry`** (flagged by: architecture,
  code-quality, test-coverage). The three fields are `frontmatter`,
  `frontmatter_state: String` and `parsed_frontmatter: Option<…>`. The
  snapshot rebuilds the state by comparing strings, and the test helpers
  already build the impossible "parsed but `None`" combination.
- **Rules and wording written in more than one place** (flagged by:
  code-quality, architecture, usability).
  - The unread-document cause and fix wording is in both `plan_wording.rs`
    and `wording.rs`, and the two tables already use different terms ("not
    read" and "not recognised").
  - The table of where each kind lives is in both `home_of` and
    `expected_directory`.
  - Level-note path parsing is written three times.
  - `ExtensionRemedy` and `DocumentRemedy` encode the same rename-or-merge
    decision.
  - The topic-set orchestration is repeated in two adapters.
  - The page joins facts by path, re-deriving what the reading could carry.
- **The `SetPresenter` port's contract is implicit** (flagged by:
  code-quality, usability, documentation, architecture). Presenters are
  paired by pointer identity, and an equal copy silently serves no view.
  Three of the four methods have no rustdoc. `MemberRecord.title` carries a
  server-derived title that no presenter reads.
- **The guards are slightly wider than the boundaries they guard** (flagged
  by: architecture, code-quality, test-coverage, standards).
  - The fence names `research` and `design` by hand, and does so in two ways
    that disagree.
  - It ignores `[build-dependencies]` and target-specific dependency
    tables.
  - The `views` assembly lint accepts any adapter.
  - `unicode_text_reads_no_world` does not deny `std::env`.
  - The no-rules tripwire scans only the top level of `src/`.
- **The comment policy** (flagged by: standards, code-quality). Comments
  that restate their code were knowingly left in, against CLAUDE.md's
  non-negotiable rule. The validation lists them, and so do these reviews.

### Tradeoff Analysis

- **Consistency vs helpfulness of 404 bodies.** Standards wants the new
  `"topic-research has no view foo"` cut back to a bare identifier, to match
  every other `NotFound`. Usability wants the reverse: every 404 should be a
  sentence, because `{"error": "month"}` cannot tell "not a set type" from
  "no such set". The two are inconsistent today within one endpoint. Pick
  one rule for `ApiError::NotFound` and apply it everywhere. The sentence
  form serves PP-1001's author better.
- **Whole-document pinning vs focused tests.** The spec example compared
  whole against the wire is a strength: the contract cannot drift. But the
  same criterion-one page is pinned whole in three places (research-views,
  server and frontend fixture), so one wording change means three
  hand-edits. Keep the spec comparison and one end-to-end page. Narrow the
  server tests to wiring.

### Strengths

- ✅ There is a clean functional core and an imperative shell.
  - `SetPresenter` only names the bodies it needs and maps a snapshot plus
    bodies to a document.
  - The server owns all the I/O, the locks and degrading to `Unreadable`.
  - `bodies_of` will not read a path that is not a member of the set.
- ✅ `TopicReading::of` composes small single-purpose rules, each with
  intent-revealing names: `Recognitions`, `RoundDocuments`, `FocusAreas`,
  `PairStates`, `Staleness` and `OutlinePresence`. Domain enums are matched
  exhaustively, with no wildcards.
- ✅ Dependency direction is enforced three ways: the crate-dependency lint,
  pup and the fence. The `views` assembly mirrors the declarations-assembly
  precedent. All three new crates complete every step of the library-crate
  checklist.
- ✅ `corpus` stays serde-free. `set_page_wire.rs` is an explicit edge
  translation. It matches `types.ts` key for key, the TS enums are open, and
  the spec example is compared whole in a test.
- ✅ The new rules hold up under the edge cases the reviewers traced:
  - the misnamed-extension rule judges against directory listings, not path
    probes, so it is correct on case-insensitive volumes;
  - a level note is orphaned only against recognised findings;
  - outline line numbers count the whole file and handle `\r\n`;
  - the documents gate sits after freshness and before conducted;
  - the conduct stops fire before any ledger write or spawn, on both
    starting and continued runs.
- ✅ The tests are behavioural and table-driven.
  - `stored-values.tsv` and `question-comparisons.tsv` assert their row
    counts.
  - One question table drives both the planner and the page.
  - The route tests use a `DigestPresenter` to cover reading a body after
    the snapshot, non-UTF-8 bodies, non-members being withheld,
    percent-encoded set ids and every 400/404 branch.
- ✅ The new CLI stops name each entry by absolute path, with its exact
  remedy (rename against remove-or-merge). The `consultable` documents gate
  returns structured `code`, `message` and `recovery` fields, so the skill
  can relay it verbatim.
- ✅ Both ADRs state their negative consequences honestly, including the
  known divergences. No production comment cites an ADR, a decision number
  or a plan phase.
- ✅ `unicode-text` removes the duplicated ICU logic. The public-API
  snapshot diffs are additions only, and there are no new external
  dependencies.
- ✅ The `last-sync.json` change is deliberate. It records PP-1002's push to
  Linear.

### General Findings

- 🟡 **Documentation**: PP-1000 (status `ready`) still plans to add the
  visualiser server's dependency on `research`
  (`meta/work/PP-1000-*.md:278`, `:338`). ADR-0081's fence now forbids that
  dependency, with no exemption. Restate PP-1000: Sources should reach the
  page through the research presenter and the set page document, which
  probably needs a deliberate widening of `corpus::set::page`.
- 🔵 **Standards / Code Quality**: Comments that restate their code remain,
  against CLAUDE.md's non-negotiable comment policy:
  - in the visualiser server: `set_snapshot.rs:11-12`, `set_views.rs:36-37`,
    `set_presenters.rs:21-23`, `api/sets.rs` (`FoundSet`) and
    `tests/common/mod.rs:42-43,57`;
  - in `research`: `tree.rs:47-48`, `brief.rs:11-13`,
    `layout/entry.rs:68-69` and `outline.rs:37-38,100-101`;
  - elsewhere: `plan_wording.rs:162-163` and `test_import_rule.py:2629-2631`.

  Run `/clean-comments` over the PR before merging.
- 🔵 **Usability**: The breaking exact-name rule has no proactive aid. Users
  meet it verb by verb. Tell them to run `conduct` on each existing set
  first, because only `conduct` lists every misnamed entry with its fix.
- 🔵 **Standards**: ADR-0081 and ADR-0082 omit `decision_makers`, which
  ADR-0077 to ADR-0080 all record.
- 🔵 **Code Quality**: `research-adapters` still reads frontmatter through
  its own `string`, `scalar_text`, `string_list` and `stamped_depth`
  helpers, alongside `Fields::read`. The `depth` divergence is only the
  first instance of this. Track a follow-up to route the planner through
  `Member::of`.
- 🔵 **Code Quality**: `member::Fields` is a union of every kind's fields,
  hence the `and_then(|f| f.question.as_deref())` chains. Consider
  kind-specific accessors.
- 🔵 **Architecture**: Any widening of the page vocabulary now changes
  `corpus`, `set_page_wire.rs` and `types.ts` together. If renderer palette
  names keep growing, consider a separate `set-page` platform crate.
- 🔵 **Compatibility**: `consultable`'s gate order changed. A set failing
  both `documents` and `conducted` now reports `documents`. Every in-repo
  consumer is updated, and the command is unreleased.
- 🔵 **Test Coverage**: The freshness check still reads `manifest.md` and
  `synthesis.md` by path, so macOS and Linux CI can disagree about
  `Synthesis.md`, and no test pins either outcome.
- 🔵 **Correctness**: Consider a case-sensitive volume holding both
  `outline.md` with `kind: brief` and `outline.MD` with `kind: outline`.
  The first remedy reported ("merge into outline.md") is not the real fix,
  so this state needs two fix-and-rerun cycles.

### Additional Findings

- 🔵 `cli/research/src/topic/plan.rs:149` — stops are reported one kind at a
  time, which forces fix-rerun-fix loops (usability)
- 🔵 `cli/research-views/tests/presents_without_rules.rs:56` — the
  no-layout-text tripwire scans only top-level `src` files (test-coverage)
- 🔵 `cli/visualiser/server/tests/api_topic_page.rs:209` — the topic page is
  pinned as a whole document in three places (test-coverage)
- 🔵 `cli/visualiser/server/src/api/sets.rs:114` — the 404 for a type that is
  not a set type names the setId (usability; see Tradeoff Analysis)
- 🔵 `cli/visualiser/server/src/api/set_views.rs:28` — this 404 body is a
  sentence where every other is a bare identifier (standards; see Tradeoff
  Analysis)
- 🔵 `cli/visualiser/server/src/api/set_views.rs:30` — checklist line ranges
  are not tied to the body version they were computed from (correctness)
- 🔵 `cli/research/src/topic/round_documents.rs:245` — the taken-name check
  ignores directories, unlike the extension check (correctness)
- 🔵 `cli/research-views/src/topic_presenter.rs:55` — topic-set
  orchestration is duplicated across adapters, and the outline-body rule
  lives in the adapter (architecture)
- 🔵 `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs:32`
  — the fence hardcodes `research` and `design` rather than deriving the
  set-owning contexts (architecture)
- 🔵 `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs:266`
  — the fence defines a set-owning crate twice, in two ways that disagree
  (code-quality)
- 🔵 `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs:273`
  — the manifest fence ignores build- and target-specific dependency tables
  (test-coverage)
- 🔵 `tasks/lint/crate_dependencies.py:459` — the views assembly may depend
  on any adapter, and `_assembly_rules` uses an implicit `else`
  (architecture, code-quality)
- 🔵 `cli/pup.ron:378` — `unicode_text_reads_no_world` does not deny
  `std::env` (standards)
- 🔵 `cli/research-cli/tests/topic_outstanding.rs:3825` — the continued-run
  stop does not check the set tree or the misnamed-extension stop
  (test-coverage)
- 🔵 `cli/research-adapters/src/topic.rs:196` — there is no test for an
  outline or brief whose read fails (test-coverage)
- 🔵 `skills/research/research-topic/evals/scenarios/g5-documents-gate.json:15`
  — G5 covers only an unread outline (test-coverage)
- 🔵 `cli/visualiser/server/src/test_support.rs:31` — the fixtures build a
  parsed entry with no parsed frontmatter (test-coverage; see the
  `set_snapshot.rs` comment)
- 🔵 `cli/visualiser/frontend/src/api/testing/server-contract.test.ts:384` —
  the contract pins keys but not the served enum values (test-coverage)
- 🔵 `cli/research-cli/tests/topic_consultable.rs:488` — the freshness
  mismatch hides why a visible finding is no longer counted (usability)
- 🔵 `cli/research-cli/src/plan_wording.rs:211` — the unread-brief warning
  has no stable code, and the skill matches its prose (usability)
- 🔵 `cli/research-cli/src/plan_wording.rs:235` — the multi-entry
  misnamed-extension line is hard to scan (usability)
- 🔵 `cli/research-cli/src/plan_wording.rs:268` — a case-only rename may not
  reach VCS on a case-insensitive filesystem (compatibility)
- 🔵 `skills/research/research-topic/SKILL.md:953` — the documents-gate
  refusal can lead straight into a second refusal (usability)
- 🔵 `cli/research-views/src/wording.rs:249` — the page words a
  misnamed-extension member less precisely than the CLI (usability)
- 🔵 `cli/research-views/src/wording.rs:210` — `expected_directory`
  re-encodes `home_of` (code-quality)
- 🔵 `cli/research-views/src/wording.rs:50` — a public constant exists only
  as a test-scan exemption (code-quality)
- 🔵 `cli/research-views/src/unicode_tables.rs:4` — the `UnicodeTables`
  adapter is identical in two crates (code-quality)
- 🔵 `cli/research-adapters/src/unicode_text.rs:1` — the module name differs
  from its twin's and shadows the `unicode_text` crate (standards)
- 🔵 `cli/research/src/topic/lifecycle.rs:54` — `ManifestStanding` has no
  `trusted()` accessor, so the same match is written about six times
  (code-quality)
- 🔵 `cli/research/src/topic/reading.rs:236` — `round_readings` nests five
  closures in one 50-line expression (code-quality)
- 🔵 `cli/research/src/topic/reading.rs:360` — level-note path parsing is
  written in three places (code-quality)
- 🔵 `cli/research/src/topic/layout/entry.rs:77` — `ExtensionRemedy` and
  `DocumentRemedy` encode the same decision (code-quality)
- 🔵 `cli/research/src/topic/coverage.rs:15` — `Coverage::read` and
  `StoredCount::read` repeat the "describe it" fallback (code-quality)
- 🔵 `cli/research/src/topic/tree.rs:47` — doc comments that restate their
  code (code-quality; see General Findings)
- 🔵 `cli/views/tests/presenters.rs:19` — view names are called "dispatch
  tokens", a term the repo reserves for launcher sub-binaries (standards)
- 🔵 `cli/visualiser/frontend/src/api/types.ts:331` — the set page types are
  prefixed inconsistently (standards)
- 🔵 `CHANGELOG.md:769` — this line runs past 80 columns (standards)
- 🔵 `cli/corpus/src/doc_type/catalogue.rs:642` — a test name overflows 80
  columns (standards)
- 🔵 `cli/visualiser/server/src/api/set_page_wire.rs:146` — the page unions
  are externally tagged, unlike the API's kind- and type-tagged unions
  (standards)
- 🔵 `meta/decisions/ADR-0081-…md:108` — the ADR omits the "at most one view
  per set type" constraint (documentation)
- 🔵 `meta/decisions/ADR-0082-…md:148` — the neutral bullet on the synthesis
  reads as contradicting the Decision (documentation)
- 🔵 `meta/decisions/ADR-0082-…md:86` — the six unrecognised reasons are
  listed but never defined (documentation)
- 🔵 `meta/work/PP-1002-…md:595` — a work item marked done still records the
  wording approval as owed (documentation)
- 🔵 `meta/specs/2026-11-24-set-member-api.md:248` — the spec never states
  the element type of `notes` (documentation)
- 🔵 `.accelerator/state/integrations/linear/last-sync.json:1` — the
  one-line format will conflict with any other baseline update
  (compatibility)

---
*Review generated by /review-pr*

## Inline Comments

### `skills/research/research-topic/SKILL.md:762-763` — synthesise silently drops a misnamed finding and re-stamps the counts without it
**Severity**: major | **Confidence**: high | **Lens**: usability (corroborated by documentation)

🟡 **Usability**

`synthesise` now tells the model to "Cite only findings named with a
lower-case `.md` extension". The CHANGELOG adds that `synthesise` "re-stamps
the counts without it".

Consider a user who runs `synthesise` over a set holding
`findings/07-a-web.MD`. They get a dossier that leaves that finding out, and
a manifest whose counts now agree with what is on disk. No step says a file
was ignored or how to fix it. Only `conduct` raises
`E_TOPIC_RESEARCH_MISNAMED_EXTENSION`.

**Impact**: Research the user can see on disk quietly disappears from the
synthesis. Because the counts are re-stamped, the freshness gate then
passes, and nothing ever reveals the loss.

**Suggestion**: Give `synthesise` the same treatment as `conduct`. Have the
skill (or `counts`) surface any misnamed entries before writing. It could
refuse with the same `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` line, or at least
relay a warning naming each entry and its rename.

---

### `CHANGELOG.md:397-417` — Breaking entry: no definition of "recognised", no remedy, no migration, and the brief's consequence is understated
**Severity**: major | **Confidence**: high | **Lens**: documentation, compatibility

🟡 **Documentation**

The entry says the brief and outline are read only "when each is
recognised", but it never says what that means: a hand-written
`brief.md`/`outline.md` must carry `kind: brief`/`kind: outline`. Its only
advice for stale counts is that `synthesise` "re-stamps the counts without
it". Following that advice drops the `.MD` finding instead of renaming it.
The other Breaking entries in this section each end with a direct remedy.

🔵 **Compatibility**

- There is no `### Migrations` entry, unlike the other breaks in this
  release (0011, 0012 and the `work list` check), and no way to find
  affected sets.
- "`conduct` warns" understates what happens to an unrecognised brief.
  `conduct` ignores its `source_profiles` and researches only `web`, and
  every scholarly pair is reported as skipped.

**Suggestion**: Add one remedy line, for example: "To fix an existing set,
rename any `.MD` finding, level note or report to `.md`, rename
`Outline.md`/`Brief.md` to lower case and give each its
`kind: outline`/`kind: brief`; run `conduct` first, as it lists every
misnamed entry, then re-run `synthesise`." Reword the brief bullet to say
"warns and researches only `web` until the brief is fixed". Add a
Migrations entry with a `find` one-liner that locates affected sets.

---

### `cli/visualiser/server/src/set_snapshot.rs:32-40` — IndexEntry carries three overlapping frontmatter forms; the snapshot works out the state by comparing strings
**Severity**: major | **Confidence**: high | **Lens**: code-quality, architecture, test-coverage

🟡 **Code Quality / Architecture**

`IndexEntry` now holds three fields for one fact: `frontmatter`
(`serde_json::Value`), `frontmatter_state` (`String`) and
`parsed_frontmatter` (`Option<Arc<Mapping>>`). Only a doc comment states the
invariant that ties them together. `frontmatter_of` rebuilds
`FrontmatterState` by testing the `Option` and comparing
`entry.frontmatter_state == ServedState::Malformed.as_str()`. An entry whose
state is `"parsed"` but whose `parsed_frontmatter` is `None` silently
becomes `Absent`.

🔵 **Test Coverage**

`test_support.rs` builds exactly that impossible combination
(`frontmatter_state: "parsed"`, `parsed_frontmatter: None`). Snapshot tests
built on those helpers therefore exercise a state that production never
sees.

**Impact**: The boundary every set presenter reads through depends on a
stringly-typed field staying in step with an optional one. A future indexer
change can silently change what presenters see.

**Suggestion**: Keep a single typed field on `IndexEntry`, for example the
server's `FrontmatterState` wrapping `ParsedFrontmatter`, which already
carries both the mapping and the JSON. Derive the served string and JSON
from it, so `frontmatter_of` becomes a plain `match`.

---

### `cli/research-views/src/wording.rs:269-303` — Unread-document cause and remedy wording duplicated between research-views and research-cli
**Severity**: major | **Confidence**: high | **Lens**: code-quality, usability

🟡 **Code Quality**

`cause` and `fix` here repeat, arm for arm, `unread_cause` and `unread_fix`
in `cli/research-cli/src/plan_wording.rs`. They match the same
`UnrecognisedReason` and `DocumentRemedy` variants and use the same strings:
"fix its frontmatter", "add 'kind: …' to its frontmatter", "rename it to …"
and "remove it or merge it into …". The exhaustive matches catch a new
variant, but not changed text.

🔵 **Usability**

The two tables have already drifted. The CLI and gate say "brief.md was not
read: it names no kind", while the page says "brief.md is not recognised
(names no kind; …)". A user moving between the visualiser and the skill
sees two vocabularies for one problem.

**Suggestion**: Let the research context own one wording for cause and
remedy, for example `UnrecognisedReason::cause(document)` and
`DocumentRemedy::instruction(document)` as plain phrases. Each adapter then
adds only its own framing, and one term ("not read") is used throughout.

---

### `cli/research-views/src/topic_presenter.rs:55-65` — The page never sees a case-variant brief or outline, so it reports the document as missing
**Severity**: major | **Confidence**: high | **Lens**: correctness

🟡 **Correctness**

The page builds `Recognitions` only from the set's indexed members. The
corpus `SetMatcher` matches the `brief.md`/`outline.md` slots with a
case-sensitive stem; only the extension is matched in any case. So
`Outline.md` or `Brief.md` is never a member, and the recognition paths that
handle them are never reached from the served page. The CLI, by contrast,
lists the directory and stops with `E_TOPIC_RESEARCH_OUTLINE_NOT_READ …
rename it to outline.md`.

ADR-0082 accepts this divergence. Even so, the page's message actively
misleads:

- It shows "No outline.md", and "No brief.md" with only `web` listed.
- On macOS, a user who follows it and creates `outline.md` actually opens
  the existing `Outline.md`.

**Suggestion**: Let the snapshot carry case-variant root entries that the
reading needs, for example through declaration slots matching the brief and
outline stems in any case. Alternatively, have the reading say "unknown"
rather than "missing" when no brief or outline is indexed. Add a server test
with `Outline.md` to pin the behaviour.

---

### `cli/research/src/topic/round_documents.rs:196-223` — BriefStanding and OutlineStanding repeat UnreadDocument's fields, so they are pulled apart and then put back together
**Severity**: major | **Confidence**: medium | **Lens**: code-quality

🟡 **Code Quality**

`BriefStanding::Unrecognised` and `OutlineStanding::Unrecognised` each
repeat the `{ path, reason, remedy }` fields of `UnreadDocument`.
`RoundDocuments::of` takes an `UnreadDocument` apart into those variants
twice. `unread()` then spends 28 lines matching both standings to rebuild
`UnreadDocument`s, cloning each field again.

**Impact**: Adding a field to an unread document means editing the struct,
both variants, both construction blocks, `unread()`, and every page and CLI
match that destructures the variants.

**Suggestion**: Make the variants carry the struct, as
`Unrecognised(UnreadDocument)`. `unread()` then collapses to two
`filter_map`s, and `of` can share one `standing_of(document)` helper.

---

### `cli/research-views/src/topic_page.rs:430-471` — The page still works out member facts by joining reading lists by path
**Severity**: minor | **Confidence**: high | **Lens**: architecture, code-quality

🔵 **Architecture**

The PR's own boundary is that `topic_page` words facts but never works one
out. `member_marks` and `member` still derive facts here:

- They decide the root is the manifest
  (`member.path == reading.manifest.path`), because `MemberReading.kind`
  has no manifest kind.
- They parse the raw `status: Option<String>` through `SetStatus::named`.
- They hide statuses when the manifest is untrusted.
- They find reports by matching paths against `reading.reports`.

The `presents_without_rules` tripwire cannot catch rules like these.

🔵 **Code Quality**

`member_marks`, `member` and `title_of` each search a different list of the
reading (`unrecognised_members`, `reports`, `synthesis`, `members`) by
`path`. A missing join only produces a missing mark. `chars().take(10)`
hides a domain rule (show only the date part) behind a magic number.

**Suggestion**: Let `MemberReading` carry what belongs to it: a kind that
covers the manifest, `Option<SetStatus>` already filtered by trust, its
unrecognised reason, its staleness and coverage, and a `day` cut from
`date`. The page then maps each member's own fields, with no lookups by
path.

---

### `tasks/README.md:1468-1475` — "Presenting a set as a view" is buried mid-bullet, yet a test failure message points to it as a section
**Severity**: minor | **Confidence**: high | **Lens**: documentation, usability

🔵 **Documentation / Usability**

The new procedure is a bold run-in paragraph inside the "A role
declaration" bullet, with no heading or anchor. Yet
`views/tests/presenters.rs` tells a failing developer to 'follow
"Presenting a set as a view" in tasks/README.md'. It says the
`<context>-views` crate is "registered as above" without naming its role,
the `tasks/public_api.py` exemption or the pup probe pair.

**Suggestion**: Move it to its own `### Presenting a set as a view`
subsection, as a numbered list:

1. Create the crate with `role = "adapter"` and `context`.
2. Make it a dependency of `views`.
3. Add an entry in `views::presenters()`.
4. Add a `views_assembles_only` permit.
5. Add the public-API exemption.
6. Add the probe pair.

Name `research-views` as the worked example.

---

### `skills/research/research-topic/SKILL.md:143-147` — Linux and macOS users get different conduct outcomes for an Outline.md set
**Severity**: minor | **Confidence**: medium | **Lens**: usability, compatibility

🔵 **Usability / Compatibility**

The skill still checks for "an `outline.md` with at least one focus area"
itself, before `conduct` runs. The result depends on the filesystem:

- **macOS** (case-insensitive APFS): `Outline.md` satisfies the check, and
  the CLI then says "Outline.md was not read: … rename it to outline.md".
- **Linux**: the check fails first, so the skill refuses as if there were
  no outline. It never mentions the `Outline.md` beside it, although the
  CLI detects it on every platform.

**Impact**: A Linux user may write a fresh outline beside the existing one
and never learn why theirs is ignored.

**Suggestion**: Make the precondition case-insensitive: accept any
top-level entry matching `outline.md` in any case. Then let `conduct` judge
it, so the coded line with its rename remedy reaches users on both
platforms.

---

### `cli/corpus/src/set/page.rs:10-18` — The SetPresenter port's contract is implicit: pairing by pointer identity, and three undocumented methods
**Severity**: minor | **Confidence**: medium | **Lens**: code-quality, usability, documentation

🔵 **Code Quality / Usability**

`SetPresenter::declaration` must return "the very `static`" that was
registered, because the catalogue compares addresses with `std::ptr::eq`. A
presenter that returns an equal but separate `SetDeclaration`, through a
`const`, a copy or a test double, is dropped with a `tracing::warn` that
does not say how to fix it. The view then answers 404, with no failure at
compile time or start-up.

🔵 **Documentation**

This port is the extension point ADR-0081 promises every future context.
Only `declaration()` has rustdoc. Several parts of the contract are written
down only elsewhere:

- `name()` must be a path segment (`^[a-z][a-z0-9-]*$`).
- `bodies_needed()` paths are set-relative; a non-member path comes back as
  `None`, which is distinct from `Unreadable`; and bodies are read after
  the snapshot.
- `Replacement`'s invariants: 1-based, inclusive, non-overlapping and
  ordered.

These live only in the views tests, the server's private `bodies_of`, the
spec and `types.ts`.

**Suggestion**: Pair by an identity-safe key that the declarations crate
exports, such as a `DocTypeKey` next to `SET`. Alternatively, make an
uncatalogued presenter a hard error when the server is composed, and make
the warning name the remedy. Add rustdoc to `name`, `bodies_needed`,
`present` and `Bodies::body`, and state the `Replacement` invariants on the
struct.

---

## Per-Lens Results

### Architecture

**Summary**: The architecture is sound and holds together well. The research
domain composes facts in `TopicReading::of`. `research-views` adapts them
into a corpus-owned page document. The server stays a generic imperative
shell that snapshots, reads only the requested bodies and serialises through
its own wire layer. Dependency direction is enforced in three places. Most
of the trade-offs are acknowledged in ADR-0081. The findings are small
leaks at boundaries the PR itself draws:

- the page still works out a few facts;
- the snapshot rebuilds the frontmatter state from a string;
- the fence and the views rule are wider or more hardcoded than the
  boundary they guard;
- the port carries a title no presenter uses.

**Strengths**:
- `SetPresenter` splits the work into a pure functional core and an
  imperative shell. Presenters can be tested with no I/O.
- `TopicReading::of` is a genuine composition root. Both adapters now
  share `Member::of`/`Recognitions::of`.
- The `views` assembly mirrors the declarations-assembly precedent. It has
  its own role, lint, pup rule and tests.
- `corpus` stays serde-free, and `set_page_wire.rs` is an explicit edge
  translation.
- The fence checks both source paths and the manifest, including
  `package =` renames. `unicode-text` removes ICU from `research-adapters`.
- `DocTypeCatalogue` refuses a declaration paired with two set types.

**Comments**:
- `cli/research-views/src/topic_page.rs:444-453` (minor, high): the topic
  page still works out member kind and status instead of wording a fact.
  Merged into the inline comment on lines 430-471.
- `cli/research-views/src/topic_presenter.rs:55-71` (minor, medium):
  topic-set orchestration is duplicated across adapters, and the
  outline-body rule lives in the adapter. Suggests `TopicSet::of(root,
  members)` with `bodies_needed()` and `reading(bodies, unicode)`.
- `cli/visualiser/server/src/set_snapshot.rs:32-39` (minor, high): the
  snapshot rebuilds the frontmatter state from a string and an `Option`
  that can disagree. Merged inline.
- `cli/corpus/src/set/page.rs:37-41` (minor, medium): the port's
  `MemberRecord` carries a server-derived title that no presenter reads.
  Remove it, or make it the deliberate fallback.
- `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs:32-33`
  (minor, medium): the fence hardcodes `research` and `design`. Derive the
  set-owning contexts from cargo metadata, or add a test that fails when
  one is missing.
- `tasks/lint/crate_dependencies.py:459-466` (suggestion, medium): the
  views assembly may depend on any adapter, not only presenting ones. The
  lint and pup encode different rules.

**General Findings**:
- (suggestion) Each new page need now changes three layers in step:
  `corpus::set::page`, `set_page_wire.rs` and `types.ts`. If the vocabulary
  keeps growing, consider a separate `set-page` platform crate.

### Correctness

**Summary**: The research rules behind the topic reading hold up under the
edge cases traced:

- the exact-name and misnamed-extension judgement;
- level-note joining and orphaning;
- outline parsing and its line ranges;
- pair states, manifest trust and staleness;
- the order of the gates;
- the conduct stops firing before any ledger write or spawn.

The main gap is that the visualiser cannot see a brief or outline whose stem
differs only in case. There are two smaller issues: line ranges are not tied
to a body version, and the round documents' taken-name check ignores
directories.

**Strengths**:
- `MisnamedExtension::of` judges against the directory listing, so the
  remedy is correct on case-insensitive filesystems.
- `RoundInputs::stop()` runs before settling, ledger writes or plan
  rendering, on both starting and continued runs.
- The `Consultation` gate order is correct: documents comes after
  freshness and before conducted.
- Recognition runs in two passes, so a level note under an unrecognised
  finding is orphaned.
- `Outline::parse` keeps whole-file line numbers and handles `\r\n`.
- `from_set_declaration` compares by address and refuses a double pairing.

**Comments**:
- `cli/research-views/src/topic_presenter.rs:55-65` (major, high): the page
  never sees a case-variant brief or outline. Posted inline.
- `cli/visualiser/server/src/api/set_views.rs:30-37` (minor, medium):
  checklist line ranges are not tied to the body version they were computed
  from. Include the body's etag, or document that the renderer must refetch
  both documents on any change.
- `cli/research/src/topic/round_documents.rs:245-248` (minor, low):
  `exact_name_taken` ignores directories. On Linux, `Outline.md` next to an
  `outline.md/` directory is told to rename.

**General Findings**:
- (suggestion) When the exact name is itself unrecognised, the first remedy
  reported is not the real fix, so the state needs two fix-and-rerun
  cycles.

### Code Quality

**Summary**: The new research modules use a rich domain vocabulary and match
exhaustively, and no source comment cites an ADR, decision number or plan
phase. The main maintainability cost is duplication across the new crates:

- the unread-document wording;
- the "where each kind lives" table;
- level-note path parsing;
- two remedy enums for one decision.

`IndexEntry`'s three frontmatter forms can disagree. A handful of doc
comments restate their code.

**Strengths**:
- No production comment cites an ADR, work item, D-number or phase.
- `TopicReading::of` composes small single-purpose rules.
- Exhaustive matches, with no wildcards.
- `corpus` carries no serde; `set_page_wire.rs` converts with `From`.
- Error paths are observable: `body_at` logs, and `SetPresenters::of`
  warns.
- `unicode-text` removes the duplicated ICU logic.
- The `source_scan` refactor removes repeated segment filtering.

**Comments**:
- `cli/research-views/src/wording.rs:269-303` (major, high): the
  unread-document wording is duplicated. Posted inline.
- `cli/visualiser/server/src/set_snapshot.rs:32-40` (major, high): three
  overlapping frontmatter forms. Posted inline.
- `cli/research/src/topic/round_documents.rs:196-223` (major, medium):
  `BriefStanding`/`OutlineStanding` repeat `UnreadDocument`'s fields.
  Posted inline.
- `cli/research/src/topic/lifecycle.rs:54-56` (minor, high): add
  `ManifestStanding::trusted()`.
- `cli/research/src/topic/reading.rs:236-286` (minor, high): extract
  `item_reading` and `pair_reading` from `round_readings`.
- `cli/research-views/src/topic_page.rs:430-471` (minor, medium): the page
  joins facts by path, and the date is cut with a magic `10`. Posted
  inline, merged.
- `cli/research/src/topic/reading.rs:360-361` (minor, high): level-note
  path parsing is in three places. Add `LevelNoteEntry::at(path)`.
- `cli/research-views/src/wording.rs:210-220` (minor, medium):
  `expected_directory` re-encodes `home_of`. Expose
  `TopicMemberKind::home()`.
- `cli/research/src/topic/layout/entry.rs:77` (minor, medium):
  `ExtensionRemedy` and `DocumentRemedy` encode the same decision. Extract
  a `RenameRemedy`.
- `cli/research/src/topic/coverage.rs:15-34` (minor, medium): add
  `StoredValue::described()`. `Scalar` is a vague name.
- `cli/research/src/topic/tree.rs:47-48` (minor, high): doc comments that
  restate their code. There are others in `layout/entry.rs`, `brief.rs`,
  `api/sets.rs`, `set_snapshot.rs` and `set_presenters.rs`.
- `cli/corpus/src/set/page.rs:10-14` (minor, medium): presenters are paired
  by pointer address. Posted inline, merged.
- `tasks/lint/crate_dependencies.py:459-465` (minor, medium): the implicit
  `else` for the views assembly, and two composition-root checks that
  differ.
- `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs:266-268`
  (minor, medium): the fence defines a set-owning crate twice, in ways that
  disagree.
- `cli/research-views/src/wording.rs:50-53` (suggestion, medium): a public
  constant exists only as a test-scan exemption.
- `cli/research-views/src/unicode_tables.rs:4-14` (suggestion, low): the
  `UnicodeTables` adapter is identical in two crates.

**General Findings**:
- (minor) `research-adapters` still reads frontmatter through its own
  helpers alongside `Fields::read`.
- (suggestion) `Fields` is a union of every member kind's frontmatter.

### Test Coverage

**Summary**: Coverage is strong. Every new research rule has behavioural
in-file tests that cover its edge cases. The fixtures are table-driven and
guarded against shrinking. The route has tests for 400, 404, non-UTF-8
bodies, reading after the snapshot and non-members. The gaps are narrow:

- the brief variants of the eval;
- some continued-run and error paths;
- the topic page pinned whole three times;
- tripwire blind spots;
- the frontend contract checks keys, not values.

**Strengths**:
- The rules are tested against domain states, covering every
  `UnrecognisedReason` and every remedy.
- `assert_stops_before_the_run_starts` checks the exit code, the coded
  line, that no ledger exists and that the tree is unchanged.
- Case-insensitive filesystems are handled deliberately. Real-filesystem
  tests use only states both platforms can hold, and twin-name states go to
  `StubFs`.
- `DigestPresenter` route tests cover every branch, including
  percent-encoding.
- The shared TSV fixtures assert their row counts. One question table
  drives both the planner and the page.
- The tripwire scanners have their own seeded tests.
- The views assembly tests protect the registration checklist.

**Comments**:
- `cli/visualiser/server/tests/api_topic_page.rs:209` (minor, high): the
  topic page is pinned whole in three places.
- `cli/visualiser/frontend/src/api/testing/server-contract.test.ts:384`
  (minor, medium): enum values are not pinned.
- `cli/research-views/tests/presents_without_rules.rs:56-67` (minor, high):
  the scan is non-recursive. Use `rust_sources_under`.
- `cli/research-cli/tests/topic_outstanding.rs:3825-3843` (minor, medium):
  the continued-run stop does not check the tree or cover the
  misnamed-extension stop.
- `cli/research-adapters/src/topic.rs:196` (minor, medium): no test for a
  failing read of the outline or brief.
- `skills/research/research-topic/evals/scenarios/g5-documents-gate.json:15`
  (minor, medium): only an unread outline is covered, not the brief or
  both.
- `cli/visualiser/server/src/test_support.rs:31` (minor, medium): the
  fixtures build a parsed entry with no parsed frontmatter. Merged into the
  `set_snapshot.rs` inline comment.
- `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs:273`
  (suggestion, low): the manifest fence ignores build- and target-specific
  dependency tables.

**General Findings**:
- (suggestion) Platform-dependent path reads, such as `Synthesis.md`,
  remain unpinned.

### Compatibility

**Summary**: The HTTP contract is additive and tolerant of version skew.
`set.views` is always present, the wire matches `types.ts` key for key, the
enums are open, and the spec and fixture are checked against the types. The
ADR-0082 break is real but small, and the CHANGELOG names it. There is no
migration and no Migrations entry. On Linux, `conduct` refuses an
`Outline.md` set without naming the rename. On macOS, a case-only rename
can be invisible to git. The `last-sync.json` change is deliberate.

**Strengths**:
- The wire and `types.ts` agree on every key and casing, and are tested
  whole and by key set.
- Open enums, `Record<string, unknown>` fallbacks, and spec fallback rules.
- `set.views` is additive, and the frontend ships in the same binary as the
  server.
- The new internal fields are `#[serde(skip)]`, so `/api/docs` is
  unchanged.
- `ViewLink.href` percent-encodes `setId`, and the round trip is tested.
- The public-API diffs are additions only, and there are no new external
  dependencies.
- Recognition reads the directory listing, so it is consistent across
  APFS and Linux.
- The freshness refusal's recovery path reaches the real cause.
- In-repo consumers of `consultable` are all updated.

**Comments**:
- `skills/research/research-topic/SKILL.md:143-146` (minor, medium): Linux
  and macOS get different `conduct` outcomes for `Outline.md`. Merged
  inline.
- `cli/research-cli/src/plan_wording.rs:268-269` (minor, medium): a
  case-only rename may not reach VCS on a case-insensitive filesystem.
  Mention `git mv` in the remedy or the relay.
- `CHANGELOG.md:397-399` (minor, high): no migration and no Migrations
  entry. Merged inline.
- `CHANGELOG.md:408-409` (minor, high): the CHANGELOG omits that an unread
  brief narrows `conduct` to web-only research. Merged inline.
- `.accelerator/state/integrations/linear/last-sync.json:1` (suggestion,
  high): the change is deliberate, but the one-line format conflicts with
  any concurrent baseline update. Resolve by re-running `work sync`, and
  consider pretty-printing the file.

**General Findings**:
- (suggestion) `consultable` gate order changed. A set failing both gates
  now reports `documents`. This is fine while the command is unreleased.

### Standards

**Summary**: The three new crates are registered thoroughly. The route,
handler names, wire keys, error codes and ADR structure follow existing
conventions. Smaller issues:

- names that disagree with each other or with the domain language
  (`unicode_text` and `unicode_tables`, "dispatch token", the TS
  prefixes);
- a pup rule whose name claims more than it enforces;
- a few lines over 80 columns;
- ADR frontmatter drift;
- restating comments knowingly left in.

**Strengths**:
- Every step of the library-crate checklist is complete for all three
  crates.
- The `views-assembly` role is documented, enforced and tested.
- The route nests under the existing resource; `set_view_get` matches
  `set_get`.
- The error codes follow `E_TOPIC_RESEARCH_<NOUN>_<STATE>`.
- The ADRs match ADR-0080's structure.
- No comment cites ADRs, work items, phases or D-numbers.
- The `set_presenters: None` additions follow the existing optional-Config
  pattern.

**Comments**:
- `cli/research-adapters/src/unicode_text.rs:1` (minor, high): rename the
  module to `unicode_tables`, matching `research-views`.
- `cli/views/tests/presenters.rs:19` (minor, medium): rename "dispatch
  token" to `is_path_segment` and `presenter_names_are_path_segments`.
- `cli/visualiser/server/src/api/set_views.rs:28` (minor, medium): this 404
  body is a sentence where every other is a bare identifier. See Tradeoff
  Analysis.
- `cli/visualiser/frontend/src/api/types.ts:331` (minor, medium): the page
  types are prefixed inconsistently. Prefix all of them or none.
- `cli/pup.ron:378-390` (minor, medium): `unicode_text_reads_no_world` does
  not deny `std::env`.
- `CHANGELOG.md:769` (minor, high): a line of about 120 columns. Reflow it.
- `cli/corpus/src/doc_type/catalogue.rs:642` (suggestion, medium): a test
  name of about 87 columns.
- `cli/visualiser/server/src/api/set_page_wire.rs:146-151` (suggestion,
  low): externally tagged unions, unlike the `kind`/`type` discriminators
  elsewhere. Justify the choice in the spec, or switch.

**General Findings**:
- (minor) Comments that restate their code were knowingly left in. List:
  `set_snapshot.rs:11-12`, `set_views.rs:36-37`, `set_presenters.rs:21-23`,
  `tests/common/mod.rs:42-43,57`, `brief.rs:11-12`, `layout/entry.rs:68-69`,
  `outline.rs:37-38,100-101`, `plan_wording.rs:162-163` and
  `test_import_rule.py:2629-2631`.
- (minor) ADR-0081 and ADR-0082 omit `decision_makers`.

### Documentation

**Summary**: Documentation is unusually thorough. The ADRs cover their
context, options and consequences. The spec's "Set views" section matches
the wire key for key and is pinned by a test. The docs-site covers the new
codes and the documents gate. The gaps:

- the CHANGELOG never says what "recognised" means, and its stale-count
  advice can drop a finding;
- PP-1000 still plans a dependency the fence forbids;
- the `SetPresenter` contract is mostly undocumented.

**Strengths**:
- The spec example is compared whole against the wire.
- The `types.ts` doc comments repeat the wire conventions where frontend
  authors will read them.
- Both ADRs state their negative consequences and known divergences.
- `research.md` documents the documents gate fully, including a
  forward-compatibility rule.
- The `views` test failure messages point to the README and say how to fix
  each failure.
- New doc comments mostly explain *why*.

**Comments**:
- `CHANGELOG.md:397-417` (major, high): the breaking entry does not say
  what "recognised" means or how to fix a set. Posted inline, merged.
- `cli/corpus/src/set/page.rs:10-18` (minor, medium): `SetPresenter`
  documents only one of its four methods. Posted inline, merged.
- `meta/decisions/ADR-0081-…md:108-111` (minor, medium): the ADR omits the
  "at most one view per set type" constraint.
- `meta/decisions/ADR-0082-…md:148-150` (minor, medium): the neutral
  synthesis bullet is ambiguous.
- `meta/decisions/ADR-0082-…md:86-93` (minor, medium): the six
  unrecognised reasons are never defined.
- `tasks/README.md:1468-1475` (minor, high): "Presenting a set as a view"
  is buried mid-bullet. Posted inline, merged.
- `meta/work/PP-1002-…md:595-598` (minor, medium): the work item is marked
  done but still records the wording approval as owed.
- `meta/specs/2026-11-24-set-member-api.md:248-256` (suggestion, medium):
  the spec does not state that `notes` is a list of Text.

**General Findings**:
- (major) PP-1000 (status `ready`) still plans the server's dependency on
  `research`, which the fence now forbids.

### Usability

**Summary**: The new stops and the documents gate are mostly actionable.
Each names the file, the cause and a concrete fix, and the CLI stops before
anything is spawned or written. The main gap is the exact-name rule outside
`conduct`: `synthesise` silently drops a misnamed finding, and `counts` and
the freshness gate report a lower count with no reason. Friction:

- the stops arrive one kind at a time;
- the platforms behave differently;
- the skill matches the brief warning by its prose;
- some 404 bodies are unclear.

**Strengths**:
- Every stop names the absolute path and the exact fix, telling
  rename apart from remove-or-merge.
- Both `conduct` stops fire before any ledger, spawn or manifest edit.
- The unread-brief warning states its consequences up front.
- `consultable` returns structured `code`, `message` and `recovery`.
- `views` tests fail on each missed registration step, and an unpaired
  presenter logs a warning.
- `set.views` is always present and carries ready-made `href`s.
- The unknown-view 404 names both the type and the view.

**Comments**:
- `skills/research/research-topic/SKILL.md:762-763` (major, high):
  `synthesise` silently drops a misnamed finding. Posted inline.
- `cli/research-cli/tests/topic_consultable.rs:488-491` (minor, high): the
  freshness mismatch hides why a visible finding is no longer counted.
- `skills/research/research-topic/SKILL.md:143-147` (minor, medium): a
  case-variant outline gets a precise remedy on macOS but a generic refusal
  on Linux. Posted inline, merged.
- `cli/research/src/topic/plan.rs:149-158` (minor, high): stops are
  reported one kind at a time.
- `cli/research-cli/src/plan_wording.rs:211-218` (minor, medium): the
  unread-brief warning has no stable code. Add
  `W_TOPIC_RESEARCH_BRIEF_NOT_READ`.
- `cli/research-cli/src/plan_wording.rs:235-245` (suggestion, medium): the
  multi-entry misnamed-extension line is hard to scan.
- `skills/research/research-topic/SKILL.md:953-957` (minor, medium):
  "fix, then ask again" can lead straight into a `conducted` refusal.
- `cli/research-views/src/wording.rs:249-253` (minor, medium): the page
  words a misnamed-extension member less precisely than the CLI.
- `cli/research-views/src/wording.rs:306-314` (suggestion, medium): "not
  read" against "not recognised". Merged inline with the wording
  duplication comment.
- `cli/visualiser/server/src/api/sets.rs:114-115` (minor, high): the 404
  for a non-set type names the setId. See Tradeoff Analysis.
- `tasks/README.md:1468-1475` (minor, medium): the presenter onboarding
  steps are buried. Posted inline, merged.
- `cli/corpus/src/set/page.rs:11-14` (suggestion, medium): pointer-identity
  pairing silently serves no view. Posted inline, merged.

**General Findings**:
- (minor) The breaking exact-name rule has no proactive migration aid.

---
*Review generated by /accelerator:review-pr*
