---
type: "plan-review"
id: "2026-12-24-PP-1046-estimate-the-release-time-from-prerelease-runs-review-1"
title: "Plan Review: Estimate the Release Time from Prerelease Runs Implementation Plan"
date: "2026-12-24T14:19:01+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-24-PP-1046-estimate-the-release-time-from-prerelease-runs"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "usability"]
review_number: 1
review_pass: 3
tags: ["build-system", "ci", "measurement", "release", "ci-timing"]
last_updated: "2026-12-24T14:29:06+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Estimate the Release Time from Prerelease Runs Implementation Plan

**Verdict:** REVISE

The plan builds the estimate bottom-up from pure modules under
`tasks/shared/ci_timing/` behind a thin task. Its figures check out:
(3590 + 5051) / 2 = 4320.5 s = 72.0 min, and the ~10,840 s total adds up.
The settled decisions D1–D8 hold. What it needs is a set of interface fixes:
the step-identity API is described two ways, and a `RunRead` already exists
under that name. It also needs several algorithm precisions (how ` ::: ` is
parsed, which way ties break, which prerelease jobs count) and some missing
negative tests. Two of the planned tests pin the shape of today's release,
which the items this estimate serves are about to change. The report needs
to say plainly when an estimate is incomplete.

### Cross-Cutting Themes

- **Step-identity API inconsistent between tests and sketch** (flagged by:
  code-quality, standards, correctness, architecture, test-coverage). The
  tests call `StepIdentity.of_*` on what the sketch defines as a type alias
  with free functions, and two of those names differ only by a suffix.
- **`RunRead` collides with `calibration_report.RunRead`, and
  `MinutesRange` is undefined** (flagged by: code-quality, standards,
  architecture, correctness).
- **`ReleaseOnly` can reach the final `StepSource`** (flagged by:
  code-quality, architecture, correctness). An intermediate state is left
  open in the final model, so a step could be counted as zero.
- **Cited evidence depends on one machine's saved copies** (flagged by:
  architecture, usability). D10's claim that the stored value survives log
  expiry contradicts the rule that an unreadable cited run does not hold.
- **The Phase 6 `--filter` misses the command tests** (flagged by:
  standards, test-coverage).
- **Logic duplicated from `accuracy.py` and `JobGraph`** (flagged by:
  code-quality, architecture): the tolerance band, the loop that reads runs
  or records them unreadable, the job and step lookup, and the
  longest-chain walk.

### Tradeoff Analysis

- **Test coverage vs evolutionary fitness**: test-coverage suggested
  pinning part of criterion 3 offline against the real `main.yml`.
  Architecture warned that tests pinning today's release shape break the
  very items that restructure the release (D14). We kept to D14: the
  `main.yml` tests assert only shape-independent properties, and criterion
  3 stays a manual check.
- **Resilience vs the work item's re-read rule**: architecture offered
  counting an unavailable citation as unverified. The work item requires
  the re-read, so an unavailable cited run stays incomplete, but it is now
  named apart from a failed check (D18).

### Findings

#### Major

- 🟡 **Code Quality / Standards / Correctness / Architecture / Test
  Coverage**: Step-identity API described two incompatible ways
  **Location**: Phase 1
  The tests call methods that a `type` alias cannot carry; the sketch
  defines free functions with near-identical names.
- 🟡 **Code Quality / Standards / Architecture**: `RunRead` collides with
  an existing name; `MinutesRange` is undefined
  **Location**: Phase 5
  `measure.py` already imports `calibration_report.RunRead`.
- 🟡 **Code Quality**: Final `StepSource` union can hold the intermediate
  `ReleaseOnly` state
  **Location**: Phase 3 / Phase 5
  Every consumer must handle an unreachable variant; `AllowanceSource`
  also duplicates its evidence.
- 🟡 **Correctness**: Splitting on ` ::: ` contradicts the plan's own test
  **Location**: Phase 1 rules
  `mise run a ::: b` splits into `mise run a` and `b`, which the rule then
  classifies as a `ShellCommand`.
