---
type: "plan-review"
id: "2026-12-20-PP-1020-build-the-ci-timing-tool-review-1"
title: "Plan Review: Build the CI Timing Tool Implementation Plan"
date: "2026-12-20T17:55:15+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-20-PP-1020-build-the-ci-timing-tool"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "usability", "compatibility"]
review_number: 1
review_pass: 3
tags: ["build-system", "ci", "performance", "measurement", "github-api"]
last_updated: "2026-12-20T20:15:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Build the CI Timing Tool Implementation Plan

**Verdict:** REVISE

The plan has a sound ports-and-adapters shape. Every lens credited three
things: one read path, which makes live and offline records identical by
construction; a counted transport with explicit pagination; and decision-rule
boundaries named as tests. Its weaknesses sit where its rules meet the real
shape of `main.yml` and the GitHub API, and where the plan crosses phase and
item boundaries:

- skipped jobs, unexpanded matrices, Intel macOS legs, re-run attempts,
  late-approved releases, and pull-request runs executing the merge commit's
  workflow
- a record schema that changes shape under version 1 across phases that merge
  separately
- a saved-copy layout, PP-1029's contract, with no manifest, no per-job
  concurrency keys, no atomic writes and no defined attempt resolution
- accuracy coverage checked per table cell, although many cells and the
  appendix's prose hold several figures

### Cross-Cutting Themes

- **Schema version 1 changes shape across separately merged phases**
  (flagged by: architecture, compatibility, usability). Records built by an
  earlier phase stop parsing under a later one, while PP-1043 and PP-1027 are
  told they can start after phase 6.
- **Saved-copy integrity and contract** (flagged by: architecture,
  code-quality, correctness, compatibility, usability):
  - raw files are not written atomically
  - in-progress attempts are saved as complete
  - nothing marks the copy's layout version
  - `run.json` sits inside the attempt directory it is used to locate
  - the default attempt is ambiguous offline
  - concurrency files collide between jobs
- **Release-lock holder lookup** (flagged by: correctness, compatibility,
  architecture, code-quality):
  - skipped jobs trigger lookups and are accepted as holders
  - `filter=latest` hides earlier attempts
  - the 30 h created window misses late-approved `release` jobs
  - the query has no event or branch filter
  - timestamp encoding is unspecified
  - the window logic sits in the fetch layer
- **Workflow file and job mapping** (flagged by: correctness, compatibility,
  test-coverage):
  - pull-request runs execute the merge commit's `main.yml`, not `head_sha`'s
  - skipped matrix jobs are listed unexpanded
  - zip entry to job mapping is unspecified
  - `workflow.py` has no dedicated tests
- **Accuracy coverage per cell** (flagged by: test-coverage, correctness,
  code-quality). Multi-figure cells and prose bullets escape the mechanical
  guard, and output paths are strings that resolve against nothing.
- **Workflow fence by name** (flagged by: architecture, standards,
  test-coverage, correctness). It misses indirect reach through `depends`
  and future network tasks.
- **`gh` adapter error mapping** (flagged by: code-quality, standards,
  usability). Timeout and `OSError` are not mapped as the `run_gh` precedent
  maps them.
- **PP-1045 pass marker not pinned** (flagged by: architecture, code-quality,
  compatibility, correctness). Identities change across the PP-1045 boundary,
  and the stderr `Running` line is an unreliable splitter.
- **"Figure" overloaded** (flagged by: code-quality, standards).

### Tradeoff Analysis

- **Saved-copy simplicity vs integrity**: the presence-of-files rule is easy
  for PP-1029 to produce by other means, but a manifest is what makes
  completeness, layout version and query provenance checkable.
  Recommendation: add a manifest written last; it is a small addition to the
  contract.
- **Stable identities vs fidelity**: mapping pre-PP-1045 ordinals onto
  feature-set labels keeps identities stable across the boundary, but assumes
  the pass order. Recommendation: map them, since the order is fixed in
  `run_libtest_lane`, and pin the assumption with a test.

### Findings

#### Major

- 🟡 **Architecture / Compatibility / Usability**: Schema grows across
  separately merged phases while staying at version 1
  **Location**: Phase 2 record.py; Implementation Approach
  Required fields are added under `Literal[1]` while each phase merges on its
  own, and consumers start after phase 6.
- 🟡 **Architecture / Code Quality**: Copy completeness by file presence makes
  partial or in-progress copies permanent
  **Location**: Decision 5; Phase 1 run_copy.py
  There are no atomic raw writes and no check on the attempt's status.
