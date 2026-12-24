---
type: "work-item-review"
id: "PP-1049-check-coverage-against-the-baseline-inventory-review-1"
title: "Work Item Review: Check coverage against the baseline inventory"
date: "2026-12-21T09:03:43+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1049"
work_item_id: "PP-1049"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 9
tags: []
last_updated: "2026-12-21T09:28:31+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Check coverage against the baseline inventory

**Verdict:** REVISE

The item is well structured: it splits what the check reads, decides and
how it is run, ties each rule to the epic's coverage criterion, and has
an acceptance criterion per decision category. But several core rules
can be read more than one way: whether a reference is per OS, what a CI
change is, how lane counts are computed, and how removal commits are
supplied. The ledger-template extension and the treatment of not-run and
scheduled checks are also unspecified, which makes the anchor acceptance
criterion unpassable as written.

### Cross-Cutting Themes

- **Removal and rename commits have no input channel** (flagged by:
  clarity, completeness, testability) — who names them and where is
  unstated, which conflicts with the "no hand mapping outside the ledger"
  criterion; any non-CI commit could satisfy the rule.
- **Ledger template extension undefined and unowned** (flagged by:
  clarity, completeness, dependency, testability) — fields, owner and
  acceptance criterion are missing; PP-1015 owns the ledger and its test.
- **Lane-count comparison ambiguous** (flagged by: clarity, testability)
  — no formula after mappings, renames and per-pipeline lane differences.
- **Not-run and scheduled checks** (flagged by: scope, testability,
  clarity) — the inventory lists checks no PR or `main` run executes, so
  the first criterion cannot pass as written.

### Findings

#### Major

- 🟡 **Clarity**: Unclear whether a baseline test is per OS or carries a set of OSes
  **Location**: Requirements: What the check reads / decides
  The reference includes the OS, yet the rules speak of a test with its OSes.
- 🟡 **Clarity**: CI change definition overlaps with the epic's gate change and becomes circular
  **Location**: Requirements: Removed or renamed by ordinary work
  "Or a gate" makes any test removal a CI change and is not recognisable from paths.
- 🟡 **Clarity**: Lane-count comparison across pull-request and main runs is ambiguous
  **Location**: Requirements: Lane counts
  Which runs, which baseline count and how absent lanes count are unstated.
- 🟡 **Clarity**: No source or supplier named for the removal and rename commits
  **Location**: Requirements: What the check reads
  Input channel, reachability meaning and rename handling are open.
- 🟡 **Clarity**: Unclear who extends the ledger's Gate change template
  **Location**: Dependencies / Drafting Notes
  Dependencies reads as PP-1015's work; Drafting Notes say this item's.
- 🟡 **Testability**: Baseline self-check criterion cannot pass as written for checks the baseline run never ran
  **Location**: Acceptance Criteria
  Not-run jobs and scheduled-workflow checks would be reported missing.
- 🟡 **Testability**: Lane-count oracle after mappings, renames and pipeline differences is unspecified
  **Location**: Requirements: Lane counts
  No formula or worked fixture.
- 🟡 **Testability**: Ledger template extension has no acceptance criterion
  **Location**: Requirements: What the check reads
  The format later gate changes write is not pinned; malformed entries unhandled.
- 🟡 **Testability**: Removal-commit rule can be met by any non-CI commit, and its input source is unstated
  **Location**: Requirements: Removed or renamed by ordinary work
  Nothing ties the commit to the test; classifier scope is not path-based.
- 🟡 **Dependency**: PP-1027 is not asked to provide lane counts and checks in machine-readable form
  **Location**: Dependencies
  PP-1027 promises only the tests machine-readably.
- 🟡 **Dependency**: Ledger template change overlaps PP-1015, which is still in progress
  **Location**: Dependencies
  Direction and owner unstated.

#### Minor

- 🔵 **Clarity**: Unclear how a non-test check is identified and accounted for by a gate change
  **Location**: Requirements: Checks
- 🔵 **Clarity**: Rules disagree on which runs count
  **Location**: Requirements: What the check decides
- 🔵 **Clarity**: Unclear whether the check reads records or copies, and whether it makes API requests
  **Location**: Requirements: How it is run
- 🔵 **Clarity**: Pronouns with more than one possible referent
  **Location**: Context / Requirements
- 🔵 **Completeness**: How the run set and removal commits are supplied is unstated
  **Location**: Requirements: What the check reads
