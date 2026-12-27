---
type: "work-item"
id: "PP-1073"
external_id: "PP-1073"
aliases: ["draft-0j2f3y"]
title: "Stop macOS dev builds failing on an unexecutable visualiser build script"
date: "2026-12-26T13:02:09+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "in-progress"
kind: "bug"
priority: "high"
parent: "work-item:PP-1024"
relates_to: ["work-item:PP-1047", "work-item:PP-1043", "work-item:PP-1022", "work-item:PP-1015", "work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1049", "work-item:PP-1063", "work-item:PP-1029", "work-item:PP-1041", "work-item:PP-1016", "work-item:PP-1021"]
tags: ["build-system", "ci", "flakes", "macos"]
last_updated: "2026-12-26T15:33:09+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1073: Stop macOS dev builds failing on an unexecutable visualiser build script

**Kind**: Bug
**Status**: In Progress
**Priority**: High
**Author**: Toby Clemson

## Summary

On macOS, `build:server:dev` sometimes fails inside `mise run
test:integration` because cargo executes the visualiser's build script and
the operating system refuses it as "cannot execute binary file". Other dev
builds run in the same job at the same time, so a race on files under
`cli/target/debug/` is the leading suspect, but the cause is not yet
known. A failed repetition stops a CI experiment from reaching a verdict,
so this flake blocks the macOS experiments and causes pull-request
re-runs.

## Context

**Terms.** The *CI experiment harness* (PP-1015) runs one CI job under
test many times on a branch: *repetitions* of a *baseline* arm (unchanged)
and a *candidate* arm (the change under test). *E1* is the release-guard
timing experiment (PP-1043). *release-guard* is the
`test:integration:release-guard` lane, which builds release binaries in its
own target directory. The *Rust cache* is the CI's copy of `cli/target/`,
saved to and restored from the GitHub Actions cache before the job's
builds start. It is not cargo's own incremental cache, which is off
(`CARGO_INCREMENTAL=0`). The *cargo cache guard* is the step that
`tasks/shared/cargo.py` runs after each cargo build to check that a Rust
cache hit did not recompile. Two different gates appear below. The
*harness gate* is the CI experiment harness's check, run before the jobs
under test, that refuses or pauses an experiment, for example for macOS
capacity or budget. The *tooling gate* is the
PP-1014 rule that a change which affects CI timing waits for the timing
tool (PP-1020), the baseline inventory (PP-1027), the harness (PP-1015),
coverage checking (PP-1049) and speed classes (PP-1063); PP-1024 is
blocked by these. The *parent's owner* is the person who owns PP-1024 and
PP-1014. As coordinator, they exempted PP-1047 from the tooling gate.

**The observed failure.** Run 51871102351 (CI experiment
`e1-release-guard-macos-4`, candidate repetition 1, `macos-latest`
runner image `macos-26-arm64` version 20261215.0569.1, Rust 1.90.0, job
running `mise run test:integration`, Rust cache hit) failed in
`build:server:dev`. No deterministic reproduction exists yet:

```
error: failed to run custom build command for `accelerator-visualiser v1.24.0-pre.141 (…/cli/visualiser/server)`
Caused by:
  process didn't exit successfully: `…/cli/target/debug/build/accelerator-visualiser-810b309f653ba0ba/build-script-build` (exit status: 126)
  --- stderr
  …/build-script-build: …/build-script-build: cannot execute binary file
```

The timeline from the job log (all times are 2026-12-26 UTC):

- 00:32:31: `build:server:dev` and `build:cli:dev` start. At 00:32:36,
  `build:cli:fixture-size`, `test:integration:tasks` and
  `test:integration:dev` start, and at 00:32:47, `test:integration:deny`.
  Release-guard builds throughout, in `cli/target/release-guard/`.
- 00:32:47: `build:server:dev` prints "Blocking waiting for file lock on
  build directory", because `build:cli:dev` holds cargo's lock on
  `cli/target/debug/`.
- 00:34:26: `build:cli:fixture-size` finishes its `release` build in
  `cli/target/release/`.
- 00:35:11.66: `build:cli:dev` finishes its cargo build and releases the
  lock. Its task runs the cargo cache guard (logged at 00:35:12.08) and
  exits at 00:35:13.77.
