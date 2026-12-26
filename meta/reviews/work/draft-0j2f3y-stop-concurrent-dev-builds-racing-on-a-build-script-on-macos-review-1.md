---
type: "work-item-review"
id: "draft-0j2f3y-stop-concurrent-dev-builds-racing-on-a-build-script-on-macos-review-1"
title: "Work Item Review: Stop concurrent dev builds racing on a build script on macOS"
date: "2026-12-26T13:06:20+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1024"
target: "work-item:draft-0j2f3y"
work_item_id: "draft-0j2f3y"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 8
tags: []
last_updated: "2026-12-26T15:50:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Stop concurrent dev builds racing on a build script on macOS

**Verdict:** REVISE

The item documents the observed failure precisely: an exact error excerpt, a timeline accurate to the second, and a clean distinction from PP-1047. It also separates proof from evidence. Two problems run through it. It frames the bug as a race while keeping non-race causes in scope, so the goal, the title and the proof criteria disagree about what "done" means. And it leaves out couplings: the tooling gate, macOS harness capacity, evidence that can expire, and sibling items that change the same concurrency. The review found eight major findings and no critical ones.

### Cross-Cutting Themes

- **Race framing versus non-race hypotheses** (flagged by: clarity, scope, testability): The title, the Summary, the Requirements and the first Assumption all assume a concurrency race. Hypothesis 2 (a corrupt cache entry) and hypothesis 4 (a macOS exec of a freshly linked file) need no second process, yet they are said to be in scope, and no proof criterion fits them.
- **The requirement is wider than the criteria** (flagged by: scope, testability, clarity): The goal covers "a build script or dev binary under `cli/target/`" in CI and locally. The criteria check only the visualiser build script.
- **Evidence strength of the CI repetitions** (flagged by: testability, dependency): The item asks for 20 repetitions but does not say which ones qualify or how much macOS capacity they cost. At the observed rate they are also weak evidence.

### Findings

#### Major

- 🟡 **Clarity / Scope / Testability**: Race framing contradicts hypotheses that need no concurrent process
  **Location**: Requirements / Assumptions / Acceptance Criteria
  If hypothesis 2 or 4 is confirmed, the goal as written is already met, no proof criterion applies, and the item cannot close.
- 🟡 **Testability / Scope**: Universal "no build can execute an incomplete file" requirement exceeds what the criteria verify
  **Location**: Requirements
  The goal covers every build script and dev binary. The criteria check only the observed path.
- 🟡 **Clarity**: Forced reproduction and deterministic test overlap ambiguously
  **Location**: Requirements / Acceptance Criteria
  The Requirements definition lets one artefact serve as both, yet the fallback clause treats them as different things.
- 🟡 **Dependency**: No decision on whether the parent's tooling-gate blockers apply
  **Location**: Dependencies
  PP-1024 is blocked by the PP-1014 gate, and some fix shapes would change CI timing.
- 🟡 **Dependency**: Closing criterion needs macOS harness capacity and Actions budget, but neither is recorded
  **Location**: Acceptance Criteria
  The 20 macOS repetitions compete with the experiments this item unblocks.
- 🟡 **Dependency**: Root-cause evidence (the run log and the cache entry) can expire, and nothing preserves it
  **Location**: Technical Notes

#### Minor

- 🔵 **Completeness / Testability**: The stress reproduction has no minimum iteration count, no defined "dirty" step and no expected-behaviour statement
  **Location**: Requirements / Acceptance Criteria
- 🔵 **Testability**: The CI repetitions lack a qualifying-run count and a cache-hit precondition
  **Location**: Acceptance Criteria
- 🔵 **Testability / Clarity**: The deterministic test's OS coverage and its "not by timing" property cannot be checked
  **Location**: Acceptance Criteria
- 🔵 **Testability**: The root-cause criterion forces a binary verdict on hypotheses that may be undecidable
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: Sibling items that change dev-build concurrency (PP-1041, PP-1016, PP-1021) are not mentioned
  **Location**: Dependencies
- 🔵 **Dependency**: A toolchain-defect root cause would need an upstream fix or a pin bump, and this is not recorded
  **Location**: Assumptions
- 🔵 **Clarity**: "Dev binary" widens the target in a way that overlaps the stated out-of-scope
  **Location**: Requirements
- 🔵 **Clarity**: "Rules out" is used in two different senses
  **Location**: Summary / Context
- 🔵 **Clarity**: Experiment-harness jargon (E1, candidate, repetition, release-guard, Rust cache) is used before it is defined
  **Location**: Context

