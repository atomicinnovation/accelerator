---
type: "plan"
id: "2026-12-22-PP-1052-count-a-topped-up-attempt-once"
title: "Count a Topped-Up Attempt Once Implementation Plan"
date: "2026-12-22T00:21:35+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1052"
parent: "work-item:PP-1052"
derived_from: ["codebase-research:2026-12-22-PP-1052-count-a-topped-up-attempt-once"]
relates_to: ["work-item:PP-1015", "work-item:PP-1043"]
tags: ["build-system", "ci", "experiments", "jj"]
revision: "b2a4242cc44bf6ccd319db92e080862f0edcb55f"
repository: "accelerator"
last_updated: "2026-12-22T00:36:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Count a Topped-Up Attempt Once Implementation Plan

## Overview

The experiment harness reads an arm's history from jj bookmarks and builds
one attempt per bookmark name it finds on an attempt's commit, whichever
remote the bookmark is on. A top-up whose commit is also named on jj's `git`
remote is therefore counted twice, so `ci-experiment:runs` lists it twice
and `ci-experiment:push` plans a later top-up one repetition short. This
plan makes the history read identify an attempt by its branch on `origin`
alone, and proves it with real-jj tests, including the `runs` and dry-run
top-up paths over a real repository.

## Current State Analysis

- `JjExperimentRepository.history` (`tasks/ci_experiment/vcs.py:193-218`)
  selects commits with
  `remote_bookmarks(glob:"<pattern>", remote=exact:"origin")`, which is
  right, then lists each selected commit's names with
  `remote_bookmarks.map(|b| b.name())`, which takes the names on every
  remote and drops which remote each came from. The comprehension builds
  one `PushedAttempt` per name under the arm's prefix and never
  deduplicates.
- `ArmHistory` (`tasks/ci_experiment/history.py:96-183`), `runs_with`
  (`tasks/ci_experiment/commands.py:382-407`) and `_history_of`
  (`tasks/ci_experiment/push.py:469-475`) take the history as given, so
  they are corrected by the same change and need none of their own.
- The real-jj tests in `tests/unit/tasks/ci_experiment/test_vcs.py` build
  their repository with a private `Experiment` fixture (`:75-147`) and
  never create a `@git` or third-remote bookmark. The `runs` test
  (`test_commands.py:362-442`) and the dry-run top-up test
  (`test_push.py:989-1020`) use `push_world.FakeRepository`, which keys
  attempts by branch and so cannot repeat one.
- `push_experiment` calls `ports.revisions.origin()`
  (`push.py:231-241`) to name the push lock, and
  `JjExperimentRepository.origin()` (`vcs.py:139-144`) accepts only a
  github.com URL, so a real repository whose `origin` is a local bare
  repository cannot reach the dry-run planning.
- `test_commands.py` imports the private `_generated` workflow helper from
  `test_push.py`, and `push_world.FakeRepository.__init__` holds the
  experiment's base files inline (`push_world.py:127-142`).

## Desired End State

- `history()` lists the attempt names on `origin` only, built from the
  existing `ORIGIN` constant, so the revset that selects commits and the
  template that names their attempts agree on what "on origin" means.
- Each pushed attempt appears once in its arm's history however many
  remotes bookmark its name, and no bookmark on another remote adds an
  attempt.
- Over the live run's state, `ci-experiment:runs` lists `candidate/2` once
  and reports 6 landed candidate repetitions, and a dry-run top-up to 7
  plans attempt 3 carrying repetition 7 only.
- One shared test module holds the real-jj experiment repository, used by
  `test_vcs.py`, the `runs` test and the push test.

Verify with `mise run test:unit:tasks`, `mise run build-system:check` and
finally `mise run`.

### Key Discoveries:

- The fix filters the template to `b.remote() == "origin"`. In a scratch
  non-colocated repository (jj 0.43) with `candidate/2` on `@origin`,
  `@git` and `@third` and `candidate/3` on `@git`, all on one commit, the
  current template gives
  `candidate/2 candidate/2 candidate/2 candidate/3` and the filtered one
  gives `candidate/2`.
- The local recipe (`jj bookmark create <names> -r <commit>`,
  `jj git export`, `jj bookmark delete exact:<name>…`) recreates the live
  state: `jj bookmark list --all-remotes` shows the name `(deleted)` with
  `@git` and `@origin`. A later `jj git export` erases earlier `@git`
  bookmarks whose local bookmark is deleted, so every `@git` name of a
  test is left in one pass. `history()`'s own fetch, and later pushes of
  other attempts, leave the state intact.
