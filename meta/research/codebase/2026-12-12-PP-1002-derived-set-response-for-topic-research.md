---
type: "codebase-research"
id: "2026-12-12-PP-1002-derived-set-response-for-topic-research"
title: "Derived Set Response for Topic Research"
date: "2026-12-12T12:05:41+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1002"
parent: "work-item:PP-1002"
relates_to: ["codebase-research:2026-11-24-PP-994-generic-set-model-indexing-and-api", "codebase-research:2026-11-24-PP-995-sources-parser-in-the-research-crate"]
topic: "What the codebase offers, and what it lacks, for serving a derived topic-research set response through the research crate"
tags: ["research", "codebase", "visualiser", "research-crate", "set-model", "topic-research"]
revision: "554419c06df17b54b56998061ddadaace13a2fed"
repository: "accelerator"
last_updated: "2026-12-12T12:05:41+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Derived Set Response for Topic Research

**Date**: 2026-12-12T12:05:41+00:00
**Author**: Toby Clemson
**Git Commit**: 554419c06df17b54b56998061ddadaace13a2fed
**Branch**: working copy (jj change `uwuyrnmyuqks`, not pushed)
**Repository**: accelerator

## Research Question

For the work item `meta/work/PP-1002-derived-set-response-for-topic-research.md`:
what does the codebase already give the derived set response — in the
`research` crate, in the visualiser server's set model, in the set-shape
declarations and in the build tooling — and where do the work item's
assumptions no longer match the code?

## Summary

The endpoint is settled and the base it builds on is in place. The rule
surface the work item assumes is not.

1. **Where the response sits is settled.** PP-994's spec reserves
   `GET /api/sets/{type}/{setId}/derived` as a sibling of the member
   listing. It is unregistered (`meta/specs/2026-11-24-set-member-api.md:127-134`).
   Its fields are still open, as the work item says.

2. **The five "exports" are already public.** `research::topic` is a
   `pub mod` tree, and every rule named is in the public-API snapshot. The
   work is to reshape them, not to change their visibility. Two of the five
   fit as they are: `SetStatus::named` and `Lineage::parse` with its `Ord`.
   The other three each fall short in a specific way:
   - **Question comparison**: `NormalisedQuestion::of` needs a
     `&dyn UnicodeText` port. Its only production implementation is in
     `research-adapters`, which would pull reqwest, rustls, hickory and ICU
     into the visualiser binary.
   - **Outline grammar**: `Outline::parse` keeps neither an item's round nor
     its checkbox state.
   - **Freshness**: `Freshness::assess` is a different rule from the one the
     work item states. It compares the stored counts against the round
     derived from the findings' `round` stamps, and it also checks
     `finding_count`. It does not compare `rounds_covered` with the stored
     `round_count` for each document.

3. **None of the three new rules exists.** Pair state, the reopened mark and
   member placement are absent from the crate, as the work item says. The
   planner's skip and unmatched logic is private to `RoundPlan::of`, and its
   "skipped" also covers profiles that are not installed.

4. **A boundary rule constrains how the server chooses the deriver.** A
   source-scan test forbids `cli/visualiser/server/src` from naming
   `DocTypeKey::TOPIC_RESEARCH` or the strings `"topic-research"` and
   `"research_topics"`. ADR-0078 says the visualiser holds no knowledge of
   any named doc type. A response that exists only for topic-research sets
   has to be selected without naming the type.

5. **The contract test already exists, and the shape is not in
   `cli/corpus`.** The topic-research shape is `research_declarations::topic::SET`.
   `cli/research/tests/topic_set_shape.rs` already checks every path the
   layout builders produce against it, in one direction. What is missing is
   the reverse check: that every declared slot is filled by some built path.

6. **The crate edge itself is cheap.** The dependency lint permits a
   composition root to depend on `research`. `research` brings no
   third-party crates, only `network` and `research-declarations`. Two steps
   are needed: a `cli/Cargo.lock` sync, and a `mise run public-api:update`
   whose diff is checked by eye for additions only.

