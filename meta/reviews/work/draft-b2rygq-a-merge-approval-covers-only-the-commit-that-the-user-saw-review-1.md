---
type: "work-item-review"
id: "draft-b2rygq-a-merge-approval-covers-only-the-commit-that-the-user-saw-review-1"
title: "Work Item Review: A Merge Approval Covers Only the Commit That the User Saw"
date: "2026-12-30T10:27:47+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1125"
work_item_id: "PP-1125"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 4
tags: []
last_updated: "2026-12-30T10:33:48+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: A Merge Approval Covers Only the Commit That the User Saw

**Verdict:** REVISE

The item is one coherent story with explicit boundaries and mostly testable
criteria. Six major findings, from three lenses, come down to four faults. One
criterion asks for more than the tick can know. The facts that the new question
needs are gone before it is asked. Two failure paths have no stated outcome.

### Cross-Cutting Themes

- **An interruption after status 9** (flagged by: clarity, testability) — the
  criterion promises that no second watch starts, but the tick cannot see the
  head, so before the approval is unset it can only start the watch again.
- **What the new question can still know** (flagged by: clarity, completeness,
  dependency) — the approved commit, its time and the reason are unset before
  the question is written, and the host may no longer hold the commit.
- **Status 8 or 9** (flagged by: clarity, testability) — an approval removed
  during a watch fits both descriptions.

### Findings

#### Critical

None.

#### Major

- 🟡 **Clarity**: The interruption criterion conflicts with what the tick can know
  **Location**: Acceptance Criteria (4th criterion, a watch that ended with 9); Requirements: A lapsed approval is asked for again
  The Requirements say that an interruption "between these steps" (unset `approved`, set `ready`, tick) leads to the same question. The fourth criterion widens this to an interruption "at any point between" the watch ending with 9 and the next tick, and says that this tick prints `approval <key>`, not `watch <key>`.
- 🟡 **Clarity**: The question needs approval details that are unset before it is asked
  **Location**: Requirements: What the user is told
  The new approval question must give "the commit they approved, and when", and must compare that commit with the present head. However, the coordinator (on status 9) or the carry-over command unsets `approved` before the question is asked, and the record is described as holding only a commit and a fingerprint, with no time.
- 🟡 **Completeness**: The source of the lapsed approval's facts is not stated
  **Location**: Requirements: "A lapsed approval is asked for again" and "What the user is told"
  After a lapse, the new question must give the commit that the user approved and when, the files whose diff differs, and why the approval lapsed. The record holds only a commit ID and a fingerprint, with no time, and the coordinator (or the carry-over command) unsets `approved` before the question is asked.
- 🟡 **Testability**: The interruption case after status 9 may be impossible to pass as written
  **Location**: Acceptance Criteria (fourth criterion: a watch that ended with 9)
  The fourth criterion says that after a watch ends with 9, the next tick prints `approval <key>` and not `watch <key>`, even if the run is interrupted "at any point between the two" and `recover` runs first. If the interruption comes before `approved` is unset, the old approval is still in the record, and the Technical Notes say the tick cannot see the head and would start the same watch again.
- 🟡 **Testability**: No criterion covers an approval recorded without a fingerprint
  **Location**: Acceptance Criteria / Requirements (The record names the commit)
  The Requirements say that if the diff cannot be read when the approval is recorded, the commit is recorded alone, the approval holds for that commit, and it never carries over. No Acceptance Criterion checks this.
- 🟡 **Testability**: The outcome of a push after the final check is not specified
  **Location**: Acceptance Criteria / Requirements (The watch merges no other commit)
  The Requirements say the watch gives the host the approved commit to match, so that a push in the last moment is refused. The criteria check that A is passed as the commit to match, but not what the watch does when the host refuses because the head has moved: neither the exit status nor the printed line is given.

#### Minor

- 🔵 **Clarity**: 'Lapse' is defined for status 9 only but may cover other cases
  **Location**: Requirements: What the user is told; Acceptance Criteria (11th criterion, the approval question)
  "The approval has lapsed" is introduced as the meaning of exit status 9. An approval also ends when the carry-over command unsets it, when the run unsets it before resolving a conflict, and when an older record holds `true`.
- 🔵 **Clarity**: Exit status is ambiguous when the recorded approval is removed mid-watch
  **Location**: Acceptance Criteria (3rd criterion, a watch that waits); Requirements: The watch merges no other commit
  The third criterion says that when "the recorded approval changes" so that it no longer matches the head, the watch ends with 9. Removing the approval is also a change that leaves no match, but the Requirements say that a missing approval still ends with 8.
- 🔵 **Dependency**: PP-1103 does not record that it waits for this item
  **Location**: Dependencies
  This item says that it blocks PP-1103 (the end-to-end trial) and that PP-1103 checks its behaviour in a live run. PP-1103's own `blocked_by`, Dependencies and preconditions name only PP-1098, PP-1102 and PP-1109, and its plan is to be written once PP-1098 and PP-1109 have merged.
- 🔵 **Dependency**: The new reliance on the host's compare endpoint is not in Dependencies
  **Location**: Dependencies
  Dependencies lists only `gh`, "which the watch uses already". The Technical Notes, however, name GitHub's compare endpoint in the diff media type as the source of the fingerprint, which both the recording of an approval and the carry-over command need.
- 🔵 **Dependency**: The question after a lapse relies on the host keeping replaced commits
  **Location**: Requirements: What the user is told
  After a lapse, the new approval question must list the commits that are new, the files whose diff differs, and a link that compares the approved commit with the present head. After a forced push, the link and probably the lists need the host to still serve the approved commit.
- 🔵 **Dependency**: PP-1093 will replace a script this item names, but is not mentioned
  **Location**: Requirements: Conflicts during a rebase
  The conflict rule depends on `merge_state_file.py`: a conflict in a state file that this script merges does not unset the approval. PP-1109 records that this script is the mitigation only until PP-1093's merge helper for sync-state files lands.
- 🔵 **Scope**: The safety guard and the carry-over are separable increments
  **Location**: Requirements
  The story holds two parts of different size and risk. The first records the approved commit, refuses any other and asks again, which by itself stops an outside push from merging.
- 🔵 **Scope**: Sync-commit support serves a step that no skill has
  **Location**: Requirements: The sync commit
  The item adds a special exclusion for the active tracker's `last-sync.json`, with separate rules for its deletion, rename and mode change and for other trackers' records. It also says that the skills have no step for the sync commit, and puts adding one out of scope.
- 🔵 **Testability**: The boundary between exit status 8 and 9 is not pinned by a criterion
  **Location**: Acceptance Criteria (third and tenth criteria)
  The Requirements say that a missing approval still ends with 8 and that `true` counts as no approval, but no criterion asserts status 8. The criterion on `approved: true` says only that the watch "does not merge".
