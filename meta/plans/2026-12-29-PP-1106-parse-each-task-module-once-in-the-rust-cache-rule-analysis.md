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
tags: ["build-system", "testing", "performance", "rust-cache-rules"]
revision: "1ebaba84295812369a7e129e0832ef9d470dede8"
repository: "accelerator"
last_updated: "2026-12-29T17:41:32+00:00"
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
- `rust_cache_findings` reports the same findings, rule and `where`, in the
  same order, for every existing case.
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

1. One parse per source in the source scan: a shared, memoised syntax
   tree, and the scan facts memoised per source. This alone removes the
   cost of every call after the first over the same modules.
2. The import graph and call graph take their trees and import statements
   from the same per-source memos, and the import graph is assembled per
   call (no per-root cache) and once per `rust_cache_findings` call. This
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

Run it:

```bash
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

Keep the full `--durations=15` output of the median run.

#### 1. Red: a source is parsed once however often its tree is read

**File**: `tests/unit/tasks/test_module_syntax.py` (new)

```python
import ast

from tests.unit.tasks.module_syntax import syntax_tree


def test_a_source_is_parsed_once_however_often_its_tree_is_read(
    monkeypatch,
):
    syntax_tree.cache_clear()
    parsed = []
    real_parse = ast.parse

    def counting_parse(source, *args, **kwargs):
        parsed.append(source)
        return real_parse(source, *args, **kwargs)

    monkeypatch.setattr(ast, "parse", counting_parse)

    first = syntax_tree("x = 1\n")
    second = syntax_tree("x = 1\n")

    assert first is second
    assert parsed == ["x = 1\n"]
```

Red: the module does not exist.

#### 2. Green: the shared syntax tree

**File**: `tests/unit/tasks/module_syntax.py` (new)

```python
import ast
import functools


@functools.cache
def syntax_tree(source: str) -> ast.Module:
    return ast.parse(source)
```

#### 3. A parse-counting fixture

**File**: `tests/unit/tasks/conftest.py`

A `parses` fixture: forgets every per-source memo and the call graph,
counts `ast.parse` calls by source text, and returns the counter.

```python
@pytest.fixture
def parses(monkeypatch: pytest.MonkeyPatch) -> Counter[str]:
    syntax_tree.cache_clear()
    scanned_source.cache_clear()
    call_graph.cache_clear()
    counted: Counter[str] = Counter()
    real_parse = ast.parse

    def counting_parse(source, *args, **kwargs):
        counted[source] += 1
        return real_parse(source, *args, **kwargs)

    monkeypatch.setattr(ast, "parse", counting_parse)
    return counted
```

(`scanned_source` arrives in step 5; add its line then. Phase 2 adds
`import_statements`.)

#### 4. Red: every fact of a source comes from one parse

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

Red: eight parses. Also add the guard, which passes today and must keep
passing:

```python
def test_a_scan_hands_each_caller_its_own_list():
    source = 'env = {"RUSTFLAGS": ""}\n'
    environment_assignments(source).clear()

    assert [a.variable for a in environment_assignments(source)] == [
        "RUSTFLAGS"
    ]
```

#### 5. Green: facts memoised per source

**File**: `tests/unit/tasks/task_source_scan.py`

A frozen `ScannedSource` holds a source's facts as cached properties,
computed from `syntax_tree(self.source)`; `scanned_source(source)` is the
per-source memo. The four public functions keep their signatures and
return a fresh `list` from the cached tuple.

```python
@dataclasses.dataclass(frozen=True)
class ScannedSource:
    source: str

    @functools.cached_property
    def environment_assignments(self) -> tuple[EnvironmentAssignment, ...]:
        tree = syntax_tree(self.source)
        constants = _module_string_constants(tree)
        return tuple(
            EnvironmentAssignment(variable, node.lineno)
            for node, name in _assigned_names(tree)
            if (variable := _string_value(name, constants)) is not None
        )

    # build_environment_merges, cargo_invocations, config_overrides
    # move here the same way, each reading syntax_tree(self.source)


@functools.cache
def scanned_source(source: str) -> ScannedSource:
    return ScannedSource(source)


def environment_assignments(source: str) -> list[EnvironmentAssignment]:
    return list(scanned_source(source).environment_assignments)
```

`config_overrides` builds its `read` set per computation exactly as now,
so the memo holds only its result.

#### 6. Red, then green: a second analysis of the repository parses nothing

**File**: `tests/unit/tasks/test_rust_cache_workflow.py`

Write before step 5 (it is red on main: 1,530 parses), and it goes green
with step 5:

```python
def test_a_second_analysis_of_the_repository_parses_no_module(
    wf, repository, parses
):
    rust_cache_findings(wf, repository)
    parses.clear()

    rust_cache_findings(wf, repository)

    assert parses == Counter()
```

Guard, written before step 5 and passing throughout — a module rewritten
in place is analysed afresh:

```python
def test_a_module_rewritten_in_place_is_analysed_afresh(wf, minimal):
    minimal.task("late.py", "")
    assert rust_cache_findings(wf, minimal.repository) == []

    minimal.task("late.py", PROFILE_CONFIG_SOURCE)

    assert [
        (finding.rule, finding.where)
        for finding in rust_cache_findings(wf, minimal.repository)
    ] == [(Rule.FINGERPRINTED_CONFIG_IN_TASK, "tasks/late.py:1")]
