---
type: "plan"
id: "2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling"
title: "Dependency-Pinning Convention for the Build Tooling Implementation Plan"
date: "2026-12-29T23:24:30+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "PP-1111"
parent: "work-item:PP-1111"
derived_from: ["codebase-research:2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling"]
tags: ["build-system", "dependencies", "uv", "dependabot"]
revision: "dc313b152ed27010d490289e89e93ec0a7851b7d"
repository: "accelerator"
last_updated: "2026-12-29T23:24:30+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Dependency-Pinning Convention for the Build Tooling Implementation Plan

## Overview

Make the Python build tooling follow the five agreed pinning rules: CI refuses
a `uv.lock` that no longer matches `pyproject.toml`, every requirement takes a
tested floor and a next-major ceiling unless an exact pin is backed by a check,
the convention is written down once, and Dependabot proposes one update per
pull request, with in-range updates merged on green CI and every other update
left for a person.

## Current State Analysis

From `meta/research/codebase/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling.md`:

- Nothing checks the lock. Installs use `--frozen` (`mise.toml:56`,
  `tasks/deps.py:32`, ten `uv run --frozen` sites in `.github/workflows/main.yml`),
  while 21 `uv run` calls under `tasks/` (ruff, pyrefly, pytest and others)
  carry no flag and re-lock silently on a drifted tree.
- `uv lock --check` fails on any edit to a requirement, because `uv.lock`
  records each specifier under `[package.metadata.requires-dev]`. With
  `UV_FROZEN=1` in the environment, `uv lock --check` passes on a drifted tree
  and `uv lock` does nothing (both probed on a scratch copy).
- Five floors sit below anything tested (`invoke`, `pathspec`, `psutil`,
  `rich`, `pytest`), most requirements have no ceiling, and `pyyaml` is
  declared in both groups.
- Of the six `==` pins, `pydantic` (byte-for-byte serialisation goldens),
  `ruff` and `pyrefly` (their lint, format and type lanes) have a check that
  notices a version move; `pyyaml`, `httpx` and `cryptography` do not, and no
  security review exists for them. The live `httpx` fetch and `cryptography`
  signature check run only in the push-only `assemble-runtime` job.
- Dependabot security updates are on, "Allow auto-merge" is on, and the
  `main` ruleset requires a pull request (zero approvals) and the "CI passed"
  check, without requiring branches to be up to date. There is no
  `.github/dependabot.yml`.
- The only pin-convention prose is `tasks/README.md:285-363` (Cargo VCS pins)
  and `tasks/CLAUDE.md:3-4` (ruff and pyrefly exact).

## Desired End State

- `mise run lint:uv-lock:check` fails with uv's "needs to be updated" message
  whenever `uv.lock` does not match `pyproject.toml`, whatever `UV_FROZEN` is
  set to; it is part of `build-system:check`, so CI's `check-build-system` job
  and "CI passed" fail on drift. No `uv run` under `tasks/` can re-lock.
- Every requirement in `pyproject.toml` is `>=<locked>,<<next breaking
  release>` or an `==` pin whose comment names the check that depends on the
  exact version; `pyyaml` is declared once; `uv.lock` resolves the same
  versions as before.
- `tests/unit/tasks/test_python_dependency_pins.py` holds `pyproject.toml` to
  that shape against `uv.lock` (an optional guardrail; see Phase 3).
- `tasks/README.md` has a "Python build-dependency pins" section stating the
  five rules, the meaning of "tested", what counts as an in-range update, the
  drift check, the update mechanism, the repository settings it relies on and
  how to recover when it stalls; `pyproject.toml` and `tasks/CLAUDE.md` point
  to it.
- `.github/dependabot.yml` asks for `uv` version updates at `/`, one pull
  request at a time, raising floors, after a seven-day cooldown.
- `.github/workflows/dependency-update.yml` withdraws auto-merge on every push
  to a Dependabot pull request, classifies the update without a write token
  when Dependabot pushed it, and re-enables auto-merge, bound to the head
  commit, only on an explicit in-range verdict.

### Key Discoveries:

- Lint gate pattern: `tasks/lint/git_tokens.py:29-56`, its tests
  `tests/unit/tasks/test_git_tokens.py`, registration at `tasks/lint/__init__.py`,
  `tasks/__init__.py:99-119`, `mise.toml:757-769,923`, and the wiring guard
  `_BUILD_SYSTEM_CHECK_GATES` at `tests/unit/tasks/test_mise.py:50-56`.
- Manifest-test pattern: `tests/unit/tasks/test_vcs_pin_lockstep.py:39-144`
  (`tomllib` reads, specifier-shape assertions, `_comment_above`).
