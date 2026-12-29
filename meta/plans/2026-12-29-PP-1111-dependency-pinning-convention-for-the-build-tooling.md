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
pull request, with updates that stay inside the declared ranges merged on green
CI and every other update left for a person.

## Current State Analysis

From `meta/research/codebase/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling.md`:

- Nothing checks the lock. Installs use `--frozen` (`mise.toml:56`,
  `tasks/deps.py:32`, ten `uv run --frozen` sites in `.github/workflows/main.yml`),
  and the inner `uv run ruff|pyrefly|pytest` calls would re-lock silently.
- `uv lock --check` fails on any edit to a requirement, because `uv.lock`
  records each specifier under `[package.metadata.requires-dev]` (probed on a
  scratch copy).
- Five floors sit below anything tested (`invoke`, `pathspec`, `psutil`,
  `rich`, `pytest`), most requirements have no ceiling, and `pyyaml` is
  declared in both groups.
- Of the six `==` pins, `pydantic` (byte-for-byte serialisation goldens),
  `ruff` and `pyrefly` (their lint, format and type lanes) have a check that
  notices a version move; `pyyaml`, `httpx` and `cryptography` do not, and no
  security review exists for them.
- Dependabot security updates are on, "Allow auto-merge" is on, and the
  `main` ruleset requires a pull request (zero approvals) and the "CI passed"
  check. There is no `.github/dependabot.yml`.
- The only pin-convention prose is `tasks/README.md:285-363` (Cargo VCS pins)
  and `tasks/CLAUDE.md:3-4` (ruff and pyrefly exact).

## Desired End State

- `mise run lint:uv-lock:check` fails with uv's "needs to be updated" message
  whenever `uv.lock` does not match `pyproject.toml`; it is part of
  `build-system:check`, so CI's `check-build-system` job, and therefore "CI
  passed", fails on drift.
- Every requirement in `pyproject.toml` is `>=<locked>,<<next major>` (next
  minor for `0.x`) or an `==` pin whose comment names a check that exists;
  `pyyaml` is declared once; `uv.lock` resolves the same versions as before.
- `tests/unit/tasks/test_python_dependency_pins.py` holds `pyproject.toml` to
  that shape against `uv.lock` (an optional guardrail; see Phase 3).
- `tasks/README.md` has a "Python build-dependency pins" section stating the
  five rules, the meaning of "tested", the drift check, the update mechanism
  and the repository settings it relies on; `pyproject.toml` and
  `tasks/CLAUDE.md` point to it.
- `.github/dependabot.yml` asks for weekly `uv` version updates at `/`, one
  pull request per dependency, raising floors.
- `.github/workflows/dependency-update-automerge.yml` turns on auto-merge for a
  Dependabot pull request only when it touches nothing but `pyproject.toml` and
  `uv.lock`, keeps every ceiling and exact pin, and adds or removes no
  requirement.

### Key Discoveries:

- Lint gate pattern: `tasks/lint/git_tokens.py:29-56`, its tests
  `tests/unit/tasks/test_git_tokens.py`, registration at `tasks/lint/__init__.py`,
  `tasks/__init__.py:99-119`, `mise.toml:757-769,923`, and the wiring guard
  `_BUILD_SYSTEM_CHECK_GATES` at `tests/unit/tasks/test_mise.py:50-56`.
- Manifest-test pattern: `tests/unit/tasks/test_vcs_pin_lockstep.py:39-144`
  (`tomllib` reads, specifier-shape assertions, `_comment_above`).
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
- Adding `--locked` to the inner `uv run` calls; the drift check makes it
  unnecessary for CI.
