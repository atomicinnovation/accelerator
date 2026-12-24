---
type: "codebase-research"
id: "2026-12-22-PP-1052-count-a-topped-up-attempt-once"
title: "How the experiment harness reads attempt history from jj bookmarks, and what counting an attempt once by its branch on origin must touch"
date: "2026-12-22T00:16:10+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1052"
parent: "work-item:PP-1052"
relates_to: ["codebase-research:2026-12-20-PP-1015-ci-experiment-harness-and-ledger"]
topic: "How the experiment harness reads attempt history from jj bookmarks, and what counting an attempt once by its branch on origin must touch"
tags: ["research", "codebase", "build-system", "ci-experiment", "jj", "bookmarks", "history"]
revision: "9c62a1d3ab93c28b6caa92828a823ff08bb157af"
repository: "accelerator"
last_updated: "2026-12-22T00:16:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How the experiment harness reads attempt history from jj bookmarks, and what counting an attempt once by its branch on origin must touch

**Date**: 2026-12-22 00:16 UTC
**Author**: Toby Clemson
**Git Commit**: 9c62a1d3ab93c28b6caa92828a823ff08bb157af
**Branch**: none (jj workspace `harness-topup`, change on top of `wuusmvxv`)
**Repository**: accelerator

## Research Question

For the bug work item PP-1052 (`meta/work/PP-1052-count-a-topped-up-attempt-once-whatever-bookmarks-name-it.md`):

- How does the experiment harness read attempt history from jj bookmarks? The read is
  `JjExperimentRepository.history` in `tasks/ci_experiment/vcs.py`, and its callers are
  `runs_with` in `commands.py` and `_history_of` in `push.py`.
- How do the existing tests build repositories and fakes? This covers `push_world.py` and
  the non-colocated history tests in `test_vcs.py`.
- What must a fix that reads only bookmarks on `origin` touch?
- Which test seams do the item's acceptance criteria need?

## Summary

- **The defect.** The defect sits in one template expression in
  `JjExperimentRepository.history` (`tasks/ci_experiment/vcs.py:193-218`).
  - The revset picks commits with an attempt bookmark on `origin`, and it does so correctly.
  - The template then lists **every** remote bookmark on each picked commit, through
    `remote_bookmarks.map(|b| b.name())`. `b.name()` drops the remote, so one name can come
    back several times.
  - The comprehension makes one `PushedAttempt` per listed name. Its only filter is that a
    name sits under the arm's prefix.
- **What reproduces against the current code** (checked with jj 0.43 in a scratch
  non-colocated repository):
  - **Repeats.** An `@git` or third-remote bookmark of the same name on that commit repeats
    the attempt.
  - **Extra attempts.** An `@git` bookmark of a *different* attempt name on that commit adds
    an attempt that was never pushed.
- **The fix.** Filter the template to the origin remote:
  `remote_bookmarks.filter(|b| b.remote() == "origin").map(|b| b.name())`, built from the
  `ORIGIN` constant. Checked in the scratch repository, this gives each attempt once and drops
  the `@git` and `@third` names. The revset needs no change. No production module other than
  `vcs.py` has to change: `ArmHistory`, `runs_with` and `_history_of` take the history as
  given, so they are corrected by the same change.
- **Test seams.**
  - The history-level acceptance criteria can extend the `Experiment` fixture in
    `tests/unit/tasks/ci_experiment/test_vcs.py:75-147`.
  - The `runs` criterion can call `runs_with` with a real `JjExperimentRepository` and
    `FakeGitHub` wrapped in a `RunTracker`. Nothing blocks it.
  - The dry-run top-up criterion has one obstacle. `push_experiment` calls
    `ports.revisions.origin()` (`push.py:234`), and that call refuses a local-path remote. The
    test needs a way around it (see "Test seams").
- **A trap for building the state.** A later `jj git export` deletes every `@git` bookmark
  whose local bookmark is marked deleted. A test that builds two `@git` states with two
  separate recipe runs therefore loses the first one. Build every `@git` name in one
  create/export/delete pass, and assert the state before reading the history, as the item
  requires.

## Detailed Findings

### The history read (`tasks/ci_experiment/vcs.py`)