- 🟡 **Architecture / Usability**: Cited evidence fails permanently once the
  cited run's copy is unavailable
  **Location**: Phase 4; D10
  The rationale and the behaviour disagree, and the failure does not say
  that the copy is what is missing.
- 🟡 **Architecture**: Unit tests pin today's release-path shape
  **Location**: Phase 2; Phase 7
  The `("release",)` pin and the three-task coverage pin break every
  restructuring item.
- 🟡 **Standards / Test Coverage**: The Phase 6 `--filter` does not select
  the command tests
  **Location**: Phase 6 success criteria
  `TestEstimateRelease` matches none of the expression's terms.
- 🟡 **Test Coverage**: Condition-skip detection lacks its negative and
  mixed-record cases
  **Location**: Phase 3 tests
- 🟡 **Test Coverage**: The "only an exact task run contributes" rule has
  no negative test
  **Location**: Phase 3 tests
- 🟡 **Test Coverage**: Report tests omit the runs read and the off-chain
  marking
  **Location**: Phase 5 report tests
- 🟡 **Usability**: A missing allowance is not named in a form the
  maintainer can paste
  **Location**: Phase 5 report
- 🟡 **Usability**: An incomplete estimate opens with a total that reads as
  authoritative
  **Location**: Phase 5 report

#### Minor

- 🔵 **Code Quality**: `source_of` has many branches and no stated order
  (Phase 3).
- 🔵 **Code Quality**: A second definition of the probe step (Phase 3).
- 🔵 **Code Quality / Architecture**: The tolerance check, the run-reading
  loop and the job/step lookup are re-implemented beside `accuracy.py`'s
  (Phase 4, Phase 6).
- 🔵 **Architecture**: The prerelease job is joined by display name while
  its steps are joined by content (Phase 3).
- 🔵 **Correctness**: ` ::: ` (parallel) is summed as if sequential
  (Phase 1, Phase 3).
- 🔵 **Correctness**: `_chain_to` breaks ties by workflow job order, not
  `needs` order (Phase 2).
- 🔵 **Correctness**: No rule for `release` existing but not following
  `approve-release` (Phase 2).
- 🔵 **Correctness**: Times from a prerelease job that did not succeed are
  pooled (Phase 3).
- 🔵 **Correctness**: A later qualifying run would invalidate the
  hard-coded checks (Phase 7).
- 🔵 **Standards**: The test class should be named `TestEstimateReleaseTask`
  (Phase 6).
- 🔵 **Standards**: The `mise.toml` entry lacks a description (Phase 6).
- 🔵 **Standards**: The README placement and the "All six" wording
  (Phase 6).
- 🔵 **Standards**: New refusals should subclass `CiTimingRefusedError`
  (Phases 2, 4).
- 🔵 **Test Coverage**: The command's refusal and exit-code paths are
  untested (Phase 6).
- 🔵 **Test Coverage**: Step-identity edge cases: local and docker actions,
  `make`, blank lines, `NO_WORKFLOW_STEP` (Phase 1).
- 🔵 **Test Coverage**: The tolerance base, its lower side, and the
  non-task allowance keys (Phase 4).
- 🔵 **Test Coverage**: The prefix fence covers only a direct step
  (Phase 6).
- 🔵 **Usability**: No behaviour given when `--run` is absent (Phase 6).
- 🔵 **Usability**: Minutes to one decimal hide short steps (Phase 5).
- 🔵 **Usability**: Allowances-file refusals should name the file, the
  entry and its identity (Phase 4).
- 🔵 **Usability**: The search for later runs and the term "saved root"
  are vague (Phase 7).

#### Suggestions

- 🔵 **Code Quality / Architecture**: The longest-chain walk is duplicated
  (Phase 2).
- 🔵 **Code Quality**: Give each source variant its own `seconds`
  (Phase 5).
- 🔵 **Correctness**: The substring fence misses option-prefixed forms
  (Phase 6).
- 🔵 **Test Coverage**: Pin parts of criterion 3 offline (Phase 7).
- 🔵 **Usability**: Sketch the report layout (Phase 5).
- 🔵 **Usability**: Specify the help text (Phase 6).

### Strengths

