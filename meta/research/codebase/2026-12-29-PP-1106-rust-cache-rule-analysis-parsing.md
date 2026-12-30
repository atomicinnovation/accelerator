---
type: "codebase-research"
id: "2026-12-29-PP-1106-rust-cache-rule-analysis-parsing"
title: "How the rust-cache rule analysis reads, parses and walks task modules"
date: "2026-12-29T17:38:07+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1106"
parent: "work-item:PP-1106"
topic: "How the rust-cache rule analysis reads, parses and walks task modules, and where a per-source memo fits"
tags: ["research", "codebase", "rust-cache-rules", "task-source-scan", "task-call-graph", "test-performance"]
revision: "676f587dfdeceeea63d54f4ca354c218f857403d"
repository: "accelerator"
last_updated: "2026-12-29T17:38:07+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How the rust-cache rule analysis reads, parses and walks task modules

**Date**: 2026-12-29T17:38:07+00:00
**Author**: Toby Clemson
**Git Commit**: 676f587dfdeceeea63d54f4ca354c218f857403d (main at #366 plus
the PP-1106 work item)
**Branch**: workspace `opt-rust-cache-rules`
**Repository**: accelerator

## Research Question

For PP-1106: how does the rust-cache rule analysis
(`tests/unit/tasks/rust_cache_rules.py` and the helpers
`task_source_scan.py`, `task_call_graph.py`, `mise_task_graph.py`) read,
parse and walk the `tasks/` modules? What are every parse site and its
consumers, the existing caches, how `test_rust_cache_workflow.py` copies
and breaks repositories, how other tests use the helpers, and where does a
per-source memo fit?

## Summary

- One `rust_cache_findings` call over the real repository parses **2,296**
  module sources: 383 each in `environment_assignments`,
  `build_environment_merges`, `config_overrides`, `_Namespace.of` (call
  graph) and `_imported` (import graph), and 381 in `cargo_invocations`
  (measured with a counting `ast.parse`, below). A second call in the same
  process still parses **1,530**: the four `task_source_scan` functions
  have no memo, and only `import_graph(root)` and `call_graph(root)` are
  cached, by root path.
- Every `task_source_scan` entry point is a pure function of its `source`
  string. Nothing mutates an AST. So a memo keyed on source text is sound,
  and shared trees are safe.
- A throwaway probe that only wrapped the four scan functions in
  `functools.cache` cut a warm real-repository call from 2.87 s to
  **0.06 s**. A call over a fresh copied root then took **0.73 s**, of
  which 0.64 s is `import_graph` re-parsing and re-walking all 383 modules
  for the new root. Copying `tasks/` takes **0.07 s**. With import facts
  also keyed on source, a copied-root call should fall to roughly the warm
  figure, so the copy is not a material cost.
- Baseline: `test_rust_cache_workflow.py` plus
  `shared/test_job_cache_prefix.py` ran 183 tests in **106.5 s** locally;
  the slowest cases are 2.4–4.2 s each, all `rust_cache_findings` calls.
- `import_graph(root)` being cached per root is a latent staleness hazard:
  a module rewritten at the same root after a first call would be served
  the old graph. No test does that today, because each test has a fresh
  `tmp_path`. Building the graph per call from per-source facts removes the
  hazard.

## Detailed Findings

### Where modules are read

- `rust_cache_rules.task_modules(root)`
  (`tests/unit/tasks/rust_cache_rules.py:751-753`) yields
  `(relative, path.read_text())` over sorted `tasks/**/*.py`. It is called
  separately by `_settings_in_task_modules` (:452),
  `_cargo_calls_outside_the_helper` (:510) and
  `fingerprinted_config_findings` (:724), so each call reads every file
  three times. Reading is cheap; the parsing that follows is not.
- `task_call_graph._modules(root)` (`task_call_graph.py:210-214`) maps
  module names to paths; `ImportGraph.of` (:25-33) and `CallGraph.of`
  (:71-86) read each path themselves.

### Parse sites (all `ast.parse`)

| Site | File:line | Per real-repo call | Derived facts |
|---|---|---|---|
| `environment_assignments` | `task_source_scan.py:26-33` | 383 | `EnvironmentAssignment(variable, line)` via `_assigned_names`, `_module_string_constants` |
| `build_environment_merges` | `task_source_scan.py:36-42` | 383 | line numbers of `parse_build_environment(...)` calls |
| `cargo_invocations` | `task_source_scan.py:51-64` | 381 (skips `tasks/shared/cargo.py` and `tasks.measure`) | `CargoInvocation(text, line)` |
| `config_overrides` | `task_source_scan.py:251-260` | 383 | `ConfigOverride(value, line, command)` from three walks |
| `_Namespace.of` | `task_call_graph.py:132-145` | 383 (once per session, `REPO_ROOT` only) | top-level function defs and import bindings; bindings depend on the module's package |
| `_imported` | `task_call_graph.py:222-237` | 383 per distinct root | imported module names, resolved against the module's package and the root's module set |

