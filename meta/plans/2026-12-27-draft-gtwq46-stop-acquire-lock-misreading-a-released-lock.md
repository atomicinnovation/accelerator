---
type: "plan"
id: "2026-12-27-draft-gtwq46-stop-acquire-lock-misreading-a-released-lock"
title: "Stop acquire_lock Reading a Just-Released Lock as Unusable Implementation Plan"
date: "2026-12-27T16:22:03+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1082"
parent: "work-item:PP-1082"
derived_from: ["codebase-research:2026-12-27-draft-gtwq46-acquire-lock-classification-race"]
tags: ["build-system", "ci", "flakes", "bootstrap", "bash-3.2", "macos"]
revision: "d1842c4d4a55463b59129fb7e7c0cb475a62b4f6"
repository: "accelerator"
last_updated: "2026-12-27T23:53:52+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Stop acquire_lock Reading a Just-Released Lock as Unusable Implementation Plan


## Overview

After a failed `mkdir`, `acquire_lock` in `bin/accelerator` decides
whether the lock path holds a non-directory with
`[[ -L ]] || [[ -e && ! -d ]]`. The `-e` and `-d` tests are two separate
`stat`s, so a release or a dead-owner reclaim that removes the lock
directory between them makes a healthy lock read as unusable, and the
waiter exits 1 with "cannot create the launcher cache lock". The
research confirmed the race under macOS `/bin/bash` 3.2 (164 misreads in
100,000 checks) and showed that classifying only by positive path
observations never misreads (0 in 1,148,395).

This plan first makes the unusable-lock check a named function with a
test hook (the *seam*) before every path observation, and pins
today's behaviour, including the misread, with deterministic seam tests.
It then replaces the check with positive path observations, flipping the
pinned misread to a pass.

## Current State Analysis

- `acquire_lock` is at `bin/accelerator:376-411`. The unusable-lock check
  is inline at lines 389-392; the live-owner reset (399), dead-owner
  reclaim (400-402) and empty-pid advance (404-407) follow it.
- `acquire_lock` runs only from `ensure_launcher`, after the cached
  launcher fails to verify: the cold or contended first-use path. Every
  warm invocation returns before it.
- `release_lock` (359-364) and the reclaim arm both remove the lock with
  `rm -f pid; rmdir`. Either `rmdir` landing between the `-e` and `-d`
  `stat`s produces the misread.
- The check is a single `[[ ]]` compound: no hook can run between its
  tests, so a deterministic test needs each observation to be its own
  shell step.
- Test seams are documented in the header comment at
  `bin/accelerator:19-21` (`ACCELERATOR_UNAME_S/_M`,
  `ACCELERATOR_BOOTSTRAP_DOWNLOADER`, `ACCELERATOR_LOCK_MAX_WAIT`). The
  downloader seam already runs an executable named by an environment
  variable, and it is wired once at startup: `fetch` is defined one way
  or another depending on whether the variable is set (148-163).
- Lock tests live in
  `tests/integration/entrypoint/test_accelerator_entrypoint.py`:
  `test_stale_lock_is_reclaimed` (261), `test_uncreatable_lock_dir_fails_fast`
  (275), `test_unremovable_dead_owner_lock_terminates_within_budget` (296),
  `test_empty_pid_lock_advances_budget` (321), `test_symlink_lock_path_fails_fast`
  (343), `test_leading_zero_ceiling_is_decimal_not_octal` (374),
  `test_concurrent_warm_cache_all_succeed`,
  `test_concurrent_cold_cache_slow_downloader_all_succeed` (784) and
  `test_a_lock_mkdir_reports_as_made_is_never_shared_with_its_owner` (835).
- `run_bootstrap` (`tests/integration/support/installation.py:277`) runs
  the installation's copy of `bin/accelerator` under `/bin/bash` with an
  explicit environment plus `extra_env`, and an optional `path`. The
  `racing_mkdir_path` fixture (test module, 818) shows the PATH-shim
  pattern: a script named after a command, first on PATH, that records
  and then `exec`s the real one. `sleep 0.1` in the wait loop is the only
  `sleep` the bootstrap runs.
- The lock path is `root / f"bin/.accelerator-lock-{host_platform}"`.

## Desired End State

- `bin/accelerator` has a function `lock_path_is_unusable` made only of
  single positive path observations of `${lock_dir}` (`-L`, `-f`, `-p`,
  `-S`, `-b`, `-c`), each preceded by `lock_seam <k>`; `acquire_lock` calls
  `lock_seam 0` after a failed `mkdir` and then the function, and makes
  no `-e` or `-d` test of the lock path.
- `lock_seam` is defined once, like `fetch`: with `ACCELERATOR_LOCK_SEAM`
  unset or empty it is `:`, otherwise it runs the named executable with
  its stdout sent to stderr.
- Seam tests show that a lock directory removed or created before any
  observation of the check never yields "cannot create the launcher
  cache lock". Six kinds of non-directory still fail fast, device nodes
  are still refused, and the live-owner reset is pinned directly.
- The stress harness in Phase 3 reports 0 misreads in 100,000 checks for
  the fixed check and a non-zero count for the refactored pre-fix check.
- Bare `mise run` exits 0, and the macOS integration leg of the PR's CI
  is green.

### Key Discoveries:

- The misread needs two observations whose meanings depend on each other
  (`-e` and `-d`); swapping their order only mirrors the window onto a
  competitor's `mkdir` (98 misreads in 100,000 in the research).
- Positive observations are each decisive alone, because in normal use
  the lock path is only ever a directory or nothing
  (research, "Architecture Insights").
- A non-directory the check misses can never be reclaimed: reclaim needs
  a non-empty owner read from `${lock_dir}/pid`, and that `cat` fails on
  a non-directory, so the loop can only time out.
- `kill -0` on the pytest process's own pid is a reliable live owner,
  with no child process to reap.
