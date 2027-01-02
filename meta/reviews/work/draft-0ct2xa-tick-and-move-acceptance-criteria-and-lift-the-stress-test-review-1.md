---
type: "work-item-review"
id: "draft-0ct2xa-tick-and-move-acceptance-criteria-and-lift-the-stress-test-review-1"
title: "Work Item Review: Tick and Move Acceptance Criteria, and Lift the Stress-Test Edit Limits"
date: "2026-12-30T06:31:09+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1115"
work_item_id: "PP-1115"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 4
tags: []
last_updated: "2026-12-30T06:56:38+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Tick and Move Acceptance Criteria, and Lift the Stress-Test Edit Limits

**Verdict:** REVISE

The item is complete, well bounded and mostly verifiable, with one theme and
explicit exclusions. Three major findings need a change first: a criterion's
"text" is undefined although matching depends on it, several stress-test
requirements have no criterion, and the trial that needs an installed release
is not named.

### Cross-Cutting Themes

- **What the command is given and what it compares** (flagged by: clarity,
  testability) - "text", the previewed criterion and no-ops are each left open.
- **Timestamps** (flagged by: clarity, testability) - "changes nothing else"
  does not say whether `last_updated` moves.
- **The two halves are independent** (flagged by: scope, dependency) - the item
  does not say so, or give the order inside the first half.

### Findings

#### Major

- 🟡 **Clarity**: What counts as a criterion's "text" is not defined
  **Location**: Requirements
  The Requirements define a criterion as the list item with its continuation lines and nested lists, but never define its "text". The move rule lists "its text, nested content and box" as separate things, while selection by "a part of its text" and the refusal when the follow-up "already holds a criterion with the same text" do not say whether nested content, line wrapping, letter case or the box count.
- 🟡 **Dependency**: The PP-1103 trial's need for an installed release is not captured
  **Location**: Dependencies
  Dependencies says a run can use the new abilities only once a plugin release containing them is installed, but names no consumer of that release. PP-1103, the end-to-end trial blocked by PP-1109, is that consumer: its R1 observation requires every change to a work item to be made by a work-item skill, which includes criterion ticks at W11. Its preconditions check only that PP-1102, PP-1098 and PP-1109 are merged, not which plugin version is installed.
- 🟡 **Testability**: Several stress-test requirements have no criterion
  **Location**: Acceptance Criteria
  The Requirements say `/stress-test-work-item` may add a template section the item lacks, refuses `id` changes, warns before changing `date`, canonicalises `parent`, and reports an edit whose target text is missing while applying the others. No Acceptance Criterion exercises any of these; the stress-test criteria cover only Summary, Requirements, title and `priority` edits, an edit to one section only, a declined update and the no-redesign rule.

#### Minor

- 🔵 **Clarity**: "Changes nothing else" leaves `last_updated` fields unresolved
  **Location**: Acceptance Criteria
  The criterion for stress-test field changes says the skill "changes nothing else", and the one for criteria-only changes says every frontmatter field is byte for byte unchanged. The item never says whether `last_updated` and `last_updated_by` are refreshed by a field change, a tick or a move; the criteria for ticks and moves speak only of the body.
- 🔵 **Clarity**: Ticking and moving the same criterion in one request is undefined
  **Location**: Requirements
  Criterion operations may be combined in one request, and a move carries the criterion with its "box unchanged". The item does not say what happens when one request both ticks and moves the same criterion, for example "tick all and move criterion 2".
- 🔵 **Clarity**: How the command knows which criterion was previewed is not stated
  **Location**: Requirements
  The command must refuse when "the criterion is no longer the one previewed, because the file changed in between". The skill shows the preview, and a criterion may be named by number alone, so the item does not say what the command compares against or whether an unrelated change to the file also counts.
- 🔵 **Clarity**: No-op handling is defined only by reference, and not for mixed requests
  **Location**: Requirements
  Ticking an already ticked criterion is "a no-op handled as the skill's no-op field changes are", but that handling is not described. Only the single-criterion case is spelled out in the Acceptance Criteria (it reports that no change is needed), not a request such as "tick all" where some criteria are already ticked.
- 🔵 **Completeness**: Unconfirmed reading of the user's decision is not listed as an open question
  **Location**: Open Questions
  Open Questions says nothing blocks research or planning, but the first Assumption is an unconfirmed reading of the user's words: that "any part of the work item" includes the frontmatter. It says the field changes leave this item if the user meant body sections only.
- 🔵 **Dependency**: PP-1109 does not record this dependency, and its text still maps the steps differently
  **Location**: Dependencies
  This item says it blocks PP-1109's last phase, but PP-1109 still states "Blocked by: none". It also still maps the W3 stress-test changes and W4 review fixes to `/update-work-item`, in its Requirements and, by reference, its first acceptance criterion. The user's Q1 decision corrects that mapping. This item says PP-1109 makes the edits to its own text, but does not say they must happen before the last phase starts.
- 🔵 **Dependency**: The frontmatter blocks all of PP-1109, while the body blocks only its last phase
  **Location**: Frontmatter: blocks
  The frontmatter has `blocks: ["work-item:PP-1109"]`, which covers the whole item, while the Dependencies section says only PP-1109's last phase waits. The field has no way to express a phase.
- 🔵 **Dependency**: Coordination with PP-1088 is missing from Dependencies
  **Location**: Drafting Notes
  The Drafting Notes say PP-1088 changes the same stress-test skill and that whichever lands second adapts, but Dependencies does not mention it. The overlap is also one of behaviour: PP-1088's delegated mode applies changes settled from evidence without the final confirmation, while this item keeps that confirmation as a safeguard and widens the editable area to the whole item, frontmatter included.
- 🔵 **Scope**: Two independently deliverable capabilities share one story
  **Location**: Requirements
  The story combines new criterion operations in `accelerator work` and `/update-work-item` with the removal of edit limits in `/stress-test-work-item`. By the item's own description, the second relies on the existing `accelerator work update` command and not on the new operations, so each could be delivered, released or rolled back without the other.