- 🟡 **Architecture / Compatibility**: The cross-item copy layout has no
  manifest or version, and `run.json` sits in the attempt directory it is
  used to locate
  **Location**: Decision 5
- 🟡 **Compatibility**: Concurrency file names collide when a run has more
  than one concurrency-group job
  **Location**: Decision 5, Decision 7
- 🟡 **Compatibility / Correctness**: The holder lookup misses or mis-picks
  holders
  **Location**: Decision 7
  Causes: `filter=latest`, run-level fields, the 30 h window against
  late-approved `release` jobs, and skipped or cancelled jobs accepted as
  holders.
- 🟡 **Correctness**: Skipped jobs that declare a concurrency group trigger
  lookups and make every copy need concurrency files
  **Location**: Decision 5, Decision 7
- 🟡 **Compatibility**: Pull-request runs execute the merge commit's workflow,
  not `head_sha`'s
  **Location**: Decision 5 workflow.yml
- 🟡 **Compatibility / Test Coverage**: How a zip entry maps to a job is
  unspecified and untested; attempts that re-ran only some jobs may lack logs
  for the jobs carried over
  **Location**: Phase 1 run_copy.py
- 🟡 **Correctness**: Skipped matrix jobs appear unexpanded, so the matrix
  name rule cannot map them
  **Location**: Phase 2 workflow.py
- 🟡 **Test Coverage**: Workflow job-name and step mapping has no dedicated
  tests
  **Location**: Phase 2 workflow.py
- 🟡 **Correctness**: Attributing each line to the latest step at or before
  it puts the failing step's lines on skipped and post steps
  **Location**: Key Discoveries; Phase 2; Phase 7
- 🟡 **Correctness**: macOS CPU reasons may count jobs that did not run, and
  lump the Intel macOS leg in with arm64
  **Location**: Phase 5; Decision 8
- 🟡 **Correctness**: An absent lane is both "rejected" and "not judged"
  **Location**: Phase 6
- 🟡 **Correctness**: An exact `Fraction` comparison on float medians does not
  make the 5% boundary reliable
  **Location**: Phase 6
- 🟡 **Correctness**: Incomplete runs and the default attempt can leave a copy
  permanently stale
  **Location**: Decision 5; Phase 1
- 🟡 **Correctness**: TAP identities do not say whether suites count, so the
  count can differ from `# pass`
  **Location**: Phase 3
- 🟡 **Test Coverage / Correctness**: Accuracy coverage is checked per table
  cell, although cells and prose hold several figures
  **Location**: Decision 12; Phase 8
- 🟡 **Test Coverage**: The workspace-path discriminator is tested only with
  an ubuntu checkout path
  **Location**: Phase 2
- 🟡 **Test Coverage**: No test separates runs supplied from runs counted
  **Location**: Phase 6
- 🟡 **Compatibility**: Visualiser identities change across the PP-1045
  boundary, and the pass marker is not pinned
  **Location**: Decision 10; Phase 3
- 🟡 **Code Quality / Standards / Usability**: The live adapter maps only a
  non-zero exit, unlike the `run_gh` precedent
  **Location**: Phase 1 gh_api.py
- 🟡 **Code Quality**: The test fake is keyed on the adapter's argv rather
  than the port's arguments
  **Location**: Decision 3
- 🟡 **Code Quality / Standards**: "Figure" is overloaded with three meanings
  **Location**: Phases 2, 6 and 8
- 🟡 **Code Quality**: Reference-figure output paths are strings into the
  record model
  **Location**: Phase 8
- 🟡 **Standards / Architecture / Test Coverage / Correctness**: The workflow
  fence keys on task names, against the run-string and transitive-closure
  convention
  **Location**: Phase 1 test_workflows.py
- 🟡 **Usability**: compare-ci's verdict is human-readable text only
  **Location**: Phase 6
- 🟡 **Usability**: compare-ci requires 16+ repeated file paths where callers
  hold run IDs
  **Location**: Phase 6
- 🟡 **Usability**: The request count is lost when a read fails partway
  **Location**: Phase 1
- 🟡 **Usability**: Attempt resolution without `--attempt` is ambiguous
  **Location**: Decision 5
- 🟡 **Usability**: Copy-location and offline flags differ between tasks
  **Location**: Phases 1, 6 and 8

#### Minor

- 🔵 **Architecture / Code Quality**: The fetch layer embeds release-lock
  domain rules (Phase 4).
- 🔵 **Architecture**: ci_timing reaches into build_measurement internals
  (Phase 2).
