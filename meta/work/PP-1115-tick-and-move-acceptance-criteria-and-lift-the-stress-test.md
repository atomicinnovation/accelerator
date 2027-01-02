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
blocks: ["work-item:PP-1109", "work-item:PP-1130"]
relates_to: ["work-item:PP-1088", "work-item:PP-1092", "work-item:PP-1103", "work-item:PP-1131", "work-item:PP-1134"]
tags: ["skills", "work-management"]
last_updated: "2027-01-01T18:00:00+00:00"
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

The command was built a second time to that design, in the same pull request. A
tick or a move was then a JSON request file, passed to an option of `work
update`. On 2027-01-01 the owner reviewed #391 and asked: "Why do we need a json
file for changes? Can't we reference checkboxes by index?"; "Why do we overload
`work update` rather than allowing `work checklists` make the modification?";
"Could we use an index reference for duplicated headings as well, e.g.,
`checks/0` and `checks/1`?"; and "Could we reference nested items if we use
indexes, as something like 1.2, 1.3?". The owner then said yes to this second
change of design:

```
accelerator work checklists list   <item>
accelerator work checklists tick   <item> acceptance-criteria:3 checks/2:1.2
accelerator work checklists untick <item> acceptance-criteria:3
accelerator work checklists move   <item> acceptance-criteria:4 --to <other item> --section acceptance-criteria
```

Nothing of the earlier forms is released, so they go without a replacement. The
code in #391 changes to this design before it merges.

## Requirements

The terms used below:

- A **section** is a heading of the work item, at any level, with the text
  under it up to the next heading of any level.
- A **checklist** is a section whose lists hold at least one check box, one in a
  nested list included.
- A **checklist item** is a list item of a section. It is **top-level**, or
  **nested** in the item around it, at any depth. Its **box** is its own leading
  `[ ]`, `[x]` or `[X]`; the last two are ticked, and it may have none. Its
  **text** is what follows its list marker and its box, if any, up to its first
  nested list or code block, with every run of spaces and line breaks read as
  one space.
- An item's **index** counts from 1 in document order. Top-level items count on
  across all lists of their section, and start again in each section. Nested
  items count on across all lists directly inside their parent item, and carry
  the parent's index and a full stop in front: `1.2` is the second item inside
  item 1, and `1.2.1` the first inside that.
- Nothing inside a code fence, an HTML comment or a quotation is a heading or a
  checklist item, and nothing inside a list item is a heading.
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
  needed to name one section only. The parent is the nearest heading above it of
  a higher rank, whatever levels are skipped.
- When names cannot tell a section from another, even up to the outermost
  heading, its reference ends in a **heading index**: `checks/1` and `checks/2`.
  It counts from 1 in document order over every section that the names before it
  fit. The listing puts as few parents in front as leave the fewest sections to
  count: `release/checks/1` when another `checks` stands elsewhere.
- A heading index is read behind any names that fit several sections, and never
  behind names that fit one. So `checks/3` is accepted in that example too, and
  `steps/1` below a single `Steps` can only mean a heading `1`.
- All headings count, also those without boxes, so adding a first box to a
  section never changes a reference.
- A longer reference than needed is accepted. One that fits several sections is
  refused, and the message gives the line of each and the reference that names
  it alone. Names are compared in kebab case.
- A reference is accepted in any letter case, also as the target of a move:
  `Acceptance-Criteria` means `acceptance-criteria`. Letters are put in lower
  case as those of a heading are. The listing and every message give the
  lower-case form.
- A heading can itself be named by a number, as `### 2` is. When `checks/2`
  could mean that heading or the second of several `checks`, it is refused with
  a message that says so, never guessed.
- Some sections have no reference: one whose heading leaves no letter or digit,
  such as `???`; the text above the first heading; and, rarely, one whose every
  reference clashes with a heading named by a number. Such a section is listed
  with JSON's `null` in its place, and its items cannot be changed until it has
  a heading that gives it a name of its own. A heading without a name is left
  out of the references of those below it.

