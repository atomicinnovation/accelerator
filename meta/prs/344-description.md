---
type: "pr-description"
id: "344"
title: "[draft-0j2f3y] Retry a macOS dev build once when a build script cannot execute"
date: "2026-12-26T15:37:01+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1073"
parent: "work-item:PP-1073"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/344"
pr_number: 344
tags: ["build-system", "ci", "flakes", "macos"]
revision: "c76c1d323fb7d0cf5e93e593aa47e998bd681a2c"
repository: "accelerator"
last_updated: "2026-12-26T19:05:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [draft-0j2f3y] Retry a macOS dev build once when a build script cannot execute

## Summary

A macOS `test-integration` job (run 51871102351) failed in
`build:server:dev`. Cargo ran the visualiser's freshly linked build
script, the kernel refused it as not an executable (`ENOEXEC`), and the
shell fallback printed "cannot execute binary file" and exited 126. The
research rules out every cause in this repository and attributes the
failure to the macOS runner. This PR makes `build:server:dev` and
`build:cli:dev` recognise exactly that signature, print evidence about
the build script to the step's log, and retry the cargo call once. Every
other failure, and every release build, fails as before.

## Changes

- **The signature** (`tasks/shared/unexecutable_build_script.py`):
  `UnexecutableBuildScript.reported_in(stderr)` matches only when all
  three parts are present: a custom build command failure, a
  `build/<package>-<hash>/build-script-build` path with
  `(exit status: 126)`, and the shell's doubled-path "cannot execute
  binary file" for that same path. A build script that exits 126 by
  itself, another status, a signal, a compile error, "Exec format error",
  or a binary other than a build script does not match.
- **The evidence** (`tasks/shared/build_script_evidence.py`):
  `examine_build_script(path)` covers the script and its hashed original
  `build_script_build-<hash>`. For each it records size, inode, link
  count, mode, timestamps (birth time where available), and the output
  of `xxd -l 64`, `file`, `otool -h` and `shasum -a 256`. It never
  raises: a missing or unlaunchable tool, a timeout, or a vanished file
  or directory becomes part of the evidence. Each launch resolves its tool
  on `PATH` and runs it by absolute path.
- **The retry** (`tasks/shared/build_script_retry.py`):
  `run_cargo_retrying_an_unexecutable_build_script` wraps `run_cargo`.
  On the signature it prints the evidence and a `Retrying:` line to the
  step's log, raises a warning annotation ("Retried a build whose build
  script could not execute"), and runs the same command once more. The
  second result is final. If the signature appears again, an error
  annotation ("A build script still could not execute after the retry")
  marks it, naming the build script the second attempt reported. A
  cache-guard verdict on either attempt still wins, an examination that
  raises cannot stop the retry, and an annotation that cannot be written
  is reported in one line on stderr. Both attempts run with
  `run_cargo`'s own defaults (only `warn` is set).
- **Wiring** (`tasks/build.py`): only `server_dev` and `cli_dev` use the
  retrying call. A call-graph test holds every other function under
  `tasks/` to plain `run_cargo`.
- **Docs**: `tasks/README.md` ("Debug builds for the test lanes",
  "Compiling cargo calls") and `tasks/CLAUDE.md`. The README notes that
  on glibc Linux the refusal surfaces as "Exec format error (os error
  8)", so there the build fails without a retry or evidence.
- **Tests**: unit tests on both operating systems for the matcher (with
  real cargo's stderr saved as a fixture), the evidence, the retry and
  the tasks. Deterministic macOS integration tests run real cargo over a
  probe crate whose build script is zero-filled.
- **Records**: the work item (narrowed, then trimmed by the user), the
  research, the job-log excerpts, the plan with its Decision Log, two
  plan reviews, the validation, and the PR review
  (`meta/reviews/prs/344-review-1.md`).

## Context

- Work item: `meta/work/PP-1073-stop-concurrent-dev-builds-racing-on-a-build-script-on-macos.md`
  (a draft when this PR merged, as the Linear sync timed out; promoted
  to PP-1073 on 2026-12-27)
- Plan: `meta/plans/2026-12-26-draft-0j2f3y-retry-a-dev-build-whose-build-script-cannot-execute.md`
- Research: `meta/research/codebase/2026-12-26-draft-0j2f3y-macos-build-script-exit-126.md`
- Evidence: `meta/measurements/2026-12-26-macos-build-script-exit-126-log-excerpts.md`
- Validation: `meta/validations/2026-12-26-draft-0j2f3y-retry-a-dev-build-whose-build-script-cannot-execute-validation.md`

The user trimmed the plan (D12): no page-cache flush (`sudo purge`), no
artefact uploads, and no change to the CI experiment harness. Evidence
is read from the step's log.

## Testing

- [x] Each new test was red first, then green: the matcher, evidence,
      retry and task unit tests, and the macOS integration tests. At
      baseline the retry tests raised after one cargo run.
- [x] `mise run test:integration:tasks --filter unexecutable` on macOS:
      6 passed (fidelity, rerun after restore, retry succeeds, fails
      after one retry, never retries a script that exits 126 itself or
      fails to compile)
- [x] `mise run build-system:check` exits 0
- [x] `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'`
- [x] The bare `mise run` exits 0 (681 s after the review fixes, no
      reruns)
- [x] Review fixes, each test-first: the error annotation names the
      second attempt's build script; a failed annotation write is
      logged; the examination is pinned before the retry; the
      default-examination test uses a build script under its own
      temporary directory; a cache-guard stop on the retry is pinned
- [ ] On this PR's macOS `test-integration` leg, the deterministic tests
      show as passed (not skipped) and no retry annotation appears
- [ ] After merge: at least 20 qualifying macOS jobs recorded with no
      unrecovered signature (non-blocking observation)

## Notes for Reviewers

- Implementation finding (D13): cargo 1.90 on macOS copies the hashed
  original `build_script_build-<hash>` over `build-script-build` (a new
  inode) before each run of a dirty build script. Zero-filling
  `build-script-build` is undone by that copy, so the tests zero-fill the
  original, and the evidence finds the original by name.
- Without a flush, the retry recovers only if the bytes read back valid
  on their own. Damage that persists fails after one retry, with the
  evidence in the log and the error annotation on the job.
- The dev builds now raise annotations, so any job that runs them must
  end with the step that prints the annotations file;
  `test_rust_cache_workflow.py` enforces this, and the three jobs already
  comply.
- The retry takes no cargo options of its own: both attempts call
  `run_cargo` with its defaults and `warn=True`. `pty` stays off because
  it would merge stderr into stdout and hide the signature. Tests inject
  a recording cache guard by replacing `run_cargo`'s default guard.
