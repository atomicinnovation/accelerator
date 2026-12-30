---
type: "codebase-research"
id: "2026-12-30-PP-1126-fresh-release-tools-and-checksums-for-minisign-and-mise"
title: "Fresh tools for the release jobs, and checksums for minisign and mise"
date: "2026-12-30T13:40:52+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1126"
parent: "work-item:PP-1126"
topic: "How the release jobs can install tools without a cache, and how minisign and mise get a checksum on every platform"
tags: ["research", "codebase", "ci", "security", "mise", "minisign", "github-actions"]
revision: "7d033d77"
repository: "accelerator"
last_updated: "2026-12-30T13:40:52+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Fresh tools for the release jobs, and checksums for minisign and mise

**Date**: 2026-12-30T13:40:52+00:00
**Author**: Toby Clemson
**Git Commit**: 7d033d77, the head of pull request #390, read with
`jj file show`. This document sits on `main` at 819e8f6a.
**Repository**: accelerator

Line numbers are for 7d033d77 unless a line says otherwise. "Tried" means run on
a scratch copy on 30 December 2026, with mise's data in a scratch folder. "Read"
means read in source or documentation and not run.

## Research Question

How does PP-1126 make the two release jobs install their tools without a tools
cache, and check `minisign` and mise itself against a pinned checksum on every
platform? What must change, what guards it, and what can be proved when?

## Summary

1. **There are 19 install steps**: 18 in `main.yml` and one in
   `runtime-pin-guard.yml`. All set `cache: true` and none sets `sha256`. There
   are no composite actions.
2. **`cache: false` is enough for the release jobs.** The action then restores
   nothing and saves nothing.
3. **The action can check mise.** Its `sha256` input is the checksum of the mise
   program, not of the archive. It takes one value, so a job that runs on
   several platforms needs an expression. If the value is empty, it checks
   nothing and says nothing.
4. **`aqua` is the wrong source for `minisign` here.** The item's first proposal
   was to move to it. It covers two of the four platforms, and with a lock file
   the install then **fails** on the other two. That would break two
   `smoke-runtime` jobs, and `prerelease` waits for them.
5. **`github` works on all four**, with two conditions. The checksums must be
   written into `mise.lock` by hand, because the pinned mise finds none for this
   release. And Linux needs a `bin_path`, or no `minisign` is on the path.
6. **The `ubi` source is already gone.** mise removed it in 2026.11.15, on 29
   November 2026, not in 2027.1.0. The pin at 2026.10.8 is safe. A developer
   whose own mise is newer cannot install this repository's tools today.
   `cosign` keeps that problem after this item.
7. **The lock change gives every job a cold cache once.** So the pull request's
   own run really downloads and checks `minisign` on Linux x64 and macOS ARM.
   Linux ARM and macOS Intel run only after the merge.

## Detailed Findings

### 1. Where mise and its tools are installed

Every step uses `jdx/mise-action@e6a8b397…` (release 4.2.0) with `version:
"2026.10.8"`, `install: true`, `cache: true` and `experimental: true`.

| Job in `main.yml` | Line | Platforms | On a pull request? | Tools cache name |
| --- | --- | --- | --- | --- |
| `test-unit` | 44 | Linux x64, macOS ARM | Yes | own, by system |
| `test-integration` | 137 | Linux x64, macOS ARM | Yes | own, by system |
| `test-e2e` | 239 | Linux x64, macOS ARM | Yes | shared `mise-v1` |
| `test-visual-regression` | 311 | Linux x64 | Yes | shared |
| `check-build-system` | 382 | Linux x64 | Yes | shared |
| `check-visualiser-server` | 432 | Linux x64 | Yes | own |
| `check-cli` | 518 | Linux x64 | Yes | own |
| `check-supply-chain` | 597 | Linux x64 | Yes | own |
| `check-architecture` | 642 | Linux x64 | Yes | own |
| `check-attribution` | 747 | Linux x64 | Yes | own |
| `check-visualiser-frontend` | 814 | Linux x64 | Yes | shared |
| `check-measure-harness` | 873 | Linux x64, macOS ARM | No | own |
| `check-docs` | 917 | Linux x64 | Yes | shared |
| `assemble-runtime` | 988 | Linux x64 | No | shared |
| `smoke-runtime` | 1077 | **all four** | No | shared |
| **`prerelease`** | 1173 | macOS ARM | No | shared |
| **`release`** | 1364 | macOS ARM | No, needs an approval | shared |
| `build-docs` | 1532 | Linux x64 | No, after `release` | shared |

