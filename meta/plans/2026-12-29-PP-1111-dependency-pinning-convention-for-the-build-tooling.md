---
type: "plan"
id: "2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling"
title: "Dependency-Pinning Convention for the Build Tooling Implementation Plan"
date: "2026-12-29T23:24:30+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "PP-1111"
parent: "work-item:PP-1111"
derived_from: ["codebase-research:2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling"]
tags: ["build-system", "dependencies", "uv", "dependabot"]
revision: "dc313b152ed27010d490289e89e93ec0a7851b7d"
repository: "accelerator"
last_updated: "2026-12-30T11:26:07+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Dependency-Pinning Convention for the Build Tooling Implementation Plan

## Overview

Make the Python build tooling follow the five agreed pinning rules: CI refuses
a `uv.lock` that no longer matches `pyproject.toml`, every requirement takes a
tested floor and a next-major ceiling unless an exact pin is backed by a check,
the convention is written down once, and Dependabot proposes one update per
pull request, which a person merges.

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
- The `prerelease` and `release` jobs, which hold the release signing key,
  install only the `build` group (`mise.toml:56`, `main.yml:1187,1378`); `dev`
  arrives through `deps:install:python` (`tasks/deps.py:32`), which they never
  reach. `uv.lock` records groups for direct dependencies only. `pygments` is
  reached from `build` through `rich` and from `dev` through `pytest`.
- Nothing imports `rich`, and no locked package depends on it.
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
  exact version; `pyyaml` is declared once; `rich`, `markdown-it-py` and
  `mdurl` are gone from `uv.lock`, and every other package is as before.
- `tests/unit/tasks/test_python_dependency_pins.py` holds `pyproject.toml` to
  that shape against `uv.lock`.
- `tasks/README.md` has a "Python build-dependency pins" section stating the
  five rules, the meaning of "tested", which updates may merge on green CI,
  the drift check, the update mechanism, that a person merges every update,
  and how to recover when one stalls; `pyproject.toml` and `tasks/CLAUDE.md`
  point to it.
- `.github/dependabot.yml` asks for `uv` version updates at `/`, one pull
  request at a time, raising floors, after a seven-day cooldown.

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

## What We're NOT Doing

- Updating any dependency. Floors move to the versions already locked.
- Merging any update automatically. PP-1116 holds that work.
- Changing `mise.toml` tool pins, Cargo or npm manifests, or bringing them
  under the update mechanism.
- Changing Dependabot security updates, which stay on for every ecosystem.
- Changing `[tool.uv]`, including `prerelease = "allow"`.
- Changing the `main` ruleset. One open version update at a time keeps most
  overlaps away; those that remain are an accepted, documented risk.
