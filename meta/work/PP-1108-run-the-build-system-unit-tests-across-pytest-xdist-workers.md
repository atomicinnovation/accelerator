---
type: "work-item"
id: "PP-1108"
external_id: "PP-1108"
aliases: ["draft-zzmct4"]
title: "Run the build-system unit tests across pytest-xdist workers"
date: "2026-12-29T17:28:33+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "abandoned"
kind: "task"
priority: "medium"
parent: "work-item:PP-1041"
blocked_by: ["work-item:PP-1083"]
relates_to: ["work-item:PP-1022", "work-item:PP-1014", "work-item:PP-1049", "work-item:PP-1063", "work-item:PP-1045", "work-item:PP-956", "work-item:PP-1024"]
tags: ["build-system", "ci", "performance", "test-parallelism"]
last_updated: "2027-01-01T03:11:32+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1108: Run the build-system unit tests across pytest-xdist workers

**Kind**: Task
**Status**: Abandoned
**Priority**: Medium
**Author**: Toby Clemson

## Summary

`test:unit:tasks` runs its tests in one serial pytest process (13,080
collected at main `c5a37b17`, this item's drafting base; PP-1022's analysis counted 13,077 passed), and
it is the critical path of the `test-unit` job on both OSes: a median of about
790 s on fast-class ubuntu and about 1,470 s on macOS. Run it across
pytest-xdist workers, so that the `test-unit` job on ubuntu and on macOS
finishes sooner, with every test still run under the same pytest node ID, in
the same lane, with the same filter and reporting contracts.

**Outcome (2027-01-01): abandoned. Two workers show no proved gain, so the
lane stays serial on both systems.** The gain that this item looked for came
from PP-1141 (#413). See "Outcome" below.

## Context

PP-1022's post-merge regression analysis found that `test:unit:tasks` sets
the `test-unit` job's wall on both OSes: on macOS the job's median rose 232 s
while this lane's rose 228 s. The job's other six lanes (`test:unit:cli`
about 665 s on macOS, `test:unit:frontend`, `test:unit:design-automation`,
`test:unit:frontend-licenses`, `test:unit:vcs`, `test:unit:visualiser`) and
`build:frontend` all finish well before it.
The analysis named running the lane with xdist as the largest structural
option, estimated at 30–45% off the job, with fixture isolation and the
flock-based ledgers to be checked first.

`pytest-xdist>=3` is already a dev dependency (PP-956), and
`test:integration:dev` already runs `pytest ... -n auto -v`. PP-1045 made the
CI timing tool's pytest reader read xdist's `[gwN] [ NN%] PASSED <test>`
lines as well as serial ones, so a test's identity in the records does not
depend on how the lane is run.

This item is the `test:unit:tasks` slice of PP-1041 ("Parallelise the
serial suites", a draft skeleton under PP-1014 whose blockers are now done
or, for PP-1022, merged). It is a CI change in PP-1049's sense (a commit
whose first-parent diff touches `.github/`, `tasks/` or the root
`mise.toml`; see "Coverage against the baseline inventory" in
`tasks/README.md`): its diff touches `tasks/`. It goes through PP-1014's improvement loop: a hypothesis and
falsifier recorded in the experiment ledger before the experiment, a
`ci-experiment` comparison judged per runner speed class under PP-1063's
decision rule, and a post-merge comparison of the next 8 qualifying runs.

## Requirements

1. `test:unit:tasks` runs `tests/unit/tasks` across one fixed number of
   pytest-xdist workers, the same on CI and locally, with xdist's default
   `--dist load` and with `-v` kept, so every test is still named in the
   log. A per-OS count, or another distribution mode, is used only if the
   user decides so.
2. The worker count is two (`-n 2`), by the user's decision of 31 December.
   It is measured on both CI runners (the 4-CPU ubuntu runner and the 3-CPU
   macOS runner, each shared with the job's other lanes under mise's job
   concurrency), as one `ci-experiment` slug per OS against the same base,
   with the `test-unit` job time as the figure under test. An OS on which
   two workers save no time, or lose some, is passed back with its figures.
   Three workers are not tried under this item. Each slug's figures are
   recorded in its Iteration entry.