- 🔵 **Testability**: Command outcome of a no-op tick is not specified
  **Location**: Acceptance Criteria
  The Requirements call ticking a ticked criterion a no-op handled as the skill's no-op field changes are, and the only criterion for it is a skill eval where one named criterion is already ticked. Nothing states what `accelerator work` does (exit code, file bytes, `last_updated`), or what happens when 'tick all' includes criteria that are already ticked.
- 🔵 **Testability**: Expected bytes at the edges of a move are undefined
  **Location**: Acceptance Criteria
  The move criterion requires the rest of both bodies to stay byte for byte the same, but does not say what happens to blank lines around the removed or appended criterion. It also tests only a follow-up that already has criteria, and leaves open moving the source's only criterion and moving to a section that exists but holds no criteria.
- 🔵 **Testability**: 'Changes nothing else' does not account for update timestamps
  **Location**: Acceptance Criteria
  One stress-test criterion says the skill 'changes nothing else' and another says 'every frontmatter field is byte for byte unchanged', but neither says whether `last_updated` and `last_updated_by` may change. The tick and move criteria compare only the body, so they do not say either.
- 🔵 **Testability**: Stale-preview refusal lacks the input the command needs
  **Location**: Acceptance Criteria
  The command must refuse when a criterion has 'changed since it was previewed', but the preview is shown by the skill, and the item does not say what the command receives to detect the change. It also does not say what counts as a change: the criterion's text, its box, its number, or any edit to the file.

#### Suggestions

- 🔵 **Clarity**: "The user" names both the decision-maker and the skills' user
  **Location**: Context
  In Context, Assumptions and Drafting Notes, "the user" is the person who decided this item's scope on 2026-12-30. In the Requirements and Acceptance Criteria, "the user" is anyone running the skills.
- 🔵 **Completeness**: The user decision is cited from a file outside the repository
  **Location**: References
  The References section cites the user's decision at a path under `~/.local/share/`, on one person's machine. The Context quotes part of the decision, but not the options considered or the full answer.
- 🔵 **Dependency**: The order of command, skill and evals is implied but not stated
  **Location**: Requirements
  The `/update-work-item` changes and their evals need the new `accelerator work` criterion operations to exist first, because the evals check that the skill makes its change through that command. The `/stress-test-work-item` changes use the existing `accelerator work update` and do not wait for it. The item states neither point.
- 🔵 **Scope**: Moving a criterion carries much of the size and can be staged
  **Location**: Requirements
  Ticking changes one box in one file, while moving needs two files under lock, an all-or-nothing write with rollback, and several refusals of its own. The decision document proposed this work as a "small new item", and the move is a large part of what makes it bigger.
- 🔵 **Scope**: Summary promises more than the scope delivers
  **Location**: Summary
  The Summary gives the outcome as "no change to a work item ever needs a hand edit". The Requirements deliver two specific abilities, and Out of scope excludes free edits of other body sections through `/update-work-item`, so an ad hoc wording fix still needs a stress test, refinement or review.
- 🔵 **Scope**: Adding the stress-test skill to the benchmark guards is adjacent work
  **Location**: Requirements: Tests, evals and documentation
  The item adds `stress-test-work-item` to the skills guarded by `test_work_skill_benchmarks.py` and `test_work_skill_eval_contract.py`, and says that it is in neither list today. This closes an existing test-coverage gap and is not itself part of lifting the edit limits.
- 🔵 **Testability**: All-or-nothing is not tested for a request that includes a move
  **Location**: Acceptance Criteria
  The Requirements make all operations of a request atomic, field changes included, and say a move changes both items or neither. The criteria test refusal within ticks plus a `status` change, and a move whose second write fails, but not a request that combines a valid move with a refused tick or field change.
- 🔵 **Testability**: One passing eval run is weak evidence for model behaviour
  **Location**: Acceptance Criteria
  The evals criterion is met when each added or changed eval has 'a `with_skill` run with a `pass_rate` of 1.0'. As model behaviour varies between runs, one passing run among several failing ones would satisfy the wording.

### Strengths

- ✅ Criterion, box, numbering and code-fence handling are defined at the head of the Requirements, before they are used.
- ✅ The Summary names the user, the two skills, the new abilities and the outcome (no change to a work item needs a hand edit).
- ✅ The Dependencies section limits the PP-1109 block to its last phase, by name, and says the earlier phases do not wait, which matches the phase order in the PP-1109 research.
- ✅ The Out of scope list is explicit. It excludes free body edits through /update-work-item, criterion rewording, other skills, sync behaviour, PP-1088's delegated mode and PP-1092's setting, and says where most of that work belongs.
- ✅ Criteria 1 to 7 state byte-level outcomes, exit status and file state, so each gives a definitive pass or fail without a model.

### Recommended Changes

1. **Define a criterion's text** (addresses: What counts as a criterion's
   "text" is not defined) and the comparison used to match it.
2. **Add criteria for the stress-test field rules and safeguards** (addresses:
   Several stress-test requirements have no criterion).
3. **Name PP-1103 as a consumer of the release** (addresses: The PP-1103
   trial's need for an installed release is not captured).
4. **Settle the edges of the command**: no-ops, tick with move, the stale
   preview, blank lines, empty sections, timestamps (addresses: the minor
   clarity and testability findings).
5. **Complete Dependencies and the notes**: PP-1088, the coarse frontmatter
   link, PP-1109's own text, the order of work (addresses: the minor dependency
   and scope findings).

## Per-Lens Results

### Clarity

**Summary**: The work item is clear overall: it defines criterion, box and follow-up up front, separates what the skill does from what the command does, and keeps Context, Requirements and Acceptance Criteria aligned. The main ambiguity is what a criterion's "text" covers, since matching, duplicate detection and preview all depend on it. Smaller gaps concern automatic timestamp changes, combined operations on one criterion, and how the command knows what was previewed.

**Strengths**:

- Criterion, box, numbering and code-fence handling are defined at the head of the Requirements, before they are used.
- The numbering rule (numbers refer to the item as it stood before the request) removes an obvious ambiguity and is illustrated by a concrete criterion.
- Responsibilities are attributed explicitly: the skill previews and confirms, `accelerator work` makes the change, and the Edit tool is not used on criteria.
- Context states the current limits of both skills precisely, and the Requirements answer each of those limits.
- The reading of "any part of the work item" is recorded as an assumption, with the consequence if it is wrong.

