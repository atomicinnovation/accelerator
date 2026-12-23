---
type: "pr-review"
id: "330-review-1"
title: "[PP-1015] Record the harness's live A/A checks and close the work item"
date: "2026-12-23T01:32:31+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:330"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["documentation", "correctness", "standards", "test-coverage"]
review_number: 1
pr_number: 330
tags: ["build-system", "ci", "experiments"]
last_updated: "2026-12-23T01:32:31+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #330 - [PP-1015] Record the harness's live A/A checks and close the work item

**Verdict:** COMMENT

The recorded Phase 9 evidence holds up well: I checked the ledger's run IDs, branches, conclusions, repetition timings (medians 94/79 s, minima 79/74 s, maxima 97/96 s), overlap windows, peak concurrency (4, gates included), CPU-count and cache-restore log lines, the changed-step marker, both gate annotations, and the absence of cache entries on every `aa3-*` ref against the Actions API, and they match. The findings are a factual slip in step 8 (a skipped job's name), a stale and mis-stated precondition for the deferred step 10, a "no bias" claim that one A/A cannot carry, and a few places where the validation and D98 drifted from the rest of the PR.

### Cross-Cutting Themes

- **Step 8's skipped-job name** (flagged by: correctness, documentation, test coverage) — the run shows the unexpanded `${{ matrix.os }} / rep ${{ matrix.rep }}` name, which also qualifies the naming criterion's evidence.
- **Step 10's precondition** (flagged by: correctness, documentation, test coverage) — caches now stand at about 266.7 GB against the 250 GB limit, and D89's condition is "usage plus 20 GB within the limit", not "free 20 GB"; the text is repeated in four documents.
- **Validation drift** (flagged by: documentation, correctness) — the changed-files statement, the "box left to that step" recommendation and the slug deviation line no longer match the PR.

### Tradeoff Analysis

- **Rich evidence vs template shape**: the iteration's step-by-step appendix is what makes the record checkable (documentation, test coverage value it), but it sits outside the template's fields (standards). Either is defensible; say which in the ledger's preamble so PP-1043's entries follow one rule.

### Strengths

- ✅ Every cited run ID, conclusion, timing and annotation checked against the Actions API matches the ledger.
- ✅ The iteration fills all twelve template fields in order with in-vocabulary values; "rejected" follows from the falsifier.
- ✅ Each ticked acceptance criterion cites the ledger step and its run IDs; the opt-in saving criterion is left open with named owners rather than closed on thin evidence.
- ✅ D98 and D99 record the two departures from the plan's literal commands, with alternatives and costs.
- ✅ The failed-closed `aa-` and `aa2-` attempts are kept with their run IDs, and the plan's duplicated account of the second is merged.
- ✅ Step 7 and 8 refusals are read back through `RunTracker.gate_reasons`, and the exit-75 transient reading matches the harness.

### General Findings

- 🔵 **Test Coverage / Documentation**: the "never-ran repetition counted as landed" defect is referenced in the PR description ("being fixed") and validation ("being captured") without a work item, and no item for it exists on `main` yet. Capture it and cite its ID in both places before a top-up relies on the landed count.

### Additional Findings

- 🔵 `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md:3446` — D98's Enforced-at anchor nests backticks, so it renders garbled (the explore-pr parser still reads it); use a double-backtick span (Standards)
- 🔵 `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md:3447` — D98/D99 'Pinned by' restates the Enforced-at location; elsewhere the plan writes `none; <reason>` (D88) (Standards)
- 🔵 `meta/measurements/PP-1014-experiment-ledger.md:179` — Step 6 cites `--candidate 144a261a`, which was never pushed (GitHub returns 422); name the pushed attempt commits or the marker step instead (Documentation, Correctness)
- 🔵 `meta/work/PP-1015-build-the-ci-experiment-harness-and-ledger.md:267` — Naming/CPU-count evidence covers the 12 attempt-1 jobs, not the top-up's gate attempt 2 and rep 6 (Correctness)
- 🔵 `meta/measurements/PP-1014-experiment-ledger.md:94` — No test checks that recorded ledger entries follow their kind's template; a parametrised test over `## Iterations` would pin this entry through the expected merge conflict (Test Coverage)


## Inline Comments

### `meta/measurements/PP-1014-experiment-ledger.md:212-214` — Step 8 quotes a repetition job name the run does not have
**Severity**: major | **Confidence**: high | **Lens**: Correctness, Documentation, Test Coverage

🟡 **Correctness / Documentation / Test Coverage**

Step 8 names the skipped repetition `aa3-direct-macos / candidate / ubuntu-latest / rep 1` (157283460086). The jobs API for run 50948930316 shows that job as `aa3-direct-macos / candidate / ${{ matrix.os }} / rep ${{ matrix.rep }}`: GitHub never expands the matrix of a job skipped behind a failed gate. Step 7's skipped repetition (run 50873464441) and the skipped repetitions of the failed `aa-check-cli` and `aa2-check-cli` attempts carry the same unexpanded name.

