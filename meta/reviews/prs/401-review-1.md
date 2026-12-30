---
type: "pr-review"
id: "401-review-1"
title: "[PP-1135] Attest only the files that a release publishes"
date: "2026-12-30T23:10:50+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:401"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["security", "correctness", "safety", "test-coverage"]
review_number: 1
pr_number: 401
tags: ["ci", "security", "release"]
last_updated: "2026-12-30T23:10:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #401 - [PP-1135] Attest only the files that a release publishes

**Verdict:** COMMENT

No critical or major finding, and nothing here blocks the merge. The check accepts the file set of a real prerelease, refuses everything else that was tried, and stops each cut before its first commit, tag, push or release. The findings are gaps in the rules against later edits of `main.yml`, and gaps in the recovery text.

### What was checked

- **The real file set**: the 135 assets of `v1.24.0-pre.155` are exactly the names in `published_files()`. That prerelease's attestation names 139 files: these 135, with equal digests, and the four `accelerator-verify` programs. That run's staging folder therefore held no other file whose name starts with `accelerator-`. The code that writes to the folder leaves nothing else there.
- **The check on made-up folders with those names**: it passes. It refuses `.DS_Store`, a log, a stray `.sealed.old` and a leftover `.tmp`. An unreadable file, a broken manifest, a missing folder, a missing variable and an unwritable temporary folder each end with exit code 1 and no step output.
- **The checksums file**: 135 lines, 135 different names, 14 KB against the pinned action's limit of 512 KB, in the format that its parser reads.
- **The three cuts**: same shape and order, each attest step reads the id of the check directly before it, and a second cut gets new digests.

### Cross-Cutting Themes

- **The rules are strict inside a cut and looser around it** (flagged by: test-coverage, security): the finalise command, job-level keys and attesting in other jobs are not held.

### Strengths

- ✅ One list serves the upload and the attestation, and the action receives names and digests, not globs.
- ✅ The rules list what a step may have. A wildcard, a removed or moved check, `continue-on-error` on the check, a shared step id and a download by pattern were all tried again and all found.
- ✅ Runs that already wait for approval are not broken: the tasks that they call still exist.
- ✅ The text is sober about the weakness and says what only the first prerelease can prove.

### General Findings

- 🔵 **Security**: The check guards against files that reach the release folder from elsewhere. It is not a boundary against code that runs inside the release job itself. That limit is older than this pull request and is separate work, but the documents should not be read as promising more.
- 🔵 **Safety**: The table in the description leaves out two warnings that `RELEASING.md` has, about when not to approve a waiting run. Adding them, or a link, would help. The number of waiting runs is 37 by now.

## Inline Comments

### `tests/unit/tasks/release_attestation_rules.py:126-131` — The finalise steps are matched loosely
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage, security

The sign and check commands are compared exactly, but the finalise step is the first one in the cut that `_FINALISE.search` matches. In a scratch copy, each of these edits to `main.yml` passed both these rules and the rest of `test_workflows.py`:

- a finalise step that runs another command before `mise run prerelease:finalise`
- `release:finalise` and `prerelease:finalise` swapped in the `release` job
- a second finalise step under a name that does not start with "Finalise", with `if: failure()`

**Impact**: the first can change a file after its digest was attested, the second publishes the stable cut without its changelog guard, and the third publishes a cut that the check refused. Today's workflow does none of these.

**Suggestion**: list the finalise commands per job, as `SIGN_COMMANDS` does, and require exactly those steps, by equality of `run_text`, over the whole job. Add one test for each case above.

---

### `tests/unit/tasks/release_attestation_rules.py:37-46` — Attesting elsewhere through the sibling action is not found
**Severity**: minor | **Confidence**: high | **Lens**: security, test-coverage

Only `actions/attest-build-provenance` in `main.yml` counts as attesting. A step that uses `actions/attest` with a wildcard passes every workflow test when it is added to another job, such as `build-docs`. Other workflow files are not looked at. Inside the two release jobs the action allowlist of the cache rules already refuses it.

**Impact**: a later edit could bring back a wildcard attestation with all tests green. No job does this today.

**Suggestion**: one rule over all `repository_workflows()`: `attestations: write` and any `actions/attest*` step are allowed only in `prerelease` and `release` of `main.yml`.

---

### `tests/unit/tasks/release_attestation_rules.py:59-66` — continue-on-error on a release job is not found
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

At job level the rules look only for `defaults`. With `continue-on-error: true` on the `prerelease` or the `release` job, no workflow test fails.