`guard-pins` in `runtime-pin-guard.yml:35` runs on Linux x64, daily at 06:17 UTC
on a schedule. The jobs `ci-passed`, `approve-release` and `deploy-docs` install
nothing.

Two other places install tools with mise:

- The gate job of the CI experiments (`tasks/ci_experiment/gate_job.py:58-82`).
  It already sets `cache: false` and a `sha256`, for Linux x64. It installs only
  uv and python, from a `mise.toml` it writes.
- Each developer's machine. A developer installs mise their own way.
  `mise.toml:1` sets the oldest version allowed, not the newest.

**What `cache: false` changes.** Read in the action's `src/index.ts` at the
pinned commit:

- `run()` calls `restoreMiseCache()` only when `cache` is true. Otherwise it
  sets the output `cache-hit` to false.
- The save needs the key that the restore returned, so nothing is saved.
- The cached folder is the whole of `~/.local/share/mise`, with mise's own
  program in `bin/`. So `cache: false` also makes the job download mise.
- `install: true` still runs `mise install --locked`, because the action finds
  `mise.lock`.

Six job logs of run 52694712179 were read: `prerelease`, the four
`smoke-runtime` jobs and one `check-measure-harness` job. Each restored a cache
and reported "installed 1 tool · 14 already installed". The item says the one is
rust, which is outside the cached folder. After the change, `prerelease` should
report 15 installed.

A quoted `'false'` also turns the cache off, because the action reads it as a
boolean. The item's test is stricter, so that there is one spelling.

### 2. How the action checks mise's own program

Inputs, read in `action.yml` at the pinned commit:

- `version`: "The version of mise to use."
- `sha256`: "The SHA256 checksum of the mise binary to verify the download."

There is one value for the step, with no form for each platform.

What the code does, in `setupMise()`:

1. If no mise is in the data folder, it downloads the release archive from
   GitHub with `curl`, once, and unpacks it.
2. If one is there (from a restored cache), it runs `mise version --json`, and
   `mise self-update` if the version differs.
3. If `sha256` is not empty, it hashes the program and stops on a difference.

Tried with the action's own script, run locally:

| Case | Result |
| --- | --- |
| Right checksum | Passes |
| Wrong checksum | Fails: `SHA256 mismatch: expected …, got … for …/bin/mise` |
| Empty checksum | Passes, with no message |
| A changed program already in the folder, as a cache would give | Fails, **but the program had already run once** with `version --json` |

The last row matters for the 17 jobs that keep their cache: the check stops the
job, but only after the restored program ran. The release jobs restore nothing,
so they download, check and only then run it.

**The four checksums for 2026.10.8.** Each equals the program unpacked from both
archive forms (`.tar.zst` and `.tar.gz`), and the line for the bare program in
the release's `SHASUMS256.txt`. The action picks one form by whether `zstd` is
installed, and the program is the same. GitHub marks the release as immutable.

| Platform | `runner.os`-`runner.arch` | SHA-256 of the program |
| --- | --- | --- |
| macOS ARM | `macOS-ARM64` | `dd77de9a7574e38d8409fb06fa85e1581415896639d075987791d8c4e5a57b73` |
| macOS Intel | `macOS-X64` | `a122fd04db5f2da07d24528ed61109bc82142ca44e821d4faafa05650f6ba627` |
| Linux x64 | `Linux-X64` | `c72477ae6c3a8e7d817a322f43da70e4643e75ee5c21265f1c19c894273b7428` |
| Linux ARM | `Linux-ARM64` | `6ee0bd8173f1347514f4974d55fb1fae13aa7f6de0a55338adbefa0667cad7e5` |