#### Suggestions

- 🔵 **Completeness**: PP-1015 is cited as related in the body but missing from `relates_to`
- 🔵 **Scope**: Parenting under PP-1024 is out of line with that item's flake list (the item is a child but not one of the listed flakes)
- 🔵 **Dependency**: Downstream blocking of PP-1043 and PP-1022 exists only in prose
- 🔵 **Clarity**: The base-rate derivation mixes denominators
- 🔵 **Clarity**: "The brief" has no identified referent

### Strengths

- ✅ The observed failure has an exact error excerpt, a run ID and a timeline accurate to the second that names every concurrent task.
- ✅ The item separates the failure from PP-1047 by mechanism, which avoids a false reopen or blocked-by link.
- ✅ The forced reproduction has thresholds on both sides (fails on every one of at least 10 runs on `main`, passes on every one of at least 10 after the fix).
- ✅ Proof (the forced reproduction and the deterministic test) is kept apart from evidence (the stress counts and the CI smoke check).
- ✅ The numbered hypotheses turn an open investigation into a checkable deliverable.
- ✅ The out-of-scope list is explicit.

### Recommended Changes

1. **Settle the goal as "no invalid build script reaches execution in the concurrent dev builds", whatever the cause** (addresses: race framing, universal requirement, "dev binary"): Retitle so the title no longer asserts a race. Narrow the goal to build scripts cargo executes from `cli/target/` during the concurrent dev builds, and to any dev binary only if the root cause shows the same mechanism reaches it.
2. **Give each root-cause outcome its own proof criterion, and state that an undetermined cause cannot close the item** (addresses: non-race proof path, undecidable hypotheses): Allow "not pursued" or "inconclusive" for hypotheses that are not the root cause.
3. **Define the forced reproduction and the deterministic test as distinct artefacts** (addresses: overlap, OS coverage): Say where the test runs and make "fixed order" observable (no sleeps).
4. **Tighten the stress and CI criteria** (addresses: stress, CI qualifying runs): Name the dirtying step, set a minimum iteration count, and require 20 qualifying repetitions with preconditions.
5. **Record the couplings** (addresses: gate, capacity, evidence expiry, siblings, toolchain): The tooling gate, macOS harness capacity and the Actions budget, archiving the log, PP-1041, PP-1016 and PP-1021, and upstream toolchain dependencies. Add PP-1015 to `relates_to`.
6. **Clarify terms** (addresses: jargon, "rules out", base rate, brief).

## Per-Lens Results

### Clarity

**Summary**: The item is mostly precise. Its main problems are internal tensions: the race framing sits against hypotheses that need no concurrency, and the forced reproduction and the deterministic test overlap. Some harness vocabulary is used before it is defined.

**Findings**: major (high): race framing contradicts hypotheses 2 and 4. Major (medium): the forced reproduction and the deterministic test overlap. Minor: "dev binary" widens the target. Minor: "rules out" has two senses. Minor: jargon before definition. Suggestion: the base-rate denominators. Suggestion: "any OS where the mechanism can occur". Suggestion: "the brief" has no referent.

### Completeness

**Summary**: Structurally very complete, with every section substantive. The small gaps are the deferred reproduction with no expected-behaviour line, and PP-1015 missing from `relates_to`.

**Findings**: minor (medium): the reproduction is deferred and has no expected-behaviour statement. Suggestion: PP-1015 is missing from `relates_to`.

### Dependency

**Summary**: The relationship to PP-1047 and the downstream effect on PP-1043 and PP-1022 are well mapped. Missing: the tooling-gate decision, macOS capacity and Actions budget, evidence expiry, sibling concurrency items and a conditional toolchain dependency.

**Findings**: major: the tooling-gate decision. Major (high): macOS capacity and Actions budget. Major: evidence expiry. Minor: sibling items. Minor: toolchain dependency. Suggestion: blocking recorded only in prose.

### Scope

**Summary**: One coherent purpose with an explicit out-of-scope list. The risk is that root-causing and fixing are bundled while non-race outcomes are allowed, and that the goal is wider than the failure.

**Findings**: major (medium): non-race root causes are in scope, but the title and the criteria assume a race. Minor: the goal is wider than the observed failure. Suggestion: parenting under PP-1024 does not match its flake list.

### Testability

**Summary**: Unusually well set up for verification. The gaps are fallbacks for non-race or undetermined causes, the universal requirement, and missing preconditions and counts in the CI and stress criteria.

