---
type: "plan"
id: "2026-12-27-draft-gtwq46-stop-acquire-lock-misreading-a-released-lock"
title: "Stop acquire_lock Reading a Just-Released Lock as Unusable Implementation Plan"
date: "2026-12-27T16:22:03+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:draft-gtwq46"
parent: "work-item:draft-gtwq46"
derived_from: ["codebase-research:2026-12-27-draft-gtwq46-acquire-lock-classification-race"]
tags: ["build-system", "ci", "flakes", "bootstrap", "bash-3.2", "macos"]
revision: "d1842c4d4a55463b59129fb7e7c0cb475a62b4f6"
repository: "accelerator"
last_updated: "2026-12-27T16:22:03+00:00"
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
observations (`-L`, `-f`, `-p`, `-S`) never misreads (0 in 1,148,395).

This plan first makes the unusable-lock check a named function whose
every path observation is preceded by a test hook (the *seam*), and pins
today's behaviour, including the misread, with deterministic seam tests.
It then replaces the check with positive path observations, flipping the
pinned misread to a pass.

## Current State Analysis

- `acquire_lock` is at `bin/accelerator:376-411`. The unusable-lock check
  is inline at lines 389-392; the live-owner reset (399), dead-owner
  reclaim (400-402) and empty-pid advance (404-407) follow it.
- `release_lock` (359-364) and the reclaim arm both remove the lock with
  `rm -f pid; rmdir`. Either `rmdir` landing between the `-e` and `-d`
  `stat`s produces the misread.
- The check is a single `[[ ]]` compound: no hook can run between its
  tests, so a deterministic test needs each observation to be its own
  shell step.
- Test seams are documented in the header comment at
  `bin/accelerator:19-21` (`ACCELERATOR_UNAME_S/_M`,
  `ACCELERATOR_BOOTSTRAP_DOWNLOADER`, `ACCELERATOR_LOCK_MAX_WAIT`).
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
  explicit environment plus `extra_env`. Executable test helpers follow
  the downloader's pattern: a `#!/usr/bin/env python3` source string
  written to `tmp_path` and made executable (`write_downloader`, line 133).
- The lock path is `root / f"bin/.accelerator-lock-{host_platform}"`.

## Desired End State

- `bin/accelerator` has a function `lock_path_is_unusable` made only of
  single positive path observations of `${lock_dir}` (`-L`, `-f`, `-p`,
  `-S`), each preceded by `lock_seam <k>`; `acquire_lock` calls
  `lock_seam 0` after a failed `mkdir` and then the function, and makes
  no `-e` or `-d` test of the lock path.
- With `ACCELERATOR_LOCK_SEAM` unset or empty, `lock_seam` does nothing.
- Seam tests show a lock directory removed or created in any gap of the
  check never yields "cannot create the launcher cache lock"; six kinds
  of non-directory still fail fast; the live-owner reset is pinned
  directly.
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
- `kill -0` on the pytest process's own pid is a reliable live owner,
  with no child process to reap.
- A seam check run with an unset or empty variable must not run anything,
  or an empty `ACCELERATOR_LOCK_SEAM` would print "command not found" on
  every poll.

## What We're NOT Doing

- Redesigning the `mkdir`-plus-pid-file lock, `claim_lock`, the timeout
  message or the cold-path cache probe (`require_exec_capable_cache`).
- Fixing the accepted residual that a dead-owner reclaim can remove a
  newer owner's lock (research, "Open Questions").
- Treating an observed non-directory as transient, or classifying by
  `mkdir`'s error text (ruled out in the work item's Technical Notes).
- Detecting device nodes (`-b`, `-c`); one at the lock path now waits out
  the budget and reports "timed out", which is acceptable because
  creating one needs root.
- Investigating Linux, or running repeated CI experiments; post-merge
  monitoring belongs to PP-1024.
- Committing the stress harness; it is a verification tool kept in the
  scratchpad and recorded in the PR description.

## Implementation Approach

Two mergeable phases and a verification phase, test-first throughout:

1. Pin current behaviour: add fail-fast cases for the remaining
   non-directory kinds, then introduce the seam via a
   behaviour-preserving refactor driven by a failing seam test, and pin
   the misread at the gap between `-e` and `-d`.
2. Fix: flip the pinned misread and add the static check test (red),
   then rewrite the check as positive observations (green).
3. Verify: stress harness numbers, bare `mise run`, macOS CI.

## Phase 1: Pin the Lock's Behaviour and Add the Seam

### Overview