7. **The approved design asks for more than the work item lists.** It wants
   an "unassigned profile" mark, a cause on the synthesis's stale mark, a
   finding link on each researched pair, focus-area ordinals and rounds,
   parameterised unplaced reasons, and a cause on the set-level error. If
   the response does not carry these, the page would have to derive them.

## Detailed Findings

### 1. The member API the response sits beside (PP-994, landed)

- **Route.** `cli/visualiser/server/src/api/mod.rs:48` registers
  `/api/sets/:type/:set_id`, which is handled by `sets::set_get`
  (`src/api/sets.rs:90-131`).
- **Lookup.** The handler resolves the wire token with
  `doc_types.from_wire_token`, rejecting an unknown token with 400. It then
  calls `doc_types.set_matcher(kind)`, which gives 404 for a type that is not
  a set, and `indexer.indexed_set(kind, &set_id)`, which gives 404 for no
  match.
- **Wire shape.** `SetResponse { set, root, members }` (`sets.rs:16-56`):
  - `set` holds `type`, `id`, `directory` and `presentation`.
  - Each document holds `kind:"document"`, `setRelativePath`, `title`,
    `frontmatter` (a `serde_json::Value`), `frontmatterState`
    (`"parsed"|"absent"|"malformed"`), `mtimeMs` and `etag`.
  - Each asset holds `kind:"asset"`, `setRelativePath`, `size` and `mtimeMs`.
  - No body is served (`tests/api_sets.rs:326-350`).
- **Errors.** Errors are `{"error": <string>}` through `ApiError`
  (`api/mod.rs:57-155`). `api_from_fd` maps file-driver errors
  (`api/mod.rs:157-181`).
- **The index entry.** `IndexEntry` (`src/indexer.rs:42-99`) holds
  `frontmatter`, which is an object when parsed and `Null` otherwise, and
  `frontmatter_state` as a string. It holds no slot name and no kind. The only
  way to tell members apart is `set_relative_path`.
- **A malformed root.** The set is still indexed, with its id falling back to
  the directory name (`tests/api_sets.rs:177-199`). An unreadable root drops
  the whole set (`indexer.rs:246-264`). ADR-0077 says "no root, no set"
  (`ADR-0077:82-83`), so a missing manifest never reaches `/derived`.
- **The snapshot.** `Indexer::indexed_set` (`indexer.rs:1210-1230`) takes both
  read guards and returns an owned, consistent copy. Any change inside a set
  doc root triggers a full rescan (`indexer.rs:841-873`).
- **Dot-prefixed and unslotted files.** These are never indexed
  (`file_driver.rs:502-531`, `:410-413`). So `.conduct-run.json`,
  `*.invalid`, `findings/sub/x.md` and `notes.txt` can never appear in the
  response.
- **Reading `outline.md`.** Use `state.file_driver.read(&entry.path)`
  (`file_driver.rs:635-647`), which returns raw bytes with frontmatter
  included, then `crate::frontmatter::parse(&bytes).body`.
  `Outline::parse` also accepts the whole text, because frontmatter lines
  simply do not match. The read happens after the snapshot, so the file can
  change between the two, the same window `doc_fetch` has
  (`api/docs.rs:71-74`).
- **Change events.** `doc-changed` and `doc-invalid` carry the member's own
  `path` and no `setId` (`src/sse_hub.rs:15-42`, spec `:121-125`). A client
  maps an event to a set by matching the path against the `set.directory`
  prefix.
- **Test harness.** `tests/api_sets.rs` writes sets into a tempdir with
  `topic_cfg`, `write_files` and `state_for`, then drives the router with
  `oneshot` (`:23-76`). `tests/frontend_contract.rs` pins responses against
  `frontend/src/api/testing/server-contract.json`; regenerate with
  `ACCELERATOR_REFRESH_FRONTEND_CONTRACT=1`. **No server fixture has an
  `outline.md`**, and no sample anywhere is a reopened set.

### 2. The `research` crate's rules, one by one

Everything is reachable: `lib.rs:9-12` has `pub mod topic`, `topic.rs:8-18`
lists the public modules, and the snapshot is
`cli/research/tests/fixtures/public-api.txt`. The crate is pure. Its pup rule
(`cli/pup.ron:101-117`) allows only `std`, `kernel::Error`, `network`,
`research_declarations` and `crate`. It has no serde, no YAML and no
`corpus` outside dev-deps. So every rule must take plain values: strings,
numbers and research's own types. The server maps its JSON frontmatter into
them. PP-995 set the precedent: "Return no serialisable types".

