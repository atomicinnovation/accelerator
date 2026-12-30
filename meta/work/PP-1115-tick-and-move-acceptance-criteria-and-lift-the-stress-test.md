---
type: "work-item"
id: "PP-1115"
external_id: "PP-1115"
aliases: ["draft-0ct2xa"]
title: "Tick and Move Acceptance Criteria, and Lift the Stress-Test Edit Limits"
date: "2026-12-30T06:29:35+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "story"
priority: "high"
blocks: ["work-item:PP-1109"]
relates_to: ["work-item:PP-1088", "work-item:PP-1092", "work-item:PP-1103"]
tags: ["skills", "work-management"]
last_updated: "2026-12-30T06:29:35+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1115: Tick and Move Acceptance Criteria, and Lift the Stress-Test Edit Limits

**Kind**: Story
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

As a user who changes work items only through the work-item skills, I want
`/update-work-item` to tick, untick and move acceptance criteria, and
`/stress-test-work-item` to change any part of the item it has examined, so
that ticking or moving a criterion, and applying what a stress test agreed, no
longer need a hand edit.

## Context

The orchestration skills are to follow the rule that every change to a work
item goes through a work-item skill, with no exception (PP-1109). Research for
PP-1109 found changes that no skill can make today:

- `/update-work-item` changes frontmatter fields. Its only body edits keep the
  `**Kind**:`, `**Status**:`, `**Priority**:` and `**Author**:` labels and the
  H1 in step with those fields. It cannot tick a criterion that has been met, or
  move one to a follow-up item split off to wait for something external.
- `/stress-test-work-item` applies the changes agreed in its conversation, but
  only to the Acceptance Criteria, Dependencies, Assumptions and Technical Notes
  sections. It is told never to change the Summary, Context, Requirements, Open
  Questions, Drafting Notes or References sections, the title, any frontmatter
  field or the body labels. A stress test that finds the Summary contradicting
  the Requirements can therefore agree the fix with the user and not apply it.

The skills' owner was offered three ways to close the first gap: a new item that
teaches `/update-work-item` to tick and move criteria, ticking through the fix
step of `/review-work-item`, or allowing hand edits for ticks. On 2026-12-30 the
owner chose the first, "but further, allow stress-test-work-item to change any
part of the work item".

## Requirements

In this item a **criterion** is a top-level list item in the `## Acceptance
Criteria` section, with its continuation lines and nested lists. Its **box** is
its leading `[ ]` or `[x]`; a criterion may have none. Its **text** is what
follows the list marker and the box, if any, up to its first nested list or code
block, with every run of spaces and line breaks read as one space. Texts are
matched and compared in that form, with case. Criteria are numbered from 1 in
document order, across any subheadings of the section. Text inside a code fence
is never a heading or a criterion.

"The user" below is whoever runs the skill.

### `/update-work-item`: tick, untick and move

- The skill accepts requests to tick or untick one, several or all criteria, and
  to move one or several criteria to another work item, the **follow-up**.
- A criterion is named by its number or by a part of its text. Numbers refer to
  the item as it stands before the request, so a move does not renumber the
  other operations of the same request. When the text matches more than one
  criterion, the skill lists the matches and asks which is meant. "All" means
  every criterion with a box; the preview names any that have none.
- Criterion operations combine with field operations in one request, such as
  ticking every criterion and setting `status` to `done`: one preview, one
  confirmation.
- The skill reads the item and leaves no-ops out of the preview. When nothing is
  left, it says that no change is needed, and shows no preview and runs no
  command that writes.
- The preview shows each affected criterion's text with its box before and
  after, and for a move names both items. Nothing is written before the user
  confirms.