`cargo_output_readers.py:67` also parses, but is unrelated to these rules.

Each scan function walks the whole tree several times (`_docstrings`,
`_f_string_parts`, `_assigned_names`, the three `_overrides_in_*` walks).
The regression analysis measured 3.66 M `ast.walk` nodes per call.

### What depends on the path, and what only on the source

- Path-independent (a function of the source text alone): all four scan
  functions' outputs; the parsed tree; a module's top-level function
  definitions; its raw import statements (`ast.Import` names,
  `ast.ImportFrom` module/level/names).
- Path-dependent: the module name (`_module_name`, from the relative
  path); its package, which `_absolute` uses to resolve relative imports
  and `_bindings` uses for bindings; the set of modules under a root,
  which `_with_packages` filters against; and every finding's `where`
  (`f"{relative}:{line}"`), which the rules build from the relative path
  and the fact's line.

So the per-source memo can hold the tree and the scan facts; path
resolution and graph assembly stay per root.

### Existing caches

- `task_call_graph.import_graph(root)` — `@functools.cache` (:46-48). Only
  caller: `rust_cache_rules._unscanned_module_findings` (:525), once per
  cached job per call. Roots seen: `REPO_ROOT`, each test's
  `tmp_path / "repository"` copy, and `MinimalRepository`'s `tmp_path`.
- `task_call_graph.call_graph(root)` — `@functools.cache` (:104-106).
  Callers: `_task_reaches` (:117-122) with `REPO_ROOT` only, and
  `tests/unit/tasks/test_build.py:1154` with the real repository root. So
  it is built once per session already; it parses 383 modules that the
  scan functions also parse.
- `mise_task_graph` — four zero-argument `@functools.cache` functions
  (`_mise_tasks`, `task_graph`, `_run_lines`, `_tasks_by_module`,
  `mise_task_graph.py:18-55`), session-wide and never cleared. Not parse
  sites.
- Reset pattern: the autouse `outside_a_ci_cache_job` fixture in
  `tests/unit/tasks/conftest.py:35-51` calls `cache_clear()` on
  `cargo_metadata.resolved_dependencies` and `cargo.default_guard`.
  Nothing clears `import_graph` or `call_graph`.

### How `test_rust_cache_workflow.py` breaks repositories

- `wf` (:49-51) loads `.github/workflows/main.yml` fresh per test;
  `repository` (:54-56) is `Repository.at(REPO_ROOT)`.
- `_copied_repository` (:278-291) copies `tasks/` (ignoring
  `__pycache__`), `mise.toml` and the `cli/` manifests into
  `tmp_path / "repository"`.
- `_appended_to_a_task_module` (:294-303) appends source to one module
  (default `tasks/build.py`) in the copy; `_rewritten_mise_toml`
  (:306-315) rewrites `mise.toml` in the copy. 17 `RULE_FIXTURES` entries
  use these two; the other fixtures change only the workflow or
  `job_pins` and run over the real root.
- `test_each_fixture_reports_only_the_rule_it_breaks` (:731-741) asserts
  only the set of rules fired, not the `where` text or count.
  `test_the_workflow_and_tasks_break_no_rust_cache_rule` (:727-728) and
  `test_a_cargo_variable_in_a_job_env_block_breaks_no_rule` (:744-751)
  assert `== []`.
- `MinimalRepository` (:834-866) builds a tiny repository in `tmp_path`;
  `task()` (:861-862) writes a module after construction, then
  `findings()` or `rust_cache_findings` runs. Used by
  `test_each_fingerprinted_config_breaks_only_its_rule_where_it_is`
  (:877-890), the canary admission tests (:922-1018) and others.
- `test_the_canarys_admitted_override_covers_its_one_use_in_tasks`
  (:763-775) calls `config_overrides` over `task_modules(REPO_ROOT)`.

### Other users of the helpers

- `test_task_source_scan.py` calls the four scan functions on literal
  sources and compares with `==` against **lists** (for example :80
  `== [3, 4]`, :351 `== []`). A memo must keep returning lists equal to
  today's, and no caller mutates a returned list.
- `test_task_call_graph.py` calls `ImportGraph.of(root)` and
  `CallGraph.of(root)` directly on per-test `tmp_path` trees (:21-28,
  :87-94), bypassing the cached wrappers, and `reaches_run_cargo` on real
  tasks (:230-247).
- `test_build.py:1154` uses `call_graph(_REPO_ROOT)`.
- `shared/test_job_cache_prefix.py:17` imports only
  `VERIFIED_RUST_CACHE_COMMIT`.