#### 2.1 Question comparison: fits, except for the Unicode port

- **The rule.** `NormalisedQuestion::of(question: &str, unicode: &dyn UnicodeText)`
  (`topic/question.rs:25`) runs `unicode.fold`, then
  `split_whitespace().join(" ")` (`:27-31`). That is NFKC plus whitespace
  collapsing, with **no case folding**, which agrees with the work item's
  table rows.
- **The port.** `UnicodeText` is a port (`question.rs:9-17`). The only real
  implementation is `research_adapters::unicode_text::UnicodeTables`, which
  uses `icu_normalizer` pinned at `=2.2.0` (`cli/Cargo.toml:132-141`). The
  test fake `FakeUnicode` is `#[cfg(test)]` (`question.rs:169-202`).
- **What it costs the visualiser.** It must do one of three things:
  - depend on `research-adapters`, which the lint allows. That brings
    reqwest, rustls, hickory-resolver, tokio, html5gum, icu, psl and store
    into the signed binary (`research-adapters/Cargo.toml:17-39`);
  - implement `UnicodeText` itself over `icu_normalizer`. The same pinned
    version means cargo-deny's `multiple-versions` is not tripped;
  - or the fold moves to a lighter crate.
- **The comparison table.** The planner's tests are inline modules that use
  `FakeUnicode` (`plan.rs:836-845`, `:1388-1396`). A shared table whose rows
  include a real compatibility fold (`？` against `?`) cannot be asserted with
  the fake. The real-ICU tests live in `research-adapters/src/unicode_text.rs:36-89`.
  "Beside the planner's tests" therefore needs choosing at planning. Two
  options are `cli/research/tests/fixtures/`, read by a research-adapters
  test, or a research integration test with a dev-dependency on the
  adapters.

#### 2.2 Outline grammar: falls short of the response

- **What it does.** `Outline::parse(text) -> Outline { pub items, highest_round }`
  (`topic/outline.rs:22-41`) does the following:
  - it accepts checkbox marks `" "`, `"x"` and `"X"` (`:74`);
  - it splits the suffix at the **last** `profiles:`, which must follow `—`,
    `–` or `--` (`:135-155`);
  - `profiles()` returns the named profiles, or `["web"]` when the suffix is
    absent or unseparated (`:86-95`).
- **What it lacks for the response:**
  - **Round attribution.** The parser keeps only the highest `## Round N`.
    Items are not tied to the heading above them (`:30-41`, `:49-51`). The
    response's "rounds, each with its outline items in written order" needs
    this.
  - **Checkbox state.** It is checked when parsing but not stored (`:70-83`).
  - Items before any `## Round` heading, such as under the template's
    `## Focus Areas` heading (`templates/topic-research-outline.md:21-29`),
    have no defined round.
- **Changing it.** Adding public fields or methods to `OutlineItem` is an
  addition to the snapshot. `OutlineItem` already has a private field, so it
  cannot be built with a struct literal outside the crate either way.

#### 2.3 `SetStatus`: fits as it is

- `SetStatus::named(&str) -> Option<Self>` matches the five lowercase names
  exactly (`topic/lifecycle.rs:3-35`). `None` gives the set-level "status
  outside the five" error.

#### 2.4 Freshness: a different rule from the one the work item states

- **The existing rule.** `Freshness::assess(&StoredCounts, &CountedFindings)`
  (`topic/counts.rs:156-174`) gives mismatches for three things:
  1. The stored `round_count` against the round **derived from the findings'
     `round` stamps**.
  2. The stored `finding_count` against the number of findings.
  3. `rounds_covered` against that **derived** round. A missing value counts
     as 0. An unreadable value is its own mismatch (`:202-214`).
- **It is built for the conduct/synthesise lifecycle.** It answers whether
  the stored counts and the synthesis agree with the findings on disk. It
  covers one synthesis and no reports. Its building block `CountedFindings`
  has private fields, and the only way to build one is a closure-taking `of`
  (`:19-32`).
