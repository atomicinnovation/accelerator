---
type: "plan"
id: "2026-12-30-merge-in-range-dev-dependency-updates-automatically"
title: "Merge In-Range Dev Dependency Updates Automatically Implementation Plan"
date: "2026-12-30T06:53:24+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "PP-1116"
parent: "work-item:PP-1116"
derived_from: ["codebase-research:2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling"]
relates_to: ["plan:2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling"]
tags: ["build-system", "dependencies", "uv", "dependabot"]
revision: "4e3034bb0eddd61ed52fe0b38a6f9c77370b1c98"
repository: "accelerator"
last_updated: "2026-12-30T06:53:24+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Merge In-Range Dev Dependency Updates Automatically Implementation Plan

## Overview

Merge an in-range `dev`-group Dependabot update on green CI, and leave every
other update for a person.

**Deferred.** This was Phase 5 of PP-1111's plan. On 2026-12-30 (UTC) the user
moved it to PP-1116 and deferred it. Its design was reviewed twice as part of
that plan. The phase below is the reviewed text, with two changes: references
to other phases now name PP-1111, and step 1 takes in the ordering of versions,
which PP-1111 no longer needs. Check it against the repository before using it: workflow
names, job permissions and line references may have moved.

## Current State Analysis

This plan assumes PP-1111 is finished: the drift check, the convention in
`tasks/README.md`, the requirement model in
`tasks/shared/python_requirements.py`, and Dependabot proposing one version
update at a time, which a person merges.

- 5 of the 20 declared requirements can ever merge unattended:
  `pytest`, `pytest-mock`, `pytest-xdist`, `types-pyyaml` and `jsonschema`.
  The 13 in `build` and the two exact pins in `dev` always need a person.
- A pull request merged by auto-merge enabled with `GITHUB_TOKEN` does not
  start the `push` pipeline on `main`; the next push does.
- Every workflow is held to repository-wide guards: actions pinned to a
  commit and the mise floor (`tests/unit/tasks/test_workflows.py:739-770`),
  the job-token rules (`tests/unit/tasks/test_job_token_workflow.py`) and
  `tests/unit/tasks/test_continue_on_error_workflow.py`. The CPU-count guard
  covers only `main.yml` and the experiment workflows.
- The `prerelease` and `release` jobs, which hold the release signing key,
  install only the `build` group. `uv.lock` records groups for direct
  dependencies only.
- On 2026-12-29, "Allow auto-merge" was on, and the `main` ruleset required a
  pull request (zero approvals) and the "CI passed" check, without requiring
  branches to be up to date.

## Desired End State

- `.github/workflows/dependency-update.yml` withdraws auto-merge on every push
  to a Dependabot pull request, classifies the update without a write token
  when Dependabot pushed it, and re-enables auto-merge, bound to the head
  commit, only on an explicit verdict that the update may merge unattended: it
  changes `dev`-only packages and stays inside every declared range.
- `tasks/README.md` says which updates merge unattended, the repository settings
  that relies on, how to recover from a failed run, and how to stop it.
- A unit test fails if a job with the release secrets installs the `dev` group.

## What We're NOT Doing

- Merging any `build`-group, lock-only or out-of-range update automatically.
- Changing the `main` ruleset, the one-open-update limit or the cooldown.

## Implementation Approach

One phase, driven by unit tests: the update and its verdict in
`tasks/shared/dependency_update.py`, then the task that classifies a pull
request, then the workflow, held by parser tests in the style of
`tests/unit/tasks/test_workflows.py`.

## Phase 1: Automatic merging of in-range `dev` updates

### Overview

Model a dependency update and its verdict, classify each Dependabot update
without a write token, and keep each pull request's auto-merge setting equal to
the verdict on its current head: withdrawn on every push, re-enabled only on an
explicit verdict that the update may merge unattended.

The verdict never asks whether an update is a security update, because the
workflow's token cannot read that. It does not need to: a `build`-group update
waits for a person whatever prompted it, a lock-only one waits, and a `dev` one
inside its range may merge either way.

### Entry conditions