- ✅ A functional core with an imperative shell: `estimate_release` takes
  parsed inputs and a pre-read `cited_runs` map, so every case can be unit
  tested without I/O.
- ✅ Tagged unions of small frozen dataclasses, in the tool's existing
  style, make each step source explicit.
- ✅ The plan reuses `record_for`, `_copy_source`, `median`, `Workflow` and
  `RUNNER_SPEED_TASK`, and makes `job_keyed` public instead of
  duplicating it.
- ✅ The allowances file follows the strict `calibration_file.py` pattern,
  and `ReleaseStepAllowance` is named apart from `accuracy.Allowance`.
- ✅ A round-trip test over every `main.yml` step guards the cross-commit
  join.
- ✅ Criteria 1 and 2 map case by case onto domain tests with exact
  `Fraction`s, and the figures (72.0 min, ~10,840 s) are arithmetically
  sound.
- ✅ The command's options match its siblings', and its report names what
  it leaves out, what is condition-skipped and what is excluded.

### Recommended Changes

1. **Settle the identity API** (addresses: the step-identity API finding).
   Use free functions `identity_of_definition`, `identity_of_command` and
   `identity_of_step_record`, parse in two stages, and add
   `PROBE_IDENTITY`.
2. **Rename and define the Phase 5 types** (addresses: the `RunRead` and
   `MinutesRange` findings). Use `EstimatedFromRun` and
   `ReleaseAim(shortest, longest)` in seconds.
3. **Admit only resolved sources to `StepSource`** (addresses: the
   `ReleaseOnly` finding). Use `CitedAllowance`, `AcceptedAllowance` and
   `MissingAllowance`, each source carrying its own `seconds`.
4. **Add `CitedRunUnavailable` and correct D10** (addresses: the cited
   evidence findings), and record D18.
5. **Replace the shape pins with properties** (addresses: the release-path
   pinning finding).
6. **Fix the filter and test names; add the missing negative tests**
   (addresses: the test-coverage and standards findings).
7. **Make the report usable** (addresses: the usability findings). Add the
   incomplete opening line, seconds beside minutes, a stanza to paste, the
   runs with their standing, and a layout sketch.
8. **Specify the algorithm** (addresses: the correctness and code-quality
   minors). State the rule order, take times only from a green prerelease
   job, break ties in workflow order, raise `NoReleasePathError` for a
   release that does not follow approval, and record D15–D17.

## Per-Lens Results

### Architecture

