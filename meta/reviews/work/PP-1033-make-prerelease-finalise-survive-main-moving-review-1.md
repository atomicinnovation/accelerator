---
type: "work-item-review"
id: "PP-1033-make-prerelease-finalise-survive-main-moving-review-1"
title: "Work Item Review: Make prerelease finalise survive `main` moving"
date: "2026-12-24T13:53:41+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:PP-1033"
work_item_id: "PP-1033"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 4
tags: []
last_updated: "2026-12-24T14:06:22+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Make prerelease finalise survive `main` moving

**Verdict:** REVISE

The item names one real defect with a clear trigger and quantified cost, and
it is the right size for a bug. It is still the skeleton that extraction left:
the field criterion is circular, so it cannot fail, "publishes" has no
observable post-conditions, the fix's shape (pull versus rebase, retry bound,
conflicts) is undecided, and the reproduction detail lives only in the
research. The Dependencies section understates the closure-time and sibling
couplings and packs the PP-1050 constraint into undefined terms.

### Cross-Cutting Themes

- **The field criterion counts only qualifying merges** (flagged by:
  testability, clarity, scope, dependency) — a prerelease that fails because
  `main` moved is not green, so its merge never qualifies, and the criterion
  holds whatever the fix does. It also ties a small fix's closure to
  PP-1036's loop without listing that as a dependency.
- **The fix's behaviour is undefined beyond the happy path** (flagged by:
  testability, clarity, completeness) — "pull or rebase and retry" leaves
  the strategy, what is pushed, the retry bound and the conflict outcome
  open.
- **The failure signature and evidence sit outside the item** (flagged by:
  completeness, testability, clarity) — the rejection message, the failing
  step and the failed runs are only in the research.

### Findings

#### Critical

- 🔴 **Testability**: Field criterion counts only qualifying merges, so it
  can never fail
  **Location**: Acceptance Criteria
  A prerelease that fails because `main` moved is not a qualifying merge,
  so the criterion passes whatever the fix does. The epic counts every
  prerelease run in the window, whatever its outcome.

#### Major

- 🟡 **Testability**: "Still publishes" has no observable post-conditions
  **Location**: Acceptance Criteria
  The test criterion does not say where the tag points, what `main` must
  contain or what the release is published against, so a force-push or a
  tag off `main` could pass.
- 🟡 **Testability**: Expected behaviour for conflicts and exhausted retries
  is unspecified
  **Location**: Requirements
  No retry bound and no outcome for a conflicting advance or for `main`
  moving again are given.
- 🟡 **Clarity**: Race criterion is circular when measured over qualifying
  merges
  **Location**: Acceptance Criteria
  Merged into the critical finding above.
- 🟡 **Clarity**: Coupled dependency on PP-1050 is dense with undefined
  terms and unclear referents
  **Location**: Dependencies
  "needs closure", "whole-run judgement" and two senses of `prerelease`
  leave the constraint on this fix unclear.
- 🟡 **Completeness**: Bug reproduction details are thin and live only in
  referenced documents
  **Location**: Requirements
  The rejection message, failing step, race window and failed run IDs are
  absent.
- 🟡 **Dependency**: Closing the item depends on PP-1036, PP-1050 and
  PP-1020, but none is listed
  **Location**: Dependencies
  The 8-merge criterion cannot be judged until the loop, its qualification
  rule and the timing tool's records exist.
- 🟡 **Dependency**: No order relative to the siblings that rework finalise
  and the prerelease job
  **Location**: Dependencies
  PP-1019, PP-1026, PP-1023 and PP-1042 change the same path.
- 🟡 **Scope**: Closure tied to the epic-level loop's 8 qualifying merges
  **Location**: Acceptance Criteria
  An S-sized fix could stay open for weeks on a window it does not control.

#### Minor

- 🔵 **Clarity**: Remedy "pull or rebase and retry" leaves the strategy and
  the retried action ambiguous
  **Location**: Summary
- 🔵 **Clarity**: "Build", "target branch" and "lost" are used loosely
  **Location**: Requirements
