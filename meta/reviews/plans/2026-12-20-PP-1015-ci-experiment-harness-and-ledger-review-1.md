---
type: "plan-review"
id: "2026-12-20-PP-1015-ci-experiment-harness-and-ledger-review-1"
title: "Plan Review: CI Experiment Harness and Ledger Implementation Plan"
date: "2026-12-20T17:47:01+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-20-PP-1015-ci-experiment-harness-and-ledger"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "security", "safety", "standards", "usability"]
review_number: 1
review_pass: 8
tags: ["build-system", "ci", "experiments"]
last_updated: "2026-12-20T18:37:32+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: CI Experiment Harness and Ledger Implementation Plan

**Verdict:** REVISE

The plan is well grounded in the codebase. It has a pure domain core (guard,
generator, budget, eviction), narrow ports, boundary-driven tests and phases
that only add code. Every lens credits its decomposition and its reuse of
precedent. The weak spots are the trust boundary of the in-run gate (the code
it runs reaches well beyond `tasks/ci_experiment/`), several guard rules
written as narrow denylists that are easy to bypass, undefined behaviour under
partial failure, interruption and unclassifiable Actions state, and budget
arithmetic that makes paired macOS runs impossible and misses siblings'
planned macOS hours.

### Cross-Cutting Themes

- **Gate trust boundary narrower than its import closure** (flagged by:
  architecture, security, correctness, safety) — `python -m
  tasks.ci_experiment.gate` imports `tasks/__init__.py` and every task module,
  plus `tasks/shared`, the lockfile and the candidate's action pins, none of
  which Decision 7 protects.
- **Partial failure, interruption and unbounded polling** (flagged by:
  architecture, code-quality, safety, correctness, usability) — no recovery
  model for a half-pushed pair, an interrupted alternation or a run that never
  appears; temporary workspaces may leak.
- **Attempt history and top-ups** (flagged by: architecture, safety,
  correctness, usability) — local bookmarks on descendants of a mutable
  candidate move when it is amended; top-ups are not tied to the same arm
  tree and repeat every flag.
- **Guard rules too narrow** (flagged by: security, correctness,
  test-coverage) — gate bypass through `continue-on-error`, step `if` and
  other status functions; permissions as a denylist; whole-context secret
  access; push-filter forms (`branches-ignore`, negation, `create`); mise
  `cache_key` and `actions/cache/save`.
- **Fail-open defaults** (flagged by: safety, architecture, security) —
  unknown statuses, labels, unparseable sibling workflows and a corrupt
  request record.
- **Phase 4 checks request counting before Phase 5 builds it** (flagged by:
  architecture, test-coverage, correctness).

### Tradeoff Analysis

- **Security vs simplicity of the gate runtime**: a second trusted checkout
  of `main` would isolate the gate fully but adds a version to reconcile; a
  self-contained gate closure plus a narrow refusal set is enough for a
  self-check whose real barrier is the `publish` environment. Recommend the
  self-contained closure.

### Findings

#### Major

- 🟡 **Architecture / Security / Correctness / Safety**: The gate's
  tamper-protection boundary is narrower than the code it runs
  **Location**: Decisions 6 and 7
- 🟡 **Correctness**: The gate rule can be bypassed with
  `continue-on-error`, step conditions and `failure()`/`!cancelled()`
  **Location**: Phase 1 gate breakages
- 🟡 **Correctness**: "Exactly one rule" contradicts the release rule for
  `write-all`
  **Location**: Phase 1 GUARD_BREAKAGES
- 🟡 **Correctness**: Default 60-minute timeouts make paired macOS
  experiments always breach the 4 job-hour limit
  **Location**: Decisions 10, 16; Phase 7
- 🟡 **Correctness**: Siblings' planned macOS job-hours are not counted
  before their matrix expands
  **Location**: Decisions 11–12
- 🟡 **Correctness**: Push command and gate can come from different harness
  versions
  **Location**: Decision 7; Phase 6