- Why a seam in the shipped launcher: the work item requires one. Only
  hooks inside the loop can drive each interleaving deterministically
  and count polls for the live-owner reset without sleeps. A static test
  and the stress harness alone cannot. The seam adds no capability:
  anyone who controls the bootstrap's environment can already run code
  through `BASH_ENV`, `PATH` or `ACCELERATOR_BOOTSTRAP_DOWNLOADER`, which
  runs at the same cold-path stage, inside the trust chain, with the same
  power. Unlike the existing seams it replaces no step. It injects a call
  that may change the lock between observations, and the header comment
  says so.
- If the seam executable cannot run, an empty variable would otherwise
  print "command not found" on every poll. That is why `lock_seam` is
  `:` unless the variable is non-empty.

## What We're NOT Doing

- Redesigning the `mkdir`-plus-pid-file lock, `claim_lock`, the timeout
  message or the cold-path cache probe (`require_exec_capable_cache`).
- Fixing the accepted residual that a dead-owner reclaim can remove a
  newer owner's lock (research, "Open Questions").
- Treating an observed non-directory as transient, or classifying by
  `mkdir`'s error text (ruled out in the work item's Technical Notes).
- Bounding the seam executable's run time: like the downloader seam, it
  is trusted test code, and tests bound the whole bootstrap with
  `run_bootstrap`'s timeout.
- Investigating Linux, or running repeated CI experiments; post-merge
  monitoring belongs to PP-1024.
- Committing the stress harness; it is a verification tool kept in the
  scratchpad and recorded in the PR description.

## Implementation Approach

Two phases of commits and a verification phase, test-first throughout,
landed in one PR so that main never carries the pinned misread without
its fix:

1. Pin current behaviour: add fail-fast cases for the remaining
   non-directory kinds, then introduce the seam via a
   behaviour-preserving refactor driven by a failing seam test, and pin
   the misread before the `-d` observation as a known defect.
2. Fix: flip the pinned misread and add the static shape test (red),
   then rewrite the check as positive observations (green).
3. Verify: stress harness numbers, bare `mise run`, macOS CI.

Each phase leaves every lane green, which keeps the commits bisectable;
the phases still land together.

Vocabulary used below: the check makes *observations* numbered from 1;
`lock_seam k` is *the hook before observation k*; `lock_seam 0` is *the
poll start*, run once per poll after a failed `mkdir`.

## Phase 1: Pin the Lock's Behaviour and Add the Seam

### Overview

No behaviour change. Two commits: the fail-fast cases, then the seam,
the refactor and the seam tests. At the end of the phase every
entrypoint test passes against the refactored pre-fix code, with the
misread asserted as a known defect.

### Changes Required:

#### 1. Fail-fast cases for every non-directory kind (commit 1)

**File**: `tests/integration/entrypoint/test_accelerator_entrypoint.py`
**Changes**: one parametrised test over a regular file, a FIFO, a
socket, a symlink to a directory, a symlink to a regular file and a
dangling symlink, placed beside `test_symlink_lock_path_fails_fast`. The
two existing fail-fast tests stay unchanged (the symlink one also
guards against reclaim following the link).

```python
def _plant_regular_file(lock: Path) -> None:
    lock.write_text("")


def _plant_fifo(lock: Path) -> None:
    os.mkfifo(lock)


def _plant_socket(lock: Path) -> None:
    with contextlib.chdir(lock.parent), socket.socket(socket.AF_UNIX) as s:
        s.bind(lock.name)


def _plant_symlink_to_directory(lock: Path) -> None:
    target = lock.parent / "foreign-directory"
    target.mkdir()
    (target / "pid").write_text("999999\n")
    lock.symlink_to(target)


def _plant_symlink_to_regular_file(lock: Path) -> None:
    target = lock.parent / "foreign-file"
    target.write_text("")
    lock.symlink_to(target)


def _plant_dangling_symlink(lock: Path) -> None:
    lock.symlink_to(lock.parent / "nothing-here")


@pytest.mark.parametrize(
    "plant_non_directory",
    [
        pytest.param(_plant_regular_file, id="regular-file"),
        pytest.param(_plant_fifo, id="fifo"),
        pytest.param(_plant_socket, id="socket"),
        pytest.param(_plant_symlink_to_directory, id="symlink-to-directory"),
        pytest.param(_plant_symlink_to_regular_file, id="symlink-to-file"),
        pytest.param(_plant_dangling_symlink, id="dangling-symlink"),
    ],
)
def test_a_non_directory_at_the_lock_path_fails_fast(
    new_installation, downloader, host_platform, plant_non_directory
) -> None:
    installation = new_installation()
    lock = installation.root / f"bin/.accelerator-lock-{host_platform}"
    plant_non_directory(lock)
    started = time.monotonic()
    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        extra_env={"ACCELERATOR_LOCK_MAX_WAIT": "300"},
        timeout=15,
    )
    elapsed = time.monotonic() - started
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "cannot create the launcher cache lock" in output, output
    assert str(lock) in output, output
    assert "timed out" not in output, output
    assert elapsed < 5, (elapsed, output)
```

The socket is bound by its relative name after changing into the lock's
parent, because macOS limits a socket path to about 104 bytes and
pytest's `tmp_path` exceeds it. The symlinked directory holds a `pid`,
as in the existing symlink test, so a `mkdir` that reports success
through the link (uutils on Ubuntu 26.04) still loses `claim_lock` and
the case tests the classification. `socket` is a new import.

TDD note: these pass against the pre-fix code (they pin behaviour the
fix must keep). Before committing, temporarily delete the unusable-lock
check from `bin/accelerator`, confirm every case fails (with "timed out"
or a run past 5 s), then restore it.

#### 2. The lock seam (commit 2, red first)

**File**: `tests/integration/support/lock_seam.py` (new)
**Changes**: a stdlib-only module, linted and type-checked like the rest
of `tests/`, that is both the scenario vocabulary the tests build and
the program the seam runs.

