---
type: "plan"
id: "2026-12-30-PP-1126-install-the-release-jobs-tools-fresh"
title: "Install the Release Jobs' Tools Fresh Implementation Plan"
date: "2026-12-30T14:08:00+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1126"
parent: "work-item:PP-1126"
derived_from: ["codebase-research:2026-12-30-PP-1126-fresh-release-tools-and-checksums-for-minisign-and-mise"]
relates_to: ["work-item:PP-1127"]
tags: ["ci", "security", "github-actions", "mise", "minisign"]
revision: "7d033d77"
repository: "accelerator"
last_updated: "2026-12-30T14:23:49+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Install the Release Jobs' Tools Fresh Implementation Plan

## Overview

`prerelease` and `release` stop restoring a tools cache, so no other job's tools
cache can supply what they build and sign with. Their cargo cache stays, and
could still change those tools: PP-1127 deals with that. Every job then checks
two more downloads against a pinned checksum: `minisign`, which signs the
release, and mise itself. Tests keep all of it so.

The plan has three phases in one pull request. Each phase passes all checks
alone and could merge alone.

This plan is written against 7d033d77, the head of pull request #390. The build
starts after #390 has merged. Line numbers are for 7d033d77.

"The harness" is the CI experiment tool in `tasks/ci_experiment/`. It builds
experiment workflows from `main.yml`. "The gate job" is the first job of each
such workflow, built in `gate_job.py`. "Row a" to "row i" are the rows of
requirement 3 in the work item.

## Decisions

All were made on 2026-12-30. "Coordinator" is the session that runs the CI
epic's work for the user.

| # | Decision | Made by |
| --- | --- | --- |
| 1 | The mise checksums sit in one map per workflow file, and each step reads them with one expression. The harness assertion that `main.yml` has no workflow-level `env` changes with it. The test fails on an unknown platform and on a missing entry, because the action checks nothing when the value is empty | Coordinator |
| 2 | `minisign` comes from mise's `github` source, with checksums for all four platforms in `mise.lock` and a `bin_path` on Linux. Only this tool is locked again. The lock command in `tasks/README.md`, which leaves out Linux on ARM, is corrected | Coordinator |
| 3 | Linux on ARM and macOS on Intel are proved after the merge, by the `smoke-runtime` jobs on `main`. No virtual machine is started | Coordinator |
| 4 | `test_workflows.py` and `test_gate_job.py` share one checksum table. The new rules sit in modules of their own | Coordinator |
| 5 | `rust` and `cosign` stay as they are | User |
| 6 | One pull request with three phases, because each phase is small and the item's proofs are read from one pull request run | This plan |
| 7 | The tests over the real files sit in `test_workflows.py`, as the item asks. The rules and their breakage cases sit beside it, as `rust_cache_rules.py` does | This plan |
| 8 | A runner that the map does not cover gets a text that no checksum matches, and not an empty value. The step then fails, where the action alone would check nothing. The test stays as decision 1 asks | This plan, from the review |
| 9 | Beyond row b, the test refuses any input of a release job's `jdx/mise-action` step that the step does not use today. `mise_toml` or `tool_versions` would switch off the locked install, and with it the checksum of `minisign` | This plan, from the review |
| 10 | The rules for all jobs compare action names without regard to case, as GitHub does | This plan, from the review |

On 2026-12-30 the coordinator confirmed decision 9: it stays as written.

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

- **The rules and tests below have run.** The whole `tasks` unit suite ran
  over the finished change: 13,725 passed and one failed. That one called `jj`
  through a mise shim that the trial shell had not set up, and it passed with the
  real `jj`. The tests around the changed files passed for each
  phase alone, and for the first two reverts below. ruff, pyrefly and actionlint
  reported nothing. With rules that find nothing, 65 of the 67 new cases failed.
  The other two are the settings that row e allows.
- **A locked install of `minisign` makes no call to GitHub's API.** It installed
  for macOS on ARM and for both Linux platforms while the API limit was used up.
  So this change adds no new way to hit that limit.
- **`mise run` installs a missing tool by itself**, and checks it against
  `mise.lock`. This matters for a release job that started before the merge and
  pulls `main` in its prepare step: its sign step then finds the new `minisign`
  pin. Tried: it installs the tool with its checksum and goes on, and a wrong
  checksum stops it. So such a job is safe, and needs no action.
- **A direct call of `minisign` does not install it.** Until a developer runs
  `mise install`, the shim says "No version is set for shim: minisign".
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
  on. On any other platform the step fails.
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

Work test first. Each breakage case starts from files that must already pass, so
the order inside commits 2, 5 and 6 is:

1. Write the assertion over the real files, and the one branch of the rule that
   today's files break. See it fail with the findings that the phase gives under
   "Red".
2. Change the files. The assertion passes.
3. Write the breakage cases. See each case of an unwritten branch fail because
   nothing is found.
4. Add those branches one at a time, until every case passes.

Each commit passes `mise run check` and the unit tests, so the failing states
are seen but not committed.

The checksums come before `cache: false`. The release jobs then never download
an unchecked `minisign` or mise.

| Commit | Phase | Content |
| --- | --- | --- |
| 1 | 1 | The names of the four platforms |
| 2 | 1 | `minisign` from the `github` source, its four checksums, and the test |
| 3 | 1 | The README section on locking the tools |
| 4 | 2 | One table of mise checksums, used by the gate job's test, and the helpers for copies of the workflow files |
| 5 | 2 | The map and the 19 `sha256` inputs, the test, and the harness assertion |
| 6 | 3 | `cache: false` in the two release jobs, and the test |
| 7 | 3 | The README section on the release jobs' caches |