This phase does not start until all of these hold. If one fails, the work stops
there and the question goes back to the user.

- The user has judged, from some weeks of updates merged by hand, that this is
  worth building for 5 of 20 requirements.
- The user has answered PP-1116's two open questions:
  - what to do about `dev` packages that run on `main` in jobs sharing a cache
    scope with the signing jobs, some with a token that can write, because
    they declare no permissions and the repository's default is `write`;
  - whether a transitive package younger than the cooldown needs a person.
- The first in-range update of a ranged requirement, in either group, raised
  its floor and kept its ceiling. Updates of other kinds that arrive earlier
  are merged or closed to free the slot.
- The committer identity is recorded from the first pull request of PP-1111's
  Phase 4, and its manifests, locks and commits response (`gh api`) are saved
  as fixtures.
- On a trial pull request into a temporary protected branch that requires a
  status check, never into `main`: the disabling job's permissions are enough
  to turn auto-merge off, and GitHub refuses to merge a head pushed after
  auto-merge was enabled with `--match-head-commit`. An administrator creates
  and removes the branch's protection.

### Changes Required:

#### 1. Red then green: extending the requirement model

**File**: `tests/unit/tasks/shared/test_python_requirements.py`, then
`tasks/shared/python_requirements.py`

`PackageVersion` gains an order (`@total_ordering` and `__lt__`), and
`ReleasePhase` becomes an ordered enumeration (`DEV < ALPHA < BETA < CANDIDATE
< FINAL < POST`). These extend PP-1111's types; neither file is read a second
way. The model orders versions itself because `packaging`, which could, is not
a `build` dependency, and the classification task runs with that group alone.
Test: versions order as `3.9.0 < 3.10.0` and `1.0.dev2 < 1.0.0a1 < 1.0.0rc1 <
1.0.0 < 1.0.0.post1`.

`LockedPackage` gains its whole `entry`, so two are equal only when nothing in
them differs, and a `dependencies` property over it. `Lockfile` gains
`project_entry`, `outside_the_packages` and
`reachable(roots) -> frozenset[str]`. The lock names a group
for direct dependencies only, so a transitive package's group comes from this
walk. Tests, one at a time:

- a package whose hash alone differs is unequal; the project's own entry and
  the settings outside the package entries are kept;
- a root reaches itself, its dependencies and theirs;
- a dependency under a marker, or in any `optional-dependencies` extra, is
  reached, so the walk errs towards reaching too much;
- a cycle ends;
- a root or a dependency missing from the lock raises
  `UnlockedPackageError`;
- in the real lock, every group's requirements resolve without error.

#### 2. Red then green: the dependency update

