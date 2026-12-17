---
type: "plan"
id: "2026-12-17-PP-1039-make-the-cargo-cache-self-correcting"
title: "Make the Cargo Cache Self-Correcting Implementation Plan"
date: "2026-12-17T13:56:07+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1039"
parent: "work-item:PP-1039"
derived_from: ["codebase-research:2026-12-17-PP-1039-make-the-cargo-cache-self-correcting"]
tags: ["build-system", "ci", "caching", "rust-cache", "cargo"]
revision: "45e0f8543f27cb789b1bf72d88400ed669530156"
repository: "accelerator"
last_updated: "2026-12-17T15:01:52+00:00"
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
  environment cargo runs in. No step carries both the token and the signing
  secret.
- The workflow test also enforces cases (f) to (i), and case (j): no step
  carries both `ACCELERATOR_RELEASE_SECRET_KEY` and `GH_TOKEN`.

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
   `--cargo-message-format json-render-diagnostics`.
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
   `ACCELERATOR_RUST_CACHE_KEY=<the rust-cache key input>` to `$GITHUB_ENV`.
   Neither name starts with a hashed prefix. Case (g) checks that this step
   exists and that its key value equals the rust-cache `key` input. The guard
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
    secret, and case (j) forbids any step from carrying both.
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
    the guard where the build writes; it is never rendered into argv, because
    cargo-pup passes its own `--target-dir .pup`. A command that sets its
    target directory on the command line carries it in `arguments`, and
    `builds_into` names the same path.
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
    already have. `run_cargo` removes `GH_TOKEN` and `GITHUB_TOKEN` from the
    environment it runs cargo in, so build scripts, proc macros and test
    binaries never see the token. Threat model: on `main` the token, with
    `actions: write` and the job's other scopes, stays readable by code in
    the helper's own process (the invoke task and the guard) and by any
    non-cargo process that task starts in the same step. All of it is code
    merged to `main`. On pull requests nothing in the job holds it.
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
    finds.
18. **The guard's own faults.** Only a found recompile and a failed deletion
    act as requirement 5 says. Every other guard fault (an incomplete cache
    state, a failed `gh cache list`, an unavailable `cargo metadata`, or a
    successful guarded build with no `compiler-artifact` message at all,
    which means the stream could not be read) writes a warning annotation
    naming the prefix and the failing command, in every job class and on
    every ref, and leaves the build's result unchanged. A release-path job
    therefore never fails because of the guard, and a read-only listing
    never turns a clean `main` run red. An incomplete cache state covers an
    empty key input, a missing `GITHUB_JOB`, `RUNNER_OS` or `RUNNER_ARCH`,
    and a job that is in neither job class; the guard never builds a prefix
    from them. A `gh cache delete` that answers not-found counts as deleted,
    since parallel guarded calls in one job, and overlapping `main` runs,
    delete the same entries. Before any deletion the guard asserts the prefix
    is `v0-rust-` followed by a 64-hex manifest hash and ends in
    `-<job>-<OS>-<arch>-`.
19. **Listing once per job.** The read-only `main` listing runs once per job
    and prefix: the first guarded call writes its count to a marker file
    under `$RUNNER_TEMP` named by the prefix, and later calls log that
    count. A deletion always lists afresh.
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
tagged with a `Rule(StrEnum)` member whose value states the rule in words, as
`tasks/lint/crate_dependencies.py` does. Each member names the violation:
`KEY_INPUT_NOT_FROM_CACHE_PINS`, `HASHED_VARIABLE_SET_LATE`,
`TOOLCHAIN_INSTALLED_LATE`, `FINGERPRINT_VARIABLE_IN_TASK`,
`UNVERIFIED_RUST_CACHE_COMMIT`, `CARGO_CALL_OUTSIDE_HELPER`,
`CACHE_HIT_NOT_HANDED_TO_GUARD`, `CACHE_DELETION_NOT_PERMITTED`,
`GUARD_WITHOUT_JOB_TOKEN`, `JOB_TOKEN_BESIDE_SIGNING_SECRET`. The test
asserts the real repository yields none,
and that each named fixture yields exactly its own rule.