**Findings**:

- **What counts as a criterion's "text" is not defined** (major, confidence medium; Requirements)

  The Requirements define a criterion as the list item with its continuation lines and nested lists, but never define its "text". The move rule lists "its text, nested content and box" as separate things, while selection by "a part of its text" and the refusal when the follow-up "already holds a criterion with the same text" do not say whether nested content, line wrapping, letter case or the box count.

  **Impact**: Implementers could reasonably differ on whether a phrase in a nested bullet, or one that spans a wrapped line, selects a criterion, and on whether a ticked and an unticked copy are duplicates.

  **Suggestion**: Define "text" beside criterion and box, stating whether it includes nested content and excludes the box, and how line breaks and case are treated when matching and comparing.

- **"Changes nothing else" leaves `last_updated` fields unresolved** (minor, confidence medium; Acceptance Criteria)

  The criterion for stress-test field changes says the skill "changes nothing else", and the one for criteria-only changes says every frontmatter field is byte for byte unchanged. The item never says whether `last_updated` and `last_updated_by` are refreshed by a field change, a tick or a move; the criteria for ticks and moves speak only of the body.

  **Impact**: If the command stamps these fields, a correct implementation could contradict the literal wording, and a reader cannot tell which behaviour is intended for ticks and moves.

  **Suggestion**: State for each kind of change whether the `last_updated` fields are refreshed, and except them from "nothing else" where they are.

- **Ticking and moving the same criterion in one request is undefined** (minor, confidence medium; Requirements)

  Criterion operations may be combined in one request, and a move carries the criterion with its "box unchanged". The item does not say what happens when one request both ticks and moves the same criterion, for example "tick all and move criterion 2".

  **Impact**: The request could be refused, or the criterion could arrive in the follow-up ticked or unticked, and each outcome fits some of the wording.

  **Suggestion**: State whether this combination is refused or, if allowed, which box state the moved criterion has.

- **How the command knows which criterion was previewed is not stated** (minor, confidence medium; Requirements)

  The command must refuse when "the criterion is no longer the one previewed, because the file changed in between". The skill shows the preview, and a criterion may be named by number alone, so the item does not say what the command compares against or whether an unrelated change to the file also counts.

  **Impact**: One reader could refuse on any change to the file and another only on a change to the named criterion.

  **Suggestion**: State what the skill passes to the command to identify the previewed criterion, or at least that only a change to that criterion causes the refusal; leave the flag design to the plan.

- **No-op handling is defined only by reference, and not for mixed requests** (minor, confidence medium; Requirements)

  Ticking an already ticked criterion is "a no-op handled as the skill's no-op field changes are", but that handling is not described. Only the single-criterion case is spelled out in the Acceptance Criteria (it reports that no change is needed), not a request such as "tick all" where some criteria are already ticked.

  **Impact**: A reader must open the skill to learn the behaviour, and may wonder whether a no-op stops the other operations under the all-or-nothing rule.

  **Suggestion**: Summarise the existing no-op behaviour in a clause and say that no-ops in a mixed request do not stop the remaining operations, if that is the intent.

- **"The user" names both the decision-maker and the skills' user** (suggestion, confidence medium; Context)

  In Context, Assumptions and Drafting Notes, "the user" is the person who decided this item's scope on 2026-12-30. In the Requirements and Acceptance Criteria, "the user" is anyone running the skills.

  **Impact**: Context usually resolves it, but a reader without the background could briefly take a scope decision for skill behaviour.

  **Suggestion**: Use a distinct name, such as the skills' owner, for the person who made the scope decisions.

### Completeness

**Summary**: The work item is structurally complete and dense for a story: every expected section is present and substantive, the user and need are identified, and the frontmatter values are recognised and consistent with the body labels. An implementer could start planning without follow-up questions. The only gaps are an unconfirmed reading of the user's decision that is not listed as open, and a source reference other readers cannot open.

**Strengths**:

- The Summary names the user, the two skills, the new abilities and the outcome (no change to a work item needs a hand edit).
- The Context explains why the work is needed: what each skill can and cannot change today, a concrete failure case, and the user's decision that prompted it.
- The Requirements define criterion, box, numbering and follow-up, then cover each skill separately along with tests, evals, documentation and an explicit out-of-scope list.
- Fifteen specific acceptance criteria cover the command, both skills, the evals and the documentation, and an introduction says how the behavioural ones are proved.
- Dependencies, Assumptions, Technical Notes and Drafting Notes all carry useful content, and the notes separate drafting decisions from what the user asked for.
- The frontmatter has a recognised kind, status and priority that match the body labels, and its links match the Dependencies and References sections.

**Findings**:

- **Unconfirmed reading of the user's decision is not listed as an open question** (minor, confidence medium; Open Questions)

  Open Questions says nothing blocks research or planning, but the first Assumption is an unconfirmed reading of the user's words: that "any part of the work item" includes the frontmatter. It says the field changes leave this item if the user meant body sections only.

  **Impact**: A requirement bullet and parts of two acceptance criteria rest on this reading, so a reader who checks only Open Questions could plan that work without knowing it may be removed.

  **Suggestion**: Confirm the reading with the user and record the answer in Context, or list it under Open Questions with the current assumption as the default.

- **The user decision is cited from a file outside the repository** (suggestion, confidence medium; References)

  The References section cites the user's decision at a path under `~/.local/share/`, on one person's machine. The Context quotes part of the decision, but not the options considered or the full answer.

  **Impact**: Other readers cannot open the source, so they cannot check how the requirements follow from the decision.

  **Suggestion**: Add a sentence or two to Context giving the question asked, the options and the answer, so the item stands without the external file.

### Dependency