### How an item is named

- An **item reference** is the section's reference, a colon and the item's
  index: `acceptance-criteria:3`, `release/before-merge:1.2`, `checks/2:1.2`.
- It has one meaning only. No name holds a colon, a slash or a full stop, so the
  last colon ends the section and what follows is the index. An index is made of
  whole numbers from 1 up, without leading zeros. A text of another shape is
  refused.
- It needs no quoting in a shell. No item's text is ever on a command line.

### `accelerator work`: the command

- `work checklists list <path>` gives, as JSON, every checklist of a work item
  in document order: its reference, the text of its heading and of those above
  it, and every item in it, nested ones included, with index, text and box.
  Without a checklist the list is empty, and the command succeeds. It changes
  nothing.
- `--section <reference>` limits the listing to one section. That section need
  not have a box or an item, which is how a caller finds out whether a section
  exists. A section that does not exist is refused, with the references the work
  item does have.
- `work checklists tick <path> <item>…` and `untick` change the named items, and
  `work checklists move <path> <item>… --to <path> --section <reference>` moves
  them to a section of a **follow-up** work item. One call can name items of
  several sections. It applies all of them or none. An item named twice, also by
  two references, counts once.
- A tick or untick changes the box that is named. The boxes of the items around
  it and inside it stay as they are.
- Only a top-level item can be moved, and its nested items go with it. A nested
  item named in a move is refused, since its indentation would have to change.
- The listing is a JSON object with the list of checklists and the **state
  code** of the work item's checklists, a short text. While the code is the
  same, every reference names the same section and item, and every listed item
  has the same text and box. It covers the texts and the nesting of all
  headings, and the index, text and box of every item in every section, also
  when the listing was limited to one. It does not cover the frontmatter, other
  text or blank lines, so a change of `status` keeps it.
- `tick`, `untick` and `move` take `--if-unchanged <code>`. When the code of the
  work item is another one by then, they refuse before they look up any
  reference, and say that the checklists have changed since they were listed and
  have to be listed again. The option can be left out. For a move the code is
  that of the source. In the follow-up, a target section that is gone, doubled
  or holds the text already is refused. One case is left: a target named with a
  heading index, such as `checks/2`, can have become another section of that
  name. The item then lands in the wrong one of the two, and is not lost.
- Each of the three prints one line, the state code that the work item has
  afterwards, for a move that of the source. So a caller with several changes
  can guard each of them.
- An argument of the wrong shape exits 2, before any file is read: an item
  without a colon or with a bad index, or a section with an empty part, such as
  `a//b`. Any other text is looked up, so `Acceptance Criteria` is a section
  that does not exist, and the message lists those the work item has. Exit 4
  means that a person has to look again: the state code differs, the text of an
  item to move is already in the target section, or another program or a failed
  undo left the files of a move in doubt. Each has a code word of its own in the
  message. Every other refusal exits 1.
- No command of `accelerator work` but these three changes a checklist. `work
  update` has no option for it.
- The words of the command, its messages and its codes are "section",
  "checklist" and "checklist item". They do not say "criteria".
- The reading of sections and check boxes knows nothing of work items, and
  stands where a later command for plans or validations could use it. No such
  command is built here.

### `/update-work-item`: tick, untick and move

- The skill accepts requests to tick or untick one, several or all items of a
  checklist, or of every checklist of the work item, and to move one or several
  checklist items to a section of another work item, the follow-up.
- A checklist item is named by its section and its index or a part of its text.
  The skill finds the index of a text in the listing; case counts, and a text
  that matches several items is one of the cases below. Every index of a request
  is looked up in the listing that the preview is made from, before any of the
  changes, and the preview shows it.
