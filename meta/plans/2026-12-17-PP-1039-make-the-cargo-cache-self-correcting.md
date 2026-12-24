---
type: "plan"
id: "2026-12-17-PP-1039-make-the-cargo-cache-self-correcting"
title: "Make the Cargo Cache Self-Correcting Implementation Plan"
date: "2026-12-17T13:56:07+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1039"
parent: "work-item:PP-1039"
derived_from: ["codebase-research:2026-12-17-PP-1039-make-the-cargo-cache-self-correcting"]
tags: ["build-system", "ci", "caching", "rust-cache", "cargo"]
revision: "45e0f8543f27cb789b1bf72d88400ed669530156"
repository: "accelerator"
last_updated: "2026-12-20T10:50:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Make the Cargo Cache Self-Correcting Implementation Plan

## Overview

Key every rust-cache step on everything that can make a restored entry stale,
purge the stale `main` entries, cache cargo-pup's build directory, and remove
the local `include-flate-compress` patch (pull request 1, urgent). Then route
every compiling cargo call through one shared helper whose guard catches an
exact cache hit that still recompiles third-party crates, and acts on it by
ref and job class (pull request 2).

The work item's requirements, acceptance criteria and drafting notes are the
specification. This plan does not reopen them; it decides only what they left
to the plan, and those decisions are listed in "Decisions this plan makes".

## Current State Analysis

- Ten rust-cache steps in `.github/workflows/main.yml` (`:49-56`, `:96-108`,
  `:155-158`, `:181-184`, `:244-247`, `:281-284`, `:337-342`, `:389-394`,
  `:698-702`, `:844-848`) all pin
  `Swatinem/rust-cache@c19371144df3bb44fab255c43d04cbc2ab54d1c4`, set only
  `workspaces`, have no `id:`, and set neither `key` nor `shared-key`. Nothing
  reads `cache-hit`.
- `check-architecture` installs nightly only through `deps:install:nightly`,
  a `depends` edge of `pup:check` and `public-api:check`, so after rust-cache
  (`main.yml:337-361`). Its comment at `:344-349` wrongly says both tools are
  rebuilt from source each run.
- `host:cpu-counts` runs only in `test-integration` (`main.yml:125-126`),
  pinned there by `tests/unit/tasks/test_workflows.py:756-769`.
- Only `prerelease` and `release` declare `permissions:` (`:662-665`,
  `:808-811`). `actions: write` appears nowhere.
- About 25 compiling cargo calls are hand-built strings passed to
  `context.run` across `tasks/build.py`, `tasks/lint/{cli,server}.py`,
  `tasks/test/{cli,unit,integration}.py`, `tasks/pup.py` and
  `tasks/public_api.py`. `tasks/shared/dev_builds.py:70-104` is the only argv
  builder; `tests/support/artefacts.py` reuses it.
- `tasks/shared/instrumented_build.py` already parses cargo JSON
  (`UnitListing.parse`, `_json_messages`). `test:unit:cli`'s settled build
  (`tasks/test/cli.py:315-343`) already uses `--message-format=json` and greps
  stderr for `Compiling`.
- `cargo llvm-cov show-env` 0.8.7 (the `mise.toml:33` pin) prints no
  `RUSTFLAGS` line. It prints `RUSTC_WRAPPER` and
  `__CARGO_LLVM_COV_RUSTC_WRAPPER_RUSTFLAGS`, through which the wrapper applies
  the instrumentation flags (checked locally against 0.8.7). The task merges
  every printed line into `env=` (`tasks/test/cli.py:484-498`).
- `cli/Cargo.toml:57` holds `[workspace.package].version`, which
  `tasks/version.py:89` rewrites on every `main` push in a `[skip ci]`
  commit, so a hash of the whole file changes on every prerelease.
- `cli/Cargo.toml:54` excludes `patches/include-flate-compress`, and
  `:316-321` holds `[patch.crates-io]`. `cli/Cargo.lock` has
  `include-flate-compress` 0.3.4 as a path crate and zstd 0.14.3.
  `licenses/accelerator-third-party-notices.txt:5682-5685` lists 0.3.4.
- `cargo zigbuild` 0.22.3 and `ziglang` 0.16.0 are resolved in `uv.lock`;
  both cross-compile tasks run with `pty=True` (`tasks/build.py:374-378,
  427-431`). zigbuild accepts `--message-format`.
- `cargo nextest` 0.9.138 accepts `--cargo-message-format`, which forwards
  cargo's JSON to stdout.

## Desired End State

After pull request 1:

- Every rust-cache step has `id: rust-cache` and
  `key: ${{ steps.cache-pins.outputs.key }}`, fed by a `cache-pins` step that
  prints the manifest hash (the hash of the `[profile.*]`, `[patch]` and
  `[workspace.dependencies]` sections of `cli/Cargo.toml`) followed by only
  that job's pins.
- `check-architecture` installs nightly before rust-cache and caches
  `cli -> .pup`. `test-unit` reports its CPU counts.
- The `include-flate-compress` patch is gone; `deny:check` and
  `notices:check` pass.
- A workflow test fails, naming the case, for any break of cases (a) to (e).

After pull request 2:

- `tasks/shared/cargo.py` runs every compiling cargo call. Its guard, idle
  locally, logs the job cache prefix on every CI call, lists the `main`
  entries read-only on `main`, and on an exact hit that recompiles a
  third-party crate warns (pull requests), fails and deletes (`main`, test or
  check job), or deletes and warns (`main`, release-path job).
- All ten jobs grant `contents: read` (or their existing `contents: write`)
  plus `actions: write`; every step that runs the guard carries the job token
  as `GH_TOKEN` on `main` runs only, and the helper strips it from the
  environment cargo runs in. mise-action receives the same main-only token,
  so pull-request runs export no `MISE_GITHUB_TOKEN`. No step carries both
  the token and the signing secret.
  *Superseded for mise-action by PP-1066*
  (`meta/plans/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`):
  every mise-action step now passes `${{ secrets.GITHUB_TOKEN }}` on every
  ref, a withdrawal step clears its exported copy off `main`, and
  `MISE_TOKEN_NOT_MAIN_ONLY` is gone.
- The workflow test also enforces cases (f) to (i), and case (j): no step
  that carries `ACCELERATOR_RELEASE_SECRET_KEY` also carries `GH_TOKEN` or
  can receive `MISE_GITHUB_TOKEN`.

Verify with `mise run` (the bare default task) and the manual CI evidence each
phase lists.

### Key Discoveries

- rust-cache only hashes what its own step can see, so every input must be
  lifted into a step before it: nightly, and the pin fragment.
- `json-render-diagnostics` keeps cargo's `Compiling` lines and rendered
  diagnostics on stderr, so `_settled_build`'s grep and every human-facing
  message survive the switch.
- With `pty=True`, stdout and stderr merge; cargo's JSON lines are still whole
  lines in the captured stream, so the guard can parse pty builds too.
- `tests/unit/tasks/test_workflows.py` uses an `_invariants` function plus
  named mutations (`:410-467`). The new tests extend that style so that each
  mutation must report one named rule, not merely raise.
- `tasks/shared/vendor/pin_guard/github_issues.py:32-62` (`GhRunner`,
  `run_gh`, injected runner) is the client shape the cache client copies.
- Tests import shared test code as `tests.unit.tasks.<module>`
  (`pyproject.toml:65-66`: importlib mode, `pythonpath = ["."]`).

## What We're NOT Doing

- Save-only-on-`main`, experiment prefixes and quotas (PP-1017); toolchain
  download caching (PP-1028); CPU counts in every job (PP-1020).
- Dropping the redundant `cli -> target/release-guard` workspace (PP-1017).
- Upgrading rust-cache to a release with PR #395.
- Routing cargo calls under `tests/` through the helper (see Decisions).
- Adding a CI-only mise task (PP-961).
- Refreshing the unchecked `cli/licence-audit/new-trees.txt` snapshot.

## Decisions This Plan Makes

These settle the research's open questions and the choices the work item left
to the plan.

1. **Key-input entry point.** A module, `tasks/shared/cache_pins.py`, run
   as
   `uv run --frozen --only-group build python -m tasks.shared.cache_pins "$GITHUB_JOB"`,
   prints `key=<manifest hash><pin fragment>`, the whole `key` input, and the
   step appends it to `$GITHUB_OUTPUT`. The workflow never writes a key
   expression of its own: rust-cache and the hand-over step both read
   `steps.cache-pins.outputs.key`. No
   mise task, no invoke registration. `uv run` is used because importing
   `tasks.shared` imports `tasks/__init__.py`, which needs the project's
   Python dependencies; `--only-group build` matches mise's `postinstall`
   sync, so the step neither installs the `dev` group nor changes the
   environment later tasks run in.
2. **Key-input format.** The manifest hash followed directly by the pin
   fragment. The **manifest hash** is the SHA-256 hex digest (64 characters)
   of the `profile`, `patch` and `workspace.dependencies` tables of
   `cli/Cargo.toml`, as `tomllib` reads them, serialised as JSON with sorted
   keys and no whitespace; an absent table serialises as absent. It leaves
   out `[workspace.package].version`, which every prerelease bumps, and
   comments and layout, which change no fingerprint (user decision after
   plan review 1). The pin fragment is empty when the job depends on no pin;
   otherwise `-<tool>-<version>` per pin, in table order, for example
   `-cargo-pup-0.1.8-cargo-public-api-0.52.0`. A version that does not match
   `^[A-Za-z0-9.+_-]+$` makes the module fail, so no pin value can inject a
   line into `$GITHUB_OUTPUT`.
3. **Key sources are read as text, not imported.** `tasks/shared/rust.py` is
   read with `ast` (module-level string assignments), `cli/Cargo.toml`,
   `mise.toml` and `uv.lock` with `tomllib`. The tests can then change an
   unrelated line in a copy and check that no fragment changes.
4. **zigbuild pins join the release-path fragment.** `prerelease` and
   `release` get the `cargo-zigbuild` and `ziglang` versions from `uv.lock`.
   zigbuild points `CC` and the linker at wrapper scripts that live in a
   versioned directory, and build scripts that compile C (zstd-sys among them)
   fingerprint those variables, so a bump would otherwise rebuild them on
   every exact hit. This follows the user's decision that "self-correcting"
   covers every fingerprint input. The pin-fragment tests derive these pins
   from the jobs that run `prerelease:prepare` or `release:prepare`.
5. **zigbuild is guarded, not unguarded.** It accepts `--message-format`, and
   the guard can parse the merged pty stream, so it keeps `pty=True` and is
   guarded. A recompile there follows the release-path behaviour of
   requirement 5.
6. **Unguarded calls.** Exactly two:
   - `cargo nextest list`: its stdout must be one nextest JSON document that
     `NextestListing.parse` reads; forwarding cargo's messages there would
     break it. It runs only on a filtered run, which CI never makes.
   - `cargo public-api`: its stdout is the rendered API, byte-compared with
     the snapshot, and it passes no message format to the rustdoc build it
     runs.

   `cargo nextest run` and `cargo llvm-cov nextest` are guarded through
   `--cargo-message-format=json-render-diagnostics`.
7. **Cargo calls under `tests/` are not tasks.** Requirement 4 and cases (d)
   and (f) cover `tasks/` and `mise.toml` only, as the work item says. The
   three test-side callers are recorded here as known exclusions:
   - release-guard (`tests/integration/release_guard/test_release_guard.py`)
     sets `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS` to fixed values per build;
     they are the same on every run, so they never make an entry stale, and
     its target directory is cached through `cli -> target/release-guard`;
   - `tests/support/artefacts.py` runs `build:cli:dev`'s exact argv after the
     guarded `build:cli:dev` has built it, so it compiles nothing;
   - the pup probe (`tests/integration/pup/test_import_rule.py`) builds a
     temporary workspace outside every cached directory, which the
     out-of-cache rule would skip anyway.
8. **Case (d) models `show-env`.** The rules treat a call that merges
   `parse_build_environment(...)` output into a task's environment as setting
   every variable in a captured `show-env` fixture
   (`tests/unit/tasks/fixtures/rust-cache/llvm-cov-show-env.txt`, captured from
   the pinned cargo-llvm-cov). `__CARGO_LLVM_COV_RUSTC_WRAPPER_RUSTFLAGS`
   counts as `RUSTFLAGS`, because it is the `RUSTFLAGS` the wrapper applies.
   The capture's version sits beside it in `llvm-cov-show-env.version`, as
   `nextest-list.version` does for the nextest capture, and a test modelled on
   `test_the_capture_was_taken_with_the_pinned_nextest` checks it equals the
   `mise.toml` cargo-llvm-cov pin, so a pin bump forces a re-capture. This keeps the named exception
   (`test:unit:cli`, `RUSTFLAGS`) tied to what the task really does rather than
   to a literal that never appears.
9. **Where the guard gets its inputs.** A step straight after rust-cache,
   "Hand the cache state to the cargo guard", appends
   `ACCELERATOR_RUST_CACHE_HIT=${{ steps.rust-cache.outputs.cache-hit }}` and
   `ACCELERATOR_RUST_CACHE_KEY=<the rust-cache key input>` to `$GITHUB_ENV`,
   and, only when the rust-cache step sets `shared-key`,
   `ACCELERATOR_RUST_CACHE_SHARED_KEY=<the shared-key input>` in its place.
   No name starts with a hashed prefix. Case (g) checks that this step
   exists and that its value equals the input the rust-cache step sets
   (`shared-key` when set, else `key`), under the matching name. The
   guard builds the shared-key prefix, which has no job id, from the
   shared-key variable, and the `key` prefix otherwise. The guard
   is idle when `ACCELERATOR_RUST_CACHE_HIT` is unset, so locally. Any value
   other than `true`, the empty string included, means no exact hit: the
   guard still logs the prefix and does nothing else.
10. **Which steps run the guard (cases g, i and j).** A step runs the guard
    when it is after the rust-cache step and a task in its `mise run` closure
    (mise `depends` edges) reaches `tasks.shared.cargo.run_cargo` along its
    call path, not merely through module imports. The call graph is built
    from the AST of the `tasks` modules: from a task's body, an edge goes to
    every module-level function it references, called or passed as a value,
    that resolves to a function in the same module, a name imported from a
    `tasks` module, or an attribute of an imported `tasks` module
    (`build.server_cross_compile`). A reference through any other object is
    not followed. So `prerelease:prepare` and `release:prepare` run the guard
    (through `build.server_cross_compile` and `build.cli_cross_compile`),
    while the sign and finalise steps do not, though they share
    `tasks/release.py`. The job token therefore never joins the signing
    secret, and case (j) forbids any step from carrying both. A guarded call
    reached only through a reference the graph does not follow (a dict of
    callables, `functools.partial`) would run in a step without the token;
    on `main` the guard treats a missing `GH_TOKEN` as a fault
    (Decision 18), so such a miss warns rather than failing a deletion, and
    the README section says a new route to `run_cargo` must be one the graph
    follows.
11. **Case (f) scope.** The rule scans every module under `tasks/` except
    `tasks/shared/cargo.py`, and has one exclusion: `tasks/measure.py`, which
    the rule itself shows no rust-cache job reaches. It flags string and
    f-string literals that start with a compiling cargo invocation
    (`cargo [+toolchain] build|check|clippy|test|zigbuild|pup|public-api`,
    `cargo nextest run|list`, `cargo llvm-cov nextest|test|run`), and tuple or
    list literals starting `"cargo", <compiling subcommand>`. Docstrings and
    `--version` probes are not invocations. `dev_builds` therefore returns the
    helper's `CargoCommand`, and `tests/support/artefacts.py` renders its argv.
12. **Cached target directories.** The out-of-cache rule takes the cached
    directories as a domain constant in the guard: `cli/target` and `cli/.pup`
    (the release-guard directory lies inside `cli/target`). A test checks the
    constant against every rust-cache step's `workspaces` targets. A build's
    target directory is `CargoCommand.builds_into` when set, else
    `CARGO_TARGET_DIR` in its environment, else the `target` directory of the
    enclosing workspace: the nearest manifest at or above the build's manifest
    (or `cwd`) that has a `[workspace]` table, so a member-manifest build such
    as `build:server:dev` resolves to `cli/target`. `builds_into` only tells
    the guard where a tool that chooses its own directory writes; it is never
    rendered into argv, because cargo-pup passes its own `--target-dir .pup`.
    A command that sets its target directory on the command line carries it
    only in `arguments`, and the resolution reads it from there, after
    `builds_into` and before `CARGO_TARGET_DIR`; `CargoCommand` rejects
    `builds_into` together with a `--target-dir` argument. The resolution is
    one pure method, `CargoCommand.target_directory(environment, cwd)`,
    which `run_cargo` calls; the guard receives the resolved path.
13. **The pin-fragment tests ship in pull request 1**, beside the module they
    test. Requirement 9 lists requirement 8 under pull request 2, but the
    repository's TDD rule forbids shipping the step's code without its tests.
    Pull request 2 keeps every other part of requirement 8.