Scenario vocabulary (frozen dataclasses):

- triggers: `PollStart(poll)` — the poll start of poll `n`;
  `BeforeObservation(k)` — the first run of the hook before observation
  `k`; `PollsAfter(rule, polls)` — the poll start of the `n`-th poll
  after the poll in which `rule` fired. `rule` is the `Rule` object
  itself, not a name, so a reference cannot be mistyped.
- actions on the lock path, in the script's own terms: `Release()` —
  `rm -f pid` then `rmdir`, as `release_lock` does; `MakeUnclaimed()` —
  `mkdir` plus an empty `pid`; `ClaimFor(pid)` — write `pid` into the
  pid file; `EmptyClaim()` — truncate the pid file.
- `Rule(action, at, must_fire=True)`.

`LockSeam` (in the same module, so the scenario format has one owner):

- writes the rules to `scenario.json` in a state directory, numbering
  them so `PollsAfter` references resolve at write time, and writes a
  POSIX `/bin/sh` stub that runs `exec <python> -S <module path> "$@"`,
  with `sys.executable` and the module's absolute path passed through
  `shlex.quote`. `-S` skips `site` start-up on every hook run. Run as
  `__main__`, the module imports only the stdlib, because its directory,
  not the repo root, is then on `sys.path`.
- runs the stub once with `--self-check`, which only records that it
  started, and asserts that record, so a stub that cannot start Python
  fails at setup rather than as a bootstrap timeout;
- returns the `extra_env` (`ACCELERATOR_LOCK_SEAM`, `LOCK_SEAM_STATE`,
  `LOCK_SEAM_LOCK`);
- reads back `hook_indices()`, `polls()`, `reached_observation(k)` and
  `last_observation()` (the highest hook index), and `describe()`, the
  recorded hooks, fired rules and errors, for assertion messages;
- `assert_played()`: `errors` is empty and every `must_fire` rule
  appears in `fired`.

The module, run as a program with a hook index, appends the index to
the `hooks` file in the state directory named by `LOCK_SEAM_STATE`, counts
the current poll as the number of `0` entries, and performs each rule
whose trigger matches and has not yet fired. It records the rule and
poll in `fired`. Any exception goes to `errors` as a traceback, and the
program exits 0, because the bootstrap ignores its status anyway.

**File**: `tests/integration/entrypoint/test_accelerator_entrypoint.py`
**Changes**:

- `_UNUSABLE_LOCK_CHECK_OBSERVATIONS = 3`, the declared observation
  count of the version under test.
- `_assert_bootstrap_waited_and_succeeded(result, lock)`: exit 0, lock
  path absent afterwards, output free of "cannot create the launcher
  cache lock" and "timed out".
- `releasing_sleep_path`: a fixture in the `racing_mkdir_path` style
  whose `sleep` shim appends a line to a marker and, on its first run,
  releases the lock named by `SLEEP_SHIM_RELEASES` (`rm -f pid` then
  `rmdir`) before it `exec`s the real `sleep`. The release then always
  lands inside the poll's sleep, never between two observations.

The live owner throughout is the pytest process (`os.getpid()`). Every
seam test passes `timeout=60`, so a scenario that never fires fails
rather than hangs, with headroom over the slowest scenario on a loaded
macOS runner. Each seam test first skips if the observation it targets
was not reached (Phase 1 only), then asserts the bootstrap's outcome,
then calls `seam.assert_played()`, with `seam.describe()` in every
assertion message. Asserting the outcome first means a regression that
cuts the run short fails on the bootstrap's own message; a run that
succeeds without its scenario still fails in `assert_played`.

#### 3. Seam tests (commit 2)

**File**: `tests/integration/entrypoint/test_accelerator_entrypoint.py`

- `test_the_lock_seam_reaches_the_last_declared_observation`: a lock
  directory claimed for the live owner, `Rule(Release(),
  PollStart(2))`. Asserts the bootstrap waited and succeeded, and
  `last_observation()` equals `_UNUSABLE_LOCK_CHECK_OBSERVATIONS`.
  **Red first**: with no seam in `bin/accelerator` nothing ever
  releases the live owner's lock, so the bootstrap runs into its
  timeout.
- `test_without_a_lock_seam_a_waiting_bootstrap_is_unchanged`,
  parametrised over the variable unset and set to `""`, run with
  `path=releasing_sleep_path` and `timeout=60`: a lock directory claimed
  for the live owner, released by the shim at the first poll's sleep.
  Asserts exit 0, exactly one recorded sleep before the lock was won,
  and empty stderr.
  Written before the seam, it passes today and must stay green through
  the green step, which pins the empty-string wiring.
- `test_a_lock_removed_mid_check`, parametrised over
  `k in range(2, _UNUSABLE_LOCK_CHECK_OBSERVATIONS + 1)` with id
  `before-observation-<k>`: a fresh installation with a lock directory
  claimed for the live owner, `Rule(Release(), BeforeObservation(k))`
  and a fallback `Rule(Release(), PollStart(2), must_fire=False)` that
  ends the run if the hook before `k` is never reached. An unreached `k`
  is a `pytest.skip`, through `_skip_unless_reached(seam, k)`. `_KNOWN_REMOVAL_MISREADS = {3}` (removal before
  `-d`) names today's defect. For those `k`, the test asserts a non-zero
  exit with "cannot create the launcher cache lock". Every other reached
  `k` must wait and succeed.
- `test_a_lock_created_mid_check`, parametrised over the same `k`: a
  pre-planted unclaimed lock directory; `Rule(Release(), PollStart(1))`,
  `created = Rule(MakeUnclaimed(), BeforeObservation(k))` and
  `Rule(Release(), PollsAfter(created, 3))`. An unreached `k` is skipped.
  Every reached `k` waits and succeeds. Against the refactored pre-fix
  code only `k = 2` is reached: `-e` sees no path and skips `-d`. A
  check that tested `-d` before `-e` would misread at `k = 3`, which is
  reached because `-d` sees no path.
