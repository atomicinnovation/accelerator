---
type: "plan-review"
id: "2026-12-21-PP-1027-record-the-ci-baseline-inventory-review-1"
title: "Plan Review: Record the CI Baseline Inventory Implementation Plan"
date: "2026-12-21T14:08:38+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-21-PP-1027-record-the-ci-baseline-inventory"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "safety", "usability", "standards"]
review_number: 1
review_pass: 7
tags: ["build-system", "ci", "measurement", "ci-timing", "baseline-inventory"]
last_updated: "2026-12-22T00:39:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Record the CI Baseline Inventory Implementation Plan

**Verdict:** REVISE

The plan's design is sound. Every GitHub answer is saved verbatim in one
read-only copies root, the generator checks it offline, the tool's
qualification and the inventory JSON shape are left alone, and every
refusal is a named error with a remedy. The operator procedure in
Phases 2–3 does not work as written, though. The read log drops every
non-fetch read. Phase 2 seals the root that Phase 3 must write into.
`sh -c` sees unexported variables, and `cp -R` builds the wrong layout.
Each of these pushes the operator towards an ad hoc `chmod` over the
evidence copies. On the generator side, the budget sweep can miss the
busiest hour. The runner-label check misses matrix labels. Several
staleness bounds (children checked, the overlap horizon, listing
re-runs) are loose. Most new refusals are never exercised through the
task.

### Cross-Cutting Themes

- **The operator shell procedure is broken and not fail-closed**
  (flagged by: correctness, safety, usability, code-quality,
  architecture). The jq `select` drops log lines. The root is sealed
  before it is written. Variables are not exported. `tee` hides `gh`
  failures. `cp -R` targets a missing directory. `status` is read-only in
  zsh. There is no `set -e` and no digest guard.
- **The read log and `ApiRead` disagree, and nothing checks the
  transcription** (flagged by: architecture, code-quality,
  test-coverage, usability). The two use different shapes and count
  vocabularies. The log sits outside the copies root, so it is neither
  preserved nor checked.
- **The budget sweep can miss the busiest window** (flagged by:
  correctness, test-coverage). Windows `[t−60, t]` anchored at end times
  miss a long read that straddles the boundary.
- **Runner-label comparison over raw `runs-on:`** (flagged by:
  correctness, test-coverage). Most macOS jobs take their label from
  `${{ matrix.os }}`.
- **The macOS CPU predicate is duplicated** (flagged by: architecture,
  code-quality). The cause is the "no change under `ci_timing/`"
  constraint.
- **Domain logic is placed in the wrong modules** (flagged by:
  architecture, code-quality). Overlap derivation sits in the renderer,
  workflow and label checks sit in `window.py`, and checks that need the
  baseline `main` run are placed before `derive_runs`.
- **Derived facts are recorded and then cross-checked, against D7**
  (flagged by: code-quality, usability). This applies to
  `patterns_searched`, experiment spans, `cut_off` and listing time.

### Tradeoff Analysis

- **Derive versus attest.** Deriving `cut_off` and the listing time
  removes duplication. Keeping them as operator-attested values that are
  cross-checked keeps a double entry over the two facts the index shows
  most prominently, and `cut_off` is already in PP-1051's v1. The
  recommendation: derive the patterns and the experiment spans, and keep
  `cut_off` and the listing time as attested and cross-checked. A
  decision entry records why.

### Findings

#### Critical

- 🔴 **Correctness, Usability**: jq `select` on an empty `fetched` drops
  the whole log line.
  **Location**: Phase 3, The read log.
  Every listing, pull-request and jobs-page read goes unlogged.
- 🔴 **Usability** (major for correctness and safety): Phase 2 seals the
  copies root, so every Phase 3 write fails.
  **Location**: Phase 2 and Phase 3 Steps 3–6.
  The operator is pushed to `chmod -R u+w` over the evidence copies.

#### Major

- 🟡 **Correctness, Safety, Usability**: `$BASELINE` and `$COPIES` are
  not exported to `sh -c`, and the `tee` pipeline hides `gh` failures.
  **Location**: Phase 3 Step 3.
- 🟡 **Safety**: Fetch, copy and seal carry on after a failed fetch, and
  `cp -R` produces the wrong layout.
  **Location**: Phase 3 Step 6.
- 🟡 **Usability**: `local status` fails in zsh.
  **Location**: Phase 3, The read log.
- 🟡 **Architecture, Code Quality, Usability**: The read log does not
  match `ApiRead`, and the log has two unreconciled sources of truth.
  **Location**: Phase 3 and Phase 7.
- 🟡 **Correctness, Test Coverage**: The budget windows `[t−60, t]` can
  miss the busiest window.
  **Location**: Phase 6, `api_budget.py`.
- 🟡 **Correctness, Test Coverage**: Runner labels are compared as raw
  `runs-on:` text, which misses matrix changes.
  **Location**: Phase 5.
- 🟡 **Correctness**: Children and the unmerged PP-1033 marker are
  checked before the cut-off and never re-checked.
  **Location**: Phase 3 Steps 1–2.
- 🟡 **Correctness**: Overlap accounting is bounded by the cut-off, but
  set runs run past it.
  **Location**: Phase 6.
- 🟡 **Safety**: The budget is enforced only afterwards, and a breach
  blocks recording for good.
  **Location**: Phase 3, Budget.
- 🟡 **Test Coverage**: Most new refusals have no task-level test.
  **Location**: Phases 5–6.
- 🟡 **Test Coverage**: The pull-request pattern tests do not pin
  escaping, word boundaries or the exemptions.
  **Location**: Phase 6.
- 🟡 **Test Coverage**: The overlap derivation has no boundary tests and
  no test of the "none" case.
  **Location**: Phase 4.