**Summary**: The main coupling, that PP-1109's last phase waits for this item, is captured precisely, and no hidden upstream blocker would stop the work from starting. The gaps are downstream and lateral. The end-to-end trial (PP-1103) needs a released and installed plugin containing this work but is not named. PP-1109's own text does not reflect the dependency, and the coupling with PP-1088 sits only in the Drafting Notes.

**Strengths**:

- The Dependencies section limits the PP-1109 block to its last phase, by name, and says the earlier phases do not wait, which matches the phase order in the PP-1109 research.
- It states that merging is not enough: a run can use the new abilities only once a plugin release containing them is installed.
- Out of scope assigns the edits to the orchestration skills and to PP-1109's text to PP-1109, so ownership across the boundary is clear.
- The follow-up item of a move must already exist, and creating it is assigned to /refine-work-item and /create-work-item, so that runtime prerequisite is explicit.

**Findings**:

- **The PP-1103 trial's need for an installed release is not captured** (major, confidence medium; Dependencies)

  Dependencies says a run can use the new abilities only once a plugin release containing them is installed, but names no consumer of that release. PP-1103, the end-to-end trial blocked by PP-1109, is that consumer: its R1 observation requires every change to a work item to be made by a work-item skill, which includes criterion ticks at W11. Its preconditions check only that PP-1102, PP-1098 and PP-1109 are merged, not which plugin version is installed.

  **Impact**: PP-1109 and this item could both be merged and the trial started on an older installed plugin, where no skill can tick or move a criterion, so the trial would record a departure caused by a missed release step.

  **Suggestion**: Name PP-1103 in Dependencies as an indirect consumer, through PP-1109, that needs a plugin release containing this item installed before its run starts. Note that PP-1103's preconditions need a matching check.

- **PP-1109 does not record this dependency, and its text still maps the steps differently** (minor, confidence high; Dependencies)

  This item says it blocks PP-1109's last phase, but PP-1109 still states "Blocked by: none". It also still maps the W3 stress-test changes and W4 review fixes to `/update-work-item`, in its Requirements and, by reference, its first acceptance criterion. The user's Q1 decision corrects that mapping. This item says PP-1109 makes the edits to its own text, but does not say they must happen before the last phase starts.

  **Impact**: Someone planning from PP-1109 alone would see no blocker and could write the last phase to the old mapping, which this item does not support because general body edits through `/update-work-item` are out of scope.

  **Suggestion**: In the Blocks entry, say that PP-1109 needs its W3 and W4 mapping corrected and a blocked-by entry for this item added before its last phase is planned.

- **The frontmatter blocks all of PP-1109, while the body blocks only its last phase** (minor, confidence medium; Frontmatter: blocks)

  The frontmatter has `blocks: ["work-item:PP-1109"]`, which covers the whole item, while the Dependencies section says only PP-1109's last phase waits. The field has no way to express a phase.

  **Impact**: A tool or coordinator that schedules from frontmatter alone would hold all of PP-1109, including the phases that are free to start, and delay PP-1103 behind it.

  **Suggestion**: Keep the link, and add to the Dependencies entry that the frontmatter link is coarser than the real constraint and must not hold PP-1109's earlier phases.

- **Coordination with PP-1088 is missing from Dependencies** (minor, confidence high; Drafting Notes)

  The Drafting Notes say PP-1088 changes the same stress-test skill and that whichever lands second adapts, but Dependencies does not mention it. The overlap is also one of behaviour: PP-1088's delegated mode applies changes settled from evidence without the final confirmation, while this item keeps that confirmation as a safeguard and widens the editable area to the whole item, frontmatter included.

  **Impact**: If the two land without coordination, an unattended stress test could change the title, status or Requirements with no user approval, which neither item has decided on.

  **Suggestion**: Add a "Coordinates with: PP-1088" entry to Dependencies stating the shared `SKILL.md` and the open point: which parts a delegated run may change without confirmation is for PP-1088 to settle if it lands second.

- **The order of command, skill and evals is implied but not stated** (suggestion, confidence medium; Requirements)

  The `/update-work-item` changes and their evals need the new `accelerator work` criterion operations to exist first, because the evals check that the skill makes its change through that command. The `/stress-test-work-item` changes use the existing `accelerator work update` and do not wait for it. The item states neither point.

  **Impact**: The evals could be scheduled against an `accelerator` binary without the new operations, or the independent stress-test work could be held back needlessly.

  **Suggestion**: Add a short ordering note to Dependencies or Technical Notes: the command comes first, then the `/update-work-item` skill and its evals run against a build that contains it, while the stress-test part can proceed in parallel.

### Scope

**Summary**: The item is a clearly bounded story with one theme: work-item changes that no skill can make today. It does bundle two capabilities, in two skills, that could ship and roll back separately, but the user decided them together and PP-1109's last phase consumes both, so the delivery risk is low. The story kind fits, though criterion moves across two files make it larger than the small item first proposed.

**Strengths**:

- The Out of scope list is explicit. It excludes free body edits through /update-work-item, criterion rewording, other skills, sync behaviour, PP-1088's delegated mode and PP-1092's setting, and says where most of that work belongs.
- The Requirements and Acceptance Criteria cover the same ground: command behaviour, both skills, evals and documentation each have matching criteria.
- The Drafting Notes give the reason for covering both skills in one item, and separate the user's request from rules added in drafting.
- The Dependencies section limits the block to PP-1109's last phase, so this item does not hold up the earlier phases.

**Findings**:

- **Two independently deliverable capabilities share one story** (minor, confidence medium; Requirements)

  The story combines new criterion operations in `accelerator work` and `/update-work-item` with the removal of edit limits in `/stress-test-work-item`. By the item's own description, the second relies on the existing `accelerator work update` command and not on the new operations, so each could be delivered, released or rolled back without the other.

  **Impact**: The stress-test change, which is mostly skill text and evals, could wait on the harder Rust work for moves across two files, and a problem in one half would hold back both.

  **Suggestion**: Keeping one item is reasonable, given the user's joint decision and the shared consumer in PP-1109. State in the Drafting Notes or Technical Notes that the two halves are independent and may land as separate phases or pull requests, so that the plan can split them if one stalls.