- `test_a_live_owner_resets_the_lock_wait`: a lock directory with an
  empty `pid`, `ACCELERATOR_LOCK_MAX_WAIT=5`; `claimed =
  Rule(ClaimFor(os.getpid()), PollStart(5))`, `emptied =
  Rule(EmptyClaim(), PollsAfter(claimed, 3))`, `Rule(Release(),
  PollsAfter(emptied, 3))`. Asserts exit 0 without "timed out", and
  `polls() == 11`, the polls that ran a poll start (the 12th
  acquires the lock). With the reset, the wait counter peaks at 4: four
  empty-pid polls, three live-owner polls at 0, then four more (the
  last sees no pid file). Without it, the count passes 5 at poll 9.

Each test asserts on scenario outcomes and recorded polls, never on
sleeps.

#### 4. The seam and the refactor (commit 2, green)

**File**: `bin/accelerator`
**Changes**: `lock_seam` wired once, as `fetch` is, beside `lock_dir`
and `release_lock`; the check extracted
into a named function with a hook before each observation, and the
header comment's seam list extended.

```bash
# Test seams (unset in production): ACCELERATOR_UNAME_S/_M override host
# detection; ACCELERATOR_BOOTSTRAP_DOWNLOADER injects a `downloader <url> <dest>`;
# ACCELERATOR_LOCK_MAX_WAIT caps the lock-wait iteration ceiling (default 300).
# ACCELERATOR_LOCK_SEAM names an executable run with k before the lock-wait
# check's k-th observation of the lock path (0 at each poll); it may change
# the lock between observations. Like the downloader seam, it grants nothing
# beyond what control of BASH_ENV or PATH already does.
```

```bash
if [[ -n "${ACCELERATOR_LOCK_SEAM:-}" ]]; then
	lock_seam() { "${ACCELERATOR_LOCK_SEAM}" "$1" </dev/null >&2; }
else
	lock_seam() { :; }
fi

lock_path_is_unusable() {
	lock_seam 1
	[[ -L "${lock_dir}" ]] && return 0
	lock_seam 2
	[[ -e "${lock_dir}" ]] || return 1
	lock_seam 3
	[[ ! -d "${lock_dir}" ]]
}
```

In `acquire_lock`, the inline check becomes:

```bash
		lock_seam 0
		if lock_path_is_unusable; then
			fail "cannot create the launcher cache lock: ${lock_dir}"
		fi
```

This is the same decision as `[[ -L ]] || [[ -e && ! -d ]]`. The seam
reads nothing from stdin and writes its stdout to stderr, so it can
never touch the hook payload the launcher reads or the stream hooks and
`!` preprocessor sites consume. The file keeps mode 0755, and nothing here
is beyond bash 3.2.

### Success Criteria:

#### Automated Verification:

- [x] The fail-fast cases fail with the check deleted, and pass with it
      restored, before commit 1
- [x] Before the seam exists, the plain-run test fails and the unset and
      empty cases pass:
      `mise run test:integration:entrypoint --filter "reaches_the_last_declared or without_a_lock_seam"`
- [x] Mutation checks before commit 2, each reverted: replacing
      `waited=0` with `:` makes the live-owner test fail with "timed
      out"; selecting the seam on `${ACCELERATOR_LOCK_SEAM+set}` instead
      of non-emptiness makes the empty-string case fail on stderr;
      rewriting the refactored check to test `-d` before `-e` (each
      behind its hook) makes `created_mid_check[before-observation-3]`
      fail with "cannot create the launcher cache lock"
- [x] The lock tests pass:
      `mise run test:integration:entrypoint --filter "lock or concurrent or ceiling"`
- [x] The whole entrypoint lane passes:
      `mise run test:integration:entrypoint`
- [x] Shell lint and format are clean: `mise run scripts:check`
- [x] Python lint, format and types are clean, including
      `tests/integration/support/lock_seam.py`:
      `mise run build-system:check`
- [x] `bin/accelerator` is still tracked as 0755 (the surviving-shell
      checks in `mise run check` pass)

#### Manual Verification:

- [x] `test_a_lock_removed_mid_check[before-observation-3]` asserts the
      misread as the known defect, and `[before-observation-2]` waits
      and succeeds
- [x] Reading the refactored function shows the same decision as the
      inline compound it replaced

---

## Phase 2: Classify the Lock Path Only by Positive Observations

### Overview

One commit. Red: the tests declare six observations, the removal
misread is no longer expected, a static test pins the check's shape,
and a check-level test refuses host device nodes. Green: the check
becomes six positive observations.

### Changes Required:

#### 1. Tests (red)

**File**: `tests/integration/entrypoint/test_accelerator_entrypoint.py`
**Changes**:

- `_UNUSABLE_LOCK_CHECK_OBSERVATIONS = 6`; the plain run now fails
  (last observation 3).
- `_KNOWN_REMOVAL_MISREADS` and `_skip_unless_reached` are removed. The
  fixed check has no early exit for a directory or a missing path, so
  the removal and creation tests now assert that the hook before `k` was
  reached, and every `k` must wait and succeed. Against the pre-fix
  check, `removed_mid_check[before-observation-3]` misreads, and
  `before-observation-4` to `-6` of both scenarios are unreached (the
  fallback release ends the removal run).
- A static test,
  `test_every_observation_of_the_unusable_lock_check_is_hooked`, reads
  `_REPO_BOOTSTRAP` and:
  - extracts `lock_path_is_unusable`'s body
    (`^lock_path_is_unusable\(\) \{\n(.*?)^\}` with `re.S | re.M`);
  - checks the body's non-blank lines against a whitelist. They must
    alternate `lock_seam k` (with `k` running from 1) and an observation
    `[[ -X "${lock_dir}" ]] && return 0`, where the last observation has
    no `&& return 0`. Each `X` is one of `L f p S b c`, none is
    repeated, and `L` comes first, because the others follow symlinks.
    Any other line fails the test;
  - asserts the number of observations equals
    `_UNUSABLE_LOCK_CHECK_OBSERVATIONS`;
  - extracts `acquire_lock`'s body and asserts it contains no
    `-e "${lock_dir}"` or `-d "${lock_dir}"`, and that the line before
    `if lock_path_is_unusable; then` is `lock_seam 0`.
