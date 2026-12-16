---
type: "work-item-review"
id: "PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline-review-1"
title: "Work Item Review: Get fast, trustworthy CI feedback across the whole pipeline"
date: "2026-12-16T22:33:41+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1014"
work_item_id: "PP-1014"
reviewer: "Toby Clemson"
verdict: "REVISE"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 1
tags: ["build-system", "performance", "ci"]
last_updated: "2026-12-16T22:33:41+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Get fast, trustworthy CI feedback across the whole pipeline

**Verdict:** REVISE

PP-1014 is a coherent, well-evidenced epic. Every lens praised its precise
execution-time model, its explicit definition of a gate change, its
guardrails and its sourced Context. The weaknesses sit in the vocabulary
and the reference points that the criteria and the agent loop rely on: a
"qualifying run" and the coverage baseline are not pinned down, the
experiment ledger has no home, and one half of the "Trustworthy results"
goal has no criterion. The candidate workstreams are a flat list that drops
the research's ordering, and the Actions budget is framed as gating only
agent iteration when it blocks every cache-writing workstream.

### Cross-Cutting Themes

- **Flake and time-driven goal has no criterion** (flagged by:
  completeness, scope, testability) — "Trustworthy results" has two halves
  and only the prerelease race is checked.
- **Coverage baseline is not captured or pinned** (flagged by: clarity,
  completeness, dependency, testability) — "when this epic was rewritten"
  and "today" name no run or commit, nothing records the inventory, and
  per-lane counts stop being comparable once lanes are reshaped.
- **"Qualifying run" is undefined or defined inconsistently** (flagged by:
  clarity, testability) — used by the decision rule, the loop, the
  stopping rules and the criteria, defined only in one criterion.
- **The experiment ledger has no location or form** (flagged by: clarity,
  completeness, testability).
- **Flat workstream list without stage grouping or ordering** (flagged by:
  scope, completeness, dependency) — the research's "Depends on" column is
  dropped and nothing maps workstreams to the staged targets.

### Findings

#### Critical

None.

#### Major

- 🟡 **Completeness / Scope / Testability**: No acceptance criterion for
  flakes and time-driven failures
  **Location**: Acceptance Criteria
  The "Trustworthy results" goal says flakes and time-driven failures stop
  failing unrelated pull requests, but only the prerelease race has a
  criterion.
- 🟡 **Clarity / Completeness / Dependency / Testability**: The coverage
  baseline is a moving reference point and is never captured
  **Location**: Acceptance Criteria; Requirements: Candidate workstreams
  "When this epic was rewritten" and "today" name no commit or run, no
  workstream records the inventory before changes land, and lane counts
  stop being comparable once lanes are split or tests move to unit level.
- 🟡 **Clarity / Testability**: "Qualifying run" is defined only partly,
  and not by change type
  **Location**: Requirements: Measurement approach; The improvement loop;
  Acceptance Criteria
  The decision rule, Re-measure step and stopping rules use the term with
  no definition; stage 3 depends on skipping, so a streak of docs-only pull
  requests could meet it.
- 🟡 **Testability**: Eight race-free merges do not show the prerelease
  race is fixed
  **Location**: Acceptance Criteria
  At a 7-in-29 failure rate, eight clean merges happen by chance about 11%
  of the time, and nothing requires `main` to move in the window.
- 🟡 **Dependency**: Ordering between the known improvements is not
  captured
  **Location**: Requirements: Candidate workstreams
  The research's "Depends on" column ([5] after [4] and [13], [3] after [1]
  and E1, [7] after [1], [3], [10], and so on) is dropped.
- 🟡 **Dependency**: The Actions budget blocks the cache workstreams, not
  only agent iteration
  **Location**: Dependencies
  The cache goes read-only between 22 and 28 December, which stalls [1],
  [11], [12], [17] and the harness's cache, yet Dependencies says
  "Blocked by: none".
- 🟡 **Scope**: Large, flat workstream list with no stage-aligned grouping
  for children
  **Location**: Requirements: Candidate workstreams
  Nineteen improvements of mixed size sit under one closure criterion, so
  reaching a stage closes nothing.
- 🟡 **Scope**: The open-ended loop child cannot be done
  **Location**: Requirements: Candidate workstreams (Open-ended)
  Most stopping rules pause rather than finish the loop, while the first
  criterion needs every child done or abandoned.

