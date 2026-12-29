---
type: "plan-review"
id: "2026-12-29-PP-1106-parse-each-task-module-once-in-the-rust-cache-rule-analysis-review-1"
title: "Plan Review: Parse Each Task Module Once in the Rust-Cache Rule Analysis Implementation Plan"
date: "2026-12-29T17:51:16+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-29-PP-1106-parse-each-task-module-once-in-the-rust-cache-rule-analysis"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "performance", "standards"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-29T17:57:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Parse Each Task Module Once in the Rust-Cache Rule Analysis Implementation Plan

**Verdict:** REVISE

The design is sound: every memoised fact depends only on source text,
path-dependent resolution stays per root, and dropping the per-root import
graph cache removes a real staleness hole. Three major findings stop it
being ready: the rewritten-in-place guard asserts a `where` string the
rule never produces, the `_imported` rewrite has no guards for the import
forms the existing tests omit, and the memory estimate for retained
syntax trees is an order of magnitude too low.

### Cross-Cutting Themes

- **Memo resets listed by hand in a shared fixture** (flagged by:
  architecture, code-quality, correctness, test-coverage) — the `parses`
  fixture must name every memo, and D2's claim that a missed reset fails
  the one-analysis test does not hold.
- **`import_graph` and `call_graph` follow different cache rules**
  (flagged by: architecture, code-quality, standards).
- **One `ImportStatement` for two import forms** (flagged by: code-quality,
  correctness, architecture) — a sentinel encoding can silently drop
  plain-import edges.
- **Duplicated fixture constant** (flagged by: code-quality, standards) —
  reuse `PROFILE_CONFIG_IN_AN_ARGUMENT_LIST`.
- **cached_property on a frozen dataclass** (flagged by: standards,
  code-quality) — a memo idiom new to the codebase.

### Tradeoff Analysis

- **Retaining trees vs memory**: keeping every syntax tree makes the
  one-parse property simple; not keeping them needs eager facts. The
  tree memory is mostly held by the cached call graph already; measure
  and record rather than redesign.

### Findings

#### Major

- 🟡 **Test Coverage / Correctness**: In-place rewrite guard asserts a `where` the rule never produces
  **Location**: Phase 1, step 6
  The real `where` is `tasks/late.py:1 passes --config profile.release.lto=true`.
- 🟡 **Test Coverage**: No guard tests for import forms the `_imported` rewrite could drop
  **Location**: Phase 2, step 2
  Nested imports, bare relative `from . import` and relative imports in an `__init__.py` are untested.
- 🟡 **Performance**: Cached ASTs are far larger than "a few MB"
  **Location**: Performance Considerations
  One copy of the real trees is tens of MiB.

#### Minor

- 🔵 **Code Quality / Correctness / Architecture**: One `ImportStatement` shape for two import forms
- 🔵 **Code Quality / Standards**: `PROFILE_CONFIG_SOURCE` duplicates an existing constant
- 🔵 **Code Quality / Architecture / Correctness / Test Coverage**: The `parses` fixture lists memos by hand; D2's rationale is wrong
- 🔵 **Code Quality / Architecture / Standards**: `import_graph` pass-through beside a cached `call_graph`
- 🔵 **Architecture**: Shared mutable ASTs rest on an unenforced invariant
- 🔵 **Standards**: cached_property on a frozen dataclass is a second memo idiom
- 🔵 **Test Coverage**: Own-list guard pins one of four functions
- 🔵 **Test Coverage / Correctness**: Phase 1 fixture does not clear `import_graph`
- 🔵 **Performance**: Per-test setup floor unmeasured
- 🔵 **Performance**: cProfile skews the copy share
- 🔵 **Performance**: Four read passes per call remain

#### Suggestions

- 🔵 **Standards / Test Coverage**: `test_module_syntax.py` re-implements the `parses` fixture
- 🔵 **Standards**: Comparison script uses unpinned `python3`
- 🔵 **Performance**: After-timing includes new cold-memo tests
- 🔵 **Performance**: Import graph assembly per call unmeasured
- 🔵 **Code Quality / Architecture**: Two representations of an import in one module

### Strengths

- ✅ Memo keys are exactly the input the facts depend on; nothing mutates a shared tree.
- ✅ Text-derived facts are kept apart from root-derived ones, extending the existing boundary.
- ✅ Every acceptance criterion maps to a test or a measured step; red states are stated.
- ✅ The findings snapshot checks ordered rule and `where`, taken before any change on the same revision.
- ✅ `_unscanned_module_findings` takes the graph it needs, built once per call.
- ✅ The plan follows the house idioms (helper/test pairing, frozen dataclasses, `functools.cache`, `mise run` tasks).