- 🔵 **Completeness**: Context is a pointer to the epic, not an explanation
  **Location**: Context
- 🔵 **Completeness**: Requirements state the outcome but not the change
  **Location**: Requirements
- 🔵 **Testability**: Field criterion can pass without `main` ever moving
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Reproduction leaves out the observed failure signature
  **Location**: Requirements
- 🔵 **Dependency**: November evidence expires; PP-1029 is not referenced
  **Location**: Dependencies
- 🔵 **Dependency**: "Blocks: none" omits PP-1036 and the epic's race
  criterion
  **Location**: Dependencies
- 🔵 **Scope**: Coupling note lets this item take on PP-1050's
  qualification rule
  **Location**: Dependencies

#### Suggestions

- 🔵 **Clarity**: Epic-level jargon is used without definition or pointer
  **Location**: Context
- 🔵 **Completeness**: Open Questions says "None yet" while points are open
  **Location**: Open Questions
- 🔵 **Completeness**: No Technical Notes carrying the known code location
  **Location**: Technical Notes

### Strengths

- ✅ One defect, one fix, a bug-sized unit with a precise trigger.
- ✅ The cost is quantified (7 of 29 prereleases, about 90 minutes each).
- ✅ The first criterion asks for an automated test of the race rather than
  relying on chance observation.
- ✅ The PP-1050 coupling explains a subtle mechanism and records the
  exemption from measure-first ordering.

### Recommended Changes

1. **Count every prerelease run in the window, whatever its outcome, and
   classify a race failure by its signature** (addresses: field criterion
   counts only qualifying merges; race criterion is circular; reproduction
   leaves out the signature; field criterion can pass vacuously)
2. **Decide the fix's shape and state post-conditions for the happy, moved,
   moved-again, conflict and non-race rejection cases, keeping the tag on
   the exact built commit** (addresses: no post-conditions; conflicts and
   retries unspecified; remedy ambiguous; requirements state outcome only)
3. **Separate merging from closing: close on the automated tests plus a
   bounded observation, and leave the 8-merge criterion to PP-1036 and the
   epic** (addresses: closure tied to the loop; closure dependencies not
   listed)
4. **Rewrite Dependencies plainly: the job name and needs stay unchanged,
   name the siblings that must keep the behaviour, PP-1036 as blocked, and
   PP-1029 as related** (addresses: dense coupling; sibling order; Blocks
   none; PP-1029; PP-1050 scope creep)
5. **Expand Context and add Reproduction and Technical Notes** (addresses:
   thin reproduction; context a pointer; jargon; no technical notes; open
   questions)

## Per-Lens Results

### Clarity

**Summary**: The defect is stated plainly, but the second criterion is
circular, the PP-1050 coupling is dense with undefined terms, the remedy
leaves pull versus rebase and the retry open, and epic terms are undefined.

**Strengths**: Expected/Actual pair with a clear trigger; the cost is
quantified; the Context points to the epic rather than restating it.

**Findings**:
- major / high — Acceptance Criteria — Race criterion is circular when
  measured over qualifying merges.
- major / high — Dependencies — Coupled dependency on PP-1050 is dense with
  undefined terms and unclear referents.
- minor / medium — Summary — "pull or rebase and retry" leaves the strategy
  and the retried action ambiguous.
- minor / medium — Requirements — "build", "target branch" and "lost" are
  used loosely.
- suggestion / medium — Context — Epic-level jargon without definition.

### Completeness

**Summary**: All core sections exist, but the Context is a pointer, the
reproduction is one line and the fix lives only in the Summary.

**Strengths**: Complete frontmatter; a clear Summary; Expected/Actual
framing; two distinct criteria; a real coupling recorded.

**Findings**:
- major / high — Requirements — Bug reproduction details are thin and live
  only in referenced documents.
- minor / high — Context — Context is a pointer, not an explanation.
- minor / medium — Requirements — Requirements state the outcome but not
  the work.
- suggestion / medium — Open Questions — "None yet" while points are open.
- suggestion / medium — Technical Notes — No section carrying the code
  location.

### Dependency