#### Minor

- 🔵 **Clarity / Completeness / Testability**: The experiment ledger has no
  stated location, form or definition of a completed iteration
  **Location**: Requirements: The improvement loop; Acceptance Criteria
- 🔵 **Clarity**: Target figures differ between requirements and criteria
  **Location**: Requirements: Goals and targets vs Acceptance Criteria
  About 12 vs under 12, 3–5 vs at most 5, 15–20 vs under 20.
- 🔵 **Clarity**: The first stopping rule both stops the agent and starts
  the next stage, with no named actor
  **Location**: Requirements: The improvement loop — Stopping rules
- 🔵 **Clarity**: The regression threshold has no stated metric or
  consequence
  **Location**: Requirements: Measurement approach — Decision rule
- 🔵 **Clarity**: "Acceptable" changes could be read as pre-approved gate
  changes; path-based skipping [16] is untagged
  **Location**: Requirements: Confidence principles; Candidate workstreams
- 🔵 **Clarity**: Experiment-yield terms ("real run", "holds", "off-peak",
  "about 1,000 requests") are undefined
  **Location**: Requirements: The improvement loop — Guardrails and Budget
- 🔵 **Scope**: Organisational actions are listed as child workstreams
  **Location**: Requirements: Candidate workstreams (Prerequisites)
- 🔵 **Dependency**: PR #301 overlaps the prerelease and release
  restructuring
  **Location**: Dependencies
- 🔵 **Dependency**: [6] and [16] share a mechanism, and [6] and [5] are
  alternatives
  **Location**: Requirements: Candidate workstreams
- 🔵 **Dependency**: Credentials and external services are not captured
  **Location**: Dependencies
- 🔵 **Dependency**: The direction of the PP-961 coupling is not stated
  **Location**: Dependencies
- 🔵 **Testability**: The release-time estimate has no defined procedure
  **Location**: Acceptance Criteria
- 🔵 **Testability**: The full-match recompile criterion does not say over
  which runs it holds
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Experiment cache isolation and the timing tool's
  accuracy are not verified
  **Location**: Requirements: Measurement approach

#### Suggestions

- 🔵 **Clarity**: Pipeline-specific jargon is used without a gloss
  **Location**: Context; Requirements; Open Questions
- 🔵 **Scope**: Input-hash result reuse is large enough to be its own child
  epic
  **Location**: Candidate workstreams [16]
- 🔵 **Dependency**: Redesigning release-guard relies on the prerelease
  scan that [4] restructures
  **Location**: Candidate workstreams
- 🔵 **Dependency**: The harness's cache design waits on the unconfirmed
  cache plan
  **Location**: Open Questions
- 🔵 **Testability**: "Done or explicitly abandoned" is always satisfiable
  **Location**: Acceptance Criteria

### Strengths

- ✅ Execution time is defined once and precisely, summed along the
  critical path, excluding runner and lock queues, and stratified to 3-CPU
  macOS runs, so the targets survive jobs being split or chained.
- ✅ "Gate change" is explicitly defined and used consistently, and every
  gate change goes to the user.
- ✅ The guardrails name what agents may and may not do, and the
  experiment harness's safety property is pinned by a pass/fail test.
- ✅ The Context turns the research into concrete, sourced figures and
  names the two conditions that limit experimentation.
- ✅ Constraints and non-goals explain why options are excluded (merge
  commits, workflow-level path filters, queue time).
- ✅ The decision rule is testable: at least 5 runs per arm in one stratum,
  median below the baseline's minimum, no fall in test counts.
- ✅ Prerequisites are separated from improvements and from the loop, and
  the bracketed numbers tie each workstream to the research.

### Recommended Changes

1. **Add a criterion for flakes and time-driven failures** (addresses: No
   acceptance criterion for flakes and time-driven failures)
2. **Record a named baseline inventory before the first improvement
   merges, and compare by test identity and platform** (addresses: The
   coverage baseline is a moving reference point)
3. **Define "qualifying run" once per pipeline and refer to it everywhere**
   (addresses: "Qualifying run" is defined only partly)
4. **Require a test that forces `main` to move during finalise** (addresses:
   Eight race-free merges do not show the race is fixed)
