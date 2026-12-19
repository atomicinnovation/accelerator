---
type: "pr-review"
id: "311-review-1"
title: "[PP-1000] Render a topic document's Sources as structured entries on the set page"
date: "2026-12-19T22:02:49+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:311"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "security", "performance", "compatibility", "standards"]
review_number: 1
pr_number: 311
tags: []
last_updated: "2026-12-19T22:02:49+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #311 - [PP-1000] Render a topic document's Sources as structured entries on the set page

**Verdict:** COMMENT

This PR is well built. The `sources` block widens all four layers together. `WebAddress` makes the http/https rule a type, so no presenter can serve another scheme. The state table runs once on the server, and the tests are thorough at every level. No lens found a critical problem, and the security lens found none at all. The main concerns are small. The hover mode of `Mark` lets each caller add the screen-reader text. The rule that serves an etag only with replacements sits in the wire mapper and can cause a short flash. A Sources span runs on to the next `#`/`##` heading.

### Cross-Cutting Themes

- **The etag-only-with-replacements rule** (flagged by: correctness, compatibility, architecture, code-quality). `SetPageDocumentResponse::of` writes this domain rule as an unnamed inline `if` in the serialisation adapter. The spec says `etag` is `null` *when the member has no replacements*. The code can also serve `null` when replacements exist but the body has no hash. A null etag counts as agreement, so a member can briefly show raw Sources while its section is being added or removed. Name the rule, move it out of the wire layer, and make the spec match the code.
- **Mark's hover mode is only half inside `Mark`** (flagged by: standards, code-quality). The `srOnly` copy of the detail is written in `SourceTierMarks`. A new caller of `detailShown="hover"` will lose the meaning for screen readers.
- **The scheme rule is written twice, and each copy has its own test table** (flagged by: test-coverage, architecture). `isWebAddress` and `WebAddress::parse` have hand-copied accept/refuse tables. A shared fixture, as `labels.tsv` already is, would stop them drifting apart.

### Tradeoff Analysis

- **Simplicity vs performance:** reading every body on each view request keeps the presenter simple, and it measured about 11 ms warm for 150 members. Performance notes that every SSE-driven refetch pays this cost again, one read after another, and that cold-cache cost was not measured. We recommend that you accept it now, and add bounded concurrent reads in `bodies_of` if a live run shows lag.
- **Design fidelity vs accessibility:** the tier meaning in a `title` attribute matches the approved design. Keyboard and touch users cannot reach it, and new-tab links have no warning. We recommend that you decide this on purpose and write it in the spec.

### Strengths

- ✅ `WebAddress` is a parse-don't-validate newtype on the untrimmed input. `SourceEntry::url: Option<WebAddress>` makes the scheme rule a type invariant. The tests cover NUL, whitespace, tab-in-scheme, backslash and `https:`-without-slashes bypasses.
- ✅ Defence in depth: the frontend checks `isWebAddress` again. Links use `rel="noopener noreferrer"`. All untrusted text reaches the DOM only as React text nodes or escaped attributes, and the untrusted contract fixture includes `javascript:` and `data:` URLs.
- ✅ The four layers widen together, and additively. An older frontend already shows an unknown block kind as raw lines. `knownSourcesBlockOf` gives an unknown tier kind the same fallback.
- ✅ The parser sets `end = last + 1`, so `span.end() - 1` cannot underflow. The server and the frontend split lines the same way, so LF and CRLF bodies agree. `api_topic_page` checks this against `/api/docs`.
- ✅ `without_overlaps` turns nested branches into a list of candidates, with focused unit tests. The state table has one test that pins every row.
- ✅ The wording boundary holds. Every label is in `wording.rs` with a `labels.tsv` row, and the boundary guard reads its ban list from the served fixture.
- ✅ Block dispatch in the frontend is now an exhaustive switch (`partOf`, `ComposedPart`), so a new block kind gives a compiler error until it is handled.
- ✅ The flake fixes wait on observable state instead of sleeping. The `version_probe` seam is a minimal injection that keeps the default behaviour.
- ✅ The design tradeoffs and their costs are written down (D1, D15, D17, D19), together with the measured cost.

### General Findings