- 🟡 **Correctness / Usability**: Top-ups do not check the same arm tree and
  must repeat the whole definition
  **Location**: Decision 15; Phase 6
- 🟡 **Safety / Architecture**: Attempt commits are tracked local bookmarks on
  descendants of the candidate, so rewriting it moves them
  **Location**: Decision 15
- 🟡 **Safety**: Gate behaviour on unreadable or unclassifiable Actions state
  is unspecified (fail-open risk)
  **Location**: Decisions 11–12
- 🟡 **Architecture / Code Quality / Usability**: Partial failure and
  interruption across multi-push operations unspecified; alternation blocks
  for hours with no resume
  **Location**: Phase 6; Phase 7
- 🟡 **Code Quality**: No error taxonomy or single translation point
  **Location**: Implementation Approach
- 🟡 **Security**: Permission rules are a denylist
  **Location**: Phase 1
- 🟡 **Security**: Secret rule misses whole-context and dynamic access
  **Location**: Phase 1
- 🟡 **Security**: No check that `publish` is still main-only before pushing
  **Location**: Phase 6
- 🟡 **Test Coverage**: API-request counting never proven through the real
  composition
  **Location**: Phase 6
- 🟡 **Test Coverage**: StubGh cannot express per-entry DELETE outcomes
  **Location**: Phase 8
- 🟡 **Test Coverage / Security / Correctness**: Trigger shapes that bypass
  identification untested (`branches-ignore`, negation, list `on:`, `create`)
  **Location**: Decision 8; Phase 1
- 🟡 **Test Coverage**: Alternation failure paths untested
  **Location**: Phase 7
- 🟡 **Usability**: `runs` lists only run IDs, so a gate rejection is
  invisible
  **Location**: Phase 6
- 🟡 **Usability**: Refusals do not say whether to wait or fix
  **Location**: Implementation Approach

#### Minor

- 🔵 **Architecture / Test Coverage / Correctness**: Phase 4 verifies request
  counting before Phase 5 exists
- 🔵 **Security**: Runs classified only by `head_branch`
- 🔵 **Security**: Loader/dumper safety unstated
- 🔵 **Correctness**: mise `cache_key` and `actions/cache/save` escape the
  cache rule
- 🔵 **Correctness**: Third-run concurrency case breaches two limits
- 🔵 **Correctness**: Saving isolation is per attempt branch, not per arm
- 🔵 **Safety**: Corrupt request record must not reset the count
- 🔵 **Code Quality**: push.py accretes concerns; repository port too broad;
  rewrite purity unstated; three time seams
- 🔵 **Standards**: `workflow_model.py` unacknowledged; annotations escaping;
  `os` parameter shadows the module; mise forwarding for boolean and repeated
  flags; `Gh*` vs `GitHub*` adapter names
- 🔵 **Test Coverage**: gate step fidelity; concurrency test barrier; own-run
  exclusion at the 24-run boundary; pre-check parity parametrisation
- 🔵 **Usability**: no dry run; multi-OS syntax; refusal hints

#### Suggestions

- 🔵 Ledger undated by design; `first_repetition` naming; Decision 1
  precedent; quota dry run; Phase 9 direct pushes on ubuntu only with an
  emergency stop; settle Decision 6's install shape; rep range read-back
  round-trip; saving tests over every job and arm.

### Strengths

- ✅ Functional core and imperative shell: guard, generator, budget, run plan
  and eviction are pure; gh, jj, clock and record sit behind Protocols wired
  only at the task edge.
- ✅ One `ExperimentRunPlan` and `BudgetGate` serve pre-check, gate and
  siblings, so the rules live in one place.
- ✅ Keeping `main.yml`'s job id preserves cache identity by construction.
- ✅ Default-deny secrets and environments catch later additions with no
  guard change.
- ✅ Boundary-driven budget tests, per-rule breakages, hermetic jj tests and
  networked tasks kept out of `check`/`default`.
- ✅ Phases ordered so the restore-only ubuntu path lands first.

### Recommended Changes