- **The work item's rule is simpler and per document.** A document is stale
  when its `rounds_covered` is below the manifest's stored `round_count`. The
  synthesis is also stale when the set is reopened. Each report is judged
  apart. The two rules disagree whenever the manifest's `round_count` and the
  findings' highest `round` differ. Rule 2 also makes `finding_count` drift
  count as stale, which the work item does not.
- **What this means.** "Export freshness as it is" does not give the stated
  rule. A small new public rule over two numbers is needed. The private
  `uncovered` (`:202-214`) is the nearest existing logic. It also raises
  which case is wanted when `rounds_covered` is missing or unreadable:
  `uncovered` treats missing as 0, and therefore as stale.

#### 2.5 Lineage ordering: fits

- `Lineage::parse` accepts only canonical text: a level, then exactly
  level−1 positive positions with no leading zeros
  (`layout/lineage.rs:30-36`). The derived `Ord` compares the level first,
  then the positions numerically (`:11-12`; test `:116-125` gives
  `1 < 2-2 < 2-10 < 3-1-1`).
- The root note is `1.md`. Positions have no accessor, but the response does
  not need one.
- A level-note file whose stem is not a lineage, such as `2.md`, still fits
  the slot `findings/*.levels/*.md` and so is indexed. What the response does
  with it is unstated. The prototype treats it as misplaced.

#### 2.6 The matching and the planner's private logic

- **Matching.** `Finding::answers(&NormalisedQuestion, profile)`
  (`topic/evidence.rs:102-110`) is "the normalised question is equal and the
  profile is exactly equal". `Finding` has only private fields. It is built
  with `Finding::retained(name, Pair, unicode)` (`:40`), from
  `outline::Pair { question, profile }`.
- **No focus-area type.** The planner groups outline items by
  `NormalisedQuestion` in private maps (`plan.rs:217-218`).
- **Skips.**
  - The private `ineligibility` (`plan.rs:407-416`) gives `NotInBrief`, then
    `NotInstalled`.
  - `available_profiles` comes from scanning the plugin's profiles directory
    (`research-adapters/src/topic.rs:90-111`), which the server cannot see.
  - A brief with no `source_profiles` defaults to `["web"]` in the adapter
    (`:135-140`). This **conflicts** with the work item's "a brief with no
    `source_profiles` skips nothing".
- **Unmatched findings.** `unmatched_findings` (`plan.rs:464-485`) is
  private, so the response cannot reuse it without going through
  `RoundPlan::of`. That needs a full `RoundInputs`, including installed
  profiles.
- **Conclusion.** The work item's three new rules are needed, but the
  comparison and the focus-area grouping should come from the same
  `NormalisedQuestion` the planner uses.

#### 2.7 The three new rules: nothing exists

- A search for `reopen|placement|unplaced|kind_by|by_location` under
  `cli/research` finds nothing.
- **No kind constants.** There are no constants for the seven kind strings in
  `research`. They exist as frontmatter-schema rows in
  `cli/corpus/src/frontmatter_validation/schema.rs:241-347`, which `research`
  may not import. Placement will need research-local names for `brief`,
  `outline`, `finding`, `level-note`, `synthesis`, `report` and `manifest`.
- **Layout constants.** The ones placement needs are in
  `research_declarations::topic` (`:9-15`), re-exported by
  `research::topic::layout` (`layout.rs:10-16`): `BRIEF`, `OUTLINE`,
  `SYNTHESIS`, `FINDINGS`, `REPORTS` and `LEVELS_SUFFIX`.
- **Existing path predicates.**
  - `finding_path::is_finding_path` and `is_level_note_path` take paths
    relative to the topics directory, that is with a `<set>/` prefix, not
    set-relative paths (`layout/finding_path.rs:11-31`).
  - `entry::is_finding_entry` and `is_report_entry` take bare names.
  - Placement will either add set-relative variants or strip a prefix.
- **What a well-placed finding is.** The slot `findings/*.md` accepts any
  visible `.md`. The reader also requires a leading number
  (`entry.rs:12-15`), and the writer a full `Stem` (`stem.rs:23`). Whether
  `kind: finding` at `findings/notes.md` is well placed is unstated. The
  work item's criterion uses `findings/m.md` and `findings/n.md` only for
  wrong-kind cases.

