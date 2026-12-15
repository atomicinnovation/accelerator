---
type: "work-item-review"
id: "PP-942-dev-stack-teardown-orphans-watcher-children-review-1"
title: "Work Item Review: Dev-Stack Teardown Orphans Watcher Children"
date: "2026-12-12T16:08:07+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-953"
target: "work-item:PP-942"
work_item_id: "PP-942"
reviewer: "Toby Clemson"
verdict: "APPROVE"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-12T19:04:09+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Dev-Stack Teardown Orphans Watcher Children

**Verdict:** REVISE

PP-942 is a coherent, well-bounded bug. Its two orphaning paths share one
root cause (children reachable only through recorded PIDs) and one fix
(process-group reaping), its context explains the circus mechanics behind
each path, and its out-of-scope list is explicit. What holds it back is the
acceptance criteria rather than the intent: the lost-`dev.json` criterion
omits the race that makes the bug appear, the open question lets the change
loosen the very oracle (`assert_stopped_cleanly`) the criteria are judged
by, and the "Arbiter and watchers killed" criterion arrives without a
requirement or a stated precondition behind it.

### Cross-Cutting Themes

- **The "Arbiter and watchers killed" criterion floats free** (flagged by:
  completeness, scope, clarity, testability) — No requirement or summary
  line names this third scenario, it does not say whether `dev.json` is
  present (if absent, it falls into the declared out-of-scope case), and it
  drops the SIGTERM-before-SIGKILL ordering that Requirement 1 demands.
- **The open question reaches into the oracle and a shared primitive**
  (flagged by: testability, clarity, scope, dependency) — Option 1 loosens
  the clean-stop check the Dev suite criterion is measured against; option 2
  changes `reap_session`, which `build_measurement/build_runner.py` also
  uses. Neither the harness change nor the other consumer is in scope or in
  Dependencies.
- **"SIGKILL only after grace" is stated but never verified** (flagged by:
  testability, clarity) — No criterion distinguishes a correct graceful
  reap from "SIGTERM then immediately SIGKILL", and Requirement 1 does not
  name which grace setting governs.
- **Requirement 3 has no verifiable outcome** (flagged by: completeness,
  testability, clarity) — "Reuse `reap_session` … if it doesn't fit, record
  why" names no place to record the reason and has no matching criterion.

### Findings

#### Major

- 🟡 **Testability**: Lost-dev.json criterion omits the race precondition
  that triggers the bug
  **Location**: Acceptance Criteria
  The bug only appears when a watcher exits promptly on SIGTERM before
  circus lists its children; the criterion's Given does not require this,
  so a test with a waiting watcher would pass before and after the fix.
- 🟡 **Testability**: Implementer may loosen the clean-stop oracle the
  criteria depend on
  **Location**: Open Questions
  Option 1 changes `assert_stopped_cleanly`, which is the pass/fail judge of
  the Dev suite criterion, and no criterion says what the check must still
  reject.

#### Minor

- 🔵 **Testability**: No criterion verifies "SIGKILL only to what outlives
  the grace period"
  **Location**: Requirements
  An implementation that SIGTERMs and immediately SIGKILLs the group would
  meet every criterion while breaking Requirement 1.
- 🔵 **Testability / Clarity**: Arbiter-and-watchers criterion drops the
  SIGTERM-first check and leaves the state file unstated
  **Location**: Acceptance Criteria: Arbiter and watchers killed
  Without `dev.json` stated as present, the scenario may be the
  out-of-scope case; without the ordering, a straight SIGKILL passes.
- 🔵 **Completeness / Scope**: Requirements and acceptance criteria do not
  map one-to-one
  **Location**: Requirements / Acceptance Criteria
  Requirement 3 has no criterion; the "Arbiter and watchers killed"
  criterion has no requirement, nor a mention in the Summary.
- 🔵 **Testability**: Unit-test criterion names scenarios but not the
  assertions
  **Location**: Acceptance Criteria: Unit tests
  "Cover" can be claimed by any test touching the path; Requirement 2's
  "PIDs before `quit`" ordering appears in no criterion.