The Linux x64 value is the one `gate_job.py:15` already has.

**How a step gets the right one.** Four forms were compared:

| Form | For | Against |
| --- | --- | --- |
| **A. One map for the workflow, one expression in each step** (recommended) | The same line in all 19 steps. Four values in each of two files | An unknown platform gives an empty value, and the action then checks nothing: the test must catch that. One existing test must change (section 5) |
| B. The values written in each step, chosen by `runner.os` and `runner.arch` | No workflow-level `env`, so no existing test changes | The values repeat in 19 steps, and all must be updated at each mise upgrade |
| C. A checksum in each matrix entry | Close to the platform | **Breaks the experiment harness**: it refuses a job whose matrix varies more than `os` (`generator.py:269-270`) |
| D. A shared composite action | One place | The rules in `rust_cache_rules.py`, `job_token_rules.py` and the harness all look for `jdx/mise-action` in the job's own steps |

Form A:

```yaml
env:
  PINNED_MISE_SHA256: >-
    {"macOS-ARM64": "dd77…", "macOS-X64": "a122…",
    "Linux-X64": "c724…", "Linux-ARM64": "6ee0…"}
```

```yaml
sha256: ${{ fromJSON(env.PINNED_MISE_SHA256)[format('{0}-{1}', runner.os, runner.arch)] }}
```

GitHub's documentation lists both `env` and `runner` among the contexts allowed
in `jobs.<job_id>.steps.with`. It gives `runner.os` the values `Linux`,
`Windows` and `macOS`, and `runner.arch` the values `X86`, `X64`, `ARM` and
`ARM64`. The name must not start with `MISE_`, which mise reads as a setting.

Tried: `actionlint` accepts both files with form A. GitHub itself has not
evaluated it yet; the pull request's run is the first to do so.

**What an upgrade of mise then needs**: `min_version` in `mise.toml`, `version`
in 19 steps (an existing test ties these together), four checksums in each
workflow file, the test's table, and the gate job's version and checksum. The
`ubi` problem below comes first.

### 3. How `mise.lock` gets a checksum for `minisign`

**Today.** `mise.toml:37` has `"ubi:jedisct1/minisign[exe=minisign]" = "0.12"`.
The lock entry holds a version and no checksum. mise's documentation says locked
mode does not require a URL for `ubi`, "because those backends do not record
one". `mise lock` confirmed it when tried: 0 entries, 4 skipped.

**What the release publishes.** `minisign` 0.12 has one archive for Linux with
two programs in it (`x86_64/` and `aarch64/`), and one for macOS. The macOS
program is ARM only. GitHub reports no digest for any file of this release,
which was made in January 2025.

| File | SHA-256 |
| --- | --- |
| `minisign-0.12-linux.tar.gz` (both Linux platforms) | `9a599b48ba6eb7b1e80f12f36b94ceca7c00b7a5173c95c3efc88d9822957e73` |
| `minisign-0.12-macos.zip` (both macOS platforms) | `89000b19535765f9cffc65a65d64a820f433ef6db8020667f7570e06bf6aac63` |

Both files pass a check of their published signature with the project's public
key, which is in the README at tag 0.12. The check used a `minisign` from the
same release, so it is supporting evidence and not independent proof.

**The other sources**, tried with mise 2026.10.8:

| Source | `mise lock` for four platforms | Install with `--locked` | Verdict |
| --- | --- | --- | --- |
| `ubi` (now) | No checksum, no URL | Passes unchecked | Must go |
| `aqua` | Checksum for macOS ARM and Linux x64. The other two skipped: its registry entry supports `darwin/arm64`, `windows` and `linux/amd64` | **Fails on macOS Intel and on Linux ARM**: "No lockfile URL found … on platform macos-x64 (--locked mode)" | Not usable |
| `github` | URL for all four, **no checksum** | Passes, unchecked until a checksum is added | **Recommended, with the checksums added** |
| `http` | URL for all four, no checksum | Passes, unchecked | Works, but needs four URLs in `mise.toml` for no gain |

mise's own page on `ubi` names `github` as the replacement.

**The two conditions for `github`.**