**Impact**: this line reads as observed but was inferred, and it hides a real exception to the naming criterion ticked in the work item (`<slug> / <arm> / <os> / rep <n>`): that format holds only for repetitions that ran. Anything that matches repetition names after a refused attempt, such as the history read behind the "never-ran repetition counted as landed" defect, sees the template name.

**Suggestion**: quote the name the run shows, and say that a repetition skipped behind a failed gate keeps its unexpanded matrix name, so step 3's naming evidence covers only repetitions that ran.

---

### `meta/measurements/PP-1014-experiment-ledger.md:223-226` — Step 10's cache figure is stale, and "frees at least 20 GB" is not D89's condition
**Severity**: major | **Confidence**: high | **Lens**: Correctness, Documentation, Test Coverage

🟡 **Correctness / Documentation / Test Coverage**

D89 admits a saving push only when usage plus the 20 × 10^9-byte quota fits within the limit. At the recorded 236 GB that needed about 6 GB freed, not 20. Today the condition is further away than either figure suggests: `actions/cache/usage` reports 266,683,214,668 bytes (about 266.7 GB, 560 entries) against `actions/cache/storage-limit`'s 250 GB, so roughly 37 GB must go before step 10 can run.

The same "about 236 GB … frees at least 20 GB" text is repeated in the validation (line 46), the work item's pending criterion (line 280) and the PR description; it originates in D89's Cost.

**Impact**: the deferral still holds, but whichever of PP-1017, PP-1016 or PP-1028 inherits step 10 is told the wrong precondition.

**Suggestion**: state the condition as D89 defines it (usage plus the 20 GB quota within the limit) with a dated usage reading, rather than a fixed amount to free, in all four places.

---

### `meta/measurements/PP-1014-experiment-ledger.md:113-117` — One A/A that was not accepted cannot show the rule has no bias
**Severity**: minor | **Confidence**: medium | **Lens**: Correctness, Test Coverage

🔵 **Correctness / Test Coverage**

"The decision rule did not accept the A/A candidate, so it shows no bias" rests on one pair of 5 repetitions per arm. Bias, or a false-acceptance rate, is a property of the rule across many A/A samples; one "within noise" verdict shows only that this sample produced no false acceptance. The same claim appears in the PR description and the validation. **Measured saving: none** also discards what the run measured: the identical candidate's job median was 15 s (about 16%) below the baseline's (79 against 94 s).

**Suggestion**: reword to "the rule did not accept this A/A candidate (no false acceptance observed)", and record the measured difference judged as noise (median −15 s). That spread is a useful reference for how large a real saving must be on `check-cli`.

---

### `meta/work/PP-1015-build-the-ci-experiment-harness-and-ledger.md:256` — Overlap criterion's evidence does not show two of its preconditions
**Severity**: minor | **Confidence**: medium | **Lens**: Correctness

🔵 **Correctness**

The criterion is conditioned on "no real run queued or in progress" and on "a `max-parallel` of 2 each", but the evidence cites only first-attempt admission and the overlapping windows; the ledger records neither precondition. The tick is right — the generated `ci-experiment.yml` on `ci-experiment/aa3-check-cli/baseline/1` has `max-parallel: 2`, and 4 concurrent repetitions agrees with it — but the record does not show it.