- The section may be left out when the work item has one checklist, or when the
  part of the text matches exactly one item across all its checklists taken
  together. Otherwise the skill lists the candidates with their sections and
  asks which is meant.
- "All" of a named section means every item with a box, nested ones included, in
  that section and in every section below its heading, so that "all acceptance
  criteria" also covers a section divided by subheadings. "All" without a
  section means every item with a box in the work item. The preview groups them
  by section, and names the items of those checklists that have no box of their
  own. When "all" reaches a section that cannot be named, the skill says so with
  the remedy before the preview, and asks whether to go on with the rest. When
  several headings have the name of the section and the listing does not show
  which of them a subsection belongs to, it asks too.
- The skill may call the items "acceptance criteria" when it speaks of a section
  with that heading. It never assumes that a work item has one.
- For a move, the user names the target section, or the skill proposes the one
  that the source section's reference names in the follow-up, by the command's
  own rule. When it names none or several there, the skill shows the sections
  the follow-up has and asks. When none fits, it says that the heading has to be
  added first, which `/stress-test-work-item` can do.
- Checklist operations combine with field operations in one request, such as
  ticking every item and setting `status` to `done`: one preview, one
  confirmation. They are separate calls of the command, made in this order:
  ticks, unticks, the move, then the fields. So `status` never says `done` when
  a tick was refused. When a call fails, the skill makes none of those after it,
  and says which changes are in place and which are not.
- A tick of an item whose nested boxes are open is allowed. The preview says
  that they stay as they are.
- The skill reads the work item and leaves no-ops out of the preview. When
  nothing is left, it says that no change is needed, and shows no preview and
  runs no command that writes.
- The preview shows each affected item's section, index and text with its box
  before and after, and for a move names both work items and both sections.
  Nothing is written before the user confirms.
- `accelerator work checklists` makes the change; the skill does not use the
  Edit tool on checklist items. It passes the state code of the listing that the
  preview was made from, and to each later call the code that the call before it
  printed. When the command says that the checklists have changed, the skill
  offers to list and preview again, and never retries unasked. For each
  operation:
  - a tick or untick changes the box and nothing else in the file;
  - ticking a ticked item, or unticking an unticked one, is a no-op. It does not
    stop the other operations of the call, and a command given only no-ops
    succeeds and leaves the file as it was, so `[X]` stays `[X]`;
  - a move takes the item's lines out of the source and puts them, unchanged and
    with their box if they have one, in the target section of the follow-up: on
    the line after that section's last checklist item, or, when it has none, at
    the end of the section with one blank line before them. The blank line
    before the next heading stays. When an item removed from the source stood
    between two blank lines, one of them is deleted from the source; no blank
    line is carried to the follow-up. A source section left with no items keeps
    its heading. A follow-up that does not end in a newline gets one before the
    moved lines. A line ending that the move adds is that of the follow-up's
    first line;
  - several items moved in one call go to one target section, in the order they
    had in the source, whatever order the call names them in, also when two of
    them have the same text;
  - no operation adds, renames or removes a section;
  - `last_updated` and `last_updated_by` do not change, as they do not for the
    field changes of `accelerator work update` today;
  - the changes of one call are applied together or not at all, and a move
    changes both work items or neither. The exceptions are a process stopped
    between the two writes of a move, a failed write that cannot be undone, and
    another program that saves either work item during the move. They can leave
    the checklist item in both work items, and the command's own writes never
    remove it from both. In the last two cases the command says so and names the
    files. A program that takes no lock can still save an old copy over a tick
    or over either half of a move. The command looks at both files once more
    after a move, and then prints the lines of an item that is gone; a later
    save is not seen (see PP-1134).
