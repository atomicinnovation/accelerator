---
type: "plan-validation"
id: "2026-12-29-PP-1106-parse-each-task-module-once-in-the-rust-cache-rule-analysis-validation"
title: "Validation Report: Parse Each Task Module Once in the Rust-Cache Rule Analysis Implementation Plan"
date: "2026-12-29T21:52:25+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-29-PP-1106-parse-each-task-module-once-in-the-rust-cache-rule-analysis"
tags: ["build-system", "testing", "performance", "rust-cache-rules"]
last_updated: "2026-12-29T23:13:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Parse Each Task Module Once in the Rust-Cache Rule Analysis

### Implementation Status

✓ Phase 1: Parse each source once in the source scan - Fully implemented
✓ Phase 2: The graphs reuse the per-source parse, assembled per root -
Fully implemented
✓ Phase 3: Show the verdicts unchanged and the time saved - Fully
implemented

Every plan checkbox and every work-item criterion is ticked. On
2026-12-29 the user decided the snapshot criterion asks for the same
findings for every case in any order, which the order-independent
comparison (`0 differ`) meets; see Potential Issues.

### Automated Verification Results

✓ Findings comparison, order-independent (D10): 141 tests compared,
0 differ
✓ Findings comparison, exact with `PYTHONHASHSEED=0`: 141 tests compared,
0 differ in order or content
✓ Timing median 8.67 s after against 104.94 s before (8.3%, target ≤ 40%);
each run started with the 1-minute load below 16
✓ `mise run fix && mise run check`: exit 0
✓ `mise run test:unit:tasks`: 13100 passed, 1 skipped
✓ `mise run` (the default task): exit 0 in 747.60 s
✓ `accelerator corpus frontmatter validate` on the plan: exit 0
✓ Every active Decision Log anchor appears on exactly one line of its
file, and every pinning test exists

### Code Review Findings

#### Matches Plan:

- `syntax_tree` and the scan-fact and import-statement memos are keyed on
  source text and enrolled through `per_source` (D1, D2, D8).
- `rust_cache_findings` assembles `ImportGraph.of` once per call;
  `call_graph` keeps its per-root cache (D3).
- `_bindings` still reads the tree's top-level imports (D6); shared trees
  are guarded by `test_an_analysis_leaves_every_syntax_tree_as_parsed`
  (D7).
- No line was removed from the five named test files since the base
  `81fa8cb7`, so every existing assertion is unchanged.

#### Deviations from Plan:

- The plan lists `test_a_cargo_variable_in_a_job_env_block_breaks_no_rule`
  among the copying tests; it edits the workflow only and copies nothing.
  The copying set was found by recording which tests call
  `shutil.copytree`: 17 tests.
- The wall-clock timer counts only the outermost `shutil.copytree` call,
  because `copytree` calls itself for each subdirectory.

#### Potential Issues:

- Resolved: the work item asked for the same findings "in the same
  order", but on the base itself the order of eight multi-task cases
  depends on the hash seed. On 2026-12-29 the user decided (option A)
  that the criterion means the same findings in any order. The plan's
  Desired End State and the work item's criterion now say so, and the
  criterion is ticked on the existing evidence: 141 compared, 0 differ
  independently of order, and identical in order under
  `PYTHONHASHSEED=0`.
- Maximum RSS rose 58 MiB (157 MiB to 215 MiB), within the ~80 MiB
  accepted (Q3).

### Manual Testing Required:

1. Measurements:
  - [ ] Read the plan's `## Measurements` section and check the figures.
  - [ ] Spot-check one `RULE_FIXTURES` entry in `before.json` and
    `after.json` by hand.

2. Criterion reading:
  - [x] Decide whether order-independent equality, plus exact equality
    for a fixed seed, meets "in the same order" (the user decided:
    the same findings in any order).

### Recommendations:

- No copy follow-up: the wall-clock copy share is 23.7–24.5% and the
  cProfile share 10.9%, both below 50%.
- PP-1106 is done: every criterion is met.
