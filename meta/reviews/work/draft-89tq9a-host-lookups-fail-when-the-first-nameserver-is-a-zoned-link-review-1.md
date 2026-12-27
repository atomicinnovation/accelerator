---
type: "work-item-review"
id: "draft-89tq9a-host-lookups-fail-when-the-first-nameserver-is-a-zoned-link-review-1"
title: "Work Item Review: Host Lookups Fail When the First Nameserver Is a Zoned Link-Local IPv6 Address"
date: "2026-12-27T20:44:45+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-22"
target: "work-item:draft-89tq9a"
work_item_id: "draft-89tq9a"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 4
tags: []
last_updated: "2026-12-27T20:56:39+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Host Lookups Fail When the First Nameserver Is a Zoned Link-Local IPv6 Address

**Verdict:** REVISE

The bug report is well evidenced: the reproduction, the observed resolver
configuration, the probe results and the three failing tests are all
concrete, and the work stays inside one component. What it leaves open is
the fix's intended outcome: whether the zoned nameserver is kept or left
out, how a controlled configuration enters a test, and what "as today" and
"any developer network" mean. That leaves several acceptance criteria that
could be met by fixes with materially different behaviour.

### Cross-Cutting Themes

- **Treatment of the zoned nameserver is unspecified** (flagged by: clarity,
  testability) — keeping it with its scope and leaving it out both satisfy
  the criteria as written.
- **The Linux fail-before-fix clause contradicts the Apple-only failure
  path** (flagged by: clarity, testability, scope, dependency) — the
  controlled-configuration seam is unnamed and Linux behaviour is open.
- **Network-independence of the tests is unverifiable and possibly a
  separate concern** (flagged by: testability, scope, clarity).

### Findings

#### Major

- 🟡 **Dependency**: Upstream hickory-resolver and its reqwest lockstep pin
  are not captured as an external dependency
  **Location**: Dependencies
  The defect lives in hickory 0.26.3, exact-pinned with reqwest, yet
  Dependencies says none.
- 🟡 **Testability**: AC4 asks for a red test on Linux for an Apple-only
  failure path
  **Location**: Acceptance Criteria
  No seam for the controlled configuration is named, so Linux cannot go red.
- 🟡 **Testability**: "Resolves exactly as it does today" has no defined
  baseline
  **Location**: Acceptance Criteria
- 🟡 **Testability**: "Given any developer network" cannot be verified by a
  defined procedure
  **Location**: Acceptance Criteria
- 🟡 **Testability / Clarity**: Expected treatment of the zoned nameserver
  itself is unspecified
  **Location**: Requirements
- 🟡 **Clarity**: Linux fail-before-fix criterion contradicts the open Linux
  question
  **Location**: Acceptance Criteria

#### Minor

- 🔵 **Completeness**: Reproduction environment omits the macOS version
  **Location**: Requirements
- 🔵 **Scope**: Network-independence of the localhost tests may be a
  separate test-hermeticity concern
  **Location**: Requirements
- 🔵 **Scope**: Linux behaviour is unresolved but the criteria commit to
  CI Linux runners
  **Location**: Open Questions
- 🔵 **Dependency**: Downstream effect on the repo-wide `mise run`
  definition of done is not recorded
  **Location**: Dependencies
- 🔵 **Dependency**: The research step that decides production impact is an
  unrecorded prerequisite
  **Location**: Assumptions
- 🔵 **Testability**: Dual-stack requirement and the general "unusable
  nameserver" rule have no acceptance criterion
  **Location**: Requirements
- 🔵 **Testability**: No criterion checks the production CLI path
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Summary says "any" zoned nameserver; title and
  requirements say "first"
  **Location**: Summary
- 🔵 **Clarity**: "Host" means both the URL's hostname and the local machine
  **Location**: Context
- 🔵 **Clarity**: Undefined phrase "refused unasked"
  **Location**: Requirements
- 🔵 **Clarity**: Network-independence requirement may conflict with a
  "real resolver" test
  **Location**: Requirements
- 🔵 **Clarity**: Production impact is called an assumption in one section
  and a finding in another
  **Location**: Assumptions

#### Suggestions

- 🔵 **Completeness**: References list no record of the probe or any
  upstream hickory issue
  **Location**: References
- 🔵 **Scope**: A hickory/reqwest version bump is not marked in or out of
  scope
  **Location**: Technical Notes
- 🔵 **Dependency**: Reliance on CI macOS runners is not noted
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Test names written differently in Requirements and
  Acceptance Criteria
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "Silently stops working" conflicts with the reported error
  **Location**: Summary

### Strengths

- ✅ The reproduction covers trigger, command, expected and actual results,
  with the three failing tests named and a filter that selects them.
- ✅ The Context traces the failure through each component, separating
  resolv-conf's correct parse from hickory's Apple path.
- ✅ The work is bounded to one component, and existing resolver guarantees
  are pinned by named tests.
- ✅ The parent choice and classification are explained in Drafting Notes.

### Recommended Changes

1. **State the intended treatment of the zoned nameserver** (addresses:
   expected treatment unspecified; zoned nameserver used or skipped) —
   decide whether it is kept with its scope or left out, and that the
   remaining nameservers are kept in order.
2. **Name the seam for the controlled configuration and bound the
   platforms** (addresses: AC4 Linux red test; Linux contradiction; Linux in
   scope) — drive the test with a nameserver list as macOS presents it, so
   it is red and green on every platform; put Linux zone handling out of
   scope.
3. **Replace "as today" and "any developer network" with observable
   input-output pairs and a structural property** (addresses: AC2 baseline;
   AC3 unverifiable; network-independence scope).
