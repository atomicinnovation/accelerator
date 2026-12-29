---
type: "work-item"
id: "PP-1106"
external_id: "PP-1106"
aliases: ["draft-z9ceh8"]
title: "Parse each task module once in the rust-cache rule analysis"
date: "2026-12-29T17:28:03+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "medium"
relates_to: ["work-item:PP-1022"]
tags: ["performance", "testing", "build-system", "rust-cache"]
last_updated: "2026-12-29T23:13:18+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1106: Parse each task module once in the rust-cache rule analysis

**Kind**: Task
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

The rust-cache rules (`tests/unit/tasks/rust_cache_rules.py`) and the
shared test-side helpers they call (`task_source_scan.py`,
`task_call_graph.py`) re-read, re-parse and re-walk every
`tasks/**/*.py` module on every call to `rust_cache_findings`. Each of
the many fixture tests that call it therefore pays for a full analysis of
383 modules. Make the rule analysis parse each module source once per
test session and reuse what it learnt, without weakening anything the
rules check. This removes the slowdown PP-1022's canary PR (#358) added
to `test:unit:tasks`, and stops the cost growing with every new rule that
scans the whole `tasks/` tree.

## Context

Terms used here:

- **The regression analysis** is PP-1022's post-merge comparison
  (`pp1022-regression-analysis.md`, 2026-12-29), the source of the
  figures below.
- **The rule analysis** is the code under `tests/unit/tasks/` that
  evaluates the rust-cache rules: `rust_cache_findings` and the helpers it
  calls.
- **Repo-wide rules** are the rules that scan every task module rather
  than the workflow alone: `_fingerprint_variable_findings` (through
  `_settings_in_task_modules`), `fingerprinted_config_findings`,
  `_cargo_calls_outside_the_helper` and `_unscanned_module_findings`
  (through `import_graph`), plus `reaches_run_cargo` and
  `reaches_annotate` (through `call_graph`).
- **A finding's `where`** is the location text of a `Finding`, such as
  `tasks/build.py:42`.
- **Fast Ubuntu** is the regression analysis's faster Ubuntu runner speed
  class.

The regression analysis attributes most of the rise in
`test:unit:tasks` that suite growth does not explain to
`test_rust_cache_workflow.py`:

- One `rust_cache_findings` call takes about 7.1 s under cProfile, of
  which about 79% is parsing and walking: 2,297 `ast.parse` calls (about 6
  per module over 383 modules, 67,693 lines) and 3.66 M `ast.walk` nodes.
- Each repo-wide rule does its own read-parse-walk of every module:
  `fingerprinted_config_findings` (2.9 s), `_cargo_calls_outside_the_helper`
  (1.7 s) and `_fingerprint_variable_findings` (1.3 s). The import graph
  parses every module again for each new repository root.
- 20 of the fixture cases copy the whole `tasks/` tree into a temporary
  repository and break one module, so the rule analysis cannot simply be
  cached by repository root.
- #358 added rules, which made the 39 older
  `test_each_fixture_reports_only_the_rule_it_breaks` cases about 60%
  slower (+45 s on fast Ubuntu, +67 s on macOS). The file now takes about
  142 s on fast Ubuntu.
