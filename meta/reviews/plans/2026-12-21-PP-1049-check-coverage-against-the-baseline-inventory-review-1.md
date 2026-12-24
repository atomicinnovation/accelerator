---
type: "plan-review"
id: "2026-12-21-PP-1049-check-coverage-against-the-baseline-inventory-review-1"
title: "Plan Review: Check Coverage Against the Baseline Inventory Implementation Plan"
date: "2026-12-21T12:13:04+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-21-PP-1049-check-coverage-against-the-baseline-inventory"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "correctness", "test-coverage", "code-quality", "usability", "standards"]
review_number: 1
review_pass: 3
tags: ["build-system", "measurement", "coverage"]
last_updated: "2026-12-21T12:20:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Check Coverage Against the Baseline Inventory Implementation Plan

**Verdict:** REVISE

Before this pass the coordinator's decisions were applied to the plan:
the old Phase 2 (ancestry on the history adapters) was cut and became a
Dependencies requirement on PP-1051's Phase 3, the source-run reasoning
was recorded in D4, and the one-leg fallback became the named
`sole_leg_count`. The plan's pure-core / thin-shell split, enforced
import rules and per-criterion red tests drew praise from every lens.
The gaps were at the seams: one class of source runs (other inventory
runs holding checks) was missing and breaks AC1, ancestry could be
asked about commits not held, `RunsShown` had no home, and gate-change
scope resolution was set to be written in several places.

### Cross-Cutting Themes

- **Source runs incomplete** (correctness, test-coverage) — the
  inventory's other `runs` that hold checks the check source lacks were
  not counted, so AC1 would fail on the real baseline.
- **RunsShown has no home** (architecture, code-quality, standards) —
  the D4 restriction rule had no single owner or test.
- **Gate-change scope resolved in several judgements** (architecture,
  code-quality) — references, lane counts and checks would each derive
  the same scopes.
- **Shared vocabulary in references.py** (architecture, code-quality,
  standards) — `Accounting`/`Sighting` made checks depend on
  references.
- **Template copyability** (standards, usability, correctness) — the
  placeholder after a list field's colon must be removed, which the
  ledger instruction did not say; the lane placeholder lacked
  `everywhere`.

### Tradeoff Analysis

- **Typed outcomes vs plan size**: code-quality asked for per-outcome
  judgement variants and typed reasons. That is a substantial redesign
  of every judgement and the document schema; declined in favour of
  the named `ReplacementSighting` type and recorded as an open minor.

### Findings

#### Major

- 🟡 **Correctness / Test Coverage**: Runs the inventory lists a check with are dropped from the source runs
  **Location**: D4; Phase 3 RunStandings
- 🟡 **Correctness**: Ancestry probes against commits that are not held refuse the whole check
  **Location**: Phase 4 judge_named_commits
- 🟡 **Architecture**: Upstream PP-1051 plan still specifies separate ancestry adapters
  **Location**: Dependencies; D7
- 🟡 **Architecture / Code Quality**: RunsShown has no defined home, constructor or owner
  **Location**: Phase 4 references.py
- 🟡 **Architecture / Code Quality**: Gate-change scope resolution duplicated across judgements
  **Location**: Phases 4-6
- 🟡 **Code Quality**: Judgement records are flat bags whose fields only apply to some accountings
  **Location**: Phases 4, 6
- 🟡 **Code Quality**: Reasons are prose strings; acceptance is bool plus optional reason
  **Location**: Phases 3-4
- 🟡 **Test Coverage**: No test shows each exit-1 condition on its own
  **Location**: Phase 6 Coverage.holds
- 🟡 **Usability**: An empty run set is judged instead of refused
  **Location**: Phase 8
- 🟡 **Usability**: The report has no tally
  **Location**: Phase 7
- 🟡 **Usability**: No notice when the set has no counted run of a pipeline
  **Location**: D4
- 🟡 **Usability**: "Does not hold its commit" gives no SHA or remedy
  **Location**: D4; Phase 3
