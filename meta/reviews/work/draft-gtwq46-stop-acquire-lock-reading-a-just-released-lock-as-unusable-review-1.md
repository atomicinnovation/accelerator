---
type: "work-item-review"
id: "draft-gtwq46-stop-acquire-lock-reading-a-just-released-lock-as-unusable-review-1"
title: "Work Item Review: Stop acquire_lock reading a just-released lock as unusable"
date: "2026-12-27T13:55:04+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1024"
target: "work-item:draft-gtwq46"
work_item_id: "draft-gtwq46"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 12
tags: []
last_updated: "2026-12-27T18:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Stop acquire_lock reading a just-released lock as unusable

**Verdict:** REVISE

A tightly scoped, well-evidenced bug: the CI occurrence, the suspected
interleaving and the relation to PP-720 are precise, and every section is
filled. Three major findings push it to REVISE: the research outcome has
two homes ("this item" and an unnamed "research document"), there is no
done-path if the race cannot be reproduced, and the symlink half of
Requirement 3 has no criterion. The minor findings cluster around the
mirrored race (a directory appearing between the checks), loosely defined
harness parameters, and unnamed regression tests.

### Cross-Cutting Themes

- **Where the research outcome lives** (flagged by: clarity, completeness,
  scope, testability) — Requirement 1 says "on this item", the first
  criterion says "the research document", and the Scope line names
  neither.
- **The mirrored race** (flagged by: clarity, testability) — Requirement 2
  covers only a directory disappearing; Technical Notes reject a fix that
  races on a directory appearing, but no requirement or criterion does.
- **Follow-through on PP-1024's flake list** (flagged by: scope,
  dependency, clarity) — the Open Question may grow into a separate
  investigation and its consequence for PP-1024 is not captured.

### Findings

#### Critical

(none)

#### Major

- 🟡 **Testability**: No verification path if the race cannot be reproduced at all
  **Location**: Acceptance Criteria
  Both regression paths depend on reproducing the bug; nothing says what
  counts as done if neither reproduces.
- 🟡 **Testability**: Symlink fail-fast case from Requirement 3 has no acceptance criterion
  **Location**: Acceptance Criteria
  Only a regular file at the lock path is checked; a fix weakening `-L`
  would pass.
- 🟡 **Clarity**: "The research document" has no clear referent and conflicts with "record the outcome on this item"
  **Location**: Acceptance Criteria
  Merged with the matching completeness, scope and testability findings.

#### Minor

- 🔵 **Scope**: Root-cause research bundled with the fix behind a revise-if-wrong gate
  **Location**: Requirements
- 🔵 **Dependency**: PP-1074 is referenced but missing from Related and relates_to
  **Location**: Dependencies
- 🔵 **Dependency**: Follow-up action on PP-1024's flake list not captured
  **Location**: Open Questions
- 🔵 **Dependency**: Reproduction depends on a macOS/bash 3.2 environment or CI runners not named
  **Location**: Acceptance Criteria
- 🔵 **Testability / Clarity**: Mirrored race (directory appearing between checks) is not verified; Requirement 2 is narrower than Technical Notes
  **Location**: Requirements, Acceptance Criteria
- 🔵 **Testability / Clarity**: Stress-harness attempt unit, platform, load and "ten times as many" baseline undefined
  **Location**: Acceptance Criteria
- 🔵 **Testability**: "Fails fast" has no observable bound
  **Location**: Acceptance Criteria
- 🔵 **Testability / Clarity**: Requirement 4 coverage relies on unnamed "other lock tests"
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Unclear whether the flake list belongs to PP-1024 or to the PP-1014 research
  **Location**: Context
- 🔵 **Clarity**: Project-internal terms used without definition (budget reset, probe gate, slug, test seam)
  **Location**: Requirements

#### Suggestions

- 🔵 **Scope**: Attributing PP-1024's flake could grow into a separate investigation
  **Location**: Open Questions