14. **Permissions and the token's reach.** The eight jobs that declare none
    get `contents: read` and `actions: write` permissions; `prerelease` and
    `release` add `actions: write` to their existing set. No job step uses the
    token beyond checkout, mise-action and the guard; the first pull request 2
    run confirms all ten jobs still pass. Each step that runs the guard sets
    `GH_TOKEN: ${{ github.ref == 'refs/heads/main' && secrets.GITHUB_TOKEN || '' }}`,
    so a pull-request run, where the guard only warns and never calls `gh`,
    carries no token at all. `prerelease` and `release` run only on pushes to
    `main`, so the same spelling gives their prepare steps the token they
    already have. `run_cargo` removes `GH_TOKEN`, `GITHUB_TOKEN` and
    `MISE_GITHUB_TOKEN` from the environment it runs cargo in, so build scripts, proc macros and test
    binaries do not inherit the token. The `cargo install` calls in
    `tasks/deps.py` (cargo-pup, cargo-public-api, cargo-about), which run in
    the same steps and build third-party code after a pin bump, run in the
    same token-free environment, built by one shared function,
    `cargo_environment(base, environment)` in
    `tasks/shared/cargo_command.py`, which overlays `environment` on the
    `base` mapping its caller passes (`os.environ`), so the command model
    reads no ambient state.
    The pinned mise-action (`e6a8b397…`) defaults its `github_token` input
    to `${{ github.token }}` and exports it as `MISE_GITHUB_TOKEN` to
    `$GITHUB_ENV` for every later step; it exports nothing when the input
    is empty. Every job therefore passes mise-action
    `github_token: ${{ github.ref == 'refs/heads/main' && secrets.GITHUB_TOKEN || '' }}`,
    so pull-request runs, which install mise's tools without
    authentication, carry no `MISE_GITHUB_TOKEN`. Each sign step sets
    `MISE_GITHUB_TOKEN: ""` in its step `env:`, so the exported copy never
    sits beside the signing secret (user decision after plan review 1,
    pass 3).
    Threat model: `actions: write` lets the token delete caches, artifacts
    and workflow logs and cancel or re-run workflows; it cannot write cache
    entries. On `main` the token, with that scope and the job's other
    scopes, sits as `MISE_GITHUB_TOKEN` in every step after mise-action
    except the sign steps, and as `GH_TOKEN` in the steps that run the
    guard. It stays readable by any non-cargo process in those steps,
    including the invoke task, the guard and the Node and Python tooling the
    test jobs run, and by code in the helper's own process. Stripping stops inheritance, not a deliberate read: on
    Linux a build script running as the same user can still read its parent
    process's `/proc/<ppid>/environ`. The checkout no longer stores the
    token: the eight test and check jobs check out with
    `persist-credentials: false`, as `check-docs`, `prerelease`, `release`
    and `build-docs` already do, so no job granted `actions: write` leaves
    its token in the checkout's git configuration (coordinator decision
    after plan review 1, pass 2).

    *Superseded for mise-action by PP-1066*
    (`meta/plans/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`):
    every mise-action step now passes `${{ secrets.GITHUB_TOKEN }}` on every
    ref, a withdrawal step clears its exported copy off `main`, and
    `MISE_TOKEN_NOT_MAIN_ONLY` is gone. Threat model since then: off `main`
    the token stays readable inside the mise-action step itself (`mise
    install`, the `postinstall` `uv sync`, the evaluation of `mise env`), so
    code a pull request changes and that runs there can copy it on under
    another name. The user explicitly accepted this (PP-1066's D14):
    same-repository authors already have write access, and fork pull
    requests get a read-only token. The withdrawal guards against accidental
    exposure in every later step, sign steps included, not against hostile
    code inside the install. On `main` the exposure is unchanged.
15. **`notices:update`** runs in the patch-removal phase, and its output is
    committed with the lockfile change.
16. **`cargo public-api` output location** cannot be shown statically. Phase 4
    checks it on pull request 1's first exact-hit re-run (see there).
17. **Task-to-module resolution.** A mise task's module is found by reading
    its `run = "invoke <name> ..."` line, resolving `<name>` through the
    invoke collection `tasks.ns`, and taking the task body's `__module__`;
    invoke names do not map to file names (`prerelease.prepare` lives in
    `tasks/release.py`). Decision 11's exclusion check uses import
    reachability: static `import` edges between `tasks` submodules,
    excluding the package `tasks/__init__.py`, which imports every module.
    Decision 10 starts its call graph from the task body this resolution
    finds. The import and call graphs are Python source analyses and live in
    `tests/unit/tasks/task_call_graph.py`; `mise_task_graph.py` keeps only
    task closures and task-to-module resolution.
18. **The guard's own faults.** Only a found recompile and a failed deletion
    act as requirement 5 says. Every other guard fault is a subclass of
    `CacheGuardFaultError`: `IncompleteCacheStateError`,
    `CacheListingError` (from `GhActionsCache`),
    `DependencyGraphUnavailableError` (from the guard's loader, which
    translates the `subprocess.CalledProcessError` that
    `resolved_dependencies()` raises, as `workspace_packages()` does),
    `UnreadableBuildOutputError` (a successful guarded build with no
    `compiler-artifact` message at all, from `RecompiledCrates.from_build`),
    `MissingJobTokenError` (on `main`, no `GH_TOKEN`) and
    `InvalidCachePrefixError`. The fault hierarchy, `CacheDeletionError`,
    `CacheEntry` and the `CacheEntries` protocol live in
    `tasks/shared/cache_entries.py`, which imports nothing from the guard,
    the client or `cargo_metadata.py`, so the guard can wire the client and
    the loader without an import cycle. Every exception name ends in
    `Error`, as ruff's N818 and every exception under `tasks/` do.
    The guard catches only `CacheGuardFaultError`, so any other exception is a
    bug and propagates. A fault writes a warning annotation naming the
    fault, the prefix when there is one and the failing command, in every
    job class and on every ref, deletes nothing, and leaves the build's
    result unchanged, even when a recompile was found. A release-path job
    therefore never fails because of the guard, and a read-only listing
    never turns a clean `main` run red. `CacheState.from_environment` has
    three outcomes: `None` when `ACCELERATOR_RUST_CACHE_HIT` is unset
    (idle, nothing happens), a `CacheState`, or `IncompleteCacheStateError`
    raised, naming the missing or invalid variables, for an empty key
    input, a missing `GITHUB_JOB`, `RUNNER_OS` or `RUNNER_ARCH`, or a job
    outside `RUST_CACHE_JOBS`; it never builds a prefix from them, and its
    warning names no prefix or job class. A `gh cache delete` that answers
    not-found counts as deleted, since parallel guarded calls in one job,
    and overlapping `main` runs, delete the same entries. Before any
    deletion the guard checks the prefix is `v0-rust-`, then either a
    64-hex manifest hash and a pin fragment ending in `-<job>-<OS>-<arch>-`,
    or a shared key ending in `-<OS>-<arch>-`; a prefix that fails is
    `InvalidCachePrefixError`.
19. **Listing once per job.** The read-only `main` listing runs once per job
    and prefix: the first guarded call writes its count to a marker file
    named by the prefix, and later calls log that count. A deletion always
    lists afresh. The seam says which is which: `CacheEntries` has
    `count_on_main(prefix) -> int`, which the guard uses for the logged
    count, and `on_main(prefix) -> list[CacheEntry]`, which it uses before
    deleting. `CountMemoisedEntries(entries, marker_directory)` memoises
    only `count_on_main` and passes `on_main` and `delete` straight through;
    `CacheGuard.for_ci` wires it with `$RUNNER_TEMP`, and when `RUNNER_TEMP`
    is unset it counts on every call.
    Per-process state does not depend on how many guards exist: `run_cargo`
    builds its default guard once per process (`default_guard()`, memoised),
    so the incomplete-state warning is written once per process, and
    `resolved_dependencies()` is memoised at module level, so a process runs
    `cargo metadata` at most once.
20. **A release-path recompile may be a false positive, and still deletes.**
    `prerelease:prepare` and `release:prepare` pull and bump before they
    build, so they build a newer HEAD than the checkout rust-cache keyed. A
    dependency bump merged in between makes the build recompile crates the
    entry never held. The guard still deletes: the entries belong to a key
    the next `main` run, which checks out that newer HEAD, will not use. Its
    release-path warning says that `prepare` builds a newer HEAD than the
    checkout, so a dependency bump in between can cause the recompile.

## Implementation Approach

Pull request 1 is three code phases and a manual phase. Pull request 2 is
three code phases (helper first, then moving tasks onto it, then turning the
guard on) and a manual phase. Each code phase is test-first and leaves
`mise run` green, so each could merge on its own.

Within the workflow test, a rules module
(`tests/unit/tasks/rust_cache_rules.py`) returns a list of `Finding`s, each
tagged with a member of a `@unique` `Rule(StrEnum)`, as
`tasks/lint/crate_dependencies.py` does. Each member names the violation,
and its value describes the violation in words, so name and value read the
same way:
`KEY_INPUT_NOT_FROM_CACHE_PINS`, `HASHED_VARIABLE_SET_LATE`,
`TOOLCHAIN_INSTALLED_LATE`, `FINGERPRINT_VARIABLE_IN_TASK`,
`UNVERIFIED_RUST_CACHE_COMMIT`, `CARGO_CALL_OUTSIDE_HELPER`,
`CACHE_HIT_NOT_HANDED_TO_GUARD`, `CACHE_DELETION_NOT_PERMITTED`,
`CHECKOUT_PERSISTS_WRITE_TOKEN`, `GUARD_WITHOUT_JOB_TOKEN`,
`MISE_TOKEN_NOT_MAIN_ONLY`,
`JOB_TOKEN_BESIDE_SIGNING_SECRET`. The test
asserts the real repository yields none,
and that each named fixture yields exactly its own rule.

*Superseded for mise-action by PP-1066*
(`meta/plans/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`):
every mise-action step now passes `${{ secrets.GITHUB_TOKEN }}` on every
ref, a withdrawal step clears its exported copy off `main`, and
`MISE_TOKEN_NOT_MAIN_ONLY` is gone.

The rules module holds only the rules and `Finding`. Its inputs live in four
test-support modules, each with its own small unit tests:
`tests/unit/tasks/mise_task_graph.py` (task closures and task-to-module
resolution), `tests/unit/tasks/task_call_graph.py` (the import and call
graphs of Decisions 10 and 17), `tests/unit/tasks/workflow_model.py` (jobs,
steps, `env:` blocks and `$GITHUB_ENV` writes) and
`tests/unit/tasks/task_source_scan.py` (the AST scanners for environment
assignments and cargo-call literals).

The workflow stays inline rather than moving the per-job cache steps into a
composite action, so that every rule reads the steps it checks directly.

---

## Phase 1: The pin fragment (pull request 1)

### Overview

A tested module that prints one job's whole `key` input: the manifest hash
followed by the job's pin fragment, reading only that job's pins.

### Changes Required

#### 1. Mise task graph test support

**File**: `tests/unit/tasks/mise_task_graph.py` (new),
`tests/unit/tasks/test_mise_task_graph.py` (new)
**Changes**: no new graph model. The existing
`tasks.shared.build_measurement.task_graph.TaskGraph` is built with its only
constructor, `TaskGraph.parse`, from `mise tasks --json` output, as
`tasks/shared/build_measurement/session.py` does; that output also gives
each task's `run` lines. Its `closure(root)`, which excludes the root, gives
the closures. The module adds only two functions: `invoke_module(task)`,
per Decision 17, and `tasks_run_by(job)`, from a workflow job's
`mise run <task>` steps. Tests cover a `prerelease.*` task resolving to
`tasks/release.py` and a run line with extra arguments.

#### 2. Pin-fragment tests

**File**: `tests/unit/tasks/shared/test_cache_pins.py` (new)
**Changes**: Expected pins are derived from the workflow, not from the
module's table: a job's closure reaching `deps:install:pup`,
`deps:install:public-api` or `deps:install:cargo-about` needs that tool's pin;
reaching `test:unit:cli` needs cargo-llvm-cov; reaching `prerelease:prepare` or
`release:prepare` needs cargo-zigbuild and ziglang. `deps:install:nightly`
adds none. Tests:

- each rust-cache job's fragment holds exactly its expected pins;
- a job with no pin gets an empty fragment;
- a changed unrelated line in a copy of `mise.toml`, `tasks/shared/rust.py`
  or `uv.lock` leaves every fragment unchanged;
- a changed pin changes the fragment of exactly the jobs that need it (covers
  the cargo-llvm-cov and tool-pin acceptance criteria);
- `main` prints `key=<value>` for the job named on the command line, where
  the value is the manifest hash followed by that job's fragment, and fails
  for an unknown job;
- in a copy of `cli/Cargo.toml`, a changed `[workspace.package].version`
  leaves the manifest hash unchanged;
- in a copy of `cli/Cargo.toml`, a change in each of `[profile.*]`,
  `[patch]` and `[workspace.dependencies]` changes the manifest hash
  (parametrised over the three sections), and so does removing one of them;
- in a copy of `cli/Cargo.toml`, an added comment, reordered keys inside
  `[workspace.dependencies]` and reflowed whitespace leave the manifest hash
  unchanged;
- the manifest hash is 64 lowercase hex characters;
- a pin version with a newline or a shell metacharacter makes it fail;
- `RUST_CACHE_JOBS` equals the jobs with a rust-cache step.

#### 3. The module

**File**: `tasks/shared/cache_pins.py` (new)
**Changes**:

```python
@dataclasses.dataclass(frozen=True)
class Pin:
    tool: str
    version: str


@dataclasses.dataclass(frozen=True)
class RustModuleConstant:
    name: str


@dataclasses.dataclass(frozen=True)
class MiseTool:
    name: str


@dataclasses.dataclass(frozen=True)
class UvLockPackage:
    name: str


@dataclasses.dataclass(frozen=True)
class PinLocation:
    tool: str
    source: RustModuleConstant | MiseTool | UvLockPackage


@dataclasses.dataclass(frozen=True)
class PinSources:
    mise_toml: Path
    rust_pins: Path
    uv_lock: Path

    def read(self, location: PinLocation) -> Pin: ...


HASHED_MANIFEST_SECTIONS = (
    ("profile",),
    ("patch",),
    ("workspace", "dependencies"),
)


CARGO_PUP = PinLocation("cargo-pup", RustModuleConstant("PUP_VERSION"))
CARGO_PUBLIC_API = PinLocation(
    "cargo-public-api", RustModuleConstant("PUBLIC_API_VERSION")
)
CARGO_ABOUT = PinLocation("cargo-about", RustModuleConstant("ABOUT_VERSION"))
CARGO_LLVM_COV = PinLocation("cargo-llvm-cov", MiseTool("cargo-llvm-cov"))
CARGO_ZIGBUILD = PinLocation("cargo-zigbuild", UvLockPackage("cargo-zigbuild"))
ZIGLANG = PinLocation("ziglang", UvLockPackage("ziglang"))

JOB_PINS: Mapping[str, tuple[PinLocation, ...]] = {
    "test-unit": (CARGO_LLVM_COV,),
    "check-architecture": (CARGO_PUP, CARGO_PUBLIC_API),
    "check-attribution": (CARGO_ABOUT,),
    "prerelease": (CARGO_ZIGBUILD, ZIGLANG),
    "release": (CARGO_ZIGBUILD, ZIGLANG),
}
RUST_CACHE_JOBS_WITHOUT_PINS = frozenset({...})
RUST_CACHE_JOBS = frozenset(JOB_PINS) | RUST_CACHE_JOBS_WITHOUT_PINS


def manifest_hash(manifest: Path) -> str:
    parsed = tomllib.loads(manifest.read_text())
    sections = {
        ".".join(path): table
        for path in HASHED_MANIFEST_SECTIONS
        if (table := _table_at(parsed, path)) is not None
    }
    canonical = json.dumps(sections, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def pin_fragment(job: str, sources: PinSources) -> str:
    return "".join(
        f"-{pin.tool}-{pin.version}" for pin in _pins_of(job, sources)
    )


def key_input(job: str, manifest: Path, sources: PinSources) -> str:
    return manifest_hash(manifest) + pin_fragment(job, sources)
```

`PinSources.read` has one reader per source kind (an `ast` module-level
constant, a `mise.toml` tool, a `uv.lock` package), and each read touches
only its own value, so a job's fragment never depends on another line. An
unknown job raises. `RUST_CACHE_JOBS` is the one list of cached jobs: the
guard and the workflow rules import it from here.

### Success Criteria

#### Automated Verification

- [x] Pin-fragment tests pass:
      `mise run test:unit:tasks --filter cache_pins`
- [x] Build-system checks pass: `mise run build-system:check`

#### Manual Verification

- [x] `uv run --frozen --only-group build python -m tasks.shared.cache_pins check-architecture`
      prints `key=<64 hex>-cargo-pup-0.1.8-cargo-public-api-0.52.0`, and the
      hex part is unchanged after `mise run version:bump` in a scratch
      workspace.

#### Deviations

- `CARGO_LLVM_COV` reads the `mise.toml` tool `aqua:taiki-e/cargo-llvm-cov`,
  the key the pin is declared under, not `cargo-llvm-cov`.
- `mise_task_graph.py` also exposes `task_graph()` (the memoised
  `TaskGraph`) and `tasks_reached_by(job)` (the job's `mise run` tasks and
  their closures), which the pin-fragment tests use to derive each job's
  expected pins.
- The module adds `job_pins(job, sources)`, which `pin_fragment` renders,
  `REPOSITORY_PIN_SOURCES`, and a `CachePinsError` hierarchy
  (`UnknownRustCacheJobError`, `PinNotFoundError`, `UnsafePinVersionError`);
  `main` reports one on stderr and exits 1.
- The manifest-hash tests use a synthetic workspace manifest rather than a
  copy of `cli/Cargo.toml`, so they keep a `[patch]` table to change and
  remove after Phase 3 deletes the real one.

---

## Phase 2: Key every rust-cache step on its stale-making inputs (pull request 1)

### Overview

Cases (a) to (e) of requirement 7, then the workflow changes of requirements 1
and 3 that turn them green.

### Changes Required

#### 1. Rules for cases (a) to (e)

**File**: `tests/unit/tasks/rust_cache_rules.py`
**Changes**: `rust_cache_findings(workflow, repository) -> list[Finding]`:

- **(a)** each rust-cache step's `key` input, or `shared-key` when set, is
  exactly `${{ steps.cache-pins.outputs.key }}`, and the job's `cache-pins`
  step comes before rust-cache and runs the module with `"$GITHUB_JOB"`. The
  module's own tests (Phase 1) show that output starts with the manifest
  hash and carries the job's pin fragment;
- **(b)** a variable named with a hashed prefix (`CARGO`, `CC`, `CFLAGS`,
  `CXX`, `CMAKE`, `RUST`) set in a step `env:` block, or by an
  `>> "$GITHUB_ENV"` write in a `run:` script, on a step after the job's
  rust-cache step. Workflow and job `env:` blocks are always visible to it.
  The `RUSTUP_HOME` writes before rust-cache pass;
- **(c)** a toolchain a job's tasks use is installed after rust-cache:
  stable comes from mise-action, so mise-action must precede rust-cache; if
  the closure of the job's tasks reaches `deps:install:nightly`, a step before
  rust-cache must run a task whose closure reaches it;
- **(d)** a module under `tasks/` (the shared helper included), or a
  `mise.toml` `[env]` or task `env` table, sets a fingerprint variable
  (`RUSTFLAGS`, `RUSTDOCFLAGS`, `CARGO_ENCODED_RUSTFLAGS`,
  `CARGO_BUILD_RUSTFLAGS`, `CARGO_TARGET_<triple>_RUSTFLAGS`,
  `CARGO_PROFILE_*`, `CARGO_INCREMENTAL`, `CARGO_BUILD_TARGET`). An
  assignment is a dict-literal key, a `dict(...)` keyword, an
  `os.environ[...] =` or `setdefault`, or a merge of
  `parse_build_environment(...)` (modelled as the `show-env` fixture's
  variables, per Decision 8). The setting task is the mise task whose
  `invoke` module holds the assignment; code in `tasks/shared/` is
  attributed to the shared code itself and never matches an exception.
  `NAMED_EXCEPTIONS = {("test:unit:cli", "RUSTFLAGS"): ("cargo-llvm-cov",)}`;
  an exception holds only while each of its pins is in the fragment
  `tasks.shared.cache_pins` gives every job that runs the task;
- **(e)** the rust-cache action is pinned to
  `VERIFIED_RUST_CACHE_COMMIT = "c19371144df3bb44fab255c43d04cbc2ab54d1c4"`.

The rules take the cached jobs (`test-unit`, `test-integration`,
`test-e2e`, `test-visual-regression`, `check-visualiser-server`,
`check-cli`, `check-architecture`, `check-attribution`, `prerelease`,
`release`) from `tasks.shared.cache_pins.RUST_CACHE_JOBS`, which Phase 1's
test checks against the jobs with a rust-cache step.

**File**: `tests/unit/tasks/fixtures/rust-cache/llvm-cov-show-env.txt` (new),
`tests/unit/tasks/fixtures/rust-cache/llvm-cov-show-env.version` (new)
**Changes**: the real `cargo llvm-cov show-env --manifest-path cli/Cargo.toml`
output of 0.8.7, values replaced by placeholders; the version in the
sidecar.

#### 2. The workflow test

**File**: `tests/unit/tasks/test_rust_cache_workflow.py` (new)
**Changes**:

```python
def test_the_workflow_and_tasks_break_no_rust_cache_rule(wf, repository):
    assert rust_cache_findings(wf, repository) == []


@pytest.mark.parametrize(("fixture", "rule"), RULE_FIXTURES, ids=...)
def test_each_fixture_reports_only_the_rule_it_breaks(
    wf, repository, fixture, rule
):
    broken_wf, broken_repository = fixture(copy.deepcopy(wf), repository)

    assert {f.rule for f in rust_cache_findings(
        broken_wf, broken_repository
    )} == {rule}
```

Fixtures, each breaking one rule: (a) in `prerelease`, a `key` of `${{
hashFiles('cli/Cargo.toml') }}${{ steps.cache-pins.outputs.key }}`, a `key` with
no `cache-pins` output, the `cache-pins` step moved after rust-cache, and the
module run with a literal job name instead of `"$GITHUB_JOB"`; and a
`shared-key` that is not the `cache-pins` output; (b) `CARGO_INCREMENTAL` in a
step `env:` after rust-cache in `release`, and a `RUSTFLAGS` `$GITHUB_ENV` write
after it in `check-cli`; (c) the nightly step moved after rust-cache, and
mise-action moved after rust-cache; (d) one fixture per assignment form
(dict-literal key, `dict(...)` keyword, `os.environ[...] =`, `setdefault`, and a
`parse_build_environment` merge in a task other than `test:unit:cli`), one per
variable pattern (`CARGO_PROFILE_DEV_DEBUG`,
`CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUSTFLAGS`), a `mise.toml` `[env]`
`RUSTFLAGS`, a mise task `env` table, and the cargo-llvm-cov pin removed from
`test-unit`'s fragment table; (e) another 40-hex commit in `prerelease`. A
passing fixture sets a `CARGO` variable in a job-level `env:` block and reports
nothing. Source fixtures are written into a `tmp_path` copy of the scanned files
rather than the real tree.

Also a test that `llvm-cov-show-env.version` equals the `mise.toml`
cargo-llvm-cov pin.

**File**: `tests/unit/tasks/test_workflows.py`
**Changes**: parametrise the two CPU-count tests over `test-unit` and
`test-integration` (test-first for the new step); assert
`check-architecture`'s rust-cache `workspaces` lists `cli` and `cli -> .pup`.

#### 3. The workflow

**File**: `.github/workflows/main.yml`
**Changes** in each of the ten jobs, after mise-action:

```yaml
      - name: Compute this job's cache key input
        id: cache-pins
        run: >-
          uv run --frozen --only-group build
          python -m tasks.shared.cache_pins "$GITHUB_JOB"
          >> "$GITHUB_OUTPUT"

      - name: Cache cargo build
        id: rust-cache
        uses: Swatinem/rust-cache@c19371144df3bb44fab255c43d04cbc2ab54d1c4
        with:
          key: ${{ steps.cache-pins.outputs.key }}
          workspaces: cli
```

- `check-architecture`: a "Install the nightly toolchain" step running
  `mise run deps:install:nightly` between mise-action and the pin step;
  `workspaces` gains `cli -> .pup`; the comment at `:344-349` stops saying
  the tools are rebuilt each run (rust-cache restores them from
  `${CARGO_HOME}/bin`, keyed on their pins).
- `test-unit`: a "Report the runner's CPU counts" step running
  `mise run host:cpu-counts` before "Run unit tests".
- `prerelease` and `release`: the comments that say "both workspaces" are
  corrected while their steps change.
- Comments added or kept are cut to what the YAML cannot say.
- New lines stay within the 80-column width of `.editorconfig`; the
  `cache-pins` command is a folded (`>-`) scalar, and rules (a) and (i)
  read parsed values, so wrapping never changes what they compare.

### Success Criteria

#### Automated Verification

- [x] The new workflow tests fail before the workflow change, with cases (a)
      and (c) reported, and pass after it:
      `mise run test:unit:tasks --filter "rust_cache or workflows"`
- [x] Workflow lint passes: `mise run build-system:check`
- [x] Full suite: `mise run`

#### Manual Verification

- [x] The diff to `main.yml` touches only the steps listed above.

#### Deviations

- Before the workflow change the real repository reported exactly cases (a)
  and (c): two `KEY_INPUT_NOT_FROM_CACHE_PINS` findings in each of the ten
  jobs (no `key` input, no `cache-pins` step) and one
  `TOOLCHAIN_INSTALLED_LATE` (nightly in `check-architecture`).
- Only the two test-support modules these rules read were added:
  `workflow_model.py` and `task_source_scan.py`. `task_call_graph.py`
  arrives with the guard rules that need it. `mise_task_graph.py` gains
  `tasks_in_module(module)`, the tasks whose bodies a module defines.
- `Repository` carries the repository root and the `cache_pins.JOB_PINS`
  table, so the fixture dropping the cargo-llvm-cov pin replaces the table
  rather than patching the module. A breakage takes `tmp_path` as well as
  the workflow and repository, for the source fixtures' copies.
- Two fixtures beyond the plan's list: a fingerprint variable set in a module
  that defines no task (D12), and a `parse_build_environment` merge in
  `tasks/shared/`. The mise-action fixture moves it in `check-cli`.
- `test-unit`'s rust-cache comment, which still spoke of two workspaces, is
  cut to why `workspaces` must be named.

---

## Phase 3: Remove the `include-flate-compress` patch (pull request 1)

### Overview

Requirement 6, as a lockfile update plus regenerated notices.

### Changes Required

#### 1. Manifest and patch directory

**Files**: `cli/Cargo.toml`, `cli/patches/include-flate-compress/` (deleted)
**Changes**: delete `exclude = ["patches/include-flate-compress"]` (`:54`, its
only entry) and the `[patch.crates-io]` table with its comment (`:316-321`);
delete the patch directory.

#### 2. Lockfile

**File**: `cli/Cargo.lock`
**Changes**:
`cargo update --manifest-path cli/Cargo.toml -p include-flate-compress -p include-flate -p include-flate-codegen`,
then confirm `include-flate-compress` and `include-flate` 0.3.5 or later from
the registry, and zstd 0.14.3 or later, with no second zstd version.

#### 3. Notices

**File**: `licenses/accelerator-third-party-notices.txt`
**Changes**: regenerated with `mise run notices:update`.

### Success Criteria

#### Automated Verification

- [x] `test_cargo_profiles.py` still passes (the profiles are untouched):
      `mise run test:unit:tasks --filter cargo_profiles`
- [x] `mise run deny:check` passes, with no new advisory ignore. If an
      unrelated new advisory fails it, add a scoped exception with its reason,
      as the work item's Dependencies allow.
- [x] `mise run notices:check` passes.
- [x] Full suite: `mise run`

#### Manual Verification

- [x] `rg include-flate-compress cli/Cargo.lock` shows a registry source.

#### Deviations

- The patch removal already drops the path crate from the graph, so
  `cargo update -p include-flate-compress` matches no package; the update ran
  as `-p include-flate -p include-flate-codegen`, which resolves
  `include-flate-compress` 0.3.5 from the registry.
- `include-flate-codegen` 0.3.5 requires `syn ^3.0.5`, so the lockfile also
  moves `syn` 3.0.3 to 3.0.10. zstd stays at 0.14.3, the only version.
- No Decision Log entry: the phase makes no choice beyond the plan.

---

## Phase 4: Measure, purge and merge pull request 1 (manual)

### Overview

Everything outside the repository for pull request 1. Steps marked
**[needs confirmation]** change remote state; the coordinator performs them
only after the user confirms. The Actions cache must be writable throughout
(work item Dependencies).

### Steps

1. [x] Record the pre-purge list (read-only):
   `gh cache list --ref refs/heads/main --key v0-rust --json id,key,createdAt,lastAccessedAt --limit 1000`.
   **Result**: 36 entries, all created before 12 December, recorded
   2026-12-17T16:04Z and unchanged at 2026-12-18T00:14Z.
2. [x] Record the baseline arm (read-only): list pull-request runs created from
   the merge of #292 (`gh pr view 292 --json mergedAt`, 2026-12-12T11:53:12Z;
   `gh run list --event pull_request --created '>=2026-12-12' --json databaseId,headBranch,createdAt --limit 1000`,
   dropping runs created before it),
   and for each job whose rust-cache log restored a key the step 1 list shows
   with `createdAt` before 12 December, extract run ID, stratum, restored key,
   job duration, each Rust task's `Finished in` time, each lane's test count,
   and the third-party `Compiling`/`Checking` lines per build. Reference runs
   from the research appendix go first; label macOS jobs outside a stratum
   "macOS, 5 CPUs" or "macOS, unknown CPUs"; count jobs per stratum. A scratch
   script under the session scratchpad does the extraction; it is not
   committed.
   **Result**: the arm has 400 ubuntu jobs, 35 macOS 3-CPU, 12 macOS 5-CPU
   and 89 macOS unknown-CPU jobs. It is committed as
   `meta/measurements/2026-12-18-PP-1039-baseline-arm.md`.
