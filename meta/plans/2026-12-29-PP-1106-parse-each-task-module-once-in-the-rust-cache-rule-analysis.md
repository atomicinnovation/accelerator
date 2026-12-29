---
type: "plan"
id: "2026-12-29-PP-1106-parse-each-task-module-once-in-the-rust-cache-rule-analysis"
title: "Parse Each Task Module Once in the Rust-Cache Rule Analysis Implementation Plan"
date: "2026-12-29T17:41:32+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1106"
parent: "work-item:PP-1106"
derived_from: ["codebase-research:2026-12-29-PP-1106-rust-cache-rule-analysis-parsing"]
reviewer: "Toby Clemson"
tags: ["build-system", "testing", "performance", "rust-cache-rules"]
revision: "1ebaba84295812369a7e129e0832ef9d470dede8"
repository: "accelerator"
last_updated: "2026-12-29T23:13:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Parse Each Task Module Once in the Rust-Cache Rule Analysis Implementation Plan

## Overview

`rust_cache_findings` parses every `tasks/**/*.py` module six times per
call, and parses most of them again on every later call, so each of the
~180 tests in `test_rust_cache_workflow.py` pays 2–4 s for an analysis
whose inputs barely change. This plan makes the rule analysis parse each
module source once per test session and reuse what it learnt — the
syntax tree, the scan facts and the import statements, all keyed on the
source text — while paths, module names and the graphs stay per
repository root. The rules check exactly what they check today, which a
before/after snapshot of every findings list proves.

## Current State Analysis

From `meta/research/codebase/2026-12-29-PP-1106-rust-cache-rule-analysis-parsing.md`:

- One call over the real repository makes **2,296** `ast.parse` calls: 383
  each in `environment_assignments`, `build_environment_merges`,
  `config_overrides` (`task_source_scan.py:26-42,251-260`),
  `_Namespace.of` (`task_call_graph.py:132-145`) and `_imported`
  (`task_call_graph.py:222-237`), and 381 in `cargo_invocations`
  (`task_source_scan.py:51-64`). A second call still makes **1,530**: the
  scan functions have no memo.
- `import_graph(root)` and `call_graph(root)` are `functools.cache`d per
  root path (`task_call_graph.py:46-48,104-106`). Each copied repository
  is a new root, so its import graph re-parses all 383 modules (0.64 s).
  The same cache would serve a stale graph if a module were rewritten at
  the same root; no test does that today.
- `_unscanned_module_findings` (`rust_cache_rules.py:522-532`) fetches
  the import graph once per cached job, ten times per call.
- Every scan function is a pure function of its source string, and nothing
  mutates an AST, so a memo keyed on source text is sound. Callers compare
  the results with `==` against lists (`test_task_source_scan.py:80,351`)
  and none mutates them.
- A throwaway probe memoising only the four scan functions cut a warm
  real-repository call from 2.87 s to 0.06 s; a copied-root call was then
  0.73 s, nearly all of it the import graph. Copying `tasks/` takes 0.07 s.
- Local baseline: `test_rust_cache_workflow.py` +
  `shared/test_job_cache_prefix.py`, 183 tests in 106.5 s.

## Desired End State

- Within one pytest process, each distinct module source text is parsed
  once, however many repositories, rules and calls read it.
- A module whose text is new — in a copy, or rewritten in place — is
  parsed and analysed afresh, so a fixture's breakage is always seen.
- `rust_cache_findings` reports the same findings, rule and `where`, in any
  order, for every existing case. The order on the base already depends on
  Python's hash seed: 8 of 141 multi-task cases differ in order between
  runs of unchanged code.
- `test_rust_cache_workflow.py`'s session time is at most 40% of today's
  (the probe suggests nearer 10–15%).

Verify with the parse-count tests below, the findings snapshot comparison
and the timing medians in Phase 3.

### Key Discoveries:

- The scan layer already separates "facts of a source" from "where the
  source lives": `rust_cache_rules` attaches `f"{relative}:{line}"` itself
  (`rust_cache_rules.py:463-466,516-518,723-727`).
- The graph layer mixes the two: module names, packages and the module set
  come from the root (`_modules`, `_absolute`, `_with_packages`,
  `task_call_graph.py:210-253`); the tree, the function definitions and
  the raw import statements come from the text.
- Memo idiom: `functools.cache` on a module-level function, reset with
  `cache_clear()` in a fixture (`tests/unit/tasks/conftest.py:35-51`);
  observing a memo by counting a wrapped collaborator
  (`shared/test_cargo_metadata.py:50-66`).
- Helper modules in `tests/unit/tasks/` are domain nouns with frozen
  dataclass value objects and a matching `test_<helper>.py`.

## What We're NOT Doing

- Speeding up `shutil.copytree` in the fixtures. Its share is recorded in
  Phase 3; above 50% it becomes a follow-up work item.
- Running the fixtures against a `MinimalRepository`-style repository
  instead of a full copy.
- Parallelising `test:unit:tasks`.
- Changing what any rule checks, adding rules, or removing fixture cases.
- Changing `reaches_run_cargo`/`reaches_annotate`, which read the real
  repository's call graph whatever repository a rule is given; that is
  today's behaviour and stays.
- Committing the findings snapshot (see D4).

## Implementation Approach

Two code phases, each mergeable alone, then a verification phase:

1. One parse per source in the source scan: a per-source memo
   (`per_source`), a shared syntax tree, and the scan facts memoised per
   source. This alone removes the
   cost of every call after the first over the same modules.
2. The import graph and call graph take their trees and import statements
   from the same per-source memos, and the import graph is assembled once
   per `rust_cache_findings` call with no per-root cache. This
   removes the re-parse of every copied root and closes the same-root
   staleness.
3. Show the verdicts unchanged and the time saved.

Each phase starts red: the parse-count tests demand the change. Guard
tests that already pass are written before the change they guard, as the
refactoring safety net.

Measurement inputs are captured **before any code changes** (Phase 1,
step 0), on the same `tasks/` revision the comparison will run on.

## Phase 1: Parse each source once in the source scan

### Overview

Introduce a memoised syntax tree per source text and memoise the four scan
facts per source. Prove with rule-level tests that a second analysis of
the same repository parses nothing, and that a module rewritten in place
is analysed afresh.

### Changes Required:

#### 0. Capture the baseline (no repository change)

Choose a scratch directory outside the repository, `$PP1106_SCRATCH`.

**Findings snapshot.** Write `$PP1106_SCRATCH/pp1106_findings_recorder.py`,
a pytest plugin that records the findings of every
`rust_cache_findings` and `fingerprinted_config_findings` call a test in
`test_rust_cache_workflow.py` makes:

```python
import json
import os

import pytest

RECORDED: dict[str, list] = {}
RECORDED_NAMES = ("rust_cache_findings", "fingerprinted_config_findings")


def _recording(name, real, calls):
    def record(*args, **kwargs):
        findings = list(real(*args, **kwargs))
        calls.append([name, [[f.rule.name, f.where] for f in findings]])
        return findings

    return record


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    module = item.module
    originals = {
        name: getattr(module, name)
        for name in RECORDED_NAMES
        if hasattr(module, name)
    }
    calls = RECORDED.setdefault(item.nodeid, [])
    for name, real in originals.items():
        setattr(module, name, _recording(name, real, calls))
    try:
        return (yield)
    finally:
        for name, real in originals.items():
            setattr(module, name, real)


def pytest_sessionfinish(session):
    with open(os.environ["PP1106_FINDINGS"], "w") as out:
        json.dump(RECORDED, out, indent=1, sort_keys=True)
```

Run it with the hash seed fixed (see D9):

```bash
PYTHONHASHSEED=0 \
PYTHONPATH="$PP1106_SCRATCH" PP1106_FINDINGS="$PP1106_SCRATCH/before.json" \
  mise exec -- uv run pytest tests/unit/tasks/test_rust_cache_workflow.py \
  -p pp1106_findings_recorder -q
```

This covers the real repository, every `RULE_FIXTURES` case,
`test_a_cargo_variable_in_a_job_env_block_breaks_no_rule` and every
`MinimalRepository` case (through `minimal.findings()` and direct
`rust_cache_findings` calls).

**Timing baseline.** Three runs on an otherwise idle machine, recording
each `N passed in X s`:

```bash
for run in 1 2 3; do
  mise exec -- uv run pytest tests/unit/tasks/test_rust_cache_workflow.py \
    --durations=15 -p no:cacheprovider | tail -1
done
```

Keep the full `--durations=15` output of the median run, and the test IDs
the timing runs over:

```bash
mise exec -- uv run pytest tests/unit/tasks/test_rust_cache_workflow.py \
  --collect-only -q | grep '::' > "$PP1106_SCRATCH/before-ids.txt"
```

Some IDs contain spaces and quotes (the third-party-crate cases), so the
timing runs pass this file to pytest as an argument file (`@path`, pytest
≥ 8.2; the pin is 9.0.3), never through `$(cat ...)`.

**Memory baseline.** One run under `/usr/bin/time -l` (macOS; `-v` on
Linux), recording the maximum resident set size.

#### 1. Red: the per-source memo and the shared syntax tree

The two tests in `test_module_syntax.py` below (1b) fail on their own
import of the missing module. The fixture (1a) is added to `conftest.py`
together with the module in step 2, so the red is these two tests, not a
collection error across the directory.

**1a. File**: `tests/unit/tasks/conftest.py` (added in step 2)

A `parses` fixture forgets every per-source memo and the per-root graph
caches, counts `ast.parse` calls by source text, and returns the counter.

```python
@pytest.fixture
def parses(monkeypatch: pytest.MonkeyPatch) -> Counter[str]:
    forget_per_source_memos()
    call_graph.cache_clear()
    import_graph.cache_clear()
    counted: Counter[str] = Counter()
    real_parse = ast.parse

    def counting_parse(source, *args, **kwargs):
        counted[source] += 1
        return real_parse(source, *args, **kwargs)

    monkeypatch.setattr(ast, "parse", counting_parse)
    return counted
```

Phase 2 removes `import_graph` and its line here.

**1b. File**: `tests/unit/tasks/test_module_syntax.py` (new)

```python
def test_a_source_is_parsed_once_however_often_its_tree_is_read(parses):
    first = syntax_tree("x = 1\n")
    second = syntax_tree("x = 1\n")

    assert first is second
    assert parses == Counter({"x = 1\n": 1})


def test_forgetting_per_source_memos_forgets_every_one(monkeypatch):
    monkeypatch.setattr(module_syntax, "_SOURCE_MEMOS", [])
    computed = []

    @per_source
    def length(source: str) -> int:
        computed.append(source)
        return len(source)

    length("x")
    forget_per_source_memos()
    length("x")

    assert computed == ["x", "x"]
```

