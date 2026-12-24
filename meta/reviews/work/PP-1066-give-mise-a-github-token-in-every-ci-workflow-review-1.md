---
type: "work-item-review"
id: "PP-1066-give-mise-a-github-token-in-every-ci-workflow-review-1"
title: "Work Item Review: Give mise a GitHub token in every CI workflow"
date: "2026-12-23T13:42:26+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:PP-1066"
work_item_id: "PP-1066"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 4
tags: []
last_updated: "2026-12-23T13:53:44+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Give mise a GitHub token in every CI workflow

**Verdict:** REVISE

A coherent, well-evidenced task. It is right-sized, it traces the
unauthenticated installs back to PP-1039's deliberate decision, and it
counts its surface exactly. It falls short of ready because of what it
leaves to the plan: two requirements (sign-step separation, unchanged job
work) have no acceptance criterion, the fork-PR and lazy-install
assumptions are never exercised, the suggested clearing step seems to
contradict requirement 2 as worded, the confinement boundary is described
three ways, and the Dependencies section says "none" despite real
couplings to PP-1044, PP-1028 and GitHub's authenticated rate limit.

### Cross-Cutting Themes

- **Requirements without acceptance criteria** (flagged by: completeness,
  testability) — Requirements 3 (sign steps) and 6 (unchanged job work)
  have no criterion, so both can be claimed met without evidence.
- **Unverified fork-PR path** (flagged by: completeness, testability) —
  Requirement 1 names fork pull requests but every runtime criterion looks
  only at a same-repository pull request.
- **AC 4's "or an equivalent" alternative** (flagged by: clarity, scope,
  testability) — the alternative leaves the pass condition open, removes
  the only runtime observation, and conflicts with requirement 6's fence on
  new steps.
- **`main` left to the plan** (flagged by: scope, testability) — the Open
  Question leaves whether `main` is in scope undecided, and nothing
  verifies `main` behaviour either way.
- **Sign steps and PP-1044** (flagged by: dependency, testability, clarity)
  — requirement 3 overlaps the release sign-step evidence PP-1044 is
  collecting, names neither the steps nor the secret, and has no check.

### Findings

#### Major

- 🟡 **Testability**: Sign-step guarantee has no acceptance criterion
  **Location**: Requirements (3) / Acceptance Criteria
  Requirement 3 says the sign steps keep their guarantee that the job
  token never sits beside the signing secret, but no criterion verifies
  it.
- 🟡 **Testability**: Unchanged job work (Req 6) is never verified
  **Location**: Requirements (6) / Acceptance Criteria
  No criterion checks that tasks, tool versions, matrices and cache keys
  are unchanged.
- 🟡 **Testability**: Fork-PR authentication and lazy-install assumptions
  are not exercised
  **Location**: Acceptance Criteria (AC1) / Assumptions
  AC1 inspects only the change's own same-repository pull request and only
  the "Install dependencies" step.
- 🟡 **Dependency**: Requirement 3 overlaps sign-step work that PP-1039's
  plan assigns to PP-1044
  **Location**: Requirements
  PP-1044 is collecting the release job's sign-step evidence and appears
  nowhere in this item.
- 🟡 **Dependency**: GitHub API authenticated rate limit for GITHUB_TOKEN
  not captured as an external dependency
  **Location**: Dependencies
  The fix moves every install onto the repository-scoped authenticated
  limit, and nothing records that quota.
- 🟡 **Clarity**: The candidate clearing step appears to contradict
  Requirement 2's "only the install itself sees it"
  **Location**: Requirements / Technical Notes
  A clearing step after install runs with the exported token in its
  environment, so it reads the token unless it blanks it in its own
  `env:`.

#### Minor

- 🔵 **Completeness**: Requirements 3 and 6 have no matching Acceptance
  Criteria
  **Location**: Acceptance Criteria
  Merged into the testability findings above.
- 🔵 **Completeness**: Fork pull request case in Requirement 1 has no
  criterion
  **Location**: Acceptance Criteria
  Merged into the testability fork-PR finding above.
- 🔵 **Scope**: Open question about main leaves part of the scope to the
  plan
  **Location**: Open Questions
  Whether `main` is in scope stays undecided at work-item level.
- 🔵 **Scope**: Summary leaves out the tightening of steps that already
  authenticate
  **Location**: Summary
  runtime-pin-guard.yml and the ci-experiment gate job already export the
  token to later steps; requirement 2 removes that exposure.