Commits 1 and 4 are apart so that a revert of commits 2 and 3, or of commit 5,
takes nothing away that a later commit uses. Both reverts were tried: see
[The reverts](#the-reverts).

Before the first commit, look again at `main` after #390 has merged. Count the
`jdx/mise-action` steps in `.github/workflows`. If there are not 19, or if one
sets its own `sha256`, adapt this plan and the item's count first. Pull request
#391 also changes `main.yml`.

## Phase 1: Check minisign against a checksum

### Overview

`minisign` moves to a source that can be checked, with a checksum on all four
platforms. A test fails if one is lost.

### Changes Required

#### 1. The platforms (commit 1)

**File**: `tests/unit/tasks/mise_platforms.py`

```python
from enum import StrEnum, unique


@unique
class MisePlatform(StrEnum):
    LINUX_X64 = "linux-x64"
    LINUX_ARM64 = "linux-arm64"
    MACOS_X64 = "macos-x64"
    MACOS_ARM64 = "macos-arm64"
```

The names are mise's. `Platform` in `tasks/shared/targets.py` names the same
four as `darwin-arm64` and so on, which `mise.lock` does not use. This commit
has no test of its own, because the names have no behaviour.

#### 2. The test (commit 2)

**File**: `tests/unit/tasks/minisign_lock_rules.py`

```python
import re
from collections.abc import Iterator, Mapping
from typing import Any

from tests.unit.tasks.mise_platforms import MisePlatform

MINISIGN_REPOSITORY = "jedisct1/minisign"

_SHA256_CHECKSUM = re.compile(r"sha256:[0-9a-f]{64}")


def minisign_lock_findings(
    tools: Mapping[str, Any], lock: Mapping[str, Any]
) -> list[str]:
    pins = _minisign_entries(tools)
    entries = _minisign_entries(lock["tools"])
    if len(pins) != 1:
        return [f"minisign: mise.toml pins it {len(pins)} times, not once"]
    if not entries:
        return [f"minisign {', '.join(MisePlatform)}: no entry in mise.lock"]
    [(source, pin)] = pins.items()
    if list(entries) != [source] or len(entries[source]) != 1:
        return [
            f"minisign: mise.toml takes it from {source}, but mise.lock has "
            f"{', '.join(entries)}"
        ]
    version = pin["version"] if isinstance(pin, Mapping) else pin
    return list(_entry_findings(version, entries[source][0]))


def _minisign_entries(tools: Mapping[str, Any]) -> dict[str, Any]:
    return {
        name.partition("[")[0]: tool
        for name, tool in tools.items()
        if MINISIGN_REPOSITORY in name
    }


def _entry_findings(version: str, entry: Mapping[str, Any]) -> Iterator[str]:
    if entry["version"] != version:
        yield (
            f"minisign: mise.lock has version {entry['version']}, but "
            f"mise.toml has {version}"
        )
    for platform in MisePlatform:
        locked = entry.get(f"platforms.{platform}", {})
        if not _SHA256_CHECKSUM.fullmatch(locked.get("checksum", "")):
            yield f"minisign {platform}: no SHA-256 checksum in mise.lock"
        if f"/{version}/" not in locked.get("url", ""):
            yield f"minisign {platform}: mise.lock's url is not for {version}"
```

It finds the tool by its repository in both files, and the two must name the
same source. So a move back to `ubi` is found, even if the old lock entry stays.
A URL of another version is found too: someone who edits only the version by
hand would install the old program under the new number.

**File**: `tests/unit/tasks/test_minisign_lock_rules.py`, with 11 cases

| Case | The finding names |
| --- | --- |
| No checksum, on each of the four platforms | The platform |
| An empty value, a cut one, and a `blake3` one | The platform |
| No entry | All four platforms |
| `mise.toml` names the `ubi` source, and the lock the `github` one | Both sources |
| Another version in the lock | Both versions |
| A URL of another version | The platform and the version |

**File**: `tests/unit/tasks/test_workflows.py`

```python
def test_the_lock_holds_a_checksum_of_minisign_for_every_platform():
    tools = tomllib.loads((REPO_ROOT / "mise.toml").read_text())["tools"]
    lock = tomllib.loads((REPO_ROOT / "mise.lock").read_text())

    assert minisign_lock_findings(tools, lock) == []
```

**Red**: on today's files, two findings for each platform: no checksum and no
URL.

#### 3. The tool (commit 2)

**File**: `mise.toml`

Replace the `ubi` line, and delete the comment above it. The comment names the
old source, and the rest of it can be read from the code that calls `minisign`.
The comment above `cosign` stays.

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
3. Check each signature with a `minisign` from another place, such as Homebrew,
   and this key: `RWQf6LRCGA9i53mlYecO4IzT51TGPpvWucNSCh1CBM0QTaLn73Y7GFO3`. The
   key is in the project's README at tag 0.12, and also at the older tags 0.10
   and 0.11.
4. Record the four checksums and the key in the pull request.

Correct the first sentences of the comment above `lockfile`, which would be
wrong after the change:

```toml
# Hash-pin the tool artifacts via a committed mise.lock (relock the edited tool
# + commit on any [tools] edit). Does NOT cover the ubi-backed cosign, the
# rustup-managed stable toolchain or the rustup-managed nightly
```

#### 4. The instructions (commit 3)

**File**: `tasks/README.md`, a new section after "Compiling cargo calls"

> ### Locking the tools
>
> The committed `mise.lock` hash-pins the tools in `[tools]`, except `rust` and
> `cosign`. After **any** `[tools]` edit, lock the edited tool alone, for all
> four platforms, and commit the result:
>
> ```sh
> mise lock --platform linux-x64,linux-arm64,macos-x64,macos-arm64 <tool>
> ```
>
> Without a tool name the command also moves unrelated tools to other files.
> Read the diff before you commit it. When GitHub refuses its requests, `mise
> lock` writes an entry with no platforms and still exits 0, and the next locked
> install fails.
>
> `minisign` 0.12 was published without checksums, so `mise lock` writes none
> for it. If that is so again after an upgrade, add the four `checksum` lines by
> hand:
>
> 1. Download the Linux archive, which serves both Linux platforms, and the
>    macOS archive, which serves both macOS ones, each with its `.minisig` file.
> 2. Check both signatures with the `minisign` you already have and this key,
>    which signed 0.12:
>    `RWQf6LRCGA9i53mlYecO4IzT51TGPpvWucNSCh1CBM0QTaLn73Y7GFO3`. If they need
>    another key, stop: do not take a new key from the release you are checking.
> 3. Write each archive's SHA-256 as `checksum = "sha256:…"` for its two
>    platforms.
>
> At every upgrade of `minisign`, check that the Linux archive still holds the
> two folders that `bin_path` in `mise.toml` names. No job runs `minisign` on
> Linux on ARM, so nothing else would find a wrong one there.
>
> `test_workflows.py` fails if a `minisign` checksum is missing.

**File**: `tasks/README.md`, the last bullet of "Isolation" (`:3056`), in place
of the old instructions

> - **`mise.lock` does not cover this lane.** It holds neither the rustup
>   nightly nor either tool built against it: three accepted unverified
>   surfaces, all confined to this lane. For the tools it does hold, see
>   [Locking the tools](#locking-the-tools).

The general instructions leave the nightly lane's text, where nobody would look
for them.

### Success Criteria

#### Automated Verification

- [x] The new tests pass: `mise run test:unit:tasks --filter "minisign"`
- [x] `mise exec -- minisign -v` reports 0.12 in the repository. Without
      `minisign`, the next two lanes skip their signing tests outside CI and
      still pass
- [x] The signing tests pass, and none is skipped: `mise run test:unit:tasks
      --filter "signing"`
- [x] The launcher's signing test passes: `mise run test:unit:cli --filter
      "binary(tree_resolution)"`
- [x] `mise install --locked` ends with no change to `mise.lock`
- [x] `mise run check` exits 0

#### Manual Verification

Use a scratch copy of `mise.toml` and `mise.lock` that holds only `minisign`,
with mise's data, cache, state and config folders in the scratch folder.

- [x] With the right checksum the install passes, and with a wrong one it fails
      with a checksum mismatch, on each platform:
  - macOS on ARM: on this machine
  - macOS on Intel: mise's Intel program under Rosetta
  - Linux on x64 and on ARM: `MISE_OS=linux` with `MISE_ARCH=x64` or `arm64`
- [x] On macOS on ARM, `minisign -v` reports 0.12
- [x] For each Linux platform, `file` on the program in the folder that
      `bin_path` names shows an ELF program for that processor
- [x] The pull request names the three platforms that were tried without a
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

from tests.unit.tasks.mise_platforms import MisePlatform

MISE_PROGRAM_SHA256: Mapping[str, Mapping[MisePlatform, str]] = {
    "2026.10.8": {
        MisePlatform.LINUX_X64: (
            "c72477ae6c3a8e7d817a322f43da70e4643e75ee5c21265f1c19c894273b7428"
        ),
        MisePlatform.LINUX_ARM64: (
            "6ee0bd8173f1347514f4974d55fb1fae13aa7f6de0a55338adbefa0667cad7e5"
        ),
        MisePlatform.MACOS_X64: (
            "a122fd04db5f2da07d24528ed61109bc82142ca44e821d4faafa05650f6ba627"
        ),
        MisePlatform.MACOS_ARM64: (
            "dd77de9a7574e38d8409fb06fa85e1581415896639d075987791d8c4e5a57b73"
        ),
    },
}


def mise_program_sha256(version: object, platform: MisePlatform) -> str | None:
    return MISE_PROGRAM_SHA256.get(str(version), {}).get(platform)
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

**File**: `tests/unit/tasks/workflow_model.py`

```python
def uses_action(step: Step, action: str) -> bool:
    return (step.action or "").casefold() == action.casefold()
```

**File**: `tests/unit/tasks/ci_experiment/test_gate_job.py:88-104`

Delete `MISE_RELEASE_LINUX_X64_BINARY_SHA256` and use the table. This commit
changes no behaviour, and the test passes before and after it.

```python
def test_the_gate_verifies_its_mise_binary_against_its_release_checksum():
    inputs = _mise_install().inputs

    assert inputs.get("sha256") == mise_program_sha256(
        inputs.get("version"), MisePlatform.LINUX_X64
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
from tests.unit.tasks.mise_platforms import MisePlatform
from tests.unit.tasks.mise_release_checksums import mise_program_sha256
from tests.unit.tasks.workflow_model import uses_action

PINNED_MISE_SHA256 = "PINNED_MISE_SHA256"
NO_CHECKSUM_PINNED = "no-checksum-is-pinned-for-this-runner"
PINNED_SHA256_OF_THIS_RUNNER = (
    f"${{{{ fromJSON(env.{PINNED_MISE_SHA256})"
    "[format('{0}-{1}', runner.os, runner.arch)] "
    f"|| '{NO_CHECKSUM_PINNED}' }}}}"
)
RUNNER_OS_AND_ARCH: Mapping[MisePlatform, str] = {
    MisePlatform.LINUX_X64: "Linux-X64",
    MisePlatform.LINUX_ARM64: "Linux-ARM64",
    MisePlatform.MACOS_X64: "macOS-X64",
    MisePlatform.MACOS_ARM64: "macOS-ARM64",
}
PLATFORM_OF_RUNNER_LABEL: Mapping[str, MisePlatform] = {
    "ubuntu-latest": MisePlatform.LINUX_X64,
    "ubuntu-24.04": MisePlatform.LINUX_X64,
    "ubuntu-24.04-arm": MisePlatform.LINUX_ARM64,
    "macos-latest": MisePlatform.MACOS_ARM64,
    "macos-15-intel": MisePlatform.MACOS_X64,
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
        if not uses_action(step, MISE_ACTION):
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
    workflow: Workflow, job: Job, step: Step, platform: MisePlatform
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
    sha256: str, environment: Mapping[str, Any], platform: MisePlatform
) -> str:
    if sha256 != PINNED_SHA256_OF_THIS_RUNNER:
        return sha256
    pinned = _pinned_checksums(environment.get(PINNED_MISE_SHA256))
    return pinned.get(RUNNER_OS_AND_ARCH[platform]) or NO_CHECKSUM_PINNED


def _pinned_checksums(declared: object) -> Mapping[str, str]:
    try:
        pinned = json.loads(str(declared))
    except json.JSONDecodeError:
        return {}
    return pinned if isinstance(pinned, Mapping) else {}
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
| `test_pinned_checksums_that_are_emptied_or_unreadable_are_found` | A job, or the step itself, sets the variable to `{}`, to nothing, to a list or to broken JSON |
| `test_any_other_expression_is_found` | A lookup by `runner.os` alone; the same lookup without the last part; an empty text |
| `test_an_action_name_in_another_case_is_checked_too` | `JDX/mise-action` without `sha256` |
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
            runner.os, runner.arch)]
            || 'no-checksum-is-pinned-for-this-runner' }}