- invoke's `Exit` keeps its text in `.message`; `str(exit)` is empty, so tests
  assert on `.message` and `.code`.
- The first `[[package]]` in `uv.lock` is the virtual project root, with no
  `version`.
- Every exception under `tasks/` ends in `Error`; ruff's N818 enforces it.
- Every workflow is held to repository-wide guards: actions pinned to a
  commit and the mise floor (`tests/unit/tasks/test_workflows.py:739-770`),
  plus the per-workflow rules in `tests/unit/tasks/cpu_count_report_rules.py`
  and `tests/unit/tasks/test_job_token_workflow.py`.
- A pull request merged by auto-merge enabled with `GITHUB_TOKEN` does not
  start the `push` pipeline on `main`; the next push does.

## What We're NOT Doing

- Updating any dependency. Floors move to the versions already locked.
- Removing `rich`, which nothing imports (left as `>=15.0.0,<16`; removal is a
  separate decision).
- Changing `mise.toml` tool pins, Cargo or npm manifests, or bringing them
  under the update mechanism.
- Changing Dependabot security updates, which stay on for every ecosystem.
- Changing `[tool.uv]`, including `prerelease = "allow"`.
- Changing the `main` ruleset; one open update at a time replaces "require
  branches to be up to date".
- Starting Phase 3 before PP-1104 (PR #371) merges; Phase 3 rebases onto it.

## Implementation Approach

Each phase merges on its own and leaves `main` green. The drift check lands
first, so every later change to `pyproject.toml`, including the rewrite and
every automated update, is checked by it. The domain — a version, a declared
requirement, a locked package, and a dependency update with its verdict —
lives in `tasks/shared/python_requirements.py` and
`tasks/shared/dependency_update.py`, driven by unit tests. Workflow and configuration files are driven by parser
tests in the style of `tests/unit/tasks/test_workflows.py`.

Decisions passed back to the user; the plan proceeds on the planned answer
unless told otherwise:

- `pyyaml`, `httpx` and `cryptography` take the range form (planned) or stay
  exact (Phase 3).
- The conformance test is wanted (planned) (Phase 3).
- Build-group packages, which run in the release and signing jobs, merge
  automatically when in range (planned), or only `dev`-group updates do
  (Phase 5).
- Combined states from two merges against the same `main` are accepted as a
  documented residual risk (planned), or the ruleset requires branches to be
  up to date (Phase 5).
- In-range Dependabot security updates merge automatically without the
  cooldown (planned), or a token that can read Dependabot alerts lets the
  classifier leave them for a person (Phase 5).

## Phase 1: The lock drift check

### Overview

Add `lint:uv-lock:check`, which runs `uv lock --check` with frozen mode off,
wire it into `build-system:check` and `lint:check`, and stop every `uv run`
under `tasks/` from re-locking.

### Changes Required:

#### 1. Red then green: the check task

**File**: `tests/unit/tasks/test_mise.py`
**Changes**: add `"lint:uv-lock:check"` to `_BUILD_SYSTEM_CHECK_GATES`; the two
parametrised wiring tests fail.

**File**: `tests/unit/tasks/test_uv_lock.py` (new), each test written before
the code that passes it:

```python
from unittest.mock import MagicMock

import pytest
from invoke import Context, Exit

from tasks.lint import uv_lock


def _context_exiting(code: int) -> MagicMock:
    context = MagicMock(spec=Context)
    context.run.return_value = MagicMock(exited=code)
    return context


def test_a_lock_that_no_longer_matches_the_manifest_fails_the_check():
    with pytest.raises(Exit) as raised:
        uv_lock.check(_context_exiting(1))
    assert raised.value.code == 1
    assert "uv lock" in raised.value.message


def test_a_matching_lock_passes_the_check():
    uv_lock.check(_context_exiting(0))


def test_the_check_asks_uv_whether_the_lock_would_change():
    context = _context_exiting(0)
    uv_lock.check(context)
    assert context.run.call_args.args[0] == "uv lock --check"
    context.cd.assert_called_once_with(str(repo_root()))


def test_the_check_runs_with_frozen_mode_off():
    context = _context_exiting(0)
    uv_lock.check(context)
    assert context.run.call_args.kwargs["env"] == {"UV_FROZEN": "false"}
```

(with `from tasks.shared.sources import repo_root`; a mutation to `uv lock`
without `--check`, which would rewrite the lock and pass, fails the third
test).

**File**: `tasks/lint/uv_lock.py` (new)

```python
"""Fail when ``uv.lock`` no longer matches ``pyproject.toml``."""

from invoke import Context, Exit, task

from tasks.shared.sources import repo_root

_FROZEN_MODE_OFF = {"UV_FROZEN": "false"}


@task
def check(context: Context) -> None:
    """Fail if ``uv.lock`` would change on a fresh resolution."""
    with context.cd(str(repo_root())):
        result = context.run(
            "uv lock --check", env=_FROZEN_MODE_OFF, warn=True, pty=False
        )
    if result.exited != 0:
        raise Exit(
            "uv.lock does not match pyproject.toml — run `uv lock` and "
            "commit the result",
            code=1,
        )
```

**Files**: `tasks/lint/__init__.py` (import and `__all__`), `tasks/__init__.py`
(`ns_lint.add_collection(Collection.from_module(lint.uv_lock))`), `mise.toml`:

```toml
[tasks."lint:uv-lock:check"]
description = "Fail when uv.lock no longer matches pyproject.toml (uv lock --check)"
depends = ["deps:install:python"]
run = "invoke lint.uv-lock.check"
```

and `"lint:uv-lock:check"` in `build-system:check.depends` and
`lint:check.depends`.

#### 2. Red then green: real uv detects drift

**File**: `tests/integration/tasks/test_uv_lock_drift.py` (new), in the
`test:integration:tasks` lane, which runs after `deps:install:python` so uv's
cache is warm: copy `pyproject.toml`, `uv.lock` and `README.md` into
`tmp_path`, tighten `semver`'s ceiling from `<4` to `<3.2` (still admitting
the locked 3.1.3, so a relock moves no version), run `uv lock --check` there
with `UV_FROZEN=false`, and assert a non-zero exit and "needs to be updated" in
the output; then run `uv lock` and assert `uv lock --check` exits 0. A second
test asserts the unedited copy passes. These pass against today's `uv` as soon
as written; they are the guard against a future `uv` pin bump changing what
`--check` compares.

