---
type: "pr-review"
id: "374-review-1"
title: "[PP-1106] Parse each task module once when analysing the rust-cache rules"
date: "2026-12-29T22:24:22+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:374"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "performance"]
review_number: 1
pr_number: 374
tags: ["build-system", "testing", "performance", "rust-cache-rules"]
last_updated: "2026-12-29T22:24:22+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #374 - [PP-1106] Parse each task module once when analysing the rust-cache rules

**Verdict:** COMMENT

The change is a clean, well-measured optimisation. Every fact that depends only on source text is memoised on that text, everything that depends on location stays per root, and a new test pins each invariant. The correctness lens found nothing to flag, and noted that dropping the per-root `import_graph` cache fixes a latent stale-graph bug. The remaining findings are all minor or suggestions: how the analysis caches are reset, some repeated wrapper shape and naming, a few test assertions that could be tighter, and the cost of the new cold-start guard tests.

### Cross-Cutting Themes

- **Cache reset is split across two mechanisms** (flagged by: architecture, code-quality, performance). The `parses` fixture clears the `per_source` registry and also `call_graph`'s own `functools.cache` by name. Separately, it clears both for every test that uses it, even tests that only need a parse counter.
- **Each scan repeats the fresh-list wrapper by hand** (flagged by: architecture, code-quality). Each of the four scans pairs a public `list(...)` function with a private `@per_source` function that returns a tuple.
- **The shared mutable syntax trees are guarded only by a test** (flagged by: code-quality, test-coverage, performance). The guard runs over the clean real repository only, and starts cold.

### Tradeoff Analysis

- **Performance vs test isolation**: the `parses` fixture starts every test from empty memos, so each test is independent of the order tests run in. The cost is a full cold analysis (about 1.8 s) in each test that uses it, and the file goes from 8.67 s to 17.22 s with the new tests. Only the cold parse-count test needs empty memos. A count-only fixture would recover most of that time without making the tests depend on their order.

### Strengths

- ✅ The split follows a real domain seam. Facts that are a pure function of source text are memoised by source, while module names, relative-import anchors and a finding's `where` stay keyed by path. Tests pin both sides, including identical sources at two paths and in two packages.
- ✅ Every parse goes through one `syntax_tree`, so the source scans, the import graph and the call graph all share one tree per source.
- ✅ Cached results are tuples of frozen dataclasses, and the public functions still return fresh lists. No caller can corrupt shared state, and no caller's signature changed.
- ✅ The per-root `import_graph` cache is gone. A graph built once per call and passed explicitly replaces a hidden lookup, and fixes staleness when a module is rewritten in place.
- ✅ The parse-count tests compare an exact `Counter` taken at the real `ast.parse` boundary, so an extra parse and a skipped parse both fail.
- ✅ The work was measured carefully: medians with the machine load recorded, RSS, `--durations`, and the copy share by both wall clock and cProfile.

### General Findings

- 🔵 **Code Quality**: A mutable syntax tree is shared across the whole session, and only a test protects it. `syntax_tree` returns one shared `ast.Module` per source, and nothing in its name or type says the tree must not be changed. A future rule that changes a tree in place (`ast.fix_missing_locations`, a `NodeTransformer`) would corrupt every later analysis. Consider stating the contract in the name, and pointing a rule that needs to transform a tree at `copy.deepcopy`.
- 🔵 **Performance**: The session-lifetime memos grow with every distinct fixture source. Each `@per_source` memo is unbounded and keeps every one-off source written by the `minimal` and copy fixtures. +58 MiB is within the accepted ~80 MiB; re-measure if many more source-writing fixtures are added.
- 🔵 **Test Coverage**: The findings-equivalence comparison was a one-off snapshot, not a committed test. No action is needed for this PR. If the open "same order" criterion is settled in favour of order mattering, add a deterministic ordering assertion for the multi-task cases then.

### Additional Findings

- 🔵 `tests/unit/tasks/rust_cache_rules.py:196`: the import graph is now rebuilt on every analysis, including analyses of the unchanged real repository; profile before changing anything (performance)
- 🔵 `tests/unit/tasks/test_rust_cache_workflow.py:965`: the tree-mutation guard covers only the clean real-repository analysis (test-coverage)

---
*Review generated by /review-pr*

## Inline Comments

### `tests/unit/tasks/conftest.py:95-97` — Two cache lifecycles must be cleared separately
**Severity**: minor | **Confidence**: medium | **Lens**: architecture, code-quality

🔵 **Architecture / Code Quality**