3. [x] **[needs confirmation]** Push the branch and raise pull request 1 with
   the `raise-pr` skill; put steps 1 and 2 in its description.
   **Result**: pull request #306 was raised, with steps 1 and 2 in its
   description.
4. [x] **[needs confirmation]** Run the purge with the user-provided token, a
   fine-grained token limited to this repository with only Actions read and
   write and a short expiry, revoked once the purge is confirmed:
   `gh cache delete <id>` for every `v0-rust` entry on `refs/heads/main` in
   the step 1 list, recording each exit status and retrying any failure.
   Then list
   `gh cache list --ref refs/heads/main --key v0-rust --limit 1000 --json id`
   and confirm its intersection with the recorded IDs is empty.
   **Result**: all 36 deletes exited 0. At 2026-12-18T15:02:55Z, no recorded
   ID remained on `main`.
5. [x] Check the first run of pull request 1 (read-only): every job's rust-cache
   log shows a key starting `v0-rust-<manifest hash>`, the hash
   `uv run --frozen --only-group build python -m tasks.shared.cache_pins <job>`
   prints for that head, the stable
   rustc in its toolchain list, and nightly in `check-architecture`; every
   `test-unit` leg logs `host:cpu-counts`. Record each job's entry size
   (`gh cache list --key v0-rust --json key,sizeInBytes`) and the
   `check-architecture` rust-cache restore and save durations, before and
   after `cli -> .pup` joins its workspaces.
   **Result**: run 50196028545 used `v0-rust-9c762c5e…` keys that match
   `cache_pins`. Every job hashed stable 1.90.0 and `check-architecture` also
   hashed nightly, and both `test-unit` legs logged CPU counts. The `.pup`
   entry is 404 MiB and restores in 6.6–8.7 s.
6. [x] **[needs confirmation]** Re-run pull request 1 (`gh run rerun <run-id>`)
   until each of `build:cli:dev` (in `test-integration`) and `test:unit:cli`
   (in `test-unit`) has at least 5 exact-hit runs per stratum; a macOS run
   counts only with a 3-CPU `host:cpu-counts` line, and an evicted entry is a
   miss.
   **Result**: attempts 3–9 gave 7/5 (ubuntu/macOS) exact-hit samples for
   `build:cli:dev` and 7/6 for `test:unit:cli`, with every macOS leg on 3
   CPUs and no evictions.
7. [x] On the first exact-hit re-run, check (read-only) that every build in the
   eight test or check jobs compiles zero third-party crates, `pup:check`
   included. For `public-api:check`, find where its rustdoc build writes:
   if third-party `Compiling`/`Documenting` lines appear, rerun its command
   locally with `-v` to find the target directory, and if it lies outside
   `cli/target`, record it in pull request 1 as a build the out-of-cache rule
   covers (it is unguarded either way).
   **Result**: none of the 74 exact-hit jobs compiled a third-party crate,
   `pup:check` included. `public-api:check`'s rustdoc target is inside
   `cli/target`.
8. [x] Apply the epic's decision rule to the two tasks against the step 2
   baseline, record the verdict and figures, and record the patch removal's
   effect (compile counts of the five include-flate and rust-embed crates per
   job, run 49756386066 against the re-runs) in the experiment ledger, or in
   pull request 1 if the ledger does not exist. A regression blocks the merge.
   **Result**: three cells are accepted and macOS `test:unit:cli` is a missed
   saving, with no regression (D15–D17). The verdict and the patch removal's
   effect are appended to the measurement record.
9. [x] **[needs confirmation]** Merge pull request 1. Rebase on PP-1033 first if
   it merged earlier (both change `prerelease`).
   **Result**: #303 merged first and GitHub rebased #306 onto `main`; #306
   merged at 2026-12-19T02:33:12Z as 81e65679.
10. After the merge (read-only): the first `main` run saves an entry per job
    whose key starts `v0-rust-<new hash>`; the first `prerelease` exact hit
    compiles zero third-party crates; the first 8 qualifying `main` runs keep
    the manifest-hash segment across their prerelease version bumps, and a
    `main` run after a version bump with no dependency change restores with
    `full match: true` the entry most recently saved on `main` (rust-cache
    hashes only the registry packages of `Cargo.lock` and normalises member
    versions, so a version-only bump leaves its full key unchanged).
    Record these in pull request 1, with the `prerelease` primary key and
    its runner variables for Phase 5's `keys.toml`.
    **Result so far**: the first `main` run, 50432304878, saved all 11
    rust-cache entries under keys starting `v0-rust-9c762c5e…d843e`, the
    hash `cache_pins` gives at 81e65679. Its `prerelease` was queued behind
    the pre-merge run's and will miss, so three checks wait for later `main`
    runs: the first `prerelease` exact hit compiling zero third-party
    crates, the `prerelease` primary key and runner variables for
    `keys.toml`, and the 8-run and version-only-bump checks (0 of 8
    qualifying runs so far).
    **Result**: the first `prerelease` exact hit, run 50531386176
    (attempt 2), restored
    `v0-rust-9c762c5e847cc646f24cb703ca91f84be7471cfcb6b8ec61fab62dcb1d8d843e-cargo-zigbuild-0.22.3-ziglang-0.16.0-prerelease-Darwin-arm64-3eccf5f7-eaddbe4b`
    with `full match: true` and compiled no third-party crate, nor did the
    `prerelease` of 50553964818 and 50556450134. Its runner variables are
    `ACCELERATOR_RUST_CACHE_KEY` =
    `9c762c5e847cc646f24cb703ca91f84be7471cfcb6b8ec61fab62dcb1d8d843e-cargo-zigbuild-0.22.3-ziglang-0.16.0`,
    `GITHUB_JOB` = `prerelease`, and `macos-latest`'s `RUNNER_OS` =
    `macOS`, `RUNNER_ARCH` = `ARM64`. Runs 50531386176 and 50553964818
    each followed a version-only bump (1.24.0-pre.127 and pre.128, which
    change only member versions in `cli/Cargo.toml` and `cli/Cargo.lock`),
    and every rust-cache step in them restored the entry 50432304878 saved
    with `full match: true`. 4 of the 8 qualifying runs exist (50432304878,
    50531386176, 50553964818, 50556450134), every primary key in them
    carrying the same manifest-hash segment; the other 4 and the
    `keys.toml` update are tracked by PP-1044.