**Impact**: a refused cut would still stop, but the jobs that need it could go on. `approve-release` could open after a refused prerelease, although `RELEASING.md` says that this run's stable release cannot start. The docs could be deployed after a refused release.

**Suggestion**: report the key `continue-on-error` on both release jobs, with one test per job.

---

### `tests/unit/tasks/test_build.py:1213-1229` — The assembled runtimes are not held to the published list
**Severity**: minor | **Confidence**: medium | **Lens**: test-coverage

This test holds the cross-compiled binaries to what the check allows. The runtime assembly also fills `dist/release`, and its uploads take `accelerator-*-<platform>.tar.gz*`, but no test compares what it writes with the list.

**Impact**: a new sidecar file would pass the pull request's CI and first be refused in the prerelease job, after the cross-compile. That blocks prereleases until a fix merges. The present files are all on the list.

**Suggestion**: in the assembly test, assert that the names written are a subset of the names in `published_files()`.

---

### `RELEASING.md:607-609` — The other recovery procedure lacks this condition
**Severity**: minor | **Confidence**: high | **Lens**: safety

The error message of a failed finalise sends the maintainer to "Recovering a release finalise left unfinished" in `tasks/README.md`. Step 3 there completes the same kind of draft, but asks only to verify every asset against the signed manifest.

**Impact**: somebody who follows the error message can publish a draft without looking at its provenance. The manifest lists neither the debug archives nor the notices file, so that step does not cover them.

**Suggestion**: add the `gh attestation verify` condition to that step, or let one procedure refer to the other.

---

### `RELEASING.md:174` — "Deploy by hand" has no route in the repository
**Severity**: minor | **Confidence**: high | **Lens**: safety

`deploy-docs` in `main.yml` is the only Pages deployment, `main.yml` cannot be started by hand, and no task deploys the docs. This row also forbids a re-run of the job that they need. The older text on a refused prepare has the same gap.

**Impact**: after a refused post-stable cut the stable release is public, while its documentation stays at the previous version and the maintainer finds no procedure.

**Suggestion**: write down the steps if there are any. If not, say that the docs wait for the next stable release.

---

### `RELEASING.md:185-188` — A second harmless refusal: a file retired during the stable cut
**Severity**: suggestion | **Confidence**: high | **Lens**: correctness

The `release` job pulls `main` again before its second cut, and `dist/release` is not cleaned in between. If a sub-binary is retired on `main` while the stable cut runs, that cut's files for it are still there, and the post-stable check refuses them.

**Impact**: rare and safe, because the stable release is complete and the next push cuts the prerelease. But the message names files that this text does not explain.

**Suggestion**: add one sentence for this case. No code change is needed.

## Per-Lens Results

### Security

**Summary**: The subjects come only from a checksums file built from the upload's own list. No way was found for an extra file in the folder to be attested by the present workflow. Two gaps in the rules and one older, general limit.

**Comments**:

- `tests/unit/tasks/release_attestation_rules.py:126` — The finalise steps are matched loosely (minor)
- `tests/unit/tasks/release_attestation_rules.py:37` — Attesting elsewhere through the sibling action is not found (minor)

### Correctness

**Summary**: Every writer to the staging folder was traced: downloads, both cross-compiles, notices, signing and the manifest. The result is the published list plus the four verify programs, for all three cuts. One rare refusal is not documented.

**Comments**:

- `RELEASING.md:185` — A second harmless refusal: a file retired during the stable cut (suggestion)

### Safety

**Summary**: The check precedes the first commit, tag, push and draft in every cut and fails closed. Waiting runs and the local release tasks keep working, and the advice to keep the task on a rollback is right. Two gaps in the recovery text.

**Comments**:

- `RELEASING.md:607` — The other recovery procedure lacks this condition (minor)
- `RELEASING.md:174` — "Deploy by hand" has no route in the repository (minor)

### Test Coverage

**Summary**: The task and each rule are tested against literal results, and the removed glob tests are replaced. The finalise command, job-level keys, the sibling action and the assembly output are not held.

**Comments**:

- `tests/unit/tasks/release_attestation_rules.py:126` — The finalise steps are matched loosely (minor)
- `tests/unit/tasks/release_attestation_rules.py:37` — Attesting elsewhere through the sibling action is not found (minor)
- `tests/unit/tasks/release_attestation_rules.py:59` — continue-on-error on a release job is not found (minor)
- `tests/unit/tasks/test_build.py:1213` — The assembled runtimes are not held to the published list (minor)