- 🔵 **Architecture / Standards**: The GitHub transport and request-count
  naming are not placed or named for PP-1015's shared concept (Phase 1).
- 🔵 **Code Quality**: Planned parser reuse would cross layers or duplicate
  the nextest parser in `test_durations.py` (Phase 3).
- 🔵 **Code Quality**: Exposing the `Finished in` regex invites
  re-implementing its unit conversion (Phase 2).
- 🔵 **Code Quality**: Primitive obsession in not-reported reasons and
  conclusions (Phase 2).
- 🔵 **Code Quality**: `read_run` is set to accumulate every record concern
  (Phase 2).
- 🔵 **Code Quality / Standards**: Production `Test*` classes need
  `__test__ = False` (Phase 3).
- 🔵 **Code Quality**: The pass label conflates the marker label, an ordinal
  and an empty sentinel (Phase 3).
- 🔵 **Standards**: Errors have no shared refusal base (Phases 1–6).
- 🔵 **Standards**: The `Reported`/`NotReported` union lacks a discriminator
  (Phase 2).
- 🔵 **Standards**: README additions have no `TestMeasureNamespaceDocs`
  tests.
- 🔵 **Standards**: Figure path in minutes beside `_seconds` fields
  (Phase 8).
- 🔵 **Standards**: "Lock wait" is rendered as `lock_seconds` (Phase 4).
- 🔵 **Standards**: The mise entry has no `description`, and its line
  reference is stale (Phase 1).
- 🔵 **Test Coverage**: Equality boundaries for job, critical-path and
  lane-count regressions are untested (Phase 6).
- 🔵 **Test Coverage**: Critical-path stratum rules are only partly tested
  (Phase 6).
- 🔵 **Test Coverage**: Release-lock window endpoints and offline
  completeness with concurrency files are untested (Phase 4).
- 🔵 **Test Coverage**: Tolerance tests do not pin the 5% boundary
  (Phase 8).
- 🔵 **Test Coverage**: Rust-cache and qualification edge cases are thin
  (Phase 5).
- 🔵 **Correctness**: nextest `LEAK` passes are not identities (Phase 3).
- 🔵 **Correctness**: Walls measured from `created_at` are wrong for attempts
  after the first (Phase 4).
- 🔵 **Correctness**: Two runs of one task in a job merge into one record
  (Phase 2).
- 🔵 **Correctness**: Manual criteria name the "4 5-CPU re-run attempts" and
  a request bound of under 15 (Phases 4 and 6).
- 🔵 **Correctness**: Reference figures must pin their attempt (Phase 8).
- 🔵 **Compatibility**: Splitting passes on cargo's stderr `Running` line
  (Phase 3).
- 🔵 **Compatibility**: Parsers should give not-reported, not a short list,
  on format drift (Phase 3).
- 🔵 **Compatibility**: The created-range query needs UTC `Z` formatting
  (Decision 7).
- 🔵 **Compatibility**: `--allow-escape-sequences` needs confirming under the
  pinned `gh` (Phase 1).
- 🔵 **Usability**: Timeouts, a missing `gh` and expired logs are not turned
  into actionable errors (Phase 1).
- 🔵 **Usability**: Figure-under-test syntax and the unknown-figure guidance
  (Phase 6).
- 🔵 **Usability**: Accuracy failures are buried among ~150 lines (Phase 8).
- 🔵 **Usability**: Records built by an earlier phase fail to parse with no
  remedy named (Phase 6).

#### Suggestions

- 🔵 **Architecture**: Records bake in signature interpretation without its
  provenance (Phase 7).
- 🔵 **Code Quality**: `ReleaseLock` names the resource, not the queue split
  (Phase 4).
- 🔵 **Code Quality**: Keep figure parsing out of `measure.py` (Phase 6).
- 🔵 **Code Quality**: The location of `gh_api_argv` is contradictory, and
  `requests.py` shadows a library name (Phase 1).
- 🔵 **Standards**: `measure:compare-ci` against `compare-builds` naming.
- 🔵 **Test Coverage**: Build fixture zips from text excerpts at test time.
- 🔵 **Test Coverage**: Prove "network unavailable" with a transport that
  fails on any request.
- 🔵 **Usability**: The ci-run summary should name its record path and
  attempt.

### Strengths

- ✅ One read path: a live read fills the copy and the record is always built
  from it, so live and offline records are identical by construction.
- ✅ A narrow `ApiTransport.get` port with a `CountingTransport` decorator and
  explicit pagination makes the request count exact.