**Findings**: major (high): no proof path for a non-race or undetermined cause. Major: the universal requirement exceeds the criteria. Minor: test OS coverage and "fixed order". Minor: CI qualifying runs and the cache-hit precondition. Minor: stress minimum and the dirty step. Minor (low): binary hypothesis verdicts.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-26T13:35:00+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity / Scope / Testability**: Race framing contradicts hypotheses that need no concurrent process — Resolved (the title and goal no longer assert a race, and there are per-outcome proof criteria)
- 🟡 **Testability / Scope**: Universal requirement exceeds criteria — Partially resolved (narrowed, but "any other build script" still has no check)
- 🟡 **Clarity**: Forced reproduction and deterministic test overlap — Resolved (now distinct artefacts)
- 🟡 **Dependency**: Tooling-gate decision — Resolved (conditional blocker plus an open question; the gate items are not yet named)
- 🟡 **Dependency**: macOS capacity and Actions budget — Resolved
- 🟡 **Dependency**: Evidence expiry — Resolved (an archive criterion)
- 🔵 Stress minimum and dirty step, CI qualifying runs, test OS coverage, hypothesis verdicts, siblings, toolchain dependency, jargon, "rules out", base rate, brief, PP-1015 link — Resolved

### New Issues Introduced
- 🟡 **Testability**: No fallback when the confirmed root cause cannot be forced to a 100% failure
- 🟡 **Clarity**: "Passes after the fix" is ambiguous when the forced reproduction bypasses the build system
- 🟡 **Scope**: Root-cause investigation and fix are bundled, with an inconclusive exit (spike-shaped)
- 🔵 **Testability / Clarity**: "On `main`" is a moving baseline. The stress criterion has no pass condition. The toolchain branch could check configuration only.
- 🔵 **Clarity**: Three "gates" are not told apart. The dev-binary scope wording is terse. "Competing hypothesis" is undefined. "Coordinator" and "parent's owner" may or may not be the same. Hypothesis 2 is referenced before it is listed.
- 🔵 **Completeness**: Runner image and toolchain versions are missing. Technical Notes has no slots for the recorded outputs.
- 🔵 **Dependency**: The gate items are not named. The test lane may itself trigger the gate. There is no ordering decision against PP-1041, PP-1016 and PP-1021. The harness's single-arm capability is assumed.
- 🔵 **Scope**: Evidence capture is held inside a larger item. The boundary is set during delivery. The verification layers add weight.

### Assessment
The first pass's structural problems are fixed, but three new major findings remain (testability, clarity, scope), which is over the two-major threshold. Another revision is needed.

## Re-Review (Pass 3) — 2026-12-26T14:05:00+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: No fallback when the root cause cannot be forced — Resolved (an injected stand-in, with the after-fix proof falling back to the deterministic test)
- 🟡 **Clarity**: "Passes after the fix" is ambiguous — Resolved (runs through `build:server:dev`, and passes are defined)
- 🟡 **Scope**: Investigation and fix bundled — Resolved (time-boxed Stage 1 with a decision point, justified in Drafting Notes)
- 🔵 Moving `main` baseline, stress pass condition, behavioural toolchain branch, gate names, competing hypotheses, versions, Technical Notes slots, ordering — Resolved

### New Issues Introduced
- 🟡 **Testability**: Root-cause confirmation can be met by showing a hypothesis is merely sufficient (no discriminating evidence is required)
- 🟡 **Testability**: The deterministic test can fail on the baseline for the wrong reason (an import or setup failure)
- 🟡 **Dependency**: The post-fix CI check depends on harness re-runs and on other macOS flakes, and neither is captured
- 🟡 **Scope**: Urgent evidence preservation is bundled into a draft item nobody has picked up
- 🔵 **Clarity**: The "three gates" count. The title still implies concurrency. The "already present" claim is unsupported. The rate mixes populations. The injected stand-in has a different bar in Requirements and in the Acceptance Criteria. "Job" is overloaded.
- 🔵 **Completeness**: The supersession closure is not in the Acceptance Criteria. The end state after an unconfirmed Stage 1 is unclear.
- 🔵 **Testability**: The injected form may pass trivially after the fix. "Build script ran" has no observable. The supersession check has no bar. There is no fallback if the cache entry is evicted. The stress loop leaves out implicated lanes.
- 🔵 **Dependency**: A local macOS machine is needed. The ordering before PP-1041 is advisory and recorded only here.
- 🔵 **Scope**: Verification weight. Stage assignment of the verification work.