- Starting before PP-1104 (PR #371) merges; Phase 3 rebases onto it.

## Implementation Approach

Each phase merges on its own and leaves `main` green. The drift check lands
first, so every later change to `pyproject.toml`, including the rewrite and
every automated update, is checked by it. Domain logic (what a declared
requirement is, when an update stays inside its declared range) lives in
`tasks/shared/python_requirements.py` and is driven by unit tests; workflow
and configuration files are driven by parser tests in the style of
`tests/unit/tasks/test_workflows.py`.

## Phase 1: The lock drift check

### Overview

Add `lint:uv-lock:check`, which runs `uv lock --check`, and wire it into
`build-system:check` and `lint:check`.

### Changes Required:

#### 1. Red: wiring and behaviour tests

**File**: `tests/unit/tasks/test_mise.py`
**Changes**: add `"lint:uv-lock:check"` to `_BUILD_SYSTEM_CHECK_GATES`; the two
parametrised wiring tests fail.

**File**: `tests/unit/tasks/test_uv_lock.py` (new)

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
    with pytest.raises(Exit, match="uv lock"):
        uv_lock.check(_context_exiting(1))


def test_a_matching_lock_passes_the_check():
    uv_lock.check(_context_exiting(0))


def test_the_check_asks_uv_whether_the_lock_would_change():
    context = _context_exiting(0)
    uv_lock.check(context)
    assert context.run.call_args.args[0] == "uv lock --check"


def test_the_committed_lock_matches_the_manifest():
    result = subprocess.run(
        ["uv", "lock", "--check"], cwd=repo_root(), check=False
    )
    assert result.returncode == 0
```

(with `import subprocess` and `from tasks.shared.sources import repo_root`).

#### 2. Green: the check

**File**: `tasks/lint/uv_lock.py` (new)

```python
"""Fail when ``uv.lock`` no longer matches ``pyproject.toml``."""

from invoke import Context, Exit, task

from tasks.shared.sources import repo_root


@task
def check(context: Context) -> None:
    """Fail if ``uv.lock`` would change on a fresh resolution."""
    with context.cd(str(repo_root())):
        result = context.run("uv lock --check", warn=True, pty=False)
    if result.exited != 0:
        raise Exit(
            "uv.lock does not match pyproject.toml — run `uv lock` and "
            "commit the result",
            code=1,
        )
```

**Files**: `tasks/lint/__init__.py` (import and `__all__`),
`tasks/__init__.py` (`ns_lint.add_collection(Collection.from_module(lint.uv_lock))`),
`mise.toml`:

```toml
[tasks."lint:uv-lock:check"]
description = "Fail when uv.lock no longer matches pyproject.toml (uv lock --check)"
depends = ["deps:install:python"]
run = "invoke lint.uv-lock.check"
```

and add `"lint:uv-lock:check"` to `build-system:check.depends` and
`lint:check.depends`.

### Success Criteria:

#### Automated Verification:

- [ ] New and wiring tests pass: `mise run test:unit:tasks --filter "uv_lock or gate_wired"`
- [ ] The check passes on the committed tree: `mise run lint:uv-lock:check`
- [ ] Build-system checks pass: `mise run build-system:check`
- [ ] Full read-only checks pass: `mise run check`

#### Manual Verification:

- [ ] Editing one requirement in `pyproject.toml` without relocking makes
  `mise run lint:uv-lock:check` exit non-zero with "needs to be updated";
  `uv lock` makes it pass again.
- [ ] A throwaway branch carrying that edit fails CI's `check-build-system`
  job and therefore "CI passed".

---

## Phase 2: The written convention

### Overview

State the convention once, beside the Cargo pin conventions.

### Changes Required:

**File**: `tasks/README.md`
**Changes**: a new `### Python build-dependency pins` section after
"Library-backed VCS dependency pins" (before "Contract-suite filtering"),
following that section's rule, reason, enforcing-test structure:

- The five rules as agreed, with rule 1's floor and ceiling meaning and the
  definition "tested means the suite has run green against that version".
- Rule 3's exceptions: each `==` pin carries an `Exact pin:` comment naming
  the check that depends on the exact version.
- Enforcement: `lint:uv-lock:check` in `build-system:check`, run by CI's
  `check-build-system` job. Phase 3 adds the conformance test's path here.
- How to add or change a dependency: edit `pyproject.toml`, run `uv lock`,
  commit both.

**File**: `tasks/CLAUDE.md:3-4`
**Changes**: replace the ruff/pyrefly line with: "Python build dependencies
follow `tasks/README.md#python-build-dependency-pins`: tested floor,
next-major ceiling, `==` only where a named check depends on the exact
version."

**File**: `pyproject.toml`
**Changes**: one comment above `[dependency-groups]`:
`# Pinning convention: tasks/README.md#python-build-dependency-pins`.

**File**: `tasks/README.md` "CI job → local command" table
**Changes**: add `check-build-system` → `mise run build-system:check`
(including `lint:uv-lock:check`).

### Success Criteria:

#### Automated Verification:

- [ ] `mise run check` passes
- [ ] The heading the pointers name exists:
  `grep -n "^### Python build-dependency pins" tasks/README.md`

#### Manual Verification:

- [ ] A reader can answer "how do I declare a new build dependency?" from the
  section alone.

---

## Phase 3: Declarations that follow the convention

### Overview

Model a declared requirement, hold `pyproject.toml` to the convention with a
test, then rewrite the requirements to pass it. Rebase onto `main` after
PR #371 merges first.

The conformance test (step 2) is a new guardrail offered as an option. If it is
declined, step 2 is dropped, step 3 is verified by the resolved-version
comparison and a reading of the manifest, and the requirement model (step 1)
moves to Phase 5, its first other consumer.

### Changes Required:

#### 1. Red then green: the requirement model

**File**: `tests/unit/tasks/shared/test_python_requirements.py` (new), then
`tasks/shared/python_requirements.py` (new).

Tests, written one at a time before the code that passes each:

- `parse("invoke>=3.0.3,<4")` is a `RangedRequirement` with name `invoke`,
  floor `3.0.3`, ceiling `4`.
- `parse("pydantic==2.14.2")` is an `ExactRequirement` with version `2.14.2`.
- `parse("psutil>=6")` and `parse("rich")` raise `UnconventionalRequirement`.
- `next_major_ceiling("3.0.3") == "4"`, `next_major_ceiling("0.13.3") == "0.14"`,
  `next_major_ceiling("6.0.12.20260518") == "7"`.
- `RangedRequirement.follows_convention(locked="3.0.3")` is true for
  `>=3.0.3,<4` and false for `>=3.0.0,<4` (floor below the lock) and
  `>=3.0.3,<5` (ceiling past the next major).

```python
@dataclass(frozen=True)
class RangedRequirement:
    name: str
    floor: str
    ceiling: str

    def follows_convention(self, locked: str) -> bool:
        return (
            self.floor == locked
            and self.ceiling == next_major_ceiling(self.floor)
        )


@dataclass(frozen=True)
class ExactRequirement:
    name: str
    version: str


type DeclaredRequirement = RangedRequirement | ExactRequirement


def parse(requirement: str) -> DeclaredRequirement: ...


def next_major_ceiling(version: str) -> str: ...
```

#### 2. Red: the conformance test over the real manifest

**File**: `tests/unit/tasks/test_python_dependency_pins.py` (new), reading
`pyproject.toml` and `uv.lock` with `tomllib` and reusing `_comment_above` in
the form of `tests/unit/tasks/test_vcs_pin_lockstep.py:44-57`:

- `test_every_ranged_requirement_floors_at_its_locked_version_and_stops_at_the_next_major`
  (parametrised over both groups).
- `test_every_exact_pin_names_the_check_that_depends_on_it`: the comment above
  each `==` line starts `Exact pin:` and names at least one path that exists
  in the repository or one task declared in `mise.toml`.
- `test_no_package_is_declared_in_two_groups`.
- `test_the_lock_resolves_no_pre_release`.

All but the pre-release test fail on today's `pyproject.toml`.

#### 3. Green: rewrite `pyproject.toml` and relock

**File**: `pyproject.toml`

```toml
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
    "httpx>=0.28.1,<0.29",
    "cryptography>=50.0.0,<51",
    # Exact pin: tests/unit/tasks/shared/ci_timing/test_compare_ci_golden.py
    # and the other committed-example tests compare model_dump_json output
    # byte for byte.
    "pydantic==2.14.2",
]
dev = [
    "pytest>=9.0.3,<10",
    "pytest-mock>=3.15.1,<4",
    "pytest-xdist>=3.8.0,<4",
    "types-pyyaml>=6.0.12.20260518,<7",
    "jsonschema>=4.26.0,<5",
    # Exact pin: lint:build-system:check and format:build-system:check run
    # ruff's select = ["ALL"] rule set and formatter over every committed file.
    "ruff==0.15.16",
    # Exact pin: types:build-system:check runs pyrefly's strict preset.
    "pyrefly==1.0.0",
]
```

The `pyyaml`, `httpx` and `cryptography` lines take the range form under
rule 3 as written; the reasons they were exact are answered by the drift
check and per-update pull requests. This choice is passed back to the user
before Phase 3 starts.

Then run `uv lock` and compare resolved versions:

```sh
jj file show -r @- uv.lock > /tmp/before.lock
uv lock
python3 -I -c 'import sys,tomllib; f=lambda p:{(x["name"],x["version"]) for x in tomllib.load(open(p,"rb"))["package"]}; a,b=f(sys.argv[1]),f("uv.lock"); print(sorted(a^b))' /tmp/before.lock
```

The printed list is empty; only `[package.metadata.requires-dev]` changes.

#### 4. Name the enforcement in the convention

**File**: `tasks/README.md`, the Phase 2 section
**Changes**: name `tests/unit/tasks/test_python_dependency_pins.py` beside the
drift check, and list the exact pins with the check each names (pydantic,
ruff, pyrefly).

### Success Criteria:

#### Automated Verification:

- [ ] Model and conformance tests pass: `mise run test:unit:tasks --filter "python_requirements or python_dependency_pins"`
- [ ] The lock matches: `mise run lint:uv-lock:check`
- [ ] The resolved-version comparison above prints `[]`
- [ ] Existing manifest readers still pass: `mise run test:unit:tasks --filter "host_cpu_counts or gate_closure or cache_pins"`
- [ ] Full checks: `mise run check`
- [ ] Full suite: `mise run` exits 0

#### Manual Verification:

- [ ] The pull request description lists every `uv.lock` difference with its
  reason (expected: specifier metadata only).

---

## Phase 4: Dependabot version updates

### Overview

Ask Dependabot for one pull request per `uv` dependency update, weekly,
raising floors. No automatic merging yet.

### Changes Required:

#### 1. Red: configuration test

**File**: `tests/unit/tasks/test_dependabot_config.py` (new), parsing
`.github/dependabot.yml` with `yaml.safe_load`:

- exactly one `updates` entry, `package-ecosystem: uv`, `directory: /`;
- `schedule.interval: weekly`;
- `versioning-strategy: increase`;
- no `groups` key, so each dependency gets its own pull request.

#### 2. Green: the configuration

**File**: `.github/dependabot.yml` (new)

```yaml
version: 2
updates:
  - package-ecosystem: uv
    directory: /
    schedule:
      interval: weekly
    versioning-strategy: increase
```

#### 3. Documentation

**File**: `tasks/README.md`, the Phase 2 section
**Changes**: name the mechanism, its schedule, that Dependabot's own `uv` (0.11
today) relocks, and that `lint:uv-lock:check` fails any pull request whose lock
the pinned `uv` would write differently.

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