```

with, beside the existing `FINGERPRINTED_SETTINGS`:

```python
PROFILE_CONFIG_SOURCE = (
    'ARGS = CargoCommand(("zigbuild",), ("--release", "--config", '
    f"{FINGERPRINTED_SETTINGS['profile']!r}))"
)
```

the same shape as the `a-profile-config-in-an-argument-tuple` case.

### Success Criteria:

#### Automated Verification:

- [ ] Baseline captured: `$PP1106_SCRATCH/before.json` and three timing
  lines exist, taken before any change.
- [ ] `mise run test:unit:tasks --filter "module_syntax or every_fact or own_list or second_analysis or rewritten_in_place"`
  passes, and each red test was seen failing first.
- [ ] `mise run test:unit:tasks` passes.
- [ ] `mise run build-system:check` passes.

#### Manual Verification:

- [ ] No existing assertion in the five named test files changed.
- [ ] No comment added to the code.

---

## Phase 2: The graphs reuse the per-source parse, assembled per root

### Overview

The import graph resolves memoised per-source import statements against
the root's modules, and the call graph takes its trees from
`syntax_tree`. `import_graph` loses its per-root cache and is built once
per `rust_cache_findings` call. A copied repository then parses only the
modules it changed.

### Changes Required:

#### 1. Red: the graphs of a copied root parse nothing new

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


def test_the_import_graph_of_a_root_follows_a_module_rewritten_there(root):
    _write(root, "tasks/build.py", "")
    assert "tasks.measure" not in import_graph(root).modules_imported_by(
        "tasks.build"
    )

    _write(root, "tasks/build.py", "from tasks import measure\n")

    assert "tasks.measure" in import_graph(root).modules_imported_by(
        "tasks.build"
    )
```

The existing `root` fixture is `tmp_path` itself; the copy's `tasks/`
sits under `tmp_path / "copy"`, outside `root / "tasks"`. Red: the first
two parse every module again; the third is served the cached graph.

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
    broken_wf, copied = _appended_to_a_task_module(PROFILE_CONFIG_SOURCE)(
        wf, repository, tmp_path
    )
    changed = (copied.root / "tasks/build.py").read_text()
    parses.clear()

    findings = rust_cache_findings(broken_wf, copied)

    assert parses == Counter({changed: 1})
    assert {f.rule for f in findings} == {Rule.FINGERPRINTED_CONFIG_IN_TASK}
    assert all(f.where.startswith("tasks/build.py:") for f in findings)
```

Red after Phase 1: each source is parsed three times (scan, `_Namespace`,
`_imported`), and the copy re-parses all 383.

#### 2. Green: per-source import statements and shared trees

**File**: `tests/unit/tasks/task_call_graph.py`

- `_Namespace.of(module, path)` reads `syntax_tree(path.read_text())`.
- A frozen `ImportStatement` value per `ast.Import` / `ast.ImportFrom`
  node found by `ast.walk` (the names imported, the `from` module and its
  level), and `import_statements(source)`, `functools.cache`d, returning
  the tuple from `syntax_tree(source)`.
- `_imported(module, path, modules)` resolves
  `import_statements(path.read_text())` with `_absolute` and
  `_with_packages`, yielding exactly what it yields today.
- `import_graph(root)` keeps its name and returns `ImportGraph.of(root)`
  without a cache. `call_graph(root)` keeps its cache: it is only built
  for the real repository, which no test rewrites.
- The `parses` fixture also calls `import_statements.cache_clear()`.

#### 3. Refactor: one import graph per call

**File**: `tests/unit/tasks/rust_cache_rules.py`

`rust_cache_findings` builds `import_graph(repository.root)` once and
passes it to `_unscanned_module_findings(job, graph)`, instead of each
cached job building it.

### Success Criteria:

#### Automated Verification:

- [ ] Each new test was seen failing before step 2.
- [ ] `mise run test:unit:tasks --filter "copy_parses or reuses_the_trees or rewritten_there or each_module_source_once or only_the_module_it_changed"` passes.
- [ ] `mise run test:unit:tasks` passes.
- [ ] `mise run build-system:check` passes.

#### Manual Verification:

- [ ] No existing assertion in the five named test files changed.
- [ ] No comment added to the code.

---

## Phase 3: Show the verdicts unchanged and the time saved

### Overview

No production change. Compare every findings list with the snapshot,
measure the time and the copy share, and run the full default task.

### Changes Required:

#### 1. Findings comparison

Run the Phase 1 recorder again into `after.json`, on the same `tasks/`
revision as `before.json` (if `main` moved and touched `tasks/**/*.py` or
the three helper modules, retake `before.json` on the new base first),
then:

```bash
python3 - "$PP1106_SCRATCH/before.json" "$PP1106_SCRATCH/after.json" <<'EOF'
import json, sys
before, after = (json.load(open(p)) for p in sys.argv[1:])
changed = [n for n in before if after.get(n) != before[n]]
print(f"{len(before)} tests compared, {len(changed)} differ")
for n in changed: print(n)
sys.exit(bool(changed))
EOF
```

Every test in `before.json` must be present in `after.json` with an
identical list (the new tests appear only in `after.json`).

#### 2. Timing

Three runs as in Phase 1 step 0; the median after must be at most 40% of
the median before. Record all six figures and the after `--durations=15`
listing.

#### 3. Copy share

List the tests that copy (`test_each_fixture_reports_only_the_rule_it_breaks`
cases built on `_appended_to_a_task_module` or `_rewritten_mise_toml`,
`test_a_cargo_variable_in_a_job_env_block_breaks_no_rule`,
`test_a_copied_repository_carries_the_cli_manifests`, and
`test_an_analysis_of_a_copy_parses_only_the_module_it_changed`) and run
them once under cProfile:

```bash
mise exec -- uv run python -m cProfile -o "$PP1106_SCRATCH/copying.prof" \
  -m pytest tests/unit/tasks/test_rust_cache_workflow.py -q -p no:cacheprovider \
  -k "<the copying cases>"