5. **Bring the research's dependency edges onto each workstream**
   (addresses: Ordering between the known improvements; [6]/[16]/[5];
   release-guard relies on the prerelease scan)
6. **List the Actions budget as blocking the cache-writing workstreams,
   with its date** (addresses: The Actions budget blocks the cache
   workstreams)
7. **Group children by the target they serve, and bound the loop per
   stage** (addresses: Flat workstream list; Open-ended loop child) — a
   decomposition decision for the user.
8. **Name the ledger and its fields, define a completed iteration, tighten
   wording of targets, yield terms and jargon** (addresses: the remaining
   clarity and testability minors)

## Per-Lens Results

### Clarity

**Summary**: The epic reads well for its length: its timing model is
defined up front, settled decisions are written plainly, and the research
is cited for the numbers. The clarity problems are in the vocabulary that
the criteria and the agent loop depend on: "qualifying run", "the ledger",
"real run", "off-peak" and the "today" / "when this epic was rewritten"
baseline are never pinned down, and target figures drift between sections.

**Strengths**:
- Execution time is defined once and precisely, with the 3-CPU stratum.
- "Gate change" has an explicit definition used consistently.
- The guardrails name the actors and their permissions plainly.
- Constraints explain why they exist.
- The Context turns the research into concrete, attributed figures.

**Findings**:
- 🟡 major / high — Requirements: Measurement approach / The improvement
  loop / Acceptance Criteria — **"Qualifying run" is used in several places
  but defined only partly, and differently.** Only the PR criterion defines
  it; the decision rule, Re-measure step and stopping rules use it with no
  definition, and the decision rule does not say which pipeline's runs
  validate a change.