Red: the module does not exist. The registry is swapped for the test so
the throwaway memo does not stay enrolled for the session.

#### 2. Green: the per-source memo and the shared syntax tree

**File**: `tests/unit/tasks/module_syntax.py` (new)

`per_source` is `functools.cache` that also enrols the memo, so
`forget_per_source_memos` resets every memo keyed on source text without a
fixture having to name them.

```python
_SOURCE_MEMOS: list[Callable[[], None]] = []


def per_source[**P, R](function: Callable[P, R]) -> Callable[P, R]:
    memo = functools.cache(function)
    _SOURCE_MEMOS.append(memo.cache_clear)
    return memo


def forget_per_source_memos() -> None:
    for forget in _SOURCE_MEMOS:
        forget()


@per_source
def syntax_tree(source: str) -> ast.Module:
    return ast.parse(source)
```

(The exact typing is the implementer's to settle with pyrefly; the
behaviour is the two tests above.)

Add the `parses` fixture (1a) to `conftest.py` now.

#### 3. Red: every fact of a source comes from one parse; guards

**File**: `tests/unit/tasks/test_task_source_scan.py`

```python
def test_every_fact_of_a_source_comes_from_one_parse(parses):
    source = 'env = {"RUSTFLAGS": ""}\nrun("cargo build")\n'

    for _ in range(2):
        environment_assignments(source)
        build_environment_merges(source)
        cargo_invocations(source)
        config_overrides(source)

    assert parses == Counter({source: 1})
```

Red: eight parses. Guard, parametrised over all four scan functions, with
a source that yields at least one fact for each; it passes on main and
must keep passing:

```python
SOURCE_WITH_EVERY_FACT = (
    'env = {"RUSTFLAGS": ""}\n'
    "parse_build_environment(text)\n"
    'run("cargo build --config profile.release.lto=true")\n'
)


@pytest.mark.parametrize(
    "scan",
    [
        environment_assignments,
        build_environment_merges,
        cargo_invocations,
        config_overrides,
    ],
)
def test_a_scan_hands_each_caller_its_own_list(scan):
    expected = scan(SOURCE_WITH_EVERY_FACT)
    scan(SOURCE_WITH_EVERY_FACT).clear()

    assert expected
    assert scan(SOURCE_WITH_EVERY_FACT) == expected
```

**File**: `tests/unit/tasks/test_rust_cache_workflow.py`

Red on main (1,530 parses on the second call):

```python
def test_a_second_analysis_of_the_repository_parses_no_module(
    wf, repository, parses
):
    rust_cache_findings(wf, repository)
    parses.clear()

    rust_cache_findings(wf, repository)

    assert parses == Counter()
```

Guard, passing on main and throughout — a module rewritten in place is
analysed afresh:

```python
def test_a_module_rewritten_in_place_is_analysed_afresh(wf, minimal):
    minimal.task("late.py", "")
    assert rust_cache_findings(wf, minimal.repository) == []

    minimal.task("late.py", PROFILE_CONFIG_IN_AN_ARGUMENT_LIST)

    assert [
        (finding.rule, finding.where)
        for finding in rust_cache_findings(wf, minimal.repository)
    ] == [
        (
            Rule.FINGERPRINTED_CONFIG_IN_TASK,
            "tasks/late.py:1 passes --config profile.release.lto=true",
        )
    ]
```

