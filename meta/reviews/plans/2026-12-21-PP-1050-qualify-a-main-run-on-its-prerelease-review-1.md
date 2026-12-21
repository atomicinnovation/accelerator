---
type: "plan-review"
id: "2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease-review-1"
title: "Plan Review: Qualify a Main Run on Its Prerelease Implementation Plan"
date: "2026-12-21T09:35:26+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "safety"]
review_number: 1
review_pass: 2
tags: ["build-system", "ci", "measurement", "qualification"]
last_updated: "2026-12-21T09:39:47+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Qualify a Main Run on Its Prerelease Implementation Plan

**Verdict:** COMMENT

The plan is sound and proportionate. It adds one domain concept,
`MergeTarget`, and reuses D83's key-to-name rule instead of copying it. Its
claim that golden `48501144593` stays byte-identical was traced and holds.
Every acceptance criterion maps to a named test. The real weakness is the
one-shot, irreversible Phase 1 preservation script: it does not make each
copy depend on its own fetch being provisional, and its checksum manifest
can hash itself. The remaining findings are small naming and assertion
improvements.

### Cross-Cutting Themes

- **The irreversible preservation loop is not self-guarding** (flagged by:
  safety, architecture, correctness): the script only prints each status,
  copies whatever was fetched, and its "stop and report" would leave
  still-waiting runs unpreserved.
- **SHA256SUMS can list itself** (flagged by: safety, correctness).

### Tradeoff Analysis

- **Stop vs continue on a run that is no longer waiting**: architecture and
  correctness suggest stopping; safety points out that stopping loses the
  remaining, still-waiting runs. Continue and preserve every run that is
  still provisional, then report the rest.

### Findings

#### Major

- 🟡 **Safety / Architecture / Correctness**: Preservation loop neither checks each copy nor protects the runs still waiting
  **Location**: Phase 1, §1
  Nothing gates the fetch or the `cp -R` on the run being `waiting` or the
  copy being provisional, and stopping early can lose the other runs.

#### Minor

- 🔵 **Safety / Correctness**: SHA256SUMS can hash itself
  **Location**: Phase 1, §1
  `find` does not exclude the manifest being written.
- 🔵 **Safety**: Make the evidence root read-only on disk before trimming
  **Location**: Phase 1, §1–§2
  The next step truncates logs copied from it; a wrong-directory trim would
  destroy evidence.
- 🔵 **Code Quality**: A `None` merge target works as a mode flag
  **Location**: Phase 2, §3
  `_result_reason` nests the whole-run match inside a merge-target branch.
- 🔵 **Code Quality**: `MergeTarget.jobs` holds names; the `merge_target` keyword shadows the function
  **Location**: Phase 2, §3
- 🔵 **Test Coverage**: A judged matrix job missing only one leg is untested
  **Location**: Phase 2, §3
- 🔵 **Test Coverage**: Assert the merge target's exact job set
  **Location**: Phase 2, §3 tests
- 🔵 **Architecture**: The dependency on `main.yml`'s `prerelease` key is guarded only by prose
  **Location**: Phase 3, §3; D1
  A test over the real `main.yml` would catch a rename.

#### Suggestions

- 🔵 **Architecture**: Expose the prerelease as `Workflow.prerelease()`, like `required_checks_gate()`
  **Location**: Phase 2, §1
- 🔵 **Test Coverage**: Check the regenerated golden record's diff touches only `qualification` automatically
  **Location**: Phase 2, §5

### Strengths

- ✅ One new domain concept; D83's mapping extracted and shared, not copied.
- ✅ The merge target comes from the workflow at the run's own commit, so a
  judged job missing from the listing still counts.
- ✅ Golden `48501144593` byte-identity verified by trace; golden `7` is a
  pull-request run and keeps the whole-run judgement under test.
- ✅ `needs_closure` ends on cyclic needs; `green` correctly excludes
  skipped, cancelled and awaiting.
- ✅ Exact-tuple reason-order assertions pin the single, first `job=None`
  result reason.
- ✅ The evidence root is a non-default, read-only `--copies` root that D81
  can never touch; preservation comes first.
