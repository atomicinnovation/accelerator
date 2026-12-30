---
type: "pr-review"
id: "386-review-1"
title: "[PP-1022] Record the merge-to-prerelease comparison and close the item"
date: "2026-12-30T10:24:25+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:386"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "documentation", "standards", "safety"]
review_number: 1
pr_number: 386
tags: []
last_updated: "2026-12-30T10:24:25+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #386 - [PP-1022] Record the merge-to-prerelease comparison and close the item

**Verdict:** COMMENT

The record is honest about the result, and its figures are right. Every run time, median and difference in the comparison was recomputed from the saved records and GitHub's job times, and all match. The judged rise of 155.5 s is plainly called a regression and a shortfall, and the user's decision of 2026-12-30 is stated correctly and consistently. One part needs correcting: the split of the rise into about 97 s known and 57 s unexplained does not hold for these runs. The verdict and the decision do not depend on that split.

### Cross-Cutting Themes

- **The breakdown of the rise** (flagged by: Correctness, Documentation) - the 97 s is subtracted from a median that includes two runs already carrying its fix, and the job medians do not add up to the judged figure.
- **Closing sentence in the validation report** (flagged by: Correctness, Documentation, Safety) - "every criterion is met" leaves out the two plan boxes that stay unticked on purpose.

### Strengths

- ✅ Each working time is the prerelease job plus the longest needed job, and all stated medians follow, on both the 6-run and 8-run before sides.
- ✅ The unfavourable like-for-like reading is the one judged. The flattering all-8 reading is shown beside it, with the reason it is not used.
- ✅ The 42 s limit follows from the recorded prediction: 40 s plus 2 s.
- ✅ `measure:check-coverage`, run again offline over the same three runs, reports `Coverage: holds`.
- ✅ Both newly ticked criteria have evidence, and the logs confirm the guard checks in `-pre.149` to `-pre.152` and `-pre.154`.
- ✅ Closing `release-guard-canary-macos` and `-macos-2` is right. Each has a recorded decision, `-macos-3` carries the verdict, and "complete, without a verdict" follows earlier closures.
- ✅ No cause is claimed for the unexplained part.

### General Findings

- 🔵 **Documentation** (suggestion): some older text still reads as open in the closed records. In the plan's Phase 7 step 5, the asset-scan bullet (line 2550) and the coverage bullet (line 2560) still wait on the user, and the ledger's coverage note of 2026-12-28 (line 1888) still waits on PP-1095. A short dated pointer beside each would help.

### Additional Findings

- 🔵 `meta/validations/2026-12-26-PP-1022-redesign-release-guard-validation.md:82` - New list entries are split from their list by a blank line (Standards, suggestion)
- 🔵 `meta/measurements/PP-1014-experiment-ledger.md:2136` - The analysis of 2026-12-29 names other contributors to macOS's `test:unit:tasks`; a pointer to it, as possible and not measured here, would help the reader (Correctness, suggestion)

## Inline Comments

### `meta/measurements/PP-1014-experiment-ledger.md:2130-2137` - The 97 s / 57 s split does not hold for these runs

**Severity**: major | **Confidence**: high | **Lens**: Correctness, Documentation

The 57 s is 154 s minus 97 s, but those two figures describe different things.

- The 97 s is PR #358's full cost, from the pull-request comparison. The 154 s is a median over 8 after runs, and two of them (`-pre.152` and `-pre.154`) already carry PP-1106's fix for that cost.
- Over the 6 after runs without the fix, the macOS unit job's median is 1612 s, a rise of 277.5 s. Taking 97 s off leaves about 180 s, not 57 s. Working time over those 6 runs is 3706.5 s, a rise of 323.5 s.
- The two runs with the fix take 1335 s and 1255 s in that job, against a median of 1334.5 s before.
- The job medians do not add up to the judged figure either: -88 s and +154 s make +66 s, not +155.5 s. Yet lines 903-904, 1387 and 2395-2396, and D51's Cost, call the 57 s a part of the 155.5 s.