```

The copy share is the cumulative time in `shutil.copytree` over the summed
cumulative time of those test functions (`pstats`). Record it and whether
it exceeds 50%.

#### 4. Record

Put the comparison result, the six timings, the durations listing and the
copy share in a `## Measurements` section at the end of this plan.

### Success Criteria:

#### Automated Verification:

- [ ] The comparison prints `0 differ` and exits 0.
- [ ] Median after ≤ 40% of median before.
- [ ] `mise run` (the default task) exits 0.

#### Manual Verification:

- [ ] The `## Measurements` section holds every figure above.
- [ ] If the copy share exceeds 50%, a follow-up work item is drafted.
- [ ] If the timing target is missed, the shortfall and the copy share go
  back for a decision; the item is not closed.

---

## Testing Strategy

### Unit Tests:

- `test_module_syntax.py`: one parse per source text.
- `test_task_source_scan.py`: all four facts from one parse; each caller
  gets its own list.
- `test_task_call_graph.py`: a copied root parses nothing new; the call
  graph reuses the import graph's trees; the import graph follows a
  module rewritten at the same root.
- `test_rust_cache_workflow.py`: one analysis parses each module source
  once; a second analysis parses none; a copy parses only the changed
  module and still reports its breakage; a module rewritten in place is
  analysed afresh.
- Every existing test, unchanged, as the equivalence safety net, plus the
  findings snapshot for exact rule and `where` equality.

### Integration Tests:

- None: the rules are test-side code with no integration surface.

### Manual Testing Steps:

1. Read the Phase 3 `## Measurements` section and check the figures.
2. Spot-check one `RULE_FIXTURES` entry in `before.json` and
   `after.json` by hand.

## Performance Considerations

- The memos are unbounded `functools.cache`s keyed on source text: about
  383 real sources plus one variant per copying fixture and the literal
  test sources, a few MB in all.
- The reuse is per process. If `test:unit:tasks` is later run under xdist,
  each worker parses each source once.
- `ImportGraph.of` still reads every file of a root per call (milliseconds);
  reading is what keeps the memo honest when a file changes.

## Migration Notes

None. Test-side code only.

## Decision Log

### D1: Key every per-source memo on the source text

The memoised facts (tree, scan facts, import statements) carry no path, so
an unchanged module in a copy has the same text and the same facts, and a
changed one has new text. Paths, module names and packages are applied per
root. Two modules with identical text share one parse (see the pass-back
on the parse-count criterion's wording).

### D2: One memo per concern, not one aggregate object

`syntax_tree` (shared), `scanned_source` (scan facts) and
`import_statements` (graph input) each live beside the code that consumes
them, so the scan module does not learn about imports and the graph module
does not learn about cargo. The `parses` fixture names all three plus
`call_graph`; a memo it missed would leave some source unparsed in the
one-analysis test, which then fails, so a forgotten memo cannot make the
test pass vacuously.

### D3: `import_graph` is no longer cached per root

With import statements memoised, assembling a graph costs milliseconds,
and a per-root cache would serve a stale graph after a same-root rewrite.
It is built once per `rust_cache_findings` call instead. `call_graph`
keeps its cache: it is only built for the real repository.

### D4: The findings snapshot is a temporary comparison

A committed golden file would pin every `where` line number in `tasks/` and
break on unrelated edits. The comparison runs before and after on the same
revision and its result is recorded here.

### D5: Public scan functions keep returning lists

Callers compare against list literals; returning the cached tuple would
break `==`. Each call returns a fresh list from the cached tuple, which
the "own list" guard pins.

## References

- Original work item: `meta/work/PP-1106-parse-each-task-module-once-in-the-rust-cache-rule-analysis.md`
- Codebase research: `meta/research/codebase/2026-12-29-PP-1106-rust-cache-rule-analysis-parsing.md`
- Memo observation idiom: `tests/unit/tasks/shared/test_cargo_metadata.py:50-66`
- Cache reset idiom: `tests/unit/tasks/conftest.py:35-51`