### Recommended Changes

1. **Fix the guard's expected `where` and reuse `PROFILE_CONFIG_IN_AN_ARGUMENT_LIST`** (addresses: where guard, duplicated constant)
2. **Add import-form guards and model two import types** (addresses: import forms, ImportStatement shape)
3. **Measure and record memory; correct the estimate** (addresses: AST memory)
4. **Enrol memos through one `per_source` decorator with one reset; use plain `functools.cache` per fact** (addresses: fixture, D2, cached_property)
5. **Remove the `import_graph` wrapper; justify `call_graph`'s cache** (addresses: cache rules)
6. **Add a tree-immutability guard, parametrise the own-list guard, clear `import_graph` in Phase 1** (addresses: minor test findings)
7. **Time over the before test IDs, record setup/call, record a wall-clock copy share, use the pinned Python** (addresses: measurement findings)

## Per-Lens Results

### Architecture

**Summary**: Fits the structure; small risks in shared mutable trees, split cache policy and fixture coupling. Findings: 2 minor, 2 suggestions.

### Code Quality

**Summary**: Simple and well-factored; small maintainability risks. Findings: 4 minor, 2 suggestions.

### Test Coverage

**Summary**: Every criterion covered; the rewrite guard is wrong and import forms are unguarded. Findings: 2 major, 2 minor, 1 suggestion.

### Correctness

**Summary**: The memo is sound and red/green claims hold, except the rewrite guard. Findings: 1 major, 2 minor, 1 suggestion.

### Performance

**Summary**: Targets the real bottleneck; memory understated and measurement biases. Findings: 1 major, 3 minor, 2 suggestions.

### Standards

**Summary**: Mostly conventional; small departures. Findings: 3 minor, 2 suggestions.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-29T17:57:33+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Test Coverage / Correctness**: In-place rewrite guard asserts a wrong `where` — Resolved
- 🟡 **Test Coverage**: No guards for further import forms — Resolved (three forms traced through `_absolute`/`_with_packages`)
- 🟡 **Performance**: Cached AST memory understated — Resolved (probe figures; RSS recorded in Phase 3)
- 🔵 **Code Quality / Correctness / Architecture**: One `ImportStatement` for two forms — Resolved
- 🔵 **Code Quality / Standards**: Duplicated constant — Resolved
- 🔵 **All four**: Fixture lists memos by hand; D2 wrong — Partially resolved (registry added; D2 still overstated, fixed after the pass)
- 🔵 **Code Quality / Architecture / Standards**: `import_graph` pass-through — Resolved
- 🔵 **Architecture**: Unenforced AST immutability — Resolved (guard test)
- 🔵 **Standards**: cached_property idiom — Resolved
- 🔵 **Test Coverage**: Own-list guard on one function — Resolved
- 🔵 **Test Coverage / Correctness**: Phase 1 fixture missed `import_graph` — Resolved
- 🔵 **Performance**: Setup floor, cProfile bias, read passes, timing bias — Resolved

### New Issues Introduced
- 🟡 **Correctness**: Test IDs with spaces break `pytest $(cat before-ids.txt)` — fixed after the pass (pytest argument file `@path`)
- 🔵 **Architecture / Test Coverage**: D2 overstates how an unenrolled memo is caught — fixed (stated as a convention)
- 🔵 **Code Quality**: Registry test leaks a memo — fixed (registry swapped with monkeypatch)
- 🔵 **Code Quality**: Reset name narrower than its scope — fixed (`forget_per_source_memos`)
- 🔵 **Code Quality**: `import_statements` public — fixed (private)
- 🔵 **Standards**: Private `functools._lru_cache_wrapper` annotation — fixed (stores `cache_clear` callables)
- 🔵 **Standards / Test Coverage**: First red is a collection error — fixed (fixture lands with the module)
- 🔵 **Test Coverage**: Tree guard can snapshot a mutated memo — fixed (fresh parse via `parses`, `include_attributes=True`)
- 🔵 **Performance**: Tree guard cost — noted (duration recorded, hash fallback)
- 🔵 **Test Coverage**: Same-root fix never shown red — accepted (structural removal of the cache; guard pins it)
- 🔵 **Architecture**: Directory conftest depends on rule helpers — accepted

### Assessment
One major (fixed after the pass) and minor findings only, below the
REVISE threshold of three majors. The plan is ready for implementation.
