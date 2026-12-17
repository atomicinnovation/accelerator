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
last_updated: "2026-12-17T13:56:07+00:00"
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
  `key: ${{ hashFiles('cli/Cargo.toml') }}${{ steps.cache-pins.outputs.fragment }}`,
  fed by a `cache-pins` step that prints only that job's pins.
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
  plus `actions: write`; every step that runs the guard carries
  `GH_TOKEN: ${{ github.token }}`.
- The workflow test also enforces cases (f) to (i).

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

1. **Pin-fragment entry point.** A module, `tasks/shared/cache_pins.py`, run
   as `uv run --frozen python -m tasks.shared.cache_pins "$GITHUB_JOB"`, prints
   `fragment=<value>` and the step appends it to `$GITHUB_OUTPUT`. No mise
   task, no invoke registration. `uv run` is used because importing
   `tasks.shared` imports `tasks/__init__.py`, which needs the project's
   Python dependencies.
2. **Pin-fragment format.** Empty when the job depends on no pin; otherwise
   `-<tool>-<version>` per pin, in table order, for example
   `-cargo-pup-0.1.8-cargo-public-api-0.52.0`. The leading hyphen lets the key
   input be the manifest hash followed directly by the fragment.
3. **Pin sources are read as text, not imported.** `tasks/shared/rust.py`
   is read with `ast` (module-level string assignments), `mise.toml` and
   `uv.lock` with `tomllib`. The tests can then change an unrelated line in a
   copy and check that no fragment changes.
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
   counts as `RUSTFLAGS`, because it is the `RUSTFLAGS` the wrapper applies. A
   test checks the fixture records the `mise.toml` cargo-llvm-cov version, so a
   pin bump forces a re-capture. This keeps the named exception
   (`test:unit:cli`, `RUSTFLAGS`) tied to what the task really does rather than
   to a literal that never appears.
9. **Where the guard gets its inputs.** A step straight after rust-cache,
   "Hand the cache state to the cargo guard", appends
   `ACCELERATOR_RUST_CACHE_HIT=${{ steps.rust-cache.outputs.cache-hit }}` and
   `ACCELERATOR_RUST_CACHE_KEY=<the rust-cache key input>` to `$GITHUB_ENV`.
   Neither name starts with a hashed prefix. Case (g) checks that this step
   exists and that its key value equals the rust-cache `key` input. The guard
   is idle when `ACCELERATOR_RUST_CACHE_HIT` is unset, so locally.
10. **Which steps run the guard (cases g and i).** A step runs the guard when
    it is after the rust-cache step and its `mise run` task closure (mise
    `depends` edges) reaches a task whose `invoke` module imports
    `tasks.shared.cargo`, directly or through other `tasks` modules. Module
    granularity makes the sign steps of `prerelease` and `release` count (they
    share `tasks/release.py` with the prepare tasks), so they also get the job
    token. That token is already in the prepare and finalise steps of the same
    jobs; the signing secret stays scoped to the sign steps.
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
    (the release-guard directory lies inside `cli/target`). A build's target
    directory is its `--target-dir`, else `CARGO_TARGET_DIR` in its
    environment, else the workspace's `target`.
13. **The pin-fragment tests ship in pull request 1**, beside the module they
    test. Requirement 9 lists requirement 8 under pull request 2, but the
    repository's TDD rule forbids shipping the step's code without its tests.
    Pull request 2 keeps every other part of requirement 8.
14. **Permissions.** The eight jobs that declare none get
    `permissions: { contents: read, actions: write }`; `prerelease` and
    `release` add `actions: write` to their existing set. No job step uses the
    token beyond checkout, mise-action and the guard; the first pull request 2
    run confirms all ten jobs still pass.
15. **`notices:update`** runs in the patch-removal phase, and its output is
    committed with the lockfile change.
16. **`cargo public-api` output location** cannot be shown statically. Phase 4
    checks it on pull request 1's first exact-hit re-run (see there).

## Implementation Approach

Pull request 1 is three code phases and a manual phase. Pull request 2 is
three code phases (helper first, then moving tasks onto it, then turning the
guard on) and a manual phase. Each code phase is test-first and leaves
`mise run` green, so each could merge on its own.