#### 3. Red then green: no `uv run` re-locks

**File**: `tests/unit/tasks/test_frozen_uv_runs.py` (new):
`test_no_task_runs_uv_without_freezing_the_lock` scans every `.py` file under
`tasks/` for `uv run` not followed by `--frozen` and lists the offending
`file:line`s; it fails on the 21 occurrences today (20 calls and one
docstring).

**Files**: the 21 sites, among them `tasks/lint/build_system.py:13,26`,
`tasks/format/build_system.py:13,25`, `tasks/types/build_system.py:16`,
`tasks/test/unit.py:87,98,109` and `tasks/test/integration.py:116-249`
**Changes**: `uv run` becomes `uv run --frozen`, including the docstring in
`tasks/probe/claude_permissions.py`. Tests that assert those command strings
are updated in the same step.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:tasks --filter "uv_lock or gate_wired"`
- [x] `mise run test:integration:tasks --filter uv_lock_drift`
- [x] `mise run lint:uv-lock:check` passes on the committed tree, and with
  `UV_FROZEN=1` exported
- [x] `mise run build-system:check`
- [x] `mise run check`

#### Manual Verification:

- [x] On a drifted tree, `mise run build-system:check` fails and `uv.lock` is
  left unchanged afterwards (no lane re-locked it).
- [ ] A throwaway branch carrying a drifted `pyproject.toml` fails CI's
  `check-build-system` job and therefore "CI passed".

---

## Phase 2: The written convention

### Overview

State the convention once, beside the Cargo pin conventions, and point to it.

### Changes Required:

**File**: `tasks/README.md`
**Changes**: a new `### Python build-dependency pins` section after
"Library-backed VCS dependency pins" (before "Contract-suite filtering"),
following that section's rule, reason, enforcing-check structure:

- The five rules as agreed, with rule 1's meaning (the floor is tested, the
  ceiling is where compatibility stops being assumed) and the definition
  "tested means the suite has run green against that version".
- The floor is the version locked when it is set, and every in-range update
  raises it; a lock-only move of a direct dependency is therefore not a valid
  update.
- The ceiling is the next breaking release: the next major, or the next minor
  for a `0.x` package.
- Rule 3's exceptions carry an `# Exact pin: <check>: <reason>` comment, where
  `<check>` is a test path or a `mise` task that would notice the version
  moving.
- Enforcement: `lint:uv-lock:check` in `build-system:check`, run by CI's
  `check-build-system` job, and `uv run --frozen` everywhere under `tasks/`.
- How to add or change a dependency: edit `pyproject.toml`, run `uv lock`,
  commit both.

**File**: `tasks/CLAUDE.md:3-4`
**Changes**: replace only the ruff/pyrefly sentence with "Python build
dependencies follow `tasks/README.md#python-build-dependency-pins`." and keep
"Shared helpers live in `tasks/shared/`."

**File**: `pyproject.toml`
**Changes**: one comment above `[dependency-groups]`:
`# Pinning convention: tasks/README.md#python-build-dependency-pins`.

