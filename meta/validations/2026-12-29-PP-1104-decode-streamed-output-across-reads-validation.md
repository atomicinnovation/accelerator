---
type: "plan-validation"
id: "2026-12-29-PP-1104-decode-streamed-output-across-reads-validation"
title: "Validation Report: Decode a Command's Streamed Output Across Invoke's Read Boundaries Implementation Plan"
date: "2026-12-29T19:10:05+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-29-PP-1104-decode-streamed-output-across-reads"
tags: ["build-system", "invoke", "ci"]
last_updated: "2026-12-29T19:10:05+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Decode a Command's Streamed Output Across Invoke's Read Boundaries

### Implementation Status

✓ Phase 1: Decode Each Stream Whole Across Reads - Fully implemented
✓ Phase 2: Every Task Runs Commands Through the Whole-Character Runner -
Fully implemented
✓ Phase 3: Explanations Stop Blaming a Defect That No Longer Exists - Fully
implemented

### Automated Verification Results

✓ `mise run test:unit:tasks --filter "task_namespace_runner"`: 13 passed
✓ `mise run test:unit:tasks --filter "status_glyph_was_split"`: 4 passed
✓ `mise run test:unit:tasks --filter "both_streams"`: 2 passed
✓ `mise run test:unit:tasks`: 13110 passed and 1 skipped after Phase 2;
13114 passed and 1 skipped within the final bare `mise run`
✓ `mise run build-system:check`, run after each concept
✓ `grep -rnE "1000-byte|mise can split" tasks/` returns nothing
✓ `mise run fix && mise run check` exited 0
✓ `mise run` (the bare default) exited 0 on its second run. The first run
had one failure, described under Potential Issues.
✓ Every Decision Log anchor (D1–D15) appears on exactly one line of its file
✓ The plan and the work item pass `corpus frontmatter validate`
- Phase 1's CI on both `test-unit` legs stays open until a PR runs

### Code Review Findings

#### Matches Plan:

- `tasks/__init__.py` registers `WholeCharacterRunner` with `ns.configure`
  straight after `ns = Collection()` (D8).
- Probe tasks run in-process through `Program`, both over `tasks.ns` and
  over `Collection.from_module(tasks)`. Each runs at the root and in a
  sub-collection, with `pty=False`, `in_stream=False` and invoke's own
  encoding. Before the registration they failed with `['before ���']`.
- The AST guard flags a `Context(` call, `invoke.run`, and `from invoke
  import run`. A throwaway module holding all three made it report three
  bypasses. The module was then removed (D9).
- `tasks/CLAUDE.md` carries the rule beside the `run_cargo` rule. Its test
  failed on every name before the bullet was written (D10).
- `GLYPH_SPLIT_AFTER_TWO_BYTES` and `GLYPH_SPLIT_AFTER_ONE_BYTE` parametrise
  both split-glyph tests, and the Vitest local is now named
  `saved_with_a_split_glyph`. The one-byte cases passed on arrival, as the
  plan expects (D14).
- `_generated`'s docstring is now its summary line alone. `runner_report`'s
  says that a saved log copy may carry U+FFFD in place of a split glyph.

#### Deviations from Plan:

- Two subprocess tests run one command that splits `→` on both stdout and
  stderr through `context.run`: one with the whole-character runner, one
  with the stock runner. The work item's criteria ask for this case, and
  the plan covered it only at invoke's seam (D15).
- The `tasks/CLAUDE.md` rule has two tests. One checks that the rule states
  its names. The other checks that the runner it names is the one `tasks.ns`
  registers. The plan named no test for the bullet.
- The user's four decisions are recorded as D10–D13 in the plan and as
  dated lines in the work item. The item's boundary-input definition now
  says the command "writes the bytes before and after the split as separate
  writes" (Q3). PP-1104 was pushed to Linear.

#### Potential Issues:

- Two criteria still spell out 999 ASCII bytes: the invalid-bytes case and
  the cut-off case. They are met through the same split-write intent. As Q3
  scoped it, only the boundary-input definition was reworded.
- Run on its own, `test:unit:frontend` fails `boot-theme.html.test.ts`
  against the lint stub in `dist/index.html`. That failure predates this
  change. The bare `mise run` builds the frontend first, and there the test
  passes.
- The first bare `mise run` failed
  `TestLiveRunIds::test_names_the_runs_whose_lock_is_held` when its
  handshake timed out under load. That test starts a plain Python child and
  never goes through invoke. It passed in the standalone lane and in the
  second bare run.

### Manual Testing Required:

1. Frontend output:
  - [x] `mise run test:unit:frontend` shows Vitest's `✓` marks with no
    U+FFFD, and `.hljs-diff-deleted → var(--tk-ddel)` intact
2. After the merge:
  - [ ] Fetch the raw logs of both `test-unit` legs of the first `main` run
    and confirm that the `code-syntax.test.ts` line holds `E2 86 92`
  - [ ] Record any other `EF BF BD` found there in a new work item

### Recommendations:

- Merge after the PP-1095 inventory correction, or together with it (D12).
- Tick Phase 1's CI criterion once the PR's `test-unit` legs are green on
  ubuntu and macOS.