- **Moving a criterion carries much of the size and can be staged** (suggestion, confidence medium; Requirements)

  Ticking changes one box in one file, while moving needs two files under lock, an all-or-nothing write with rollback, and several refusals of its own. The decision document proposed this work as a "small new item", and the move is a large part of what makes it bigger.

  **Impact**: If the two-file write proves difficult, ticking, which PP-1109 needs at step W11, would be delayed with it.

  **Suggestion**: Keep the move in scope, as the user asked for it, but note that tick and untick form a usable first increment and that the move can follow.

- **Summary promises more than the scope delivers** (suggestion, confidence medium; Summary)

  The Summary gives the outcome as "no change to a work item ever needs a hand edit". The Requirements deliver two specific abilities, and Out of scope excludes free edits of other body sections through `/update-work-item`, so an ad hoc wording fix still needs a stress test, refinement or review.

  **Impact**: The absolute goal invites scope growth, because any remaining gap in the work-item skills could be argued to belong to this item.

  **Suggestion**: Narrow the outcome to the gaps being closed, for example "so that ticking or moving a criterion, and applying any change agreed in a stress test, no longer needs a hand edit".

- **Adding the stress-test skill to the benchmark guards is adjacent work** (suggestion, confidence low; Requirements: Tests, evals and documentation)

  The item adds `stress-test-work-item` to the skills guarded by `test_work_skill_benchmarks.py` and `test_work_skill_eval_contract.py`, and says that it is in neither list today. This closes an existing test-coverage gap and is not itself part of lifting the edit limits.

  **Impact**: If the skill's existing evals or benchmark do not meet the guards, bringing them into line could add work unrelated to the new behaviour.

  **Suggestion**: Keep it if the cost is small, since the evals are being changed anyway. Otherwise state that it may move to a separate chore if existing evals unrelated to this change need rework.

### Testability

**Summary**: The criteria are unusually verifiable: most give a concrete fixture, action and exact outcome, and the item says which are proved by Rust tests and which by evals. The main gap is on the stress-test side, where several stated requirements (field rules, adding a section, an edit whose target text is missing) have no criterion. A few command-level outcomes (no-ops, separators around a moved criterion, timestamp changes) also leave the expected result open.

**Strengths**:

- Criteria 1 to 7 state byte-level outcomes, exit status and file state, so each gives a definitive pass or fail without a model.
- The verification method is stated for criteria 1 to 12 (Rust tests or skill evals with a recorded passing run).
- Negative paths are specified as fully as the happy paths: ambiguous matches, a failed second write, enumerated refusals and a declined confirmation.
- Broad terms such as 'all criteria' and 'any part of the item' are bounded by definitions of criterion, box and numbering, and by the list of parts the stress test may change.

**Findings**:

- **Several stress-test requirements have no criterion** (major, confidence high; Acceptance Criteria)

  The Requirements say `/stress-test-work-item` may add a template section the item lacks, refuses `id` changes, warns before changing `date`, canonicalises `parent`, and reports an edit whose target text is missing while applying the others. No Acceptance Criterion exercises any of these; the stress-test criteria cover only Summary, Requirements, title and `priority` edits, an edit to one section only, a declined update and the no-redesign rule.

  **Impact**: The work could meet every criterion while the new field rules or the partial-failure safeguard are missing or broken.

  **Suggestion**: Add a criterion such as: "Given agreed changes that add a missing Assumptions section, change `date` and `parent`, and include one edit whose target text is no longer in the file, when the user approves, then the section is added, the `date` warning is shown before the write, `parent` is written in canonical form, the missing edit is reported and the others are applied; and given a request to change `id`, then it is refused".

- **Command outcome of a no-op tick is not specified** (minor, confidence high; Acceptance Criteria)

  The Requirements call ticking a ticked criterion a no-op handled as the skill's no-op field changes are, and the only criterion for it is a skill eval where one named criterion is already ticked. Nothing states what `accelerator work` does (exit code, file bytes, `last_updated`), or what happens when 'tick all' includes criteria that are already ticked.

  **Impact**: A Rust test of the no-op, or of the common mixed 'tick all' case, has no defined expected result.

  **Suggestion**: Add to the command criteria: "when the only operation is a no-op, the command exits 0 and the file is byte for byte unchanged; when some of the named criteria are already ticked, the others are ticked and the command succeeds".

