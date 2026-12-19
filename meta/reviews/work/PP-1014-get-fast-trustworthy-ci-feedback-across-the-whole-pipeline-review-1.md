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
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: ["build-system", "performance", "ci"]
last_updated: "2026-12-16T22:55:16+00:00"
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

## Re-Review (Pass 2) — 2026-12-16T22:45:55+00:00

**Verdict:** REVISE

Before this pass the user settled pass 1's escalations: children grouped by
the target they serve, one bounded loop per stage that the user starts,
stages 1 and 2 judged on full-suite runs and stage 3 on two figures, [1]
and [2] allowed to merge before the CI timing tool, a defined regression
rule, a cache-prefix check and a timing-tool accuracy criterion. The
prediction tolerance and the loop documentation's location are deferred to
refinement. All five lenses were re-run. 11 major, 14 minor and 4
suggestion findings were raised; the mechanical and obvious ones were
fixed in the work item during this pass and are marked below.

### Previously Identified Issues

- 🟡 **Completeness / Scope / Testability**: No acceptance criterion for
  flakes and time-driven failures — Resolved
- 🟡 **Clarity / Completeness / Dependency / Testability**: The coverage
  baseline is a moving reference point and is never captured — Resolved
  (a recording criterion was added in this pass)
- 🟡 **Clarity / Testability**: "Qualifying run" is defined only partly —
  Resolved (full-suite and skipping runs defined)
- 🟡 **Testability**: Eight race-free merges do not show the prerelease
  race is fixed — Resolved (the window now covers every prerelease,
  whatever its outcome)
- 🟡 **Dependency**: Ordering between the known improvements is not
  captured — Resolved ([6], [11] and [16] edges added in this pass)
- 🟡 **Dependency**: The Actions budget blocks the cache workstreams —
  Resolved
- 🟡 **Scope**: Large, flat workstream list — Resolved (grouped by target)
- 🟡 **Scope**: The open-ended loop child cannot be done — Resolved (one
  bounded loop per stage)
- 🔵 **Clarity / Completeness / Testability**: The experiment ledger has no
  location or form — Partially resolved (its form is defined; its location
  is deferred to refinement)
- 🔵 **Clarity**: Target figures differ between requirements and criteria
  — Resolved
- 🔵 **Clarity**: The first stopping rule has no named actor — Resolved
- 🔵 **Clarity**: The regression threshold has no metric or consequence —
  Resolved
- 🔵 **Clarity**: "Acceptable" changes read as pre-approved — Resolved
- 🔵 **Clarity**: Experiment-yield terms are undefined — Resolved
- 🔵 **Scope**: Organisational actions listed as children — Resolved
- 🔵 **Dependency**: PR #301 overlaps prerelease restructuring — Resolved
- 🔵 **Dependency**: [6] and [16] share a mechanism — Resolved
- 🔵 **Dependency**: Credentials and external services — Resolved
- 🔵 **Dependency**: PP-961 coupling direction — Resolved
- 🔵 **Testability**: The release-time estimate has no procedure —
  Partially resolved (step matching and allowance evidence added in this
  pass)
- 🔵 **Testability**: The full-match recompile criterion's runs — Resolved
  (windows named in this pass)
- 🔵 **Testability**: Experiment cache isolation and timing-tool accuracy
  are not verified — Partially resolved (criteria exist; the accuracy
  criterion is loose, see below)

### New Issues Introduced

Fixed during this pass:

- 🟡 **Clarity / Testability**: The prerelease-race criterion was vacuous,
  since qualifying merges exclude red runs — fixed: measured over every
  prerelease between the first and last of the 8 merges
- 🟡 **Clarity / Testability**: Moving a test was both a gate change and
  something that "still counts", and identity comparison could not
  recognise a rewritten test — fixed: moving is a gate change, and each
  approved gate change records which baseline tests its replacements cover
- 🟡 **Clarity / Testability**: "Targets hold over 8 qualifying runs"
  differed from the criteria's median over full-suite runs — fixed: "hold"
  defined once in the criteria's terms
- 🟡 **Dependency / Scope**: [6] depends on [16] or [5] with no edge —
  fixed
- 🟡 **Dependency**: The ordering rule left out the experiment harness and
  what it waits on — fixed