- 🔵 **Scope**: Implied test-harness changes sit outside the Requirements
  **Location**: Technical Notes
  Wrapping `signal_group` in `EscalationRecorder`, and possibly changing the
  clean-stop check, are real work absent from Requirement 4.
- 🔵 **Dependency**: Changing `reap_session` would affect
  `build_measurement`, which is not named as a consumer
  **Location**: Open Questions
  Option 2 alters a primitive shared with the build-measurement runner that
  PP-962 relies on.
- 🔵 **Dependency**: Reliance on circus internals is not recorded as an
  assumption
  **Location**: Dependencies / Assumptions
  The whole group-reaping approach rests on circus starting watchers with
  `os.setsid()`; a circus upgrade dropping that would silently break the
  fix.
- 🔵 **Dependency**: A low-priority bug blocks PP-962
  **Location**: Frontmatter: priority
  The blocking role and the low priority are not reconciled.
- 🔵 **Clarity**: "The grace period" and "record why" have no stated
  referent
  **Location**: Requirements
  Two grace settings are mentioned (`grace_kill`, `grace_quit`); neither is
  named as the one governing group reaping.
- 🔵 **Clarity**: The success condition switches between "group member",
  "child" and "watcher child"
  **Location**: Acceptance Criteria
  The Assumptions show these sets differ (a `setsid`-ing child is a child
  but not a group member).
- 🔵 **Clarity**: "Pass assert_stopped_cleanly" depends on the unsettled
  Open Question
  **Location**: Open Questions / Acceptance Criteria: Dev suite
  The criterion's meaning shifts with whichever option is picked, and
  option 2's "the reap" has no named function.
- 🔵 **Clarity**: "Fake" is undefined and used in two senses
  **Location**: Context / Acceptance Criteria: Unit tests
  Integration-suite stand-in processes versus test-double process-group
  ops.
- 🔵 **Clarity**: "Worker" appears beside "watcher", and "again" has no
  clear referent
  **Location**: Context
  The sentence explaining the Requirement 2 race switches terms.
- 🔵 **Completeness**: Reproduction steps are implied in prose rather than
  stated explicitly
  **Location**: Summary / Context
  The trigger, action, expected and actual outcomes are spread across
  sections rather than given as numbered steps per path.

#### Suggestions

- 🔵 **Testability**: "Server (or frontend)" leaves unclear which watchers
  must be verified
  **Location**: Acceptance Criteria: Watcher killed out of band
  Could be read as needing only one watcher shown working.
- 🔵 **Testability**: Requirement 3's fallback has no verifiable outcome
  **Location**: Requirements
  Downgrade to a Technical Note or add a criterion.
- 🔵 **Clarity**: Several team-internal terms are used without definition
  **Location**: Dependencies / Assumptions / Technical Notes
  "Condition records", "descendant snapshot", "escalation record",
  "killed-by-test record".
- 🔵 **Dependency**: PP-123's unticked criteria are a follow-up action that
  is not recorded
  **Location**: Drafting Notes
  Nothing prompts annotating PP-123 once this item lands.

### Strengths

- ✅ The two orphaning paths are bundled for a sound reason: shared root
  cause, shared fix, and Requirement 2 explicitly reuses Requirement 1's
  mechanism.
- ✅ Context explains the mechanism behind each path (`reap_descendants`
  reaches only recorded PIDs; circus lists children only after signalling),
  so every requirement's reason is visible.
- ✅ The Dev suite criterion requires the children to still be alive when
  `dev:stop` runs, so the reworked out-of-band tests must fail before the
  fix.
- ✅ Undoing PP-956's workarounds keeps verification inside the item: the
  fix ships with the tests that prove it.
- ✅ Out-of-scope cases (lost `dev.json` with unreachable arbiter, patching
  circus, production grace defaults) are stated explicitly.