- 00:35:11.99: `build:server:dev` takes the lock and compiles the
  workspace crates its `dev-frontend` feature set needs.
- 00:35:13.80: `test:integration:skill-invocation`, `:conformance`,
  `:evals` and `:entrypoint` start. None of them has reached test
  collection by the time of the failure.
- 00:35:15.05: `build:server:dev` prints "Compiling accelerator-visualiser".
  At 00:35:15.41 its build script fails with exit status 126.

When the kernel refuses to execute a file (`ENOEXEC`), macOS's `execvp`
and `posix_spawnp` fall back to `/bin/sh`. The shell then prints
"`<path>: <path>: cannot execute binary file`" and exits with status
126, which is the failure seen here. So at the moment cargo executed it,
the build script's bytes were not a complete, valid Mach-O executable. A
permissions problem would print "Permission denied" instead. Cargo held its
build-directory lock, so one of three things happened: something outside
that cargo process wrote the file without the lock covering it, the file
was already invalid before cargo ran it, or the file was invalid only
briefly after being linked.

**The candidate change cannot have caused it.** The E1 candidate changed
only release-guard, which builds in its own target directory and never
touches `cli/target/debug/`, so the failure does not depend on that change.

**How often.** Of the 12 most recent failed runs inspected (9 macOS CI
experiment repetitions from 2026-12-24 to 2026-12-26 and 3 `main` runs),
6 had failure logs. One of those, run 51871102351, shows this failure.
The others failed on other causes, and the remaining 6 were cancelled or
stopped at the harness gate. This is one observed occurrence. As a rough
indication only, the CI experiment workflow ran 36 macOS repetitions
between 2026-12-22 and 2026-12-26, so this is about one in a few dozen
macOS integration jobs. The sets behind the two numbers do not match
exactly, and not every failed run's log was read. No local occurrence is
recorded.

**The earlier, similar race.** PP-1047 fixed lanes that *read* a dev
binary from cargo's output path while a concurrent `cargo build` uplifted
it (unlinked and hard-linked it again, the "uplift gap"). Its fix makes
those readers claim a private copy. That fix covers only Python readers of
the binaries in `DEV_BUILD_NAMES`, the dev binaries the test lanes run. It
does not cover a build script, which cargo itself executes from
`cli/target/debug/build/<package>-<hash>/`. Nor does it cover
`accelerator-visualiser`, which `build:server:dev` builds with its own
feature set. This failure belongs to the same family (builds sharing
`cli/target/debug/`), but if it is a race, the mechanism differs. It is a
gap PP-1047 never set out to close, not a regression of its fix.

**Impact.** When a repetition fails, the CI experiment harness refuses to
top the arm up with fresh repetitions, so the experiment ends with no
verdict. This flake left `e1-release-guard-macos-4` without a result. It
blocks E1's macOS re-run (PP-1043) and PP-1022's macOS experiment, and it
causes pull-request re-runs on macOS.

## Requirements

**Decision point outcome (2026-12-26).** The research
(`meta/research/codebase/2026-12-26-draft-0j2f3y-macos-build-script-exit-126.md`)
rules out a corrupt cache entry, a second cargo on the build directory and
any writer in this repository, and the failure fits a macOS runner defect
(an exec of a freshly linked file failing with `ENOEXEC`, as with a
zero-filled first page, matching upstream reports). On the coordinator's
guidance, the item takes the narrow form for a runner defect: evidence
capture on the signature, a single retry gated on exactly the signature,
and a deterministic test. On 2026-12-26 the user trimmed that form further:
the evidence is printed to the step's log, not written to a report or
uploaded as an artefact; there is no page-cache flush between attempts; and
the CI experiment harness is not changed. The Acceptance Criteria below are the closing
criteria. Where the paragraphs on stages, the forced reproduction and the
stress loop that follow disagree with them, the criteria win; those
paragraphs record the investigation as it was framed. The fix leaves the
job's duration unchanged on every run without the signature, so no tooling
gate applies.