**File**: `tasks/README.md` "CI job → local command" table
**Changes**: add `check-build-system` → `mise run build-system:check`.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run check`
- [ ] The heading the pointers name exists:
  `grep -n "^### Python build-dependency pins" tasks/README.md`

#### Manual Verification:

- [ ] A reader can answer "how do I declare a new build dependency?" from the
  section alone.

---

## Phase 3: Declarations that follow the convention

### Overview

Model a declared requirement and the locked versions, hold `pyproject.toml`
to the convention with a test, then rewrite the requirements to pass it.
Rebase onto `main` after PR #371 merges first.

The conformance test (step 2) is a new guardrail offered as an option. If it is
declined, step 2 is dropped, step 3 is verified by the lock comparison and a
reading of the manifest, and the requirement model (step 1) moves to Phase 5,
its other consumer.

### Changes Required:

#### 1. Red then green: the requirement model

**File**: `tests/unit/tasks/shared/test_python_requirements.py` (new), then
`tasks/shared/python_requirements.py` (new). It is a dependency-free domain
module: its parsing is deliberately narrow and fails closed into
`UnrecognisedRequirement` rather than reaching for a general PEP 508 parser.

Tests, written one at a time before the code that passes each:

- `parse("invoke>=3.0.3,<4")` is a `RangedRequirement(name="invoke",
  floor="3.0.3", ceiling="4")`; so are `"invoke<4,>=3.0.3"` and
  `"invoke >= 3.0.3, < 4"`; `parse("Py_YAML==6.0.3").name == "py-yaml"`.
- `parse("pydantic==2.14.2")` is an `ExactRequirement`.
- `parse("psutil>=6")`, `parse("rich")` and `parse("x~=1.0")` are
  `UnrecognisedRequirement`s carrying the original text.
- `Version("3.10.0") > Version("3.9.0")`; `1.0.dev2 < 1.0.0a1 < 1.0.0rc1 <
  1.0.0 < 1.0.0.post1`; `Version("4.0") == Version("4")`; `Version("1!2.0")`
  and `Version("1.0+local")` raise `UnsupportedVersionError`.
- `Version("3.0.3").next_breaking_release() == Version("4")`, and likewise
  `0.13.3 → 0.14` and `6.0.12.20260518 → 7`.
- `conforms(requirement, locked)` is true for `>=3.0.3,<4` locked at `3.0.3`;
  false for `>=3.0.0,<4` and `>=3.0.4,<4` (floor not the lock), `>=3.0.3,<5`
  and `>=3.0.3,<3.1` (ceiling not the next breaking release), and for any
  `UnrecognisedRequirement`. Exact requirements conform when locked at their
  version.
- `Version.is_pre_release` is true for `1.0.0rc1`, `2.0.0b3`, `1.0.dev2` and
  false for `1.0.0`.
- `locked_packages(uv_lock_text)` maps normalised names to
  `LockedPackage(name, version, source)`, skips the virtual project root, and
  raises `DuplicateLockedPackageError` when a name appears twice.

```python
@total_ordering
@dataclass(frozen=True)
class Version:
    release: tuple[int, ...]
    phase: ReleasePhase
    phase_number: int

    def __lt__(self, other: "Version") -> bool: ...

    def next_breaking_release(self) -> "Version": ...

    @property
    def is_pre_release(self) -> bool: ...


@dataclass(frozen=True)
class RangedRequirement:
    name: str
    floor: Version
    ceiling: Version


@dataclass(frozen=True)
class ExactRequirement:
    name: str
    version: Version


@dataclass(frozen=True)
class LockedPackage:
    name: str
    version: Version
    source: Mapping[str, str]


@dataclass(frozen=True)
class UnrecognisedRequirement:
    text: str


type DeclaredRequirement = (
    RangedRequirement | ExactRequirement | UnrecognisedRequirement
)