- ✅ Frontmatter links (parent, blocks, derived_from, relates_to) are
  complete and agree with the Dependencies body; "Blocked by: none" matches
  the source plan, where PP-956 Phase 1 has merged.
- ✅ The relationship to PP-123 is handled carefully — background, not
  reopened, its unticked criteria taken over here.

### Recommended Changes

1. **Add the race to the lost-`dev.json` Given** (addresses: Lost-dev.json
   criterion omits the race precondition)
   Require watchers that exit promptly on SIGTERM without waiting for their
   children, and require the regression test to fail on pre-fix code.
2. **Settle the open question, or fence the oracle** (addresses: Implementer
   may loosen the clean-stop oracle; "Pass assert_stopped_cleanly" depends
   on the Open Question; Changing `reap_session` would affect
   `build_measurement`; Implied test-harness changes)
   Prefer option 2 done in a dev-specific wrapper so neither the oracle nor
   the shared primitive changes. If option 1 stays possible, add criteria
   that `test_the_clean_stop_check_sees_our_forced_kill` still passes
   unchanged and that the check still fails on a live member SIGKILLed
   without a logged SIGTERM. Either way, bring the `EscalationRecorder`
   change into Requirement 4.
3. **Anchor the "Arbiter and watchers killed" scenario** (addresses:
   Arbiter-and-watchers criterion; Requirements and criteria do not map
   one-to-one; third scenario not in Summary)
   State `dev.json` is intact, add the SIGTERM-before-SIGKILL ordering, and
   widen Requirement 1 (and the Summary) to say the arbiter may also be
   dead.
4. **Make the grace rule testable** (addresses: No criterion verifies
   "SIGKILL only after grace"; "The grace period" has no referent)
   Name `grace_kill` (or whichever governs) in Requirement 1, and add unit
   criteria: members that exit within grace receive no SIGKILL; a member
   ignoring SIGTERM is SIGKILLed only after grace.
5. **State assertions in the unit-test criterion** (addresses: Unit-test
   criterion names scenarios but not the assertions)
   Spell out the expected signals for the leaderless group, and that arbiter
   PIDs are read before `quit`.
6. **Resolve Requirement 3's verifiability** (addresses: Requirement 3's
   fallback has no verifiable outcome)
   Either demote it to a Technical Note (it is "a mild preference") or add a
   criterion naming where the reason is recorded (e.g. the PR description).
7. **Unify terminology** (addresses: success condition switches terms;
   "fake" in two senses; "worker" beside "watcher"; undefined internal
   terms; "server (or frontend)")
   Use "members of the watcher's process group" throughout the criteria,
   "test-double process-group ops" in the unit criterion, "watcher" in
   Context, gloss the harness terms on first use, and say "each of the
   server and frontend watchers".
8. **Record the circus coupling and the PP-962 scheduling** (addresses:
   Reliance on circus internals; Low-priority bug blocks PP-962; PP-123
   follow-up)
   Add an Assumptions bullet on circus's `os.setsid()` preexec; reconcile
   priority with the PP-962 block (or downgrade to relates-to); note
   annotating PP-123 on completion.
9. **Optionally add a Reproduction subsection** (addresses: Reproduction
   steps implied in prose)
   One numbered sequence per path.

---
*Review generated by /accelerator:review-work-item*

## Per-Lens Results

### Clarity

**Summary**: PP-942 is clear for a bug report. The Summary, Context,
Requirements and Acceptance Criteria all describe the same two orphaning
paths, and the scope is stated firmly. The remaining problems are small:
terminology drifts ("fake" in two senses, "worker" beside "watcher"), one
criterion leaves its precondition implicit, a few team-internal terms go
undefined, and "pass assert_stopped_cleanly" shifts with the Open Question.

**Strengths**:
- The Summary names both orphaning paths precisely, and Context,
  Requirements and Out of scope all use the same two-path framing.
- Actors are named explicitly: `dev:stop` reaps, the arbiter supplies PIDs,
  `kill_out_of_band` or a new helper does the test-side kill.