**File**: `tests/unit/tasks/shared/test_dependency_update.py` (new), then
`tasks/shared/dependency_update.py` (new, dependency-free, built on the
model from PP-1111's Phase 3).

A `DependencyState` pairs a `Manifest` with its `Lockfile`.
`DependencyUpdate(before, after, target, changed_files, commits)` has
`verdict() -> Verdict`, where `before` is the state at the merge base, `after`
the state at the head and `target` the state of the base branch it would merge
into. `Verdict` holds `reasons: tuple[str, ...]`, and `may_merge_unattended` is
the property `not self.reasons`.

Each rule is a small pure function named for what it finds, such as
`packages_outside_dev`, `ceilings_moved`, `versions_lowered`,
`entries_altered_in_place`, `files_beyond_the_manifest_and_lock` and
`untrusted_commits`, and returns its reasons. `verdict()` only joins them.
Whether a requirement fits its lock is judged through `departures`, never
re-derived; whether a bound moved is judged by comparing the requirement before
and after.

A package is `dev`-only when it is reachable from the manifest's `dev` group
and from no other group and no project dependency. Every package the update
changes, whether its declaration or any part of its lock entry, must be
`dev`-only in the before, after and target states.

`judge(proposal: ProposedUpdate) -> Verdict` is the entry point. A
`ProposedUpdate` holds the raw texts, the changed files and the commits.
`judge` parses them and asks the `DependencyUpdate` for its verdict. When they
cannot be read — a manifest or lock that does not parse, a duplicate or
unlocked package, an unsupported version, a group entry that is not a string —
the verdict needs a person, with the failure as its reason.

Tests, one at a time; "a person" means a verdict with the reason named:

- `dev` floors raised to the new locked versions, ceilings kept → unattended;
- a `dev` floor raised, with a `dev`-only transitive package moving below its
  breaking release → unattended;
- a `build` floor raised to the new locked version → a person, naming the
  package;
- a `dev` floor raised, with a `build`-only transitive package moving → a
  person;
- a `dev` floor raised, with a transitive package both groups reach moving →
  a person;
- a `dev` floor raised, with a package moving that only `dev` reached before
  and `build` reaches after → a person;
- a changed package that only `dev` reaches at the merge base and the head,
  but `build` reaches in the target → a person;
- a package declared in both groups, or moved from one group to the other → a
  person;
- a package reached from a third group → a person;
- no floor raised (a lock-only update, which is what a Dependabot security
  update of a transitive package looks like) → a person: "no declared floor
  moves";
- a direct dependency's locked version moves without its floor → a person;
- a floor lowered, or any locked version downgraded → a person;
- a ceiling moved (a major update, or the next minor of a `0.x`) → a person;
- an `==` version changed, or a requirement switched between ranged and exact
  → a person;
- a requirement added or removed → a person;
- a package added to or removed from the lock → a person, naming it;
- a transitive package crossing its breaking release → a person;
- a locked package's `source` changing, or any part of its entry changing
  while its version stays → a person;
- a changed package with an artefact whose URL is not under
  `https://files.pythonhosted.org/` or which has no `sha256` hash → a person;
- a locked version becoming a pre-release → a person;
- one floor raised and another ceiling moved in the same update → a person,
  naming only the ceiling;
- anything in the manifest outside `[dependency-groups]` changed (for example
  `[tool.uv]`, `requires-python`, `[tool.ruff]`) → a person;
- anything in the lock outside its package entries changed, apart from
  `revision`, or the project's own entry changed other than in the `dev`
  group's specifiers → a person;
- `revision` alone changed beside an in-range `dev` update → unattended,
  because Dependabot's uv is newer than the pinned one and writes its own;
- a changed file other than `pyproject.toml` or `uv.lock` at the root, such as
  `sub/uv.lock` → a person;
- a commit whose author or committer is not Dependabot's identity, or which is
  not verified, on any page of the response, or a list that does not end at
  the head → a person;
- an `UnrecognisedRequirement` on either side → a person;
- a lock that does not parse → a person;
- the files of the first pull request of PP-1111's Phase 4 → the verdict its
  group and range call for. If that was not an in-range `dev` update, a second case raises a
  `dev` floor on a copy and relocks it with the pinned `uv`.

If the user wants a person for a transitive package younger than the cooldown,
that is one more rule here, over the `upload-time` each artefact carries.

#### 3. Red then green: the classification task

**File**: `tests/unit/tasks/test_dependency_update.py` (new), then
`tasks/dependency_update.py` (new), added to `tasks/__init__.py` with
`ns.add_collection(Collection.from_module(dependency_update))`, and to
`mise.toml`:

```toml
[tasks."dependency-update:classify"]
description = "Decide whether a dependency update between two refs may merge unattended; compares refs, so it is not part of check (networked, gh auth; arguments after --)"
run = "invoke dependency-update.classify"
```

It needs only the `build` group, which mise's install hook has already
installed, so it does not depend on `deps:install:python`.

The task takes `--base`, `--target`, `--head`, `--pull-request` and
`--output`. An adapter, `proposed_update_between`, gathers the
`ProposedUpdate`: it computes `git merge-base` of base and head; reads
`pyproject.toml` and `uv.lock` at the merge base, the head and the target with
`git show`; lists changed files with `git diff --name-only`; and reads every
page of the pull request's commits through `run_gh`. That function, its error
and its timeout first move from `tasks/shared/github_actions_cache.py` to
`tasks/shared/gh.py`, which both callers import. The task passes the proposal
to `judge`, prints each reason for a person to read, and appends exactly one
line, `unattended=true` or `unattended=false`, to the file named by
`--output`. The verdict is never read from the task's printed output, which
`mise run` prefixes. It exits 0 for either verdict and non-zero, writing
nothing to the file, only when it cannot gather the proposal. Tests:

- an in-range `dev` update appends `unattended=true` to a file that already
  holds a line, keeping that line, and exits 0;
- a `build` update appends `unattended=false`, prints its reasons, and exits
  0;
- a reason or package name containing a newline and `unattended=true` adds no
  line to the file;
- any failing `git` or `gh` call exits non-zero with the command in the
  message and leaves the file as it was, and so does an empty changed-file
  list;
- against a real repository in `tmp_path` with a fork — an in-range `dev`
  update on the branch and a later commit on `main` touching `pyproject.toml`
  and `README.md` — the verdict is unattended, which holds only when both the
  manifests and the changed-file list are taken from the merge base;
- in the same repository, a later commit on `main` that makes the updated
  package reachable from `build` → `unattended=false`, naming the package,
  which holds only when the target is read from the tip of `main`.

#### 4. Red then green: the workflow

**File**: `tests/unit/tasks/test_dependency_update_workflow.py` (new):

- triggers on `pull_request` (`opened`, `synchronize`, `reopened`) only;
  top-level `permissions: {}`; a concurrency group per pull request with
  `cancel-in-progress: true`;
- every job runs only for a pull request authored by `dependabot[bot]`;
- `disable-auto-merge` holds only the write permissions the trial showed it
  needs, has no checkout, setup or cache step, runs on every such event whoever
  pushed, and disables auto-merge when `gh pr view` shows it enabled, retrying
  the call and failing unless `gh pr view` then shows it off, passing
  `${{ github.event.pull_request.html_url }}` with `GH_TOKEN` set;
- `classify` runs only when `github.actor` is `dependabot[bot]`, holds only
  `contents: read` and `pull-requests: read`, checks out
  `github.event.pull_request.base.sha` with `persist-credentials: false` and
  `fetch-depth: 0`, fetches the head commit and the current tip of the base
  branch without checking either out, so that a re-run judges today's `main`,
  installs
  through mise with caching off and the repository's job-token withdrawal step
  (`if: always() && github.ref != 'refs/heads/main'`), runs
  `mise run dependency-update:classify` with the event's base and head SHAs,
  the fetched tip as `--target`, `--output "$GITHUB_OUTPUT"` and `GH_TOKEN`
  set, and exposes that step's `unattended` output as a job output;
- `enable-auto-merge` `needs: [disable-auto-merge, classify]`, holds only
  `contents: write` and `pull-requests: write`, has no checkout, setup or cache
  step, runs only when `needs.classify.outputs.unattended == 'true'`, and runs
  `gh pr merge --auto --merge --match-head-commit <head.sha> <html_url>` with
  `GH_TOKEN` set;
- every job has a `timeout-minutes`;
- no state-changing step (the disabling and the enabling) has
  `continue-on-error` or an `if:` that runs it after a failure; the job-token
  withdrawal step is the one `always()` step, as every workflow requires.

Each rule is also run against a broken copy of the workflow that it must
refuse: the enabling job without `disable-auto-merge` in `needs`, its
condition loosened to `always()`, a checkout added to a job that can write,
`classify` given a write permission or losing its actor condition, and
`--match-head-commit` dropped.

The disabling step's script is run with a fake `gh`, as `_run_gate` in
`test_workflows.py` runs one but under the options GitHub gives the step (`bash
-e`, or `bash --noprofile --norc -eo pipefail` when it sets `shell: bash`), so
a retry that `-e` would cut short fails the test: auto-merge already off makes
no disable call; on is turned off; a first failure is retried; still on after
every retry exits non-zero; and `gh pr view` failing before or after exits
non-zero.

So a failed or skipped classification, a verdict that needs a person, and a
push by anyone but Dependabot all end with auto-merge off. If the disabling
job itself fails, auto-merge stays on for the earlier head, and
`--match-head-commit` is what stops the new one from merging. That is why the
trial above is an entry condition.

The action-pin, mise-floor, job-token and `continue-on-error` guards read every
workflow, so the new file must also satisfy them.

**File**: `tests/unit/tasks/test_release_job_dependencies.py` (new):
`test_no_job_with_the_release_secrets_installs_the_dev_group` takes every job
in the `publish` environment and follows its `mise run` tasks through their
`depends`. It fails if one reaches `deps:install:python`, or if a `uv run` or
`uv sync` does not name `--only-group build` in the job's steps, in mise's
`postinstall` hook, in a reached task's `run`, or in the module behind it
(`invoke_body` in `tests/unit/tasks/mise_task_graph.py`). A broken copy of each
kind proves that it can fail. It passes as soon as it is written; it holds the
reason `dev` updates may merge unattended at all. It does not follow a call
from that module into a helper elsewhere, and the README says so.

**File**: `.github/workflows/dependency-update.yml` (new), written to pass
those tests.

#### 5. Documentation

**File**: `tasks/README.md`, "Python build-dependency pins"
**Changes**:

- which updates merge unattended (the rules in step 2), and that everything
  else waits for a person: every `build`-group update, security updates
  included, and every lock-only one. A Dependabot security update that raises
  a `dev` floor inside its range merges automatically, without the cooldown;
- the repository settings relied on ("Allow auto-merge" on; the `main`
  ruleset requiring "CI passed");
- the accepted risks, the first of which the section already names for merges by
  hand: two pull requests merged against the same `main` (a
  Dependabot update with a person's change, or a version update with a
  security update) can land a combination no CI run checked, and if the lock
  has drifted the recovery is `uv lock` on the tip of `main`; a change to
  `main` after classification is not judged again; and an automatic
  merge starts no push run on `main`, so it reaches the push pipeline with the
  next push;
- recovery: re-run the failed jobs when `classify` or `enable-auto-merge`
  fails; turn auto-merge off by hand when `disable-auto-merge` fails;
- how to stop automatic merging: `gh workflow disable dependency-update.yml`
  at once, cancel any run `gh run list --workflow dependency-update.yml` still
  shows in progress, then
  `gh pr list --author app/dependabot --json number --jq '.[].number' | xargs -r -n1 gh pr merge --disable-auto`,
  and delete the workflow to make it permanent.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter "dependency_update or python_requirements or release_job_dependencies"`
- [ ] The fixtures from the first pull request of PP-1111's Phase 4 are
  committed and tested
- [ ] `mise run lint:workflows:check` (actionlint)
- [ ] `mise run check`
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] Before merging, record in the pull request description the observed
  values of "Allow auto-merge" and the ruleset's required checks
  (`gh api repos/atomicinnovation/accelerator --jq .allow_auto_merge`;
  `gh api repos/atomicinnovation/accelerator/rulesets/<id>`).
- [ ] The next in-range `dev` Dependabot pull request gets auto-merge enabled
  and merges after "CI passed"; the next in-range `build` one does not, and
  its `classify` log names the package.
- [ ] Pushing a commit by hand to a Dependabot pull request with auto-merge
  enabled withdraws it.
- [ ] The README records what the trial of the entry conditions showed.

---

## Testing Strategy

- The dependency update: every rule, each alone and in combination, and the
  packages each group reaches in the lock.
- The `dependency-update:classify` task, mocked and against a real forked
  repository, and the workflow.
- By hand: watch the first in-range `dev` update and the first `build` update
  after this lands.

## Migration Notes

To switch this off, disable the workflow, disable auto-merge on open Dependabot
pull requests, then delete the workflow (commands in the README section).
Dependabot keeps proposing updates for a person to merge.

## References

- Work item: `meta/work/PP-1116-merge-in-range-dev-dependency-updates-automatically.md`
- PP-1111's plan: `meta/plans/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling.md`
- Reviews: `meta/reviews/plans/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling-review-1.md` and
  `meta/reviews/plans/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling-review-2.md`
- Codebase research: `meta/research/codebase/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling.md`