- `test_a_device_node_at_the_lock_path_is_unusable`, parametrised over
  a character device (`/dev/null`) and a block device (the first path
  under `/dev` for which `stat.S_ISBLK` holds; `pytest.skip` when the
  host has none). Creating a device node needs root, so the test runs
  the check itself rather than a bootstrap: under `/bin/bash` it defines
  `lock_seam() { :; }`, sets `lock_dir` to the device's path, `eval`s
  `lock_path_is_unusable` extracted from `_REPO_BOOTSTRAP` with the same
  pattern as the static test, and asserts the function returns 0. The
  device is only ever `stat`ed. Against the pre-fix check both cases
  pass (`-e` and not `-d`); against a check of four observations both
  fail.

#### 2. The check (green)

**File**: `bin/accelerator`

```bash
lock_path_is_unusable() {
	lock_seam 1
	[[ -L "${lock_dir}" ]] && return 0
	lock_seam 2
	[[ -f "${lock_dir}" ]] && return 0
	lock_seam 3
	[[ -p "${lock_dir}" ]] && return 0
	lock_seam 4
	[[ -S "${lock_dir}" ]] && return 0
	lock_seam 5
	[[ -b "${lock_dir}" ]] && return 0
	lock_seam 6
	[[ -c "${lock_dir}" ]]
}
```

Each observation is false for a directory and for a missing path, so no
interleaving of release, reclaim or a competitor's `mkdir` can make a
lock directory read as unusable. `-L` runs first, so the following tests,
which follow symlinks, only ever see a real path. Every kind the old
check refused is still refused.

### Success Criteria:

#### Automated Verification:

- [x] Before the check changes, the plain run, the static test,
      `removed_mid_check[before-observation-3]` to
      `[before-observation-6]`, and `created_mid_check
      [before-observation-3]` to `[before-observation-6]` fail, and the
      `before-observation-2` cases and the device-node cases pass:
      `mise run test:integration:entrypoint --filter "reaches_the_last_declared or mid_check or every_observation_of_the_unusable or device_node"`
- [x] After it changes, all lock tests pass, including the six fail-fast
      kinds, removal and creation before every observation, the
      live-owner reset, both device-node cases and the existing reclaim, empty-pid,
      decimal-ceiling, claim and concurrency tests:
      `mise run test:integration:entrypoint --filter "lock or concurrent or ceiling"`
- [x] Mutation checks, each reverted: dropping the `-L`, `-f`, `-p`,
      `-S`, `-b` or `-c` observation (with its hook) in turn makes the matching
      fail-fast cases fail (`-L`: symlink-to-directory,
      dangling-symlink and the existing symlink test, while
      symlink-to-file is still caught by `-f`; `-f`: regular-file; `-p`: fifo; `-S`:
      socket; `-b`: block-device; `-c`: character-device)
- [x] The whole entrypoint lane passes:
      `mise run test:integration:entrypoint`
- [x] `mise run scripts:check` and `mise run build-system:check` pass

#### Manual Verification:

- [x] The diff to `bin/accelerator` touches only
      `lock_path_is_unusable`

---

## Phase 3: Verification

### Overview

No code. Confirm the fix under real contention and on the full suite,
and record the evidence in the PR description.

### Steps:

1. **Stress harness.** In the scratchpad, a bash script that:
   - sets `lock_dir` to `"$(mktemp -d "<scratchpad>/lock-stress.XXXXXX")/lock"`,
     never a real cache path;
   - defines `lock_seam() { :; }`, `eval`s `lock_path_is_unusable`
     extracted with `sed -n '/^lock_path_is_unusable() {/,/^}/p'` from
     a given copy of `bin/accelerator`, and aborts unless
     `declare -F lock_path_is_unusable` succeeds, so a failed extraction
     cannot report 0;
   - starts one flipper process looping `mkdir "$lock_dir"; rmdir
     "$lock_dir"`, stopped by `trap 'kill "$flipper"; wait "$flipper"; rm -rf
     "${lock_dir%/lock}"' EXIT`;
   - runs four checker processes of 25,000 checks each, counting checks
     that report the path unusable.
   Run it with `/bin/bash` 3.2 against:
   - the Phase 1 commit's `bin/accelerator` (`jj file show -r <phase-1
     commit> bin/accelerator`). Expect misreads; a dry run of this
     harness during planning gave 317 in 100,000.
   - the Phase 2 commit's `bin/accelerator`. Expect 0 in 100,000, then 0
     in a longer run of at least 1,000,000 checks.
   Record per run: command, attempts, misreads, machine, `/bin/bash
   --version`, load-generating command (none) and 1-minute load average.
2. **Real lane.** Run
   `mise run test:integration:entrypoint --filter slow_downloader` a few
   times. It passes. It rarely failed locally even before the fix, so
   this confirms no regression, not the fix.
3. **Full suite.** `mise run fix && mise run check`, then bare `mise run`
   exits 0.
4. **macOS CI.** On the PR, the `test-integration` job's `macos-latest`
   leg passes, running the seam, fail-fast and live-owner tests with
   `bin/accelerator` under `/bin/bash` 3.2. Record the entrypoint lane's
   wall time on that leg against main's latest run, and the live-owner
   test's duration against its 60 s timeout.

### Success Criteria:

#### Automated Verification:

- [x] Harness: refactored pre-fix check misreads at least once in
      100,000; fixed check 0 in 100,000 and 0 in at least 1,000,000
- [x] `mise run check` exits 0
- [ ] Bare `mise run` exits 0 (locally only the three environment-bound
      DNS tests fail; see Deviations)
- [ ] The PR's `macos-latest` and `ubuntu-latest` integration legs pass

#### Manual Verification:

- [ ] The PR description records the harness runs with the fields
      above, and the macOS lane timings. It states that the fix's effect
      on the single CI failure is inferred, not observed.

## Testing Strategy

### Unit Tests:

- None. The behaviour lives in the shell bootstrap, which the
  integration lane exercises end to end. The static shape test is the
  closest to a unit test. It guards that no observation bypasses the
  seam.

### Integration Tests:

- Seam scenarios drive the real `acquire_lock` deterministically: the
  plain run, removal and creation before every observation, and the
  live-owner reset. Each asserts that its scenario played out.
- Six non-directory kinds fail fast within 5 s with a 300-poll budget;
  host device nodes read as unusable at the check.
- Existing reclaim, empty-pid, decimal-ceiling, claim and concurrency
  tests stay green.

### Manual Testing Steps:

1. Run the stress harness against both commits and compare counts.
2. Read the final `lock_path_is_unusable` against the static test's
   rules.

## Performance Considerations

Production: `lock_seam` is chosen once at startup, so with the variable
unset each hook point is a call to `:`. The check makes at most six
`stat`s instead of three. All of this runs only inside the lock-wait
loop of the cold path, after a failed `mkdir`, next to the `mkdir`,
`cat` and `sleep` forks each 0.1 s poll already makes. Warm invocations
never reach it.

Tests: a failed attempt runs up to seven hook runs (hook 0 and one
before each of the six observations), each a `/bin/sh` stub and a
`python -S` start. The longest scenario, the live-owner reset, makes 11
failed attempts while the lock is a directory, as the work item
specifies, so about 77 hook runs. Seam tests use `timeout=60`, and
Phase 3 records the macOS timings. With twenty live-owner polls (196
hook runs) the test took about 51 s on the PR's macOS CI run; three
(D14) bring it to about 12 s locally, inside the shared 60 s timeout.

## Migration Notes

None. The lock's on-disk form and messages are unchanged.

## References

- Work item: `meta/work/PP-1082-stop-acquire-lock-reading-a-just-released-lock-as-unusable.md`
- Research: `meta/research/codebase/2026-12-27-draft-gtwq46-acquire-lock-classification-race.md`
- Work item review: `meta/reviews/work/draft-gtwq46-stop-acquire-lock-reading-a-just-released-lock-as-unusable-review-1.md`
- Plan review: `meta/reviews/plans/2026-12-27-draft-gtwq46-stop-acquire-lock-misreading-a-released-lock-review-1.md`
- Origin of the check: `meta/plans/2026-08-21-PP-720-classify-lock-mkdir-failures.md`
- Code: `bin/accelerator:145-163, 356-411`
- Tests: `tests/integration/entrypoint/test_accelerator_entrypoint.py:261-395, 784-868`
- Executable test-helper pattern: `tests/integration/support/installation.py:78-136`

## Progress

- 2026-12-27: stack rebased onto `main@origin` (PR #352); the plan
  review's three open points decided (D1 to D3); Phase 1 started.
- 2026-12-27: Phase 1 commit 1 — six fail-fast kinds pinned; all six
  failed with the check deleted (timed out past 15 s) and pass with it.
- 2026-12-27: Phase 1 commit 2 — the seam, the extracted check and the
  seam tests. Red: the plain run hit its 60 s timeout, the unset and
  empty cases passed. Green: 22 lock tests pass, `created_mid_check
  [before-observation-3]` skipped as unreached. The three mutation
  checks failed as planned. Phase 1 complete.
- 2026-12-27: Phase 1 checks — `mise run fix` changed nothing,
  `mise run check` exits 0, the entrypoint lane passes (92 passed, 1
  skipped), `scripts:check` and `build-system:check` are clean. Bare
  `mise run` exits 1 on this machine only in `test:unit:cli`: three
  hickory-resolver tests (`fetch_web::localhost_is_rejected_on_the_address_the_real_resolver_answers`
  and two in `research-adapters::host_resolver`) report `localhost`
  unresolved. They fail identically at `main@origin`, and this stack
  touches nothing under `cli/`. With `--continue-on-error` every other
  lane passed, and `test:unit:cli` without those three passed 9183.

- 2026-12-27: Phase 2 — red: the plain run (last observation 3), the
  static test (rejects `[[ -e "${lock_dir}" ]] || return 1`),
  `removed_mid_check[before-observation-3]` (the misread, "cannot create
  the launcher cache lock"), `removed_mid_check[before-observation-4..6]`
  and `created_mid_check[before-observation-3..6]` (unreached) failed;
  both `before-observation-2` cases and both device-node cases passed
  (10 failed, 4 passed). Green: 32 lock tests pass, the entrypoint lane
  102 passed. Mutations, each dropping one observation and its hook and
  renumbering the rest: `-L` failed symlink-to-directory,
  dangling-symlink and `test_symlink_lock_path_fails_fast` (symlink-to-file
  still caught by `-f`); `-f` regular-file; `-p` fifo; `-S` socket; `-b`
  block-device; `-c` character-device; nothing else failed.
  `scripts:check` and `build-system:check` clean; `bin/accelerator`
  stays 0755. Phase 2 complete.

- 2026-12-27: Phase 3 — stress harness (scratchpad `lock-stress.sh`:
  one `mkdir`/`rmdir` flipper, four checkers, the check extracted with
  `sed` and guarded by `declare -F`), run as
  `/bin/bash lock-stress.sh <copy of bin/accelerator> <checks per checker> 4`
  on an Apple M4 Max (16 cores), macOS Darwin 25.3.0,
  `GNU bash, version 3.2.57(1)-release (arm64-apple-darwin25)`, no
  load-generating command (other sessions' work kept the machine busy):

  | Check | Revision | Attempts | Misreads | 1-min load |
  |---|---|---|---|---|
  | pre-fix (refactored) | `0b39eb38` | 100,000 | 73 | 19.50 |
  | fixed | `087fd587` | 100,000 | 0 | 19.50 |
  | fixed | `087fd587` | 1,000,000 | 0 | 18.02 |
  | pre-fix (refactored) | `0b39eb38` | 100,000 | 271 | 31.57 |

  `mise run test:integration:entrypoint --filter slow_downloader` passed
  five runs out of five (2.8 s to 3.6 s). `mise run fix` changed nothing
  and `mise run check` exits 0. Bare `mise run` exits 1 only in
  `test:unit:cli`, on the same hickory-resolver `localhost` test as in
  Phase 1 (nextest stops at the first failure). `mise run
  --continue-on-error` failed in no other lane, and `test:unit:cli`
  without the three DNS tests ran 9187 tests, all passing. The macOS CI
  leg and its timings remain for the PR.

- 2026-12-27: the live-owner scenario cut to three live-owner polls
  (D14). Replacing `waited=0` with `:` still fails it with "timed out";
  restored, it passes in about 12 s locally under the shared 60 s seam
  timeout, and the entrypoint lane passes (116 passed, 53 s).

## Deviations

- Phase 1: bare `mise run` could not exit 0 locally because of three
  pre-existing, environment-dependent DNS-resolver tests in `cli/` (see
  Progress); everything else in the default run passed.
- Phase 3: the same three DNS-resolver tests kept bare `mise run` from
  exiting 0 locally; every other lane passed (see Progress). CI runs
  them.

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Refuse device nodes with `-b` and `-c` observations

- **Decided in**: plan (coordinator, 2026-12-27)
- **Status**: active
- **Alternatives**: four observations (`-L`, `-f`, `-p`, `-S`), letting
  a device node at the lock path wait out the budget and time out
- **Why**: a device node the check misses can never be reclaimed, so it
  would stall every waiter for the whole budget; the research's
  race-free runs already covered `-b` and `-c`, so keeping fail-fast
  costs nothing in correctness.
- **Cost**: two more `stat`s and hooks per poll on the cold path, and a
  check-level test, since a bootstrap test cannot plant a device node
  without root.
- **Enforced at**:
  - `bin/accelerator` — `[[ -b "${lock_dir}" ]] && return 0`
  - `bin/accelerator` — `[[ -c "${lock_dir}" ]]`
- **Pinned by**: `tests/integration/entrypoint/test_accelerator_entrypoint.py::test_a_device_node_at_the_lock_path_is_unusable`

### D2: Keep the live-owner scenario at twenty live-owner polls

- **Decided in**: plan (coordinator, 2026-12-27)
- **Status**: superseded by D14
- **Alternatives**: a shorter live-owner stretch to cut the test's
  hook runs and wall time on macOS
- **Why**: the work item specifies twenty, which puts the no-reset
  count well past the limit of 5 on both sides of the owner.
- **Cost**: about 196 hook runs, each a Python start, in one test:
  about 51 s on the PR's macOS CI run, bounded by a 180 s timeout,
  which made the entrypoint lane 93 s slower; D14 removes this cost.
- **Enforced at**: replaced by three live-owner polls (see D14)
- **Pinned by**: `tests/integration/entrypoint/test_accelerator_entrypoint.py::test_a_live_owner_resets_the_lock_wait`

### D3: Do not gate code-running seams behind the dev-launcher marker

- **Decided in**: plan (coordinator, 2026-12-27)
- **Status**: active
- **Alternatives**: honour `ACCELERATOR_LOCK_SEAM` (and the downloader
  seam) only when the dev-launcher marker is present
- **Why**: the bootstrap's environment already grants code execution
  through `BASH_ENV` and `PATH`, as the security lens found, so a gate
  would add a guardrail without removing any capability.
- **Cost**: the shipped launcher honours the seam variable wherever it
  is set.
- **Enforced at**: `bin/accelerator` — `# beyond what control of BASH_ENV or PATH already does.`
- **Pinned by**: no test; the seam is honoured wherever the variable is
  set, as every seam test relies on