The rules module holds only the rules and `Finding`. Its inputs live in three
test-support modules, each with its own small unit tests:
`tests/unit/tasks/mise_task_graph.py` (the task graph and task-to-module
resolution), `tests/unit/tasks/workflow_model.py` (jobs, steps, `env:`
blocks and `$GITHUB_ENV` writes) and `tests/unit/tasks/task_source_scan.py`
(the AST scanners for environment assignments and cargo-call literals).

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
`tasks.shared.build_measurement.task_graph.TaskGraph` is built from
`tests/support/mise.py`'s `load_mise_config()` (its `depends` and `run`
entries), and its `closure(root)`, which excludes the root, gives the
closures. The module adds only two functions: `invoke_module(task)`, per
Decision 17, and `tasks_run_by(job)`, from a workflow job's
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
  (parametrised over the three sections);
- the manifest hash is 64 lowercase hex characters;
- a pin version with a newline or a shell metacharacter makes it fail;
- the keys of `JOB_PINS` together with `RUST_CACHE_JOBS_WITHOUT_PINS` equal
  the jobs with a rust-cache step.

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
unknown job raises.

### Success Criteria

#### Automated Verification

- [ ] Pin-fragment tests pass:
      `mise run test:unit:tasks --filter cache_pins`
- [ ] Build-system checks pass: `mise run build-system:check`

#### Manual Verification

- [ ] `uv run --frozen python -m tasks.shared.cache_pins check-architecture`
      prints `key=<64 hex>-cargo-pup-0.1.8-cargo-public-api-0.52.0`, and the
      hex part is unchanged after `mise run version:bump` in a scratch
      workspace.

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

The `RUST_CACHE_JOBS` constant (`test-unit`, `test-integration`, `test-e2e`,
`test-visual-regression`, `check-visualiser-server`, `check-cli`,
`check-architecture`, `check-attribution`, `prerelease`, `release`) is
checked by a test to equal the set of jobs with a rust-cache step.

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
        run: uv run --frozen --only-group build python -m tasks.shared.cache_pins "$GITHUB_JOB" >> "$GITHUB_OUTPUT"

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

### Success Criteria

#### Automated Verification

- [ ] The new workflow tests fail before the workflow change, with cases (a)
      and (c) reported, and pass after it:
      `mise run test:unit:tasks --filter "rust_cache or workflows"`
- [ ] Workflow lint passes: `mise run build-system:check`
- [ ] Full suite: `mise run`

#### Manual Verification

- [ ] The diff to `main.yml` touches only the steps listed above.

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

- [ ] `test_cargo_profiles.py` still passes (the profiles are untouched):
      `mise run test:unit:tasks --filter cargo_profiles`
- [ ] `mise run deny:check` passes, with no new advisory ignore. If an
      unrelated new advisory fails it, add a scoped exception with its reason,
      as the work item's Dependencies allow.
- [ ] `mise run notices:check` passes.
- [ ] Full suite: `mise run`

#### Manual Verification

- [ ] `rg include-flate-compress cli/Cargo.lock` shows a registry source.

---

## Phase 4: Measure, purge and merge pull request 1 (manual)

### Overview

Everything outside the repository for pull request 1. Steps marked
**[needs confirmation]** change remote state; the coordinator performs them
only after the user confirms. The Actions cache must be writable throughout
(work item Dependencies).

### Steps

1. Record the pre-purge list (read-only):
   `gh cache list --ref refs/heads/main --key v0-rust --json id,key,createdAt,lastAccessedAt --limit 1000`.
2. Record the baseline arm (read-only): list pull-request runs from 12
   December (`gh run list --event pull_request --created '>=2026-12-12' --json databaseId,headBranch,createdAt --limit 1000`),
   and for each job whose rust-cache log restored a key the step 1 list shows
   with `createdAt` before 12 December, extract run ID, stratum, restored key,
   job duration, each Rust task's `Finished in` time, each lane's test count,
   and the third-party `Compiling`/`Checking` lines per build. Reference runs
   from the research appendix go first; label macOS jobs outside a stratum
   "macOS, 5 CPUs" or "macOS, unknown CPUs"; count jobs per stratum. A scratch
   script under the session scratchpad does the extraction; it is not
   committed.
3. **[needs confirmation]** Push the branch and raise pull request 1 with
   the `raise-pr` skill; put steps 1 and 2 in its description.
4. **[needs confirmation]** Run the purge with the user-provided token, a
   fine-grained token limited to this repository with only Actions read and
   write and a short expiry, revoked once the purge is confirmed:
   `gh cache delete <id>` for every `v0-rust` entry on `refs/heads/main` in
   the step 1 list, recording each exit status and retrying any failure.
   Then list
   `gh cache list --ref refs/heads/main --key v0-rust --limit 1000 --json id`
   and confirm its intersection with the recorded IDs is empty.