- Starting Phase 3 before PP-1104 (PR #371) merges; Phase 3 rebases onto it.

## Implementation Approach

Each phase merges on its own and leaves `main` green. The drift check lands
first, so every later change to `pyproject.toml`, including the rewrite and
every Dependabot update, is checked by it. The domain — a version, a declared
requirement and a locked package — lives in
`tasks/shared/python_requirements.py`, driven by unit tests. The Dependabot
configuration is driven by a parser test in the style of
`tests/unit/tasks/test_workflows.py`.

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
- Replaced by the user's decision of 2026-12-30, and not run: a throwaway branch
  carrying a drifted `pyproject.toml` fails CI's `check-build-system` job and
  therefore "CI passed". The user accepted the local proof above and the CI
  wiring instead.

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
- The floor always equals the locked version, and every update raises it; a
  lock-only move of a direct dependency is therefore not a valid update.
- Rule 5's split by group: only a `dev`-group update inside its declared range
  may merge without a person. Every `build`-group update needs one, security
  updates included, because the unattended prerelease job installs that group
  and has a step that holds the release signing key.
- The ceiling is the next breaking release: the next major, or the next minor
  for a `0.x` package.
- Rule 3's exceptions carry an `# Exact pin: <check>: <reason>` comment, where
  `<check>` is a test path or a `mise` task that would notice the version
  moving.
- Enforcement: `lint:uv-lock:check` in `build-system:check`, run by CI's
  `check-build-system` job, and `uv run --frozen` everywhere under `tasks/`.
  A command a contributor types by hand is outside that rule.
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
**Changes**: add `check-build-system` → `mise run build-system:check`
(+ `scripts:check`).

**Files**: the `build-system` row of the component table in `tasks/README.md`
and the `build-system:check` description in `mise.toml`
**Changes**: name the lock check.

### Success Criteria:

#### Automated Verification:

- [x] `mise run check`
- [x] The heading the pointers name exists:
  `grep -n "^### Python build-dependency pins" tasks/README.md`

#### Manual Verification:

- [x] A reader can answer "how do I declare a new build dependency?" from the
  section alone.

---

## Phase 3: Declarations that follow the convention

### Overview

Remove `rich`, model a declared requirement and the locked packages, hold
`pyproject.toml` to the convention with a test, then rewrite the requirements
to pass it. Rebase onto `main` after PR #371 merges first.

### Changes Required:

#### 0. Remove `rich`, in its own commit

**File**: `pyproject.toml`
**Changes**: delete the `rich` line from the `build` group and run `uv lock`.

Compare the whole lock with the one this phase starts from:

```sh
jj file show -r 'fork_point(@ | trunk())' uv.lock > "$SCRATCH/before.lock"
python3 -I -c '
import sys, tomllib
def read(path):
    with open(path, "rb") as lock:
        rest = tomllib.load(lock)
    return {p["name"]: p for p in rest.pop("package")}, rest
(before, was), (after, now) = read(sys.argv[1]), read("uv.lock")
print("settings changed", sorted(k for k in was | now if was.get(k) != now.get(k)))
print("gone", sorted(before.keys() - after.keys()))
print("changed", sorted(n for n in after if before.get(n) != after[n]))
' "$SCRATCH/before.lock"
```

It prints exactly `settings changed ['revision']`,
`gone ['markdown-it-py', 'mdurl', 'rich']` and `changed ['accelerator']`, the
project's own entry. `revision` is uv's own minor lock-format number: the
committed lock carries 5 from a newer uv, and the pinned 0.11.6 writes 3. `pygments` stays, reached
now only through `pytest`. Any other output stops the phase.

#### 1. Red then green: the requirement model

**File**: `tests/unit/tasks/shared/test_python_requirements.py` (new), then
`tasks/shared/python_requirements.py` (new). It is a dependency-free domain
module: its parsing is deliberately narrow and fails closed into
`UnrecognisedRequirement` rather than reaching for a general PEP 508 parser.

It reads versions itself because no group declares `packaging`, which is
installed only because `pytest` needs it. The conformance test is the model's
only user here. PP-1116 would extend it for a task that runs with the `build`
group alone, so it lives in `tasks/shared/`, not beside the test. Ordering
versions is left to PP-1116: every check here compares for equality.

Tests, written one at a time before the code that passes each:

- `parse("invoke>=3.0.3,<4")` is a `RangedRequirement` named `invoke` with
  floor `PackageVersion.parse("3.0.3")` and ceiling
  `PackageVersion.parse("4")`; so are `"invoke<4,>=3.0.3"` and
  `"invoke >= 3.0.3, < 4"`; `parse("Py_YAML==6.0.3").name == "py-yaml"`.
- `parse("pydantic==2.14.2")` is an `ExactRequirement`.
- `parse("psutil>=6")`, `parse("rich")` and `parse("x~=1.0")` are
  `UnrecognisedRequirement`s carrying the original text.
- `1.0.dev2`, `1.0.0a1`, `1.0.0rc1`, `1.0.0` and `1.0.0.post1` are five
  different versions; `4.0` and `4` are equal and hash alike; `1!2.0` and
  `1.0+local` raise `UnsupportedPackageVersionError`.
- `next_breaking_release()` takes `3.0.3` to `4`, `0.13.3` to `0.14` and
  `6.0.12.20260518` to `7`.
- `departures(requirement, locked)` is empty for `>=3.0.3,<4` locked at
  `3.0.3`; names only the floor for `>=3.0.0,<4` and `>=3.0.4,<4`; names only
  the ceiling for `>=3.0.3,<5` and `>=3.0.3,<3.1`; names both for `>=3.0.0,<5`;
  names the pin for an exact requirement locked at another version; and is
  `UNRECOGNISED` for an `UnrecognisedRequirement`.
- `PackageVersion.is_pre_release` is true for `1.0.0rc1`, `2.0.0b3`,
  `1.0.dev2` and false for `1.0.0`.
- `Manifest.parse(text)` gives the requirements of each group and, apart from
  them, everything outside `[dependency-groups]`; a group entry that is not a
  string is an `UnrecognisedRequirement`.
- `Lockfile.parse(text)` gives the packages by normalised name, leaves out
  the virtual project, and raises `DuplicateLockedPackageError` when a name
  appears twice.

```python
@dataclass(frozen=True)
class PackageVersion:
    release: tuple[int, ...]
    phase: ReleasePhase
    phase_number: int

    @classmethod
    def parse(cls, text: str) -> "PackageVersion": ...

    def next_breaking_release(self) -> "PackageVersion": ...

    @property
    def is_pre_release(self) -> bool: ...


@dataclass(frozen=True)
class RangedRequirement:
    name: str
    floor: PackageVersion
    ceiling: PackageVersion


@dataclass(frozen=True)
class ExactRequirement:
    name: str
    version: PackageVersion


@dataclass(frozen=True)
class UnrecognisedRequirement:
    text: str


type DeclaredRequirement = (
    RangedRequirement | ExactRequirement | UnrecognisedRequirement
)


class Departure(Enum):
    FLOOR_IS_NOT_THE_LOCKED_VERSION = auto()
    CEILING_IS_NOT_THE_NEXT_BREAKING_RELEASE = auto()
    EXACT_PIN_IS_NOT_THE_LOCKED_VERSION = auto()
    UNRECOGNISED = auto()


def parse(requirement: str) -> DeclaredRequirement: ...


def departures(
    requirement: DeclaredRequirement, locked: PackageVersion
) -> tuple[Departure, ...]: ...


@dataclass(frozen=True)
class Manifest:
    groups: Mapping[str, tuple[DeclaredRequirement, ...]]
    outside_the_groups: Mapping[str, object]


@dataclass(frozen=True)
class LockedPackage:
    name: str
    version: PackageVersion


@dataclass(frozen=True)
class Lockfile:
    packages: Mapping[str, LockedPackage]
```

`ReleasePhase` is an enumeration: `DEV`, `ALPHA`, `BETA`, `CANDIDATE`, `FINAL`
and `POST`. `PackageVersion.parse` strips trailing zeros from the release, so
the generated equality and hash agree. `tasks/shared/cache_pins.py` keeps its
own small lookup: it needs only a version's text for a cache key.

#### 2. Red: the conformance test over the real manifest

**File**: `tests/unit/tasks/manifest_comments.py` (new): `comment_above`, moved
out of `tests/unit/tasks/test_vcs_pin_lockstep.py`, which then imports it.

**File**: `tests/unit/tasks/test_python_dependency_pins.py` (new):

- `test_every_requirement_conforms_to_the_convention`, parametrised over both
  groups: `departures` is empty, and the failure prints the ones found.
- `test_every_exact_pin_names_the_check_that_depends_on_it`: the joined
  comment above each `==` line matches `^Exact pin: (\S+):\s+(.+)$` (DOTALL,
  so a wrapped reason and a check containing colons such as
  `lint:build-system:check` both parse), and the check is an existing test
  file under `tests/` or a task declared in `mise.toml`. The rule is a helper
  in `manifest_comments.py`, with cases it refuses: no comment, no reason, a
  path that is not a test, and an unknown task.
- `test_no_package_is_declared_in_two_groups`.
- `test_the_lock_resolves_no_pre_release`, using
  `PackageVersion.is_pre_release`.
- `test_uv_resolution_settings_are_unchanged`: `[tool.uv]`, read from
  `Manifest.outside_the_groups`, equals `{"prerelease": "allow"}`.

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
    "semver>=3.1.3,<4",
    "tomlkit>=0.13.3,<0.14",
    "ziglang>=0.16.0,<0.17",
    "cargo-zigbuild>=0.22.3,<0.23",
    "pyyaml>=6.0.3,<7",
    "httpx>=0.28.1,<0.29",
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

The other existing comments are dropped: the convention replaces their pin
reasons, and a search for the import answers what each package is for.
`pyyaml`, `httpx` and `cryptography` take the range form; as `build`-group
packages, their updates still need a person. The floors above are today's
locked versions; if the rebase moved a lock entry, its floor is the version
locked then.

Then run `uv lock` and repeat step 0's comparison. Its output is the same: the
rewrite moves no version. Read `jj diff uv.lock` once as well: in the project's
own entry only the specifiers and the `dev` group's `pyyaml` line change.

#### 4. Free two tests from the versions of the day

Two tests hold a literal copied from the live files, so the first `semver` or
`circus` update would fail them, and with one open update allowed it would
block every later one:

- `tests/integration/tasks/test_uv_lock_drift.py` (`DECLARED_SEMVER`): build
  the drifted requirement from whatever `semver` requirement the copied
  manifest declares, by adding a bound that excludes no locked version
  (`,!=0.0.1`);
- `tests/unit/tasks/shared/test_cache_pins.py` (`circus` at `0.19.0`): read
  the locked version first, as `_set_pin` in the same file does.

For each, first run the test against a copy of the files at another version
and see it fail, then change it. Search `tests/` for any other literal version
of a Python dependency read from the live files.

#### 5. Name the enforcement in the convention

**File**: `tasks/README.md`, the Phase 2 section
**Changes**: name `tests/unit/tasks/test_python_dependency_pins.py` beside the
drift check, and point to the `# Exact pin:` comments in `pyproject.toml` for
the current exact pins.
Remove the two statements that hold only until this phase: "Some requirements
predate these rules…", and that enforcement covers rule 4 only and the other
rules rest on review.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:tasks --filter "python_requirements or python_dependency_pins or vcs_pin_lockstep or cache_pins"`
- [x] `mise run test:integration:tasks --filter uv_lock_drift`
- [x] `mise run lint:uv-lock:check`
- [x] After step 0 and again after step 3, the lock comparison reports
  `rich`, `markdown-it-py` and `mdurl` gone and only `accelerator` changed
- [x] `mise run test:unit:tasks --filter "host_cpu_counts or gate_closure"`
- [x] `mise run check`
- [x] `mise run` exits 0

#### Manual Verification:

- [x] The pull request description lists every `uv.lock` difference with its
  reason (expected: the three removed packages and specifier metadata).
- [x] The removal of `rich` is a commit of its own.

---

## Phase 4: Dependabot version updates

### Overview

Ask Dependabot for `uv` version updates, one pull request at a time, raising
floors, after a cooldown. A person merges each one.

### Changes Required:

#### 1. Red: configuration test

**File**: `tests/unit/tasks/test_dependabot_config.py` (new), parsing
`.github/dependabot.yml` with `yaml.safe_load`:

- exactly one `updates` entry: `package-ecosystem: uv`, `directory: /`;
- `schedule.interval: daily`;
- `versioning-strategy: increase`;
- `open-pull-requests-limit: 1`, so no two version updates are open, and
  merged, against the same `main`;
- `cooldown.default-days: 7`, so a release is a week old before it is
  proposed;
- no `groups` key;
- an `ignore` entry, if any, names one package and its versions, so a person
  can keep a bad release out.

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
with its own `uv` (newer than the pinned one: it writes lock `revision` 5, the
pinned one 3, and the drift check accepts either) and `lint:uv-lock:check`
fails any pull request whose lock the pinned `uv` would write differently; and
the recovery when that happens or when a security update moves a direct
dependency's lock alone: relock or raise the floor on the branch, and merge by
hand. Security updates are bound by neither the cooldown nor the one-open
limit. A person merges every update: rule 5 lets an in-range `dev` one merge on
green CI alone, but nothing does that yet. An open update holds the one slot,
so no further version update is proposed until a maintainer merges or closes it.

It names one accepted risk: two pull requests merged against the same `main` (a
Dependabot update with a person's change, or a version update with a security
update) can land a combination no CI run checked. If the lock has drifted, the
recovery is `uv lock` on the tip of `main`.

The section also names what a green pull request leaves untested, with the
command to run before merging: `httpx` and `cryptography` (`mise run
vendor:verify-upstream-inputs`), `ziglang` and `cargo-zigbuild` (`mise run
build:cli:cross-compile`). And it says how to back out one update: in the
revert's own pull request, add an `ignore` entry for that package and version,
and remove it once a fixed release exists; without it Dependabot may propose
the same version again.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:tasks --filter dependabot_config`
- [x] `mise run check`
- [x] `mise run` exits 0

#### Manual Verification:

- [x] After merge, the repository's Insights → Dependency graph → Dependabot
  tab shows the `uv` entry with no configuration error (GitHub's validation of
  `dependabot.yml`).
- [ ] The first update pull request touches only `pyproject.toml` and
  `uv.lock` and passes `check-build-system`; the first in-range update of a
  ranged requirement raises its floor and keeps its ceiling.
  *So far (2027-01-01):* #393 was the first. It touched only the two files and
  passed `Check build system`. It crossed a ceiling (`tomlkit` 0.13.3 to
  0.15.3), so the first update inside its range is still to come.
- [x] A maintainer can tell from the README section who merges an update, what a
  green one leaves untested, and how to back one out.

---

## After Phase 4

This plan ends with Phase 4. Automatic merging of in-range `dev` updates was
its Phase 5. It moved to PP-1116, which the user deferred, and its full text is
in `meta/plans/2026-12-30-merge-in-range-dev-dependency-updates-automatically.md`.

## Testing Strategy

### Unit Tests:

- The requirement model: parsing in every accepted spelling, breaking-release
  ceilings for `0.x` and four-part versions, conformance against the lock,
  pre-releases, the lock reader.
- The drift check and the Dependabot configuration.
- The real manifest and lock, through the conformance test.

### Integration Tests:

- Real `uv` detecting a drifted copy of the manifest, and accepting a relocked
  one.

### Manual Testing Steps:

1. Drift a requirement locally and see `mise run build-system:check` fail with
   `uv.lock` untouched.
2. Watch the first Dependabot pull request after Phase 4.

## Performance Considerations

`uv lock --check` resolves from the lock without network when nothing drifted
(about 3 ms locally); it adds no measurable time to `check-build-system`.

## Migration Notes

Rollback is per phase: revert the phase's commit. Reverting Phase 4 stops
version updates; Dependabot's security updates stay on, as they are today.

## References

- Original work item: `meta/work/PP-1111-dependency-pinning-convention-for-the-build-tooling.md`
- Codebase research: `meta/research/codebase/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling.md`
- Follow-up: `meta/work/PP-1116-merge-in-range-dev-dependency-updates-automatically.md`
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
- 2026-12-30 (UTC): the user decided that only `dev`-group updates inside
  their declared range merge without a person. Every `build`-group update
  needs one, security updates included, because the unattended prerelease job
  installs the build group and has a step that holds the release signing key.
  This narrows rule 5. `pyyaml`, `httpx` and `cryptography` take the
  floor-and-ceiling form.
- 2026-12-30 (UTC): the user decided to add the conformance test, and that a
  floor always equals the locked version. Rule 2's "usually" becomes "always".
- 2026-12-30 (UTC): the user decided on a daily check, one open update at a
  time and a seven-day cooldown, with security updates exempt from both limits.
  The risks that two merges land an untested combination, and that an automatic
  merge starts no push run on `main`, are accepted and documented.
- 2026-12-30 (UTC): the user decided that these readings of the rules stand,
  as narrowed by the decisions above: the floor is tested and the ceiling is
  where compatibility stops being assumed; an update inside its range may
  merge on green CI and any other needs a person; the floor is the full locked
  version; "tested" means the suite has run green against that version; and
  lock-only updates wait for a person.
- 2026-12-30 (UTC): the user decided to remove `rich` in this item, in its own
  commit, because no installed package behaves differently here without it.
- 2026-12-30 (UTC): the user decided to finish PP-1111 after Phase 4 of this
  plan. Automatic merging of in-range `dev` updates moves to PP-1116, which the
  user deferred until some weeks of updates show how much work merging by hand
  is. Until then a person merges every update.
- 2026-12-30 (UTC): the coordinator settled Q13 with option (b): the
  conformance test stays as built, so an exact pin must name an existing check.
  The first pin that rests on a security review alone changes the test.
- 2026-12-30 (UTC): the user accepted the local proof of the drift check and its
  CI wiring in place of a failing CI run on a drifted branch, which nobody has
  seen.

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
- **Status**: superseded by D13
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

### D4: State rule 5 as a permission, and say nothing of automatic merging

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: say which updates merge "without a person", as the plan
  sketched
- **Why**: nothing merges updates automatically today, and whether anything
  will is undecided. "May merge on green CI" is correct either way.
- **Cost**: if automatic merging is built, the section needs the mechanism
  added.
- **Enforced at**: `tasks/README.md` — `update may merge on green CI if it changes only the`

### D5: Lock a new or updated dependency to the floor by naming its version

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a plain `uv lock` after every edit, as the plan sketched
- **Why**: when an edit makes `uv` choose a version again, it takes the newest
  in the range, so the floor and the lock disagree unless the floor is already
  the newest. `uv lock --upgrade-package '<name>==<version>'` locks the floor.
- **Cost**: a longer command, with the version typed twice.
- **Enforced at**: `tasks/README.md` — `uv lock --upgrade-package '<name>==<version>'`

### D6: Read requirements and versions with a narrow parser of our own

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - declare `packaging` as a dependency and use its parsers
  - use `packaging` undeclared, as `pytest` happens to install it
- **Why**: only the convention's two shapes need reading, and anything else is
  a departure from it, so an unknown shape can fail closed without a general
  parser.
- **Cost**: a requirement with an extra or a marker is refused until the
  parser learns it, and versions compare for equality only.
- **Enforced at**: `tasks/shared/python_requirements.py` — `class UnrecognisedRequirement:`
- **Pinned by**: `tests/unit/tasks/shared/test_python_requirements.py::test_any_other_requirement_is_unrecognised`

### D7: Hold every requirement to the locked version, not to any tested one

- **Decided in**: plan
- **Status**: active
- **Alternatives**: accept a floor at or below the locked version
- **Why**: a floor equal to the lock can be checked, and it is always a
  version the suite has just run against.
- **Cost**: moving a declared package in `uv.lock` alone fails the test until
  a person raises its floor.
- **Enforced at**: `tasks/shared/python_requirements.py` — `if floor != locked:`
- **Pinned by**: `tests/unit/tasks/test_python_dependency_pins.py::test_every_requirement_conforms_to_the_convention`

### D8: Accept an exact pin only when its comment names an existing check

- **Decided in**: plan
- **Status**: superseded by D14
- **Alternatives**: accept a pin that cites a security review alone
- **Why**: a named check can be looked up, so a pin whose reason has gone
  fails the test. No pin rests on a security review alone today.
- **Cost**: the first pin that does will have to change the test.
- **Enforced at**: `tests/unit/tasks/manifest_comments.py` — `return check in declared_tasks or _is_a_test_file(check, repository)`
- **Pinned by**: `tests/unit/tasks/test_manifest_comments.py::test_a_comment_without_a_real_check_and_a_reason_is_refused`

### D9: Drift the scratch manifest by excluding a version nobody locks

- **Decided in**: plan
- **Status**: active
- **Alternatives**: tighten the ceiling of a requirement written in the test,
  as the drift test first did
- **Why**: the live requirement changes with every update, so a copy of it in
  a test fails the first `semver` update. An added `!=0.0.1` changes any
  requirement and moves no locked version.
- **Cost**: none known.
- **Enforced at**: `tests/integration/tasks/test_uv_lock_drift.py` — `r'"\g<requirement>,!=0.0.1"', manifest.read_text()`
- **Pinned by**: `tests/integration/tasks/test_uv_lock_drift.py::test_relocking_a_drifted_project_passes`

### D10: Keep updates apart with one open update, not a stricter ruleset

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - allow several open updates and require branches to be up to date with
    `main`
  - group several packages into one pull request
- **Why**: two updates that each pass CI against the same `main` can merge
  into a combination nobody tested. One open update rules that out between
  version updates, without a change to the repository's settings.
- **Cost**: catching up is slow, and an update nobody merges blocks the rest.
  A security update or a person's change can still overlap one.
- **Enforced at**: `.github/dependabot.yml` — `open-pull-requests-limit: 1`
- **Pinned by**:
  - `tests/unit/tasks/test_dependabot_config.py::test_no_two_version_updates_are_open_against_the_same_main`
  - `tests/unit/tasks/test_dependabot_config.py::test_each_pull_request_updates_one_package`

### D11: Propose a release only once it is seven days old

- **Decided in**: plan
- **Status**: active
- **Alternatives**: Dependabot's own default of three days
- **Why**: a malicious or broken release is often found and withdrawn within
  days, and build packages run in the jobs that hold the signing key.
- **Cost**: ordinary fixes arrive a week late. Security updates do not wait.
- **Enforced at**: `.github/dependabot.yml` — `default-days: 7`
- **Pinned by**: `tests/unit/tasks/test_dependabot_config.py::test_a_release_is_a_week_old_before_it_is_proposed`

### D12: Let an ignore entry name only versions of one package

- **Decided in**: plan
- **Status**: superseded by D15
- **Alternatives**: accept any entry Dependabot accepts, including a
  wildcard name or a whole kind of update
- **Why**: an entry is there to keep one bad release out. A broader one would
  stop updates, security updates among them, without anyone noticing.
- **Cost**: holding a package below its next major needs a change to the test.
- **Enforced at**: `tests/unit/tasks/test_dependabot_config.py` — `ignored.keys() == {"dependency-name", "versions"}`
- **Pinned by**: `tests/unit/tasks/test_dependabot_config.py::test_a_broader_ignore_is_refused`

### D13: Freeze every `uv run` and `uv sync` the repository runs

- **Decided in**: response to PR #387's review
- **Status**: active
- **Supersedes**: D3
- **Alternatives**: keep scanning only `uv run`, only under `tasks/`
- **Why**: a test ran an unfrozen `uv run` from an argument list in the
  repository root and re-locked a drifted tree. The install just before the
  drift check is a `uv sync`, and nothing held its `--frozen` in place. The
  scan now reads `tasks/`, `tests/`, `mise.toml`, the workflows and the
  documents under `.claude/`, and sees argument lists.
- **Cost**: after editing `pyproject.toml`, a contributor still runs `uv lock`
  by hand. The scan matches text, so docstrings follow the rule too, and a
  command put together from variables escapes it.
- **Enforced at**: `tests/unit/tasks/test_frozen_uv_runs.py` — `UNFROZEN_UV_COMMAND = re.compile(`
- **Pinned by**: `tests/unit/tasks/test_frozen_uv_runs.py::test_nothing_runs_uv_without_freezing_the_lock`

### D14: Accept only a checking task or a test file as the check behind a pin

- **Decided in**: response to PR #387's review
- **Status**: active
- **Supersedes**: D8
- **Alternatives**:
  - accept any `mise` task
  - accept a pin that cites a security review alone
- **Why**: an install or fix task notices nothing when a version moves. Tasks
  that check end in `:check` or start with `test:`.
- **Cost**: whether the named check depends on the version still rests on
  review, and the first pin that rests on a security review alone changes the
  test.
- **Enforced at**: `tests/unit/tasks/manifest_comments.py` — `name.endswith(":check") or name.startswith("test:")`
- **Pinned by**: `tests/unit/tasks/test_manifest_comments.py::test_a_comment_without_a_real_check_and_a_reason_is_refused`

### D15: Let an ignore entry name only plain versions of one package

- **Decided in**: response to PR #387's review
- **Status**: active
- **Supersedes**: D12
- **Alternatives**: accept any list of versions, ranges included
- **Why**: `versions: [">=0"]` covers every version, so it would stop every
  later update to the package. The entry may hold no setting beyond the
  six in use and `ignore`, because one such as `allow` narrows the updates just
  as quietly.
- **Cost**: each bad version is listed one by one, and a new setting needs a
  change to the test.
- **Enforced at**: `tests/unit/tasks/test_dependabot_config.py` — `def _is_one_version(version) -> bool:`
- **Pinned by**:
  - `tests/unit/tasks/test_dependabot_config.py::test_a_broader_ignore_is_refused`
  - `tests/unit/tasks/test_dependabot_config.py::test_no_other_setting_narrows_or_redirects_the_updates`

### D16: Install an update by instruction, not by a task dependency

- **Decided in**: response to PR #387's review
- **Status**: active
- **Alternatives**: make `vendor:verify-upstream-inputs` and the two
  cross-compile tasks depend on `deps:install:python`
- **Why**: `assemble-runtime` runs `vendor:verify-upstream-inputs` just before
  it assembles the runtime archives. The dependency would install the `dev`
  group in that job. Rule 5 lets an in-range `dev` update merge on green CI
  alone, and no job on the release path installs that group today. The
  maintainer also has to read the `uv.lock` diff before anything is installed.
- **Cost**: a person who skips the install step tests the old version. The
  README says so at that step.
- **Enforced at**: `tasks/README.md` — `Run `mise run deps:install:python`. The commands below do not install`

### D17: Read a pull request's diff even when green CI is enough

- **Decided in**: response to PR #387's review
- **Status**: active
- **Alternatives**: require a person's review for every `dev` update
- **Why**: a merged `dev` package runs on `main`, in jobs whose caches the
  release jobs restore. The user decided that an in-range `dev` update may merge
  on green CI, and a person merges every update until PP-1116, so the README
  tells that person what to look at without changing who may merge.
- **Cost**: nothing enforces the reading. PP-1116 records the cache route as an
  open question.
- **Enforced at**: `tasks/README.md` — `inside the range declared before it. Read its `uv.lock` diff even so: once`