```

The last part makes the step fail closed. If `runner.os` or `runner.arch` ever
gives a name that the map does not hold, the lookup is empty, and the action
would check nothing. With this text it stops: "SHA256 mismatch: expected
no-checksum-is-pinned-for-this-runner".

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

- [x] The new tests pass: `mise run test:unit:tasks --filter
      "mise_checksum or mise_action or gate_job"`
- [x] The harness's tests pass: `mise run test:unit:tasks --filter
      "ci_experiment"`
- [x] actionlint accepts both files, as part of `mise run check`
- [x] `mise run check` exits 0

#### Manual Verification

- [x] The pinned action's own script fails with "SHA256 mismatch" on a wrong
      checksum, and the pull request quotes its output. Run the `dist/index.js`
      of commit `e6a8b397…` with `node`, with `HOME` and every `MISE_*_DIR` in a
      new scratch folder, `INPUT_VERSION=2026.10.8`, `INPUT_INSTALL=false`,
      `INPUT_CACHE=false` and a wrong `INPUT_SHA256`
- [x] The same command with the right checksum passes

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

from tasks.ci_experiment.cache_actions import EXPERIMENT_CACHE_PREFIX
from tasks.ci_experiment.workflow import (
    CHECKOUT_ACTION,
    MISE_ACTION,
    RUST_CACHE_ACTION,
    Job,
    Step,
    Workflow,
)
from tasks.shared.release_fidelity import RELEASE_BUILDING_JOB_KEYS
from tests.unit.tasks.rust_cache_rules import CACHE_PINS_OUTPUT
from tests.unit.tasks.workflow_model import uses_action

RELEASE_WORKFLOW = "main.yml"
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
RUST_CACHE_NAME = "v0-rust-"
EXPRESSION = "${{"
RELEASE_MISE_INPUTS = frozenset(
    {"github_token", "version", "sha256", "install", "cache", "experimental"}
)
RELEASE_RUST_CACHE_INPUTS = frozenset({"key", "workspaces"})


def release_cache_findings(workflows: Mapping[str, Workflow]) -> list[str]:
    return [
        *(
            f"{RELEASE_WORKFLOW} {job_id}: {finding}"
            for job_id in RELEASE_BUILDING_JOB_KEYS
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
    for name in sorted(step.inputs.keys() - RELEASE_MISE_INPUTS):
        yield f"{MISE_ACTION} sets {name}"
    if "cache" not in step.inputs:
        yield f"{MISE_ACTION} sets no cache input, which must be false"
    elif step.inputs["cache"] is not False:
        yield (
            f"{MISE_ACTION} sets cache to {step.inputs['cache']!r}, not to "
            "the boolean false"
        )


def _cargo_cache_findings(step: Step) -> Iterator[str]:
    for name in sorted(step.inputs.keys() - RELEASE_RUST_CACHE_INPUTS):
        yield f"{RUST_CACHE_ACTION} sets {name}"
    workspaces = str(step.inputs.get("workspaces", "")).split("\n")
    if [line.strip() for line in workspaces if line.strip()] != ["cli"]:
        yield f"{RUST_CACHE_ACTION} sets workspaces to other than cli"


def _shared_name_findings(file_name: str, job: Job) -> Iterator[str]:
    is_release_job = job.id in RELEASE_BUILDING_JOB_KEYS
    if is_release_job and file_name != RELEASE_WORKFLOW:
        yield f"the job id belongs to {RELEASE_WORKFLOW}"
    for step in job.steps:
        if uses_action(step, RUST_CACHE_ACTION) and not is_release_job:
            yield from _borrowed_cargo_name_findings(step)
        if any(
            uses_action(step, action)
            for action in ACTIONS_THAT_SAVE_A_NAMED_CACHE
        ):
            yield from _saved_cargo_name_findings(step)


def _saved_cargo_name_findings(step: Step) -> Iterator[str]:
    key = str(step.inputs.get("key", ""))
    if key.startswith((RUST_CACHE_NAME, EXPRESSION)):
        yield f"{step.action} sets a key that can name a cargo cache: {key}"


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
    if inputs.get("shared-key", CACHE_PINS_OUTPUT) != CACHE_PINS_OUTPUT:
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
| b, further | `mise_toml` is set | Both release jobs |
| c | `actions/cache`; `someone-else/checkout` | Both release jobs |
| d | `shared-key` is set; a second workspace | Both release jobs |
| e | `add-job-id-key`; `prefix-key: v0-rust`; `shared-key: prerelease` | `check-cli` |
| e, further | `swatinem/rust-cache` in lower case, with `shared-key: prerelease` | `check-cli` |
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
an upgrade changes, names the table's new home, and says what stops an upgrade
of mise today.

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
> So a runner that the pinned checksums do not cover gets a text that no
> checksum matches, and the step fails. In a job that keeps its tools cache, a
> restored mise runs once before it is checked, and the other restored tools are
> not checked again. `test_workflows.py` does not look inside local actions
> (`uses: ./…`).
>
> mise releases after 2026.11.14 have no `ubi` source, and `cosign` still comes
> from it. Move `cosign` first, or every install fails.
>
> When you upgrade mise, change these together. A test fails for each one you
> forget:
>
> - `min_version` in `mise.toml`, and `version` in every `jdx/mise-action` step
> - `PINNED_MISE_SHA256` in each workflow file, and the table in
>   `tests/unit/tasks/mise_release_checksums.py`. Take the four checksums from
>   the release's `SHASUMS256.txt`: the lines for the program itself, not for
>   the archives
> - `GATE_MISE_VERSION` and `GATE_MISE_LINUX_X64_SHA256` in
>   `tasks/ci_experiment/gate_job.py`, and the same two values in the fixture
>   `tests/unit/tasks/fixtures/ci-experiment/compliant.yml`
> - `TOKEN_EXPORTS_AUDITED_WITH_MISE` in `tests/unit/tasks/job_token_rules.py`,
>   after you check which variables the action and this mise version export the
>   job token under
>
> When you upgrade `minisign`, follow [Locking the tools](#locking-the-tools),
> and see that `mise.lock` has a checksum on all four platforms.
>
> Both jobs still restore a cargo cache, `v0-rust-…-prerelease-…` and
> `v0-rust-…-release-…`. No other job uses those names, but a name is not a
> barrier: any `main` job that may write to the cache could save an entry under
> them. The cargo cache is restored after the tools and could change them too.
> So fresh tools protect against a changed tools cache, and not against a
> changed cargo cache.
>
> `test_workflows.py` fails if a release job gets a tools cache, uses an action
> the test does not list, or shares its cargo cache names. Before you add an
> action to the list in `release_cache_rules.py`, check that it restores no
> cache. Count any new job that builds or signs what we ship as a release job,
> in `RELEASE_BUILDING_JOB_KEYS`. When the version of `mise-action` or
> `rust-cache` changes, check again what it restores.
>
> If a download fails, mise retries it three times; the download of mise itself
> is tried once. If the install still fails, nothing has been signed or
> published. The next push to `main` makes a new prerelease. For a stable
> release, re-run the failed job. A re-run uses the files of its own commit, so
> it helps only when a download failed.
>
> To empty the cargo cache, a maintainer deletes the two jobs' `v0-rust-…`
> entries on `main` by hand. The next build is then cold.

### Success Criteria

#### Automated Verification

- [x] The new tests pass: `mise run test:unit:tasks --filter
      "release_cache or release_jobs"`
- [x] The whole local run passes: `mise run` exits 0
- [x] The diff of `.github/workflows` holds only the two `cache` lines, the 19
      `sha256` inputs and the two maps

#### Manual Verification

- [x] The README section states every fact in the item's "README text", read
      side by side

---

## What an Upgrade Must Change

The rows for mise were tried on a scratch copy, by leaving each place behind.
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
| `minisign` | The version or the source in `mise.toml`, or the version and URLs in `mise.lock` | `test_the_lock_holds_a_checksum_of_minisign_for_every_platform` |
| `minisign` | The four checksums, when `mise lock` wrote the entry | The same test |
| `minisign` | A checksum of the old version | No test. The install fails with a mismatch, in the pull request for two platforms, and in `smoke-runtime` for the other two. Both Linux platforms share one archive, and so do both macOS ones |
| `minisign` | `bin_path`, if the archive's folders change | On Linux on x64, `test_signing.py` fails. On Linux on ARM nothing runs `minisign`, so the README asks for a look at every upgrade |

A mise upgrade past 2026.11.14 is blocked until `cosign` leaves the `ubi`
source. The README says so.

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
| The first `main` runs | The same on Linux ARM and macOS Intel, and in `assemble-runtime` and `check-measure-harness` | The logs of those jobs, with `sha256` read again. Record the run ids, and any earlier failure of an install step with its cause |
| The first `prerelease` | No tools cache | "15 installed", none already installed, no cache line for tools, and a cargo key with `-prerelease-Darwin-arm64-` |
| The first three `prerelease` runs whose install step passed | The added time | Record each run id and the length of its install step. Record any `prerelease` before the third whose install failed, with its cause. If a step failed or took more than 60 seconds, tell the user and record the date |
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
  and 30 December. One set for `main` is 14 entries and 5.3 GB. The release jobs
  save none, and the number of names does not change. The old entries expire by
  themselves, and nobody deletes one.
- **Commit the three phases to one pull request**, so that this happens once.
  Later commits that leave `mise.toml` and `mise.lock` alone keep the new cache.
- **Timing samples.** Do not use install times from the first run after the
  merge for the CI timing baseline.
- **`prerelease` itself**: about no added time, as the item records.

## How to Go Back

Nothing here can harm a published release. In `prerelease`, only the last step,
"Finalise prerelease", commits, tags, pushes and publishes. A job that fails
before it has published nothing.

Whoever does this item watches the runs on `main` until `smoke-runtime` and the
first `prerelease` of a run that contains the change have ended. `prerelease`
waits for all four `smoke-runtime` jobs, so one failure there holds back every
prerelease.

### Two rules that come first

1. **A checksum mismatch is never a reason to revert**, for any tool. A revert
   would take the warning away and let the next release run the program. This
   rule comes before every row below. Compare our value with the record:
   - For mise and `minisign`, the record is in the pull request and in the
     research. For any other tool, it is the tool's entry in `mise.lock` before
     this change, which does not touch it.
   - Ours differs from the record: it is a copying mistake. Correct it.
   - Ours equals the record: the file on the server has changed, or the download
     was. Leave prereleases stopped and tell the user at once. Do not take a new
     value from the release page, not even if its own list of checksums agrees
     with the download. Whoever can change the file can change the list.
2. **Look at the state that the job used.** Before its prepare step, a job uses
   its run's own commit. If that commit does not contain the change, the failure
   is of the old state: wait for the next run, and revert nothing. From "Prepare
   prerelease" or "Prepare stable release" on, a release job uses `main` as it
   was when the step pulled it. Its failure is then of the new state, even in a
   run from before the merge.

### If an install step fails, in `smoke-runtime` or elsewhere

| What the log says | What to do at once |
| --- | --- |
| A download failed: a time-out, a 5xx or a rate limit | Tell the user. The next push to `main` tries again, and a maintainer may re-run the job. Do not revert: the old source takes `minisign` from the same server |
| `SHA256 mismatch: expected no-checksum-is-pinned-for-this-runner` | GitHub gives this runner a name that the map does not hold. The log of the runner shows it. Correct the key in both maps and in `RUNNER_OS_AND_ARCH` |
| Any other mismatch, for mise, `minisign` or another tool | The first rule above |
| The expression itself is refused | Revert commit 5 |
| `minisign` cannot be unpacked or found, or the file is missing on the server | First download the archive from the URL in `mise.lock` and compare its checksum. If it is right, the `github` source does not work on that platform: revert commits 3 and 2. If it is wrong or cannot be read, use the first rule |
| The cause is not clear after one reading | Check both downloads. For `minisign`, as in the row above. For mise, unpack the release archive for that platform and compare the program, `mise/bin/mise`, with `PINNED_MISE_SHA256`. If both are right, revert the whole pull request, and look for the cause afterwards |

A correction or a revert is a small pull request of its own. Raise it at once
and ask the user to merge it. A re-run of the failed job does not pick it up,
because a re-run uses the files of its own commit. The next run on `main` does.

### If the first prerelease fails

| Where it fails | What to do |
| --- | --- |
| At the install step, and a row of the table above fits | That row |
| At the install step, and no row fits | If the same install passed in the `smoke-runtime` job on `macos-latest`, and a second run fails in the same way, revert commits 7 and 6. Otherwise use the row for an unclear cause |
| Between the install step and "Sign prerelease", because a mise tool is missing | Nothing is published. Revert commits 7 and 6 |
| Between the same steps, because a mise tool behaves differently from the last good prerelease | Nothing is published. **Do not revert.** The fresh tool matched `mise.lock`, and the one before came from a cache that nothing checks. A changed cache would look like this. Tell the user, and compare the two first |
| Between the same steps, for another reason | Nothing is published. It is not this change |
| At "Sign prerelease", because `minisign` is not found, not installed or does not start | Nothing is published. Revert commits 3 and 2 |
| At "Sign prerelease", with an error about the key or a file | Nothing is published. It is not this change. Tell the user |
| At "Attest binary provenance" | Nothing is published. It is unlikely to be this change |
| At "Finalise prerelease" | A commit and a tag may be out already. Follow "Recovering a release finalise left unfinished" in `tasks/README.md` before anything else |

### If the first stable release fails

`release` uses the change only when the user next approves a release. The job
signs twice, and the stable release is public before the second time.

| Where it fails | What to do |
| --- | --- |
| Before "Finalise stable release" | Nothing stable is published. For a failed download, a maintainer re-runs the job. Otherwise merge the correction, and the user approves the new run |
| At "Finalise stable release" | Follow "Recovering a release finalise left unfinished" in `tasks/README.md`. It says when a re-run is safe |
| At a later step | **The stable release is public and good. Delete nothing, and do not re-run the job.** The next push to `main` makes the prerelease that is missing, after a correction if one is needed. A maintainer publishes the documentation by hand, as the end of "If a prepare-time check refuses" in `RELEASING.md` says. If "Finalise post-stable prerelease" itself failed, use the section in `tasks/README.md` for the prerelease's tag only |

### The reverts

The first two were tried on a scratch copy of the finished change, and the tests
around them passed.

| Revert | What it leaves | By hand |
| --- | --- | --- |
| Commits 3 and 2, `minisign` | **The release jobs download an unchecked `minisign` on every run.** Say so to the user in the pull request | First revert "Require a checksum of every locked tool but rust and cosign", which came later and would refuse the old source. In `test_workflows.py`, the reverted test may conflict with its neighbours: delete it and the `minisign_lock_findings` import. In the README's section on the release jobs' caches, "13 of the 15 tools" becomes 12, `minisign` joins `rust` and `cosign`, and its upgrade text goes |
| Commit 5, mise's checksum | mise unchecked in every job | The same small conflict: delete the test and the `mise_checksum_findings` import. **Keep the `repository_workflows` import**, which commit 6 uses. In the README, remove the paragraph on the check, and `PINNED_MISE_SHA256` from the upgrade list. Keep the table there, because the gate job's test uses it |
| Commits 7 and 6, the fresh install | Both checksums. **The release jobs again run tools from the shared cache, `minisign` included, and nothing checks those.** Say so to the user in the pull request | In the README, keep the paragraphs on the check of mise and on upgrades. They still apply |
| The whole pull request | The state before, with neither checksum and the shared cache. Say so to the user | Nothing |

The first and the last bring back the old `mise.toml` and `mise.lock`, and so
the old cache key. Its entries are still there if a job used them within the
last seven days. Otherwise the caches are cold once more. Each developer runs
`mise install` again.

After a revert the item stays open, and the cause is recorded in it.

## Migration Notes

- Each developer runs `mise install` once after pulling the change. It needs a
  mise from 2026.10.8 to 2026.11.14, because `cosign` comes from the `ubi`
  source. That limit is not new. The pull request says both.
- The pull request's text records the checksums and the key, names the three
  platforms tried without a machine of that kind, quotes the action's "SHA256
  mismatch" output, and says that Linux on ARM and macOS on Intel are proved
  after the merge.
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

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Take `minisign` from the `github` source, with checksums added by hand

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - stay on the `ubi` source, which records no checksum
  - let `mise lock` write the entry, which records none for release 0.12
- **Why**: `minisign` signs the release, so what is downloaded must be checked.
  The project signs its archives but publishes no checksums for them.
- **Cost**: at an upgrade, a person checks two signatures and may write four
  checksums.
- **Enforced at**:
  - `mise.toml` — `"github:jedisct1/minisign" = {`
  - `mise.lock` — `[[tools."github:jedisct1/minisign"]]`
- **Pinned by**:
  `tests/unit/tasks/test_workflows.py::test_the_lock_holds_a_checksum_of_minisign_for_every_platform`

### D2: Hold the source, version and URLs of `minisign` too, not only its checksums

- **Decided in**: plan
- **Status**: active
- **Alternatives**: test only that four checksums are present
- **Why**: a return to `ubi` could leave the old lock entry behind, and an edit
  of the version alone would install the old program under the new number.
- **Cost**: the rule knows how the release's URLs are formed.
- **Enforced at**:
  - `tests/unit/tasks/minisign_lock_rules.py` — `if list(entries) != [source]`
  - `tests/unit/tasks/minisign_lock_rules.py` — `if entry["version"] != version:`
  - `tests/unit/tasks/minisign_lock_rules.py` — `if f"/{version}/" not in`
- **Pinned by**: `tests/unit/tasks/test_minisign_lock_rules.py`

### D3: Name mise's platforms apart from the release targets

- **Decided in**: plan
- **Status**: active
- **Alternatives**: map `Platform` in `tasks/shared/targets.py` to mise's names
- **Why**: `mise.lock` says `macos-arm64` where the release targets say
  `darwin-arm64`.
- **Cost**: a fifth platform must be added in two places.
- **Enforced at**: `tests/unit/tasks/mise_platforms.py` — `class MisePlatform(StrEnum):`
- **Pinned by**: `tests/unit/tasks/test_minisign_lock_rules.py`

### D4: Take the version in the breakage cases from `mise.toml`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: write 0.12 in the expected findings
- **Why**: an upgrade of `minisign` then leaves the cases alone, and only the
  test over the real files can fail.
- **Cost**: the cases do not show the version they expect.
- **Enforced at**: `tests/unit/tasks/test_minisign_lock_rules.py` — `def version(tools) -> str:`
- **Pinned by**: none

### D5: Keep mise's checksums in one table for all the tests

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a table for the workflow files beside the one that the gate
  job's test already had
- **Why**: an upgrade then records the published checksums once, and both tests
  compare with the same values.
- **Cost**: the gate job's test needs one platform, but reads a table of four.
- **Enforced at**:
  - `tests/unit/tasks/mise_release_checksums.py` — `MISE_PROGRAM_SHA256: Mapping[`
  - `tests/unit/tasks/ci_experiment/test_gate_job.py` — `assert inputs.get("sha256") == mise_program_sha256(`
- **Pinned by**:
  `tests/unit/tasks/ci_experiment/test_gate_job.py::test_the_gate_verifies_its_mise_binary_against_its_release_checksum`

### D6: Hold mise's checksums in one map per workflow file

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - write a checksum for each platform into every step
  - one map in a file that every job reads in a step of its own
- **Why**: a step runs on up to four platforms but takes one value. With a map,
  an upgrade changes the values in two places, not in 19.
- **Cost**: `main.yml` has a workflow-level `env`, so every step of every job
  sees the variable. Its name must start with neither `MISE_` nor a prefix that
  `rust-cache` hashes.
- **Enforced at**:
  - `.github/workflows/main.yml` — `PINNED_MISE_SHA256: >-`
  - `.github/workflows/runtime-pin-guard.yml` — `PINNED_MISE_SHA256: >-`
  - `tests/unit/tasks/ci_experiment/test_generator.py` — `assert job["env"] == {**main["env"], **main_job.get("env", {})}`
- **Pinned by**:
  - `tests/unit/tasks/test_workflows.py::test_every_mise_action_checks_mise_against_its_release_checksum`
  - `tests/unit/tasks/ci_experiment/test_generator.py::test_the_job_under_test_keeps_its_id_runner_and_environment`

### D7: Give a runner without a pinned checksum a text that no checksum matches

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let the lookup come out empty
- **Why**: the action checks nothing when the value is empty, and says nothing
  about it. With the text, the step stops with "SHA256 mismatch".
- **Cost**: a job on a new platform fails until its checksum is pinned.
- **Enforced at**: `tests/unit/tasks/mise_checksum_rules.py` — `f"|| '{NO_CHECKSUM_PINNED}' }}}}"`
- **Pinned by**:
  `tests/unit/tasks/test_mise_checksum_rules.py::test_any_other_expression_is_found`

### D8: Accept only the one expression that the workflows use

- **Decided in**: plan
- **Status**: active
- **Alternatives**: evaluate any GitHub expression in the test
- **Why**: any other text counts as a fixed value and so fails. The test needs
  no copy of GitHub's evaluator, whose mistakes could hide an empty value.
- **Cost**: a reworded expression that would work must be changed in the test
  too.
- **Enforced at**: `tests/unit/tasks/mise_checksum_rules.py` — `if sha256 != PINNED_SHA256_OF_THIS_RUNNER:`
- **Pinned by**:
  `tests/unit/tasks/test_mise_checksum_rules.py::test_any_other_expression_is_found`

### D9: Refuse a runner whose platform the test does not know

- **Decided in**: plan
- **Status**: active
- **Alternatives**: pass over it, because the step would fail at run time
- **Why**: the test cannot say what such a step gets, and a silent pass would
  look like a proof.
- **Cost**: a new runner label must be added to the test's table.
- **Enforced at**: `tests/unit/tasks/mise_checksum_rules.py` — `if platform is None:`
- **Pinned by**:
  `tests/unit/tasks/test_mise_checksum_rules.py::test_a_runner_of_an_unknown_platform_is_found`

### D10: Leave the pinned checksums that no job uses uncompared

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - compare the whole map in each workflow file with the table
  - keep only the Linux on x64 value in `runtime-pin-guard.yml`
- **Why**: this settles Q1 of `release-tools-questions.md` with option A. The
  one job of `runtime-pin-guard.yml` runs on Linux on x64, so three of its four
  values are never used. A stale one cannot make a check pass or go missing: if
  a job started to use it, the test would name it and the step would stop.
- **Cost**: an upgrade of mise can leave those three values behind, and nothing
  fails. The README says so.
- **Enforced at**: `tests/unit/tasks/mise_checksum_rules.py` — `for label in labels[job.id]:`
- **Pinned by**: none

### D11: Install the release jobs' tools fresh, and accept only the boolean `false`

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - give the release jobs a tools cache under a name of their own
  - accept the text `'false'` too, as `is_switched_off` does
- **Why**: a name is no barrier to a package that deliberately writes to the
  cache, and `mise.lock` does not check what a cache restores.
- **Cost**: each release run needs the tools' download servers.
- **Enforced at**: `tests/unit/tasks/release_cache_rules.py` — `elif step.inputs["cache"] is not False:`
- **Pinned by**:
  - `tests/unit/tasks/test_workflows.py::test_the_release_jobs_restore_no_cache_but_their_own_cargo_cache`
  - `tests/unit/tasks/test_release_cache_rules.py::test_a_cache_input_other_than_the_boolean_false_is_found`

### D12: List the actions and inputs a release job may use

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - refuse only the actions that are known to restore a cache
  - share the list of six actions in `release_fidelity.py`
- **Why**: a list of known caches misses the one that nobody has thought of.
  The list in `release_fidelity.py` answers another question: whether an action
  sets a build variable. `mise_toml` or `tool_versions` would switch off the
  locked install, and with it the checksum of `minisign`.
- **Cost**: whoever adds an action or an input to a release job must check it
  and extend a list.
- **Enforced at**:
  - `tests/unit/tasks/release_cache_rules.py` — `and step.action not in ACTIONS_THAT_RESTORE_NO_UNLISTED_CACHE`
  - `tests/unit/tasks/release_cache_rules.py` — `for name in sorted(step.inputs.keys() - RELEASE_MISE_INPUTS):`
  - `tests/unit/tasks/release_cache_rules.py` — `for name in sorted(step.inputs.keys() - RELEASE_RUST_CACHE_INPUTS):`
- **Pinned by**:
  - `tests/unit/tasks/test_release_cache_rules.py::test_an_unlisted_action_in_a_release_job_is_found`
  - `tests/unit/tasks/test_release_cache_rules.py::test_a_mise_input_that_switches_off_the_locked_install_is_found`
  - `tests/unit/tasks/test_release_cache_rules.py::test_another_cargo_cache_input_in_a_release_job_is_found`

### D13: Keep the release jobs' cargo cache names apart in every workflow file

- **Decided in**: plan
- **Status**: active
- **Alternatives**: check only the release jobs' own steps
- **Why**: the release jobs still restore a cargo cache. Another job could take
  its name by accident, through an input, a saved key or an equal job id.
- **Cost**: a saved key may not start with an expression, even a harmless one.
- **Enforced at**:
  - `tests/unit/tasks/release_cache_rules.py` — `if is_release_job and file_name != RELEASE_WORKFLOW:`
  - `tests/unit/tasks/release_cache_rules.py` — `if key.startswith((RUST_CACHE_NAME, EXPRESSION)):`
  - `tests/unit/tasks/release_cache_rules.py` — `yield from _borrowed_cargo_name_findings(step)`
- **Pinned by**:
  - `tests/unit/tasks/test_release_cache_rules.py::test_a_release_job_id_in_another_workflow_is_found`
  - `tests/unit/tasks/test_release_cache_rules.py::test_a_saved_key_that_can_name_a_cargo_cache_is_found`
  - `tests/unit/tasks/test_release_cache_rules.py::test_another_job_that_could_borrow_a_release_cargo_name_is_found`

### D14: Compare action names without regard to case in the rules for all jobs

- **Decided in**: plan
- **Status**: active
- **Alternatives**: compare the exact text, as the list for a release job does
- **Why**: GitHub ignores case, so `swatinem/rust-cache` runs the same action.
  In a release job another case is already refused, because it is not on the
  list.
- **Cost**: the two kinds of rule compare names in two ways.
- **Enforced at**: `tests/unit/tasks/workflow_model.py` — `return (step.action or "").casefold() == action.casefold()`
- **Pinned by**:
  - `tests/unit/tasks/test_release_cache_rules.py::test_a_borrowed_name_is_found_when_the_action_is_in_another_case`
  - `tests/unit/tasks/test_mise_checksum_rules.py::test_an_action_name_in_another_case_is_checked_too`
