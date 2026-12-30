---
type: "plan-review"
id: "2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling-review-2"
title: "Plan Review: Dependency-Pinning Convention for the Build Tooling Implementation Plan"
date: "2026-12-30T01:00:25+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling"
relates_to: ["plan-review:2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling-review-1"]
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "security", "safety", "standards"]
review_number: 2
review_pass: 2
tags: []
last_updated: "2026-12-30T01:03:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Dependency-Pinning Convention for the Build Tooling Implementation Plan

**Verdict:** REVISE

This review covers the plan as revised to the user's decisions. The structure
is sound and the verdict fails closed. The weaknesses are a lock and manifest
model too narrow for the rules built on it, two tests that the first automated
updates would break, a Phase 5 that rests on behaviour nobody has yet
observed, and a premise of the `dev`-only decision that does not fully hold.

Review 1 ended with two major findings fixed but not re-reviewed. Both are now
confirmed resolved by the correctness lens. The verdict never asks whether an
update is a security update, so it needs no signal the workflow cannot read.
And it travels as one line in the file named by `--output`, then as a step
and a job output, so `mise run`'s prefixes cannot corrupt it.

### Cross-Cutting Themes

- **The model cannot express the rules** (flagged by: architecture,
  code-quality) — whole lock entries, the project's own entry and per-rule
  reasons were missing.
- **A failed withdrawal leaves auto-merge on** (flagged by: safety,
  architecture, correctness, test-coverage) — the head-commit check is the
  only backstop, and nobody has shown that it holds.
- **Literal versions in tests** (flagged by: code-quality, test-coverage) —
  the first `semver` or `circus` update would fail them.
- **`dev` packages reach the signing jobs** (flagged by: security) — through
  the cache scope on `main`, not through installation.

### Tradeoff Analysis

- **Reach vs size**: Phase 5 is the largest phase and can act on 5 of 20
  requirements. Passed back to the user.

### Findings

#### Major

- 🟡 **Architecture**: Phase 5 rests on unproven Dependabot behaviour with no gate or fallback
  **Location**: Phase 4: Dependabot version updates / Phase 5, Section 2: the dependency update
  The design assumes Dependabot's `uv` ecosystem raises an in-range floor when `versioning-strategy: increase` is set. The plan's own research calls this disputed between sources and leaves it as an open question, supported by one observed pull request (`semver`, commit 194c6a78).
- 🟡 **Architecture**: One open slot plus person-only updates leaves automatic merging mostly idle
  **Location**: Phase 4, Section 3: Documentation / Phase 5: Overview
  Two settled decisions interact: one open version update at a time, and a person for every `build` or exact-pin update. After Phase 3, 15 of the 20 declared requirements always need a person (13 in `build`, plus `ruff` and `pyrefly`).
- 🟡 **Code Quality**: The drift test hard-codes semver's floor, so every semver update breaks it
  **Location**: Phase 1, Section 2: real uv detects drift (consequence of Phases 3 and 4)
  The implemented `tests/integration/tasks/test_uv_lock_drift.py` holds `DECLARED_SEMVER = '"semver>=3.1.3,<4"'` and asserts that the literal occurs once in the real `pyproject.toml`. The settled rule that a floor always equals the locked version means every `semver` update changes that string, and the `<3.2` tightening stops admitting the locked version once `semver` reaches 3.2.
- 🟡 **Code Quality**: The lock model discards what the verdict rules must compare
  **Location**: Phase 3, Section 1: The requirement model; Phase 5, Sections 1 and 2
  Phase 3's `LockedPackage` holds only `name`, `version` and `source`, and `locked_packages` skips the project's own entry; Phase 5 adds only `dependencies: frozenset[str]`. The verdict must also detect any part of an entry changing while its version stays, anything outside the package entries changing, and changes in the project's own entry other than the `dev` specifiers.
- 🟡 **Code Quality**: A boolean `conforms` cannot supply the reasons the verdict must name
  **Location**: Phase 3, Section 1 (`conforms`); Phase 5, Section 2
  `conforms(requirement, locked) -> bool` merges three failures into one `False`: floor not the lock, ceiling not the next breaking release, and unrecognised text. Phase 5 requires floors and ceilings to be judged through `conforms` and never re-derived, yet needs one reason per broken rule, including a case that names only the ceiling.
- 🟡 **Code Quality**: More than twenty merge rules sit behind one `verdict()` with no stated structure
  **Location**: Phase 5, Section 2: The dependency update
  `DependencyUpdate` takes two manifests, two locks, the changed files and the commits, and its single `verdict()` covers more than twenty rules across four concerns: group reachability, version ranges, untouched file content and commit provenance. The plan lists test cases but does not say how the rules are organised.
- 🟡 **Test Coverage**: Two existing tests hard-code versions that Dependabot will move
  **Location**: Phase 4: Dependabot version updates
  Two existing tests copy the live manifest or lock and then assert that a literal version appears exactly once. `tests/integration/tasks/test_uv_lock_drift.py:11-12,32` expects `"semver>=3.1.3,<4"`, and `tests/unit/tasks/shared/test_cache_pins.py:270` expects `name = "circus"\nversion = "0.19.0"`.
- 🟡 **Test Coverage**: The withdraw script's behaviour is never executed by a test
  **Location**: Phase 5, Section 4: the workflow
  The `withdraw` job contains real logic: read whether auto-merge is on, disable it, retry, re-read, and fail unless it is off. The planned `test_dependency_update_workflow.py` is described as parser tests over the YAML, so it can check that the commands are present but not that the script behaves.
- 🟡 **Test Coverage**: No positive case for a dev update that moves a dev-only transitive package
  **Location**: Phase 5, Section 2: the dependency update
  The only case in the verdict list that expects an unattended merge is direct `dev` floors raised with ceilings kept. Every case in which a transitive package moves expects a person: build-only, shared, newly reached from build, or crossing its breaking release.
- 🟡 **Security**: `dev` packages share a cache scope with the signing jobs, which the plan does not state
  **Location**: Phase 5: Automatic merging of in-range `dev` updates (Section 5, accepted risks) and Current State Analysis
  The plan treats `dev` updates as safe to merge unattended because `prerelease` and `release` install only the `build` group. But after a merge, `dev` packages (pytest and its plugins) run on `main` in `test-unit` and `test-integration`.
- 🟡 **Security**: No test keeps the `dev` group out of the signing jobs
  **Location**: Phase 5, Section 4: the workflow (and Current State Analysis)
  Unattended `dev` merging depends on `prerelease` and `release` never installing the `dev` group. That is true today: their mise tasks do not depend on `deps:install:python`, and their `uv run` calls pass `--only-group build`.
- 🟡 **Safety**: A failed withdrawal leaves auto-merge on, with an unproven backstop
  **Location**: Phase 5, Section 4: The workflow, and Phase 5 Manual Verification
  The plan says a failed or skipped classification, a verdict needing a person, and a push by anyone but Dependabot all end with auto-merge withdrawn. It does not cover `withdraw` itself failing or never starting (API error, Actions outage, or `pull-requests: write` proving insufficient to disable auto-merge).
- 🟡 **Safety**: A reverted `dev` update can be proposed and merged again unattended
  **Location**: Phase 5, Section 5: Documentation, and Migration Notes
  The plan covers stopping all automatic merging and reverting a phase, but not backing out one bad update that has already merged. After a person reverts an in-range `dev` update, the manifest is below the latest release again.

#### Minor

- 🔵 **Architecture**: The lock and manifest model cannot express the rules built on it
  **Location**: Phase 3, Section 1: the requirement model / Phase 5, Sections 1-2
  `LockedPackage` carries name, version and source (plus dependencies in Phase 5), and `locked_packages` skips the project root. The verdict, however, must detect any change to a package entry while its version stays, any change outside the package entries, and any change to the project's own entry.
- 🔵 **Architecture**: A failed withdrawal leaves auto-merge on, because nothing required depends on it
  **Location**: Phase 5, Section 4: the workflow
  The safety property is that auto-merge always matches the verdict on the current head. The plan lists failed or skipped classification as safe but does not cover a failed `withdraw` job.
- 🔵 **Architecture**: Two Dependabot updates can still overlap, which the documented risk omits
  **Location**: What We're NOT Doing / Phase 5, Section 5: Documentation
  The plan says one open update at a time replaces requiring branches to be up to date, and it describes the accepted overlap risk as a Dependabot update meeting a person's change. Security updates are exempt from the one-open limit, and an in-range `dev` one can merge automatically.
- 🔵 **Architecture**: No recovery path for a transient classification failure
  **Location**: Phase 5, Sections 3-5: classification task, workflow and documentation
  `withdraw` retries its GitHub call, but `classify` depends on tool installation, a git fetch and `gh api`, and `enable` on a GitHub call, with no retry, timeout or documented recovery. A transient failure correctly leaves auto-merge off, but nothing classifies the update again until Dependabot next pushes.