**Impact**: "about 57 s" reads as an approximate remainder of the judged rise. It is not one, and it may understate what is unexplained. The judged 155.5 s, the shortfall and the user's decision do not depend on it.

**Suggestion**: keep the verdict and the decision. Say that the 97 s cannot be subtracted from this median, that the unexplained part is not quantified, and that changes in medians do not sum. Give the 6-run and 2-run figures beside it, as small samples with no cause claimed. Make the same change in the work item, D51 (its `Enforced at` quotes this text), the validation report and the PR description. Tell the user, because the acceptance quotes the 57 s.

---

### `meta/plans/2026-12-26-PP-1022-redesign-release-guard.md:3275` - The 97 s is stated as fact outside the ledger

**Severity**: minor | **Confidence**: high | **Lens**: Documentation

D51 says about 97 s of the rise "is" the shortfall of D46 and D49. The work item (lines 746-747) and the validation report (lines 93-94) say the same. The ledger is more careful: the 97 s "is put down to" that shortfall, and was not measured again in these runs.

**Suggestion**: use the ledger's wording in all three places.

---

### `meta/validations/2026-12-26-PP-1022-redesign-release-guard-validation.md:124-125` - "Every criterion is met or decided by the user" has an exception

**Severity**: minor | **Confidence**: high | **Lens**: Correctness, Documentation, Safety

The plan is `done` with two Phase 6 boxes unticked: step 4 and its success criterion, `measure:check-coverage` over the experiment's own runs. The tool cannot count those runs, so the mapping was checked by hand. Only the PR description says the boxes stay unticked on purpose.

**Suggestion**: name the exception here, so a later reader does not take it for forgotten work.

---

### `meta/validations/2026-12-26-PP-1022-redesign-release-guard-validation.md:85-86` - The deviations list leaves out the change of measure

**Severity**: minor | **Confidence**: high | **Lens**: Documentation

This bullet records 6 runs instead of 8, but not that the comparison is judged by working time. Requirement 5 still defines it as "the elapsed time from a merge commit's push to its prerelease publishing".

**Suggestion**: add "judged by working time, without queue and lock waits, on the user's decision" to the bullet.

---

### `meta/work/PP-1022-redesign-or-remove-release-guard.md:671-673` - The first stable release has no named follow-up

**Severity**: minor | **Confidence**: medium | **Lens**: Safety

The item records that the `release` job "has not run since the merge", and it now closes. The validation report does not list this as a remaining issue, and no open item is named to check it.

**Impact**: the new checks are shown working only on the prerelease path. A fault specific to the stable path would first show during a stable release.

**Suggestion**: list it under the validation report's Potential Issues, and name an open item that will check the first stable release's log.

---

### `meta/measurements/PP-1014-experiment-ledger.md:2157-2159` - Record the guard checks for the hand-published -pre.153 too

**Severity**: minor | **Confidence**: high | **Lens**: Safety

`-pre.153` was published by hand after its job failed, and it is the one post-merge prerelease missing from this bullet. The evidence exists: job 163043618458's log shows the canary scan seeing the marker on all four triples and both build-stamp checks passing. The job then failed in its "Finalise prerelease" step.

**Suggestion**: add that sentence, so the release that left the automated path is covered as well.

---

### `meta/measurements/PP-1014-experiment-ledger.md:1381-1387` - The newest decision is out of date order

**Severity**: minor | **Confidence**: medium | **Lens**: Standards

This 2026-12-30 decision sits before the last 2026-12-29 one. The dated decisions around it otherwise run in date order.

**Suggestion**: move it below the PP-1095 item that follows it.

---

### `meta/measurements/PP-1014-experiment-ledger.md:2220` - Line over 80 columns

**Severity**: minor | **Confidence**: high | **Lens**: Standards

The reworded Status field joins two wrapped lines into one of about 100 characters. The repository's width is 80, and no check catches this.

**Suggestion**: re-wrap the field.

---

### `meta/measurements/PP-1014-experiment-ledger.md:2125-2129` - Keep the per-run values behind these medians

