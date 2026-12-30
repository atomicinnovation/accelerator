---
type: "plan"
id: "2026-12-30-PP-1138-keep-the-jobs-identity-out-of-build-steps"
title: "Keep the Job's Identity out of Build Steps Implementation Plan"
date: "2026-12-30T23:26:14+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "ready"
work_item_id: "work-item:PP-1138"
parent: "work-item:PP-1138"
relates_to: ["work-item:PP-1139"]
tags: ["ci", "security", "github-actions", "mise"]
revision: "58f8539c"
repository: "accelerator"
last_updated: "2026-12-30T23:26:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Keep the Job's Identity out of Build Steps Implementation Plan

## Overview

`mise.toml` removes the two variables with which a program asks GitHub for the
job's identity token. Every task and every `mise exec` then runs without them.
The one `run` step that starts a program outside mise goes through it too, and
a test keeps it so. It is one phase, written test first.

"Identity job" means a job that may request an identity token: `prerelease`,
`release` and `deploy-docs` in `.github/workflows/main.yml`.

## Current State Analysis

What the identity jobs start, and who sees the two variables:

| Started by | Program | Today | After |
| --- | --- | --- | --- |
| `mise run`, prepare tasks | cargo: `zigbuild` and `metadata`, with build scripts and procedural macros | Sees them | Does not |
| `mise run`, prepare tasks | `rustup target add` | Sees them | Does not |
| `mise run`, prepare tasks | `npm ci` with install scripts, the frontend build, the licence report | Sees them | Does not |
| `mise run`, sign and finalise tasks | `minisign`, `git`, `gh`, the signature check | Sees them | Does not |
| `mise run`, host tasks | Python, Node | Sees them | Does not |
| "Compute this job's cache key input" | `uv run` and Python, directly | Sees them | Does not |
| `jdx/mise-action`, after its install | `uv sync`, as mise's hook | Sees them | Does not |

Actions, and what an action starts, are not covered. The attestation and Pages
actions need the variables and keep them.

`cargo install` and `nextest` run in no identity job. They run through mise, so
they are covered as well. The other `run` steps are plain shell: `echo`, `cat`
and `[`.

No task needs the identity. Signing uses `minisign` and publishing uses `gh`.
`cosign` only verifies, and only in `assemble-runtime`, which holds no
permission.

### Key Discoveries

- GitHub's runner sets both variables after it reads a step's `env:`
  (`ScriptHandler.cs` in `actions/runner`). So the workflow cannot blank them.
- In mise, `NAME = false` under `[env]` removes a variable. Tried with mise
  2026.10.8: it is gone in a task, in a task that a task starts, in
  `mise exec`, in a shim and in the `postinstall` hook.
- `mise env --json`, which `jdx/mise-action` exports to later steps, leaves the
  removed names out. The actions are therefore not affected.
- `cargo_environment` in `tasks/shared/cargo_command.py` covers cargo alone.
  Other tools would each need the same treatment.
- `CACHE_PINS_COMMAND` in `tests/unit/tasks/rust_cache_rules.py` fixes the text
  of the cache key step for all ten jobs that have it.
- `uv.lock` has a wheel for every package, so `uv sync` builds nothing.

## Desired End State

A program started by a `run` step of an identity job has neither variable, and
a test fails when a new step goes round mise.

## What We're NOT Doing

- Moving the build to a job of its own: PP-1139.
- Changing what actions see.
- Adding the names to `JOB_TOKEN_VARIABLES`. It would be a second list, and
  cargo never runs outside mise in these jobs.

## Implementation Approach

One place, `[env]` in `mise.toml`, for every tool at once. The behaviour test
runs the real mise, so a mise upgrade that changes the meaning of `false` fails.
The workflow test reads the commands of the identity jobs and allows only
`mise run`, `mise exec --` and plain shell. It does not list bad programs, so a
tool nobody thought of fails too.

The cache key step changes in all ten jobs, because one rule fixes one text.

## Phase 1: Run without the identity

### Changes Required

#### 1. The variables are gone under mise

**File**: `tests/unit/tasks/test_job_identity.py` (new)

Set both variables, start a program that prints the names in its environment,
and assert that neither is there: once through `mise exec --`, once through a
task. The task comes from a scratch global mise configuration, so the
repository's own `[env]` applies and no task is added for the test.

**File**: `mise.toml`

```toml
[env]
ACTIONS_ID_TOKEN_REQUEST_URL = false
ACTIONS_ID_TOKEN_REQUEST_TOKEN = false
```

#### 2. No step of an identity job goes round mise

**File**: `tests/unit/tasks/job_identity_rules.py` (new)

`identity_findings(workflows)` names the file, the job, the step and the
command. A job counts when `effective_permissions.writes("id-token")` is true,
which covers the job, the workflow and `write-all`. A step in a shell other than
bash is a finding, because its text cannot be read as shell.

Its cases change a copy of `main.yml`: cargo, npm, uv, rustup, pip, a program
after `&&`, `;`, a pipe, in `$(…)` or in an `if`, a variable set before a
command, `mise install`, `mise exec` with options, a substitution that cannot be
read, and the three sources of the permission. A changed folder, `defaults` and
a mise setting are findings too, on the workflow, the job or the step, because
mise may then not read our `[env]`. Only `MISE_GITHUB_TOKEN` is allowed. A job
without the permission may do all of it.

**Files**: `.github/workflows/main.yml`, `tests/unit/tasks/rust_cache_rules.py`

The cache key step becomes `mise exec -- uv run …`.

#### 3. Say so

**File**: `tasks/README.md`

A section "The job's identity" beside "The release jobs' caches".

### Success Criteria

#### Automated Verification

- [ ] The new tests fail before each change and pass after it
- [ ] `mise run test:unit:tasks` passes
- [ ] `mise run check` passes
- [ ] `mise run` passes
- [ ] The diff of `main.yml` touches no permission and no attestation step

#### Manual Verification

- [ ] After the merge, an ordinary `prerelease` run on `main` passes "Prepare
      prerelease" and "Attest binary provenance"

## Migration Notes

The tools cache of `jdx/mise-action` is named after `mise.toml`, so every job
with `cache: true` misses it once on the pull request and once on `main`. The
release jobs have no tools cache and see no difference. Cargo caches keep their
names. To undo the change, remove the two lines from `mise.toml`.

## References

- Work item: `meta/work/PP-1138-keep-the-job-s-identity-out-of-build-steps.md`
- Pattern for a rule module: `tests/unit/tasks/release_cache_rules.py`