### 3. The set shape and the contract test

- **Where the shape is declared.** It is declared in
  `cli/research-declarations/src/topic.rs:20-33` as `SET`, with root
  `manifest.md` and six document slots. These are paired with
  `DocTypeKey::TOPIC_RESEARCH` in `cli/declarations/src/lib.rs:15-27`.
  `cli/corpus` only defines `SetDeclaration`, `SetShape`, `MemberSlot`,
  `MemberKind { Document, Asset }` and `SetMatcher` (`corpus/src/set.rs:17-51`,
  `set/shape.rs:161-219`).
- **What corpus can say about a path.** `SetMatcher::classify(set_relative)`
  returns `Root` or `Member(Document|Asset)`, and never which slot. So corpus
  holds no kind→location table, and the placement rule duplicates nothing.
- **The existing contract test.** `cli/research/tests/topic_set_shape.rs`
  builds nine paths: `BRIEF`, `OUTLINE`, `SYNTHESIS`, two
  `Stem::finding_path()`, `NoteRef::path()` at the root and nested, and
  `free_report_path` both untaken and taken. It asserts each classifies as a
  document under `SetMatcher::new(&SET)` (`:45-59`).
  - Dropping a slot fails it.
  - Dropping a builder fails compilation.
  - Nothing checks that each declared slot is hit by some built path.
- **What the work item says.** It places this test in the server as "the
  first crate that depends on both", and calls the shape "declared in
  `cli/corpus`". Both predate PP-994's implementation.
- **The reverse check.** Since `classify` does not name a slot, the reverse
  needs a different approach. One is comparing `shape().member_slots`
  patterns. Another is compiling a one-slot declaration for each pattern
  through the test-support `SetMatcher::new`.
- **Precedent for both directions.** `cli/migrate-adapters/tests/doc_type_dir_parity.rs`
  compares field by field and checks `len()` equality.

### 4. The boundary rule against naming the type

- `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs`
  enforces three things over `src/` directories only:
  - `visualiser_server_names_no_set_type_in_a_string` (`:93-119`) forbids
    string literals `"topic-research"`, `"research_topics"` and the design
    inventory tokens (`:22-27`);
  - `visualiser_server_names_no_set_doc_type` (`:137-165`) forbids
    `DocTypeKey::TOPIC_RESEARCH`;
  - `no_production_code_names_a_built_in_doc_type` allows only the
    declarations crates and two named owners (`:13-16`, `:62-77`).
- ADR-0078 (`:166-173`, `:206-207`) says: "The visualiser holds no knowledge
  of any named doc type, which the boundary test keeps true".
- **The planning decision.** `/derived` is generic in `{type}` but only
  topic research has a derivation. Planning must decide how the server
  chooses it, and how other set types answer `/derived` (404?), while
  keeping these tests green and ADR-0078 intact. Three candidates:
  - wiring a deriver keyed on the declaration's identity, for example
    comparing `matcher.shape()` with `research_declarations::topic::SET.shape`.
    The scan does not catch this, but it may break ADR-0078's spirit;
  - a capability carried by the declaration. ADR-0080 keeps declarations
    crates free of behaviour;
  - a registry assembled in `declarations`.

### 5. Build, lint and test mechanics

- **The dependency lint.** `tasks/lint/crate_dependencies.py:467-472` (the
  composition-root rules) permits the edge. The work item's citation of
  `:392-397` points at the end of the adapter rules. Dev-deps are not judged
  (`:353-363`). Roles are `research` = domain/product
  (`cli/research/Cargo.toml:9-12`) and visualiser = composition-root.
- **Transitive cost.** `research` brings in `network`, which has no deps, and
  `research-declarations`, which brings `corpus` and `kernel`, both already
  present. There are no third-party crates, so cargo-deny, notices and the
  release build (`tasks/build.py:332`, `:383-387`) are unaffected.
- **Lockfile.** Run
  `cargo metadata --manifest-path cli/Cargo.toml --format-version 1`.
  Clippy runs `--locked` (`tasks/lint/cli.py:13-22`).
