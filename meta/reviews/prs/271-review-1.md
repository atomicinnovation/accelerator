---
type: "pr-review"
id: "271-review-1"
title: "[PP-994] Index directory doc types as sets and serve each set whole"
date: "2026-11-28T10:10:24+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:271"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "correctness", "test-coverage", "code-quality", "compatibility", "performance", "security", "standards"]
review_number: 1
pr_number: 271
tags: []
last_updated: "2026-11-28T10:10:24+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #271 - [PP-994] Index directory doc types as sets and serve each set whole

**Verdict:** COMMENT

This is a well-designed, carefully tested change. Doc types become declared
data behind a catalogue that is checked at start-up. `corpus::set` is a pure
functional core, and a `ChangeSink` port separates the indexer from SSE, the
activity feed and clusters. The new crates complete every registration step.
No lens found a critical issue. Two correctness bugs in the visualiser's
rescan pipeline should be fixed before merge. Two compatibility gaps leave
upgraded repositories without a way out of the new refusals. The remaining
findings are about structure (`indexer.rs` size, set-placement rules written
three times) and the cost of rescans as sets grow.

### Cross-Cutting Themes

- **The rule that places a path in a set is written three times** (flagged by:
  architecture, code-quality) — `corpus::resolve::set_directory_of`, the
  watcher's `SetDocRoots::admission` and `LocalFileDriver::set_listing` each
  re-derive it. The watcher copy has already drifted: it accepts `classify`
  or `may_contain_members` for any path and calls `path.is_file()`. The set
  doc roots are also built twice (driver and watcher), and `resolved_root`
  duplicates `canonicalise_path_or_ancestor`. Test-coverage adds that the
  watcher's resolved-root admission branch has no test.
- **`indexer.rs` carries too many responsibilities** (flagged by:
  architecture, code-quality, performance) — about 2,500 production lines
  holding the store, nine separately locked maps, the set record model, the
  diff and rename core, the removal ledger and the shared-id rules.
  `changes_between` and `build_records` are the hardest parts to follow, and
  the case-only rename pairing is quadratic.
- **Per-member granularity multiplies whole-corpus rescan cost** (flagged by:
  performance, correctness) — every admitted change still rebuilds the whole
  index, which now includes every member and asset. One SSE event per member
  can overflow the 256-slot hub. The rescan permit is now held through the
  cluster recompute and broadcast. Yet an empty diff skips the recompute and
  wipes the cluster back-fills.
- **Upgrading users have no guided way out of the new refusals** (flagged by:
  compatibility, correctness) — `migrate` refuses an overlapping config before
  running anything, so no repair migration can ever run. Neither the CHANGELOG
  nor the error text says what to move. Doc-type `config path` lookups now
  also refuse absolute and `..` roots, which the configure skill still
  documents as supported. Level-scoped lookups check overlap against defaults
  rather than the effective configuration.
- **A set's address is not stable** (flagged by: architecture,
  compatibility, correctness) — a set's `setId` changes when another set
  gains the same `id`, which breaks existing links. And because uniqueness is
  decided before the directory-name fallback, two sets can still end up with
  the same `setId`, leaving one unreachable.

### Tradeoff Analysis

- **Live-update fidelity vs rescan cost**: per-member events and a full
  rescan give exact, simple semantics, but cost grows with total corpus size.
  Recommendation: keep the semantics, and coalesce events per set on the wire
  as the activity feed already does. A set-scoped refresh can come later,
  behind a benchmark with a large synthetic inventory.
- **Fail-fast overlap refusal vs upgrade path**: refusing early protects the
  index from double counting, but it also blocks the tool that could repair
  the config. Recommendation: let pending migrations run against an
  overlapping config, keep the post-apply check, and ship a repair migration
  for `research_codebase: meta/research`.

### Strengths

- ✅ `DocTypeCatalogue` refuses bad declarations at build time with specific
  `CatalogueError` variants. A test-only set type runs end to end, which shows
  the model is genuinely open for extension.
- ✅ `SetMatcher`, `SlotPattern` and `NamePattern` are small, pure and
  well-named. The dot-prefix and extension-case rules each live in one place.
  Slot patterns refuse `..`, absolute paths and `**`.
- ✅ `ChangeSink`/`ChangeBroadcast` remove the long forwarding chains from the
  watcher. `IndexDiff`/`Change<T>` cover documents and assets with one routine.
  The diff is computed, installed and broadcast under one permit, so events
  leave in rescan order.
- ✅ `IndexMaps::build` runs before any write lock is taken. Assets are listed
  by metadata only and never read. Set context is shared through an `Arc`.
- ✅ Access is tighter overall. `/api/docs` returns 404 for anything
  unindexed in a set doc root, `list_sets` never follows symlinked directories,
  and `/api/sets` never builds a filesystem path from `setId`.
- ✅ The overlap refusal lives in the shared doc-root resolver, so every
  command gets it. The visualiser repeats it after following symlinks.
- ✅ All three new crates complete the "Registering a library crate"
  checklist, and the README documents the new declarations roles. The crate
  lint and pup enforce ADR-0080 together.
- ✅ Tests are unusually thorough. They assert exact payloads, rescan counts
  and activity rows. Characterisation tables pin every built-in fact. The
  boundary test has positive controls and guards against passing vacuously.
- ✅ The frontend accepts responses from older servers, the SSE payload shape
  is unchanged, and every breaking change is in the CHANGELOG.