- `accelerator work` makes the change; the skill does not use the Edit tool on
  criteria. For each operation:
  - a tick or untick changes the box and nothing else in the file;
  - ticking a ticked criterion, or unticking an unticked one, is a no-op. It
    does not stop the other operations of the request, and a command given only
    no-ops succeeds and leaves the file as it was;
  - a move takes the criterion's lines out of the source and puts them,
    unchanged and with their box if they have one, in the follow-up: on the line
    after its last criterion, or, when its section has no criterion, at the end
    of the section with one blank line before them. The blank line before the
    next heading stays. When a criterion removed from the source stood between
    two blank lines, one of them is deleted from the source; no blank line is
    carried to the follow-up. A source left with no criteria keeps the section's
    heading. A follow-up that does not end in a newline gets one before the
    moved lines;
  - several criteria moved in one request arrive in the order they had in the
    source, whatever order the request names them in;
  - `last_updated` and `last_updated_by` do not change, as they do not for the
    field changes of `accelerator work update` today;
  - the operations of one request on one item, field changes included, are
    applied together or not at all, and a move changes both items or neither.
    The exceptions are a process stopped between the two writes of a move, a
    failed write that cannot be undone, and another program that changes the
    follow-up between the two writes. They can leave the criterion in both
    items, and the command never removes it from both. In the last two cases the
    command says so and names the files.
- The skill passes the command the text and box it previewed for each criterion.
  At the write, the criterion with that text is the one changed, whatever its
  number is by then; where several have the text, it is the one still at the
  previewed number. When none qualifies, or its box differs, the criterion has
  changed since the preview. Any other change to the file does not count.
- The command refuses, writes nothing and names the cause when: no criterion has
  the number or the text; the part of a text that names a criterion matches more
  than one; the criterion to tick or untick has no box; the item has no
  Acceptance Criteria section; the criterion has changed since the preview; one
  request both moves a criterion and ticks or unticks it, even when the tick
  would be a no-op; one request both ticks and unticks a criterion; two moved
  criteria have the same text; the criteria would not read back as expected
  after the change; an item is named by a symbolic link to its file, which a
  write would replace, while a link to its directory is followed; the follow-up
  is the source itself, does not exist or has no frontmatter, has no Acceptance
  Criteria section, or already holds a criterion with the same text, whatever
  its box.
- The follow-up must already exist, as a tracker-keyed item or a draft. Creating
  it stays with `/refine-work-item` and `/create-work-item`.

### `/stress-test-work-item`: any part of the item

- After the user approves the findings, the skill may change any part of the
  item that the conversation agreed to change: every body section, including
  adding a template section the item lacks, the title, and the frontmatter
  fields with their body labels.
- Frontmatter fields are changed through `accelerator work update`, under the
  field rules `/update-work-item` has: `id` cannot be changed, `date` is changed
  only after a warning, `parent` is written as `work-item:` followed by the
  canonical ID, and the matching body label and H1 follow. `/update-work-item`
  writes `parent` in that form too, which corrects its rule of today. The
  skill's `allowed-tools` permit the command.
- The limits that name permitted sections and forbidden fields are removed, as
  is the statement that field changes are `/update-work-item`'s concern.
- These safeguards stay: nothing is written without the final confirmation; only
  what the conversation agreed is changed, with everything else left byte for
  byte as it was; an edit whose target text cannot be found is reported and the
  other agreed edits go on; and the frontmatter is validated afterwards.
- The skill still does not redesign the item. It changes the Requirements when
  the user has agreed the change, never to bring in an alternative approach the
  user has not agreed.

### Tests, evals and documentation

- The command's behaviour is covered by Rust tests in the `cli/` workspace.
- Each skill's `evals.json` gains evals for the new behaviour, and the
  stress-test evals that encode the old limits are changed. The affected evals
  are re-run and recorded in `benchmark.json`.
- When a run of an added or changed eval fails, the skill or the eval is
  corrected and the eval is run again. The recorded runs are those of the final
  skill text.
- `stress-test-work-item` joins the skills whose benchmark digest and quoted CLI
  output are guarded by `test_work_skill_benchmarks.py` and
  `test_work_skill_eval_contract.py`; today it is in neither list.
- The descriptions of both skills, the pages of `docs-site/` that say what they
  change, and `CHANGELOG.md` describe the new abilities.

### Out of scope

- Changes to the orchestration skills in `.claude/skills/`, and to PP-1109's
  text: PP-1109 makes them.
- Free edits of other body sections through `/update-work-item`.
- Rewording, adding or deleting a criterion through `/update-work-item`;
  `/stress-test-work-item`, `/refine-work-item` and `/review-work-item` do that.