**Two stages, one decision point.** Stage 1 investigates and is
time-boxed to two working days. It records the baseline, confirms the root
cause, and builds the forced reproduction and runs it on the baseline. If
Stage 1 ends without a confirmed root cause, the item is set to `blocked`
and goes back to the parent's owner, who decides whether to extend the
time-box, re-scope or abandon it. Technical Notes then holds the
hypothesis verdicts so far and the experiments still untried. Stage 2
starts only once the root cause is confirmed. It covers the fix, the
forced reproduction after the fix, the deterministic test and the
post-fix macOS runs. At the decision point, the implementer records in
Technical Notes the fix's shape and its expected effect on the job's
duration, and the parent's owner rules on tooling-gate status and any
exemption, which is recorded there too. If Stage 2 is gated or
larger than one bug fix, the parent's owner may instead close this item
on the investigation (the root-cause criterion and the baseline forced
reproduction) and file the fix as a new bug linked to it.

**Goal.** `build:server:dev` no longer executes the visualiser's build
script while the confirmed mechanism has left it invalid, in CI or in a
local `mise run`. "Whatever the cause" means only that the goal holds
whichever hypothesis is confirmed. It does not ask for protection against
causes that were ruled out. Other build scripts are in scope only where the same fix
protects them with no extra work. If the root cause shows a wider
mechanism, for example one that also reaches dev binaries or Linux, that
wider part is filed as a follow-up item rather than absorbed here. The
same rule applies to operating systems. macOS is in scope. Linux is in
scope only if the root cause shows the mechanism occurs there and the same
fix and the same test cover it with no extra work; otherwise Linux goes to
the follow-up. The dev-binary readers that PP-1047 fixed are out of
scope.

**Expected behaviour.** Under the conditions the forced reproduction and
the deterministic test exercise for the confirmed mechanism,
`build:server:dev` compiles and runs the visualiser's build script and
exits 0.

**The failure signature.** `build:server:dev` exits non-zero, and its
log has the line `…/build/accelerator-visualiser-<hash>/build-script-build`
`(exit status: 126)` and the text "cannot execute binary file". The 126
is the build script's exit status as cargo reports it, not the task's.
Every check below that looks for "the failure" looks for this signature.

**Evidence (already preserved).** Excerpts of run 51871102351's failed
job log (the cache restore, the tasks' starts and ends, the lock waits and
the build script failure) are kept in
`meta/measurements/2026-12-26-macos-build-script-exit-126-log-excerpts.md`,
in the spirit of PP-1029's archiving of the reference runs' logs. GitHub
keeps the full log for only 90 days, until around 2027-03-26. The Rust cache entry it restored is recorded under Technical
Notes. The cache store can still evict the entry itself.