- The template
  `local_bookmarks.map(|b| b.name()).join(" ") ++ "|" ++
  remote_bookmarks.map(|b| b.name() ++ "@" ++ b.remote()).join(" ")`
  shows a built state in full: in the scratch repository the recipe's
  commit has no local bookmark and
  `…/candidate/2@git …/candidate/2@origin …/candidate/2@third
  …/candidate/3@git`.
- A git `url.<path>.insteadOf` rewrite cannot carry the dry-run test past
  `origin()`: jj 0.43 applies the rewrite when it lists remotes (see D1).

## What We're NOT Doing

- Changing how `push_attempts` forgets its bookmarks, or trying to stop
  `@git` bookmarks arising.
- Removing the stray `ci-experiment/aa3-check-cli/candidate/2@git`
  bookmark from the live repository.
- Correcting the PP-1014 ledger entry's account of the cause (PP-1015's
  change `swkltvus` owns it).
- Deduplicating attempts downstream in `ArmHistory`, `runs_with` or
  `_history_of`.
- Changing `JjExperimentRepository.origin()` or any production seam for
  testability.
- Making `PushedAttempts` refuse a repeated branch. A fail-loud invariant
  there would guard every adapter, but it is a separate change to the
  domain model.

## Implementation Approach

First move the real-jj experiment repository out of `test_vcs.py` into a
shared test module, with no change in behaviour, so the history tests and
the cross-boundary `runs` and push tests build their state the same way.
Then, test first, write every failing acceptance test (each asserting the
bookmark state it built before and after reading the history), watch each
fail for the expected reason, and make them pass with the one template
change in `vcs.py`.

## Phase 1: Share the Real-jj Experiment Repository

### Overview

A pure test refactor: the suite is green before and after. In
`test_vcs.py` no test name, set-up step or assertion changes; the only
edits inside test bodies are the new names of the moved helpers they call.
That is what the work item's "still passes unchanged" holds this phase
to.

### Changes Required:

#### 1. Shared module for the real-jj experiment

**File**: `tests/unit/tasks/ci_experiment/jj_experiment.py` (new; no
`__init__.py`, as the suite uses pytest importlib mode)
**Changes**: Move `PIPELINE`, `GATE`, `SLUG`, `_workflow`, `_run` and the
`Experiment` class out of `test_vcs.py` unchanged, except that
`Experiment.__init__` takes the files of its base and candidate commits,
defaulting to the toy files `test_vcs.py` uses today:

```python
TOY_BASE_FILES = {
    PIPELINE: "jobs: {}\n",
    GATE: "gate = 1\n",
    "src/code.txt": "original\n",
}
TOY_CANDIDATE_FILES = {"src/code.txt": "changed\n"}


class Experiment:
    def __init__(
        self,
        tmp_path: Path,
        *,
        base_files: Mapping[str, str] = TOY_BASE_FILES,
        candidate_files: Mapping[str, str] = TOY_CANDIDATE_FILES,
    ) -> None:
        ...
```

Give the moved helpers public names where another module now uses them
(`run` for `_run`, `toy_workflow` for `_workflow`).

**File**: `tests/unit/tasks/ci_experiment/test_vcs.py`
**Changes**: Import `Experiment`, `SLUG` and the helpers from
`jj_experiment`; keep the `experiment` fixture (`isolate` then
`Experiment(tmp_path)`) here. Only imports and the removed definitions
change; every test function stays as it is apart from the renamed helpers
it calls.

#### 2. Shared experiment files and generated workflows

**File**: `tests/unit/tasks/ci_experiment/push_world.py`
**Changes**: Extract the base files `FakeRepository.__init__` builds into
`experiment_base_files()` and the candidate's overlay into
`experiment_candidate_files()`, and have `FakeRepository` use them. Move
`_generated` from `test_push.py` here as `generated_workflow`.

**Files**: `tests/unit/tasks/ci_experiment/test_push.py`,
`tests/unit/tasks/ci_experiment/test_commands.py`
**Changes**: Import `generated_workflow` from `push_world` in place of
`test_push._generated`.

### Success Criteria:

#### Automated Verification:

- [x] The moved and touched suites pass:
      `mise run test:unit:tasks --filter "test_vcs or test_push or test_commands"`
- [x] All task unit tests pass: `mise run test:unit:tasks`
- [x] Format, lint and types pass: `mise run build-system:check`

#### Manual Verification:

- [x] `jj diff --git tests/unit/tasks/ci_experiment/test_vcs.py` shows
      only imports, the removed definitions and renamed helper calls; no
      assertion, set-up step or test name changed
- [x] `test_vcs.py` no longer defines `Experiment`, `_workflow` or `_run`,
      `test_push.py` no longer defines `_generated`, and `test_commands.py`
      no longer imports from `test_push` (the unrelated `_generated`
      helpers in `test_generator.py` and `test_run_plan.py` stay)

---

## Phase 2: Identify an Attempt by Its Branch on Origin

### Overview

Write each acceptance criterion's test first and see it fail on the
current code for the stated reason, then fix the history read.

### Changes Required:

#### 1. Bookmark-state helpers on `Experiment`

**File**: `tests/unit/tasks/ci_experiment/jj_experiment.py`
**Changes**: Add the helpers the first red test needs, then the others as
each later test asks for them:

```python
    def leave_on_git(
        self, commit: str, *branches: ExperimentBranch
    ) -> None:
        names = [branch.name for branch in branches]
        self.jj("bookmark", "create", *names, "-r", commit)
        self.jj("git", "export")
        self.jj("bookmark", "delete", *(f"exact:{name}" for name in names))

    def add_remote(self, name: str) -> None:
        remote = self.tmp_path / f"{name}.git"
        run(["git", "init", "--quiet", "--bare", str(remote)], self.tmp_path)
        self.jj("git", "remote", "add", name, str(remote))

    def push_to(
        self, commit: str, branch: ExperimentBranch, *, remote: str
    ) -> None:
        self.jj(
            "git", "push", "--remote", remote,
            "--named", f"{branch.name}={commit}",
        )
        self.jj("bookmark", "forget", f"exact:{branch.name}")

    def bookmarks_on(self, commit: str) -> BookmarksOn:
        ...
```

`BookmarksOn` is a small frozen dataclass of `local: frozenset[str]` and
`remote: frozenset[str]` (each remote one spelt `<name>@<remote>`, as jj
itself spells it, so an expected state reads like `jj bookmark list
--all-remotes`), read with the template in Key Discoveries. Every helper
takes the commit first, then what is placed on it. `bookmarks_on`
partitions the line on `|` and splits each side on whitespace with
`str.split()`, so the empty local side the recipe leaves reads as `frozenset()`, not `{""}`.
`leave_on_git` takes every name in one call because a second export would
erase the first's `@git` bookmarks. `push_to` mirrors the harness: it
pushes, then forgets the local bookmark. Since `forget` also removes a
name's `@git` bookmark, a test leaves a name on `git` last, after every
push of that name.

#### 2. History tests (red)

**File**: `tests/unit/tasks/ci_experiment/test_vcs.py`
**Changes**: Beside the existing history tests, each pushing candidate
attempt 1 (reps 1-5) and attempt 2 (reps 6-7, `tree_from` attempt 1's
commit) with `experiment.repository.push_attempts`, as
`test_history_reads_pushed_attempts_with_their_plans_and_records` does,
then building its state, asserting `experiment.bookmarks_on(...)` equals
exactly the state built, reading
`experiment.repository.history(SLUG, Arm.CANDIDATE)`, and asserting the
same `bookmarks_on(...)` state again after the read. The second assertion
catches a jj whose fetch inside `history()` erased the state, which would
otherwise leave the test green without testing anything:

- `test_an_attempt_also_named_on_git_is_read_once`: leave attempt 2 on
  `git`; expect attempt numbers `[1, 2]` (fails today with `[1, 2, 2]`).
- `test_an_attempt_named_on_every_remote_is_read_once`: add remote
  `third`, push attempt 2's commit to it, then leave attempt 2 on `git`;
  expect `[1, 2]` (fails today with `[1, 2, 2, 2]`).
- `test_another_attempts_name_on_git_adds_no_attempt`: leave
  `candidate/3` on `git` on attempt 2's commit, with no push of it;
  expect `[1, 2]` and no `candidate/3` (fails today with `[1, 2, 3]`).
