---
type: "work-item"
id: "PP-1115"
external_id: "PP-1115"
aliases: ["draft-0ct2xa"]
title: "Tick and Move Checklist Items, and Lift the Stress-Test Edit Limits"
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
# PP-1115: Tick and Move Checklist Items, and Lift the Stress-Test Edit Limits

**Kind**: Story
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

As a user who changes work items only through the work-item skills, I want
`/update-work-item` to tick, untick and move the items of any checklist in a
work item, and `/stress-test-work-item` to change any part of the item it has
examined, so that ticking or moving a checklist item, and applying what a
stress test agreed, no longer need a hand edit. A project sets its own work-item
template, so neither the command nor the skill expects a section with a fixed
name, such as Acceptance Criteria.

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

The command was then built for one section, `## Acceptance Criteria`, in a pull
request that is not merged (#391). Later on 2026-12-30 the owner changed the
design: "since work items use templates, we can't assume there will always be
acceptance criteria. Instead the CLI should list sections with check boxes and
identify them by a kebab case name based on their nearest heading, allowing them
to be listed and checked based on that reference. This makes it generalised."
The built command changes to that design before it merges.

## Requirements

The terms used below:

- A **section** is a heading of the work item, at any level, with the text
  under it up to the next heading of any level.
- A **checklist** is a section whose lists hold at least one check box, one in a
  nested list included.
- A **checklist item** is a top-level list item of a section, with its
  continuation lines and nested lists. Its **box** is its leading `[ ]`, `[x]`
  or `[X]`; the last two are ticked, and it may have none. Its **text** is what
  follows the list marker and the box, if any, up to its first nested list or
  code block, with every run of spaces and line breaks read as one space. Texts
  are matched and compared in that form, with case.
- Checklist items are numbered from 1 in document order, and the numbers start
  again in each section.
- Nothing inside a code fence, an HTML comment or a quotation is a heading or a
  checklist item, and nothing inside a list item is a heading. A box inside a
  nested list belongs to the checklist item around it: it moves with that item,
  and is not listed or ticked by itself. An item whose only boxes are in a
  nested list has no box of its own, and counts as one without.
- "The user" is whoever runs the skill.

### How a section is named

- A heading's **name** is its text in kebab case. The text is what a reader
  sees: the words of a code span, of emphasis and of a link are kept, and the
  markup, the link's target and any HTML tag are not. Then:
  - letters are put in lower case, and straight and curly apostrophes are
    dropped, so `The calibration's outcome` gives `the-calibrations-outcome`;
  - every other run of characters that are neither letters nor digits becomes
    one hyphen, with none at either end, so `End-to-end proof (ADR-0045)` gives
    `end-to-end-proof-adr-0045`;
  - letters with accents and letters of other scripts stay as they are, so
    `Critères d'acceptation` gives `critères-dacceptation`. An accent written as
    a separate combining mark stays with its letter;
  - nothing is cut off and no number is added.
- A section's **reference** is its name when no other heading of the work item
  has that name. Otherwise it is the name with that of the parent heading in
  front, `requirements/filter`, and so on up to the outermost heading, as far as
  needed to name one section only. All headings count, also those without boxes,
  so adding a first box to a section never changes a reference.
- A longer reference than needed is accepted. A reference that fits several
  sections is refused, and the message lists the full reference and the line of
  each. References are compared exactly, in the form the listing prints.
- Some sections have no reference: two whose names are equal up to the outermost
  heading; one whose full reference is also the end of another's; one whose
  heading leaves no letter or digit, such as `???`; and the text above the first
  heading.
- A section without a reference is listed with JSON's `null` in its place, and
  cannot be changed until it has a heading that gives it a name of its own. So
  each reference in the listing can be used. Only JSON's `null` is refused for
  this: a heading `Null` has the text `null` as its reference, and works like
  any other. A heading without a name is left out of the references of those
  below it, and never fits a reference itself.

### `accelerator work`: the command

- A read-only listing gives, as JSON, every checklist of a work item in document
  order: its reference, the text of its heading and of those above it, and its
  items with number, text and box. Without a checklist it gives an empty list
  and succeeds.
- The listing can be limited to one section by its reference. That section need
  not have a box or an item, which is how a caller finds out whether a section
  exists. A section that does not exist is refused, with the references the work
  item does have.
- An option of `work update` ticks, unticks and moves checklist items. Each is
  named by its section's reference and one of: its number, a part of its text,
  or its entry as listed. One request can name items of several sections.
- The words of the command, its messages and its codes are "section",
  "checklist" and "checklist item". They do not say "criteria".
- The reading of sections and check boxes knows nothing of work items, and
  stands where a later command for plans or validations could use it. No such
  command is built here.

### `/update-work-item`: tick, untick and move

- The skill accepts requests to tick or untick one, several or all items of a
  checklist, or of every checklist of the work item, and to move one or several
  checklist items to a section of another work item, the **follow-up**.
- A checklist item is named by its section and its number or a part of its text.
  Numbers refer to the work item as it stands before the request, so a move does
  not renumber the other operations of the same request.
- The section may be left out when the work item has one checklist, or when the
  part of the text matches exactly one item across all its checklists taken
  together. Otherwise the skill lists the candidates with their sections and
  asks which is meant.
- "All" of a named section means every item with a box in that section and in
  every section below its heading, so that "all acceptance criteria" also covers
  a section divided by subheadings. "All" without a section means every item
  with a box in the work item. The preview groups them by section and names any
  that have no box of their own. When "all" reaches a section that cannot be
  named, the skill says so with the remedy before the preview, and asks whether
  to go on with the rest.
- The skill may call the items "acceptance criteria" when it speaks of a section
  with that heading. It never assumes that a work item has one.
- For a move, the user names the target section, or the skill proposes the one
  that the source section's reference names in the follow-up, by the command's
  own rule. When it names none or several there, the skill shows the sections
  the follow-up has and asks. When none fits, it says that the heading has to be
  added first, which `/stress-test-work-item` can do.
- Checklist operations combine with field operations in one request, such as
  ticking every item and setting `status` to `done`: one preview, one
  confirmation.
- The skill reads the work item and leaves no-ops out of the preview. When
  nothing is left, it says that no change is needed, and shows no preview and
  runs no command that writes.
- The preview shows each affected item's section and text with its box before
  and after, and for a move names both work items and both sections. Nothing is
  written before the user confirms.
- `accelerator work` makes the change; the skill does not use the Edit tool on
  checklist items. For each operation:
  - a tick or untick changes the box and nothing else in the file;
  - ticking a ticked item, or unticking an unticked one, is a no-op. It does not
    stop the other operations of the request, and a command given only no-ops
    succeeds and leaves the file as it was, so `[X]` stays `[X]`;
  - a move takes the item's lines out of the source and puts them, unchanged and
    with their box if they have one, in the target section of the follow-up: on
    the line after that section's last checklist item, or, when it has none, at
    the end of the section with one blank line before them. The blank line
    before the next heading stays. When an item removed from the source stood
    between two blank lines, one of them is deleted from the source; no blank
    line is carried to the follow-up. A source section left with no items keeps
    its heading. A follow-up that does not end in a newline gets one before the
    moved lines;
  - several items moved in one request go to one target section, in the order
    they had in the source, whatever order the request names them in;
  - no operation adds, renames or removes a section;
  - `last_updated` and `last_updated_by` do not change, as they do not for the
    field changes of `accelerator work update` today;
  - the operations of one request on one work item, field changes included, are
    applied together or not at all, and a move changes both work items or
    neither. The exceptions are a process stopped between the two writes of a
    move, a failed write that cannot be undone, and another program that changes
    the follow-up between the two writes. They can leave the checklist item in
    both work items, and the command never removes it from both. In the last two
    cases the command says so and names the files.
- The skill passes the command the section, text and box it previewed for each
  item. At the write, the item of that section with that text is the one
  changed, whatever its number is by then; where several have the text, it is
  the one still at the previewed number. When none qualifies, or its box
  differs, the item has changed since the preview. Any other change to the file
  does not count.
- The command refuses, writes nothing and names the cause when: no section has
  the reference, or several fit it, in the source or in the follow-up; a
  reference is `null`; no item of the section has the number or the text; the
  part of a text that names an item matches more than one in the section; the
  item to tick or untick has no box; the item has changed since the preview; one
  request both moves an item and ticks or unticks it, even when the tick would
  be a no-op; one request both ticks and unticks an item; two moved items have
  the same text; the sections and checklist items of either file would not read
  back as expected after the change; a work item is named by a symbolic link to
  its file, which a write would replace, while a link to its directory is
  followed; the follow-up is the source itself, does not exist or has no
  frontmatter; the target section already holds an item with the same text,
  whatever its box.
- The follow-up must already exist, as a tracker-keyed item or a draft. Creating
  it stays with `/refine-work-item` and `/create-work-item`.

### `/stress-test-work-item`: any part of the item

- After the user approves the findings, the skill may change any part of the
  item that the conversation agreed to change: every body section, including
  adding a section the item lacks, whether the template has it or not, the
  title, and the frontmatter fields with their body labels.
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
  text: PP-1109 makes them. That includes their rule that an item is `done` when
  its criteria are met (see Dependencies).
- A command for the check boxes of plans, validations or other documents.
- Ticking a box inside a nested list by itself, and moving an item between two
  sections of one work item.
- Making a missing section through the command or `/update-work-item`.
- Free edits of other body sections through `/update-work-item`.
- Rewording, adding or deleting a checklist item through `/update-work-item`;
  `/stress-test-work-item`, `/refine-work-item` and `/review-work-item` do that.
- `/refine-work-item`, `/review-work-item`, `/stress-test-plan` and every other
  skill.
- Running `/stress-test-work-item` without a user (PP-1088), and a setting for
  which decisions a skill takes itself (PP-1092).
- Checking that a checklist item is met, tying `status` to the ticks, or
  recording a link between the items of a move. The existing link operations of
  `/update-work-item` can be part of the same request.
- How sync carries a body to the tracker. A tick or a move is an ordinary local
  body change to `/sync-work-items`.

## Acceptance Criteria

Criteria 1 to 14 are proved by Rust tests of the `accelerator work` command, 16
to 24 by skill evals with recorded passing runs except where one names a
session, and 15 and 25 to 27 by reading, by a search and by the named tests.

- [ ] Given a work item with checklists under a level-2 heading, under two of
  its level-3 subheadings and under a level-2 heading with a name of the
  project's own, with ticked, unticked and boxless items, one of them with a box
  in a nested list, with a section whose only boxes are nested, and with a
  fenced block and a quotation that each hold a line like `- [ ] example`, when
  its checklists are listed, then the JSON gives them in document order, each
  with its reference, its headings from the outermost down, and its items with
  number, text and box; the numbers start at 1 in each; the fenced and the
  quoted line are not counted; a nested box has no entry, and an item without a
  box of its own shows none; a section without a box is absent; and no file
  changes. Given a work item without a checklist, then the list is empty and the
  exit code is 0.
- [ ] Given headings with punctuation, an apostrophe, a code span, a link,
  emphasis, digits, an accented letter and letters of a non-Latin script, when
  the checklists are listed, then each reference is as "How a section is named"
  says; and given a heading that leaves no letter or digit, or boxes above the
  first heading, then the reference is `null`, a request that names it so is
  refused with the remedy, and a section below such a heading has a reference
  without it; and given a heading `Null`, then its reference, the text `null`,
  can be used.
- [ ] Given a section's reference, when the listing is limited to it, then only
  that section is given, also when it has no box or no items; and given a
  reference that no section has, then the command exits non-zero and lists the
  references the work item has.
- [ ] Given two headings of one name under different parents, one of them
  without a box, when the checklists are listed, then the reference starts with
  the parent's name, a request with it, or with a longer one, changes that
  section, and a request with the bare name is refused with the full reference
  and line of both; and given two sections whose references are equal up to the
  outermost heading, or one whose full reference is the end of another's, then
  such a section is listed with `null`, a request that names it is refused, and
  the message says to rename one heading.
- [ ] Given a checklist item named by its section and number, when it is ticked,
  then its box becomes `[x]` and the file, its frontmatter included, differs
  from the original in that one box only; and unticking it restores the original
  file byte for byte.
- [ ] Given that work item, when several items of two sections, or all of them,
  are ticked together with a `status` change, then one call applies them all;
  and when any one of the operations is refused, then no file is changed,
  including the two files of a valid move in the same request. Given a tick of
  every item where some are already ticked, then the rest are ticked and the
  command exits 0; and given only no-ops, then it exits 0 and the file is byte
  for byte unchanged.
- [ ] Given a part of an item's text, when it matches one item of the named
  section, then that item is changed; a part that spans a wrapped line matches;
  and when it matches none there, as when only its case differs or it stands in
  another section, or more than one, or when a number names no item, then the
  command exits non-zero, lists any matches with their numbers, and the file is
  unchanged.
- [ ] Given an item with continuation lines and a nested list, when it is moved
  to a section of a follow-up that has items of its own, then the source no
  longer holds it, it stands on the line after that section's last item with its
  lines unchanged, also when a deeper heading with a checklist follows, and the
  rest of both files is byte for byte as it was, except that the source loses
  one of two blank lines that stood around the item, and that a follow-up
  without a final newline gets one before the moved lines; and the same holds
  when the source and target sections have different names, when the follow-up
  is a draft in `drafts/` and when the item has no box.
- [ ] Given a target section that holds only its heading, when an item is moved
  there, then the section reads heading, blank line, item, blank line, next
  heading, whatever that heading's level, or ends the file after the item when
  no heading follows; given a section that holds only prose, then the item
  follows the prose after one blank line; and given a source section whose only
  item is moved, then its heading stays.
- [ ] Given a request to move items 4 and 2 of a section, in that order, and to
  tick item 3, when it is applied, then the target section ends with 2 followed
  by 4, the source keeps its other items in order, and the item that was third
  before the request is ticked.
- [ ] Given a move whose target section the follow-up does not have, when it is
  attempted, then the command exits non-zero, names the follow-up, lists the
  references it has, says that no section is created, and neither file is
  changed.
- [x] Given a move whose second write fails and whose writes can be undone, when
  the command returns, then it exits non-zero and both files are as they were
  before it.
- [ ] Given a move whose second write fails and cannot be undone, or whose
  follow-up another program changes or removes between the two writes, when the
  command returns, then it exits non-zero, the command has not taken the
  checklist item out of both files, and the message names each file and what it
  holds.
- [ ] Given each remaining refusal in the Requirements (a tick or untick, by
  number, of an item with no box; an item whose text or box is not the one
  passed as previewed; a move and a tick, or a tick and an untick, of one item
  in one request; two moved items with the same text; a follow-up that is the
  source, under any spelling of its path, does not exist or has no frontmatter;
  a target reference that fits several sections of the follow-up; a target
  section that already holds the same text; a work item named by a symbolic link
  to its file; a moved item that would read as nested in the one before it),
  when the operation is attempted, then the command exits non-zero with a
  message naming the work item and the cause, and no file is changed; and given
  a change to another section, or an item added above the previewed one, since
  the preview, or a work item in a linked directory, then the operation succeeds
  on the previewed item; and where several items have its text, on the one still
  at the previewed number.
- [ ] Given the help, messages and codes of the command, and the public names of
  the `work`, `work-adapters`, `corpus` and `corpus-adapters` crates, when they
  are searched, then none says "criteria" or "criterion"; and given the module
  that reads sections and check boxes, when it is read, then it stands outside
  the `work` crates and names no work item.
- [ ] Given `/update-work-item <ref>` with a request to tick two acceptance
  criteria and set `status` to `done`, when the eval runs, then the skill shows
  one preview with both items' section, text and boxes and the status change,
  asks once, and only after a yes makes one `accelerator work` call for all
  three, with no Edit call on a checklist item; and after a no it writes
  nothing.
- [ ] Given a work item from a template of the project's own, without an
  Acceptance Criteria section, with a heading that has a checklist under each of
  two subheadings and with another checklist elsewhere, when the user asks to
  tick all of that heading, with one item already ticked and one without a box,
  then the preview shows only the items that change, under both subheadings and
  not elsewhere, and names the one without a box.
- [ ] Given a request to move an item to a named follow-up that has a section
  with the source section's reference, when the eval runs, then the preview
  names both work items and both sections and shows the item's text, and the
  move is made by `accelerator work` only after confirmation; and given a
  follow-up that has no such section, when it is tried in a session with a
  development build, then the skill lists the sections it has and asks before
  any preview.
- [ ] Given a request by number on a work item with two checklists, or by text
  that matches an item in each, when the eval runs, then the skill lists the
  candidates with their sections and asks which is meant before any preview; and
  given a tick on the only item named, already ticked, then it reports that no
  change is needed, shows no preview and writes nothing.
- [ ] Given a request to set `parent` to a bare number, when the eval runs, then
  the skill writes `work-item:` followed by the canonical ID, which the
  frontmatter check accepts.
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
  ticks, unticks and moves the items of any checklist and that
  `/stress-test-work-item` can change any part of an item except its ID, none
  says that `/update-work-item` changes frontmatter only, and none says that a
  work item must have an Acceptance Criteria section for this.

## Open Questions

None. Settled on 2026-12-30, from the owner's own words: "any part of the work
item" includes the frontmatter fields, `status` among them, but never `id`; and
checklists are listed by section and named in kebab case after their nearest
heading.

## Dependencies

- Blocked by: none
- Blocks: PP-1109, its last phase only, which delivers its "Work-item skills
  only" and "No contradictions left" requirements (the phases are in its
  research, under References) and maps the tick, move and stress-test steps to
  these skills. Its earlier phases do not wait: the frontmatter link covers all
  of PP-1109 only because it cannot name a phase. PP-1109 names this item as the
  blocker of that phase already. The entry "For PP-1109" below says what it
  still has to change.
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
- For PP-1109, to be settled by its owner before its last phase is planned:
  - Its step W11 sets an item `done` when every acceptance criterion is met.
    With another template that rule has nothing to check. Word it by the
    listing: every item with a box, in each checklist that states what must be
    true of the finished work, is ticked; where the work item has no checklist,
    the validation report decides.
  - Its step W2 moves an item to a follow-up it has just split off. The move now
    names a section that must exist there. W2 gives the follow-up that section
    when it creates it, and otherwise passes the question back.