- Context explains the mechanism behind each path.
- Drafting Notes settle otherwise ambiguous points (PP-123 not reopened,
  `reap_session` a preference, tests cited by name).
- The out-of-scope lost-state-plus-unreachable-arbiter case is stated
  outright.

**Findings**:
- 🔵 minor / high — **"Fake" is undefined and used in two different
  senses** (Context / Acceptance Criteria: Unit tests). Integration-suite
  stand-in processes versus test-double process-group ops. Gloss the first
  on first use and rename the second.
- 🔵 minor / medium — **"Worker" appears beside "watcher", and "again" has
  no clear referent** (Context). Use "watcher" consistently; describe or
  drop the earlier listing that "again" implies.
- 🔵 minor / medium — **Third scenario leaves dev.json state and signal
  ordering implicit** (Acceptance Criteria: Arbiter and watchers killed).
  State `dev.json` is present and whether SIGTERM-first applies.
- 🔵 minor / medium — **The success condition switches between "group
  member", "child" and "watcher child"** (Acceptance Criteria). Pick one
  term, or say the sets deliberately differ.
- 🔵 minor / medium — **"Pass assert_stopped_cleanly" depends on the
  unsettled Open Question** (Open Questions / Acceptance Criteria: Dev
  suite). Use one name for the check and name the reaping function option 2
  would change.
- 🔵 minor / medium — **"The grace period" and "record why" have no stated
  referent** (Requirements). Name the grace setting and where the reason is
  recorded.
- 🔵 suggestion / medium — **Several team-internal terms are used without
  definition** (Dependencies / Assumptions / Technical Notes). Gloss
  "condition records", "descendant snapshot", "escalation record",
  "killed-by-test record", or point to the PP-956 plan.

### Completeness

**Summary**: PP-942 is structurally very complete for a bug. Every expected
section is present with real content and the frontmatter is intact. The
gaps are small: reproduction is spread across Summary and Context, and
requirements and criteria do not map one-to-one.

**Strengths**:
- Frontmatter is complete and consistent with the body header.
- Context explains the forces behind the work in depth.
- Requirements are specific enough to start work.
- Dependencies, Assumptions and Open Questions have substance.
- Drafting Notes give an explicit out-of-scope list.
- The source plan backs up the item's account of the gap.

**Findings**:
- 🔵 minor / medium — **Reproduction steps are implied in prose rather than
  stated explicitly** (Summary / Context). Add a Reproduction subsection
  with one numbered sequence per path.
- 🔵 minor / medium — **Requirements and acceptance criteria do not map
  one-to-one** (Requirements / Acceptance Criteria). Add a criterion for
  Requirement 3; widen Requirement 1 or add a requirement for "Arbiter and
  watchers killed".

### Dependency

**Summary**: The work item maps its main couplings well; PP-962 is recorded
consistently and "Blocked by: none" matches the source plan. Smaller gaps:
the circus coupling is described but not recorded as a dependency or
assumption, `build_measurement` is not named as a consumer of
`reap_session`, and the low priority is not reconciled with blocking
PP-962.

**Strengths**:
- The PP-962 Blocks entry agrees between frontmatter and body, with a
  reason.
- "Blocked by: none" is accurate; PP-956 Phase 1 has merged.
- Patching circus is out of scope, so no vendor release can gate the fix.
- Assumptions record the reliance on the arbiter's `pids` command.
- Test-side consumers of the changed helpers are named.

**Findings**:
- 🔵 minor / medium — **Reliance on circus internals is not recorded as an
  external dependency or assumption** (Dependencies). Add an Assumptions
  bullet on `os.setsid()` and a Dependencies note naming circus.
- 🔵 minor / medium — **Changing reap_session would affect
  build_measurement, which is not named as a consumer** (Open Questions).
  Note the constraint, or limit option 2 to a dev-specific wrapper.
- 🔵 minor / medium — **A low-priority bug blocks PP-962, and the
  scheduling consequence is not addressed** (Frontmatter: priority).
  Reconcile, raise priority, or downgrade to relates-to.