- `test_attempts_off_origin_are_not_in_the_history`: make two more
  commits with `experiment.local.commit(...)` (each on top of the working
  copy, so the second is a child of the first), leave `candidate/3` on
  `git` on the first, and push `candidate/4` to `third` only on the
  second; assert each commit's state separately and expect `[1, 2]`. This
  guards behaviour the current code has, and passes before and after the
  fix.

Run them and confirm the first three fail with exactly the repeated or
added attempt numbers above, not an error in building the state.

#### 3. The live run's state over a real repository

**File**: `tests/unit/tasks/ci_experiment/jj_experiment.py`
**Changes**: Let `Experiment` build its repository from a given type and
its attempts' workflows from a given maker, both defaulting to what the
history tests use, so the builder below goes through `experiment.repository`
and `experiment.attempt(...)` rather than a second repository or
hand-built `AttemptCommit`s:

```python
WorkflowMaker = Callable[[ExperimentBranch, int, int], str]


class Experiment:
    def __init__(
        self,
        tmp_path: Path,
        *,
        base_files: Mapping[str, str] = TOY_BASE_FILES,
        candidate_files: Mapping[str, str] = TOY_CANDIDATE_FILES,
        repository_type: type[JjExperimentRepository] = (
            JjExperimentRepository
        ),
        workflow_of: WorkflowMaker = toy_workflow_of,
    ) -> None:
        ...
```

`toy_workflow_of(branch, first, last)` returns
`toy_workflow(first, last, arm=branch.arm)`, so `Experiment.attempt` and
every existing history test behave as before. `Experiment` also exposes
the slug its attempts are pushed under as `slug` and builds their branches
with `branch(arm, attempt)`, which `attempt(...)` uses, so nothing else
holds a second copy of the slug. Then add the stand-in
repository and a builder of the live run's state that the `runs` and push
tests share:

```python
class LocalOriginStandingInForGitHub(JjExperimentRepository):
    @override
    def origin(self) -> GitHubRepository:
        return GITHUB_REPOSITORY


@dataclasses.dataclass(frozen=True)
class ToppedUpArm:
    experiment: Experiment
    world: World

    @property
    def slug(self) -> str:
        return self.experiment.slug

    def ports(self) -> ExperimentPorts:
        return dataclasses.replace(
            self.world.ports(),
            revisions=self.experiment.repository,
            attempt_branches=self.experiment.repository,
        )

    def branch(self, attempt: int) -> ExperimentBranch:
        return self.experiment.branch(Arm.CANDIDATE, attempt)


def a_top_up_also_named_on_git(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> ToppedUpArm:
    ...
```