- Follow-ups, which the coordinator creates before this item is set to `done`,
  for other work-item skills that expect the section: `/refine-work-item` puts
  `### Child work items` in place by the heading `## Acceptance Criteria` and
  stops without it, and its "sharpen" step edits only that section;
  `/create-work-item` and `/extract-work-items` always draft acceptance
  criteria; and the completeness lens reports a work item without the section,
  whatever the project's template says. None stops this item.
- Coordinates with: PP-1092, which would later set which of these skills'
  confirmations a user wants. Neither item blocks the other.

## Assumptions

- "Any part of the work item" includes the frontmatter, `status` among it, and
  not only the body sections (settled 2026-12-30).
- `id` stays unchangeable in both skills: it is the item's identity, and
  `accelerator work update` refuses it.
- A template override is read for its headings only as they stand in a work
  item. Neither the command nor the skill needs the template to find a
  checklist.
- A moved checklist item leaves no trace in the source. The preview and the VCS
  history show where it went.

## Technical Notes

- The two halves are independent and can land as separate phases or pull
  requests. The stress-test half does not wait for the change of design in #391.
  The stress-test half uses the existing `accelerator work update`. In the other
  half the command comes first, since the skill's evals quote its output;
  ticking and unticking make a usable first step, with the move after.
- State on 2026-12-30: the command is built for one fixed section (`work
  criteria`, `work update --criteria`) in pull request #391, which stays open
  and takes the change of design before it merges. Its handling of bytes, write
  order, undo, locks and links stays. The plan of this item is revised to the
  second design; its research describes the state before the first.