**Capture the next occurrence.** (Superseded by the trimmed form: the
evidence is printed to the step's log; see the Acceptance Criteria.) Early in Stage 1, instrument the macOS
CI integration job (and the local forced-reproduction runs) so that,
whenever a build script exits 126, the job records evidence and uploads it
as an artefact. The evidence is the file's size, hash, `file` and `otool
-h` output, first bytes, mtime, ctime and inode, cargo's verbose output for
the visualiser, and a snapshot of running processes and open files under
`cli/target/`. A recurrence with this capture is a "later real
occurrence" for the root-cause criterion. The log of run
51871102351 is non-verbose and probably cannot tell hypotheses 1, 3 and 4
apart, so the next occurrence may be the only source of discriminating
evidence. If none occurs within the time-box, the decision point accounts
for that.

**Baseline.** "Before the fix" means a recorded commit. Its SHA is
recorded at the start of Stage 1, and re-recorded at the start of Stage 2
if `main` has moved. In that case, the baseline runs of the forced
reproduction are repeated on the new baseline. Every before-and-after
comparison uses the latest recorded baseline.

**Forced reproduction (end to end, macOS).** This is a command sequence
run on macOS through `build:server:dev`. Stage 1 builds it through the
tasks the root cause implicates. At the start of Stage 2 it may be
adjusted so that it also runs through the tasks the fix changes, so the
same sequence exercises the fixed code path. It drives the identified
mechanism deliberately, so that on the baseline it produces the failure
signature every time. Its form depends on the root cause. For a race it is
the racing operations forced into the bad order. For a corrupt cache entry
it is a restore of a truncated build script. For a toolchain or runner
defect it is the smallest sequence that triggers that defect. If the
confirmed mechanism cannot be driven to fail every time from user space
(a timing window in the kernel or filesystem, for example), the forced
reproduction instead injects an invalid build script. The injection is
performed by, or gated on, the operation the root cause identifies (for
example, the outside writer's step), so a fix that stops that operation
also stops the injection. The injection models how long the invalid
state lasts, as the root cause shows (once, or every time the build script
is produced), and Technical Notes records that choice and its reason. On
the baseline it produces the same signature. It runs cargo verbosely (`-v`), and its recorded command
sequence includes a reset step that every run starts from (for example,
`touch cli/visualiser/server/build.rs`, or restoring a cache snapshot). If
the sequence is adjusted at the start of Stage 2, the adjusted sequence is
run on the latest baseline and must produce the failure signature on at
least 10 runs before its after-fix runs count. Technical Notes records
which version of the sequence each set of runs used. *Passes* means
`build:server:dev` exits 0 within 10 minutes and its log has a `Running`
line for `…/build/accelerator-visualiser-<hash>/build-script-build`.

If, after the fix, any form of the forced reproduction has nothing left
to act on, the after-fix proof rests on the deterministic test alone. This
happens when the fix removes the file, the step or the triggering
operation the reproduction forced, or makes the forced order unreachable
(for example, by serialising the builds). A harness that waits for an
unreachable order records "bad order unreachable" within a set time,
rather than hanging until the 10-minute limit. Technical Notes then names what the fix
removed, gives `cargo build -v` output after the fix showing that the
visualiser's build script still runs and that the removed operation no
longer happens, and records the parent owner's approval at the decision
point.

**Deterministic test (in the suite).** This is a separate artefact from
the forced reproduction: an automated test in `mise run test` that pins
the fix so a later change that reopens the failure turns it red. It orders
any operations it races by explicit synchronisation (files, pipes,
barriers, or a stand-in for cargo), never by a sleep or a wall-clock wait.

**Stress loop (optional, diagnostic).** In Stage 1, a loop on a macOS
machine may rerun the job's concurrent builds to estimate the rate or to
tell hypotheses apart. It runs `build:server:dev`, `build:cli:dev` and
`build:cli:fixture-size`, started together by one `mise run`, plus any
lane or step the root cause implicates. Its setup before each iteration
follows the suspected cause: `touch cli/visualiser/server/build.rs` (which
makes cargo recompile and rerun the script) for a race or a toolchain
cause, or restoring a fixed cache snapshot for a cache cause. If it is run,
the setup, iteration count and failures go in Technical Notes. It is not a
closing criterion.

**Out of scope.** Other flakes on PP-1024's list (design-automation ARIA,
Vitest RPC and the rest), the readers of dev binaries that PP-1047 already
fixed, and release-guard's own design (PP-1022).

## Acceptance Criteria

These criteria replace the two-stage criteria after the decision point
(see "Decision point outcome" under Requirements). The forced reproduction
on a runner is replaced by the deterministic test and the post-merge
observation.

- [x] Technical Notes records the root cause as attributed to the macOS
      runner: a freshly linked build script read back at exec time as
      something other than a Mach-O image, so the kernel returned `ENOEXEC`
      and the shell fallback printed "cannot execute binary file" and
      exited 126. It marks hypotheses 1, 2 and 3 ruled out, each with the
      evidence from the research, marks hypothesis 4 attributed (not
      confirmed by a captured occurrence), cites the upstream reports, and
      states that Linux is out of scope, with the reason.
- [x] Whenever `build:server:dev` or `build:cli:dev` fails with the
      failure signature for any build script (the build script's
      `(exit status: 126)` and the shell's "cannot execute binary file"
      message naming the same file), the task prints evidence for that
      file and its linked original to the step's log: size, inode, link
      count, mode, mtime, ctime and birth time where available, and the
      output of `xxd -l 64`, `file`, `otool -h` and `shasum -a 256`.
      Nothing is uploaded and nothing flushes the page cache. A job
      without the signature prints nothing new. Capturing evidence never
      fails the build or changes whether the retry happens.
- [x] On the failure signature, and only on it, the task runs the same
      cargo command exactly once more, after printing the evidence, and
      prints a line to the step's log and raises a warning annotation
      saying it retried, naming the build script. Any other failure,
      including a build script that exits 126 by itself, fails without a
      retry. A second failure of any kind fails the task. Release builds
      and every other cargo call never retry.
- [ ] A deterministic test in `mise run test` injects a zero-filled build
      script into a real cargo build on macOS, with no sleep or wall-clock
      wait, and shows that: real cargo reports it with exactly the failure
      signature; the retry runs and the build script runs and succeeds
      when the bytes read back valid on the retry; the task fails after
      exactly one retry when they do not; and a build script that exits
      126 itself, or fails to compile, is never retried. Unit tests pin
      the signature against every near miss on both operating systems. On
      the baseline, the retry-success test fails on its behavioural
      assertion (one cargo run, then failure), and Technical Notes records
      that output. The tests run, and are not skipped, in the macOS
      `test:integration:tasks` lane; Technical Notes records the CI run ID
      showing them passed.
      *(Open: everything else is met and the tests pass in the local
      macOS lane; the pull request's macOS CI run ID is still to be
      recorded.)*
- [ ] After the fix merges, at least 20 qualifying macOS jobs that run
      `mise run test:integration` on a commit containing the fix are
      recorded by run ID, and none fails with the failure signature. A job
      qualifies if it restored the Rust cache with a full match, its
      `build:server:dev` logged "Compiling accelerator-visualiser", and it
      completed `build:server:dev`, `build:cli:dev` and
      `build:cli:fixture-size`. A job that logged the signature and
      recovered on the retry qualifies, and its run ID is recorded with
      what the evidence in its log showed. Evidence is read from the job
      logs. If fewer than 20 have accumulated 14 days after the merge,
      Technical Notes records the count reached and the parent's owner
      decides whether it is enough. At the rough rate in Context, this is
      a smoke check, not proof, and it does not block merging.
      *(Open: accumulates after merge; evidence is read from the job
      logs.)*
- [x] `mise run` exits 0.

## Open Questions

- None. The fix's shape and its gate status were settled at the decision
  point (see Requirements).

## Dependencies

- Blocked by: none for the investigation. The fix is conditionally
  blocked. If it changes the integration job's duration (for example, by
  serialising builds), it goes through the CI experiment harness (PP-1015)
  and the experiment ledger, and waits for the tooling-gate items (PP-1020,
  PP-1027, PP-1015, PP-1049, PP-1063), unless the parent's owner exempts
  it as a test-reliability fix, as was done for PP-1047. A fix that leaves
  the job's duration unchanged needs no gate. The deterministic test goes
  into an existing lane. If adding it measurably lengthens that lane, the
  same rule applies to it.
- Place in the graph: as a child of PP-1024, this item is part of
  PP-1024's closure. PP-1024 blocks PP-1021 (shard the integration job),
  which blocks PP-1016 (build once and fan out), so this item precedes both
  of them. Neither can remove the failure before this item lands.
- Blocks in practice, recorded as related links rather than blocks links:
  E1's macOS re-run (PP-1043) and PP-1022's macOS experiment. Either can
  end with no verdict while one macOS repetition in a few dozen fails on
  this.
- PP-1041 (parallelise the serial suites) adds concurrent builds and could
  make this failure more frequent. Its blockers do not include PP-1024, so
  the preferred order (this item first) is advisory, and the parent's owner
  enforces it.
- Capacity: post-fix macOS jobs come mainly from ordinary pull-request and
  `main` runs, so the check needs harness capacity only if the shortfall
  has to be made up. A make-up experiment is subject to the harness gate,
  competes with PP-1043 and PP-1022, and depends on the organisation's
  GitHub Actions budget. Other macOS flakes on PP-1024's list can stop
  jobs before the three builds finish, which slows the count.
- Local machine: the forced reproduction (and the optional stress loop)
  need a macOS machine on Apple Silicon with the Rust pin from
  `mise.toml`. The CI ran arm64 and Rust 1.90.0. Without one, they would
  draw on CI macOS capacity.
- Evidence: excerpts of the failed job's log are already kept (see
  Requirements), as are excerpts of comparison runs 51867993066 and
  51947104194. The Rust
  cache entry can still be evicted at any time.
- Decision point: Stage 2 waits on the parent owner's decisions at the end
  of Stage 1: tooling-gate status, keeping or splitting the fix, and any
  approval for the after-fix proof to rest on the deterministic test alone.
- Conditional external dependency: if the root cause is a cargo, rustc
  or macOS runner defect, a proper fix may depend on an upstream release,
  a Rust pin bump in `mise.toml`, or GitHub's macOS runner image. In that
  case the in-scope deliverable is a workaround in this repository.
- When this item leaves draft: PP-1024's flake list gains this flake, and
  PP-1043, PP-1022 and PP-1041 gain a reference to it, so the coupling can
  be seen from their side too.

## Assumptions

- The failure is tied to the job's concurrent builds. That is the leading
  suspicion, not a premise of the goal. If the root cause is a corrupt
  Rust cache entry or a toolchain defect, the goal and the acceptance
  criteria still apply, through their per-outcome forms.
- macOS is where it has been seen. Whether Linux can hit it is part of the
  root cause, and is not assumed either way.

## Technical Notes

Hypotheses to rule in or out:

1. **A writer outside cargo's lock.** Some process other than the running
   cargo writes, copies, restores or deletes files under
   `cli/target/debug/build/` while `build:server:dev` holds the lock. Any
   task step that follows a cargo build, any test lane, or anything else
   that copies into the target directory could do this. The job log shows
   no lane doing so near 00:35:15, but the log shows only what the tasks
   print.
2. **A corrupt cache entry.** The Rust cache restored a truncated or
   otherwise invalid `build-script-build` (or its `build_script_build-<hash>`
   original), which cargo then judged fresh and ran. Check whether other
   jobs that restored the same cache key (`c261ba7c…`) ran the same build
   script successfully. Also check whether cargo printed "Compiling"
   because it rebuilt the script or only because it reran it. The `cargo
   build -v` output in a reproduction shows which. Preliminary evidence
   against it: two other macOS repetitions on 2026-12-26 with the same
   cache key prefix, runs 51867993066 (00:02) and 51947104194 (12:22),
   completed `build:server:dev` without error, and the main-branch entry
   was last accessed at 12:24. Both logs show a full-match restore of the
   same cache entry (`…-e4753c4d-6f165db2`). Excerpts of both logs are in
   the same evidence file as the failed run's.
3. **Two cargo processes on the same build directory without the same
   lock.** For example, a cargo using a different `--target-dir`,
   `CARGO_TARGET_DIR` or build-dir setting that still puts build
   scripts in `cli/target/debug/build/`, or a cargo subcommand that does
   not take the build-directory lock.
4. **A macOS-specific exec of a freshly linked file.** The linker, or
   cargo's hard-link or copy step, leaves the file briefly invalid on
   APFS (or under the runner's security scanning) when it is executed
   straight after linking, whatever other processes are doing. Search
   upstream cargo and rustc issues for this signature.

How the hypotheses map onto the per-outcome proofs in the Acceptance
Criteria: hypotheses 1 and 3 are races; hypothesis 2 is a corrupt cache
entry; hypothesis 4 is a toolchain or runner defect if the file is
invalid with no other process involved, and a race if the root cause
shows a second operation (for example, the linker finishing) racing the
exec.

Code to start from: `tasks/build.py` (`server_dev`, `cli_dev`,
`cli_fixture_size_check`), `tasks/shared/cargo.py` (`run_cargo` and the
cache guard it calls), `tasks/shared/dev_builds.py`,
`cli/visualiser/server/build.rs`, and the `test:integration` dependency
list in `mise.toml`. PP-1047's claim helpers (in `tasks/shared/` and
`tests/support/artefacts.py`) are the remedy that already exists for
readers of dev binaries. They do not cover cargo's own execution of a
build script.

Records the acceptance criteria ask for, filled in during the work:

- Evidence: the log excerpts are in
  `meta/measurements/2026-12-26-macos-build-script-exit-126-log-excerpts.md`.
  The Rust cache entry restored (full match) was
  `v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-e4753c4d-6f165db2`,
  on `refs/heads/main`. It was created at 2026-12-24T18:10:36Z, holds
  1,056,627,035 bytes, and was last accessed at 2026-12-26T12:24:04Z when
  checked.
- Baseline: `728947bf2364` (`main`, PR #343), the commit the fix is built
  on.
- Root cause: attributed to the macOS runner (hypothesis 4), not confirmed
  by a captured occurrence. The freshly linked build script read back at
  exec time as something other than a Mach-O image, so the kernel returned
  `ENOEXEC`; Apple's `posix_spawnp`, which Rust's `Command` uses, fell back
  to `/bin/sh`, which printed "cannot execute binary file" with the path
  twice and exited 126. An invalid code signature would have given
  SIGKILL, a wrong architecture "Bad CPU type", and a permissions problem
  "Permission denied". Upstream reports of the same failure on virtualised
  macOS: calimero-network/core#5473 (hosted `macos-15` runner, put down to
  a bad runner) and vitalyiegorov/tart-runner-fleet#363 (zero-filled pages
  in Tart guests under host memory pressure). Research:
  `meta/research/codebase/2026-12-26-draft-0j2f3y-macos-build-script-exit-126.md`.
- Hypothesis 1 (a writer outside cargo's lock): ruled out for this
  repository. No task, test, script, hook or workflow step writes, copies,
  deletes, chmods, codesigns or strips anything under
  `cli/target/debug/build/`; rust-cache's restore had finished three
  minutes earlier. A macOS system process is not excluded by the code, but
  none is known to write executables.
- Hypothesis 2 (a corrupt cache entry): ruled out by configuration.
  rust-cache runs with `cache-workspace-crates: false` and deletes every
  workspace member's `build/` entries before saving, so the restored entry
  cannot have held the visualiser's build script; cargo linked it in the
  job and ran it about 0.36 s later. Two other runs restoring the same
  entry built it without error.
- Hypothesis 3 (a second cargo on the build directory without the lock):
  ruled out. No `.cargo/config`, `build-dir`, `CARGO_BUILD_TARGET_DIR` or
  `RUSTC_WRAPPER` exists; only release-guard and coverage set
  `CARGO_TARGET_DIR`, to other directories; `build:server:dev` was the only
  cargo building in `cli/target/debug` from 00:35:11.66 to 00:35:15.41.
- Linux: out of scope. The defect is attributed to the virtualised macOS
  runner, no Linux occurrence is known, and the upstream reports are all
  virtualised macOS. The matcher does not gate on the operating system,
  so the retry covers a Linux occurrence only if it prints the same
  signature; any Linux occurrence is a reason to revisit (plan D9).
- Injection finding: cargo 1.90 on macOS copies the hashed original
  `build_script_build-<hash>` over `build-script-build` (a new inode, link
  count 1) before each run of a dirty build script. Zero-filling
  `build-script-build` itself is undone by that copy; zero-filling the
  original reproduces the exact signature. The evidence therefore covers
  the script and its original by name. In the failed run, only the copy
  cargo had just made could have been invalid.
- Fix shape and tooling-gate status: a single retry of `build:server:dev`
  and `build:cli:dev` on exactly the failure signature, after printing the
  evidence to the step's log; no page-cache flush, no artefact upload; no
  tooling gate. Plan:
  `meta/plans/2026-12-26-draft-0j2f3y-retry-a-dev-build-whose-build-script-cannot-execute.md`.
- Deterministic tests: in `tests/integration/tasks/test_unexecutable_build_script.py`,
  run by the `test:integration:tasks` lane (macOS only, skipped elsewhere):
  `test_real_cargo_reports_an_injected_build_script_as_unexecutable`,
  `test_real_cargo_reruns_a_restored_build_script_with_nothing_changed`,
  `test_a_build_script_that_reads_back_valid_on_the_retry_runs`,
  `test_a_build_script_still_invalid_on_the_retry_fails_after_one_retry`
  and `test_a_build_script_failing_for_itself_is_never_retried` (exits 126
  itself; fails to compile). Unit tests on both operating systems:
  `tests/unit/tasks/shared/test_unexecutable_build_script.py`,
  `test_build_script_evidence.py`, `test_build_script_retry.py` and
  `TestRetryingAnUnexecutableBuildScript` in `tests/unit/tasks/test_build.py`.
  Baseline output (against a retrying call that only called `run_cargo`),
  `test_a_build_script_that_reads_back_valid_on_the_retry_runs` raised
  after one cargo run:

  ```
  >           raise UnexpectedExit(result)
  E           invoke.exceptions.UnexpectedExit: Encountered a bad command exit code!
  E           Command: 'cargo build --manifest-path …/probe/Cargo.toml --message-format=json-render-diagnostics'
  E           Exit code: 101
  ```

  and `test_a_build_script_still_invalid_on_the_retry_fails_after_one_retry`
  failed `assert 1 == 2` (one cargo run). The macOS CI run showing them
  passed: recorded below once the pull request's run completes.
- Stress loop (if run): setup, iterations and failures.
- Post-fix runs: the qualifying run IDs, accumulating after merge.
  Occurrences are found by the annotation titles "Retried a build whose
  build script could not execute" and "A build script still could not
  execute after the retry", and the "Retrying:" line; the evidence is in
  the same step's log.
- Revisit conditions (plan D9): none met so far.

## Drafting Notes

- The evidence (the job log and the cache entry's details) was preserved
  while drafting, rather than left for whoever picks the item up, because
  it decays from today.
- The coordinator's request framed the failure as a race between
  concurrent builds in one job. The title and goal were reworded so they
  no longer assert that, because the log shows `build:server:dev` held
  cargo's build-directory lock when it failed. A corrupt cache entry and a
  toolchain defect stay as explicit hypotheses, each with its own proof
  criterion.
- Exit status 126 with the doubled-path "cannot execute binary file"
  message was read as the shell's `ENOEXEC` fallback: the file was not a
  valid executable when it was executed. It is not a permissions problem.
- Occurrences were counted from the 12 most recent failed runs inspected,
  6 of which had failure logs, rather than from every run, to keep to a
  small number of read-only GitHub requests. The real count may be
  higher.
- The post-fix macOS check was set at 20 qualifying repetitions. That is a
  meaningful smoke check at the observed rate without the macOS minutes a
  statistically decisive count would need, so the forced reproduction and
  the deterministic test carry the proof.
- Investigation and fix were kept in one bug item, with a time-boxed
  Stage 1 and a decision point, rather than split into a spike and a
  bug. The request was for one bug item whose acceptance criteria include
  the reproduction, and the stage boundary gives the same stopping point
  a spike would.
- The 20 post-fix macOS jobs were kept as a closing criterion, even
  though they do not prove the fix, because the request asked for evidence
  across repeated macOS runs. They are drawn from ordinary pull-request and
  `main` runs, so they do not depend on dedicated harness capacity. The
  stress loop was made optional and diagnostic, because it adds no proof
  once the forced reproduction and the deterministic test exist.
- PP-1043 and PP-1022 were kept as related links rather than blocked-by
  links, as the coordinator's request asked. Dependencies describes the
  blocking effect.
- The parent, PP-1024, was set as requested, although this flake is not
  one of the flakes PP-1024's Requirements name. It was found after that
  list was written.

## References

- Failed run: https://github.com/atomicinnovation/accelerator/actions/runs/51871102351
- Parent: `meta/work/PP-1024-fix-recurring-flakes-and-schedule-time-driven-checks.md`
- Related:
  `meta/work/PP-1047-lanes-that-run-dev-binaries-from-cargo-s-output-path-fail.md`,
  `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  `meta/work/PP-1022-redesign-or-remove-release-guard.md`,
  `meta/work/PP-1015-build-the-ci-experiment-harness-and-ledger.md`,
  `meta/work/PP-1029-preserve-the-reference-runs-logs.md`,
  `meta/work/PP-1041-parallelise-the-serial-suites.md`,
  `meta/work/PP-1016-build-once-and-fan-out-or-share-compiles.md`,
  `meta/work/PP-1021-shard-the-integration-job.md`
