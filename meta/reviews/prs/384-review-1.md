---
type: "pr-review"
id: "384-review-1"
title: "[PP-1100] Pass the grouping task into the runner speed calibration, and record why none can replace it"
date: "2026-12-30T09:29:32+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:384"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "code-quality", "architecture", "documentation"]
review_number: 1
pr_number: 384
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-30T09:29:32+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #384 - [PP-1100] Pass the grouping task into the runner speed calibration, and record why none can replace it

**Verdict:** COMMENT

The code is correct and clear, and I found no problem in it. The grouping task enters once and drives the groups, the missing-figure reason, the report and the saved entry. The default output is unchanged. The ledger's figures and script agree with the research. The findings are about documents only: 3 minor and 1 suggestion, none blocking.

### Cross-Cutting Themes

- **What PP-1076 and operators inherit** (flagged by: correctness, documentation). The record is accurate in its figures. It misplaces one cause, and leaves out two things the next reader needs: that recalibration can already be asked for, and that the grouping search belongs in PP-1076's requirements.

### Strengths

- ✅ The grouping task is a required argument with no default, so no caller falls back to release-guard unawares.
- ✅ The report and the entry read the task from the result, so they cannot name a different one from the task the groups were made by.
- ✅ The test draw orders the two tasks oppositely, so a leftover use of the constant shows up.
- ✅ The ledger states its own limits: the runs left out, the overlapping draws, and that the draws cannot be repeated.

### What Was Checked

- In a copy of the code, I broke each use of the grouping task in turn: the lookup, the missing-figure reason, the entry, the three places in the report, and the call in `tasks/measure.py`. At least one test failed each time. Passing another task from `tasks/measure.py` failed all five report goldens, so the default output is pinned.
- I also broke the copied `ubuntu` entry. A wrong classifying part or probe checksum failed all five placement tests, and closing the gap between the classes failed the test for the figure in neither.
- The plan's script, run on the research document, prints the expected output exactly. The ledger's table, run lists, 30 and 7 lock split, 3.3%, 4.2%, 10.6% and 6.8% all match the appendix.
- The copied calibration file and the live one have the same sha256, `f2f1c4db…`. The research document's sha256 matches the ledger's.
- The calibration goldens are not in the diff.

Not checked: the 2,000 random draws (no script is kept), the claim that no other task of the job qualifies beyond `test:integration:deny` (the appendix holds no other task), and the CI logs behind the figures. In CI, `macos-latest` integration tests did not run: GitHub found no runner and cancelled the job. The `macos-latest` unit tests had not finished. Every other job that ran passed.

## Inline Comments

### `meta/measurements/PP-1014-experiment-ledger.md:3425-3427` — The visualiser fails because of the build lock too

**Severity**: minor | **Confidence**: high | **Lens**: correctness

The entry puts `test:integration:visualiser` with the tasks moved by contention. The research appendix shows the build lock behind most of its failure:

- The 3 slow jobs that split off (120.41, 122.34 and 128.16 s) are the 3 slow jobs where `build:cli:dev` won the lock.
- The highest fast figure, 105.0 s, is also from such a job (52395678104/2).
- Over the 30 jobs where the server build won, the class gap is −2.8%, not −18.2%.

It is also not a short compile beside the others: it takes 73 to 128 s.

**Impact**: the result stands, since the visualiser fails either way. But PP-1076 inherits this explanation, and would look for contention where the main cause is which build starts first.

**Suggestion**: say that the lock race also drives the visualiser's split and most of its overlap, and keep "contention" for release-guard and `build:cli:fixture-size`.

---

### `meta/measurements/PP-1014-experiment-ledger.md:3446-3447` — A comparison can already ask for the recalibration that cannot be done

**Severity**: minor | **Confidence**: high | **Lens**: documentation

The entry says `ubuntu` has no working way to recalibrate. It does not say that ordinary runs can already ask for it. One of the 40 jobs read, 52584867065/1, is beyond the slow class, and a comparison holding such a job reports `recalibration_needed`. The research says so; the ledger does not.

`tasks/README.md` ("When to recalibrate", line 1563) still tells the reader to recalibrate when that happens. This PR does not touch it.

**Impact**: someone who follows the README would push at least 20 `ubuntu` repetitions for a calibration that this entry says would almost certainly not hold.

**Suggestion**: add one sentence here, and one to that README paragraph: `ubuntu` cannot be recalibrated until PP-1076 lands, its committed classes stay in force, and this entry says why.

---

### `meta/work/PP-1076-make-the-runner-speed-probe-separate-multi-core-speed.md:274-279` — PP-1076 takes over the search only in a dependency note

**Severity**: minor | **Confidence**: medium | **Lens**: documentation

The search for a grouping figure is handed over here, but Requirement 1's list of directions to evaluate has none for grouping. One of them, a larger calibration experiment, is the direction this PR's research argues against: the 10% rule compares neighbours, so more repetitions make two groups less likely. The note also cites the research and not the ledger entry that holds the decisions.

**Impact**: someone who works from PP-1076's requirements could spend its 40-repetition budget on a calibration with no task to group on.

**Suggestion**: add the grouping figure or rule to Requirement 1's directions, to be settled before any calibration experiment is pushed, and cite the ledger entry here.

---

### `meta/measurements/PP-1014-experiment-ledger.md:3373-3374` — The figure that once worked is not given for comparison

**Severity**: suggestion | **Confidence**: medium | **Lens**: documentation

The template's field asks for the calibration experiment and its run IDs. This entry names `speed-calibration-ubuntu-2` only in its heading, and never says how long the figure that worked was. The research does: release-guard took 720 to 1127 s there, with a 12.1% class gap.

**Suggestion**: name its runs (51554964779 and 51554964640) and give that range and gap. The reader of PP-1076 then learns how long a compile once separated the classes, not only that no long one is left.

## Per-Lens Results

### Correctness

**Summary**: The grouping task is passed correctly from `calibrate_speed` to every place that uses it. The text of the missing-figure reason is the same after the change from an enum to a dataclass. The lens found nothing; the visualiser finding came from the orchestrator's own reading of the appendix.

### Test Coverage

**Summary**: Every place that uses the grouping task has a test that fails if it regresses. No findings.

### Code Quality

**Summary**: Small, clear change with no added comments and one production reader of the constant. No findings.

### Architecture

**Summary**: The seam is in the right place, and the task given cannot differ from the one used. Restructuring is left to PP-1065. No findings.

### Documentation

**Summary**: The ledger entry is accurate against the research, the work items and the PR description. The lens raised the README's "When to recalibrate" text as major. It was lowered to minor and merged with the related ledger finding, because following it wastes CI runs but cannot write a wrong calibration.

---
*Review generated by /accelerator:review-pr*