- **Expected bytes at the edges of a move are undefined** (minor, confidence medium; Acceptance Criteria)

  The move criterion requires the rest of both bodies to stay byte for byte the same, but does not say what happens to blank lines around the removed or appended criterion. It also tests only a follow-up that already has criteria, and leaves open moving the source's only criterion and moving to a section that exists but holds no criteria.

  **Impact**: Two implementations that differ in blank lines could both claim to pass, and the empty-section results cannot be asserted.

  **Suggestion**: State the separator rule (for example, exactly one newline before the appended criterion and the section's trailing blank line kept), and add the cases of an empty follow-up section and a source left with no criteria.

- **'Changes nothing else' does not account for update timestamps** (minor, confidence medium; Acceptance Criteria)

  One stress-test criterion says the skill 'changes nothing else' and another says 'every frontmatter field is byte for byte unchanged', but neither says whether `last_updated` and `last_updated_by` may change. The tick and move criteria compare only the body, so they do not say either.

  **Impact**: If a write refreshes these fields, a strict comparison fails correct behaviour, and a lenient grader has no stated basis for allowing it.

  **Suggestion**: State for each kind of write whether `last_updated` and `last_updated_by` change, and exclude them explicitly from the comparisons where they do.

- **Stale-preview refusal lacks the input the command needs** (minor, confidence medium; Acceptance Criteria)

  The command must refuse when a criterion has 'changed since it was previewed', but the preview is shown by the skill, and the item does not say what the command receives to detect the change. It also does not say what counts as a change: the criterion's text, its box, its number, or any edit to the file.

  **Impact**: The precondition cannot be set up unambiguously in a Rust test; for example, an insertion above the criterion that shifts its number may or may not count.

  **Suggestion**: Define it by observable input, leaving the flag's form to the plan: "Given the previewed text and box passed with the request, when the criterion at that number no longer has that text and box, then the command refuses".

- **All-or-nothing is not tested for a request that includes a move** (suggestion, confidence medium; Acceptance Criteria)

  The Requirements make all operations of a request atomic, field changes included, and say a move changes both items or neither. The criteria test refusal within ticks plus a `status` change, and a move whose second write fails, but not a request that combines a valid move with a refused tick or field change.

  **Impact**: An implementation could complete the move before refusing the other operation and still pass every criterion.

  **Suggestion**: Extend the second criterion: "and when a request combines a valid move with a refused tick or an invalid field value, then both the source and the follow-up are unchanged".

- **One passing eval run is weak evidence for model behaviour** (suggestion, confidence medium; Acceptance Criteria)

  The evals criterion is met when each added or changed eval has 'a `with_skill` run with a `pass_rate` of 1.0'. As model behaviour varies between runs, one passing run among several failing ones would satisfy the wording.

  **Impact**: Key safeguards, such as writing nothing before confirmation, could be recorded as proved while failing intermittently.

  **Suggestion**: Require every recorded `with_skill` run of the final skill text to pass, and state the number of runs, at least for the confirmation and no-redesign evals.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-30

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Clarity**: What counts as a criterion's "text" is not defined — Resolved, except for a criterion without a box
- 🟡 **Dependency**: The PP-1103 trial's need for an installed release is not captured — Resolved
- 🟡 **Testability**: Several stress-test requirements have no criterion — Resolved
- 🔵 **Clarity**: timestamps, tick with move, the previewed criterion, no-ops, two meanings of "the user" — Resolved, except who detects a no-op
- 🔵 **Completeness**: Unconfirmed reading not listed as an open question — Still present
- 🔵 **Dependency**: PP-1109's text, the coarse link, PP-1088, the order of work — Resolved, with small additions below
- 🔵 **Scope**: independent halves, the move staged, the Summary's promise — Resolved by the Technical Notes and Summary
- 🔵 **Testability**: no-ops, a move's edges, timestamps, the stale preview, all-or-nothing with a move — Resolved, except the exact lines of a move

### New Issues Introduced

- 🟡 **Clarity** (major, Requirements): Blank line that 'goes with' a moved criterion has two readings — The move rule says that where the criterion stood between blank lines in the source, 'one of the two goes with it'. This can mean that one blank line is deleted from the source, or that it travels with the criterion into the follow-up. The adjacent rule that the criterion follows the previous one 'on the next line' suggests deletion but does not say so, and the fifth Acceptance Criterion only refers back to 'the one blank line the Requirements describe'.
- 🟡 **Clarity** (major, Requirements): Order of command and preview is unclear for all-no-op requests — For a request made only of no-ops, the command 'succeeds and leaves the file as it was, and the skill then says that no change is needed, without a preview'. 'Then' suggests the skill runs the command first, but elsewhere the skill calls the command only after a preview and confirmation, and passes it the previewed text and box.
- 🟡 **Testability** (major, Acceptance Criteria): Moving several criteria in one request has no expected result — The Requirements let one request move one or several criteria, but the move criterion (5) covers only a single one. Neither section says whether several moved criteria arrive in document order or request order, nor how blank lines are handled when adjacent criteria move together.
- 🔵 **Clarity** (minor, Requirements): 'Text' is undefined for a criterion without a box — A criterion's text is defined as 'what follows the box', but the item recognises criteria with no box and refuses only ticks and unticks on them, which implies they can be moved. Their text, needed for matching, preview and duplicate checks, has no definition, nor does the 'box' value the skill passes for them.
- 🔵 **Clarity** (minor, Requirements): Rule for failing eval runs differs between Requirements and criteria — The Requirements say every `with_skill` run recorded for an added or changed eval passes in full and 'a failing run is fixed, not left out'. The Acceptance Criteria apply the 1.0 pass rate to runs recorded 'under the final skill text'. A run is a past result, so 'fixed' could mean changing the skill and re-running, or correcting the record, and it is unclear whether failures under earlier skill text must stay recorded.
- 🔵 **Completeness** (minor, Open Questions): Pending owner confirmation is not listed as an open question — Open Questions says "None that block research or planning", but Assumptions says the reading of "any part of the work item" as including the frontmatter and `status` is "put to the owner to correct if wrong". The item does not say whether the owner has answered, and a different answer would remove the field changes from this item.
- 🔵 **Dependency** (minor, Dependencies): No one is assigned to record the release prerequisite in PP-1103 — Dependencies says the PP-1103 trial needs a plugin release containing this item to be installed, not only this item merged. PP-1103's own preconditions and blockers list only merged items (PP-1102, PP-1098, PP-1109) and the active gating hook. This item assigns the matching corrections to PP-1109 but none to PP-1103.
- 🔵 **Dependency** (minor, Dependencies): Landing-order effect of sharing the stress-test skill with PP-1088 is not stated — The PP-1088 entry says neither item needs the other, but both change `skills/work/stress-test-work-item/SKILL.md`, including how agreed changes are applied. This item also puts that skill under the benchmark digest guard and requires eval runs recorded under the final skill text, so whichever item lands second must reconcile the wording and probably re-record the benchmark.
- 🔵 **Scope** (minor, Technical Notes): Two independently deliverable changes share one story — The story joins new criterion operations for `/update-work-item`, which need a new CLI capability, with lifting the edit limits of `/stress-test-work-item`, which uses the existing `accelerator work update`. The Technical Notes say the halves "are independent and can land as separate phases or pull requests", so each could be completed or rolled back without the other.
- 🔵 **Scope** (minor, Requirements): Moving a criterion accounts for much of the story's size — Ticking and unticking change one box in one file, while moving needs a change to two files that succeeds or fails as a whole, placement and blank-line rules, and several refusals of its own. The Technical Notes already call ticking and unticking "a usable first step, with the move after".
- 🔵 **Testability** (minor, Acceptance Criteria): Expected bytes for a move into an empty section are not fixed — Criterion 5 says the same byte-for-byte result holds when the follow-up's section is empty, but the Requirements say only that the criterion goes directly under the heading after one blank line. They do not say whether an existing blank line is reused, whether a blank line precedes the next heading, or where the criterion goes when the section holds prose or subheadings but no criteria.
- 🔵 **Testability** (minor, Acceptance Criteria): Tick criterion checks the body only, not the whole file — The Requirements say a tick or untick changes the box and nothing else in the file, and that `last_updated` and `last_updated_by` do not change. Criterion 1 compares only the body, so a tick that rewrote the frontmatter would still pass.
- 🔵 **Testability** (minor, Acceptance Criteria): Several matching and change-detection rules have no criterion — Three stated rules are not exercised by any criterion: text matches across line breaks and is case-sensitive; an unrelated change to the file since the preview does not cause a refusal; and a number that names no criterion is refused, since criterion 4 covers only text that matches none.
- 🔵 **Testability** (minor, Acceptance Criteria): One passing run is thin evidence for skill behaviour — Criteria 9 to 14 are proved by model-run evals, whose results vary between runs, yet criterion 16 accepts one recorded `with_skill` run per eval. The related requirement that a failing run is fixed, not left out, cannot be checked from the recorded benchmark.
- 🔵 **Testability** (minor, Acceptance Criteria): The no-redesign criterion depends on what the skill prefers — Criterion 14 starts from a stress test in which the skill "prefers another architecture". That is an internal state of the model, which a tester can neither set up nor observe.
- 🔵 **Clarity** (suggestion, Summary): 'Any part' is stated without its `id` exception — The Summary, the stress-test heading and the documentation criterion say `/stress-test-work-item` can change 'any part' of an item, while the Requirements and Assumptions say `id` can never be changed.
- 🔵 **Completeness** (suggestion, References): PP-1103 is missing from References — Dependencies names PP-1103, the end-to-end trial, as a consumer of the release, but the Related list in References gives only PP-1109, PP-1088 and PP-1092.
- 🔵 **Dependency** (suggestion, Dependencies): PP-1092 is a declared relation but is missing from Dependencies — PP-1092 is in the `relates_to` frontmatter, and Drafting Notes say it would later set which of these skills' confirmations a user wants. The Dependencies section does not mention it, although this item adds a confirmation to `/update-work-item` and widens what the stress-test confirmation covers.
- 🔵 **Scope** (suggestion, Assumptions): Frontmatter editing in the stress test rests on an unconfirmed scope reading — The Assumptions read the owner's "any part of the work item" as including frontmatter fields, and say that if only body sections were meant, the field changes leave this item. That reading brings in the field rules, a new `allowed-tools` permission and parts of several acceptance criteria.
- 🔵 **Scope** (suggestion, Requirements: Tests, evals and documentation): Adding the stress-test skill to the benchmark guards is adjacent work — The item also adds `stress-test-work-item` to the skills guarded by `test_work_skill_benchmarks.py` and `test_work_skill_eval_contract.py`, where it is absent today. This is test-infrastructure work that neither user-facing ability needs, though the Drafting Notes justify it because the skill's evals change here.
- 🔵 **Testability** (suggestion, Acceptance Criteria): "Any part" is sampled, leaving some formerly forbidden sections untested — The Summary promises that `/stress-test-work-item` can change any part of the item. The behavioural criteria exercise the Summary, Requirements, title, `priority`, `parent`, `date` and an added Assumptions section, but not Context, Open Questions, Drafting Notes or References, which the skill is forbidden to change today.

### Assessment

The three earlier major findings are resolved. Three new ones come from the new
move and no-op rules: the blank line of a moved criterion, who detects a
request of no-ops, and the order of several moved criteria. All need wording
and test cases only.

## Re-Review (Pass 3) — 2026-12-30

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Clarity**: Blank line that 'goes with' a moved criterion has two readings — Resolved
- 🟡 **Clarity**: Order of command and preview is unclear for all-no-op requests — Resolved
- 🟡 **Testability**: Moving several criteria in one request has no expected result — Resolved
- 🔵 **Clarity**: criterion without a box, failing eval runs, the `id` exception — Resolved
- 🔵 **Completeness**: pending owner confirmation, PP-1103 in References — Resolved
- 🔵 **Dependency**: PP-1103's precondition, PP-1088's landing order, PP-1092 — Resolved
- 🔵 **Scope**: two halves in one story, the size of the move, the benchmark guards — Accepted: the owner decided both halves together, and the Technical Notes give the order in which they can land
- 🔵 **Testability**: whole-file comparison, matching rules, no-redesign precondition, sampled sections — Resolved; the empty-section layout partly; one run per eval is kept, as the existing benchmarks do

### New Issues Introduced

- 🟡 **Clarity** (major, Requirements): Outcome is unclear when a criterion's number shifts after the preview — The Requirements say a write is refused when the criterion's text or box has changed since the preview, and that 'any other change to the file does not count'. They do not say how the criterion is found again if another criterion was inserted or removed above it: by its number, which now points at different text, or by its previewed text, which is unchanged but at a new number.
- 🔵 **Clarity** (minor, Requirements): 'All criteria' is undefined when some criteria have no box — The skill accepts requests to tick or untick 'all criteria', a criterion may have no box, and the command refuses when 'the criterion to tick or untick has no box'. It is unclear whether 'all' means every criterion, so that one without a box refuses the whole request, or only every criterion that has a box.
- 🔵 **Clarity** (minor, Requirements): Precedence between no-ops and the move-and-tick refusal is not stated — A no-op 'does not stop the other operations of the request', but a request that 'both moves a criterion and ticks or unticks it' is refused. When the criterion being moved is already ticked and the same request ticks it, both rules apply and give opposite outcomes; the skill also leaves no-ops out of the preview, so it might never pass the conflicting tick to the command.
- 🔵 **Completeness, dependency and scope** (minor, Open Questions): The open question on frontmatter fields has no point by which it must be settled — The item asks the owner whether "any part of the work item" includes frontmatter fields such as `status`, and proceeds on the assumption that it does. It says this does not block research or planning, but not when the answer is needed, although the Assumptions say a "no" removes the field changes from the item.
- 🔵 **Completeness, dependency and scope** (minor, Dependencies): The question handed to PP-1088 is not recorded there, and nobody is asked to record it — The item leaves PP-1088 (a mode of the stress-test skills that runs without a user) to settle what such a run may change without confirmation, now that the skill can change the whole item. PP-1088 has no such open question and does not mention this item, and unlike the PP-1109 and PP-1103 entries, this one names nobody to update it.
- 🔵 **Completeness, dependency and scope** (minor, Dependencies): The PP-1109 phase that is blocked cannot be found in PP-1109 — The item says it blocks only PP-1109's last phase, quoted as "Work-item skills only, then the search". PP-1109's text defines no phases; it lists "Work-item skills only" as its first requirement and says the rules can land "in the order listed, the largest last", which suggests a different order.
- 🔵 **Completeness, dependency and scope** (minor, Requirements): Two independent halves of unequal size share one story — The story combines criterion operations in `/update-work-item`, which need new CLI behaviour including an all-or-nothing change to two files, with lifting the edit limits of `/stress-test-work-item`, which uses the existing `accelerator work update`. The Technical Notes say the halves are independent and can land separately; the Drafting Notes keep them together because the owner decided them together and PP-1109's last phase needs both.
- 🔵 **Testability** (minor, Acceptance Criteria): Move criterion defers five variants' expected results to the Requirements — Criterion 5 states the exact result for a move to a follow-up that has criteria, but covers five further cases (draft follow-up, empty section, prose-only section, criterion with no box, source's only criterion) with 'also gives the files the Requirements describe'. The tester must derive each expected file from the placement and blank-line rules, and the empty-section layout is the least obvious: the rules ask for one blank line before the criterion and for the blank line before the next heading to stay.
- 🔵 **Testability** (minor, Acceptance Criteria): Leaving no-ops out of a mixed preview is not verified — The Requirements say `/update-work-item` leaves no-ops out of the preview. Criterion 11 checks only a request that is entirely a no-op, and criterion 3 checks a mixed request only at the command level, so no criterion checks the preview of a mixed request.
- 🔵 **Testability** (minor, Acceptance Criteria): The disputed `status` field is not exercised for the stress test — The Open Questions and Assumptions single out `status` as the field whose inclusion in 'any part of the work item' needs the owner's confirmation. The stress-test criteria exercise only the title, `priority`, `parent`, `date` and `id`.
- 🔵 **Testability** (minor, Acceptance Criteria): Tick-all with a criterion that has no box has no stated check — The item allows ticking all criteria and refuses a tick on a criterion with no box, and a refusal stops the whole request. Together these imply that 'tick all' fails when any one criterion has no box, but no criterion states it: criterion 9 covers only a tick on a single boxless criterion. The refusal of an untick on a boxless criterion is not named there either.
- 🔵 **Clarity** (suggestion, Drafting Notes): Context and Drafting Notes differ on whether the owner asked for unticking — The Context says the owner chose an option that 'teaches `/update-work-item` to tick and move criteria'. The Drafting Notes say 'the owner asked only for ticking, unticking and moving'. The recorded decision does not mention unticking.
- 🔵 **Completeness, dependency and scope** (suggestion, Frontmatter: relates_to): PP-1103 is described as a consumer but is not linked in the frontmatter — The Dependencies section names PP-1103 (the end-to-end trial) as a consumer that needs a release containing this work installed, but `relates_to` lists only PP-1088 and PP-1092.
- 🔵 **Completeness, dependency and scope** (suggestion, Requirements): Adding the stress-test skill to the benchmark guards is separable test-tooling work — The item also brings `stress-test-work-item` under two benchmark guard tests that do not cover it today. The Drafting Notes justify this because its evals change here, but neither user-facing ability depends on it.
- 🔵 **Testability** (suggestion, Acceptance Criteria): One passing run is weak evidence for model-dependent behaviour — Criterion 17 accepts a single recorded `with_skill` run per eval at a `pass_rate` of 1.0. The Requirements allow a failing run to be followed by a correction to the skill or the eval and another run, so an intermittent failure can end with one recorded pass. The Drafting Notes say one run follows the existing benchmarks.

