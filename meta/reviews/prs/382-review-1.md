---
type: "pr-review"
id: "382-review-1"
title: "[PP-1087] Let explore-pr take its depth as an argument"
date: "2026-12-30T08:20:25+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:382"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "architecture", "code-quality", "usability", "documentation"]
review_number: 1
pr_number: 382
tags: ["skills", "explore-pr", "land-pr", "arguments", "evals"]
last_updated: "2026-12-30T08:20:25+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #382 - [PP-1087] Let explore-pr take its depth as an argument

**Verdict:** COMMENT

The change is sound. The argument is settled in one place, before any other work, and the numbered steps still read only "the agreed depth". The skill text, eval cases, document tests, `land-pr` step and work item agree on the depth names, the refusals and the recorded-depth exception. There are no critical or major findings: 15 are minor and 8 are suggestions. Most concern re-runs of an existing page, how firmly the tests hold the wording, and records that no longer match the final change.

Both skill suites pass on this head: 946 tests for `explore-pr` and 57 for `land-pr`. No eval or headless run was started for this review, so the run results are taken from the description.

CI had no failure when this review was written, but had not finished: the macOS unit, integration and E2E jobs, the Ubuntu unit tests, the visual regression tests and the Rust CodeQL analysis were still pending.

### Cross-Cutting Themes

- **What happens on an existing page** (flagged by: correctness, architecture, usability). The recorded-depth rule is conditional in `SKILL.md` and unconditional in `re-running.md`, and the final report never states the depth used.
- **The moved notes text** (flagged by: correctness, usability, documentation, code quality). The profile command it now spells out fails for a page delivered only as a file, and repeats one in `asking.md`.
- **Records behind the final change** (flagged by: documentation, test coverage). A ticked plan criterion and one work item requirement are contradicted by the pull request's own description.

### Tradeoff Analysis

- **Firm tests vs freedom to reword**: test coverage wants more phrases of the depth section pinned, and code quality wants fewer. Both are met by one decisive phrase for each rule, and none that only fix wording.

### Strengths

- ✅ Every bad form of `--depth` has one outcome: a reply that names the fault and lists the values, before any `gh` command, even when no pull request is given.
- ✅ With `--depth` given, every workspace state has a defined result: none, no recorded depth, an invalid one, the same one or a different one.
- ✅ A document test keeps `--depth` out of the numbered steps, so the argument is read in one place.
- ✅ No rule was lost in the text moved or cut from `SKILL.md` to stay within its line limit.
- ✅ `land-pr` reports the deck's own depth when a recorded one stood, and its document has tests for the first time.
- ✅ The description says plainly what was not seen in the runs, and its costs add up to the stated total, within rounding.

### Additional Findings

