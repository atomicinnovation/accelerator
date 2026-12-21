---
type: "pr-description"
id: "317"
title: "[PP-1047] Run dev binaries from claimed copies, not cargo's output path"
date: "2026-12-21T00:29:43+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1047"
parent: "work-item:PP-1047"
relates_to: ["work-item:PP-1014", "work-item:PP-1024", "work-item:PP-1041", "work-item:PP-1016", "work-item:PP-954"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/317"
pr_number: 317
tags: ["build-system", "ci", "flakes"]
revision: "acb5c81a249952d14757ef68d73c6a6eeec80d91"
repository: "accelerator"
last_updated: "2026-12-21T01:04:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1047] Run dev binaries from claimed copies, not cargo's output path

## Summary

At the end of every build, including a no-op one, cargo *uplifts* each
binary. It unlinks `cli/target/debug/<bin>` and hard-links it again from
`deps/`, so for a few milliseconds the path does not exist. Lanes that ran a
dev binary straight from that path failed with "No such file or directory"
whenever a concurrent build (the pytest-driven builds in the entrypoint and
skill-invocation lanes) hit that gap during the bare `mise run`. The research
and conformance lanes failed this way four times on 2026-12-20. This PR moves
every such reader onto a **claimed copy** through one shared core, and adds an
AST guard so the tree cannot grow a new reader.

## Changes

- **Shared claim core, `tasks/shared/dev_binary_claims.py`.** One module now
  holds the copy-and-retry through the uplift gap
  (`copy_through_uplift_gap`), `CLAIM_TIMEOUT_SECONDS` (5 s), the mapping from
  a binary name to cargo's output path, the dev-build refusal, and a
  `ClaimedBinaries` store that keeps each copy for the life of the process.
  Tests can pass it a target directory and a timeout.
- **Task-side claim.** `claim_or_exit` claims for invoke tasks. When the
  binary never appears, it raises invoke's `Exit` with "not built: <path>" and
  no traceback. The `accelerator_env()` overlay (`tasks/test/helpers.py`) now
  hands its child processes claimed copies for `ACCELERATOR_BIN` and
  `ACCELERATOR_CORPUS_BIN`. Overrides that are already set are used as given.
  This also covers the conformance, visualiser and runtime-tree tasks. The
  overlay takes its claim as a parameter, so a unit test runs the real claim
  against a temporary target directory.
- **Pytest-side helpers rebuilt on the core.** `claim_artefact` and
  `claim_task_built` in `tests/support/artefacts.py` now delegate to the
  shared core, and each claims into a directory of its own, so no claim
  replaces another of the same name. The new `overridden_or_task_built`
  respects an `ACCELERATOR_*_BIN` override, and the research suites share one
  `research_guard()` lookup.
- **Readers migrated.** Each reader gets its binary through a named lookup
  that has its own test:
  - the research suites (`test_lexer_differential.py`,
    `test_profile_invocations.py`);
  - the hooks guard-registration test (launcher and `accelerator-research`);
  - the conformance suite;
  - the evals work-skill contract test;
  - the eval-fixtures reference corpus, through a new
    `Toolchain.resolved(root, resolve)` construction fed by
    `claim_task_built`. `Toolchain.debug` is now that construction with
    cargo's output path as the resolver.
- **Guard, `tests/unit/tasks/cargo_output_readers.py` with
  `test_cargo_output_readers.py`.** It scans `tests/` and `tasks/test/` for
  any expression that names cargo's output path for a binary in
  `DEV_BUILD_NAMES`, or for a binary whose name is known only at run time
  (`LAUNCHER.name`, `{binary}`, a variable). The path may be rooted at a
  repository root name, at `Path(__file__)` through `.parents[n]` or
  `.parent`, or at a local alias of either, annotated or not; a name rebound
  to something else stops counting as a root. It catches all of these forms:
  - string literals;
  - `/`-joins, including joins split into segments;
  - `os.path.join` calls;
  - f-strings;
  - `Path(...)`, `.joinpath(...)`, `str(...)` and string concatenation;
  - `Toolchain.debug(<repo root>)` calls;
  - uses of `cargo_output_path`.

  Paths with any other root are ignored, as are binaries outside the dev
  build written as literals, such as the visualiser in `tasks/test/e2e.py`. Only the claim helpers
  and the guard's own fixtures (`*.source` files under
  `tests/unit/tasks/fixtures/cargo-output-readers/`) are exempt. On `main` it
  reported exactly the ten expected findings. Now it reports none.