1. *The checksums.* Three ways to add them:
   - By hand in `mise.lock`. Tried: a later `mise lock` with 2026.10.8 keeps
     them. A plain `mise install` leaves the file as it is.
   - As `checksum` options in `mise.toml`, for each platform. Tried: checked at
     install. 2026.10.8 does not copy them to the lock file; 2026.12.22 does.
   - Letting `mise install` add one. Tried: it writes a `blake3` checksum of
     whatever it downloaded, only for the machine's own platform. This is not
     good enough, because it trusts the first download.

   By hand in `mise.lock` is recommended: one place, and the same place as the
   other 12 tools.
2. *The path on Linux.* Without `bin_path`, the archive unpacks to
   `minisign-linux/aarch64` and `minisign-linux/x86_64`, and mise puts neither
   on the path: "No executable found for configured tool: minisign". With
   `bin_path` it finds the right one. macOS needs none.

```toml
[tools]
"github:jedisct1/minisign" = { version = "0.12", platforms = { linux-arm64 = { bin_path = "minisign-linux/aarch64" }, linux-x64 = { bin_path = "minisign-linux/x86_64" } } }
```

**Proof that a wrong checksum fails**, with the wrong value in `mise.lock`:

| Platform | How it was tried | Right | Wrong |
| --- | --- | --- | --- |
| macOS ARM | mise for that platform, on this machine | Installs, `minisign 0.12`, signs and verifies a file | Fails: checksum mismatch |
| macOS Intel | mise for Intel, under Rosetta | Installs. The program runs only because this machine is ARM | Fails |
| Linux x64 | mise told to act as that platform (`MISE_OS`, `MISE_ARCH`) | Installs and checks the Linux archive | Fails |
| Linux ARM | The same | The same | Fails |

The two Linux rows prove the download and the checksum, not the path: with those
settings mise still reads `bin_path` for the real machine. The path was tried by
pointing this machine at the Linux archive. **No real Linux machine was used.**

A lock entry that has a URL and no checksum installs without a warning. So
nothing but a test catches a lost checksum.

**The whole tool set** was then installed from the changed `mise.toml` and
`mise.lock`, for macOS ARM and for macOS Intel, with `--locked`: 14 of 14
installed and the lock file was unchanged. `cosign` was left out, because the
trials had used up GitHub's limit for requests without a login (60 an hour).
`cosign` does not change in this item.

**Two traps when the lock file is changed:**

- Do not run `mise lock` for all tools. Tried: it also moves `cargo-nextest` and
  `cargo-llvm-cov` on Linux from musl to glibc files. Name the one tool.
- When GitHub refuses requests, `mise lock` writes an entry with **no
  platforms** and still ends normally. The next locked install fails.

`tasks/README.md:3056-3059` tells people to run `mise lock --platform
linux-x64,macos-arm64,macos-x64` after any tool change. It leaves out Linux ARM,
and it covers all tools. It should be corrected with this change. The comment at
`mise.toml:34-36` says "minisign via ubi" and must change too.

### 4. mise 2027.1.0 and the `ubi` source

**The report is out of date: the removal has already happened.**

- The documentation at our pinned version, 2026.10.8, says: "The ubi backend
  will be removed in mise 2027.1.0; migrate before you upgrade to that release."
- The current documentation says: "It was deprecated in mise 2026.4.0, and mise
  releases after 2026.11.14 no longer include it."
- The notes of 2026.11.15, published on 29 November 2026, say: "The `ubi:`
  backend is removed for security reasons. A config that still names `ubi:`
  fails to install and points you to the replacement."

Tried with 2026.12.22: `mise install --locked` on our tool list fails at once
with "the ubi backend was removed from mise".

What it means here:

- **CI is safe**, because each step pins 2026.10.8.
- **A developer with mise 2026.11.15 or later cannot install the tools today.**
  `min_version` allows those versions, and Homebrew gives the newest.
- **This item fixes half of it.** `minisign` leaves `ubi`. `cosign` stays, by the
  user's decision, and one `ubi` tool is enough to fail the install. Tried: it
  does.