- `/stress-test-work-item`'s limits are in "Capturing Changes", step 2, of its
  `SKILL.md`; "Important Guidelines" 2 holds the rule on redesign. Its
  `allowed-tools` permit only `accelerator config` and `accelerator corpus
  frontmatter validate` today.
- `accelerator work update` (`cli/work-cli/src/update.rs`, rules in
  `cli/work/src/update.rs`) validates its keys first, edits the frontmatter tree
  and carries the body through unchanged, in one atomic write under a per-file
  lock. A move needs two files under lock. Checklist operations are an option of
  `work update`, so that they combine with field changes in one call.
- `cli/work-cli/tests/cli_update.rs` and `cli_surface.rs` hold the command's
  behaviour and its help surface.
- Stress-test evals 12 (`optional-targeted-edit`), 13 (`no-redesign-guard`) and
  15 (`edit-targets-only-owned-sections`) touch the limits. 13 guards behaviour
  that stays; 12 and 15 need their reason changed from the skill's limits to
  what the user agreed.
- In this repository's `meta/work/` on 2026-12-30, 484 of 521 items have check
  boxes, in 524 sections: 477 at heading level 2 and 47 at level 3. Eight items
  have more than one checklist. All but 2 of the 524 sections have a name that
  no other heading of their item has; those 2 need their parent's name (PP-63
  and PP-864). No heading is without a name and no box stands above the first
  heading. Five items have an Acceptance Criteria section without a box, and one
  has its boxes under Requirements. Two have boxes in nested lists (PP-84 and
  PP-97).

