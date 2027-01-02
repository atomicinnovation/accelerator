---
type: "work-item-review"
id: "PP-1034-probe-macos-runner-label-and-size-assignment-review-1"
title: "Work Item Review: Probe macOS runner label and size assignment"
date: "2027-01-02T13:03:50+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1034"
work_item_id: "PP-1034"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2027-01-02T13:07:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Probe macOS runner label and size assignment

**Verdict:** COMMENT

Work item is acceptable but could be improved: see the major finding below. It
asks one yes or no question with a number to decide it, a time-box and a
result for each answer. The gaps are in the rules for the evidence: what
happens when a job gives no count, when to stop early, and how far apart the
jobs start.

### Cross-Cutting Themes

- **Speed probe** (flagged by: clarity, scope, testability): the method
  records it, but nothing uses it.
- **Sample rule** (flagged by: clarity, scope, testability): the reason given
  for 10 jobs does not fit the rule "8 of 10", the run goes on after the
  answer is known, and the spread over two days is not checked.
- **Frontmatter** (flagged by: clarity, dependency): cleared blockers and
  missing relations.

### Findings

#### Major

- 🟡 **Testability**: No rule for jobs that fail or give no processor count
  **Location**: Acceptance Criteria
  The criteria need exactly 20 jobs and an "at least 8 of 10" verdict, but do
  not say what happens if a job fails, reports no count, or the time-box ends
  early. Drafting Notes show that counts were missing from some earlier logs.

#### Minor

- 🔵 **Clarity**: The arm64 constraint is credited to the epic, which does not
  state it
  **Location**: Requirements
  Requirements says the Intel labels are left out "because the epic keeps macOS
  tests on arm64". PP-1014 never mentions arm64 or Intel; it only requires that
  baseline macOS tests still run on macOS.
- 🔵 **Clarity**: The '17 to about 10 minutes' saving mixes two baselines
  **Location**: Summary
  The Summary's 17 minutes matches the 16.9 minutes measured after pull request
  #425, while "about 10" appears to come from the 9.5-minute median of 3 earlier
  jobs. The table's own 3-processor median is 19.4 minutes.
- 🔵 **Clarity**: The sample-size reasoning addresses a different rule from the
  one used
  **Location**: Assumptions
  "Ten jobs are enough" is justified by the chance that a label giving 5
  processors half the time shows 3 in all ten jobs. The decision rule is at
  least 8 of 10, not at least one.
- 🔵 **Clarity**: The speed probe has no stated purpose and drops out of the
  ledger criterion
  **Location**: Requirements
  Method step 3 records "the result of the speed probe" for each job, but the
  item never says what the probe measures or how it bears on the answer. The
  Acceptance Criterion listing the ledger fields omits it.
- 🔵 **Completeness**: Experiment ledger is not located
  **Location**: Acceptance Criteria
  The main deliverable is an entry in "the experiment ledger", but neither the
  criteria nor References gives its path. The parent epic also expects entries
  to record a hypothesis, predicted saving and falsifier, which this item does
  not mention.
- 🔵 **Dependency**: Shared macOS capacity is not listed as a scheduling
  dependency
  **Location**: Dependencies
  The method follows the epic's pause rule, which stops new experiments while a
  real run has a macOS job queued or running and normally allows one macOS
  experiment job at a time. Dependencies does not mention this contention.
- 🔵 **Dependency**: A yes result affects the epic's 3-CPU target rule
  **Location**: Requirements
  PP-1014 judges its targets only on runs whose macOS jobs all used 3-CPU
  runners. Moving the unit job to a 5-CPU label would stop those runs
  qualifying, but the spike does not record this coupling.
- 🔵 **Scope**: Speed probe result sits outside the question
  **Location**: Requirements
  Method step 3 records the speed probe for each job, but the question, decision
  rule and acceptance criteria use only the processor count.
