---
type: "plan-review"
id: "2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow-review-1"
title: "Plan Review: Give Mise a GitHub Token in Every CI Workflow Implementation Plan"
date: "2026-12-23T14:19:57+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "security", "safety", "standards"]
review_number: 1
review_pass: 3
tags: ["build-system", "ci", "github-actions", "mise-action", "security"]
last_updated: "2026-12-23T14:47:01+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Give Mise a GitHub Token in Every CI Workflow Implementation Plan

**Verdict:** REVISE

The plan is carefully grounded. It audits the pinned action's export
routes, keeps one canonical withdrawal step shared by the gate, the
generator and the rules, and rolls the invariant out one surface at a
time. But the invariant it builds, which will be the only lasting control
over confinement, has a soundness hole: a single "may run" answer is used
both to report exposures and to credit withdrawals. Its fixtures also
mutate a base that is not yet compliant, so they cannot drive the rules
red-to-green. Phase 1's tests break once Phase 2 lands, Phase 5 rewrites
append-only Decision Log entries, and the shared rate-limit blast radius
is left unstated.

### Cross-Cutting Themes

- **"May run" credited as a withdrawal** (flagged by: security,
  correctness, architecture, test-coverage). The `Run` model gives one
  answer, so a withdrawal under `failure() && …`, `runner.os == 'Linux'`
  or an `||` counts as clearing the copy even though it is skipped on
  successful PR runs. A naive `!` check would also misread the canonical
  `!=`.
- **The step-over walk is written three times** (flagged by: architecture,
  code-quality). The CPU-count rule, the generator's
  `_tools_installed_before` and Phase 6's `_installer_before` each repeat
  the pop-then-check logic.
- **The job-token limit is shared with `main` and release runs** (flagged
  by: safety, architecture). A cold PR burst can now fail `main` push
  runs, `prerelease`/`release` and the gate, not only the PRs.
- **The job-token expression is resolved in two places** (flagged by:
  code-quality, test-coverage). Both `Runner.resolved` and the action
  model would resolve it.
- **The step-naming fallback is reimplemented** (flagged by: code-quality,
  standards). `Step.name` already exists.
- **`MAIN_ONLY_JOB_TOKEN` is imported across rule modules** (flagged by:
  architecture, code-quality, standards).

### Tradeoff Analysis

- **Security vs simplicity**: security offered a simpler invariant that
  requires the step straight after mise-action to be the exact
  withdrawal. It was not adopted, because it would change which step the
  work item's fixtures name (D12). A three-valued `Run` closes the same
  hole and keeps the fixtures.

### Findings

#### Major

- 🟡 **Security / Correctness**: The invariant counts a withdrawal as
  running when it may not run.
  **Location**: Phase 2 §1, `Run.reaches`.
  An over-approximated reach is sound for exposure but unsound for
  crediting a withdrawal.
- 🟡 **Test Coverage**: Rule fixtures mutate a base that is not yet
  compliant, so they fail for the wrong reason.
  **Location**: Phase 2 §2, Phase 3 §1, Phase 4 §1.
- 🟡 **Correctness**: Phase 1's insert-a-withdrawal tests go red once
  Phase 2 adds a withdrawal to `main.yml`.
  **Location**: Phase 1 §2–3, Phase 2 Success Criteria.
- 🟡 **Test Coverage**: No fixture pins how the Run model treats
  conditions it cannot evaluate, or `failure()`/`cancelled()`.
  **Location**: Phase 2 §1–2.
- 🟡 **Test Coverage**: The gate simulation asserts only that the token is
  absent, so it can pass without exercising anything.
  **Location**: Phase 4 §3.
- 🟡 **Code Quality**: The export model's `''` and main-only branches have
  no failing test demanding them.
  **Location**: Phase 2 §1, step 2.
- 🟡 **Standards**: Phase 5 edits append-only Decision Log entries in
  place.
  **Location**: Phase 5.
- 🟡 **Safety / Architecture**: PR bursts now draw on the same token limit
  as `main` and release runs.
  **Location**: Rate-limit budget; D4.

#### Minor

- 🔵 **Architecture / Code Quality**: The step-over walk is written three
  times. **Location**: Phase 1 §2–3, Phase 6 §3.
- 🔵 **Architecture**: `job_token.py` joins the gate closure, so in-flight
  experiments on an older base are refused. **Location**: Phase 4 §2,
  Migration Notes.
- 🔵 **Correctness**: The on-main rule reports the same withdrawal twice
  where the fixture expects one finding. **Location**: Phase 2 §1, rule 4.