- 🟡 **Architecture**: Checks that need the baseline `main` run are
  placed before `derive_runs`.
  **Location**: Phase 5, `regeneration.py`.
- 🟡 **Architecture**: The overlap derivation and copy reading are in
  the index renderer.
  **Location**: Phase 4, `index_document.py`.
- 🟡 **Code Quality, Architecture**: The macOS CPU predicate is
  duplicated.
  **Location**: Phase 5, `baseline_qualification.py`.
- 🟡 **Code Quality**: v2 records derivable facts, against D7.
  **Location**: Phase 4.
- 🟡 **Usability**: The remedies are wrong for refusals that editing the
  choices cannot fix.
  **Location**: Checks table and Phase 7.
- 🟡 **Usability**: Fail-fast refusals that report only the first error
  slow down fixing a hand-written document.
  **Location**: Phase 4, `parse_choices`.

#### Minor

- 🔵 **Correctness**: Attempt accounting keys on run creation, which
  misses re-runs of older runs, and uses `run_started_at` for attempt 1.
- 🔵 **Correctness, Test Coverage**: Nothing checks that
  `window.opened_by` is the earliest run.
- 🔵 **Correctness**: The scheduled run is fetched before it is chosen.
- 🔵 **Correctness**: The rate-limit fallback has no "before" reading,
  and the `API requests:` match is anchored.
- 🔵 **Correctness**: A free-text `window_rule` lets a qualifying run be
  left out unchecked.
- 🔵 **Correctness**: The fixture must satisfy the new invariants.
- 🔵 **Correctness**: The Phase 7 diff criterion excludes the PP-1029
  edit.
- 🔵 **Safety**: The Phase 2 digest guard is advisory only.
- 🔵 **Safety**: A read can vanish from the log if `jq` fails, and the
  log is unprotected.
- 🔵 **Safety**: Provisional copies have a single location until
  PP-1029.
- 🔵 **Test Coverage**: Listing completeness is checked only by hand.
- 🔵 **Test Coverage**: The read-log transcription is unchecked.
- 🔵 **Test Coverage**: Boundary and missing-value cases for the window
  and the scheduled run are absent.
- 🔵 **Test Coverage**: The CPU rule is tested only with 5 CPUs.
- 🔵 **Code Quality**: `macos_jobs_off_three_cpus` also holds jobs whose
  count was not reported.
- 🔵 **Code Quality**: There are two span definitions.
- 🔵 **Code Quality, Architecture**: `window.py` holds checks that are
  not about the window.
- 🔵 **Code Quality, Standards**: `NonEmptyStr` is undefined, and an
  inline comment carries a constraint.
- 🔵 **Code Quality**: `OverlapKind` is a stale name.
- 🔵 **Architecture**: The saved-evidence readers duplicate
  `ci_timing`'s parsing.
- 🔵 **Architecture**: The evidence layout has no single definition.
- 🔵 **Standards**: Some error names use articles and verbs.
- 🔵 **Standards**: The README goes stale in Phases 4–5.
- 🔵 **Standards**: The jj commands do not do what the criteria say.
- 🔵 **Usability**: The operator hand-records derived values.
- 🔵 **Usability**: The hourly sums have no command.
- 🔵 **Usability**: `$SCRATCH` is undefined.

#### Suggestions

- 🔵 **Architecture**: Reconcile with the merged PP-1051 API before
  Phase 4, and refer to its decisions by title.
- 🔵 **Code Quality**: Put span ordering on `TimeSpan`, and use one
  `_refuse_*` per rule.
- 🔵 **Standards**: Reuse an existing discriminator name.
- 🔵 **Standards**: Update PP-1029's `last_updated`.
- 🔵 **Standards**: Define `OffThreeCpuJob`, drop the alias, and name
  `derived_runs.py`.
- 🔵 **Standards**: List the `recorded_choices.py` builder.
- 🔵 **Safety**: Give exact tamper-test commands.
- 🔵 **Test Coverage**: Test the reader error paths.
- 🔵 **Correctness**: Escape bracket patterns and add boundaries.
- 🔵 **Usability**: Add a separate stale-listing error.

### Strengths

- ✅ Every GitHub answer is saved verbatim beside the copies (D5, D6), so
  completeness, the scheduled run and the pull-request evidence can be
  checked offline and regenerated byte for byte.
- ✅ The stricter macOS rule lives only in the inventory path, and the
  `[inventory]` format digest stays fixed, which protects PP-1049.
- ✅ Discriminated merged and unmerged markers (D10) make an invalid
  containment impossible to represent.
- ✅ Each refusal is a named `CiTimingRefusedError` subclass ending in a
  remedy, as in PP-1051.
- ✅ The code references are accurate, and the evidence arithmetic
  (29+32+32+32+4 = 129) holds.
- ✅ The code itself ensures a non-default `--copies` root is never
  written or fetched into.
- ✅ Phases 4–6 put red before green, and the fixture's format digests
  act as golden tests.

### Recommended Changes

1. **Rewrite the operator procedure as one bash script, fail-closed**
   (addresses: the shell-procedure findings and the safety findings).
   Seal only the evidence run directories in Phase 2. Write explicit
   attempt targets with `mkdir -p`. Run under `set -euo pipefail`.
   Guard the digest and refuse to overwrite. Write to a temporary file
   and then move it. Take rate-limit snapshots and check the budget
   before each read. Seal the root at the end, and archive a backup.
2. **Log reads in `ApiRead` shape inside the copies root, and check the
   choices against the log** (addresses: the log and transcription
   findings).
3. **Fix the budget sweep to use windows `[e, e+60]`, with the
   counterexample and a brute-force property test.**
4. **Compare resolved runner labels per job instance, and also compare
   them with each set run's recorded runner labels.**