1. Make the gate's import closure self-contained and run it without
   `tasks/__init__.py`; pin the closure in a test; take the gate's action
   pins from the base; refuse candidates touching the closure or Python
   dependencies; refuse a base whose harness differs from the running one.
2. Tighten the guard: effective permissions with a disjoint allowlist rule,
   any `secrets` reference but `secrets.GITHUB_TOKEN`, gate bypass forms,
   full push/create filter semantics, mise `cache_key`, `actions/cache/save`,
   safe YAML.
3. Rebuild attempts on the base (not as children of the candidate), read
   history from `@origin`, derive top-ups from history.
4. Define failure and resume: workspace cleanup, both arms pushed together,
   bounded polling, rejected alternating attempts, fail-closed classification
   and record.
5. Choose the schedule by remaining macOS hours; count siblings' planned
   macOS hours.
6. Error taxonomy, `runs` status output, refusal details, dry runs.
7. Fix Phase 4's manual check, the double-limit test case and test seams.

## Per-Lens Results

Each lens returned the findings summarised above; full bodies are in the
coordinating session. Key per-lens summaries:

### Architecture

**Summary**: Sound functional-core design following repo precedent; the
gate's trust boundary, partial failure, unbounded polling, version skew in
sibling parsing and local-bookmark history are the gaps.

### Code Quality

**Summary**: Strong domain modelling; missing error taxonomy, failure-path
cleanup, module accretion in push.py, broad repository port, rewrite purity
and time seams.

### Test Coverage

**Summary**: Strongly test-first; gaps at seams — counting composition,
StubGh DELETE keying, trigger shapes, gate-bypass variants, alternation
failure paths, concurrency barrier.

### Correctness

**Summary**: Good boundary semantics; gate bypasses, rule overlap, macOS
job-hours arithmetic, closure and version skew, top-up tree identity,
filter semantics, non-atomic pairs.

### Security

**Summary**: Threat model correct; gate code loaded from candidate tree,
permission and secret denylists, no live check of the `publish` policy,
`head_branch` classification, safe YAML.

### Safety

**Summary**: Layered protection; fail-open classification, attempt commits
moving with the candidate, partial push recovery, unbounded polling, corrupt
record handling.

### Standards

**Summary**: Follows precedent; acknowledge `workflow_model.py`, escape
annotations, `os_` parameter, mise forwarding, adapter naming.

### Usability

**Summary**: Coherent command surface; alternation blocks without resume,
`runs` shows no status, top-ups repeat flags, refusals lack wait/fix
guidance.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-20

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Architecture / Security / Correctness / Safety**: Gate trust boundary — Partially resolved (self-contained closure, base pins and refusals added; running from `tasks/` let `tasks/types/` and candidate modules shadow the stdlib and `yaml`, and `mise.toml` `[env]` could reach the gate)
- 🟡 **Correctness**: Gate bypass forms — Resolved (made positive in pass 3 edits)
- 🟡 **Correctness**: `write-all` rule overlap — Resolved
- 🟡 **Correctness**: Paired macOS job-hours — Resolved
- 🟡 **Correctness**: Siblings' planned macOS hours — Resolved
- 🟡 **Correctness**: Harness version skew — Resolved (side effect: old slugs stranded; fixed by narrowing to the gate closure)
- 🟡 **Correctness / Usability**: Top-ups — Partially resolved (half-pushed pair unrecoverable from history; `--repetitions` additive vs target)
- 🟡 **Safety**: Attempt commits move with the candidate — Resolved
- 🟡 **Safety**: Fail-open classification — Resolved
- 🟡 **Architecture / Code Quality / Usability**: Partial failure and resumption — Resolved
- 🟡 **Code Quality**: Error taxonomy — Partially resolved (lists of findings; read and record errors unclassified)
- 🟡 **Security**: Permission denylist; secret rule; `publish` policy — Resolved
- 🟡 **Test Coverage**: Counting composition; StubGh DELETE; trigger shapes; alternation failure paths — Resolved
- 🟡 **Usability**: `runs` status; refusal guidance — Resolved
- 🔵 Remaining minors from pass 1 — Resolved, except Decision 1's precedent citation