- 🔵 suggestion / low — **PP-123's unticked criteria are a follow-up action
  that is not recorded** (Drafting Notes). Note annotating PP-123 on
  completion.

### Scope

**Summary**: PP-942 is a well-bounded, coherent bug. Both paths serve one
promise and share one fix; Requirement 2 builds on Requirement 1, so
splitting would duplicate work. Undoing PP-956's workarounds is the natural
verification. Remaining issues: one criterion goes beyond the Summary, and
some harness changes are implied only in Technical Notes and Open
Questions.

**Strengths**:
- Bundling the two paths is justified by shared root cause and fix.
- An explicit Out of Scope list.
- The relationship to PP-123 avoids overlap.
- Requirement 4 keeps verification inside the item.
- Deliverable on its own: blocks PP-962, blocked by nothing.

**Findings**:
- 🔵 minor / medium — **"Arbiter and watchers killed" scenario not named in
  Summary or Requirements** (Acceptance Criteria). Broaden Requirement 1 and
  the Summary, or drop the criterion.
- 🔵 minor / medium — **Implied test-harness changes sit outside the
  Requirements** (Technical Notes). Bring `EscalationRecorder` and any
  clean-stop-check change into Requirement 4, or pick the option that
  leaves the check unchanged.

### Testability

**Summary**: Mostly testable: both paths, expected and actual outcomes, and
Given/When/Then criteria tied to named suite tests, with the
children-alive-at-stop guard against accidental passes. Weak points: the
lost-`dev.json` criterion omits the race; "SIGKILL only after grace" has no
criterion; the open question can loosen the oracle; the unit-test criterion
lists scenarios but not outcomes.

**Strengths**:
- Context gives each path as a full reproduction mechanism.
- The Dev suite criterion makes the reworked tests fail before the fix.
- Criteria are runnable checks with clear pass/fail.
- Out-of-scope cases are named, so criteria are not over-read.

**Findings**:
- 🟡 major / high — **Lost-dev.json criterion omits the race precondition
  that triggers the bug** (Acceptance Criteria). Add "watchers exit
  promptly on SIGTERM without waiting for their children" to the Given, and
  require the test to fail pre-fix.
- 🟡 major / medium — **Implementer may loosen the clean-stop oracle the
  criteria depend on** (Open Questions). Settle the question; if loosened,
  require `test_the_clean_stop_check_sees_our_forced_kill` unchanged and a
  failing case for an un-SIGTERMed SIGKILL.
- 🔵 minor / high — **No criterion verifies "SIGKILL only to what outlives
  the grace period"** (Requirements). Add the exits-within-grace and
  ignores-SIGTERM outcomes.
- 🔵 minor / high — **Unit-test criterion names scenarios but not the
  assertions** (Acceptance Criteria). State expected signals and the
  PIDs-before-`quit` ordering.
- 🔵 minor / medium — **Arbiter-and-watchers criterion drops the
  SIGTERM-first check and leaves the state file unstated** (Acceptance
  Criteria). Rewrite with `dev.json` intact and the ordering.
- 🔵 suggestion / medium — **"Server (or frontend)" leaves unclear which
  watchers must be verified** (Acceptance Criteria). Say "each of".
- 🔵 suggestion / low — **Requirement 3's fallback has no verifiable
  outcome** (Requirements). Demote to a Technical Note or add a criterion.

## Re-Review (Pass 2) — 2026-12-12T17:54:45+00:00

**Verdict:** COMMENT

Before this pass, the group-SIGKILL open question was settled with the
author: `reap_session` sends its closing group SIGKILL only to a group that
still has members (new Requirement 4), and `assert_stopped_cleanly` is not
loosened. The other pass 1 findings were fixed without needing a decision.

### Previously Identified Issues

- 🟡 **Testability**: Lost-dev.json criterion omits the race precondition —
  Resolved
- 🟡 **Testability**: Implementer may loosen the clean-stop oracle —
  Resolved (option 1 ruled out; self-tests must pass unchanged)