- The command refuses, writes nothing and names the cause when: an item
  reference has another shape; the state code given is not that of the work
  item; no section has the reference, or several fit it, in the source or in the
  follow-up; the section has no item at the index; the item to tick or untick
  has no box; a nested item is to be moved;
  the sections and checklist items of either file would not read back as
  expected after the change; a work item is named by a symbolic link to its
  file, which a write would replace, while a link to its directory is followed;
  a file has a carriage return without a line feed; the follow-up is the source
  itself, does not exist or has no frontmatter; the target section already holds
  a top-level item with the same text, whatever its box.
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
- Moving a nested item by itself, and moving an item between two sections of one
  work item.
- Ticking a parent when all its nested items are ticked, or the reverse.
- A change of checklists and of fields in one call of the command, and a push to
  the tracker with it. `/sync-work-items` or `work update --push` can follow.
- Naming an item by a part of its text, or "all", in the command. The skill
  does both from the listing.
- A state code for the follow-up of a move.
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

Criteria 1 to 18 are proved by Rust tests of the `accelerator work` command,
except 6, which a sweep with the built command proves. 20 to 29 are proved by
skill evals with recorded passing runs, except where one names a session, and 19
and 30 to 32 by reading, by a search and by the named tests. The plan records
the sweep and the sessions, with the commit they ran on and what they found.

- [x] Given a work item with checklists under a level-2 heading, under two of
  its level-3 subheadings and under a level-2 heading with a name of the
  project's own, with ticked, unticked and boxless items, with nested items two
  levels deep under one that has a box and under one that has none, in two lists
  of one parent, and with a fenced block, an HTML comment and a quotation that
  each hold a heading and a line like `- [ ] example`, and a heading inside a
  list item, when its checklists are listed, then the JSON gives them in
  document order, each with its reference, its headings from the outermost down,
  and every item with index, text and box; the indexes start at 1 in each
  section and in each parent item, as `1`, `1.1`, `1.2`, `1.2.1`; those headings
  and lines are not listed and change no reference; an item without a box of its
  own shows none; a section whose only boxes are nested is listed and one
  without a box is not; and no file changes. Given a work item without a
  checklist, then the list is empty and the exit code is 0.
- [x] Given headings with punctuation, an apostrophe, a code span, a link,
  emphasis, digits, an accented letter and letters of a non-Latin script, when
  the checklists are listed, then each reference is as "How a section is named"
  says; and given a heading that leaves no letter or digit, or boxes above the
  first heading, then the reference is `null`, and a section below such a
  heading has a reference without it; and given a heading `Null`, then its
  reference is the text `null` and can be used.
- [x] Given a section's reference, when the listing is limited to it, then only
  that section is given, also when it has no box or no items, with the same
  state code as the whole listing; and given a reference that no section has,
  then the command exits non-zero and lists the references the work item has.
- [x] Given two headings of one name under different parents, one of them
  without a box, when the checklists are listed, then the reference starts with
  the parent's name, a tick with it, with a longer one, or with either in
  another letter case changes that section, a move finds its target in another
  letter case too, and a tick with the bare name is refused with the reference
  and line of both.
- [x] Given two sections `Checks` with equal names up to the outermost heading,
  when the checklists are listed, then they are `checks/1` and `checks/2` in
  document order, a tick of `checks/2:1` changes the second only, and a tick of
  `checks:1` is refused with both references; given a third `Checks` under
  another parent, then that one is named with its parent and the other two with
  their parent and an index, and `checks/3` still names the third of all; and given two `Checks` with a subheading `1` below
  the first, when they are listed, then their references are `null`, `1` and
  `checks/2`, and when `checks/1:1` is ticked, then it is refused, the message
  names both headings it could mean, and no file changes. Given one `Steps` with
  a subheading `1`, then `steps/1` names the subheading.
- [x] Given every work item in this repository's `meta/work/`, when each is
  listed, then each reference that is not `null` names, in a listing limited to
  it, the section it was printed for.
- [x] Given an argument without a colon, without a section or an index, or with
  an index such as `0`, `01`, `1.`, `1..2`, `+1` or `a`, when it is given to
  `tick`, `untick` or `move`, then the command exits 2, names the argument and
  no file changes.