- 🔵 **Testability**: "Acts as it does today" gives no expected result
  **Location**: Acceptance Criteria (twelfth criterion: no approval is due)
  For an item with no approval due whose head changes during the watch, the criterion says only that the watch "acts as it does today". It does not state the behaviour to observe.
- 🔵 **Testability**: "All its rules hold" does not say which rules must hold
  **Location**: Acceptance Criteria (thirteenth criterion: `test_record_invariants.py`)
  The criterion requires that `test_record_invariants.py` covers three approval values "and all its rules hold". The rules are whatever the test file contains, so the criterion passes whenever the file passes, even if no rule concerns the new approval value.
- 🔵 **Testability**: Some stated comparison and conflict rules have no matching check
  **Location**: Acceptance Criteria (sixth and ninth criteria)
  The Requirements say that a rename or mode change of the active tracker's sync record counts as a difference, and that a conflict merged by `merge_state_file.py` does not itself unset the approval. The criteria name only a deleted sync record, and only conflicts in the item's own code or documents.

#### Suggestions

- 🔵 **Clarity**: 'An approval is due' has an unclear referent
  **Location**: Context
  The Context says that at some levels the user approves each pull request, then "This item calls that 'an approval is due'". "That" could mean the condition that the item needs an approval, or the moment when one is outstanding.
- 🔵 **Clarity**: 'Its value' does not resolve to one subject
  **Location**: Requirements: One definition
  After "`item_status.py` says what counts as an approval, for the tick and the watch alike", the next sentence says "Its value is added to `test_record_invariants.py` before any other change". Grammatically "Its" points to the script, but the intended subject seems to be the approval, and "value" could mean the new commit form alone or all the forms in the criterion (none, `true`, a commit).
- 🔵 **Completeness**: The user's decision D38 has no location
  **Location**: Drafting Notes / References
  The Drafting Notes say that the user's decision behind this item is D38 in the coordinator's list of decisions, and that it is not D38 in PP-1109's plan. Neither that section nor the References says where the coordinator's list is.
- 🔵 **Dependency**: The point at which PP-1109 stops blocking is not stated
  **Location**: Dependencies
  The item is blocked by PP-1109, but does not say whether work may start on top of pull request #380 or must wait until it merges. PP-1109's own Dependencies say that its last phase waits for PP-1115, so a wait for the merge also inherits that blocker.
- 🔵 **Scope**: Summary promises more pull requests than the item covers
  **Location**: Summary
  The Summary says without qualification that the user's approval of a pull request covers only the commit they saw, and that the watch refuses any other. Out of scope excludes the pull requests of the journal and of a deferred item's file, although the Open Questions say that these have approvals too.

### Strengths

- ✅ The Context points to the glossary for run terms, and the item defines its own key phrases, notably 'the same diff', with explicit inclusions and exclusions.
- ✅ The Summary names the user, the need and the benefit, then states the rule in three plain sentences.
- ✅ The blocker PP-1109 is named in both the frontmatter and Dependencies, with its pull request and the specific parts this item builds on (`--run`, status 8, `item_status.py`, `recovery.py`).
- ✅ Every requirement traces back to a single purpose stated in the Summary: an approval covers only the commit the user saw.
- ✅ The carry-over comparison is specified by two complementary lists, differences that keep the approval and differences that end it, which convert directly into parameterised tests.

### Recommended Changes

1. **Bound the interruption criterion** (addresses: The interruption criterion
   conflicts with what the tick can know; The interruption case after status 9
   may be impossible to pass as written)
   Allow one more watch that ends with 9, without a merge.
2. **Keep the lapsed approval in the record** (addresses: The question needs
   approval details that are unset before it is asked; The source of the lapsed
   approval's facts is not stated; The question after a lapse relies on the host
   keeping replaced commits; 'Lapse' is defined for status 9 only)
   Define a lapse once, move the approval to a field of its own, and compare per
   file.
3. **State the two failure paths** (addresses: No criterion covers an approval
   recorded without a fingerprint; The outcome of a push after the final check
   is not specified)
4. **Separate status 8 from 9, and complete the criteria** (addresses: the
   minor findings of clarity and testability)
5. **Complete the dependencies** (addresses: the findings of dependency)
6. **Order the work and explain the sync commit** (addresses: the findings of
   scope)

## Per-Lens Results

### Clarity

**Summary**: The item states one coherent intent across Summary, Requirements and Acceptance Criteria, names the actor for almost every action, and links its vocabulary to a glossary. The main problem is one inconsistency: the interruption criterion for a lapsed approval promises more than the Requirements and Technical Notes allow. The new approval question also relies on facts that the described steps have already removed, and a few terms ('lapse', 'due', 'Its value') have more than one reasonable reading.

**Strengths**:

- The Context points to the glossary for run terms, and the item defines its own key phrases, notably 'the same diff', with explicit inclusions and exclusions.
- Actors are named for most actions: the script writes the record, the watch refuses the merge, the coordinator unsets the approval, and the carry-over command moves it.
- Exit statuses 8 and 9 are clearly distinguished, and the Technical Notes explain why they must be separate.
- The Drafting Notes settle two likely misreadings: what 'the commit that the user saw' means, and the two different decisions numbered D38.

**Findings**:

- 🟡 **The interruption criterion conflicts with what the tick can know** (major, confidence high)
  **Location**: Acceptance Criteria (4th criterion, a watch that ended with 9); Requirements: A lapsed approval is asked for again

  The Requirements say that an interruption "between these steps" (unset `approved`, set `ready`, tick) leads to the same question. The fourth criterion widens this to an interruption "at any point between" the watch ending with 9 and the next tick, and says that this tick prints `approval <key>`, not `watch <key>`. If the interruption comes before `approved` is unset, the old commit is still in the record, and the Technical Notes say that the tick cannot see the head and would start the same watch again.

  **Impact**: An implementer cannot tell whether `recover` must detect the lapse itself, or whether one more watch that ends with 9 is acceptable before the question is asked.

  **Suggestion**: State what happens when the interruption comes after exit 9 but before the unset: either `recover` clears the approval (and how it knows to), or one repeated watch is allowed. Then make the requirement and the criterion cover the same interval.

- 🟡 **The question needs approval details that are unset before it is asked** (major, confidence medium)
  **Location**: Requirements: What the user is told

  The new approval question must give "the commit they approved, and when", and must compare that commit with the present head. However, the coordinator (on status 9) or the carry-over command unsets `approved` before the question is asked, and the record is described as holding only a commit and a fingerprint, with no time. The item does not say where the question gets these facts, or who gathers them.

  **Impact**: Implementers may choose different sources, and after an interruption the writer of the question may no longer know the approved commit or its time.

  **Suggestion**: Name where the lapsed commit, its approval time and the reason for the lapse are kept until the question is written, for example the events log or the record, and which actor writes them.