- 🟡 **Standards**: Gate change template is not copyable as written
  **Location**: Phase 1

#### Minor

- 🔵 **Correctness**: Source runs compared against counts raised by replacements (Phase 5)
- 🔵 **Correctness**: D5's count rule contradicts its own test for lanes cut short (D5)
- 🔵 **Correctness**: Several legs with identities not reported are fallen, contrary to the work item (D5)
- 🔵 **Correctness**: D4 scheduled-run wording counts whole runs, not per check (D4)
- 🔵 **Correctness**: `main.yml` accepted as a scheduled-workflow place (Phase 2)
- 🔵 **Correctness**: Lane placeholder omits `everywhere` (Phase 1)
- 🔵 **Test Coverage**: Completion rule for the runtime-pin-guard source run untested (Phase 3)
- 🔵 **Test Coverage**: No scheduled workflow other than runtime-pin-guard.yml tested (Phase 6)
- 🔵 **Test Coverage**: A check not run in only some places untested (Phase 6)
- 🔵 **Test Coverage**: `--mapping --json` findings not compared (Phase 7)
- 🔵 **Test Coverage**: Golden reports need a fixed order (Phase 7)
- 🔵 **Architecture**: Readable-job filter couples to PP-1051's refusal set (D5)
- 🔵 **Architecture**: Run classification entangled with check expectations (Phase 3)
- 🔵 **Architecture**: Pipelines hard-wired to main.yml (D3)
- 🔵 **Code Quality**: `completed_jobs_only` flag encodes the run kind (Phase 3)
- 🔵 **Code Quality**: `live_history` copies `history_of`'s selection (Phase 2)
- 🔵 **Code Quality**: `UnreadRun` repeats `UnreadableRun` with a bare string (Phase 6)
- 🔵 **Standards**: mise description omits the network/auth suffix (Phase 8)
- 🔵 **Standards**: README subsection placement captures "Pinned gh" (Phase 8)
- 🔵 **Standards**: `history.py` names the port, inverting build_measurement's meaning (layout)
- 🔵 **Standards**: Task sketch lines over 80 columns (Phase 8)
- 🔵 **Usability**: Malformed-entry messages should quote the item (D2)
- 🔵 **Usability**: Reference text holds `|`, so examples need quoting (Phase 8)

#### Suggestions

- 🔵 **Usability**: Fetch only the named pull requests' heads (README)
- 🔵 **Architecture**: Share the read-each-run loop with check_ci_accuracy
- 🔵 **Architecture**: Renderers need the input paths
- 🔵 **Correctness**: Pin the outcome of a rejected named commit whose reference still runs
- 🔵 **Code Quality**: Shared test helpers keep underscore names

### Strengths

- ✅ Pure judgement over a narrow `CommitHistory` port, with I/O only in
  the task body and `wiring.py`, guarded by an import-rule test.
- ✅ The inventory is consumed only through PP-1051's shared module.
- ✅ Malformed entries and unreadable runs are findings, not aborts;
  refusals end in a remedy and flow through `counted_refusals()`.
- ✅ `expected_count` is set arithmetic, so double-mapped identities and
  overlapping removals count once; the worked example catches a
  wrongly subtracted rename.
- ✅ Named-commit tests over real jj and git repositories cover merges'
  first-parent and second-parent cases and the `cli/` path boundaries.
- ✅ The template example is parsed by the real parser at test time.
- ✅ Task conventions (flags, help strings, fences, RecordModel document)
  follow the sibling CI timing tasks.

### Recommended Changes (applied)

1. Count every run of the inventory's `runs` for its pipeline's checks
   (D4, `RunStandings.check_runs`, tests in Phases 3 and 6).
2. Ask ancestry only about held commits; not-held reason names the SHA
   and the README fetch (D4, Phases 3-4 tests).
3. Define `RunsShown` and `runs_shown` in `observations.py` with its own
   test; move `Sighting` there and `Accounting` to `accounting.py`.
4. Give `GateChangeLedger` scope queries and route the three judgements
   through them; items carry their entry.