### General Findings

- 🟡 **Code Quality**: `indexer.rs` has become a god module. Split it along
  the seams this PR introduces (`indexer/set.rs`, `indexer/diff.rs`,
  `indexer/aggregates.rs`). Consider one `RwLock<IndexSnapshot>` in place of
  the nine maps that rely on a lock order written in doc comments.
- 🔵 **Performance**: every watched change still rebuilds the whole index,
  now including every member and asset. Screenshot writes now trigger
  rescans. A set-scoped refresh, or collapsing queued rescans, would bound
  the cost.
- 🔵 **Architecture**: three places walk set directories, each with its own
  dot-prefix and symlink policy. Write the policy down once in `corpus::set`
  or ADR-0077.
- 🔵 **Compatibility**: neither SessionStart hook warns about an overlapping
  configuration. Users first see it as `config path` failures inside skill
  preprocessors.
- 🔵 **Correctness**: a case-only rename of a set directory leaves a
  duplicate activity row, because `record` matches the old root path exactly.
- 🔵 **Correctness**: the kanban PATCH recomputes clusters outside
  `rescan_lock`, so it can overwrite newer clusters with stale ones.
- 🔵 **Test Coverage**: no test covers a set member edited into malformed
  frontmatter (expect `DocInvalid`, no activity row).
- 🔵 **Security**: the write roots now follow the declared `in_kanban` fact.
  A future declaration could widen the PATCH write surface silently.
  Consider refusing `in_kanban` on a set type at assembly.
- 🔵 **Security**: the octocrab trust-roots change is not in this diff (it
  appears to be on the base). It fails closed for host-only CAs, such as
  corporate TLS-inspection roots.
- 🔵 **Compatibility**: a set's `setId` changes when another set gains the
  same `id`, so existing links return 404. Consider keeping the original
  holder on the bare `id`, or returning 300/409 with the candidates.
- 🔵 **Standards**: `corpus` adds `doc_type/mod.rs` and `set.rs` + `set/`
  side by side. Pick one layout. `PP-790`'s re-parenting did not update
  `last_updated`.
- 🔵 **Test Coverage**: the frontend `SetResponse`/`DocTypeSet` types are not
  tied to the server's JSON by any test.

### Additional Findings

- 🔵 `cli/config/src/paths.rs:171` — Level-scoped doc-root lookups check
  overlap against defaults, not the effective layering (correctness)
- 🔵 `cli/visualiser/server/src/indexer.rs:984` — Rescan permit held across
  the cluster recompute, linked counts and broadcast (performance)
- 🔵 `cli/visualiser/server/src/watcher.rs:197` — Per-set debounce clones a
  growing path list on each event and never deduplicates (performance)
- 🔵 `cli/visualiser/server/src/file_driver.rs:349` — Set listing makes serial
  filesystem calls per member on every rescan (performance)
- 🔵 `cli/visualiser/server/src/api/search.rs:123` — Search clones every
  document, members included, before filtering (performance)
- 🔵 `cli/visualiser/server/src/indexer.rs:529` — Case-only rename pairing is
  quadratic (performance)
- 🔵 `cli/visualiser/server/src/server.rs:82` — Catalogue is chosen inside
  `AppState::build`, not injected at the composition root (architecture)
- 🔵 `meta/decisions/ADR-0080-domain-declarations-crates.md:118` — ADR says
  `research` stays free of `corpus`, but it depends on it transitively
  (architecture)
- 🔵 `cli/corpus/src/doc_type/declaration.rs:51` — `DocTypeKey` can be minted
  outside any catalogue (architecture)
- 🔵 `meta/specs/2026-11-24-set-member-api.md:29` — A set's address depends on
  whether another set shares its id (architecture)
- 🔵 `cli/visualiser/server/src/indexer.rs:442` — Indexer module also holds
  the set record model and the diff core (architecture)
- 🔵 `cli/visualiser/server/src/api/docs.rs:115` — Members-only rule enforced
  in the handler on a separately resolved path (security)
- 🔵 `cli/visualiser/server/src/indexer.rs:993` — Phase comments refer to
  folds that moved elsewhere (code-quality)
- 🔵 `cli/visualiser/server/src/indexer.rs:2443` — Two functions apply the
  shared-id rule (code-quality)
- 🔵 `cli/visualiser/server/src/indexer.rs:1560` — `Indexer::all` no longer
  returns everything; `Indexer::set` reads like a setter (code-quality)
- 🔵 `cli/visualiser/server/src/file_driver.rs:149` — `resolved_root`
  duplicates `watcher::canonicalise_path_or_ancestor` (code-quality)
- 🔵 `cli/visualiser/server/src/file_driver.rs:433` — `mtime_ms_of` added but
  three inline copies remain (code-quality)
- 🔵 `cli/visualiser/server/src/file_driver.rs:317` — `set_listing` nests four
  deep and mixes walking, classifying and admitting (code-quality)
- 🔵 `cli/corpus/src/doc_type/declaration.rs:17` — `DocType` declares six
  unexplained bools, two near-synonyms (code-quality)
- 🔵 `cli/visualiser/server/src/api/sets.rs:102` — `set` holds a matcher;
  `SetDocument` name clash; `unwrap_or_default` hides a broken invariant
  (code-quality)
- 🔵 `cli/visualiser/server/src/change_broadcast.rs:173` — Forward-slash path
  serving written three times (code-quality)