3. Every test that runs serially today runs under xdist and passes, with the
   same pytest node ID, in the same lane, on both OSes. A test that relied
   on running alone, in file order or after another test (shared files,
   fixed ports, process-wide environment variables, working directory,
   module-level state, shared flock-guarded ledgers) is fixed by isolating
   what it shares, without changing what it asserts. Remedies that change
   what a test checks or how it is scheduled are not made under this item:
   skipping, deselecting, marking flaky, retrying, a rerun marker, moving a
   test to another lane, pinning tests to one worker (`xdist_group`,
   `--dist loadgroup` or `--dist loadfile`), widening or removing a
   wall-clock bound that asserts speed or behaviour, or replacing real time
   with an injected clock. A test that can only pass by one of those blocks
   the item until the user decides. A limit that only guards against a hang
   may be raised, as the plan's list sets out.
4. `--filter` keeps its contract: a `-k` expression selects the same tests,
   and a filter that selects nothing still fails the lane with the same
   message.
5. Everything in this repository that reads the lane's output still reads
   it: the CI timing tool's per-test names, outcomes and lane counts, the
   `N passed` summary line, the baseline inventory's sightings,
   `measure:check-coverage` and `measure:compare-ci`'s test-count guard.
6. The change follows PP-1014's improvement loop and leaves the ledger
   complete: an Iteration entry per experiment slug with its hypothesis,
   predicted saving and falsifier before the slug is pushed; the slug's runs
   and decision; and, after merge, the post-merge comparison. If the user
   rules the change a gate change, a Gate change entry is recorded too.
7. `tasks/README.md` states that `test:unit:tasks` runs under xdist, so a
   test added to `tests/unit/tasks` must hold in any order and beside other
   workers.

## Acceptance Criteria

"Passed back" throughout means raised to the user for decision.

*(Most of these are not met, and are left unticked deliberately. The item is
abandoned: no experiment was pushed, and the lane keeps one worker. The three
ticked ones hold for what #414 merges.)*

- [ ] Given the lane's command, when `mise run test:unit:tasks` runs, then
      pytest runs `tests/unit/tasks -v` across 2 xdist workers under
      `--dist load` (or as the user's recorded decision under Requirement 1
      sets them), and `tests/unit/tasks/test_pytest_lanes.py` pins that command.
- [ ] Given the `-n 2` slug's comparison on each OS, when it is judged, then
      its verdict and its `test-unit` job medians per speed class are
      recorded in its Iteration entry, with the user's decision for an OS
      that gains nothing.
- [ ] Given each slug's repetitions, when the node IDs every baseline
      repetition ran (serial, at the base; passed, failed or skipped) are compared with those every candidate repetition passed or
      skipped (xdist, at the change), then they are identical apart from the
      tests this change adds; and given the implementer's machine, when
      `mise run test:unit:tasks` and a serial `uv run pytest tests/unit/tasks
      -v` of the change's commit are compared, then their passed and skipped
      node IDs are identical. A mismatch on the xdist side from a flake
      counts as a mismatch.
- [x] Given the change's whole diff (tests, conftests, `pyproject.toml`
      including `addopts`, the lane command and the workflow), when it is
      inspected, then it adds no `skip`, `skipif`, `xfail`, deselection,
      flaky or rerun marker or flag (`--reruns`, a rerun plugin),
      `xdist_group`, `--dist` other than `load`, clock injection or time
      mocking, or changed wall-clock threshold, other than the raised limits
      that only guard against a hang; moves no test out of
      `tests/unit/tasks`; leaves the assertions and expected values of every
      existing test unchanged, apart from the lane command that
      `test_pytest_lanes.py` pins; and removes or renames no test.
- [ ] Given every candidate repetition of the slug on each OS (on ubuntu at
      least 5 counted per judged speed class, as the decision rule needs; on
      macOS 3 before the merge), when their logs are read, then no
      `test:unit:tasks` test fails in any of them, a known serial flake included, since the decision rule
      rejects a slug on any candidate task failure; and given 10 consecutive
      `mise run test:unit` runs of the change on the implementer's machine
      (the roll-up, so the lane runs beside its sibling lanes), then the
      lane passes in all 10.