- Locally (16-core Mac, 2026-12-29, main at #366),
  `test_rust_cache_workflow.py` with `shared/test_job_cache_prefix.py`
  ran 183 tests in 106.5 s. This is illustrative; the baseline for the
  timing criterion is the fresh single-file median it names.
- The regression analysis estimates the saving at about 100 s on Ubuntu
  and about 150 s on macOS in `test:unit:tasks`, which is the critical
  path of both unit-test jobs.

The rule analysis is test-side code, not shipped code. The lane runs
serially (no xdist), so a per-session reuse is shared by every test in
the lane.

## Requirements

- A module's reusable analysis holds only facts derived from its source
  text: its environment assignments, build-environment merges, cargo
  invocations, `--config` overrides (each with its line), its import
  statements as written, and its module-level function definitions. It
  holds nothing that depends on where the module sits.
- Key that reuse on the module's source text. Attaching a file's path to a
  finding's `where`, resolving relative imports for a module name, and
  assembling the import graph and call graph stay per repository root, and
  are built from the reused per-module facts.
- Parse each distinct module source at most once per test session, across
  every `rust_cache_findings` call and every rule within a call, including
  the import graph and call graph.
- In a copied repository, reuse the analysis of every unchanged module and
  analyse afresh any module whose source differs, so a fixture that breaks
  one module still has that module's breakage seen.
- Keep every rule's verdict identical: each rule reports exactly the same
  findings, rule and `where` text, in any order, as before the change,
  over the real repository, every fixture case and every
  `MinimalRepository` case.
- Keep every existing assertion in `test_rust_cache_workflow.py`,
  `test_task_source_scan.py`, `test_task_call_graph.py`, `test_build.py`
  and `shared/test_job_cache_prefix.py` unchanged. Setup in those files may
  change only to isolate the new reuse where a test needs it, and must not
  change which repository, fixture or source a test exercises.
- Measure `test_rust_cache_workflow.py` before and after and record the
  numbers. Also record the copy share after the change: the total time
  the copying fixture cases spend in `shutil.copytree`, over their total
  time, from one cProfile run of those cases.

Out of scope:

- The `shutil.copytree` of `tasks/` in the fixture cases. Its copy share
  after the change is recorded; if it exceeds 50%, that becomes a
  follow-up work item, not part of this one.
- Running the single-rule fixture cases against a small
  `MinimalRepository`-style repository instead of a full copy (the
  regression analysis's alternative). It changes which repository the
  fixtures exercise, so it is a separate, complementary change.
- Parallelising `test:unit:tasks` with pytest-xdist.
- The other regressed files the regression analysis names
  (`test_push.py`, `test_commands.py`, `ci_experiment/test_vcs.py`) and its
  design-automation, frontend-licenses and Playwright findings.
- Changing what any rule checks, adding rules, or removing fixture cases.

## Acceptance Criteria

- [x] Given an empty reuse memo and empty per-root import-graph and
  call-graph caches, when `rust_cache_findings` runs once over
  the real repository, then each distinct module source is parsed exactly
  once across every rule, the import graph and the call graph, shown by a
  test that fails before the change.
- [x] Given an empty reuse memo, empty per-root graph caches and one
  completed `rust_cache_findings`
  call over the real repository, when a second call runs over the same
  repository, then it parses no module, shown by a test that fails before
  the change.
- [x] Given an empty reuse memo, one completed call over the real
  repository, and a copied repository in which one module's source has
  been changed to one not seen before, when `rust_cache_findings` runs over
  the copy, then only that module is parsed and its breakage is reported
  with the copy's `where` text, shown by a test.
- [x] Given a module whose source changes at the same path between two
  calls in one session, when the second call runs, then it reports
  findings for the new source, not the old, shown by a test.
- [x] Given a snapshot taken before the change of the full findings list
  (rule and `where`) for the real repository, every
  `RULE_FIXTURES` case, the case of
  `test_a_cargo_variable_in_a_job_env_block_breaks_no_rule` and every
  `MinimalRepository` case, when the same cases run after the change on
  the same `tasks/` revision, then every case has the same findings as
  its snapshot, in any order, and the comparison is recorded in the plan's or PR's notes.
- [x] Given every existing test in the five named files, when they run
  after the change, then all pass with their assertions unchanged.
- [x] Given the pytest session time (`N passed in X s`) of
  `mise exec -- uv run pytest tests/unit/tasks/test_rust_cache_workflow.py
  --durations=15`, taken as the median of 3 runs before and 3 after on the
  same idle machine, then the median after is at most 40% of the median
  before, and all six figures are recorded. If it is not, the copy share
  is reported with the shortfall for a decision; the item does not close
  on its own.
- [x] Given one cProfile run of the copying fixture cases after the
  change, then the copy share is recorded, with whether it exceeds 50%.
- [x] Given `mise run` (the default task), when it runs after the change,
  then it exits 0.

- The snapshot criterion is met: 141 cases compared, 0 differ,
  independently of order, and identical in order too under
  `PYTHONHASHSEED=0`. The order on the base itself depends on the hash
  seed (8 of 141 multi-task cases), so the criterion asks for the same
  findings in any order (see Decisions).

## Open Questions

- None.

## Decisions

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

## Dependencies

- Blocked by: none
- Blocks: none
- Relates to: PP-1022 (its canary PR #358 introduced the slowdown; its
  regression analysis found this optimisation). No other open work is
  known to be changing `rust_cache_rules.py`, `task_source_scan.py` or
  `task_call_graph.py`. If any change to those files or to
  `tasks/**/*.py` lands between the snapshot and the comparison, the
  snapshot and the timing baseline are retaken on the new base.
- A later item that parallelises `test:unit:tasks` should know that this
  reuse is per process (see Assumptions).

## Assumptions

- "Once per session" is per pytest process: the `test:unit:tasks` lane runs
  serially in one process, so a module-level memo is shared by every test.
  If the lane is later parallelised, the reuse becomes once per worker and
  the saving shrinks accordingly.
- Keying on source text alone, rather than the regression analysis's
  suggested path plus content hash, is sound because the reused facts are
  path-independent: an unchanged module in a copy has the same text and
  the same facts, a broken one has different text. The path is added per
  root when findings are reported.

## Technical Notes

- Parse sites: `task_source_scan.py` (`environment_assignments`,
  `build_environment_merges`, `cargo_invocations` and `config_overrides`
  each call `ast.parse` on the source); `task_call_graph.py`
  (`_Namespace.of` and `_imported` each parse the file; `import_graph`
  and `call_graph` are cached per root, so each copied root parses every
  module again); and `rust_cache_rules.task_modules`, which re-reads every
  file for each of `_settings_in_task_modules`,
  `fingerprinted_config_findings` and `_cargo_calls_outside_the_helper`.
- `rust_cache_findings` calls `_unscanned_module_findings` once per cached
  job, each fetching `import_graph(repository.root)`.
- `call_graph` is only ever built for `REPO_ROOT`, so it is already built
  once per session; it should still take its namespaces from the shared
  per-module facts.

## Drafting Notes

- Kind is task: a test-suite performance change with no user-visible
  behaviour.
- The 40% target comes from the regression analysis's profile (parse and
  walk are about 79% of a call), with margin for the copy and the
  workflow-side rules. It is a local measurement, because CI runner speed
  varies too much for a per-PR CI threshold. The CI saving (~100 s / ~150
  s) is the expected effect, not a criterion.
- The findings snapshot is a temporary comparison, not a committed golden
  file: committing it would pin every `where` line number in `tasks/` and
  break on unrelated edits.
- The parse-count tests treat the number of parses as an observable
  property of the rule analysis. That is a performance contract, which is
  the behaviour this task exists to deliver. They start from an empty memo
  so that earlier tests in the session cannot make them pass vacuously.

## References

- Source: `/Users/tobyclemson/.local/share/accelerator/coordinator/skill-design/pp1022-regression-analysis.md`
  (section 1, "Justification and proportionality"). It is a local file;
  the figures this item relies on are restated in Context.
- Related: PP-1022, PR #358