- 🔵 **Code Quality**: A reachability unit test depends on live third-party dependency edges
  **Location**: Phase 5, Section 1: The packages a group reaches
  One planned test asserts that in the real `uv.lock`, `cffi` is reached from `build` and `pygments` only from `dev`. Those are facts about upstream packages at today's versions, not behaviour of `reachable`.
- 🔵 **Code Quality**: The README's exact-pin list duplicates `pyproject.toml` with nothing keeping it in step
  **Location**: Phase 3, Section 4: Name the enforcement in the convention
  Phase 3 has the README list the exact pins with the check each names. The same facts are already in the `# Exact pin: <check>: <reason>` comments, which a test enforces; the README copy has no check.
- 🔵 **Code Quality**: The task's git and gh access has no named seam, though injectable runners already exist
  **Location**: Phase 5, Section 3: The classification task
  The task computes a merge base, reads four files, lists changes, queries the GitHub API, prints reasons and writes the output file, but the plan names no collaborator for the gathering. The repository already has several `run_gh`/`GhRunner` adapters, including `tasks/shared/github_actions_cache.py`, whose errors carry the full command as this task requires.
- 🔵 **Code Quality**: "Withdraw" would mean two different things in one workflow file
  **Location**: Phase 5, Section 4: The workflow
  The new job that disables auto-merge is called `withdraw`, but the workflows and their guards already use "withdraw" for clearing mise's copy of the job token (`Withdraw mise's copy of the job token`, `withdrawals_on_main`). The new workflow contains both, and the plan's own bullets switch between the two senses.
- 🔵 **Code Quality**: The listed tests and the dataclasses disagree on the type of a bound
  **Location**: Phase 3, Section 1: The requirement model
  The first test expects `RangedRequirement(name="invoke", floor="3.0.3", ceiling="4")` with string bounds, while the dataclass declares `floor: Version` and `ceiling: Version`. The tests also build `Version("3.10.0")` from text, while the dataclass's fields are `release`, `phase` and `phase_number`, so its generated constructor does not accept that call.
- 🔵 **Test Coverage**: The workflow guards have no known-bad cases proving they can fail
  **Location**: Phase 5, Section 4: the workflow
  The plan lists many rules for `dependency-update.yml` covering permissions, job conditions, `needs`, no checkout in write-token jobs and no `continue-on-error`. It asserts them only against the one correct file.
- 🔵 **Test Coverage**: The commit-identity check is not tested against real or multi-page API responses
  **Location**: Phase 5, Section 3: the classification task
  The task reads the pull request's commits with `gh api` and requires every author and committer to be Dependabot and verified. The planned task tests cover a failing `gh` call but not the response itself.
- 🔵 **Test Coverage**: The real Dependabot fixture is described but nothing requires it before automatic merging starts
  **Location**: Phase 5: Success Criteria
  The plan says the first Dependabot pull request's files become a fixture "once" it exists, and that the committer identity is confirmed from it. Neither appears in Phase 5's success criteria.
- 🔵 **Test Coverage**: The exact-pin check accepts almost any path and has no negative cases
  **Location**: Phase 3, Section 2: the conformance test over the real manifest
  `test_every_exact_pin_names_the_check_that_depends_on_it` accepts any existing path except three named files, or any task in `mise.toml`. `# Exact pin: README.md: we like it` would pass.
- 🔵 **Correctness**: Group membership is judged at the merge base, not against the main the update merges into
  **Location**: Phase 5, Section 3: the classification task
  The classification task reads `pyproject.toml` and `uv.lock` only at the merge base and the head, so 'reachable from `dev` only' is decided without looking at the current `main`. If `main` has since gained a `build` dependency that reaches the changed package, the update is still classified as `dev`-only.
- 🔵 **Correctness**: A failed `withdraw` leaves auto-merge enabled on the new head
  **Location**: Phase 5, Section 4: the workflow
  The plan says a failed classification, a verdict that needs a person and a push by anyone but Dependabot 'all end with auto-merge withdrawn'. That holds only if the `withdraw` job succeeds.
- 🔵 **Correctness**: Equal `Version`s would have different hashes
  **Location**: Phase 3, Section 1: the requirement model
  The sketch declares `Version` as `@dataclass(frozen=True)` holding the raw `release` tuple, and says equality strips trailing zeros so that `Version("4.0") == Version("4")`. The generated `__eq__` compares the raw tuples, so a custom one is needed.
- 🔵 **Correctness**: The CPU-count guard does not cover every workflow
  **Location**: Phase 5, Section 4: the workflow (and Key Discoveries)
  The plan says `cpu_count_report_rules.py` parametrises over every workflow, so the new file must satisfy it. In the code, `workflows_held_to_the_cpu_count_report` returns only `main.yml` and CI-experiment workflows; `runtime-pin-guard.yml` has no CPU-count step for that reason.
- 🔵 **Security**: Transitive `dev` packages may skip the seven-day cooldown
  **Location**: Phase 4, Section 2 and Phase 5, Section 2: the dependency update
  The cooldown is described as making a release a week old before it is proposed, but it governs the dependency Dependabot proposes. When a raised `dev` floor makes the relock move a transitive package, that package may resolve to a version published hours earlier.
- 🔵 **Security**: The verdict does not check where a moved package's files come from
  **Location**: Phase 5, Section 2: the dependency update
  The rules need a person when a package's `source` changes, or when any part of its entry changes while its version stays. When the version does move, nothing checks the new `sdist` and `wheels` URLs.
- 🔵 **Security**: The job that runs ruff and pyrefly has no explicit token permissions
  **Location**: Phase 5, Section 5: Documentation (repository settings relied on)
  `main.yml` has no top-level `permissions`, and `check-build-system`, which installs and runs the `dev` group, declares none (`main.yml:369-405`). Its token therefore has the repository's default permissions, and on `main` mise's exported copy stays in the environment while `dev` code runs.
- 🔵 **Safety**: Reviewers are not told which build updates pull-request CI never exercises
  **Location**: Phase 2: The written convention, and Phase 4, Section 3: Documentation
  Every `build`-group update waits for a person, but the planned documentation does not say what green CI leaves untested. The live `httpx` fetch and `cryptography` signature check run in `assemble-runtime`, which is push-only (`.github/workflows/main.yml:966-1009`).
- 🔵 **Safety**: The matched-head test can merge its test commit into main
  **Location**: Phase 5, Manual Verification: the --match-head-commit check
  The manual check pushes to a test pull request after enabling auto-merge, with `withdraw` disabled, to see whether GitHub refuses the new head. If GitHub does not refuse, the test commit merges.
- 🔵 **Standards**: The CPU-count guard does not apply to every workflow
  **Location**: Phase 5, Section 4: the workflow (and Key Discoveries)
  The plan says the guards in `test_workflows.py`, `cpu_count_report_rules.py` and `test_job_token_workflow.py` parametrise over every workflow, so `dependency-update.yml` must satisfy them all. `workflows_held_to_the_cpu_count_report` returns only `main.yml` and CI-experiment workflows, and `test_a_workflow_without_the_experiment_trigger_is_not_held` asserts that `runtime-pin-guard.yml` is not held.
- 🔵 **Standards**: Documented `uv run` commands still omit `--frozen`
  **Location**: Phase 2: The written convention
  The convention requires `uv run --frozen` everywhere under `tasks/`, but commands the repository tells contributors to type still omit the flag: `CLAUDE.md:159` and `:172`, `tasks/README.md:1796`, and `.claude/skills/orchestrate-work/reference/contributing.md:29`. The source scan reads only `.py` files under `tasks/`, and no phase mentions these sites.
- 🔵 **Standards**: The new CI table row omits half of `check-build-system`
  **Location**: Phase 2: `tasks/README.md` "CI job → local command" table
  The plan maps `check-build-system` to `mise run build-system:check` alone. That job also runs `mise run scripts:check` (`main.yml:404-405`), as the README's "Surviving thin shell" section says.
- 🔵 **Standards**: Retained usage comments restate imports, and one is incomplete
  **Location**: Phase 3, Section 3: rewrite `pyproject.toml`
  The rewritten `pyproject.toml` keeps comments saying where `httpx` and `cryptography` are used. The project treats comments as a last resort, and a search for the import gives the same answer.

#### Suggestions

- 🔵 **Code Quality**: Record why version ordering is hand-written instead of using `packaging`
  **Location**: Phase 3, Section 1: The requirement model
  The plan hand-writes PEP 440 phases, ordering, trailing-zero equality and name normalisation. It explains avoiding a general PEP 508 parser, but not why it re-implements version comparison, which `packaging` provides and `uv.lock` already resolves for the `dev` group through `pytest`.
- 🔵 **Safety**: The stop procedure can race a workflow run already in progress
  **Location**: Phase 5, Section 5: Documentation (how to stop automatic merging)
  The stop procedure disables the workflow and then turns off auto-merge on open Dependabot pull requests. Disabling a workflow prevents new runs but is not a documented way to cancel one in progress, so a run that has passed classification could enable auto-merge after the second command.
