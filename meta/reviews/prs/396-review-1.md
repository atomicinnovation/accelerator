---
type: "pr-review"
id: "396-review-1"
title: "[PP-1126] Install the release jobs' tools fresh and check mise and minisign"
date: "2026-12-30T19:05:46+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:396"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["security", "correctness", "test-coverage", "documentation"]
review_number: 1
pr_number: 396
tags: ["ci", "security", "github-actions"]
last_updated: "2026-12-30T19:05:46+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #396 - [PP-1126] Install the release jobs' tools fresh and check mise and minisign

**Verdict:** COMMENT

Safe to merge. With `cache: false`, neither release job restores or saves a tools cache, and all eight checksums are right. A wrong one stops the job before the downloaded mise is run. The findings are four minor ones and a suggestion; none needs to hold the merge.

### Strengths

- ✅ **The mise checksums are right for every platform.** Each equals its line in the release's `SHASUMS256.txt` and the digest GitHub records for the file. The action downloads an archive, not that file, so the program inside each `.tar.zst` and `.tar.gz` was hashed too: all four platforms match.
- ✅ **The `minisign` checksums are right.** Both 0.12 archives were downloaded again and hashed. The Linux archive holds the two folders that `bin_path` names.
- ✅ **A mismatch stops the job.** The pinned action's built script throws before it puts mise on the path or installs anything. No step has `continue-on-error`, and the `always()` steps only clear a variable or print annotations. A scratch `mise install --locked` with a wrong `minisign` checksum exits 1.
- ✅ **No unchecked artifact is signed.** `assemble-runtime` still uses cached tools, but both release jobs compare its archives with `pins.toml` in their own checkout before they sign.
- ✅ **The rules catch the likely mistakes.** `cache: true`, `actions/cache/restore` in a release job, a changed checksum and an unknown runner label all fail in a scratch copy.

### General Findings

- 🔵 **Documentation**: Some sentences of the pull request description are not exact.
  - "Nothing is published before 'Finalise prerelease', the last step": "Raise the job's annotations" comes after it, and "Attest binary provenance", before it, already creates attestations. In `release`, the stable release is public before the post-stable steps run.
  - "The fresh tool matched its checksum": not `rust`, which has none in `mise.lock` and relies on rustup's own check.
  - "Compare our value with the tables above": the tables hold only mise and `minisign`. For another tool, compare with its entry in `mise.lock` before this change, as the plan says.
  - "Fails exactly one test": true of the three tests over the real files. In the wider workflow tests, `cache: true` in `release` fails 29 and a wrong macOS checksum fails 24, because the rules' own tests start from the real files.
- 🔵 **Documentation** (suggestion): `tasks/README.md:1015` says the macOS archive "serves both macOS" platforms. The description says it holds an ARM program only. One sentence in the README would save a maintainer on an Intel Mac a puzzle at the next step, which needs a working `minisign`.

### Not Covered

The Linux jobs of this pull request pass their install step. `smoke-runtime`, `assemble-runtime`, `check-measure-harness`, the macOS jobs of `test-integration` and `test-e2e`, and the release jobs run only on `main`, so their first run comes after the merge.

## Inline Comments

### `tests/unit/tasks/test_workflows.py:764-768` — Only `minisign` is guarded against a lost checksum
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

🔵 **Test Coverage**

This test looks at `minisign` only. The fresh install in the release jobs relies on `mise.lock` for 12 other tools as well, and nothing fails if one of them loses its checksum.

I removed the macOS ARM checksum of `uv`, and then of `gh`, in a scratch copy: all 676 workflow tests passed. mise does not object either. With 2026.10.8, `mise install --locked` of `jq` from an entry with a `url` and no `checksum` installs and exits 0.

**Impact**: An upgrade that locks a tool without a checksum, as `mise lock` does for `minisign` 0.12, would let a release job install an unchecked download. The README would still say that 13 of the 15 tools have one.

**Suggestion**: Check every tool in `mise.lock` on all four platforms, with `rust` and `cosign` as the named exceptions. This can be a follow-up.

---

### `tasks/README.md:983-984` — `assemble-runtime` breaks this rule, and the section does not say why
**Severity**: minor | **Confidence**: high | **Lens**: documentation

🔵 **Documentation**

`assemble-runtime` builds the driver and browser archives that the release jobs sign and publish. It is not in `RELEASE_BUILDING_JOB_KEYS`, and it still restores the shared tools cache. That is safe, because `prepare` compares each archive with `pins.toml` before anything is signed, but this section never mentions it.

**Impact**: A reader takes it that nothing we ship is built with cached tools, or cannot tell whether a similar new job belongs in the list.

**Suggestion**: Name the exception and its reason, for example: "`assemble-runtime` keeps the shared tools cache. The release jobs check its archives against `pins.toml` before they sign them."

---

### `tasks/README.md:987-991` — "Re-run the failed job" is wrong after the stable release is out
**Severity**: minor | **Confidence**: medium | **Lens**: documentation

🔵 **Documentation**

This is true of the "Install dependencies" step only, but it starts with any failed download. `release` publishes the stable release and then runs `prerelease:prepare`, which downloads again. If a download fails there, the stable release is already public.

**Impact**: `RELEASING.md` says of a failed post-stable `prerelease:prepare`: "Do not re-run the release job: it would restart at `release:prepare` against a final version whose tag exists". A maintainer who follows this paragraph would do the opposite.

**Suggestion**: Limit it to the install step: "If the 'Install dependencies' step still fails, that job has signed and published nothing." Then point to `RELEASING.md` for a failure after "Finalise stable release".

## Per-Lens Results

### Security

**Summary**: No release job runs a tool from a cache or artifact that a less trusted job can write, beyond the cargo cache that the README admits. No inline finding.

### Correctness

**Summary**: No defect found. The `sha256` expression gives a checksum for every runner label in use, and a mismatch stops the job.

### Test Coverage

**Summary**: The rules cover the likely edits to the workflow files. One inline finding, on the other locked tools. `lockfile = false` in `mise.toml` passes the tests too, but `mise install --locked` then refuses to install, so CI stops.

### Documentation

**Summary**: The new text is largely accurate. Two inline findings in `tasks/README.md`, one suggestion there, and the points on the pull request description above.