5. Parametrised `holds` tests per exit condition.
6. Refuse an empty run set (`NoRunsNamedError`); add a tally to
   `Coverage: lost`; "no counted run of <place> in the set" reason.
7. Ledger instruction says to replace the placeholder with nothing or
   `none` and keep items on one line; lane placeholder gains
   `everywhere`.
8. Minors: D5 checks leg counts first and records the multi-leg
   divergence; source-only runs compared with the baseline count; D4
   per-check scheduled wording; `main.yml` refused as a scheduled
   workflow; malformed findings quote the item; extra tests (other
   scheduled workflow, partial not-run marker, runtime-pin-guard
   completion, mapping-json parity, ordering, readable-job invariant);
   `what_run_shows` takes the classified run; `ReplacementSighting`;
   renames to `commit_history.py`/`history_refusals.py`; public helper
   names; mise suffix; README placement and quoted example; wrapped
   sketch lines; `CoverageSources` for the header.

Declined or deferred: typed outcome variants and typed reasons
(substantial redesign, open minor); upstream PP-1051 alignment (a
coordinator action, carried by Dependencies); pipelines hard-wired to
`main.yml` (speculative); shared read loop and `UnreadRun` (small
duplication); `live_history` selection reuse; narrower fetch (README
detail); moving `expected_scheduled_checks` out of `run_standings`.

## Per-Lens Results

### Architecture

**Summary**: Clear functional core and imperative shell; structural
risks at the seams — upstream ancestry contract, `RunsShown`'s home,
duplicated scope resolution.

**Findings**: majors — upstream PP-1051 plan still specifies separate
adapters (Dependencies/D7); `RunsShown` has no home (Phase 4);
per-pipeline gate-change effects resolved twice (Phases 4-5). Minors —
shared vocabulary in references.py; readable-job filter couples to
PP-1051's refusal set; run classification entangled with check
expectations; pipelines hard-wired to main.yml. Suggestions — share the
read loop with check_ci_accuracy; renderers need input paths.

### Correctness

**Summary**: Rules mostly match the work item; four real gaps.

**Findings**: majors — other inventory runs holding checks dropped
(D4); ancestry probes on commits not held refuse the check (Phase 4).
Minors — source runs vs raised expected counts; D5 cut-short ordering;
several legs fallen contrary to the work item; D4 whole-run wording;
`main.yml` as a scheduled place; lane placeholder lacks `everywhere`.
Suggestion — rejected named commit whose reference still runs.

### Test Coverage

**Summary**: Strong per-criterion red tests; gaps where pieces combine.

**Findings**: majors — no per-condition exit test; other inventory runs
never tested as sources. Minors — runtime-pin-guard completion; other
scheduled workflows; partial not-run markers; mapping-json findings;
golden ordering.

### Code Quality

**Summary**: Focused modules and pure judgements; result modelling is
the maintenance risk.

**Findings**: majors — flat judgement records; prose reasons and
bool+reason acceptance; scope resolution in four functions. Minors —
`RunsShown` shape; `completed_jobs_only` flag; `live_history`
duplication; `UnreadRun`; `Accounting` placement. Suggestion —
underscore helper names.

### Usability

**Summary**: Command line matches its siblings; first-run and failure
experience weak.

**Findings**: majors — empty run set judged; no tally; no notice of a
pipeline with no counted run; not-held reason lacks SHA and remedy.
Minors — template copy breaks its own rule; quote the malformed item;
`|` needs quoting. Suggestion — narrower PR-head fetch.

### Standards

**Summary**: Follows build-system conventions closely; small
departures.

**Findings**: major — template not copyable and departs from placeholder
style. Minors — mise description suffix; README placement; history.py
naming; shared vocabulary placement; sketch line widths.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-21

**Verdict:** REVISE

Lenses: correctness, architecture (with code-quality), test-coverage
(with usability and standards).

### Previously Identified Issues