- 🔵 **Scope**: Diagnostic step in one criterion seems to break
  requirement 6's scope fence
  **Location**: Acceptance Criteria
  AC 4 allows a new step that requirement 6 seems to rule out.
- 🔵 **Dependency**: Coupling to the pinned mise-action's export behaviour
  not recorded against future pin bumps
  **Location**: Technical Notes
  A pin bump could change the export and silently break confinement.
- 🔵 **Dependency**: Merge tooling's 403 re-run workaround is an
  unrecorded downstream consumer
  **Location**: Context
  The workaround may outlive the fix and mask real 403s.
- 🔵 **Testability**: AC4's "or an equivalent" alternative leaves the
  pass condition open
  **Location**: Acceptance Criteria (AC4)
  The alternative could be met by AC3 alone, removing the runtime check.
- 🔵 **Testability**: "Any other variable the install sets" has no
  corresponding check
  **Location**: Requirements (2) / Acceptance Criteria (AC3)
  Only `MISE_GITHUB_TOKEN` is tested.
- 🔵 **Testability**: Rule replacement and the existing negative fixture
  are not pinned down
  **Location**: Acceptance Criteria (AC2) / Requirements (5)
  No criterion says what happens to `MISE_TOKEN_NOT_MAIN_ONLY` and the
  `_mise_token_on_every_ref` fixture.
- 🔵 **Clarity**: Who must not see the token is stated three different
  ways
  **Location**: Summary / Requirements
  "Code a pull request runs", "runs outside main" and "only the install
  itself" differ.
- 🔵 **Clarity**: "Replaces the main-only rule rather than contradicting
  it" is unclear
  **Location**: Requirements
  The new invariant does contradict the old rule; the item should say the
  old rule is removed.
- 🔵 **Clarity**: Terms carried over from PP-1039 are not defined, and the
  token is called several names
  **Location**: Requirements
  "Sign steps", "job token" and "signing secret" are not named.
- 🔵 **Clarity**: The ci-experiment target is described as one job in some
  places and several workflows in others
  **Location**: Requirements / Acceptance Criteria
  Where the generated workflows live and what they contain is not stated.
- 🔵 **Clarity**: AC 4's parenthetical changes what the criterion means
  **Location**: Acceptance Criteria
  AC 3 names the job; AC 2 names the job and step, with no reason given.

#### Suggestions

- 🔵 **Dependency**: Relationship and ordering with PP-1028 (caching CI
  downloads) left implicit
  **Location**: Frontmatter: relates_to
  PP-1028 rekeys the mise cache on the same steps.
- 🔵 **Testability**: Behaviour on main is required but not verified
  **Location**: Requirements (2) / Open Questions
  No criterion checks `main` runs.
- 🔵 **Clarity**: Unclear what "there" refers to in "the threat model
  recorded there"
  **Location**: Context
  Name PP-1039 explicitly.

### Strengths

- ✅ Context traces the unauthenticated installs to PP-1039's threat model
  and the `MISE_TOKEN_NOT_MAIN_ONLY` rule, so the item keeps a protection
  rather than reversing it.
- ✅ The surface is counted exactly (18 + 1 + the generated gate job), and
  the Drafting Notes explain the difference from the brief.
- ✅ The failure is described with exact evidence: PR, run, step, status,
  log text and tools.
- ✅ Authentication and confinement are one indivisible change, so there is
  no window where pull-request code can read the token.
- ✅ AC2 and AC3 define concrete negative fixtures; AC1 is pinned to exact
  log strings; AC5 is a mechanical before/after comparison.
- ✅ Assumptions state what would change if they proved false.

### Recommended Changes

1. **Add criteria for requirements 3 and 6** (addresses: sign-step
   guarantee has no criterion; unchanged job work never verified;
   requirements 3 and 6 have no criteria)
   Keep `JOB_TOKEN_BESIDE_SIGNING_SECRET` and its negative case passing;
   add a before/after comparison of each job with token handling excluded.
2. **Settle `main` in the item** (addresses: open question about main;
   behaviour on main not verified; PP-1044 overlap)
   Keep `main` unchanged here, so PP-1044's release sign-step evidence is
   unaffected, and add a test-asserted check of the `main` spelling.
3. **Define the boundary and the confinement mechanism precisely**
   (addresses: clearing step contradicts requirement 2; boundary stated
   three ways; other variables)
   State the boundary as `github.ref != 'refs/heads/main'`; say that the
   token is exposed only to the mise-action step itself, and that any
   clearing step must not receive it.