**Summary**: The PP-1050 coupling is recorded well, but "Blocked by: none"
and "Blocks: none" understate the closure-time couplings, and the siblings
that rework finalise are not ordered.

**Strengths**: The PP-1050 mechanism is explained; the exemption from the
CI timing tool is stated; the epic and research are traceable.

**Findings**:
- major / high — Dependencies — Closure depends on PP-1036, PP-1050 and
  PP-1020, none listed.
- major / medium — Dependencies — No order relative to PP-1019, PP-1026,
  PP-1023 and PP-1042.
- minor / medium — Dependencies — November evidence expires; PP-1029 not
  referenced.
- minor / medium — Dependencies — "Blocks: none" omits PP-1036 and the
  epic's race criterion.

### Scope

**Summary**: A single coherent bug fix of the right size; its edges are the
closure window it imports from the epic and the offer to change PP-1050's
rule.

**Strengths**: One problem, one fix; kind and size fit; Summary,
Requirements and first criterion agree; the edge with the epic is explicit.

**Findings**:
- major / medium — Acceptance Criteria — Closure tied to the epic-level
  loop's 8 qualifying merges.
- minor / medium — Dependencies — Coupling note lets this item take on
  PP-1050's qualification rule.

### Testability

**Summary**: The trigger is clear and an automated test is asked for, but
the field criterion cannot fail, "publishes" has no post-conditions, and
the failure modes are unspecified.

**Strengths**: Expected/Actual with a precise trigger; an automated test of
the race; a quantified baseline.

**Findings**:
- critical / high — Acceptance Criteria — Field criterion counts only
  qualifying merges, so it can never fail.
- major / high — Acceptance Criteria — "Still publishes" has no observable
  post-conditions.
- major / medium — Requirements — Conflicts and exhausted retries
  unspecified.
- minor / medium — Acceptance Criteria — Field criterion can pass without
  `main` ever moving.
- minor / medium — Requirements — Reproduction leaves out the failure
  signature.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-24

**Verdict:** REVISE

### Previously Identified Issues

- 🔴 **Testability**: Field criterion counts only qualifying merges — Resolved
  (every prerelease run, whatever its outcome, classified by signature)
- 🟡 **Testability**: "Still publishes" has no post-conditions — Resolved
- 🟡 **Testability**: Conflicts and exhausted retries unspecified — Resolved
- 🟡 **Clarity**: Race criterion circular — Resolved
- 🟡 **Clarity**: PP-1050 coupling dense with undefined terms — Resolved
- 🟡 **Completeness**: Reproduction thin — Resolved (Reproduction section)
- 🟡 **Dependency**: Closure depends on PP-1036, PP-1050, PP-1020 — Resolved
  (the 8-merge criterion left with PP-1036)
- 🟡 **Dependency**: No order relative to siblings — Resolved
- 🟡 **Scope**: Closure tied to the epic loop — Resolved
- 🔵 All review-1 minors and suggestions — Resolved

### New Issues Introduced

- 🟡 **Testability**: Observation criterion has no time bound and no
  recorded start
- 🟡 **Clarity**: Conflict trigger differs between Requirement 5 and its
  criterion (git conflict versus any change to a bump-owned file)
- 🟡 **Clarity**: Summary's merge direction contradicts Requirement 3's
  parent order
- 🔵 **Testability**: Retry bound tested only on the exhausted side; other
  rejection's input and outcome unspecified; only one rejection string
  exercised; uncontended path does not assert no fetch; stable-release
  assertions unnamed; no-force-push asserted only indirectly
- 🔵 **Clarity**: "repeats step 3" ambiguous; logged commit has two
  referents; base of B inconsistent; designed fail-closed exits counted
  without saying what follows; "the user" undefined; "measured jobs"
  undefined
- 🔵 **Dependency**: Sibling ordering stated but not an edge; merge path
  relies on the shallow checkout; closure depends on the merge hold
- 🔵 **Completeness**: Nowhere to record observation runs; Context does
  not explain stable-release scope
- 🔵 **Scope**: Observation window unbounded; forward constraint on
  siblings