- 🔵 **Completeness**: The ledger template extension this item owns is not specified
  **Location**: Requirements: What the check reads
- 🔵 **Completeness**: No Open Questions section despite unconfirmed interpretations
  **Location**: Open Questions
- 🔵 **Scope**: Scope boundary for scheduled and never-run inventory checks is unstated
  **Location**: Requirements: Checks
- 🔵 **Scope**: Summary describes a narrower scope than the Requirements
  **Location**: Summary
- 🔵 **Testability**: "No mapping supplied by hand" is an unverifiable negative property
  **Location**: Acceptance Criteria
- 🔵 **Testability**: API-request budget and offline behaviour have no criterion
  **Location**: Requirements: How it is run
- 🔵 **Testability**: Qualification and either-pipeline rules have no criteria
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Exit status asserted inconsistently across failure criteria
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: Building the check needs only PP-1027's format
  **Location**: Dependencies
- 🔵 **Dependency**: Saved run copies may be gone when needed; PP-1029 not mentioned
  **Location**: Requirements

#### Suggestions

- 🔵 **Clarity**: Terms defined only in other work items
  **Location**: Summary / Context
- 🔵 **Scope**: Consider sequencing commit classification and the full mapping after the core check
  **Location**: Requirements: Removed or renamed by ordinary work
- 🔵 **Testability**: Full-mapping JSON document has no defined shape
  **Location**: Acceptance Criteria
- 🔵 **Dependency**: Commit reachability needs a local history containing the runs' commits
  **Location**: Requirements

### Strengths

- ✅ Requirements split into reads, decides and how it is run, with a
  bold-labelled rule per decision category and a matching criterion.
- ✅ The user's dated decisions are recorded, and the blocking edges are
  reciprocal and match the epic's coverage ordering.
- ✅ The item reuses PP-1020's records and PP-1027's references, adding no
  new data gathering.
- ✅ The macOS rule and the ordinary-removal rule each have pass and
  failure criteria.
- ✅ Out of scope draws clear lines with PP-1027 and the gate-change items.

### Recommended Changes

1. **Define the baseline reference as per OS and use it throughout**
   (addresses: per-OS ambiguity).
2. **Define a CI change by paths alone** and name the input channel for
   removal commits; require the commit to follow the baseline commit
   (addresses: CI change circularity, removal-commit channel).
3. **Give the lane-count formula with a worked criterion**, per pipeline
   and qualifying runs only (addresses: lane-count findings).
4. **Specify the extended Gate change template, its owner and its
   criteria** (addresses: template findings, PP-1015 overlap).
5. **Treat not-run and scheduled checks explicitly**, match checks by
   task and OS rather than job (addresses: self-check criterion, scope
   boundary, check identity).
6. **Record PP-1027's machine-readable needs and PP-1029** in
   Dependencies, add offline and exit-status criteria, widen the Summary
   and add Open Questions (addresses: remaining minors).

## Per-Lens Results

### Clarity

**Summary**: Precise, traceable writing, but the reference unit, the CI
change definition, lane-count comparison, the removal-commit supplier and
the template owner each allow more than one reading.

**Findings**: five major (reference unit, CI change, lane counts, removal
commits, template owner), four minor (check identity, qualifying runs,
records vs copies, pronouns), one suggestion (terms defined elsewhere).

### Completeness

**Summary**: Well-populated story; gaps are the input channel for the run
set and commits, the undefined template extension and the missing Open
Questions section.

**Findings**: three minor.

### Dependency

**Summary**: Blocking edges are correct and reciprocal; PP-1027's
machine-readable output, the PP-1015 template overlap, format-only
blocking, PP-1029 and local history are not captured.

**Findings**: two major, two minor, one suggestion.

### Scope

**Summary**: One coherent unit; the not-run and scheduled check boundary
is unstated and the Summary is narrower than the Requirements.

**Findings**: two minor, one suggestion.

### Testability

**Summary**: Most criteria are concrete; the self-check criterion, the
lane-count oracle, the template extension and the removal-commit rule
lack verifiable criteria.

