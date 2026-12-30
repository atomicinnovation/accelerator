---
type: "plan-validation"
id: "2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling-validation"
title: "Validation Report: Dependency-Pinning Convention for the Build Tooling Implementation Plan"
date: "2026-12-30T10:29:35+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling"
tags: ["build-system", "dependencies", "uv", "dependabot"]
last_updated: "2026-12-30T11:26:07+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Dependency-Pinning Convention for the Build Tooling

### Implementation Status

✓ Phase 1: The lock drift check - Fully implemented
✓ Phase 2: The written convention - Fully implemented
✓ Phase 3: Declarations that follow the convention - Fully implemented
✓ Phase 4: Dependabot version updates - Fully implemented

Two checks need GitHub after the merge and stay open. They are listed under
Manual Testing Required. A third, a failing CI run on a drifted branch, was not
run: on 2026-12-30 the user accepted the local proof in its place.

### Automated Verification Results

Run again for this report, unless it says otherwise:

✓ The focused unit filters of all four phases together: 202 passed
✓ `mise run test:integration:tasks --filter uv_lock_drift`: 4 passed
✓ `mise run lint:uv-lock:check`, and again with `UV_FROZEN=1` exported
✓ `mise run fix && mise run check` exited 0 and `fix` changed no file
✓ After the comment change below: the pin, comment and lock tests (43 passed)
and `mise run build-system:check`
✓ Every Decision Log anchor (D1–D12) appears exactly once in its file
- The bare `mise run` was not repeated. The implementation run exited 0 on
  792ce073; since then only this plan and two comments in `pyproject.toml`
  have changed.

### Code Review Findings

#### Matches Plan:

- Compared with `main`, `uv.lock` loses exactly `rich`, `markdown-it-py` and
  `mdurl` (47 entries to 44), gains none and moves no version. Only the
  project's own entry and the lock format `revision` (5 to 3) also change.
- `[tool.uv]` is unchanged, and nothing outside the two dependency groups
  changes in `pyproject.toml`.
- With `semver`'s ceiling tightened, `mise run build-system:check` failed with
  "needs to be updated" and left `uv.lock` as it was. On a scratch copy,
  `uv lock` then made the check pass.
- The conformance test failed for each of five trial edits: a low floor, a
  wrong major ceiling, a wrong `0.x` ceiling, an exact pin without a reason,
  and a package declared in both groups.
- No `uv run` under `tasks/` lacks `--frozen`.
- The removal of `rich` is a commit of its own, touching only `pyproject.toml`
  and `uv.lock`. Nothing imports `rich`.
- `check-build-system` runs `build-system:check` on every pull request, and
  "CI passed" needs it.

#### Deviations from Plan:

- The `ruff` and `pyrefly` comments said what their checks run, not what they
  would detect if the version moved, which the work item asks for. This
  validation reworded both. The plan shows the earlier wording.
- The drift test runs the task itself, not `uv lock --check` alone (D2).
- The section tells a contributor to lock the floor with
  `uv lock --upgrade-package`, not a plain `uv lock` (D5).

#### Potential Issues:

- `.github/dependabot.yml` passes the published Dependabot JSON schema
  (`check-jsonschema`, `vendor.dependabot`). That schema is not GitHub's own
  validator.
- An exact pin that rests on a security review alone would fail the test,
  although rule 3 allows it. This is accepted (D8).

### Manual Testing Required:

1. On the pull request:
  - [x] Its description lists every `uv.lock` difference with its reason
2. In CI:
  - Not run, and replaced by the user's decision of 2026-12-30: a branch with a
    drifted `pyproject.toml` fails `check-build-system`. The user accepted the
    local proof and the CI wiring, both under Matches Plan
3. After the merge:
  - [ ] The Dependabot tab shows the `uv` entry with no configuration error
  - [ ] The first update pull request touches only `pyproject.toml` and
    `uv.lock`, raises a floor, keeps its ceiling and passes
    `check-build-system`

### Recommendations:

- Merge, then check the Dependabot tab the same day.