### Idioms to follow

- Observing a memo: `tests/unit/tasks/shared/test_cargo_metadata.py:50-66`
  clears the cache, records calls through a monkeypatched collaborator,
  calls twice and asserts `len(calls) == 1`.
- Wrapping a real function to count it:
  `shared/build_measurement/test_build_runner.py:295-304` keeps
  `real_popen` and monkeypatches a wrapper; `test_dev_binary_claims.py:156-163`
  uses `mocker.spy(...)` with a "copied once" test name.
- Helper modules are domain nouns without a `test_` prefix, each with
  frozen dataclass value objects and a `test_<helper>.py`; graph types use
  a `@classmethod of(cls, root) -> Self` plus a lower-case cached wrapper.

## Measurements

Counting `ast.parse` by calling function over two
`rust_cache_findings(wf, Repository.at(REPO_ROOT))` calls in one process
(script `profile_parse.py` in the session scratchpad):

```
call 1: 5.18s findings=0 parses=2296  (383 x 5 sites, 381 cargo_invocations)
call 2: 2.87s findings=0 parses=1530  (the four task_source_scan sites)
```

Throwaway probe wrapping only the four scan functions in `functools.cache`
(`probe_memo.py`):

```
real call 1: 2.74s   real call 2: 0.06s   real call 3: 0.05s
copytree: 0.07s
copied-root call (import graph rebuilt): 0.73s, 0.64s of it in import_graph
```

Baseline test run (`mise exec -- uv run pytest
tests/unit/tasks/test_rust_cache_workflow.py
tests/unit/tasks/shared/test_job_cache_prefix.py -q --durations=15`):
183 passed in 106.52 s; slowest case 4.21 s
(`a-build-environment-merge-outside-test-unit-cli`).

## Code References

- `tests/unit/tasks/rust_cache_rules.py:192-219` — `rust_cache_findings`, the rule list
- `tests/unit/tasks/rust_cache_rules.py:452-467` — `_settings_in_task_modules`
- `tests/unit/tasks/rust_cache_rules.py:507-532` — `_cargo_calls_outside_the_helper`, `_unscanned_module_findings`
- `tests/unit/tasks/rust_cache_rules.py:721-753` — `fingerprinted_config_findings`, `task_modules`
- `tests/unit/tasks/task_source_scan.py:26-64,251-260` — the four parse sites
- `tests/unit/tasks/task_call_graph.py:14-48` — `ImportGraph`, `import_graph`
- `tests/unit/tasks/task_call_graph.py:61-145` — `CallGraph`, `call_graph`, `_Namespace.of`
- `tests/unit/tasks/task_call_graph.py:210-237` — `_modules`, `_imported`
- `tests/unit/tasks/test_rust_cache_workflow.py:278-315` — copying breakages
- `tests/unit/tasks/test_rust_cache_workflow.py:834-870` — `MinimalRepository`
- `tests/unit/tasks/conftest.py:35-51` — autouse cache reset idiom
- `tests/unit/tasks/shared/test_cargo_metadata.py:50-66` — memo observation idiom

## Architecture Insights

- The scan layer is already shaped as pure functions of source text, and
  the rules layer attaches paths. The memo seam is therefore one level
  below the scan functions: a per-source "module facts" value computed once
  from one parse, from which each public scan function returns a fresh
  list.
- The graph layer mixes both kinds of input. Separating "facts of a
  source" (tree, function definitions, raw imports) from "resolution under
  a root" (module names, packages, module set) lets `ImportGraph.of` and
  `CallGraph.of` rebuild per root without parsing.
- Keying on source text rather than path plus hash suffices because the
  memoised facts carry no path; the rule attaches the path per root.

## Historical Context

- `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
  introduced the rust-cache rules and the scan helpers.
- `meta/plans/2026-12-26-PP-1022-redesign-release-guard.md` added the
  fingerprinted-config rule and the canary admission (#358), the cost this
  item removes.
- `meta/plans/2026-11-15-PP-956-parallelise-the-serial-test-suites.md` —
  test-suite parallelism; relevant to the per-process memo assumption.
- `meta/plans/2026-11-18-PP-957-build-the-vcs-test-fixtures-once-per-test-run.md`
  — a precedent for building expensive test inputs once per run.

## Related Research

- `meta/research/codebase/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
- `meta/research/codebase/2026-12-25-PP-1022-release-guard-redesign-candidates.md`

## Open Questions

- None blocking. The plan must choose whether `import_graph` stays a
  per-root cache (cheap once facts are memoised, but stale on a same-root
  rewrite) or is assembled per call; per call is the sound choice for the
  same-path criterion.