- 🔵 **Standards**: `Version` shares its name with the `semver.Version` used across `tasks/`
  **Location**: Phase 3, Section 1: the requirement model
  The new class is called plain `Version`, while `tasks/version.py`, `tasks/github.py` and the pin guard use `semver.Version`, which follows different ordering rules. The existing precedent for a scheme-specific version type is qualified: `ChromiumVersion` with `ChromiumVersionError`.
- 🔵 **Standards**: The task description omits the networked and arguments notes
  **Location**: Phase 5, Section 3: the classification task
  `dependency-update:classify` calls `gh api` and needs four options after `--`, but its `mise.toml` description mentions neither. Comparable tasks do: the `ci-experiment:*` descriptions end with notes such as `(networked; arguments after --)`, and `vendor:guard-pins` says it is networked.
- 🔵 **Standards**: The `build-system:check` summaries do not mention the lock check
  **Location**: Phase 2: The written convention
  `build-system:check` now runs the lock drift check, but the component table at `tasks/README.md:20`, the task's description at `mise.toml:773` and the table at `CONTRIBUTING.md:137` still list only the earlier contents. No remaining phase updates them.

### Strengths

- ✅ The drift check lands first and guards every later change.
- ✅ The rules sit in dependency-free modules, apart from the task and the workflow.
- ✅ Every unreadable, ambiguous or shared case waits for a person, and says why.
- ✅ Classification runs base-branch code with a read-only token; the jobs that can write run no checkout.
- ✅ Groups are judged by walking the lock before and after the update.

### Recommended Changes

1. **Model both files once, and name each departure** (addresses: the model, `conforms`, verdict structure and `Version` findings).
2. **Give Phase 5 entry conditions** (addresses: unproven Dependabot behaviour, the failed withdrawal, the fixture and the matched-head trial).
3. **Free the two tests from literal versions** before Dependabot is switched on.
4. **Run the disabling script and broken workflow copies in tests**, and hold the signing jobs to the `build` group with a test.
5. **Judge the target branch too**, and check artefact hosts and hashes.
6. **Document** the busy slot, updates a green pull request does not exercise, backing out one update, recovery and overlap.
7. **Pass back** the shared cache scope, the worth of Phase 5 and the transitive cooldown.

## Per-Lens Results

### Architecture

**Summary**: The structure is sound. A dependency-free domain core holds the rules, thin tasks and a workflow surround it, the drift gate lands before any automation, and the classifier runs trusted base code without a write token. The main weaknesses are at the edges. Phase 5 depends on Dependabot behaviour that is only observed after Phase 4 merges, and the plan has no gate or fallback for it. The single update slot will usually be held by updates that need a person, which leaves the automatic path mostly idle. The lock and manifest model is also too narrow for the rules built on it.

**Strengths**:

- Functional core and imperative shell are cleanly separated: the requirement model and the verdict are pure, dependency-free modules, and git, gh and output writing stay in the task.
- Phase order is deliberate: the drift check lands before the rewrite and the automation, so every later change to pyproject.toml is checked by it.
- The workflow splits privileges across withdraw, classify and enable. The job that runs repository code holds no write permission, and the jobs that can write run no checkout.
- The verdict fails closed: unreadable input, unknown requirement shapes, lock-only moves and shared transitive packages all go to a person, and each reason is reported.
- Reachability is computed by walking the lock and errs towards reaching too much. That is the safe direction, because uv.lock records groups for direct dependencies only.
- The new gate reuses the existing lint-gate registration and wiring guard, so it needs no new CI job and no change to the required checks.

**Findings**:

#### Phase 5 rests on unproven Dependabot behaviour with no gate or fallback

**Severity**: major | **Confidence**: medium | **Location**: Phase 4: Dependabot version updates / Phase 5, Section 2: the dependency update

The design assumes Dependabot's `uv` ecosystem raises an in-range floor when `versioning-strategy: increase` is set. The plan's own research calls this disputed between sources and leaves it as an open question, supported by one observed pull request (`semver`, commit 194c6a78). The plan checks it only as a manual step after Phase 4 merges and does not say what happens if it fails. Phase 5 also needs the committer identity and a fixture from that first pull request, so the claim that each phase merges on its own does not hold for Phase 5.

**Impact**: If Dependabot moves only the lock for in-range updates, every such update fails the conformance test, holds the single open slot and is classified as lock-only. The mechanism would then produce only manual repairs, and Phase 5 would never merge anything.

**Suggestion**: Make Phase 4's first pull request an explicit entry gate for Phase 5, covering floor raised, ceiling kept, committer identity recorded and fixture captured. State the fallback if the floor is not raised, for example stopping before Phase 5 and returning the question to the user.

#### One open slot plus person-only updates leaves automatic merging mostly idle

**Severity**: major | **Confidence**: medium | **Location**: Phase 4, Section 3: Documentation / Phase 5: Overview

Two settled decisions interact: one open version update at a time, and a person for every `build` or exact-pin update. After Phase 3, 15 of the 20 declared requirements always need a person (13 in `build`, plus `ruff` and `pyrefly`). Only `pytest`, `pytest-mock`, `pytest-xdist`, `types-pyyaml` and `jsonschema` can ever merge unattended. The plan says a waiting update holds the slot, but not that this will be the usual state.

**Impact**: Throughput for all updates becomes the speed of human review. An unattended `dev` update can be proposed only when no person-only update is waiting, so Phase 5's machinery delivers far less than its overview suggests, and a neglected pull request silently stops version updates.

**Suggestion**: State this consequence and the 5-of-20 figure in the plan and the README, and name who clears the slot and how often. Confirm with the user that Phase 5 is still worth its size on that basis, without reopening the limit itself.

#### The lock and manifest model cannot express the rules built on it

**Severity**: minor | **Confidence**: high | **Location**: Phase 3, Section 1: the requirement model / Phase 5, Sections 1-2

`LockedPackage` carries name, version and source (plus dependencies in Phase 5), and `locked_packages` skips the project root. The verdict, however, must detect any change to a package entry while its version stays, any change outside the package entries, and any change to the project's own entry. The manifest side has only `parse(str)`, with no reader for requirements by group, although the conformance test, the `dev`-only rule and `reachable`'s roots all need one. `tasks/shared/cache_pins.py:108-112` already has a separate `uv.lock` version reader that the plan does not mention.

**Impact**: `dependency_update.py` will have to parse raw TOML beside the model, so knowledge of the `uv.lock` and `pyproject.toml` formats ends up spread over several modules that must change together.

**Suggestion**: Define two readers in `python_requirements.py`: a manifest (requirements by group, plus everything else) and a lock (project entry, packages with their full entry, plus the remainder). Build the conformance test, `reachable` and the verdict on them, and have `cache_pins` read locked versions through the same reader or record why it stays separate.

#### A failed withdrawal leaves auto-merge on, because nothing required depends on it

**Severity**: minor | **Confidence**: medium | **Location**: Phase 5, Section 4: the workflow

The safety property is that auto-merge always matches the verdict on the current head. The plan lists failed or skipped classification as safe but does not cover a failed `withdraw` job. That job is not a required check, and only "CI passed" gates the merge. If `withdraw` fails or never gets a runner after a second push, auto-merge enabled for the earlier head can remain on. Whether `--match-head-commit` still protects at merge time is left to a manual check after Phase 5 is live, with no action given if the answer is no.

**Impact**: An API or runner failure during a later push could let an unclassified head merge once CI passes, so this path fails open while the rest of the design fails closed.

**Suggestion**: Test the head-commit behaviour on a trial pull request before switching Phase 5 on, and make the result an entry condition. If GitHub checks the SHA only when auto-merge is enabled, either record the residual risk with the other accepted ones or make a failed withdrawal block "CI passed".

#### Two Dependabot updates can still overlap, which the documented risk omits

**Severity**: minor | **Confidence**: high | **Location**: What We're NOT Doing / Phase 5, Section 5: Documentation

The plan says one open update at a time replaces requiring branches to be up to date, and it describes the accepted overlap risk as a Dependabot update meeting a person's change. Security updates are exempt from the one-open limit, and an in-range `dev` one can merge automatically. A version update and a security update can therefore both be open and both merge unattended against the same `main`.

**Impact**: Two unattended merges can combine into a `uv.lock` that no CI run checked. Because an automatic merge starts no push run, any drift would first appear as a `check-build-system` failure on an unrelated pull request or the next push.

**Suggestion**: Keep the accepted decision, but correct the "What We're NOT Doing" wording and add this case to the README's accepted risks, with the recovery: run `uv lock` on `main`'s tip and merge the result.

#### No recovery path for a transient classification failure

**Severity**: minor | **Confidence**: medium | **Location**: Phase 5, Sections 3-5: classification task, workflow and documentation