The builder isolates the environment, builds an `Experiment` from
`experiment_base_files()` and `experiment_candidate_files()` with
`repository_type=LocalOriginStandingInForGitHub` and a `workflow_of` that
calls `generated_workflow(branch, first, last,
pipeline=candidate_pipeline())`, pushes candidate attempt 1 (reps 1-5)
and attempt 2 (reps 6-6, `tree_from` attempt 1's commit) with
`experiment.repository.push_attempts`, leaves attempt 2 on `git`, asserts
that state with `bookmarks_on`, and records a completed, successful run
for each attempt on a `World`'s `FakeGitHub`
(`world.github.start_run(branch.name, commit, status="completed",
conclusion="success")`). A completed, successful run is classed as gate
passed without its jobs being read, so no gate job is recorded. The
builder records a run for every attempt it pushes, so no standing ever
depends on the real committer time against the `World`'s fixed clock.
Both tests take their ports from `topped_up.ports()` and their slug and
branches from `topped_up`, never from a module-level `SLUG`:
`test_push.py`'s own `SLUG` is `"aa-check-cli"`, the shared experiment's
is `"aa-check"`.

#### 4. `runs` and dry-run top-up tests (red)

**File**: `tests/unit/tasks/ci_experiment/test_commands.py`
**Changes**: `test_runs_lists_a_top_up_also_named_on_git_once`, with its
imports inside the test as elsewhere in the module, calls
`runs_with(topped_up.slug, attempt_branches=ports.attempt_branches,
run_tracker=ports.run_tracker, now=ports.now)` with
`ports = topped_up.ports()`, asserts the whole output, then re-asserts the
built bookmark state:

```python
assert lines == [
    "ci-experiment/aa-check/candidate/1 reps 1-5 1001 completed success",
    "ci-experiment/aa-check/candidate/2 reps 6-6 1002 completed success",
    "baseline: 0 landed repetitions",
    "candidate: 6 landed repetitions",
]
```

It fails today with `candidate/2` on two lines and 7 landed repetitions.

**File**: `tests/unit/tasks/ci_experiment/test_push.py`
**Changes**: `test_a_top_up_also_named_on_git_is_counted_once_in_planning`
calls `push_experiment(ExperimentRequest(slug=topped_up.slug,
arms=(Arm.CANDIDATE,), repetitions=7, dry_run=True), topped_up.ports())`
and asserts the plan exactly:

```python
assert isinstance(outcome, WouldPush)
(attempt,) = outcome.attempts
assert attempt.branch == topped_up.branch(3)
assert plan_of(attempt).repetitions == RepetitionRange(7, 7)
```

then re-asserts the built bookmark state. It fails today with
`NothingToPush`. The test goes through `push_experiment`, never the
private `_push_step`.

Confirm both fail for those reasons, and not on admission, the guard or
the settings read.

#### 5. Read only the attempt names on origin (green)

**File**: `tasks/ci_experiment/vcs.py`
**Changes**: In `history()`, list only the names of bookmarks on
`ORIGIN`:

```python
_ATTEMPT_NAMES_ON_ORIGIN = (
    f'remote_bookmarks.filter(|b| b.remote() == "{ORIGIN}")'
    ".map(|b| b.name())"
)
```

and use it in the template in place of
`remote_bookmarks.map(|b| b.name())`. Then refactor with the tests green:
name the comprehension's variables for what they now hold (the names on
origin), and give the selecting revset a name beside the naming fragment
(e.g. `_bookmarked_on_origin(matcher)`, taking `glob:"<pattern>"` or
`exact:"<name>"`), used by both `history()` and `_is_on_origin`, so every
spelling of "on origin" in the adapter is one rule built from `ORIGIN`.

### Success Criteria:

#### Automated Verification:

- [x] Before the fix, the five new failing tests fail as stated and the
      guard test passes:
      `mise run test:unit:tasks --filter "named_on_git or named_on_every_remote or name_on_git or off_origin"`
- [x] After the fix, they all pass with the same command
- [x] Every existing `test_vcs.py` test still passes:
      `mise run test:unit:tasks --filter test_vcs`
- [x] All task unit tests pass: `mise run test:unit:tasks`
- [x] Format, lint and types pass: `mise run build-system:check`
- [ ] The full local CI mirror exits 0: `mise run`
      (left unticked: every dependency of the default task but
      `docs:audit:check` exits 0 in one run; `docs:audit:check` fails
      only on the parse5 advisory GHSA-wp8c-jm64-5g84, fixed in PP-1053;
      re-verify with a bare `mise run` once PP-1053 merges)

#### Manual Verification:

- [x] Just before the check, re-confirm the live state from this
      workspace:
      `jj bookmark list --all-remotes 'glob:ci-experiment/aa3-check-cli/*'`
      still shows `candidate/2 (deleted)` with `@git` and `@origin` on
      `2165cfae`. If it does not, record the check as not applicable
      rather than passed, and stop here.
- [x] If it does, `mise run ci-experiment:runs -- --slug aa3-check-cli`
      lists `ci-experiment/aa3-check-cli/candidate/2` on one line and
      reports `candidate: 6 landed repetitions`