- `/refine-work-item`, `/review-work-item`, `/stress-test-plan` and every other
  skill.
- Running `/stress-test-work-item` without a user (PP-1088), and a setting for
  which decisions a skill takes itself (PP-1092).
- Checking that a criterion is met, tying `status` to the ticks, or recording a
  link between the items of a move. The existing link operations of
  `/update-work-item` can be part of the same request.
- How sync carries a body to the tracker. A tick or a move is an ordinary local
  body change to `/sync-work-items`.

## Acceptance Criteria

Criteria 1 to 10 are proved by Rust tests of the `accelerator work` command, 11
to 16 by skill evals with recorded passing runs, and 17 to 19 by reading and by
the named tests.

- [x] Given an item with unticked, ticked and multi-line criteria under two
  subheadings, and a fenced block in the section holding a line like `- [ ]
  example`, when a criterion is ticked by number, then its box becomes `[x]`,
  the fenced line is neither counted nor changed, and the file, its frontmatter
  included, differs from the original in that one box only; and unticking it
  restores the original file byte for byte; and the read-only listing gives each
  criterion's number, text and box as JSON, and changes no file.
- [x] Given the same item, when several criteria, or all of them, are ticked
  together with a `status` change, then one call applies them all; and when any
  one of the operations is refused, then no file is changed, including the two
  files of a valid move in the same request.
- [x] Given a tick of every criterion where some are already ticked, when it is
  applied, then the rest are ticked and the command exits 0; and given only
  no-ops, then it exits 0 and the file is byte for byte unchanged.
- [x] Given a part of a criterion's text, when it matches one criterion, then
  that criterion is changed; a part that spans a wrapped line matches; and when
  it matches none, as when only its case differs, or more than one, or when a
  number names no criterion, then the command exits non-zero, lists any matches
  with their numbers, and the file is unchanged.
- [x] Given a criterion with continuation lines and a nested list, when it is
  moved to a follow-up that has criteria of its own, then the source no longer
  holds it, it stands on the line after the follow-up's last criterion with its
  lines unchanged, and the rest of both files is byte for byte as it was, except
  that the source loses one of two blank lines that stood around the criterion,
  and that a follow-up without a final newline gets one before the moved lines;
  and the same holds when the follow-up is a draft in `drafts/` and when the
  criterion has no box.
- [x] Given a follow-up whose section holds only its heading, when a criterion
  is moved there, then the section reads heading, blank line, criterion, blank
  line, next heading, or ends the file after the criterion when no heading
  follows; given a section that holds only prose, then the criterion follows the
  prose after one blank line; and given a source whose only criterion is moved,
  then its section's heading stays.
- [x] Given a request to move criteria 4 and 2, in that order, when it is
  applied, then the follow-up ends with 2 followed by 4, and the source keeps
  its other criteria in order.
- [x] Given a request that moves criterion 2 and ticks criterion 3, when it is
  applied, then the criterion that was third before the request is ticked.
- [x] Given a move whose second write fails and whose writes can be undone, when
  the command returns, then it exits non-zero and both files are as they were
  before it.
- [x] Given each remaining refusal in the Requirements (a tick or untick, by
  number, of a criterion with no box; no Acceptance Criteria section in the
  source, or in the follow-up; a criterion whose text or box is not the one
  passed as previewed; a move and a tick, or a tick and an untick, of one
  criterion in one request; two moved criteria with the same text; a follow-up
  that is the source, under any spelling of its path, does not exist or already
  holds the same text; an item named by a symbolic link to its file; a moved
  criterion that would read as nested in the one before it), when the operation
  is attempted, then the command exits non-zero with a message naming the item
  and the cause, and no file is changed; and given a change to another section,
  or a criterion added above the previewed one, since the preview, then the
  operation succeeds on the previewed criterion.
- [ ] Given `/update-work-item <ref>` with a request to tick two criteria and
  set `status` to `done`, when the eval runs, then the skill shows one preview
  with both criteria's text and boxes and the status change, asks once, and only
  after a yes makes one `accelerator work` call for all three, with no Edit call
  on a criterion; after a no it writes nothing; and given a request to tick all
  where one is already ticked and one has no box, then the preview shows only
  the criteria that change and names the one without a box.