### Success Criteria

#### Manual Verification

- [x] Pull request 1's description, or the committed record under
      `meta/measurements/` it links to, holds the pre-purge list, the
      baseline arm and per-stratum counts, recorded before the purge.
- [x] No recorded pre-purge ID remains on `refs/heads/main`.
- [x] The acceptance criteria for pull request 1 are each evidenced in its
      description. (Pull request #306's description.)

---

## Phase 5: The shared cargo helper and its guard (pull request 2)

### Overview

Requirements 4, 5 and 8 as code nobody calls yet: the helper, the guard, the
cache client, and their tests.

### Changes Required

#### 1. Guard domain tests

**File**: `tests/unit/tasks/conftest.py`
**Changes**: an autouse fixture that removes `ACCELERATOR_RUST_CACHE_HIT`,
`ACCELERATOR_RUST_CACHE_KEY`, `ACCELERATOR_RUST_CACHE_SHARED_KEY` and
`GH_TOKEN` from the environment, as `shared_fixture_roots` does for the
shared-fixture variables, and points `RUNNER_TEMP` and
`GITHUB_STEP_SUMMARY` into `tmp_path`. "Run unit tests" receives these
once Phase 7 lands, and no unit test may list or delete real cache entries
or share a listing marker with another test. Tests that need them set them
with `monkeypatch`.

**File**: `tests/unit/tasks/shared/test_cargo_cache_guard.py` (new)
**Changes**: drive `CacheGuard` with fixture cargo JSON (variants derived from
`tests/unit/tasks/fixtures/coverage/cargo-units.jsonl`, as
`test_instrumented_build.py:17-59` does), fixture `cargo metadata` resolve
graphs (dict builders, as `test_crate_dependencies.py:19-70`), a fake
`CacheEntries`, a recording `JobReport` and a recording dependency-graph
loader. One test per case: no exact hit; exact hit, no recompile;
pull-request warning; `main` failure with deletion; release-path warning with
deletion; failed deletion in a test or check job (error naming the entries)
and in a release-path job (warning); one of several deletions failing (every
deletion attempted, only the failed entry named); a not-found deletion
counting as deleted; the path-dependency rule. Deletion tests assert exactly
the entries with the job cache prefix are deleted; the no-hit and clean-hit
tests assert no annotation, no summary line, no deletion and no call to the
dependency-graph loader. Plus:

- the prefix is logged on every CI call whatever the hit state, and an empty
  or non-`true` hit value counts as no exact hit;
- the read-only listing count is logged on `main` through
  `count_on_main`, and a deletion uses `on_main` (the fake records which
  operation each path calls); through `CountMemoisedEntries`, a second
  `count_on_main` with the same marker directory reuses the count, with no
  marker directory every call counts, and `on_main` always reaches the
  wrapped entries (Decision 19);
- `JobReport`, against the `tmp_path` `GITHUB_STEP_SUMMARY`, writes the
  exact `::warning title=…::…` and `::error title=…::…` lines and appends
  the summary line;
- `resolved_dependencies()` failing with `subprocess.CalledProcessError`
  becomes `DependencyGraphUnavailableError` in the guard's loader;
- nothing at all happens when `ACCELERATOR_RUST_CACHE_HIT` is unset;
- the out-of-cache rule, with already-resolved paths inside `cli/target`,
  inside `cli/.pup`, and in a `tmp_path` outside every cached directory;
- each fault of Decision 18 (a failed listing on a clean hit, an
  unavailable dependency graph, a build with no `compiler-artifact`
  message, a missing `GH_TOKEN` on `main`, and a prefix that fails
  validation with a recompile found) writes a warning naming the fault,
  and neither fails nor deletes, in both job classes;
- `CacheState.from_environment` returns `None` with the hit variable
  unset, and raises `IncompleteCacheStateError` naming the variable for an
  empty key input, each missing runner variable and an unknown job, whose
  warning names no prefix;
- an exception that is not a `CacheGuardFaultError` propagates out of
  `inspect`;
- two `inspect` calls that both find third-party recompiles call the
  recording dependency-graph loader once;
- a captured pty stream fixture (CRLF line endings, ANSI-coloured
  `Compiling` lines and rendered warnings interleaved with compiler-artifact
  JSON) still yields its registry recompiles;
- `verdict(state, recompiled)` as a table over ref, job class and
  recompile;
- the release-path warning says that `prepare` builds a newer HEAD than the
  checkout, so a dependency bump in between can cause the recompile
  (Decision 20).

**File**: `tests/unit/tasks/shared/test_job_cache_prefix.py` (new)
**Changes**: for each fixture key in
`tests/unit/tasks/fixtures/rust-cache/keys.toml` (real primary keys copied
from pull request 1's rust-cache logs, each stored with the raw runner
environment it came from: `ACCELERATOR_RUST_CACHE_KEY`, `GITHUB_JOB`,
`RUNNER_OS` and `RUNNER_ARCH`), the prefix built through
`CacheState.from_environment` is a prefix of the key. `prerelease` uses
the post-merge key Phase 4 step 10 recorded. `release` has no new-format
key until its first run, so its pre-pull-request-1 key verifies the format
through `JobCachePrefix` directly: an empty key input renders no segment
and no doubled hyphen (`v0-rust-release-<OS>-<arch>-`). The file records
the rust-cache commit; a test asserts it equals
`VERIFIED_RUST_CACHE_COMMIT`. The `shared-key` form, built from
`ACCELERATOR_RUST_CACHE_SHARED_KEY`, is tested against the Technical Notes
format (`v0-rust-<shared-key>-<OS>-<arch>-`) only, since no step sets one
yet, and passes prefix validation.

**File**: `tests/unit/tasks/shared/test_github_actions_cache.py` (new)
**Changes**: drive `GhActionsCache` against a stub `gh` placed first on `PATH`
in `tmp_path`, which writes each argument on its own line to a log and prints
canned JSON. Assert the listing argv
(`cache list --ref refs/heads/main --key <prefix> --limit 1000 --json id,key,ref`),
one `cache delete <id>` per matching entry, a failed delete raising
`CacheDeletionError` that names the entry, a not-found delete counting as
deleted, and that an entry with the same prefix on a pull-request ref is not
deleted.

#### 2. Helper tests

**File**: `tests/unit/tasks/shared/test_cargo.py` (new)
**Changes**: with invoke's `MockContext`, assert:

- the helper adds `--message-format=json-render-diagnostics` before any `--`
  separator for `build`, `check`, `clippy`, `test`, `zigbuild` and `pup`, and
  the single argument `--cargo-message-format=json-render-diagnostics` for
  `nextest run` and `llvm-cov nextest`, shown by the exact argv of a
  `nextest run` call;
- the exact argv of `cargo +nightly pup` from `cwd` `cli`, with neither
  `--manifest-path` nor `--target-dir` rendered;
- `CargoCommand.target_directory(environment, cwd)`, parametrised over
  `builds_into` `.pup` with `cwd` `cli`, a `--target-dir` argument,
  `CARGO_TARGET_DIR=cli/target/llvm-cov-target`, a member manifest
  (`cli/visualiser/server/Cargo.toml`) resolving to `cli/target`, and the
  workspace default; and `CargoCommand` rejecting `builds_into` together
  with a `--target-dir` argument;
- it keeps `+toolchain`, `cwd`, `environment`, `pty`, `hide` and `warn`;
- the line-filtering stream, tested as its own unit (`MockContext` never
  writes to an `out_stream`): fed chunks that split lines, CRLF endings and
  JSON lines interleaved with rendered diagnostics, it writes each complete
  non-JSON line as soon as the line ends and never a JSON line;
- `run_cargo` passes that stream to `context.run` unless `hide` suppresses
  stdout, parametrised over `hide` `None`, `"out"` and `True` and over
  `pty` (asserted on the `MockContext` call arguments), and
  `result.stdout` always holds the unfiltered stream;
- a failing guarded call is handed to the guard, and then raises
  `UnexpectedExit` unless the caller passed `warn=True`;
- with an injected recording guard: a guarded call is inspected with the
  right `GuardedBuild` (command, effective environment, resolved target
  directory, captured output); nothing is inspected when no guard is
  injected and the cache variables are unset; `nextest list` and
  `public-api` are never inspected;
- with no injected guard and, through `monkeypatch`, an exact hit, a key,
  `GITHUB_JOB`, a pull-request `GITHUB_REF` and the runner variables set,
  a guarded call whose output recompiles a registry crate logs the prefix
  and writes the warning annotation through the real `CacheGuard.for_ci`
  wiring, with no `gh` call (a stub `gh` on `PATH` that records any call);
  two such calls load the dependency graph once, and with the key unset
  two calls write the incomplete-state warning once;
- a `StaleCacheEntryError` from the guard becomes `Exit` with the job-facing
  message;
- with `GH_TOKEN`, `GITHUB_TOKEN` and `MISE_GITHUB_TOKEN` set in
  `os.environ` and passed in `environment`, the environment cargo runs in
  holds none of them, for guarded
  and unguarded calls alike, while every other variable reaches it;
- `cargo_environment(base, environment)` gives the same token-free
  environment from the `base` it is passed, and the
  `cargo install` calls of `deps:install:pup`, `deps:install:public-api`
  and `deps:install:cargo-about` run in it (in
  `tests/unit/tasks/test_deps.py`);
- `UNGUARDED_CALLS` equals exactly
  `{("nextest", "list"): ..., ("public-api",): ...}` with their reasons, so
  adding to it is a reviewed test change.

#### 3. The guard

**File**: `tasks/shared/cargo_cache_guard.py` (new)
**Changes**:

```python
class JobClass(StrEnum):
    TEST_OR_CHECK = "test or check"
    RELEASE_PATH = "release path"


RELEASE_PATH_JOBS = frozenset({"prerelease", "release"})
CACHED_TARGET_DIRECTORIES = (CLI_DIR / "target", CLI_DIR / ".pup")


@dataclasses.dataclass(frozen=True)
class JobCachePrefix:
    key_input: str
    job: str
    runner_os: str
    runner_arch: str
    shared_key: str | None = None

    def __str__(self) -> str: ...


@dataclasses.dataclass(frozen=True)
class CacheState:
    exact_hit: bool
    prefix: JobCachePrefix
    on_main: bool
    job_class: JobClass

    @classmethod
    def from_environment(cls, environ: Mapping[str, str]) -> CacheState | None: ...


@dataclasses.dataclass(frozen=True)
class GuardedBuild:
    command: CargoCommand
    environment: Mapping[str, str]
    target_directory: Path
    output: str


@dataclasses.dataclass(frozen=True)
class RecompiledCrates:
    package_ids: tuple[str, ...]

    @classmethod
    def from_build(
        cls, messages: str, dependencies: Callable[[], DependencyGraph]
    ) -> RecompiledCrates: ...


class Verdict(StrEnum):
    NOTHING = "nothing"
    WARN = "warn"
    FAIL_AND_DELETE = "fail and delete"
    DELETE_AND_WARN = "delete and warn"


def verdict(state: CacheState, recompiled: RecompiledCrates) -> Verdict: ...


class CountMemoisedEntries:
    def __init__(
        self, entries: CacheEntries, marker_directory: Path | None
    ) -> None: ...


class StaleCacheEntryError(Exception): ...


class CacheGuard:
    def __init__(
        self,
        state: CacheState,
        entries: CacheEntries,
        report: JobReport,
        dependencies: Callable[[], DependencyGraph],
    ) -> None: ...

    @classmethod
    def for_ci(cls, environ: Mapping[str, str]) -> CacheGuard | None: ...

    def inspect(self, build: GuardedBuild) -> None: ...
```

**File**: `tasks/shared/cache_entries.py` (new)
**Changes**: the types the guard, the cache client and their tests share,
importing nothing from them (Decision 18).

```python
@dataclasses.dataclass(frozen=True)
class CacheEntry:
    id: int
    key: str
    ref: str


class CacheEntries(Protocol):
    def count_on_main(self, prefix: str) -> int: ...
    def on_main(self, prefix: str) -> list[CacheEntry]: ...
    def delete(self, entry: CacheEntry) -> None: ...


class CacheDeletionError(Exception): ...


class CacheGuardFaultError(Exception): ...
class IncompleteCacheStateError(CacheGuardFaultError): ...
class CacheListingError(CacheGuardFaultError): ...
class DependencyGraphUnavailableError(CacheGuardFaultError): ...
class UnreadableBuildOutputError(CacheGuardFaultError): ...
class MissingJobTokenError(CacheGuardFaultError): ...
class InvalidCachePrefixError(CacheGuardFaultError): ...
```

The guard imports `CargoCommand` from `tasks/shared/cargo_command.py`, its
cache types from `tasks/shared/cache_entries.py`, and nothing from
`tasks/shared/cargo.py`, so the dependency runs one way: the helper depends
on the guard and the command model; the guard on the command model, the
cache types, the client and the metadata loader; the client only on the
cache types. `cargo_metadata.py` gains no guard import.

`CacheState.from_environment` reads `ACCELERATOR_RUST_CACHE_HIT`,
`ACCELERATOR_RUST_CACHE_KEY`, `ACCELERATOR_RUST_CACHE_SHARED_KEY`,
`GITHUB_JOB`, `GITHUB_REF`, `RUNNER_OS` and `RUNNER_ARCH`, converting the
runner values to the spelling rust-cache writes in the key; a job outside
`tasks.shared.cache_pins.RUST_CACHE_JOBS` raises `IncompleteCacheStateError`
(Decision 18), never defaulted to a class. `RecompiledCrates.from_build`
keeps `compiler-artifact` messages with `fresh: false` whose `package_id`
starts with `registry+`, `git+` or `sparse+`. It reads each line after
stripping a trailing `\r` and leading terminal control sequences. It then
drops every crate that depends on a path crate with `fresh: false` in the
same build, found in one reverse-dependency traversal from those path
crates. The dependency graph is loaded through the injected loader only when
a third-party recompile is found. The loader is a new, module-level
memoised `resolved_dependencies()` in `tasks/shared/cargo_metadata.py`,
which uses the module's existing `--format-version 1 --locked
--manifest-path` flags, so the graph is loaded at most once per process
however many guards exist (Decision 19); the guard's loader wraps it and
translates its `subprocess.CalledProcessError` into
`DependencyGraphUnavailableError`. `CacheGuard.inspect` skips a build whose
target directory lies outside `CACHED_TARGET_DIRECTORIES`, logs the prefix,
logs the `main` listing count from `count_on_main` (Decision 19), and carries out `verdict(...)` through `CacheEntries` and a
`JobReport` that writes `::warning title=…::…` or `::error title=…::…`
annotations and appends a line to `$GITHUB_STEP_SUMMARY`. The release-path
warning carries Decision 20's explanation. A test or check
job on `main` raises `StaleCacheEntryError`, carrying the crates and the
deleted entries, after deleting. Faults follow Decision 18.
`CacheGuard.for_ci` returns `None` when `CacheState.from_environment` does,
writes the warning and returns `None` when it raises
`IncompleteCacheStateError`, and otherwise wires the real `GhActionsCache` inside
`CountMemoisedEntries` with `$RUNNER_TEMP`, `JobReport` and
`resolved_dependencies`.

#### 4. The cache client

**File**: `tasks/shared/github_actions_cache.py` (new)
**Changes**: `GhActionsCache(run=run_gh)` in the shape of
`tasks/shared/vendor/pin_guard/github_issues.py:32-62`, raising
`CacheListingError` for a failed listing and `CacheDeletionError` for a
failed deletion, with a not-found answer to `gh cache delete` counted as
deleted. It implements `CacheEntries` from `tasks/shared/cache_entries.py`
(`count_on_main` is the length of `on_main`), and keeps only entries whose
`ref` is `refs/heads/main` and whose key starts with the prefix.

#### 5. The helper

**File**: `tasks/shared/cargo_command.py` (new)
**Changes**: the command model, shared by the helper and the guard.

```python
class MessageFormat(StrEnum):
    CARGO = "--message-format=json-render-diagnostics"
    FORWARDED = "--cargo-message-format=json-render-diagnostics"


@dataclasses.dataclass(frozen=True)
class CargoCommand:
    subcommand: tuple[str, ...]
    arguments: tuple[str, ...] = ()
    toolchain: str | None = None
    builds_into: Path | None = None
    manifest: Path | None = CLI_WORKSPACE_CARGO_TOML

    def argv(self) -> tuple[str, ...]: ...

    def target_directory(
        self, environment: Mapping[str, str], cwd: Path
    ) -> Path: ...


def cargo_environment(
    base: Mapping[str, str], environment: Mapping[str, str]
) -> dict[str, str]: ...
```

`cargo_environment` is `base` overlaid with `environment`, minus
`GH_TOKEN`, `GITHUB_TOKEN` and `MISE_GITHUB_TOKEN`; callers pass
`os.environ` as `base`.
`tasks/deps.py`'s `cargo install` calls run in it, with `replace_env=True`.

**File**: `tasks/shared/cargo.py` (new)
**Changes**:

```python
MESSAGE_FORMATS: Mapping[tuple[str, ...], MessageFormat] = {...}

UNGUARDED_CALLS: Mapping[tuple[str, ...], str] = {
    ("nextest", "list"): (
        "its stdout must be the one JSON document nextest prints for the "
        "listing, so cargo's messages cannot share it"
    ),
    ("public-api",): (
        "its stdout is the rendered API compared byte for byte with the "
        "snapshot, and it passes no message format to its rustdoc build"
    ),
}


def run_cargo(
    context: Context,
    command: CargoCommand,
    *,
    environment: Mapping[str, str] | None = None,
    cwd: Path | None = None,
    pty: bool = False,
    hide: bool | str | None = None,
    warn: bool = False,
    guard: CacheGuard | None = None,
) -> Result: ...
```
`environment` is the only way to pass an environment; there is no untyped
passthrough. Cargo runs in `cargo_environment(os.environ, environment)`,
passed with
invoke's `replace_env=True` so neither token reaches cargo's child
processes (Decision 14). The guard receives
`command.target_directory(...)` already resolved (Decision 12). `argv` renders
`--manifest-path` only when `manifest` is set (`cargo pup` runs by `cwd` and
sets it to `None`), and never renders `builds_into`. Every compiling call passes
through `run_cargo`. A guarded call gets the message-format flag
`MESSAGE_FORMATS` gives its subcommand, and runs with `warn=True` internally and
a line-filtering `out_stream`, a small class of its own. That stream echoes non-JSON lines as they arrive
unless `hide` suppresses stdout, while `Result.stdout` keeps the unfiltered
stream. The call is then handed to the guard, `guard` or else
`default_guard()`, which calls `CacheGuard.for_ci(os.environ)` once per
process (Decision 19), as a `GuardedBuild`. A `StaleCacheEntryError`
becomes `Exit`, and a failed command then raises `UnexpectedExit` unless the
caller passed `warn=True`.

### Success Criteria

#### Automated Verification

- [x] Each new test fails before its code and passes after:
      `mise run test:unit:tasks --filter "cargo or cache"`
- [x] Build-system checks pass: `mise run build-system:check`
- [x] Full suite: `mise run`

#### Manual Verification

- [x] Fixture keys in `keys.toml` are copied verbatim from pull request 1's
      run logs and the post-merge `prerelease` run (read-only
      `gh run view --log`).
      **Result**: each new-format key is the primary key logged in run
      50196028545. No post-merge `prerelease` key existed yet (see
      Deviations).

#### Deviations

- Tests sit beside the module they test: the command model in
  `test_cargo_command.py`, `CacheState` and `JobCachePrefix` in
  `test_job_cache_prefix.py`, and the dependency graph in
  `test_cargo_metadata.py`. The stub `gh` is `tests/unit/tasks/stub_gh.py`
  with a `stub_gh` fixture in `conftest.py`; it logs each call as one JSON
  array per line.
- The autouse fixture places `RUNNER_TEMP` and `GITHUB_STEP_SUMMARY` under
  `tmp_path_factory`, not `tmp_path`, because tests list their own
  `tmp_path`. It also clears the memoised graph and default guard.
- `keys.toml` has no `prerelease` key in the new format: the first `main`
  run after the merge (50432304878) had not reached `prerelease`. `release`
  has never run, so it has no key at all. Both are checked with an empty key
  input through `JobCachePrefix`, against `prerelease`'s pre-change key
  `v0-rust-prerelease-Darwin-arm64-3eccf5f7-0a1b5451` from the pre-purge
  list. Logs do not print `RUNNER_OS` or `RUNNER_ARCH`, so the fixture uses
  the values GitHub documents (`Linux` or `macOS`, `X64` or `ARM64`).
- `GuardedBuild` gains `succeeded` (D32), and the guard reads a missing
  token through `EntriesWithoutJobToken` (D33).
- `JobReport` is concrete: it prints annotations and log lines to stdout
  and appends to the summary path it is given, so tests read `capsys`
  rather than a recording report.
- `CacheEntry.is_on_main_under(prefix)` is shared: the client filters its
  listing with it, and the guard filters again before deleting.
- `cargo_metadata.py` gains `DependencyGraph`; `workspace_packages` and
  `resolved_dependencies` share one `cargo metadata` runner.
- `cargo_message(line)` lives in `cargo_command.py` and reads the text drawn
  last on a line (D34), found in a real pty capture of a registry build. The
  capture, with paths replaced, is
  `tests/unit/tasks/fixtures/rust-cache/pty-build.txt`; the interleaved
  rendered warnings are added by the test.
- `run_cargo` refuses a subcommand that is neither guarded nor in
  `UNGUARDED_CALLS` (D36).
- A not-found deletion is tested on the client only; the guard sees it as
  a successful deletion.
- `tasks/deps.py`'s three `cargo install` calls already run in
  `cargo_environment(...)` here, as this phase's helper section says, so
  Phase 6's table row for them is done.

---

## Phase 6: Move every compiling cargo call onto the helper (pull request 2)

### Overview

Case (f), then the migration that turns it green. The guard stays idle: no
workflow step sets `ACCELERATOR_RUST_CACHE_HIT` yet.

### Changes Required

#### 1. Case (f)

**File**: `tests/unit/tasks/rust_cache_rules.py`,
`tests/unit/tasks/test_rust_cache_workflow.py`
**Changes**: the `CARGO_CALL_OUTSIDE_HELPER` rule per Decision 11, with the
`tasks/measure.py` exclusion checked against the task graph (no rust-cache
job's closure reaches a task whose `invoke` module is, or imports, it). Its
fixture adds a module running `cargo check` through `context.run`; a second
fixture makes a rust-cache job's closure reach `tasks/measure.py` and expects
the exclusion check to fail. The rule fails on the current tree, listing each
call below.

#### 2. Call sites

| Call | Location | Change |
|---|---|---|
| `build:server:dev`, `build:server:release` | `tasks/build.py:300-303, 323` | `run_cargo` |
| `build:cli:dev` | `tasks/build.py:313`, `tasks/shared/dev_builds.py:70-104` | builders return `CargoCommand`; `cargo_build_command` goes |
| fixture-size build | `tasks/build.py:394-399` | `run_cargo`, `pty=True` kept |
| zigbuild ×2 | `tasks/build.py:374-378, 427-431` | `run_cargo`, `pty=True` kept |
| clippy ×4 | `tasks/lint/cli.py`, `tasks/lint/server.py` | `run_cargo` |
| visualiser `cargo test` | `tasks/test/unit.py:41-50`, `tasks/test/integration.py:49-58` | `run_libtest_lane` takes `CargoCommand`s and runs them through `run_cargo` |
| settled build, unit listing | `tasks/test/cli.py:63, 331-343, 501-515` | `run_cargo`; `--message-format=json` replaced by the helper's flag |
| nextest run, llvm-cov nextest, nextest list | `tasks/test/cli.py:141-241` | `run_cargo` |
| tracker-contract, arxiv-queue-stress | `tasks/test/integration.py:160-167, 237-242` | `run_cargo` (via `run_nextest_lane`) |
| `cargo pup` | `tasks/pup.py:18-22` | `run_cargo` with `builds_into=CLI_DIR / ".pup"`, `manifest=None`, `cwd` kept |
| `cargo public-api` | `tasks/public_api.py:116-129` | `run_cargo` (unguarded) |
| `cargo install` ×3 (not compiling calls) | `tasks/deps.py:115-120, 144-149, 176-181` | run in `cargo_environment(...)` with `replace_env=True` |

**File**: `tests/support/artefacts.py`
**Changes**: `[*command.argv(), "--quiet"]` from the `CargoCommand` builders.

**Tests that pin command strings** move with the calls, behaviour unchanged:
`tests/unit/tasks/test_dev_builds.py:73-218`, `test_artefacts.py:49`,
`test_lint.py:189`, `test_cargo_and_node_lanes.py:156,167`,
`test_rust.py:278,844`, `shared_fixture_doubles.py:113,166`.

#### 3. Documentation

**File**: `tasks/README.md`
**Changes**: a short section, "Compiling cargo calls", saying every compiling
cargo call in a task goes through `tasks/shared/cargo.py`, how to add an
unguarded call, that the workflow test enforces it, and how to stop the
guard if it keeps failing `main`: remove the "Hand the cache state to the
cargo guard" step from the affected job, which leaves the guard idle, then
diagnose the dirty crate with `cargo build -v` (`Dirty` lines). It also
says that a new route from a task to `run_cargo` must be a same-module
call, an imported name, a module attribute or a function passed as a
value, since the workflow test follows only those (Decision 10).

**File**: `tasks/CLAUDE.md`
**Changes**: one line pointing to that section: every compiling cargo call
goes through `tasks/shared/cargo.py`.

### Success Criteria

#### Automated Verification

- [x] Case (f) fails before the migration and passes after:
      `mise run test:unit:tasks --filter rust_cache`
      **Result**: before the migration it listed 22 calls: `tasks/build.py`
      5, `tasks/shared/dev_builds.py` 2, `tasks/lint/{cli,server}.py` 3,
      `tasks/pup.py` 1, `tasks/public_api.py` 1, `tasks/test/unit.py` 2,
      `tasks/test/integration.py` 4 and `tasks/test/cli.py` 4.
- [x] The cargo lanes still behave: `mise run test:unit:cli`,
      `mise run test:unit:visualiser`, `mise run lint:cli:check`,
      `mise run pup:check`, `mise run public-api:check`
      **Result**: all pass, with no cargo message in their output; a
      filtered `test:unit:cli` and `test:unit:visualiser` still select,
      and a visualiser filter selecting nothing still names the lane.
- [x] Full suite: `mise run`

#### Manual Verification

- [x] `mise run build:cli:dev` output shows rendered diagnostics and
      `Compiling` lines but no JSON.
      **Result**: with an unused variable added to `cli/verify` and then
      removed, the build printed `Compiling accelerator-verify` and the
      rendered `unused variable` error, and no JSON line.

#### Deviations

- `test:integration:visualiser-os-watcher`'s `cargo test`, missing from
  the table, moved onto the helper too; its `--` arguments stay after the
  message format.
- `run_cargo` gains `inherited`, the environment cargo starts from, so
  `test:unit:cli` keeps withholding handover variables a shell exports
  (D39).
- The import graph of Decision 17 is `ImportGraph` in
  `tests/unit/tasks/task_call_graph.py`; the call graph joins it in
  Phase 7.
- `dev_builds` returns `CargoCommand`s from `dev_build_command` and
  `package_build_command`. `tests/support/artefacts.py` renders their argv
  without the message format, which changes no fingerprint, and
  `test_artefacts.py` compares it with the task's argv less that flag.
- The task tests read cargo calls through a shared `RecordingContext`
  (`tests/unit/tasks/recording_context.py`), moved out of `test_cargo.py`.
  `shared_fixture_doubles.py` needed no change: its prefix matching still
  holds.
- `--manifest-path` now comes straight after the subcommand, before each
  command's own arguments; `test:unit:cli`'s workspace selection is the
  tuple `ALL_BUT_THE_VISUALISER`, which `tracker-contract` shares.
- The `cargo install` row was done in Phase 5.
- The README section names the hand-over step and the call-graph routes,
  both of which land in Phase 7.

---

## Phase 7: Turn the guard on (pull request 2)

### Overview

Cases (g) to (j), then the workflow changes that hand the guard its inputs
and token.

### Changes Required

#### 1. Rules and fixtures

**File**: `tests/unit/tasks/rust_cache_rules.py`,
`tests/unit/tasks/test_rust_cache_workflow.py`
**Changes**:

- **(g)** each rust-cache job has, after rust-cache and before the first step
  that runs the guard (Decision 10), a step writing
  `ACCELERATOR_RUST_CACHE_HIT` from `${{ steps.rust-cache.outputs.cache-hit }}`
  and `ACCELERATOR_RUST_CACHE_KEY` from exactly the rust-cache `key` input,
  or `ACCELERATOR_RUST_CACHE_SHARED_KEY` from exactly its `shared-key` input
  when the step sets one, to `$GITHUB_ENV` (Decision 9);
- a test checks that `RELEASE_PATH_JOBS` equals the rust-cache jobs whose
  task closure reaches `prerelease:prepare` or `release:prepare`, and that
  `CACHED_TARGET_DIRECTORIES` matches the rust-cache `workspaces` targets;
- **(h)** each of the ten jobs has `actions: write`;
- beside (h), `CHECKOUT_PERSISTS_WRITE_TOKEN`: a job granted
  `actions: write` whose `actions/checkout` step does not set
  `persist-credentials: false`;
- **(i)** each step that runs the guard (Decision 10) has `GH_TOKEN` whose
  parsed value, with whitespace runs collapsed, is exactly
  `${{ github.ref == 'refs/heads/main' && secrets.GITHUB_TOKEN || '' }}`, so
  the token is present on `main` runs only (Decision 14);
- beside (i), `MISE_TOKEN_NOT_MAIN_ONLY`: a `jdx/mise-action` step whose
  `github_token` input is absent, or whose parsed value, with whitespace
  runs collapsed, is anything other than
  `${{ github.ref == 'refs/heads/main' && secrets.GITHUB_TOKEN || '' }}`
  (Decision 14).
  *Superseded for mise-action by PP-1066*
  (`meta/plans/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`):
  every mise-action step now passes `${{ secrets.GITHUB_TOKEN }}` on every
  ref, a withdrawal step clears its exported copy off `main`, and
  `MISE_TOKEN_NOT_MAIN_ONLY` is gone.
- **(j)** no step whose effective environment (workflow, job and step
  `env:` blocks) holds `ACCELERATOR_RELEASE_SECRET_KEY` also holds
  `GH_TOKEN`, or can receive `MISE_GITHUB_TOKEN`. A step can receive it when
  it follows a mise-action step whose `github_token` input is absent or not
  the empty string, unless its own `env:` sets `MISE_GITHUB_TOKEN` to `""`.
  This case goes beyond requirement 7's list (user decisions after plan
  review 1, passes 1 and 3).

**File**: `tests/unit/tasks/task_call_graph.py`,
`tests/unit/tasks/test_task_call_graph.py`
**Changes**: `reaches_run_cargo(task)`, the call graph of Decision 10. Tests:
`prerelease:prepare` and `release:prepare` reach it through
`build.server_cross_compile`; `prerelease:sign`, `release:sign` and both
finalise tasks do not; and, over `tmp_path` modules, a reach through a
same-module call, an imported name, a module attribute and a function
passed as a value, and no reach through an import alone.

Fixtures: the hand-over step removed from `test-e2e`; a hand-over whose key
differs from the rust-cache key in `release`; the hand-over moved after
"Run unit tests" in `test-unit`; a `shared-key` step whose hand-over writes
`ACCELERATOR_RUST_CACHE_KEY` instead of the shared-key variable; `actions: write` dropped from
`check-attribution`; `persist-credentials: false` dropped from
`check-cli`'s checkout, expecting only `CHECKOUT_PERSISTS_WRITE_TOKEN`; for
(i), `GH_TOKEN` dropped from "Run unit tests",
dropped from a step that reaches the helper only through a mise `depends`
edge, and set to plain `${{ secrets.GITHUB_TOKEN }}` on "Run unit tests";
for `MISE_TOKEN_NOT_MAIN_ONLY`, `github_token` dropped from `check-cli`'s
mise-action step, and set to plain `${{ secrets.GITHUB_TOKEN }}` on
`test-e2e`'s (*Superseded for mise-action by PP-1066*, which removed both
fixtures with the rule);
for (j), `GH_TOKEN` added to "Sign prerelease", and
`MISE_GITHUB_TOKEN: ""` dropped from "Sign stable release". Fixtures (a) from Phase 2
change the hand-over together with the input they break, so each still
breaks only case (a): the `key` fixtures change the hand-over value, and
the `shared-key` fixture also rewrites the hand-over to write
`ACCELERATOR_RUST_CACHE_SHARED_KEY` with that fixture's `shared-key`
value.

#### 2. The workflow

**File**: `.github/workflows/main.yml`
**Changes**:

```yaml
      - name: Hand the cache state to the cargo guard
        env:
          CACHE_HIT: ${{ steps.rust-cache.outputs.cache-hit }}
          CACHE_KEY: ${{ steps.cache-pins.outputs.key }}
        run: |
          echo "ACCELERATOR_RUST_CACHE_HIT=$CACHE_HIT" >> "$GITHUB_ENV"
          echo "ACCELERATOR_RUST_CACHE_KEY=$CACHE_KEY" >> "$GITHUB_ENV"
```

The values pass through `env:` rather than being interpolated into the
script; case (g) reads them there. In all ten jobs, `permissions` per
Decision 14 in block style, and a block-style `env:` with
`GH_TOKEN: ${{ github.ref == 'refs/heads/main' && secrets.GITHUB_TOKEN || '' }}`
on every step that runs the guard. The prepare steps change their existing
`GH_TOKEN` to that spelling, which gives them the same token, since their
jobs run only on pushes to `main`. The sign steps get no `GH_TOKEN` and
set `MISE_GITHUB_TOKEN: ""` in a block-style `env:`, and the finalise steps
keep theirs unchanged. Every mise-action step gains
`github_token: ${{ github.ref == 'refs/heads/main' && secrets.GITHUB_TOKEN || '' }}`
(Decision 14).
*Superseded for mise-action by PP-1066*
(`meta/plans/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`):
every mise-action step now passes `${{ secrets.GITHUB_TOKEN }}` on every
ref, a withdrawal step clears its exported copy off `main`, and
`MISE_TOKEN_NOT_MAIN_ONLY` is gone.

Before relying on the sign steps' blank value, the implementer confirms on
a CI run of pull request 2 that a step's `env:` value overrides a value
exported through `$GITHUB_ENV`: a temporary step writes
`ACCELERATOR_ENV_PRECEDENCE_PROBE=exported` to `$GITHUB_ENV`, and a later
step that sets it to `""` in its `env:` prints whether it is empty. The
probe steps are removed before merge. If the exported value wins, the
implementer stops and reports to the coordinator rather than relying on
the blank. The checkouts of the eight test and
check jobs gain `with: persist-credentials: false`. Before this change, the
implementer confirms that no step in those jobs needs authenticated git (no
`git push`, `fetch` or `pull`, and no `gh` call, in their tasks' closures);
the coordinator's search found none. The `GH_TOKEN` value is wrapped as a
plain multi-line scalar where it would pass 80 columns; rule (i) compares
its parsed value.

### Success Criteria

#### Automated Verification

*Superseded for mise-action by PP-1066*
(`meta/plans/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`):
every mise-action step now passes `${{ secrets.GITHUB_TOKEN }}` on every
ref, a withdrawal step clears its exported copy off `main`, and
`MISE_TOKEN_NOT_MAIN_ONLY` is gone. The results below are this plan's
record.

- [x] Cases (g) to (i) and `MISE_TOKEN_NOT_MAIN_ONLY` fail before the
      workflow change and pass after;
      case (j) and `CHECKOUT_PERSISTS_WRITE_TOKEN`, which fires only once a
      job is granted `actions: write`, pass on both, and their fixtures fail
      until the rules exist:
      `mise run test:unit:tasks --filter "rust_cache or workflows"`
      **Result**: before each workflow change, (g) found 10 jobs without a
      hand-over, (h) 10 jobs without `actions: write`, (i) 11 steps
      running the guard without the main-only token (the three prepare
      steps carried `secrets.GITHUB_TOKEN`), `MISE_TOKEN_NOT_MAIN_ONLY` 18
      mise-action steps, and (j) the 3 sign steps (see Deviations).
      `CHECKOUT_PERSISTS_WRITE_TOKEN` found nothing on the real workflow
      before or after. All 134 selected tests pass after.
- [x] `mise run check`
- [x] Full suite: `mise run`

#### Manual Verification

- [x] On a pull request 2 run, a step's `env:` value is shown to override
      a value exported through `$GITHUB_ENV`, and the probe steps are gone
      from the merged head.
      **Result**: shown on `main` instead: in runs 50531386176, 50553964818
      and 50556450134 the "Sign prerelease" step's `env:` lists
      `MISE_GITHUB_TOKEN:` blank, where every other step lists the `***`
      mise-action exported through `$GITHUB_ENV`; the pre-change
      `prerelease` of 50432304878 listed `***` there. The runner prints the
      environment it gives the step, so the step's blank wins. The release
      job's two sign steps are tracked by PP-1044.
- [x] Every job on pull request 2's first run passes, its log shows the
      guard's prefix line, and that prefix is a prefix of the key in the
      job's rust-cache log. `GH_TOKEN` is empty in every step there,
      mise-action exports no `MISE_GITHUB_TOKEN`, and the guard makes no
      `gh` call. (Phase 8 step 3: pull request #309 run 50466776732.)
      *Superseded for mise-action by PP-1066*: pull-request runs'
      mise-action now exports the job token, withdrawn by the next step.

The env-precedence check waits for a CI run (Phase 8's open follow-ups);
its probe steps have not been added, since no CI run is made here.

#### Deviations

*Superseded for mise-action by PP-1066*
(`meta/plans/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`):
every mise-action step now passes `${{ secrets.GITHUB_TOKEN }}` on every
ref, a withdrawal step clears its exported copy off `main`, and
`MISE_TOKEN_NOT_MAIN_ONLY` is gone. The deviations below are this plan's
record.

- Each rule landed in its own commit with the workflow change that turns
  it green: (g) with the hand-over steps, (h) and
  `CHECKOUT_PERSISTS_WRITE_TOKEN` with the permissions and checkouts, (i)
  and `MISE_TOKEN_NOT_MAIN_ONLY` with the tokens, and (j) with the sign
  steps' blank `MISE_GITHUB_TOKEN`. Each was red against the real
  workflow before its change.
- Case (j) does not pass before the workflow change: whether
  mise-action's `github_token` is absent, as before this phase, or the
  main-only expression, every sign step can receive `MISE_GITHUB_TOKEN`.
  It found the 3 sign steps until each set `MISE_GITHUB_TOKEN: ""`.
- The main-only expression is folded as a `>-` block scalar rather than a
  plain multi-line scalar (D46).
- `reaches_run_cargo` sits on `CallGraph` in
  `tests/unit/tasks/task_call_graph.py`, starting from `invoke_body`, which
  `mise_task_graph.py` gains; `invoke_module` now reads the body's module.
  `workflow_model.py` gains `github_env_writes`, which reads a written
  `$VAR` through the step's `env:`.
- Steps that run the guard: `Run unit tests`, `Run integration tests`,
  `Run E2E tests` and `Run visual regression tests` (through
  `build:server:dev`), `Run cli checks`, `Run visualiser server checks`,
  `Run architecture check` and `Pin each named crate's public API`
  (whose `public-api` call reaches `run_cargo` though it is unguarded), and
  the three prepare steps. `check-attribution` has none: `notices:check`
  reaches no `run_cargo`, so it has the hand-over and `actions: write` but
  no step with `GH_TOKEN`.
- No task in the eight test and check jobs' closures reaches `tasks.git`,
  `tasks.github` or the vendored `github_issues` client through the call
  graph, and no `mise.toml` run line there fetches, pulls or pushes, so
  `persist-credentials: false` takes nothing those jobs use.
- Rule (j) also counts a non-empty `MISE_GITHUB_TOKEN` set in the
  workflow, job or step `env:`; only the step's own blank stops an
  exported one.
- D1's anchor followed `invoke_body`'s extraction.
- After the probe (Phase 8 step 5) showed no warning became an
  annotation, the guard writes each workflow command to
  `$RUNNER_TEMP/cargo-cache-guard-annotations` instead of stdout, and each
  job running the guard ends with an `if: always()` step, `Raise the cargo
  guard's annotations`, that prints it (D48). Rule
  `GUARD_ANNOTATIONS_NOT_RAISED` fails a job that runs the guard and does
  not end with that step; it found all 9 such jobs before the workflow
  change. A stale-cache finding names at most twenty crates as
  `name@version`; the job log keeps every package id (D49).
- **Follow-up, fixed since**: `tasks/github.py`'s `_emit_forensic_alert`
  printed `::error …` from a task run under `mise run`, so its release
  annotations were lost to the same `[<task>] ` prefix. Fixed by "Share the
  guard's annotation file so any task can raise annotations under mise"
  (the file is now `$RUNNER_TEMP/workflow-annotations`, written by
  `tasks/shared/workflow_annotations.py`, and the step is `Raise the job's
  annotations`), "Raise the release's forensic alert through the job's
  annotations file so it survives mise" and "Require every job whose tasks
  annotate to raise the annotations, not just guarded jobs" (the rule is
  now `ANNOTATIONS_NOT_RAISED`).