- 🔵 **Clarity**: Open Question's "and on Linux runners?" clause can be read two ways
  **Location**: Open Questions
- 🔵 **Clarity**: Unresolved actor ("as asked") and PP-1074 relation in Drafting Notes
  **Location**: Drafting Notes

### Strengths

- ✅ Full CI occurrence table (run, job, revision, assertion line, process, stderr) and separate Expected/Actual.
- ✅ The race is described with named actors: the holder's `release_lock`, a waiter's dead-owner reclaim, and the waiter that misreads the path.
- ✅ Clear, justified separation from PP-720, with its fail-fast behaviour kept as an explicit requirement.
- ✅ Explicit in/out scope; one function in one file.
- ✅ Regression criterion demands red-then-green; bash 3.2 floor backed by named tools.
- ✅ Honest hedging: the cause is marked likely, pending research.

### Recommended Changes

1. **Name one home for the research outcome** (addresses: research document referent, scope deliverable mismatch, completeness suggestion) — a research document at `meta/research/codebase/`, with this item's Requirement 1, Scope line and first criterion all saying so.
2. **Add a done-path for an unreproducible race** (addresses: no verification path) — a deterministic seam that removes or creates the directory between the checks, or a reviewed argument plus clean macOS CI repetitions.
3. **Cover the symlink case and both race directions** (addresses: symlink criterion, mirrored race) — name `test_symlink_lock_path_fails_fast` and widen Requirement 2.
4. **Pin harness parameters and the fail-fast bound** (addresses: harness definition, fails-fast bound, environment dependency).
5. **Name the regression tests per behaviour** (addresses: unnamed other lock tests).
6. **Tidy dependencies and terms** (addresses: PP-1074, PP-1024 follow-up, flake-list owner, undefined terms, Open Question wording, Drafting Notes actor, research branch).

## Per-Lens Results

### Clarity

**Summary**: Clear overall with named actors and observable outcomes; unclear research destination, ambiguous harness baseline, Requirement 2 narrower than Technical Notes, and several undefined internal terms.

**Findings**: major — research document referent (Acceptance Criteria); minor — harness baseline, Requirement 2 vs Technical Notes, flake-list owner, undefined terms, "PP-720's other lock tests"; suggestion — Open Question wording, Drafting Notes actor.

### Completeness

**Summary**: Complete: every section present and substantive, all four bug reproduction elements present.

**Findings**: suggestion (low) — location of the research deliverable not stated.

### Dependency

**Summary**: Couplings mostly well mapped; PP-1074 missing from relates_to, PP-1024 follow-up not captured, reproduction environment unnamed.

**Findings**: minor — PP-1074 missing (high confidence); PP-1024 follow-up; macOS/bash 3.2 or CI-runner dependency.

### Scope

**Summary**: Tightly scoped single-function bug with explicit boundaries; minor points on bundled research and deliverable consistency.

**Findings**: minor — research bundled behind revise gate; research deliverable not in Scope; suggestion — Open Question could grow.

### Testability

**Summary**: Highly testable with a red-green criterion and numeric fallback; gaps for an unreproducible race, the symlink case, the mirrored race, harness parameters and the fail-fast bound.

**Findings**: major — no path if unreproducible; symlink case uncovered; minor — mirrored race, harness parameters, fail-fast bound, Requirement 4 coverage; suggestion — research destination.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-27T14:30:00+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: No verification path if the race cannot be reproduced — Resolved (stress-harness and written-argument fallbacks)
- 🟡 **Testability**: Symlink fail-fast case has no criterion — Resolved (symlink to a directory and dangling symlink named)
- 🟡 **Clarity**: "The research document" has no referent — Resolved (one path, used in Requirement 1, Scope and the criterion)
- 🔵 **Scope**: Research bundled behind a revise gate — Partially resolved (revise-in-place stated; boundary for a cause elsewhere still open)
- 🔵 **Dependency**: PP-1074 missing — Resolved
- 🔵 **Dependency**: PP-1024 follow-up not captured — Partially resolved (owner of the PP-1024 update ambiguous)
- 🔵 **Dependency**: Reproduction environment unnamed — Resolved
- 🔵 **Testability / Clarity**: Mirrored race — Resolved (Requirement 2 covers both directions)
- 🔵 **Testability / Clarity**: Harness parameters — Partially resolved ("load" unmeasured)
- 🔵 **Testability**: "Fails fast" unbounded — Resolved (5 s with a 300-poll limit)
- 🔵 **Testability / Clarity**: Unnamed regression tests — Resolved
- 🔵 **Clarity**: Flake-list owner, undefined terms, Open Question wording, Drafting Notes actor — Resolved