- **Fetch** (`vcs.py:194`). `history(slug, arm)` first fetches `ci-experiment/<slug>/*` from
  `origin` (`_fetch`, `vcs.py:365-371`). That fetch reads only from `origin`.
- **Revset** (`vcs.py:200`). The revset is
  `remote_bookmarks(glob:"ci-experiment/<slug>/<arm>/*", remote=exact:"origin")`. It selects
  commits by their `origin` bookmark only.
- **Template** (`vcs.py:202-206`). Each line is
  `commit_id <TAB> remote_bookmarks.map(|b| b.name()).join(" ") <TAB> committer timestamp`.
  - The `remote_bookmarks` *keyword* lists every remote bookmark on the commit: `@origin`,
    `@git` and any other remote.
  - `b.name()` carries no remote.
- **Comprehension** (`vcs.py:208-215`). It builds one `_pushed_attempt(name, commit, moment)`
  per listed name.
  - Its filter `PurePosixPath(name).parent == PurePosixPath(pattern).parent` keeps names under
    `ci-experiment/<slug>/<arm>/`. This drops `main` and other arms' names, but nothing more.
  - The list is then sorted by attempt number (`vcs.py:216-218`). It is never deduplicated.
- **`_pushed_attempt`** (`vcs.py:313-337`) parses the name into an `ExperimentBranch`. It then
  reads the commit's description record and workflow. A phantom name on a real attempt commit
  therefore parses cleanly into a full `PushedAttempt`, which carries the real commit's plan.
- **An existing idiom for "on origin".** `_is_on_origin` (`vcs.py:256-259`) already expresses
  it as a revset over `remote=exact:"{ORIGIN}"`. `ORIGIN = "origin"` is at `vcs.py:24`.
- **Bookmark handling in `push_attempts`** (`vcs.py:220-266`).
  - The push uses `jj git push --remote origin --named <branch>=<commit>`.
  - `_leave_attempt_bookmarks_to_origin` runs `jj bookmark forget` on the local bookmark, which
    leaves only `@origin`. The item puts this out of scope.

Scratch-repository output of the current template and the fixed template. The commit carries
`candidate/2@origin`, `candidate/2@git`, `candidate/2@third` and `candidate/3@git`:

```
current:  362118702c07  ci-experiment/s/candidate/2 ci-experiment/s/candidate/2 ci-experiment/s/candidate/2 ci-experiment/s/candidate/3
fixed:    362118702c07  ci-experiment/s/candidate/2
```

The `@remote`-annotated listing that produced this was
`ci-experiment/s/candidate/2@git ci-experiment/s/candidate/2@origin ci-experiment/s/candidate/2@third ci-experiment/s/candidate/3@git`.

### Domain consequences (`tasks/ci_experiment/history.py`)

**`ArmHistory.of`** (`history.py:96-114`) makes one `ArmAttempt` per `PushedAttempt`. It looks
up each attempt's run by `ExperimentBranch`, so the two `candidate/2` entries share the same
run.

**Effects of a repeated attempt.** Each of these reads the attempt list:

| Property | Location | Effect of the repeat |
|---|---|---|
| `landed_repetitions` | `history.py:116-122` | Sums the repeat twice: 5 + 1 + 1 = 7 |
| `settled_repetitions` | `history.py:124-130` | Same double count |
| `pending_plans` | `history.py:161-167` | Same double count |
| `unsettled` | `history.py:132-139` | Same double count |
| `lacking_toward` / `repetitions_toward` | `history.py:169-177` | Owe one repetition too few |
| `next_attempt` | `history.py:141-146` | Unaffected (uses the max) |
| `next_first_repetition` | `history.py:148-153` | Unaffected (uses the max) |
| `latest_commit` | `history.py:155-159` | Unaffected (same commit) |

**Effects of a phantom `candidate/3@git` on `candidate/2`'s commit:**

- `next_attempt` becomes 4.
- The phantom has no run, because `run_for` finds nothing for `candidate/3`. Its standing then
  depends on `pushed_at`, which is the commit's committer time:
  - within `RUN_LISTING_PATIENCE` (5 min), it is PENDING and **counts** as landed;
  - after that, it is NOT_LANDED.

  A freshly built test commit is younger than 5 minutes, so a phantom would add to the landed
  count in a test even though it would not in the live state. This is one more reason for the
  acceptance criterion to assert that the history holds no `candidate/3`, rather than only
  checking counts.