**Severity**: suggestion | **Confidence**: medium | **Lens**: Safety

The `prerelease:prepare` medians have no per-run values, and `-pre.150`'s macOS unit time is missing because ubuntu was the longest job there. The source records are untracked local files.

I recomputed them, and the medians are right. In seconds, `-pre.140` to `-pre.145`: 2380, 821, 850, 1221, 2925, 1261. `-pre.146` to `-pre.152` and `-pre.154`: 1121, 1458, 1193, 1040, 966, 1098, 1060, 1170. `-pre.150`'s macOS unit job: 1089.

**Suggestion**: add them to this item.

---

### `meta/measurements/PP-1014-experiment-ledger.md:2090` - -pre.140 has a "tool path" although the tool built no record

**Severity**: suggestion | **Confidence**: high | **Lens**: Documentation

"Tool path" is defined as the record's critical path, but a later bullet says no record exists for `-pre.140`. The 3144 s is attempt 7's prerelease job alone, worked out by hand.

**Suggestion**: mark the row as read by hand.

---

## Per-Lens Results

### Correctness

**Summary**: Every median, difference and sum is right. The split of the rise into 97 s and 57 s is not supported by these runs. The verdict and decision are unaffected.

**Comments**:

- `meta/measurements/PP-1014-experiment-ledger.md:2130` (major, high confidence) - The 97 s / 57 s split does not hold for these runs
- `meta/validations/2026-12-26-PP-1022-redesign-release-guard-validation.md:124` (minor, high confidence) - "Every criterion is met or decided by the user" has an exception

### Documentation

**Summary**: The files agree on the figures and call the result a shortfall. The breakdown does not sum to the judged rise, and some attribution is firmer outside the ledger.

**Comments**:

- `meta/measurements/PP-1014-experiment-ledger.md:2130` (major, high confidence) - The 97 s / 57 s split does not hold for these runs
- `meta/plans/2026-12-26-PP-1022-redesign-release-guard.md:3275` (minor, high confidence) - The 97 s is stated as fact outside the ledger
- `meta/validations/2026-12-26-PP-1022-redesign-release-guard-validation.md:124` (minor, high confidence) - "Every criterion is met or decided by the user" has an exception
- `meta/validations/2026-12-26-PP-1022-redesign-release-guard-validation.md:85` (minor, high confidence) - The deviations list leaves out the change of measure
- `meta/measurements/PP-1014-experiment-ledger.md:2090` (suggestion, high confidence) - -pre.140 has a "tool path" although the tool built no record

### Standards

**Summary**: The ledger rules, decision-entry format and status vocabulary are followed, and closing both older macOS iterations is correct. Only ordering and formatting points remain.

**Comments**:

- `meta/measurements/PP-1014-experiment-ledger.md:1381` (minor, medium confidence) - The newest decision is out of date order
- `meta/measurements/PP-1014-experiment-ledger.md:2220` (minor, high confidence) - Line over 80 columns

### Safety

**Summary**: Closing the item loses no tracked obligation. The first stable release has no named follow-up, and evidence for the hand-published prerelease is not recorded.

**Comments**:

- `meta/validations/2026-12-26-PP-1022-redesign-release-guard-validation.md:124` (minor, high confidence) - "Every criterion is met or decided by the user" has an exception
- `meta/work/PP-1022-redesign-or-remove-release-guard.md:671` (minor, medium confidence) - The first stable release has no named follow-up
- `meta/measurements/PP-1014-experiment-ledger.md:2157` (minor, high confidence) - Record the guard checks for the hand-published -pre.153 too
- `meta/measurements/PP-1014-experiment-ledger.md:2125` (suggestion, medium confidence) - Keep the per-run values behind these medians

### Changes made when the lens results were combined

- Two major findings and one minor one, all about the breakdown of the rise, became one major finding.
- Safety asked whether `-pre.153`'s guard checks had passed. Its job log shows they had, so the comment now asks only for that to be recorded.
- Correctness rated the other contributors to `test:unit:tasks` minor. It is a suggestion here, because the record rightly claims no cause.
