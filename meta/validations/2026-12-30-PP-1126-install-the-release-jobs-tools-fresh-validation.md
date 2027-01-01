---
type: "plan-validation"
id: "2026-12-30-PP-1126-install-the-release-jobs-tools-fresh-validation"
title: "Validation Report: Install the Release Jobs' Tools Fresh Implementation Plan"
date: "2026-12-30T17:52:50+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-30-PP-1126-install-the-release-jobs-tools-fresh"
tags: ["ci", "security", "github-actions", "mise", "minisign"]
last_updated: "2026-12-30T18:28:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Install the Release Jobs' Tools Fresh

### Implementation Status

✓ Phase 1: Check minisign against a checksum - Fully implemented
✓ Phase 2: Check mise itself against a checksum - Fully implemented
✓ Phase 3: Give the release jobs no tools cache - Fully implemented

### Automated Verification Results

All of these ran on the branch after its rebase onto #395, which also changes `main.yml` and `test_workflows.py`, unless a line says otherwise.

✓ The tests around the change, signing and the CI experiments: 1,973 passed, one skipped. The skipped one is `test_uv_resolves_through_the_gate_shims`, which this change does not touch. No signing test was skipped
✓ `mise run test:unit:cli --filter "binary(tree_resolution)"`: 88 passed, none skipped, before the rebase
✓ `mise exec -- minisign -v` reports 0.12, before the rebase
✓ `mise install --locked` finds all 15 tools and leaves `mise.lock` unchanged. On this machine it needs `MISE_CEILING_PATHS` set to the folder above the workspace. Without that, mise also reads `~/.tool-versions`, which asks for a `go` that `mise.lock` does not hold, and the command exits 1. That is not new. This ran before the rebase
✓ `mise run fix && mise run check` exits 0 and leaves no change
✓ Bare `mise run` exited 0 at 18:27 UTC and left no change

### The Workflow Diff

`.github/workflows` changes by 100 lines added and two removed:

- two `cache: true` lines become `cache: false`, in `prerelease` and `release`
- 19 `sha256` inputs of four lines each, 18 in `main.yml` and one in `runtime-pin-guard.yml`
- two equal maps of the four pinned checksums, one for each file

The two release jobs change by those two things only.

### Checks Made Again, Apart from the Tests

- **The `minisign` checksums.** Both 0.12 archives were downloaded again. Their SHA-256 values equal `mise.lock`. Their signatures were checked with OpenSSL's Ed25519, and not with `minisign`, against the key in the project's README at tags 0.10 and 0.12. A changed message failed
- **The mise checksums.** All four equal the program lines in the `SHASUMS256.txt` of 2026.10.8
- **A scratch install of `minisign`** on each of the four platforms: with the right checksum it passes, and with a wrong one it exits 1 with "Checksum mismatch". Three platforms were tried on this ARM Mac: macOS on Intel through Rosetta, and both Linux ones by telling mise to act as them
- **The program on the path.** macOS gets the ARM program, version 0.12, on both kinds of processor. For Linux, mise reads `bin_path` for the real machine even when told to act as another, so the path was tried by giving this machine each Linux `bin_path`. mise then found an ELF program for x86-64 and for aarch64
- **The pinned action's own script**, with a scratch home folder: a wrong `sha256` and the text for an unknown runner both fail with "SHA256 mismatch", and the right one passes

### One Breakage for Each Rule

Each was made in the text of the real files, in a scratch copy, and not in memory as the unit tests do. The three tests over the real files ran each time. Exactly one failed, and it named the place. The trial gave the same result after the rebase.

| Row | Breakage |
| --- | --- |
| a | `prerelease` has another id |
| b | `cache: true` in `release`; `cache: 'false'` in `prerelease` |
| c | `actions/cache` in `prerelease` |
| d | A `shared-key` in `release` |
| e | A `prefix-key` of `v0-rust` in `check-cli` |
| f | `actions/cache/save` with a key that starts with `v0-rust-` in `check-docs` |
| g | A job `release` in `runtime-pin-guard.yml` |
| h | No `sha256` in `check-cli`; a changed value in `runtime-pin-guard.yml`; no Linux ARM entry in the map of `main.yml` |
| i | No checksum for macOS on Intel; no `minisign` entry |

### Code Review Findings

#### Matches Plan:

- The rules, the shared table, the maps, the lock entry and the README sections are as the plan gives them
- The README section states every fact in the item's "README text". It corrects one: the table is in `mise_release_checksums.py`, and not in `test_workflows.py`

#### Deviations from Plan:

- None found

#### Potential Issues:

- `runtime-pin-guard.yml` runs only on Linux on x64, so no test compares its other three checksums. The README says so
- The action unpacks mise in `/tmp/mise` before it moves it. A trial on a developer's machine writes there, outside its scratch folder

### Manual Testing Required:

1. On the pull request's CI run:
  - [x] Every job passes its install step, and the step's log shows the right `sha256`, on Linux and on macOS
  - [x] `test_signing.py` and the launcher's signing tests pass on both systems

2. On `main` after the merge:
  - [x] `smoke-runtime` on all four platforms, `assemble-runtime` and `check-measure-harness` on both systems pass their install step
  - [x] The first `prerelease` installs 15 tools, shows no tools cache line, and has a cargo key with `-prerelease-Darwin-arm64-`
  - [x] The first three `prerelease` install times are recorded

### Recommendations:

- None before the merge. If an install step fails on `main`, follow "How to Go Back" in the plan