### New Issues Introduced
- 🟡 **Testability**: The suggested seams cannot place the change inside the current `[[ ]]` check — `-e`/`-d` are keyword tests, so no PATH-shadowed command or function runs between them.
- 🟡 **Testability**: Seam placement against the fixed check is underspecified — the test must flip the path before every observation of the new check.
- 🔵 **Testability**: No record required of why a deterministic test was infeasible before falling back.
- 🔵 **Testability**: FIFO, socket and device cases dropped from fail-fast coverage.
- 🔵 **Clarity**: "Non-directory" used inconsistently; wait budget mixes limit and counter; "direction" overloaded; "current code" ambiguous after the fix; "classification check" undefined; "slug" glossed late; PP-1047 not mentioned.
- 🔵 **Scope**: Revise-in-place unbounded if the cause lies outside `acquire_lock`; Linux question attached to research.
- 🔵 **Dependency**: PP-1024 ordering not recorded; PP-1047 and PP-716 not related.
- 🔵 **Completeness / Testability**: Observed failure rate not recorded; reproduction steps lack a heading.

### Assessment
Two new major testability findings keep the verdict at REVISE. Changes
made after this pass: a behaviour-preserving seam refactor is allowed
before the red test, which must flip the path before every observation
in both directions; the stress fallback requires a record of the seams
tried; FIFO added; Terms block (non-directory, wait limit and counter,
pre-fix code at `f55e5565`, classification-check alias); slug glossed in
Context with the observed rate (1 in 14 repetitions); PP-716 and PP-1047
related; refuted causes outside `acquire_lock`/`release_lock` close the
item; Linux and flake attribution left to PP-1024; Reproduction given
its own heading.

## Re-Review (Pass 3) — 2026-12-27T14:55:00+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: Seams cannot place the change inside `[[ ]]` — Resolved (behaviour-preserving seam refactor allowed first)
- 🟡 **Testability**: Seam placement against the fix underspecified — Partially resolved (every observation required, but outcomes and case matrix not stated)
- 🔵 **Testability**: No record of infeasibility before fallback — Resolved
- 🔵 **Testability**: FIFO/socket/device dropped — Partially resolved (FIFO added; socket and device still untested)
- 🔵 **Clarity**: Terms drift (non-directory, wait limit/counter, direction, current code, classification check, slug, PP-1047) — Resolved
- 🔵 **Scope**: Revise-in-place boundary; Linux question — Resolved
- 🔵 **Dependency**: PP-1024 ordering, PP-1047, PP-716 — Resolved
- 🔵 **Completeness**: Observed rate; reproduction heading — Resolved

### New Issues Introduced
- 🟡 **Clarity**: Unclear whether the stress-harness criterion replaces the seam-test criterion.
- 🟡 **Testability**: Seam test does not say what "passes" means for the fix, per direction.
- 🟡 **Testability**: Case matrix and red expectation not enumerated (only removal before `-d` is red on pre-fix code).
- 🔵 **Testability**: Creation direction never shown able to go red; socket and device uncovered; live-owner reset guarded only indirectly; fallback leaves no lasting test; no criterion for the refuted outcome.
- 🔵 **Clarity**: Two commit hashes unreconciled; inconclusive-research outcome; "uplift-gap" undefined; Summary says "twice"; nested "Requirements" heading.
- 🔵 **Completeness / Dependency**: References omit PP-716 and PP-1047; no runnable reproduction command; concurrent edits to the same files not stated.
- 🔵 **Scope**: Research and fix share one item; fallback size open-ended; FIFO cases justified only by the fix.

