---
type: "pr-description"
id: "391"
title: "[PP-1115] List, tick and move checklist items by section from the CLI"
date: "2026-12-30T13:25:30+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1115"
parent: "work-item:PP-1115"
relates_to: ["work-item:PP-1109"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/391"
pr_number: 391
tags: ["work-cli", "work-items"]
revision: "297ae10edc48461aa7adad25f61ac614e26a4d81"
repository: "accelerator"
last_updated: "2027-01-01T21:39:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1115] List, tick and move checklist items by section from the CLI

**Do not merge: the maintainer reviews it with a deck and it merges only after an explicit yes.**

## Summary

`accelerator work checklists` lists the checklists of a work item, and ticks, unticks and moves their items, so these changes no longer need a hand edit. A checklist is any section with check boxes, and an item is named by its section and its index. No skill uses the commands yet: that is for two later pull requests of PP-1115, which stays open.

```
accelerator work checklists list   <item>
accelerator work checklists tick   <item> acceptance-criteria:3 checks/2:1.2
accelerator work checklists untick <item> acceptance-criteria:3
accelerator work checklists move   <item> acceptance-criteria:4 --to <other item> --section acceptance-criteria
```

## Changes

- **`list`** prints JSON: each section with check boxes, its headings, and every item with its index, box and text, nested ones included. `--section` limits it to one section.
- **A section** is named by its heading in kebab case, and is found in any letter case. Where several headings have that name, the one above goes in front, as in `release/checks`, or a number behind, as in `checks/2`. A name that fits several sections is refused with the reference of each.
- **An index** counts from 1 in each section. `1.2` is the second item inside the first.
- **`tick` and `untick`** change one byte for each named box, and no box around or inside it.
- **`move`** puts items, with every line they hold, at the end of a section of another work item. A line ending that it adds is that of the first line there. Only a top-level item can be moved. Both results are read back before the first write.
- **A call changes all its items or none.** An argument of the wrong shape exits 2 before a file is read.
- **`--if-unchanged <state>`** refuses a change, exit 4, when the checklists are not as they were listed. `list` prints the state, and so does each change, for the next one.
- **Fixed: `work update` accepts a bare file name.** It failed with `I/O error on ''`, and with `--push` only after the remote issue was updated.

**What the redesign deleted.** The first review of this pull request asked for simpler commands. These are gone: the JSON request file with its reader, the option `work update --checklists`, naming an item by a part of its text or by a listed entry, and the refusals that only those needed. In `cli/`, the redesign removes 6,700 lines and adds 3,552. The write order of a move, its undo and its locks (`item_changes.rs`) are as they were.

**What the last review shortened.** The pull request adds 7,040 lines in `cli/`, 1,451 fewer than before it: about 2,300 of the command, and the rest tests and pinned output. The last 83 went with two rules that the maintainer made simpler: a reference in another letter case was refused, and an added line ended as the heading of its section did. Each rule of a change is tested once, with the real Markdown reader. A refusal gives the cause and what to do, mostly in two sentences:

```
Error: E_CHECKLIST_ITEM_NO_BOX: `checks:3` of ./a.md has no box. Leave it out, or put `[ ]` after its list marker.
Error: E_CHECKLIST_ITEM_NOT_FOUND: ./a.md has no item `checks:9`. `accelerator work checklists list ./a.md` gives the reference of each.
Error: E_FOLLOW_UP_NOT_FOUND: ./b.md is not an existing file. Correct the path, or create the work item first.
```

**Read the final state, not the commits:** the history holds two earlier designs.

## Context

- Work item: `meta/work/PP-1115-tick-and-move-acceptance-criteria-and-lift-the-stress-test.md`
- Plan, with its decision log: `meta/plans/2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits.md`. Phase 2c is the redesign, and D64 to D82 are its decisions.
- Reviews: `meta/reviews/prs/391-review-3.md` is of this design, and records what was open and how it was decided.
- Validation: `meta/validations/2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits-validation.md`

## Testing

All on the final code, but where a line says otherwise.

- [x] `mise run fix` changes no file, and `mise run check` and the bare `mise run` exit 0
- [x] The five crates that change: 3,085 tests pass
- [x] A sweep with the built command over scratch copies of all 550 work items. All 4,776 boxes in 553 checklists, 11 of them nested, were ticked and unticked by their reference, written in mixed case: each first change was one byte, and the second restored the file, but for 23 boxes written `[X]`, which come back as `[x]`. Each of the 4,803 top-level items was moved to a follow-up, and only its lines changed place. Each reference listed its own section
- [x] Before the last two simplifications, which change neither the writes nor the locks: 300 moves killed at random moments: the item was never in neither file, no file was half written, and each move could be finished by following its message
- [x] On that code too: 15 rounds of 12 moves at once in opposite directions: all finished, and nothing was lost or doubled
- [x] On that code too: saves by a second program during a move, in the table below
- [x] 30 faults put into the code one at a time, 10 of them in the last two simplifications: 29 fail a test. The other changes the result only for an empty follow-up, which no move accepts
- [ ] This pull request's CI run

| 150 moves each, with a save of | Kept, and the move refused | Kept, and the move reported it | Not noticed |
|---|---|---|---|
| The source, as soon as the follow-up was written | 150 | 0 | 0 |
| The follow-up, as soon as it was written | 150 | 0 | 0 |
| An old copy of the source, over the finished move | 0 | 82: the item is in both files | 68: the item is in both files |
| An old copy of the follow-up, within 20 ms of its write | 7 | 95: the lines of the item are printed | 48: the item is in neither file |

The numbers change with the load of the machine.

## Notes for Reviewers

**Where to look first:** `reference_of` and `fitted_by` in `cli/corpus/src/checklists.rs`, `replace` and `read_back` in `cli/work/src/checklists.rs`, and `checklist_changes.rs` in `cli/work-cli/src/`, which locks, compares the state and writes.

**Known limits**

- The locks hold back other `accelerator` commands, not an editor or the visualiser. A save between a check and the write behind it is lost, and an old copy that is saved after the last look of a move can take the item away without a message. A tick does not look again before it writes. PP-1134 is about the visualiser.
- A move does not guard the follow-up by a state. A target such as `checks/2` can have become another section of that name.
- After an interrupted move the item is in both files. The next attempt says so, and the user deletes the copy. It is not noticed when the next attempt names another section.
- A change that would not read back as expected is refused with the section, not the item, at fault.
- The command does not set a parent's box from those of its nested items, and does not change fields or push in the same call.
- A read-only work item is changed all the same, and a second hard link is split from its file, as in `work update`. A symbolic link to a work item is refused.
- A process killed while it holds a lock can leave the lock directory. An empty one has to be removed by hand. This predates the change.
- Relative links and link definitions in a moved item are not adjusted.