5. Check the first run of pull request 1 (read-only): every job's rust-cache
   log shows a key starting `v0-rust-<manifest hash>`, the hash
   `python -m tasks.shared.cache_pins` prints for that head, the stable
   rustc in its toolchain list, and nightly in `check-architecture`; every
   `test-unit` leg logs `host:cpu-counts`. Record each job's entry size
   (`gh cache list --key v0-rust --json key,sizeInBytes`) and the
   `check-architecture` rust-cache restore and save durations, before and
   after `cli -> .pup` joins its workspaces.
6. **[needs confirmation]** Re-run pull request 1 (`gh run rerun <run-id>`)
   until each of `build:cli:dev` (in `test-integration`) and `test:unit:cli`
   (in `test-unit`) has at least 5 exact-hit runs per stratum; a macOS run
   counts only with a 3-CPU `host:cpu-counts` line, and an evicted entry is a
   miss.
7. On the first exact-hit re-run, check (read-only) that every build in the
   eight test or check jobs compiles zero third-party crates, `pup:check`
   included. For `public-api:check`, find where its rustdoc build writes:
   if third-party `Compiling`/`Documenting` lines appear, rerun its command
   locally with `-v` to find the target directory, and if it lies outside
   `cli/target`, record it in pull request 1 as a build the out-of-cache rule
   covers (it is unguarded either way).
8. Apply the epic's decision rule to the two tasks against the step 2
   baseline, record the verdict and figures, and record the patch removal's
   effect (compile counts of the five include-flate and rust-embed crates per
   job, run 49756386066 against the re-runs) in the experiment ledger, or in
   pull request 1 if the ledger does not exist. A regression blocks the merge.
9. **[needs confirmation]** Merge pull request 1. Rebase on PP-1033 first if
   it merged earlier (both change `prerelease`).
10. After the merge (read-only): the first `main` run saves an entry per job
    whose key starts `v0-rust-<new hash>`; the first `prerelease` exact hit
    compiles zero third-party crates; the first 8 qualifying `main` runs keep
    the manifest-hash segment across their prerelease version bumps. Record
    these in pull request 1.

### Success Criteria

#### Manual Verification

- [ ] Pull request 1's description holds the pre-purge list, the baseline
      arm and per-stratum counts, recorded before the purge.
- [ ] No recorded pre-purge ID remains on `refs/heads/main`.
- [ ] The acceptance criteria for pull request 1 are each evidenced in its
      description.

---

## Phase 5: The shared cargo helper and its guard (pull request 2)

### Overview

Requirements 4, 5 and 8 as code nobody calls yet: the helper, the guard, the
cache client, and their tests.

### Changes Required

#### 1. Guard domain tests

**File**: `tests/unit/tasks/conftest.py`
**Changes**: an autouse fixture that removes `ACCELERATOR_RUST_CACHE_HIT`,
`ACCELERATOR_RUST_CACHE_KEY` and `GH_TOKEN` from the environment, as
`shared_fixture_roots` does for the shared-fixture variables. "Run unit
tests" receives all three once Phase 7 lands, and no unit test may list or
delete real cache entries. Tests that need them set them with `monkeypatch`.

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
- the read-only listing count is logged on `main`, and a second guarded call
  in the same job reuses it from the `$RUNNER_TEMP` marker (Decision 19);
- nothing at all happens when `ACCELERATOR_RUST_CACHE_HIT` is unset;
- the out-of-cache rule, parametrised over `builds_into` `.pup` with `cwd`
  `cli`, `CARGO_TARGET_DIR=cli/target/llvm-cov-target`, a member manifest
  (`cli/visualiser/server/Cargo.toml`) resolving to `cli/target`, the
  workspace default, and a `tmp_path` outside every cached directory;
- each fault of Decision 18 (incomplete cache state, a failed listing on a
  clean hit, an unavailable dependency graph, a build with no
  `compiler-artifact` message) writes a warning and neither fails nor
  deletes, in both job classes;