5. **Bound staleness.** Check the children and PP-1033 after the
   cut-off. Use the latest set completion as the overlap horizon and the
   listing bound. List re-runs and use the work item's attempt time.
6. **Add a verification stage after `derive_runs`.** Put the pure
   overlap derivation in `overlaps.py`, and give the workflow and label
   checks their own modules.
7. **Expose the CPU predicate publicly** without changing behaviour, and
   reuse it.
8. **Derive the patterns and the experiment spans.** Keep `cut_off` and
   the listing time as attested values and record why.
9. **Add a remedy class per refusal, one task test per refusal,
   boundary tests, pattern tests and reader error-path tests.**
10. **Make the naming, README, jj and frontmatter fixes.**

## Per-Lens Results

### Architecture

**Summary**: The split is clean and the PP-1049 contract is protected.
The weak points are where the new checks sit in PP-1051's pipeline.
Checks that need the baseline `main` run are placed before
`derive_runs`. The overlap derivation sits in the renderer. The read log
has two sources of truth. The evidence readers re-parse payloads that
`ci_timing` already models.

**Findings**: one major finding for each of the following: the check
placement, overlaps in the renderer, and the read log's two sources.
Minor: the parsing duplication, the duplicated CPU predicate,
`window.py` scope, and no single definition of the evidence layout.
Suggestion: reconcile with the merged PP-1051 API.

### Code Quality

**Summary**: The plan is maintainable and test-first, and it brings
domain types into the model. Its problems: derived facts are recorded
and then cross-checked, the log's shape does not match `ApiRead`, the
CPU rule is written twice, and some names no longer say what they hold.

**Findings**: Major: derived facts recorded against D7, the log
mismatch, and the CPU-rule duplication. Minor: not-reported jobs are
folded into "off three CPUs", there are two span rules, `window.py`
scope, the `NonEmptyStr` comment, and `OverlapKind`. Suggestion: a
validator on `TimeSpan`, and grouped cross-checks.

### Test Coverage

**Summary**: Red precedes green throughout, and each check has a unit
test. The gaps: few refusals are tested through the task, and the
boundary tests are too weak for the budget sweep, matrix labels, pattern
escaping and overlaps.

**Findings**: Major: task-level refusal coverage, the long-span budget
case, matrix runner labels, pattern tests and overlap tests. Minor:
listing `total_count`, the transcription check, window and
scheduled-run boundaries, and CPU counts 2, 4 and 5. Suggestion: reader
error paths.

### Correctness

**Summary**: The code references check out. The shell procedure has
definite bugs, the budget algorithm can miss windows, the runner-label
check is unresolved, and several staleness gaps exist.

**Findings**: Critical: the jq drop. Major: unexported variables, the
seal-before-write layout, the `tee` status, the budget windows, matrix
labels, children checked before the cut-off, and the overlap horizon.
Minor: attempt accounting, `opened_by`, the fetch order, rate-limit
"before" readings, free-text `window_rule`, the fixture invariants, and
the Phase 7 diff. Suggestion: pattern escaping.

### Safety

**Summary**: The design protects the evidence, and the code refuses to
write to a non-default root. The operator procedure turns recoverable
slips into an ad hoc `chmod` over the evidence.

**Findings**: Major: seal-before-write, fetch, copy and seal without
fail-closed, unexported variables and pipe status, and the budget
enforced only afterwards. Minor: the digest guard, a lost log line, and
a single location. Suggestion: tamper-test commands.

### Usability

**Summary**: The error conventions are good. The operator procedure
breaks on macOS zsh, transcription is a manual reshape, and fail-fast
refusals slow down fixing the choices.

**Findings**: Critical: seal-before-write and the jq drop. Major:
exports, zsh `status`, the log shape, remedies, and fail-fast refusals.
Minor: derived values, budget commands, and `$SCRATCH`. Suggestion: a
stale-listing error.

### Standards

**Summary**: The plan follows conventions closely: the error hierarchy,
the remedy suffix, the format-digest bumps and the mise forms.

**Findings**: Minor: the `NonEmptyStr` comment, error-name style, the
README going stale in Phases 4–5, and the jj commands. Suggestions: the
discriminator name, PP-1029's `last_updated`, the `OffThreeCpuJob` and
alias, and the `recorded_choices.py` builder.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-21

**Verdict:** REVISE

Lenses: architecture, code quality, test coverage, standards and
correctness.

### Previously Identified Issues

- 🔵 **Correctness, Test Coverage**: Nothing checks that
  `window.opened_by` is the earliest run — Still present
- 🔵 **Architecture**: The evidence layout has no single definition —
  Partially resolved
- 🟡 **Code Quality**: v2 records derivable facts, against D7 —
  Partially resolved
- 🟡 **Test Coverage**: Most new refusals have no task-level test —
  Partially resolved
- 🔵 **Test Coverage**: The read-log transcription is unchecked —
  Partially resolved
- 🔴 **Usability**: Phase 2 seals the copies root, so every Phase 3
  write fails — Partially resolved
- 🔵 **Correctness**: The rate-limit fallback has no "before" reading —
  Partially resolved
- Every other pass-1 finding — Resolved

### New Issues Introduced

- 🟡 **Architecture**: Phase 4 depends on Phase 6's evidence reader and
  layout — the overlap derivation and the fixture need the jobs-page
  reader, the `experiment-runs/` layout and the `saved_experiment_jobs`
  builder, which arrive only in Phase 6.
- 🟡 **Code Quality, Correctness**: `listing.taken_at` is attested but
  never cross-checked — one time cannot describe refreshed listings.
- 🟡 **Code Quality, Correctness**: Window-rule confirmation lacks inputs
  and is split over three modules — records carry no head branch, and
  `before-opening-marker` reads an ancestry the model does not require.