### D4: Choose the lock seam once at startup, and only when non-empty

- **Decided in**: plan
- **Status**: active
- **Alternatives**: test the variable at every hook point; select on
  `${ACCELERATOR_LOCK_SEAM+set}`
- **Why**: chosen once like `fetch`, an unset seam costs a call to `:`;
  an empty variable would otherwise print "command not found" on every
  poll.
- **Cost**: none beyond one more function defined at startup.
- **Enforced at**: `bin/accelerator` — `if [[ -n "${ACCELERATOR_LOCK_SEAM:-}" ]]; then`
- **Pinned by**: `tests/integration/entrypoint/test_accelerator_entrypoint.py::test_without_a_lock_seam_a_waiting_bootstrap_is_unchanged`

### D5: Keep the seam off the launcher's stdin and stdout

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let the seam inherit the bootstrap's streams
- **Why**: the launcher reads the hook payload from stdin, and hooks and
  `!` preprocessor sites consume stdout.
- **Cost**: a seam's own output lands on stderr.
- **Enforced at**: `bin/accelerator` — `lock_seam() { "${ACCELERATOR_LOCK_SEAM}" "$1" </dev/null >&2; }`
- **Pinned by**: no test

### D6: Make the unusable-lock check a named function with a hook before each observation

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the inline `[[ ]]` compound and test only
  through the stress harness
- **Why**: nothing can run between the tests of one `[[ ]]` compound, so
  only separate, hooked observations let a test drive each interleaving
  deterministically.
- **Cost**: the shipped launcher carries a test hook in its wait loop.
- **Enforced at**:
  - `bin/accelerator` — `lock_path_is_unusable() {`
  - `bin/accelerator` — `		lock_seam 0`
- **Pinned by**: `tests/integration/entrypoint/test_accelerator_entrypoint.py::test_the_lock_seam_reaches_the_last_declared_observation`