- An upgrade of mise is blocked until `cosign` moves.

For `cosign` 3.1.3, GitHub does report a digest for each file, so mise's `github`
source should record checksums by itself. This was read, not tried.

### 5. The form of the workflow test

**What is there now**, in `tests/unit/tasks/test_workflows.py`:

- `test_every_mise_action_installs_the_mise_floor` (`:740`) and
  `test_every_action_is_pinned_to_a_commit` (`:756`) run once for each file, over
  `workflow_paths(REPO_ROOT / ".github/workflows")`.
- `PUBLISHING_JOBS = ("prerelease", "release")` (`:324`) names the two jobs.
- #390 adds the closest pattern (`:785-868`). A function returns the offending
  jobs, `_jobs_wrongly_holding_the_default_token(workflow)`. A real-file test
  asserts `== []`. Each broken copy is a `Workflow.load(...)` whose `document` is
  changed, and the test asserts the exact offenders. It also imports `MISE_ACTION`
  and `Workflow` from `tasks.ci_experiment.workflow`.
- #387 changes only six lines of this file. Its new guards sit elsewhere:
  `test_uv_lock.py`, `test_python_dependency_pins.py` and
  `manifest_comments.py`. They guard `uv.lock` and `pyproject.toml`. **None reads
  `mise.lock`**, and no other test or task does.

**The form to use**, the same as #390's:

1. Functions that take the workflows by file name and return findings as text,
   such as `main.yml release: jdx/mise-action sets cache to 'false'`.
2. One test over the real files, `== []`.
3. One parametrised test over changed copies, with the expected finding. Rows a
   to h of the item map to one function each.
4. `Step.action`, `Step.inputs` and `Job.steps` from
   `tasks/ci_experiment/workflow.py` give the action name without its version,
   and the inputs. A missing `with` reads as empty. YAML's `false` and the text
   `'false'` stay different, so row b works.
5. Row b compares with `is False`. Do not use `is_switched_off` from
   `cache_actions.py:96`: it accepts the text too.

**Row h** needs the platforms of each job. Nothing gives them directly today:

- The labels come from `runs-on`: a literal, `${{ matrix.os }}`, or in
  `test-e2e` an expression that swaps `ubuntu-latest` for `ubuntu-24.04`
  (`main.yml:227`). `WorkflowJobSpec.labels_of` in
  `tasks/shared/baseline_inventory/workflow_jobs.py:61-94` already resolves
  all three.
- The test needs its own table from label to platform: `ubuntu-latest` and
  `ubuntu-24.04` to Linux x64, `ubuntu-24.04-arm` to Linux ARM, `macos-latest`
  to macOS ARM, `macos-15-intel` to macOS Intel. An unknown label must fail.
- The test evaluates only the one form of expression that the workflows use, and
  treats any other text as a literal.

A prototype did this over 7d033d77. It found 19 steps and 26 step-and-platform
pairs, all without a checksum. With form A added it found none. It then named
the right job and platform for a missing input, a platform left out of the map
and a new mise version. The Linux ARM case reads `main.yml smoke-runtime
linux-arm64: sha256 is ''`.

**The table of right values.** `test_gate_job.py:88-92` has the pattern, a table
by version for Linux x64. Its message says where the number comes from. Best is
one table for all four platforms in a small shared module, used by both tests.

**Row i** reads `mise.lock` with `tomllib`. A platform's part has the key
`platforms.linux-x64`. The prototype named all four platforms on today's file,
two with the `aqua` entry, and none with the `github` entry. It must find the
tool by `jedisct1/minisign` and not by its source, or a move to another source
would escape it.

**Existing tests that react.** 11 modules and the `ci_experiment` folder were run
on a scratch copy of 7d033d77, before and after the change: 2,333 tests. Nine
fail before it, only because the copy lacks some large saved CI logs.

- With form A, **13 more fail**. All are one test,
  `test_the_job_under_test_keeps_its_id_runner_and_environment`
  (`test_generator.py:237-245`), once for each job the harness supports. It
  assumes that `main.yml` has no workflow-level `env`. The harness itself does
  the right thing: it moves the workflow's `env` onto the job, and another test
  (`:923`) says so. So this assertion must expect the workflow's `env` too.