- ✅ It follows `build_measurement`'s package shape: a pure core, one adapter
  reachable only through `wiring`, an import guard, `RecordModel`, and a new
  versioned schema that leaves `MeasuredBuild` v1 frozen.
- ✅ Signatures and reference figures are data, so adding a signature is a
  data edit.
- ✅ `NotReported` with a reason makes absence explicit.
- ✅ Decision-rule boundaries are named as tests.
- ✅ `gh` behaviour was verified live, replacing the work item's request cost
  for `gh run view --log`, which cannot be counted.
- ✅ The release-lock arithmetic reproduces 86.4 / 5.05 / 91.45.

### Recommended Changes

1. **Make the copy the only input, and give it a manifest.** Addresses the
   schema-versioning, copy-integrity, manifest, attempt-resolution, flags and
   16-paths findings.
   - `compare-ci` and the accuracy check take run references and rebuild
     records from copies.
   - Every raw file is written atomically, and a `copy.json` manifest is
     written last.
   - Attempts not yet completed are refused.
   - `run.json` is dropped.
   - Attempt resolution is defined.
   - The `--copies` and `--offline` vocabulary is the same in all three
     tasks.
2. **Rework the release-lock lookup.** Addresses the holder-lookup,
   skipped-job, concurrency-collision and fetch-layer findings.
   - Look up holders only for jobs that ran, keying files per job.
   - Query push runs on the same branch over a 7-day lookback, with UTC `Z`
     bounds.
   - Read jobs with `filter=all`, and accept as holders only jobs that ran.
   - Put the endpoint derivation in `release_lock.py`.
3. **Fetch the workflow that ran.** Addresses the merge-commit,
   unexpanded-matrix, zip-mapping and `workflow.py` tests findings.
   - For pull-request runs, take the merge commit from the checkout log.
   - Map skipped unexpanded matrix jobs to their workflow job.
   - Specify and test the zip mapping.
   - An unmapped API job is an error.
   - Add `test_workflow.py`.
4. **Fix step attribution, the OS and stratum rules, the decision-rule
   precedence, decimal comparison, TAP suites and nextest `LEAK`.**
5. **Make accuracy coverage figure-level, with typed output selectors.**
6. **Derive the workflow fence from the run string and the task graph.**
7. **Adapter error mapping and the fake keyed on the port; pin PP-1045's
   pass marker; naming (figure, lock wait, request count, errors base,
   `__test__`).**
8. **Usability: always print the request count, add a `Verdict:` line and a
   JSON output, and mark accuracy lines with status tokens.**

---
*Review generated by /accelerator:review-plan*

## Per-Lens Results

### Architecture

**Summary**: The ports-and-adapters shape is sound. The weaknesses lie in how
the design evolves across eight phases that merge separately: the schema, a
copy layout with no manifest, and the coupling of the fetch layer.

**Findings**: see the major and minor lists above. The lens raised:

- schema version 1 growing across phases (major)
- copy completeness by file presence (major)
- no manifest or version on the layout (major)
- release-lock rules in the fetch layer (minor)
- the enumerated workflow fence (minor)
- reach into `build_measurement` internals (minor)
- a transport placed where PP-1015 can't adopt it cleanly (minor)
- the implicit PP-1045 marker (suggestion)
- signature provenance (suggestion)

### Code Quality

**Summary**: A clean shape. The risks are in the adapter's error mapping,
the argv-keyed fake, the overloaded "figure", stringly-typed output paths,
and duplicated parsers.

**Findings**: as listed above (4 major, 8 minor, 3 suggestions).

### Test Coverage

**Summary**: Strong TDD coverage of the decision-rule boundaries. The gaps
are:

- accuracy coverage checked only per cell
- no tests for `workflow.py`
- no tests for zip mapping
- macOS paths untested for crate counting
- no test separating runs counted from runs supplied

**Findings**: as listed above (5 major, 6 minor, 2 suggestions).

### Correctness

**Summary**: The core arithmetic is right. The risks are where the rules meet
the real shape of `main.yml` and API data:

- skipped matrices
- step-second ties
- skipped concurrency jobs
- holder selection
- absent-lane precedence
- float `Fraction`
- macOS Intel
- TAP suites

**Findings**: as listed above (10 major, 7 minor, 1 suggestion).

### Standards

**Summary**: It mostly follows convention. It departs in its error base,
discriminated unions, `__test__`, the README guard tests, the mise
`description` and the fence, and some names are inconsistent.