- [x] Given `mise run test:unit:tasks --filter 'ci_experiment or
      build_measurement'`, when it runs, then it runs exactly the tests a
      serial `pytest tests/unit/tasks -k 'ci_experiment or
      build_measurement'` selects; and given an expression selecting none,
      when it runs, then the lane exits non-zero with the existing "nothing
      selected" message.
- [x] Given a committed fixture log of an xdist `pytest -v` run in which one
      test fails, when the CI timing tool's reader reads it, then it names
      the failing test by its serial node ID, and passed plus failed from the
      `N passed, M failed` summary equals the number of per-test records it
      extracts.
- [ ] Given each OS's slug, a `ci-experiment:push` of the `test-unit` job
      with `test:unit:tasks` as its measured lane, base main and candidate
      the change, when it is judged with the `test-unit` job time as the
      figure under test, then on ubuntu `measure:compare-ci` accepts it in
      every judged speed class; on macOS each of 3 candidate repetitions is
      faster than the fastest baseline repetition at the same base; and on
      both no lane's test count falls and no candidate task fails. Otherwise
      the user's recorded decision settles it. The full macOS comparison
      follows the merge.
- [ ] Given `meta/measurements/PP-1014-experiment-ledger.md`, when a slug is
      pushed, then the commit the slug is pushed from already holds its
      Iteration entry's hypothesis, predicted saving per job and stratum,
      and falsifier, and, if the user ruled the change a gate change, its
      Gate change entry; and when the decision is made, the entry records
      the runs per arm, the decision, the speed classes and the measured
      saving.
- [ ] Given the slugs' candidate repetitions and the pull request's runs,
      when `measure:check-coverage` reads them with the committed
      inventory and ledger, then it lists no missing reference, no missing
      check and no fallen lane count for `test:unit:tasks` on either OS.
- [ ] Given `tasks/README.md`, when it is read, then it states that
      `test:unit:tasks` runs under xdist with 2 workers, and that a
      test added to `tests/unit/tasks` must pass in any order and
      beside other workers.
- [ ] Given the pull request, when it is ready to merge, then the
      implementer, with the PP-1014 coordinating agent that owns the merge
      watch, has run the watch's failed-test reader on the committed xdist
      fixture log and quoted its output, naming the failing node ID, in the
      pull request description; or the watch's change has been raised with
      the user as a prerequisite.
- [ ] Given the merged change, when the next 8 qualifying `main` runs per
      OS are compared with the 8 before the merge under the decision rule, then the
      comparison is recorded in the Iteration entry. The item closes on that
      record, as PP-1014's loop sets out: a regression is recorded as a
      post-merge shortfall and a revert is proposed to the user, not judged
      here.

## Outcome

Recorded on 2027-01-01. The coordinator decided it under the user's decision of
31 December to do "whatever is needed to get the runtime down".

- **The hypothesis is not confirmed.** The `Run unit tests` job took, in
  seconds:

  | Runner | One worker | Two workers | Medians |
  | --- | --- | --- | --- |
  | Ubuntu, fast | 517, 536, 543 | 444, 528, 541 | 536 to 528 |
  | Ubuntu, slow | 719, 743 | None | No comparison |
  | macOS, 3 CPUs | 801, 994, 1,004, 1,013, 1,055 | 703, 905, 907 | 1,004 to 905 |

- **Ubuntu:** the 8 s are far below the 25 s that the ledger asked for.
- **macOS:** the three machines with two workers were also about a fifth faster
  in the all-core speed probe. That alone may explain the difference. The rule
  was that each reading is below 801 s, and two of three are not.
- **Two macOS jobs do not count:** 461 s on a machine with 5 CPUs, and a job of
  940 s that failed a test.
- **No experiment was pushed.** So the readings are not paired, and a small gain
  on macOS stays possible. The ledger says what stopped the push.
- **PP-1141 gave the gain.** It ended the scan that made each test cost more than
  the one before. The job's median over three runs of `main` fell from 1,282 s
  to 719 s on Ubuntu and from 1,789 s to 1,013 s on macOS. It also took away most
  of what a second worker could save.