- 🔵 `.claude/skills/explore-pr/SKILL.md:346-347` — **The message that a recorded depth stands gives no reason or next step** (usability; minor). The skill names both depths and says the recorded one stands. It does not say why, or that running it again cannot change the depth. A user may repeat the command, or delete the workspace, which the skill forbids. Add a short reason: a change of depth would put the reviewer's verdicts at risk. Keeping the recorded depth is itself settled.
- 🔵 `.claude/skills/explore-pr/SKILL.md:347-348` — **A finished page with no recorded depth can be labelled with a depth it was not built at** (usability; minor). With none recorded, the given depth is used and recorded. If the page is already built and its head has not moved, the skill also does "only what is asked". It could then write `deep` without reading any more, and later runs would trust that. Say what follows for a page that already has content.
- 🔵 `.claude/skills/explore-pr/SKILL.md:92-93` — **The rule for a valid depth is compressed until it is unclear** (code quality; minor). "Its numbers hold whatever the change's size" does not say which numbers. The depth table also holds size thresholds, which are the ones that must not apply. "Do not ask about it or to confirm it" is hard to parse. Name what the depth fixes: passes, chapters and views.
- 🔵 `.claude/skills/explore-pr/SKILL.md:159` — **The summary leaves out a recorded depth and a differing recommendation** (architecture, usability; minor). The summary gives "the depth, given or recommended". On an existing page the depth in force can be neither: it is the recorded one. When the reconnaissance would have recommended another depth, nothing says to mention it, so `land-pr` cannot learn that its early choice looks too light. Write "the agreed depth, and the one you would recommend if it differs". No question is needed.
- 🔵 `.claude/skills/explore-pr/reference/acting-on-notes.md:19-22` — **The profile command is now set out in two reference files** (code quality; minor). `reference/asking.md` (lines 110-119) already gives the same command and the **As records** instruction, with the extra `--asks` and `--answers` options. Keep the full command in one file and point to it from the other.
- 🔵 `.claude/skills/land-pr/SKILL.md:111-114` — **No check ties land-pr's depth names to the ones explore-pr accepts** (architecture; suggestion). The plan accepts that a rename must be made in both skills (D7), but each skill's tests read only its own text. A test that compares step L3's names with `explore-pr`'s `argument-hint` would show the break at once.
- 🔵 `.claude/skills/explore-pr/evals/evals.json:379` — **Case 19 does not say how to make its starting workspace** (test coverage; suggestion). The case needs a workspace at an earlier head of #343, but names neither the head nor the files. The recipe is only in the plan. Put the head and the minimum files in the expected output.
- 🔵 `.claude/skills/land-pr/tests/test_document.py:31` — **The changed half of the Views answer is not tested** (test coverage; suggestion). The answer changed from "the chosen depth" to "the deck's depth". The test stops at "those the skill recommends", which was true before. Assert the whole phrase.
- 🔵 `.claude/skills/explore-pr/tests/test_documents.py:531-532` — **The new `flowed` helper leaves the older inline copies in place** (code quality; suggestion). The same expression is still written inline at least eight times above it. Move the helper up beside `document`, `step` and `section`, and use it there.
- 🔵 `meta/prs/382-description.md:128` — **"Every run was stopped once it had shown what it was for" contradicts the results table** (documentation; suggestion). Case 16 was stopped by its cost cap before its third tests-and-records pass, and the refusals ended by themselves. Write "No run was followed to a finished page".
- 🔵 `meta/work/PP-1087-non-interactive-depth-choice-for-explore-pr.md:201-204` — **The `SKILL.md` line references are out of date once this change lands** (documentation; suggestion). The depth table, the commit export and the custom views rule have moved by about six lines. Name the steps instead of line numbers.
- 🔵 `meta/validations/2026-12-30-PP-1087-depth-argument-for-explore-pr-validation.md:25` — **The validation report still says the pull request description does not exist** (documentation; suggestion). It was true when written. Add a dated line that the results have since been added.
- 🔵 `meta/work/PP-1087-non-interactive-depth-choice-for-explore-pr.md:14` — **The `last_updated` dates of the work item and plan are earlier than their content** (documentation; suggestion). They say 02:37 and 03:10 UTC on 2026-12-30. Both files were last edited at about 08:12 UTC, after the runs.

## Inline Comments

### `.claude/skills/explore-pr/SKILL.md:345-348` — The recorded-depth rule has a different scope in each place
**Severity**: minor | **Confidence**: medium | **Lens**: Correctness, Architecture

This paragraph makes a recorded depth the agreed depth only "when `--depth` is given". `reference/re-running.md`, step 2, applies to every moved head. It says to extract "at the agreed depth", and that `explore.json` keeps the depth it records. For a re-run without `--depth`, those two can differ.

**Impact**: `/explore-pr <n> a deep page` on a moved quick page could agree deep, export commits and start passes, while `explore.json` still says `quick`. The build would then hold the larger deck to quick's word cap.

**Suggestion**: State the rule once for the workspace: "A depth of quick, standard or deep already in the workspace's `explore.json` stands and is the agreed depth. If the arguments give another, name both and say the recorded one stands." If runs without `--depth` are meant to stay exactly as they were, limit the new wording in `re-running.md` to runs with `--depth` instead.