### Callers

- **`runs_with`** (`tasks/ci_experiment/commands.py:382-407`).
  - Its signature is `runs_with(slug, *, attempt_branches, run_tracker, now) -> str`.
  - Per arm, it builds a dict `listed` keyed by branch, which naturally deduplicates the run
    lookups.
  - It then iterates `pushed.attempts`, which is not deduplicated. This prints the
    `<branch> reps F-L <run line>` line once per entry, so `candidate/2` prints twice.
  - It ends with `"<arm>: <ArmHistory.landed_repetitions> landed repetitions"`.
  - The live wiring is `_live_ports` (`commands.py:360-379`). The same
    `JjExperimentRepository` serves both `revisions` and `attempt_branches`.
- **`_history_of`** (`tasks/ci_experiment/push.py:469-475`) builds `ArmHistory.of(...)` from
  the same history.
- **`_push_step`** (`push.py:244-285`) uses `_history_of` for both arms. It then takes:
  - `landed_repetitions` for `NothingToPush`;
  - `_next_attempt` → `repetitions_toward(target)` for the planned range;
  - `pending_plans` for the schedule and budget;
  - `settled_repetitions` for `AwaitingRuns`.
- **Neither caller needs a change.** Both inherit the deduplicated history once `history()`
  is fixed.

### How the existing tests build repositories and fakes

**`test_vcs.py` `Experiment` fixture** (`tests/unit/tasks/ci_experiment/test_vcs.py:75-147`):

- **Isolation.** It runs `isolate(monkeypatch, tmp_path)` (hermetic env), and the autouse
  `conftest.py` points `XDG_STATE_HOME` into tmp.
- **Repositories.** It creates a bare `origin.git` with `git init --bare` and a
  **non-colocated** `JjRepository(tmp/"local")`, which runs
  `jj git init --no-colocate` (`tests/unit/tasks/shared/build_measurement/repositories.py:49-73`).
  It then runs `jj git remote add origin <path>`.
- **Commits.** The base commit (toy `main.yml` `jobs: {}`, `gate.py`, `src/code.txt`) is
  bookmarked `main` and pushed. On top sit a candidate commit, an unrelated working commit and
  an uncommitted file.
- **Helpers.**
  - `attempt(arm, attempt, reps, tree_from)` builds an `AttemptCommit` whose workflow comes
    from `_workflow(first, last)` (an ubuntu-only `check-cli` matrix).
  - `remote_commit(branch)` uses `git rev-parse` in the bare origin.
  - `remote_branches()` and `jj(*argv)` round out the set.
- **Non-colocated history tests:**
  - `test_history_reads_pushed_attempts_with_their_plans_and_records` (`:345-374`) pushes
    candidate attempt 1 (reps 1-5), then attempt 2 (reps 6-7, `tree_from` = attempt 1's
    commit). It asserts `[1, 2]`. This is the closest model for the new tests.
  - `test_history_sees_attempts_another_clone_pushed` (`:377-392`) clones origin with
    `--no-colocate` into a second repository and pushes from there.
  - `test_a_push_the_remote_takes_only_in_part_names_the_branches_pushed` (`:230-246`) and
    `test_amending_the_candidate_leaves_pushed_attempts_where_they_are` (`:395-406`) also read
    the history.
- **None of them** creates an `@git` bookmark or a second remote. That is why the suite
  missed the bug.

**`push_world.py`** (`tests/unit/tasks/ci_experiment/push_world.py`):

- **Time.** `FakeTime` (`:81-100`) starts at `NOW = 2026-12-20 12:00 UTC`.
- **Repository.** `FakeRepository` (`:116-258`) is an in-memory `Revisions` + `AttemptBranches`.
  - `history` returns one `PushedAttempt` per landed branch, keyed in a dict. This is why the
    `runs` and `push` tests cannot show the bug.
  - Its base holds the real `main.yml`, `pyproject.toml`, `uv.lock` and `harness_files()`
    (`:109-113`), the live `tasks/ci_experiment/*.py`.
  - `origin()` returns the constant `GITHUB_REPOSITORY` (`:56`).