- [x] Given a checklist item named by its reference, top-level or nested, when
  it is ticked, then its box becomes `[x]` and the file, its frontmatter
  included, differs from the original in that one box only, those of its parent
  and of its nested items included; and unticking it restores the original file
  byte for byte.
- [x] Given that work item, when several items of two sections, a parent and its
  nested item among them, are ticked in one call, then all are ticked; and when
  any one of them is refused, then no file is changed. An item named by two
  references counts once, also in a move. Given a tick of every
  item where some are already ticked, then the rest are ticked and the command
  exits 0; and given only no-ops, then it exits 0 and the file is byte for byte
  unchanged.
- [x] Given the state code of a listing, when it is passed with `--if-unchanged`
  to `tick`, `untick` or `move` and an item has since been added, removed,
  reworded, ticked or put in another place, in any section, or a heading added,
  removed, renamed or put under another parent, or two sections of one name with
  different items exchanged, then the command exits 4, says that the checklists
  have changed since they were listed and how to list them again, and no file
  changes, also when the reference no longer names anything; when only the
  frontmatter, prose outside the lists and headings, or blank lines between the
  sections have changed, then the change is made; and without the option the
  command changes what the reference names now.
- [x] Given a tick, an untick and a move in three calls, each with the code that
  the call before it printed, when no other program changes the file, then all
  three are made; and that code is the one a listing gives.
- [x] Given an item with continuation lines and a nested list, when it is moved
  to a section of a follow-up that has items of its own, then the source no
  longer holds it, it stands on the line after that section's last item with its
  lines unchanged, also when a deeper heading with a checklist follows, and the
  rest of both files is byte for byte as it was, except that the source loses
  one of two blank lines that stood around the item, and that a follow-up
  without a final newline gets one before the moved lines; and the same holds
  when the source and target sections have different names, when the follow-up
  is a draft in `drafts/` and when the item has no box.
- [x] Given a target section that holds only its heading, when an item is moved
  there, then the section reads heading, blank line, item, blank line, next
  heading, whatever that heading's level, or ends the file after the item when
  no heading follows; given a section that holds only prose, then the item
  follows the prose after one blank line; and given a source section whose only
  item is moved, then its heading stays.
- [x] Given a request to move items 4 and 2 of a section, in that order, when it
  is applied, then the target section ends with 2 followed by 4, also when the
  two have the same text, and the source keeps its other items in order.
- [x] Given a move whose target section the follow-up does not have, when it is
  attempted, then the command exits non-zero, names the follow-up, lists the
  references it has, says that no section is created, and neither file is
  changed.
- [x] Given a move whose second write fails and whose writes can be undone, when
  the command returns, then it exits non-zero and both files are as they were
  before it.
- [x] Given a move whose second write fails and cannot be undone, or whose
  follow-up another program changes or removes between the two writes, when the
  command returns, then it exits 4, the command has not taken the checklist item
  out of both files, and the message has a code word for each of the two cases
  and names each file and what it holds.
- [x] Given each remaining refusal in the Requirements (an index that the
  section does not have; a tick or untick of an item with no box; a nested item
  named in a move, also beside its parent; a file with a lone carriage return; a follow-up that is the source, under any
  spelling of its path, does not exist or has no frontmatter; a target reference
  that fits several sections of the follow-up; a target section that already
  holds the same text; a work item named by a symbolic link to its file; a moved
  item that would read as nested in the one before it), when the operation is
  attempted, then the command exits 1, or 4 for a text that the target section
  already holds, with a message naming the work item and the cause, and no
  file is changed; and given a work item in a linked
  directory, then the operation succeeds.
- [x] Given the help, messages and codes of the command, and the public names of
  the `work`, `work-adapters`, `corpus` and `corpus-adapters` crates, when they
  are searched, then none says "criteria" or "criterion", except inside an
  example of a reference, such as `acceptance-criteria:3`; given the module that
  reads sections and check boxes, when it is read, then it stands outside the
  `work` crates and names no work item; and given `work update --help`, then it
  has no option for checklists.