Within the workflow test, a rules module
(`tests/unit/tasks/rust_cache_rules.py`) returns a list of `Violation`s, each
tagged with a `RustCacheRule` member (`MANIFEST_HASH_FIRST`,
`HASHED_VARIABLE_SET_LATE`, `TOOLCHAIN_INSTALLED_LATE`,
`FINGERPRINT_VARIABLE_IN_TASK`, `UNVERIFIED_RUST_CACHE_COMMIT`,
`CARGO_CALL_OUTSIDE_HELPER`, `CACHE_HIT_NOT_HANDED_TO_GUARD`,
`CACHE_DELETION_NOT_PERMITTED`, `GUARD_WITHOUT_JOB_TOKEN`). The test asserts
the real repository yields none, and that each named fixture yields exactly
its own rule.

---

## Phase 1: The pin fragment (pull request 1)

### Overview

A tested module that prints one job's pin fragment, reading only that job's
pins.

### Changes Required

#### 1. Mise task graph test support

**File**: `tests/unit/tasks/rust_cache_rules.py` (new)
**Changes**: `MiseTaskGraph.load(mise_toml)` with `closure(task)` over
`depends` edges and `invoke_module(task)` from `run = "invoke <module>.<task>"`
lines; `tasks_run_by(job)` from a workflow job's `mise run <task>` steps. Phase
2 adds the rules to this module.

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
- `main` prints `fragment=<value>` for the job named on the command line and
  fails for an unknown job.

#### 3. The module

**File**: `tasks/shared/cache_pins.py` (new)
**Changes**:

```python
@dataclasses.dataclass(frozen=True)
class Pin:
    tool: str
    version: str


@dataclasses.dataclass(frozen=True)
class PinSources:
    mise_toml: Path
    rust_pins: Path
    uv_lock: Path

    def cargo_pup(self) -> Pin: ...
    def cargo_public_api(self) -> Pin: ...
    def cargo_about(self) -> Pin: ...
    def cargo_llvm_cov(self) -> Pin: ...
    def cargo_zigbuild(self) -> Pin: ...
    def ziglang(self) -> Pin: ...


JOB_PINS: Mapping[str, Callable[[PinSources], tuple[Pin, ...]]] = {
    "test-unit": lambda pins: (pins.cargo_llvm_cov(),),
    "check-architecture": lambda pins: (
        pins.cargo_pup(),
        pins.cargo_public_api(),
    ),
    "check-attribution": lambda pins: (pins.cargo_about(),),
    "prerelease": lambda pins: (pins.cargo_zigbuild(), pins.ziglang()),
    "release": lambda pins: (pins.cargo_zigbuild(), pins.ziglang()),
}
RUST_CACHE_JOBS_WITHOUT_PINS = frozenset({...})


def pin_fragment(job: str, sources: PinSources) -> str:
    return "".join(
        f"-{pin.tool}-{pin.version}" for pin in _pins_of(job, sources)
    )
```

Each accessor reads only its own value, so a job's fragment never depends on
another line. An unknown job raises.

### Success Criteria

#### Automated Verification

- [ ] Pin-fragment tests pass:
      `mise run test:unit:tasks --filter cache_pins`
- [ ] Build-system checks pass: `mise run build-system:check`

#### Manual Verification

- [ ] `uv run --frozen python -m tasks.shared.cache_pins check-architecture`
      prints `fragment=-cargo-pup-0.1.8-cargo-public-api-0.52.0`.

---

## Phase 2: Key every rust-cache step on its stale-making inputs (pull request 1)

### Overview

Cases (a) to (e) of requirement 7, then the workflow changes of requirements 1
and 3 that turn them green.

### Changes Required

#### 1. Rules for cases (a) to (e)

**File**: `tests/unit/tasks/rust_cache_rules.py`
**Changes**: `rust_cache_violations(workflow, repository) -> list[Violation]`:

- **(a)** each rust-cache step's `key` input, or `shared-key` when set,
  starts with `${{ hashFiles('cli/Cargo.toml') }}`;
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

The `rust_cache_jobs` list (`test-unit`, `test-integration`, `test-e2e`,
`test-visual-regression`, `check-visualiser-server`, `check-cli`,
`check-architecture`, `check-attribution`, `prerelease`, `release`) is a
constant; a test checks it equals the set of jobs with a rust-cache step.

**File**: `tests/unit/tasks/fixtures/rust-cache/llvm-cov-show-env.txt` (new)
**Changes**: the real `cargo llvm-cov show-env --manifest-path cli/Cargo.toml`
output of 0.8.7, values replaced by placeholders, headed by the version.

#### 2. The workflow test

**File**: `tests/unit/tasks/test_rust_cache_workflow.py` (new)
**Changes**:

```python
def test_the_workflow_and_tasks_break_no_rust_cache_rule(wf, repository):
    assert rust_cache_violations(wf, repository) == []


@pytest.mark.parametrize(("fixture", "rule"), RULE_FIXTURES, ids=...)
def test_each_fixture_reports_only_the_rule_it_breaks(
    wf, repository, fixture, rule
):
    broken_wf, broken_repository = fixture(copy.deepcopy(wf), repository)

    assert {v.rule for v in rust_cache_violations(
        broken_wf, broken_repository
    )} == {rule}
```

Fixtures, each breaking one rule: (a) a `key` without the hash, and the hash
moved after the fragment, in `prerelease`; (b) `CARGO_INCREMENTAL` in a step
`env:` after rust-cache in `release`, and a `RUSTFLAGS` `$GITHUB_ENV` write
after it in `check-cli`; (c) the nightly step moved after rust-cache; (d) a
task module that sets `CARGO_PROFILE_DEV_DEBUG`, a `mise.toml` `[env]`
`RUSTFLAGS`, and the cargo-llvm-cov pin removed from `test-unit`'s fragment
table; (e) another 40-hex commit in `prerelease`. Source fixtures are written
into a `tmp_path` copy of the scanned files rather than the real tree.

Also a test that the `show-env` fixture's version equals the `mise.toml`
cargo-llvm-cov pin.

**File**: `tests/unit/tasks/test_workflows.py`
**Changes**: parametrise the two CPU-count tests over `test-unit` and
`test-integration` (test-first for the new step); assert
`check-architecture`'s rust-cache `workspaces` lists `cli` and `cli -> .pup`.

#### 3. The workflow

**File**: `.github/workflows/main.yml`
**Changes** in each of the ten jobs, after mise-action:

```yaml
      - name: Read this job's cache-key pins
        id: cache-pins
        run: uv run --frozen python -m tasks.shared.cache_pins "$GITHUB_JOB" >> "$GITHUB_OUTPUT"

      - name: Cache cargo build
        id: rust-cache
        uses: Swatinem/rust-cache@c19371144df3bb44fab255c43d04cbc2ab54d1c4
        with:
          key: ${{ hashFiles('cli/Cargo.toml') }}${{ steps.cache-pins.outputs.fragment }}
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
4. **[needs confirmation]** Run the purge with the user-provided token:
   `gh cache delete <id>` for every `v0-rust` entry on `refs/heads/main` in
   the step 1 list. Then confirm with `gh cache list --ref refs/heads/main`
   that none of the recorded IDs remains.
5. Check the first run of pull request 1 (read-only): every job's rust-cache
   log shows a key starting `v0-rust-<hash of cli/Cargo.toml>`, the stable
   rustc in its toolchain list, and nightly in `check-architecture`; every
   `test-unit` leg logs `host:cpu-counts`.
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
    the manifest-hash segment. Record these in pull request 1.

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

**File**: `tests/unit/tasks/shared/test_cargo_cache_guard.py` (new)
**Changes**: drive `CacheGuard` with fixture cargo JSON (variants derived from
`tests/unit/tasks/fixtures/coverage/cargo-units.jsonl`, as
`test_instrumented_build.py:17-59` does), fixture `cargo metadata` resolve
graphs (dict builders, as `test_crate_dependencies.py:19-70`), a fake
`CacheEntries` and a recording `JobReport`. One test per case: no exact hit;
exact hit, no recompile; pull-request warning; `main` failure with deletion;
release-path warning with deletion; failed deletion in a test or check job
(error naming the entries) and in a release-path job (warning); the
out-of-cache rule; the path-dependency rule. Deletion tests assert exactly the
entries with the job cache prefix are deleted; the no-hit and clean-hit tests
assert no annotation, no summary line and no deletion. Plus: the prefix is
logged on every CI call whatever the hit state, the read-only listing count is
logged on `main`, and nothing at all happens when
`ACCELERATOR_RUST_CACHE_HIT` is unset.

**File**: `tests/unit/tasks/shared/test_job_cache_prefix.py` (new)
**Changes**: for each fixture key in
`tests/unit/tasks/fixtures/rust-cache/keys.toml` (real primary keys copied
from pull request 1's rust-cache logs, each stored with its `key` input, job
id, OS and arch), the prefix built from those inputs is a prefix of the key.
`prerelease` and `release` use keys from their last `main` runs before pull
request 1 to verify the format, with an empty key input. The file records the
rust-cache commit; a test asserts it equals `VERIFIED_RUST_CACHE_COMMIT`. The
`shared-key` form is tested against the Technical Notes format only, since no
step sets one yet.

**File**: `tests/unit/tasks/shared/test_github_actions_cache.py` (new)
**Changes**: drive `GhActionsCache` against a stub `gh` placed first on `PATH`
in `tmp_path`, which writes each argument on its own line to a log and prints
canned JSON. Assert the listing argv
(`cache list --ref refs/heads/main --key <prefix> --limit 1000 --json id,key,ref`),
one `cache delete <id>` per matching entry, a failed delete raising
`CacheDeletionError` that names the entry, and that an entry with the same
prefix on a pull-request ref is not deleted.

#### 2. Helper tests

**File**: `tests/unit/tasks/shared/test_cargo.py` (new)
**Changes**: with invoke's `MockContext`, assert the helper adds
`--message-format=json-render-diagnostics` before any `--` separator for
`build`, `check`, `clippy`, `test`, `zigbuild` and `pup`, and
`--cargo-message-format json-render-diagnostics` for `nextest run` and
`llvm-cov nextest`; keeps `+toolchain`, `cwd`, `env`, `pty`, `hide` and `warn`;
echoes non-JSON stdout lines and keeps the full stdout on the result; runs an
unguarded call unchanged; and that `UNGUARDED_CALLS` equals exactly
`{"nextest list": ..., "public-api": ...}` with their reasons, so adding to it
is a reviewed test change.

#### 3. The guard

**File**: `tasks/shared/cargo_cache_guard.py` (new)
**Changes**:

```python
class JobClass(enum.Enum):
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
class RecompiledCrates:
    package_ids: tuple[str, ...]

    @classmethod
    def from_build(
        cls, messages: str, dependencies: DependencyGraph
    ) -> RecompiledCrates: ...