Guard, passing on main and throughout — identical text at two paths is
parsed once but reported at each path (the user's Q1 decision):

```python
def test_identical_modules_at_two_paths_are_each_reported_where_they_are(
    wf, minimal
):
    minimal.task("first.py", PROFILE_CONFIG_IN_AN_ARGUMENT_LIST)
    minimal.task("second.py", PROFILE_CONFIG_IN_AN_ARGUMENT_LIST)

    assert [
        finding.where
        for finding in rust_cache_findings(wf, minimal.repository)
    ] == [
        "tasks/first.py:1 passes --config profile.release.lto=true",
        "tasks/second.py:1 passes --config profile.release.lto=true",
    ]
```

Confirm each guard passes on main before step 4.

#### 4. Green: facts memoised per source

**File**: `tests/unit/tasks/task_source_scan.py`

Each public scan function delegates to a private `@per_source` function
that computes the facts from `syntax_tree(source)` and returns a tuple;
the public function returns a fresh `list` of it.

```python
def environment_assignments(source: str) -> list[EnvironmentAssignment]:
    return list(_environment_assignments(source))


@per_source
def _environment_assignments(
    source: str,
) -> tuple[EnvironmentAssignment, ...]:
    tree = syntax_tree(source)
    constants = _module_string_constants(tree)
    return tuple(
        EnvironmentAssignment(variable, node.lineno)
        for node, name in _assigned_names(tree)
        if (variable := _string_value(name, constants)) is not None
    )
```

`build_environment_merges`, `cargo_invocations` and `config_overrides`
follow the same shape. `config_overrides` builds its `read` set per
computation exactly as now, so the memo holds only its result.

### Success Criteria:

#### Automated Verification:

- [x] Baseline captured before any change: `before.json`,
  `before-ids.txt`, three timing lines, one maximum RSS.
- [x] Each red test was seen failing first, and each guard passing on
  main.
- [x] `mise run test:unit:tasks --filter "module_syntax or every_fact or own_list or second_analysis or rewritten_in_place or two_paths"`
  passes.
- [x] `mise run test:unit:tasks` passes.
- [x] `mise run build-system:check` passes.

#### Manual Verification:

- [x] No existing assertion in the five named test files changed.
- [x] No comment added to the code.

---

## Phase 2: The graphs reuse the per-source parse, assembled per root

### Overview

The import graph resolves memoised per-source import statements against
the root's modules, and the call graph takes its trees from
`syntax_tree`. `rust_cache_findings` builds `ImportGraph.of(root)` once
per call, and the uncached-in-effect `import_graph` wrapper goes. A copied
repository then parses only the modules it changed.

### Changes Required:

#### 1. Guards: every import form, same-root rewrites, unchanged trees

**File**: `tests/unit/tasks/test_task_call_graph.py`

Pass on main and must keep passing (they pin what `_imported` yields for
the forms the existing tests leave out):

```python
@pytest.mark.parametrize(
    ("relative", "source", "module", "reached"),
    [
        pytest.param(
            "tasks/build.py",
            "def run():\n    import tasks.measure\n",
            "tasks.build",
            "tasks.measure",
            id="import-inside-a-function",
        ),
        pytest.param(
            "tasks/build.py",
            "from . import measure\n",
            "tasks.build",
            "tasks.measure",
            id="bare-relative-from",
        ),
        pytest.param(
            "tasks/test/__init__.py",
            "from .. import measure\n",
            "tasks.test",
            "tasks.measure",
            id="relative-from-a-package-init",
        ),
    ],
)
def test_each_further_import_form_reaches_its_module(
    root, relative, source, module, reached
):
    _write(root, relative, source)

    assert reached in _imports(root, module)


def test_identical_sources_in_two_packages_resolve_their_own_imports(root):
    _write(root, "tasks/shared/build.py", "from . import paths\n")
    _write(root, "tasks/test/build.py", "from . import paths\n")
    _write(root, "tasks/test/paths.py")

    shared, test = (
        _imports(root, f"tasks.{package}.build") for package in ("shared", "test")
    )
    assert "tasks.shared.paths" in shared - test
    assert "tasks.test.paths" in test - shared


def test_an_import_graph_follows_a_module_rewritten_at_the_same_root(root):
    _write(root, "tasks/build.py", "")
    assert "tasks.measure" not in _imports(root, "tasks.build")

    _write(root, "tasks/build.py", "from tasks import measure\n")

    assert "tasks.measure" in _imports(root, "tasks.build")
```

**File**: `tests/unit/tasks/test_rust_cache_workflow.py`

```python
def test_an_analysis_leaves_every_syntax_tree_as_parsed(
    wf, repository, parses
):
    sources = {source for _, source in task_modules(REPO_ROOT)}
    dumped = {source: _dumped(syntax_tree(source)) for source in sources}

    rust_cache_findings(wf, repository)

    assert all(
        _dumped(syntax_tree(source)) == dumped[source] for source in sources
    )


def _dumped(tree: ast.Module) -> str:
    return ast.dump(tree, include_attributes=True)
```

It takes `parses` so the trees are freshly parsed before the snapshot.
Record its duration in the Phase 3 full-file run; if it costs more than a
few seconds, compare a hash per module instead.

#### 2. Red: the graphs of a copied root parse nothing new

**File**: `tests/unit/tasks/test_task_call_graph.py`

```python
def test_the_import_graph_of_a_copy_parses_no_module(root, tmp_path, parses):
    _write(root, "tasks/build.py", "from tasks import measure\n")
    ImportGraph.of(root)
    copied = tmp_path / "copy"
    shutil.copytree(root / "tasks", copied / "tasks")
    parses.clear()

    graph = ImportGraph.of(copied)

    assert parses == Counter()
    assert graph.modules_imported_by("tasks.build") == {"tasks.measure"}


def test_the_call_graph_reuses_the_trees_the_import_graph_parsed(
    cargo_root, parses
):
    ImportGraph.of(cargo_root)
    parses.clear()

    CallGraph.of(cargo_root)

    assert parses == Counter()
```

The `root` fixture is `tmp_path` itself; the copy's `tasks/` sits under
`tmp_path / "copy"`, outside `root / "tasks"`. Red: both parse every
module again.

**File**: `tests/unit/tasks/test_rust_cache_workflow.py`

```python
def test_one_analysis_parses_each_module_source_once(wf, repository, parses):
    rust_cache_findings(wf, repository)

    assert parses == Counter(
        {source: 1 for _, source in task_modules(REPO_ROOT)}
    )


def test_an_analysis_of_a_copy_parses_only_the_module_it_changed(
    wf, repository, tmp_path, parses
):
    rust_cache_findings(wf, repository)
    broken_wf, copied = _appended_to_a_task_module(
        PROFILE_CONFIG_IN_AN_ARGUMENT_LIST
    )(wf, repository, tmp_path)
    changed = (copied.root / "tasks/build.py").read_text()
    parses.clear()

    findings = rust_cache_findings(broken_wf, copied)

    assert parses == Counter({changed: 1})
    assert {f.rule for f in findings} == {Rule.FINGERPRINTED_CONFIG_IN_TASK}
    assert all(f.where.startswith("tasks/build.py:") for f in findings)
```

Red after Phase 1: more than one parse per source (the scan,
`_Namespace` and `_imported` each parse), and the copy re-parses every
module.

#### 3. Green: per-source import statements and shared trees

**File**: `tests/unit/tasks/task_call_graph.py`

- `_Namespace.of(module, path)` reads `syntax_tree(path.read_text())`.
- Two frozen value types, one per import form, as a union in the style of
  `Word`: `ModuleImport(names)` for `import a.b` and
  `FromImport(module, level, names)` for `from x import y`.
  `_import_statements(source)` is `@per_source`, walks `syntax_tree(source)`
  with `ast.walk` exactly as `_imported` does today, and returns the tuple.
- `_imported(module, path, modules)` matches on the two types and resolves
  them with `_absolute` and `_with_packages`, yielding exactly what it
  yields today.
- `import_graph` is removed; `call_graph(root)` keeps its cache (D3).
- `_bindings` keeps reading `tree.body` directly (D6).

**File**: `tests/unit/tasks/rust_cache_rules.py`

`rust_cache_findings` builds `ImportGraph.of(repository.root)` once and
passes it to `_unscanned_module_findings(job, graph)`.

**File**: `tests/unit/tasks/conftest.py`

Drop `import_graph.cache_clear()` from `parses`.

### Success Criteria:

#### Automated Verification:

- [x] Each guard passes on main and each red test was seen failing before
  step 3.
- [x] `mise run test:unit:tasks --filter "further_import_form or two_packages or same_root or as_parsed or copy_parses or reuses_the_trees or each_module_source_once or only_the_module_it_changed"` passes.
- [x] `mise run test:unit:tasks` passes.
- [x] `mise run build-system:check` passes.

#### Manual Verification:

- [x] No existing assertion in the five named test files changed.
- [x] No comment added to the code.

---

## Phase 3: Show the verdicts unchanged and the time saved

### Overview

No production change. Compare every findings list with the snapshot,
measure the time, memory and copy share, and run the full default task.

### Changes Required:

#### 1. Findings comparison

Run the Phase 1 recorder again into `after.json`, on the same `tasks/`
revision as `before.json` (if `main` moved and touched `tasks/**/*.py` or
the three helper modules, retake every baseline on the new base first),
then compare each call's findings in an order that does not depend on the
hash seed (D10):

```bash
mise exec -- uv run python - "$PP1106_SCRATCH/before.json" \
  "$PP1106_SCRATCH/after.json" <<'EOF'
import json, sys
def seed_independent(calls):
    return [[name, sorted(map(tuple, findings))] for name, findings in calls]
before, after = (
    {n: seed_independent(calls) for n, calls in json.load(open(p)).items()}
    for p in sys.argv[1:]
)
changed = [n for n in before if after.get(n) != before[n]]
print(f"{len(before)} tests compared, {len(changed)} differ")
for n in changed: print(n)
sys.exit(bool(changed))
EOF
```

Every test in `before.json` must be present in `after.json` with the
same findings for each call (the new tests appear only in `after.json`).
Taking both snapshots with `PYTHONHASHSEED=0` and comparing them exactly
as well is an extra check, not the proof.

#### 2. Timing

Three runs over the same test IDs as before, so the new cold-memo tests do
not bias the figure:

```bash
for run in 1 2 3; do
  mise exec -- uv run pytest @"$PP1106_SCRATCH/before-ids.txt" \
    --durations=15 -p no:cacheprovider | tail -1
done
```

The median after must be at most 40% of the median before. Record all six
figures, the after `--durations=15` listing (setup and call lines), and,
for information, one full-file run including the new tests.

#### 3. Memory

One run under `/usr/bin/time -l` as in the baseline; record the maximum
RSS before and after. The retained syntax trees are expected to add tens
of MiB (about 80 MiB for one copy of the real trees, much of which the
cached call graph already holds through its function nodes, plus about
1 MiB per copied `tasks/build.py` variant).

#### 4. Copy share

List the tests that copy (`test_each_fixture_reports_only_the_rule_it_breaks`
cases built on `_appended_to_a_task_module` or `_rewritten_mise_toml`,
`test_a_cargo_variable_in_a_job_env_block_breaks_no_rule`,
`test_a_copied_repository_carries_the_cli_manifests`, and
`test_an_analysis_of_a_copy_parses_only_the_module_it_changed`) and run
them once under cProfile, as the work item names:

```bash
mise exec -- uv run python -m cProfile -o "$PP1106_SCRATCH/copying.prof" \
  -m pytest tests/unit/tasks/test_rust_cache_workflow.py -q -p no:cacheprovider \
  -k "<the copying cases>"
```

The copy share is the cumulative time in `shutil.copytree` over the summed
cumulative time of those test functions (`pstats`). Because cProfile
inflates call-dense Python more than file copying, also record the same
share in wall-clock time, from a throwaway plugin that sums
`time.perf_counter()` around `shutil.copytree` and around each copying
test's call. Record both and whether each exceeds 50%.

#### 5. Record

Put the comparison result, the timings, the durations listing, the memory
figures and both copy shares in a `## Measurements` section at the end of
this plan.

### Success Criteria:

#### Automated Verification:

- [x] The comparison prints `0 differ` and exits 0.
- [x] Median after ≤ 40% of median before.
- [x] `mise run` (the default task) exits 0.

#### Manual Verification:

- [x] The `## Measurements` section holds every figure above.
- [x] If the copy share exceeds 50%, a follow-up work item is drafted
  (neither share exceeds 50%, so none is needed).
- [x] If the timing target is missed, the shortfall and the copy share go
  back for a decision; the item is not closed (the target is met).

---

## Testing Strategy

### Unit Tests:

- `test_module_syntax.py`: one parse per source text; forgetting parsed
  sources resets every per-source memo.
- `test_task_source_scan.py`: all four facts from one parse; each scan
  hands each caller its own list.
- `test_task_call_graph.py`: every further import form still reaches its
  module; a rewrite at the same root is followed; a copied root parses
  nothing new; the call graph reuses the import graph's trees.
- `test_rust_cache_workflow.py`: one analysis parses each module source
  once; a second analysis parses none; a copy parses only the changed
  module and still reports its breakage; a module rewritten in place is
  analysed afresh; an analysis leaves every shared tree as parsed.
- Every existing test, unchanged, as the equivalence safety net, plus the
  findings snapshot for exact rule and `where` equality.

### Integration Tests:

- None: the rules are test-side code with no integration surface.

### Manual Testing Steps:

1. Read the Phase 3 `## Measurements` section and check the figures.
2. Spot-check one `RULE_FIXTURES` entry in `before.json` and
   `after.json` by hand.

## Performance Considerations

- The memos are unbounded and keyed on source text. The syntax trees
  dominate: about 80 MiB for one copy of the real `tasks/` trees and about
  1 MiB per copied `build.py` variant (a throwaway `tracemalloc` probe on
  2026-12-29: 78.5 MiB for the distinct real sources, 33.7 MiB for 40
  variants). The cached call graph already keeps much of the real trees
  alive through its function nodes. Phase 3 records the RSS change.
- The reuse is per process. Under xdist, each worker would parse each
  source once and hold its own trees.
- Each call still reads every task file (four passes, milliseconds each);
  reading is what keeps the memo honest when a file changes. Reading the
  sources once per call is a possible follow-up if Phase 3 shows it.
- After the change, per-test setup (`yaml.safe_load` of the workflow,
  `copy.deepcopy`) may be most of what is left; Phase 3's setup/call
  durations show it.

## Migration Notes

None. Test-side code only.

## References

- Original work item: `meta/work/PP-1106-parse-each-task-module-once-in-the-rust-cache-rule-analysis.md`
- Codebase research: `meta/research/codebase/2026-12-29-PP-1106-rust-cache-rule-analysis-parsing.md`
- Memo observation idiom: `tests/unit/tasks/shared/test_cargo_metadata.py:50-66`
- Cache reset idiom: `tests/unit/tasks/conftest.py:35-51`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.
D1–D7 were made in the plan; each gains its `Decided in`, `Status`,
`Enforced at` and `Pinned by` fields when the code enforcing it lands.

### User decisions

- 2026-12-29, the user decided (Q1, option A): "each distinct module source"
  means distinct source text, so identical files share one parse. Facts
  that depend on a module's path (its name, its place in the import graph,
  a finding's `where`) stay keyed by path, apart from the per-source memos,
  and a test pins each.
- 2026-12-29, the user decided (Q2, option A): the wall-clock copy share
  decides the >50% follow-up; the cProfile share is also recorded, as the
  criterion asks.
- 2026-12-29, the user decided (Q3, option A): ~80 MiB of retained syntax
  trees is accepted; Phase 3 records the measured RSS change.
- 2026-12-29, the user decided (Q4, option A): adopt the `per_source`
  decorator and `forget_per_source_memos()` in
  `tests/unit/tasks/module_syntax.py`.
- 2026-12-29, the coordinator decided (on D9): the before/after findings
  snapshot must not depend on the hash seed. Findings are compared
  order-independently, so the proof holds for every seed; a
  `PYTHONHASHSEED=0` run stays only as an extra check. The rules' own
  output order is not changed.
- 2026-12-29, the user decided (the snapshot criterion, option A): the
  findings must be the same for every case, in any order. The order on
  the base already depends on Python's hash seed: 8 of the 141 cases,
  all multi-task, differ in order between runs of unchanged code. The
  criterion is met by the existing comparison: 141 compared, 0 differ,
  independently of order, and identical in order too under
  `PYTHONHASHSEED=0`.
- 2026-12-29, the user decided (the shared reset point, option A): the
  per-root `call_graph` cache enrols in the same registry as the
  per-source memos, so one `forget_per_source_memos()` call resets every
  store; the helper keeps the name and signature chosen in Q4, and the
  `parses` fixture no longer clears `call_graph` by hand.

### D1: Key every per-source memo on the source text

The memoised facts (tree, scan facts, import statements) carry no path, so
an unchanged module in a copy has the same text and the same facts, and a
changed one has new text. Paths, module names and packages are applied per
root. Two modules with identical text share one parse (see the pass-back
on the parse-count criterion's wording).

- **Decided in**: plan
- **Status**: active
- **Enforced at**: `tests/unit/tasks/module_syntax.py` — `def syntax_tree(source: str) -> ast.Module:`
- **Pinned by**: `tests/unit/tasks/test_module_syntax.py::test_a_source_is_parsed_once_however_often_its_tree_is_read`

### D2: Memos live beside their consumers and enrol through `per_source`

`syntax_tree` (shared), the four scan-fact memos (in `task_source_scan`)
and `_import_statements` (in `task_call_graph`) each live beside the code
that consumes them, so the scan module does not learn about imports and
the graph module does not learn about cargo. Each is a module-level
`functools.cache`, the codebase's established memo idiom, enrolled by
`per_source` so that `forget_per_source_memos()` resets all of them. The
`parses` fixture therefore never lists per-source memos by hand; it names
only the per-root `call_graph` (and, until Phase 2, `import_graph`).
Declaring a per-source memo with `per_source` is a convention: a memo
declared with plain `functools.cache` would not be reset, and nothing
fails clearly — the parse-count tests would become order-dependent. The
plan accepts that, as the memos are few and sit in two modules.

- **Decided in**: plan
- **Status**: active
- **Enforced at**: `tests/unit/tasks/module_syntax.py` — `_SOURCE_MEMOS.append(memo.cache_clear)`
- **Pinned by**: `tests/unit/tasks/test_module_syntax.py::test_forgetting_per_source_memos_forgets_every_one`

### D3: `import_graph` goes; `call_graph` keeps its cache

With import statements memoised, assembling an import graph costs
milliseconds, and the per-root cache served a stale graph after a
same-root rewrite. `rust_cache_findings` builds `ImportGraph.of` once per
call. `call_graph(root)` keeps its per-root cache: its callers
(`_task_reaches`, `test_build.py:1154`) only ever pass the real
repository, which no test rewrites, and removing it would change
`test_build.py`'s call.

- **Decided in**: plan
- **Status**: active
- **Enforced at**:
  - `tests/unit/tasks/rust_cache_rules.py` — `graph = ImportGraph.of(repository.root)`
  - `tests/unit/tasks/task_call_graph.py` — `def call_graph(root: Path) -> CallGraph:`
- **Pinned by**:
  - `tests/unit/tasks/test_rust_cache_workflow.py::test_a_module_rewritten_to_reach_the_unscanned_one_is_seen_in_place`
  - `tests/unit/tasks/test_task_call_graph.py::test_an_import_graph_follows_a_module_rewritten_at_the_same_root`

### D4: The findings snapshot is a temporary comparison

A committed golden file would pin every `where` line number in `tasks/` and
break on unrelated edits. The comparison runs before and after on the same
revision and its result is recorded here.

### D5: Public scan functions keep returning lists

Callers compare against list literals; returning the cached tuple would
break `==`. Each call returns a fresh list from the cached tuple, which
the "own list" guard pins for all four functions.

### D6: `_bindings` keeps reading top-level imports from the tree

The call graph's bindings are top-level and alias-aware, and the import
graph's statements are every import anywhere, alias-blind. They answer
different questions, and the call graph is built once per session, so
`_bindings` stays on `tree.body` rather than sharing the import values.

- **Decided in**: plan
- **Status**: active
- **Enforced at**: `tests/unit/tasks/task_call_graph.py` — `def _bindings(tree: ast.Module, package: str) -> Iterator[tuple[str, str]]:`
- **Pinned by**: `tests/unit/tasks/test_task_call_graph.py::test_each_followed_reference_reaches_run_cargo`

### D7: Shared trees are guarded, not frozen

`ast` nodes cannot be made immutable. Every consumer only reads them today,
and `test_an_analysis_leaves_every_syntax_tree_as_parsed` fails if a later
consumer changes one in place.

- **Decided in**: plan
- **Status**: active
- **Enforced at**: `tests/unit/tasks/module_syntax.py` — `return ast.parse(source)`
- **Pinned by**: `tests/unit/tasks/test_rust_cache_workflow.py::test_an_analysis_leaves_every_syntax_tree_as_parsed`

### D8: A per-source memo takes exactly one source string

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a `ParamSpec`-generic `per_source[**P, R]`, as the plan
  sketched
- **Why**: every memo it enrols is keyed on one module's source text; the
  narrower signature says so, and pyrefly rejects a memo with any other
  shape.
- **Cost**: a future memo keyed on more than the source needs a new
  decorator or a widened signature.
- **Enforced at**: `tests/unit/tasks/module_syntax.py` — `def per_source[R](function: Callable[[str], R]) -> Callable[[str], R]:`
- **Pinned by**: `tests/unit/tasks/test_module_syntax.py::test_forgetting_per_source_memos_forgets_every_one`

### D9: The findings snapshot is taken with a fixed hash seed

- **Decided in**: implementation
- **Status**: superseded by D10
- **Alternatives**: sort the setters of a fingerprint-variable finding in
  `rust_cache_rules`; compare each call's findings as a multiset
- **Why**: a module defining several tasks yields one finding per task in
  the iteration order of a `frozenset` of task names, which follows the
  process's string hash seed. Two baseline runs on the unchanged base
  differed in that order in eight `RULE_FIXTURES` cases, with identical
  findings. The existing tests compare those cases as a set of rules, so
  the order is not part of the rules' contract, and sorting it would change
  what the rules emit. Fixing `PYTHONHASHSEED` makes the snapshot
  reproducible, so the exact list comparison stays exact.
- **Cost**: the snapshot proves the order only for one seed; any other
  seed may order those findings differently, before and after alike.
- **Enforced at**: the recorder commands in Phase 1 step 0 and Phase 3
  step 1 — `PYTHONHASHSEED=0`
- **Pinned by**: the Phase 3 comparison, which compares every list exactly

### D10: Compare the findings snapshots independently of their order

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D9
- **Alternatives**:
  - fix `PYTHONHASHSEED` and compare every list exactly, as D9 chose
  - sort the setters of a fingerprint-variable finding in
    `rust_cache_rules`
- **Why**: the coordinator decided the proof must hold for every hash
  seed. Sorting each call's findings before comparing removes the seed's
  only effect, the order of a multi-task module's findings, without
  changing what the rules emit, an order no existing test relies on.
- **Cost**: the comparison no longer proves the findings come out in the
  same order; a reordering of different rules' findings would pass.
- **Enforced at**: the Phase 3 step 1 comparison — `def seed_independent(calls):`
- **Pinned by**: the Phase 3 comparison, which must print `0 differ`

## Measurements

### Baseline (base `81fa8cb7`)

- Findings: `before.json` (141 tests), taken with `PYTHONHASHSEED=0`;
  retaken on the base and identical. Two runs with random seeds differed
  only in the order of the eight multi-task cases (D9).
- Phase 1 against the base, both with `PYTHONHASHSEED=0`: 141 tests
  compared, 0 differ. With random seeds, the same eight cases differ in
  order only and none in content.
- Timing, `@before-ids.txt` (141 tests), 1-minute load before each run:
  104.94 s (6.28), 112.02 s (13.72), 96.47 s (12.42); median 104.94 s.
- Maximum RSS, one run: 164,659,200 bytes (157 MiB). Its wall time is
  void: the load rose to 76 during it.

### After (Phase 2 head `a7b14379`, same `tasks/` revision as the base)

- Findings, compared independently of order (D10): `before.json` against
  `after.json` (random seed), 141 tests compared, 0 differ.
  `before-seed0.json` against `after-seed0.json` (`PYTHONHASHSEED=0`),
  compared exactly: 141 tests compared, 0 differ in order or content.
  `before.json` against `after.json` compared exactly: the eight
  multi-task cases differ in order only, none in content.
- The order of findings on the base is itself hash-seed dependent: two
  runs of the unchanged base with different seeds order those eight cases
  differently. So "in the same order" holds for a fixed seed, before and
  after alike, and for no ordering across seeds even on the base.
- Timing, `@before-ids.txt` (141 tests), each run started only with the
  1-minute load below 16, load before each run: 8.71 s (11.89), 8.67 s
  (9.55), 8.66 s (8.54); median 8.67 s, 8.3% of the 104.94 s before.
- Full file including the seven new tests (148): 17.22 s (load 8.28);
  the new cold-memo parse-count tests account for the difference.
- `--durations=15` of the median run: no setup line reaches the top 15.

  ```text
  1.78s call  test_the_workflow_and_tasks_break_no_rust_cache_rule
  0.16s call  test_each_fixture_reports_only_the_rule_it_breaks[a-mise-env-table]
  0.15s call  ...[a-profile-config-in-an-argument-list]
  0.15s call  ...[a-dict-literal-key]
  0.15s call  ...[a-setdefault]
  0.15s call  ...[an-environ-item]
  0.15s call  ...[the-canary-command-overriding-another-profile-key]
  0.15s call  ...[a-target-rustflags-variable]
  0.15s call  ...[a-dict-keyword]
  0.15s call  ...[the-environment-form-beside-the-canary-command]
  0.15s call  ...[a-build-environment-merge-outside-test-unit-cli]
  0.15s call  ...[a-profile-variable]
  0.14s call  ...[a-build-environment-merge-in-shared-code]
  0.13s call  ...[a-mise-task-env-table]
  0.13s call  ...[a-module-defining-no-task]
  ```

- Maximum RSS, one run over `@before-ids.txt` (load 6.87): 225,689,600
  bytes (215 MiB), up 61,030,400 bytes (58 MiB) from 157 MiB, within the
  ~80 MiB accepted (Q3).
- Copying tests: 17, found by recording which tests call
  `shutil.copytree` — the fifteen copying `RULE_FIXTURES` cases,
  `test_a_copied_repository_carries_the_cli_manifests` and
  `test_an_analysis_of_a_copy_parses_only_the_module_it_changed`.
  `test_a_cargo_variable_in_a_job_env_block_breaks_no_rule` edits the
  workflow only and copies nothing.
- Copy share, wall clock (decides the follow-up, Q2): outermost
  `shutil.copytree` calls over the copying tests' call time, two runs:
  0.979 s of 4.133 s (23.7%) and 1.028 s of 4.191 s (24.5%). Below 50%:
  no follow-up. Without the one test that first analyses the real
  repository (1.93 s), the share is about 42%.
- Copy share, cProfile: `shutil.copytree` cumulative 1.086 s of 9.998 s
  summed test-function cumulative time, 10.9%. Below 50%.
- `mise run` (the default task), after the measurements commit: exit 0
  in 747.60 s.