No behaviour change. Two commits: the fail-fast cases, then the seam,
the refactor and the seam tests. At the end of the phase every
entrypoint test passes against the refactored pre-fix code, with the
misread asserted as today's outcome.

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
        _plant_regular_file,
        _plant_fifo,
        _plant_socket,
        _plant_symlink_to_directory,
        _plant_symlink_to_regular_file,
        _plant_dangling_symlink,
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
pytest's `tmp_path` exceeds it. `socket` is a new import.

TDD note: these pass against the pre-fix code (they pin behaviour the
fix must keep). Before committing, temporarily delete the unusable-lock
check from `bin/accelerator`, confirm every case fails (with "timed out"
or a run past 5 s), then restore it.

#### 2. The seam test harness (commit 2, red first)

**File**: `tests/integration/entrypoint/test_accelerator_entrypoint.py`
**Changes**: a seam executable and a small scenario vocabulary.

The seam is a `#!/usr/bin/env python3` source string written into
`tmp_path` and made executable, like the downloader. On each run it:

1. appends its hook index (`sys.argv[1]`) to the marker file named by
   `LOCK_SEAM_MARKER`;
2. counts the current poll as the number of `0` entries in the marker;
3. reads the scenario from the JSON file named by `LOCK_SEAM_SCENARIO`
   and performs each rule whose trigger matches, recording fired rules
   in a sibling state file so a rule fires once.

Rule triggers:

- `{"poll": n, "index": i}` — hook index `i` during poll `n`;
- `{"first_index": i}` — the first run with hook index `i` (a gap's
  hook run);
- `{"polls_after": "<rule name>", "polls": n}` — hook index 0 of the
  `n`-th poll after the poll in which the named rule fired.

Rule actions, all on the lock path named by `LOCK_SEAM_LOCK`:

- `release` — `rm -f pid` then `rmdir`, as `release_lock` does;
- `create_unowned` — `mkdir` plus an empty `pid` file;
- `own` — write the live owner pid named in the scenario into `pid`;
- `disown` — truncate `pid` to empty.

Python helpers in the test module:

- `_LockSeam` — writes the executable and the scenario, returns the
  `extra_env` (`ACCELERATOR_LOCK_SEAM`, `LOCK_SEAM_MARKER`,
  `LOCK_SEAM_SCENARIO`, `LOCK_SEAM_LOCK`), and reads back the hook
  indices (`hook_indices()`, `reached_gap(g)` meaning hook index `g + 1`
  appears, `highest_hook_index()`).
- `_UNUSABLE_LOCK_CHECK_OBSERVATIONS = 3` — the declared observation
  count of the version under test; gaps are `range(1, count)`.
- `_assert_bootstrap_waited_and_succeeded(result, lock)` — exit 0, lock
  path absent afterwards, output free of "cannot create the launcher
  cache lock" and "timed out".

The live owner throughout is the pytest process (`os.getpid()`).

#### 3. Seam tests (commit 2)

**File**: `tests/integration/entrypoint/test_accelerator_entrypoint.py`

- `test_the_lock_seam_precedes_every_observation_of_the_check` (plain
  run): a lock directory owned by the live owner, rule
  `release` at `{"poll": 2, "index": 0}`. Asserts the bootstrap waited
  and succeeded, and `highest_hook_index()` equals
  `_UNUSABLE_LOCK_CHECK_OBSERVATIONS`. **Red first**: with no seam in
  `bin/accelerator` the marker is never written and the live owner is
  never released, so the bootstrap waits until `run_bootstrap`'s
  timeout. Every seam test passes `timeout=30`, so a scenario that never
  fires fails rather than hangs.
- `test_without_a_lock_seam_a_waiting_bootstrap_is_unchanged`,
  parametrised over the variable unset and set to `""`: a live-owned lock
  is released by a background thread after 0.5 s; the bootstrap exits 0
  with empty stderr. Written before the seam, it passes today and must
  stay green through the green step, which pins the empty-string guard.
- `test_a_lock_removed_mid_check`: for each gap, a fresh installation with
  a live-owned lock directory, rule `release` at `{"first_index": g + 1}`.
  The test holds a mapping of today's outcome per gap,
  `_REMOVAL_MISREADS = {2}` (the gap between `-e` and `-d`): for those gaps
  it asserts a non-zero exit with "cannot create the launcher cache lock";
  every other reached gap must wait and succeed. Gaps not reached are
  skipped, and at least one gap must be reached.
- `test_a_lock_created_mid_check`: for each gap, a pre-planted empty lock
  directory; rules `release` at `{"poll": 1, "index": 0}`,
  `create_unowned` named `created` at `{"first_index": g + 1}`, and
  `release` at `{"polls_after": "created", "polls": 3}`. Every reached
  gap waits and succeeds (against the refactored pre-fix code only gap 1
  is reached: `-e` sees no path and skips `-d`).