### Assessment
There are four major findings, so the item needs another revision. For the scope finding, the evidence was preserved during this pass: the log is archived under `meta/measurements/`, and the cache entry's details are in Technical Notes.

## Re-Review (Pass 4) — 2026-12-26T14:30:00+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: Root-cause confirmation could rest on sufficiency alone — Resolved (discriminating evidence is required, and a forced reproduction alone confirms nothing)
- 🟡 **Testability**: The deterministic test could fail for the wrong reason — Resolved (it must fail on its behavioural assertion, with the output recorded)
- 🟡 **Dependency**: Harness re-runs and other flakes — Resolved (repetitions are counted across experiments, and other flakes are named)
- 🟡 **Scope**: Evidence preservation bundled — Resolved (the log is archived and the cache entry recorded during drafting)
- 🔵 The gates count, the title, the "already present" claim, the rate populations, the stand-in bar, observables, the cache fallback, the local machine — Resolved

### New Issues Introduced
- 🟡 **Clarity**: Two readings of when a post-fix repetition qualifies
- 🟡 **Testability**: The CI qualifier excludes the target failure, so the criterion cannot fail
- 🟡 **Testability**: "Exit status 126" is attributed to the task rather than the build script
- 🟡 **Dependency**: The contingency for PP-1016 or PP-1021 landing first conflicts with the block graph (PP-1024 blocks PP-1021, which blocks PP-1016)
- 🟡 **Scope**: Closure depends on 20 harness repetitions gated by unrelated flakes and shared capacity
- 🔵 The candidate-arm referent after merge, the forced-reproduction referent in Stage 1, when the baseline is recorded, the "budget gate" wording, the slug; no follow-up-filing criterion; PP-1029 unexplained; the injection waiver is self-assessed; the stress loop's touch step bypasses the cache hypothesis; the "ruled out" threshold; PP-1041 ordering visibility; parent updates; Stage 2 split option; the stress loop's weight

### Assessment
There are five major findings, all in the verification and ordering rules introduced in pass 3. The work item was revised: it now defines one failure signature; counts post-fix macOS jobs from any run on a commit containing the fix, with the signature failing outright; records the item's place in the block graph instead of a supersession path; makes the stress loop optional; adds a split option at the decision point; and adds a checkable injection waiver, a "ruled out" threshold and a follow-up record.