Classify a Dependabot pull request as inside the declared ranges or not, and
enable auto-merge only for the first kind.

### Changes Required:

#### 1. Red then green: the classification

**File**: `tests/unit/tasks/shared/test_python_requirements.py`, extending
`tasks/shared/python_requirements.py` with
`stays_inside_declared_ranges(before: str, after: str, changed_files: set[str]) -> bool`,
test first for each case:

- floors raised, ceilings kept → true;
- `uv.lock` only → true;
- a ceiling moved (a major update, or the next minor of a `0.x`) → false;
- an `==` version changed → false;
- a requirement added or removed → false;
- any file other than `pyproject.toml` or `uv.lock` changed → false;
- a requirement that does not parse → false.

An invoke task `deps.update-scope` takes the base and head revisions, reads
`pyproject.toml` at each with `git show`, lists changed files with
`git diff --name-only`, and exits 0 only when the update stays inside the
declared ranges; its tests mock `context.run` the way
`tests/unit/tasks/test_uv_lock.py` does.

#### 2. Red then green: the workflow

**File**: `tests/unit/tasks/test_dependency_update_automerge_workflow.py`
(new):

- triggers on `pull_request` (`opened`, `synchronize`, `reopened`) only;
- the job runs only when `github.event.pull_request.user.login == 'dependabot[bot]'`;
- top-level `permissions: {}`; the job alone has `contents: write` and
  `pull-requests: write`;