### Assessment

The item now has a decided, release-safe fix shape and testable criteria,
but three majors remain (unbounded observation, conflict trigger, merge
direction). All pass-2 findings were addressed in the item: the merge
direction and conflict trigger were made consistent, the retry count was
made exact (at most 4 pushes), criteria were added for the retry boundary,
both rejection strings, a named other-rejection, shallow and
non-fast-forward-refusing test remotes and both finalise tasks, the
observation was time-boxed with a recorded start and a Verification Runs
section, and the sibling ordering was reworded as a preference guarded by
tests.

## Re-Review (Pass 3) — 2026-12-24

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Testability**: Observation criterion unbounded — Resolved (recorded
  start, 30-day bound, Verification Runs section)
- 🟡 **Clarity**: Conflict trigger inconsistent — Resolved (git conflict
  only; clean changes to bump-owned files merge)
- 🟡 **Clarity**: Summary's merge direction contradicted Requirement 3 —
  Resolved
- 🔵 All pass-2 minors and suggestions — Resolved

### New Issues Introduced

- 🟡 **Clarity**: Contradictory statements about whether the CI timing
  tool exists yet
- 🔵 **Clarity**: "finalise" sometimes means only the prerelease path; no
  rule for a push rejected for two reasons; the 30-day exit readable more
  than one way; the item named a different appendix than the epic;
  unidentified linked items and the releaser app
- 🔵 **Testability**: criterion 1 not run for `release:finalise`;
  shallow-clone precondition too loose; mixed rejection undefined; "any
  other reason" shown by one example; the `non-fast-forward` precondition
  unstated; retry criterion omits criterion 2's checks; the 30-day
  fallback could skip the 8-run floor
- 🔵 **Dependency**: the CI timing tool's failure signatures; the
  post-stable prerelease after `release:finalise`; PP-1029's role; the
  external ruleset coupling; the unenforced landing order
- 🔵 **Completeness**: the merge-judgement basis in Context not tied to
  the criteria
- 🔵 **Scope**: observation could restart indefinitely; the post-stable
  prerelease cut not placed in or out of scope

### Assessment

The item is acceptable: one major remains and the rest are minor. All
pass-3 findings were nonetheless addressed. The epic's exemption was
restated against the built tool and both appendices. "Finalise" and "the
built commit" now cover both tasks. Mixed rejections fail at once on any
push. The local branch ends at the pushed merge commit for the post-stable
prerelease. Criteria 1 to 6 run for both tasks, with a depth-1 clone, a
many-commit advance and both rejection wordings. A Coupled entry covers
the CI timing tool's signatures and an External entry the ruleset. Pass 4
(clarity and testability) re-checked these edits.

## Re-Review (Pass 4) — 2026-12-24

Lenses re-run: clarity and testability, the two most affected by the
pass-3 edits.

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Clarity**: CI timing tool's state contradictory — Resolved
- 🔵 All pass-3 clarity and testability minors — Resolved

### New Issues Introduced

- 🟡 **Clarity**: Unclear how the tag ref counts in an atomic push (git
  reports it rejected as `atomic push failed`, which read literally made
  every moved-`main` rejection an "other" one)
- 🔵 **Clarity**: when criterion 8 is met; pronouns in Context; "without
  waiting for" the tool; "built commit" wording in the Summary; [1] not
  named
- 🔵 **Testability**: retry-path conflict and other-rejection branches
  untested; the in-flight race timing not pinned; "several commits" not
  concrete; no fixed merge-path log wording; how release creation is
  observed unstated

### Assessment

Acceptable as COMMENT. All pass-4 findings were addressed in the item. The
moved-`main` definition treats `atomic push failed` as a consequence of
the branch's rejection, and the in-flight "remote ref not at the expected
commit" rejection as moved-`main` too. The merge-path line is fixed as
`main moved; merging into <sha>`. Criterion 8 states the moment it is met.
Criteria cover retry-path conflicts and rejections, a 20-commit advance,
an in-flight move and a recording release stand-in. The item is ready for
planning.