### Assessment
Three majors, all on the seam-test criterion, keep REVISE. Changes made
after this pass: the seam test now enumerates cases (every observation
of the version under test, times removal and creation), states the
pre-fix red case (removal before `-d`) and the pass condition (exit 0,
no "cannot create", no "timed out"); the stress harness is stated as a
replacement for the seam test and must be committed as an opt-in test;
a refuted-outcome criterion; socket added and device nodes put out of
scope; `c8e44597` reconciled with `35e6e833`/`f55e5565`; code-level
confirmation counts without a local reproduction; uplift-gap glossed;
Summary names the racing pair; inner heading renamed "Required
behaviour"; References, reproduction command and concurrent-edit note
added; the live-owner reset's indirect guard accepted explicitly.

## Re-Review (Pass 4) — 2026-12-27T15:15:00+00:00

Lenses re-run: testability, clarity (the lenses whose findings drove
REVISE; pass 3's completeness, scope and dependency findings were minor
or suggestions and were addressed).

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: Stress harness vs seam test relationship — Resolved
- 🟡 **Testability**: "Passes" undefined for the fix — Resolved
- 🟡 **Testability**: Case matrix and red expectation — Partially resolved (matrix by observation includes a case short-circuiting skips)
- 🔵 Remaining pass-3 minors — Resolved

### New Issues Introduced
- 🟡 **Testability / Clarity**: Seam cases at observations that short-circuit evaluation skips pass vacuously (creation before `-d`).
- 🔵 **Testability**: Creation setup and "after three polls" trigger unspecified; red case has no green twin when the fix drops `-d`; stress run uncapped.
- 🔵 **Clarity**: `-S` marked optional though sockets must fail fast; "test" overloaded; rate restated without qualifiers; outcome names; "identical at" ambiguous.

### Assessment
Changes made after this pass: the seam test is now two scenarios
(removal, creation) defined between the check's first and last path
observations rather than per observation, each asserting its seam
fired and counting polls through the seam; the creation setup is
staged explicitly; a swapped-order variant run is recorded for the
creation scenario; the stress run is capped at 100,000 pre-fix attempts
with a stated outcome; `-S` required; outcomes named (confirmed,
revised, refuted elsewhere); rate qualifiers restored; "unchanged
between" wording.

## Re-Review (Pass 5) — 2026-12-27T15:40:00+00:00

Lenses re-run: testability, clarity.

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability / Clarity**: Short-circuited cases pass vacuously — Partially resolved (scenarios replace the per-observation matrix, but triggers named by observation result)
- 🔵 Pass-4 minors (creation setup, poll counting, stress cap, `-S`, outcomes, rate, wording) — Resolved

### New Issues Introduced
- 🟡 **Testability**: Removal trigger ("first observation that sees it exist") never fires against a fix with only positive path observations.
- 🟡 **Clarity**: "First path observation" and "the seam's third poll" have unclear referents.
- 🟡 **Clarity**: The stress-harness fallback relies on a code-reading-only confirmation Requirement 1 does not allow.
- 🔵 **Testability / Clarity**: Red run never recorded; double fallback can verify nothing; confirmation cannot come out against the hypothesis; socket path length on macOS; "refactored pre-fix code" undefined; fix-run target when pre-fix never fails; "test" overloaded; live-owner reset guard weak for a retry fix.