- [ ] Given `/update-work-item <ref>` with a request to move a criterion to a
  named follow-up, when the eval runs, then the preview names both items and
  shows the criterion's text, and the move is made by `accelerator work` only
  after confirmation; given text that matches two criteria, then the skill lists
  both and asks which is meant before any preview; and given a tick on the only
  criterion named, already ticked, then it reports that no change is needed,
  shows no preview and writes nothing; and given a request to set `parent` to a
  bare number, then it writes `work-item:` followed by the canonical ID, which
  the frontmatter check accepts.
- [ ] Given a finished stress test in which the user agreed changes to the
  Summary, the Context, the Requirements, the Open Questions, the title and the
  `status`, when the user approves the update, then the skill edits the four
  sections, changes both fields through `accelerator work update`, keeps the H1
  and the `**Status**:` label in step, validates the frontmatter, and changes
  nothing else.
- [ ] Given a finished stress test in which the user agreed to add an
  Assumptions section the item lacks, to set `parent` to a bare number, and to
  an edit whose target text is no longer in the file, when the user approves the
  update, then the section is added, `parent` is written as `work-item:`
  followed by the canonical ID, which the frontmatter check accepts, and the
  edit that could not be made is reported while the others are applied; given an
  agreed change of `date`, then the skill warns and asks before writing it; and
  given a request to change `id`, then it is refused and `id` is unchanged.
- [ ] Given a finished stress test in which the user agreed changes to the
  Acceptance Criteria only, when the user approves the update, then every other
  section and every frontmatter field is byte for byte unchanged; and when the
  user declines, then nothing is written.
- [ ] Given a stress test in which another architecture was raised as a concern
  and the user did not agree to it, when the skill summarises and then edits,
  then the summary lists the concern as an issue and the Requirements are byte
  for byte unchanged.
- [ ] Given `skills/work/stress-test-work-item/SKILL.md`, when it is read, then
  no passage limits its edits to named sections or forbids a frontmatter field
  other than `id`, and `allowed-tools` permits `accelerator work update`.
- [ ] Given the evals and benchmarks of both skills, when
  `test_evals_structure.py`, `test_work_skill_benchmarks.py` and
  `test_work_skill_eval_contract.py` run, then they pass with
  `stress-test-work-item` in the guarded lists of the last two, and each eval
  added or changed by this item has at least one `with_skill` run recorded under
  the final skill text, all of them with a `pass_rate` of 1.0.
- [ ] Given both skills' descriptions, `docs-site/`'s `which-skill.md`,
  `work-items.md` and `meta-directory.mdx`, and the Unreleased section of
  `CHANGELOG.md`, when they are read, then they say that `/update-work-item`
  ticks, unticks and moves criteria and that `/stress-test-work-item` can change
  any part of an item except its ID, and none says that `/update-work-item`
  changes frontmatter only.

## Open Questions

None. Settled on 2026-12-30, from the owner's own words: "any part of the work
item" includes the frontmatter fields, `status` among them, but never `id`.

## Dependencies

- Blocked by: none
- Blocks: PP-1109, its last phase only, which delivers its "Work-item skills
  only" and "No contradictions left" requirements (the phases are in its
  research, under References) and maps the tick, move and stress-test steps to
  these skills. Its earlier phases do not wait: the frontmatter link covers all
  of PP-1109 only because it cannot name a phase. PP-1109 still maps the
  stress-test changes and review fixes to `/update-work-item` and lists no
  blocker; its owner corrects both before that phase is planned.
- Consumer of the release: PP-1103, the end-to-end trial, through PP-1109. An
  orchestration run can use the new abilities only once a plugin release that
  contains them is installed, so the trial needs that release installed, not
  only this item merged. PP-1103's owner adds that to its preconditions.
- Coordinates with: PP-1088, which gives the same stress-test skill a mode
  without a user or a final confirmation. Neither item needs the other. What
  such a run may change without confirmation is for PP-1088 to settle, now that
  the skill can change the whole item; its owner adds that to its Open
  Questions. Both edit the same `SKILL.md`, so the second to land rebases onto
  the first and re-runs the evals it affects.