- 🔵 **Correctness**: It is unverified whether mise treats an empty
  `MISE_GITHUB_TOKEN` the same as an unset one. **Location**: Phase 7.
- 🔵 **Correctness / Safety**: The new simulator test needs the tools
  pre-installed and the sentinel isolated. **Location**: Phase 4 §3.
- 🔵 **Correctness / Code Quality**: `_measured_setups` also yields a
  triple whose `reports` slot holds the withdrawal. **Location**: Phase 6
  §3.
- 🔵 **Code Quality / Test Coverage**: The job-token expression is
  resolved in two places. **Location**: Phase 4 §3.
- 🔵 **Code Quality / Standards**: Step naming reimplements `Step.name`.
  **Location**: Phase 2 §1.
- 🔵 **Security**: The own-token exemption trusts any value, and the
  pass-on check is a line regex. **Location**: Phase 2 §1, step 3.
- 🔵 **Security**: The invariant does not cover a re-export through
  `mise.toml` `[env]`. **Location**: Variables the action exports.
- 🔵 **Safety**: The merge tooling's re-run on a 403 can keep the limit
  exhausted. **Location**: Rate-limit budget.
- 🔵 **Safety**: Nothing stops the second PR from landing on a stale base.
  **Location**: Phase 6; D7.
- 🔵 **Safety**: Merging #332 right after this change is the worst-case
  cold burst. **Location**: Phase 6.
- 🔵 **Standards**: Several Decision Log anchors are not file-plus-line
  anchors. **Location**: Decision Log.
- 🔵 **Standards**: The "Decided in" values are inconsistent.
  **Location**: Decision Log.
- 🔵 **Standards**: Experiments are rendered with ad hoc `uv run python
  -c` despite the `ci-experiment:generate` task. **Location**: Phases 4
  and 7.
- 🔵 **Test Coverage**: Several "fail first" tests are really guards.
  **Location**: Phase 1 Success Criteria.
- 🔵 **Test Coverage**: Generated workflows are checked only under the
  restore-only policy. **Location**: Phase 4 §1.
- 🔵 **Test Coverage**: Workflow-level `env` and the walk's boundary are
  untested. **Location**: Phase 2 §2.
- 🔵 **Test Coverage**: Two assertions come close to restating the
  implementation. **Location**: Phase 3 §1, Phase 4 §1.

#### Suggestions

- 🔵 **Security**: Tie the invariant to the audited mise-action commit.
- 🔵 **Correctness**: The pass-on check only catches writes to
  `MISE_GITHUB_TOKEN` itself.
- 🔵 **Architecture / Standards**: Move `MAIN_ONLY_JOB_TOKEN` to a shared
  home.
- 🔵 **Code Quality / Standards**: `EXPORTED_JOB_TOKEN` names a variable,
  and the gate's `GH_TOKEN` should reuse `JOB_TOKEN`.
- 🔵 **Code Quality**: `workflows_held_to_the_job_token_rules` becomes an
  alias.
- 🔵 **Standards**: Rebase, rather than merge, to absorb #332.
- 🔵 **Standards**: A whole-CI concept lives under `ci_experiment`.
- 🔵 **Test Coverage**: Live-verify the first `Main` push run on `main`.
- 🔵 **Safety**: Keep the simulator's sentinel away from real network
  calls.

### Strengths

- ✅ Every route by which the pinned action can expose the token is listed
  from its source and checked with a sentinel.
- ✅ One canonical withdrawal step serves as both the generator's output
  and the recogniser's definition.
- ✅ The withdrawal runs under `always()` and blanks its own `env:`, so a
  failed or cancelled install still clears the copy.
- ✅ The invariant has its own module (D10), and the rollout widens one
  surface at a time, so each phase starts red.
- ✅ Fixtures assert exact `Finding` lists, and D12's earliest-exposure
  choice is pinned from both runs.
- ✅ Nothing changes on `main`, permissions never widen, and the pin guard
  is never dispatched.
- ✅ Phase 7's structural diff stops collateral edits across 18 jobs.

### Recommended Changes

1. **Make `Run.reaches` three-valued and credit only certain
   withdrawals** (addresses: may-run withdrawal, uncovered conditions,
   `!=` hazard). Add `Run` unit tests and fixtures for a
   failure-only withdrawal and one that may not run.
2. **Build the fixtures on a `_compliant` base** (addresses: wrong-reason
   red).
3. **Use remove-then-build helpers in the Phase 1 tests** (addresses: the
   tests breaking after Phase 2).
4. **Share one `installer_before` walk** (addresses: the triplicated walk
   and the `_measured_setups` triple).