4. **Record hickory and reqwest as external dependencies, and say whether a
   version bump is in scope** (addresses: dependency major; version bump
   suggestion).
5. **Tidy clarity issues** — consistent "a zoned nameserver in any
   position", distinct "page host" and "the machine running the CLI",
   define "refused unasked", settle production impact as a finding, make
   test names consistent, describe the failure as misattributed rather than
   silent, add the macOS version, add dual-stack, all-unusable and CLI-path
   criteria, and note the `mise run` effect.

## Per-Lens Results

### Clarity

**Summary**: Clear in the main, with concrete reproduction and a precise
account of the failing hickory path; gaps lie in what the fix must achieve
(zoned nameserver kept or skipped, Linux fail-before-fix) and in smaller
terminology issues.

**Findings**: two major (zoned nameserver kept or skipped; Linux
fail-before-fix contradiction), five minor ("any" vs "first"; overloaded
"host"; "refused unasked"; network independence vs a real-resolver test;
production impact as assumption vs finding), two suggestions (test-name
form; "silently").

### Completeness

**Summary**: Very complete; every section present and substantive, the
reproduction has all four parts.

**Findings**: one minor (macOS version), one suggestion (record probe and
upstream search).

### Dependency

**Summary**: The failing component and pinned stack are identified, but
Dependencies says none despite the hickory/reqwest coupling.

**Findings**: one major (hickory and the reqwest lockstep pin), two minor
(`mise run` downstream effect; research as prerequisite), one suggestion
(macOS CI lane).

### Scope

**Summary**: Well bounded to one root cause and one component; two small
edges (test hermeticity, Linux and upgrade routes).

**Findings**: two minor (network independence as a separate concern; Linux
in scope), one suggestion (version bump in or out).

### Testability

**Summary**: Strong reproduction; weaker acceptance criteria (Linux red
phase, unbaselined comparisons, unspecified zoned-nameserver outcome, no
criteria for dual-stack, all-unusable or the CLI path).

**Findings**: four major (AC4 Linux; AC2 baseline; AC3 any network; zoned
nameserver outcome), two minor (dual-stack and unusable rule; CLI path).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-27

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Dependency**: hickory and the reqwest pin not captured — Resolved
- 🟡 **Testability**: AC4 red test on Linux for an Apple-only path — Resolved
- 🟡 **Testability**: "As today" has no baseline — Resolved
- 🟡 **Testability**: "Any developer network" unverifiable — Resolved
- 🟡 **Testability / Clarity**: zoned nameserver treatment unspecified — Resolved
- 🟡 **Clarity**: Linux fail-before-fix contradiction — Resolved
- 🔵 Minor and suggestion findings — Resolved, except the title still said
  "First" (Partially resolved)

### New Issues Introduced
- 🔵 **Clarity**: exclusion keyed on "zoned link-local" rather than any zone
- 🔵 **Clarity**: AC5 needs a lookup seam the Requirements did not open
- 🔵 **Testability**: lookup bound unquantified; filter "exactly" names an
  unnamed fourth test; no public-host criterion; affected-network evidence
  undefined
- 🔵 **Dependency / Completeness**: source of the raw nameserver list and a
  possible new crate not stated; affected network not recorded

### Assessment
Acceptable, but new evidence arrived during this pass: hickory 0.26.4
(within reqwest's range) strips the zone and skips unparseable entries on
Apple targets, and a copy of `cli/` on 0.26.4 passed both crates' suites on
the affected machine. The item was rewritten around the patch release,
retitled to cover any position, and its criteria recast as outcomes on the
affected machine plus CI regression checks.

## Re-Review (Pass 3) — 2026-12-27

**Verdict:** REVISE

### Previously Identified Issues
- 🔵 **Scope / Clarity**: title said "First" — Resolved
- 🔵 Pass-2 minors (seams, bound, filter, evidence, nameserver source) —
  Resolved by the move to the patch release

### New Issues Introduced
- 🟡 **Testability**: public-host criterion only ruled out one error code
- 🟡 **Testability**: "any position" and "machine order" had no criterion
- 🔵 **Testability**: no lasting automated guard; red phase not evidenced
- 🔵 **Clarity**: fix path open in one place, chosen in another; "usable"
  undefined; "whenever"
- 🔵 **Dependency**: reqwest clients affected; single verification network;
  research prerequisite unrecorded
- 🔵 **Scope**: either a pin bump or a fix of our own allowed

### Assessment
Addressed: committed to the patch release with the own-code route as an
explicit planning fallback; hickory's ordering left to hickory; positive
public-host criterion; a version guard on any machine; red-phase evidence;
reqwest clients named as consumers; verification owner and fallback named.

## Re-Review (Pass 4) — 2026-12-27

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Testability**: public-host criterion negative only — Resolved
- 🟡 **Testability**: any position and order without criterion — Resolved
  (deferred to hickory 0.26.4, guarded by the version check)
- 🔵 Pass-3 minors — Resolved

### New Issues Introduced
- 🟡 **Testability**: the public-host timing clause could not detect a
  slowdown — addressed after this pass with a 2 s bound measured by `time`
- 🔵 **Testability**: guard red phase not evidenced — addressed (failing
  guard output attached to the PR)
- 🔵 **Testability**: other reqwest clients unchecked on the affected
  machine — addressed (new criterion)
- 🔵 **Clarity**: guard artefact ambiguous — addressed (`cli/Cargo.lock`);
  Blocks wording — addressed
- 🔵 **Dependency**: unused deny skip not required — addressed (removed in
  the same change)

### Assessment
Scope lens found nothing; one major remained under the REVISE threshold and
it, with every minor, was fixed after the pass. The work item is ready for
planning.