**Suggestion**: add the `max-parallel: 2` reading and the real-run state at push time (for example the gates' budget readings) to ledger step 2, and cite them here.

---

### `meta/validations/2026-12-20-PP-1015-ci-experiment-harness-and-ledger-validation.md:68-69` — Validation understates what the stack changes
**Severity**: minor | **Confidence**: high | **Lens**: Documentation, Correctness

🔵 **Documentation / Correctness**

"The stack changes only `meta/` (the ledger and the plan)" was true when written but no longer is: the PR also changes the work item, this validation, `meta/prs/330-description.md` and `.accelerator/state/integrations/linear/last-sync.json`, which is outside `meta/`.

**Suggestion**: say that no code under `tasks/` or the workflows changed and that the PR touches only `meta/` documents and the Linear sync state, rather than listing files.

---

### `meta/validations/2026-12-20-PP-1015-ci-experiment-harness-and-ledger-validation.md:106` — Recommendation says the "PP-1015 moved to done" box is left open, but this PR ticks it
**Severity**: minor | **Confidence**: high | **Lens**: Documentation, Correctness

🔵 **Documentation / Correctness**

The recommendation leaves the plan's "PP-1015 moved to done" box "to that step", yet the same PR ticks the box (plan line 1859) and sets the work item's status to `done`. Read alone, the validation suggests a closing step is still outstanding.

**Suggestion**: record that PP-1015 is closed in this PR, or drop the recommendation.

---

### `meta/validations/2026-12-20-PP-1015-ci-experiment-harness-and-ledger-validation.md:19-22` — Superseding validation drops the mutation-check record
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

🔵 **Test Coverage**

The rewrite replaces the earlier report's mutation table (seven mutations, two survivors fixed by new task-body tests, and the accepted `_live_ports` composition-root survivor) and the 796-test `ci_experiment` run with one clause. The report now marked `result: pass` no longer says what the suite is known not to catch, or why `_live_ports` is left unit-untested.

**Suggestion**: carry the phases 1–8 results and the mutation table forward under a "Carried forward from the 2026-12-20 validation" heading, or at least keep the accepted-survivor line.

---

### `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md:3441-3443` — D98's slug list omits step 8's `aa3-direct-macos`
**Severity**: minor | **Confidence**: high | **Lens**: Documentation, Correctness

🔵 **Documentation / Correctness**

D98 lists the fresh slugs as `aa3-check-cli`, `aa3-changed-step` and `aa3-direct-write` for steps 5–7, but step 8 also ran under a fresh slug, `aa3-direct-macos` (run 50948930316). The validation's deviation line ("Steps 1, 5, 6 and 7 ran under `aa3-*` slugs", line 76) has the same gap, so a reader rebuilding the experiment's refs from either would miss step 8's branch.

**Suggestion**: add `aa3-direct-macos` (step 8) to both.

---

### `meta/measurements/PP-1014-experiment-ledger.md:128-134` — First iteration carries ~95 lines outside the template's fields
**Severity**: minor | **Confidence**: medium | **Lens**: Standards

🔵 **Standards**

The ledger's preamble says to copy the kind's template and fill in every field, and the Gate-change parser treats text outside an entry's fields as malformed. This first Iteration entry adds a paragraph about earlier attempts and a ten-bullet "Phase 9 observations" list after its fields. As the first real entry it will be copied as the precedent, and PP-1043's branch edits the same file.

**Suggestion**: either move the step-by-step evidence to the plan or validation (which already has a per-step table) and keep the entry to its fields, or state in the preamble that an entry may carry supporting notes after its fields.

---

### `meta/measurements/PP-1014-experiment-ledger.md:219-222` — Step 9 bullet: a 117-column line and an undated re-run time
**Severity**: minor | **Confidence**: high | **Lens**: Standards, Documentation

🔵 **Standards / Documentation**

Line 220 runs to 117 columns, where the text "step 8's added when it ran on 2026-12-22" was inserted without re-flowing; the repo wraps at 80. The same bullet says the comparison "was re-run at 23:40" with no date, while it also refers to 2026-12-22, so the day is ambiguous.

**Suggestion**: re-flow the bullet to 80 columns and give the re-run as a full UTC timestamp.

---

## Per-Lens Results

### Documentation

**Summary**: Careful audit trail tying each Phase 9 step to run IDs; a few claims wrong or stale: step 8's skipped job name, the 236 GB cache figure, the validation's changed-files and "box left to that step" statements, and D98's slug list.

**Comments**: step 8 job name (major); step 10 cache figure (major); validation line 106 (minor); validation lines 68-69 (minor); D98 slugs (minor); step 6 unpushed candidate commit (suggestion); step 9 undated re-run (suggestion).

**General Findings**: the never-ran repetition bug is referenced without a work item ID (minor).

### Correctness

**Summary**: Run IDs, conclusions, timings, overlap, annotations and the exit-75 reading match the run facts and the harness; "rejected" is in vocabulary. One factual error (step 8 job name) and several evidence gaps and overreaches.

**Comments**: step 8 job name (major); step 10 cache figure and D89 arithmetic (minor); "shows no bias" (minor); overlap criterion preconditions (minor); naming evidence 12 of 14 jobs (minor); concurrency counts repetitions not experiment jobs (minor; dropped on verification: the peak including both gates is also 4); validation changed-files (minor); D98 slugs (suggestion).

**General Findings**: step 6's candidate commit 144a261a is not on GitHub (minor).

### Standards

**Summary**: The ledger entry, D98/D99 and frontmatter transitions follow the conventions; small deviations.

**Comments**: line 220 exceeds 80 columns (minor); iteration prose outside template fields (minor); D98 anchor nests backticks (minor); D98/D99 Pinned by restates Enforced at (suggestion); PR description wrapping (suggestion; dropped on verification: recent meta/prs descriptions routinely exceed 80 columns, so no such convention).

### Test Coverage

**Summary**: Live evidence covers every ticked criterion; opt-in saving correctly left open with owners. Gaps: step 8 job name, dropped mutation record, single-A/A overreach, no regression test for ledger entries.

**Comments**: step 8 job name (minor); validation drops mutation record (minor); "shows no bias" (minor); ledger entry template test (suggestion).

**General Findings**: never-ran repetition defect has no work item or failing test (minor); stale cache figure (minor).

---
*Review generated by /accelerator:review-pr*
