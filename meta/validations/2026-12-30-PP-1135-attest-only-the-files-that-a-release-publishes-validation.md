---
type: "plan-validation"
id: "2026-12-30-PP-1135-attest-only-the-files-that-a-release-publishes-validation"
title: "Validation Report: Attest Only the Files That a Release Publishes Implementation Plan"
date: "2026-12-30T22:12:18+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-30-PP-1135-attest-only-the-files-that-a-release-publishes"
tags: ["ci", "security", "release", "github-actions"]
last_updated: "2026-12-30T22:12:18+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Attest Only the Files That a Release Publishes

### Implementation Status

✓ Phase 1: The Published List and Its Check - Fully implemented
✓ Phase 2: The Workflow, Its Test and the Documents - Fully implemented

### Automated Verification Results

All of these ran on the branch after its rebase onto `70cad3cf`.

✓ `mise run test:unit:tasks --filter "attestation or workflows"`: 286 passed
✓ `mise run test:unit:tasks --filter registration`: 96 passed
✓ `mise run lint:workflows:check` exits 0, with `actionlint` 1.7.12
✓ The text search of phase 2 prints nothing, and each place that the plan lists was read
✓ `mise run fix` and `mise run check` exit 0 and leave no change
✓ Bare `mise run` exits 0 and leaves no change

### Checks Made Again, Apart from the Tests

- **The published list** has 135 files, the number that `v1.24.0-pre.139` has.
- **The three check and attest pairs** were compared as data. They differ only in the step names, the check's `id` and the reference to that `id`.
- **The attest action** at the pinned commit has the input `subject-checksums` and passes it on unchanged.

### Breakages Tried

Each was made in the text of the real `main.yml`. The test over the real file failed every time and named the job and the step.

| Breakage | Step named |
| --- | --- |
| `subject-path` with a wildcard | Attest stable binary provenance |
| The other cut's output | Attest post-stable binary provenance |
| `\|\| true` after the check's command | Check the published files |
| `continue-on-error` on a check | Check the post-stable published files |
| `if: always()` on finalise | Finalise prerelease |
| A download by pattern | Download linux-x64 runtime |

The rules were tried the other way round too: each condition and each group of rules was switched off in turn, and at least one test failed each time.

### Code Review Findings

#### Matches Plan:

- The task, the rules, the workflow steps and the names are as the plan gives them
- Each cut checks, attests, mints a token and finalises, in this order and with nothing in between

#### Deviations from Plan:

- The changed literal in `test_registration_docs.py` passed at once, because phase 1 had already put `published_files()` in the README. The test now also asks for the name of the check, and that failed first
- The rule tests were written and seen failing in three groups, one for each group of rules, and not one at a time
- An artifact that `assemble-runtime` uploads under a name outside `accelerator-runtime-` is ignored, so that a log, for example, can be uploaded

#### Potential Issues:

- No pull request runs the release jobs. Only the first prerelease after the merge proves the hand-over to GitHub's action
- The two attest steps in `release` have no real run before the next stable release
- The rules read the steps of the jobs. They do not look at an `env` of the job or of the workflow

### Manual Testing Required:

1. After the merge, on `main`:
  - [x] The first prerelease: compare its attestation with its files, as the plan's section "Proof with the first prerelease" says
  - [ ] The next stable release and the prerelease after it: the same comparison

### Recommendations

- Merge, and read the first prerelease before a stable release is approved
- Approve stable releases only from a run that started after the merge
