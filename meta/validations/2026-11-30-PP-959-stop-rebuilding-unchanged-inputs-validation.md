---
type: "plan-validation"
id: "2026-11-30-PP-959-stop-rebuilding-unchanged-inputs-validation"
title: "Validation Report: Stop Rebuilding Unchanged Inputs Implementation Plan"
date: "2026-12-04T12:54:35+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-11-30-PP-959-stop-rebuilding-unchanged-inputs"
tags: ["build-system", "performance", "frontend", "rust", "mise", "vite", "npm", "launcher", "vergen"]
last_updated: "2026-12-04T12:54:35+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Stop Rebuilding Unchanged Inputs Implementation Plan

### Implementation Status

✓ Phase 1: Point `docs:build` at the Real Font Source - Fully implemented
✓ Phase 2: Install Frontend Dependencies Only When Their Inputs Change (B4) -
Fully implemented
✓ Phase 3: Build the Frontend Only When Its Inputs Change (B3) - Fully
implemented, including section 8 (release-only `dist/` watch), which was
added during implementation
✓ Phase 4: Emit Build Metadata Only for Release Launchers (B6) - Fully
implemented
✓ Phase 5: Record the Warm No-op Measurement - Fully implemented

### Automated Verification Results

✓ Full run passes: `mise run` (exit 0, 209.27 s, at `nqppskol`). It printed
  `[deps:install:node] sources up-to-date, skipping` and
  `[build:frontend] sources up-to-date, skipping`, and left the working copy
  unchanged, so `fix` rewrote nothing.
✓ Phase 5 record, task presence:
  `jq -e '.summary.tasks | [.["build:frontend"], .["deps:install:node"]] | all(.presence == {"standing": "absent", "absence": "skipped"})'`
  → `true`
✓ Phase 5 record, no visualiser recompile:
  `jq -e '[.runs[].tasks | .["lint:server:check"], .["lint:cli:check"], .["test:unit:visualiser"] | .units.compiling + .units.checking] | all(. == 0)'`
  → `true`
✓ Record's `mise` field: `2026.10.8 macos-arm64 (2026-10-11)`
✓ No `sources` entry still names the old
  `skills/visualisation/visualise/frontend` path.

The per-phase red-then-green steps and the mutation checks were run during
implementation and are recorded in the plan. They were not repeated here. The
full `mise run` covers all their final green states.

### Code Review Findings

#### Matches Plan:

- `mise.toml`: `deps:install:node` and `build:frontend` have the planned
  `sources` and single-marker `outputs`. `build:frontend:stub` and
  `types:frontend:check` both `wait_for = ["build:frontend"]`. The font glob
  points at `cli/visualiser/frontend/public/fonts/**/*`.
- `tests/unit/tasks/test_task_freshness.py` matches the plan's snippets:
  every source matches a file, input coverage, self-invalidation guards,
  single-marker outputs, and the comment-stripping `build`-block parse of
  `vite.config.ts`.
- `vite.config.ts` turns on `build.manifest`. `assets.rs` adds
  `#[exclude = ".vite/*"]` with the `include-exclude` feature, and adds
  `frontend_embed_tests` with its precondition that the manifest exists on
  disk, plus non-vacuity asserts.
- `cli/launcher/build/version_stamp.rs`, `build.rs` and
  `tests/version_stamp.rs` match the plan word for word. That includes the
  `OVERRIDES` refusal and the `PG-s` / `PG-r` fixture split. `version.rs`
  is cut down as specified, and the `development_build` module is gated on
  `debug_assertions`.
- The release-guard lane spreads `_ENV_WITHOUT_GIT_HEAD_WATCH` into both
  build environments.
- `assert_staged_launchers_built_from(version, *, commit)` reports a missing
  version and a missing commit separately. Both release flows pass
  `git.head_commit(context)`.
- `COLD_DELETIONS` gains `dist`. The `_listed` helper produces "a, b and c".
  The help text, README and tests are updated to match.
- `accelerator::version_stamp` is registered as a matrix consumer.
  `test_log.py` drops `CLASSIFY` by value.
- README additions: the "Task freshness" subsection, the `VERGEN_IDEMPOTENT`
  note in the release-guard section, and the cold-state `dist` mention. The
  "make no commit" bullet is removed.

#### Deviations from Plan:

- **Phase 3 §8 (planned in hindsight):** `build.rs` now watches `dist/` only
  for the `release` profile, through `build/frontend_dist.rs`. It has its own
  integration test, `tests/frontend_dist_watch.rs`. The plan documents why:
  without it, the clippy lanes re-check the visualiser on every run, because
  rustc does not rewrite an unchanged `.rmeta`.
- **Phase 4 mutation check:** the second half used
  `profile == BuildProfile::Release || true` instead of `true`, because the
  build script runs with `--deny=warnings`. The plan records this.
- **Phase 4 tests not named in the plan:** `test_session.py` and
  `test_rust.py` pinned the matrix adoption count, and now expect 6.
- **Commits on the branch outside the plan's scope:** "Confine the GitHub
  client to the bundled trust roots" (octocrab `rustls-webpki-tokio`,
  `test_bundled_trust_roots.py`, third-party notices), "Re-date the picomatch
  advisory ignore", and "Bump dompurify past the SAFE_FOR_TEMPLATES bypass
  advisory". They kept `mise run` green against outside changes. The phase 5
  record measures the commit with the dompurify bump. They are unrelated to
  PP-959, so the PR description should name them, or they should be split
  out.

#### Potential Issues:

- **Profile name used as a proxy for `debug_assertions`.** Both decisions
  (`FrontendEmbedding::for_cargo_profile` and
  `BuildProfile::from_cargo_profile`) key on `PROFILE == "release"`. Cargo
  sets `PROFILE` from which profile a custom profile inherits, not from its
  `debug-assertions`. Today `cli/Cargo.toml` overrides `debug-assertions` in
  no profile, so this holds. The release-guard lane forces
  `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=false`, which agrees with the
  proxy. Two cases would break it:
  - A future dev-inheriting profile with `debug-assertions = false`. It
    would embed `dist/` without watching it, and ship a stale frontend.
  - A release build with debug assertions turned on. It would read `dist/`
    at runtime and still be stamped.

  Both modules document the dependency, and so do the plan's Migration
  Notes. Nothing enforces it.
- **`build:frontend` sources leave out `e2e/` and `tsconfig.e2e.json`
  inputs, but `tsc -b` follows the e2e reference.** `tsconfig.json`
  references `tsconfig.e2e.json`, so `build:frontend`'s `tsc -b` also
  type-checks `e2e/`. A type error added only under `e2e/` will not rerun a
  fresh `build:frontend`. `types:frontend:check` still catches it. The plan
  accepts this ("What We're NOT Doing"). It is noted because the build's
  pass/fail now depends on whether it ran.
- **Failed build leaves its marker.** If Vite writes the manifest and then
  fails, the next run sees `build:frontend` as fresh. This is documented in
  the README, with `mise run --force` as the recovery. It is accepted
  behaviour.
- **Nit:** in `tasks/README.md`, the re-wrapped cold-state paragraph leaves
  one line ("before each timed run. It takes about 25 minutes at
  `--runs 3`, …") well past 80 columns. Nothing enforces Markdown width,
  but the neighbouring prose is wrapped.

### Manual Testing Required:

The plan records all manual criteria as done during implementation:

- B4 sentinel, version-bump, description and deleted-`node_modules` checks
- B3 fingerprint-log, per-source touch, marker-string, stub-only `dist/`,
  release `/.vite/manifest.json` fallback, and two-workspace checks
- B6 checks: parent-HEAD move without a launcher rebuild, release positive
  control, dev `unknown` fields, release SHA and timestamp

This validation re-observed only one of them: the warm no-op skips of both
frontend tasks in a live `mise run`. Before the first real release, check:

1. Release flow:
   - [ ] `prerelease_prepare` on CI passes
         `assert_staged_launchers_built_from` with zigbuild cross-compiles.
         This is the first real exercise of the commit check.

### Recommendations:

- Split out or explicitly describe the three unrelated commits (GitHub
  client trust roots, picomatch, dompurify) in the PR.
- Consider a cheap guard test asserting that no `[profile.*]` in
  `cli/Cargo.toml` sets `debug-assertions`. That would make the
  profile-as-proxy assumption fail loudly instead of silently.
- Re-wrap the long line in `tasks/README.md`'s cold-state paragraph.
- After the next mise bump, run the re-check the README's "Task freshness"
  subsection describes.