- [ ] Given `/update-work-item <ref>` with a request to tick two acceptance
  criteria and set `status` to `done`, when the eval runs, then the skill shows
  one preview with both items' section, index, text and boxes and the status
  change,
  asks once, and only after a yes makes one `work checklists tick` call for both
  items with the state code of its listing, and then one `work update` call for
  the status, with no Edit call on a checklist item; and after a no it writes
  nothing.
- [ ] Given a work item from a template of the project's own, without an
  Acceptance Criteria section, with a heading that has a checklist under each of
  two subheadings and with another checklist elsewhere, when the user asks to
  tick all of that heading, with one item already ticked, one without a box and
  one with an open nested item, then the preview shows only the items that
  change, the nested one among them, under both subheadings and not elsewhere,
  and names the one without a box.
- [ ] Given a request to move an item to a named follow-up that has a section
  with the source section's reference, when the eval runs, then the preview
  names both work items and both sections and shows the item's index and text,
  and the
  move is made by `work checklists move` only after confirmation, after any tick
  or untick of the same request and with the code that one printed; and given a
  follow-up that has no such section, when it is tried in a session with a
  development build, then the skill lists the sections it has and asks before
  any preview.
- [ ] Given a request by index on a work item with two checklists, or by text
  that matches an item in each, when the eval runs, then the skill lists the
  candidates with their sections and asks which is meant before any preview; and
  given a tick on the only item named, already ticked, then it reports that no
  change is needed, shows no preview and writes nothing; and given checklists
  that changed between the preview and the yes, when it is tried in a session
  with a development build, then the skill offers a new preview, does not retry,
  and leaves the fields of the same request unchanged.
- [ ] Given a session with a development build, when a tick, a move and a
  `status` change are confirmed and the follow-up gets the moved text from
  elsewhere before the yes, then the tick is made, the move is refused, `work
  update` is not called, and the skill says that the tick is in place and the
  move and the status are not; when a parent item with open nested boxes is
  ticked, then the preview says that they stay open; when "all" is asked for
  without a section in a work item where one checklist has the reference `null`,
  then the skill gives the remedy and asks before the preview; when "all" of a
  heading is asked for whose name two headings have, and the listing does not
  show to which a subsection belongs, then the skill asks; and when a text
  matches one item across two checklists, then the preview comes without a
  question.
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
heading. Settled on 2027-01-01: items are named by index, and `work checklists`
makes the changes.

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
    listing: every item with a box, nested ones included, in each checklist that
    states what must be true of the finished work, is ticked; where the work
    item has no checklist, the validation report decides.
  - Its step W2 moves an item to a follow-up it has just split off. The move now
    names a section that must exist there. W2 gives the follow-up that section
    when it creates it, and otherwise passes the question back.
- Blocks: PP-1130, which makes `/refine-work-item` work with the sections a
  project's template has. Its sharpen step reads the listing of this item.
- Related: PP-1131, the same for `/create-work-item`, `/extract-work-items` and
  the completeness lens. It does not wait for this item.
- Coordinates with: PP-1134. The visualiser writes work items without the lock
  that the commands take, so a save of it at the moment of a tick or a move can
  still undo one. Neither item blocks the other, and the gap stays until PP-1134
  closes it.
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
  requests. The stress-test half does not wait for the changes of design in
  #391. It uses the existing `accelerator work update`. In the other half the
  command comes first, since the skill's evals quote its output; ticking and
  unticking make a usable first step, with the move after.
- State on 2027-01-01: the command is built to the second design (`work
  checklists`, `work update --checklists`) in pull request #391, which stays
  open and takes the third before it merges. Its handling of bytes, write order,
  undo, locks and links stays. The plan of this item is revised to the third
  design; its research describes the state before the first.