- 🟡 **Correctness / Test Coverage**: Other inventory runs dropped from source runs — Resolved
- 🟡 **Correctness**: Ancestry probes on commits not held — Resolved
- 🟡 **Architecture**: Upstream PP-1051 plan specifies separate adapters — Still present (coordinator action)
- 🟡 **Architecture / Code Quality**: RunsShown has no home — Resolved (queries then lacked tests; fixed in pass 2 edits)
- 🟡 **Architecture / Code Quality**: Scope resolution duplicated — Partially resolved (judgements still fold item scopes into sets; open minor)
- 🟡 **Code Quality**: Flat judgement records; prose reasons — Still present (declined, open minor)
- 🟡 **Test Coverage**: No per-condition exit test — Resolved
- 🟡 **Usability**: empty run set, tally, no-counted-run notice, not-held remedy — Resolved
- 🟡 **Standards**: Template copyability — Resolved
- 🔵 Pass-1 minors applied — Resolved, except the scheduled-run wording in Phase 6 (fixed in pass 2 edits)

### New Issues Introduced

- 🟡 **Correctness**: Reference residual started from both pipelines, not the lane's baseline pipelines — fixed with `baseline_pipelines`
- 🟡 **Architecture**: Scheduled-run check derivation needed by both runs.py and observations.py — moved into `runs_shown`
- 🟡 **Test Coverage**: RunsShown queries untested in Phase 3; counted-and-source overlap untested; judge_coverage composition untested — tests added
- 🔵 Baseline main run compared with adjusted counts; duplicate runs in RunsShown; jobs with lanes not reported read as lanes not run; `lane_counts` bool pair; `judge_checks` took both views; CoverageSources and default-path homes; tally fixture; places tests; expected_scheduled_checks test; ledger query filtering; malformed-quote wording; document parity; task test placement; remedy assertions — all applied

### Assessment

Pass-2 edits applied; pass 3 checks them.

## Re-Review (Pass 3) — 2026-12-21

**Verdict:** COMMENT

Lenses: correctness, test-coverage (with architecture).

### Previously Identified Issues

- 🟡 **Correctness**: Reference residual from both pipelines — Resolved
- 🟡 **Architecture**: Scheduled-run check derivation in two modules — Resolved
- 🟡 **Test Coverage**: RunsShown queries, counted-and-source overlap, judge_coverage composition — Resolved
- 🔵 Pass-2 minors — Resolved

### New Issues Introduced (all fixed after pass 3)

- 🟡 **Correctness / Test Coverage**: `Coverage` had no field for the checks a partly completed scheduled run does not count for — added `Coverage.checks_not_counted`; `test_checks.py` asserts through `runs_shown(...).checks_not_counted`
- 🟡 **Correctness**: `ComparedRun` lost which lanes a source run answers for, so a check-only source run could make every lane fallen at 0 — added `answers_for`, with a test
- 🔵 **Correctness**: the unreported-lanes rule ignored `every run` removals and `ran_only_in` — exempted
- 🔵 **Test Coverage**: `parse_coverage_document` undeclared — declared; the reason for a pipeline with only another lane's source run — pinned; malformed and unread composition — tested

### Open minors (recorded after the final pass)

- 🔵 **Code Quality**: judgement records are flat, reasons are prose and named-commit acceptance is bool plus reason — declined as a substantial redesign
- 🔵 **Architecture**: each judgement still folds the ledger's item scopes into sets itself; set-valued scope queries would remove the last duplication
- 🔵 **Architecture**: PP-1051's plan (D18, Phase 3) still specifies separate `GitAncestry`/`JjAncestry` adapters; the coordinator must apply this plan's Dependencies requirement to it
- 🔵 **Architecture**: pipelines are recognised only as `main.yml` runs; `UnreadRun` and the read loop duplicate `check_ci_accuracy`'s; `live_history` repeats `history_of`'s selection

### Assessment

After three passes every critical and major finding that closed a real
gap is addressed in the plan. The last fixes were applied without a
fourth pass, per the three-pass limit. The remaining items are minors.
