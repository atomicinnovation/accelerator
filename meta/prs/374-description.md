---
type: "pr-description"
id: "374"
title: "[PP-1106] Parse each task module once when analysing the rust-cache rules"
date: "2026-12-29T22:19:07+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1106"
parent: "work-item:PP-1106"
relates_to: ["work-item:PP-1022"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/374"
pr_number: 374
tags: ["build-system", "testing", "performance", "rust-cache-rules"]
revision: "81b61836c6d8"
repository: "accelerator"
last_updated: "2026-12-29T22:40:54+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1106] Parse each task module once when analysing the rust-cache rules

## Summary

The rust-cache rule analysis under `tests/unit/tasks/` re-read, re-parsed and re-walked every `tasks/**/*.py` module on every `rust_cache_findings` call, about six parses per module per call, so each of the many fixture tests paid for a full analysis of 383 modules. This PR parses each distinct module source once per test session and memoises every fact the rules derive from a source on its text, while everything that depends on where a module sits stays per repository root. `test_rust_cache_workflow.py` drops from a 104.94 s median to 8.67 s (8.3%), removing the slowdown PR #358 added to `test:unit:tasks`. Every rule's verdict is unchanged; one acceptance criterion, the findings being identical "in the same order", stays open and waits on the user's reading (see Notes for Reviewers).

## Changes

- **`tests/unit/tasks/module_syntax.py` (new)**: `syntax_tree(source)`, the one place a module source is parsed, and a `per_source` decorator that memoises a function of the source text and enrols it so `forget_per_source_memos()` clears every such memo at once.
- **Source scan (`task_source_scan.py`)**: environment assignments, build-environment merges, cargo invocations and `--config` overrides are each memoised on the source text and built from the shared syntax tree. The public functions keep their signatures and still return fresh lists; the memos hold tuples, so no caller can mutate a cached result.
- **Import and call graphs (`task_call_graph.py`)**: module functions are built from the shared syntax tree. Import statements are reduced to path-free `ModuleImport` and `FromImport` values memoised on the source text, and resolving them to module names stays per root. The per-root `import_graph` cache is gone.
- **`rust_cache_findings` (`rust_cache_rules.py`)**: assembles `ImportGraph.of(repository.root)` once per call and hands it to `_unscanned_module_findings`, instead of looking it up per job from a per-root cache. `call_graph` keeps its per-root cache.
- **Tests**: a `parses` fixture clears every memo and the call-graph cache and counts `ast.parse` calls by source. New tests pin that one analysis parses each module source once, a second analysis parses nothing, a copy with one changed module parses only that module and reports it at the copy's `where`, a module rewritten in place is analysed afresh (including a rewrite that newly reaches an unscanned module), identical modules at two paths are each reported where they are, and an analysis leaves every shared syntax tree as parsed. Further tests pin the import forms the import graph must keep resolving. No existing assertion in the five named test files changed.

## Context

- Work item: `meta/work/PP-1106-parse-each-task-module-once-in-the-rust-cache-rule-analysis.md`
- Research: `meta/research/codebase/2026-12-29-PP-1106-rust-cache-rule-analysis-parsing.md`
- Plan: `meta/plans/2026-12-29-PP-1106-parse-each-task-module-once-in-the-rust-cache-rule-analysis.md`, with its `## Measurements` section
- Validation: `meta/validations/2026-12-29-PP-1106-parse-each-task-module-once-in-the-rust-cache-rule-analysis-validation.md` (result: partial)
- Follows PP-1022's post-merge regression analysis, which attributed most of the unexplained rise in `test:unit:tasks` to this file.

The user's answers to the plan's four questions: "each distinct module source" means distinct source text (Q1); the wall-clock copy share decides any copy follow-up (Q2); about 80 MiB of retained syntax trees is accepted (Q3); the `per_source` decorator and `forget_per_source_memos()` are adopted (Q4).

## Testing

- [x] Timing, `test_rust_cache_workflow.py` over the same 141 tests, median of three runs each. Before (base `81fa8cb7`): 104.94 s (1-minute load 6.28), 112.02 s (13.72), 96.47 s (12.42); median 104.94 s. After, each run started with the 1-minute load below 16: 8.71 s (11.89), 8.67 s (9.55), 8.66 s (8.54); median 8.67 s, 8.3% of before against a target of at most 40%.
- [x] Maximum RSS: 157 MiB before, 215 MiB after, up 58 MiB, inside the ~80 MiB accepted.
- [x] Copy share of the 17 copying tests after the change: 24% of wall clock (23.7% and 24.5% over two runs) and 11% under cProfile (10.9%). Both are below 50%, so no follow-up is raised for the `shutil.copytree` of `tasks/`.
- [x] Findings snapshot over the real repository, every `RULE_FIXTURES` case, `test_a_cargo_variable_in_a_job_env_block_breaks_no_rule` and every `MinimalRepository` case (141 tests), on the same `tasks/` revision: compared independently of order, 0 of 141 differ; with `PYTHONHASHSEED=0` on both sides, compared exactly, 0 of 141 differ in order or content. Compared exactly across random seeds, eight multi-task cases differ in order only, as they also do between two runs of the unchanged base.
- [x] `mise run fix && mise run check`: exit 0, after rebasing onto `main`.
- [x] `mise run test:unit:tasks`: 13100 passed, 1 skipped, after rebasing onto `main`.
- [x] `mise run` (the default task): exit 0 in 723.68 s on the head after the review response (13100 passed, 1 skipped in `test:unit:tasks`); before the rebase it exited 0 in 747.60 s.

## Notes for Reviewers

- **Open criterion, waiting on the user.** The work item asks for every rule's findings to be identical "in the same order" as before. On the base itself the order of eight multi-task cases depends on the hash seed, so no single ordering holds across seeds even before this change. The findings are identical in order for a fixed seed and identical as sets for every seed. Whether that meets "in the same order" is for the user to decide; the criterion is left unticked and its wording unchanged.
- The memos are keyed on source text alone, so identical files share one parse, while a finding's `where`, a module's name and its place in the graphs stay keyed by path. `test_identical_modules_at_two_paths_are_each_reported_where_they_are` pins this.
- The syntax trees are shared across every rule and test, so a rule that changed a tree in place would corrupt every later analysis. `test_an_analysis_leaves_every_syntax_tree_as_parsed` guards against that.
- The memos live for the test session. Tests that count parses use the `parses` fixture, which starts from empty memos.
- **Review response.** The first review (`meta/reviews/prs/374-review-1.md`) led to four small changes. The forgetting test now registers two memos, the registry is renamed `_MEMO_FORGETTERS`, the import statement values are private, and `_package_of` names the package that relative imports resolve against. One thread stays open for the user: whether the per-root `call_graph` cache should share one forgetting point with the per-source memos, which would change the adopted `forget_per_source_memos()` API.
- The plan listed `test_a_cargo_variable_in_a_job_env_block_breaks_no_rule` among the copying tests; it edits the workflow only. The 17 copying tests were found by recording which tests call `shutil.copytree`.