- 🔵 **Performance**: Measure cold-cache and live-run latency of the topic view, not only warm latency. Include the browser's parse and structural-share time for the 684 KB payload.
- 🔵 **Compatibility**: An unknown tier kind drops the whole Sources block to raw markdown, not one entry. This is safe today, because the frontend is embedded in the binary.
- 🔵 **Test Coverage**: The settled-stub helpers keep files under a shared `std::env::temp_dir()`. They reuse a file without checking its content, and they name it with `DefaultHasher`, which is not stable across toolchains. Compare the content before reuse, as `_settled_launcher` already does.
- 🔵 **Code Quality**: `documents_of(set)` describes set membership but lives in `member_sources`. So `topic_presenter.rs` imports a Sources module only to list a set's documents.
- 🔵 **Code Quality**: `_write_fakes` returns a positional `tuple[Path, Path, Path]`. A small `NamedTuple` would make the call site describe itself.

### Additional Findings

- 🔵 `cli/visualiser/frontend/src/api/types.ts:358` — The scheme rule is written twice, and each copy has its own test table (test-coverage, architecture)
- 🔵 `cli/research-views/src/topic_page.rs:506` — Every member's Sources block is served, but the page composes only the open member (performance)
- 🔵 `cli/research-views/src/topic_page.rs:507` — The exclusive-to-inclusive span conversion is inline arithmetic (code-quality)
- 🔵 `cli/research-views/src/topic_page.rs:539` — Some doc comments repeat what the code says (code-quality)
- 🔵 `cli/corpus/src/set/page.rs:271` — The variants of `SourceTier` are named in two ways: `TieredSource` and `RejectedTier` (standards)
- 🔵 `tests/integration/dev/dev_integration_driver.py:168` — The `fakebin` directory now holds argument files, and `FAKE_ARGUMENTS_DIR` has no underscore (standards)

---
*Review generated by /accelerator:review-pr*

## Inline Comments

### `cli/visualiser/frontend/src/routes/library/set-page/SourcesBlock.tsx:84-89` — Mark's hover mode depends on each caller to add the screen-reader copy (standards, code-quality)
**Severity**: major | **Confidence**: high | **Lens**: standards, code-quality

🟡 **Standards / Code Quality**

`Mark` gains `detailShown="hover"`, which moves the detail into a `title` attribute. The visually hidden sibling that screen readers need is written here in `SourceTierMarks`, not inside `Mark`. The PR description presents the title and the hidden sibling as one mechanism of hover mode, but `Mark` alone sets only the `title`. Screen readers do not reliably read a `title` on a non-interactive `span`.

**Impact**: The next caller of `detailShown="hover"` will drop the detail for assistive technology without any warning. Screen readers that do read the `title` may announce the meaning twice.

**Suggestion**: Move the `srOnly` span into `DrawnMark`'s hover branch, so that `Mark` owns both halves of the mode. Remove it from `SourceTierMarks`, and pin the behaviour in `Mark.test.tsx`.

---

### `cli/visualiser/server/src/api/set_page_wire.rs:237-241` — Etag-only-with-replacements: a domain rule in the wire mapper, a looser spec and a short flash (correctness, compatibility, architecture, code-quality)
**Severity**: minor | **Confidence**: medium | **Lens**: correctness, compatibility, architecture, code-quality

🔵 **Correctness**: A null etag counts as agreement in `etagsAgree`. When a member's `## Sources` section is deleted, the new page (no replacements, `etag: null`) can arrive before the new body. The old body then counts as agreeing and is drawn raw. When a section is added, the reverse happens. Settle-and-hold exists to prevent this flash. The readable outline used to get its etag every time. Now it gets one only when it has a replacement.

🔵 **Compatibility**: This is the one place where the contract narrows, but the spec says "The vocabulary only widens". The spec's new wording promises `null` only *when the member has no replacements*. The code also serves `null` when replacements exist but `body_etags` has no entry for the path.

🔵 **Architecture / Code Quality**: The rule that an etag vouches for replacement line numbers is a domain rule. Here it is an unnamed inline `if` in a structural adapter, and its reason lives in a doc comment.

**Suggestion**: Name the rule, for example `etag_vouching_for(member, body_etags)`, or put it in a constructor in `corpus` that accepts an etag only with non-empty replacements. Make the spec say that the field narrowed on purpose, and when `null` can appear. Then accept the short flash in the spec, or keep serving the etag and skip settle-and-hold when neither composition has replacements.

---

### `cli/research-views/src/topic_page.rs:511` — The replaced span covers everything up to the next `#`/`##` heading
**Severity**: minor | **Confidence**: medium | **Lens**: correctness