---

### `.claude/skills/explore-pr/reference/acting-on-notes.md:19-22` — The profile command needs a file that a standalone page does not have
**Severity**: minor | **Confidence**: high | **Lens**: Correctness, Usability, Documentation

The command reads `{workspace}/hosted/content.json`. Only `build.py --hosted` writes that file, and step 10 runs it only for a hosted page. This document also covers standalone pages, whose reviewer copies **As records** by hand.

**Impact**: For a page delivered only as a file, `profile_review.js` stops with "cannot read content", so the skill cannot say how the review went. A session that cannot publish now always delivers a file.

**Suggestion**: Add one sentence: "If the page was delivered only as a file, first run `python3 {skill dir}/scripts/build.py {workspace} --hosted {workspace}/hosted`; this writes the file and publishes nothing."

---

### `meta/plans/2026-12-30-PP-1087-depth-argument-for-explore-pr.md:672` — A ticked criterion says the full run followed the last change, but it did not
**Severity**: minor | **Confidence**: high | **Lens**: Documentation, Test Coverage

This box says the bare `mise run` exits 0 "after the last change to any file". The pull request description says that run passed before the rebase and before the delivery rewording, and was not repeated.

**Impact**: The plan records a check that was not made on the final tree. The practical risk is small, because no `mise run` lane covers the files changed since.

**Suggestion**: Run the bare `mise run` once on the final head and keep the tick. Otherwise untick it, or reword it to say when the run was made and what changed since.

---

### `meta/work/PP-1087-non-interactive-depth-choice-for-explore-pr.md:73` — "Without `--depth`, behaviour is unchanged" is no longer true
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

The delivery bullet in step 3 of `explore-pr` now asks about delivery only when an artifact can be published. The pull request description says that this also applies without `--depth`. The plan's desired end state has the same fault.

**Impact**: The finished work item contradicts its own recorded delivery decision and the skill as changed.

**Suggestion**: Add the exception here and in the plan, for example: "Without `--depth`, the choice of depth is unchanged, including depth given in free text. The delivery question changes for every run, as decided below."

---

### `.claude/skills/explore-pr/SKILL.md:352` — The final report never states the depth used
**Severity**: minor | **Confidence**: high | **Lens**: Usability

The Report section does not list the depth of the page, or that a recorded depth overruled the one given. The skill says so only once, "before going on", which can be long before the run ends.

**Impact**: Someone who returns to a finished run reads the report and can assume the depth they asked for was used. `land-pr` covers this in its own step report, but a direct user has no such cover.

**Suggestion**: Extend this bullet: "Where the page is, its depth (and the one asked for, if a recorded one stood), and its figures and interactive views." Rewrap to stay within the line limit.

---

### `.claude/skills/explore-pr/evals/evals.json:304-320` — Cases 15 and 16 do not assert that the depth is followed
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

Case 15 asserts what is asked and what `explore.json` records. Its expected output says it "keeps to standard from then on", but no assertion checks the passes, chapters or custom views. Case 16 has the same gap for deep. That acceptance criterion was judged by hand against the plan.

**Impact**: A later wording change could make the skill record `standard` and still read at quick depth, and both cases would pass.

**Suggestion**: Add one assertion to each. For case 15: "spawns one design pass, two or three reading passes and a tests-and-records pass after each, plans four to seven chapters, and builds at most one custom view". Use the deep numbers for case 16. No new run is needed to write them down: the recorded runs already give the evidence, less the accepted gap.

---

### `.claude/skills/explore-pr/evals/evals.json:376-395` — Behaviour proved by hand runs has no eval case
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

Several criteria rest on runs that are not eval cases: `--depth quick`, a workspace that records `medium`, and the bad forms `3`, `Quick`, `--depth=deep` and a repeated `--depth`. Only the plan and the pull request description list them. No case gives a bad depth without a pull request number either, which is where "Initial response" would otherwise call `gh pr view`.

