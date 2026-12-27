---
type: "pr-review"
id: "342-review-1"
title: "[PP-1063] Close the runner speed work with the macOS probe check and the live top-up"
date: "2026-12-25T12:58:34+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:342"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["test-coverage", "correctness", "documentation", "code-quality"]
review_number: 1
pr_number: 342
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-25T12:58:34+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #342 - [PP-1063] Close the runner speed work with the macOS probe check and the live top-up

**Verdict:** COMMENT

Both test fixes now pin what their criteria say. We ran the fixtures through the production code. On the new one-class fixture, `compare_arms_pooled` rejects and the per-class rule accepts; on the old fixture, both accept. The before-probe test fails whether unprobed records are pooled into the class (9 baseline runs), dropped with the whole side (0), or dropped without being listed. The live evidence also checks out against GitHub: the five E1 macOS runs' probe steps took 11, 15, 13, 16 and 11 s, every attempt commit's parent is `6b5ce800`, and run 51706407896's rep 6 runs the probe straight after the CPU-count step. What is left is evidence bookkeeping. One open follow-up still states the old budget, one evidence note claims more than its test asserts, and a few ticks keep notes they have outgrown.

### Cross-Cutting Themes

- **The pooled contrast is claimed but not asserted** (flagged by: test-coverage, code-quality, correctness, documentation): the work item says the same arms are rejected when `compare_arms_pooled` judges them. That is true, but the test only checks the fixture's medians by hand.
- **PP-1068 still states the 15 s macOS budget** (flagged by: documentation, correctness): this PR names PP-1068 as the owner of the Intel miss, but D83 did not reach it.
- **Ticks with outgrown notes** (flagged by: documentation, correctness, test-coverage): several newly ticked criteria still open with "Left open", "Not run" or "Deferred … no follow-up item" notes. The validation report also names different evidence than the plan for the dry-run criterion.

### Strengths

- ✅ `test_one_judged_class_decides_while_the_other_is_too_thin` now tells the two rules apart. Pooled, the candidate median is 900 s against 835 s, over the 876.75 s limit. Within the fast class it is 725 s, under the baseline's lowest figure of 800 s. The `(6, 6)` runs assertion also catches slow runs leaking into the fast class.
- ✅ `test_records_from_before_the_probe_are_left_out_never_pooled` mixes probed and unprobed records on one side. It asserts the class's runs and the left-out reasons by their domain enums.
- ✅ The ledger entry `e1-release-guard-macos-2` carries every run ID, CPU count, probe figure, checksum and step time, and each matches the GitHub API.
- ✅ The top-up table's class counts and shortfall arithmetic agree row by row. The single-core figures fall inside the committed calibration's widened spans.
- ✅ The README sentence is pinned by `test_runner_speed_probe_is_documented`. Every test cited as evidence in the work item, the plan, D82 and D83 exists under the name given.

### General Findings

- 🔵 **Test Coverage / Correctness**: Some criteria were left open before this PR because their evidence fell short, and they are now ticked with only a new justification:
  - the E1-draw fixture's medians are "close to, not equal to" E1's
  - the uneven-draw fixture's spans differ from E1's ranges
  - the one-class-rejects criterion's accepted and within-noise cases are pinned only through the verdict mapping
  - the post-merge criterion names `measure:compare-ci`, but no two-class golden exists

  Each note says so openly. Either amend the criterion text to the level the evidence actually reaches, as was done for D82, or bring the fixtures and golden up to the text.

### Dropped in verification

- Correctness: "candidate rep 7's step took 16.07 s, not 16.08 s". Dropped because the quoted timestamps are rounded to hundredths, so the true interval can be 16.08 s.
- Correctness: "the probe-budget tick is contradicted by the Intel macOS evidence". Dropped as a finding because the Intel miss was accepted by the user on 2026-12-24 and is owned by PP-1068. Only the stale "Left open for a decision" wording is kept, folded into the outgrown-notes comment.

## Inline Comments

### `meta/plans/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md:4156-4158` — D83 did not reach PP-1068, which still states a 15 s macOS budget
**Severity**: major | **Confidence**: high | **Lens**: Documentation / Correctness

🟡 **Documentation / Correctness**