- **Public-API snapshot.**
  - `mise run public-api:update` (`tasks/public_api.py:168-180`) rewrites
    every pinned crate.
  - `public-api:check` checks exact equality (`:135-165`).
  - "Additions only" is checked by reading the diff
    (`tasks/README.md:1436-1439`, `:1490-1492`).
  - PP-995 has already landed (its plan is `done`), so PP-1002 regenerates
    against current main.
  - The visualiser is exempt as a composition root (`:91-94`).
- **Test lanes.**
  - The visualiser is a member of the `cli/` workspace
    (`cli/Cargo.toml:19`) but is excluded from `test:unit:cli`
    (`tasks/test/cli.py:53-60`).
  - `test:unit:visualiser` runs `cargo test --lib` twice, under both feature
    sets (`tasks/test/unit.py:27-50`).
  - `test:integration:visualiser` runs `--test '*'`
    (`tasks/test/integration.py:34-57`).
- **Sharing a fixture across crates.**
  `PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../research/…")` from
  the server works. Precedent: `cli/vcs-cli/tests/status_log_goldens.rs:26-29`
  reads `../vcs-test-support/fixtures/masks.toml`, which is also read by its
  owner and by Python.

### 6. The on-disk contract checked against the work item's terms

- **The layout table.** It matches `SET.member_slots` and the path builders
  (`stem.rs:78-82`, `note_ref.rs:17-25`, `slug.rs:87-96`).
- **The kind strings.** All seven match the schema exactly.
- **Statuses.** The manifest status vocabulary is exactly the five. A report
  stays `complete` when the set is reopened (SKILL `:1166`).
- **`primary`.** It is only ever `brief.md` or `synthesis.md`. `researching`
  with `brief.md` is the normal state before the first synthesis. Only
  `researching` with `synthesis.md` means reopened, and nothing else is
  written to mark it (SKILL `:785-803`).
- **Optional fields.** The rules must accept their absence:
  - the manifest's `report_count`, which the base sample omits;
  - a finding's `depth`;
  - a level note's `search_budget`;
  - `parent` and `relates_to`.
- **Samples.**
  - The only full, schema-valid sample is the eval set
    `skills/research/research-topic/evals/project/meta/research/topics/llm-agent-planning/`.
    Its status is `synthesised`, `round_count` is 3, and it has ten
    findings, level notes `1.md` and `2-1.md`, and no reports.
  - Its variants under `evals/variants/{equivalence,rewrite}/` add reports
    and a round 4.
  - Server fixtures (`cli/visualiser/server/tests/fixtures/meta/research/topics/`)
    are minimal, and none has an outline.

### 7. What the approved design implies beyond the work item's list

These come from `meta/research/design-inventories/2026-12-10-225206-claude-design-prototype/inventory.md`,
`meta/research/design-gaps/2026-12-11-current-app-vs-claude-design-prototype.md`
and `meta/prototypes/2026-12-10-224350-claude-design-prototype/prototype-full/src/research-set-model.jsx`.
The prototype is a sketch, not a rule source. For example, it compares by
trimmed text, not NFKC.

1. **"Unassigned profile" mark.** A finding whose profile no item of its
   focus area assigns gets this mark (inventory `:456-460`, prototype
   `:260-262`).
2. **Stale cause.** The design distinguishes `covers N of M rounds` from
   `written before reopening` (inventory `:474-477`, prototype `:281-282`).
3. **Researched pair → finding link.** A researched pair links to its
   finding (inventory `:487-488`). Which finding to link when there are
   several is unstated.
4. **Focus-area ordinals and rounds.** Each focus area shows `Q<n>` in order
   of first appearance and its rounds. Each outline item shows "also asked in
   round N" (inventory `:456-457`, `:486-487`, prototype `:248-252`).
5. **Parameterised unplaced reasons.** The reasons carry the kind and folder,
   as `{code, kind?, folder?}` (inventory `:625-628`, prototype `:174-178`).
6. **Set-level error cause.** The design distinguishes `unparseable` from
   `bad-status`, and carries the bad value (inventory `:497-498`, `:634-635`,
   prototype `:201-202`).