**Summary**: Fits the tool's architecture. The weak points were
evolutionary fitness (tests pinning today's release shape), resilience
(cited evidence on machine-local copies), the prerelease job joined by
display name, and a few seams that leak.

**Findings**: major — cited evidence lost with its copy, contradicting D10;
major — tests pin today's release-path shape; minor — prerelease job joined
by display name; minor — `ReleaseOnly` in `StepSource`; minor — the
allowances module depends on `accuracy.py`; suggestion — a second
longest-chain walk; suggestion — inconsistent identity names and a second
`RunRead`.

### Code Quality

**Summary**: Small pure modules and domain names. The risks were the
identity API, the `RunRead`/`MinutesRange` names, the intermediate
`ReleaseOnly`, the unordered `source_of`, and logic duplicated from
siblings.

**Findings**: major ×3 (the identity API; `RunRead`/`MinutesRange`;
`ReleaseOnly` in the final union); minor ×3 (`source_of` order; a second
probe definition; the tolerance and read loop re-implemented); suggestion
×2 (the longest-chain walk; `seconds` on each variant).

### Test Coverage

**Summary**: Strong TDD mapping of the criteria. The gaps were the Phase 6
filter, negative condition-skip and exact-task cases, report outputs, the
command's refusals, and identity edge cases.

**Findings**: major ×4 (the filter; the condition-skip negatives; the
exact-task negatives; the report's runs and off-chain marking); minor ×4
(refusal paths; identity edge cases; the tolerance base and allowance keys;
the fence's indirect routes); suggestion ×1 (pin parts of criterion 3
offline).

### Correctness

**Summary**: Claims and figures verified against the source. The one
defect was ` ::: ` splitting; the rest were precision issues.

**Findings**: major ×1 (` ::: ` splitting); minor ×8 (parallel summed;
identity calls on an alias; the `_chain_to` tie claim; no rule for a
release that does not follow approval; failed prerelease jobs pooled;
`MinutesRange`; Phase 7 hard-coded to two runs; `ReleaseOnly` reaching a
step); suggestion ×1 (substring fence forms).

### Standards

**Summary**: Follows the tool's naming and layout conventions closely,
with small departures.

**Findings**: major ×3 (`RunRead` clash; the identity API; the filter);
minor ×5 (test class name; `mise.toml` description; README placement and
count; `MinutesRange`; error base class).

### Usability

**Summary**: The CLI matches its siblings. The gaps were for whoever
maintains the allowances file and whoever skims the report.

**Findings**: major ×3 (a stanza to paste; an incomplete opening line; a
citation tied to one machine's copies); minor ×4 (no `--run`; minutes
only; refusal message shape; Phase 7 vagueness); suggestion ×2 (report
layout; help text).

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-24T14:25:10+00:00

**Verdict:** COMMENT

Lenses re-run: architecture, code-quality, test-coverage, correctness,
standards, usability (every lens had findings in pass 1).

### Previously Identified Issues

- 🟡 **Code Quality / Standards / Correctness / Architecture / Test
  Coverage**: Step-identity API described two incompatible ways — Resolved
- 🟡 **Code Quality / Standards / Architecture**: `RunRead` collides with
  an existing name; `MinutesRange` undefined — Resolved
- 🟡 **Code Quality**: `ReleaseOnly` can reach the final `StepSource` —
  Resolved
- 🟡 **Correctness**: Splitting on ` ::: ` contradicts the plan's own test
  — Resolved
- 🟡 **Architecture / Usability**: Cited evidence fails permanently once
  the copy is unavailable — Resolved (D10 corrected, D18 added)
- 🟡 **Architecture**: Unit tests pin today's release-path shape — Resolved
- 🟡 **Standards / Test Coverage**: Phase 6 `--filter` misses the command
  tests — Resolved
- 🟡 **Test Coverage**: Condition-skip negatives — Resolved
- 🟡 **Test Coverage**: Exact-task negatives — Resolved
- 🟡 **Test Coverage**: Report's runs and off-chain marking — Resolved
- 🟡 **Usability**: A stanza to paste for a missing allowance — Resolved
- 🟡 **Usability**: Incomplete opening line — Resolved
- 🔵 **Correctness**: A later qualifying run invalidates the hard-coded
  checks — Partially resolved (the Desired End State still pinned it)
- 🔵 **Test Coverage / Correctness**: The prefix fence covers only a direct
  step — Partially resolved (see the new major below)
- 🔵 **Standards**: The `TestEstimateReleaseTask` rename — Partially
  resolved (D11 still cited the old name)
- 🔵 **Code Quality / Architecture**: Logic duplicated from `accuracy.py` —
  Partially resolved (interfaces of the extracted modules unspecified)
- 🔵 All other pass-1 minors and suggestions — Resolved, the test-coverage
  suggestion to pin criterion 3 offline being declined under D14, as the
  Tradeoff Analysis records

### New Issues Introduced

- 🟡 **Correctness / Test Coverage**: The measure fence's multi-task and
  option-prefixed tests cannot pass on `tasks_run_by`, whose regex captures
  only the first token after `mise run`.
- 🔵 **Correctness**: Identities from a whitespace-free `./x.sh` `run`
  differ between the definition and the record.
- 🔵 **Correctness / Usability**: No refusal defined for a missing workflow
  file, nor for a missing, unreadable or non-TOML allowances file.
- 🔵 **Correctness**: The Desired End State still pins the two-run
  72.0 min median.
- 🔵 **Code Quality**: The `PrereleaseStepTimes` sketch omits the state it
  needs; `NoRecordedTime` is ambiguous for a sum.
- 🔵 **Code Quality**: `CitedAllowance`/`AcceptedAllowance` could disagree
  with the allowance's evidence.
- 🔵 **Code Quality / Architecture**: The extracted tolerance helper's
  parameter names invert at the citation call site, and the extracted
  lookups' return types and units are unspecified.
- 🔵 **Architecture**: A third near-synonymous helper that reads runs or
  marks them unreadable.
- 🔵 **Test Coverage / Usability**: The Phase 6 defaults test depends on a
  file only Phase 7 creates; Phase 7 vets candidates before the allowances
  file exists.
- 🔵 **Standards / Code Quality**: D11's "Pinned by" is stale; Phase 7 has
  no filter, and one committed-file assertion repeats what the loader
  already guarantees.

### Fixes Applied After Pass 2

Every new issue was fixed in the plan:

- `tasks_named_by_step` in `mise_task_graph.py`, tested first; the shared
  `tasks_run_by` is unchanged.
- `identity_of_definition` delegates to `identity_of_command`, with a
  `./x.sh` test.
- `UnreadableWorkflowFileError`; a missing, unreadable or non-TOML
  allowances file is refused, never read as empty.
- The Desired End State is relative to the runs read.
- `PooledPrereleaseStep`, `by_identity` and `NoRecordedTime.missing_part`.
- `CitedAllowance`/`AcceptedAllowance` carry their own citation or
  acceptance, built by `resolved_allowance`.
- `within_duration_tolerance(value, *, of=…)`; `RecordLookupFault`.
- `_records_by_reference`, with its difference from `_records_and_unread`
  stated.
- The defaults test captures paths; vetting moved after §3.
- D3 and D11 pin the current test names; Phase 7 `--filter committed`.

### Assessment

One major and several minors, against a REVISE threshold of three majors or
any critical: COMMENT. The plan is sound and ready to implement, and the
pass-2 issues are fixed in the plan.

## Re-Review (Pass 3) — 2026-12-24T14:29:06+00:00

**Verdict:** COMMENT

A narrow check, through the correctness, test-coverage, code-quality and
architecture lenses, of the fixes made after pass 2.

### Previously Identified Issues

- 🟡 **Correctness / Test Coverage**: The measure fence on `tasks_run_by` —
  Resolved, with a residual risk in how `reached` is wired (new finding
  below)
- 🔵 **Correctness**: The `./x.sh` identity asymmetry — Resolved, but it
  made the round-trip test true by construction (new finding below)
- 🔵 **Correctness / Usability**: File refusals — Partially resolved: the
  allowances file is complete, but malformed workflow YAML was not refused
- 🔵 The other seven pass-2 issues — Resolved

### New Issues Introduced

- 🟡 **Test Coverage**: The `main.yml` round-trip test can no longer fail
  now that `identity_of_definition` delegates, which leaves D7 without a
  working pin.
- 🔵 **Test Coverage**: The fence tests sat under the
  `test_mise_task_graph.py` heading, contradicting D6.
- 🔵 **Test Coverage**: The `tasks_named_by_step` tests were unnamed, so
  the filter might miss them; the `;`, `|` and arguments cases were
  untested.
- 🔵 **Correctness**: The fence's `reached` could be wired to the job-level
  `tasks_reached_by`.
- 🔵 **Correctness**: A malformed or empty workflow file still escaped as a
  traceback.
- 🔵 **Architecture**: No behaviour was defined for a workflow without a
  prerelease job.

### Fixes Applied After Pass 3

- The round-trip test became `test_every_main_yml_step_is_classified_by_its_kind`,
  which works out the expected kind from each step's own `uses` and `run`.
  D7 and the Phase 1 manual check now point at it.
- The fence tests sit back under `test_workflows.py`.
- A `TestTasksNamedByStep` class covers `;`, `|` and a task with
  arguments, and the filter selects it.
- `reached` is the task-level `depends` closure, never `tasks_reached_by`,
  with a `mise run lint ::: foo` dependent case.
- `UnreadableWorkflowFileError` also covers YAML that does not parse and a
  document that is not a mapping.
- `NoPrereleaseJobError` is raised when the workflow has no prerelease job,
  with a test.

### Assessment

One major and five minors: COMMENT. All of them are fixed in the plan, which
is ready for implementation.