- 🔵 **Testability**: No criterion verifies "SIGKILL only after grace" —
  Resolved
- 🔵 **Testability / Clarity**: Arbiter-and-watchers criterion — Resolved
- 🔵 **Completeness / Scope**: Requirements and criteria do not map
  one-to-one — Resolved
- 🔵 **Testability**: Unit-test criterion names scenarios not assertions —
  Partially resolved (the leaderless-group bullet still states one case
  rather than both)
- 🔵 **Scope**: Implied test-harness changes outside Requirements — Resolved
- 🔵 **Dependency**: `build_measurement` not named as consumer — Resolved
- 🔵 **Dependency**: Circus internals not recorded — Partially resolved
  (`os.setsid()` recorded; the arbiter `pids` reliance is not)
- 🔵 **Dependency**: Low-priority bug blocks PP-962 — Partially resolved
  (the scheduling is reconciled, but why PP-962 is blocked is still
  unexplained)
- 🔵 **Clarity**: Grace period / "record why" referents — Resolved
- 🔵 **Clarity**: Success-condition terminology — Resolved
- 🔵 **Clarity**: "Pass assert_stopped_cleanly" depends on Open Question —
  Resolved
- 🔵 **Clarity**: "Fake" in two senses — Resolved
- 🔵 **Clarity**: "Worker" beside "watcher" — Resolved
- 🔵 **Completeness**: Reproduction steps implied — Resolved
- 🔵 **Testability**: "Server (or frontend)" — Resolved
- 🔵 **Testability**: Requirement 3's fallback unverifiable — Partially
  resolved (a criterion now exists, but its escape clause means it is
  always met)
- 🔵 **Clarity**: Undefined team-internal terms — Partially resolved
  (harness terms glossed; `dev.json`, circus, `quit` not)
- 🔵 **Dependency**: PP-123 follow-up unrecorded — Resolved (in
  Dependencies; not yet in the checklist)

### New Issues Introduced

- 🟡 **Testability + Clarity** (merged): The escalation record's capture of
  group signals is neither verified nor defined. Requirement 5 needs the
  record to capture group signals, but no criterion or self-test checks
  this. The item also does not say what `assert_stopped_cleanly` asserts,
  or how it classifies a group SIGTERM or SIGKILL. Without both, the
  suite-level criteria could pass while groups are SIGKILLed.
- 🔵 **Testability**: "Arbiter and watchers killed" has no named verifying
  test.
- 🔵 **Testability**: The red phase for the lost-state test rests on a race;
  its reliability is unstated.
- 🔵 **Testability**: No criterion checks `build_runner` is unchanged.
- 🔵 **Completeness**: PP-123 completion step is outside the checklist.
- 🔵 **Completeness**: Reproduction does not point to the concrete setup.
- 🔵 **Clarity**: The Drafting Note on group SIGKILL reads as if group
  signals are already recorded.
- 🔵 **Clarity**: It is unclear whether Requirement 4 stands if Requirement
  3's fallback is used.
- 🔵 **Clarity**: Per-member versus group SIGKILL wording differs between
  Requirement 1 and elsewhere.
- 🔵 **Clarity**: "Our code" and the PID-recording actor are loosely
  attributed.
- 🔵 **Dependency**: The reason for blocking PP-962 seems to conflict with
  Requirement 4's "no observable change".
- 🔵 **Scope** (suggestion): The summary does not mention the shared
  `reap_session` change; splitting the two paths is possible if the
  critical path demands it.
- 🔵 **Completeness** (suggestion): Status `draft` may understate readiness.
  Not acted on: status changes belong to a separate workflow.

### Assessment

The pass 1 major findings are resolved. The one remaining major finding,
raised by two lenses about the same concern, is below the REVISE threshold.
The item is acceptable as-is. The remaining findings are mechanical and are
being addressed after this pass; the status suggestion is left to the
status workflow.


### Addressed After Pass 2