`withdraw` retries its GitHub call, but `classify` depends on tool installation, a git fetch and `gh api`, and `enable` on a GitHub call, with no retry, timeout or documented recovery. A transient failure correctly leaves auto-merge off, but nothing classifies the update again until Dependabot next pushes. The repository's existing `gh` transport (`tasks/shared/ci_timing/gh_api.py`) sets a timeout; the plan neither reuses it nor asks for one.

**Impact**: An eligible `dev` update can sit unmerged after a passing failure while holding the single open slot, which looks the same as an update waiting for a person.

**Suggestion**: Give the jobs a `timeout-minutes` and the `gh` call a timeout, reusing the existing transport if it fits. Add a README line saying that a failed `classify` or `enable` job is recovered by re-running the workflow's failed jobs.

### Code Quality

**Summary**: The plan separates pure domain logic from the workflow and task shell, and drives both by tests. The weak point is the Phase 3 domain model: as typed, it cannot support several Phase 5 rules or name the reasons those rules require. A Phase 1 test and some planned ones also hard-code live dependency facts that the update mechanism is meant to change. The findings are design gaps to settle before Phases 3 and 5 are coded; none is critical.

**Strengths**:

- The domain (version, requirement, locked package, update, verdict) is kept in dependency-free modules, apart from the invoke task and the workflow, so the merge rules can be tested without GitHub, git or uv.
- Parsing and classification fail closed: unreadable input becomes UnrecognisedRequirement or a named reason, not a permissive default.
- Deriving may_merge_unattended from an empty reasons tuple means the decision and its explanation cannot disagree, and a waiting update says why in the log.
- The machine-read result goes to a file named by --output, separate from the human-readable output, so mise's line prefixes and hostile package names cannot corrupt it.
- Phase 1 follows the existing lint-gate pattern (task, registration, wiring guard) and gives an actionable failure message.
- Lock comparisons are scripted with exact expected output and a stop condition, so the rewrite is easy to verify.

**Findings**:

#### The drift test hard-codes semver's floor, so every semver update breaks it

**Severity**: major | **Confidence**: high | **Location**: Phase 1, Section 2: real uv detects drift (consequence of Phases 3 and 4)

The implemented `tests/integration/tasks/test_uv_lock_drift.py` holds `DECLARED_SEMVER = '"semver>=3.1.3,<4"'` and asserts that the literal occurs once in the real `pyproject.toml`. The settled rule that a floor always equals the locked version means every `semver` update changes that string, and the `<3.2` tightening stops admitting the locked version once `semver` reaches 3.2. The plan does not state this consequence.

**Impact**: The first Dependabot `semver` pull request fails `test:integration:tasks` with a bare `assert 0 == 1` that has nothing to do with drift, and someone must hand-edit a test each time.

**Suggestion**: Add a Phase 3 step that makes the test independent of the declared versions. Either use a small self-contained manifest and lock in `tmp_path`, or make an edit that works for any version, such as parsing the current `semver` requirement and appending a redundant bound.

#### The lock model discards what the verdict rules must compare

**Severity**: major | **Confidence**: high | **Location**: Phase 3, Section 1: The requirement model; Phase 5, Sections 1 and 2

Phase 3's `LockedPackage` holds only `name`, `version` and `source`, and `locked_packages` skips the project's own entry; Phase 5 adds only `dependencies: frozenset[str]`. The verdict must also detect any part of an entry changing while its version stays, anything outside the package entries changing, and changes in the project's own entry other than the `dev` specifiers. None of these can be expressed in that model.

**Impact**: The implementer will parse the lock a second time inside `dependency_update.py`, leaving two readings of one file that can diverge in the code that decides what merges unattended.

**Suggestion**: Model the whole file once, for example a `Lockfile` with `packages`, `project_entry` and `remaining_settings`, where each `LockedPackage` keeps its full parsed entry for equality. Add a matching `Manifest` with its groups and everything outside `[dependency-groups]`. State in the plan that Phase 5 builds on these types.

#### A boolean `conforms` cannot supply the reasons the verdict must name

**Severity**: major | **Confidence**: high | **Location**: Phase 3, Section 1 (`conforms`); Phase 5, Section 2

`conforms(requirement, locked) -> bool` merges three failures into one `False`: floor not the lock, ceiling not the next breaking release, and unrecognised text. Phase 5 requires floors and ceilings to be judged through `conforms` and never re-derived, yet needs one reason per broken rule, including a case that names only the ceiling.

**Impact**: `DependencyUpdate` will have to re-derive the floor and ceiling checks to explain itself, which the plan forbids. The manifest conformance test will also fail without saying which bound is wrong.

**Suggestion**: Return the violations, for example `departures(requirement, locked) -> tuple[Departure, ...]` with a named case per rule, and define conformance as none. Use the same values for the test's failure message and the verdict's reasons.

#### More than twenty merge rules sit behind one `verdict()` with no stated structure

**Severity**: major | **Confidence**: medium | **Location**: Phase 5, Section 2: The dependency update

`DependencyUpdate` takes two manifests, two locks, the changed files and the commits, and its single `verdict()` covers more than twenty rules across four concerns: group reachability, version ranges, untouched file content and commit provenance. The plan lists test cases but does not say how the rules are organised.

**Impact**: Adding cases one at a time invites one long method in the module that decides what reaches `main` without a person. A maintainer could not easily see which rules exist or whether removing one is safe.

**Suggestion**: Specify the shape in the plan: small pure rules, each named in domain language and returning its reasons (for example `packages_outside_dev`, `ceilings_moved`, `untrusted_commits`), with `verdict()` only concatenating them. Parse the raw text into the manifest and lock types first, so the unreadable-input case is handled in one place.

#### A reachability unit test depends on live third-party dependency edges

**Severity**: minor | **Confidence**: high | **Location**: Phase 5, Section 1: The packages a group reaches

One planned test asserts that in the real `uv.lock`, `cffi` is reached from `build` and `pygments` only from `dev`. Those are facts about upstream packages at today's versions, not behaviour of `reachable`.

**Impact**: An ordinary update, such as `pytest` dropping `pygments` or a `build` package adding it, fails a unit test although nothing in the repository is wrong.

**Suggestion**: Assert the edges against a trimmed lock excerpt committed as a fixture. If a test over the real lock is wanted, keep it to properties that survive updates, such as every declared root resolving without `UnlockedPackageError`.

#### The README's exact-pin list duplicates `pyproject.toml` with nothing keeping it in step

**Severity**: minor | **Confidence**: high | **Location**: Phase 3, Section 4: Name the enforcement in the convention

Phase 3 has the README list the exact pins with the check each names. The same facts are already in the `# Exact pin: <check>: <reason>` comments, which a test enforces; the README copy has no check. The work item asks for the convention to be stated once and not restated per dependency.

**Impact**: The list goes stale the first time a pin is added, removed or converted to a range, and readers then have two conflicting sources.

**Suggestion**: Drop the list. Have the README describe the comment format and point to `pyproject.toml` for the current pins.

#### The task's git and gh access has no named seam, though injectable runners already exist

**Severity**: minor | **Confidence**: medium | **Location**: Phase 5, Section 3: The classification task

The task computes a merge base, reads four files, lists changes, queries the GitHub API, prints reasons and writes the output file, but the plan names no collaborator for the gathering. The repository already has several `run_gh`/`GhRunner` adapters, including `tasks/shared/github_actions_cache.py`, whose errors carry the full command as this task requires.

**Impact**: Without direction the task body becomes one long function tested by matching mocked command strings, and probably gains yet another copy of the `gh` wrapper.

**Suggestion**: Name an adapter in the plan that gathers a `DependencyUpdate` from the refs and pull request, takes an injected runner, and reuses the existing `run_gh`. Leave the task to call it, print the reasons and append the line.

#### "Withdraw" would mean two different things in one workflow file

**Severity**: minor | **Confidence**: high | **Location**: Phase 5, Section 4: The workflow

