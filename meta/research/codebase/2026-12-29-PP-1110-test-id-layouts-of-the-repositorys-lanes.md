---
type: "codebase-research"
id: "2026-12-29-PP-1110-test-id-layouts-of-the-repositorys-lanes"
title: "The test id layouts of the repository's lanes, for the changes-the-test-file rule"
date: "2026-12-29T22:22:49+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1110"
parent: "work-item:PP-1110"
relates_to: ["codebase-research:2026-12-29-PP-1095-baseline-references-dropped-since-the-baseline", "codebase-research:2026-12-21-PP-1049-coverage-check-against-the-baseline-inventory"]
topic: "The test id layouts of the repository's lanes, for the changes-the-test-file rule"
tags: ["research", "codebase", "build-system", "baseline-coverage", "ci-timing", "nextest", "playwright"]
revision: "d5d9c5b8047e903cf07b0ab7be3dafaa7148bbf3"
repository: "accelerator"
last_updated: "2026-12-29T22:22:49+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# The test id layouts of the repository's lanes, for the changes-the-test-file rule

**Date**: 2026-12-29T22:22:49+00:00
**Author**: Toby Clemson
**Git Commit**: d5d9c5b8047e903cf07b0ab7be3dafaa7148bbf3
**Branch**: stacked on `pp-1095-baseline-references` (PR #370, unmerged)
**Repository**: accelerator

## Research Question

For PP-1110: what is each lane's real test id layout, as the baseline
inventory records it from the CI logs; how does a nextest id map to a crate,
a target and the files that could hold the test; where do the Playwright
spec paths start; and how are the "changes the test file" rule and its tests
built today?

## Summary

- `LANE_RUNNERS` (`tasks/shared/ci_timing/lanes.py:46-76`) already names,
  for every lane, the runner whose log the inventory reads ids from: 15
  pytest lanes, one Vitest lane, one nextest lane, two Playwright lanes, two
  libtest (`cargo test`) lanes, two TAP lanes and two single checks. It is
  the natural key set for the rule's layout table.
- The ids each parser builds (`tasks/shared/ci_timing/runner_reports.py`)
  fix the layouts. Every id the PP-1014 inventory holds was checked against
  the tree:
  - pytest: `<path>::<rest>`, from the repository root. All 15 lanes'
    files exist.
  - Vitest: `<path> > <titles>`, under `cli/visualiser/frontend/`. All 127
    files exist.
  - nextest: `<binary> <module path>::<test>`. Deriving the crate from the
    binary and the files from the module path finds, for **all 8,850**
    `test:unit:cli` ids, a deepest existing module file that defines
    `fn <test>`.
  - Playwright: `[<project>] › <spec> › <titles>`, with `<spec>` relative
    to `cli/visualiser/frontend/`. All 42 spec files across both lanes
    exist, and every id has at least three fields.
  - libtest (visualiser): `<target source> <module path>::<test>`, with
    the source relative to `cli/visualiser/server/` (`src/lib.rs`, or
    `tests/<name>.rs`).
  - TAP (design-automation): bare titles with no file at all.
- Today's fallback reads every unlisted lane as pytest. `test:unit:visualiser`
  ids even contain `::`, so they are misread silently rather than refused.
- The rule judges only ledger records (`FromRecord`), after the CI-change
  rule, and its tests drive real jj and git repositories.

## Detailed Findings

### The lane runner table

`LANE_RUNNERS` maps each leaf to a `RunnerFormat`, a
`LabelledLibtestPasses` or a `SingleCheck`
(`tasks/shared/ci_timing/lanes.py:33-76`):

| Runner | Lanes |
|---|---|
| `PYTEST_VERBOSE` | `test:unit:tasks`, `test:unit:frontend-licenses`, `test:unit:vcs`, `test:integration:{dev,entrypoint,tasks,release-guard,skill-invocation,eval-fixtures,evals,hooks,research,conformance,deny,pup}` |
| `VITEST_VERBOSE` | `test:unit:frontend` |
| `NEXTEST` | `test:unit:cli` |
| `PLAYWRIGHT_LIST` | `test:e2e:visualiser`, `test:e2e:visualiser:docker` |
| `LIBTEST` / `LabelledLibtestPasses` | `test:integration:visualiser`, `test:unit:visualiser` |
| `TAP` | `test:unit:design-automation`, `test:integration:design-automation` |
| `SingleCheck` | `test:integration:fixture-size`, `test:integration:measure` |

The inventory's 46 lane rows cover every leaf above except
`test:integration:measure`.

### The id each runner's parser builds

- nextest: `_NEXTEST_RESULT` keeps `(?P<test>\S+ \S.*?)` — the binary id,
  a space, then the test path (`runner_reports.py:95-113`).
- Playwright: `_playwright_list` joins `project`, `file` (with the
  `:line:col` stripped) and `titles` with ` › `
  (`runner_reports.py:274-313`). The spec path is relative to the
  Playwright config's directory: `playwright.config.ts` sets `testDir:
  "./e2e"` with a `resolved-styles` project at `./tests/resolved-styles`,
  and `playwright.docker.config.ts` sets `./tests/visual-regression`, and
  the ids read `e2e/…`, `tests/resolved-styles/…` and
  `tests/visual-regression/…`.
- libtest: `_LIBTEST_RUNNING` captures the target source from `Running
  <source> (…)`, which prefixes each test (`runner_reports.py:117-200`).
- TAP: subtest names only (`runner_reports.py:205-270`).

### How a nextest binary id maps to files

nextest's binary id is `<package>` for a library's unit tests,
`<package>::bin/<name>` for a binary's and `<package>::<name>` for an
integration test. Over the 8,850 inventory ids: 3,081 library ids with
module paths, 800 binary ids with module paths, 4,885 flat integration-test
ids and 84 integration-test ids with (inline) module paths.

- Package names differ from directory names: `accelerator` is
  `cli/launcher`, `accelerator-work` is `cli/work-cli`, `accelerator-corpus`
  is `cli/corpus-cli`. The map comes from `cli/Cargo.toml`'s
  `workspace.members` and each member's `package.name`; `visualiser/server`
  is the one nested member.
- Every binary target with tests is `src/main.rs`; no crate has `src/bin/`
  or `tests/<name>/main.rs` today. Cargo's other defaults are still worth
  accepting, since they cost nothing.
- Rust's module rule: a crate root's (`lib.rs`, `main.rs`,
  `tests/<name>.rs`) child modules sit in the root's own directory; a
  non-root `a.rs` keeps its children in `a/`. So `tests/<name>.rs`'s
  modules are under `tests/`, not `tests/<name>/`.
- The check script (scratch, not committed) took, for each id, the root
  file, then walked the module path choosing `<m>.rs` or `<m>/mod.rs`
  while one existed, and searched the deepest file found for `fn <test>`.
  All 8,850 matched.
- `#[path = …]` is used in a few integration tests
  (`cli/adf/tests/adf_differential.rs:18`,
  `cli/linear-cli/tests/flow_init.rs:9`, …). A test inside such a module
  would not be found by the derivation; none of the inventory's ids needs
  it. The derivation then fails closed: the record is rejected.

### The rule and its tests today

- `test_file_of` (`tasks/shared/baseline_coverage/named_commits.py:25-42`)
  looks the leaf up in `_TEST_FILE_LAYOUTS` (only `test:unit:frontend`),
  else uses `_PYTEST_AT_THE_ROOT`, and partitions the id at the separator.
- `_NamedCommitJudge.broken_rule` checks, in order: held by the checkout,
  after the baseline, reached by a counted run, no CI change, and, for a
  `FromRecord` only, changes the test file (`named_commits.py:205-245`).
  Its reason is a single f-string naming one file.
- `CommitHistory` (`commit_history.py`) offers only `has_commit`,
  `is_ancestor` and `changed_paths`; nothing lists or reads a tree.
- `judge_named_commits` is called from `judge_coverage`
  (`coverage.py:105-139`), whose history comes from `live_history(root)`
  in `tasks/measure.py:4774`, the `--checkout` root.
- Tests: `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py:336-460`
  — accepted and rejected records, the exact reason text, a move counting
  as a change, and a parametrised table over pytest and Vitest ids. Each
  runs against a real `JjRepository` and `GitRepository`.
- `tasks/README.md:1904-1915` documents the rule, naming the pytest and
  Vitest separators.

## Code References

- `tasks/shared/ci_timing/lanes.py:46-76` — `LANE_RUNNERS`
- `tasks/shared/ci_timing/runner_reports.py:95-113` — nextest id
- `tasks/shared/ci_timing/runner_reports.py:274-313` — Playwright id
- `tasks/shared/baseline_coverage/named_commits.py:25-42` — `test_file_of`
- `tasks/shared/baseline_coverage/named_commits.py:236-245` — the rule
- `tasks/shared/baseline_coverage/coverage.py:105-139` — `judge_coverage`
- `tasks/shared/baseline_coverage/wiring.py:10` — `live_history`
- `cli/Cargo.toml:4-` — workspace members
- `cli/visualiser/frontend/playwright.config.ts:10,26`,
  `playwright.docker.config.ts:19` — spec roots
- `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py:404-460`
  — the layout table test

## Architecture Insights

- The layout is a property of the lane, and the lane's runner is already
  modelled; the rule's table can reuse `LANE_RUNNERS`' keys and be guarded
  against them, so a lane added there cannot silently fall back.
- The nextest layout needs one input the other layouts do not: the
  workspace's package-to-directory map. It is static per checkout and can
  be read once from the manifests and passed to the rule.
- With only `changed_paths`, the rule can accept "any file on the module
  path" but cannot tell which of those files held the test. Telling them
  apart needs the list of paths in the commit's parent tree (one listing
  per record), which `CommitHistory` does not offer yet.

## Historical Context

- `meta/research/codebase/2026-12-29-PP-1095-baseline-references-dropped-since-the-baseline.md`
  — why ordinary records exist and how their commits are judged.
- `meta/plans/2026-12-29-PP-1095-account-for-baseline-references-dropped-since-the-baseline.md`
  — where the rule and its pytest-only reading were introduced.

## Related Research

- `meta/research/codebase/2026-12-21-PP-1049-coverage-check-against-the-baseline-inventory.md`

## Open Questions

- Should the nextest layout accept any file on the module path, or only the
  file that held the test, found from the parent tree's paths?
- Should the visualiser's libtest lanes get a layout too? Their ids name
  the target's source file, so the derivation is the nextest one without
  the crate lookup.