- ✅ The approval-outcome test asserts equal *and* qualifying records.

### Recommended Changes

1. **Guard each preservation iteration** (addresses: preservation loop):
   copy a run only if it is `waiting`, its read succeeded and its
   `copy.json` has `taken_awaiting_approval: true`; otherwise record it
   and continue; report all failures at the end.
2. **Exclude SHA256SUMS from its own manifest, then make the root
   read-only** (addresses: SHA256SUMS; read-only root).
3. **Name the domain cleanly** (addresses: mode flag; naming; prerelease
   lookup): `Workflow.prerelease()`, `MergeTarget.judged_names`,
   `MergeTarget.result_reason(jobs)`, the factory `merge_target_of`, and a
   separate whole-run result reason.
4. **Tighten tests** (addresses: exact set; real `main.yml`; golden diff):
   exact-set equality; one test over the real `main.yml`; an automated
   `jq 'del(.qualification)'` comparison.

## Per-Lens Results

### Architecture

**Summary**: Structurally sound: one domain concept in the qualification
module, built from the workflow at the run's commit; D83's mapping shared.
Two gaps: the coupling to the `prerelease` key is guarded only by prose,
and the irreversible preservation step relies on a person spotting a bad
run.

**Strengths**: workflow-at-commit derivation; shared D83 rule; confined
policy change; pure functional core; stated tradeoffs; necessary `PUSH`
gate.

**Findings**:
- 🔵 minor (medium) — Phase 3 §3; D1: Qualification's dependency on
  `main.yml`'s `prerelease` key is guarded only by prose. Add one test that
  reads the real `.github/workflows/main.yml` and asserts a push run's merge
  target exists and excludes `approve-release` and `release`.
- 🔵 minor (medium) — Phase 1 §1: The irreversible preservation loop does
  not stop on a run that is no longer waiting. Check status and
  `taken_awaiting_approval` before the copy.
- 🔵 suggestion (low) — Phase 2 §1: Expose the prerelease via
  `Workflow.prerelease()` beside `required_checks_gate()` rather than a
  generic `job_keyed` plus an exported constant.

### Code Quality

**Summary**: Small and proportionate. Main cost: a `None` merge target acts
as a mode switch, and `_result_reason` nests a match inside an if/else that
ignores `conclusion` on one branch. Small naming clash between
`MergeTarget.jobs` (names) and `jobs` (records), and the keyword shadowing
the factory.

**Strengths**: extracted `_reported_names`; immutable `MergeTarget` with
intention-revealing methods; `green` beside `ran`/`completed`;
`Sequence` over `Iterable` avoids a consumed-generator hazard; pure
functions.

**Findings**:
- 🔵 minor (medium) — Phase 2 §3: A `None` merge target works as a mode
  flag. At least split the whole-run result reason from
  `target.result_reason(jobs)`.
- 🔵 minor (high) — Phase 2 §3: `MergeTarget.jobs` holds names, and the
  `merge_target` keyword shadows the `merge_target` function. Rename the
  field and the factory.

### Test Coverage

**Summary**: Fits a high-impact bug fix: every AC maps to a named test,
red-first sequencing, and the main mutations are caught. Small gaps: a
partially listed matrix leg, and a membership test that should assert
exact equality.

**Strengths**: two-level bug reproduction; exact-tuple reason order;
unjudged-job parametrisation covers AC4; separate transitive workflow;
approval outcomes asserted equal and qualifying; automated
online-then-offline rebuild; fallback path kept under test.

**Findings**:
- 🔵 minor (medium) — Phase 2 §3: A judged matrix job missing only one leg
  from the listing is untested.
- 🔵 minor (medium) — Phase 2 §3 tests: Assert the merge target's exact job
  set, not membership.
- 🔵 suggestion (low) — Phase 2 §5: The qualification-only diff of the
  regenerated golden record is checked only by eye; compare with
  `jq 'del(.qualification)'`.

### Correctness