7. **Orders.** Several orders are left unstated:
   - findings within a focus area (the prototype uses round, then profile);
   - reports;
   - unplaced members (the prototype uses path).
8. **Unstated edge cases:**
   - a level note whose finding is absent or unplaced (the prototype drops
     it);
   - a finding with no `source_profile` (the prototype defaults it to
     `web`).

PP-1001 already reads `primary`, `question`, `source_profile`, `depth`,
`coverage`, `level` and `follow_ups` from the member listing
(`PP-1001:432-437`). So the response can refer to members by
`setRelativePath` and leave the page to join. One request per set, with
level notes as paths, also meets PP-1001's request-count criterion
(`PP-1001:391-394`).

## Code References

- `cli/visualiser/server/src/api/mod.rs:48` — the `/api/sets/:type/:set_id` route
- `cli/visualiser/server/src/api/sets.rs:16-131` — member response types and handler
- `cli/visualiser/server/src/indexer.rs:42-99` — `IndexEntry`
- `cli/visualiser/server/src/indexer.rs:1210-1230` — `indexed_set` snapshot
- `cli/visualiser/server/src/indexer/set.rs:6-152` — `SetContext`, `SetPlacement`, `IndexedSet`
- `cli/visualiser/server/src/frontmatter.rs:4-42` — `FrontmatterState`, `parse`
- `cli/visualiser/server/src/file_driver.rs:82-137`, `:635-647` — `FileDriver::read`
- `cli/visualiser/server/src/sse_hub.rs:15-42` — change-event payloads
- `cli/visualiser/server/src/server.rs:41-58` — `AppState`
- `cli/visualiser/server/tests/api_sets.rs:23-76` — set API test helpers
- `cli/visualiser/server/Cargo.toml:10-11`, `:24-34` — role and dependencies (no `research`)
- `cli/research/src/topic.rs:8-18` — public topic modules
- `cli/research/src/topic/question.rs:9-31` — `UnicodeText` port, `NormalisedQuestion::of`
- `cli/research-adapters/src/unicode_text.rs:12-34` — `UnicodeTables` (the only real fold)
- `cli/research/src/topic/outline.rs:8-155` — outline grammar (no round, no tick state)
- `cli/research/src/topic/lifecycle.rs:3-35` — `SetStatus`
- `cli/research/src/topic/counts.rs:150-214` — `Freshness::assess`, `compare`, `uncovered`
- `cli/research/src/topic/layout/lineage.rs:8-36` — `Lineage` parsing and ordering
- `cli/research/src/topic/evidence.rs:22-110` — `Finding`, `answers`
- `cli/research/src/topic/plan.rs:97-111`, `:217-218`, `:407-416`, `:464-485` — skips, grouping, unmatched (private)
- `cli/research-adapters/src/topic.rs:90-111`, `:135-140` — installed profiles; brief default `["web"]`
- `cli/research/tests/fixtures/public-api.txt` — snapshot (e.g. `:2794`, `:2974`, `:2498`, `:2659`)
- `cli/research/tests/topic_set_shape.rs:45-59` — existing layout→shape contract test
- `cli/research-declarations/src/topic.rs:9-33` — layout constants and `SET`
- `cli/corpus/src/set/shape.rs:161-219` — `SetMatcher::classify`, `shape`
- `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs:22-31`, `:93-165` — server naming boundary
- `cli/pup.ron:101-117` — `research` import allowlist
- `tasks/lint/crate_dependencies.py:467-472` — composition-root rule
- `tasks/public_api.py:135-180` — snapshot check and update
- `tasks/test/unit.py:27-50`, `tasks/test/integration.py:34-57` — visualiser test lanes
- `cli/vcs-cli/tests/status_log_goldens.rs:26-29` — cross-crate fixture precedent

## Architecture Insights

- **Ports keep `research` pure, and the visualiser inherits them.** Any rule
  that compares questions needs a `UnicodeText` implementation. The
  composition root has to supply one. That is the job of a composition root,
  but the only existing implementation sits in a crate the visualiser binary
  should not carry.