- 🟡 major / high — Acceptance Criteria — **The coverage baseline ("when
  this epic was rewritten", "today") is a moving reference point.** Pin it
  to a commit, run ID or dated record.
- 🔵 minor / high — Goals and targets vs Acceptance Criteria — **Target
  figures are stated differently in the requirements and the criteria.**
- 🔵 minor / medium — Stopping rules — **The first stopping rule both stops
  the agent and starts the next stage, with no named actor.**
- 🔵 minor / medium — Decision rule — **The regression threshold has no
  stated basis or consequence.**
- 🔵 minor / medium — Confidence principles — **Changes listed as
  "acceptable" could be read as already approved**, and path-based
  skipping [16] is not tagged as a gate change.
- 🔵 minor / medium — Guardrails and Budget — **Experiment-yield terms are
  undefined** ("real run", "holds", "off-peak", "about 1,000 requests").
- 🔵 minor / medium — The improvement loop — **"The experiment ledger" has
  no stated location or form.**
- 🔵 suggestion / medium — several sections — **Pipeline-specific jargon is
  used without definition or link** ("release lock" vs "concurrency lock",
  "two full prepares", "finalise", "version stamp", "asks for 3 and 15").

### Completeness

**Summary**: A well-filled epic: every expected section is present with
real content, and it has a decomposition strategy. The gaps are small: one
goal has no criterion, the ledger and the baseline inventory are not
described, and workstreams are not linked to the staged targets.

**Strengths**:
- The Context gives concrete, sourced figures for each part of the
  pipeline and names the limiting conditions.
- A clear decomposition strategy, with uncreated children deliberate.
- Dependencies, Assumptions, Open Questions and Technical Notes are
  specific.
- The loop is specified in enough detail to follow.

**Findings**:
- 🟡 major / high — Acceptance Criteria — **No acceptance criterion for
  flakes and time-driven failures.**
- 🔵 minor / high — The improvement loop — **The experiment ledger is
  required but not described.**
- 🔵 minor / medium — Acceptance Criteria — **The baseline of checks and
  per-lane test counts is not captured.**
- 🔵 suggestion / medium — Candidate workstreams — **Workstreams are not
  mapped to the staged targets.**

### Dependency

**Summary**: The epic names its outside preconditions and related items,
but most of the coupling inside the work is not captured: the research's
"Depends on" column is dropped, the dated Actions budget is framed as
gating only agent iteration, and the baseline is not ordered before the
first change.

**Strengths**:
- The two outside blockers are named and scoped to agent iteration.
- Prerequisites come first in the workstream list.
- Related items are named with the nature of each relationship.
- Decisions waiting on the user are captured as stopping rules.
- Platform dependencies are recorded as Assumptions.

**Findings**:
- 🟡 major / high — Candidate workstreams — **Ordering between the known
  improvements is not captured.**
- 🟡 major / high — Dependencies — **The Actions budget, with its date,
  blocks the cache workstreams, not just agent iteration**, and no
  organisation-level owner is named.
- 🟡 major / medium — Measurement approach — **The baseline capture must
  come before the first improvement, but that ordering is not stated.**
- 🔵 minor / medium — Dependencies — **PR #301 overlaps the prerelease and
  release restructuring**; [2] helps clear the secret-deletion
  precondition.
- 🔵 minor / medium — Candidate workstreams — **[6] and [16] share a
  mechanism, and [6] and [5] are alternatives.**
- 🔵 minor / medium — Dependencies — **Credentials and external services
  are not captured** (GitHub token scopes; R2 account, owner and secrets).
- 🔵 minor / medium — Dependencies — **The direction of the PP-961 coupling
  is not stated.**
- 🔵 suggestion / medium — Candidate workstreams — **Redesigning
  release-guard relies on the prerelease scan that [4] restructures.**
- 🔵 suggestion / medium — Open Questions — **The harness's cache design
  waits on the unconfirmed cache plan.**

### Scope

**Summary**: A coherent epic serving one capability. The main risk is
deferred decomposition: about 23 workstreams of very different sizes plus
an open-ended loop under one closure criterion, with no grouping that
matches the staged targets.

**Strengths**:
- Every workstream serves the single capability.
- Clear lines around what is out of scope.
- Prerequisites are kept apart from improvements and the loop.
- The staged targets give natural milestones.

**Findings**:
- 🟡 major / medium — Candidate workstreams — **Large, flat workstream list
  with no stage-aligned grouping for children.**
- 🟡 major / medium — Candidate workstreams (Open-ended) — **The open-ended
  improvement-loop child cannot be "done" and conflicts with the closure
  criterion.**
- 🔵 minor / high — Acceptance Criteria — **The flake and time-driven goal
  is in scope but has no acceptance criterion** (merged into the
  completeness major).
- 🔵 minor / medium — Prerequisites — **Organisational actions are listed
  as child workstreams rather than external dependencies.**
- 🔵 suggestion / medium — Stage 3 / [16] — **Input-hash result reuse is
  large enough to be its own child epic.**

### Testability

**Summary**: Most criteria can be tested: execution time is precise, runs
are stratified, and one tool is the single source of figures. The weak
points are which runs are sampled and the baseline they are compared
against, a race criterion that could pass without a fix, and the missing
flake criterion.

**Strengths**:
- A full measurement procedure for the PR and merge-to-prerelease targets.
- One reproducible source of figures.
- A testable decision rule.
- The harness's safety property is a pass/fail test.
- Each iteration records a prediction and a falsifier.

**Findings**:
- 🟡 major / high — Acceptance Criteria — **The flake and time-driven
  reliability goal has no acceptance criterion.**
- 🟡 major / high — Acceptance Criteria — **Qualifying PR runs are not
  defined by change type, so skipping-based targets can be met by run
  selection**; nor is it said whether a 5-CPU run breaks the streak or
  whether red runs count.
- 🟡 major / high — Acceptance Criteria — **Eight race-free merges do not
  show the prerelease race is fixed.**
- 🟡 major / medium — Acceptance Criteria — **The coverage-preservation
  criterion has no captured baseline, and lane counts stop being comparable
  when lanes change.**
- 🔵 minor / high — Acceptance Criteria — **The release-time estimate has no
  defined estimation procedure.**
- 🔵 minor / medium — Acceptance Criteria — **The full-match recompile
  criterion does not say whether it applies to one run or all runs.**
- 🔵 minor / medium — Acceptance Criteria — **The improvement-loop
  criterion does not define a completed iteration.**
- 🔵 minor / low — Measurement approach — **Experiment cache isolation and
  timing-tool accuracy have no verification.**
- 🔵 suggestion / medium — Acceptance Criteria — **"Done or explicitly
  abandoned" is always satisfiable.**

---
*Review generated by /accelerator:review-work-item*