🔵 **Correctness**

`SourcesSection` closes a section only at one of its `CLOSING_HEADINGS` (`sources_section.rs:79-84`). So the span replaced here also covers `###` subsections, paragraphs, rules and footnote definitions (`[^n]: ...`) between the list and the next top-level heading. This happens often when `## Sources` is the last section. Those lines become "could not be read" entries in a collapsed `<pre>`. Because `LINK_REFERENCE_DEFINITION` leaves out `[^`, footnote references earlier in the body stay unresolved.

**Impact**: Content that is not part of the Sources list is hidden as raw text, and footnotes break. This now affects every topic-research member.

**Suggestion**: End the replacement at the last entry, metadata or `None found.` line, or close the section at `###` and at footnote and link definitions. At a minimum, add a test that pins the behaviour for a body that ends with `## Sources` followed by footnote definitions.

---

### `cli/research-views/src/topic_presenter.rs:29-31` — The topic view reads every body one at a time, on each request and on each SSE refetch
**Severity**: minor | **Confidence**: medium | **Lens**: performance

🔵 **Performance**

`bodies_needed` now returns every document of the set. `bodies_of` waits for each `file_driver.read` in turn: `canonicalize`, `metadata` and `read` through the blocking pool, then SHA-256. `use-doc-events` invalidates the whole prefix on each doc-changed event. So during a research run, each burst of writes makes the server read and parse the whole set again.

**Impact**: The cost grows in a straight line with the size of the set. The 11 ms figure is for a warm cache. A cold cache or a busy host can make a live set page slow.

**Suggestion**: Read the bodies with bounded concurrency, for example `buffered(16)`. If that is not enough, cache each member's parsed `SourcesSection` by `(path, mtime, size)`. Neither change alters the wire contract.

---

### `cli/visualiser/frontend/e2e/set-page-requests.spec.ts:139-145` — The request-scaling test now de-duplicates requests, so it no longer catches repeated fetches
**Severity**: minor | **Confidence**: medium | **Lens**: test-coverage

🔵 **Test Coverage**

The test used to compare request counts. It now compares `[...new Set(resources)]`. A regression that fetches the same resource once per member would now pass. A request count that grows with set size is the exact defect this test exists to catch.

**Suggestion**: Keep the comparison of resources, and also bound how many times each resource is requested. For example, compare a count per resource, or allow the large set no more than the minimal set's total plus a small fixed allowance for retries.

---

### `cli/visualiser/frontend/src/api/testing/library-addressing-boundary.ts:147-153` — The wording guard must be widened by hand for each new block kind
**Severity**: minor | **Confidence**: medium | **Lens**: architecture

🔵 **Architecture**

The guard collects served labels by checking `block.kind === "sources"` and a hand-made list of fields. Every other kind falls through to `[]`. When the next block kind, or a new wording field, is added, the guard will not check it.

**Impact**: The guard enforces the rule that the frontend writes no served wording. Because it passes anything it does not know, that rule gets weaker as the vocabulary grows.

**Suggestion**: Make the guard exhaustive over `PAGE_BLOCK_KINDS`. For example, use a `Record<(typeof PAGE_BLOCK_KINDS)[number], (block) => string[]>`, or fail on any block kind the guard does not know.

---

### `cli/visualiser/frontend/src/routes/library/set-page/Mark.tsx:43-44` — Keyboard and touch users cannot reach a tier meaning that shows only on hover
**Severity**: minor | **Confidence**: medium | **Lens**: standards

🔵 **Standards**

In hover mode, the visible meaning of a tier is only in the `title` of a `span` that cannot take focus. A native title tooltip never appears on keyboard focus or on touch, and it does not meet WCAG 1.4.13.

**Suggestion**: Give the tier mark a disclosure that a keyboard can reach. Or write in the spec that the meaning is an extra for mouse users only, and that the visible tier label is the primary information.

---

### `cli/visualiser/frontend/src/routes/library/set-page/SourcesBlock.tsx:63` — The first link in the app that opens a new tab, with no warning
**Severity**: minor | **Confidence**: medium | **Lens**: standards

🔵 **Standards**

This is the only `target="_blank"` in the frontend. Other links in the member body open in the same tab. Nothing tells the user about the new tab, so screen-reader users get a change of context that they did not expect (WCAG G201).