The new job that disables auto-merge is called `withdraw`, but the workflows and their guards already use "withdraw" for clearing mise's copy of the job token (`Withdraw mise's copy of the job token`, `withdrawals_on_main`). The new workflow contains both, and the plan's own bullets switch between the two senses.

**Impact**: A maintainer reading `needs: [withdraw, classify]` or a guard failure about a withdrawal step can easily take one for the other, and both are security-relevant.

**Suggestion**: Name the jobs after their effect, such as `disable-auto-merge` and `enable-auto-merge`, and keep "withdraw" for the job token.

#### The listed tests and the dataclasses disagree on the type of a bound

**Severity**: minor | **Confidence**: high | **Location**: Phase 3, Section 1: The requirement model

The first test expects `RangedRequirement(name="invoke", floor="3.0.3", ceiling="4")` with string bounds, while the dataclass declares `floor: Version` and `ceiling: Version`. The tests also build `Version("3.10.0")` from text, while the dataclass's fields are `release`, `phase` and `phase_number`, so its generated constructor does not accept that call.

**Impact**: The first red test cannot pass against the specified model, so the implementer must guess which is intended and may settle on strings, losing the typed comparison the rules rely on.

**Suggestion**: Keep `Version` as the field type, add a named constructor such as `Version.parse(text)`, and write the example tests with it.

#### Record why version ordering is hand-written instead of using `packaging`

**Severity**: suggestion | **Confidence**: medium | **Location**: Phase 3, Section 1: The requirement model

The plan hand-writes PEP 440 phases, ordering, trailing-zero equality and name normalisation. It explains avoiding a general PEP 508 parser, but not why it re-implements version comparison, which `packaging` provides and `uv.lock` already resolves for the `dev` group through `pytest`.

**Impact**: The repository takes on a subtle version algebra that decides which updates merge unattended, and the next maintainer will ask why without finding an answer.

**Suggestion**: Either declare `packaging` in the `build` group and wrap its `Version` with `next_breaking_release`, keeping the narrow requirement parser, or add a Decision Log entry giving the reason for the hand-written version. Declaring it would make `packaging` a `build`-reached package, so its updates would then wait for a person.

### Test Coverage

**Summary**: The testing strategy is strong and suits the risk. The domain rules are unit-tested one at a time, real uv proves drift detection, and a real forked repository covers the merge-base logic. The main gaps are in the parts that must work unattended. Two existing tests hard-code versions that Dependabot will move, the withdraw and enable workflow is checked only as text, and no test shows that a legitimate dev update with a moving transitive package is allowed.

**Strengths**:

- Phase 1 runs the real task against real uv, with and without UV_FROZEN=1, and asserts that the lock bytes are unchanged. A dropped --check or a dropped environment override would therefore be caught.
- The verdict tests require the reason to be named, not just a refusal. One case also checks that only the broken rule is reported, which guards against tests passing for the wrong reason.
- The classification task is tested against a real forked repository in which main has moved on. That catches the mistake of comparing against the base tip instead of the merge base.
- Failure behaviour is specified as tests: failing git or gh calls, an empty changed-file list, newline injection into the output file, and preservation of existing output lines.
- The conformance test checks the real manifest against the real lock, using the same domain functions that have synthetic negative cases.

**Findings**:

#### Two existing tests hard-code versions that Dependabot will move

**Severity**: major | **Confidence**: high | **Location**: Phase 4: Dependabot version updates

Two existing tests copy the live manifest or lock and then assert that a literal version appears exactly once. `tests/integration/tasks/test_uv_lock_drift.py:11-12,32` expects `"semver>=3.1.3,<4"`, and `tests/unit/tasks/shared/test_cache_pins.py:270` expects `name = "circus"\nversion = "0.19.0"`. Phase 4 raises floors and locked versions, so the first semver or circus update fails its tests although nothing is wrong with the update. The plan mentions neither test.

**Impact**: Those pull requests go red for a reason unrelated to compatibility and need a hand-made commit. With one open update allowed, each blocks every later version update until someone fixes it.

**Suggestion**: Add a step before the Dependabot configuration that removes the literals. Derive the semver requirement from the copied manifest, or use a small self-contained project. Read the current circus version from the lock before rewriting it, as `_set_pin` in the same file already does for pins. Then check that no other test holds a literal Python dependency version read from the live files.

#### The withdraw script's behaviour is never executed by a test

**Severity**: major | **Confidence**: high | **Location**: Phase 5, Section 4: the workflow

The `withdraw` job contains real logic: read whether auto-merge is on, disable it, retry, re-read, and fail unless it is off. The planned `test_dependency_update_workflow.py` is described as parser tests over the YAML, so it can check that the commands are present but not that the script behaves. The repository already runs workflow scripts in tests (`_run_gate` in `tests/unit/tasks/test_workflows.py:858-880`) and has a fake `gh` (`fake_gh_on_path` in `tests/unit/tasks/ci_experiment/actions_api.py`).

**Impact**: An inverted condition, a swallowed error or a retry loop that exits 0 would pass every planned test. Auto-merge would then stay enabled on a commit nobody classified, which is the failure this job exists to prevent.

**Suggestion**: Extract the step's `run` text and execute it under bash with a stub `gh`. Cover these cases: already off (no disable call); on, then disabled; a first disable that fails and a retry that succeeds; still on after every retry (non-zero exit); and `gh pr view` itself failing, both before and after the disable (non-zero exit).

#### No positive case for a dev update that moves a dev-only transitive package

**Severity**: major | **Confidence**: high | **Location**: Phase 5, Section 2: the dependency update

The only case in the verdict list that expects an unattended merge is direct `dev` floors raised with ceilings kept. Every case in which a transitive package moves expects a person: build-only, shared, newly reached from build, or crossing its breaking release. No test says that a `dev` floor raised together with an in-range move of a `dev`-only transitive package, such as `pytest` with `pluggy`, may merge.

**Impact**: An implementation that refuses every transitive change, or whose reachability walk wrongly marks transitive packages as shared, would pass the whole list. The feature would then silently merge less than the agreed rule, and only live use would show it.

**Suggestion**: Add a case that raises a `dev` floor and moves a `dev`-only transitive package within its breaking release, expecting an unattended verdict with no reasons. This is the direct counterpart of the build-only and shared transitive cases.

#### The workflow guards have no known-bad cases proving they can fail

**Severity**: minor | **Confidence**: high | **Location**: Phase 5, Section 4: the workflow

The plan lists many rules for `dependency-update.yml` covering permissions, job conditions, `needs`, no checkout in write-token jobs and no `continue-on-error`. It asserts them only against the one correct file. The repository's comparable guards also run against deliberately broken copies (`_BAD_MUTATIONS` in `tests/unit/tasks/test_workflows.py:469-485` and the fixtures in `test_job_token_workflow.py`).

**Impact**: A loosely written assertion, such as a substring match on an `if:` that also accepts an added `||`, would look like protection while missing the regression it is meant to catch.

**Suggestion**: Add a parametrised set of mutations that each guard must reject. Include `enable` without `withdraw` in `needs`, `enable`'s condition loosened to `always()`, a checkout added to a write-token job, `classify` given a write permission, `--match-head-commit` dropped, and `classify` without its actor condition.

#### The commit-identity check is not tested against real or multi-page API responses

**Severity**: minor | **Confidence**: medium | **Location**: Phase 5, Section 3: the classification task

The task reads the pull request's commits with `gh api` and requires every author and committer to be Dependabot and verified. The planned task tests cover a failing `gh` call but not the response itself. No case covers a second page (GitHub returns 30 commits a page by default) or a list that does not end at `--head`. The plan captures only the manifests and locks of the first Dependabot pull request, plus the committer identity.

**Impact**: If only the first page is read, a person's later commit goes unseen, and mocks written from memory would not reveal a wrong field name or shape.

**Suggestion**: Save the commits response from the first Dependabot pull request as a fixture beside its manifests. Add cases for an unverified or human commit on a second page, and for a commit list whose last entry is not the classified head, each ending without an unattended verdict.

#### The real Dependabot fixture is described but nothing requires it before automatic merging starts

**Severity**: minor | **Confidence**: high | **Location**: Phase 5: Success Criteria

The plan says the first Dependabot pull request's files become a fixture "once" it exists, and that the committer identity is confirmed from it. Neither appears in Phase 5's success criteria. The first pull request may also be a `build` update, which would only exercise the refusal path.

**Impact**: Phase 5 could merge with only hand-written locks behind its verdicts. Those can miss what Dependabot's own uv writes, for example a changed top-level lock field, which the rules would treat as needing a person every time.

**Suggestion**: Make the captured fixture and the confirmed identity automated success criteria for Phase 5. If no real in-range `dev` update has arrived by then, generate one by running the pinned `uv lock` on a copy with a raised `dev` floor, and add the Dependabot-written one when it appears.

#### The exact-pin check accepts almost any path and has no negative cases

**Severity**: minor | **Confidence**: high | **Location**: Phase 3, Section 2: the conformance test over the real manifest

`test_every_exact_pin_names_the_check_that_depends_on_it` accepts any existing path except three named files, or any task in `mise.toml`. `# Exact pin: README.md: we like it` would pass. The matching logic lives in the test and runs only against three correct comments, so nothing shows that it rejects a bad one.

**Impact**: The rule that an exact pin must be backed by a check can be satisfied by a comment that names no check, which weakens the convention this work introduces.

**Suggestion**: Accept only a test file under `tests/` or a declared `mise` task. Move the comment check into a small helper with cases for a missing comment, a missing reason, a path that is not a test and an unknown task.

### Correctness