### Assessment

One major finding remains, under the threshold of two, so the item is acceptable.
It and the minor findings were then addressed in the item: the previewed text
identifies a criterion at write time, "all" means every criterion with a box, a
move with a tick is refused even when the tick is a no-op, the empty-section
layout is spelt out, and the notes for PP-1088 and PP-1109 are completed. Kept as
they are: one item for both halves, the benchmark guards, and one recorded run
per eval.

## Re-Review (Pass 4) — 2026-12-30

**Verdict:** COMMENT

A delta pass with the clarity lens only, after the decisions on the listing and
on `parent`. Two Requirements sentences still said the opposite of the criteria:
that the skill "calls no command" when nothing changes, and that "`parent` is
canonicalised". Both are corrected. The refusals that only the Technical Notes
and the criteria named are now in the Requirements too, and the count of items
with nested lists is corrected in place.

### Previously Identified Issues

- 🟡 **Clarity**: Outcome is unclear when a criterion's number shifts after the preview — Resolved

### New Issues Introduced

- 🔵 **Clarity** (minor, Technical Notes): Interrupted move contradicts "both items or neither" — Resolved: the requirement names the exception
- 🔵 **Clarity** (minor, Technical Notes): Command shape is both left open and decided — Resolved: an option of `work update`
- 🔵 **Clarity** (minor, Requirements): Duplicate texts are both resolved by number and refused — Resolved: the refusal is about the part of a text that names a criterion
- 🔵 **Clarity** (minor, Technical Notes): Added newline is not covered by the byte-for-byte criterion — Resolved: the requirement and the criterion name it
- 🔵 **Clarity** (suggestion, Technical Notes): Note explains a phrase the item no longer contains — Resolved: removed

### Assessment

The Requirements, the criteria and the notes now agree. The item stays ready.
The plan review then added two facts to the Requirements: a failed write that
cannot be undone is a second exception, and a follow-up without frontmatter is
refused. Whether the criterion on a failed write should name the first is with
the user as Q6.