### New Issues Introduced

- 🟡 **Correctness / Standards / Security / Safety / Architecture**: Running the gate from `tasks/` shadows the stdlib (`tasks/types/`) and admits candidate module shadowing
- 🟡 **Correctness**: Slug history cannot recover the candidate after a partial pair
- 🟡 **Correctness / Usability**: `--repetitions` means two things
- 🟡 **Test Coverage**: Partial-push outcome has no contract on the real adapter
- 🔵 Refusal type holds one reason; push ports grow again; polling in the gate-closure adapter; gate entry seams; classification in the adapter; coordinated time seams; one `publish` policy shape tested; closure test from a fixed list; gate rule still a list of forms; per-repository push serialisation; harness-equality strands slugs; quota evicting a running experiment's entries; gate token volume; top-up arm selection; unflushed progress; `runs` without rep ranges; exit code for transient refusals; help text; `iterable=` for `--os`; annotations property split; Decision 1 precedent; error naming

### Assessment

The pass-1 themes are largely closed. Edits after this pass: the gate runs from a copy of its package in an empty directory with `python -E`, and `mise.toml` `[env]`/`[hooks]` changes are refused; the gate rule matches a canonical gate job; every attempt records base, baseline and candidate ids and later attempts restore from the previous attempt at `@origin`; `--repetitions` is a per-arm target of landed repetitions and re-running resumes; `PartialPushError` is part of the port and tested against a real bare remote; two refusal bases with exit 75 for transient; one push lock per repository; harness equality narrowed to the gate closure; gate request ceiling; quota reports slugs that lost entries.

Rejected: rename `first_repetition` to `--from-repetition` (the full domain term already satisfies the naming rule); protect an in-flight experiment's entries from quota eviction (would break the work item's LRU order and its "within 20 GB immediately after" criterion; the quota now reports affected slugs instead).