- **What stays from this item (#414):** the fix of a race in
  `mac_vm/test_start_hook.py`, the raised limits that only guard against a hang,
  the reader's tests with two recorded logs, and these records.

## Open Questions

- Is running the same tests in parallel workers a gate change? PP-1014
  defines a gate change as anything that removes, moves, skips or weakens a
  test or check. This change does none of those if no test is renamed or
  lost, so on that wording it needs Iteration entries but not a Gate change
  entry. The request that commissioned this item (from the PP-1014
  coordinating agent working for the user) said this change needs a Gate
  change entry. Passed back to the user rather than decided.

## Dependencies

- Blocked by: PP-1083 (in progress) for the first slug push only. It
  changes `ci_experiment/test_push.py` and `test_vcs.py`, two of the lane's
  slowest stateful files, so the slugs are pushed from a main that contains
  its merge; the lane change and any isolation fixes may start before it.
  If PP-1083 is still open when this item is otherwise ready to experiment,
  that is passed back.
- Done: PP-1022's release-guard change has merged (#358) and its post-merge
  comparison is the source analysis; PP-1015, PP-1020, PP-1027, PP-1045,
  PP-1049 and PP-1063 are done.
- Blocked by a user decision before the first slug is pushed: the
  gate-change question above, since the ledger entries must be in place
  before a push. The per-OS count, and any remedy Requirement 3 reserves
  for the user, block the item only if measurement or a failure triggers
  them.
- PP-1024 (draft) owns the lane's known serial flakes, the
  `test_build_runner` reap tests among them. A candidate repetition that
  fails on one of them rejects the slug under the decision rule; whether
  PP-1024's fix for that flake then becomes this item's prerequisite is
  passed back.
- Blocks: parent PP-1041's completion, and no other work item. Once merged, every later change adding
  tests to `tests/unit/tasks` must hold under xdist; Requirement 7 records
  that in `tasks/README.md`.
- Sibling PP-1041 slices (`skill-invocation`, `conformance`, `entrypoint`,
  `test:integration:tasks`) have no work items yet. No sibling slice is
  merged during this item's experiment or its post-merge window without
  the user's decision, so the comparisons are not confounded.
- Interacts with, but is not blocked by, the source analysis's options 1
  and 2 (caching the rust-cache rule analysis; seeding the request ledger
  in one write), which have no work item yet, and PP-1024's flake fixes.
  Each moves the base and changes which files are slowest; a slug judged
  before one lands is not re-run for it, and one landing inside the
  post-merge window is named in the recorded comparison.
- External consumer: the PP-1014 coordinating agent's merge watch, outside
  this repository, reads failing tests from CI logs. Before the pull
  request merges, its reader is confirmed to read xdist's `[gwN] [ NN%]
  FAILED <node ID>` form; if it does not, its change is a prerequisite
  raised with the user.
- Closing the item waits on 8 qualifying post-merge `main` runs per OS, and
  the slugs need GitHub-hosted macOS and ubuntu runner capacity within the
  PP-1014 experiment budget.

## Assumptions

- The critical-path saving is bounded by the lane's slowest worker and by
  the job's next-longest lane (`test:unit:cli`, about 665 s on macOS), so the
  job cannot fall below that lane's time without other work.
- The fixed worker count is the same on both OSes and locally, so that local
  runs exercise the same distribution as CI. If measurement shows that two
  workers do not serve both runners, choosing per-OS counts is passed back
  to the user rather than decided.
- macOS is one uncalibrated class, as `measure:compare-ci` has it today for
  every macOS stratum. Before the merge it is judged from 3 candidate
  repetitions, too few for a verdict of that tool.
- mise runs the `test:unit` job's seven lanes under its default job
  concurrency (8, so all seven at once); neither `mise.toml`'s `[settings]`
  nor the workflow sets `jobs` or `MISE_JOBS`. The worker count is measured
  with that concurrency unchanged.
- The isolation fixes Requirement 3 allows are few: the conftests already
  isolate state per test, and one local `-n 4` run passed. If they grow
  beyond the stateful files named in Technical Notes, splitting them into a
  prerequisite item is passed back.

## Technical Notes

- The lane is `build_system` in `tasks/test/unit.py`
  (`uv run pytest tests/unit/tasks -v`, through `run_pytest_lane` in
  `tasks/test/filters.py`, whose "nothing selected" check reads pytest's
  exit code 5).
- `tasks/host.py`'s `cpu-counts` task notes that `-n auto` takes psutil's
  physical core count, which differs between local machines and runners, so
  `-n auto` would change behaviour between local and CI.
- The CI timing tool's pytest reader is `tasks/shared/ci_timing/
  runner_reports.py`; it reads xdist lines.
- Per-test durations in PP-1022's analysis were read from gaps between
  consecutive `PASSED` lines, which only holds serially. No tool in this
  repository does that for pytest lanes (`tasks/shared/build_measurement/
  test_durations.py` reads nextest's own per-test times); a later analysis
  of this lane (PP-1024's, or a later PP-1014 iteration) needs
  `--durations` or junit timings instead, which this item does not add.
- Known slow, stateful tests: `ci_experiment/test_push.py` (request ledger
  under flock), `ci_experiment/test_vcs.py` (real VCS subprocesses),
  `test_rust_cache_workflow.py` (`shutil.copytree` of `tasks/`), and the
  `test_build_runner` reap tests, the lane's most frequent ubuntu flake.
- Distribution: `--dist load` spreads the slowest files' cases across
  workers; `--dist loadfile` would keep a file together and let a long file
  set the wall, which is one reason it is reserved for the user.
- `tests/unit/tasks/test_pytest_lanes.py` already pins every pytest lane's
  command, `test:unit:tasks` as `uv run pytest tests/unit/tasks -v`; the
  first criterion's pin is a change to that entry.
- Under xdist a `-k` expression that selects nothing still ends with "no
  tests ran" and exit code 5 (checked with `-n 2` on pytest-xdist 3.8.0),
  so `run_pytest_lane`'s check holds without change.
- The suite has no session-scoped fixtures. Its 20 module-scoped fixtures
  run once per worker that receives a test of their module, so `--dist
  load` repeats their setup; that costs time, not correctness.
- The root conftests already isolate per test: `RUNNER_TEMP`,
  `GITHUB_STEP_SUMMARY` and `XDG_STATE_HOME` (under `ci_experiment/`) in
  fresh temporary directories, the frontend-dist locks under `tmp_path`,
  the overlay binaries stubbed, and the `cargo_metadata` and
  `cargo.default_guard` caches cleared. `concurrent_reservations.py`'s
  `os.chdir` runs in its own child process. `tasks/shared/ports.py`'s test
  binds a port `free_port()` chose, which another worker could take first.
- Wall-clock bounds that contention can break:
  `test_host_runner_speed.py` (under 1.5 s, 2.0 s and 5.0 s), and the 10 s
  deadlines in `build_measurement/test_build_runner.py` and
  `test_samplers.py`.
- A local run on a 16-core Mac at this item's base, `pytest
  tests/unit/tasks -n 4` (default `--dist load`, no other lanes running),
  passed every test, with one environmental skip that `test_measure.py`
  takes serially too, in 188 s. One run on an idle machine shows no
  ordering or shared-state failure; it says nothing about contention on
  the 3- and 4-CPU runners.
- `runner_reports.py` reads only `[gwN] [ NN%] PASSED|FAILED <test>` under
  xdist; its serial split-line handling (a node ID, then the test's output,
  then the outcome) does not arise under xdist.

## Drafting Notes

- Created as a new task linked under PP-1041 rather than refining PP-1041
  itself, since PP-1041 spans five suites and this is one with its own
  evidence and experiment.
- The item stays open after merge until the post-merge comparison is
  recorded, as PP-1014's loop requires of every iteration.
- The figure under test is the `test-unit` job time, not the lane's task
  time, because the claim is about the critical path.
- Terms used as `tasks/README.md` and the PP-1014 ledger define them:
  speed class, stratum, slug, arm, measured lane, qualifying run,
  uncalibrated class, Iteration entry, Gate change entry, falsifier, the
  baseline inventory and its sightings.
- Experiments run on macOS as well as ubuntu, since the saving depends on
  each runner's CPU count; ubuntu is not used as a proxy.

## References

- Source: PP-1022's post-merge regression analysis (section 7), kept
  outside the repository; the figures used are quoted in Summary and
  Context
- Related: PP-1041, PP-1022, PP-1014, PP-1049, PP-1063, PP-956, PP-1045,
  PP-1083, PP-1024
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  (its figures for this lane, about 6,450 tests and not critical, are
  superseded by the source analysis)