- 🔵 `cli/visualiser/server/src/api/search.rs:63` — `slug_lc` now holds a
  search key (code-quality)
- 🔵 `cli/visualiser/server/src/clusters.rs:130` — Fixture field `pl` now
  holds documents by address (code-quality)
- 🔵 `tasks/lint/crate_dependencies.py:443` — `_declarations_rules` branches on
  which role called it (code-quality)
- 🔵 `cli/cli-test-support/src/source_scan.rs:219` — Hand-written Rust lexer
  backs the boundary test (code-quality)
- 🔵 `cli/config/src/paths.rs:103` — CLI compares roots by text and case,
  while the visualiser follows symlinks (compatibility)
- 🔵 `cli/visualiser/server/src/api/library.rs:20` — `templates` can now be
  null, but the frontend type is non-nullable (compatibility)
- 🔵 `cli/visualiser/server/src/indexer.rs:472` — Asset changed in mtime but
  not size is untested (test-coverage)
- 🔵 `cli/visualiser/server/src/activity_feed.rs:123` — Capacity eviction on
  the set-event path is untested (test-coverage)
- 🔵 `cli/visualiser/server/src/watcher.rs:1753` — Ordering test synchronises
  with a sleep (test-coverage)
- 🔵 `cli/visualiser/server/src/watcher.rs:1694` — Exact rescan counts depend
  on writes landing within a 100 ms debounce (test-coverage)
- 🔵 `cli/corpus/src/set/shape.rs:149` — Empty-stem dot guard and
  multi-wildcard segments survive mutation (test-coverage)
- 🔵 `cli/cli-test-support/src/source_scan.rs:8` — `#[cfg(all(test` gate and
  brace-in-char-literal handling untested (test-coverage)
- 🔵 `tasks/lint/crate_dependencies.py:445` — A declarations crate depending
  on its own product domain is untested (test-coverage)
- 🔵 `cli/visualiser/frontend/src/components/ActivityFeed/ActivityFeed.tsx:90`
  — No test checks that non-doc-changed events skip the refetch
  (test-coverage)
- 🔵 `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs:94`
  — String-literal boundary test has no seeded positive control
  (test-coverage)
- 🔵 `cli/visualiser/server/tests/api_sets.rs:470` — Two near-identically
  named ordering tests (test-coverage)
- 🔵 `cli/visualiser/frontend/src/api/types.ts:197` — Set root typed as a
  "Member"; TS names diverge from the server's (standards)
- 🔵 `cli/research-cli/src/topic_set.rs:53` — Catalogue failure reported as
  `SetError::UnreadableConfig` (standards)
- 🔵 `meta/decisions/ADR-0077-generic-set-model-for-directory-doc-types.md:96`
  — ADR prose beyond 80 columns (standards)

---



## Inline Comments

### `cli/visualiser/server/src/change_broadcast.rs:63-65` — Empty-diff rescans wipe the cluster back-fills without recomputing them
**Severity**: major | **Confidence**: high | **Lens**: correctness

🟡 **Correctness**

Every `rescan_with_diff` runs `install()`, which replaces `entries` with freshly built records carrying `completeness: None`, `cluster_key: None` and `linked_count: 0`. `install()` carries nothing forward from the previous entries. This sink only calls `recompute_clusters` (which re-applies those back-fills) when `!diff.is_empty()`.

Empty-diff rescans are routine: a save with unchanged content, a second rescan released by the same burst, a template tier edit, any admitted event whose file did not change. Before this PR the watcher recomputed clusters after every rescan, so this is a regression.

**Impact**: After such an event, kanban cards (which read `completeness` to choose orphan rendering), library listings and `/api/docs` serve wiped cluster data, while `state.clusters` still holds the old clusters. They disagree until a later non-empty change.

**Suggestion**: Either carry `completeness`, `cluster_key` and `linked_count` forward in `install()` for entries whose etag is unchanged, or recompute after every install. The first keeps the recompute skip, which is a worthwhile saving.

---

### `cli/visualiser/server/src/file_driver.rs:425-427` — One I/O error while walking a set fails the whole index build
**Severity**: major | **Confidence**: high | **Lens**: correctness

🟡 **Correctness**

`undotted_entries_of` maps every `symlink_metadata` error to `FileDriverError::Io`. `set_directories_in` and `set_listing` propagate it with `?`, `list_sets` propagates it again, and `build_records` returns any listing error other than `TypeNotConfigured` (`Err(e) => return Err(e)`).

Two ordinary cases trigger it:
- An entry deleted between `read_dir` and `symlink_metadata` (an editor temp file, or a set removed mid-rescan) gives `NotFound`.
- A member-slot directory that cannot be read (for example `findings/` with `EACCES`).

**Impact**: At start-up, `Indexer::build` fails and the server does not start. During a watch, the whole rescan is abandoned, so no change anywhere in the corpus is indexed or broadcast. This contradicts the PR's guarantee that "an unreadable root leaves its own set out, and an unreadable member leaves out only itself".

**Suggestion**: Skip an entry whose `symlink_metadata` returns `NotFound`. In `list_sets`, catch a `set_listing` error per set directory, log it and leave that set out, so a single set's failure never reaches `build_records`.

---

### `cli/migrate/src/lifecycle.rs:52` — Overlapping roots have no migration path, and the up-front guard blocks any future repair migration
**Severity**: major | **Confidence**: high | **Lens**: compatibility