4. **Make AC 4 a runtime observation and drop "or an equivalent"; allow
   that check in requirement 6** (addresses: AC 4 findings, scope fence)
5. **Cover fork pull requests and lazy installs** (addresses: fork-PR and
   lazy-install assumptions not exercised)
   Widen AC 1 to every step; say how the fork case is verified.
6. **Fill in Dependencies** (addresses: PP-1044, rate limit, pin bumps,
   merge-tooling workaround, PP-1028)
7. **Name the rule replacement, the sign steps, the secret and the
   ci-experiment workflows** (addresses: remaining clarity findings)

---
*Review generated by /accelerator:review-work-item*

## Per-Lens Results

### Clarity

**Summary**: Clear on the whole, with exact evidence, files and rule
identifiers. Ambiguities: the confinement boundary is described three
ways; the candidate fix seems to break requirement 2 as written; several
phrases need prior knowledge of PP-1039.

**Strengths**: the Context explains why the unauthenticated installs exist
before proposing the change; requirement 1 counts its targets exactly;
the failure evidence is exact; the action's behaviour is spelled out.

**Findings**:
- major / medium — Requirements / Technical Notes — The candidate clearing
  step appears to contradict requirement 2's "only the install itself sees
  it". A clearing step after install reads the exported token unless it
  blanks it in its own `env:`; "the step-level `env:` alternative" has no
  stated comparator.
- minor / medium — Summary / Requirements — Who must not see the token is
  stated three ways; state the boundary once by ref.
- minor / high — Requirements — "Replaces the main-only rule rather than
  contradicting it" is unclear; say the old rule is removed and what
  happens to its negative cases.
- minor / medium — Requirements — Terms from PP-1039 are not defined; the
  credential and its variable share names.
- minor / medium — Requirements / Acceptance Criteria — The ci-experiment
  target is one job in some places and several workflows in others.
- minor / medium — Acceptance Criteria — AC 4's parenthetical changes what
  the criterion means; AC 3 and AC 2 differ in what the failure names.
- suggestion / medium — Context — "the threat model recorded there" has an
  unclear referent.

### Completeness

**Summary**: Well populated, with complete frontmatter. Requirements 3 and
6 and the fork case have no criteria.

**Strengths**: Context covers problem and history; requirements are
specific; assumptions state their consequences; the Open Question is real
and scoped; Technical Notes point to the starting files.

**Findings**:
- minor / high — Acceptance Criteria — Requirements 3 and 6 have no
  matching criteria.
- minor / medium — Acceptance Criteria — The fork pull request case in
  requirement 1 has no criterion.

### Dependency

**Summary**: The main upstream coupling to PP-1039 is well explained, but
Dependencies says "none" while the body implies couplings to PP-1044, the
authenticated rate limit, the pinned action and the merge tooling's
workaround.

**Strengths**: the PP-1039 coupling and rule are named; the pinned action
and its behaviour are recorded; the fork-token assumption is stated; the
generated gate job is in scope.

**Findings**:
- major / medium — Requirements — Requirement 3 overlaps sign-step work
  that PP-1039's plan assigns to PP-1044.
- major / medium — Dependencies — The GitHub API authenticated rate limit
  for `GITHUB_TOKEN` is not captured.
- minor / medium — Technical Notes — The coupling to the pinned action's
  export behaviour is not recorded against future pin bumps.
- minor / medium — Context — The merge tooling's 403 re-run workaround is
  an unrecorded downstream consumer.
- suggestion / low — Frontmatter: relates_to — Ordering with PP-1028 is
  implicit.

### Scope

**Summary**: One coherent unit of work; guardrail requirements serve the
one change. Small boundary questions: `main`, the tightening of jobs that
already authenticate, and AC 4's added step.

**Strengths**: authentication and confinement are indivisible; the surface
is counted; requirement 6 fences out other CI tuning; the invariant
replaces the old rule; assumptions mark a re-sizing point.

**Findings**:
- minor / medium — Open Questions — The question about `main` leaves part
  of the scope to the plan.
- minor / medium — Summary — The Summary leaves out the tightening of steps
  that already authenticate.
- minor / medium — Acceptance Criteria — AC 4's diagnostic step seems to
  break requirement 6's fence.

### Testability

**Summary**: Most criteria are testable. Requirements 3, 6 and the "any
other variable" clause of 2 have no check; the runtime criteria look only
at a same-repository pull request; AC 4's alternative leaves its pass
condition open.