- `test_a_live_owner_resets_the_lock_wait`: a lock directory with an
  empty `pid`, `ACCELERATOR_LOCK_MAX_WAIT=5`; rules `own` named `owned`
  at `{"poll": 5, "index": 0}`, `disown` named `disowned` at
  `{"polls_after": "owned", "polls": 20}`, `release` at
  `{"polls_after": "disowned", "polls": 3}`. Asserts exit 0 without
  "timed out". Without the reset, the four empty-pid polls before the
  owner and the four after pass the limit of 5.

Each test asserts on scenario outcomes only, never on sleeps.

#### 4. The seam and the refactor (commit 2, green)

**File**: `bin/accelerator`
**Changes**: a seam runner, the check extracted into a named function
with a hook before each observation, and the header comment's seam list
extended.

```bash
# Test seams (unset in production): ACCELERATOR_UNAME_S/_M override host
# detection; ACCELERATOR_BOOTSTRAP_DOWNLOADER injects a `downloader <url> <dest>`;
# ACCELERATOR_LOCK_MAX_WAIT caps the lock-wait iteration ceiling (default 300);
# ACCELERATOR_LOCK_SEAM names an executable run with a hook index at each
# lock-wait hook point.
```

```bash
lock_seam() {
	[[ -n "${ACCELERATOR_LOCK_SEAM:-}" ]] || return 0
	"${ACCELERATOR_LOCK_SEAM}" "$1"
}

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

This is the same decision as `[[ -L ]] || [[ -e && ! -d ]]`. The file
keeps mode 0755, and nothing here is beyond bash 3.2.

### Success Criteria:

#### Automated Verification:

- [ ] The fail-fast cases fail with the check deleted, and pass with it
      restored, before commit 1
- [ ] The plain-run seam test fails before the seam exists and passes
      after: `mise run test:integration:entrypoint --filter lock_seam`
- [ ] The lock tests pass:
      `mise run test:integration:entrypoint --filter "lock or concurrent"`
- [ ] The whole entrypoint lane passes:
      `mise run test:integration:entrypoint`
- [ ] Shell lint and format are clean: `mise run scripts:check`
- [ ] Python lint, format and types are clean:
      `mise run build-system:check`
- [ ] `bin/accelerator` is still tracked as 0755 (the surviving-shell
      checks in `mise run check` pass)

#### Manual Verification:

- [ ] `test_a_lock_removed_mid_check` fails at gap 2 with "cannot create
      the launcher cache lock" — the misread pinned as today's outcome
- [ ] Reading the refactored function shows the same decision as the
      inline compound it replaced

---

## Phase 2: Classify the Lock Path Only by Positive Observations

### Overview

One commit. Red: the tests declare four observations, the removal
misread is no longer expected, and a static test pins the check's shape.
Green: the check becomes four positive observations.

### Changes Required:

#### 1. Tests (red)

**File**: `tests/integration/entrypoint/test_accelerator_entrypoint.py`
**Changes**:

- `_UNUSABLE_LOCK_CHECK_OBSERVATIONS = 4`; the plain run now fails
  (highest index 3).
- `_REMOVAL_MISREADS` is removed, so every reached gap of the removal
  scenario must wait and succeed; gap 2 now fails against the pre-fix
  check.
- A static test,
  `test_every_observation_of_the_unusable_lock_check_is_hooked`, reads
  `_REPO_BOOTSTRAP` and:
  - extracts `lock_path_is_unusable`'s body
    (`^lock_path_is_unusable\(\) \{\n(.*?)^\}` with `re.S | re.M`);
  - asserts every `[[ … ]]` in it is a single positive observation of the
    lock path, matching `\[\[ -[LfpS] "\$\{lock_dir\}" \]\]`, with no
    `-e`, `-d`, `!` or `&&` inside the brackets;
  - asserts the line before the `k`-th observation is `lock_seam k`, for
    `k` from 1 to the declared count, and that the count of observations
    equals `_UNUSABLE_LOCK_CHECK_OBSERVATIONS`;
  - extracts `acquire_lock`'s body and asserts it contains no
    `-e "${lock_dir}"` or `-d "${lock_dir}"`, and that `lock_seam 0`
    precedes the call to `lock_path_is_unusable`.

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
	[[ -S "${lock_dir}" ]]
}
```

Each observation is false for a directory and for a missing path, so no
interleaving of release, reclaim or a competitor's `mkdir` can make a
lock directory read as unusable. `-L` runs first, so the following tests,
which follow symlinks, only ever see a real path.

### Success Criteria:

#### Automated Verification:

- [ ] Before the check changes, the plain run, removal gap 2 and the
      static test fail: `mise run test:integration:entrypoint --filter
      "lock_seam or removed_mid_check or every_observation"`