- **GitHub.** `FakeGitHub` (`:271-393`) is a gh runner over `FakeActionsApi`.
  - `start_run(branch, commit, *, status, conclusion, created_at, gate_conclusion, gate_name)`
    (`:364-393`) records a run. The run maps to an attempt by `head_branch` only, and
    `head_sha` is unchecked.
  - Wrap it as `RunTracker(REPOSITORY, CountedGh(record, github))` to get a `RunTracking`.
  - A completed `success` run classifies as GATE_PASSED with no job lookup.
- **Wiring.** `World` (`:407-480`) builds the full set of `ExperimentPorts`. `ExperimentPorts`
  (`push.py:135-146`) is a frozen dataclass, so
  `dataclasses.replace(world.ports(), revisions=jj, attempt_branches=jj)` swaps in a real
  repository and keeps `FakeGitHub`.
- **Existing tests built on it:**
  - the `runs` test in `test_commands.py:362-442` (`_runs_world`, `world.seed`,
    `github.start_run`, exact line assertions);
  - the dry-run top-up `test_landed_repetitions_follow_each_attempts_run` in
    `test_push.py:989-1020`. It asserts the `WouldPush` attempt's `branch` and
    `ExperimentRunPlan.of(Workflow.load(attempt.workflow)).repetitions`.

### What a dry-run top-up asks of a real repository

`_push_step` with `dry_run=True` calls:

1. **History reads.** `history` for both arms, and `run_for` for each attempt.
2. **Settings.** `_settings` reads them from the first recorded attempt's description
   trailers and plan. It calls `resolve` only if the request names `base` or `candidate`.
3. **The next attempt.** `_next_attempt` → `_attempt_of` → `file_at(tree_from, ".github/workflows/main.yml")`.
   This must be a real pipeline holding the `check-cli` job. The toy `jobs: {}` in
   `test_vcs.py` will not do; use push_world's `MAIN_TEXT` / `candidate_pipeline()`.
4. **Admission.** `require_admissible` (`admission.py:72-82`) checks:
   - `is_on_main(base)`;
   - `descends_from(candidate, base)`;
   - `harness_at(base)`, which must equal `running_harness()` byte for byte;
   - `paths_changed(base, tree_from)`, which must leave `tasks/ci_experiment/`,
     `pyproject.toml` and `uv.lock` unchanged;
   - `workflows_at(tree_from)`, after which the guard runs over the workflows.
5. **Admitting state.** `admitting_state` (FakeGitHub pre-answers the publish policy) and
   `request_record.count()`.

It does **not** call `push_attempts`, `progress`, `clock`, or the caches of a restore-only
experiment.

**Obstacle.** `push_experiment` → `_locked_push_step` calls `ports.revisions.origin()`
(`push.py:234`) to name the push lock. `JjExperimentRepository.origin()` (`vcs.py:139-144`)
parses the remote URL with `GitHubRepository.from_remote_url`
(`github_repository.py:7-10`), which accepts only github.com URLs. The local bare origin
therefore raises `NotAGitHubRemoteError`, while `history()` still needs that URL for its
fetch.

## Test seams for the acceptance criteria

All the history-level tests below go in `test_vcs.py` beside the existing history tests, using
the `Experiment` fixture. Each builds its state, asserts it with
`jj bookmark list --all-remotes 'glob:ci-experiment/aa-check/*'` (or an equivalent revset), and
then reads `experiment.repository.history(SLUG, Arm.CANDIDATE)`.

**Shared recipe helper.** A small fixture method, for example "leave on git", would:

1. run `jj bookmark create <names…> -r <commit>`;
2. run `jj git export`;
3. run `jj bookmark delete exact:<name>…`.

It should take **all** names in one call, because a later export erases the earlier `@git`
bookmarks (checked: a second recipe run for `candidate/3` removed `candidate/2@git`).

**What does not disturb the state.** `jj git fetch` (the one `history()` runs) and a later
`jj git push` of another attempt both leave the `@git` state intact in a non-colocated
repository (checked in a scratch repository).

**Per criterion:**

1. **`@origin` + `@git`, no local bookmark.** Push attempts 1 and 2, then run the recipe on
   attempt 2's name and commit, and expect attempt numbers `[1, 2]`. This fails today with
   `[1, 2, 2]`.