🟡 **Compatibility**

`run_pending` and `run_list` call `ensure_doc_roots_resolve` before reading the ledger. A repository whose existing config overlaps (for example `research_codebase: meta/research`, the case the PR names) cannot run `accelerator migrate` at all, even with nothing pending. Nothing in this PR moves its files or rewrites its config. Because the guard runs before every migration, a future migration written to repair this (as m0004 did for `paths.research`) could never run either.

**Impact**: After upgrading, such users lose `corpus`, `work`, `research`, the visualiser, every skill's doc-path `config path` lookup and `migrate` in one step, and the only fix is manual.

**Suggestion**: Let pending migrations run against an overlapping config, keeping the post-apply check so an overlapping result is never recorded as applied. Then add a migration that rewrites `research_codebase: X` to `X/codebase` and moves the flat `.md` files, as m0004 did. At minimum, make the refusal say exactly what to move.

---

### `cli/config/src/paths.rs:171-177` — `config path <doc key>` now also refuses absolute and `..` doc roots, and this is not documented
**Severity**: major | **Confidence**: high | **Lens**: compatibility

🟡 **Compatibility**

Before this PR, `resolve_with_fallback` returned the configured value unchanged. Every doc-type key now goes through `doc_type_dirs_at`, which returns `ConfigError::Invalid` when *any* doc root is unsafe (absolute, `..`-relative, or containing a tab or newline; see line 76). One absolute `paths.decisions` therefore makes `config path plans`, and every other doc-type lookup, fail with "resolves to an unsafe path".

`skills/config/configure/SKILL.md:589` still says "absolute paths are also supported". The CHANGELOG describes only the overlap refusal for `config path`, and no launcher test covers the unsafe case. Output is also normalised now (`meta/plans/` becomes `meta/plans`).

**Impact**: Repositories that point a doc root outside the project (for example shared ADRs) find that every skill using a `!`-preprocessor `config path` lookup breaks after upgrading, with no warning.

**Suggestion**: For the single-key lookup, refuse only on overlap and keep the old pass-through for unsafe values. Otherwise, add this to the CHANGELOG `### Breaking` entry, update the configure skill, and add a launcher test.

🔵 **Correctness** (same lines): with `level: Some(..)`, `doc_type_dirs_at` fills unset keys with catalogue defaults and checks overlap over that mix. A personal override that is only valid on top of the team configuration is refused, for example team `plans: meta/x/plans` plus personal `notes: meta/plans`. Check overlap on the effective layering, or skip it for level-scoped reads.

---

### `cli/visualiser/server/src/watcher.rs:67-102` — Watcher admission re-implements corpus::resolve::set_directory_of (code-quality, architecture)
**Severity**: major | **Confidence**: high | **Lens**: code-quality, architecture

🟡 **Code Quality**

`SetDocRoots::admission` decides by hand whether a path belongs to a set: it splits off the first segment, refuses dot-prefixed names, probes `!path.is_file()`, then tries `classify || may_contain_members`. `corpus::resolve::set_directory_of(type_relative, EntryKind, matcher)` already makes this decision, and `LocalFileDriver::set_listing` walks the same rules a third time. The copies have already drifted. The corpus version tests `classify` only for files and `may_contain_members` only for directories, while the watcher accepts either for any path. The watcher also does a blocking `is_file()` inside what looks like a pure classifier.

🔵 **Architecture**

The set doc roots are built twice from `(catalogue, doc_paths)` with `resolved_root`: here as `SetDocRoots.roots`, and in `LocalFileDriver.set_roots`. ADR-0077 says every reader decides membership through the shape. Two registries and two rules can drift, for example on dot segments or symlinked roots, with nothing to catch it.

**Suggestion**: Make `set_directory_of` (or a method on `SetMatcher`) the single rule, and decide the `EntryKind` outside `admission`. Build one `SetDocRoot { raw, resolved, matcher }` list in `AppState::build` and give the same value to the driver and the watcher.

---

### `cli/visualiser/server/src/indexer.rs:501-587` — changes_between is long and pairs renames by looking indices up again
**Severity**: major | **Confidence**: high | **Lens**: code-quality

🟡 **Code Quality**

`changes_between` is about 85 lines and does five jobs: index by path, split into changed/added/removed, find case-only renames, rebuild the remaining added and removed lists by index, and sort. `pair_case_only_renames` returns `MemberPath` pairs, so this function has to find each pair's position again with a linear `index_of`, then filter by `renamed_from`/`renamed_to` index sets. The parameter `member_place_of` is also misleading: it receives `IndexEntry::set_placement`, which is `Some` for roots too.

**Impact**: This is the core of live updates. Changing the rename rule, or adding a new kind of change, means re-tracing the index bookkeeping by hand. Performance also notes that the pairing plus `index_of` is quadratic in removed × added.

**Suggestion**: Split it into named steps (`added_changed_removed`, `pair_renames`, `into_changes`). Make the pairing generic over the records, e.g. `pair_case_only_renames<T>(removed, added, place_of) -> (pairs, unpaired_removed, unpaired_added)`, keyed by a lowercased `(set_directory, set_relative_path)` map. Rename `member_place_of` to `set_place_of`.

---

### `cli/visualiser/server/src/indexer.rs:1058-1121` — build_records rebuilds each set from a flat stream with mutable current_set state
**Severity**: major | **Confidence**: high | **Lens**: code-quality