- Coordinates with: PP-1092, which would later set which of these skills'
  confirmations a user wants. Neither item blocks the other.

## Assumptions

- "Any part of the work item" includes the frontmatter, `status` among it, and
  not only the body sections (settled 2026-12-30).
- `id` stays unchangeable in both skills: it is the item's identity, and
  `accelerator work update` refuses it.
- A moved criterion leaves no trace in the source. The preview and the VCS
  history show where it went.

## Technical Notes

- The two halves are independent and can land as separate phases or pull
  requests. The stress-test half uses the existing `accelerator work update`. In
  the other half the command comes first, since the skill's evals quote its
  output; ticking and unticking make a usable first step, with the move after.
- `/stress-test-work-item`'s limits are in "Capturing Changes", step 2, of its
  `SKILL.md`; "Important Guidelines" 2 holds the rule on redesign. Its
  `allowed-tools` permit only `accelerator config` and `accelerator corpus
  frontmatter validate` today.
- `accelerator work update` (`cli/work-cli/src/update.rs`, rules in
  `cli/work/src/update.rs`) validates its keys first, edits the frontmatter tree
  and carries the body through unchanged, in one atomic write under a per-file
  lock. A move needs two files under lock. Criterion operations are an option of
  `work update`, so that they combine with field changes in one call.
- `cli/work-cli/tests/cli_update.rs` and `cli_surface.rs` hold the command's
  behaviour and its help surface.
- Stress-test evals 12 (`optional-targeted-edit`), 13 (`no-redesign-guard`) and
  15 (`edit-targets-only-owned-sections`) touch the limits. 13 guards behaviour
  that stays; 12 and 15 need their reason changed from the skill's limits to
  what the user agreed.
- In this repository's `meta/work/`, 37 items have criteria with a nested list
  or code block, 8 have subheadings in the section, and 5 have a section without
  any box.

Decisions and details of 2026-12-30, after the research. The Requirements agree
with them:

- **Listing (coordinator's decision: yes).** `accelerator work` gains a
  read-only listing of an item's criteria, which the skill uses for its preview.
- **`parent` (coordinator's decision: yes).** `/update-work-item` writes the
  bare canonical ID today, and the frontmatter check refuses it
  (`BAD-LINKAGE-SHAPE`). This item corrects its rule, and both skills write
  `work-item:<canonical ID>`.
- **Further refusals.** The command also refuses a tick and an untick of one
  criterion, two moved criteria with the same text, and a change after which the
  criteria would not read back as expected, such as an indented criterion that
  would nest under the one before it.
- **Line endings.** A follow-up that does not end in a newline gets one before
  the moved lines. The moved lines keep their own line endings.
- **A process stopped between the two writes of a move** leaves the criterion in
  both items, never in neither: the follow-up is written first
  (`cli/work-adapters/src/retirement.rs:425` is the model for the undo).
- **Where the code goes.** The rules in `cli/work/`, reading Markdown in
  `cli/work-adapters/` through `document::markdown::events`
  (`cli/document/src/markdown.rs:59`), and the options in
  `cli/work-cli/src/update.rs:441`.

## Drafting Notes

- One item covers both skills, as the owner decided them together and PP-1109's
  last phase needs both.
- Having `accelerator work` change the criteria, rather than the skill's Edit
  tool, follows the skill's existing rule that the CLI owns every field change,
  and makes the exact behaviour testable without a model.
- Unticking, the refusals, the numbering rule, the no-op and spacing rules and
  the all-or-nothing rule are drafting decisions; the owner asked for ticking
  and moving.
- Putting `stress-test-work-item` under the benchmark guards is included because
  its evals change here and nothing else would flag a stale benchmark.
- One recorded run per eval follows the existing benchmarks of the work skills.

## References

- Related: PP-1109, PP-1088, PP-1092, PP-1103
- Owner's decision:
  `~/.local/share/accelerator/coordinator/skill-design/orchestration-feedback-questions.md`
  (Q1)
- Codebase research:
  `meta/research/codebase/2026-12-30-PP-1109-orchestration-skills-user-feedback.md`
  (commit a6464a40)