**Suggestion**: Keep same-tab links, to match the rest of the body. Or have the server serve an "opens in a new tab" label, because the wording boundary bans a literal in the frontend, and render it as visually hidden text.

---

### `cli/research-views/src/topic_page.rs:482-496` — `unreadable_outline` matches the outline twice to get a path it already had
**Severity**: minor | **Confidence**: high | **Lens**: code-quality

🔵 **Code Quality**

The function matches `Recognised { readable: false, .. }` and throws away `path`. Then it calls `outline_path()`, which matches the outline again.

**Suggestion**: Bind it directly: `Some(OutlineStanding::Recognised { path, readable: false }) => Some(path)`. Or derive both helpers from one `recognised_outline() -> Option<(&str, bool)>`.

---

### `cli/launcher/src/launch/outbound/resolve/ownership/accounts.rs:380-403` — The settled-executable helper is copied across two crates and shares temp state (code-quality, test-coverage)
**Severity**: minor | **Confidence**: high | **Lens**: code-quality, test-coverage

🔵 **Code Quality**: `fingerprint` and `publish_settled_script` are near-copies of `fingerprint` and `publish_executable` in `cli/design-cli/tests/executor_runtime.rs`. Only the error handling differs, panic in one and `Result` in the other. A fix to the workaround must be made in two places.

🔵 **Test Coverage**: Both copies publish into fixed directories under `std::env::temp_dir()`, which every run shares. They reuse a file without checking its content, and they name it with `DefaultHasher`, which is not stable across toolchains.

**Suggestion**: Use one `settled_executable(name, content)` helper in a shared dev-dependency. Or at least give both copies the same names and error handling. Compare the content before reuse, and use a stable content hash.

---

## Per-Lens Results

### Architecture

**Summary**: The structure is sound. The block follows the established four-layer path, adds no crate edge, and leaves `research` untouched. `WebAddress` is a type-level invariant. The concerns are where the etag rule is placed, a boundary guard that passes anything it does not know, and a scheme rule with no shared fixture.

**Strengths**: `WebAddress` enforces the scheme rule as a type. `documents_of` is the single source for `bodies_needed` and `read_from`. The ADR-0081 fence is intact. The state table runs on the server. Block dispatch is an exhaustive switch. The tradeoffs D1, D15, D17 and D19 are documented.

**Comments**:
- `set_page_wire.rs:237-241` (minor, medium): the etag invariant lives in the serialisation adapter.
- `library-addressing-boundary.ts:147-153` (minor, medium): the guard must be widened by hand for each block kind.
- `api/types.ts:358-362` (suggestion, medium): the scheme rule is written twice with no shared fixture. Consider moving `isWebAddress` to `tolerance.ts`.

**General Findings**: none.

### Code Quality

**Summary**: The code is well structured, and its domain types mirror the domain language. The concerns are local: hover-mode screen-reader text, a double match, an inline etag rule, a helper copied across crates, and comments that repeat the code.

**Strengths**: `WebAddress` is a parse-don't-validate newtype. The mapping functions are small and pure. `without_overlaps` uses a list of candidates. The tolerance idiom is followed. `ComposedPart` extraction. The `version_probe` seam. The `writeIndexedSetFile` and `deleteIndexedSetFile` helpers.

**Comments**:
- `SourcesBlock.tsx:84-89` (minor, high): hover mode leaves the screen-reader text to each caller.
- `topic_page.rs:482-496` (minor, high): `unreadable_outline` matches twice.
- `topic_page.rs:507-515` (suggestion, medium): the span conversion is inline arithmetic.
- `set_page_wire.rs:237-241` (minor, medium): the etag rule is an inline conditional.
- `accounts.rs:380-403` (minor, high): the settled-executable helper is copied across crates.
- `topic_page.rs:539-541` (suggestion, medium): some doc comments repeat the code.

**General Findings**: `documents_of` is placed in `member_sources`. `_write_fakes` returns a positional tuple.

### Test Coverage

**Summary**: Coverage is thorough and well spread across unit, integration, contract, component, e2e and visual tests. There are two gaps: a weaker request-scaling e2e check, and scheme tables that are copied by hand.

**Strengths**: One test pins every row of the state table. The tests for `without_overlaps` are focused. Both sides have adversarial scheme tables. LF and CRLF line agreement is checked against `/api/docs`. The etag change has a regression test. The unknown-tier fallback and stale etags are tested. An XSS-style content test covers every text slot. The flake fixes wait on observable state.

