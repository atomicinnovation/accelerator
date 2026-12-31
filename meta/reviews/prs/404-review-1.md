---
type: "pr-review"
id: "404-review-1"
title: "[PP-1138] Keep the job's identity out of build steps"
date: "2026-12-31T00:26:46+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:404"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["security", "correctness", "test-coverage", "documentation"]
review_number: 1
pr_number: 404
tags: ["ci", "security", "github-actions", "mise"]
last_updated: "2026-12-31T00:26:46+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #404 - [PP-1138] Keep the job's identity out of build steps

**Verdict:** COMMENT

Safe to merge. mise 2026.10.8 really removes the two variables, no release task needs them, and the attestation and Pages actions still get them. The findings are one gap in the workflow test and one wrong sentence in the plan, both minor, and a suggestion. None can stop a release.

Reviewed at `cafa59c4` against `58f8539c`, before a pull request existed.

The gap in the workflow test is fixed in the commit "Refuse steps that move mise away from our settings", and both sentences of the plan are corrected. The conflict in the sync record was resolved when the stack was put together.

### Strengths

- ✅ **The variables are removed, not set to the text "false".** With both set to made-up values, they were absent in a task, in a dependency of a task, in a task that starts another through `mise run` or through a `task` entry, in a task with its own folder, in `mise exec`, in a nested `mise exec` and in the `postinstall` hook. A third variable passed through each time.
- ✅ **The actions keep the variables.** `mise env --json` and `mise env --dotenv` leave the names out. The pinned `jdx/mise-action` exports only the names that it finds there, so nothing blanks them for a later step. The attestation steps, the Pages steps and all permissions are unchanged.
- ✅ **No release task needs the identity.** The prepare, sign and finalise tasks build, sign with `minisign` and publish with `gh`. `cosign` only verifies, and only in `assemble-runtime`, which has no permission. The pinned `gh` program does not contain the variables' names, so `gh attestation verify` cannot depend on them.
- ✅ **The cache keys are the same.** The old and the new command printed the same key for `prerelease`. The new one took about 0.1 s longer.
- ✅ **The test allows known commands and refuses the rest**, so a tool that nobody thought of fails too. It runs the real mise, with a control variable that must arrive.

### General Findings

- 🔵 **Correctness** (suggestion): The branch merges with the stack in every file but one. `.accelerator/state/integrations/linear/last-sync.json` conflicts with both #401 and the PP-1129 branch, because it is one line. Take one side and sync again. In a merged copy of `main.yml`, the new test reports nothing: `attestation:check-published-files` is an ordinary `mise run`, and `choose-mac` and `test-unit-mac-vm` do not hold the permission. No direct `uv run` is left.

### Not Covered

- No workflow was started. How GitHub's runner hands over the variables is taken from the plan and from the documentation.
- The Linux build of mise was not run. The new test runs it in the `test-unit` job, before any release job starts.
- The full `mise run` was not repeated.

## Inline Comments

### `tests/unit/tasks/job_identity_rules.py:14` — Some commands outside this repository's configuration are not found
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage, security

The work item asks that every command, "including one inside `$(…)`", goes through mise "with this repository's configuration in force". Two kinds of step pass the test although they do not:

- A command in brackets inside a substitution. `echo "$( (cargo build) )"` added to `prerelease` gives no finding, because the pattern reads only substitutions without inner brackets and the rest stays one quoted word.
- A step or a job whose `working-directory`, `env` or `defaults` changes the folder, the shell or how mise finds its configuration. `mise exec -- cargo build` with another `working-directory` gives no finding, and mise then does not apply our `[env]`. A job whose `defaults` name another shell is read as bash.

**Impact**: No step does this today, so nothing is exposed. A later step could do it by mistake and the test would stay green.

**Suggestion**: Report a step as unreadable when `$(` is left after the substitutions are replaced. For jobs with the permission, also refuse `working-directory`, any `MISE_` name in `env` other than `MISE_GITHUB_TOKEN`, and `defaults` on the job or the workflow. Add one case for each.

---

### `meta/plans/2026-12-30-PP-1138-keep-the-jobs-identity-out-of-build-steps.md:160` — The release jobs have no tools cache to miss
**Severity**: minor | **Confidence**: high | **Lens**: documentation

The plan says that "each job installs its tools once without a cache". `prerelease` and `release` set `cache: false`, so they install their tools fresh on every run and see no difference. `deploy-docs` installs none.

**Impact**: Somebody who watches the first prerelease after the merge would expect a slower or riskier install that does not happen.

**Suggestion**: Say that every job with `cache: true` misses its tools cache once, on the pull request and again on `main`, and that the release jobs are not affected.

---

### `meta/plans/2026-12-30-PP-1138-keep-the-jobs-identity-out-of-build-steps.md:44` — The plan lists in detail what is still handed the variables
**Severity**: suggestion | **Confidence**: medium | **Lens**: security

The README keeps the limits general, as the work item asks. The plan is as public, and its table names each program that keeps the variables. It gives no steps for misuse and says nothing that the workflow does not show, so this is a matter of tone.

**Suggestion**: Replace those rows with the README's sentence: actions, and what an action starts, are not covered.

---

## Per-Lens Results

### Security

**Summary**: The direct way is closed for everything that the `run` steps start. The remaining limits, actions and the job-wide permission, are stated plainly in the README and are PP-1139's subject.

### Correctness

**Summary**: The variables are removed on every path that the release jobs use. Release steps, actions, cache keys and local use are unchanged.

### Test Coverage

**Summary**: The 46 tests of the new module pass, and so do the 2,069 selected tests on workflows, caches, mise and release rules. The workflow test has the gap above.

### Documentation

**Summary**: The README section is accurate, sober and contains no recipe. The plan's migration note is wrong about the release jobs.

---
*Review generated by /accelerator:review-pr*