- 🔵 **'Lapse' is defined for status 9 only but may cover other cases** (minor, confidence medium)
  **Location**: Requirements: What the user is told; Acceptance Criteria (11th criterion, the approval question)

  "The approval has lapsed" is introduced as the meaning of exit status 9. An approval also ends when the carry-over command unsets it, when the run unsets it before resolving a conflict, and when an older record holds `true`. The Requirements list what "the new approval question" gives, while the criterion applies the list to "a question after a lapse", so it is unclear which of these cases need the full list.

  **Impact**: One implementer could give the full explanation only after status 9, and another after every ended approval, including older records where no approved commit is known.

  **Suggestion**: Define 'lapse' once, listing the cases it covers, and say which points apply when no earlier commit is known.

- 🔵 **Exit status is ambiguous when the recorded approval is removed mid-watch** (minor, confidence medium)
  **Location**: Acceptance Criteria (3rd criterion, a watch that waits); Requirements: The watch merges no other commit

  The third criterion says that when "the recorded approval changes" so that it no longer matches the head, the watch ends with 9. Removing the approval is also a change that leaves no match, but the Requirements say that a missing approval still ends with 8.

  **Impact**: A reader could expect either 8 or 9 when `approved` is unset during a watch, and the coordinator handles the two statuses differently.

  **Suggestion**: Say that this criterion concerns a change to a different approved commit, and that an approval that is unset, or replaced by a value that is no approval, gives 8.

- 🔵 **'An approval is due' has an unclear referent** (suggestion, confidence medium)
  **Location**: Context

  The Context says that at some levels the user approves each pull request, then "This item calls that 'an approval is due'". "That" could mean the condition that the item needs an approval, or the moment when one is outstanding. The criteria use the phrase for items whose commit is already approved, which fits only the first reading.

  **Impact**: The phrase decides when the new check applies, so the everyday sense of 'due' (not yet given) could mislead a reader about its scope.

  **Suggestion**: State that the phrase means the item's level or the pull-request review setting requires an approval, whether or not it has been given.

- 🔵 **'Its value' does not resolve to one subject** (suggestion, confidence medium)
  **Location**: Requirements: One definition

  After "`item_status.py` says what counts as an approval, for the tick and the watch alike", the next sentence says "Its value is added to `test_record_invariants.py` before any other change". Grammatically "Its" points to the script, but the intended subject seems to be the approval, and "value" could mean the new commit form alone or all the forms in the criterion (none, `true`, a commit).

  **Impact**: The sentence sets the first step of the work, so a reader has to infer from a later criterion what that step contains.

  **Suggestion**: Name the subject, and say which forms of the `approved` attribute the test must cover.


### Completeness

**Summary**: The work item is structurally complete for a story. Every expected section is present and substantive, the user and the motivation are stated, and the frontmatter is valid. One informational gap could stop an implementer: the new approval question must report facts about the lapsed approval, but the item does not say where those facts are kept once the approval is unset. The other finding is a small traceability suggestion.

**Strengths**:

- The Summary names the user, the need and the benefit, then states the rule in three plain sentences.
- The Context explains the present behaviour, why it leaves a gap, why the existing `--match-head-commit` option does not close it, and which alternatives the user rejected.
- The Requirements are grouped by named behaviour and are concrete about recorded values, exit statuses, order of steps and interruptions.
- The Acceptance Criteria are numerous and specific, and an introduction says how scripts, documents and live behaviour are each checked.
- The Open Questions are marked as non-blocking, and each has options, trade-offs and a recommendation that the Requirements already follow.
- Out of scope, Dependencies, Assumptions, Technical Notes and Drafting Notes all hold real content, including the reason that no parent is set.
- The frontmatter is complete: `kind`, `status` and `priority` hold recognised values that agree with the body, and the dependency links match the Dependencies section.

**Findings**:

- 🟡 **The source of the lapsed approval's facts is not stated** (major, confidence medium)
  **Location**: Requirements: "A lapsed approval is asked for again" and "What the user is told"

  After a lapse, the new question must give the commit that the user approved and when, the files whose diff differs, and why the approval lapsed. The record holds only a commit ID and a fingerprint, with no time, and the coordinator (or the carry-over command) unsets `approved` before the question is asked. The item does not say where these facts are kept, or whether the fingerprint is held per file so that the differing files can be named. The Technical Notes add that the old commit may no longer be available to compare.

  **Impact**: An implementer must ask the author, or invent a place for this data. After an interruption between the unset and the question, the coordinator may be unable to give the required points.

  **Suggestion**: State where the approved commit, its time, the differing files and the reason survive the unset, for example an events-log line or a separate field in the item's record. Also say whether the fingerprint is kept per file, and what the question says when the old commit cannot be read.

- 🔵 **The user's decision D38 has no location** (suggestion, confidence medium)
  **Location**: Drafting Notes / References

  The Drafting Notes say that the user's decision behind this item is D38 in the coordinator's list of decisions, and that it is not D38 in PP-1109's plan. Neither that section nor the References says where the coordinator's list is.

  **Impact**: A later reader cannot trace the decision that authorises the item, and could open the wrong D38.

  **Suggestion**: Add the path of the coordinator's list to the References. If the list is not kept in the repository, say so and drop the number, because the Context already records the decision and its date.


### Dependency

**Summary**: The main couplings are captured: the blocker PP-1109, with the parts it supplies, the downstream trial PP-1103, and the `gh` tool. No hidden blocker would stop the work from starting. The gaps are at the edges: PP-1103 does not record the block in return, the new reliance on the host's compare endpoint and on its keeping of replaced commits is absent from Dependencies, and PP-1093, which will replace a script this item names, is not mentioned.

**Strengths**:

- The blocker PP-1109 is named in both the frontmatter and Dependencies, with its pull request and the specific parts this item builds on (`--run`, status 8, `item_status.py`, `recovery.py`).
- The downstream consumer PP-1103 is named in both places, and Dependencies says that the trial must wait for this item.
- Technical Notes trace the item to the individual decisions in PP-1109's plan (D48, D49, D59, D61, D68), so a change to one of them can be followed to this item.
- The internal order is explicit where it matters: the invariant test's new value comes before any other change, and the carry-over command runs after the push.
- The Open Questions state that neither question blocks the work, so no decision is a hidden gate.

**Findings**:

- 🔵 **PP-1103 does not record that it waits for this item** (minor, confidence high)
  **Location**: Dependencies

  This item says that it blocks PP-1103 (the end-to-end trial) and that PP-1103 checks its behaviour in a live run. PP-1103's own `blocked_by`, Dependencies and preconditions name only PP-1098, PP-1102 and PP-1109, and its plan is to be written once PP-1098 and PP-1109 have merged.

  **Impact**: Someone who schedules from PP-1103 would start its plan, or the trial itself, as soon as PP-1109 merges, so the trial would run without the commit-bound approval and could not check it.

  **Suggestion**: When this item gets its tracker key, add it to PP-1103's `blocked_by`, Dependencies, "Plan first" condition and merged-items precondition. Note that follow-up in this item's Dependencies until it is done.

- 🔵 **The new reliance on the host's compare endpoint is not in Dependencies** (minor, confidence high)
  **Location**: Dependencies

  Dependencies lists only `gh`, "which the watch uses already". The Technical Notes, however, name GitHub's compare endpoint in the diff media type as the source of the fingerprint, which both the recording of an approval and the carry-over command need. Its size limits and its availability are not listed as an external coupling.

  **Impact**: The entry reads as if there were no new external dependency. Yet under the Requirements a diff that cannot be read counts as different, so a short outage of the host during a carry-over would end a valid approval and cost the user another question.

  **Suggestion**: Extend the External entry to name GitHub's compare endpoint and its diff size limits. State the effect of an outage: an approval recorded without a fingerprint never carries over, and a failed read during a carry-over ends the approval (or is retried first, if that is intended).

- 🔵 **The question after a lapse relies on the host keeping replaced commits** (minor, confidence medium)
  **Location**: Requirements: What the user is told

  After a lapse, the new approval question must list the commits that are new, the files whose diff differs, and a link that compares the approved commit with the present head. After a forced push, the link and probably the lists need the host to still serve the approved commit. The Technical Notes say that the host does not promise to keep a commit that no branch holds, and give this as the reason to store a fingerprint, but they do not connect it to this question.

  **Impact**: If the host no longer serves the old commit, the coordinator cannot give every required point, and the item does not say what to give instead.

  **Suggestion**: Name the retention of replaced commits as an external dependency of this question, and state the fallback when the commit is gone. For example, say that the comparison is unavailable, or store the fingerprint per file so that the differing files can still be named.

- 🔵 **PP-1093 will replace a script this item names, but is not mentioned** (minor, confidence medium)
  **Location**: Requirements: Conflicts during a rebase

  The conflict rule depends on `merge_state_file.py`: a conflict in a state file that this script merges does not unset the approval. PP-1109 records that this script is the mitigation only until PP-1093's merge helper for sync-state files lands. PP-1103 also lists PP-1086 to PP-1094 as planned changes to the same skills. This item has no coordination entry for any of them.

  **Impact**: If PP-1093 lands first or in parallel, the rule would name a replaced script, and whoever makes that change would not know that an approval rule depends on it.

  **Suggestion**: Add a "Coordinates with" entry for PP-1093, saying that its helper takes over the role of `merge_state_file.py` in the approval rule, and add PP-1093 to `relates_to`.

- 🔵 **The point at which PP-1109 stops blocking is not stated** (suggestion, confidence medium)
  **Location**: Dependencies

  The item is blocked by PP-1109, but does not say whether work may start on top of pull request #380 or must wait until it merges. PP-1109's own Dependencies say that its last phase waits for PP-1115, so a wait for the merge also inherits that blocker. The entry also omits `test_record_invariants.py`, which PP-1109's plan pins its rules to and which this item must extend before any other change.

  **Impact**: A planner cannot tell from this item when it can start, or that PP-1115 may delay it indirectly.

  **Suggestion**: Say whether the item may be stacked on #380 or needs it merged, mention PP-1115 as an indirect blocker if it is still open, and add `test_record_invariants.py` to the list of what PP-1109 brings.


### Scope

**Summary**: The item describes one coherent unit of work: binding a merge approval to the commit the user approved, with the recording, refusal, re-asking and carry-over behaviour that follows from it. Story is a fitting kind, the boundaries are explicit, and no split is required. The main scope pressure comes from the carry-over comparison, which is the larger and more intricate part and could be delivered after the safety guard, and from support for a sync commit that no skill makes yet.

**Strengths**:

- Every requirement traces back to a single purpose stated in the Summary: an approval covers only the commit the user saw.
- The Out of scope section draws firm boundaries: items with no approval due, journal and deferred-item pull requests, a pipeline step for the sync commit, base-branch changes and merge queues.
- The item is separated from PP-1109, on which it builds, and from PP-1103, which trials the result live. Context records that the user chose a separate item over folding the work into PP-1109's pull request.
- Both Open Questions carry a recommendation that the Requirements already follow, so neither leaves the size of the work undecided.
- The document updates under 'One definition' belong with the script changes, because shipping either alone would leave the skills' instructions and behaviour in conflict.

**Findings**:

- 🔵 **The safety guard and the carry-over are separable increments** (minor, confidence medium)
  **Location**: Requirements

  The story holds two parts of different size and risk. The first records the approved commit, refuses any other and asks again, which by itself stops an outside push from merging. The second carries an approval across the run's own rebases, and brings the diff fingerprint, its exclusions and many edge cases; without it, the user is only asked more often.

  **Impact**: This item blocks the PP-1103 trial, so difficulty in the comparison rules could delay both the safety fix and the trial, although the fix does not depend on them.

  **Suggestion**: Keep one story, since the user's rule covers both parts, but state that the guard is built first and is complete on its own. Name the carry-over as the part to move to a follow-up item if it proves larger than expected.

- 🔵 **Sync-commit support serves a step that no skill has** (minor, confidence medium)
  **Location**: Requirements: The sync commit

  The item adds a special exclusion for the active tracker's `last-sync.json`, with separate rules for its deletion, rename and mode change and for other trackers' records. It also says that the skills have no step for the sync commit, and puts adding one out of scope. The Drafting Notes attribute the rule to the coordinator's direction, not the user's own words.

  **Impact**: The exclusion adds rules, tests and documentation to an already detailed comparison, and is the only case where changed file content keeps an approval, so it widens the story beyond closing the outside-push gap.

  **Suggestion**: Say in Context which runs make this commit today and why the exclusion is needed before the PP-1103 trial. If none do, move it to the item that adds the sync step; until then such a commit would simply lead to a new approval question.

- 🔵 **Summary promises more pull requests than the item covers** (suggestion, confidence medium)
  **Location**: Summary

  The Summary says without qualification that the user's approval of a pull request covers only the commit they saw, and that the watch refuses any other. Out of scope excludes the pull requests of the journal and of a deferred item's file, although the Open Questions say that these have approvals too.

  **Impact**: A reader of the Summary alone could believe that the gap is closed for every approved pull request in a run.

  **Suggestion**: Limit the Summary to the pull request of a work item in the run, for example 'my approval of an item's pull request', so that it matches the Requirements and Out of scope.