**Summary**: The logic holds. `needs_closure` ends on cycles;
`_reported_names` maps names as D83 does; the subset check counts skipped,
cancelled, awaiting or missing judged jobs as not green; golden
`48501144593` stays byte-identical (traced). Only the preservation script
has a gap.

**Strengths**: byte-identity of `48501144593` traced; golden `7` untouched;
`job_named` cannot raise because `read_run` already maps every listed job;
undefined needs are dropped so the target always holds the prerelease;
reason order preserved; trimmed logs remain readable.

**Findings**:
- 🔵 minor (medium) — Phase 1 §1: SHA256SUMS can hash itself.
- 🔵 minor (medium) — Phase 1 §1: Preservation loop keeps going when a run
  is no longer waiting.

### Safety

**Summary**: Mostly well designed: GET-only fetch; the evidence root is a
non-default read-only `--copies` root out of D81's reach. Gaps are in the
one-shot script: copies are not tied to a provisional fetch, "stop and
report" could leave waiting runs unpreserved, the manifest can include
itself, and the root stays writable while the next step truncates logs.

**Strengths**: preservation first; D81 cannot reach the evidence root;
golden regeneration is offline with explicit `--record`; SHA256SUMS plus
`taken_awaiting_approval` check; no release approval.

**Findings**:
- 🟡 major (medium) — Phase 1 §1: Preservation loop neither checks each copy
  nor protects the runs still waiting. Copy only on a successful,
  provisional fetch; carry on past failures; report at the end.
- 🔵 minor (medium) — Phase 1 §1: SHA256SUMS can list itself.
- 🔵 minor (medium) — Phase 1 §1–§2: Make the evidence root read-only on
  disk before trimming logs copied from it.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-21T09:39:47+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Safety / Architecture / Correctness**: Preservation loop neither checks each copy nor protects the runs still waiting — Resolved (each run preserved only if `waiting`, read succeeds, copy is `taken_awaiting_approval`; loop carries on and reports skipped runs)
- 🔵 **Safety / Correctness**: SHA256SUMS can hash itself — Resolved
- 🔵 **Safety**: Make the evidence root read-only on disk before trimming — Resolved
- 🔵 **Code Quality**: A `None` merge target works as a mode flag — Resolved (`_whole_run_result_reason` and `MergeTarget.result_reason`)
- 🔵 **Code Quality**: `MergeTarget.jobs` naming and keyword shadowing — Resolved (`judged_names`, `merge_target_of`)
- 🔵 **Architecture**: Expose the prerelease as `Workflow.prerelease()` — Resolved
- 🔵 **Architecture**: Dependency on `main.yml`'s `prerelease` key guarded only by prose — Resolved (a test over the real `main.yml`)
- 🔵 **Test Coverage**: Assert the merge target's exact job set — Resolved
- 🔵 **Test Coverage**: Regenerated golden diff checked only by eye — Resolved (`jq 'del(.qualification)'` + `cmp`)
- 🔵 **Test Coverage**: A judged matrix job missing only one leg — Not addressed by design: it follows D83's per-key instance-name fallback shared with `required_jobs`, and GitHub lists every expanded leg

### New Issues Introduced
- 🔵 **Test Coverage**: Phase 1's section order contradicted its red-first instruction — fixed (pin step moved before the trimmed copy)
- 🔵 **Test Coverage**: Exact-set test and inline workflow described too loosely — fixed (prerelease's needs listed exactly; required-job test names its job)
- 🔵 **Test Coverage**: Transitive case relied on a different workflow — fixed (its own test over the `a`/`b` workflow)
- 🔵 **Code Quality**: Approval-outcome test name overclaimed — fixed (renamed)
- 🔵 **Safety**: A failed `cp -R` was not counted, and a re-run met a read-only root — fixed (`cp` in the guarded chain; root made writable at the start)
- 🔵 **Correctness**: Phase 2 relied on `$SCRATCH` from the Phase 1 shell — fixed (§5 self-contained; manual checks set `SCRATCH`)

### Assessment
All findings are resolved or deliberately accepted, and the minor issues
the edits introduced were fixed in place. The plan is ready for
implementation.