**Findings**: as listed above (1 major, 9 minor, 2 suggestions).

### Usability

**Summary**: Cheap, idempotent re-reads with a predictable request line. The
friction is for agent callers:

- a verdict given only in prose
- record paths instead of run IDs
- the request count lost on failure
- ambiguous attempt resolution
- inconsistent flags

**Findings**: as listed above (5 major, 4 minor, 1 suggestion).

### Compatibility

**Summary**: Careful API handling and a raw copy. The risks are:

- a schema version that changes shape
- colliding concurrency files
- holder lookup depending on API defaults
- the merge-commit workflow on pull-request runs
- zip and attempt mapping
- identities across the PP-1045 boundary

**Findings**: as listed above (6 major, 5 minor).

## Re-Review (Pass 2) — 2026-12-20

**Verdict:** COMMENT

Lenses re-run: architecture, code-quality, test-coverage, correctness,
standards, usability, compatibility. Plan is acceptable but could be
improved; the two major findings below were addressed after this pass.

### Previously Identified Issues

Every lens reports its pass-1 findings resolved, with two partial
resolutions:

- 🟡 **Standards**: The workflow fence keys on task names — Partially
  resolved (the closure was walked, but still matched against names)
- 🔵 **Usability**: Figure-under-test syntax and unknown-figure guidance —
  Partially resolved (a task run in several steps could not be named)
- 🔵 **Usability**: Records from an earlier phase fail with no remedy —
  Partially resolved (the copy refusal named no remedy)
- All other pass-1 findings across the seven lenses — Resolved

### New Issues Introduced

#### Major

- 🟡 **Correctness**: Failing tests were counted in the runner summary but
  not as identities, so every red lane would look like format drift
  (Phase 3).
- 🟡 **Correctness**: Re-run attempts' critical paths included jobs carried
  over from earlier attempts (Phase 4).

#### Minor

- 🔵 **Architecture**: `RunCopy` is filesystem I/O inside the guarded core.
- 🔵 **Architecture**: Code-relative completeness would strand PP-1029's
  read-only copies after a later derivation.
- 🔵 **Architecture / Usability**: A run absent from a non-default
  `--copies` root had no rule.
- 🔵 **Code Quality**: The shared read path and request-count scaffold were
  not named.
- 🔵 **Code Quality**: The decision rule's numbers had float and `Fraction`
  representations; the reused median returns floats.
- 🔵 **Code Quality / Standards**: `LOG_PREFIX_OF` paralleled
  `LANE_RUNNERS`; two absence idioms (`Reading` and `None`) were unstated;
  `CriticalPath` against the record's kinds was unstated; test and
  location module names broke the one-to-one pattern.
- 🔵 **Test Coverage**: No case with two in-window holder candidates; the
  `--os`/`--cpus` refusals untested; the `--json` document's version and
  shape unpinned; the appendix guard could pass vacuously.
- 🔵 **Correctness**: "Jobs that could run" a lane undefined; the accuracy
  tolerance not decimal-exact; composite actions' inner `##[group]Run`
  headers; request bounds not re-derived for the 30-day lookback.
- 🔵 **Compatibility**: Unfinished candidate jobs under strict parsing; the
  manifest gaining a field in phase 4 at layout 1; no `--json` version; a
  pull-request run with no checkout unreadable.
- 🔵 **Usability**: compare-ci did not name resolved attempts;
  `IncompleteRunCopyError` named no remedy.

### Changes Made After This Pass

- Failing per-test lines are identities; failure fixtures assert
  `count == runner_reported_run`.
- Critical paths of later attempts run over the attempt's own jobs;
  `critical_path_record` composes `CriticalPath` with each kind's walls.
- Decision 5 gains the post-v1 derivation stance for preserved copies, a
  one-root rule, remedy text, a manifest fixed from phase 1 (the lookup
  window read from recorded endpoints) and rewriting an unreadable
  manifest on fetch.
- Decision 7: candidate jobs parsed leniently; tests for two in-window
  candidates and an in-progress candidate run.
- `workflow_commit` falls back to `head_sha` with its own source when no
  checkout line pair exists.
- `read_path.record_for` and `CopySource`, and a shared `counted_refusals`
  in `tasks/measure.py`.
- `comparison.py` owns `exact_spread` over fractions; `across_runs` and
  `measurement.median` are no longer reused.
- `ArmComparison` gains `schema_version` and resolved run references, with
  a committed example; `--os`/`--cpus` refusals tested; the
  `task:<job>/<task>#<step>` form and `AmbiguousFigureError`.