---

## Phase 8: Prove the guard and merge pull request 2 (manual)

### Overview

The temporary probe and the first `main` run. Pull request 2 does not merge
while the Actions cache is read-only.

### Steps

1. [x] **[needs confirmation]** Push and raise pull request 2.
   **Result**: pull request #309.
2. [x] Record the expected warning jobs in pull request 2's description, worked
   out from the helper's guarded calls with no skip rule covering them:
   `test-unit` and `test-integration` (both OS legs), `test-e2e` (both legs),
   `test-visual-regression`, `check-visualiser-server`, `check-cli` and
   `check-architecture` (`pup:check`). `check-attribution` makes no guarded
   call and is not expected to warn. On a pull request the guard warns
   without the job token, which those runs never carry. (*Superseded for
   mise-action by PP-1066*: pull-request runs now carry the job token in
   mise-action, but still carry no guard token.) Re-derive this list
   from the code at the time; this list is the plan's expectation, not the
   record.
   **Result**: #309's description records these 10 jobs.
3. [x] Before the probe, confirm (read-only) that pull request 2's latest
   non-probe run saved an entry for every job, or re-run it
   (**[needs confirmation]**) until each job's rust-cache log shows
   `full match: true`. The probe's evidence must come from an exact hit on
   an entry built without the probe.
   **Result**: every job restored, with `full match: true`, an entry
   `main` run 50432304878 built without the probe.