🟡 **Code Quality**

`ReadTarget::of_sets` flattens each `SetListing` into one stream, root first then members. This fold then rebuilds the grouping with a mutable `current_set`: a root resets it, a member reuses the last root's context or is skipped, and the root's assets are pulled back out of `ReadPlace::SetRoot` after `build_entry`. Two near-identical enums sit side by side (`ReadPlace` and `Placement`), and the function as a whole is about 140 lines split by `Phase 1`/`Phase 2` comments. Those comments also refer to "the dedup folds below", which this PR moved into `IndexMaps::build`.

**Impact**: Correctness depends on an ordering invariant that only a comment states ("A set's root comes just before its members"). Changing the listing order or adding concurrency in `of_sets` would silently attach members to the wrong set.

**Suggestion**: Keep sets grouped through the read, e.g. `enum ReadTarget { Flat(..), Set { root, members, assets } }`, with an `index_set(..)` that builds the root's `SetContext` once and maps its members. Extract `enumerate_read_targets` and `read_all` so each phase is named by a function rather than a comment, then drop one of `ReadPlace`/`Placement`.

---

### `cli/visualiser/server/src/change_broadcast.rs:66-74` — One SSE event per member and asset can overflow the 256-slot hub when a large set lands
**Severity**: major | **Confidence**: medium | **Lens**: performance

🟡 **Performance**

`broadcast` emits one `DocChanged` payload for every changed member and every changed asset, in a tight synchronous loop. The production `SseHub` is a `tokio::sync::broadcast` channel with capacity 256 (`server.rs`). An inventory copied in with a few hundred screenshots, a branch checkout, or a case-only rename of a set directory can produce more than 256 events from one rescan. A subscriber that has not drained in time hits `Lagged`, and `api/events.rs` drops those events with only a warning. Each event that does arrive also triggers its own frontend invalidation and refetch.