- "Can run a lane" defined; accuracy tolerances in exact arithmetic; the
  appendix located by heading with known-token assertions.
- Decision 13: a `##[group]Run` header advances only when it names the
  next step; a prerelease attest fixture.
- The workflow fence keys on `invoke_body` through `tasks_reached_by`.
- `SingleCheck(log_prefix)`; `None` reserved for values that do not apply;
  `test_gh_api.py`, `test_job_graph.py`, `default_record_path` in
  `locations.py`; request bounds re-derived (under 500).
- From the interrupted pass-1 work: `ci_log_contract` imported for the
  CPU-count and libtest-pass patterns; lock wait summed on critical paths
  (`lock_wait_seconds`); the work item's technical notes aligned
  (acceptance criteria unchanged).

Not adopted: splitting `RunCopy` into a pure part and a filesystem store
(minor; the reader is tested through fixture copies by design), and
registering derivations as a tuple of staged functions (suggestion).

### Assessment

No critical findings and two majors, both addressed. The plan is close to
implementation-ready; a focused pass 3 verifies the major fixes.

## Re-Review (Pass 3) — 2026-12-20

**Verdict:** COMMENT

Lenses re-run: correctness and compatibility, where pass 2's major
findings and its remaining compatibility concerns sat.

### Previously Identified Issues

- 🟡 **Correctness**: Failing tests not counted as identities — Resolved
- 🟡 **Correctness**: Re-run critical paths include carried-over jobs —
  Resolved for the path and its sums (walls: see below)
- 🔵 **Correctness**: "Jobs that could run" a lane undefined — Resolved
- 🔵 **Correctness**: Accuracy tolerance not decimal-exact — Resolved
- 🔵 **Correctness**: Composite actions' inner headers — Resolved
- 🔵 **Correctness**: Request bounds not re-derived — Partially resolved
- 🔵 **Compatibility**: Unfinished candidate jobs — Resolved
- 🔵 **Compatibility**: Manifest field added in phase 4 — Resolved (one
  stale phrase)
- 🔵 **Compatibility**: Unversioned `--json` document — Resolved
- 🔵 **Compatibility**: Pull-request run with no checkout — Resolved

### New Issues Introduced

- 🟡 **Correctness**: Lanes cut short when a sibling lane fails read as
  fallen lane counts, giving a wrong `rejected`.
- 🔵 **Correctness**: Keying lane absence by job name rejects a lane moved
  to another job.
- 🔵 **Correctness**: Gate and prerelease walls read carried-over
  completion times raw, giving negative walls in re-runs.
- 🔵 **Correctness**: The request cost omits extra logs zips and paged
  `filter=all` listings.
- 🔵 **Correctness**: `record_for` does not carry the repository.
- 🔵 **Correctness**: Online attempt resolution against a read-only root
  can pick an attempt the root lacks.
- 🔵 **Compatibility**: `HOLDER_LOOKBACK` still "recorded in `copy.json`".
- 🔵 **Compatibility**: Consumers invited to start before version 1 is
  final.
- 🔵 **Compatibility**: A fetch could downgrade a newer tool's manifest.
- 🔵 **Compatibility**: The record omits its workflow commit's source.
- 🔵 **Compatibility**: 404 detection depends on gh's stderr wording,
  which the README does not mention.
- 🔵 **Compatibility**: A filtered runs listing is capped at 1,000.

### Changes Made After This Pass

- A lane is summed per run over admitted jobs of its OS; absence means no
  admitted job of that OS ran it. A lane cut short in a job where mise
  reported a failing task is `LANE_DID_NOT_FINISH` and gives no value.
- Carried-over needs count as complete at `run_started_at` in walls; a
  carried-over target gives `TARGET_CARRIED_OVER`.
- The request cost is stated per distinct `run_attempt`; the phase 4
  manual check equals the files `copy.json` lists.
- `record_for` takes the repository; a read-only root resolves a bare
  reference from its saved attempts, with no request.
- The stale lookback phrase is gone; consumers commit nothing until phase
  8 merges; a higher `layout_version` is refused, never rewritten;
  `CiRunRecord.workflow_commit_source`; the README's gh-pin note covers
  `(HTTP 404)`; `HolderWindowTruncatedError` above 1,000 results.

### Assessment

No critical findings. The one major finding is addressed, as are the
minors. The acceptance criteria are unchanged: a lane that did not finish
is left out with its reason, like an incomplete job. The plan is ready to
implement.
