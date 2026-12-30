---
type: "plan-validation"
id: "2026-12-30-PP-1119-give-package-installing-ci-jobs-a-read-only-token-validation"
title: "Validation Report: Give Package-Installing CI Jobs a Read-Only Token Implementation Plan"
date: "2026-12-30T12:07:18+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-30-PP-1119-give-package-installing-ci-jobs-a-read-only-token"
tags: ["ci", "security", "github-actions"]
last_updated: "2026-12-30T12:07:18+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Give Package-Installing CI Jobs a Read-Only Token

### Implementation Status

✓ Phase 1: Guard and narrow the installing jobs' tokens - Fully implemented

### Automated Verification Results

✓ `mise run test:unit:tasks --filter 'test_workflows'`: 82 passed
✓ `mise run fix && mise run check` exits 0 and leaves no change. It holds `build-system:check`, `actionlint` included
✓ Bare `mise run` exited 0 in the implementation session, on the same workflow and test code. It was not repeated for this report
✓ The implementation session's log shows the six expected failures before the workflow edit. That was read, not reproduced

### A Check Against the Real Workflow

A scratch script, not kept, parsed `main.yml` on `main` and on this branch and ran the guard over changed copies:

- exactly five jobs differ, each only by `permissions: {contents: read}`. With that key removed, the two files parse the same, so `approve-release` and every release job are untouched
- `approve-release` is now the only job without `permissions:`, and it installs nothing
- on `main`'s file, the guard names the same five jobs
- 18 jobs in `main.yml` have a `jdx/mise-action` step. With `permissions:` removed from any one of them, the guard names that job and no other
- a new installing job without `permissions:`, added to a copy, is named

### Code Review Findings

#### Matches Plan:

- The guard, its three own tests, the test over every workflow file and the exact-permission test are as the plan gives them
- An empty `permissions:` key counts as the default, so the guard rejects it

#### Deviations from Plan:

- None

#### Potential Issues:

- The guard asks whether permissions are declared, not how broad they are. The plan leaves that out on purpose
- A job that installs packages without a direct `jdx/mise-action` step escapes the guard, for example through `setup-node` or a composite action. No job does this today

### Manual Testing Required:

1. On the pull request's CI run:
  - [ ] `check-build-system`, `check-docs`, `check-supply-chain` and `check-visualiser-frontend` succeed, and each log's "GITHUB_TOKEN Permissions" group lists only `Contents: read` and `Metadata: read`

2. On the first push run on `main` after the merge:
  - [ ] `check-measure-harness` on both operating systems lists the same two permissions, reaches its smoke-check step, and has no 401, 403 or "Resource not accessible by integration". Read the logs, because `continue-on-error` hides a failure

### Recommendations:

- None before the merge