### Assessment
Changes made after this pass: the seam test now runs each scenario at
every *gap* between consecutive path observations, whatever they
report, with markers distinguishing reached from not-reached gaps and
a stated red gap (between `-e` and `-d`); *poll* is defined as one wait
loop iteration counted through the seam; Requirement 1 gives a
confirmation rule per evidence path and labels causation as inferred;
an unreproduced stress fallback leaves Requirement 2 unverified and
returns the item for review; the seam test and refactor land before
the fix with the red run recorded; "refactored pre-fix code" defined;
socket binding note added.

## Re-Review (Pass 6) — 2026-12-27T16:05:00+00:00

Lenses re-run: testability, clarity.

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: Removal trigger tied to observation result — Resolved (gaps are positional)
- 🟡 **Clarity**: "First path observation" and "third poll" referents — Partially resolved (poll defined; hook points and count start still loose)
- 🟡 **Clarity**: Fallback confirmation conflict — Resolved
- 🔵 Pass-5 minors — Resolved

### New Issues Introduced
- 🟡 **Testability**: The live-owner reset's only guard cannot detect a broken reset (60 polls against a 300 limit).
- 🟡 **Clarity**: The gap set depends on the code version; whether gaps are fixed or discovered is unstated.
- 🔵 **Testability / Clarity**: Local reproduction attempts unrecorded; seam not checked inert when unset; symlink to a regular file missing; hook points and poll start; "total attempts" ambiguous; confirmation and seam-test gating circular; no-cause outcome; "seam" and "positive tests" undefined.

### Assessment
Changes made after this pass: a new direct live-owner reset test (2 s
hold, limit 5); the seam is defined as a hook before each path
observation, gaps are learnt at run time from a plain run's markers of
the version under test, the poll count starts at creation, and the test
(not the seam) removes the pre-planted directory; the refactor commit
must keep every other entrypoint test green and write no marker with
the seam unset; the stress pre-fix run is a fixed count; the seam test
is built before the outcome is classified; a no-cause outcome returns
the item for review; local attempts are recorded; symlink to a regular
file added; seam and positive path observations defined.

## Re-Review (Pass 7) — 2026-12-27T16:30:00+00:00