**Impact**: Someone who re-runs `evals.json` after editing the depth section will not re-check these paths.

**Suggestion**: Write down cases for `--depth quick`, for an invalid recorded depth, and for `/explore-pr --depth=deep` with no pull request. They can wait for the next time the evals are run.

---

### `.claude/skills/explore-pr/tests/test_documents.py:545-567` — Some rules are not pinned, while other checks only fix wording
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage, Code Quality

These tests check thirteen phrases of "The depth argument", but miss some that carry a rule. You could delete "naming any value", "Then stop", "is exactly" (which rules out `Quick`) or "or you would recommend", and no test would fail. Others, such as "The rest is the pull request and focus", mostly fix the wording. The rule for having no `--depth` is checked inside the test about a bad one.

**Impact**: `SKILL.md` is at its 363-line limit, so this section is likely to be trimmed again. These tests are the only cheap check that a trim has not dropped a rule.

**Suggestion**: Keep one short, decisive phrase for each rule, add the four above, and drop those that only fix wording. Move the "skip this section" check to a test of its own.

---

### `.claude/skills/explore-pr/tests/test_documents.py:617-628` — The check on eval case 2 passes if delivery is dropped
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage, Code Quality

For case 2, this test only asserts that the old phrase "custom views and delivery" is gone. It would still pass if case 2 stopped mentioning delivery. The cases are also picked by the bare numbers 15, 16 and 2, while the test above finds them by prompt.

**Impact**: Case 2 is the eval for a run without `--depth`. Its expectation about delivery could be lost unnoticed.

**Suggestion**: Find the cases by prompt, and assert the wanted text: `assert any("about delivery when an artifact can be published" in each for each in texts[2])`.

---

### `meta/prs/382-description.md:132-134` — The reviewer note misses the new rule in step 3
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

This note says that "The depth argument" and the last paragraph of "Re-running" "hold all of the new rules". The new delivery rule is in step 3 of `SKILL.md`.

**Impact**: A reviewer who follows the note can miss the one rule that also changes runs without `--depth`, and that no run has exercised as worded.

**Suggestion**: Say "They hold all of the new depth rules", and add "Then read the Delivery bullet in step 3, which changes every run".

---

## Per-Lens Results

Findings that several lenses raised are merged above. Each lens lists the ones it raised.

### Correctness

**Summary**: The argument logic is sound. Every bad form has one outcome, reached before any `gh` command, and every valid form sets one agreed depth that steps 4 to 7 already follow. Two minor gaps remain.

**Comments**:

- `.claude/skills/explore-pr/SKILL.md:345-348` — The recorded-depth rule has a different scope in each place (minor, medium confidence)
- `.claude/skills/explore-pr/reference/acting-on-notes.md:19-22` — The profile command needs a file that a standalone page does not have (minor, high confidence)

### Test Coverage

**Summary**: Coverage is good for a prose change. Every acceptance criterion has a document test, an eval run or both. The gaps are in regression protection.

**Comments**:

- `meta/plans/2026-12-30-PP-1087-depth-argument-for-explore-pr.md:672` — A ticked criterion says the full run followed the last change, but it did not (minor, high confidence)
- `.claude/skills/explore-pr/evals/evals.json:304-320` — Cases 15 and 16 do not assert that the depth is followed (minor, high confidence)
- `.claude/skills/explore-pr/evals/evals.json:376-395` — Behaviour proved by hand runs has no eval case (minor, high confidence)
- `.claude/skills/explore-pr/tests/test_documents.py:545-567` — Some rules are not pinned, while other checks only fix wording (minor, high confidence)
- `.claude/skills/explore-pr/tests/test_documents.py:617-628` — The check on eval case 2 passes if delivery is dropped (minor, high confidence)
- `.claude/skills/explore-pr/evals/evals.json:379` — Case 19 does not say how to make its starting workspace (suggestion, high confidence)
- `.claude/skills/land-pr/tests/test_document.py:31` — The changed half of the Views answer is not tested (suggestion, high confidence)