- **The planner's rules are shaped for one consumer.** Skips, unmatched
  findings and focus-area grouping live as private steps inside
  `RoundPlan::of`, a planner for the next round. Exposing them for the
  visualiser means extracting smaller public rules that the planner then
  calls too. Otherwise the planner keeps its own copy and the two drift. The
  work item's intent, "states the research domain's rules by calling them",
  argues for extraction.
- **The set model is generic by design.** ADR-0077 and ADR-0078, and the
  source-scan tests, make the server type-blind. The derived response is the
  first type-specific server feature. Its seam is the main design decision
  that remains.
- **The join key is `setRelativePath`.** The member listing already serves
  every frontmatter field the page reads. So the derived response can be
  references plus derived facts, with no frontmatter copied. That keeps it
  body-free and small.

## Historical Context

- `meta/decisions/ADR-0077-generic-set-model-for-directory-doc-types.md` — membership through the declared shape; "no root, no set"; the derived response named as a consumer (`:111-113`)
- `meta/decisions/ADR-0078` — no production code names a built-in doc type; the visualiser is type-blind
- `meta/decisions/ADR-0069` — composition roots may depend on any non-root crate
- `meta/decisions/ADR-0080` — declarations crates hold data, not behaviour
- `meta/specs/2026-11-24-set-member-api.md:127-134` — `/derived` reserved, and an optional `sources` field on documents for PP-1000
- `meta/plans/2026-11-24-PP-994-generic-set-model-indexing-and-api.md` — done; `topic_set_shape.rs` landed there (`:2038-2049`); the shape moved to `research-declarations` (`:1804-1817`)
- `meta/work/PP-1001-topic-research-set-page.md` — the page derives nothing beyond three choices (`:192-194`); its criteria rely on distinct unplaced reasons (`:321-327`) and one request per set (`:391-394`)
- `meta/work/PP-997…`, `meta/work/PP-923…` — PP-997 adds a focus-area id, which argues for an explicit focus-area key in the response now. PP-923 adds operation checkbox lines (`redo`, `revisit`, `deepen`) that today's grammar would read as questions.

## Related Research

- `meta/research/codebase/2026-11-24-PP-994-generic-set-model-indexing-and-api.md`
- `meta/research/codebase/2026-11-24-PP-995-sources-parser-in-the-research-crate.md`
- `meta/research/codebase/2026-09-10-PP-862-topic-research-visualiser-doc-type-indexer.md`
- `meta/research/design-gaps/2026-12-11-current-app-vs-claude-design-prototype.md`

## Open Questions

1. **The deriver seam.** How does the server choose the topic-research
   derivation without naming the type in `src/`? How do other set types
   answer `/derived`?
2. **The Unicode fold.** Should the visualiser depend on `research-adapters`,
   implement `UnicodeText` over `icu_normalizer` itself, or should
   `UnicodeTables` move to a crate without the network stack?
3. **Where the comparison table lives.** Real NFKC rows cannot be asserted
   with `FakeUnicode`. Which test in the `research` family reads the table
   with real tables?
4. **Freshness.** Should a new per-document rule compare `rounds_covered`
   with the stored `round_count`, as the work item states, or should the
   existing derived-round `Freshness` be used? If the new rule, is a missing
   `rounds_covered` stale, as `uncovered` treats it?
5. **Outline extension.** How are rounds and checkbox state added, and what
   is an item's round when it sits before any `## Round` heading?
6. **Brief default.** The adapter reads a brief with no `source_profiles` as
   `["web"]`. The work item says such a brief "skips nothing". Which does
   the pair-state rule follow?
7. **Placement edges.**
   - Is `kind: finding` at a non-stem name such as `findings/notes.md` well
     placed?
   - Is a level note with a non-lineage stem unplaced?
   - What happens to level notes whose finding is absent or unplaced?
8. **Contract test.** Should the server test be dropped in favour of adding
   the reverse direction to `cli/research/tests/topic_set_shape.rs`?
9. **Response fields from the design.** Planning should decide which of the
   design-implied fields in §7 belong in the response, so that the page
   still derives nothing:
   - the unassigned-profile mark;
   - stale and error causes;
   - the pair→finding link;
   - ordinals and rounds;
   - parameterised reasons;
   - orders.