**Findings**: four major, four minor, one suggestion.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: Reference per OS or set of OSes — Resolved (a reference is one test on one OS)
- 🟡 **Clarity**: CI change circular — Resolved (defined by paths alone)
- 🟡 **Clarity / Testability**: Lane-count comparison and oracle — Partially resolved (formula and worked criterion added; renames and pipeline-only gate changes still open)
- 🟡 **Clarity / Testability**: Removal commit supplier — Partially resolved (arguments named; removal vs rename indistinguishable)
- 🟡 **Clarity / Dependency**: Template owner and PP-1015 overlap — Resolved
- 🟡 **Testability**: Self-check criterion unpassable — Partially resolved (not-run checks handled; scheduled-run qualification undefined)
- 🟡 **Testability**: Template has no criterion — Partially resolved (criterion added; fields unnamed)
- 🟡 **Dependency**: PP-1027 machine-readable data — Still present (recorded in Dependencies; PP-1027 not yet amended)
- 🔵 Minor findings from pass 1 — Resolved

### New Issues Introduced
- 🟡 **Clarity / Completeness / Testability**: Named commits do not say whether they removed or renamed a test, yet the lane-count rule treats them differently.
- 🟡 **Clarity**: Gate changes that affect one pipeline only (PP-1018, PP-1031) have no way to adjust the expected count.
- 🟡 **Clarity / Testability**: Summary's "pull requests or `main`" conflicts with the per-pipeline check rule; AC1's run set may not satisfy it.
- 🟡 **Testability**: Scheduled-workflow run qualification undefined; the tool never qualifies a run with no required-checks gate.
- 🟡 **Testability**: No outcome for readings the tool records as not reported.
- 🔵 Several minors: same-lane rewrite arithmetic, "every replacement the entry names", root-relative paths, terms undefined, fixture injection, unnamed template fields, uncovered rules, PP-1029 scope, gh login, other consumers.

### Assessment
Edits made: `--removed`/`--renamed` arguments; rules for readings not reported; checks judged across either pipeline; scheduled runs counted by job completion; template fields named, with pipeline-scoped removals and a "Lanes removed from a pipeline" field; lane formula restated with a worked criterion covering every adjustment; fixture paths; offline and JSON `schema_version` criteria; terms defined; PP-1029, `gh` and the consumers recorded. The PP-1027 machine-readable gap needs PP-1027 amended, which this item cannot do itself.

## Re-Review (Pass 3) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Completeness / Clarity / Testability**: Removal vs rename indistinguishable — Resolved (`--removed` / `--renamed`)
- 🟡 **Clarity**: Pipeline-only gate changes — Partially resolved (pipeline-scoped removals added; "some runs" effect undefined)
- 🟡 **Clarity / Testability**: Checks per pipeline vs either — Resolved (either pipeline)
- 🟡 **Testability**: Scheduled-run qualification — Resolved (counted by job completion)
- 🟡 **Testability**: Readings not reported — Resolved in Requirements; criteria partial
- 🟡 **Scope / Dependency / Completeness**: PP-1027 machine-readable data — Still present (needs PP-1027 amended)

### New Issues Introduced
- 🟡 **Testability**: AC1's pull-request run predates the baseline commit, so its lane counts can fall legitimately.
- 🟡 **Testability**: No criterion for a removal limited to one pipeline, or for job-agnostic check matching.
- 🟡 **Clarity**: "Lanes removed from a pipeline ... on some runs" has no defined effect.
- 🔵 Minors: check granularity, stratum note, reachability against counted runs, macOS rule vs per-pipeline removal, AC wording, merge-commit paths, accounting values, task name, template item syntax, other users, PP-1015 hand-off, PP-1029 date, identity contract.

### Assessment
Edits made: only runs containing the baseline commit count; AC1 restricted to the baseline `main` run and the scheduled run; `every run` / `some runs` marking with defined effect; check matched at the record's task level; reachability against counted runs, first-parent paths; macOS rule defers to per-pipeline removal; new criteria for per-pipeline removal, job-agnostic checks, not-reported counts and jobs, scheduled runs, distinct replacements; task named `measure:check-coverage` with `--mapping` / `--json` and accounting kinds listed; PP-1027 amendment moved to Open Questions with its owner.

## Re-Review (Pass 4) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: AC1's pull-request run predates the baseline — Resolved for pipelines; scheduled run's commit still in question
- 🟡 **Testability**: Per-pipeline removal and job-agnostic checks untested — Resolved
- 🟡 **Clarity**: "some runs" effect — Resolved
- 🟡 **Scope / Dependency**: PP-1027 amendment — Captured as an owned open question; scope and dependency now rate it minor