- the checkout uses `ref: ${{ github.event.pull_request.base.sha }}`, so no
  code from the pull request runs with the write token;
- the merge step runs `gh pr merge --auto --merge` and only after the
  `deps:update-scope` step succeeds.

The existing guards in `tests/unit/tasks/test_workflows.py`,
`cpu_count_report_rules.py` and `test_job_token_workflow.py` already parametrise
over every workflow, so the new file must also satisfy them.

**File**: `.github/workflows/dependency-update-automerge.yml` (new), written to
pass those tests, with the head commit fetched (`git fetch origin
${{ github.event.pull_request.head.sha }}`) but never checked out.

#### 3. Documentation

**File**: `tasks/README.md`, the Phase 2 section
**Changes**: which updates merge on green CI and which wait for a person; the
repository settings relied on ("Allow auto-merge" on; the `main` ruleset
requiring "CI passed"); and that an automatically merged update reaches the
`main` push pipeline with the next push.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter "python_requirements or update_scope or automerge_workflow"`
- [ ] `mise run lint:workflows:check` (actionlint)
- [ ] `mise run check`
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] Before merging, record in the pull request description the observed
  values of "Allow auto-merge" and the ruleset's required checks
  (`gh api repos/atomicinnovation/accelerator --jq .allow_auto_merge`;
  `gh api repos/atomicinnovation/accelerator/rulesets/<id>`).
- [ ] The next in-range Dependabot pull request gets auto-merge enabled and
  merges after "CI passed"; the next ceiling-crossing or exact-pin one does
  not.

---

## Testing Strategy

### Unit Tests:

- The requirement model: parsing, ceilings for `0.x` and four-part versions,
  floors against the lock.
- The update classification: every way an update can leave its range or its
  files.
- The drift check task, the Dependabot configuration and the automerge
  workflow, each through a parser or mocked context.
- The real manifest and lock, through the conformance test and the committed
  lock check.

### Integration Tests:

- None new; the CI run of each phase's pull request exercises the check in
  `check-build-system`.

### Manual Testing Steps:

1. Drift a requirement on a throwaway branch and see `check-build-system`
   fail.
2. Watch the first Dependabot pull request after Phase 4.
3. Watch the first in-range and the first out-of-range pull request after
   Phase 5.

## Performance Considerations

`uv lock --check` resolves from the lock without network when nothing drifted
(about 3 ms locally); it adds no measurable time to `check-build-system`.

## Migration Notes

Rollback is per phase: revert the phase's commit. Disabling Phase 5 without a
revert means deleting the workflow; Phase 4 keeps proposing updates for a
person to merge.

## References

- Original work item: `meta/work/PP-1111-dependency-pinning-convention-for-the-build-tooling.md`
- Codebase research: `meta/research/codebase/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling.md`
- Pattern for a lint gate: `tasks/lint/git_tokens.py:29-56`
- Pattern for a manifest test: `tests/unit/tasks/test_vcs_pin_lockstep.py:39-144`