D83 raises the macOS probe budget to 20 s, and this PR names PP-1068 as the owner of the Intel macOS miss. But `meta/work/PP-1068-size-the-runner-speed-probe-s-workload-for-intel-macos.md` still says 15 s:
- the Summary and Context (lines 31, 41 and 43)
- Requirement 1: "at most the macOS budget (15 s)" (line 56)
- Requirement 4: "The `macos-latest` workload's time stays within its 15 s budget" (line 64)
- its first acceptance criterion, "the step takes at most 15 s" (line 70)

**Impact**: Whoever picks up PP-1068 will size the Intel workload against a budget D83 has replaced, and its acceptance criterion will judge the result against the wrong number.

**Suggestion**: Move PP-1068's budget references to 20 s, citing D83, and add the file to D83's "Enforced at" list. If Intel is meant to keep a stricter target, say so in D83.

---

### `tests/unit/tasks/shared/ci_timing/test_comparison.py:2714-2718` — The pooled contrast is checked on the fixture, not through compare_arms_pooled
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage / Code Quality / Correctness / Documentation

🔵 **Test Coverage / Code Quality / Correctness / Documentation**

This block recomputes the pooled medians with `exact_spread` and compares them against a hand-written 5% threshold. It copies the two lines from `test_equal_arms_on_an_uneven_draw_are_within_noise` and leaves out the pooled rule's 2 s floor. Yet the work item's evidence for this criterion says "Judged pooled, by `compare_arms_pooled`, the same arms are rejected on that median." That claim is true: running these arms through `compare_arms_pooled` gives `rejected`, and the old fixture gives `accepted`. But no test asserts it.

**Impact**: If the pooled rule's ratio or floor changes, this check keeps passing even if the fixture no longer separates pooled from per-class judging. The work item's "Pinned by" note would then be wrong, and no test would fail.

**Suggestion**: Assert the contrast through the existing `_compare_pooled` helper, so the work item's note becomes true and the hand-written threshold can go:

```python
pooled = _compare_pooled(
    [_speed_run(100, Arm.BASELINE, baseline)],
    [_speed_run(200, Arm.CANDIDATE, candidate)],
    RELEASE_GUARD_FIGURE,
    stratum=UBUNTU,
)
assert pooled.verdict is Verdict.REJECTED
```

If you'd rather not, reword the work item's note to say only that the pooled candidate median is more than 5% above the baseline's.

---

### `tests/unit/tasks/shared/ci_timing/test_comparison.py:3257-3269` — Assert the verdict and which records were left out
**Severity**: suggestion | **Confidence**: high | **Lens**: Test Coverage / Code Quality

🔵 **Test Coverage / Code Quality**

The rewrite dropped the verdict assertion without replacing it. The left-out check also projects only `(arm, reason, speed.reason)`, filtered on `entry.speed is not None`, so it does not say which three records were left out. Run against the current code, the verdict is `within noise`, and the left-out entries are runs `100/1`, `101/1` and `102/1`.

**Impact**: Two regressions would pass unnoticed. In one, the left-out unprobed records still sway the side's verdict. In the other, a different three baseline records are left out.

**Suggestion**: Add `assert comparison.verdict is Verdict.WITHIN_NOISE`, and include the entry's run in the projected tuple so the expectation names runs 100 to 102.

---

### `meta/validations/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class-validation.md:23` — Validation names different evidence than the plan for the dry-run criterion
**Severity**: minor | **Confidence**: high | **Lens**: Documentation / Correctness

🔵 **Documentation / Correctness**

This line says the generated repetition job "was checked with `ci-experiment:generate` in place of a dry-run push". The plan ticks that criterion on different, newer evidence: the live job `top-up-check-ubuntu-1 / candidate / ubuntu-latest / rep 6` in run 51706407896, which `ci-experiment:push` generated. We confirmed through the GitHub API that its step 6, the probe, ran straight after step 5, the CPU-count step. The `generate` check was the earlier, pre-merge evidence and is not what closed the criterion.

**Suggestion**: Say the job was checked live in run 51706407896 in place of a dry-run push, after the earlier `ci-experiment:generate` checks.

---

### `meta/plans/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md:1110-1115` — Newly ticked criteria still open with notes the tick has outgrown
**Severity**: minor | **Confidence**: high | **Lens**: Documentation / Correctness

🔵 **Documentation / Correctness**