- With form B, the same modules, and the harness's generator and guard tests,
  all pass (1,226). The rest of the `ci_experiment` folder was not run with it.
- The new `minisign` source and the `cache: false` edits break nothing in either
  run.

### 6. What the PP-1014 tools see

Read in `tasks/shared/ci_timing/`, `baseline_inventory/` and
`baseline_coverage/`.

| Change | Coverage inventory | Timing baseline |
| --- | --- | --- |
| `cache: false`, `sha256` | **Nothing.** A step is reduced to name, `run`, `uses`, `if` and `env` (`ci_timing/workflow.py:78-85`) | The step's identity is the same. Only its measured time can change |
| `mise.toml`, `mise.lock` | Nothing | Nothing directly |
| New tests in `test_workflows.py` | Allowed. A lane fails only when its count falls | The unit lane may take slightly longer |
| A test renamed or removed there | **Reported missing** on both systems | — |
| A new commit for `mise-action` | Reported missing, because the full `uses` text is the key | Same identity |

- Nothing under `meta/` must be regenerated.
- No digest of ours covers `main.yml`, `mise.toml` or `mise.lock`. The cargo
  cache keys do not read them either, apart from the `cargo-llvm-cov` pin.
- **The action's own cache key does.** It hashes every `mise.toml` and
  `mise.lock` in the checkout. So the first run after the change finds no tools
  cache, in every job, and saves new entries. The added time is small: the item
  records a median of 33 seconds for macOS installs without a cache, and 7 to 36
  seconds to save. Install times from that run are not a fair sample for the
  timing baseline.
- A comparison that mixes runs from before and after will mix cached and fresh
  install times of `prerelease` under one step.
- The change counts as a CI change there, because it touches `.github/` and
  `mise.toml`. That matters only if a test is renamed or removed, which must then
  be recorded as a gate change.

### 7. What can be proved, and when

| Fact | Before the pull request | In the pull request's run | Only after the merge |
| --- | --- | --- | --- |
| The test fails on each breakage | Yes | Yes | |
| Each mise checksum equals the release's | Yes, all four | | |
| A wrong mise checksum stops the action | Yes, with its own script | | |
| GitHub evaluates the expression | No | Linux x64, macOS ARM | Linux ARM, macOS Intel |
| A wrong `minisign` checksum fails | Yes, two of the four on a simulated platform | | |
| `minisign` installs and signs | macOS ARM | Linux x64, macOS ARM | |
| `minisign` installs on Linux ARM and macOS Intel | Intel with Rosetta; Linux ARM only in part | | `smoke-runtime` |
| `prerelease` restores no tools cache | No | No | A normal prerelease |
| `release` and `build-docs` | No | No | The next approved release |
| `guard-pins` | No | No | Its next daily run |

**The largest risk is `smoke-runtime`.** It is the only job on Linux ARM and
macOS Intel, it runs only on `main`, and `prerelease` waits for it. A mistake on
either platform would stop prereleases until it is fixed. Nothing would have
been signed or published.

**A passing test is not always proof on Linux.** `cli/verify/tests/verify.rs:59-64`
skips when no `minisign` is on the path, even in CI. `test_signing.py:45` and
`cli/launcher/tests/tree_resolution.rs:119` fail in CI, so the proof should rest
on those two.

## Code References

- `.github/workflows/main.yml:1173`, `:1364` - the release jobs' install steps
- `.github/workflows/runtime-pin-guard.yml:35` - the 19th step
- `mise.toml:34-41` - the `minisign` and `cosign` pins; `:45-52` - the comment on
  the lock file
- `mise.lock` - the `ubi:jedisct1/minisign` entry, without a checksum
- `tasks/ci_experiment/gate_job.py:12-17` - the version and checksum already
  pinned for the gate
- `tests/unit/tasks/ci_experiment/test_gate_job.py:88-104` - its table and test
- `tests/unit/tasks/test_workflows.py:721-763`, `:785-868` - the closest tests
- `tasks/shared/baseline_inventory/workflow_jobs.py:61-94` - runner labels
- `tasks/shared/release_fidelity.py:44-53` - a second list of the same six
  actions that the release jobs use
