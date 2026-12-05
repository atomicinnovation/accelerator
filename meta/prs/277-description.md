---
type: "pr-description"
id: "277"
title: "[PP-959] Skip frontend installs and builds whose inputs are unchanged, and stamp only release launchers"
date: "2026-12-04T13:41:58+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-959"
parent: "work-item:PP-959"
relates_to: ["plan:2026-11-30-PP-959-stop-rebuilding-unchanged-inputs", "plan-validation:2026-11-30-PP-959-stop-rebuilding-unchanged-inputs-validation"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/277"
pr_number: 277
tags: ["build-system", "performance", "frontend", "rust", "mise", "vite", "npm", "launcher", "vergen"]
revision: "08239b12327a61eb02852bea657bd0c67f866db6"
repository: "accelerator"
last_updated: "2026-12-05T15:48:12+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-959] Skip frontend installs and builds whose inputs are unchanged, and stamp only release launchers

## Summary

A `mise run` with nothing changed still did three pieces of needless work:

- `deps:install:node` ran `npm ci`, which threw away the TypeScript and Vite
  caches.
- `build:frontend` rewrote `dist/`, which made the visualiser recompile.
- The launcher's `build.rs` watched the parent repository's `.git/HEAD`, so a
  commit in one jj workspace rebuilt the launcher in every other.

This PR gives both frontend tasks freshness checks. It also makes only
release-profile builds watch `dist/` or stamp the launcher with the commit
and build time, and makes releases refuse a launcher built from an earlier
commit. On the macOS host, a warm no-op `mise run` falls from 276.7 s to
221.1 s, and the cargo units compiling fall from 5 to 2.

## Changes

- **`deps:install:node` freshness.** Its `sources` are `package.json` and
  `package-lock.json`. Its only `outputs` entry is npm's own
  `node_modules/.package-lock.json`, so a deleted or failed install counts as
  stale.
- **`build:frontend` freshness.** Its `sources` cover `src/`, `public/`,
  `index.html`, `vite.config.ts`, `tsconfig*.json` and the npm manifests. Its
  only output is `dist/.build-complete`, which `stamped_build`
  (`tasks/shared/build_stamp.py`) writes around `npm run build`:
  - it removes the stamp before the build and writes it only once the build
    succeeds, so a failed or interrupted build reruns;
  - it dates the stamp to when the build *started*, so a source saved
    mid-build is newer than the stamp and the next run rebuilds;
  - `build:frontend:stub` never writes it, so a `dist/` holding just the
    stub's `index.html` still counts as stale.
- **The stamp stays out of the release binary.** `assets.rs` excludes
  `.build-complete` from the rust-embed (new `include-exclude` feature;
  `globset` was already in the lockfile). `shipped_frontend_tests` checks
  this against the real build.
- **Ordering.** `build:frontend:stub` and `types:frontend:check` now
  `wait_for` `build:frontend`. In `default`, the stub can no longer race the
  real build, and the type-check no longer runs `tsc -b` alongside it.
- **The visualiser watches `dist/` only in release builds.** Outside release
  builds, rust-embed reads `dist/` at runtime. Rerunning the build script there
  left clippy's check units stale for good, because rustc does not rewrite an
  unchanged `.rmeta`. The decision lives in `build/frontend_dist.rs`, which
  `build.rs` and `tests/frontend_dist_watch.rs` both include.
- **The visualiser refuses to embed what it doesn't watch.** rust-embed
  embeds wherever debug assertions are off, but Cargo doesn't tell build
  scripts whether they are, so `build.rs` decides on `PROFILE`. It now sets
  `cfg(frontend_dist_watched)` beside the watch, and `assets.rs` raises a
  `compile_error!` where it would embed without it. A dev-inheriting profile
  with debug assertions off now fails to compile instead of serving a stale
  frontend.
- **The launcher stamps only release builds.** `build/version_stamp.rs`
  chooses by Cargo's `PROFILE`. Release builds embed the SHA and build time
  and watch `.git/HEAD`. Dev builds embed only the target triple and print
  `commit: unknown` and `built:  unknown`. `tests/version_stamp.rs` checks both
  profiles against the hermetic `PG-s` fixture. The release-guard lane now
  runs its release launcher's `version` and checks that it reports a real
  commit and vergen's build-time placeholder, which covers `build.rs`'s
  wiring end to end.
- **The release-guard lane sets `VERGEN_IDEMPOTENT=1`.** A commit no longer
  rebuilds its release launchers.
- **Releases check the commit.** `assert_staged_launcher_versions` is now
  `assert_staged_launchers_built_from(version, *, commit)`. Both release flows
  pass `git rev-parse HEAD`, so a cross-compile left over from an earlier
  commit is refused. The refusal names what stamps the commit (a
  release-profile build without `VERGEN_IDEMPOTENT`). The launcher passes the
  SHA through `std::hint::black_box`, so it stays in the binary as one run of
  bytes the check can find.
- **`measure:build --cache-state cold` also deletes `dist/`**, so cold records
  still time the real frontend build. A list of three or more deleted paths
  now reads "a, b and c".
- **`docs:build`'s font source** pointed at a path that no longer exists, so
  font edits never reran it. It now points at
  `cli/visualiser/frontend/public/fonts`. A new guard fails any `sources`
  pattern in `mise.toml` that matches no file.
- **New guards.**
  - `test_mise_freshness.py` drives the real mise over `stamped_build` in a
    throwaway project. It checks that an unchanged build is skipped and that
    a saved source, a missing stamp, a failed build or a mid-build save
    reruns it.
  - The deny lane fails when `webpki-root-certs` (reqwest's roots) and
    `webpki-roots` (octocrab's) resolve to different versions.
  - The octocrab trust-root test now fails in CI when `cargo` is missing,
    rather than skipping.
- **Docs.** `tasks/README.md` gains a "Task freshness" section (including
  `--force deps:install:node` after a Node bump), notes `VERGEN_IDEMPOTENT`
  in the release-guard section, adds `dist` to the cold state, and drops the
  "make no commit while measuring" rule. `RELEASING.md` step 5 names the
  commit check.

## Context

- Work item: `meta/work/PP-959-stop-rebuilding-unchanged-inputs.md`
- Research: `meta/research/codebase/2026-11-30-PP-959-stop-rebuilding-unchanged-inputs.md`
- Plan: `meta/plans/2026-11-30-PP-959-stop-rebuilding-unchanged-inputs.md`
- Reviews: `meta/reviews/work/PP-959-stop-rebuilding-unchanged-inputs-review-1.md`,
  `meta/reviews/plans/2026-11-30-PP-959-stop-rebuilding-unchanged-inputs-review-1.md`
  and `meta/reviews/prs/277-review-1.md`
- Validation: `meta/validations/2026-11-30-PP-959-stop-rebuilding-unchanged-inputs-validation.md`
- Record: `meta/measurements/build_2026-12-04T121353Z_engywook_warm-no-op_devtools.json`,
  compared with `build_2026-11-17T070532Z_engywook_warm-no-op_devtools.json`
- Follow-up: `meta/work/drafts/draft-4h880w-stop-the-frontend-build-racing-the-dist-assert.md`
  covers the other half of the `dist/` race, between the frontend build and
  the test lanes' `dist/` assert.

## Testing

- [x] `mise run` exits 0 at `a33ca539`, the last commit that touches code,
      in 311.18 s. It printed `sources up-to-date, skipping` for both
      `deps:install:node` and `build:frontend`, and left the working copy
      clean. The later commits change only `meta/`.
- [x] A dry run of `prerelease_prepare`'s cross-compile and commit check
      (without the version bump) passes for all four targets against real
      `cargo zigbuild` output. Its first run caught the `darwin-x64` bug
      described under Notes for Reviewers.
- [x] Every new or changed test was seen to fail before its change and pass
      after it. Mutants confirmed the new guards bite:
  - the release-guard `version` test fails with `build.rs` hard-wired to
    `BuildProfile::Development`;
  - `stamped_build` dated at completion, or not removing the stamp first,
    each fails exactly the matching mise-freshness test;
  - the visualiser refuses to compile with
    `CARGO_PROFILE_DEV_DEBUG_ASSERTIONS=false`, and with `build.rs`
    hard-wired to `FrontendEmbedding::ReadAtRuntime`;
  - the launcher's dev-profile checks were mutation-tested in two halves
    split by `cfg!(test)`.
- [x] Warm no-op record (taken before the review response, which kept the
      skip behaviour): both frontend tasks are `absent` / `skipped`. In all
      five timed runs, `lint:server:check`, `lint:cli:check` and
      `test:unit:visualiser` compile and check 0 units. On 17 Nov they did
      2, 1 and 1 in every run.
- [x] Manual checks at the original commits:
  - B4: a sentinel under `node_modules/.tmp/` survives a rerun; a dependency
    bump, a `package.json` edit and a deleted `node_modules` each rerun the
    install;
  - B3: the fingerprint log shows no `dist/` dirty reason after a no-change
    run; a marker string reaches `dist/assets/`; two jj workspaces don't
    invalidate each other's skips;
  - B6: moving the parent `.git/HEAD` rebuilds no dev launcher; a release
    build does name `.git/HEAD` in the fingerprint log; the dev launcher
    prints `unknown`; a release launcher prints the new HEAD and a later
    timestamp.

## Notes for Reviewers

- **The commit check nearly blocked every release.** On
  `x86_64-apple-darwin` the optimiser wrote the SHA out as `movabs`
  instruction immediates rather than data. The launcher printed the right
  commit, but grepping the binary missed it. `black_box` on the live
  `version` path keeps the bytes together on every target. A future change
  that makes the SHA a compile-time constant again would bring the bug back,
  and only a cross-compile of that target shows it.
- **Profile name as a stand-in.** Both build scripts decide on
  `PROFILE == "release"`, because Cargo doesn't give build scripts
  `CARGO_CFG_DEBUG_ASSERTIONS` (checked on 1.90.0 across dev, release, custom
  profiles and `CARGO_PROFILE_*_DEBUG_ASSERTIONS`). The visualiser's
  `compile_error!` enforces the assumption. The launcher doesn't need to: a
  mismatch there only yields a binary printing `unknown`, which the commit
  check refuses.
- **`e2e/` is not a `build:frontend` source**, though `tsc -b` follows
  `tsconfig.json`'s e2e reference. An e2e-only type error won't rerun a fresh
  build. `types:frontend:check` still catches it.
- **A dev visualiser built before this change** may need
  `cargo clean -p accelerator-visualiser` once to stop re-checking.
- **Matrix consumer.** `accelerator::version_stamp` adopts the shared VCS
  matrix. It is registered in `CONSUMERS`, and the adoption count in the
  fixture summary goes from 5 to 6.
- **Unrelated commits** that kept `mise run` green on this branch:
  - "Confine the GitHub client to the bundled trust roots" turns on
    octocrab's `rustls-webpki-tokio` feature. The macOS trust-settings daemon
    timed out under test load and failed `OctocrabClient` construction. This
    adds `webpki-roots` (CDLA-Permissive-2.0) to the notices, and
    `test_bundled_trust_roots.py` now covers octocrab.
  - "Re-date the picomatch advisory ignore" moves its review-by date from
    2026-12-01 to 2027-01-03. There is still no fix.
  - "Bump dompurify past the SAFE_FOR_TEMPLATES bypass advisory" makes the
    same 3.4.17 → 3.5.1 bump as Dependabot's #274. Whichever merges second
    becomes a no-op.
- **Other rises in the compare report** come from outside this PR:
  - five tasks joined `default` since 17 Nov;
  - `lint:store-duplication:check` walks all of `cli/target`;
  - `public-api:check` now runs inside a shorter, busier test phase.

  The plan's phase 5 has the details.