- 🔵 **Testability**: Two-day spread is not checked by any criterion
  **Location**: Acceptance Criteria
  The Method asks for 5 jobs per label on each of two days, "at different
  hours", but no criterion checks this and the spacing has no measure. Context
  shows all six 5-processor jobs fell within one 22-hour window.
- 🔵 **Testability**: Speed probe result is missing from the ledger criterion
  **Location**: Acceptance Criteria
  Method step 3 records the speed probe result for each job, but the first
  criterion lists only run ID, label, start time, image and processor count.

#### Suggestions

- 🔵 **Clarity**: 'At different hours' can be read several ways
  **Location**: Requirements
  "5 on each of two days, at different hours" could mean the five jobs are
  spread across a day, the two days use different hours, or the two labels do.
- 🔵 **Clarity**: The trigger for repeating the probe is open-ended
  **Location**: Requirements
  After a no, the probe is not repeated "unless GitHub changes its
  documentation". That could mean any edit, or only a change to the processor
  count listed for a free arm64 label.
- 🔵 **Clarity**: Frontmatter lists blockers that Dependencies says are cleared
  **Location**: Frontmatter: blocked_by
  The frontmatter has `blocked_by` PP-1020 and PP-1015, while Dependencies says
  "Blocked by: none any more" because both are done.
- 🔵 **Dependency**: Related items in the body are missing from the frontmatter
  **Location**: Frontmatter: relates_to
  The body names PP-1129, PP-1133 and PP-1027 as related or prerequisite work,
  but `relates_to` lists only the codebase research. PP-1129 and PP-1027 already
  link to this item.
- 🔵 **Scope**: Fixed sample continues after the answer is decided
  **Location**: Requirements
  The spike always runs 10 jobs per label over two days, but under the "at least
  8 of 10" rule a label has failed once three jobs show 3 processors. The item
  itself expects a no.
- 🔵 **Scope**: Title is broader than the narrowed question
  **Location**: Title
  The title, "Probe macOS runner label and size assignment", suggests a general
  study of how GitHub assigns machines. The body now asks only whether two free
  labels reliably give 5 processors.
- 🔵 **Testability**: "No label has changed" has no baseline
  **Location**: Acceptance Criteria
  The last criterion says no label in `.github/workflows/main.yml` "has
  changed", without saying compared with what. Unrelated work could change a
  label while the spike runs.
- 🔵 **Testability**: Sample-size argument does not test the 8 of 10 rule
  **Location**: Assumptions
  The 0.1% figure covers a label that gives 5 half the time showing none in 10
  jobs. The decision rule is at least 8 of 10, which such a label would pass
  about 5% of the time.

### Strengths

- ✅ The Requirements pose a single yes/no question with a numeric rule (at
  least 8 of 10 jobs), and the Acceptance Criteria repeat the same rule
  without drift.
- ✅ Both outcomes have an explicit follow-on action, so no reader has to infer
  what a yes or a no means.
- ✅ The Requirements section states one scoped question with a numeric
  decision rule, a half-day time-box, a three-step method and the cost.
- ✅ Both outcomes have a stated follow-up, so the spike has a clear end
  whichever way the result falls.
- ✅ Names PP-1015, PP-1020 and PP-1027 as prerequisites and says each is done,
  with the reason the baseline had to come first.
- ✅ Records that PP-1129 could reduce the value of this spike, so the two can
  be prioritised together.
- ✅ The research question is specific and closed: whether `macos-15` or
  `xcode-27` gives 5 processors in at least 8 of 10 jobs.
- ✅ The spike has a natural stopping point: a half-day time-box, a fixed job
  count, and a rule not to repeat the probe unless GitHub's documentation
  changes.
- ✅ The question has a definite pass or fail rule: 5 processors in at least 8
  of 10 jobs, for each label.
- ✅ Exit criteria are enumerable artefacts: a ledger entry with named fields
  for each job, a recorded answer, and a work item if the answer is yes.

### Recommended Changes