- `tasks/signing.py` - the only code that signs with `minisign`
- `tasks/README.md:876` - "Compiling cargo calls", where the new section follows;
  `:3056` - the lock file instructions

## Architecture Insights

- The repository pins each version in one place and has a test that the copies
  agree. Checksums fit the same pattern: the workflow holds what the action
  uses, and the test holds what it must be.
- Both checks fail open when a value is missing: the action with an empty
  `sha256`, mise with a lock entry that has no checksum. The tests are what
  closes that gap.
- `release_fidelity.py` already refuses an unknown action in the release jobs.
  It asks whether the action changes a build variable. Row c asks whether it
  restores a cache. The two lists are equal today and mean different things.

## Historical Context

- `meta/work/PP-1126-give-the-release-jobs-their-own-cache-names.md` - the item,
  with the user's decisions of 2026-12-30
- `meta/reviews/work/PP-1126-give-the-release-jobs-their-own-cache-names-review-3.md`
  - the review after the checksum decision
- `meta/decisions/ADR-0075-digest-pinned-resolution-chain.md` - how the shipped
  launcher checks what it downloads

## Related Research

- `meta/research/codebase/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
- `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
- `meta/research/codebase/2026-12-29-PP-1106-rust-cache-rule-analysis-parsing.md`

## Open Questions

For the plan:

1. **Where the mise checksums sit.** Recommended: form A, one map in each
   workflow file and one expression in each step.
2. **Which source `minisign` uses.** Recommended: `github`, with a `bin_path` for
   Linux and the checksums written into `mise.lock`.
3. **Proof on Linux ARM before the merge.** Either try the install in a local
   Linux container, which runs natively on an ARM Mac and needs its virtual
   machine started, or accept `smoke-runtime` on `main` as the first proof.
   Recommended: the container.
4. **One table of mise checksums for two tests.** Recommended: a shared test
   module for `test_workflows.py` and `test_gate_job.py`.
5. **Whether rows a to i fit one file.** `test_workflows.py` has 1,174 lines at
   7d033d77. The item names that file for the test. The rules may sit in a module
   beside it, as `rust_cache_rules.py` does.

For the user:

6. **`cosign` and newer versions of mise.** Developers with mise 2026.11.15 or
   later cannot install the tools until `cosign` leaves `ubi`.
   - Option A: a separate small item that moves `cosign` to `github`.
   - Option B: move it in this item as well. This changes the decision that
     `cosign` stays as it is.
   - Option C: leave it until the next upgrade of mise.
   - Recommendation: A, soon. It keeps this item as decided.

## Sources

- mise, the `ubi` source: <https://mise.jdx.dev/dev-tools/backends/ubi.html>, and
  the same page at our version:
  <https://github.com/jdx/mise/blob/v2026.10.8/docs/dev-tools/backends/ubi.md>
- mise 2026.11.15: <https://github.com/jdx/mise/releases/tag/v2026.11.15>
- mise, the `github` source:
  <https://mise.jdx.dev/dev-tools/backends/github.html>
- mise, the `aqua` source: <https://mise.jdx.dev/dev-tools/backends/aqua.html>
- mise, the lock file: <https://mise.jdx.dev/dev-tools/mise-lock.html>
- mise 2026.10.8 and its `SHASUMS256.txt`:
  <https://github.com/jdx/mise/releases/tag/v2026.10.8>
- The action at the pinned commit:
  <https://github.com/jdx/mise-action/blob/e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d/action.yml>
  and
  <https://github.com/jdx/mise-action/blob/e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d/src/index.ts>
- GitHub, contexts:
  <https://docs.github.com/en/actions/reference/workflows-and-actions/contexts>
- `minisign` 0.12: <https://github.com/jedisct1/minisign/releases/tag/0.12>
- The registry entry that `aqua` uses:
  <https://github.com/aquaproj/aqua-registry/blob/main/pkgs/jedisct1/minisign/registry.yaml>