Lenses re-run: testability, clarity.

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: Live-owner reset guard — Resolved (direct test, 2 s hold, limit 5)
- 🟡 **Clarity**: Gap set per version — Partially resolved (discovered at run time, but the plain run's lock state unspecified)
- 🔵 Pass-6 minors — Resolved

### New Issues Introduced
- 🟡 **Clarity**: The seam-test criterion contradicts the outcome-gating criterion.
- 🟡 **Testability**: The plain run's lock state is unspecified, so declared gaps could be missed.
- 🔵 **Testability / Clarity**: No criterion pins `/bin/bash` 3.2; "they" misresolves in the path-observations term; outcome taxonomy has four cases and omits `claim_lock`; red-test representation at the seam commit; creation timing referents; retry-fix indexing; post-merge monitoring owner; "dead-owner arm".

### Assessment
Changes made after this pass: gating rewritten (seam build, plain run
and pre-fix red apply under *confirmed* and *revised*); gaps are
declared per version and a plain run with a live-owned lock released on
the second poll must reach each; four named outcomes with `claim_lock`
in the lock code; the red removal case lands as a strict expected
failure that the fix's commit unmarks; a `/bin/bash` 3.2 run criterion;
creation timing, variant base and re-check indexing pinned; post-merge
watch handed to PP-1024; terms tidied. On the coordinator's note,
`draft-adaz61` references now point at its promoted key PP-1080 (PR
#352, unmerged at this time).

## Re-Review (Pass 8) — 2026-12-27T16:40:00+00:00

Lenses re-run: testability, clarity.

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: Seam-test criterion contradicts outcome gating — Partially resolved (the *revised* outcome still lists the seam red case, and *no cause found* is missing)
- 🟡 **Testability**: Plain run's lock state — Resolved
- 🔵 Pass-7 minors — Resolved

### New Issues Introduced
- 🟡 **Clarity**: Poll counting ("hook runs before observation 1") contradicts re-check observations being indexed afresh.
- 🟡 **Clarity**: Criteria per outcome inconsistent with Requirement 1.
- 🟡 **Testability**: The direct live-owner test cannot detect a missing reset, because the wait counter is zero before the owner appears.
- 🟡 **Testability**: The plain run checks declared gaps ⊆ reached gaps, not the converse, so an undeclared observation in the fix goes untested.
- 🔵 **Testability / Clarity**: A strict expected failure accepts any failure; "seam unset writes no marker" has no place to look; gap action repetition; hook point of timed actions; stress attempt count total or per worker; several names for one check; `f55e5565` unexplained.

### Assessment
Changes made after this pass: polls are counted by a dedicated hook run
at the loop top (index 0), with observation indices counted on across a
re-check; every timed action is tied to a named hook run; the plain run
asserts the highest observation index equals the declared count; each
gap action fires once; the pre-fix removal case asserts the message
positively instead of an expected-failure mark; the marker file lives
under the test's temporary directory, so its absence with the seam unset
can be checked; the outcome criterion lists all four outcomes, and the
seam test moves from the research step to the fix (research confirms
from code reading plus a local harness reproduction); the live-owner
test starts with 4 empty-pid polls under a limit of 5; the stress
harness counts total attempts across eight workers; one name for the
check; `f55e5565` named as the pre-fix code.

## Re-Review (Pass 9) — 2026-12-27T17:00:00+00:00

Lenses re-run: testability, clarity.

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: Poll counting vs re-check indexing — Resolved
- 🟡 **Clarity**: Criteria per outcome — Resolved
- 🟡 **Testability**: Live-owner test cannot detect a missing reset — Still present (live-owner polls never advance the counter, so 4 empty polls before the owner stay under the limit)
- 🟡 **Testability**: Plain run declared ⊆ reached — Resolved
- 🔵 Pass-8 minors — Resolved

### New Issues Introduced
- 🟡 **Clarity / Testability**: Where hook index 0 falls relative to `mkdir` is unstated; the Creation scenario and the plain run depend on it.
- 🟡 **Testability**: The live-owner test's "4 polls" is not controlled through the seam, and could drift under load.
- 🔵 **Clarity / Testability**: "Ten times that total" referent; "the live-owner test" names two tests; "hook index" vs "observation index"; "re-check" undefined; "one reopens"; no outcome for "shown by reading, not reproduced"; the research criterion cannot "name the cause" under *no cause found*; no load tolerance for the stress runs.

### Assessment
Changes made after this pass: index 0 runs after `mkdir` fails and
before the check; *re-check* defined; one name (hook index); the
live-owner test drives every transition at seam-counted polls, with
empty-pid polls both before and after the owner so that only the reset
keeps the counter under the limit; the fix's stress count is ten times
the pre-fix run's attempts, with load averages within 20%; the
macOS-run criterion names the direct live-owner reset test; local
reproduction is required, and "shown by reading but not reproduced"
falls under *no cause found*; the research criterion allows "none was
found"; post-merge wording made explicit.

## Re-Review (Pass 10) — 2026-12-27T17:20:00+00:00

Lenses re-run: testability, clarity.

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity / Testability**: Index 0 relative to `mkdir` — Resolved
- 🟡 **Testability**: Live-owner test cannot detect a missing reset; polls not seam-controlled — Resolved (counter arithmetic 4 with the reset, 8 without)
- 🔵 Pass-9 minors — Resolved

### New Issues Introduced
- 🟡 **Clarity**: Who performs gap actions, and how they synchronise with the hook, is unstated.
- 🟡 **Clarity / Testability**: Whether a forced (seam) interleaving counts as the local reproduction for *confirmed* is unstated.
- 🟡 **Testability**: The plain run cannot reach a transient-retry fix's re-check observations.
- 🟡 **Testability**: In the stress-harness fallback, the seam-dependent criteria (live-owner test, macOS run) are undefined.
- 🔵 **Clarity / Testability**: "2 s later" vs "not by sleeps"; "no non-directory ever" unobservable; stress stopping rule and low-load tolerance; "seam" names two mechanisms; Scope omits the loop hook.

### Assessment
Changes made after this pass, simplifying rather than adding: the seam
is an executable named by `ACCELERATOR_LOCK_SEAM` that `acquire_lock`
runs synchronously with the hook index, and the test's executable
performs each action; *confirmed* requires an unforced reproduction
within 100,000 attempts, with every harness operation on the lock path
recorded, and no failure in that bound is *no cause found*; the
transient-retry approach is ruled out in Technical Notes (its second
check keeps the window), so the re-check rules are removed; the
stress-harness fallback is removed, as a per-observation seam is
feasible after a refactor; the live-owner timings are in polls only;
`ACCELERATOR_LOCK_MAX_WAIT` is called a test override; Scope includes
the loop hook.

## Re-Review (Pass 11) — 2026-12-27T17:40:00+00:00

Lenses re-run: testability, clarity.

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: Who performs gap actions — Resolved
- 🟡 **Clarity / Testability**: Forced vs unforced reproduction — Resolved
- 🟡 **Testability**: Re-check observations — Resolved (approach ruled out)
- 🟡 **Testability**: Stress-fallback criteria — Resolved (fallback removed)
- 🔵 Pass-10 minors — Resolved

### New Issues Introduced
- 🟡 **Testability**: Nothing verifies that every path observation is preceded by a hook; an unhooked observation would let the window survive while every scenario passes.
- 🟡 **Clarity**: "Attempt", the unit behind the 100,000-attempt bound, is undefined.
- 🔵 **Testability / Clarity**: The seam-unset check is near tautological and an empty value is unspecified; Reproduction names the CI runner; *revised* and *no cause found* can overlap; "seam" used before it is defined; `-b`/`-c` left to taste.

### Assessment
Changes made after this pass: a static test from the fix's commit on
asserts that the check is only single positive observations, each
hooked, with no `-e`, `-d` or compound test; *attempt* defined per
harness kind and summed; an empty seam value behaves as unset;
Reproduction says CI is where it was seen and local reproduction uses
the harness; *revised* and *refuted elsewhere* take precedence over *no
cause found*; *Seam* added to Terms; `-b`/`-c` excluded.

## Re-Review (Pass 12) — 2026-12-27T18:00:00+00:00

Lenses re-run: testability, clarity.

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Testability**: Unhooked observations — Resolved (static test of the check)
- 🟡 **Clarity**: "Attempt" undefined — Resolved
- 🔵 Pass-11 minors — Resolved

### New Issues Introduced
- 🔵 **Testability**: The seam-unset "no marker" check is tautological; the empty-string seam has no observable.
- 🔵 **Testability**: The static test does not say how it finds the check.
- 🔵 **Testability**: The research criterion omits the outcome label and the inferred-not-observed statement.
- 🔵 **Clarity**: The seam criterion bundles assertions for two commits; whether the refactor is optional; "gap" as event vs position; forward references; the creation direction is unexplained in the requirement.
- 🔵 **Testability** (suggestion): reading plus an unlucky harness lands in *no cause found* although a seam would show the interleaving; kept deliberately so that confirmation rests on an unforced reproduction.

### Assessment
No critical or major findings remain: the work item is ready for
planning. Minor changes made after this pass: the unset and empty seam
cases assert a contended bootstrap exits 0 with empty stderr (replacing
the marker check); the check becomes its own named function, which the
static test reads, with no `-e`/`-d` test of the lock path elsewhere in
`acquire_lock`; the research criterion requires the named outcome and
the inferred-not-observed statement; the refactor is required and lands
with the seam test; a gap is a position whose hook index is *k*+1;
Requirement 2 explains the creation direction. The bundled seam
criterion and forward references are left as they are.
