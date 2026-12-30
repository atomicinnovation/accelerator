---
type: "plan"
id: "2026-12-30-PP-1126-install-the-release-jobs-tools-fresh"
title: "Install the Release Jobs' Tools Fresh Implementation Plan"
date: "2026-12-30T14:08:00+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1126"
parent: "work-item:PP-1126"
derived_from: ["codebase-research:2026-12-30-PP-1126-fresh-release-tools-and-checksums-for-minisign-and-mise"]
relates_to: ["work-item:PP-1127"]
tags: ["ci", "security", "github-actions", "mise", "minisign"]
revision: "7d033d77"
repository: "accelerator"
last_updated: "2026-12-30T14:08:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Install the Release Jobs' Tools Fresh Implementation Plan

## Overview

`prerelease` and `release` stop restoring a tools cache, so no other job can
supply the tools that build and sign what we ship. Every job then checks two
more downloads against a pinned checksum: `minisign`, which signs the release,
and mise itself. Tests keep all of it so.

The plan has three phases in one pull request. Each phase passes all checks
alone and could merge alone.

This plan is written against 7d033d77, the head of pull request #390. The build
starts after #390 has merged. Line numbers are for 7d033d77.

## Decisions

All were made on 2026-12-30.

| # | Decision | Made by |
| --- | --- | --- |
| 1 | The mise checksums sit in one map per workflow file, and each step reads them with one expression. The harness assertion that `main.yml` has no workflow-level `env` changes with it. The test fails on an unknown platform and on a missing entry, because the action checks nothing when the value is empty | Coordinator |
| 2 | `minisign` comes from mise's `github` source, with checksums for all four platforms in `mise.lock` and a `bin_path` on Linux. Only this tool is locked again. The lock command in `tasks/README.md`, which leaves out Linux on ARM, is corrected | Coordinator |
| 3 | Linux on ARM and macOS on Intel are proved after the merge, by the `smoke-runtime` jobs on `main`. No virtual machine is started | Coordinator |
| 4 | `test_workflows.py` and `test_gate_job.py` share one checksum table. The new rules sit in modules of their own | Coordinator |
| 5 | `rust` and `cosign` stay as they are | User |
| 6 | One pull request with three phases, because each phase is small and the item's proofs are read from one pull request run | This plan |
| 7 | The tests over the real files sit in `test_workflows.py`, as the item asks. The rules and their breakage cases sit beside it, as `rust_cache_rules.py` does | This plan |

## Current State Analysis

- 19 steps install mise: 18 in `main.yml` and one in `runtime-pin-guard.yml`.
  All have `cache: true`. None has a `sha256`.
- `mise.toml:37` takes `minisign` from the `ubi` source. Its entry in
  `mise.lock` has a version and no checksum.
- `prerelease` (`main.yml:1173`) and `release` (`main.yml:1364`) share a tools
  cache name with `test-e2e` and `smoke-runtime`.
- `smoke-runtime` (`main.yml:1056`) is the only job on Linux on ARM and on macOS
  on Intel. It runs only on `main`, and `prerelease` waits for all four of its
  jobs.
- No test reads `mise.lock`.

### Key Discoveries

What was tried for this plan ran on scratch copies on 2026-12-30.

- **The rules and tests below have run.** The whole `tasks` unit suite ran over
  the finished change, before its modules were split by phase: 13,694 passed and
  11 failed. Those 11 need `minisign`, which that shell had not installed, and
  they passed once it was. After the split, the tests around the changed files
  passed for each phase alone (2,303 for the last). ruff and pyrefly reported
  nothing.
- **A locked install of `minisign` makes no call to GitHub's API.** It installed
  for macOS on ARM and for both Linux platforms while the API limit was used up.
  So this change adds no new way to hit that limit.
- **`minisign` must be installed again after a pull.** Until a developer runs
  `mise install`, the shim says "No version is set for shim: minisign" and the
  signing tests fail. The pull request says so.
- **A name for the map has two traps.** mise reads variables that start with
  `MISE_` as settings. `rust-cache` hashes variables that start with `CARGO`,
  `CC`, `CFLAGS`, `CXX`, `CMAKE` or `RUST`, so such a name would empty every
  cargo cache. `PINNED_MISE_SHA256` avoids both.
- **The harness needs no change, only its test does.** It moves the workflow's
  `env` onto the job it measures (`test_generator.py:923`).
- **The action has no fallback cache key.** It restores an exact key or nothing,
  and the key holds a hash of `mise.toml` and `mise.lock`.

## Desired End State

- Both release jobs have `cache: false`. A `prerelease` log shows 15 tools
  installed and none already installed.
- Every `jdx/mise-action` step gets the right checksum on every platform it runs
  on.
- `mise.lock` holds four checksums for `minisign`, so 13 of the 15 tools have
  one.
- A test fails, and names the place, when any of this is undone or when an
  upgrade leaves one of its places behind.
- `tasks/README.md` says what is protected, what is not, and how to upgrade.

## What We're NOT Doing

- No change to the cargo cache, or to other jobs' right to save cache entries:
  PP-1127.
- No change to `cosign` or `rust`. How `cosign` leaves the `ubi` source is a
  separate question that is with the user.
- No upgrade of mise.
- No retry around the install steps.
- No shared list with `release_fidelity.py`. Its list of six actions is equal
  today, but it asks whether an action sets a build variable. Ours asks whether
  it restores a cache.
- No run, re-run or dispatch of a workflow, and no deletion of a cache.

## Implementation Approach