5. **Treat every mise-action as exporting** (addresses: the untested
   branches and the cross-module import).
6. **Phase 5: change only statuses and anchors** (addresses: the
   append-only edits).
7. **State the shared-limit blast radius, the response and the rollback**
   (addresses: the shared limit, the 403 re-runs, the #332 cold burst),
   and add a merge-order guard to Phase 6.
8. **Gate simulator**: add positive controls, `_already_installed` and
   `monkeypatch`, and resolve expressions only in the runner.
9. **Smaller fixes**: `Step.name`, both cache policies, workflow-level
   env, attribution to the nearest install, the audited-ref rule, the
   `mise.toml` re-export check, a stricter own-token exemption, the
   `GITHUB_OUTPUT` pass-on, `ci-experiment:generate`, Decision Log
   anchors and "Decided in" values, Phase 7 log checks.

## Per-Lens Results

### Architecture

**Summary**: The structure is sound: one canonical withdrawal and its own
rule module, rolled out one surface at a time. The gaps are the
cross-workload rate-limit coupling, the walk written three times, the
gate-closure effect, and the "may run" model serving two roles.

**Findings**: the shared limit (major, medium); the walk written three
times (minor, high); the gate-closure refusal of older bases (minor,
high); "may run" in two roles (minor, medium); the `MAIN_ONLY_JOB_TOKEN`
cross-import (suggestion).

### Code Quality

**Summary**: The domain is modelled well, with no comments. The problems
are duplicated logic and untested export-model branches.

**Findings**: the untested export-model branches (major, medium); the
triplicated walk (minor); double resolution of the expression (minor);
the `_measured_setups` triple (minor); the `Step.name` duplicate (minor);
`EXPORTED_JOB_TOKEN` naming and `GH_TOKEN` (suggestion); the alias
(suggestion).

### Test Coverage

**Summary**: The strategy is strong, with exact-list assertions, but the
red-green sequencing and several of the `Run` and export branches are
unpinned.

**Findings**: a non-compliant fixture base (major, high); unevaluable
conditions (major, medium); a vacuous gate simulation (major, medium);
undistinguished export branches (minor); guards mislabelled as red-first
(minor); double resolution (minor); restore-only only (minor);
workflow-level env and the walk boundary (minor); near-tautological
assertions (minor); `Main` on `main` live check (suggestion).

### Correctness

**Summary**: Most snippets check out against the code (the recogniser,
D11, the leak-route fixtures, the simulator's need for `GITHUB_ENV`).
There are three real defects.

**Findings**: Phase 1 tests broken by Phase 2 (major, high); unsound
"may run" for withdrawals and the `!=` hazard (major, medium); duplicate
on-main findings (minor, high); an empty versus unset token (minor);
the simulator needing pre-installed tools (minor); the
`_measured_setups` withdrawal triple (minor); a narrow pass-on check
(suggestion).

### Security

**Summary**: The plan follows the threat model closely, and the triggers
separate untrusted runs correctly. Its weakness is the invariant's
soundness and its unmodelled pass-on routes.

**Findings**: a may-run withdrawal credited (major, high); the own-token
exemption and regex pass-on detection (minor); a `mise.toml [env]`
re-export (minor); pin to the audited SHA (suggestion).

### Safety

**Summary**: Operationally careful. The gaps are blast radius on the
shared limit, rollback and monitoring, and merge ordering with #332.

**Findings**: the shared limit (major, high); 403 re-runs (minor); a
stale-base merge (minor); the #332 cold burst (minor); the simulator
sentinel (suggestion).

### Standards

**Summary**: Conventions are followed closely. The departures are in the
Decision Log conventions and in two ad hoc renders.

**Findings**: Phase 5's append-only edits (major, high); anchors (minor);
"Decided in" values (minor); `ci-experiment:generate` (minor);
`Step.name` (minor); `GH_TOKEN` and the cross-import (suggestion);
rebase versus merge (suggestion); module location (suggestion).

### Settled decisions argued against, and why they stand

- **Token on every ref** (safety and architecture, on the shared limit):
  this is not a security or correctness defect. It is an operational
  cost already accepted in D4. D4's cost now names the blast radius, and
  the budget records the response and a rollback lever. The decision
  stands.
- **D6, recording the in-step exposure in PP-1039** (standards, on the
  append-only rule): the decision stands. Its mechanism is now a note on
  Decision 14 plus status pointers on D44, D45 and D47, rather than
  rewrites of those entries.
- **`job_token.py` under `ci_experiment`** (standards, suggestion): kept.
  The generator and the gate are its production consumers.

## Re-Review (Pass 2) — 2026-12-23

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Security / Correctness**: The invariant counts a withdrawal as
  running when it may not run — Resolved. `Run.reaches` now has three
  values, a withdrawal is credited only when it certainly runs, and
  unary `!` excludes `!=`.
- 🟡 **Test Coverage**: Fixtures on a non-compliant base — Resolved
  (`_compliant`).
- 🟡 **Correctness**: Phase 1 tests going red after Phase 2 — Resolved
  (remove-then-build helpers).
- 🟡 **Test Coverage**: Unevaluable conditions unpinned — Resolved
  (`test_a_run_values_each_condition_form`, plus the failure-only and
  may-not-run fixtures).
- 🟡 **Test Coverage**: A vacuous gate simulation — Resolved (positive
  controls).
- 🟡 **Code Quality**: Untested export-model branches — Resolved (every
  mise-action exports).
- 🟡 **Standards**: Phase 5 append-only edits — Resolved (statuses and
  anchors only, plus a note on Decision 14).
- 🟡 **Safety / Architecture**: The shared token limit — Resolved (blast
  radius, response and rollback in the budget and in D4).
- 🔵 The walk written three times, the gate closure, duplicate on-main
  findings, `Step.name`, double resolution, the `_measured_setups`
  triple, the own-token exemption, the `mise.toml` re-export, the audited
  ref, merge order and the cold burst, the anchors, "Decided in",
  `ci-experiment:generate`, guards against red-first, both cache policies
  (in prose), workflow-level env, near-tautological assertions, and the
  `Main`-on-`main` check — Resolved.
- 🔵 **Safety**: The re-run on a 403 — Partially resolved in pass 2,
  completed after it (pause the automatic re-run, PP-1024 note).
- 🔵 **Correctness**: An empty versus unset token — Partially resolved in
  pass 2, completed after it (a local probe in Phase 1, and the simulator
  omitting an empty token).

### New Issues Introduced (all minor or suggestion; fixed after pass 2)

- 🔵 **Safety / Architecture**: The rollback lever was blocked by the new
  invariant. It is now one change that also relaxes
  `JOB_TOKEN_NOT_HANDED_TO_MISE`.
- 🔵 **Architecture / Security**: The audited-ref rule was bound to the
  gate's constant. It now uses `TOKEN_EXPORTS_AUDITED_AT` and
  `TOKEN_EXPORTS_AUDITED_WITH_MISE`, held equal to
  `VERIFIED_MISE_ACTION_REF`.
- 🔵 **Code Quality**: The token was resolved in two harnesses through a
  hidden environment read. There is now one `as_the_runner_hands_it` and
  an explicit `Runner.job_token`.
- 🔵 **Code Quality**: The simulator had no seam for per-step
  observation. It now uses `_steps_before_the_gate`, which yields each
  step with its environment.
- 🔵 **Code Quality**: `installer_before` answered for the withdrawal
  itself. It now returns `None` there, and the caller's guard is gone.
- 🔵 **Code Quality**: The alias was left behind. It is now dropped in
  Phase 4's refactor.
- 🔵 **Security**: The threat-model note overstated confinement. It now
  says that code inside the install can copy the token, and that this is
  accepted.
- 🔵 **Security**: The mise-config scan was root `mise*.toml` only. Every
  config path mise loads is now scanned, along with the audited mise
  version.
- 🔵 **Security**: The pass-on check read only `run:` steps. A `uses:`
  step handed the token is now exposed, with a new fixture.
- 🔵 **Test Coverage / Correctness**: A `${GITHUB_ENV}`, `tee` or heredoc
  re-export slipped past. Unreadable writes that name both variables now
  count, with a new fixture.
- 🔵 **Test Coverage / Correctness**: The `_generated_workflows` snippet
  lacked the policy loop. It now has the loop, and policy-bearing ids.
- 🔵 **Correctness**: The workflow-token fixture's count was wrong. It
  now expects 18, one per mise-action job. Env outside a walk is out of
  scope.
- 🔵 **Correctness**: The red counts were understated. They are now 36
  for `main.yml` and 2 for the pin guard.
- 🔵 **Test Coverage**: The walk boundary was not pinned. It is now
  pinned by `test_the_walk_stops_at_the_next_install`. The compliant-base
  test now covers all three bases, and the mise-config check has negative
  controls.
- 🔵 **Standards**: Two test names were over 80 columns. Both are
  shortened.
- 🔵 **Standards**: D7's anchor named code that might not land. D7 is now
  superseded (below).

### Coordinator update applied after pass 2

PR #332 merged to `main` at 14:31 UTC. The plan was restructured. A new
Phase 1, "Start from `main` with PR #332", rebases onto `main@origin`
and confirms the base. The recogniser phase (now Phase 2) widens #332's
`_measured_setups` directly to install → withdrawal → report → probe.
The late absorption phase and its merge-order guard were removed, and the
phases were renumbered. D7 is superseded by D13, following the
append-only convention. This preserves the settled decision that #332
gets a phase of its own.

### Assessment

No critical or major findings remain. Because the #332 restructure
changed Phases 1 and 2 materially, a third pass was run over the
restructured plan.

## Re-Review (Pass 3) — 2026-12-23

**Verdict:** COMMENT

### Previously Identified Issues

- 🔵 Every pass-2 item is Resolved. The rollback, audit constants,
  resolver, seam, walk contract, alias, threat-model note, config scan,
  `uses:` pass-on, unreadable writes, policy loop, workflow-token count,
  red counts, walk boundary, compliant bases, test-name widths and D7
  were each confirmed by the lens that raised them.
- 🔵 **Correctness**: #332's code could not be read by most reviewers (no
  shell). The coordinator's checks against `main@origin` confirm that
  `_measured_setups` zips triples, that the predicate takes
  `(installs, reports)` and keeps an `installs.action == MISE_ACTION`
  clause, and that the probe rules pair report and probe only. Phase 1's
  read-through remains the implementer's guard.

### New Issues Introduced (all minor or suggestion; fixed after pass 3)

- 🔵 **Safety / Architecture / Correctness**: The rollback would turn the
  generated-workflow test red, and a document-only rule cannot key on a
  file. The relaxation now covers every mise-action except the gate's
  "Install mise".
- 🔵 **Safety / Security**: The local empty-token probe could use or log
  a developer's own token. It now runs with the variables unset, a
  scratch `HOME`, a positive control, and no kept debug log.
- 🔵 **Security**: An arm handing mise the token could skip the
  withdrawal. The generator now refuses with `JobTokenNotWithdrawnError`
  (Phase 5).
- 🔵 **Security**: The structural diff stripped the sign steps' blanks.
  Now only the withdrawal steps and the gate tools step's new entry are
  stripped.
- 🔵 **Architecture**: The audit constants sat in a gate-closure module.
  They have moved to `job_token_rules.py`, and the audited mise versions
  are a set.
- 🔵 **Architecture**: "Each phase can merge alone" conflicted with
  Phase 7. The PR-run checks now read the PR containing Phase 3.
- 🔵 **Code Quality**: The predicate clause became dead. A refactor now
  drops it and the `installs` slot.
- 🔵 **Code Quality**: There was a second runner resolver. There is now
  one, in `runner_expressions.py`.
- 🔵 **Code Quality**: The mutation names diverged. They now have one
  home in `withdrawal_sequences.py` and one name each.
- 🔵 **Code Quality**: The exposure predicate was dense. It is now three
  named route predicates.
- 🔵 **Code Quality**: There were two `_design` helpers. The new one is
  `_probe_design`, and `os` is no longer shadowed.
- 🔵 **Standards**: A bare `jj workspace forget` would forget the wrong
  workspace. The workspace is now named.
- 🔵 **Standards**: D13 reused D7's anchors. It now reads "none in code;
  Phase 1".
- 🔵 **Standards**: The Phase 2 filter relied on unnamed tests. It now
  filters by module.
- 🔵 **Standards**: The Decision Log's opening sentence differed. It now
  uses the prescribed sentence.
- 🔵 **Test Coverage**: The gate-closure set was not updated. Phase 5 now
  first adds `job_token` to `EXPECTED_CLOSURE`.
- 🔵 **Test Coverage**: The renamed `GITHUB_ENV` pass-on had no fixture.
  `generated-the-gates-tools-re-exporting-under-another-name` now covers
  it.
- 🔵 **Test Coverage**: Probe refusals on the withdrawal sequence were
  labelled as guards. They are now listed as red-first.
- 🔵 **Test Coverage / Correctness**: The simulator's empty-token rule
  was ambiguous. It now applies only to a `JOB_TOKEN` that resolves
  empty, the gate step asserts `""`, and the positive control reads from
  "Install mise".
- 🔵 **Correctness**: The synthetic jobs would trip the audit and token
  rules. They now use `_audited_mise_action()`.
- 🔵 **Correctness**: The config scan missed `conf.d`. It now covers
  `conf.d`, and tracked files only.

### Assessment

No critical or major findings were raised in pass 2 or pass 3, and every
minor finding from pass 3 has been addressed in the plan. The plan is
ready for implementation.