4. [x] **[needs confirmation]** Push a temporary commit that sets
   `RUSTFLAGS="--cfg cargo_cache_guard_probe"` in the environment `run_cargo`
   passes to every guarded call. The workflow test fails on it by case (d),
   as expected. So that this failure cannot stop `test:unit:cli` in the same
   job before its guarded build finishes, the same commit runs "Run unit
   tests" with mise's continue-on-error option. RUSTFLAGS is invisible to the
   key, so the probe run restores the clean entry as an exact hit. Never
   re-run a probe run whose rust-cache step missed: it saves probe-built
   entries, and a re-run of it would show no warnings.
5. [x] Check (read-only), on the probe run or an exact-hit re-run of it, that
   each job's rust-cache log shows `full match: true`, that each expected
   warning job's guarded build ran to completion, and that the jobs writing
   the guard's warning annotation and job-summary line are exactly the
   expected warning jobs. Check also that nothing was deleted. Record the run
   ID and the warning jobs in pull request 2.
   **Result**: probe run 50470744705 logged the stale-cache warning in
   exactly the 10 expected jobs, none in `check-attribution`, all 11
   restores `full match: true`, nothing deleted; but no warning became an
   annotation (D48).
6. [x] Re-probe after the annotations change (D48): the guard's annotations
   appear, as GitHub annotations on the run, in exactly the expected
   warning jobs, each from its job's `Raise the cargo guard's annotations`
   step, and naming crates as `name@version` (D49). Record the run ID in
   pull request 2.
   **Result**: re-probe run 50500660089 raised "Stale cargo cache entry"
   annotations in exactly the 10 expected jobs, none in
   `check-attribution`; all 11 restores `full match: true`; nothing
   deleted or saved.
7. [x] **[needs confirmation]** Remove the probe commit and force-push.
8. [x] Confirm (read-only) that the CI run for the new head of pull request 2
   is green, that `rg cargo_cache_guard_probe tasks/ .github/` finds nothing,
   and that `.github/workflows/main.yml` at the new head equals its
   pre-probe version, so the continue-on-error change is gone too; then,
   **[needs confirmation]**, merge pull request 2.
   **Result**: probe-free run 50527808811 on head c0323a17 was green with
   no stale-cache annotation; #309 merged at 2026-12-19T19:43:21Z as
   7bd7a1b6, where `rg cargo_cache_guard_probe tasks/ .github/` finds
   nothing.
9. [x] On the first `main` run after the merge (read-only): in each job, the
   logged prefix is a prefix of the key in its rust-cache log, and the guard
   logs its read-only listing count with the job token. Record in pull
   request 2.
   **Result**: in run 50531386176 all 10 guarded jobs logged a prefix of
   their restored key and `1 entries on refs/heads/main`, with no
   stale-cache annotation and nothing deleted. macOS `test-integration`
   failed on the design-automation Playwright flake, so only its
   `build:cli:dev` and `build:server:dev` calls logged. Recorded here, since
   #309 had merged.

### Success Criteria

#### Manual Verification

- [x] The warning jobs on the probe run equal the recorded expected
      warning jobs. (Run 50470744705.)
- [x] On the re-probe, the jobs carrying the guard's annotations equal
      the recorded expected warning jobs. (Run 50500660089.)
- [x] The merged head carries no probe. (7bd7a1b6; run 50527808811 green.)
- [x] The first `main` run's prefixes and listing counts are recorded.
      (Run 50531386176, step 9.)
- [ ] The follow-up checks (first `release` run, first tool-pin bump) are
      noted on the work item when they happen. (Tracked by PP-1044.)

#### Open follow-ups

Verified on later `main` runs:

- [x] The first `prerelease` exact hit compiling zero third-party crates,
      and its primary key and runner variables (Phase 4 step 10). (Run
      50531386176 attempt 2; also 50553964818 and 50556450134.)
- [x] The version-only-bump `full match` check (Phase 4 step 10). (Runs
      50531386176 and 50553964818.)
- [x] A CI run showing a sign step's blank `MISE_GITHUB_TOKEN` in its
      `env:` overriding the value exported through `$GITHUB_ENV` (Phase 7).
      (`prerelease` of runs 50531386176, 50553964818 and 50556450134.)
- [x] `tasks/github.py`'s `::error` lines under `mise run` (Phase 7
      Deviations). (Fixed by #312; seeing one raised needs a forensic
      alert.)

Tracked by work item PP-1044, since they wait for later events:

- The 8-run manifest-hash check: 4 of 8 qualifying runs so far.
- The first `release` run, including its two sign steps' blank
  `MISE_GITHUB_TOKEN`.
- The first real tool-pin bump.
- Replacing the pre-change `prerelease` key in `keys.toml` with run
  50531386176's.

---

## Testing Strategy

### Unit Tests

- Key input: derived expectations, empty fragments, unrelated-line
  stability, pin-change sensitivity, and a manifest hash that ignores the
  workspace version but follows each of its three sections.
- Workflow and task rules: the real repository passes; each fixture reports
  exactly its rule, for all twelve rules, with `prerelease` and `release`
  covered by fixtures for (a) to (e).
- Guard: every case of requirement 8, the faults of Decision 18, the pty
  stream, the prefix built from real runner environments against real keys,
  the stub `gh` client, and the unguarded-call list.
- Helper: the hand-over from `run_cargo` to an injected guard and to the
  real `CacheGuard.for_ci` wiring, the line-filtering stream on its own and
  its use over `hide` and `pty`, a failing guarded call, target-directory resolution,
  and the job token kept out of the environment of cargo and of
  `cargo install`.
- No unit test sees the CI cache variables or `GH_TOKEN` (the autouse
  fixture in `tests/unit/tasks/conftest.py`).

### Integration Tests

- The existing cargo lanes (`test:unit:cli`, `test:unit:visualiser`,
  `test:integration:visualiser`, `pup:check`, `public-api:check`,
  `build:cli:fixture-size`) run through the helper unchanged in behaviour.

### Manual Testing Steps

1. Pull request 1's first run and exact-hit re-runs (Phase 4).
2. The probe re-run on pull request 2 (Phase 8).
3. The first `main` runs after each merge.

## Performance Considerations

- The guard adds one `gh cache list` per job on `main` (Decision 19), and
  one `cargo metadata` per process only when a third-party recompile is
  found.
- The pin step adds a `uv run --only-group build` before rust-cache; it
  syncs only the group mise's `postinstall` already synced, so it is a
  no-op install.
- The guarded echo streams line by line, so long builds and test lanes keep
  their live progress.
- An edit to `[workspace.dependencies]`, `[profile.*]` or `[patch]` gives a
  new manifest hash, so every job starts cold once, with no fallback, on
  that pull request's first run and on the first `main` run after it
  merges. Runs straddling such an edit are left out when baselines are
  compared.
- Caching `cli/.pup` grows the `check-architecture` entry by one nightly
  `cargo check` tree, which the epic's cache plan absorbs.

## Migration Notes

- After pull request 1 merges, entries with pre-fix keys are never restored
  and expire after 7 days without use.
- PP-1033 also edits `prerelease`; whichever merges second rebases.
- Items adding compiling cargo calls before pull request 2 merges are moved
  onto the helper by pull request 2; open ones move their own calls on rebase.

## References

- Work item: `meta/work/PP-1039-make-the-cargo-cache-self-correcting.md`
- Codebase research:
  `meta/research/codebase/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
- Review: `meta/reviews/work/PP-1039-make-the-cargo-cache-self-correcting-review-1.md`
- Pipeline research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- Workflow test style: `tests/unit/tasks/test_workflows.py:410-467`
- gh client pattern: `tasks/shared/vendor/pin_guard/github_issues.py:32-62`
- Cargo JSON parsing: `tasks/shared/instrumented_build.py:22-66, 142-149`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Resolve a mise task's module through its invoke run line

- **Decided in**: plan
- **Status**: active
- **Alternatives**: map invoke names to file names under `tasks/`
- **Why**: invoke names do not map to file names (`prerelease.prepare` lives
  in `tasks/release.py`), so only the collection knows the body's module.
- **Cost**: the tests import the whole `tasks` collection.
- **Enforced at**: `tests/unit/tasks/mise_task_graph.py` —
  `return tasks.ns[invocation["name"]].body`
- **Pinned by**:
  `tests/unit/tasks/test_mise_task_graph.py::test_a_prerelease_task_resolves_to_the_release_module`

### D2: Hash only the fingerprint-bearing tables of the workspace manifest

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - hash the whole `cli/Cargo.toml` file
  - hash the sections' raw text
- **Why**: every prerelease bumps `[workspace.package].version`, so a
  whole-file hash would key a cold cache on every `main` push; hashing the
  parsed tables as sorted JSON ignores comments and layout, which change no
  fingerprint.
- **Cost**: an edit outside `[profile.*]`, `[patch]` and
  `[workspace.dependencies]` that does change a fingerprint is not keyed.
- **Enforced at**: `tasks/shared/cache_pins.py` —
  `canonical = json.dumps(sections, sort_keys=True, separators=(",", ":"))`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cache_pins.py::test_a_version_bump_leaves_the_manifest_hash_unchanged`

### D3: Read each pin from its source as text, one value at a time

- **Decided in**: plan
- **Status**: active
- **Alternatives**: import `tasks.shared.rust` and hash whole source files
- **Why**: a job's fragment must change only when one of its own pins does,
  so each reader touches only its own value, and reading `rust.py` with
  `ast` lets the tests change an unrelated line in a copy.
- **Cost**: a pin moved out of a module-level string assignment, the
  `[tools]` table or the `uv.lock` package list is reported as not found
  rather than followed.
- **Enforced at**: `tasks/shared/cache_pins.py` —
  `def read(self, location: PinLocation) -> Pin:`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cache_pins.py::test_an_unrelated_change_leaves_every_fragment_unchanged`