def parse(requirement: str) -> DeclaredRequirement: ...
def conforms(requirement: DeclaredRequirement, locked: Version) -> bool: ...
def locked_packages(uv_lock_text: str) -> Mapping[str, LockedPackage]: ...
```

`ReleasePhase` is an ordered enumeration (`DEV < ALPHA < BETA <
CANDIDATE < FINAL < POST`). `Version` compares by its release tuple with
trailing zeros stripped, then phase, then phase number, through an explicit
`__lt__`; equality strips trailing zeros the same way.

#### 2. Red: the conformance test over the real manifest

**File**: `tests/unit/tasks/manifest_comments.py` (new): `comment_above`, moved
out of `tests/unit/tasks/test_vcs_pin_lockstep.py`, which then imports it.

**File**: `tests/unit/tasks/test_python_dependency_pins.py` (new):

- `test_every_requirement_conforms_to_the_convention`, parametrised over both
  groups, using `conforms` and `locked_packages`.
- `test_every_exact_pin_names_the_check_that_depends_on_it`: the joined
  comment above each `==` line matches `^Exact pin: (\S+):\s+(.+)$` (DOTALL,
  so a wrapped reason and a check containing colons such as
  `lint:build-system:check` both parse), and the check is an existing path
  other than `pyproject.toml`, `uv.lock` or `mise.toml`, or a task declared in
  `mise.toml`.
- `test_no_package_is_declared_in_two_groups`.
- `test_the_lock_resolves_no_pre_release`, using `Version.is_pre_release`.
- `test_uv_resolution_settings_are_unchanged`: `[tool.uv]` equals
  `{"prerelease": "allow"}`.

The first three fail on today's `pyproject.toml`.

#### 3. Green: rewrite `pyproject.toml` and relock

**File**: `pyproject.toml`

```toml
# Pinning convention: tasks/README.md#python-build-dependency-pins
[dependency-groups]
build = [
    "invoke>=3.0.3,<4",
    "pathspec>=1.1.1,<2",
    "circus>=0.19.0,<0.20",
    "psutil>=7.2.2,<8",
    "keepachangelog>=2.0.0,<3",
    "rich>=15.0.0,<16",
    "semver>=3.1.3,<4",
    "tomlkit>=0.13.3,<0.14",
    "ziglang>=0.16.0,<0.17",
    "cargo-zigbuild>=0.22.3,<0.23",
    "pyyaml>=6.0.3,<7",
    # The vendored-runtime fetcher (tasks/shared/vendor/fetch.py).
    "httpx>=0.28.1,<0.29",
    # Verifies the npm registry signature (tasks/shared/vendor/npm.py).
    "cryptography>=50.0.0,<51",
    # Exact pin: tests/unit/tasks/shared/ci_timing/test_compare_ci_golden.py:
    # committed examples compare model_dump_json output byte for byte.
    "pydantic==2.14.2",
]
dev = [
    "pytest>=9.0.3,<10",
    "pytest-mock>=3.15.1,<4",
    "pytest-xdist>=3.8.0,<4",
    # Stubs pyrefly's strict preset needs for the tasks/ yaml imports.
    "types-pyyaml>=6.0.12.20260518,<7",
    "jsonschema>=4.26.0,<5",
    # Exact pin: lint:build-system:check: runs ruff's select = ["ALL"] rule
    # set, and format:build-system:check its formatter, over every file.
    "ruff==0.15.16",
    # Exact pin: types:build-system:check: runs pyrefly's strict preset.
    "pyrefly==1.0.0",
]
```

The other existing comments are dropped: their pin reasons are replaced by
the convention, and the usage notes kept above are the ones a reader cannot
recover from the package name. The `pyyaml`, `httpx` and `cryptography` lines
take the range form, which makes their in-range updates auto-mergeable after
Phase 5 while their live path runs only on push; keeping them exact (naming
`assemble-runtime`) instead is the alternative passed back to the user.

Then relock and compare resolved versions against `main`:

```sh
jj file show -r 'trunk()' uv.lock > "$SCRATCH/before.lock"
uv lock
python3 -I -c '
import sys, tomllib
def pins(path):
    return {
        (p["name"], p["version"])
        for p in tomllib.load(open(path, "rb"))["package"]
        if "version" in p
    }
print(sorted(pins(sys.argv[1]) ^ pins("uv.lock")))
' "$SCRATCH/before.lock"
```

The printed list is empty. In the root package only
`[package.metadata.requires-dev]` (every specifier) and
`[package.dev-dependencies]` (the dev group's `pyyaml` entry) change.

#### 4. Name the enforcement in the convention

**File**: `tasks/README.md`, the Phase 2 section
**Changes**: name `tests/unit/tasks/test_python_dependency_pins.py` beside the
drift check, and list the exact pins with the check each names.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter "python_requirements or python_dependency_pins or vcs_pin_lockstep"`
- [ ] `mise run lint:uv-lock:check`
- [ ] The resolved-version comparison above prints `[]`
- [ ] `mise run test:unit:tasks --filter "host_cpu_counts or gate_closure or cache_pins"`
- [ ] `mise run check`
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] The pull request description lists every `uv.lock` difference with its
  reason (expected: specifier metadata only).

---

## Phase 4: Dependabot version updates

### Overview

Ask Dependabot for `uv` version updates, one pull request at a time, raising
floors, after a cooldown. A person merges each one until Phase 5.

### Changes Required:

#### 1. Red: configuration test

**File**: `tests/unit/tasks/test_dependabot_config.py` (new), parsing
`.github/dependabot.yml` with `yaml.safe_load`:

- exactly one `updates` entry: `package-ecosystem: uv`, `directory: /`;
- `schedule.interval: daily`;
- `versioning-strategy: increase`;
- `open-pull-requests-limit: 1`, so no two updates are open, and merged,
  against the same `main`;
- `cooldown.default-days: 7`, so a release is a week old before it is
  proposed;
- no `groups` key.

#### 2. Green: the configuration

**File**: `.github/dependabot.yml` (new)

```yaml
version: 2
updates:
  - package-ecosystem: uv
    directory: /
    schedule:
      interval: daily
    versioning-strategy: increase
    open-pull-requests-limit: 1
    cooldown:
      default-days: 7
```

#### 3. Documentation

**File**: `tasks/README.md`, the Phase 2 section
**Changes**: the mechanism, its cadence and cooldown; that Dependabot relocks
with its own `uv` (0.11 today) and `lint:uv-lock:check` fails any pull request
whose lock the pinned `uv` would write differently; and the recovery when that
happens or when a security update moves a direct dependency's lock alone:
relock or raise the floor on the branch, and merge by hand. Security updates
are bound by neither the cooldown nor the one-open limit.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter dependabot_config`
- [ ] `mise run check`

#### Manual Verification:

- [ ] After merge, the repository's Insights → Dependency graph → Dependabot
  tab shows the `uv` entry with no configuration error (GitHub's validation of
  `dependabot.yml`).
- [ ] The first update pull request touches only `pyproject.toml` and
  `uv.lock`, raises a floor, and passes `check-build-system`.

---

## Phase 5: Automatic merging of in-range updates

### Overview

Model a dependency update and its verdict, classify each Dependabot version
update without a write token, and keep each pull request's auto-merge setting
equal to the verdict on its current head: withdrawn on every push, re-enabled
only on an explicit in-range verdict.

### Changes Required:

#### 1. Red then green: the dependency update

**File**: `tests/unit/tasks/shared/test_dependency_update.py` (new), then
`tasks/shared/dependency_update.py` (new, dependency-free, built on the
Phase 3 model).

`DependencyUpdate(before_manifest, after_manifest, before_lock, after_lock,
changed_files, commits)` with `verdict() -> Verdict`.
`Verdict` holds `reasons: tuple[str, ...]`, one per rule broken, and
`in_range` is the property `not self.reasons`. A requirement's floor and
ceiling are judged through `conforms` and `Version`, never re-derived. Tests,
one at a time:

- floors raised to the new locked versions, ceilings kept → in range;
- no floor raised (a lock-only update, which is what a Dependabot security
  update of a transitive package looks like) → out: "no declared floor
  moves";
- a direct dependency's locked version moves without its floor → out;
- a floor lowered, or any locked version downgraded → out;
- a ceiling moved (a major update, or the next minor of a `0.x`) → out;
- an `==` version changed, or a requirement switched between ranged and exact
  → out;
- a requirement added or removed → out;
- a package added to or removed from the lock → out, naming it;
- a transitive package crossing its breaking release → out;
- a locked package's `source` changing → out;
- a locked version becoming a pre-release → out;
- one floor raised and another ceiling moved in the same update → out, naming
  only the ceiling;
- anything in the manifest outside `[dependency-groups]` changed (for example
  `[tool.uv]`, `requires-python`, `[tool.ruff]`) → out;
- a changed file other than `pyproject.toml` or `uv.lock` at the root, such as
  `sub/uv.lock` → out;
- a commit whose author or committer is not Dependabot's identity, or which is
  not verified → out (the committer identity Dependabot writes is confirmed on
  Phase 4's first pull request and pinned in the test);
- an `UnrecognisedRequirement` on either side → out.

Once Phase 4's first Dependabot pull request exists, its before and after
`pyproject.toml` and `uv.lock` become a fixture with a case asserting it is in
range.

#### 2. Red then green: the classification task

**File**: `tests/unit/tasks/test_dependency_update.py` (new), then
`tasks/dependency_update.py` (new), added to `tasks/__init__.py` with
`ns.add_collection(Collection.from_module(dependency_update))`, and to
`mise.toml`:

```toml
[tasks."dependency-update:classify"]
description = "Classify a dependency update between two refs as in range or not; compares refs, so it is not part of check"
depends = ["deps:install:python"]
run = "invoke dependency-update.classify"
```

The task takes `--base`, `--head`, `--pull-request` and `--output`;
computes `git merge-base`; reads `pyproject.toml` and `uv.lock` at the merge
base and the head with `git show`; lists changed files with
`git diff --name-only`; reads the pull request's commits (author login and
verification) with `gh api`; prints each reason for a person to read; and
appends exactly one line, `in_range=true` or `in_range=false`, to the file
named by `--output`. It exits 0 for either verdict and non-zero only when it
cannot decide. Tests:

- an in-range update writes `in_range=true` and exits 0;
- an out-of-range one writes `in_range=false`, prints its reasons, and exits
  0;
- any failing `git` or `gh` call exits non-zero with the command in the
  message, and an empty changed-file list exits non-zero;
- against a real repository in `tmp_path` with a fork — an in-range update on
  the branch and a later commit on `main` touching `pyproject.toml` and
  `README.md` — the verdict is in range, which holds only when both the
  manifests and the changed-file list are taken from the merge base.

#### 3. Red then green: the workflow

**File**: `tests/unit/tasks/test_dependency_update_workflow.py` (new):

- triggers on `pull_request` (`opened`, `synchronize`, `reopened`) only;
  top-level `permissions: {}`; a concurrency group per pull request with
  `cancel-in-progress: true`;
- every job runs only for a pull request authored by `dependabot[bot]`;
- `withdraw` holds only `pull-requests: write`, has no checkout, setup or
  cache step, runs on every such event whoever pushed, and disables auto-merge
  when `gh pr view` shows it enabled, retrying the call and failing unless
  `gh pr view` then shows it off, passing
  `${{ github.event.pull_request.html_url }}` with `GH_TOKEN` set;
- `classify` runs only when `github.actor` is `dependabot[bot]`, holds only
  `contents: read` and `pull-requests: read`, checks out
  `github.event.pull_request.base.sha` with `persist-credentials: false` and
  `fetch-depth: 0`, fetches the head commit without checking it out, installs
  through mise with caching off and the repository's job-token withdrawal step
  (`if: always() && github.ref != 'refs/heads/main'`), runs
  `mise run dependency-update:classify -- --base … --head … --pull-request …
  --output "$GITHUB_OUTPUT"` from the event's SHAs with `GH_TOKEN` set, and
  exposes `in_range` as a job output;
- `enable` `needs: [withdraw, classify]`, holds only `contents: write` and
  `pull-requests: write`, has no checkout, setup or cache step, runs only when
  `needs.classify.outputs.in_range == 'true'`, and runs
  `gh pr merge --auto --merge --match-head-commit <head.sha> <html_url>` with
  `GH_TOKEN` set;
- no state-changing step (`withdraw`'s disable, `enable`'s merge) has
  `continue-on-error` or an `if:` that runs it after a failure; the job-token
  withdrawal step is the one `always()` step, as every workflow requires.

So a failed or skipped classification, an out-of-range verdict, and a push by
anyone but Dependabot all end with auto-merge withdrawn.

The guards in `tests/unit/tasks/test_workflows.py`, `cpu_count_report_rules.py`
and `test_job_token_workflow.py` parametrise over every workflow, so the new
file must also satisfy them.

**File**: `.github/workflows/dependency-update.yml` (new), written to pass
those tests.

#### 4. Documentation

**File**: `tasks/README.md`, the Phase 2 section
**Changes**:

- what counts as an in-range update (the list in step 1), and that everything
  else waits for a person; a Dependabot security update that raises a floor
  inside its range merges automatically, without the cooldown, while one that
  moves only the lock waits for a person;
- the repository settings relied on ("Allow auto-merge" on; the `main`
  ruleset requiring "CI passed");
- the accepted risks: in-range updates of build-group packages, which run in
  the release and signing jobs, merge without review after the cooldown; two
  pull requests merged against the same `main` (a Dependabot update and a
  person's change to the same files) can land a combination no CI run
  checked; an automatically merged update reaches the `main` push pipeline,
  including `assemble-runtime` (the only live run of the `httpx` fetch), with
  the next push, so a red `assemble-runtime` is first checked against the
  latest Dependabot merge;
- how to stop automatic merging: `gh workflow disable dependency-update.yml`
  at once, then
  `gh pr list --author app/dependabot --json number --jq '.[].number' | xargs -r -n1 gh pr merge --disable-auto`,
  and delete the workflow to make it permanent.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter "dependency_update"`