class CacheEntries(Protocol):
    def on_main(self, prefix: JobCachePrefix) -> list[CacheEntry]: ...
    def delete(self, entry: CacheEntry) -> None: ...


class CacheGuard:
    def inspect(self, build: GuardedBuild) -> None: ...
```

`RecompiledCrates.from_build` keeps `compiler-artifact` messages with
`fresh: false` whose `package_id` starts with `registry+`, `git+` or
`sparse+`, then drops any whose dependency closure contains a path crate that
also has `fresh: false` in the same build. `DependencyGraph` loads lazily from
`cargo metadata --format-version 1` (with dependencies) only when a
third-party recompile is found. `CacheGuard.inspect` skips a build whose target
directory lies outside `CACHED_TARGET_DIRECTORIES`, logs the prefix, logs the
`main` listing count, and acts by ref and job class through a `JobReport`
that writes `::warning title=…::…` or `::error title=…::…` annotations and
appends a line to `$GITHUB_STEP_SUMMARY`. A test or check job on `main` ends
in `Exit` after deleting.

#### 4. The cache client

**File**: `tasks/shared/github_actions_cache.py` (new)
**Changes**: `GhActionsCache(run=run_gh)` in the shape of
`tasks/shared/vendor/pin_guard/github_issues.py:32-62`, raising
`CacheDeletionError`. It keeps only entries whose `ref` is
`refs/heads/main` and whose key starts with the prefix.

#### 5. The helper

**File**: `tasks/shared/cargo.py` (new)
**Changes**:

```python
@dataclasses.dataclass(frozen=True)
class CargoCommand:
    subcommand: tuple[str, ...]
    arguments: tuple[str, ...] = ()
    toolchain: str | None = None
    target_dir: Path | None = None
    manifest: Path = CLI_WORKSPACE_CARGO_TOML

    def argv(self) -> tuple[str, ...]: ...


UNGUARDED_CALLS: Mapping[str, str] = {
    "nextest list": (
        "its stdout must be the one JSON document nextest prints for the "
        "listing, so cargo's messages cannot share it"
    ),
    "public-api": (
        "its stdout is the rendered API compared byte for byte with the "
        "snapshot, and it passes no message format to its rustdoc build"
    ),
}