- 🟡 **Testability**: Release-only allowances and step matching were
  undefined — fixed: matching by invoked task, allowances cite evidence
- 🔵 **Completeness**: No criterion for recording the baseline inventory —
  fixed
- 🔵 **Completeness / Dependency**: E1 had no owning workstream — fixed:
  added to stage 1
- 🔵 **Dependency**: GitHub's log retention for the research's runs —
  fixed: added as an assumption
- 🔵 **Dependency**: PP-955's coverage requirement — fixed: added under
  Related
- 🔵 **Clarity**: Post-merge "shortfall" had no baseline — fixed: compared
  with the 8 qualifying runs before the merge
- 🔵 **Clarity / Testability**: Cargo-cache windows unnamed — fixed
- 🔵 **Clarity**: Consecutiveness for stage 3's two figures — fixed
- 🔵 **Clarity**: "Within noise" undefined — fixed: tied to the decision
  rule
- 🔵 **Clarity**: Who may abandon a child — fixed: the user decides
- 🔵 **Dependency**: [11] and [16] wait on the cache plan and an ADR —
  fixed

Left for the user's decision:

- 🟡 **Scope**: Stage targets have no exit when a gate change is declined
  or a stage plateaus
- 🟡 **Scope**: The merge-to-release group has no bounded loop of its own
- 🟡 **Testability**: Trivial changes can meet stage 3's skipping-run
  target
- 🟡 **Testability**: The timing tool's accuracy criterion is loose ("a
  set of" figures, "about 5%"), and the research names no run IDs
- 🟡 **Testability**: Unsupervised running, the guardrails and the budget
  have no verifying criterion
- 🔵 **Scope**: The release target is "best effort" in Requirements but
  binding in Acceptance Criteria
- 🔵 **Testability**: Once skipping exists, full-suite pull-request runs
  may be rare; no way to obtain them is named
- 🔵 **Testability**: Attributing failures to flakes or time-driven checks
  has no procedure, and the 30-day window has no minimum run count
- 🔵 **Scope**: [10] and [9] each bundle work that needs no approval with a
  gate change (split at refinement)
- 🔵 **Clarity**: The stratum of a prediction is unclear when an ubuntu
  proxy is used
- 🔵 **Clarity**: Some pipeline terms ("finalise", "marker scan", "pins",
  "the user") are not glossed
- 🔵 **Scope**: Merge to release could be a sibling epic sharing the
  tooling

### Assessment

The structural problems from pass 1 are resolved, and the pass-2
inconsistencies that had an obvious fix were fixed in place. The verdict
stays REVISE because five major findings need the user's decision: how a
stage or the epic closes when a target proves unreachable, whether merge
to release gets its own bounded loop, how stage 3's skipping population
is bounded, how strict the timing tool's accuracy check is, and whether
unsupervised running is verified. Each is a scope or design choice rather
than a wording fix.

## Re-Review (Pass 3) — 2026-12-16T22:55:16+00:00

**Verdict:** COMMENT

Before this pass the user settled pass 2's escalations: a stage or loop may
be closed below target with the shortfall in the ledger, merge to release
has its own bounded loop over 8 qualifying merges, at least half of stage
3's skipping runs must change Rust or frontend sources, the timing tool's
accuracy is checked against a new "Reference runs" appendix in the research
(durations within 5%, counts exact), the release time is a recorded
estimate, a label forces full-suite runs, and verifying unsupervised
running and the flake attribution procedure are deferred to refinement.
All five lenses were re-run, calibrated for an epic whose children are
refined before implementation. 6 major, 20 minor and 6 suggestion findings
were raised. Five majors and the mechanical minors were fixed in the work
item during this pass; detail that belongs to a child was recorded as a
refinement note on its workstream. One major is left for the user.

### Previously Identified Issues

- 🟡 **Scope**: Stage targets have no exit when a gate change is declined
  or a stage plateaus — Resolved
- 🟡 **Scope**: The merge-to-release group has no bounded loop — Resolved
- 🟡 **Testability**: Trivial changes can meet stage 3's skipping-run
  target — Resolved
- 🟡 **Testability**: The timing tool's accuracy criterion is loose —
  Resolved (reference runs appendix; the research's window-only figures
  are excluded as their logs have expired)
- 🟡 **Testability**: Unsupervised running has no verifying criterion —
  Deferred to the stage-loop refinement, as decided