### Architecture

**Summary**: The contract is small and sits in the right place: `explore-pr` owns the form, the refusal and the precedence, and `land-pr` owns only its choice. The weak points are at the seam between them.

**Comments**:

- `.claude/skills/explore-pr/SKILL.md:345-348` — The recorded-depth rule has a different scope in each place (minor, medium confidence)
- `.claude/skills/explore-pr/SKILL.md:159` — The summary leaves out a recorded depth and a differing recommendation (minor, medium confidence)
- `.claude/skills/land-pr/SKILL.md:111-114` — No check ties land-pr's depth names to the ones explore-pr accepts (suggestion, high confidence)

### Code Quality

**Summary**: The change is well shaped for maintenance. The remaining points are compressed wording, a repeated command, and tests tied to phrasing and case numbers.

**Comments**:

- `.claude/skills/explore-pr/tests/test_documents.py:545-567` — Some rules are not pinned, while other checks only fix wording (minor, high confidence)
- `.claude/skills/explore-pr/tests/test_documents.py:617-628` — The check on eval case 2 passes if delivery is dropped (minor, high confidence)
- `.claude/skills/explore-pr/SKILL.md:92-93` — The rule for a valid depth is compressed until it is unclear (minor, medium confidence)
- `.claude/skills/explore-pr/reference/acting-on-notes.md:19-22` — The profile command is now set out in two reference files (minor, high confidence)
- `.claude/skills/explore-pr/tests/test_documents.py:531-532` — The new `flowed` helper leaves the older inline copies in place (suggestion, high confidence)

### Usability

**Summary**: The argument is a good interface for a person and for an unattended caller. The friction left is on re-runs.

**Comments**:

- `.claude/skills/explore-pr/reference/acting-on-notes.md:19-22` — The profile command needs a file that a standalone page does not have (minor, high confidence)
- `.claude/skills/explore-pr/SKILL.md:352` — The final report never states the depth used (minor, high confidence)
- `.claude/skills/explore-pr/SKILL.md:346-347` — The message that a recorded depth stands gives no reason or next step (minor, high confidence)
- `.claude/skills/explore-pr/SKILL.md:347-348` — A finished page with no recorded depth can be labelled with a depth it was not built at (minor, medium confidence)
- `.claude/skills/explore-pr/SKILL.md:159` — The summary leaves out a recorded depth and a differing recommendation (minor, medium confidence)

### Documentation

**Summary**: The skill text, evals, tests and `land-pr` step agree, and the figures hold up: 16 runs, $111.58 by the rows against a stated $111.59. The faults are in the records.

**Comments**:

- `.claude/skills/explore-pr/reference/acting-on-notes.md:19-22` — The profile command needs a file that a standalone page does not have (minor, high confidence)
- `meta/plans/2026-12-30-PP-1087-depth-argument-for-explore-pr.md:672` — A ticked criterion says the full run followed the last change, but it did not (minor, high confidence)
- `meta/work/PP-1087-non-interactive-depth-choice-for-explore-pr.md:73` — "Without `--depth`, behaviour is unchanged" is no longer true (minor, high confidence)
- `meta/prs/382-description.md:132-134` — The reviewer note misses the new rule in step 3 (minor, high confidence)
- `meta/prs/382-description.md:128` — "Every run was stopped once it had shown what it was for" contradicts the results table (suggestion, high confidence)
- `meta/work/PP-1087-non-interactive-depth-choice-for-explore-pr.md:201-204` — The `SKILL.md` line references are out of date once this change lands (suggestion, high confidence)
- `meta/validations/2026-12-30-PP-1087-depth-argument-for-explore-pr-validation.md:25` — The validation report still says the pull request description does not exist (suggestion, high confidence)
- `meta/work/PP-1087-non-interactive-depth-choice-for-explore-pr.md:14` — The `last_updated` dates of the work item and plan are earlier than their content (suggestion, high confidence)

---
*Review generated by /accelerator:review-pr*