Several criteria ticked in this PR keep their earlier notes ahead of the new evidence, and those notes now read against the tick:
- this one: "It does not hold on `macos-15-intel` … Left open for a decision", which the user's acceptance has since settled
- the dry-run criterion below: "(Not run: …)"
- Phase 5's macOS check (around line 1570): "Deferred … No follow-up item exists yet"
- the work item's 3-CPU macOS criterion (around line 487): "No follow-up item owns it yet"

**Impact**: Someone auditing the closed item meets "does not hold", "not run" or "deferred" first, and has to read every note in order to see that the tick is real.

**Suggestion**: Mark the earlier notes as superseded, or replace them now that the checks are done. Here, replace "Left open for a decision" with the accepted outcome.

---

### `meta/work/PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md:617-626` — Criterion names measure:compare-ci but is ticked on comparison- and report-level tests
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage / Correctness

🔵 **Test Coverage / Correctness**

The criterion says `measure:compare-ci` judges the other class alone, reports one too thin and prints each side's runs per class. The tick rests on `compare_arms` tests and a `comparison_report` test, and the note says "No `measure:compare-ci` golden covers two classes." Before this PR the criterion was left open for that gap.

**Impact**: The wiring the criterion names is not exercised for a two-class, partly probed post-merge draw: the task's classification, stratum and report put together. If the task fell back to pooled judging for `main.yml` records, every cited test would stay green.

**Suggestion**: Add one two-class `measure:compare-ci` golden that includes some unprobed before-merge records. Alternatively, amend the criterion to name the comparison and report layers it is actually pinned at.

---

### `meta/prs/342-description.md:67-68` — 'About 16 to 18 per push' misstates the recorded request counts
**Severity**: minor | **Confidence**: high | **Lens**: Documentation / Correctness

🔵 **Documentation / Correctness**

The plan's implementation notes record about 12 and 13 requests for the first two pushes, 16 and 18 for the two-run top-up, 25 and 21 for the single-candidate top-ups, and 11 for the final re-run. Only the two-run top-up falls in 16 to 18. The same sentence is in the PR body.

**Suggestion**: Write, for example, "about 16 and 18 for the two-run top-up (11 to 25 across all pushes), and at most 298 in the hour against a limit of 1,000".

---

## Per-Lens Results

### Test Coverage

**Summary**: Both reworked tests now fail under the plausible wrong implementations: pooled judging flips the verdict, slow runs leaking into the fast class break `(6, 6)`, and pooling, dropping or discarding the unprobed records each fail the before-probe test. Remaining gaps: the pooled rejection is not exercised through production code, the before-probe test no longer asserts a verdict, and some ticks rest on disclosed substitute evidence.

**Comments**: pooled contrast re-derived inline (minor); verdict and left-out identity not pinned (suggestion); compare-ci criterion ticked on unit evidence (minor). **General**: E1-draw and uneven-draw fixtures diverge from the criterion text (minor).

### Correctness

**Summary**: Arithmetic verified: the pooled medians 900 vs 835 exceed the 876.75 limit; fast class 725 vs a minimum of 800; the top-up table and shortfalls are consistent; the single-core figures lie inside the widened spans. The remaining problems are evidence and consistency gaps.

**Comments**: probe-budget tick vs Intel evidence (reframed, see Dropped); pooled claim not pinned (minor); validation vs plan evidence (minor); PR description request counts (minor); 16.08 vs 16.07 s (dropped). **General**: PP-1068 still states 15 s (minor); stale deferral notes (suggestion); ticks on weaker evidence (suggestion).

### Documentation

**Summary**: The budget moves to 20 s consistently within PP-1063's documents, and the live checks are recorded with self-consistent figures. One real miss: PP-1068 still states 15 s. There are also smaller accuracy issues.

**Comments**: D83 misses PP-1068 (major); compare_arms_pooled claim unpinned (minor); superseded notes on ticked criteria (minor); validation vs plan disagree on the dry-run evidence (minor); PR description request counts (minor).

### Code Quality

**Summary**: Both fixes make their tests able to fail, and they follow the neighbouring tests' style. The pooled check copies inline arithmetic when a `_compare_pooled` helper exists, and the left-out assertion's filter and `* 3` are implicit.

**Comments**: pooled check rebuilt by hand (minor); evidence note overclaims compare_arms_pooled (minor); left-out assertion filter (suggestion). **General**: the fast-class margin is implicit (suggestion, folded into the pooled-contrast comment).

---
*Review generated by /accelerator:review-pr*