### D7: Pin the removal misread as a known defect until the fix lands

- **Decided in**: plan
- **Status**: superseded by D11
- **Alternatives**: mark the case `xfail`; leave it out until the fix
- **Why**: asserting the misread proves the seam test can see the race
  before the fix flips it.
- **Cost**: the refactor's commit asserts a defect, so it and the fix
  must land in one PR.
- **Enforced at**: removed with the fix; the misread is no longer
  expected (see D11)
- **Pinned by**: `tests/integration/entrypoint/test_accelerator_entrypoint.py::test_a_lock_removed_mid_check`

### D8: Play seam scenarios from a stdlib-only module run as `python -S`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a shell seam script interpreting rule strings
- **Why**: one module owns the scenario format, typed and linted, and
  skipping `site` start-up keeps the live-owner test's 77 hook runs
  well inside the seam tests' 60 s timeout.
- **Cost**: a Python start per hook run; a stub that cannot start Python
  is caught by a self-check at setup.
- **Enforced at**: `tests/integration/support/lock_seam.py` — `f"exec {shlex.quote(sys.executable)} -S "`
- **Pinned by**: `tests/integration/support/lock_seam.py::LockSeam._check_the_stub_starts`

### D9: Count a symlink left at the lock path as a lock left behind

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `Path.exists`, which follows the link
- **Why**: a dangling symlink left at the lock path would block every
  later bootstrap, so a waiting-and-succeeding run must leave nothing
  there at all.
- **Cost**: none.
- **Enforced at**: `tests/integration/entrypoint/test_accelerator_entrypoint.py` — `assert not os.path.lexists(lock), context`
- **Pinned by**: every seam test that asserts a bootstrap waited and
  succeeded

### D10: Classify the lock path only by positive observations, `-L` first

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - keep `-e` and `-d`, reordered (mirrors the window onto a
    competitor's `mkdir`)
  - treat an observed non-directory as transient and retry
- **Why**: each positive observation is false for a directory and for a
  missing path, so no interleaving of release, reclaim or `mkdir` can
  make a lock directory read as unusable; `-L` first means the
  link-following tests only ever see a real path.
- **Cost**: up to six `stat`s per poll instead of three, on the cold
  path only; a non-directory of a kind outside the six would wait out
  the budget.
- **Enforced at**:
  - `bin/accelerator` — `[[ -L "${lock_dir}" ]] && return 0`
  - `bin/accelerator` — `[[ -f "${lock_dir}" ]] && return 0`
  - `tests/integration/entrypoint/test_accelerator_entrypoint.py` — `_POSITIVE_OBSERVATION = re.compile(`
- **Pinned by**:
  - `tests/integration/entrypoint/test_accelerator_entrypoint.py::test_every_observation_of_the_unusable_lock_check_is_hooked`
  - `tests/integration/entrypoint/test_accelerator_entrypoint.py::test_a_lock_removed_mid_check`
  - `tests/integration/entrypoint/test_accelerator_entrypoint.py::test_a_lock_created_mid_check`

### D11: Require every mid-check scenario to reach its observation and succeed

- **Decided in**: plan
- **Status**: active
- **Supersedes**: D7
- **Alternatives**: keep skipping an unreached observation
- **Why**: the fixed check has no early exit for a directory or a
  missing path, so an unreached hook can only mean a regression.
- **Cost**: none.
- **Enforced at**: `tests/integration/entrypoint/test_accelerator_entrypoint.py` — `def _assert_reached(seam: LockSeam, observation: int) -> None:`
- **Pinned by**:
  - `tests/integration/entrypoint/test_accelerator_entrypoint.py::test_a_lock_removed_mid_check`
  - `tests/integration/entrypoint/test_accelerator_entrypoint.py::test_a_lock_created_mid_check`

### D12: Hand the device-node test's check and lock path to bash through its environment

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: interpolate the extracted function and the device
  path into the `bash -c` script
- **Why**: the script stays a fixed string, so nothing in the function
  text or the path needs quoting, and the check reads `lock_dir` exactly
  as the bootstrap sets it.
- **Cost**: the test relies on bash importing an environment variable
  named `lock_dir` as a shell variable.
- **Enforced at**: `tests/integration/entrypoint/test_accelerator_entrypoint.py` — `"CHECK": _bootstrap_function("lock_path_is_unusable"),`
- **Pinned by**: `tests/integration/entrypoint/test_accelerator_entrypoint.py::test_a_device_node_at_the_lock_path_is_unusable`

### D13: Take a block device only from an entry that is one without following links

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `Path.stat`, which follows a symlink under `/dev`
- **Why**: a symlink to a block device would be caught by `-L`, so the
  block-device case would pass even with `-b` dropped.
- **Cost**: none.
- **Enforced at**: `tests/integration/entrypoint/test_accelerator_entrypoint.py` — `if stat.S_ISBLK(entry.lstat().st_mode):`
- **Pinned by**: the `-b` mutation check, which fails the block-device case

### D14: Cut the live-owner scenario to three live-owner polls

- **Decided in**: plan (the user's decision of 2026-12-27)
- **Status**: active
- **Supersedes**: D2
- **Alternatives**: keep twenty live-owner polls under a 180 s timeout
- **Why**: twenty took about 51 s on macOS CI and made the entrypoint
  lane 93 s slower. The no-reset count passes the limit of 5 on the
  empty-pid polls either side of the owner alone, so three live-owner
  polls still prove the reset: replacing `waited=0` with `:` fails the
  test with "timed out".
- **Cost**: 11 failed attempts and about 77 hook runs instead of 28 and
  196; the test needs no timeout of its own.
- **Enforced at**: `tests/integration/entrypoint/test_accelerator_entrypoint.py` — `live_owner_attempts = 3`
- **Pinned by**: `tests/integration/entrypoint/test_accelerator_entrypoint.py::test_a_live_owner_resets_the_lock_wait`