- 🔵 **Scope**: The release target is best effort but binding — Resolved
- 🔵 **Testability**: Full-suite runs may become rare — Resolved (label)
- 🔵 **Testability**: Flake attribution and the 30-day minimum — Deferred
  to [10]'s refinement, as decided
- 🔵 **Scope**: [9] and [10] bundle a gate change — Resolved (to be split
  at refinement)
- 🔵 **Clarity**: The stratum of an ubuntu-proxy prediction — Still
  present, left to the stage-loop refinement
- 🔵 **Clarity**: Some pipeline terms are not glossed — Still present,
  minor
- 🔵 **Scope**: Merge to release as a sibling epic — Superseded by the
  child-epic refinement notes on [13] and [16]

### New Issues Introduced

Fixed during this pass:

- 🟡 **Testability**: Zero third-party recompiles fails against the
  research's own fresh-key run — fixed: bounded per task by the fresh-key
  reference run
- 🟡 **Testability**: Coverage needs test identities, but the tool records
  only counts — fixed: the tool records per-lane test identities
- 🟡 **Testability**: Failure-cause criteria need data the tool does not
  record — fixed: the tool records each failed job's task or test and its
  matched cause
- 🟡 **Clarity**: The macOS coverage clause read as unconditional — fixed:
  an approved gate change may remove a macOS test
- 🟡 **Clarity**: "Lane" was undefined — fixed: a `mise run test:*` leaf
  on one OS; re-sharding jobs is not a gate change
- 🔵 **Clarity**: Referent of "the three criteria above" — fixed
- 🔵 **Clarity**: The merge-to-release loop's targets — fixed: the
  prerelease and race criteria; the release estimate does not hold it open
- 🔵 **Clarity**: Stage windows and "the same period" — fixed
- 🔵 **Clarity**: Scope of "delete caches" — fixed: experiment caches, and
  others only as the cache plan allows
- 🔵 **Clarity**: Gate changes recorded in the epic or the ledger — fixed:
  the ledger
- 🔵 **Clarity**: "About 200 failed pull-request jobs" — fixed: 196
  time-driven failures across pull-request and `main` runs, plus flakes
- 🔵 **Clarity**: Context figures are wall time — fixed: noted
- 🔵 **Completeness / Dependency**: CPU counts need a workflow change —
  fixed: named as the tool's one workflow change, before the baseline
- 🔵 **Completeness**: No owner for archiving the reference-run logs —
  fixed: a tooling item
- 🔵 **Completeness**: Related items differ across frontmatter and
  References — fixed
- 🔵 **Dependency**: [4] missing from the budget blocker — fixed
- 🔵 **Dependency**: The input-hash ADR has no owner — fixed: a stage 3
  child
- 🔵 **Dependency**: No owner for the GitHub token — fixed: the user
- 🔵 **Dependency**: [18]'s per-pin publishing design — fixed: an Open
  Question
- 🔵 **Scope**: Children closing against the group's target — fixed: each
  child closes on its own deliverable, and criteria are mapped to children

Recorded as refinement notes:

- 🔵 **Scope / Dependency**: Whether the merge-to-release loop runs
  alongside a stage loop, and whether [6] keeps only the input-hash variant
- 🔵 **Scope**: [16] and [13] may become child epics
- 🔵 **Testability**: Mapping each reference figure to a tool output
- 🔵 **Testability**: Which window of 8 runs a stage is judged on
- 🔵 **Testability**: Guard tests derive their secrets from the workflows
  and fail on violating fixtures
- 🔵 **Completeness**: The full-suite label's own criterion
- 🔵 **Dependency**: [12] after the cache-plan decision

Left for the user's decision:

- 🟡 **Testability**: A rise of more than 5% in any job or task median, at
  5 runs per arm, will flag noise as a regression and trigger spurious
  revert proposals. The rule was settled in pass 1, so changing it is the
  user's call.

### Assessment

The pass-2 escalations are resolved as decided, and every finding with an
obvious fix was fixed in place. What remains is either detail recorded for
a child's refinement or the regression rule's noise tolerance, which
contradicts a settled decision and so goes to the user. With one major
left, the verdict moves to COMMENT: the epic is ready for decomposition
into children once the user rules on the regression threshold.