The remaining findings were fixed in the work item without needing a
decision: group signals are keyed by process-group ID, with a new harness
self-test; what `assert_stopped_cleanly` asserts is written down; each
criterion names its verifying test; the red phase must fail on 5 of 5
runs; the leaderless-group unit cases are split in two; there are criteria
for `test_build_runner.py` and PP-123; the Reuse criterion is concrete;
the circus `pids` reliance is recorded; the reason PP-962 is blocked is
explained; and terms are glossed. The status was left unchanged.

## Re-Review (Pass 3) — 2026-12-12T18:10:41+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Testability + Clarity**: Escalation record's capture of group
  signals neither verified nor defined — Resolved
- 🔵 **Testability**: "Arbiter and watchers killed" has no named test —
  Resolved
- 🔵 **Testability**: Red phase rests on a race — Resolved
- 🔵 **Testability**: Leaderless-group unit cases — Resolved
- 🔵 **Testability**: No criterion for `build_runner` — Resolved
- 🔵 **Testability**: Reuse criterion can always be met — Resolved
- 🔵 **Completeness**: PP-123 step outside checklist — Resolved
- 🔵 **Completeness**: Reproduction setup pointer — Resolved
- 🔵 **Clarity**: Drafting Note implies group signals already recorded —
  Resolved
- 🔵 **Clarity**: Requirement 4 versus Requirement 3 fallback — Resolved in
  pass 2 fixes, then reversed in pass 3 fixes after scope's finding
  (Requirement 4 now lapses if the fallback is used)
- 🔵 **Clarity**: Per-member versus group SIGKILL — Resolved
- 🔵 **Clarity**: Undefined `dev.json`, circus, `quit`, "our code" —
  Resolved
- 🔵 **Dependency**: Circus `pids` reliance — Resolved
- 🔵 **Dependency**: Reason PP-962 is blocked — Resolved

### New Issues Introduced

No critical or major findings. Minor findings and suggestions, all fixed
after this pass:

- 🔵 **Clarity + Testability**: "SIGKILL only the watcher process"
  conflicted with the arbiter-and-watchers test; each test's kill set is
  now explicit.
- 🔵 **Clarity**: "Each member received SIGTERM" literally included the
  killed leader; it is now limited to members that outlived the watcher,
  and to signals from our code.
- 🔵 **Clarity**: The self-test expected a group kill, but Requirement 1
  allows either kind; it now accepts a kill to the group or to the child.
- 🔵 **Clarity / Testability**: The red step now says it runs the updated
  tests against the unchanged production code, and names the expected
  failure ("survived the stop").
- 🔵 **Testability**: The self-test's precondition now pins the leader as
  killed out of band.
- 🔵 **Testability**: Added a negative self-test showing that a group
  SIGTERM to a non-fake is caught.
- 🔵 **Testability**: The escalation unit case now requires the SIGKILL to
  wait for `grace_kill`.
- 🔵 **Scope**: Requirement 4 now lapses if Requirement 3's fallback is
  used.
- 🔵 **Scope + Dependency**: A split-off lost-`dev.json` follow-up inherits
  the PP-962 block.
- 🔵 **Scope**: The Summary now mentions the harness work.
- 🔵 **Clarity**: Defined "a fake's child is a fake", "clean stop", "warm
  no-op run" and "build-changing".
- 🔵 **Dependency**: "Blocked by" now names the PP-956 harness it builds
  on.
- 🔵 **Completeness**: The PP-123 criterion now quotes the exact criteria.
  Only the `dev:stop` criterion is ticked; the cross-platform one also
  covers `dev:status` and macOS/Linux parity, so it only gains a note.

### Assessment

The item is ready for planning. Three passes have taken it from REVISE to
COMMENT with no critical or major findings left. The pass 3 minor findings
were fixed after this pass. The status is left as `draft`; changing it
belongs to the status workflow.

## Verdict Changed — 2026-12-12T19:04:09+00:00

**Verdict:** APPROVE

Changed from COMMENT to APPROVE by Toby Clemson after the pass 3 fixes.