- `/stress-test-work-item`'s limits are in "Capturing Changes", step 2, of its
  `SKILL.md`; "Important Guidelines" 2 holds the rule on redesign. Its
  `allowed-tools` permit only `accelerator config` and `accelerator corpus
  frontmatter validate` today.
- `accelerator work update` (`cli/work-cli/src/update.rs`, rules in
  `cli/work/src/update.rs`) rewrites the frontmatter in its canonical form when
  a field changes, and carries the body through. A change of checklists never
  touches the frontmatter, so it has no part in it.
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
  heading, and none is named by a number. Five items have an Acceptance Criteria
  section without a box, and one
  has its boxes under Requirements. Two have boxes in nested lists (PP-84 and
  PP-97).

Decisions and details since the research. The Requirements agree with them:

- **Items by index, changed by `work checklists` (owner's decision,
  2027-01-01).** This replaces the JSON request file, the option of `work
  update`, and naming an item by a part of its text or by its listed entry. It
  brings nested items into the listing.
- **A heading index only where names run out (owner's decision, 2027-01-01).**
  It can change its meaning when a heading of the same name is added above,
  which the state code catches.
- **References in any letter case (owner's decision, 2027-01-01).** A section
  still has one printed name, in lower case. Spaces and punctuation are not
  turned into hyphens, so `Acceptance Criteria` is no reference.
- **What the state code covers (drafting decision).** Everything that decides
  what a reference means, in the whole work item, and everything the preview
  showed. The follow-up is left out: a target named by names alone cannot come
  to mean another section, and the command refuses one that is gone, doubled, or
  holds the text already. Only a target with a heading index can move on to a
  section of the same name.
- **Ticks before fields (drafting decision).** The two are separate calls now.
  An item that is ticked with its `status` still open is the safer state to stop
  in.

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
- **Further refusal.** The command also refuses a change after which the
  document would not read back as expected, such as an indented item that would
  nest under the one before it.
- **Line endings.** A follow-up that does not end in a newline gets one before
  the moved lines. The moved lines keep their own line endings. An added one is
  that of the follow-up's first line (owner's decision, 2027-01-01).
- **A process stopped between the two writes of a move** leaves the criterion in
  both items, never in neither: the follow-up is written first
  (`cli/work-adapters/src/retirement.rs:425` is the model for the undo).
- **Where the code goes.** What a section and a checklist are in `cli/corpus/`,
  reading them from Markdown in `cli/corpus-adapters/`, and the changes to them
  in `cli/work/`, through `document::markdown::events`
  (`cli/document/src/markdown.rs:59`). The commands stand in `cli/work-cli/`.

## Drafting Notes

- One item covers both skills, as the owner decided them together and PP-1109's
  last phase needs both.
- The owner fixed these points: list the sections with check boxes; name each in
  kebab case after its nearest heading; name an item by its index, and nested
  ones and headings of one name too; and change them through `work checklists`.
  The rest is drafted: the exact naming rule, the parent's name in front,
  indexes from 1, what is refused, a named target section, what the state code
  covers, and the word "checklist".
- "Checklist item" is always written in full, or as "item" where a work item
  cannot be meant.
- The file keeps its name after the change of title, since other documents link
  to it.
- Having `accelerator work` change the checklists, rather than the skill's Edit
  tool, follows the skill's existing rule that the CLI owns every field change,
  and makes the exact behaviour testable without a model.
- The refusals, the no-op and spacing rules and the all-or-nothing rule are
  drafting decisions.
- Putting `stress-test-work-item` under the benchmark guards is included because
  its evals change here and nothing else would flag a stale benchmark.
- One recorded run per eval follows the existing benchmarks of the work skills.

## References

- Related: PP-1109, PP-1088, PP-1092, PP-1103, PP-1130, PP-1131, PP-1134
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