- [x] Leave the stray `candidate/2@git` bookmark in place
      (left alone by this work; after the live check, another
      workspace's `import git refs`, operation `b097fd8b97ae`, erased it)

---

## Testing Strategy

### Unit Tests:

- History read over real jj: an attempt named on `origin` and `git`, on
  `origin`, `git` and a third remote, a different attempt's name on `git`
  on a pushed commit, and names off `origin` entirely.
- Each test asserts the bookmark state it built before and after reading
  the history, so a change in jj's behaviour, including in the read's own
  fetch, fails the test rather than emptying it.

### Integration Tests:

- `runs_with` and `push_experiment` (dry run) over a real
  `JjExperimentRepository` and the `FakeGitHub`, the only pairing that can
  show the bug, since the in-memory `FakeRepository` keys attempts by
  branch.

### Manual Testing Steps:

1. Re-confirm the live `aa3-check-cli` bookmark state.
2. Run `ci-experiment:runs` for `aa3-check-cli` and check the listing and
   the count, or record the check as not applicable.

## Performance Considerations

None: the template filters bookmarks jj already lists. The new real-jj
tests add a few seconds to the task unit lane.

## Migration Notes

None. The fix changes only how history is read; existing branches on
`origin` are read as before.

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: The dry-run test reaches planning through a stand-in for `origin()` only

- **Decided in**: plan
- **Status**: active
- **Alternatives**: redirect a GitHub `origin` URL to the bare repository
  with `url.<path>.insteadOf` passed through
  `GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_0`/`GIT_CONFIG_VALUE_0` (preferred,
  as it runs the most real code); call the private `_push_step` directly
  (ruled out)
- **Why**: the coordinator's decision, settled by a scratch check.
  Checked in a scratch non-colocated repository with jj 0.43 and the
  tests' hermetic environment. The redirect works for transport:
  `jj git push` and `jj git fetch` both reached the bare repository while
  `.jj/repo/store/git/config` kept
  `url = https://github.com/atomicinnovation/accelerator.git`. But jj
  applies the rewrite when listing remotes: `jj git remote list` printed
  the local bare path with the redirect set and the GitHub URL without
  it, so `JjExperimentRepository.origin()` would still raise
  `NotAGitHubRemoteError`. Unset, the redirect also lets a fetch reach
  github.com itself. A subclass overriding `origin()` alone keeps every
  other real path, including the fetch and push `history()` and the
  fixture run.
- **Cost**: one test-only subclass of production code; if `origin()`
  grows other duties, the stand-in hides them from these two tests.
- **Enforced at**: `tests/unit/tasks/ci_experiment/jj_experiment.py` —
  `class LocalOriginStandingInForGitHub(`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_top_up_also_named_on_git_is_counted_once_in_planning`

### D2: One shared real-jj experiment module for the history, `runs` and push tests

- **Decided in**: plan
- **Status**: active
- **Alternatives**: copy the fixture into the `runs` and push tests; keep
  the cross-boundary tests inside `test_vcs.py`; put the stand-in and the
  topped-up builder in a separate module beside `push_world`
- **Why**: the coordinator's decision. The `runs` and dry-run criteria
  need the same real repository as the history tests, paired with
  push_world's `FakeGitHub`. A shared module (no `__init__.py`, importlib
  mode) avoids copies. Moving
  `_generated` into `push_world` as `generated_workflow` and extracting
  the experiment's base files there lets the shared module build a base
  admission accepts without importing a test module, and removes
  `test_commands.py`'s import of a private helper from `test_push.py`.
- **Cost**: `test_vcs.py` gains imports from the shared module; the shared
  module depends on `push_world`, so collecting the VCS adapter tests also
  imports the push simulation, and the module changes both with the jj
  recipe and with the push world's wiring.
- **Enforced at**: `tests/unit/tasks/ci_experiment/jj_experiment.py` —
  `class Experiment:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_vcs.py::test_history_reads_pushed_attempts_with_their_plans_and_records`
  - `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_lists_a_top_up_also_named_on_git_once`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_top_up_also_named_on_git_is_counted_once_in_planning`

### D3: An attempt is identified by its branch on origin, in the history read

- **Decided in**: plan
- **Status**: active
- **Alternatives**: deduplicate the parsed names (removes the repeat but
  still lets a differently named `@git` bookmark on a selected commit add
  an attempt); deduplicate downstream in `ArmHistory` or the commands
  (leaves the adapter wrong for every other reader)
- **Why**: the coordinator's decision, following the work item's
  technical notes. `JjExperimentRepository` is the only adapter that turns
  bookmarks into attempts, and the revset already selects by `origin`;
  filtering the template on `b.remote()` with the same `ORIGIN` constant
  makes the names agree with the selection.
- **Cost**: relies on jj's template `b.remote()`, as in the pinned jj
  0.43; a pin bump should recheck the recipe the tests use.
- **Enforced at**: `tasks/ci_experiment/vcs.py` —
  `_ATTEMPT_NAMES_ON_ORIGIN = (`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_vcs.py::test_an_attempt_also_named_on_git_is_read_once`
  - `tests/unit/tasks/ci_experiment/test_vcs.py::test_an_attempt_named_on_every_remote_is_read_once`
  - `tests/unit/tasks/ci_experiment/test_vcs.py::test_another_attempts_name_on_git_adds_no_attempt`
  - `tests/unit/tasks/ci_experiment/test_vcs.py::test_attempts_off_origin_are_not_in_the_history`
  - `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_lists_a_top_up_also_named_on_git_once`

### D4: Strict test-first, each test proving the state it built

- **Decided in**: plan
- **Status**: active
- **Alternatives**: assert only the history read
- **Why**: the coordinator's decision. Every acceptance test that fails
  on the current code is written and seen to fail before the fix, and
  each asserts its bookmark state before and after reading, so a change
  in jj's behaviour, including in the read's own fetch, fails the test
  rather than emptying it.
- **Cost**: a red run of every new test before the fix.
- **Enforced at**: `tests/unit/tasks/ci_experiment/jj_experiment.py` —
  `def bookmarks_on(`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_vcs.py::test_an_attempt_also_named_on_git_is_read_once`
  - `tests/unit/tasks/ci_experiment/test_vcs.py::test_an_attempt_named_on_every_remote_is_read_once`
  - `tests/unit/tasks/ci_experiment/test_vcs.py::test_another_attempts_name_on_git_adds_no_attempt`
  - `tests/unit/tasks/ci_experiment/test_vcs.py::test_attempts_off_origin_are_not_in_the_history`
  - `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_lists_a_top_up_also_named_on_git_once`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_top_up_also_named_on_git_is_counted_once_in_planning`

### D5: The live check is re-confirmed first and otherwise not applicable

- **Decided in**: plan
- **Status**: active
- **Alternatives**: rebuild the live state by hand (out of scope; the
  stray bookmark is left alone)
- **Why**: the coordinator's decision. How long the live
  `candidate/2@git` bookmark survives is not established; a check run
  against a state that has gone would pass vacuously.
- **Cost**: the manual check may end as not applicable.
- **Enforced at**:
  - `meta/plans/2026-12-22-PP-1052-count-a-topped-up-attempt-once.md` —
    `rather than passed,
    and stop here.`
- **Pinned by**: none

### D6: Every spelling of "on origin" in the adapter is one rule

- **Decided in**: plan
- **Status**: active
- **Alternatives**: leave the selecting revset spelt inline in `history()`
  and `_is_on_origin`
- **Why**: the revset that selects an arm's commits, the template that
  names their attempts and the check after a failed push must agree on
  what "on origin" means; building each from `ORIGIN` in one place keeps
  them from drifting apart.
- **Cost**: a reader of `history()` follows one more name to see the
  revset.
- **Enforced at**: `tasks/ci_experiment/vcs.py` —
  `def _bookmarked_on_origin(matcher: str) -> str:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_vcs.py::test_an_attempt_also_named_on_git_is_read_once`
  - `tests/unit/tasks/ci_experiment/test_vcs.py::test_a_push_the_remote_takes_only_in_part_names_the_branches_pushed`

### D7: The topped-up arm carries its top-up's commit and the state built on it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a `ToppedUpArm` of the experiment and world alone, as
  the plan sketched, with each test re-reading the top-up's commit from
  the bare origin and spelling the expected bookmarks itself
- **Why**: the `runs` and dry-run tests must re-assert the exact state
  the builder asserted; holding the commit and naming that state once on
  `ToppedUpArm` keeps the builder and both tests asserting the same
  thing.
- **Cost**: one more field on the test's builder result.
- **Enforced at**: `tests/unit/tasks/ci_experiment/jj_experiment.py` —
  `def top_up_named_on_origin_and_git(self) -> BookmarksOn:`
- **Pinned by**:
  - `tests/unit/tasks/ci_experiment/test_commands.py::test_runs_lists_a_top_up_also_named_on_git_once`
  - `tests/unit/tasks/ci_experiment/test_push.py::test_a_top_up_also_named_on_git_is_counted_once_in_planning`

## References

- Original work item:
  `meta/work/PP-1052-count-a-topped-up-attempt-once-whatever-bookmarks-name-it.md`
- Related codebase research:
  `meta/research/codebase/2026-12-22-PP-1052-count-a-topped-up-attempt-once.md`
- History read: `tasks/ci_experiment/vcs.py:193-218`
- Existing origin-only idiom: `tasks/ci_experiment/vcs.py:256-259`
- Closest existing test:
  `tests/unit/tasks/ci_experiment/test_vcs.py:345-374`