- 🟡 **Correctness**: The opened-by-is-earliest check can never fire —
  it looks only at accounted runs, and accounting starts at `opened_by`.
- 🟡 **Correctness**: Under `set -e`, a failure after a read returns
  exits before the read is logged.
- 🟡 **Correctness**: After `reopen`, a new attempt of a run already in
  the root cannot be saved, and the read is spent first.
- 🟡 **Correctness**: The rate-limit difference can under-count or go
  negative across the hourly reset.
- 🟡 **Correctness**: `gh api --output` is not a `gh api` flag, and the
  fallback wraps a single pull request in an array.
- 🔵 **Test Coverage**: Task-level cases are one per error, not one per
  check.
- 🔵 **Test Coverage**: The two new derived-runs refusals have no red
  unit tests.
- 🔵 **Test Coverage, Correctness**: Any read labelled `copy-manifest`
  is exempt from the read-log check.
- 🔵 **Architecture**: The verification stage is described as one stage
  but runs in two places.
- 🔵 **Code Quality**: A judged off-3-CPU job is held in two fields.
- 🔵 **Architecture**: Runner-label resolution relies on the private
  `WorkflowJobSpec._labels`.
- 🔵 **Test Coverage**: The fixture invariants miss the Phase 5–6 rules.
- 🔵 **Correctness**: GitHub caps a filtered run listing at 1,000
  results, so the `total_count` check could become impossible to pass.
- 🔵 **Correctness**: The intermediate-attempt rule can require an
  attempt after the cut-off that no window rule can leave out.
- 🔵 **Code Quality**: The remedy kind exists only as message text.

### Assessment

Pass 1's shell and budget findings are fixed, and the design holds. The
remaining work is in three places. The operator script still loses or
blocks reads on its failure paths, and uses a flag `gh api` lacks. Two
window checks cannot fire as written (the earliest opening run, and
window rules on runs with no ancestry or head branch). Phase 4 needs
code that Phase 6 introduces. The plan needs another iteration.

## Re-Review (Pass 3) — 2026-12-21

**Verdict:** REVISE

Lenses: architecture, code quality, test coverage, standards and
correctness.

### Previously Identified Issues

- 🟡 **Architecture**: Phase 4 depends on Phase 6's evidence reader and
  layout — Resolved
- 🟡 **Code Quality, Correctness**: `listing.taken_at` is never
  cross-checked — Resolved
- 🟡 **Code Quality, Correctness**: Window-rule confirmation lacks inputs
  and is split over three modules — Resolved
- 🟡 **Correctness**: The opened-by-is-earliest check can never fire —
  Partially resolved (an absent pull-request head commit is refused
  with a remedy that cannot work, and the range includes the opening
  run itself)
- 🟡 **Correctness**: A failure after a read exits before it is logged —
  Resolved
- 🟡 **Correctness**: A new attempt of a saved run cannot be saved after
  `reopen` — Resolved
- 🟡 **Correctness**: The rate-limit difference across the hourly reset —
  Partially resolved (a fallback count can still inflate past the
  budget)
- 🟡 **Correctness**: `gh api --output` is not a flag — Resolved
- 🔵 **Test Coverage**: Task-level cases are one per error — Partially
  resolved (cases sharing an error assert nothing unique)
- 🔵 **Test Coverage**: The two new derived-runs refusals lack red tests
  — Resolved
- 🔵 **Test Coverage, Correctness**: `copy-manifest` reads are exempt —
  Resolved
- 🔵 **Architecture**: The verification stage runs in two places —
  Partially resolved (no stated loader of the saved evidence)
- 🔵 **Code Quality**: A judged off-3-CPU job is held twice — Resolved
- 🔵 **Architecture**: Runner labels rely on the private `_labels` —
  Resolved
- 🔵 **Test Coverage**: The fixture invariants miss Phase 5–6 rules —
  Resolved