The `parses` fixture has to know about two separate cache mechanisms. The per-source memos enrol themselves in `module_syntax`'s registry and clear through `forget_per_source_memos()`. The per-root `call_graph` `functools.cache` sits outside that registry, so the shared conftest imports it and clears it by name.

**Impact**: A future per-root or per-session analysis cache that is not added here would be missed silently. Parse counts would then depend on the order tests run in, not on behaviour.

**Suggestion**: Give the analysis one forgetting point that covers every cache it owns. For example, enrol `call_graph.cache_clear` in the same registry, or expose a single `forget_analysis_memos()`, so the fixture makes one call.

---

### `tests/unit/tasks/conftest.py:95-97` — `parses` forces a cold full analysis in tests that only need a parse counter
**Severity**: minor | **Confidence**: high | **Lens**: performance

🔵 **Performance**

`parses` always empties every memo and the call-graph cache. Each test that uses it with the real `repository` therefore re-parses all ~383 modules (about 1.8 s). Of those tests, only `test_one_analysis_parses_each_module_source_once` needs empty memos. The second-analysis and copy tests run an analysis first and then call `parses.clear()`. The tree-integrity guard counts nothing.

**Impact**: The plan's figures show the seven new tests take the file from 8.67 s to 17.22 s, which gives back part of the saving.

**Suggestion**: Split the fixture into a count-only fixture and a cold-start one, and use the cold-start fixture only where a cold parse count is asserted.

---

### `tests/unit/tasks/test_module_syntax.py:19-32` — 'Forgets every one' is checked with only one registered memo
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

🔵 **Test Coverage**

`test_forgetting_per_source_memos_forgets_every_one` registers a single `per_source` function. A `forget_per_source_memos` that cleared only the first, or only the last, registered memo would still pass.

**Impact**: This function is what keeps the `parses` tests independent of the order tests run in, so a partial clear would surface elsewhere as failures that depend on that order.

**Suggestion**: Register two `per_source` functions, call both, forget, call both again, and assert that both recomputed.

---

### `tests/unit/tasks/test_rust_cache_workflow.py:943-948` — Loose `assert findings` plus `all(...)` where an exact expectation is available
**Severity**: minor | **Confidence**: medium | **Lens**: test-coverage

🔵 **Test Coverage**

`test_a_module_rewritten_to_reach_the_unscanned_one_is_seen_in_place` asserts only that some findings exist and that each one mentions `reaches tasks.measure`. Its sibling test pins the exact `(rule, where)` list.

**Impact**: A dropped or duplicated finding, or a wrong `where` prefix that still contains the substring, would pass.

**Suggestion**: Assert the exact list of `(finding.rule, finding.where)` the minimal repository yields.

---

### `tests/unit/tasks/test_rust_cache_workflow.py:965-976` — Tree-integrity guard re-parses everything cold and dumps every tree twice
**Severity**: minor | **Confidence**: medium | **Lens**: performance

🔵 **Performance**

This test takes `parses`, so it starts from empty memos. It then runs `ast.dump(..., include_attributes=True)` over every module tree both before and after the analysis.

**Impact**: It is likely one of the most expensive of the new tests, although the guard needs neither empty memos nor a counter.

**Suggestion**: Drop `parses` from this test, or use a count-only fixture, then check its cost with `--durations`.

---

### `tests/unit/tasks/task_call_graph.py:218-230` — Import statements now have two separate interpretations
**Severity**: minor | **Confidence**: medium | **Lens**: architecture

🔵 **Architecture**

`ModuleImport`/`FromImport` model import statements, but only `ImportGraph` uses them. `_Namespace`/`_bindings` still match raw `ast.Import`/`ast.ImportFrom` nodes over `tree.body` for the call graph. The model cannot serve that path, because it drops `asname` and does not record whether an import is at module level.

**Impact**: A change to how imports resolve has to be made in two places, and the two graphs can quietly disagree.

**Suggestion**: Consider making `ImportStatement` the single source of import facts. Carry each alias's bound name and a module-level flag on it, so `_bindings` can derive from it.

---

### `tests/unit/tasks/task_source_scan.py:28-35` — Fresh-list boundary is repeated by hand for each scan
**Severity**: suggestion | **Confidence**: medium | **Lens**: architecture, code-quality

🔵 **Architecture / Code Quality**

Each of the four scans now has the same pair: a public `return list(_x(source))` and a private `@per_source` function that returns a tuple. The rule that cached results are immutable and each caller gets a fresh copy is restated by hand each time.

**Impact**: A fifth scan could memoise a mutable result directly, and the pairs double the names a reader has to scan.