def run_cargo(
    context: Context,
    command: CargoCommand,
    *,
    environment: Mapping[str, str] | None = None,
    **run_options: Any,
) -> Result: ...
```

Every compiling call passes through `run_cargo`: guarded calls get the
message-format flag and a stdout echo that drops cargo's JSON lines, then the
guard inspects the result when `CacheState.from_environment(os.environ)` is
not `None`.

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
fixture adds a module running `cargo check` through `context.run`. The rule
fails on the current tree, listing each call below.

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
| `cargo pup` | `tasks/pup.py:18-22` | `run_cargo` with `target_dir=CLI_DIR / ".pup"`, `cwd` kept |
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
unguarded call, and that the workflow test enforces it.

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

Cases (g) to (i), then the workflow changes that hand the guard its inputs
and token.

### Changes Required

#### 1. Rules and fixtures

**File**: `tests/unit/tasks/rust_cache_rules.py`,
`tests/unit/tasks/test_rust_cache_workflow.py`
**Changes**:

- **(g)** each rust-cache job has, after rust-cache and before the first step
  that runs the guard (Decision 10), a step writing
  `ACCELERATOR_RUST_CACHE_HIT=${{ steps.rust-cache.outputs.cache-hit }}` and
  `ACCELERATOR_RUST_CACHE_KEY=` followed by exactly the rust-cache `key`
  input to `$GITHUB_ENV`;
- **(h)** each of the ten jobs has `actions: write`;
- **(i)** each step that runs the guard has `GH_TOKEN` set to
  `${{ github.token }}` or `${{ secrets.GITHUB_TOKEN }}`.

Fixtures: the hand-over step removed from `test-e2e`; a hand-over whose key
differs from the rust-cache key in `release`; `actions: write` dropped from
`check-attribution`; `GH_TOKEN` dropped from "Run unit tests".

#### 2. The workflow

**File**: `.github/workflows/main.yml`
**Changes**:

```yaml
      - name: Hand the cache state to the cargo guard
        run: |
          echo "ACCELERATOR_RUST_CACHE_HIT=${{ steps.rust-cache.outputs.cache-hit }}" >> "$GITHUB_ENV"
          echo "ACCELERATOR_RUST_CACHE_KEY=${{ hashFiles('cli/Cargo.toml') }}${{ steps.cache-pins.outputs.fragment }}" >> "$GITHUB_ENV"
```

in all ten jobs, `permissions` per Decision 14, and
`env: { GH_TOKEN: ${{ github.token }} }` on every step that runs the guard
(the prepare and finalise steps already pass `secrets.GITHUB_TOKEN`).

### Success Criteria

#### Automated Verification

- [ ] Cases (g) to (i) fail before the workflow change and pass after:
      `mise run test:unit:tasks --filter "rust_cache or workflows"`
- [ ] `mise run check`
- [ ] Full suite: `mise run`

#### Manual Verification

- [ ] Every job on pull request 2's first run passes, and its log shows the
      guard's prefix line.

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
   call and is not expected to warn. Re-derive this list from the code at the
   time; this list is the plan's expectation, not the record.
3. **[needs confirmation]** Push a temporary commit that sets
   `RUSTFLAGS="--cfg cargo_cache_guard_probe"` in the environment `run_cargo`
   passes to every guarded call. The workflow test fails on it by case (d),
   as expected.
4. **[needs confirmation]** Re-run that commit's run once its entries are
   saved, so every job restores an exact hit.
5. Check (read-only) that the jobs writing the guard's warning annotation and
   job-summary line are exactly the expected warning jobs, and that nothing
   was deleted. Record the re-run ID and the warning jobs in pull request 2.
6. **[needs confirmation]** Remove the probe commit and force-push.
7. **[needs confirmation]** Merge pull request 2.
8. On the first `main` run after the merge (read-only): in each job, the
   logged prefix is a prefix of the key in its rust-cache log, and the guard
   logs its read-only listing count with the job token. Record in pull
   request 2.

### Success Criteria

#### Manual Verification

- [ ] The warning jobs on the probe re-run equal the recorded expected
      warning jobs.
- [ ] The first `main` run's prefixes and listing counts are recorded.
- [ ] The follow-up checks (first `release` run, first tool-pin bump) are
      noted on the work item when they happen.

---

## Testing Strategy

### Unit Tests

- Pin fragment: derived expectations, empty fragments, unrelated-line
  stability, pin-change sensitivity.
- Workflow and task rules: the real repository passes; each fixture reports
  exactly its rule, for all nine rules, with `prerelease` and `release`
  covered by fixtures for (a) to (e).
- Guard: every case of requirement 8, the prefix against real keys, the stub
  `gh` client, and the unguarded-call list.

### Integration Tests

- The existing cargo lanes (`test:unit:cli`, `test:unit:visualiser`,
  `test:integration:visualiser`, `pup:check`, `public-api:check`,
  `build:cli:fixture-size`) run through the helper unchanged in behaviour.

### Manual Testing Steps

1. Pull request 1's first run and exact-hit re-runs (Phase 4).
2. The probe re-run on pull request 2 (Phase 8).
3. The first `main` runs after each merge.

## Performance Considerations

- The guard adds one `gh cache list` per guarded call on `main` and one
  `cargo metadata` only when a third-party recompile is found.
- The pin step adds a `uv run` before rust-cache; it reuses the environment
  mise-action prepared, and later steps would sync it anyway.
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