## Re-Review (Pass 3) — 2026-12-20

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Correctness / Standards / Security / Safety / Architecture**: Gate run from `tasks/` shadows the stdlib — Resolved
- 🟡 **Correctness**: Partial pair unrecoverable from history — Resolved (`ExperimentRecord`)
- 🟡 **Correctness / Usability**: `--repetitions` double meaning — Resolved on push (residual: `generate`'s count)
- 🟡 **Test Coverage**: Partial-push contract on the real adapter — Resolved (residual: pre-receive hook cannot produce a partial push)
- 🔵 Pass-2 minors — Resolved, except the gate's bootstrap and canonical-job field list

### New Issues Introduced

- 🟡 **Usability / Code Quality / Safety / Test Coverage / Correctness**: Decision 19's exit 75 not carried into Decisions 16–17 and the Phase 6–7 tests
- 🟡 **Security / Correctness / Test Coverage**: Canonical gate-job equality listed only some keys; job/workflow `env`, `defaults`, `container`, refs unconstrained
- 🟡 **Security**: Gate bootstrap still ran mise and uv against the candidate's configuration
- 🟡 **Correctness**: Push lock released before the pushed runs are listed
- 🟡 **Usability / Safety**: "Landed" undefined for no-run, cancelled and failed-to-start attempts; emergency stop did not halt a background alternation
- 🔵 `canonical_gate_job` signature written two ways; `refusals.py` and `utc_now` placement versus the closure; `ArmHistory` joining jj and gh facts; annotation parse coupling; `default_max_parallel` ownership; `RunTracker` introduced twice; closure test set per phase; `harness_at` and `descends_from` reflexivity untested; push-lock test mechanism; unloadable workflow files; `-s`; `generate --repetitions`; Phase 7 manual check wording

### Assessment

Edits after this pass: the gate job copies its package, `pyproject.toml` and `uv.lock` to the runner's temp directory first and runs mise-action there with `working_directory`, an inline `mise_toml` of `GATE_TOOLS` and `env: false` (all inputs of the pinned action, verified), then `python -E -s`; the `mise.toml` table refusal is dropped as unnecessary. Rule 8a compares the whole gate-job mapping, refs must be full SHAs of the same action, no workflow-level `env` or `defaults`, unloadable files are findings, with one breakage per key. Exit codes made consistent (75 transient, 1 change) with a parametrised test. The push lock is held until the pushed runs are listed. Landed defined positively with a pending window; cancelled runs stop alternation. `update` hook, reflexive `descends_from`, `harness_at`, closure set per phase, `default_max_parallel`, annotation round trip, `generate --first-repetition/--last-repetition`.

## Re-Review (Pass 4) — 2026-12-20

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Usability / Code Quality / Safety / Test Coverage / Correctness**: Exit 75 not carried into Decisions 16–17 — Resolved
- 🟡 **Security / Correctness / Test Coverage**: Partial canonical gate-job equality — Resolved
- 🟡 **Security**: Gate bootstrap ran mise and uv against the candidate's configuration — Resolved
- 🟡 **Correctness**: Push lock released before runs listed — Resolved (side effect: post-push listing now conflicts with the 1,000 boundary)
- 🟡 **Usability / Safety**: "Landed" undefined; emergency stop did not halt alternation — Resolved
- 🔵 Pass-3 minors — Resolved, except the `ArmHistory` split (Protocol still returned it) and a missing `GATE_TOOLS` test file

### New Issues Introduced

- 🟡 **Correctness / Test Coverage**: Post-push run listing breaks Decision 14's "all requests precede the push", leaving the exactly-1,000 test with no defined outcome; paired not-found path untested
- 🟡 **Correctness**: History read not stated to run inside the push lock
- 🟡 **Correctness / Architecture**: History read from `@origin` bookmarks without a fetch misses refs from a partial push or another clone
- 🟡 **Architecture**: Gate reason contract covers only guard rules and budget limits; Actions read failures, install failures and timeouts unclassified
- 🟡 **Test Coverage**: Gate-log parsing proven only against self-rendered lines
- 🟡 **Usability**: Candidates touching `pyproject.toml`/`uv.lock` refused with no way forward
- 🔵 Trust-boundary refusal checks the candidate, not a top-up's restored tree; cache-step recognition undefined; `guard_findings` lacks a branch; push-lock ownership split between push and schedule; `run_gh` raising `ActionsReadError` for every call; mise-action input drift on pin bumps; canonical gate scripts never executed; old active runs and partly finished siblings untested; alternating resume refused while a run is in flight; silent lock wait; unknown slug; emergency stop undone by re-push; stale scratch workspaces and record recovery; `wall_clock.py`, `RepetitionRange`/`CachePolicy` homes

### Assessment

Edits after this pass: after pushing, a paired push lists its runs and, if that listing hits the request limit, releases the lock and exits 0 saying the attempts are pushed and pending; a paired not-found test. The push step (history, design, admission, push, run listing) runs wholly under the lock, owned in one place; schedules run push steps and alternation polls outside the lock, waiting first for an in-flight attempt when resuming; a waiting command says so. History fetches `ci-experiment/<slug>/*` and reads remote bookmarks tracked or not, with real-jj tests after a partial push and from a second clone. `GateReason` is a closed vocabulary (guard rules, budget limits, `GateFault.COULD_NOT_READ_GITHUB`), a failed gate with no reason is transient, `run_gh` raises `GhRequestFailedError`, and gate logs are parsed from a fixture in GitHub's log format and checked live in Phase 9. The protected-path refusal checks every attempt tree against the base and names the land-on-`main`-first way out. Cache steps are recognised by table or by `cache` in the action name and fail closed. `guard_findings` takes the branch; `canonical_gate_job(branch, pins_from)`; `VERIFIED_MISE_ACTION_REF` tripwire; the canonical gate scripts run in a test; `PushedAttempts` from the adapter; `UnknownSlugError`; README recovery and emergency-stop ordering; `test_gate_job.py`, `test_runs.py`, `wall_clock.py`, `progress.py` placed.

Rejected: the usability finding's premise that PP-1041 must add `pytest-xdist` (it is already in `pyproject.toml` and `uv.lock`); a gate-only lockfile (a new pattern beyond the item; the way-out message suffices); a durable experiment pause switch (beyond the work item; the README now orders the stop).

## Re-Review (Pass 5) — 2026-12-20

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Correctness / Test Coverage**: Post-push listing vs the 1,000 boundary — Resolved (residual: alternating outcome undefined)
- 🟡 **Correctness**: History read outside the lock — Resolved
- 🟡 **Correctness / Architecture**: History without a fetch — Resolved
- 🟡 **Architecture**: Gate reason contract — Resolved (residual: titles as prose; module placement cycle)
- 🟡 **Test Coverage**: Gate-log parsing only self-rendered — Partially resolved (the fixture still assumed titles survive in raw logs)
- 🟡 **Usability**: Dependency-changing candidates — Resolved
- 🔵 Pass-4 minors — Resolved

### New Issues Introduced

- 🟡 **Test Coverage / Correctness**: Raw job logs very probably drop `::error` titles, so `gate_reasons` would class every rejection as transient; 10-annotation cap per step
- 🟡 **Test Coverage**: Subprocess gate tests have no way to isolate `gh` (and uv's network) once the gate reads the Actions API
- 🟡 **Usability**: "Re-run the same command" refused when `--base`/`--candidate` were symbolic revisions that moved
- 🔵 `refusals.py` import cycle and generator errors in the closure; rejected-attempt exit code decided by reasons, not class; `actions_state_of` not placed in Phase 4; schedule choice versus the lock; prose enum text as the wire key; leftover scratch workspace name collision; setup-* actions that cache; alternating post-push listing at the limit; `runs` omits the jobs read; push-time source; target echo; unreadable-record safe deletion time; `generate`'s `os_` and "(networked; …)" description

### Assessment

Edits after this pass: gate reasons are read from the check-run annotations API (title kept), titled with stable member names, ordered guard-rules-first with a `MORE_REASONS` tenth annotation under GitHub's cap, with an API-shaped fixture and a Phase 6 manual check on a real past annotation. From Phase 4 every gate subprocess test uses a fake `gh` on `PATH`, the GitHub variables and `UV_OFFLINE=1`. `--base`/`--candidate` compare as commit ids and every resume message prints the short form; the met-target message names the target. `refusals.py` is a leaf, `GateReason` lives in `gate_reasons.py`, generator refusals in `generator.py`; `attempt_rejected` returns one of two classes. `actions_state_of` placed with its own tests on raw records. The push step chooses the schedule from state read under the lock. A stale same-name workspace is forgotten under the lock. Cache steps also cover `cache*` inputs and caching setup actions. Alternating post-push listing at the limit exits 75. `runs` counts jobs reads; push time is the committer timestamp; unreadable-record error gives the safe deletion time; `generate` signature and "(offline; …)" description.

Rejected: none this pass.

## Re-Review (Pass 6) — 2026-12-20

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Test Coverage / Correctness**: Gate reasons in raw-log titles — Resolved (check-run annotations, member-name titles)
- 🟡 **Test Coverage**: Subprocess gate tests and `gh`/uv isolation — Resolved
- 🟡 **Usability**: Symbolic `--base`/`--candidate` drift on resume — Resolved
- 🔵 Pass-5 minors — Resolved, except one Phase 4 test still describing the prose title

### New Issues Introduced

- 🟡 **Architecture / Correctness**: Schedule choice owned both per push step (Decision 17) and by `push_experiment` choosing `PairedSchedule`/`AlternatingSchedule` before any step (Phase 7); the last Phase 7 test described a second step a paired command never has
- 🔵 Resume short form dropped `--arm`; conflicting-candidate refusal gave no new-slug way out; `GateReason`'s type and `MORE_REASONS`'s place unstated; ten-reason boundary and reading `MORE_REASONS` untested; `cache*`-input recognition untested; Phase 4 file list missing `refusals.py`; Phase 2 example member from Phase 4; lock-release justification relied on the rolling limit; quota trim ordered against admission; Phase 4 test still expected the prose title
- Security: no findings

### Assessment

One major (flagged by two lenses), so COMMENT. Edits after this pass: the schedule has one owner — each push step applies a pure `schedule_policy` under the lock and returns `PushedPair`, `PushedSingle` or `NothingToPush`; `push_experiment` is one loop that waits outside the lock (through `RunWaiter`) after a single attempt and may move back to pairing; `PairedSchedule`/`AlternatingSchedule` removed and the Phase 7 test rewritten. `GateReason` is a frozen value over the three enums with `from_title`/`is_transient`, refusals carry the underlying member, `MORE_REASONS` is a weightless `GateFault` reported with its count, with tests for ten and eleven reasons and for reading it back. Resume short form keeps `--arm`; base/candidate conflicts name the new-slug alternative. A pre-check counts pending attempts as in flight, so releasing the lock at the limit stays conservative. The quota trims only after admission passes, never on refusal or dry run. `cache*`-input breakages; Phase 4 test titles and file list fixed.

## Re-Review (Pass 7) — 2026-12-20

Lenses re-run: architecture, correctness (the two that flagged pass 6's major).

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Architecture / Correctness**: Schedule choice owned in two places — Resolved (one pure `schedule_policy` per push step under the lock; one loop)

### New Issues Introduced

- 🟡 **Correctness**: Step outcomes named for the attempt count (`PushedSingle`) rather than the policy's choice, so a one-arm top-up or partial-pair completion would wait for its run to finish
- 🟡 **Architecture / Correctness**: No outcome lets a resumed alternating command wait for an in-flight attempt without pushing or holding the lock
- 🔵 Run polling duplicated between the push step's listing and the waiter; overdue deadline too short for multi-repetition runs and its start unstated

### Assessment

Two distinct majors, so COMMENT. Edits after this pass: outcomes are named for the policy's choice — `PushedPaired` (one or two attempts; stop), `PushedAlternating` (wait, then loop), `AwaitingRuns(branches)` (checked before a single push; wait, then loop), `NothingToPush`, `WouldPush` for dry runs — each recording whether its listing reached the API limit, which decides exit 0 versus 75. `RunWaiter` is introduced in Phase 6 (`wait_until_listed`) and extended in Phase 7 (`wait_until_complete`), owning the interval and deadlines. The overdue deadline is the plan's duration plus 30 minutes from push time. Phase 7 tests cover resuming behind an in-flight paired attempt and one-arm/partial-pair pushes returning once listed.

## Re-Review (Pass 8) — 2026-12-20

Lenses re-run: architecture, correctness.

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Correctness**: Outcomes named for the attempt count — Resolved
- 🟡 **Architecture / Correctness**: No outcome for waiting behind an in-flight attempt — Resolved (`AwaitingRuns`)
- 🔵 Duplicated polling — Resolved (`RunWaiter` from Phase 6); overdue deadline — Partially resolved (divided per OS)

### New Issues Introduced

- 🔵 Overdue duration should divide the whole matrix by `max-parallel`; re-running after an overdue refusal is refused again at once; an awaited run's rejection undefined; Decision 14's lock-release argument does not see other slugs' pending attempts; Decision 17's exit at the limit contradicted Decision 14; a dry run could wait under `AwaitingRuns`; an off-peak resume behind an in-flight attempt paired and was refused

### Assessment

No major findings; the plan is implementation-ready. Minors applied: `ExperimentRunPlan.duration` is the gate's timeout plus ceil(matrix size ÷ `max-parallel`) × job timeout, with a two-OS test; the overdue refusal says to wait for or cancel the named run; an awaited run is handled like the command's own alternating attempt; the lock-release argument is narrowed to the same slug, with gates arbitrating across slugs; the exit at the limit follows whether attempts remain, and the loop always waits for the final alternating run; `WouldPush` never waits; `AwaitingRuns` applies to any macOS job with in-flight or pending attempts, before pairing.