**Comments**:
- `set-page-requests.spec.ts:139-145` (minor, medium): de-duplication hides repeated fetches.
- `api/types.ts:360-362` (suggestion, medium): the copied scheme tables can drift apart.

**General Findings**: The settled-stub helpers keep state in a shared temp directory and do not check its content.

### Correctness

**Summary**: The core logic is sound. `span.end() - 1` cannot underflow. Line splitting agrees on LF and CRLF bodies. `without_overlaps` and the state table are correct. There are two minor edge cases: the etag transient, and a span that covers content after the list.

**Strengths**: `LineSpan.end >= start + 1`. The server and the frontend split lines the same way. `without_overlaps` uses an inclusive overlap test and lets earlier candidates win. `shows_empty` covers every combination. The unknown-tier fallback is scoped to one replacement. The scheme rules agree. The unreadable-outline behaviour is kept.

**Comments**:
- `set_page_wire.rs:237-241` (minor, medium): a null etag counts as agreement while replacements appear or disappear.
- `topic_page.rs:511` (minor, medium; the agent anchored it at 527-535, outside the diff hunks, so it was re-anchored): the replaced span covers everything up to the next `#`/`##` heading.

**General Findings**: none.

### Security

**Summary**: No security problems. All untrusted text reaches the DOM as text nodes or escaped attributes. Only http/https become links, and both the server and the frontend enforce this. Reading every body stays inside the set's own indexed documents.

**Strengths**: `WebAddress` is a type invariant with bypass tests. The frontend checks `isWebAddress` again. Links use `noopener noreferrer`. There is no `dangerouslySetInnerHTML`, and the `title` attribute is escaped. Marks are built only from enums and fixed wording. `bodies_of` reads only member paths. The untrusted fixture covers `javascript:` and `data:` URLs.

**Comments**: none.

**General Findings**: none.

### Performance

**Summary**: The algorithms are efficient: linear parsing, a tiny `without_overlaps`, and memoised composition. The structural cost is that every body is read one at a time, and every member's Sources are served, on each request and each SSE refetch.

**Strengths**: The parser makes one pass. `useMemberBody` memoises on a stable reference. The etag gating avoids extra holds. The cost was measured, and the server compresses responses.

**Comments**:
- `topic_presenter.rs:29-31` (minor, medium): bodies are read one at a time on each request and each refetch.
- `topic_page.rs:506-514` (suggestion, medium): every member's Sources are served, but the page composes only the open member.

**General Findings**: Measure cold-cache and live-run cost.

### Compatibility

**Summary**: The `sources` block is additive and applied to all four layers in step. Older frontends degrade cleanly, and the embedded frontend rules out a version mismatch. The one narrowing is when `body.etag` is served.

**Strengths**: The change is additive. Unknown tier kinds fall back the same way as unknown block kinds. The scheme rules agree. Exhaustive matches and the public-api fixture catch drift. The serde conventions are kept, and the spec example is round-tripped.

**Comments**:
- `set_page_wire.rs:237-241` (minor, medium): the etag contract narrows, and the spec's new wording promises more than the code does.

**General Findings**: An unknown tier kind hides the whole block, not one entry.

### Standards

**Summary**: The PR follows the project's conventions closely: the wording boundary, the type-scale tokens, migration exceptions, landmark patterns and the comment policy. The concerns are accessibility in hover mode, new-tab links, and the naming of the tier payloads.

**Strengths**: Every label is served and in `labels.tsv`. `--size-135` is in both `global.css` and `tokens.ts`. Each px literal is registered as a migration exception. `SourcesBlock` matches the landmark pattern of `ChecklistBlock`. The wire layers are consistent. Comments explain why, not what.

**Comments**:
- `SourcesBlock.tsx:85-88` (major, medium): hover mode relies on each caller to add the screen-reader copy.
- `Mark.tsx:43-44` (minor, medium): keyboard and touch users cannot reach a meaning that shows only on hover.
- `SourcesBlock.tsx:63` (minor, medium): a new-tab link with no warning.
- `corpus/src/set/page.rs:271-274` (suggestion, medium): `TieredSource` and `RejectedTier` are named in two ways.
- `dev_integration_driver.py:168` (suggestion, low): `fakebin` holds argument files, and the constant has no underscore.

**General Findings**: none.