**Suggestion**: Optionally fold the copy into the memoisation, for example a `per_source` variant that hands back a fresh list. If leaving the existing assertions unchanged was the reason for this shape, the current shape is a reasonable tradeoff.

---

### `tests/unit/tasks/module_syntax.py:5-14` — `_SOURCE_MEMOS` holds forgetters, not memos
**Severity**: suggestion | **Confidence**: medium | **Lens**: code-quality

🔵 **Code Quality**

`_SOURCE_MEMOS` is typed `list[Callable[[], None]]` and holds each memo's `cache_clear`, not the memo. `for forget in _SOURCE_MEMOS` shows the mismatch.

**Suggestion**: Name the registry after what it holds, or store the memos and call `memo.cache_clear()`.

---

### `tests/unit/tasks/task_call_graph.py:218-230` — Internal import value types are public, unlike their sibling internals
**Severity**: suggestion | **Confidence**: medium | **Lens**: code-quality

🔵 **Code Quality**

`ModuleImport`, `FromImport` and `ImportStatement` are used only by the private `_import_statements` and `_imported`. This module's other internals use the underscore convention: `_Namespace`, `_Resolver`, `_Definition`.

**Suggestion**: Rename them with a leading underscore to match.

---

### `tests/unit/tasks/task_call_graph.py:254-257` — Package-of-module derivation is duplicated
**Severity**: suggestion | **Confidence**: medium | **Lens**: code-quality

🔵 **Code Quality**

`module if path.name == "__init__.py" else module.rpartition(".")[0]` appears in both `_imported` and `_Namespace.of`. These are the two path-dependent steps on either side of the per-source memos.

**Impact**: If the rule for anchoring relative imports changes, both copies must change together, or the two graphs will disagree.

**Suggestion**: Extract a named `_package_of(module, path)` and use it in both places.

---

## Per-Lens Results

### Architecture

**Summary**: The PR draws a clean functional-core split. Path-free facts are cached by source text, and location-dependent facts stay per root. It also fixes the stale per-root `import_graph` cache. Its remaining concerns are small: cache lifecycles run through two mechanisms, and import statements have two separate interpretations.

**Comments**: `conftest.py:96-97` two cache lifecycles (minor, medium); `task_call_graph.py:218-230` two interpretations of imports (minor, medium); `task_source_scan.py:28-29` fresh-list boundary repeated by hand (suggestion, low).

**General Findings**: none.

### Code Quality

**Summary**: Small and readable. Parsing happens in one place, and memoisation goes through one decorator. All remaining concerns are minor.

**Comments**: `conftest.py:95-97` the fixture knows two cache mechanisms (minor, medium); `module_syntax.py:5-14` `_SOURCE_MEMOS` naming (suggestion, medium); `task_source_scan.py:28-35` four wrapper pairs (suggestion, low); `module_syntax.py:25-27` shared mutable tree guarded only by a test (minor, medium; outside the diff's line range, so moved to General Findings); `task_call_graph.py:218-230` public internal types (suggestion, medium); `task_call_graph.py:254-257` package derivation duplicated (suggestion, medium).

**General Findings**: none beyond the moved comment.

### Test Coverage

**Summary**: Well test-driven, with exact `Counter` parse assertions and path-versus-source invariants pinned by tests. A few gaps remain: one assertion is loose, the "every memo" test registers only one memo, and the tree guard covers only a clean repository.

**Comments**: `test_module_syntax.py:19-32` registers one memo only (minor, high); `test_rust_cache_workflow.py:943-948` loose assertion (minor, medium); `test_rust_cache_workflow.py:965` tree guard covers only the clean repository (suggestion, low; deferred).

**General Findings**: the findings snapshot was a one-off comparison and is not committed (suggestion).

### Correctness

**Summary**: The memoisation is sound. Every memoised fact is a pure function of the source text, the results are deeply immutable, and logic that compares nodes by identity stays consistent on the shared trees. Removing the per-root `import_graph` cache fixes a latent staleness bug.

**Comments**: none. **General Findings**: none.

### Performance

**Summary**: Achieves its goal (104.94 s to 8.67 s, +58 MiB RSS). The main remaining cost is the new guard tests, which start cold.

**Comments**: `conftest.py:95-97` cold analysis in tests that only count parses (minor, high); `test_rust_cache_workflow.py:965-976` the tree guard starts cold and dumps every tree twice (minor, medium); `rust_cache_rules.py:196` import graph rebuilt on every call (suggestion, low; deferred).

**General Findings**: session-lifetime memos grow with each distinct source (suggestion).

---
*Review generated by /accelerator:review-pr*