- 🔵 **Correctness**: The 1,000-result listing cap — Partially resolved
  (a reused slice name makes a file's read ambiguous)
- 🔵 **Correctness**: The intermediate-attempt rule — Partially resolved
  (a fetched attempt outside the window has no valid place in the
  choices)
- 🔵 **Code Quality**: The remedy kind exists only as text — Partially
  resolved (two places render it, and the base class name breaks N818)

### New Issues Introduced

- 🟡 **Correctness**: Recorded job labels never equal the raw text of
  the unresolved `runs-on` expression at `main.yml:210`, so every real
  set run would be refused.
- 🟡 **Correctness**: Nothing ties a pull-request run to its pull
  request, or requires one.
- 🟡 **Correctness**: A rate-limit fallback count can inflate past the
  budget and block the recording for good.
- 🟡 **Code Quality**: `RunOutsideWindowError` covers three checks with
  different meanings, a misrecorded cut-off among them.
- 🟡 **Standards**: `BaselineInventoryRefusal` breaks ruff N818, and
  `__str__` lacks `@override`.
- 🟡 **Architecture**: The set runs' job completion times have no single
  reader, and assembly would do I/O.
- 🟡 **Architecture**: No loader is named for the saved evidence.
- 🟡 **Architecture**: The read-log contract is fixed by an untested
  script before its reader exists.
- 🟡 **Test Coverage**: The operator script makes irreversible reads with
  no rehearsal.
- 🔵 **Code Quality**: A null `window_rule` encodes "does not qualify".
- 🔵 **Code Quality**: A listing's scope and dates are parsed from a
  free-text request with no renderer.
- 🔵 **Code Quality, Standards**: `listing_checks.py` mixes concerns, and
  "checks" and "listing" already mean other things in the package.
- 🔵 **Code Quality**: The macOS CPU kinds are filtered with no named set.
- 🔵 **Code Quality**: `log_read` does five things in one function.
- 🔵 **Standards**: Test builders reuse the readers' names;
  `ExperimentRun` clashes with `ci_experiment.ExperimentRun`; the budget
  names disagree with existing code; `Remedy` names two things; the
  `TestMeasureNamespaceDocs` file is unnamed.
- 🔵 **Architecture**: The baseline window has no domain value; the
  script hard-codes its baseline directory, which blocks a window reset.
- 🔵 **Correctness**: The `all` listing misses re-run experiment runs;
  an experiment span is undefined for an empty or unfinished page; the
  script's set-up and recovery paths can leave the operator stuck.
- 🔵 **Test Coverage**: Abutting slices, a run in several slices, the
  property test's generator, positive "fetched in a list" cases, the
  stage order, the committed choices' parse, and an inherited remedy.

### Assessment

The pass-2 fixes hold, and every reviewer credits the design: staged,
offline checks over verbatim evidence, one CPU predicate, and a checks
table that the task tests walk. The new majors are concrete. One check
would refuse every real run (the compound runner label). One gap lets a
pull request go unchecked. A few seams are unclear: where the evidence
is loaded, who reads the set runs' jobs, and who renders the remedy.
The operator script needs a rehearsal and a configurable baseline. All
are fixable within the design, and are fixed after this pass. Per the
coordinator's instruction, no fourth pass is run.

## Re-Review (Pass 4) — 2026-12-22

**Verdict:** REVISE

Lenses: architecture, code quality, test coverage, standards and
correctness.

### Previously Identified Issues

- 🟡 **Correctness**: Recorded job labels never equal the raw text of
  the compound `runs-on` at `main.yml:210` — Partially resolved
  (`labels_of` resolves it, but routing `os_of` through it breaks
  PP-1051's tests, and skipped jobs' empty labels are compared)
- 🟡 **Correctness**: Nothing ties a pull-request run to its pull
  request — Resolved
- 🟡 **Correctness**: A rate-limit fallback count can inflate past the
  budget — Resolved (accepted as D22)
- 🟡 **Code Quality**: `RunOutsideWindowError` covers three checks —
  Resolved
- 🟡 **Standards**: `BaselineInventoryRefusal` breaks N818, and
  `__str__` lacks `@override` — Resolved
- 🟡 **Architecture**: The set runs' job completion times have no single
  reader — Resolved
- 🟡 **Architecture**: No loader is named for the saved evidence —
  Resolved
- 🟡 **Architecture**: The read-log contract is fixed by an untested
  script — Resolved
- 🟡 **Test Coverage**: The operator script makes irreversible reads
  with no rehearsal — Partially resolved (the Phase 2 rehearsal ran
  before the Phase 3 steps it names existed)
- 🔵 **Code Quality**: A null `window_rule` encodes "does not qualify" —
  Resolved
- 🔵 **Code Quality**: A listing's scope and dates have no renderer —
  Resolved
- 🔵 **Code Quality, Standards**: `listing_checks.py` mixes concerns —
  Resolved
- 🔵 **Code Quality**: The macOS CPU kinds have no named set — Resolved
- 🔵 **Code Quality**: `log_read` does five things — Resolved
- 🔵 **Standards**: Builder names, `ExperimentRun`, budget names,
  `Remedy` — Resolved
- 🔵 **Architecture**: No baseline window value; a hard-coded baseline
  directory — Resolved
- 🔵 **Correctness**: The `all` listing, empty experiment spans,
  set-up and recovery paths — Partially resolved (a retried save could
  log a second succeeded read)
- 🔵 **Test Coverage**: Abutting slices, the property test, the stage
  order and related cases — Resolved

### New Issues Introduced

- 🟡 **Architecture, Code Quality**: Routing `os_of` through
  `labels_of` contradicts "`os_of` is unchanged" and breaks PP-1051's
  tests.
- 🟡 **Architecture, Correctness**: The recorded-label comparison would
  refuse every pull-request run, because skipped jobs carry empty labels
  and bare matrix names.
- 🟡 **Correctness**: A fetch found unneeded later, such as a
  superseded scheduled run, has no valid place in the choices, and a
  failed fetch must still be listed.
- 🟡 **Correctness** (minor for architecture): `first_improvement_merge`
  and PP-1033's standing are never checked against the saved pull
  requests.
- 🟡 **Test Coverage** (minor for code quality): The Phase 2 rehearsal
  exercises steps that only exist in Phase 3.
- 🟡 **Test Coverage**: `BaselineWindow.of` and the horizon end have no
  red tests; the horizon end has two names.
- 🔵 **Test Coverage**: The rehearsal skips several fail-closed
  branches, the budget gate among them.
- 🔵 **Test Coverage**: Phase 4–5 task cases would trip Phase 6's
  input-stage checks.
- 🔵 **Test Coverage**: Stage order is pinned only for the load stage.
- 🔵 **Test Coverage**: The five window-rule task cases do not assert
  the rule.
- 🔵 **Test Coverage**: No step replaces the contract fixture with real
  lines.
- 🔵 **Standards, Code Quality**: `refuse_superseded_scheduled_run`
  raises `NotLatestScheduledRunError`; `refuse_runs_of_another_workflow`
  raises `ForeignWorkflowRunError`.
- 🔵 **Standards**: "Window" names both the baseline window and the
  budget hour.
- 🔵 **Architecture**: PP-1051's `derive_runs`, `confirm_ancestry` and
  `_refuse_pull_requests_with_no_evidence` have no place in the order.
- 🔵 **Architecture, Code Quality**: The figures change is claimed but
  not planned.
- 🔵 **Code Quality**: `RunAttempt` has no mapping parse.
- 🔵 **Code Quality, Correctness**: A rejected answer is logged as
  succeeded, and a retry logs a second succeeded read.
- 🔵 **Code Quality**: A read can be spent while the read log is
  read-only.
- 🔵 **Code Quality**: Runs-stage checks take differing arguments, and
  `CopiedRuns` lacks the workflow texts.
- 🔵 **Code Quality**: `ci_timing` refusals reach the task with no kind.
- 🔵 **Correctness**: Contract fixes are not tied to merged markers.
- 🔵 **Correctness**: Contending-run checks are per run, not per
  attempt.
- 🔵 **Correctness**: `ImprovementNamedInPullRequestError` and
  `StaleCheckError` carry the wrong remedy kind.
- 🔵 **Standards**: Suggestion: name the marker union `MarkerMerge`,
  over `Merged` and `NotMerged`.
- 🔵 **Standards**: Suggestion: rename `read_log` to `read_api_reads`.
- 🔵 **Code Quality**: Suggestion: define `MACOS_CPU_KINDS` by the
  predicate's kinds, not by name prefix.

Counts: 0 critical, 6 major, 17 minor, 3 suggestions.

### Assessment

The pass-3 fixes hold for every lens. The new majors are concrete and
local: one contradicts PP-1051's tested `os_of`, one would refuse every
pull-request run, one leaves a logged fetch with no place, and one
leaves the window's upper bound unchecked although its evidence is
saved. All were fixed after this pass:

- `os_of` stays on `_labels` (D25).
- Recorded labels are compared only for jobs that ran under their
  instance's name.
- `superseded-scheduled-run` is added, and the list rule applies to
  succeeded reads only (D23).
- `refuse_misrecorded_improvement_merges` checks the improvement
  merges against the saved pull requests (D24).
- The whole script is written and rehearsed in Phase 2, against an
  enumerated checklist.
- `BaselineWindow.of` is tested, and `horizon_end` is its one name.

Every minor and suggestion was applied, with one exception.
`StaleCheckError` keeps **evidence**, because checking the children
again can mean saving a new pull request. Its reasoning is now stated.
A fifth pass follows.

## Re-Review (Pass 5) — 2026-12-22

**Verdict:** REVISE

Lenses: architecture, code quality, test coverage, standards and
correctness.

### Previously Identified Issues

- 🟡 **Architecture, Code Quality**: Routing `os_of` through
  `labels_of` — Resolved
- 🟡 **Architecture, Correctness**: Recorded labels of skipped jobs —
  Resolved
- 🟡 **Correctness**: A fetch found unneeded has no place in the
  choices — Resolved
- 🟡 **Correctness**: The improvement merges are never checked against
  the saved pull requests — Partially resolved (those pull requests'
  read times are never compared with the cut-off)
- 🟡 **Test Coverage**: The rehearsal exercises Phase 3 steps — Resolved
- 🟡 **Test Coverage**: `BaselineWindow.of` has no red tests — Resolved
- 🔵 **Test Coverage**: The rehearsal skips fail-closed branches —
  Partially resolved (several `refuse` branches still unlisted)
- 🔵 **Architecture**: PP-1051's steps have no place in the order —
  Partially resolved (`derive_runs` now runs before the pipeline and
  workflow guards)
- 🔵 **Code Quality**: Runs-stage arguments and workflow texts —
  Partially resolved (the scheduled run's workflow text is missing, and
  the inputs stage still mixes signatures)
- 🔵 **Code Quality**: `ci_timing` refusals reach the task with no kind
  — Partially resolved (three more copy refusals and
  `UnreadableRunnerOsError` print no kind)
- 🔵 **Standards**: "Window" names the budget hour — Partially resolved
  (two places remained)
- Every other pass-4 finding — Resolved

### New Issues Introduced

- 🟡 **Architecture, Correctness**: `derive_runs` in the records stage
  raises a bare `ValueError` for a scheduled run in the set before
  `ForeignWorkflowRunError` can fire, so a Phase 5 task case cannot
  pass.
- 🟡 **Correctness**: An improvement's saved pull request is never
  checked to have been read after the cut-off, so a stale save could
  confirm a wrong first improvement merge.
- 🔵 **Test Coverage**: The rehearsal checklist omits several `refuse`
  branches, and its last line states no outcome.
- 🔵 **Test Coverage**: `MisrecordedImprovementMergeError` lacks its
  reverse cases.
- 🔵 **Test Coverage**: `BaselineWindow.contains` is written in Phase 4
  but first tested in Phase 5.
- 🔵 **Test Coverage, Code Quality**: The copies' manifests are neither
  loaded into `SavedEvidence` nor tested for a malformed `copy.json`.
- 🔵 **Test Coverage**: A missing pull request is not tested per source.
- 🔵 **Architecture**: `CopiedRuns` lacks the scheduled run's workflow
  text and the other named runs' records.
- 🔵 **Architecture**: D25's wording invites changing `_labels`.
- 🔵 **Architecture, Standards**: `SupersededScheduledRunError` has two
  remedies under one kind, and reads as the left-out reason.
- 🔵 **Standards**: Two leftover uses of "window" for the budget hour.
- 🔵 **Standards**: `NotMerged`'s literal is `"unmerged"`.
- 🔵 **Standards**: `choices.window` beside the derived `window`.
- 🔵 **Code Quality**: Only two `ci_timing` refusals are wrapped, and
  `UnreadableRunnerOsError` prints no kind.
- 🔵 **Code Quality, Architecture**: Inputs-stage checks take differing
  arguments.
- 🔵 **Code Quality**: The plan does not place the Phase 3 steps before
  the dispatch.
- 🔵 **Code Quality**: `save_listing` does not validate the slice name.
- 🔵 **Code Quality, Correctness**: Only a run fetch can recover from a
  save that fails after a logged read.
- 🔵 **Code Quality**: `seal` seals a leftover staging directory.
- 🔵 **Code Quality**: A failed pages read is counted by the error
  object's keys.
- 🔵 **Correctness**: The opening marker's attested `merged_at` bounds
  the earlier-opening-run search.
- 🔵 **Correctness**: `copy_fetched_run` can install a copy with no
  succeeded fetch.
- 🔵 **Correctness**: `is_count` accepts leading zeros, and
  `reopen_run` has no id guard.
- 🔵 **Correctness**: A mistaken fetch of a run outside `main.yml` and
  `runtime-pin-guard.yml` has no place.
- 🔵 **Architecture**: Suggestion: keep the ancestry port out of
  `CopiedRuns`.
- 🔵 **Standards**: Suggestion: rename `UnreadableCopiedRunError`.
- 🔵 **Standards**: Suggestion: mark D9 as extended by D23.
- 🔵 **Code Quality**: Suggestion: dispatch only operator steps, and
  guard `copy_fetched_run` against evidence runs.
- 🔵 **Code Quality**: Suggestion: drop the stale `RunAttempt`
  discovery.
- 🔵 **Correctness**: Suggestion: derive a pull request's merged
  standing from `merged_at`.

Counts: 0 critical, 2 major, 23 minor, 6 suggestions.

### Assessment

The pass-4 fixes hold. Each of the two majors came from a pass-4 fix:
moving `derive_runs` forward, and checking merges against saved pull
requests. Both were fixed after this pass:

- `CopiedRuns.read` runs `refuse_foreign_workflow_runs` and PP-1051's
  pipeline guard over the records before `derive_runs` (D26).
- `refuse_stale_improvement_pull_requests` refuses a pull request read
  before the cut-off.

Every minor and suggestion was applied but one. The ancestry port stays
in `CopiedRuns`, so every runs-stage check keeps one signature;
`assemble` never uses the port. Other changes after this pass:

- Every `ci_timing` refusal now reaches the task with a kind.
- The scheduled-run refusal is split into **choices** and **evidence**
  errors.
- The script validates ids, slice names and listed runs, keeps checked
  answers for `copy_saved_answer`, and dispatches only operator steps.
  Its rehearsal lists every branch.

The extracted script passes `bash -n` under bash 3.2 and ShellCheck
(three SC2015 notes, intended). These fixes have not been re-reviewed,
because the coordinator capped the review at five passes.

## Re-Review (Pass 6) — 2026-12-22

**Verdict:** REVISE

Lenses: architecture, code quality, test coverage, standards and
correctness. The reviewers were held to a strict severity rule: a major
must make the implementation fail, refuse valid runs, accept invalid
ones, or break a test-first phase.

### Previously Identified Issues

- 🟡 **Architecture, Correctness**: `derive_runs` raises a bare
  `ValueError` before `ForeignWorkflowRunError` — Resolved (D26; every
  lens confirmed it against `Pipeline.of`)
- 🟡 **Correctness**: An improvement's saved pull request is never
  checked to have been read after the cut-off — Resolved
- Every pass-5 minor and suggestion — Resolved, apart from those
  carried below

### New Issues Introduced

- 🟡 **Architecture, Correctness, Test Coverage**: Two inputs checks use
  a file's one logged read before `refuse_unlogged_evidence` guarantees
  it. `refuse_stale_improvement_pull_requests` and
  `refuse_misrecorded_listing_time` came before it in the table, so a
  listing with no read could refuse as **choices**, or crash, and the
  Phase 6 unlogged and stage-order task cases could not assert their own
  error.
- 🟡 **Correctness, Test Coverage**: Phase 5's runner-label checks
  pre-empt Phase 4's `UnreadableJobOsError` task case, which edited the
  baseline workflow.
- 🟡 **Test Coverage**: No input reaches `refuse_unaccounted_listed_runs`.
  A copy needs a logged read in `api_reads`, and the parse-stage
  validator already refuses a succeeded read of a run in no list.
- 🔵 **Code Quality** (raised as major, classed minor here: it misleads
  the operator but loses no evidence): re-running a step whose copy
  failed hits refusals that do not name `copy_saved_answer` or
  `copy_fetched_run`, and `save_listing` says to read again under a new
  name.
- 🔵 **Architecture, Correctness**: Some `ci_timing` refusals still reach
  the task without a kind (`JobLanesNotReportedError` from
  `derive_runs`, `JobTasksNotReportedError` and the inventory validators
  in assembly), and a ran job's `UnreadableRunnerOsError` is relabelled
  as `UnreadableJobOsError`.
- 🔵 **Architecture**: Phase 5 runs `refuse_unqualified_runs_in_the_set`
  in the runs stage, after `derive_runs`, so a red run in the set can be
  refused as `NoBaselineMainRunError` first.
- 🔵 **Correctness, Code Quality**: The `UnreadableNamedRunError`
  translation must not wrap the inventory's own refusals.
- 🔵 **Code Quality**: "Main run" could be read as picking runs by
  event, which breaks either the dispatch test or the foreign-workflow
  test.
- 🔵 **Correctness**: A slice's name is not tied to its scope, which
  `is_listed_run`'s globs rely on.
- 🔵 **Code Quality**: An interrupt during a read leaves it unlogged.
- 🔵 **Code Quality**: `seal` cannot be re-run after a failed archive
  without `reopen`.
- 🔵 **Test Coverage**: The loader's tests never ask it to list
  unrecorded jobs pages or unnamed listings.
- 🔵 **Test Coverage**: Task cases that change a read need its
  `api_reads` entry changed too; the no-copy case must not delete the
  `copy-manifest` copy.
- 🔵 **Test Coverage**: PP-1051's assembly test of the pipeline guard is
  not moved.
- 🔵 **Standards**: D26 sits before D25.
- 🔵 **Standards**: The scheduled-run errors say "runtime pin guard
  run" where siblings say "scheduled run".
- 🔵 **Standards**: The unfetched scheduled-run row's rule states its
  violation, and the testing strategy still says one row per function.
- 🔵 **Standards**: `MisrecordedImprovementMergeError` prints
  `not merged`, not paste-ready JSON.
- 🔵 **Standards**: The moved pipeline guard has no row in the checks
  table.
- 🔵 **Test Coverage**: Suggestion: rehearse `copy_saved_answer` with no
  checked answer.
- 🔵 **Architecture**: Suggestion: name `read_saved_evidence` as the
  owner of the evidence files' digests.

Counts: 0 critical, 3 major, 17 minor, 2 suggestions.

### Changes after this pass

- `refuse_unfounded_copy_manifest_reads` and `refuse_unlogged_evidence`
  now head Phase 6's inputs rows. Every later check may assume one read
  per file, and `SavedEvidence` holds a read as optional until then. The
  unlogged and stage-order task cases use a recorded contending run's
  jobs page, and a case that changes a read changes its `api_reads`
  entry too.
- Phase 4's `UnreadableJobOsError` case is built on the scheduled
  workflow, which no runner-label check reads.
- `refuse_unaccounted_listed_runs` and its unit tests are kept. Its task
  case asserts that the validator's `IncompleteRecordedChoicesError`
  refuses the same input first. Removing the check would be a further
  simplification; it was left for the user to decide, since the brief
  forbids lowering a check.
- Small, local minors were applied: the translation's scope, the
  foreign-workflow rule worded by place in the choices, the moved
  pipeline-guard test, the scheduled-run row's wording, the testing
  strategy's wording, the script's recovery messages, the
  `copy_saved_answer` rehearsal line, and D26 moved below D25.

### Accepted minors, for the implementer

- Wrap the remaining `ci_timing` refusals from `derive_runs` and
  `assemble` with a kind, and give a ran job's unreadable OS its own
  message rather than `UnreadableJobOsError`'s.
- Run `refuse_unqualified_runs_in_the_set` before `derive_runs`, or
  accept that a red run in the set can refuse as
  `NoBaselineMainRunError`, also a **choices** refusal.
- Tie each slice name's prefix to its scope in `save_listing`.
- Trap `INT` and `TERM` around a read in `log_read`; check `$ARCHIVE` at
  the top of `seal`.
- Have the loader list every saved jobs page and listing file.
- Use one term for the scheduled run in error names; print the derived
  `NotMerged` as JSON; give the pipeline guard a row; name the owner of
  the evidence digests.
- The Phase 4 no-copy case names a new run id with no read.

### Assessment

The pass-5 fixes hold. The three majors are ordering defects, each in
which an earlier check pre-empts a later one's task case. Each was fixed
by reordering or by choosing the case's input, with no new check. The
extracted script still passes `bash -n` and ShellCheck (the three
intended SC2015 notes). A seventh pass follows.

## Re-Review (Pass 7) — 2026-12-22

**Verdict:** COMMENT

Lenses: architecture, code quality, test coverage, standards and
correctness, under the same severity rule as pass 6.

### Previously Identified Issues

- 🟡 **Architecture, Correctness, Test Coverage**: Inputs checks used a
  file's read before `refuse_unlogged_evidence` — Resolved (every lens
  confirmed that the two read-log audits now precede every check that
  uses a read, and that Phase 5's inputs checks use none)
- 🟡 **Correctness, Test Coverage**: Phase 5 pre-empts Phase 4's
  `UnreadableJobOsError` case — Resolved (checked against PP-1051's
  `checks.py`: `_unrun_jobs` calls `os_of` over the scheduled workflow,
  which no runner-label check reads)
- 🟡 **Test Coverage**: No input reaches `refuse_unaccounted_listed_runs`
  — Resolved (its task case asserts the validator's refusal, which
  comes first)
- 🔵 Pass-6 minors applied after that pass — Resolved; the accepted
  minors listed under pass 6 stand

### New Issues Introduced

- 🔵 **Standards, Correctness**: The Testing Strategy still claimed that
  every row's task case catches a missing check.
- 🔵 **Architecture, Code Quality, Test Coverage, Correctness**: The
  loader's "one succeeded read" was undefined for a file with two reads.
- 🔵 **Code Quality**: `copy_saved_answer` copied straight onto its
  target, so a partial copy would block its own recovery.
- 🔵 **Test Coverage**: The stale-listing task case could be pre-empted
  by the listing-time check.
- 🔵 **Correctness**: The obvious unconfirmed `before-opening-marker`
  case is refused first by `refuse_earlier_opening_runs`.
- 🔵 **Test Coverage**: Suggestion: PP-1051's pipeline-guard test must be
  rebuilt over a saved copy, not moved as is.

Counts: 0 critical, 0 major, 5 minor, 1 suggestion.

### Changes after this pass

All six are small and local, and all were applied. The Testing
Strategy names the exception. The loader holds a read only when exactly
one names the file and never refuses over the count. `copy_saved_answer`
stages and renames, as `copy_fetched_run` does. The stale-listing case
uses a listing other than the latest-read one. The
`before-opening-marker` case uses a run created after the opening run.
The pipeline-guard test is rebuilt over a saved `schedule` copy. The
extracted script still passes `bash -n` and ShellCheck (the three
intended SC2015 notes).

### Assessment

No critical or major finding remains, so the verdict is COMMENT. The
plan is ready to implement. The minors accepted in pass 6 are left to
the implementer.