Work test first. In each phase, write the rule's tests, see them fail for the
reason given, then make the change. Each commit passes `mise run check` and the
unit tests, so the failing state is seen but not committed.

The checksums come before `cache: false`. The release jobs then never download
an unchecked `minisign` or mise.

| Commit | Phase | Content |
| --- | --- | --- |
| 1 | 1 | Test helpers: the four platforms, and copies of the workflow files |
| 2 | 1 | `minisign` from the `github` source, its four checksums, and the test |
| 3 | 1 | The corrected `mise.lock` instructions |
| 4 | 2 | One table of mise checksums, used by the gate job's test |
| 5 | 2 | The map and the 19 `sha256` inputs, the test, and the harness assertion |
| 6 | 3 | `cache: false` in the two release jobs, and the test |
| 7 | 3 | The README section |

Commits 1 and 4 are apart so that commit 2 or commit 5 can be reverted without
taking away something a later commit uses. This was tried: see
[How to go back](#how-to-go-back).

Before the first commit, look again at `main` after #390 has merged. Count the
`jdx/mise-action` steps in `.github/workflows`. If there are not 19, or if one
sets its own `sha256`, adapt this plan and the item's count first. Pull request
#391 also changes `main.yml`.

## Phase 1: Check minisign against a checksum

### Overview

`minisign` moves to a source that can be checked, with a checksum on all four
platforms. A test fails if one is lost.

### Changes Required

#### 1. Test helpers (commit 1)

**File**: `tests/unit/tasks/tool_platforms.py`

```python
from enum import StrEnum, unique


@unique
class ToolPlatform(StrEnum):
    LINUX_X64 = "linux-x64"
    LINUX_ARM64 = "linux-arm64"
    MACOS_X64 = "macos-x64"
    MACOS_ARM64 = "macos-arm64"
```

**File**: `tests/unit/tasks/workflow_copies.py`

```python
from pathlib import Path
from typing import Any

from tasks.ci_experiment.workflow import Workflow
from tests.unit.tasks.workflow_model import workflow_paths

REPO_ROOT = Path(__file__).resolve().parents[3]

type Workflows = dict[str, Workflow]


def repository_workflows() -> Workflows:
    return {
        path.name: Workflow.load(path.read_text())
        for path in workflow_paths(REPO_ROOT / ".github/workflows")
    }


def job_in(workflows: Workflows, file_name: str, job_id: str) -> dict[str, Any]:
    return workflows[file_name].document["jobs"][job_id]


def step_using(job: dict[str, Any], action: str) -> dict[str, Any]:
    return next(
        step
        for step in job["steps"]
        if step.get("uses", "").startswith(f"{action}@")
    )
```

Phases 2 and 3 use the second module. Commit 1 has no test of its own, because
the helpers have no behaviour apart from the tests that use them.

#### 2. The test (commit 2)

**File**: `tests/unit/tasks/minisign_lock_rules.py`

```python
import re
from collections.abc import Mapping
from typing import Any

from tests.unit.tasks.tool_platforms import ToolPlatform

MINISIGN_REPOSITORY = "jedisct1/minisign"

_SHA256_CHECKSUM = re.compile(r"sha256:[0-9a-f]{64}")


def minisign_lock_findings(lock: Mapping[str, Any]) -> list[str]:
    entries = [
        entry
        for name, locked in lock["tools"].items()
        if MINISIGN_REPOSITORY in name
        for entry in locked
    ]
    if not entries:
        return [f"minisign {', '.join(ToolPlatform)}: no entry in mise.lock"]
    return [
        f"minisign {platform}: no SHA-256 checksum in mise.lock; add it by "
        "hand, because the release publishes none for mise to record"
        for entry in entries
        for platform in ToolPlatform
        if not _SHA256_CHECKSUM.fullmatch(
            entry.get(f"platforms.{platform}", {}).get("checksum", "")
        )
    ]
```

It finds the tool by its repository and not by its source, so a move to another
source does not escape it.

**File**: `tests/unit/tasks/test_minisign_lock_rules.py`

| Test | Case |
| --- | --- |
| `test_a_platform_without_a_minisign_checksum_is_found` | Each of the four platforms: the finding names it |
| `test_a_missing_minisign_entry_is_found_on_every_platform` | No entry: the finding names all four |
| `test_the_lock_follows_the_pinned_version_of_minisign` | The lock's version, and the version in each of its four URLs, equal the pin in `mise.toml` |

The last test closes a gap: someone who edits only the version by hand would
install the old program under the new number.

**File**: `tests/unit/tasks/test_workflows.py`

```python
def test_the_lock_holds_a_checksum_of_minisign_for_every_platform():
    lock = tomllib.loads((REPO_ROOT / "mise.lock").read_text())

    assert minisign_lock_findings(lock) == []
```

**Red**: this test names all four platforms on today's file.

#### 3. The tool (commit 2)

**File**: `mise.toml`

Replace the `ubi` line, and delete the comment above it. The comment repeats
what the test and the README say. The comment above `cosign` stays.

```toml
"github:jedisct1/minisign" = { version = "0.12", platforms = { linux-arm64 = { bin_path = "minisign-linux/aarch64" }, linux-x64 = { bin_path = "minisign-linux/x86_64" } } }
```

The Linux archive holds two programs. Without `bin_path`, mise puts neither on
the path.

**File**: `mise.lock`

Remove the `ubi:jedisct1/minisign` entry and its options. Add this one by hand,
in alphabetical order after the `aqua` entries:

```toml
[[tools."github:jedisct1/minisign"]]
version = "0.12"
backend = "github:jedisct1/minisign"

[tools."github:jedisct1/minisign"."platforms.linux-arm64"]
checksum = "sha256:9a599b48ba6eb7b1e80f12f36b94ceca7c00b7a5173c95c3efc88d9822957e73"
url = "https://github.com/jedisct1/minisign/releases/download/0.12/minisign-0.12-linux.tar.gz"
url_api = "https://api.github.com/repos/jedisct1/minisign/releases/assets/220886623"

[tools."github:jedisct1/minisign"."platforms.linux-x64"]
checksum = "sha256:9a599b48ba6eb7b1e80f12f36b94ceca7c00b7a5173c95c3efc88d9822957e73"
url = "https://github.com/jedisct1/minisign/releases/download/0.12/minisign-0.12-linux.tar.gz"
url_api = "https://api.github.com/repos/jedisct1/minisign/releases/assets/220886623"

[tools."github:jedisct1/minisign"."platforms.macos-arm64"]
checksum = "sha256:89000b19535765f9cffc65a65d64a820f433ef6db8020667f7570e06bf6aac63"
url = "https://github.com/jedisct1/minisign/releases/download/0.12/minisign-0.12-macos.zip"
url_api = "https://api.github.com/repos/jedisct1/minisign/releases/assets/220895743"

[tools."github:jedisct1/minisign"."platforms.macos-x64"]
checksum = "sha256:89000b19535765f9cffc65a65d64a820f433ef6db8020667f7570e06bf6aac63"
url = "https://github.com/jedisct1/minisign/releases/download/0.12/minisign-0.12-macos.zip"
url_api = "https://api.github.com/repos/jedisct1/minisign/releases/assets/220895743"
```

Do not run `mise lock` for this. It would write no checksums, and it needs
GitHub's API. Do not run it without a tool name at all: it moves other tools to
other files.

Before the commit, take each checksum again:

1. Download the two archives and their `.minisig` files into a new scratch
   folder.
2. Compare the SHA-256 of each archive with the value above.
3. Check each signature with the public key in the project's README at tag 0.12.

#### 4. The instructions (commit 3)

**File**: `tasks/README.md`, the last bullet of "Isolation" (`:3056`)

> - **`mise.lock` refresh.** The committed `mise.lock` hash-pins the tools in
>   `[tools]`, except `rust` and `cosign`. After **any** `[tools]` edit, lock the
>   edited tool alone, for all four platforms, and commit the result: `mise lock
>   --platform linux-x64,linux-arm64,macos-x64,macos-arm64 <tool>`. Without a tool
>   name the command also moves unrelated tools to other files. Read the diff
>   before committing: when GitHub refuses its requests, `mise lock` writes an
>   entry with no platforms and still exits 0, and the next locked install fails.
>   `minisign` publishes no checksums, so `mise lock` writes none: download its
>   two archives, check their signatures, and add the four `checksum` lines by
>   hand. The lock covers **neither** the rustup nightly nor either tool built
>   against it: three accepted unverified surfaces, all confined to this lane.

**File**: `mise.toml`, the first sentences of the comment above `lockfile`

```toml
# Hash-pin the tool artifacts via a committed mise.lock (relock the edited tool
# + commit on any [tools] edit). Does NOT cover the ubi-backed cosign, the
# rustup-managed stable toolchain or the rustup-managed nightly
```

This comment exists already and would be wrong after the change. It is corrected
and not extended.

### Success Criteria

#### Automated Verification

- [ ] The new tests pass: `mise run test:unit:tasks --filter "minisign"`
- [ ] The signing tests pass: `mise run test:unit:tasks --filter "signing"`
- [ ] The launcher's signing test passes: `mise run test:unit:cli --filter
      "binary(tree_resolution)"`
- [ ] `mise install --locked` ends with no change to `mise.lock`
- [ ] `mise run check` exits 0

#### Manual Verification

Use a scratch copy of `mise.toml` and `mise.lock` that holds only `minisign`,
with mise's data, cache, state and config folders in the scratch folder.

- [ ] With the right checksum the install passes, and with a wrong one it fails
      with a checksum mismatch, on each platform:
  - macOS on ARM: on this machine
  - macOS on Intel: mise's Intel program under Rosetta
  - Linux on x64 and on ARM: `MISE_OS=linux` with `MISE_ARCH=x64` or `arm64`
- [ ] On macOS on ARM, `minisign -v` reports 0.12
- [ ] For each Linux platform, `file` on the program in the folder that
      `bin_path` names shows an ELF program for that processor
- [ ] The pull request names the three platforms that were tried without a
      machine of that kind

---

## Phase 2: Check mise itself against a checksum

### Overview

Every step that installs mise checks it. A test works out what each step gets on
each platform, and compares it with the table.

### Changes Required

#### 1. One table (commit 4)

**File**: `tests/unit/tasks/mise_release_checksums.py`

```python
from collections.abc import Mapping

from tests.unit.tasks.tool_platforms import ToolPlatform

MISE_PROGRAM_SHA256: Mapping[str, Mapping[ToolPlatform, str]] = {
    "2026.10.8": {
        ToolPlatform.LINUX_X64: (
            "c72477ae6c3a8e7d817a322f43da70e4643e75ee5c21265f1c19c894273b7428"
        ),
        ToolPlatform.LINUX_ARM64: (
            "6ee0bd8173f1347514f4974d55fb1fae13aa7f6de0a55338adbefa0667cad7e5"
        ),
        ToolPlatform.MACOS_X64: (
            "a122fd04db5f2da07d24528ed61109bc82142ca44e821d4faafa05650f6ba627"
        ),
        ToolPlatform.MACOS_ARM64: (
            "dd77de9a7574e38d8409fb06fa85e1581415896639d075987791d8c4e5a57b73"
        ),
    },
}


def mise_program_sha256(version: object, platform: ToolPlatform) -> str | None:
    return MISE_PROGRAM_SHA256.get(str(version), {}).get(platform)
```

**File**: `tests/unit/tasks/ci_experiment/test_gate_job.py:88-104`

Delete `MISE_RELEASE_LINUX_X64_BINARY_SHA256` and use the table. This commit
changes no behaviour, and the test passes before and after it.

```python
def test_the_gate_verifies_its_mise_binary_against_its_release_checksum():
    inputs = _mise_install().inputs

    assert inputs.get("sha256") == mise_program_sha256(
        inputs.get("version"), ToolPlatform.LINUX_X64
    ), (
        "record the checksums of this mise version from its SHASUMS256.txt in "
        "mise_release_checksums.py and in the gate together"
    )
```

The gate job's own constant stays. It is the value the gate uses, and the table
is what it must equal.

Before the commit, compare all four values with the lines
`mise-v2026.10.8-<platform>` in the release's `SHASUMS256.txt`. The lines for
the archives end in `.tar.gz` or `.tar.zst` and are the wrong ones.

#### 2. The test (commit 5)

**File**: `tests/unit/tasks/mise_checksum_rules.py`

```python
import json
from collections.abc import Iterator, Mapping
from typing import Any

from tasks.ci_experiment.workflow import MISE_ACTION, Job, Step, Workflow
from tasks.shared.baseline_inventory.workflow_jobs import workflow_jobs
from tests.unit.tasks.mise_release_checksums import mise_program_sha256
from tests.unit.tasks.tool_platforms import ToolPlatform

PINNED_MISE_SHA256 = "PINNED_MISE_SHA256"
PINNED_SHA256_OF_THIS_RUNNER = (
    f"${{{{ fromJSON(env.{PINNED_MISE_SHA256})"
    "[format('{0}-{1}', runner.os, runner.arch)] }}"
)
RUNNER_OS_AND_ARCH: Mapping[ToolPlatform, str] = {
    ToolPlatform.LINUX_X64: "Linux-X64",
    ToolPlatform.LINUX_ARM64: "Linux-ARM64",
    ToolPlatform.MACOS_X64: "macOS-X64",
    ToolPlatform.MACOS_ARM64: "macOS-ARM64",
}
PLATFORM_OF_RUNNER_LABEL: Mapping[str, ToolPlatform] = {
    "ubuntu-latest": ToolPlatform.LINUX_X64,
    "ubuntu-24.04": ToolPlatform.LINUX_X64,
    "ubuntu-24.04-arm": ToolPlatform.LINUX_ARM64,
    "macos-latest": ToolPlatform.MACOS_ARM64,
    "macos-15-intel": ToolPlatform.MACOS_X64,
}


def mise_checksum_findings(workflows: Mapping[str, Workflow]) -> list[str]:
    return [
        f"{file_name} {finding}"
        for file_name, workflow in workflows.items()
        for finding in _workflow_findings(workflow)
    ]


def _workflow_findings(workflow: Workflow) -> Iterator[str]:
    labels = _runner_labels_by_job(workflow)
    for job, step in workflow.all_steps():
        if step.action != MISE_ACTION:
            continue
        for label in labels[job.id]:
            platform = PLATFORM_OF_RUNNER_LABEL.get(label)
            if platform is None:
                yield (
                    f"{job.id}: sha256 cannot be checked, because the "
                    f"platform of runner {label!r} is unknown"
                )
            elif finding := _checksum_finding(workflow, job, step, platform):
                yield f"{job.id} {platform}: {finding}"


def _runner_labels_by_job(workflow: Workflow) -> dict[str, list[str]]:
    return {
        job.key: sorted(
            {
                label
                for instance in job.instance_names
                for label in job.labels_of(instance)
            }
        )
        for job in workflow_jobs(workflow.dump())
    }


def _checksum_finding(
    workflow: Workflow, job: Job, step: Step, platform: ToolPlatform
) -> str | None:
    version = step.inputs.get("version")
    expected = mise_program_sha256(version, platform)
    if expected is None:
        return (
            f"no checksum of mise {version} is recorded; take the line for "
            "the program from its SHASUMS256.txt"
        )
    if "sha256" not in step.inputs:
        return "sha256 is missing"
    handed = _as_the_runner_evaluates(
        str(step.inputs["sha256"]),
        {
            **_environment(workflow.document),
            **_environment(job.definition),
            **_environment(step.definition),
        },
        platform,
    )
    if handed != expected:
        return f"sha256 is {handed!r}, not {expected!r}"
    return None


def _environment(definition: Mapping[str, Any]) -> Mapping[str, Any]:
    return definition.get("env") or {}


def _as_the_runner_evaluates(
    sha256: str, environment: Mapping[str, Any], platform: ToolPlatform
) -> str:
    if sha256 != PINNED_SHA256_OF_THIS_RUNNER:
        return sha256
    pinned = json.loads(environment.get(PINNED_MISE_SHA256, "{}"))
    return pinned.get(RUNNER_OS_AND_ARCH[platform], "")
```

It understands one expression, the one the workflows use. Any other text counts
as a fixed value, so another expression fails. The runner labels come from
`labels_of`, which resolves the matrix and `test-e2e`'s changed label.

**File**: `tests/unit/tasks/test_mise_checksum_rules.py`

| Test | Case |
| --- | --- |
| `test_a_missing_checksum_is_found` | No `sha256` in `release`, in `check-cli` and in `guard-pins` |
| `test_a_platform_that_comes_out_empty_is_found` | The Linux ARM value is empty |
| `test_a_platform_left_out_of_the_pinned_checksums_is_found` | The macOS Intel entry is gone |
| `test_a_job_that_empties_the_pinned_checksums_is_found` | A job sets the variable itself |
| `test_a_checksum_that_differs_from_the_release_is_found` | A wrong value in `runtime-pin-guard.yml` |
| `test_a_mise_version_without_recorded_checksums_is_found` | A version that is not in the table |
| `test_a_runner_of_an_unknown_platform_is_found` | A job on `windows-latest` |

Each asserts the start of the one finding: the file, the job, the platform and
`sha256`. The tests take no mise version from the code, so a mise upgrade does
not change them.

**File**: `tests/unit/tasks/test_workflows.py`

```python
def test_every_mise_action_checks_mise_against_its_release_checksum():
    assert mise_checksum_findings(repository_workflows()) == []
```

**Red**: 26 findings, one for each step and platform, all "sha256 is missing".

#### 3. The workflows (commit 5)

**Files**: `.github/workflows/main.yml` and
`.github/workflows/runtime-pin-guard.yml`

Above `jobs:` in both files:

```yaml
env:
  PINNED_MISE_SHA256: >-
    {"Linux-X64":
    "c72477ae6c3a8e7d817a322f43da70e4643e75ee5c21265f1c19c894273b7428",
    "Linux-ARM64":
    "6ee0bd8173f1347514f4974d55fb1fae13aa7f6de0a55338adbefa0667cad7e5",
    "macOS-X64":
    "a122fd04db5f2da07d24528ed61109bc82142ca44e821d4faafa05650f6ba627",
    "macOS-ARM64":
    "dd77de9a7574e38d8409fb06fa85e1581415896639d075987791d8c4e5a57b73"}
```

After `version` in each of the 19 steps:

```yaml
          sha256: >-
            ${{ fromJSON(env.PINNED_MISE_SHA256)[format('{0}-{1}',
            runner.os, runner.arch)] }}
```

`runtime-pin-guard.yml` runs only on Linux on x64. It holds all four values too,
so that both files are changed in the same way at an upgrade.

#### 4. The harness assertion (commit 5)

**File**: `tests/unit/tasks/ci_experiment/test_generator.py:237-245`

```python
    main = _main().document
    main_job = main["jobs"][job_id]

    generated = _generated(job_id)

    job = _job_under_test(generated, job_id)
    assert set(generated.document["jobs"]) == {GATE_JOB_ID, job_id}
    assert job["runs-on"] == main_job["runs-on"]
    assert job["env"] == {**main["env"], **main_job.get("env", {})}
```

**Red**: with the workflows changed and this line not, 13 cases fail, one for
each job the harness supports.

### Success Criteria

#### Automated Verification

- [ ] The new tests pass: `mise run test:unit:tasks --filter
      "mise_checksum or mise_action or gate_job"`
- [ ] The harness's tests pass: `mise run test:unit:tasks --filter
      "ci_experiment"`
- [ ] actionlint accepts both files, as part of `mise run check`
- [ ] `mise run check` exits 0

#### Manual Verification

- [ ] The pinned action's own script fails with "SHA256 mismatch" on a wrong
      checksum, and the pull request quotes its output. Run the `dist/index.js`
      of commit `e6a8b397…` with `node`, with `HOME` and every `MISE_*_DIR` in a
      new scratch folder, `INPUT_VERSION=2026.10.8`, `INPUT_INSTALL=false`,
      `INPUT_CACHE=false` and a wrong `INPUT_SHA256`
- [ ] The same command with the right checksum passes

---

## Phase 3: Give the release jobs no tools cache

### Overview

Two lines change. The test keeps them, and keeps the cargo cache names apart
from other jobs.

### Changes Required

#### 1. The test (commit 6)

**File**: `tests/unit/tasks/release_cache_rules.py`

```python
from collections.abc import Iterator, Mapping

from tasks.ci_experiment.workflow import (
    CHECKOUT_ACTION,
    MISE_ACTION,
    RUST_CACHE_ACTION,
    Job,
    Step,
    Workflow,
)

RELEASE_WORKFLOW = "main.yml"
RELEASE_JOBS = ("prerelease", "release")
ACTIONS_THAT_RESTORE_NO_UNLISTED_CACHE = frozenset(
    {
        "actions/attest-build-provenance",
        CHECKOUT_ACTION,
        "actions/create-github-app-token",
        "actions/download-artifact",
        MISE_ACTION,
        RUST_CACHE_ACTION,
    }
)
ACTIONS_THAT_SAVE_A_NAMED_CACHE = ("actions/cache", "actions/cache/save")
EXPERIMENT_CACHE_PREFIX = "ci-experiment-"
RUST_CACHE_NAME = "v0-rust-"
OWN_CACHE_PINS = "${{ steps.cache-pins.outputs.key }}"


def release_cache_findings(workflows: Mapping[str, Workflow]) -> list[str]:
    return [
        *(
            f"{RELEASE_WORKFLOW} {job_id}: {finding}"
            for job_id in RELEASE_JOBS
            for finding in _release_job_findings(
                workflows[RELEASE_WORKFLOW].jobs.get(job_id)
            )
        ),
        *(
            f"{file_name} {job.id}: {finding}"
            for file_name, workflow in workflows.items()
            for job in workflow.jobs.values()
            for finding in _shared_name_findings(file_name, job)
        ),
    ]


def _release_job_findings(job: Job | None) -> Iterator[str]:
    if job is None:
        yield "the job is missing"
        return
    if not any(step.action == MISE_ACTION for step in job.steps):
        yield f"no {MISE_ACTION} step"
    for step in job.steps:
        if (
            step.action is not None
            and step.action not in ACTIONS_THAT_RESTORE_NO_UNLISTED_CACHE
        ):
            yield f"{step.action} is not a listed action"
        if step.action == MISE_ACTION:
            yield from _tools_cache_findings(step)
        if step.action == RUST_CACHE_ACTION:
            yield from _cargo_cache_findings(step)


def _tools_cache_findings(step: Step) -> Iterator[str]:
    if "cache" not in step.inputs:
        yield f"{MISE_ACTION} sets no cache input, which must be false"
    elif step.inputs["cache"] is not False:
        yield (
            f"{MISE_ACTION} sets cache to {step.inputs['cache']!r}, not to "
            "the boolean false"
        )


def _cargo_cache_findings(step: Step) -> Iterator[str]:
    for name in sorted(set(step.inputs) - {"key", "workspaces"}):
        yield f"{RUST_CACHE_ACTION} sets {name}"
    workspaces = str(step.inputs.get("workspaces", "")).split("\n")
    if [line.strip() for line in workspaces if line.strip()] != ["cli"]:
        yield f"{RUST_CACHE_ACTION} sets workspaces to other than cli"


def _shared_name_findings(file_name: str, job: Job) -> Iterator[str]:
    is_release_job = job.id in RELEASE_JOBS
    if is_release_job and file_name != RELEASE_WORKFLOW:
        yield f"the job id belongs to {RELEASE_WORKFLOW}"
    for step in job.steps:
        if step.action == RUST_CACHE_ACTION and not is_release_job:
            yield from _borrowed_cargo_name_findings(step)
        if step.action in ACTIONS_THAT_SAVE_A_NAMED_CACHE and str(
            step.inputs.get("key", "")
        ).startswith((RUST_CACHE_NAME, "${{")):
            yield (
                f"{step.action} sets a key that can name a cargo cache: "
                f"{step.inputs['key']}"
            )


def _borrowed_cargo_name_findings(step: Step) -> Iterator[str]:
    inputs = step.inputs
    if "add-job-id-key" in inputs:
        yield f"{RUST_CACHE_ACTION} sets add-job-id-key"
    if "prefix-key" in inputs and not str(inputs["prefix-key"]).startswith(
        EXPERIMENT_CACHE_PREFIX
    ):
        yield (
            f"{RUST_CACHE_ACTION} sets prefix-key to {inputs['prefix-key']!r}"
        )
    if inputs.get("shared-key", OWN_CACHE_PINS) != OWN_CACHE_PINS:
        yield (
            f"{RUST_CACHE_ACTION} sets shared-key to {inputs['shared-key']!r}"
        )
```

`cache` is compared with `is not False`. `is_switched_off` in `cache_actions.py`
would accept the text `'false'`, which the item refuses.

**File**: `tests/unit/tasks/test_release_cache_rules.py`, with 34 cases

| Row | Cases | Jobs |
| --- | --- | --- |
| a | The job is gone; its mise step is gone | Both release jobs |
| b | No `cache`; `true`; `'false'`; an expression | Both release jobs |
| c | `actions/cache`; `someone-else/checkout` | Both release jobs |
| d | `shared-key` is set; a second workspace | Both release jobs |
| e | `add-job-id-key`; `prefix-key: v0-rust`; `shared-key: prerelease` | `check-cli` |
| e, allowed | `prefix-key: ci-experiment-…`; the job's own `cache-pins` output | `check-cli` |
| f | `v0-rust-…` and a leading expression, in `actions/cache` and in `actions/cache/save` | `check-docs` |
| g | A job with each of the two ids in `runtime-pin-guard.yml` | |

Each case asserts the whole list of findings, so a breakage that also reports
something else fails.

**File**: `tests/unit/tasks/test_workflows.py`

```python
def test_the_release_jobs_restore_no_cache_but_their_own_cargo_cache():
    assert release_cache_findings(repository_workflows()) == []
```

**Red**: two findings, `main.yml prerelease: jdx/mise-action sets cache to True,
not to the boolean false`, and the same for `release`.

#### 2. The release jobs (commit 6)

**File**: `.github/workflows/main.yml`, in the `jdx/mise-action` steps of
`prerelease` and `release`

```yaml
          cache: false
```

#### 3. The README section (commit 7)

**File**: `tasks/README.md`, after "Compiling cargo calls"

It holds every fact of the item's "README text". It also lists every place that
an upgrade changes, and names the table's new home.

> ### The release jobs' caches
>
> `prerelease` and `release` install their mise tools fresh on every run
> (`cache: false` on their `jdx/mise-action` step). `mise.lock` checks what mise
> downloads, not what a cache restores, and test jobs that run third-party
> packages can write to the caches of `main`.
>
> `mise.lock` holds a checksum for 13 of the 15 tools. `rust` and `cosign` have
> only a pinned version. rustup checks its downloads against Rust's own release
> list, and the release jobs never run `cosign`.
>
> Every `jdx/mise-action` step checks mise itself against a pinned checksum for
> its platform. If `sha256` is empty, the action checks nothing, without a word.
>
> When you upgrade mise, change these together; a test names each one you forget:
>
> - `min_version` in `mise.toml`, and `version` in every `jdx/mise-action` step
> - `PINNED_MISE_SHA256` in each workflow file, and the table in
>   `tests/unit/tasks/mise_release_checksums.py`. Take the four checksums from
>   the release's `SHASUMS256.txt`: the lines for the program itself, not for the
>   archives
> - `GATE_MISE_VERSION` and `GATE_MISE_LINUX_X64_SHA256` in
>   `tasks/ci_experiment/gate_job.py`, and the same two values in the fixture
>   `tests/unit/tasks/fixtures/ci-experiment/compliant.yml`
> - `TOKEN_EXPORTS_AUDITED_WITH_MISE` in `tests/unit/tasks/job_token_rules.py`,
>   after the audit it names
>
> When you upgrade `minisign`, change its version in `mise.toml` and lock it as
> "`mise.lock` refresh" below describes, with a checksum on all four platforms.
> Check that its Linux archive still holds the two folders that `bin_path` names.
>
> Both jobs still restore a cargo cache, `v0-rust-…-prerelease-…` and
> `v0-rust-…-release-…`. No other job uses those names, but a name is not a
> barrier: any `main` job that may write to the cache could save an entry under
> them. The cargo cache is restored after the tools and could change them too. So
> fresh tools protect against a changed tools cache, and not against a changed
> cargo cache.
>
> `test_workflows.py` fails if a release job gets a tools cache, uses an action
> the test does not list, or shares its cargo cache names. Before you add an
> action to the list in `release_cache_rules.py`, check that it restores no cache.
> Count any new job that builds or signs what we ship as a release job. When the
> version of `mise-action` or `rust-cache` changes, check again what it restores.
>
> If a download fails, mise retries it three times; the download of mise itself is
> tried once. If the install still fails, nothing has been signed or published.
> The next push to `main` makes a new prerelease. For a stable release, re-run the
> failed job.
>
> To empty the cargo cache, a maintainer deletes the two jobs' `v0-rust-…` entries
> on `main` by hand. The next build is then cold.

### Success Criteria

#### Automated Verification

- [ ] The new tests pass: `mise run test:unit:tasks --filter
      "release_cache or release_jobs"`
- [ ] The whole local run passes: `mise run` exits 0
- [ ] The diff of `.github/workflows` holds only the two `cache` lines, the 19
      `sha256` inputs and the two maps

#### Manual Verification

- [ ] The README section states every fact in the item's "README text", read
      side by side

---

## What an Upgrade Must Change

The rows for mise, and the first for `minisign`, were tried on a scratch copy.
The others follow from the test cases and from what the install does.

| Upgrade of | Place | The test that names a forgotten one |
| --- | --- | --- |
| mise | `min_version` in `mise.toml`; `version` in 19 steps | `test_every_mise_action_installs_the_mise_floor` |
| mise | `PINNED_MISE_SHA256` in two workflow files | `test_every_mise_action_checks_mise_against_its_release_checksum` |
| mise | The table in `mise_release_checksums.py` | The same test: "no checksum of mise … is recorded" |
| mise | `GATE_MISE_VERSION` in `gate_job.py` | `test_the_gate_installs_the_mise_main_uses` |
| mise | `GATE_MISE_LINUX_X64_SHA256` in `gate_job.py` | `test_the_gate_verifies_its_mise_binary_against_its_release_checksum` |
| mise | Both values in the fixture `compliant.yml` | `test_the_compliant_fixture_holds_the_canonical_gate` |
| mise | `TOKEN_EXPORTS_AUDITED_WITH_MISE` in `job_token_rules.py` | `test_the_compliant_base_has_no_findings` |
| `minisign` | The version in `mise.toml`, or the version and URLs in `mise.lock` | `test_the_lock_follows_the_pinned_version_of_minisign` |
| `minisign` | The four checksums, when `mise lock` wrote the entry | `test_the_lock_holds_a_checksum_of_minisign_for_every_platform` |
| `minisign` | A checksum of the old version | No test. The install fails with a mismatch, in the pull request for two platforms, and in `smoke-runtime` for the other two. Both Linux platforms share one archive, and so do both macOS ones |
| `minisign` | `bin_path`, if the archive's folders change | On Linux on x64, `test_signing.py` fails. On Linux on ARM nothing runs `minisign`, so the README asks for a look |

A mise upgrade past 2026.11.14 is blocked until `cosign` leaves the `ubi`
source.

## Testing Strategy

- **Unit tests** cover every breakage in the item's table, over copies of the
  real files. A copy always starts from files that pass, so each case shows one
  fault.
- **No test needs the network.** The checksums are compared with a table, not
  with a download.
- **`cli/verify/tests/verify.rs` is not proof.** It skips when `minisign` is not
  on the path, even in CI. `test_signing.py` and
  `cli/launcher/tests/tree_resolution.rs` fail in CI instead, so the proof rests
  on those two.

## Proofs, and When Each One Comes

| When | What | How |
| --- | --- | --- |
| Before the pull request | Every breakage is named | The unit tests |
| Before the pull request | The checksums are the published ones | Downloads and `SHASUMS256.txt` |
| Before the pull request | A wrong checksum stops the install, and stops the action | Scratch runs, quoted in the pull request |
| The pull request's run | GitHub works out the expression, on Linux x64 and macOS ARM | The log of each install step shows its inputs. `sha256` must show the right value and not be empty |
| The pull request's run | Every job a pull request starts installs `minisign` with its checksum, and signs with it | The cache is cold, so the log shows it installed. `test_signing.py` and `cli/launcher` pass on both systems |
| The first `main` runs | The same on Linux ARM and macOS Intel, and in `assemble-runtime` and `check-measure-harness` | The logs of those jobs, with `sha256` read again |
| The first `prerelease` | No tools cache | "15 installed", none already installed, no cache line for tools, and a cargo key with `-prerelease-Darwin-arm64-` |
| Three `prerelease` runs | The added time | The length of each install step, recorded in the item |
| The next daily run, 06:17 UTC | `runtime-pin-guard.yml` | Its install step |
| The next approved release | `release` and `build-docs` | Their install steps. This does not hold the item open |

No job runs `minisign` on Linux on ARM, so its place on the path there is shown
only by the scratch run of phase 1. A wrong `bin_path` there would harm nothing
we ship.

Read logs with `gh run view --log`. Record run ids in the item through the
work-item skills.

## Performance Considerations

- **One cold tools cache for every job.** The change to `mise.toml` and
  `mise.lock` gives each tools cache a new key. The first run of the pull
  request, and the first run on `main` after the merge, find no entry. Each
  macOS install then takes about 33 seconds, and each job spends 7 to 36 seconds
  once to save. An open pull request sees the same after it takes in `main`.
- **This is ordinary.** `main` holds entries from five such changes between 23
  and 30 December. One set for `main` is 14 entries and 5.3 GB. The release jobs save
  none, and the number of names does not change. The old entries expire by
  themselves, and nobody deletes one.
- **Commit the three phases to one pull request**, so that this happens once.
  Later commits that leave `mise.toml` and `mise.lock` alone keep the new cache.
- **Timing samples.** Do not use install times from the first run after the
  merge for the CI timing baseline.
- **`prerelease` itself**: about no added time, as the item records.

## How to Go Back

Nothing here can harm a published release. An install step that fails stops the
job before it has committed, tagged, signed or published anything.

### At once after the merge

Whoever does this item watches the first run on `main` until `smoke-runtime` and
`prerelease` have ended. `prerelease` waits for all four `smoke-runtime` jobs, so
one failure there holds back every prerelease.

If an install step fails, read its log first:

| What the log says | What it means | What to do at once |
| --- | --- | --- |
| A download failed: a time-out, a 5xx or a rate limit | Not this change | Tell the user. The next push to `main` tries again, and a maintainer may re-run the job. If the next run fails in the same way, treat it as the row that fits the tool |
| `SHA256 mismatch … for …/bin/mise` | The mise checksum for that platform is wrong, or the download is | Compare the value with `SHASUMS256.txt`. If ours is wrong, correct it in both files and the table. If ours is right, stop and tell the user: the download may have been changed. Do not revert |
| `sha256` is empty in the step's inputs, but the step passed | GitHub gives another `runner.os` or `runner.arch` than expected, and nothing was checked | Prereleases still work. Correct the key in the map and the test |
| A checksum mismatch for `minisign` | As for mise | Compare with the published archive and its signature. If ours is wrong, correct it. If ours is right, stop and tell the user. Do not revert |
| `minisign` cannot be installed for another reason | The `github` source does not work on that platform | Revert commit 2 |
| The expression itself fails | GitHub does not accept the form on that runner | Revert commit 5 |

A correction or a revert is a small pull request of its own. Raise it at once and
ask the user to merge it. If the cause is not clear after one reading of the log,
and it is not a mismatch, revert first and look for the cause afterwards.

### If the first prerelease fails

| Where it fails | What to do |
| --- | --- |
| At the install step | The table above. If only the fresh install is at fault, revert commit 6: two lines and its test |
| At "Sign prerelease", with an error from `minisign` | Nothing is published yet. Revert commit 2 |
| Later | Not this change: no later step uses what changed. Follow `RELEASING.md` |

### The reverts

Each revert was tried on a scratch copy of the finished tree, and the tests
around it passed.

| Revert | Keeps | By hand |
| --- | --- | --- |
| Commit 2, `minisign` | Mise's checksums and the fresh install | `test_workflows.py` may conflict where the new tests meet: delete the reverted test and its import. Correct "13 of the 15 tools" and the `minisign` upgrade text in the README |
| Commit 5, mise's checksum | `minisign` and the fresh install | The same small conflict. Take the paragraph on the check, and its upgrade line, out of the README |
| Commit 6, the fresh install | Both checksums | Revert commit 7 with it |

Reverting commit 2 brings back the old `mise.toml` and `mise.lock`, and so the
old cache key. Its entries are still there if they were used within the last
seven days. Otherwise the caches are cold once more.

After a revert the item stays open, and the cause is recorded in it.

## Migration Notes

- Each developer runs `mise install` once after pulling the change.
- The pull request's text names the three platforms tried without a machine of
  that kind, quotes the action's "SHA256 mismatch" output, and says that Linux
  on ARM and macOS on Intel are proved after the merge.
- Another pull request that adds a `jdx/mise-action` step without `sha256` fails
  the new test once it takes in `main`. That is intended.

## References

- Work item: `meta/work/PP-1126-give-the-release-jobs-their-own-cache-names.md`
- Research:
  `meta/research/codebase/2026-12-30-PP-1126-fresh-release-tools-and-checksums-for-minisign-and-mise.md`
- The form of the tests: `tests/unit/tasks/rust_cache_rules.py`,
  `tests/unit/tasks/job_token_rules.py`
- mise 2026.10.8: <https://github.com/jdx/mise/releases/tag/v2026.10.8>
- `minisign` 0.12: <https://github.com/jedisct1/minisign/releases/tag/0.12>