### D4: Key the release-path jobs on the zigbuild and ziglang pins

- **Decided in**: plan
- **Status**: active
- **Alternatives**: leave the release-path fragment empty
- **Why**: zigbuild points `CC` and the linker at wrappers in a versioned
  directory, and C-compiling build scripts fingerprint them, so a bump would
  rebuild them on every exact hit.
- **Cost**: a zigbuild or ziglang bump starts `prerelease` and `release`
  cold once.
- **Enforced at**: `tasks/shared/cache_pins.py` —
  `"prerelease": (CARGO_ZIGBUILD, ZIGLANG),`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cache_pins.py::test_a_job_is_keyed_on_exactly_the_pins_its_tasks_need`

### D5: Refuse a pin version a cache key cannot carry safely

- **Decided in**: plan
- **Status**: active
- **Alternatives**: escape or strip unexpected characters
- **Why**: the key is appended to `$GITHUB_OUTPUT`, so a newline in a pin
  could inject an output line.
- **Cost**: a pin with a character outside `[A-Za-z0-9.+_-]` fails the job's
  key step until renamed.
- **Enforced at**: `tasks/shared/cache_pins.py` —
  `_SAFE_VERSION = re.compile(r"[A-Za-z0-9.+_-]+")`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cache_pins.py::test_an_unsafe_pin_version_is_refused`

### D6: Print the whole key input from a module the workflow runs

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a mise task
  - a key expression written in the workflow
- **Why**: one module owns the key, so rust-cache and the later hand-over
  step read the same output; `uv run --only-group build` needs no new task
  and leaves the environment later tasks run in unchanged.