- a prefix that fails validation deletes nothing;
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
`CacheState.from_environment` is a prefix of the key. `prerelease` and
`release` use keys from their last `main` runs before pull request 1 to
verify the format, with an empty key input. The file records the rust-cache
commit; a test asserts it equals `VERIFIED_RUST_CACHE_COMMIT`. The
`shared-key` form is tested against the Technical Notes format only, since no
step sets one yet.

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
  `--cargo-message-format json-render-diagnostics` for `nextest run` and
  `llvm-cov nextest`;
- the exact argv of `cargo +nightly pup` from `cwd` `cli`, with neither
  `--manifest-path` nor `--target-dir` rendered;
- it keeps `+toolchain`, `cwd`, `environment`, `pty`, `hide` and `warn`;
- the echo, parametrised over `hide` `None`, `"out"` and `True` and over
  `pty`: non-JSON lines reach the terminal as they arrive unless `hide`
  suppresses them, and `result.stdout` always holds the unfiltered stream;
- a failing guarded call still echoes its output, is handed to the guard,
  and then raises `UnexpectedExit` unless the caller passed `warn=True`;
- with an injected recording guard: a guarded call is inspected with the
  right `GuardedBuild` (command, effective environment, resolved target
  directory, captured output); nothing is inspected when no guard is
  injected and the cache variables are unset; `nextest list` and
  `public-api` are never inspected;
- a `StaleCacheEntryFound` from the guard becomes `Exit` with the job-facing
  message;
- with `GH_TOKEN` and `GITHUB_TOKEN` set in `os.environ` and passed in
  `environment`, the environment cargo runs in holds neither, for guarded
  and unguarded calls alike, while every other variable reaches it;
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


class CacheEntries(Protocol):
    def on_main(self, prefix: JobCachePrefix) -> list[CacheEntry]: ...
    def delete(self, entry: CacheEntry) -> None: ...


class StaleCacheEntryFound(Exception): ...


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

`CacheState.from_environment` reads `ACCELERATOR_RUST_CACHE_HIT`,
`ACCELERATOR_RUST_CACHE_KEY`, `GITHUB_JOB`, `GITHUB_REF`, `RUNNER_OS` and
`RUNNER_ARCH`, converting the runner values to the spelling rust-cache writes
in the key; a job outside `RUST_CACHE_JOBS` is an incomplete state
(Decision 18), never defaulted to a class. `RecompiledCrates.from_build`
keeps `compiler-artifact` messages with `fresh: false` whose `package_id`
starts with `registry+`, `git+` or `sparse+`. It reads each line after
stripping a trailing `\r` and leading terminal control sequences. It then
drops every crate that depends on a path crate with `fresh: false` in the
same build, found in one reverse-dependency traversal from those path
crates. The dependency graph is loaded through the injected loader only when
a third-party recompile is found, and is cached for the process. The loader
is a new `resolved_dependencies()` in `tasks/shared/cargo_metadata.py`, which
uses the module's existing `--format-version 1 --locked --manifest-path`
flags. `CacheGuard.inspect` skips a build whose target directory lies outside
`CACHED_TARGET_DIRECTORIES`, logs the prefix, logs the `main` listing count
(Decision 19), and carries out `verdict(...)` through `CacheEntries` and a
`JobReport` that writes `::warning title=…::…` or `::error title=…::…`
annotations and appends a line to `$GITHUB_STEP_SUMMARY`. The release-path
warning carries Decision 20's explanation. A test or check
job on `main` raises `StaleCacheEntryFound`, carrying the crates and the
deleted entries, after deleting. Faults follow Decision 18.
`CacheGuard.for_ci` returns `None` when `CacheState.from_environment` does,
and otherwise wires the real `GhActionsCache`, `JobReport` and
`resolved_dependencies`.

#### 4. The cache client

**File**: `tasks/shared/github_actions_cache.py` (new)
**Changes**: `GhActionsCache(run=run_gh)` in the shape of
`tasks/shared/vendor/pin_guard/github_issues.py:32-62`, raising
`CacheDeletionError`, with a not-found answer to `gh cache delete` counted as
deleted. It keeps only entries whose `ref` is `refs/heads/main` and whose key
starts with the prefix.

#### 5. The helper

**File**: `tasks/shared/cargo.py` (new)
**Changes**:

```python
class MessageFormat(StrEnum):
    CARGO = "--message-format=json-render-diagnostics"
    FORWARDED = "--cargo-message-format json-render-diagnostics"


@dataclasses.dataclass(frozen=True)
class CargoCommand:
    subcommand: tuple[str, ...]
    arguments: tuple[str, ...] = ()
    toolchain: str | None = None
    builds_into: Path | None = None
    manifest: Path | None = CLI_WORKSPACE_CARGO_TOML

    def argv(self) -> tuple[str, ...]: ...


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
passthrough. Cargo runs in `os.environ` overlaid with `environment`, minus
`GH_TOKEN` and `GITHUB_TOKEN`, passed with invoke's `replace_env=True` so
neither token reaches cargo's child processes (Decision 14). `argv` renders
`--manifest-path` only when `manifest` is set (`cargo pup` runs by `cwd` and
sets it to `None`), and never renders `builds_into`. Every compiling call passes
through `run_cargo`. A guarded call gets the message-format flag
`MESSAGE_FORMATS` gives its subcommand, and runs with `warn=True` internally and
a line-filtering `out_stream`. That stream echoes non-JSON lines as they arrive
unless `hide` suppresses stdout, while `Result.stdout` keeps the unfiltered
stream. The call is then handed to the guard, `guard` or else
`CacheGuard.for_ci(os.environ)`, as a `GuardedBuild`. A `StaleCacheEntryFound`
becomes `Exit`, and a failed command then raises `UnexpectedExit` unless the
caller passed `warn=True`.

### Success Criteria

#### Automated Verification

- [ ] Each new test fails before its code and passes after:
      `mise run test:unit:tasks --filter "cargo or cache"`
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] Full suite: `mise run`

#### Manual Verification

- [ ] Fixture keys in `keys.toml` are copied verbatim from pull request 1's
      run logs (read-only `gh run view --log`).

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
diagnose the dirty crate with `cargo build -v` (`Dirty` lines).

**File**: `tasks/CLAUDE.md`
**Changes**: one line pointing to that section: every compiling cargo call
goes through `tasks/shared/cargo.py`.

### Success Criteria

#### Automated Verification

- [ ] Case (f) fails before the migration and passes after:
      `mise run test:unit:tasks --filter rust_cache`
- [ ] The cargo lanes still behave: `mise run test:unit:cli`,
      `mise run test:unit:visualiser`, `mise run lint:cli:check`,
      `mise run pup:check`, `mise run public-api:check`
- [ ] Full suite: `mise run`

#### Manual Verification

- [ ] `mise run build:cli:dev` output shows rendered diagnostics and
      `Compiling` lines but no JSON.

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
  and `ACCELERATOR_RUST_CACHE_KEY` from exactly the rust-cache `key` input to
  `$GITHUB_ENV`;
- a test checks that `RELEASE_PATH_JOBS` equals the rust-cache jobs whose
  task closure reaches `prerelease:prepare` or `release:prepare`, and that
  `CACHED_TARGET_DIRECTORIES` matches the rust-cache `workspaces` targets;
- **(h)** each of the ten jobs has `actions: write`;
- **(i)** each step that runs the guard (Decision 10) has `GH_TOKEN` set to
  exactly
  `${{ github.ref == 'refs/heads/main' && secrets.GITHUB_TOKEN || '' }}`, so
  the token is present on `main` runs only (Decision 14);
- **(j)** no step's effective environment (workflow, job and step `env:`
  blocks) holds both `ACCELERATOR_RELEASE_SECRET_KEY` and `GH_TOKEN`. This
  case goes beyond requirement 7's list (user decision after plan
  review 1).

**File**: `tests/unit/tasks/mise_task_graph.py`,
`tests/unit/tasks/test_mise_task_graph.py`
**Changes**: `reaches_run_cargo(task)`, the call graph of Decision 10. Tests:
`prerelease:prepare` and `release:prepare` reach it through
`build.server_cross_compile`; `prerelease:sign`, `release:sign` and both
finalise tasks do not; and, over `tmp_path` modules, a reach through a
same-module call, an imported name, a module attribute and a function
passed as a value, and no reach through an import alone.

Fixtures: the hand-over step removed from `test-e2e`; a hand-over whose key
differs from the rust-cache key in `release`; `actions: write` dropped from
`check-attribution`; for (i), `GH_TOKEN` dropped from "Run unit tests",
dropped from a step that reaches the helper only through a mise `depends`
edge, and set to plain `${{ secrets.GITHUB_TOKEN }}` on "Run unit tests";
for (j), `GH_TOKEN` added to "Sign prerelease". Fixture (a) from Phase 2
changes the hand-over value together with the `key` input, so it still
breaks only case (a).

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
jobs run only on pushes to `main`. The sign steps get no token, and the
finalise steps keep theirs unchanged.

### Success Criteria

#### Automated Verification

- [ ] Cases (g) to (i) fail before the workflow change and pass after;
      case (j) passes on both, and its fixture fails until the rule exists:
      `mise run test:unit:tasks --filter "rust_cache or workflows"`
- [ ] `mise run check`
- [ ] Full suite: `mise run`

#### Manual Verification

- [ ] Every job on pull request 2's first run passes, its log shows the
      guard's prefix line, and that prefix is a prefix of the key in the
      job's rust-cache log. `GH_TOKEN` is empty in every step there, and the
      guard makes no `gh` call.

---

## Phase 8: Prove the guard and merge pull request 2 (manual)

### Overview

The temporary probe and the first `main` run. Pull request 2 does not merge
while the Actions cache is read-only.

### Steps

1. **[needs confirmation]** Push and raise pull request 2.
2. Record the expected warning jobs in pull request 2's description, worked
   out from the helper's guarded calls with no skip rule covering them:
   `test-unit` and `test-integration` (both OS legs), `test-e2e` (both legs),
   `test-visual-regression`, `check-visualiser-server`, `check-cli` and
   `check-architecture` (`pup:check`). `check-attribution` makes no guarded
   call and is not expected to warn. On a pull request the guard warns
   without the job token, which those runs never carry. Re-derive this list
   from the code at the time; this list is the plan's expectation, not the
   record.
3. Before the probe, confirm (read-only) that pull request 2's latest
   non-probe run saved an entry for every job, or re-run it
   (**[needs confirmation]**) until each job's rust-cache log shows
   `full match: true`. The probe's evidence must come from an exact hit on
   an entry built without the probe.
4. **[needs confirmation]** Push a temporary commit that sets
   `RUSTFLAGS="--cfg cargo_cache_guard_probe"` in the environment `run_cargo`
   passes to every guarded call. The workflow test fails on it by case (d),
   as expected. So that this failure cannot stop `test:unit:cli` in the same
   job before its guarded build finishes, the same commit runs "Run unit
   tests" with mise's continue-on-error option. RUSTFLAGS is invisible to the
   key, so the probe run restores the clean entry as an exact hit. Never
   re-run a probe run whose rust-cache step missed: it saves probe-built
   entries, and a re-run of it would show no warnings.
5. Check (read-only), on the probe run or an exact-hit re-run of it, that each
   job's rust-cache log shows `full match: true`, that each expected warning
   job's guarded build ran to completion, and that the jobs writing the guard's
   warning annotation and job-summary line are exactly the expected warning
   jobs. Check also that nothing was deleted. Record the run ID and the warning
   jobs in pull request 2.
6. **[needs confirmation]** Remove the probe commit and force-push.
7. Confirm (read-only) that the CI run for the new head of pull request 2 is
   green and that `rg cargo_cache_guard_probe tasks/ .github/` finds
   nothing; then, **[needs confirmation]**, merge pull request 2.
8. On the first `main` run after the merge (read-only): in each job, the
   logged prefix is a prefix of the key in its rust-cache log, and the guard
   logs its read-only listing count with the job token. Record in pull
   request 2.

### Success Criteria

#### Manual Verification

- [ ] The warning jobs on the probe run equal the recorded expected
      warning jobs.
- [ ] The merged head carries no probe.
- [ ] The first `main` run's prefixes and listing counts are recorded.
- [ ] The follow-up checks (first `release` run, first tool-pin bump) are
      noted on the work item when they happen.

---

## Testing Strategy

### Unit Tests

- Key input: derived expectations, empty fragments, unrelated-line
  stability, pin-change sensitivity, and a manifest hash that ignores the
  workspace version but follows each of its three sections.
- Workflow and task rules: the real repository passes; each fixture reports
  exactly its rule, for all ten rules, with `prerelease` and `release`
  covered by fixtures for (a) to (e).
- Guard: every case of requirement 8, the faults of Decision 18, the pty
  stream, the prefix built from real runner environments against real keys,
  the stub `gh` client, and the unguarded-call list.
- Helper: the hand-over from `run_cargo` to an injected guard, the echo over
  `hide` and `pty`, a failing guarded call, and the job token kept out of
  cargo's environment.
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