1. **State what counts as a job** and what an incomplete sample concludes
  (addresses: No rule for jobs that fail or give no processor count).
2. **Stop a label at its third job with 3 processors**, and set a minimum gap
  between starts (addresses: Fixed sample continues after the answer is
  decided; Two-day spread is not checked by any criterion).
3. **Drop the speed probe** (addresses the three findings on it).
4. **Name the epic's 3-processor rule and the shared macOS places** (addresses
  the two dependency findings).
5. **Say where each time figure comes from** (addresses: The '17 to about 10
  minutes' saving mixes two baselines).

## Per-Lens Results

### Clarity

**Summary**: The work item is clear overall: one explicit question, a numeric
decision rule and named outcomes for both answers, consistent from Summary to
Acceptance Criteria. The remaining ambiguities are small: a constraint
credited to the epic that the epic does not state, a headline saving that
mixes two code baselines, and a few under-specified phrases in the method and
assumptions. None would stop an implementer.

**Strengths**:

- The Requirements pose a single yes/no question with a numeric rule (at least
  8 of 10 jobs), and the Acceptance Criteria repeat the same rule without
  drift.
- Both outcomes have an explicit follow-on action, so no reader has to infer
  what a yes or a no means.
- Evidence is dated and its population stated, and the guess about spare
  capacity is labelled as a guess.
- Exclusions are explicit and reasoned (macos-26, Intel labels, paid runners,
  the maintainer's Mac), and 'larger runners' is explained where it is
  introduced.

**Findings**:

- 🔵 **The arm64 constraint is credited to the epic, which does not state it**
  (minor, high confidence), Requirements

  Requirements says the Intel labels are left out "because the epic keeps macOS
  tests on arm64". PP-1014 never mentions arm64 or Intel; it only requires that
  baseline macOS tests still run on macOS.

  **Impact**: A reader checking why the free 4-processor Intel labels are
  excluded finds no source for the rule.

  **Suggestion**: Name where the arm64 decision was made, or state it as this
  item's own decision with its reason.

- 🔵 **The '17 to about 10 minutes' saving mixes two baselines** (minor, high
  confidence), Summary

  The Summary's 17 minutes matches the 16.9 minutes measured after pull request
  #425, while "about 10" appears to come from the 9.5-minute median of 3 earlier
  jobs. The table's own 3-processor median is 19.4 minutes.

  **Impact**: Readers cannot tell whether 10 is a measurement or a projection
  for the newest code.

  **Suggestion**: State how the 10-minute figure was derived and which code
  version each figure describes.

- 🔵 **The sample-size reasoning addresses a different rule from the one used**
  (minor, medium confidence), Assumptions

  "Ten jobs are enough" is justified by the chance that a label giving 5
  processors half the time shows 3 in all ten jobs. The decision rule is at
  least 8 of 10, not at least one.

  **Impact**: It is unclear whether ten jobs are meant to detect any 5-processor
  machines or to establish reliability.

  **Suggestion**: Say which claim the sample supports, and relate the reasoning
  to the 8-of-10 threshold.

- 🔵 **The speed probe has no stated purpose and drops out of the ledger
  criterion** (minor, medium confidence), Requirements

  Method step 3 records "the result of the speed probe" for each job, but the
  item never says what the probe measures or how it bears on the answer. The
  Acceptance Criterion listing the ledger fields omits it.

  **Impact**: An implementer cannot tell whether the probe result belongs in the
  ledger entry or is incidental.

  **Suggestion**: State its purpose, and make the two field lists agree.

- 🔵 **'At different hours' can be read several ways** (suggestion, medium
  confidence), Requirements

  "5 on each of two days, at different hours" could mean the five jobs are
  spread across a day, the two days use different hours, or the two labels do.

  **Impact**: Five jobs started together each day would satisfy one reading but,
  given the observed 22-hour window of 5-processor jobs, sample far less
  variation.

  **Suggestion**: State what must differ, and whether the two labels should run
  at matching times.

- 🔵 **The trigger for repeating the probe is open-ended** (suggestion, medium
  confidence), Requirements

  After a no, the probe is not repeated "unless GitHub changes its
  documentation". That could mean any edit, or only a change to the processor
  count listed for a free arm64 label.

  **Impact**: A later reader cannot tell whether a new label or a price change
  reopens the question.

  **Suggestion**: Name the documented fact whose change would justify repeating
  the probe.

- 🔵 **Frontmatter lists blockers that Dependencies says are cleared**
  (suggestion, high confidence), Frontmatter: blocked_by

  The frontmatter has `blocked_by` PP-1020 and PP-1015, while Dependencies says
  "Blocked by: none any more" because both are done.

  **Impact**: Someone reading only the frontmatter may think the spike cannot
  start.

  **Suggestion**: If the field is kept as a historical record by convention, no
  change is needed; otherwise align it with the Dependencies section.

### Completeness

**Summary**: The work item is structurally complete for a spike: it has an
explicit yes/no question, a time-box, a method, a decision rule and enumerable
deliverables. Every expected section is present and populated with substance,
and the frontmatter is valid. The only gap found is a minor one: the
experiment ledger that holds the main deliverable is not located.

**Strengths**:

- The Requirements section states one scoped question with a numeric decision
  rule, a half-day time-box, a three-step method and the cost.
- Both outcomes have a stated follow-up, so the spike has a clear end
  whichever way the result falls.
- Context explains why the work matters now, which evidence already exists and
  why the remaining labels are excluded.
- Acceptance Criteria list concrete artefacts: a ledger entry with named
  fields, an answer per label and a follow-up work item where needed.
- Dependencies, Assumptions and Open Questions are all populated or explicitly
  marked as none, and the frontmatter has a recognised kind, status, priority
  and parent.

**Findings**:

- 🔵 **Experiment ledger is not located** (minor, medium confidence),
  Acceptance Criteria

  The main deliverable is an entry in "the experiment ledger", but neither the
  criteria nor References gives its path. The parent epic also expects entries
  to record a hypothesis, predicted saving and falsifier, which this item does
  not mention.

  **Impact**: An implementer must search for the document and may write an
  incomplete entry.

  **Suggestion**: Add the ledger's path to References, and say whether the
  epic's standard entry fields apply to this spike.

### Dependency

**Summary**: Dependencies are well captured for a small spike: the harness and
timing-tool blockers are named and marked done, the competing PP-1129 route is
recorded, and GitHub's undocumented allocation is named as an external
coupling. No uncaptured blocker would stop the work from starting. The
remaining gaps are minor: shared macOS capacity, the effect of a yes result on
the epic's 3-CPU target rule, and links missing from the frontmatter.

**Strengths**:

- Names PP-1015, PP-1020 and PP-1027 as prerequisites and says each is done,
  with the reason the baseline had to come first.
- Records that PP-1129 could reduce the value of this spike, so the two can be
  prioritised together.
- Names GitHub's undocumented machine allocation as an external dependency.
- Says what follows from each result, including that a move needs its own work
  item and a full unit-lane test first.

**Findings**:

- 🔵 **Shared macOS capacity is not listed as a scheduling dependency** (minor,
  medium confidence), Dependencies

  The method follows the epic's pause rule, which stops new experiments while a
  real run has a macOS job queued or running and normally allows one macOS
  experiment job at a time. Dependencies does not mention this contention.

  **Impact**: Real runs or other experiments could delay the two-day schedule
  unexpectedly.

  **Suggestion**: Add a Dependencies line saying the 20 jobs share macOS
  capacity and the experiment budget with real runs and other PP-1014
  experiments.

- 🔵 **A yes result affects the epic's 3-CPU target rule** (minor, medium
  confidence), Requirements

  PP-1014 judges its targets only on runs whose macOS jobs all used 3-CPU
  runners. Moving the unit job to a 5-CPU label would stop those runs
  qualifying, but the spike does not record this coupling.

  **Impact**: The follow-on move could leave the epic without qualifying runs.

  **Suggestion**: Under the yes outcome, say the new work item must first settle
  how PP-1014's qualifying-run rule changes, and list that link in Dependencies.

- 🔵 **Related items in the body are missing from the frontmatter**
  (suggestion, high confidence), Frontmatter: relates_to

  The body names PP-1129, PP-1133 and PP-1027 as related or prerequisite work,
  but `relates_to` lists only the codebase research. PP-1129 and PP-1027 already
  link to this item.

  **Impact**: Anyone reading links from the metadata misses the PP-1129 coupling
  that could make this spike less valuable.

  **Suggestion**: Add PP-1027, PP-1129 and PP-1133 to `relates_to`.

### Scope

**Summary**: This is a well-bounded, coherent spike: one yes/no question about
two named labels, a half-day time-box, a fixed sample of 20 jobs and a
decision rule for each outcome. Exclusions are explicit and the follow-on move
is correctly left to a separate work item. The findings are small: the fixed
sample can run past the point of decision, one recorded measurement serves no
stated purpose, and the title is broader than the narrowed question.

**Strengths**:

- The research question is specific and closed: whether `macos-15` or
  `xcode-27` gives 5 processors in at least 8 of 10 jobs.
- The spike has a natural stopping point: a half-day time-box, a fixed job
  count, and a rule not to repeat the probe unless GitHub's documentation
  changes.
- Out-of-scope items are named (changing `main.yml`, paid runners, Intel
  runners for tests, the maintainer's Mac), with reasons or a pointer to the
  owning item, and they match the epic's no-paid-runners constraint.
- Investigation and implementation are cleanly separated: a yes creates a new
  work item that must test the whole unit lane first.
- Questions the job logs could already address, such as time of day, were
  removed, leaving only the open one.

**Findings**:

- 🔵 **Fixed sample continues after the answer is decided** (suggestion, medium
  confidence), Requirements

  The spike always runs 10 jobs per label over two days, but under the "at least
  8 of 10" rule a label has failed once three jobs show 3 processors. The item
  itself expects a no.

  **Impact**: Most of the likely effort, and the second day, could add nothing
  to the decision while using scarce macOS places.

  **Suggestion**: Stop a label at its third 3-processor job, and relax the
  20-job acceptance criterion to match. Alternatively, state why the full sample
  is wanted.

- 🔵 **Speed probe result sits outside the question** (minor, medium
  confidence), Requirements

  Method step 3 records the speed probe for each job, but the question, decision
  rule and acceptance criteria use only the processor count.

  **Impact**: The sections describe slightly different scopes, so it is unclear
  whether machine speed is part of what the spike decides.

  **Suggestion**: Drop the speed probe from the method, or state its purpose and
  add it to the ledger-entry criterion.

- 🔵 **Title is broader than the narrowed question** (suggestion, medium
  confidence), Title

  The title, "Probe macOS runner label and size assignment", suggests a general
  study of how GitHub assigns machines. The body now asks only whether two free
  labels reliably give 5 processors.

  **Impact**: Readers of the epic's child list may expect an explanation of
  assignment that this spike no longer seeks.

  **Suggestion**: Rename it to match the question, for example "Check whether
  macos-15 or xcode-27 reliably gives 5 processors", and update the epic's
  entry.

### Testability

**Summary**: The spike is highly testable: it asks one yes/no question with a
numeric threshold, and its exit criteria are a named ledger entry and a
conditional work item. The remaining gaps are in the evidence rules. The
criteria do not say how to treat failed or missing jobs, and they do not check
the two-day spread that guards against a short burst of 5-processor machines.

**Strengths**:

- The question has a definite pass or fail rule: 5 processors in at least 8 of
  10 jobs, for each label.
- Exit criteria are enumerable artefacts: a ledger entry with named fields for
  each job, a recorded answer, and a work item if the answer is yes.
- Both outcomes are specified, so a negative result closes the spike as
  clearly as a positive one.
- The sample size, time-box, labels and excluded labels are all fixed before
  the run.

**Findings**:

- 🟡 **No rule for jobs that fail or give no processor count** (major, medium
  confidence), Acceptance Criteria

  The criteria need exactly 20 jobs and an "at least 8 of 10" verdict, but do
  not say what happens if a job fails, reports no count, or the time-box ends
  early. Drafting Notes show that counts were missing from some earlier logs.

  **Impact**: With 7 of 9 usable jobs, the verdict is open to argument.

  **Suggestion**: State that only jobs with a recorded count qualify, that
  others are listed and replaced, and what an incomplete sample concludes.

- 🔵 **Two-day spread is not checked by any criterion** (minor, high
  confidence), Acceptance Criteria

  The Method asks for 5 jobs per label on each of two days, "at different
  hours", but no criterion checks this and the spacing has no measure. Context
  shows all six 5-processor jobs fell within one 22-hour window.

  **Impact**: Jobs run close together could meet every criterion yet reflect a
  temporary burst.

  **Suggestion**: Require start times to show 5 jobs per label on each of two
  dates, with a stated minimum gap between batches.

- 🔵 **Speed probe result is missing from the ledger criterion** (minor, high
  confidence), Acceptance Criteria

  Method step 3 records the speed probe result for each job, but the first
  criterion lists only run ID, label, start time, image and processor count.

  **Impact**: The spike can pass without data that its own method requires.

  **Suggestion**: Add the speed probe result to the criterion's field list, or
  remove it from step 3 if the answer does not need it.

- 🔵 **"No label has changed" has no baseline** (suggestion, medium
  confidence), Acceptance Criteria

  The last criterion says no label in `.github/workflows/main.yml` "has
  changed", without saying compared with what. Unrelated work could change a
  label while the spike runs.

  **Impact**: A check of the file's history could fail for reasons outside this
  spike.

  **Suggestion**: Write "no commit for this work item changes a `runs-on` label
  in `main.yml`".

- 🔵 **Sample-size argument does not test the 8 of 10 rule** (suggestion,
  medium confidence), Assumptions

  The 0.1% figure covers a label that gives 5 half the time showing none in 10
  jobs. The decision rule is at least 8 of 10, which such a label would pass
  about 5% of the time.

  **Impact**: The stated confidence does not describe the risk of a wrong "yes".

  **Suggestion**: Quote the 5% figure, and note that the follow-up work item's
  full-lane test is the second check.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2027-01-02

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Testability**: No rule for jobs that fail or give no processor count —
  Resolved
- 🔵 **Testability / Clarity / Scope**: sample rule, spread over two days,
  early stop — Resolved
- 🔵 **Clarity / Scope / Testability**: speed probe without a purpose —
  Resolved (dropped)
- 🔵 **Clarity**: source of the time figures, source of the arm64 rule, trigger
  for a repeat — Resolved
- 🔵 **Dependency**: shared macOS places, the epic's 3-processor rule, missing
  relations — Resolved
- 🔵 **Completeness**: ledger not located — Resolved
- 🔵 **Scope**: title broader than the question — Still present: a change of
  title is left to the user
- 🔵 **Clarity**: finished blockers in the frontmatter — Still present, kept as
  a record

### New Issues Introduced

- 🔵 **Testability**: Time-box exit cannot be verified — corrected after this
  pass
- 🔵 **Testability**: Stopping rule covers only a count of exactly 3 —
  corrected after this pass
- 🔵 **Clarity**: No rule for choosing when both labels pass — corrected after
  this pass
- 🔵 **Clarity**: Two-arm suggestion and stopping per label — corrected after
  this pass

### Assessment

Ready for work. One reviewer ran the clarity, dependency and testability
lenses in this pass; completeness and scope had no major finding and were not
run again. The corrections made after the pass were not reviewed again.