- [ ] `mise run lint:workflows:check` (actionlint)
- [ ] `mise run check`
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] Before merging, record in the pull request description the observed
  values of "Allow auto-merge" and the ruleset's required checks
  (`gh api repos/atomicinnovation/accelerator --jq .allow_auto_merge`;
  `gh api repos/atomicinnovation/accelerator/rulesets/<id>`).
- [ ] The next in-range Dependabot pull request gets auto-merge enabled and
  merges after "CI passed"; the next out-of-range one does not, and its
  `classify` log names the reason.
- [ ] Pushing a commit by hand to a Dependabot pull request with auto-merge
  enabled withdraws it.
- [ ] GitHub refuses to merge a head other than the `--match-head-commit`
  SHA when auto-merge fires (push to a test pull request after enabling, with
  `withdraw` disabled), and the README records the result.

---

## Testing Strategy

### Unit Tests:

- The requirement model: parsing in every accepted spelling, breaking-release
  ceilings for `0.x` and four-part versions, conformance against the lock,
  pre-releases, the lock reader.
- The dependency update: every rule, each alone and in combination.
- The drift check, the `dependency-update:classify` task (mocked and against a
  real forked repository), the Dependabot configuration and the workflow.
- The real manifest and lock, through the conformance test.

### Integration Tests:

- Real `uv` detecting a drifted copy of the manifest, and accepting a relocked
  one.

### Manual Testing Steps:

1. Drift a requirement on a throwaway branch and see `check-build-system`
   fail with `uv.lock` untouched.
2. Watch the first Dependabot pull request after Phase 4.
3. Watch the first in-range and the first out-of-range pull request after
   Phase 5.

## Performance Considerations

`uv lock --check` resolves from the lock without network when nothing drifted
(about 3 ms locally); it adds no measurable time to `check-build-system`.

## Migration Notes

Rollback is per phase: revert the phase's commit. To switch off Phase 5 alone,
disable the workflow, disable auto-merge on open Dependabot pull requests, then
delete the workflow (commands in the README section); Phase 4 keeps proposing
updates for a person to merge.

## References

- Original work item: `meta/work/PP-1111-dependency-pinning-convention-for-the-build-tooling.md`
- Codebase research: `meta/research/codebase/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling.md`
- Pattern for a lint gate: `tasks/lint/git_tokens.py:29-56`
- Pattern for a manifest test: `tests/unit/tasks/test_vcs_pin_lockstep.py:39-144`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

- 2026-12-29 (UTC): the coordinator decided (Q4, option A) that Dependabot,
  not Renovate, proposes updates to `pyproject.toml` and `uv.lock`. No new
  third party gains write access, and the merge rules are tested code in
  the repository.
- 2026-12-29 (UTC): the coordinator decided (Q6, option A) that every
  `uv run` under `tasks/` takes `--frozen`, and a source-scan test keeps it
  so. No lane can re-lock a drifted tree before the drift check reads it.
  After editing `pyproject.toml`, a contributor runs `uv lock`.

### D1: Turn frozen mode off for the drift check alone

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - run `uv lock --check` in the caller's environment
  - install with `uv sync --locked` instead of checking separately
- **Why**: with `UV_FROZEN=1` set, `uv lock --check` passes on a drifted
  lock, so a caller's setting would silence the check.
- **Cost**: the check ignores a caller who asked for frozen mode.
- **Enforced at**: `tasks/lint/uv_lock.py` — `_FROZEN_MODE_OFF = {"UV_FROZEN": "false"}`
- **Pinned by**:
  - `tests/unit/tasks/test_uv_lock.py::test_the_check_runs_with_frozen_mode_off`
  - `tests/integration/tasks/test_uv_lock_drift.py::test_a_manifest_edited_without_a_relock_fails[frozen]`

### D2: Prove drift detection by running the task itself against real uv

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: run `uv lock --check` directly on the scratch project,
  as the plan sketched
- **Why**: running the task covers its command and its environment as well
  as uv's own comparison, so dropping the `UV_FROZEN` override fails
  against real uv.
- **Cost**: the test replaces `repo_root` in the task's module.
- **Enforced at**: `tests/integration/tasks/test_uv_lock_drift.py` — `monkeypatch.setattr(uv_lock, "repo_root", lambda: tmp_path)`
- **Pinned by**: `tests/integration/tasks/test_uv_lock_drift.py::test_a_manifest_edited_without_a_relock_fails[frozen]`

### D3: Freeze every `uv run` under `tasks/` and scan the source for it

- **Decided in**: plan
- **Status**: active
- **Alternatives**: make `deps:install:python` depend on the drift check,
  with no source edits
- **Why**: a lane's unflagged `uv run` re-locks a drifted tree, and lanes
  run in parallel, so one could repair the lock before the check reads it.
  Making every lane depend on the check would block even `mise run fix` on
  drift.
- **Cost**: after editing `pyproject.toml`, a contributor runs `uv lock`
  by hand. The scan reads single lines, so it does not see a command built
  from an argument list.
- **Enforced at**: `tests/unit/tasks/test_frozen_uv_runs.py` — `UNFROZEN_UV_RUN = re.compile(`
- **Pinned by**: `tests/unit/tasks/test_frozen_uv_runs.py::test_no_task_runs_uv_without_freezing_the_lock`