### New Issues Introduced
- 🟡 **Clarity**: Check removal from one pipeline treated differently from reference removal.
- 🟡 **Clarity**: Accounting kinds omit moved checks and partial removals.
- 🟡 **Clarity**: Whether proposed ledger entries count as approved is unstated.
- 🟡 **Testability**: The baseline scheduled run may not contain the baseline commit.
- 🟡 **Testability**: No fixture criterion shows a fully accounted set exits 0.
- 🔵 Minors: "counted run" senses, check-matching wording, "workflow" senses, whose plan, CI-path boundaries, template example parsing, uncovered edge rules, exit-code list, PP-1027 fallback, PP-1015 hand-off, broader tool contract, References, Summary length.

### Assessment
Edits made: partial check removals follow the reference rule; "moved by a gate change" added and partial removals reported as still runs; the check applies every entry of the ledger it is given, with proposed entries shown from the pull request's ledger; counted pipeline and counted scheduled runs defined separately, the containment rule applying to pipeline runs; a fixture exit-0 criterion; CI-path boundary, merge-commit, template-example and edge-rule criteria; exit-code list; PP-1027 fallback and PP-1015 hand-off in Open Questions; broader tool contract; Summary split into three rules.

## Re-Review (Pass 5) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: Partial check removal, accounting kinds, proposed ledger entries — Resolved
- 🟡 **Testability**: Scheduled run's commit, fixture exit-0 criterion — Resolved
- 🔵 Pass-4 minors — Resolved

### New Issues Introduced
- 🟡 **Clarity**: Moved check with several destinations: any or every.
- 🟡 **Clarity**: Lane-count example does not say which pipeline the removal applies to.
- 🟡 **Dependency**: The PP-1027 fallback has no owner.
- 🟡 **Dependency**: A single scheduled workflow is assumed, though PP-1024 and PP-1022 may add another.
- 🔵 Minors: per-check scheduled counting, `--json` contents, qualification source, Summary check wording, macOS and ordinary removals, not-reported lanes and step commands, criteria preamble, operator, exit-code criterion, moves to another OS, online fetch, commits absent locally, later gate changes, PP-1035/PP-1040, hand-off to gate-change items, template syntax in the ledger, first-merge sequencing.

### Assessment
Edits made: a moved check must be found at every destination; scheduled workflows named by file; the PP-1027 fallback owned by the coordinator, reopening PP-1027, with its log-window deadline; counting of scheduled runs per check; `--json` contents defined; qualification taken from the tool's record; operator named; template syntax stated in the ledger and delivered as this item's first merge; new criteria for exit codes, moves across OS, partial scheduled runs, absent commits and online fetching; later gate changes and PP-1035/PP-1040 recorded. The lane-count example's removals are entries removing from every pipeline (see re-review).

## Re-Review (Pass 6) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: Moved check destinations; lane-count example pipeline — Resolved
- 🟡 **Dependency**: PP-1027 fallback owner; single scheduled workflow — Resolved
- 🔵 Pass-5 minors — Resolved

### New Issues Introduced
- 🟡 **Clarity**: "The check" names both the tool and a baseline check.
- 🟡 **Clarity**: Replacements cannot be scoped to a pipeline, though the lane-count rule implies it.
- 🟡 **Testability**: The real-baseline criterion's run set and baseline counts are not pinned.
- 🟡 **Dependency**: The stage loops are said to be blocked, but nothing records it.
- 🔵 Minors: "reported" overloaded, coordinator undefined, held-commit assumption, "contains" vs "reachable", replacements across runs, not-reported lanes and step commands, `--json` alone, `every run` lanes, changed step commands, scheduled runs before the baseline, request count, partial-removal mapping, PP-1029 scope, record extenders, JSON contents, template syntax, sizing.

### Assessment
Edits made: the tool is "the coverage check" throughout; replacements carry their pipelines; the first criterion names its runs, a scheduled run containing the baseline commit and a pull-request run based on it; the baseline count is the baseline `main` run's; scheduled runs must contain the baseline commit; "contains" defined; the stage loops' gate changes, PP-1029's scope and the record extenders routed to the coordinator, who is defined; held commits moved into Requirements; new criteria for not-reported lanes and step commands, older scheduled runs, `every run` lanes, changed step commands, `--json` alone, partial-removal mapping and an exact request count.

## Re-Review (Pass 7) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Clarity**: "The check" overloaded — Partially resolved (renamed; two hits pointed at the tool where a baseline check was meant, now fixed)
- 🟡 **Clarity**: Pipeline-scoped replacements — Resolved
- 🟡 **Testability**: Real-baseline run set — Resolved
- 🟡 **Dependency**: Stage loops — Resolved (routed to the coordinator)