## Re-Review (Pass 5) — 2026-12-26T14:55:00+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity / Testability**: Post-fix qualification and the target failure being excluded — Resolved (a job showing the signature anywhere fails the criterion outright; a job that fails after the builds still qualifies)
- 🟡 **Testability**: The exit status was attributed to the task — Resolved (a single failure signature naming the build script's 126)
- 🟡 **Dependency**: The supersession path conflicted with the block graph — Resolved (the item's place ahead of PP-1021 and PP-1016 is recorded, and the supersession path is removed)
- 🟡 **Scope**: Closure gated on harness repetitions — Resolved (the 20 jobs come from any run on a commit containing the fix, with harness make-up only after 14 days)
- 🔵 Candidate-arm referent, forced-reproduction referent, baseline timing, follow-up record, PP-1029, injection waiver, stress loop, "ruled out" threshold, parent updates, split option — Resolved

### New Issues Introduced
- 🟡 **Testability**: The injection fallback may be unable to pass after a correct fix that removes the cause rather than the file
- 🟡 **Clarity**: The scope boundary for Linux reads differently in the Goal and in the criteria
- 🔵 **Testability**: The deterministic test's baseline procedure when the fix adds new seams. There is no checklist for investigation-only closure. There is no Linux verdict. The stand-in's fidelity is not stated.
- 🔵 **Clarity**: The "injection" referent. Two baseline definitions. Full-match versus partial restore. How hypotheses map to outcomes. The precision of "1 in 36". Undefined `dev-frontend` and experiment-ledger terms.
- 🔵 **Completeness**: The investigation-only closure path is missing from the Acceptance Criteria.
- 🔵 **Dependency**: The decision-point gate is not listed. The comparison-run logs are not archived. Where the couplings go after a split.
- 🔵 **Scope**: The OS boundary is inconsistent. Investigation-only closure. The 14-day observation tail.

### Assessment
There are two major findings, which meets the REVISE threshold. Both were addressed in this pass. The injection is now gated on the triggering operation, and the exemption covers fixes that remove that operation. Linux is in scope only when the same fix and test cover it, and the root-cause criterion requires a verdict for each OS. Most minor findings were also addressed. The second criterion was split, an investigation-only closure checklist was added along with a decision-point dependency and the hypothesis-to-outcome mapping, the baseline definitions were aligned, the full-match restore was specified, and the comparison-run logs were archived.

## Re-Review (Pass 6) — 2026-12-26T15:20:00+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: The injection fallback could not pass after a correct fix — Resolved (the injection is gated on the triggering operation, and the exemption covers removed operations)
- 🟡 **Clarity**: The Linux scope boundary — Resolved (Linux is in scope only when the same fix and test cover it, and a verdict for each OS is required)
- 🔵 Investigation-only checklist, split forced-reproduction criterion, baseline definitions, full-match restore, hypothesis mapping, decision-point dependency, comparison logs archived, stand-in fidelity, baseline test procedure — Resolved

### New Issues Introduced
- 🟡 **Testability**: An adjusted Stage 2 forced reproduction need not be re-proven on the baseline
- 🟡 **Testability**: The deterministic test has no fallback for a race that cannot be ordered from user space
- 🔵 **Testability**: The post-fix qualifier may not fit some fix shapes. The competing-hypothesis set is unbounded. There is no per-run reset step.
- 🔵 **Clarity**: The expected behaviour is framed around timing. The root-cause criterion is dense. The roles in the gate decision. The make-up experiment's actor. The slug.
- 🔵 **Completeness**: The cross-reference steps have no checkbox.
- 🔵 **Dependency**: The PP-1041 ordering is advisory. The gate items are not in `relates_to`. There is no fallback if the parent's owner is unavailable.
- 🔵 **Scope**: The observation tail. The spike-shaped item (rated defensible as it stands).

### Assessment
Only the testability lens raised major findings: two, which meets the threshold. Both were fixed. An adjusted sequence must re-produce the signature on the baseline, every run starts from a recorded reset step, and the race test gains a gated-injection fallback. The minor findings were also fixed: the competing set is bounded and its owner named, the qualifier is re-confirmed at the decision point, the gate items were added to `relates_to`, the expected behaviour no longer assumes a cause, the gate-decision roles and the make-up experiment's actor are named, and the cross-references are marked as promotion steps. Testability is re-run for pass 7.

## Re-Review (Pass 7, testability) — 2026-12-26T15:35:00+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: The adjusted Stage 2 reproduction was not re-proven on the baseline — Resolved
- 🟡 **Testability**: No race fallback for orderings that cannot be forced from user space — Resolved
- 🔵 Qualifier fit, competing set, reset step — Resolved

### New Issues Introduced
- 🟡 **Testability**: The Goal and Expected behaviour promise more than the criteria verify
- 🟡 **Testability**: The deterministic test has no positive check that the build script ran
- 🔵 **Testability**: Whether the injection is one-shot or persistent. No terminal condition for the 20-job check. The Linux "no extra work" judgement.

### Assessment
There are two major findings. Both were fixed. The Goal and Expected behaviour are now bounded to the confirmed mechanism under the conditions the proofs exercise. The deterministic test must show that the injection fired on the baseline and that the build script ran and succeeded after the fix. The minor findings were also fixed: the injection models how long the invalid state lasts, the 20-job check gains a terminal rule decided by the parent's owner, and a recorded "Linux in scope" verdict is required.

## Re-Review (Pass 8, testability) — 2026-12-26T15:50:00+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Testability**: The Goal and Expected behaviour promised more than the criteria verify — Resolved
- 🟡 **Testability**: No positive check that the build script ran — Resolved
- 🔵 Injection lifetime, terminal rule for the 20-job check, recorded Linux verdict — Resolved

### New Issues Introduced
- 🟡 **Testability**: The root-cause criterion requires discriminating evidence that nothing is set up to collect. Addressed after this pass: a "capture the next occurrence" requirement was added, with a matching criterion that instruments the macOS integration job to upload evidence whenever a build script exits 126.
- 🔵 **Testability**: The after-fix reproduction could hang when the fix makes the forced order unreachable. Addressed: the clause now covers unreachable orders, and the harness records them instead of hanging.
- 🔵 **Testability**: The CI lane had no evidence that the test ran. Addressed: a run ID showing the test passed, not skipped, is required for each lane.

### Assessment
One major finding remains, below the two-major threshold, and there are no critical findings. The work item is acceptable. The remaining major finding and both minor findings were addressed after this pass. Across the passes, the clarity, completeness, dependency and scope lenses raised no major findings on the latest version (pass 6).