2. **Plus a third remote.**
   - Create a second bare repository and run `jj git remote add third <path>`.
   - Push attempt 2's commit there with `jj git push --remote third --named <name>=<commit>`,
     then `jj bookmark forget exact:<name>`, which mirrors the harness.
   - Run the recipe.

   This fails today with three entries for attempt 2. Forget after the third push, then run
   the recipe, so that the recipe's `delete` leaves the `@git` bookmark.
3. **`candidate/3@git` on `candidate/2`'s commit.** Run the recipe with the name
   `candidate/3` on attempt 2's commit and expect `[1, 2]`. This fails today because the
   history also holds `candidate/3`.
4. **`runs` over a real repository.**
   - **Repository.** Build the base from push_world's real files (`MAIN_TEXT` at
     `.github/workflows/main.yml`, `src/code.txt`, `pyproject.toml`, `uv.lock`,
     `harness_files()`), and the candidate from `candidate_pipeline()`.
   - **Attempts.** Push candidate attempt 1 (reps 1-5) and attempt 2 (reps 6-6,
     `tree_from` = attempt 1's commit), with workflows from test_push's `_generated` helper.
   - **State and runs.** Apply the recipe to attempt 2. Record successful runs with
     `world.github.start_run(branch.name, commit, status="completed", conclusion="success")`.
   - **Call.**
     `runs_with(SLUG, attempt_branches=repository, run_tracker=world.ports().run_tracker, now=world.time.now)`.
   - **Expect** one `candidate/2 reps 6-6 …` line and `candidate: 6 landed repetitions`.
   - **Every attempt needs a run.** An attempt without one would be judged against the real
     committer time.
   - **Where it lives.** This needs both the jj fixture and push_world. The jj `Experiment`
     setup could move to a shared test module, beside `push_world.py`, for this test and the
     next.
5. **Dry-run top-up to 7.** Use the same state, with
   `ExperimentRequest(slug=SLUG, arms=(Arm.CANDIDATE,), repetitions=7, dry_run=True)` and
   `dataclasses.replace(world.ports(), revisions=repo, attempt_branches=repo)`. Expect
   `WouldPush` with one attempt, `ExperimentBranch(SLUG, Arm.CANDIDATE, 3)`, and
   `RepetitionRange(7, 7)`. Today the history counts 7 landed, so the result is
   `NothingToPush`. It needs one of these ways around the `origin()` obstacle:
   - (a) A test-only `JjExperimentRepository` subclass whose `origin()` returns push_world's
     `GITHUB_REPOSITORY`. This is the simplest, but it subclasses production code in a test.
   - (b) Point `origin` at `https://github.com/atomicinnovation/accelerator.git` and redirect
     it to the bare repository with a git `url.<path>.insteadOf` rule passed through
     `GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_0`/`GIT_CONFIG_VALUE_0`. `isolate` nulls the global
     git config. This keeps production code whole, but it relies on jj fetching and pushing
     through a git subprocess, which is **unverified**.
   - (c) Call the private `push._push_step(request, ports)` directly, which skips the lock and
     `origin()`. Tests do not normally reach private functions.
6. **Guard: a git-only name and a third-remote-only name.**
   - A git-only name: run the recipe with no push for a fresh commit.
   - A third-remote-only name: push to `third`, then forget the local bookmark.

   Expect neither in the history. This already passes, because the revset only selects
   commits on `origin`.
7. **Existing tests.** The existing `test_vcs.py` tests are untouched by a template-only fix.

**How the fixture's commits behave.** The fixture's `_workflow` names `attempt 1` in its
`run-name` for every attempt. `history()` does not care, but the runs and push tests should
use the generator's workflows, so that admission and the guard accept them.

## Code References

- `tasks/ci_experiment/vcs.py:24`: `ORIGIN = "origin"`.
- `tasks/ci_experiment/vcs.py:122-124`: the `AttemptBranches` protocol (`history`, `push_attempts`).
- `tasks/ci_experiment/vcs.py:139-144`: `origin()`, which accepts GitHub URLs only.
- `tasks/ci_experiment/vcs.py:193-218`: `history()`. The template is at 202-206 and the one-attempt-per-name comprehension at 208-215.
- `tasks/ci_experiment/vcs.py:256-259`: `_is_on_origin`, the existing origin-only revset idiom.
- `tasks/ci_experiment/vcs.py:261-266`: `_leave_attempt_bookmarks_to_origin` (`bookmark forget`).
- `tasks/ci_experiment/vcs.py:313-337`: `_pushed_attempt`, which parses a name and reads the commit's record and workflow.
- `tasks/ci_experiment/history.py:96-183`: `ArmHistory` and its sums over attempts.
- `tasks/ci_experiment/history.py:185-196`: `standing_of`, with its 5-minute PENDING window.
- `tasks/ci_experiment/commands.py:360-379`: `_live_ports`.
- `tasks/ci_experiment/commands.py:382-407`: `runs_with`.
- `tasks/ci_experiment/push.py:135-146`: `ExperimentPorts`.
- `tasks/ci_experiment/push.py:231-241`: `_locked_push_step`, which calls `origin()`.
- `tasks/ci_experiment/push.py:244-285`: `_push_step`.
- `tasks/ci_experiment/push.py:469-475`: `_history_of`.
- `tasks/ci_experiment/github_repository.py:7-10`: the GitHub-only remote URL pattern.
- `tests/unit/tasks/ci_experiment/test_vcs.py:75-147`: the `Experiment` fixture.
- `tests/unit/tasks/ci_experiment/test_vcs.py:345-392`: the non-colocated history tests.
- `tests/unit/tasks/shared/build_measurement/repositories.py:31-73`: `isolate` and `JjRepository` (`--no-colocate`).
- `tests/unit/tasks/ci_experiment/push_world.py:56,74-113,116-258,271-393,407-480`: `GITHUB_REPOSITORY`, the pipelines and harness files, `FakeRepository`, `FakeGitHub`, and `World`.
- `tests/unit/tasks/ci_experiment/test_commands.py:362-442`: the existing `runs_with` test.
- `tests/unit/tasks/ci_experiment/test_push.py:78-100,479-509,989-1020`: `_generated`, `_seed_attempt`, and the dry-run top-up test.

## Architecture Insights

- **One adapter decides identity.** `JjExperimentRepository` is the only adapter that turns
  bookmarks into `PushedAttempts`. The domain (`ArmHistory`) and both commands trust it
  completely. So the rule "an attempt is identified by its branch on `origin`" belongs in this
  adapter's read, as the item says, and not in a deduplication step downstream.
- **The revset and the template must agree on "origin".** The revset was already right, and
  the template quietly widened the selection. `ORIGIN` should feed both, so that they cannot
  disagree again.
- **Where the fakes stop.** The in-memory `FakeRepository` keys attempts by branch, so it
  structurally cannot repeat one. Bugs in the bookmark read can only be caught by the
  real-jj tests in `test_vcs.py`, or by the new cross-boundary tests that pair a real
  repository with `FakeGitHub`.

## Historical Context

- `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`,
  `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md` and
  `meta/validations/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`: the harness's
  original research, plan and validation, including its bookmark-based history.
- `meta/reviews/work/PP-1052-count-a-topped-up-attempt-once-whatever-bookmarks-name-it-review-1.md`:
  the review of this work item (verdict COMMENT).
- `meta/measurements/PP-1014-experiment-ledger.md`: the ledger entry (experiment
  `aa3-check-cli`, step 5). Its account of the cause is corrected under PP-1015, not here.
- `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`: the blocked consumer of
  correct top-up counts.

## Related Research

- `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
- `meta/research/codebase/2026-03-16-jujutsu-integration-and-vcs-autodetection.md` (general jj background)

## Open Questions

- **How should the dry-run top-up test get past `origin()`?** The options are (a) a test
  subclass, (b) an `insteadOf` URL rewrite, which is unverified with jj 0.43, or (c) calling
  `_push_step`. This is a design choice for the plan. Option (b) is worth a quick spike if
  production code is to stay unsubclassed.
- **Where should the shared jj experiment fixture live?** It is currently private to
  `test_vcs.py`, and the runs and push criteria need it alongside `push_world.py`. A shared
  module (no `__init__.py`, pytest importlib mode) would avoid duplicating it.
- **The manual check against the live `aa3-check-cli` state** needs
  `candidate/2 (deleted) @git` to survive until the fix lands. In the scratch repository, a
  later `jj git export` removed such a bookmark. The work item reports that the live
  colocated repository still shows it, so how long it lasts there is not established. It must
  not be touched, and should be re-confirmed just before the check.
