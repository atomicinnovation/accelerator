---
type: "plan-validation"
id: "2026-12-17-PP-1039-make-the-cargo-cache-self-correcting-validation"
title: "Validation Report: Make the Cargo Cache Self-Correcting Implementation Plan"
date: "2026-12-19T20:20:57+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-17-PP-1039-make-the-cargo-cache-self-correcting"
tags: ["build-system", "ci", "caching", "rust-cache", "cargo"]
last_updated: "2026-12-20T10:50:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Make the Cargo Cache Self-Correcting Implementation Plan

Validated against `main` at 7bd7a1b6 (the merge of #309), with #306 merged
as 81e65679, and against the acceptance criteria of work item PP-1039.

### Implementation Status

✓ Phase 1: The pin fragment - Fully implemented
✓ Phase 2: Key every rust-cache step on its stale-making inputs - Fully
implemented
✓ Phase 3: Remove the `include-flate-compress` patch - Fully implemented
⚠️ Phase 4: Measure, purge and merge pull request 1 - Steps 1–9 done; step
10's `prerelease`, 8-run and version-only-bump checks wait for later `main`
runs
✓ Phase 5: The shared cargo helper and its guard - Fully implemented
✓ Phase 6: Move every compiling cargo call onto the helper - Fully
implemented
⚠️ Phase 7: Turn the guard on - Code complete; two manual criteria open
(env-precedence over `$GITHUB_ENV`, and the recorded first-run token check)
✓ Phase 8: Prove the guard and merge pull request 2 - Steps 1–9 done; only
the work-item follow-ups remain

### Automated Verification Results

✓ Read-only checks: `mise run check` (exit 0 on `main` plus the plan update)
✓ Build-system tests: `mise run test:unit:tasks` (6800 passed), which
includes the pin-fragment, workflow-rule (cases a–j, D48's
`GUARD_ANNOTATIONS_NOT_RAISED`), helper and guard tests
✓ `mise run deny:check` passes
✓ `mise run notices:check` passes
⚠️ Full suite `mise run` was not re-run locally for this validation. CI's
first `main` run after #309 (50531386176) passed every job except macOS
`test-integration`, which failed on the known design-automation Playwright
flake, not on the guard.

### Code Review Findings

#### Matches Plan:

- `tasks/shared/cache_pins.py` prints each job's key input; all 10
  rust-cache steps in `.github/workflows/main.yml` take
  `key: ${{ steps.cache-pins.outputs.key }}`.
- `cli/patches/` and `[patch.crates-io]` are gone; `cli/Cargo.lock` resolves
  `include-flate-compress` 0.3.5 and zstd 0.14.3 from the registry.
- `tasks/shared/cargo.py`, `cargo_command.py`, `cargo_metadata.py` and
  `cargo_cache_guard.py` hold the helper and guard; every guarded job hands
  over the cache state after rust-cache and ends with `Raise the cargo
  guard's annotations`.
- `check-architecture`'s workflow comment now says rust-cache restores the
  tools rather than rebuilding them each run.
- Probe run 50470744705 logged the stale-cache warning in exactly the 10
  expected jobs; re-probe 50500660089 raised it as annotations in exactly
  those jobs, all 11 restores `full match: true`, nothing deleted or saved;
  probe-free run 50527808811 was green with none.
- First `main` run 50531386176: every guarded job's logged prefix is a
  prefix of its restored key, each logged `1 entries on refs/heads/main`
  with the job token, no stale-cache annotation, and all 11 main entries
  remain (nothing deleted).
- Purge: no pre-purge ID remains on `refs/heads/main`; the baseline arm and
  verdict are in `meta/measurements/2026-12-18-PP-1039-baseline-arm.md`.

#### Deviations from Plan:

- The guard writes its workflow commands to
  `$RUNNER_TEMP/cargo-cache-guard-annotations` and a final step prints
  them (D48), because mise's `[<task>] ` prefix stopped the runner reading
  them; crates are named as `name@version`, at most twenty (D49).
  Improvement, recorded in the plan.
- Phase 8 step 9's evidence is recorded in the plan rather than in #309,
  since #309 had merged.
- On run 50531386176, macOS `test-integration` logged the guard only for
  `build:cli:dev` and `build:server:dev`; its later lanes did not run
  because the job stopped on the flake.

#### Potential Issues:

- The sign steps' blank `MISE_GITHUB_TOKEN` relies on a step's `env:`
  overriding a value exported through `$GITHUB_ENV`; no CI run has shown
  this yet (Phase 7 manual criterion, D47).
- `tasks/github.py`'s `_emit_forensic_alert` prints `::error` from under
  `mise run`, so its release annotations are most likely lost to the same
  prefix D48 fixed for the guard.

### Manual Testing Required:

1. Later `main` runs (work item acceptance criteria still open):
  - [ ] The first `prerelease` exact hit compiles zero third-party crates;
        record its primary key and runner variables in `keys.toml`. Run
        50432304878's `prerelease` missed and saved
        `…-cargo-zigbuild-0.22.3-ziglang-0.16.0-prerelease-Darwin-arm64-…`.
  - [ ] In the first 8 qualifying `main` runs, every primary key carries
        the manifest-hash segment, and a version-only bump restores with
        `full match: true`.
2. Follow-ups noted on the work item when they happen:
  - [ ] The first `release` run: exact hit compiles zero third-party crates,
        and the guard's prefix is a prefix of its key.
  - [ ] A sign step's blank `MISE_GITHUB_TOKEN` shown to override the
        `$GITHUB_ENV` export.
  - [ ] The first real tool-pin bump restores the new binary without
        building it.
3. Records:
  - [ ] Phase 4's "acceptance criteria for pull request 1 are each
        evidenced in its description".
  - [ ] Phase 7's "every job on pull request 2's first run passes … `GH_TOKEN`
        empty in every step there" is evidenced.

### Recommendations:

- Keep the plan at `draft` and the work item open until the `prerelease`
  exact hit and the 8-run checks land; the result is `partial` for that
  reason only, not for any defect found.
- Raise a work item for `tasks/github.py`'s `::error` under mise, reusing
  D48's annotations-file approach.
- Re-run `Run integration tests (macos-latest)` of 50531386176 if a full
  green `main` run is wanted before the next push.

### Update after later `main` runs (2026-12-20)

The result moves from `partial` to `pass`. It was `partial` only because
checks waited for later `main` runs, not for any defect. Runs
50531386176 (attempt 2), 50553964818 and 50556450134, each green with a
successful `prerelease`, settle these:

- The first `prerelease` exact hit (50531386176) compiled no third-party
  crate; its primary key and runner variables are recorded in the plan's
  Phase 4 step 10.
- After the version-only bumps to 1.24.0-pre.127 and pre.128, every
  rust-cache step of 50531386176 and 50553964818 restored with
  `full match: true` and kept the manifest-hash segment.
- The "Sign prerelease" step's `env:` shows `MISE_GITHUB_TOKEN:` blank
  over the `$GITHUB_ENV` export in all three runs.
- `tasks/github.py`'s `::error` under mise was fixed by #312.
- Pull request 2's first-run `GH_TOKEN` check is recorded in Phase 7
  (run 50466776732).

What remains can only happen later: qualifying runs 5 to 8 (4 of 8 so
far), the first `release` run with its two sign steps, the first real
tool-pin bump, and replacing the pre-change `prerelease` key in
`keys.toml`. PP-1039's work item says these follow-ups do not keep it
open, and work item draft-h4786m now tracks each of them with its own
acceptance criterion, so none is lost by closing PP-1039.