Decisions and details of 2026-12-30, after the research. The Requirements agree
with them:

- **Checklists by section (owner's decision, later on 2026-12-30).** The command
  lists every section with check boxes and names it in kebab case after its
  nearest heading. This replaces the one fixed section of the first design.
- **References count every heading (drafting decision).** A name is short only
  when no other heading has it, with boxes or without. Else a move into an empty
  section and a tick in a full one would need two rules, and a first box added
  elsewhere would change a reference.
- **Unicode letters are kept (drafting decision).** Two rules for slugs exist in
  `cli/`, and both keep ASCII only, because they make file names and anchors. A
  heading in Greek or Japanese would then have no name.
- **Listing (coordinator's decision: yes).** `accelerator work` has a read-only
  listing, which the skill uses for its preview.
- **`parent` (coordinator's decision: yes).** `/update-work-item` writes the
  bare canonical ID today, and the frontmatter check refuses it
  (`BAD-LINKAGE-SHAPE`). This item corrects its rule, and both skills write
  `work-item:<canonical ID>`.
- **Further refusals.** The command also refuses a tick and an untick of one
  item, two moved items with the same text, and a change after which the
  document would not read back as expected, such as an indented item that would
  nest under the one before it.
- **Line endings.** A follow-up that does not end in a newline gets one before
  the moved lines. The moved lines keep their own line endings.
- **A process stopped between the two writes of a move** leaves the criterion in
  both items, never in neither: the follow-up is written first
  (`cli/work-adapters/src/retirement.rs:425` is the model for the undo).
- **Where the code goes.** What a section and a checklist are in `cli/corpus/`,
  reading them from Markdown in `cli/corpus-adapters/`, and the changes to them
  in `cli/work/`, through `document::markdown::events`
  (`cli/document/src/markdown.rs:59`), and the options in
  `cli/work-cli/src/update.rs:441`.

## Drafting Notes

- One item covers both skills, as the owner decided them together and PP-1109's
  last phase needs both.
- The owner fixed two points of the second design: list the sections with check
  boxes, and name each in kebab case after its nearest heading. The rest of it
  is drafted: the exact naming rule, the parent's name in front, what is
  refused, numbers for each section, a named target section, and the word
  "checklist".
- "Checklist item" is always written in full, or as "item" where a work item
  cannot be meant.
- The file keeps its name after the change of title, since other documents link
  to it.
- Having `accelerator work` change the checklists, rather than the skill's Edit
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
- Plan:
  `meta/plans/2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits.md`
- Research for this item:
  `meta/research/codebase/2026-12-30-PP-1115-work-item-criteria-and-stress-test-edits.md`
- Review of #391 on the first design: `meta/reviews/prs/391-review-1.md`
- Codebase research:
  `meta/research/codebase/2026-12-30-PP-1109-orchestration-skills-user-feedback.md`
  (commit a6464a40)