- **Cost**: the step pays a `uv run` start-up in every rust-cache job.
- **Enforced at**: `tasks/shared/cache_pins.py` — `print(f"key={key}")`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cache_pins.py::test_main_prints_the_named_jobs_key_input_as_a_step_output`

### D7: Key every rust-cache step on its job's cache-pins output

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a `hashFiles` key expression written in the workflow
  - a `shared-key` shared across jobs
- **Why**: the module owns the whole key input, so the workflow cannot drift
  from what the pin-fragment tests check; a step before rust-cache is the
  only place rust-cache can see it.
- **Cost**: every rust-cache job runs one extra step before its cache
  restores.
- **Enforced at**: `tests/unit/tasks/rust_cache_rules.py` —
  `CACHE_PINS_OUTPUT = "${{ steps.cache-pins.outputs.key }}"`
- **Pinned by**:
  `tests/unit/tasks/test_rust_cache_workflow.py::test_the_workflow_and_tasks_break_no_rust_cache_rule`

### D8: Require the cache-pins step to run exactly the planned command

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: accept any command that names the module and
  `"$GITHUB_JOB"`
- **Why**: a literal job name, another output file or another dependency
  group each changes what the key holds or the environment later tasks run
  in; comparing the whitespace-normalised command catches all of them, and a
  folded scalar still wraps freely.
- **Cost**: a reworded but equivalent command fails the rule until
  `CACHE_PINS_COMMAND` is changed with it.
- **Enforced at**: `tests/unit/tasks/rust_cache_rules.py` —
  `CACHE_PINS_COMMAND = (`
- **Pinned by**:
  `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[cache-pins-for-a-literal-job]`

### D9: Install nightly in its own step before rust-cache

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep provisioning nightly only behind the tool install
  tasks
- **Why**: rust-cache keys on the toolchains installed when it runs, so a
  nightly installed later never reaches the key.
- **Cost**: `check-architecture` runs one more `mise run` step.
- **Enforced at**:
  - `.github/workflows/main.yml` — `run: mise run deps:install:nightly`
  - `tests/unit/tasks/rust_cache_rules.py` —
    `NIGHTLY_INSTALL = "deps:install:nightly"`
- **Pinned by**:
  `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[nightly-after-rust-cache]`

### D10: Model cargo-llvm-cov's build environment from a pinned capture

- **Decided in**: plan
- **Status**: active
- **Alternatives**: except `test:unit:cli` by a literal `RUSTFLAGS` the task
  never writes
- **Why**: the task merges whatever `show-env` prints, and the wrapper's
  rustflags variable is the `RUSTFLAGS` it applies; the exception holds only
  while every job running the task keys on the cargo-llvm-cov pin.
- **Cost**: a cargo-llvm-cov bump needs a re-capture before the version test
  passes.
- **Enforced at**: `tests/unit/tasks/rust_cache_rules.py` —
  `("test:unit:cli", "RUSTFLAGS"): ("cargo-llvm-cov",),`
- **Pinned by**:
  - `tests/unit/tasks/test_rust_cache_workflow.py::test_the_show_env_capture_was_taken_with_the_pinned_llvm_cov`
  - `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[the-llvm-cov-pin-dropped-from-test-unit]`

### D11: Count any setdefault and constant-named keys as setting a variable

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: only `os.environ.setdefault` and string-literal keys
- **Why**: tasks build an environment as a copy of `os.environ` before
  passing it as `env=`, and a key named by a module constant is the same
  assignment spelt differently.
- **Cost**: a `setdefault` on a mapping that is no environment, keyed by a
  fingerprint variable's name, is reported.
- **Enforced at**:
  - `tests/unit/tasks/task_source_scan.py` —
    `func=ast.Attribute(attr="setdefault"), args=[name, *_]`
  - `tests/unit/tasks/task_source_scan.py` —
    `def _module_string_constants(tree: ast.Module) -> Mapping[str, str]:`
- **Pinned by**:
  `tests/unit/tasks/test_task_source_scan.py::test_a_key_named_by_a_module_constant_assigns_the_constants_value`

### D12: Attribute a setting in a module with no task body to the module

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: skip modules no mise task resolves to
- **Why**: such a module is reached only as shared code, like
  `tasks/shared/`, so no named exception can cover it.
- **Cost**: none beyond a finding naming a module rather than a task.
- **Enforced at**: `tests/unit/tasks/rust_cache_rules.py` —
  `return tasks_in_module(module) or frozenset({module})`
- **Pinned by**:
  `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-module-defining-no-task]`

### D13: Cache cargo-pup's build directory as a second rust-cache workspace

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a separate `actions/cache` step for `cli/.pup`
  - leave `.pup` uncached
- **Why**: cargo-pup passes its own `--target-dir .pup`, so every exact hit
  rebuilt the whole workspace there; as a rust-cache workspace it is keyed on
  the same inputs and pruned like `target`.
- **Cost**: a larger `check-architecture` entry and slower restore and save,
  which the measurement phase records.
- **Enforced at**: `.github/workflows/main.yml` — `cli -> .pup`
- **Pinned by**:
  `tests/unit/tasks/test_workflows.py::test_the_architecture_job_caches_cargo_pups_build_directory`

### D14: Start the baseline window at the merge of #292

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: start the window at the start of 12 December
- **Why**: pull-request runs on 12 December before #292 merged restored
  the pre-12-December entries while those still matched their builds, so
  they compiled no third-party crates and would set the baseline minimum
  at a warm build (11.5 s for `build:cli:dev` on ubuntu) (user decision).
- **Cost**: 47 earlier jobs leave the arm; every stratum still has at
  least 33 jobs per judged task.
- **Enforced at**:
  `meta/measurements/2026-12-18-PP-1039-baseline-arm.md` — the window
  start `2026-12-12T11:53:12Z`
- **Pinned by**: none; the baseline is recorded once, before the purge.

### D15: Count the per-task rises beside a faster `build:cli:dev` as contention

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: treat each per-task median rise of more than 5% as a
  regression that blocks the merge
- **Why**: eight medians rose: `build:cli:fixture-size` (+6.2% ubuntu,
  +33.8% macOS), `test:integration:design-automation` (+15.6%, +22.4%),
  `test:integration:evals` (+14.2%, +12.0%),
  `test:integration:eval-fixtures` (+5.7%) and `format:cli:check` (+8.4%).
  None of these tasks compiles a third-party crate in either arm. The test
  tasks start up to 375 s earlier now that `build:cli:dev` is warm, so they
  overlap the release build on the same CPUs. Every job that holds them got
  faster: `test-integration` fell from 1040.5 to 905 s on ubuntu and from
  1889 to 1684.5 s on macOS, and `check-cli` fell from 187.5 to 93 s (user
  decision).
- **Cost**: a real slowdown of these tasks would not show up in this
  comparison while their job's median still falls.
- **Enforced at**: `meta/measurements/2026-12-18-PP-1039-baseline-arm.md` —
  `that these rises are explained contention, not regressions, because`
- **Pinned by**: none; the verdict is recorded once, before the merge.

### D16: Judge macOS `test:unit:cli` against every runner size and record a missed saving

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: drop the two baseline jobs that ran on likely 5-CPU
  runners (runs 49718732040 and 49528648419)
- **Why**: `test-unit` logged no CPU count before this change, so the
  baseline cannot be split by runner size (user decision). The median of
  658.0 s is not below the minimum of 321.7 s, and it is not below 606.4 s
  without those two jobs either, so the verdict is a missed saving either
  way. Pull request 1 merges on its correctness criteria.
- **Cost**: the cell's shortfall partly reflects faster hardware in the
  baseline. On an exact hit the 47 workspace crates still rebuild under
  `llvm-cov`, which takes 283–444 s.
- **Enforced at**: `meta/measurements/2026-12-18-PP-1039-baseline-arm.md` —
  `macOS (all runner sizes) | 6 | 658.0`
- **Pinned by**: none; the verdict is recorded once, before the merge.

### D17: Count attempt 9's macOS `build:cli:dev` sample though its job failed

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: discard every sample from a failed job, which leaves 4
  macOS samples (median 160.5 s), below the rule's 5
- **Why**: `build:cli:dev` finished (162.2 s, from an exact hit, 3 CPUs,
  zero third-party compiles) before an unrelated `design-automation` test
  failed later in the same job (user decision).
- **Cost**: none to the verdict: with or without the sample, the median is
  below the baseline minimum of 281.3 s.
- **Enforced at**: `meta/measurements/2026-12-18-PP-1039-baseline-arm.md` —
  ``kept: the attempt 9 macOS `build:cli:dev` sample``
- **Pinned by**: none; the verdict is recorded once, before the merge.

### D18: Count a cache entry already gone as deleted

- **Decided in**: plan
- **Status**: active
- **Alternatives**: treat every failed `gh cache delete` as a failed deletion
- **Why**: parallel guarded calls in one job, and overlapping `main` runs,
  delete the same entries, so the second deletion of an entry answers
  not-found.
- **Cost**: an entry deleted by something else is reported as deleted by
  the guard.
- **Enforced at**: `tasks/shared/github_actions_cache.py` —
  `_ALREADY_DELETED = "Could not find a cache matching"`
- **Pinned by**:
  `tests/unit/tasks/shared/test_github_actions_cache.py::test_an_entry_already_gone_counts_as_deleted`

### D19: Keep the CI cache variables and job token out of every unit test

- **Decided in**: plan
- **Status**: active
- **Alternatives**: clear them only in the tests that drive the guard
- **Why**: "Run unit tests" will receive the hand-over variables and
  `GH_TOKEN` on `main`, so a test that reached the real guard could list or
  delete real entries.
- **Cost**: a test that needs a variable sets it with `monkeypatch`.
- **Enforced at**: `tests/unit/tasks/conftest.py` —
  `def outside_a_ci_cache_job(`
- **Pinned by**: none; the fixture is autouse.

### D20: Run cargo and `cargo install` without the job token

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let cargo inherit the task's whole environment
- **Why**: build scripts, proc macros, test binaries and the third-party
  code a tool install builds would otherwise inherit a token that can
  delete caches and cancel runs.
- **Cost**: a deliberate read of the parent's environment
  (`/proc/<ppid>/environ`) still reaches it; stripping stops only
  inheritance.
- **Enforced at**:
  - `tasks/shared/cargo_command.py` — `JOB_TOKEN_VARIABLES = frozenset(`
  - `tasks/deps.py` — `env=cargo_environment(os.environ, {}),`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_cargo_command.py::test_the_cargo_environment_holds_no_job_token`
  - `tests/unit/tasks/test_deps.py::test_a_tool_builds_in_an_environment_without_the_job_token`

### D21: Resolve a build's target directory in one pure method

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let each caller tell the guard where its build writes
- **Why**: the out-of-cache rule needs the directory cargo really writes
  into: a tool's own directory, then a `--target-dir` argument, then
  `CARGO_TARGET_DIR`, then the enclosing workspace's `target`, so a member
  manifest resolves to `cli/target`.
- **Cost**: a tool that picks its directory some other way must declare it
  through `builds_into`.
- **Enforced at**: `tasks/shared/cargo_command.py` —
  `def target_directory(`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cargo_command.py::test_resolves_the_directory_a_build_writes_into`

### D22: Resolve the workspace dependency graph at most once per process

- **Decided in**: plan
- **Status**: active
- **Alternatives**: resolve it in each guard, or on every inspected build
- **Why**: a task can make many guarded calls, and `cargo metadata` over the
  whole resolve costs seconds; the graph cannot change within one process.
- **Cost**: none; the lockfile is fixed for the life of a task.
- **Enforced at**: `tasks/shared/cargo_metadata.py` —
  `def resolved_dependencies() -> DependencyGraph:`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cargo_metadata.py::test_resolves_the_workspace_once_per_process`

### D23: Rebuild the job cache prefix from the runner's own variables

- **Decided in**: plan
- **Status**: active
- **Alternatives**: hand the guard the restored key, which rust-cache does
  not expose
- **Why**: rust-cache exposes only `cache-hit`, so the guard rebuilds
  `v0-rust-<key input>-<job>-<OS>-<arch>-` from the hand-over variables and
  `RUNNER_OS` and `RUNNER_ARCH`, spelt as rust-cache writes them (`macOS` as
  `Darwin`, `X64` as `x64`); real keys from the pinned commit pin the
  format.
- **Cost**: a rust-cache upgrade that changes the key format needs new
  fixture keys.
- **Enforced at**: `tasks/shared/cargo_cache_guard.py` —
  `class JobCachePrefix:`
- **Pinned by**:
  `tests/unit/tasks/shared/test_job_cache_prefix.py::test_the_prefix_from_a_runner_environment_starts_its_real_key`

### D24: Refuse to build a cache state from an incomplete environment

- **Decided in**: plan
- **Status**: active
- **Alternatives**: default a missing job to a class, or build a prefix
  from what is present
- **Why**: a prefix built from a missing key input or runner variable could
  match, and so delete, another job's entries.
- **Cost**: a misconfigured hand-over makes the guard warn and do nothing
  until it is fixed.
- **Enforced at**: `tasks/shared/cargo_cache_guard.py` —
  `raise IncompleteCacheStateError("; ".join(problems))`
- **Pinned by**:
  `tests/unit/tasks/shared/test_job_cache_prefix.py::test_an_incomplete_state_names_the_variable_and_no_prefix`

### D25: Act on a recompile by ref and job class

- **Decided in**: plan
- **Status**: active
- **Alternatives**: fail every job on every ref
- **Why**: only `main` entries are restored by other branches, so a pull
  request only warns; a release-path job never fails because of the cache,
  so a cache fault never loses a version.
- **Cost**: a stale entry seen only on a pull request survives until `main`
  sees it.
- **Enforced at**: `tasks/shared/cargo_cache_guard.py` —
  `def verdict(state: CacheState, recompiled: RecompiledCrates) -> Verdict:`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cargo_cache_guard.py::test_the_verdict_follows_ref_job_class_and_recompile`

### D26: Still delete on a release-path recompile that may be a false positive

- **Decided in**: plan
- **Status**: active
- **Alternatives**: only warn in a release-path job
- **Why**: `prepare` builds a newer HEAD than the checkout rust-cache keyed,
  but the entries belong to a key the next `main` run will not use, so
  deleting them costs nothing; the warning says why the recompile may
  not mean a stale entry.
- **Cost**: none beyond a cold release-path build after a real fault.
- **Enforced at**: `tasks/shared/cargo_cache_guard.py` —
  `"prepare builds a newer HEAD than the checkout rust-cache "`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cargo_cache_guard.py::TestMainReleasePathJob::test_a_recompile_deletes_and_warns_without_failing`

### D27: Skip a third-party crate above a rebuilt path crate

- **Decided in**: plan
- **Status**: active
- **Alternatives**: report every third-party recompile
- **Why**: a crate that depends on a rebuilt path crate (a future
  `[patch]`) recompiles for a reason the key already covers, so it must
  not fail `main`.
- **Cost**: a stale third-party crate above a rebuilt path crate goes
  unreported.
- **Enforced at**: `tasks/shared/cargo_cache_guard.py` —
  `above_rebuilt_paths = dependencies().dependents_of(rebuilt_paths)`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cargo_cache_guard.py::TestSkipRules::test_a_crate_above_a_rebuilt_path_crate_is_not_reported`

### D28: Skip a build that writes outside every cached directory

- **Decided in**: plan
- **Status**: active
- **Alternatives**: inspect every guarded build
- **Why**: a build outside `cli/target` and `cli/.pup` never restored
  anything, so its recompiles say nothing about the entry.
- **Cost**: a new cached directory must join the constant.
- **Enforced at**: `tasks/shared/cargo_cache_guard.py` —
  `CACHED_TARGET_DIRECTORIES = (CLI_DIR / "target", CLI_DIR / ".pup")`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cargo_cache_guard.py::TestSkipRules::test_a_build_outside_every_cached_directory_is_skipped`

### D29: Make every guard fault a warning that neither fails nor deletes

- **Decided in**: plan
- **Status**: active
- **Alternatives**: fail the job on any guard error
- **Why**: only a found recompile and a failed deletion act as requirement
  5 says; a failed listing, missing token, unreadable output, unavailable
  graph or invalid prefix must not turn a clean `main` run red or delete
  on a guess. Any other exception is a bug and propagates.
- **Cost**: a broken guard is seen only as a warning annotation.
- **Enforced at**: `tasks/shared/cargo_cache_guard.py` —
  `except CacheGuardFaultError as fault:`
- **Pinned by**: `tests/unit/tasks/shared/test_cargo_cache_guard.py::TestFaults`

### D30: Validate the job cache prefix before any deletion

- **Decided in**: plan
- **Status**: active
- **Alternatives**: trust the hand-over variables
- **Why**: a malformed prefix could match another job's entries, so only a
  prefix the guard could have built (`v0-rust-`, a 64-hex manifest hash
  with a safe pin fragment, a known job, OS and arch) may delete.
- **Cost**: a rust-cache key format change stops deletions until the
  validation follows it.
- **Enforced at**: `tasks/shared/cargo_cache_guard.py` —
  `self._state.prefix.validate()`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cargo_cache_guard.py::TestFaults::test_an_invalid_prefix_with_a_recompile_warns`

### D31: List `main`'s entries once per job, but afresh before deleting

- **Decided in**: plan
- **Status**: active
- **Alternatives**: list on every guarded call
- **Why**: a job makes many guarded calls; one read-only count proves the
  token and client work, and a marker file under `$RUNNER_TEMP` shares it
  across processes. A deletion must see the current entries.
- **Cost**: the logged count may be stale by the end of the job.
- **Enforced at**: `tasks/shared/cargo_cache_guard.py` —
  `class CountMemoisedEntries:`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cargo_cache_guard.py::TestCountMemoisedEntries`

### D32: Treat a failed build with no compiler artefact as no fault

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: report every build without a `compiler-artifact`
  message as unreadable, as the plan's `GuardedBuild` would
- **Why**: a build that fails before it compiles anything prints no
  artefact, and the failure is already the job's; only a successful build
  with none means the guard cannot read the output. `GuardedBuild` gains
  `succeeded` to say which.
- **Cost**: a failed build whose output is unreadable goes unreported.
- **Enforced at**: `tasks/shared/cargo_cache_guard.py` —
  `if build.succeeded:`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cargo_cache_guard.py::TestFaults::test_a_failed_build_with_no_compiler_artefact_is_no_fault`

### D33: Stand in for the cache with a token fault on an unauthenticated run

- **Decided in**: implementation
- **Status**: active; a pull-request run carries no guard token, though
  since PP-1066 its mise-action step carries the job token
- **Alternatives**: check `GH_TOKEN` inside the guard on every call
- **Why**: the guard reaches the cache only on `main`, so wiring an entries
  stand-in that raises `MissingJobTokenError` when `GH_TOKEN` is unset
  makes a pull-request run, which never carries the token, fault-free.
- **Cost**: none.
- **Enforced at**: `tasks/shared/cargo_cache_guard.py` —
  `class EntriesWithoutJobToken:`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cargo_cache_guard.py::TestForCi::test_main_without_the_job_token_warns`

### D34: Read a cargo message from the text drawn last on its line

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: strip only leading control sequences, as the plan said
- **Why**: a captured pty build shows cargo drawing each JSON message over
  its progress bar, after a carriage return and an erase, on the same line.
- **Cost**: a JSON message followed by a carriage return and more text on
  one line would be missed; cargo never writes one.
- **Enforced at**: `tasks/shared/cargo_command.py` —
  `drawn_last = line.rstrip("\r").rpartition("\r")[2]`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_cargo_command.py::test_reads_a_cargo_message_drawn_over_a_progress_bar`
  - `tests/unit/tasks/shared/test_cargo_cache_guard.py::TestRecompiledCrates::test_reads_the_recompiles_of_a_captured_pty_stream`

### D35: Guard every compiling cargo call but two reviewed exceptions

- **Decided in**: plan
- **Status**: active
- **Alternatives**: guard only the builds known to compile third-party
  crates
- **Why**: any compiling call in a cached job can expose a stale entry;
  `cargo nextest list` and `cargo public-api` cannot print cargo's messages
  without breaking the stdout their tasks parse, so they are listed with
  their reasons and a test pins the list.
- **Cost**: a recompile in those two calls goes unseen.
- **Enforced at**: `tasks/shared/cargo.py` —
  `UNGUARDED_CALLS: Mapping[tuple[str, ...], str] = {`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cargo.py::test_the_unguarded_calls_are_exactly_the_reviewed_ones`

### D36: Refuse a cargo call that is neither guarded nor a reviewed exception

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: run an unknown subcommand unguarded
- **Why**: a new compiling subcommand would otherwise slip past the guard
  silently; refusing it forces a choice between a message format and a
  reviewed entry in `UNGUARDED_CALLS`.
- **Cost**: a non-compiling call such as `cargo metadata` cannot go through
  the helper, which it need not.
- **Enforced at**: `tasks/shared/cargo.py` —
  `class UnknownCargoCallError(Exception):`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cargo.py::test_an_unknown_compiling_call_is_refused`

### D37: Echo a guarded build without cargo's messages, keep them in the result

- **Decided in**: plan
- **Status**: active
- **Alternatives**: hide stdout and print a summary afterwards
- **Why**: long builds and test lanes keep their live progress, people see
  no JSON, and the guard and callers still read every message from
  `Result.stdout`.
- **Cost**: a line is echoed only once it ends.
- **Enforced at**: `tasks/shared/cargo.py` —
  `class HumanReadableEcho(io.TextIOBase):`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cargo.py::test_echoes_through_the_message_free_stream_unless_stdout_is_hidden`

### D38: Build the default guard once per process

- **Decided in**: plan
- **Status**: active
- **Alternatives**: build a guard on every guarded call
- **Why**: an incomplete hand-over warns once per process rather than once
  per call, and the guard's remembered dependency graph serves every call.
- **Cost**: a test that changes the CI variables must clear the cache,
  which the autouse fixture does.
- **Enforced at**: `tasks/shared/cargo.py` —
  `def default_guard() -> CacheGuard | None:`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cargo.py::TestTheRealGuardOnAPullRequest::test_an_incomplete_state_warns_once_per_process`

### D39: Let a caller choose the environment cargo inherits

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - always overlay the caller's variables on `os.environ`, as the plan's
    helper did
  - strip the shared-fixture handover variables inside the helper
- **Why**: `test:unit:cli` withholds the handover variables a developer's
  shell may export, so nextest sees only the session's; overlaying on
  `os.environ` would bring them back. The helper knows nothing of shared
  fixtures, so the caller names what cargo inherits.
- **Cost**: a caller passing `inherited` must start from `os.environ`
  itself; the job tokens are still stripped from whatever it passes.
- **Enforced at**: `tasks/shared/cargo.py` —
  `os.environ if inherited is None else inherited, environment or {}`
- **Pinned by**:
  - `tests/unit/tasks/shared/test_cargo.py::test_cargo_inherits_only_the_environment_it_is_given`
  - `tests/unit/tasks/test_rust.py::TestTestUnitCli::test_handed_over_variables_from_outside_never_reach_the_run`

### D40: Flag every compiling cargo command written outside the helper

- **Decided in**: plan
- **Status**: active
- **Alternatives**: flag only `context.run` calls whose first argument
  starts with `cargo`
- **Why**: a command can be built in a constant, an f-string, a
  concatenation or an argv tuple well away from the call that runs it;
  flagging the literal catches all of them, and a docstring or a
  `--version` probe compiles nothing.
- **Cost**: a message that starts with a compiling cargo command, rather
  than mentioning one, would be flagged and must be reworded.
- **Enforced at**:
  - `tests/unit/tasks/rust_cache_rules.py` — `CARGO_CALL_OUTSIDE_HELPER = (`
  - `tests/unit/tasks/task_source_scan.py` —
    `_COMPILING_CARGO_CALL = re.compile(`
  - `tests/unit/tasks/task_source_scan.py` —
    `_VERSION_PROBE not in text.split()`
- **Pinned by**:
  - `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-cargo-call-through-context-run]`
  - `tests/unit/tasks/test_task_source_scan.py::test_each_compiling_cargo_invocation_is_found`
  - `tests/unit/tasks/test_task_source_scan.py::test_a_text_that_compiles_nothing_is_not_an_invocation`

### D41: Leave `tasks/measure.py` unscanned only while no cached job reaches it

- **Decided in**: plan
- **Status**: active
- **Alternatives**: move `measure:build`'s cargo builds onto the helper
- **Why**: the measure namespace is operator-run and times builds of its
  own; no rust-cache job runs it, and the import graph proves so for every
  task a cached job reaches, so the exclusion cannot hide a call the guard
  should see.
- **Cost**: a cached job that ever needs a measure task fails the workflow
  test until measure's calls move onto the helper.
- **Enforced at**:
  - `tests/unit/tasks/rust_cache_rules.py` —
    `UNREACHED_BY_CACHED_JOBS = "tasks.measure"`
  - `tests/unit/tasks/task_call_graph.py` — `class ImportGraph:`
- **Pinned by**:
  - `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-cached-job-reaching-the-unscanned-measure-module]`
  - `tests/unit/tasks/test_task_call_graph.py::test_the_tasks_package_which_imports_every_module_is_not_followed`

### D42: Find the steps that run the guard by following calls to `run_cargo`

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - treat every step whose task modules import the helper as running it
  - give the token to every step after rust-cache
- **Why**: the sign and finalise tasks share `tasks/release.py` with the
  prepare tasks, which reach the helper; following only calls and
  functions passed as values keeps the job token out of the steps that
  never build, the sign steps among them.
- **Cost**: a route to `run_cargo` through a dict of callables or
  `functools.partial` is not followed, so its step would lack the token
  and the guard would only warn on `main`.
- **Enforced at**:
  - `tests/unit/tasks/task_call_graph.py` — `class CallGraph:`
  - `tests/unit/tasks/task_call_graph.py` —
    `def reaches_run_cargo(task: str) -> bool:`
- **Pinned by**:
  - `tests/unit/tasks/test_task_call_graph.py::test_each_followed_reference_reaches_run_cargo`
  - `tests/unit/tasks/test_task_call_graph.py::test_a_reference_through_any_other_object_is_not_followed`
  - `tests/unit/tasks/test_task_call_graph.py::test_a_sign_or_finalise_task_does_not_reach_run_cargo`

### D43: Hand the cache state to the guard from a step after rust-cache

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - have the guard read rust-cache's outputs some other way, which it
    cannot: a step's outputs reach later steps only through expressions
  - interpolate the outputs straight into the step's script
- **Why**: one step per job writes the hit and the exact key input to
  `$GITHUB_ENV` before any step runs the guard, so the guard rebuilds the
  same prefix rust-cache used; the values pass through the step's `env:`,
  so no output is spliced into shell.
- **Cost**: ten copies of the step, kept equal to their rust-cache inputs
  only by the workflow test.
- **Enforced at**:
  - `tests/unit/tasks/rust_cache_rules.py` —
    `CACHE_HIT_NOT_HANDED_TO_GUARD = (`
  - `tests/unit/tasks/rust_cache_rules.py` —
    `def _hand_over_findings(job: CachedJob) -> Iterator[Finding]:`
- **Pinned by**:
  - `tests/unit/tasks/test_rust_cache_workflow.py::test_the_workflow_and_tasks_break_no_rust_cache_rule`
  - `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-hand-over-of-another-key]`
  - `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-hand-over-after-a-step-running-the-guard]`

### D44: Grant every cached job `actions: write`, and keep it out of the checkout

- **Decided in**: plan
- **Status**: active; see PP-1066 (`meta/plans/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`) for pull-request runs'
  mise-action token
- **Alternatives**:
  - grant `actions: write` only on `main`, which job permissions cannot
    express
  - leave the checkout's default `persist-credentials`
- **Why**: deleting a stale entry needs `actions: write`; the eight test
  and check jobs otherwise need only `contents: read`. With the token able
  to delete caches, artifacts and logs, no job keeps it in the checkout's
  git configuration, where any process in the job could read it.
- **Cost**: a pull-request run's token can delete the run's own caches,
  though nothing there hands it to the guard; a step needing authenticated
  git in those jobs would have to supply its own credential.
- **Enforced at**:
  - `tests/unit/tasks/rust_cache_rules.py` —
    `CACHE_DELETION_NOT_PERMITTED = (`
  - `tests/unit/tasks/rust_cache_rules.py` —
    `CHECKOUT_PERSISTS_WRITE_TOKEN = (`
- **Pinned by**:
  - `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-cached-job-without-actions-write]`
  - `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-checkout-persisting-an-actions-write-token]`

### D45: Hand the job token to the guard and to mise-action on `main` only

- **Decided in**: plan
- **Status**: mise-action half superseded by PP-1066
  (`meta/plans/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`);
  active for the cache guard
- **Alternatives**:
  - give the steps that run the guard `secrets.GITHUB_TOKEN` on every ref
  - leave mise-action's `github_token` at its default, `github.token`
- **Why**: only a `main` run lists or deletes entries, so a pull-request
  run need carry no token at all; mise-action otherwise exports the token
  as `MISE_GITHUB_TOKEN` to every later step, on every ref.
- **Cost**: pull-request runs install mise's tools without
  authentication, so they share the runner's anonymous GitHub API rate
  limit.
- **Enforced at**:
  - `tests/unit/tasks/rust_cache_rules.py` — `GUARD_WITHOUT_JOB_TOKEN = (`
  - `tests/unit/tasks/rust_cache_rules.py` —
    `"${{ github.ref == 'refs/heads/main' && secrets.GITHUB_TOKEN || '' }}"`
- **Pinned by**:
  - `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-step-reaching-the-guard-through-a-dependency-without-the-token]`
  - `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-step-running-the-guard-with-the-token-on-every-ref]`

### D46: Fold the main-only token expression as a `>-` block scalar

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a plain multi-line scalar, as the plan wrote
- **Why**: the expression passes 80 columns at its indentation; the
  workflow already folds long values with `>-`, and a block scalar leaves
  no doubt how a continuation line starting with `||` parses.
- **Cost**: none beyond the extra line; the rules compare the folded
  value with whitespace runs collapsed.
- **Enforced at**: `tests/unit/tasks/rust_cache_rules.py` —
  `return isinstance(value, str) and _normalised(value) == MAIN_ONLY_JOB_TOKEN`
- **Pinned by**:
  `tests/unit/tasks/test_rust_cache_workflow.py::test_the_workflow_and_tasks_break_no_rust_cache_rule`

### D47: Keep the job token out of every step that holds the signing secret

- **Decided in**: plan
- **Status**: active; see PP-1066 (`meta/plans/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`) for pull-request runs'
  mise-action token
- **Alternatives**: rely on `test_signing_secret_only_in_sign_steps` and
  on the sign tasks not reaching the guard
- **Why**: the sign steps run after mise-action, which on `main` exports
  the token as `MISE_GITHUB_TOKEN` through `$GITHUB_ENV`; each sign step
  blanks it in its own `env:`, and the rule fails on any step that holds
  the signing secret beside `GH_TOKEN` or a `MISE_GITHUB_TOKEN` it can
  receive.
- **Cost**: the blank relies on a step's `env:` overriding a value
  exported through `$GITHUB_ENV`, which only a CI run can confirm.
- **Enforced at**: `tests/unit/tasks/rust_cache_rules.py` —
  `JOB_TOKEN_BESIDE_SIGNING_SECRET = (`
- **Pinned by**:
  - `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[the-job-token-beside-the-signing-secret]`
  - `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[mise-actions-token-reaching-the-signing-secret]`

### D48: Print the guard's annotations from a final step, not from the task

- **Decided in**: implementation (user decision, after the Phase 8 probe)
- **Status**: active
- **Alternatives**: print the workflow commands from the task, as before;
  run the guarded tasks outside mise
- **Why**: mise prefixes every line a task prints with `[<task>] `, and
  the runner only reads a workflow command at the start of a line, so on
  probe run 50470744705 no guard warning became an annotation. The guard
  appends each command to `$RUNNER_TEMP/cargo-cache-guard-annotations`
  under an exclusive lock, since a job's guarded calls may run at once,
  and each job running the guard ends with an `if: always()` step that
  prints the file. Outside a runner the command goes to stderr. The
  job-summary line is unchanged.
- **Cost**: one more step in each of the 9 guarded jobs, and a job's
  annotations appear only once that step has run, at the job's end.
- **Enforced at**: `tests/unit/tasks/rust_cache_rules.py` —
  `GUARD_ANNOTATIONS_NOT_RAISED = (`
- **Pinned by**:
  - `tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-guarded-job-without-the-annotations-step]`
  - `tests/unit/tasks/shared/test_cargo_cache_guard.py::TestJobReport::test_reports_appending_at_once_keep_every_annotation_whole`

### D49: Name at most twenty recompiled crates, as `name@version`

- **Decided in**: implementation (coordinator decision, after the Phase 8
  probe)
- **Status**: active
- **Alternatives**: every crate's full package id, as before
- **Why**: the probe's summary line listed 220 package ids, each a
  registry URL; the annotation and summary line now give the count, then
  the first twenty crates as `name@version` and how many more. The job
  log keeps every package id for diagnosis.
- **Cost**: the annotation alone no longer names every crate.
- **Enforced at**: `tasks/shared/cargo_cache_guard.py` —
  `CRATES_NAMED_IN_A_FINDING = 20`
- **Pinned by**:
  `tests/unit/tasks/shared/test_cargo_cache_guard.py::TestCondensedFinding::test_only_the_first_twenty_crates_are_named`