### New Issues Introduced
- 🟡 **Completeness**: The PP-1027 format amendment has no resolution condition and PP-1027 does not show it as pending.
- 🟡 **Testability**: Pipeline-scoped and multi-replacement accounting untested; expected count undefined for lanes only pull requests ran; API-request criteria assume a copy layout the tool does not use.
- 🟡 **Dependency**: Counted pull-request runs need their head commits fetched locally.
- 🔵 Minors: coordination tasks mixed into Open Questions, first-merge milestone, fetch behaviour owned by PP-1020, PP-1027 description of this item, replacement addition per pipeline, "another" location, qualifying-run wording, dense prose, stage loop gloss, first criterion a smoke test, defaults and "not found" reason, accepted `--removed` in the example, template example from the committed ledger, purpose-made pull-request run, PP-1021/PP-1030, PP-1024 not a record extender, stage loops in `relates_to`.

### Assessment
Edits made: one open question left (PP-1027's format, with its resolution condition, the pull-request-only lane data and the description update) and the cross-item notes moved to a "Coordination actions" list; pull-request heads fetched by the operator; pull-request-only lanes take their count from a baseline pull-request run; criteria for pipeline-scoped and multi-replacement accounting; the API criterion restated in the tool's own terms; the first criterion marked as a smoke test of real data that also covers defaults; the template example read from the committed ledger; record extenders corrected to PP-1018; stage loops added to `relates_to`.

## Re-Review (Pass 8) — 2026-12-21

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Completeness**: PP-1027 amendment resolution condition — Resolved
- 🟡 **Testability**: Pipeline-scoped and multi-replacement accounting, pull-request-only lanes, API criteria — Resolved
- 🟡 **Dependency**: Pull-request head commits — Resolved
- 🟡 **Clarity**: Wrong "coverage check" references — Resolved

### New Issues Introduced
- 🟡 **Clarity**: The macOS rule and criterion drop the pipeline qualifier.
- 🟡 **Testability**: Which of the record's two lane counts is compared.
- 🟡 **Dependency**: The PP-1027 amendment is missing from the Coordination actions.
- 🔵 Minors: lane removals and references, "baseline pull-request run" undefined, two unblock triggers, partial replacement in the mapping, "accepted" vs "accounted for", scheduled-run listing, who enforces CI changes, provisional copies, accounting precedence, template example strength, "every kind" list, unreported scheduled job completion, PP-1024 split, PP-1020 done, PP-1021/PP-1030 ordering, `--json` consumer, sizing.

### Assessment
Edits made: the macOS rule and criterion defer to the per-pipeline rules; the lane count is the record's `count`, with runner disagreement surfacing as identities not reported; PP-1027, PP-1024's split and PP-1021/PP-1030's ordering added to the Coordination actions; lane removals stated not to account for references; "baseline pull-request run" defined; one unblock trigger; partial replacements map as still runs; "accounted for" used throughout; scheduled runs listed apart once; CI-change enforcement split between the check and the author; PP-1020 marked done.

## Re-Review (Pass 9) — 2026-12-21

**Verdict:** COMMENT

Lenses re-run: clarity, testability, dependency. Completeness and scope had only minor findings at pass 8.

### Previously Identified Issues
- 🟡 **Clarity**: The macOS rule drops the pipeline qualifier — Resolved
- 🟡 **Testability**: Which lane count is compared — Resolved
- 🟡 **Dependency**: PP-1027 missing from the Coordination actions — Resolved

### New Issues Introduced
- 🟡 **Clarity**: A reference replaced in one pipeline only, whose replacement is not found but which still runs elsewhere, got different verdicts from two rules — fixed after this pass: it is missing, naming the replacement, and a found partial replacement maps as replaced by a gate change.
- 🔵 Minors, fixed after this pass: the lane count definition (now the runner's count, else the number of identities), the gate-change definition excluding ordinary removals, the copies root as an input, "the gates" removed from the CI-change gloss, PP-1049 named among PP-1027's non-improvement children, and a first-merge Blocks line.
- 🔵 Minors left for the plan: job-level not-reported reasons, scheduled runs never counting for references, a lane removal without reference entries, the template's syntax before the parser lands, the first criterion's timing, overlapping accountings, unreported scheduled job completion, and the first criterion's long Given clause.

### Assessment
The work item is ready for planning. The one open question, PP-1027's machine-readable format, is owned by the coordinator, with a resolution condition and a fallback.