- **Docs and records.** `tasks/README.md` documents the claim. PP-1024 notes
  that two of its flakes may be this failure. The branch carries the
  research, plan, plan review, validation and the closed work item.
- `.accelerator/state/integrations/linear/last-sync.json` records the sync
  that promoted the draft to PP-1047. A rebase conflict here was resolved by
  merging item entries.

## Context

- Work item:
  `meta/work/PP-1047-lanes-that-run-dev-binaries-from-cargo-s-output-path-fail.md`
  (bug, done)
- Research:
  `meta/research/codebase/2026-12-20-PP-1047-claiming-dev-binaries-from-cargo-output.md`
- Plan: `meta/plans/2026-12-20-PP-1047-claim-dev-binaries-out-of-cargos-output-path.md`
  (with review and validation)
- Parent epic: PP-1014. This bug sits **outside PP-1014's tooling gate**, a
  decision the coordinator confirmed on 2026-12-21. It makes the local bare
  `mise run` reliable for the PP-1014 children. It also blocks PP-1041
  (parallel suites add more builders) and the two PP-1024 flakes named above.

## Testing

- [x] **Forced reproduction, research.** With `accelerator-research` moved
      aside, 7 failures and errors each read "not built: " followed by
      cargo's absolute output path. The first setup took 5.06 s. No output
      contained "No such file or directory". On `main` the suite failed at
      once with ENOENT.
- [x] **Forced reproduction, conformance.** With `accelerator-corpus` moved
      aside, and then again with `accelerator` moved aside, the task printed
      one "not built: " line, exited non-zero, printed no traceback and ran
      no test.
- [x] **Stress run.** A loop ran `mise run build:cli:dev` 9,226 times, every
      build exiting 0, while the research and conformance lanes alternated
      for 162 runs (81 each). The two-hour budget ended it short of 320 runs.
      Every run exited 0 and none printed "No such file or directory".
- [x] Three consecutive bare `mise run`s on a busy machine exited 0 in 368 s,
      487 s and 320 s, with no "No such file or directory" and no reruns.
- [x] After rebasing onto current `main`, which includes PP-1045, a fresh
      bare `mise run` exited 0 in 455 s (6,940 task unit tests passed). No
      output contained "No such file or directory".
- [x] Unit tests cover the shared core. A source that is absent for a moment
      is still copied. A binary that is never built exits with
      "not built: <path>". A task subprocess that claims from an empty
      temporary target exits non-zero with no traceback. No test touches the
      real `cli/target/`.
- [x] Each reader's lookup asserts that the returned path is outside
      `cli/target/`, executable, and byte-identical to what it copied from
      cargo's output path (`assert_claimed_copy_of` in
      `tests/support/claimed_copies.py`). Each copy records its source and
      digest, so a later relink of cargo's output cannot fail the check.

## Notes for Reviewers

- **Accepted limitations.**
  - Evals that an operator runs still build their toolchain with
    `Toolchain.debug`, which resolves to cargo's output path, so those evals
    keep the race. Moving them onto claimed copies through
    `Toolchain.resolved` first needs `bin/accelerator`'s launcher containment
    rule to change: `session_env()` exports the launcher, and the bootstrap
    refuses one outside `<plugin root>/cli/target/`.
  - A task process killed by a signal leaves its claimed copies in the
    temporary directory. The pytest-side claims already behave this way.
- `tests/unit/tasks/test_ask_and_report_runs.py` builds a `Toolchain` but runs
  none of its binaries. It is now rooted at `tmp_path` instead of the
  repository, which satisfies the guard and makes it plain that the test runs
  nothing.
- The guard is the main thing to check: what counts as a repository root
  (`_ROOTED_NAMES`, `_ROOT_FINDERS`, roots reached from `__file__`, local
  aliases), its failing closed on run-time binary names, and the exempt set.
  Future work such as PP-1016 and PP-1041 must get binaries through the claim
  helpers, or the guard fails.