### Testability

**Summary**: Most criteria are concrete Given/When/Then behaviours with observable outcomes (exit status 9, one printed line, the recorded value, the tick's output), and the item says which are checked by script tests, by reading, or in the PP-1103 live run. One criterion appears to demand a result that the item's own Technical Notes say the tick cannot produce. Two required behaviours, an approval recorded without a fingerprint and a merge refused by the host after a last-moment push, have no criterion that states their outcome.

**Strengths**:

- The carry-over comparison is specified by two complementary lists, differences that keep the approval and differences that end it, which convert directly into parameterised tests.
- The central guarantee is stated as observable outcomes: the merge is not called, one line names both commits, the exit status is 9, and the result is the same with and without `--merge`.
- Race and interruption cases are explicit scenarios: a change between polls, a change between the poll and the merge, and an interruption between the push and the carry-over command.
- The verification method is stated up front: script tests with a stand-in host, reading or a document test for the documents, and PP-1103 for live behaviour.

**Findings**:

- 🟡 **The interruption case after status 9 may be impossible to pass as written** (major, confidence medium)
  **Location**: Acceptance Criteria (fourth criterion: a watch that ended with 9)

  The fourth criterion says that after a watch ends with 9, the next tick prints `approval <key>` and not `watch <key>`, even if the run is interrupted "at any point between the two" and `recover` runs first. If the interruption comes before `approved` is unset, the old approval is still in the record, and the Technical Notes say the tick cannot see the head and would start the same watch again. The Requirements ask only that an interruption "leads to the same question", which is a weaker outcome.

  **Impact**: A test that interrupts before the unset would fail an implementation that meets the Requirements, or the tester would quietly leave that point out.

  **Suggestion**: Choose one outcome and state it for each interruption point. Either say that `recover` withdraws the approval in this state, or say: "if interrupted before `approved` is unset, the next tick may print `watch <key>`; that watch ends with 9 without a merge, and the tick after the instructions are followed prints `approval <key>`".

- 🟡 **No criterion covers an approval recorded without a fingerprint** (major, confidence high)
  **Location**: Acceptance Criteria / Requirements (The record names the commit)

  The Requirements say that if the diff cannot be read when the approval is recorded, the commit is recorded alone, the approval holds for that commit, and it never carries over. No Acceptance Criterion checks this. The first criterion always expects a fingerprint, and the carry-over criteria do not include an approval that lacks one.

  **Impact**: This failure path could wrongly reject a valid approval, or carry it over with nothing to compare, while every criterion passes.

  **Suggestion**: Add: "Given that the host cannot give A's diff when the approval is recorded, then the record holds A with no fingerprint; the watch merges A; and the carry-over command for any later commit B unsets `approved` and names the missing fingerprint as the reason."

- 🟡 **The outcome of a push after the final check is not specified** (major, confidence medium)
  **Location**: Acceptance Criteria / Requirements (The watch merges no other commit)

  The Requirements say the watch gives the host the approved commit to match, so that a push in the last moment is refused. The criteria check that A is passed as the commit to match, but not what the watch does when the host refuses because the head has moved: neither the exit status nor the printed line is given.

  **Impact**: Ending with 9 or ending as an ordinary refused merge could both be claimed as correct, yet they lead the coordinator to different next steps, and only one asks the user again.

  **Suggestion**: Add: "Given that the head moves from A to B after the last check and before the host merges, when the host refuses the merge, then nothing is merged and the watch exits with <status>, naming both commits." State whether the status is 9 or the existing one for a refused merge.

- 🔵 **The boundary between exit status 8 and 9 is not pinned by a criterion** (minor, confidence high)
  **Location**: Acceptance Criteria (third and tenth criteria)

  The Requirements say that a missing approval still ends with 8 and that `true` counts as no approval, but no criterion asserts status 8. The criterion on `approved: true` says only that the watch "does not merge". The criterion on a changed record says 9 when the approval no longer matches, without saying whether removing the approval counts as such a change.

  **Impact**: A test for a removed or `true` approval could expect either status, although the coordinator acts differently on each.

  **Suggestion**: State that the watch exits with 8 when the approval is absent, removed during the watch, or `true`, and with 9 only when a valid approved commit differs from the head.

- 🔵 **"Acts as it does today" gives no expected result** (minor, confidence medium)
  **Location**: Acceptance Criteria (twelfth criterion: no approval is due)

  For an item with no approval due whose head changes during the watch, the criterion says only that the watch "acts as it does today". It does not state the behaviour to observe.

  **Impact**: A verifier must work out the baseline from the old version, and a regression could be argued to be existing behaviour.

  **Suggestion**: State the result, for example: "the watch goes on with the new head, merges it when its checks pass, passes that head as the commit to match, and never exits with 9".

- 🔵 **"All its rules hold" does not say which rules must hold** (minor, confidence medium)
  **Location**: Acceptance Criteria (thirteenth criterion: `test_record_invariants.py`)

  The criterion requires that `test_record_invariants.py` covers three approval values "and all its rules hold". The rules are whatever the test file contains, so the criterion passes whenever the file passes, even if no rule concerns the new approval value.

  **Impact**: The criterion can be met without showing that the approval behaves correctly across record states.

  **Suggestion**: Name at least one rule to be checked over every record, for example: "when an approval is due, the tick never prints `watch <key>` for a record whose `approved` is absent or `true`".

- 🔵 **Some stated comparison and conflict rules have no matching check** (minor, confidence medium)
  **Location**: Acceptance Criteria (sixth and ninth criteria)

  The Requirements say that a rename or mode change of the active tracker's sync record counts as a difference, and that a conflict merged by `merge_state_file.py` does not itself unset the approval. The criteria name only a deleted sync record, and only conflicts in the item's own code or documents.

  **Impact**: These exceptions to the general rules are easy to get wrong, and a fault in them would not fail any explicit criterion.

  **Suggestion**: Add "a renamed sync record or one whose mode changed" to the list of differences that end the approval, and add to the `/land-pr` criterion that a conflict merged by `merge_state_file.py` leaves the approval for the carry-over command to decide.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-30T10:30:21+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Clarity**: The interruption criterion conflicts with what the tick can know — Resolved
- 🟡 **Clarity**: The question needs approval details that are unset before it is asked — Resolved
- 🟡 **Completeness**: The source of the lapsed approval's facts is not stated — Resolved
- 🟡 **Testability**: The interruption case after status 9 may be impossible to pass as written — Resolved
- 🟡 **Testability**: No criterion covers an approval recorded without a fingerprint — Resolved
- 🟡 **Testability**: The outcome of a push after the final check is not specified — Resolved
- 🔵 **Scope**: The safety guard and the carry-over are separable increments — Partially resolved
- 🔵 **Dependency**: PP-1103 does not record that it waits for this item — Partially resolved
- 🔵 The other minor findings and suggestions of pass 1 — Resolved

### New Issues Introduced

- 🟡 **Clarity** (major): Outcome of the carry-over command is contradictory when there is no approval — The carry-over command moves the approval when the item has one, the commit is the head and the diff is the same; 'Otherwise it records the lapse'. Read literally, an item with no approval also gets a lapse, yet 'What the user is told' says that no approval has lapsed when the run withdrew it, and the matching criterion says only that 'no approval stands afterwards'.
- 🟡 **Testability** (major): Expected result for an unchanged binary file is undecided — The criterion for a refused carry-over applies when the diffs 'differ in' a binary file, or in a diff that the host does not give in full. The requirement 'What "the same diff" means' says that such a diff always counts as different.
- 🟡 **Testability** (major): 'No approval stands afterwards' does not check the recorded lapse — The criterion for an item with no approval, or a named commit that is not the head, requires only that 'no approval stands afterwards'. The requirement says that the command otherwise 'records the lapse', but it does not say what is recorded when there was no approval to lapse, or when a `lapsed_approval` is already there.
- 🔵 **Clarity** (minor): Unclear what is recorded when the approved diff is readable but incomplete — The approval is recorded without a fingerprint 'if the diff cannot be read'. The section on 'the same diff' describes a different case, a diff that the host answers with 'but not in full' (a binary file, or a diff above the size limit), and says only that it counts as different.
- 🔵 **Clarity** (minor): 'The present head' can mean two different commits — `lapsed_approval` stores 'the present head' at the time of the lapse, and the approval question later gives 'the present head' too. The list of what the question takes from `lapsed_approval` omits the head, but the item never says that the head is read again, or what applies if it has moved since.
- 🔵 **Clarity** (minor): The guard's build order and completeness conflict with later requirements — The first three requirements 'are built first, and are complete without the rest'. However, 'One definition' says that its test forms are added 'before any other change', and the third requirement includes a lapse case that exists only with the carry-over command, which is part of 'the rest'.
- 🔵 **Clarity** (minor): Who makes the sync commit is not clear — Context says that 'a project with a tracker may add' the sync commit and that every pull request in this repository gets one. The requirement covers the case when 'the run makes' it, but adds that the skills have no step for it, so no actor or trigger is named.
- 🔵 **Clarity** (minor): No actor is named for recording the lapse after status 9 — After the watch ends with 9, 'a script records the lapse', but the item does not say who runs that script. The watch, the coordinator and the tick are all possible; only a Technical Note hints at the coordinator, by describing what it does on status 8.
- 🔵 **Completeness** (minor): Criteria do not show which ones define the guard on its own — The Requirements say that the first three requirements (the guard) are built first, are complete without the rest, and that the carry-over is the part to split off if it proves too large. The Acceptance Criteria are one flat list, and some mix the two parts: the criterion for a host that cannot give A's diff covers both the watch merging A and the later carry-over command.
- 🔵 **Completeness** (minor): The question for older runs' records has no criterion — The requirement 'Records of older runs' says that the question for a record with `approved: true` must state that the earlier approval named no commit. The criterion for `approved: true` covers only the tick, `recover` and the watch, and the criterion for the approval question covers only the first question and the points under 'What the user is told'.
- 🔵 **Completeness** (minor): No source is given for whether the run has reviewed the new commits — The question after a lapse must say 'whether the run has reviewed the new commits'. The section gives a source for the approved commit, its time and the reason (`lapsed_approval`) and for the differing files (the fingerprints), but none for this point, and no listed record field holds which commit the run last reviewed.
- 🔵 **Dependency** (minor): The recorded blocker is wider than the real gate — The frontmatter says `blocked_by: PP-1109`, but the Dependencies section says that work starts once pull request #380 has merged, and that a later part of PP-1109, waiting for PP-1115, does not hold this item up. Only the prose carries that distinction.
- 🔵 **Dependency** (minor): The missing reverse link on PP-1103 has no owner or time — The item says that PP-1103 (the end-to-end trial) must wait for it, and also that PP-1103 does not name this item yet and 'still needs it' in its dependencies and preconditions. It does not say who makes that change, or when.
- 🔵 **Dependency** (minor): Splitting off the carry-over leaves its link to PP-1103 undecided — The Requirements name the carry-over as the part to split off if the comparison of diffs proves larger than expected. Dependencies does not say whether the split-off item would also block PP-1103.
- 🔵 **Dependency** (minor): The order relative to PP-1093 is left open — PP-1093 is to replace `merge_state_file.py`, and Dependencies says that the conflict rule 'then applies to its helper'. It does not say whether either order is acceptable, or which item updates the rule.
- 🔵 **Scope** (minor): The stated split line does not match what the guard contains — The Requirements say the first three requirements are the guard and are "complete without the rest". Yet the first includes the diff fingerprint, which mainly serves the carry-over, and the third defines a lapse partly through the carry-over command.
- 🔵 **Scope** (minor): The cost of shipping the guard alone is not stated with the split — The Requirements offer the carry-over as the part to split off if the comparison "proves larger than expected". The Context says that every pull request in this repository gets a sync commit after approval, so without a rule for it the user would be asked twice for every pull request, also in the trial.
- 🔵 **Testability** (minor): The first sync commit on a pull request is not an explicit case — The carry-over criterion allows a difference in 'the content of the active tracker's sync record'. The requirement also covers a pull request that did not touch that file at the approved commit and gains it in the sync commit, which is likely to be the usual case because the sync commit comes after the approval.
- 🔵 **Testability** (minor): No rule separates an unreachable host from an incomplete diff — The carry-over command must change nothing when the host 'cannot be reached', but must record a lapse when the host does not give the diff in full or the diff is above its size limit. The item does not say which side an error answer falls on, such as a rate limit, a server error, a missing commit or a refusal because of size.
- 🔵 **Testability** (minor): The end of a `lapsed_approval` has no criterion — The requirement 'A lapsed approval is asked for again' says that `lapsed_approval` stays until a new approval is recorded. The criteria check that it is written and survives `recover`, but none checks that a new approval removes it.
- 🔵 **Testability** (minor): Only `true` is tested as an invalid approval, and the time is not checked — The requirement says that `approved` holds the full commit ID, the time and the fingerprint, and that any other value is no approval. The criteria test only `true` as an invalid value, and the criterion for recording an approval does not mention the time.
- 🔵 **Testability** (minor): Lapse reasons are required but not defined — The criteria require that a lapse 'names the reason', and the approval question repeats that reason to the user. Apart from the missing fingerprint, the item does not say what the reasons are or how exact they must be.
- 🔵 **Testability** (minor): Some document requirements have no matching check — The requirements say that the question for an older `approved: true` record states that the earlier approval named no commit, and that a withdrawal by the run itself leads to the question asked today. No criterion checks either.
- 🔵 **Clarity** (suggestion): A few terms are used before, or without, an explanation — 'The trial' appears in Context but is identified as PP-1103 only much later. 'The host' is identified as GitHub only indirectly, under Dependencies, while the glossary says 'forge'.
- 🔵 **Completeness** (suggestion): Open questions do not say who settles them or by when — Both open questions have options and a recommendation that the Requirements already follow, but neither says who confirms the choice or when. The first (whether a description-only commit keeps the approval) also appears as a firm requirement and in an acceptance criterion.
- 🔵 **Dependency** (suggestion): PP-1102 is linked but its relationship is never explained — PP-1102 appears in `relates_to` and in References, but neither Dependencies nor any other section says what it is or how this item relates to it. The other three linked items each get an explanation.
- 🔵 **Scope** (suggestion): The story is at the upper end of a single increment — This one story covers a new record format, a new watch exit status, a lapse record, a carry-over command with its own diff-equality rules, a richer approval question and updates to six named documents, checked by 19 acceptance criteria. The parts are coherent, so this is a sizing observation and not a sign of unrelated work.
- 🔵 **Testability** (suggestion): Name the outside rebase with an identical diff as a watch test case — The requirement says that the watch never carries an approval over, even when a rebase from outside the run has the same diff. The watch criterion covers this only through the phrase 'any other commit'.

### Assessment

The faults of pass 1 are gone, but the new text left three gaps: what the
carry-over command does without an approval (flagged by clarity and
testability), and what happens to an unchanged binary file. The Requirements and
the criteria were then rewritten in three groups: the guard, the carry-over and
the texts. The rewrite also covers the minor findings above.

## Re-Review (Pass 3) — 2026-12-30T10:32:19+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Clarity**: Outcome of the carry-over command is contradictory when there is no approval — Resolved
- 🟡 **Testability**: Expected result for an unchanged binary file is undecided — Resolved
- 🟡 **Testability**: 'No approval stands afterwards' does not check the recorded lapse — Resolved
- 🔵 **Scope**: The stated split line does not match what the guard contains — Partially resolved
- 🔵 The other minor findings and suggestions of pass 2 — Resolved

### New Issues Introduced

- 🟡 **Clarity** (major): Unclear whether the run's own description commit withdraws or lapses the approval — 'Descriptions' says that a commit changing the description file 'ends the approval', but not by which of the two defined routes. When the run itself makes that commit, it could be a withdrawal (the run unsets `approved` first, and the user gets 'the question asked today') or a lapse (the watch ends with 9, `lapsed_approval` is written, and the user gets the longer question).
- 🟡 **Testability** (major): The record after a carry-over is only partly specified — The first carry-over criterion says only that `approved` holds B. It does not say whether the time is the user's original approval or the carry-over, or whether A, the commit the user saw, is kept.
- 🔵 **Clarity** (minor): Two readings when the record names another approved commit during a watch — The third guard criterion says that the next poll ends with 9 when 'the head moves, or the record names another approved commit'. The requirement says that the watch compares the present head with the approved commit at each poll, and that 9 means they differ.
- 🔵 **Clarity** (minor): What follows a lapse recorded by the carry-over command is only partly stated — For status 9, the item says that the script moves the approval, adds the head and the reason, and sets the item `ready`. For the carry-over command it says only that it 'records a lapse' and that a landing stage then ends with the approval question.
- 🔵 **Clarity** (minor): 'The writer' and the actor who records an approval are not named — 'The writer reads the head again' introduces an actor that neither the item nor the glossary defines. It could be the coordinator, the landing-stage subagent that ends with the question, or a script.
- 🔵 **Clarity** (minor): 'The question asked today' conflicts with the rule that every question names its commit — After a withdrawal by the run, the question is 'the one asked today', and a criterion under 'The texts' repeats this. The same criterion says that every approval question names its commit, which is a new demand of this item.
- 🔵 **Completeness** (minor): The texts requirement does not say what changes in each document — The requirement "The texts" is one sentence: six named documents "say the same as the scripts". What must change is only partly recoverable from the Acceptance Criteria, which detail `/land-pr` and the approval question but give `involvement-levels.md`, `briefs.md`, `recovery-and-hand-over.md` and the landing table only a general check.
- 🔵 **Dependency** (minor): The possible carry-over item is missing from Dependencies — Requirements says that the carry-over may become an item of its own, which would also block PP-1103. Dependencies does not mention this, and nowhere does the item say that the new item would be blocked by this one, although the carry-over moves the approval record that the guard introduces.
- 🔵 **Dependency** (minor): Reliance on the tracker sync's file and configuration command is not listed — The carry-over leaves out exactly one file, `.accelerator/state/integrations/<tracker>/last-sync.json`, and finds the tracker through `accelerator config work integration`. Both belong to the accelerator's tracker integration, not to these skills, but they appear only in Requirements and Technical Notes, not in Dependencies.
- 🔵 **Scope** (minor): The split between guard and carry-over has no trigger and no clean dividing line — The Requirements say that the guard is safe without the carry-over, and that the carry-over becomes an item of its own "if the plan shows" that it needs its own pull request, but they give no test for that. The parts are also interleaved: the guard's record format and its `test_record_invariants.py` criterion include the fingerprint, its definition of a lapse includes a refusal by the carry-over command, and the `/land-pr` criterion under "The texts" is almost wholly about the carry-over.
- 🔵 **Testability** (minor): No outcome for a forge outage when an approval or a lapse is recorded — The item defines what the carry-over command does when the forge gives no answer, but not what two other scripts do. The script that records an approval needs the diff for its fingerprint, and the one that records a lapse after status 9 needs the present head.
- 🔵 **Testability** (minor): What follows a refused carry-over has no criterion — The Requirements say that a landing stage ends with the approval question when the command records a lapse. No criterion checks this.
- 🔵 **Testability** (minor): Sync record cases are missing from the comparison criteria — The criterion covers the sync record in both diffs and in B's diff only. It leaves out the case where only A's diff holds it, for example when the base has since gained the same content.
- 🔵 **Testability** (minor): The forge answers that separate a lapse from a retry are not named — A diff above the size limit or an unknown commit must end the approval, while a server error or rate limit must leave the record unchanged. The item names these conditions but not the answers of GitHub's compare endpoint that identify them, and the tests use a stand-in for the forge.
- 🔵 **Testability** (minor): The rule for facts the forge can no longer give is outside the criterion — The criterion checks 'each point listed under "What the user is told"'. The rule that missing facts are left out, and that the question says so, stands in the paragraph after that list.
- 🔵 **Testability** (minor): The lapse reason after status 9 has no expected value — The criterion says that `lapsed_approval` holds 'the reason' after a watch ended with 9. The Requirements list reasons only for the carry-over command, so no value is given for this path.
- 🔵 **Clarity** (suggestion): 'Has something that moves it' is not explained — The criterion for `test_record_invariants.py` says that every record with a `lapsed_approval` 'still has something that moves it'. This appears to refer to the glossary's 'stuck' (an item that no step, wait, question or hold can move), but it does not use that term.
- 🔵 **Completeness** (suggestion): The size limit is relied on but never stated — The Requirements, an acceptance criterion and the Dependencies all refer to "the size limit" above which a diff has no fingerprint, but no section gives its value, its source, or how the forge signals that it was exceeded.
- 🔵 **Completeness** (suggestion): References omit most of the files that the item changes or relies on — The References list three scripts. They leave out other files that the body names as changed or relied on: `test_record_invariants.py`, `run_state.py`, `merge_state_file.py`, `/land-pr`'s skill file, `involvement-levels.md`, `briefs.md` and `recovery-and-hand-over.md`.
- 🔵 **Scope** (suggestion): The Summary states a narrower exception than the Requirements — The Summary says that the approval carries over only when the run moves the pull request to a commit "whose diff is the same", and that every other new commit needs a new approval. Under "What 'the same diff' means", the Requirements also keep the approval when the content of the active tracker's sync record differs, and the Context says that every pull request in this repository gets such a commit.
- 🔵 **Testability** (suggestion): 'None describes the approval as `true`' conflicts with the older-records rule — The criterion says that no listed document describes the approval as `true`. Another criterion requires the question instructions to cover records with `approved: true`, so a listed document may have to mention that value.

### Assessment

Close to ready. Two majors remain, each in one place: which route a description
commit takes, and which commit and time the record holds after a carry-over.
Both were then settled in the item, with the minor findings. The answers of
GitHub's compare endpoint were checked and recorded in the Technical Notes.

## Re-Review (Pass 4) — 2026-12-30T10:33:48+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Clarity**: Unclear whether the run's own description commit withdraws or lapses the approval — Resolved
- 🟡 **Testability**: The record after a carry-over is only partly specified — Resolved
- 🔵 **Scope**: The split between guard and carry-over has no trigger and no clean dividing line — Partially resolved
- 🔵 The other minor findings and suggestions of pass 3 — Resolved
- Completeness and dependency had only minor findings in pass 3, so they did not run again.

### New Issues Introduced

- 🔵 **Clarity** (minor): After a carry-over, 'the two commits' and 'since then' have two readings — The question after a lapse must give 'each commit that is new since then', 'the files whose diff differs' and 'a link that compares the two commits'. When an approval was carried over from A to B and an outside push then brings C, three commits are in play, and the text does not say whether the comparison starts at A (the commit the user saw) or at B (the commit the approval was moved to).
- 🔵 **Clarity** (minor): The content of a lapse recorded by the carry-over command is not fully stated — For a lapse after exit status 9, the item says exactly what `lapsed_approval` holds: the approval, the head from the watch's last line, and the reason. For a lapse recorded by the carry-over command, it gives only the reasons.
- 🔵 **Clarity** (minor): The guard's own text requires the fingerprint that a split would move out — The Requirements say that if the carry-over becomes an item of its own, the fingerprint goes with it. Yet the guard's requirements and its criterion for `test_record_invariants.py` name a commit 'with and without a fingerprint' as forms that must be covered, and the 'first change of all' adds both forms.
- 🔵 **Scope** (minor): The condition for splitting off the carry-over does not settle the unit of delivery — The story holds two separable parts: the guard, which is safe alone, and the carry-over, with its own command, diff fingerprint and 8 of the 21 acceptance criteria. It splits them only "if the guard is ready to merge before the carry-over is", but the guard is built first, so read literally that condition is met in almost any normal sequence.
- 🔵 **Scope** (minor): The guard still contains carry-over content after a split — If the carry-over is split off, the item says that the fingerprint, the lapse the command records, and its texts go with it. Several parts that would stay still depend on it: the guard's first change and its last criterion test `approved` with a fingerprint, the question after a lapse must name the files whose diff differs or say the diff is the same, and one `/land-pr` criterion consists mostly of carry-over rules.
- 🔵 **Testability** (minor): No expected result for the carry-over of an approval that has no fingerprint — The Requirements allow an approval to be recorded without a fingerprint when the forge does not give the diff, for example during an outage. The criterion for diffs that cannot be compared covers only a binary, refused, cut-short or unknown-commit diff.
- 🔵 **Testability** (minor): A diff that is "refused or cut short" has no concrete test input — One criterion requires a lapse when the forge refuses a diff or cuts it short. The Technical Notes give the observed answer for a binary file and an unknown commit, but say that no refusal for size was seen.
- 🔵 **Testability** (minor): The lapse criterion does not check the data that the question needs — After a lapse, the question must name the files whose diff differs, or say that the diff is the same, even if the forge has dropped the approved commit. The criterion for the lapse after status 9 lists only A, its time, B and the reason in `lapsed_approval`.
- 🔵 **Testability** (minor): The coordinator's path after a refused carry-over has no criterion — The Requirements say that when the coordinator runs the carry-over command and it records a lapse, the coordinator sets the item `ready` so that the tick asks. The criterion for differing diffs names only the landing stage, and it puts that agent behaviour in the same sentence as script results.
- 🔵 **Testability** (minor): No exit status when the head cannot be read after a refused merge — When the forge refuses the merge, the watch reads the head again and ends with 9 if it moved or 2 if it did not. Neither the Requirements nor the criterion says what happens when that second read itself fails, for example on a lost connection.
- 🔵 **Clarity** (suggestion): Who makes the sync commit is left vague — The Context says that 'a project with a tracker may add' the sync commit, and the Requirements say that the skills have no step for it but that 'a run that makes one' then runs the command. Neither names the agent that makes the commit or what prompts it.
- 🔵 **Testability** (suggestion): Guard and text criteria include cases that belong to the carry-over — The carry-over may be split into an item of its own, taking the fingerprint, the lapse recorded by the command and its texts with it. Yet the guard's `test_record_invariants.py` criterion requires a commit with a fingerprint, and the `/land-pr` text criterion consists mostly of carry-over rules.

### Assessment

The item is ready. No critical or major finding is left. The minor findings
above were settled in the item after this pass, without another review pass:
the item is no longer to be split during the build, the question after a
carry-over says which commit it compares from, and each open case has its
expected result.