**Summary**: The plan's logic is largely sound. The verdict reaches the `enable` job as one line in the file named by `--output`, then a step output and a job output, so `mise run` prefixing cannot corrupt it, and a missing or failed classification leaves `enable` skipped. None of the verdict's inputs (git contents at two SHAs, the pull request's commits and their verification) appears to need more than the read permissions `classify` holds, and it never asks whether an update is a security update. The remaining gaps are a verdict judged only against the merge base, a withdrawal that leaves auto-merge on if it fails, a hash/equality mismatch in the `Version` sketch, and one wrong claim about a workflow guard.

**Strengths**:

- The verdict channel is well designed: exactly one line is appended to the `--output` file, reasons containing newlines cannot add lines, and `enable` requires the literal value 'true', so skipped, failed and empty classifications all fail closed.
- The plan recognises that the workflow token cannot tell whether an update is a security update, and makes the verdict independent of it: `build`-group and lock-only updates wait for a person, and in-range `dev` updates merge either way.
- Requiring every changed package to be `dev`-only both before and after the update, using reachability through the lock, correctly handles shared and newly shared transitive packages. The current `uv.lock` supports the examples: `cffi` is reached through `cryptography`, and `pygments` only through `pytest` once `rich` is gone.
- The expected lock difference for removing `rich` matches `uv.lock`: `markdown-it-py` is listed only by `rich`, `mdurl` only by `markdown-it-py`, and `pygments` is still needed by `pytest`.
- `enable` needs both `withdraw` and `classify`, runs in a per-pull-request concurrency group and is bound to the head SHA, which orders the auto-merge transitions correctly within and across runs.

**Findings**:

#### Group membership is judged at the merge base, not against the main the update merges into

**Severity**: minor | **Confidence**: medium | **Location**: Phase 5, Section 3: the classification task

The classification task reads `pyproject.toml` and `uv.lock` only at the merge base and the head, so 'reachable from `dev` only' is decided without looking at the current `main`. If `main` has since gained a `build` dependency that reaches the changed package, the update is still classified as `dev`-only. The same happens if `main` changes after auto-merge is enabled, because no pull-request event re-runs the verdict. The accepted risk in the plan covers an untested combination, not this case.

**Impact**: If the two lock edits merge without a conflict, a package the `build` group installs can move without a person, which breaks the user's rule that every `build`-group update needs one.

**Suggestion**: Also require every changed package to be `dev`-only in the manifest and lock at `--base` (the event's base SHA, which is already checked out), keeping the diff itself relative to the merge base. State the remaining window, between enabling and merging, among the accepted risks in the README.

#### A failed `withdraw` leaves auto-merge enabled on the new head

**Severity**: minor | **Confidence**: medium | **Location**: Phase 5, Section 4: the workflow

The plan says a failed classification, a verdict that needs a person and a push by anyone but Dependabot 'all end with auto-merge withdrawn'. That holds only if the `withdraw` job succeeds. If it fails, `enable` is skipped, but auto-merge enabled for an earlier head stays on, and the only required check, 'CI passed' in `main.yml`, does not depend on this workflow. The plan also gives `withdraw` only `pull-requests: write` and does not show that this permission is enough to disable auto-merge; I could not confirm it from the repository.

**Impact**: An unclassified head can merge on green CI. If the permission turns out to be insufficient, this happens on every push after auto-merge was enabled, not only during an API failure.

**Suggestion**: Confirm the permission on a test pull request before Phase 5 merges, rather than through the manual check afterwards. Qualify the claim in the plan, and have the README say that a red `withdraw` job means auto-merge must be disabled by hand.

#### Equal `Version`s would have different hashes

**Severity**: minor | **Confidence**: high | **Location**: Phase 3, Section 1: the requirement model

The sketch declares `Version` as `@dataclass(frozen=True)` holding the raw `release` tuple, and says equality strips trailing zeros so that `Version("4.0") == Version("4")`. The generated `__eq__` compares the raw tuples, so a custom one is needed. With a custom `__eq__`, a frozen dataclass still generates `__hash__` from the raw fields, so the two equal versions hash differently.

**Impact**: Sets and dictionaries holding versions, or the frozen requirement and package dataclasses that contain them, would treat equal values as distinct, which could make a later comparison report a change that did not happen.

**Suggestion**: Strip trailing zeros once, when a `Version` is constructed, so the generated equality and hash are both correct and `__lt__` needs no separate stripping. Add a test that `hash(Version("4.0")) == hash(Version("4"))`.

#### The CPU-count guard does not cover every workflow

**Severity**: minor | **Confidence**: high | **Location**: Phase 5, Section 4: the workflow (and Key Discoveries)

The plan says `cpu_count_report_rules.py` parametrises over every workflow, so the new file must satisfy it. In the code, `workflows_held_to_the_cpu_count_report` returns only `main.yml` and CI-experiment workflows; `runtime-pin-guard.yml` has no CPU-count step for that reason. The action-pin, mise-floor and job-token guards do cover every workflow file.

**Impact**: An implementer could add CPU-count steps to `withdraw`, `classify` and `enable` that nothing requires, including to the two jobs that hold write permissions and are meant to stay minimal.

**Suggestion**: Remove `cpu_count_report_rules.py` from the guards listed in Phase 5 and in Key Discoveries, and name the action-pin, mise-floor and job-token guards as the ones that apply.

### Security

**Summary**: The Phase 5 workflow is well separated: untrusted input is parsed by base-branch code under a read-only token, the write-token jobs run no repository code, and every unclear outcome fails closed. The main weakness is the premise that `dev` packages are safely separated from the release signing jobs. `dev` code runs on `main` with an `actions: write` token, in the same Actions cache scope those jobs restore from, and no test keeps the signing jobs on the `build` group alone. The verdict also leaves two supply-chain gaps: transitive packages can skip the cooldown, and artifact URLs are not checked.

**Strengths**:

- `classify` runs the base branch's code, only reads the head's files through `git show`, holds read-only permissions, uses no cache and does not persist credentials, so a pull request cannot change the code that judges it.
- `withdraw` and `enable`, the only jobs with write permissions, have no checkout, setup or cache step, so no dependency or repository code runs beside a write token.
- Auto-merge defaults to off: it is withdrawn on every push, re-enabled only on an explicit `true`, bound to the head commit with `--match-head-commit`, and a failed or skipped classification leaves it off.
- The verdict goes to a file rather than being read from printed output, and a test covers newline injection of `unattended=true` through a package name or reason.
- Group membership comes from walking the lock before and after the update, which catches transitive packages shared with `build` or moving into it. Changes to `source`, or to an entry whose version stays the same, need a person.

**Findings**:

#### `dev` packages share a cache scope with the signing jobs, which the plan does not state

**Severity**: major | **Confidence**: medium | **Location**: Phase 5: Automatic merging of in-range `dev` updates (Section 5, accepted risks) and Current State Analysis

The plan treats `dev` updates as safe to merge unattended because `prerelease` and `release` install only the `build` group. But after a merge, `dev` packages (pytest and its plugins) run on `main` in `test-unit` and `test-integration`. Those jobs hold `actions: write`, receive `GH_TOKEN` on `main` (`main.yml:27-29,101-105`), and keep mise's exported token there because the withdrawal step is skipped on `main`. `prerelease` waits for those jobs, then restores the mise tool cache and the cargo cache from the same `main` cache scope (`main.yml:1162-1201`) before its Sign step. The `release` job does the same.

**Impact**: A compromised `dev` release that merges unattended could delete a cache entry and, by using the runner's cache credentials, replace it with altered tools or build outputs. The signing job would then run or sign them, defeating the reason `build` updates need a person. The code confirms the shared scope and the token; the cache-write step is a known technique that I did not test here.

**Suggestion**: Before Phase 5, stop `prerelease` and `release` restoring caches (`cache: false` on mise-action and no rust-cache step) and hold that with a workflow test. If the slower release build is unacceptable, put this path to the user as an explicit accepted risk and list it in the README.

#### No test keeps the `dev` group out of the signing jobs

**Severity**: major | **Confidence**: high | **Location**: Phase 5, Section 4: the workflow (and Current State Analysis)

Unattended `dev` merging depends on `prerelease` and `release` never installing the `dev` group. That is true today: their mise tasks do not depend on `deps:install:python`, and their `uv run` calls pass `--only-group build`. The plan records it as an observation and adds no test for it. One new `depends = ["deps:install:python"]` on a task those jobs reach would break it, and so would a `uv run --frozen` that names no group, because uv includes `dev` by default. The Phase 1 source scan accepts that second form.

**Impact**: An ordinary later edit could put automatically merged packages in the job that holds the release signing key and the releaser app's private key, with every check still green.

**Suggestion**: Add a test in Phase 5, before auto-merge is enabled. For every job using the `publish` environment, it should follow the `mise run` tasks through their `depends` and fail if any reaches `deps:install:python`, and fail on any `uv run` or `uv sync` there without `--only-group build`.

#### Transitive `dev` packages may skip the seven-day cooldown

**Severity**: minor | **Confidence**: medium | **Location**: Phase 4, Section 2 and Phase 5, Section 2: the dependency update

The cooldown is described as making a release a week old before it is proposed, but it governs the dependency Dependabot proposes. When a raised `dev` floor makes the relock move a transitive package, that package may resolve to a version published hours earlier. The Phase 5 rules allow such a move if it is `dev`-only and stays below its breaking release. I did not confirm how Dependabot's `uv` updater treats transitive packages.

**Impact**: A newly published malicious transitive release could merge with no person involved and without the waiting period meant to catch it.

**Suggestion**: `uv.lock` already records an `upload-time` for each artifact. Have the verdict need a person when a changed transitive package has an artifact younger than seven days or with no upload time. If security updates should keep merging immediately, state the gap in the README as an accepted risk instead.

#### The verdict does not check where a moved package's files come from

**Severity**: minor | **Confidence**: medium | **Location**: Phase 5, Section 2: the dependency update

The rules need a person when a package's `source` changes, or when any part of its entry changes while its version stays. When the version does move, nothing checks the new `sdist` and `wheels` URLs. An entry could keep `source = { registry = "https://pypi.org/simple" }` while its wheel URL and hash point to another host. No test in the plan shows that `uv lock --check` would reject that.

**Impact**: The `source` rule gives less protection than it appears to, because uv downloads from the URLs in the lock. Exploiting this needs a tampered commit that also passes the Dependabot identity checks, so it is a second layer rather than an open door.

**Suggestion**: Add a rule and test: every artifact of a changed package must have an `https://files.pythonhosted.org/` URL and a `sha256` hash, otherwise a person decides.

#### The job that runs ruff and pyrefly has no explicit token permissions

**Severity**: minor | **Confidence**: medium | **Location**: Phase 5, Section 5: Documentation (repository settings relied on)

`main.yml` has no top-level `permissions`, and `check-build-system`, which installs and runs the `dev` group, declares none (`main.yml:369-405`). Its token therefore has the repository's default permissions, and on `main` mise's exported copy stays in the environment while `dev` code runs. The plan neither records that default nor lists it among the settings it relies on.

**Impact**: If the default is read and write, an automatically merged `dev` package would run on `main` with a token that can write repository contents such as tags and releases.

**Suggestion**: In Phase 5, give `check-build-system` and any other job that installs `dev` without a `permissions` block an explicit `contents: read`. Also record the observed default workflow permission beside the other repository settings.

### Safety

**Summary**: The unattended path mostly fails safe: anything unreadable, ambiguous or touching the build group waits for a person, and the jobs that hold the signing key install only that group. The main gap is that a failed withdrawal leaves auto-merge on, and the one backstop (GitHub enforcing the matched head at merge time) is unproven and has no planned response if it does not hold. The plan also gives no way to keep a bad `dev` update out once it is reverted, and does not tell the person approving build updates which packages pull-request CI never exercises.

**Strengths**:

- The verdict defaults to a person: unparseable files, unrecognised requirements, unlocked packages and transitive packages shared with the build group all stop the automatic merge.
- Classification runs the base branch's code, takes files from the merge base, and hands over its verdict through a dedicated output file, so a crash or stray printed text cannot become an approval.
- Each push withdraws auto-merge before anything re-enables it, and enabling is bound to the classified head commit.
- The drift check lands before any automated update, turns frozen mode off explicitly, and leaves `uv.lock` untouched on failure.
- One open version update at a time and a seven-day cooldown limit how fast unattended changes reach `main`.
- A stop procedure is documented that also clears auto-merge on pull requests that are already open.

**Findings**:

#### A failed withdrawal leaves auto-merge on, with an unproven backstop

**Severity**: major | **Confidence**: medium | **Location**: Phase 5, Section 4: The workflow, and Phase 5 Manual Verification

The plan says a failed or skipped classification, a verdict needing a person, and a push by anyone but Dependabot all end with auto-merge withdrawn. It does not cover `withdraw` itself failing or never starting (API error, Actions outage, or `pull-requests: write` proving insufficient to disable auto-merge). The job goes red, but it is not part of the required "CI passed" check, so an auto-merge enabled for an earlier head stays on. The only remaining protection is GitHub refusing a head other than the `--match-head-commit` SHA when auto-merge fires. The plan tests that last, by hand, and only says the README "records the result".

**Impact**: If GitHub checks the SHA only when auto-merge is enabled, one failed withdrawal lets an unclassified commit, including a `build`-group change, merge on green CI with nobody watching.

**Suggestion**: Make the matched-head check a precondition for merging Phase 5, and state what changes if it fails (for example, `enable` is not shipped until withdrawal failure can block the merge). Confirm that `withdraw`'s declared permissions can disable auto-merge, and list withdrawal failure in the README with its recovery command.

#### A reverted `dev` update can be proposed and merged again unattended

**Severity**: major | **Confidence**: medium | **Location**: Phase 5, Section 5: Documentation, and Migration Notes

The plan covers stopping all automatic merging and reverting a phase, but not backing out one bad update that has already merged. After a person reverts an in-range `dev` update, the manifest is below the latest release again. The daily Dependabot check may then propose the same version, whose cooldown has already passed. CI was green for it the first time, so the classifier would allow it to merge again. Whether Dependabot re-proposes a reverted version was not verified here.

**Impact**: A maintainer's fix could be undone within about a day with no person involved. The only documented remedy is switching off automatic merging entirely.

**Suggestion**: Add a "back out one update" recovery to the README: in the revert's own pull request, add an `ignore` entry for that package and version to `.github/dependabot.yml`, and remove it when a fixed release exists. Make sure the Phase 4 configuration test permits `ignore` entries.

#### Reviewers are not told which build updates pull-request CI never exercises

**Severity**: minor | **Confidence**: high | **Location**: Phase 2: The written convention, and Phase 4, Section 3: Documentation

Every `build`-group update waits for a person, but the planned documentation does not say what green CI leaves untested. The live `httpx` fetch and `cryptography` signature check run in `assemble-runtime`, which is push-only (`.github/workflows/main.yml:966-1009`). `cargo zigbuild`, which uses `ziglang` and `cargo-zigbuild`, runs only in the cross-compile inside the push-only `prerelease` and `release` jobs. The plan's Current State notes the first gap but carries neither into the README.

**Impact**: A person can merge one of these four on green CI and break the runtime assembly or cross-compile on `main`. That fails safe, since nothing is signed or published, but it blocks every prerelease and release until someone reverts it.

**Suggestion**: List the four packages in the README section with the local command that exercises each before merging: `mise run vendor:verify-upstream-inputs` for `httpx` and `cryptography`, and `mise run build:cli:cross-compile` for `ziglang` and `cargo-zigbuild`.

#### The matched-head test can merge its test commit into main

**Severity**: minor | **Confidence**: medium | **Location**: Phase 5, Manual Verification: the --match-head-commit check

The manual check pushes to a test pull request after enabling auto-merge, with `withdraw` disabled, to see whether GitHub refuses the new head. If GitHub does not refuse, the test commit merges. The plan does not say what the commit should contain, which branch it targets, or how `withdraw` is disabled and restored.

**Impact**: The outcome the test exists to detect would put a throwaway commit on `main`, to be shipped by the next push's prerelease, and could leave the withdrawal safeguard off.

**Suggestion**: Target a temporary protected base branch that requires a status check, or use a commit that is harmless if merged. Disable `withdraw` only on the test branch, so `main` never loses it.

#### The stop procedure can race a workflow run already in progress

**Severity**: suggestion | **Confidence**: medium | **Location**: Phase 5, Section 5: Documentation (how to stop automatic merging)

The stop procedure disables the workflow and then turns off auto-merge on open Dependabot pull requests. Disabling a workflow prevents new runs but is not a documented way to cancel one in progress, so a run that has passed classification could enable auto-merge after the second command.

**Impact**: In an emergency stop, one pull request could still merge after the maintainer believes merging is off.

**Suggestion**: Between the two commands, cancel or wait for any run listed by `gh run list --workflow dependency-update.yml`. Finish by confirming that no open Dependabot pull request has an `autoMergeRequest`.

### Standards

**Summary**: The plan follows the repository's conventions closely: gate registration, test naming, shared domain modules, error suffixes and workflow hardening all have precedents in the tree. The concerns are small. One claim about which workflow guards apply is wrong, the frozen-run rule leaves documented `uv run` commands behind, and a few documentation rows, comments and names depart from local convention. Nothing here blocks the remaining phases.

**Strengths**:

- The drift check is wired into both `build-system:check` and `lint:check`, as tasks/README.md requires so that CI and the bare default task both reach it, and `_BUILD_SYSTEM_CHECK_GATES` pins it.
- New files sit where a contributor would look: domain modules in `tasks/shared/`, their tests in `tests/unit/tasks/shared/`, and a test helper named like the existing `cargo_manifests.py`.
- The convention goes beside the Cargo pin section and follows its rule, reason and enforcing-check structure, with pointers from `pyproject.toml` and `tasks/CLAUDE.md` rather than restatements.
- The new workflow keeps the established hardening shape: `permissions: {}` at the top level, per-job grants, `persist-credentials: false`, commit-pinned actions and the canonical job-token withdrawal condition.

**Findings**:

#### The CPU-count guard does not apply to every workflow

**Severity**: minor | **Confidence**: high | **Location**: Phase 5, Section 4: the workflow (and Key Discoveries)

The plan says the guards in `test_workflows.py`, `cpu_count_report_rules.py` and `test_job_token_workflow.py` parametrise over every workflow, so `dependency-update.yml` must satisfy them all. `workflows_held_to_the_cpu_count_report` returns only `main.yml` and CI-experiment workflows, and `test_a_workflow_without_the_experiment_trigger_is_not_held` asserts that `runtime-pin-guard.yml` is not held. The guards that do cover every workflow are the action-pin and mise-floor tests, the job-token rules, and `test_continue_on_error_workflow.py`, which the plan does not name.

**Impact**: An implementer may add CPU-count report steps to `withdraw`, `classify` and `enable` that no convention requires, and may miss a guard that does apply.

**Suggestion**: Remove `cpu_count_report_rules.py` from the Phase 5 list and from Key Discoveries, and name `test_continue_on_error_workflow.py` instead.

#### Documented `uv run` commands still omit `--frozen`

**Severity**: minor | **Confidence**: high | **Location**: Phase 2: The written convention

The convention requires `uv run --frozen` everywhere under `tasks/`, but commands the repository tells contributors to type still omit the flag: `CLAUDE.md:159` and `:172`, `tasks/README.md:1796`, and `.claude/skills/orchestrate-work/reference/contributing.md:29`. The source scan reads only `.py` files under `tasks/`, and no phase mentions these sites.

**Impact**: A contributor who edits `pyproject.toml` and then follows a documented command silently re-locks the tree, contrary to the stated workflow of running `uv lock` deliberately, and the documents disagree about the house form.

**Suggestion**: In Phase 2, add `--frozen` to these commands. `.claude/hooks/tests/test_contributor_rule.py:16` holds the hooks command as a constant, so update it in the same step. Alternatively, state in the new section that hand-run commands are outside the rule.

#### The new CI table row omits half of `check-build-system`

**Severity**: minor | **Confidence**: high | **Location**: Phase 2: `tasks/README.md` "CI job → local command" table

The plan maps `check-build-system` to `mise run build-system:check` alone. That job also runs `mise run scripts:check` (`main.yml:404-405`), as the README's "Surviving thin shell" section says. Existing rows list a job's extra tasks, for example `check-architecture` with `(+ test:integration:pup, public-api:check)`.

**Impact**: The table exists so that a red job can be reproduced locally, and a shell failure in this job would not reproduce with the mapped command.

**Suggestion**: Write the row as `mise run build-system:check` (+ `scripts:check`).

#### Retained usage comments restate imports, and one is incomplete

**Severity**: minor | **Confidence**: high | **Location**: Phase 3, Section 3: rewrite `pyproject.toml`

The rewritten `pyproject.toml` keeps comments saying where `httpx` and `cryptography` are used. The project treats comments as a last resort, and a search for the import gives the same answer. The `httpx` comment is also incomplete: it names only `tasks/shared/vendor/fetch.py`, but `tasks/shared/vendor/pin_guard/http_feeds.py` imports `httpx` too.

**Impact**: File-path comments that no test checks go stale, and this one would mislead a reader judging the reach of an `httpx` update from the day it lands.

**Suggestion**: Drop the `httpx` and `cryptography` usage comments. Keep the tested `# Exact pin:` comments and the `types-pyyaml` note, whose purpose an import search does not reveal.

#### `Version` shares its name with the `semver.Version` used across `tasks/`

**Severity**: suggestion | **Confidence**: medium | **Location**: Phase 3, Section 1: the requirement model

The new class is called plain `Version`, while `tasks/version.py`, `tasks/github.py` and the pin guard use `semver.Version`, which follows different ordering rules. The existing precedent for a scheme-specific version type is qualified: `ChromiumVersion` with `ChromiumVersionError`. The proposed `UnsupportedVersionError` likewise sits close to the shared `InvalidVersionError`.

**Impact**: A reader meeting `Version` in a signature cannot tell which scheme applies, although Python package versions and semantic versions order pre-releases and post-releases differently.

**Suggestion**: Name it for its domain, such as `PythonVersion` with `UnsupportedPythonVersionError`.

#### The task description omits the networked and arguments notes

**Severity**: suggestion | **Confidence**: medium | **Location**: Phase 5, Section 3: the classification task

`dependency-update:classify` calls `gh api` and needs four options after `--`, but its `mise.toml` description mentions neither. Comparable tasks do: the `ci-experiment:*` descriptions end with notes such as `(networked; arguments after --)`, and `vendor:guard-pins` says it is networked.

**Impact**: `mise tasks` is the documented way to discover tasks, so someone running this one by hand would not learn that it needs GitHub access and arguments.

**Suggestion**: End the description with `(networked, gh auth; arguments after --)`.

#### The `build-system:check` summaries do not mention the lock check

**Severity**: suggestion | **Confidence**: medium | **Location**: Phase 2: The written convention

`build-system:check` now runs the lock drift check, but the component table at `tasks/README.md:20`, the task's description at `mise.toml:773` and the table at `CONTRIBUTING.md:137` still list only the earlier contents. No remaining phase updates them. These summaries already omit some other guards, so this adds to an existing gap.

**Impact**: A contributor whose `build-system:check` fails on the lock will not find that check in the places that describe the roll-up.

**Suggestion**: Add the lock check to the `tasks/README.md` row and the `mise.toml` description while Phase 2 is editing that documentation.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-30

**Verdict:** COMMENT

All seven lenses ran again on the edited plan. None reported a critical or
major finding.

### Previously Identified Issues

All thirteen major findings:

- 🟡 **Architecture**: Phase 5 rests on unproven Dependabot behaviour — Resolved (entry conditions)
- 🟡 **Architecture**: One open slot leaves automatic merging mostly idle — Resolved in the plan; the worth of Phase 5 is with the user
- 🟡 **Code Quality / Test Coverage**: Tests hard-code `semver` and `circus` versions — Resolved
- 🟡 **Code Quality**: The lock model discards what the rules compare — Resolved
- 🟡 **Code Quality**: A boolean `conforms` cannot supply reasons — Resolved (`departures`)
- 🟡 **Code Quality**: Twenty rules behind one `verdict()` — Resolved
- 🟡 **Test Coverage**: The withdraw script is never executed — Resolved
- 🟡 **Test Coverage**: No positive transitive case — Resolved
- 🟡 **Security**: Shared cache scope with the signing jobs — Stated as an entry condition; with the user
- 🟡 **Security**: No test keeps `dev` out of the signing jobs — Partially resolved (see below)
- 🟡 **Safety**: A failed withdrawal leaves auto-merge on — Resolved (trial before Phase 5)
- 🟡 **Safety**: A reverted update can merge again — Resolved (`ignore` entry)

The minor findings are resolved, except four: the target branch could be
stale on a re-run, the one-open wording, and the cooldown and token
permissions missing from the entry conditions. All four are addressed below.

### New Issues Introduced

All minor or suggestions, and all addressed by edits after this pass:

- 🔵 **Safety / Security / Test Coverage / Architecture / Correctness**: The release-job guard misses the install hook and `uv` calls in task modules — now covered, with its remaining limit stated
- 🔵 **Architecture / Correctness**: The entry condition fails on a first update that is not in range — reworded
- 🔵 **Architecture / Security**: Open questions missing from the entry conditions — all listed
- 🔵 **Correctness**: A re-run judges an old `main` — the target is the branch tip fetched when the job runs
- 🔵 **Test Coverage**: No task test proves where the target is read from — added
- 🔵 **Test Coverage**: The disabling script tested without GitHub's shell options — added
- 🔵 **Code Quality**: An unreadable update has no place in the typed model — `judge` takes the raw proposal
- 🔵 **Code Quality**: `departures` cannot judge a moved ceiling — the two questions are separated
- 🔵 **Code Quality**: Phase 3 builds members only Phase 5 uses — moved to Phase 5
- 🔵 **Correctness**: The lock comparison reads only package entries — it now compares the settings too
- 🔵 **Architecture / Standards**: `run_gh` imported from the cache module — moved to `tasks/shared/gh.py`
- 🔵 **Architecture**: The one-open limit described as preventing all overlap — reworded

### Found After the Pass

Running the plan's comparison on a scratch copy showed that a relock with the
pinned `uv` also moves the lock's `revision` from 5 to 3. Dependabot's newer
`uv` writes 5. The rule that any change outside the package entries needs a
person would therefore have refused every Dependabot update. The comparison
now expects the change and the rule ignores `revision` alone. The same scratch
copy confirmed the rest of Phase 3's expected output, before and after the
rewrite. No lens has reviewed the edits made after this pass.

### Assessment

The plan is acceptable for implementation of Phases 2 to 4. Phase 5 waits for
its entry conditions, among them the user's answers to the open questions.