**Strengths**: AC2 and AC3 define concrete negative fixtures; AC1 is pinned
to exact log strings; AC5 is mechanical; requirement 1 gives exact counts.

**Findings**:
- major / high — Requirements (3) — The sign-step guarantee has no
  criterion.
- major / high — Requirements (6) — Unchanged job work is never verified.
- major / medium — AC1 / Assumptions — Fork-PR authentication and
  lazy-install assumptions are not exercised.
- minor / high — AC4 — "Or an equivalent" leaves the pass condition open.
- minor / medium — Requirements (2) / AC3 — "Any other variable the install
  sets" has no check.
- minor / medium — AC2 / Requirements (5) — Rule replacement and the
  existing negative fixture are not pinned down.
- suggestion / medium — Requirements (2) / Open Questions — Behaviour on
  `main` is required but not verified.

## Re-Review (Pass 2) — 2026-12-23T13:45:53+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: Sign-step guarantee has no acceptance criterion — Resolved
- 🟡 **Testability**: Unchanged job work (Req 6) is never verified — Resolved
- 🟡 **Testability**: Fork-PR authentication and lazy-install assumptions are not exercised — Resolved (fork case accepted explicitly; every step checked)
- 🟡 **Dependency**: Requirement 3 overlaps sign-step work assigned to PP-1044 — Resolved
- 🟡 **Dependency**: GitHub API authenticated rate limit not captured — Resolved
- 🟡 **Clarity**: Candidate clearing step contradicts requirement 2 — Resolved
- 🔵 **Scope**: Open question about main — Resolved (main out of scope)
- 🔵 **Scope**: Summary omits tightening of already-authenticated jobs — Resolved
- 🔵 **Scope / Testability / Clarity**: AC 4's "or an equivalent" — Resolved (runtime `env:` listing)
- 🔵 **Testability**: "Any other variable the install sets" has no check — Still present
- 🔵 **Clarity**: Boundary stated three ways; rule replacement; PP-1039 terms; ci-experiment target — Resolved
- 🔵 **Dependency**: Pinned action coupling; merge-tooling workaround; PP-1028 ordering — Resolved

### New Issues Introduced
- 🟡 **Testability**: No criterion verifies that runs on `main` keep the job-long token — an unconditional clearing step would pass every criterion.
- 🟡 **Testability**: Negative fixtures for "a later step can read the token" cover only one failure shape.
- 🟡 **Testability**: "Any other variable the mise-action step writes" still has no criterion.
- 🟡 **Clarity**: Expected outcome of the `_mise_token_on_every_ref` case seems to conflict with requirement 2.
- 🔵 **Clarity**: The env-listing criterion's parenthetical blurs which steps are checked; fixture mutations could be read as one combined copy; "the plan" has two referents; "only the mise-action step receives the job token" reads broader than meant; `runtime-pin-guard.yml` is called a job.
- 🔵 **Testability**: Run-log checks cover only jobs the PR run executes; before/after comparisons omit the generated ci-experiment workflows.
- 🔵 **Completeness**: Open Questions says None while two decisions are left to the implementation plan.
- 🔵 **Scope**: Hardening of already-authenticated jobs should be stated as deliberately in scope; size depends on the action's unconfirmed exports.
- 🔵 **Dependency**: PP-1039's decision D45 needs its record updated; the 403 re-run retirement is untracked; PP-1024's relationship is unstated; mise's own token handling and the runner's `$GITHUB_ENV` precedence are uncaptured.

### Assessment
The first pass's blockers are closed, but the tighter criteria exposed four
new gaps: `main` behaviour is unchecked, the confinement fixtures name only
one regression shape, other token-carrying variables are unchecked, and the
old fixture's fate contradicts requirement 2. Another revision is needed.