**Impact**: Large sets can make the live stream lose events (possibly including the root's own `created`) and multiply frontend refetches by the number of members. That is the scenario this PR introduces.

**Suggestion**: Coalesce per set on the wire as the activity feed already does: one set-level event per changed set directory carrying the root path and, optionally, the changed set-relative paths. Keep per-file events for flat documents. Failing that, batch per rescan and size the hub from the expected burst.

---

### `cli/visualiser/server/src/watcher.rs:59` — Watcher admission via the resolved (symlink-followed) set doc root is untested
**Severity**: major | **Confidence**: medium | **Lens**: test-coverage

🟡 **Test Coverage**

`SetDocRoots::new` registers each set doc root twice: as configured and as `resolved_root(raw)`. No test exercises the second entry. The `set_watch_tests` canonicalise their tempdir first, so raw and resolved are the same path, and `sse_e2e.rs` injects event paths built from the same uncanonicalised tempdir it configured. If the `(resolved_root(raw), …)` pair were deleted, every test would still pass. Yet FSEvents reports canonical paths, so a symlinked `meta/` or set doc root would then fall through to `OwnPath`/`Ignored`: screenshot changes would be dropped and member writes debounced per path instead of per set.

**Impact**: Symlinked doc roots are a supported setup (the smoke test mounts fixtures through a symlink), and a regression would show only as missing live updates.

**Suggestion**: Add a `set_watch` test that configures `research_design_inventories` through a symlink, injects an event for the canonical path of `screenshots/b.png`, and asserts a `Created` event and `rescans() == 1`.

---

### `cli/visualiser/server/src/indexer.rs:1577-1583` — Set ids can still collide, making one set unreachable through /api/sets
**Severity**: minor | **Confidence**: medium | **Lens**: correctness

🔵 **Correctness**

`give_shared_set_ids_way_to_set_directories` renames only sets whose frontmatter ids are shared. It does not check the resulting ids against the other sets' ids. A set with no `id` already takes its directory name. For example, `foo/` has no id, so its `setId` is `foo`, and `bar/` has `id: foo`, so its `setId` is also `foo`. The same happens when a renamed set's directory name equals another set's frontmatter id. `Indexer::set` then picks the lexically lowest directory (`min_by(set_directory)`), and the other set can never be fetched. `publish_document_ids` gives both library rows the same `id` too.

**Impact**: One set's member API and library link silently resolve to a different set.

**Suggestion**: Decide uniqueness after the fallbacks: compute every set's candidate id (frontmatter id or directory name), and fall back to the directory name for every candidate held by more than one set. Alternatively, refuse an ambiguous `setId` explicitly. Code Quality also notes that this rule is applied twice (here and in `publish_document_ids`), so one shared helper would fix both.

---

## Per-Lens Results

### Architecture

**Summary**: Architecturally strong. Doc types are declared data in a
catalogue validated at start-up, set shapes are a pure functional core in
`corpus::set`, and the indexer hands changes to a `ChangeSink` port. The new
declarations roles are enforced by the crate lint and pup together. The risks
are a set-placement rule the watcher re-implements, a set doc root list held
twice, a catalogue chosen inside `AppState::build` rather than injected, and an
ADR-0080 claim the crate graph does not bear out.

**Strengths**:
- `DocTypeCatalogue` refuses bad declarations at build time. A test-only set
  type shows the model is open for extension.
- `corpus::set` is pure; `SetMatcher::compiled` is crate-private, so matchers
  come only from the catalogue.
- `ChangeSink`/`IndexDiff` separate the indexer from SSE, the activity feed and
  clusters.
- ADR-0080 roles are enforced in both `crate_dependencies.py` and `pup.ron`.
- The overlap refusal lives in the shared resolver; the visualiser repeats it
  after following symlinks; migrate checks before and after.
- The interim split is acknowledged and tracked in PP-1007.

**Comments**:
- `cli/visualiser/server/src/watcher.rs:67-102` (minor, high) — Watcher
  re-implements the corpus's path-to-set placement rule and keeps its own copy
  of the set doc roots. *(Merged into inline comment.)*
- `cli/visualiser/server/src/server.rs:82-85` (minor, high) — `Config.doc_types`
  is `Option`, `compose.rs` passes `None`, and `AppState::build` falls back to
  `declarations::catalogue()`. Build it in `compose.rs` and make it
  non-optional.
- `meta/decisions/ADR-0080-domain-declarations-crates.md:118-119` (minor,
  high) — `research` depends on `research-declarations`, which depends on
  `corpus`, so `research` is not free of `corpus` at build level. Reword, or
  move the layout constants to a corpus-free location.
- `cli/corpus/src/doc_type/declaration.rs:51-54` (minor, medium) —
  `DocTypeKey::declared` is a public `const fn`, so keys can bypass the
  catalogue's guarantees; consumers silently `filter_map` an `is_set()` key
  with no matcher. Gate it, or add a catalogue-only `SetType` handle.
- `meta/specs/2026-11-24-set-member-api.md:29-31` (minor, medium) — A set's
  address depends on whether another set shares its id. Address by directory
  name and treat `id` as an alias, or state the instability in the spec.
- `cli/visualiser/server/src/indexer.rs:442-445` (suggestion, medium) — Pull
  `IndexDiff`/`changes_between` into `index_diff` and the set records into
  `set_records`.

**General Findings**:
- 🔵 Three places walk set directories (corpus-adapters, file driver,
  watcher), each with its own dot-prefix and symlink policy. Write the policy
  down once.

### Correctness

**Summary**: The set model's core logic is sound: slot matching, case-only
rename pairing, overlap detection, the shape-aware resolver, ordered lock
taking and the per-set debounce. Two significant rescan-pipeline bugs: an
empty-diff rescan wipes the cluster back-fills, and any I/O error while
walking a set aborts the whole index build. Two smaller issues: set ids can
still collide, and level-scoped lookups check overlap against defaults.

**Strengths**:
- `IndexDiff` is computed, installed and handed to the sink under one
  `rescan_lock` permit, so changes go out once and in order.
- `install()` swaps every map under write locks taken in one fixed order.
- `NamePattern` leftmost matching is correct for single-segment globs; the
  dot-prefix and extension rules are consistent across matcher, walk and
  watcher.
- `first_overlap` compares by component, so `meta/plans` and `meta/plansx` are
  accepted.
- `pair_case_only_renames` never pairs one added path twice.

**Comments**:
- `cli/visualiser/server/src/change_broadcast.rs:63-65` (major, high) —
  Empty-diff rescans wipe the cluster back-fills. *(Inline; verified.)*
- `cli/visualiser/server/src/file_driver.rs:425-427` (major, high) — One I/O
  error while walking a set fails the whole index build. *(Inline; verified.)*
- `cli/visualiser/server/src/indexer.rs:1577-1583` (minor, medium) — Set ids
  can still collide. *(Inline.)*
- `cli/config/src/paths.rs:171-176` (minor, medium) — Level-scoped doc-root
  lookups check overlap against defaults. *(Merged into the paths.rs inline
  comment.)*

**General Findings**:
- 🔵 A case-only rename of a set directory leaves a duplicate activity row.
- 🔵 The kanban PATCH recomputes clusters outside `rescan_lock`, so it can
  overwrite newer clusters with stale ones.

### Test Coverage

**Summary**: Unusually thorough tests, asserting behaviour at every layer
with exact payloads, ordered paths, rescan counts and activity rows. The
gaps are narrow. The most notable is that watcher admission through the
resolved (symlink-followed) set doc root is untested. The rest are small
mutation-survivor branches and some timing-sensitive watcher tests.

**Strengths**:
- Overlap refusal is tested at every layer, including symlink aliases.
- Indexer change tests use a recording sink and assert exact path pairs and
  removal-ledger dating.
- Watcher set tests drive the real `ChangeBroadcast` without waiting on the
  OS.
- A test-only set type runs end to end through every API.
- The boundary test has positive controls and a guard against passing
  vacuously.
- Characterisation tables pin every built-in fact.
- The LifecycleIndex and ActivityFeed tests would catch their regressions.

**Comments**:
- `cli/visualiser/server/src/watcher.rs:59` (major, medium) — Resolved-root
  admission untested. *(Inline.)*
- `cli/visualiser/server/src/indexer.rs:472` (minor, high) — An asset changed
  in mtime but not size is never tested.
- `cli/visualiser/server/src/activity_feed.rs:123` (minor, high) — Capacity
  eviction on the set-event path of `record` is untested.
- `cli/visualiser/server/src/watcher.rs:1753` (minor, medium) — The ordering
  test synchronises with a 50 ms sleep and still passes if it is too short.
- `cli/visualiser/server/src/watcher.rs:1694` (minor, low) — Exact rescan
  counts depend on disk writes landing within a 100 ms debounce.
- `cli/corpus/src/set/shape.rs:149` (minor, medium) — The empty-stem dot guard
  (`docs/.md`) and multi-wildcard segments survive mutation.
- `cli/cli-test-support/src/source_scan.rs:8` (minor, medium) — The
  `#[cfg(all(test` gate and brace-in-char-literal handling are untested.
- `tasks/lint/crate_dependencies.py:445` (minor, medium) —
  `research-declarations -> research` and a declarations crate with
  `downstreams` are untested.
- `cli/visualiser/frontend/src/components/ActivityFeed/ActivityFeed.tsx:90`
  (minor, high) — No test checks that non-`doc-changed` events skip the
  refetch.
- `cli/corpus-adapters/tests/doc_type_declarations_are_single_source.rs:94`
  (suggestion, medium) — The string-literal boundary test has no seeded
  positive control.
- `cli/visualiser/server/tests/api_sets.rs:470` (suggestion, medium) — Two
  near-identically named ordering tests; the asset-only one likely does not
  exercise the sort.

**General Findings**:
- 🔵 The frontend `SetResponse`/`DocTypeSet` types are not tied to the
  server's JSON.
- 🔵 No test covers a set member edited into malformed frontmatter.

### Code Quality

**Summary**: The PR moves a lot of behaviour into well-named domain types,
and `ChangeSink`/`ChangeBroadcast` clean up older smells. The maintenance risk
gathers in `indexer.rs` (about 2,500 production lines, nine locked maps),
notably `changes_between` and `build_records`. The set-placement rule is
written three times, and several helpers are duplicated or misleadingly
named.

**Strengths**:
- Declared `DocType` data replaces scattered `match` arms, with specific
  `CatalogueError` variants.
- `SetMatcher`, `SlotPattern`, `NamePattern` and `FilePattern` are small and
  focused.
- `ChangeSink`/`ChangeBroadcast` remove parameters from every watcher
  function.
- `IndexMaps::build` is a pure step, testable without locks.
- `IndexDiff`/`Change<T>` are generic over documents and assets.
- Library phases read declared `library_placement`; `parse_selection_query`
  takes the catalogue as a parameter.

**Comments**:
- `cli/visualiser/server/src/indexer.rs:501-587` (major, high) —
  `changes_between`. *(Inline.)*
- `cli/visualiser/server/src/indexer.rs:1058-1121` (major, high) —
  `build_records`. *(Inline.)*
- `cli/visualiser/server/src/watcher.rs:67-102` (major, high) — Admission
  re-implements `set_directory_of`. *(Inline, merged.)*
- `cli/visualiser/server/src/indexer.rs:993-995` (minor, high) — The phase
  comments refer to folds that moved elsewhere; `READ_CONCURRENCY` comment
  restates the constant.
- `cli/visualiser/server/src/indexer.rs:2443-2491` (minor, medium) — Two
  functions apply the shared-id rule; `set_directory_of` returns a name and
  clashes with the corpus function.
- `cli/visualiser/server/src/indexer.rs:1560-1574` (minor, medium) — `all()`
  no longer returns everything; `set()` reads like a setter.
- `cli/visualiser/server/src/file_driver.rs:149-161` (minor, high) —
  `resolved_root` duplicates `canonicalise_path_or_ancestor`.
- `cli/visualiser/server/src/file_driver.rs:433-439` (minor, high) —
  `mtime_ms_of` added, but three inline copies remain.
- `cli/visualiser/server/src/file_driver.rs:317-380` (minor, medium) —
  `set_listing` nests four deep and mixes walking, classifying and admitting.
- `cli/corpus/src/doc_type/declaration.rs:17-30` (minor, medium) — Six
  unexplained bools; `in_lifecycle` vs `participates_in_lifecycle`.
- `cli/visualiser/server/src/api/sets.rs:102-112` (minor, medium) — `set`
  holds a matcher; wire `SetDocument` clashes with `indexer::SetDocument`;
  `unwrap_or_default` hides a broken invariant.
- `cli/visualiser/server/src/change_broadcast.rs:173-175` (minor, high) —
  Forward-slash path serving written three times.
- `cli/visualiser/server/src/api/search.rs:63-66` (minor, medium) — `slug_lc`
  now holds a search key.
- `cli/visualiser/server/src/clusters.rs:130` (suggestion, high) — Fixture
  field `pl` now holds documents by address.
- `tasks/lint/crate_dependencies.py:443-448` (suggestion, medium) —
  `_declarations_rules` branches on its caller's role.
- `cli/cli-test-support/src/source_scan.rs:219-226` (suggestion, low) — A
  hand-written Rust lexer backs the boundary test; consider `syn`.

**General Findings**:
- 🟡 `indexer.rs` has become a god module; split it into sub-modules, and
  consider one `RwLock<IndexSnapshot>`.
- 🔵 Set-membership rules exist in three places; `SetMatcher` should own them.

### Compatibility

**Summary**: The visualiser API changes are mostly safe: new fields are
optional and normalised, the SSE payload is unchanged, and both changed
responses are in the CHANGELOG. On the CLI side, repositories with
overlapping roots have no automated way out, because `migrate` refuses before
running anything. Doc-type `config path` lookups now also refuse absolute and
`..` roots, undocumented.

**Strengths**:
- `fetch.ts` defaults `set`, `setId` and `setRelativePath` to null.
- SSE `DocChanged`/`DocInvalid` keep their exact shape.
- Every breaking change is in the CHANGELOG.
- A migration that writes an overlapping config is not recorded as applied.
- Wire tokens come from the catalogue and are pinned by characterisation
  tests.
- `/api/docs` returns 404 instead of 500 for directories.

**Comments**:
- `cli/migrate/src/lifecycle.rs:52` (major, high) — No migration path; the
  up-front guard blocks any future repair migration. *(Inline.)*
- `cli/config/src/paths.rs:171-177` (major, medium → verified) — `config path`
  refuses absolute and `..` doc roots. *(Inline; verified against the base.)*
- `CHANGELOG.md:7-15` (minor, high) — The Breaking entry does not tell users
  how to fix an overlap, and neither does the error text.
- `cli/config/src/paths.rs:103-110` (minor, low) — The CLI compares roots by
  text and case, while the visualiser follows symlinks.
- `cli/visualiser/server/src/api/library.rs:20` (minor, low) — `templates` can
  now be null, but the frontend type is non-nullable.

**General Findings**:
- 🔵 Neither SessionStart hook reports an overlapping configuration.
- 🔵 A set's `setId` changes when another set with the same `id` appears.

### Performance

**Summary**: The set model is built with care for cost: assets are never
read, the set context is shared through an `Arc`, the watcher debounces per
set, maps are built before write locks, and an empty diff skips the
recompute. The concerns come from member granularity combined with the
whole-corpus rescan.

**Strengths**:
- Assets are listed from metadata only.
- `SetContext` is shared through an `Arc`.
- The per-set debounce costs one rescan per burst.
- `IndexMaps::build` runs before write locks.
- `ChangeBroadcast` skips the recompute on an empty diff.
- Activity-feed coalescing is bounded at 50 rows.

**Comments**:
- `cli/visualiser/server/src/change_broadcast.rs:66-74` (major, medium) — One
  SSE event per member can overflow the 256-slot hub. *(Inline.)*
- `cli/visualiser/server/src/indexer.rs:984-986` (minor, high) — The rescan
  permit is held across the cluster recompute and broadcast.
- `cli/visualiser/server/src/watcher.rs:197-215` (minor, high) — The per-set
  debounce clones the growing list on each event and never deduplicates.
- `cli/visualiser/server/src/file_driver.rs:349-357` (minor, medium) — Serial
  filesystem calls per member on every rescan.
- `cli/visualiser/server/src/api/search.rs:123` (minor, high) — Search clones
  every document, members included, before filtering.
- `cli/visualiser/server/src/indexer.rs:529-550` (suggestion, medium) —
  Case-only rename pairing is quadratic.

**General Findings**:
- 🔵 Every watched change still rebuilds the whole index, which now includes
  every set member.

### Security

**Summary**: Access is tighter overall. `/api/docs` returns 404 for
anything unindexed in a set doc root, `list_sets` never follows symlinked
directories, members are checked against the doc roots twice, and
`/api/sets` never builds a path from `setId`. The remaining concerns are
low-likelihood defence-in-depth gaps on a localhost server.

**Strengths**:
- `/api/docs` fails closed for set doc roots.
- `undotted_entries_of` uses `symlink_metadata`; symlinked members are checked
  with `path_is_allowed`.
- An escaping set root is refused at the read boundary.
- `setId` never reaches the filesystem; assets expose only size and mtime.
- `refuse_overlapping_doc_roots` compares resolved roots.
- Slot patterns refuse `..`, absolute paths and `**`.
- Write access is not widened today.

**Comments**:
- `cli/visualiser/server/src/api/docs.rs:115-121` (minor, medium) — The
  members-only rule is enforced in the handler on a separately resolved path;
  move it to the driver boundary.

**General Findings**:
- 🔵 Write access now follows a declared `in_kanban` fact, so a future set
  type could widen it silently.
- 🔵 The octocrab trust-roots change is not in this diff; it fails closed for
  host-only CAs.

### Standards

**Summary**: The PR follows the project's conventions closely. All three new
crates complete the "Registering a library crate" checklist, and the README
documents the new roles. The REST additions match the visualiser's
camelCase wire shape and error model. Only small naming mismatches and ADR
reflow artefacts remain.

**Strengths**:
- Full crate registration for all three new crates.
- `tasks/README.md` documents the declarations roles.
- Renames move toward the ubiquitous language (`wire_token`, `DocTypeView`,
  `OnlyKanbanItemsAreWritable`).
- `/api/sets` follows REST conventions; the spec documents 400/404.
- The ADRs match the existing format.
- The CHANGELOG uses the right subsections and style.
- New code comments stay within the comment policy.

**Comments**:
- `cli/visualiser/frontend/src/api/types.ts:197-198` (minor, medium) — The set
  root is typed as a "Member", and the TS names diverge from the server's.
- `cli/research-cli/src/topic_set.rs:53-54` (minor, medium) — A catalogue
  assembly failure is reported as `SetError::UnreadableConfig`.
- `meta/decisions/ADR-0077-generic-set-model-for-directory-doc-types.md:96`
  (suggestion, medium) — ADR prose beyond 80 columns (also ADR-0077:28 and
  ADR-0078:172-173).

**General Findings**:
- 🔵 Two `mod` file layouts were introduced side by side in `corpus`.
- 🔵 PP-790 was re-parented without a `last_updated` bump.

---
*Review generated by /accelerator:review-pr*