- [ ] After it changes, all lock tests pass, including the six fail-fast
      kinds, the creation scenario at all three gaps, the live-owner
      reset and the existing reclaim, empty-pid, decimal-ceiling, claim
      and concurrency tests:
      `mise run test:integration:entrypoint --filter "lock or concurrent"`
- [ ] The whole entrypoint lane passes:
      `mise run test:integration:entrypoint`
- [ ] `mise run scripts:check` and `mise run build-system:check` pass

#### Manual Verification:

- [ ] The diff to `bin/accelerator` touches only
      `lock_path_is_unusable`

---

## Phase 3: Verification

### Overview

No code. Confirm the fix under real contention and on the full suite,
and record the evidence in the PR description.

### Steps:

1. **Stress harness.** In the scratchpad, a bash script that defines a
   no-op `lock_seam` and `lock_dir`, `eval`s `lock_path_is_unusable`
   extracted with `sed -n '/^lock_path_is_unusable() {/,/^}/p'` from a
   given copy of `bin/accelerator`, starts one flipper process looping
   `mkdir "$lock_dir"; rmdir "$lock_dir"`, and runs four checker
   processes of 25,000 checks each, counting checks that report the path
   unusable. Run it with `/bin/bash` 3.2 against:
   - the Phase 1 commit's `bin/accelerator` (`jj file show -r <phase-1
     commit> bin/accelerator`) — expect misreads (a dry run of this
     harness during planning gave 317 in 100,000);
   - the Phase 2 commit's `bin/accelerator` — expect 0 in 100,000 (the
     same dry run gave 0); then a longer run of at least 1,000,000
     checks, expecting 0.
   Record per run: command, attempts, misreads, machine, `/bin/bash
   --version`, load-generating command (none) and 1-minute load average.
   The harness only creates and removes a directory at the lock path.
2. **Real lane.** Run
   `mise run test:integration:entrypoint --filter slow_downloader` a few
   times; it passes (it rarely failed locally even before the fix, so this
   confirms no regression, not the fix).
3. **Full suite.** `mise run fix && mise run check`, then bare `mise run`
   exits 0.
4. **macOS CI.** On the PR, the `test-integration` job's `macos-latest`
   leg passes, running the seam, fail-fast and live-owner tests with
   `bin/accelerator` under `/bin/bash` 3.2.

### Success Criteria:

#### Automated Verification:

- [ ] Harness: refactored pre-fix check misreads at least once in
      100,000; fixed check 0 in 100,000 and 0 in at least 1,000,000
- [ ] `mise run check` exits 0
- [ ] Bare `mise run` exits 0
- [ ] The PR's `macos-latest` and `ubuntu-latest` integration legs pass

#### Manual Verification:

- [ ] The PR description records the harness runs with the fields above
      and states that the fix's effect on the single CI failure is
      inferred, not observed

## Testing Strategy

### Unit Tests:

- None: the behaviour lives in the shell bootstrap, which the integration
  lane exercises end to end. The static shape test is the closest to a
  unit test and guards that no observation bypasses the seam.

### Integration Tests:

- Seam scenarios (plain run, removal and creation at every gap, live-owner
  reset) drive the real `acquire_lock` deterministically.
- Six non-directory kinds fail fast within 5 s with a 300-poll budget.
- Existing reclaim, empty-pid, decimal-ceiling, claim and concurrency
  tests stay green.

### Manual Testing Steps:

1. Run the stress harness against both commits and compare counts.
2. Read the final `lock_path_is_unusable` against the static test's
   rules.

## Performance Considerations

Production cost is one `[[ -n ]]` per hook point per poll, plus at most
four `stat`s instead of three; negligible beside the `mkdir` and `cat`
forks each 0.1 s poll already makes. The seam tests cost about a
quarter-second per poll (a Python start per hook run); the longest, the
live-owner reset, runs about 29 polls.

## Migration Notes

None. The lock's on-disk form and messages are unchanged.

## References

- Work item: `meta/work/drafts/draft-gtwq46-stop-acquire-lock-reading-a-just-released-lock-as-unusable.md`
- Research: `meta/research/codebase/2026-12-27-draft-gtwq46-acquire-lock-classification-race.md`
- Work item review: `meta/reviews/work/draft-gtwq46-stop-acquire-lock-reading-a-just-released-lock-as-unusable-review-1.md`
- Origin of the check: `meta/plans/2026-08-21-PP-720-classify-lock-mkdir-failures.md`
- Code: `bin/accelerator:356-411`
- Tests: `tests/integration/entrypoint/test_accelerator_entrypoint.py:261-395, 784-868`
- Executable test-helper pattern: `tests/integration/support/installation.py:78-136`