## Re-Review (Pass 3) — 2026-12-23T13:49:22+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: No criterion verifies that runs on `main` keep the job-long token — Resolved
- 🟡 **Testability**: Negative fixtures cover only one failure shape — Resolved (regressions (a)-(e))
- 🟡 **Testability**: "Any other variable" has no criterion — Resolved (variables recorded from the action's source)
- 🟡 **Clarity**: `_mise_token_on_every_ref` outcome conflicts with requirement 2 — Resolved (fixture removed with the rule)
- 🔵 **Clarity**: env-listing parenthetical, fixture copies, "the plan", over-broad requirement 2, `runtime-pin-guard.yml` called a job — Resolved
- 🔵 **Testability**: run checks cover only jobs the PR runs; comparisons omit generated workflows — Resolved
- 🔵 **Completeness**: Open Questions says None — Resolved
- 🔵 **Scope**: hardening of already-authenticated jobs stated as deliberate — Resolved
- 🔵 **Dependency**: D45 record, PP-1024, mise CLI and runner couplings — Resolved; 403 re-run retirement as a Blocks entry — Still present (left with PP-1024)

### New Issues Introduced
- 🟡 **Clarity**: The acceptance criteria assume a clearing-step mechanism the item says is still undecided.
- 🟡 **Dependency**: The repository-scoped rate limit is also used by other job-token callers on `main` (PP-1039's guard); pull-request installs now draw on it too.
- 🟡 **Testability**: Exposure on the failure path (install fails, clearing step skipped by the default `success()` check) is neither specified nor verified.
- 🔵 **Clarity**: "withdrawn on `main`" versus the sign steps' blanks; reach of the "apply to each variable" rule; criteria cited by position; default `github_token` input; "merge tooling" and `ubi:` undefined.
- 🔵 **Testability**: which generated workflows the invariant covers; absent input; the guard job could be dispatched off `main`; no positive authentication signal; no rate-limit threshold.
- 🔵 **Completeness / Scope**: updating D45 has no requirement or criterion; no re-scope trigger for a lazy install; urgent value of the `main.yml` fix not separated.

### Assessment
The previous majors are closed. Three new ones remain: commit to the
withdrawal mechanism, make it hold on failed runs, and account for the
other callers of the shared rate limit. Another revision is needed.

## Re-Review (Pass 4) — 2026-12-23T13:53:44+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Clarity**: Criteria assume an undecided clearing-step mechanism — Resolved (mechanism settled: a clearing step under `always()`, off `main` only)
- 🟡 **Dependency**: Shared rate limit used by other job-token callers — Resolved (rate-limit budget criterion; post-merge signal; fallbacks and their cost)
- 🟡 **Testability**: Failure-path exposure not specified — Resolved (`always()` clearing; fixture (c) covers a non-`always()` clearing step)
- 🔵 **Clarity**: withdrawn vs sign-step blanks; variable-rule reach; criteria cited by position; default input; merge tooling and `ubi:` — Resolved
- 🔵 **Testability**: generated-workflow coverage; absent input; dispatched guard; positive auth signal; rate-limit threshold — Resolved
- 🔵 **Completeness / Scope**: D45 update; lazy-install re-scope trigger; urgent value — Resolved

### New Issues Introduced
- 🟡 **Dependency**: Later steps in `runtime-pin-guard.yml` and the gate job that might rely on the exported copy were not ruled out.
- 🔵 **Clarity**: "the guard" named two guards; fixture (c) had several readings; `${{ github.token }}` spelling; the post-job allowance in requirement 2; "the same rule"; `maximum-new-issues` and `aqua:` unexplained.
- 🔵 **Testability**: the failure path has no real-run evidence despite Dependencies' wording; which step each confinement fixture names; rate-limit headroom; tool versions outside the workflows; procedure for reading every `env:` listing; fork PR left unverified.
- 🔵 **Dependency**: PP-1024 follow-up not under Blocks; D44 and D47 records also rest on the main-only token; dispatching the guard needs a maintainer.
- 🔵 **Completeness**: D45 update did not cover its "Enforced at" and "Pinned by" entries.
- 🔵 **Scope**: urgent fix bundled with hardening the guard and gate jobs; "task" covers substantial fixture work.

### Edits made after this pass
- Added an assumption that no later step reads the exported copy: the runtime-pin guard, the gate job's step and the cache guard each take the job token as their own `GH_TOKEN` (checked in `runtime-pin-guard.yml` and `gate_job.py`), with a re-scope trigger; the dispatched guard check now also requires the guard step to succeed.
- Defined "cache guard" and "runtime-pin guard"; required the exact `secrets.GITHUB_TOKEN` spelling; dropped the post-job allowance; said which step each confinement fixture names; corrected Dependencies to say the failure path is covered only by fixture (c); added `mise.toml` to the job-work comparison; widened requirement 8 and its criterion to D45's enforcement entries and to D44 and D47; explained `maximum-new-issues`.
- Left as they are: the bundling of the guard and gate jobs (deliberate, one invariant); retiring the 403 re-run stays a PP-1024 concern rather than a Blocks entry; the fork case stays accepted on its assumption.

### Assessment
One major finding remained at this pass, under the REVISE threshold of two,
and the edits above address it. The work item is ready for planning.
