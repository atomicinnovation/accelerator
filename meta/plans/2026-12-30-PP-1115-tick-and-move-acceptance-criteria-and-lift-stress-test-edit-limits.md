---
type: "plan"
id: "2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits"
title: "Tick and Move Checklist Items, and Lift the Stress-Test Edit Limits Implementation Plan"
date: "2026-12-30T06:50:57+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "ready"
work_item_id: "work-item:PP-1115"
parent: "work-item:PP-1115"
derived_from: ["codebase-research:2026-12-30-PP-1115-work-item-criteria-and-stress-test-edits"]
tags: ["work-cli", "work-items", "skills", "evals"]
revision: "e5047fc899609488d0b8e8a5bd59c6aa770df24e"
repository: "accelerator"
last_updated: "2027-01-01T21:05:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Tick and Move Checklist Items, and Lift the Stress-Test Edit Limits Implementation Plan

## Overview

`accelerator work` learns to list the checklists of a work item, and to tick,
untick and move their items, each named by its section and its index. A
checklist is a section with check boxes, and is named in kebab case after its
nearest heading. `/update-work-item` offers those operations, and
`/stress-test-work-item` may change any part of the item it has examined except
the ID.

**This plan was changed twice after code was built, both times inside pull
request #391, which is not merged.** Phases 1 and 2 built the command for one
section, `## Acceptance Criteria`. On 2026-12-30 the user chose checklists by
section, and phases 2a and 2b turned the code to that. On 2027-01-01 the user
reviewed #391 and chose items by index, changed by `work checklists`: phase 2c
did that, and is the last phase of #391. Phases 1 to 2b stay
below as the record of what was built. Where they differ from "The command's
interface", "Refusals" and phase 2c, those three are right.

Two reviews of #391 changed the code again. The code blocks of phases 1 to 2b
show the first forms. The Decision Log has the current rules.

## Decisions

- **2026-12-30, coordinator (Q3): yes.** The CLI gains a read-only listing of an
  item's criteria. The skill needs it for an exact preview. When nothing would
  change, the skill runs no command that writes.
- **2026-12-30, coordinator (Q4): yes.** This item also corrects the `parent`
  rule in `/update-work-item`. The stress-test skill reuses that rule, and the
  frontmatter validator refuses the value it writes today.
- **2026-12-30, the user decided (Q2): yes.** Up to US$25 for all 19 evals. Stop
  and ask before passing it.

- **2026-12-30, coordinator (Q5): accept it.** When a field changes,
  `work update` rewrites the whole frontmatter in canonical form. The stress
  test accepts that and warns when comments would be lost.
- **2026-12-30, coordinator (Q6): yes.** Criterion 9, now 12, names its
  condition, that the writes can be undone. The Requirements name the case in
  which they cannot.

The questions are in
`~/.local/share/accelerator/coordinator/skill-design/work-item-edits-questions.md`.

**2026-12-30, the user decided (D49 of the coordinator's list):** "On PP-1115,
since work items use templates, we can't assume there will always be acceptance
criteria. Instead the CLI should list sections with check boxes and identify
them by a kebab case name based on their nearest heading, allowing them to be
listed and checked based on that reference. This makes it generalised."

**2026-12-30, the user approved this design (D51 of the coordinator's list):** the
commands `work checklists <path> [--section <ref>]` and `work update
--checklists`, a section named by its nearest heading in kebab case, and the
words "section", "checklist" and "checklist item".

**2027-01-01, the user changed this design in the review of #391:** "Why do we
need a json file for changes? Can't we reference checkboxes by index?"; "Why do
we overload `work update` rather than allowing `work checklists` make the
modification?"; "Could we use an index reference for duplicated headings as
well, e.g., `checks/0` and `checks/1`?"; "Could we reference nested items if we
use indexes, as something like 1.2, 1.3?". The user then said yes to `work
checklists list`, `tick`, `untick` and `move`, with indexes from 1, nested items,
a heading index, and a state code with `--if-unchanged`. D64 to D73 record it,
and D74 to D76 what the review of this plan made simpler or safer.

What this plan added to both designs is in the Decision Log, from D34 on.

## Current State Analysis

The research document (see References) has the detail. What shapes the plan:

- `try_run` (`cli/work-cli/src/update.rs:441`) locks the file, edits the
  frontmatter tree, renders it over the unchanged body and writes once. It
  re-serialises the frontmatter on every call, so a tick must not go through
  `document::render` unless a field changed.
- `document::markdown::events` (`cli/document/src/markdown.rs:59`) gives byte
  ranges for headings, items, boxes, nested lists and code blocks. No other type
  here holds an item's position.
- `work` may import only std, `kernel::Error`, `corpus` and `tracker`
  (`cli/pup.ron:168`), so reading Markdown belongs in an adapter crate.
- `apply_retirement` (`cli/work-adapters/src/retirement.rs:425`) is the model
  for changing several files, and `Faulty` in its tests (`:114`) for failing the
  nth write.
- `/update-work-item` is digest-guarded: any edit to its `SKILL.md` or
  `evals.json` fails `test:unit:tasks` until an eval is run again.
  `/stress-test-work-item` is not guarded yet, but a new eval without a recorded
  run fails `test_evals_structure.py`.

Checked for this plan with pulldown-cmark 0.13.6 and the installed CLI:

- An item's range starts at its line, indentation included. It ends after the
  blank lines that follow it. Its box's range is exactly the three characters.
- `accelerator work update 0001.md`, a file name without a directory, fails with
  `I/O error on ''`, because the store is opened at an empty path. `./0001.md`
  works. With `--push`, the remote would be updated before that failure. Opening
  the store at `.` does not cure it: `store::ensure_contained` also takes the
  parent of the path itself, which is empty.
- A store that writes to a symlinked file inside its root replaces the link with
  a regular file. An undo would put the content back, not the link, so a
  criteria request refuses such a link (D20). A field change alone still
  replaces it, as before.
- `- [ ]` with nothing after it is a criterion with a box and an empty text.
- `  - b` straight after `- a` is read as nested in `a`. A line `- b` inside an
  HTML comment is not an item.
- `work id canonicalise` prints the ID without quotes. It returns
  `work-item:PP-1109` unchanged, so a prefix has to be removed before the call
  and not doubled after it. Under `{tracker}` a bare `1109` comes back as it is.

Checked again for the change of design, on 2026-12-30:

- 484 of the 521 work items have boxes, in 524 sections: 477 at level 2, 47 at
  level 3. Eight items have several checklists. In seven of them every box
  stands under a level-3 heading below Acceptance Criteria, so
  `acceptance-criteria` itself is not listed there. One item has its only boxes
  under Requirements.
- The code that knows one section is `CriteriaSection`, `EditedItem` and
  `Outline::section`. The rules for text, box, blank lines and line endings do
  not depend on it, and `item_changes.rs` handles whole files only.
- `work-adapters` may not depend on `corpus-adapters` (`crate_dependencies.py`),
  but its tests may, and `work-cli` depends on both.
- Today's reader joins the words of a setext heading over two lines, and `None`
  from it means both "no section" and "frontmatter never closes".

## Desired End State

- `accelerator work checklists list <path>` lists every section with check
  boxes, with its reference and every item, nested ones included, and a state
  code. It writes nothing. `--section` limits it to one.
- `tick`, `untick` and `move` beside it change the items named by
  `<section>:<index>`, all or none, and with `--if-unchanged` only when the
  checklists are as they were listed.
- `accelerator work update` changes fields only.
- None of them needs a section of any particular name.
- `/update-work-item` previews and applies those operations, and writes `parent`
  as `work-item:<canonical ID>`.
- `/stress-test-work-item` applies whatever the conversation agreed, `id`
  excepted.
- Both skills have recorded passing evals, the documentation and changelog say
  what they do, and the bare `mise run` exits 0.

Every acceptance criterion of PP-1115 is mapped to a phase under "Testing
Strategy".

## What We're NOT Doing

- A command for the check boxes of plans, validations or other documents.
- Creating or renaming a section, moving an item between two sections of one
  work item, or moving a nested item by itself.
- Setting a parent's box from those of its nested items, or the reverse.
- Rewording, adding or deleting checklist items through `/update-work-item`, or
  editing other body sections with it.
- Creating the follow-up item, linking the two items, or changing `status` when
  boxes are ticked.
- Other places that expect acceptance criteria. See "The rule for done" below.
- One call that changes checklists and fields, or pushes the change.
- An "all" form or a text match in the command. The skill passes the items the
  user saw, so one added after the preview is never ticked unseen.
- A state code for the follow-up of a move (D71).
- A recovery directory for moves. Every line of both files is on disk at each
  point of a move, also when neither file was ever committed.
- Changing `/refine-work-item`, `/review-work-item`, `.claude/skills/` or
  PP-1109. `/refine-work-item` (`SKILL.md:516`) also writes a bare `parent` and
  calls that "same as `/update-work-item`". Correcting it needs a paid run of
  its own evals, so it is for a follow-up item.
- Changing ID retirement. Its undo skips the write that failed, so it does not
  handle `NotDurable`. That too is for a follow-up item.
- A permanent test that each eval has a run under the current text. Later edits
  re-run only the evals they affect, so such a test would fail wrongly. A
  one-off command checks it here.

## Implementation Approach

### Phases, order and landing

| Phase | Needs | Paid runs | Pull request |
|---|---|---|---|
| 1. List, tick and untick in the CLI (built) | nothing | no | #391 |
| 2. Move in the CLI (built) | 1 | no | #391 |
| 2a. Read sections, list checklists (built) | 2 | no | #391 |
| 2b. Tick, untick and move by section (built) | 2a | no | #391 |
| 2c. Items by index, changed by `work checklists` (built) | 2b | no | #391, then it waits for the user's yes |
| 3. `/update-work-item` | 2c, and 4 for one sentence | 8 evals | its own, with its runs |
| 4. `/stress-test-work-item` | nothing | 11 evals | its own, with its runs |

- Phase 4 does not wait for 2c or 3, and lands before phase 3 or with it: the
  text of phase 3 sends a user to `/stress-test-work-item` to add a missing
  heading, which it can do only after phase 4.
- **2c stays in #391.** Merging the second design would publish a request format
  and an option that the next pull request removes. Push once, when the phase is
  green: a pull request occupies three macOS runners on every push.
- The commits of the earlier designs are not taken back. Most of their rules,
  the reader, the two-file write, the locks and the undo stay as they are.
- 3 and 4 share `CHANGELOG.md`, `which-skill.md`, `work-items.md`,
  `meta-directory.mdx` and `test_work_skill_eval_contract.py`, in different
  lines. The second to land rebases, which does not make its runs stale.
- Phase 4 and PP-1088 edit the same `SKILL.md`. The second to land rebases and
  re-runs the evals it affects.
- The texts of phases 3 and 4 exist on the first design, two designs ago, in two
  changes that are in no pull request: `qoykkqpt` (phase 3, finished) and
  `prvtkqux` above it (phase 4, not reviewed). Take the files under `skills/`
  with `jj restore --from <change> <paths>`. Of the files that both phases
  share, take only the lines of the phase, from `jj diff -r <change>`. A rebase
  would bring their old copy of this plan. Abandon both changes when phase 4 has
  landed.

### Landing under the digest guards

A guard compares a hash of `SKILL.md` and `evals.json` with the one recorded in
`benchmark.json`.

- Phases 1 to 2c change neither file of any skill, so CI is green without a run.
- **Phases 3 and 4 never land in parts.** `SKILL.md`, `evals.json`,
  `benchmark.json`, the guard lists and the documentation go in one commit.
  Until the runs are recorded, `test:unit:tasks` is red. That state stays on the
  author's machine: the first push already has the runs, so no CI run is spent
  on a known failure.
- The text is reviewed before the runs, from the local diff. After them,
  `SKILL.md` and `evals.json` are frozen. A later change to either, from review
  or from a rebase over another change to that skill, needs every new or changed
  eval of the phase again, at US$6 to US$8. Collect such changes and make them
  once.
- Were the money to run out, phases 1 to 2c still land and are usable by hand.

### The command's interface

```
accelerator work checklists list   <path> [--section <reference>]
accelerator work checklists tick   <path> <item>… [--if-unchanged <code>]
accelerator work checklists untick <path> <item>… [--if-unchanged <code>]
accelerator work checklists move   <path> <item>… --to <path> --section <reference> [--if-unchanged <code>]
```

`list` prints a JSON object, with one line for each item:

```json
{"state": "9c1f02ab", "checklists": [
  {"section": "acceptance-criteria", "headings": ["PP-7: Search", "Acceptance Criteria"], "items": [
    {"index": "1", "box": "unticked", "text": "Given `a`, when \"b\", then $c"},
    {"index": "1.1", "box": "ticked", "text": "Also without a match"},
    {"index": "2", "box": null, "text": "An item without a box"}
  ]},
  {"section": "checks/2", "headings": ["PP-7: Search", "Checks"], "items": [
    {"index": "1", "box": null, "text": "Before the release"},
    {"index": "1.1", "box": "unticked", "text": "The changelog has an entry"}
  ]}
]}
```

- `headings` holds the texts as a reader sees them, so that a caller can speak
  of "Acceptance Criteria" and find what lies below a heading.
- `section` is the shortest reference, also when `--section` was given a longer
  one. It is `null` for a section that no reference names alone.
- Items stand in document order, each before those nested in it.
- `state` is the same with and without `--section`. Phase 2c, part 6, says what
  it covers.
- Without a checklist, `checklists` is `[]`. With `--section` it holds that one
  section, whose `items` can be `[]` or all without a box.

`tick`, `untick` and `move` print the state code that `<path>` has afterwards,
on one line.

**The grammar of a reference**

```
item      = section ":" index
section   = part *( "/" part )
part      = name / number
name      = 1*( letter / digit / combining accent / "-" )
index     = number *( "." number )
number    = nonzero-digit *digit
```

| Written | Means |
|---|---|
| `acceptance-criteria:3` | The third top-level item of that section |
| `acceptance-criteria:3.1.2` | The second item in the first item in it |
| `release/before-merge:1` | The first of `Before merge` below `Release` |
| `checks/2:1.2` | The second item in the first, of the second of several `Checks` |
| `release/checks/1:4` | The fourth of the first of several `Checks` below a `Release` |

**It has one meaning only.**

1. *The text splits in one way.* A name keeps letters, digits, combining accents
   and hyphens, so it holds no `:`, `/` or `.`. The last `:` ends the section,
   each `/` ends a part, and each `.` ends a number.
2. *An index names one item at most.* Its first number counts the top-level
   items of one section, and each later one the items directly inside the item
   before it. Every item has one place at each level, so it has one index, and
   two items have two. Leading zeros are refused, so an index is written in one
   way.
3. *A section names one section, or is refused.* A last part that is a number
   has two readings: the name of a heading such as `### 2`, and the place among
   the sections that the names before it fit, when these are several. Both are
   always taken together. One section in all is the answer; more than one is
   `E_SECTION_AMBIGUOUS`. A number in any other place is a name.
4. *What the listing prints is accepted.* It prints a reference only when rule 3
   answers it with that section. So two sections never have one reference, and
   each printed one names its section until the headings change.
5. *Every section with a name has a reference, but for a clash.* Any end of its
   path, alone or with a number, can be it. None is left only when each fits
   another section too, which takes a heading named by a number. No heading in
   `meta/work/` is one.

Only an item without a colon or with a bad index, and a section with an empty
part, are of the wrong shape and exit 2. Any other text is looked up in lower
case, so `Acceptance-Criteria:3` names the same item as `acceptance-criteria:3`.
`'Acceptance Criteria:3'`, with a space, is answered with the references that
the work item has.

No part of a reference or a state code means anything to zsh or bash, and no
item's text stands on a command line. No name begins with a hyphen, so none is
taken for an option. So nothing here has to be quoted or copied into a file.

An index counts as Markdown reads the lists. It is not the number written in an
ordered list, which can begin at any number. Phase 2c, part 3, has a table of
what each form of nesting gets.

### Refusals

All print `Error: …` on stderr, name the work item and the cause, and write
nothing, except where the last rows say otherwise. Checked in this order: the
shape of the arguments; the paths of the files; the state code; each item in the
order of the arguments; the target. The first at fault is reported. Each message
ends with its remedy, as those of `work rekey` do.

| Code | Exit | When | Remedy in the message |
|---|---|---|---|
| none, from clap | 2 | An item, a section or an option of the wrong shape, or none | What an item looks like, and `--help` |
| `E_FOLLOW_UP_NOT_FOUND` | 1 | `--to` is not an existing file, or is no work item, as it has no frontmatter that can be read | Correct the path, or create the work item first. No frontmatter: correct that, or name another file |
| `E_FOLLOW_UP_IS_SOURCE` | 1 | The two paths name one file, however they are spelt | Name another item |
| `E_ITEM_IS_LINK` | 1 | A work item is named by a symbolic link to its file | Name the file it leads to |
| `E_CHECKLISTS_CHANGED` | 4 | The state code is another one than that of `--if-unchanged` | List again, and check what each reference names. The code of now is not given, as it would pass without a look |
| `E_SECTION_NOT_FOUND` | 1 | The work item has no section of that reference | Lists those it has. For a move's target also: no section is created |
| `E_SECTION_AMBIGUOUS` | 1 | Several sections fit; each is listed with its line and the reference that names it alone | Use that reference. A section without one has none until it is renamed |
| `E_CHECKLIST_ITEM_NOT_FOUND` | 1 | The section, or the item around it, has no item at that index | `work checklists list`, which gives the reference of each |
| `E_CHECKLIST_ITEM_NO_BOX` | 1 | An item to tick or untick has no box | Leave it out, or give it a box |
| `E_CHECKLIST_ITEM_NESTED` | 1 | An item to move is nested in another | Move the item around it, by its reference, or edit the file |
| `E_CHECKLIST_ITEM_DUPLICATE` | 4 | The target section already holds the text of an item to move | See "Order of writes" in phase 2 |
| `E_CHECKLIST_ITEM_MISPLACED` | 1 | The changed text would not read back as the expected sections and items | Names the file and the first section that would read differently, and the likely causes: an indented item, an open code fence, no blank line before a line such as `---` |
| `E_MOVE_UNDONE` | 1 | A write failed; both files were put back | Correct the cause named, and run it again |
| `E_SOURCE_CHANGED` | 4 | Another program changed or removed the source since it was read; its save is kept, and the follow-up is as it was | List the checklists, and run it again |
| `E_FOLLOW_UP_CHANGED` | 4 | Another program changed or removed the follow-up since it was read or written; the move did not change the source | Delete any copy from the follow-up, then run it again |
| `E_MOVE_RESTORE_INCOMPLETE` | 4 | A write failed and a file could not be put back | See "Undo" in phase 2 |
| `E_MOVE_SAVED_OVER` | 4 | Another program saved over a finished move; both files are left so | The lines of each missing item, to be put back by hand |

`list` gives the two section refusals too, for `--section`. Exit 4 is the code of
`exit_codes.rs` for a run that waits for a person, which collisions, stale
previews and incomplete restores already use.

A file with a carriage return that no line feed follows is refused with exit 1,
a plain message and its line, by the listing too. An unreadable file and
frontmatter that never closes have a plain message as well. A follow-up whose
frontmatter is missing or broken is `E_FOLLOW_UP_NOT_FOUND`: a move must not
write into a file that is not a work item.

One failure of a single-file write is not a refusal: `… was replaced but may not
survive a crash`. The change is in place, the message says so, and no state code
is printed.

### The rule for done

"Done when all acceptance criteria are ticked" must hold with any template. No
code decides `done` from boxes: neither `work update`, the lists, the sync nor
the visualiser reads them. The places that rely on the section, all found by a
search of `skills/`, `agents/`, `.claude/skills/`, `templates/`, `docs-site/`
and `cli/`:

| Place | What it assumes | Change |
|---|---|---|
| `cli/work*`, `/update-work-item`, its pages and changelog | One section of that name | Here, phases 2a to 3 |
| `/stress-test-work-item`, "Capturing Changes" | Edits in four named sections only | Here, phase 4 |
| `.claude/skills/advance-work-item/reference/steps.md`, W11 | `done` when every criterion is met; vacuous without the section | PP-1109 |
| The same file, W2 | A criterion moves to a new follow-up; the target section must now exist | PP-1109 |
| `/refine-work-item`, decompose | Finds its place by the text `## Acceptance Criteria`, and stops without it | PP-1130 |
| `/refine-work-item`, sharpen | Edits only that section | PP-1130 |
| `/create-work-item`, `/extract-work-items` | Always draft acceptance criteria | PP-1131 |
| Completeness lens and the review's output format | Report a missing section as a fault | PP-1131 |
| Other lenses, `conduct-spike`, `case-study.md`, `plan-a-feature.mdx` | Name the section as an example | None: they read oddly, but nothing fails |

The rule that PP-1109 is given: every item with a box, nested ones included, in each checklist that
states what must be true of the finished work, is ticked. A checklist of steps,
such as one for the release, does not count unless the user says so. A work item
without a checklist is judged by its validation report.

---

## Phase 1: List, tick and untick in the CLI

*Built on the first design, and replaced where phases 2a and 2b say so. The
boxes below record what was checked then.*

### Overview

The `work` crate gains the rules, `work-adapters` reads them from Markdown, and
`work-cli` exposes the listing and `--criteria` with `tick` and `untick`. No
skill changes and no eval run.

### Changes Required

Each numbered part is one or more red-green-refactor cycles and one commit.
Write the listed tests first and see them fail for the expected reason.

#### 1. The criteria rules

**File**: `cli/work/src/criteria.rs` (new), `cli/work/src/lib.rs`

```rust
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum BoxState {
    Ticked,
    Unticked,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct TickBox {
    pub state: BoxState,
    pub state_offset: usize,
}

/// `span` covers whole lines and leaves out the blank lines that follow.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Criterion {
    pub text: String,
    pub tick_box: Option<TickBox>,
    pub span: Range<usize>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CriteriaSection {
    pub span: Range<usize>,
    pub criteria: Vec<Criterion>,
}

pub trait CriteriaReader {
    /// `None` when the document has no Acceptance Criteria section.
    fn read(&self, document: &str) -> Option<CriteriaSection>;
}

pub enum CriterionReference {
    Number(usize),
    Matching(String),
    Previewed { number: usize, text: String, state: Option<BoxState> },
}

pub struct CriteriaRequest {
    pub ticks: Vec<CriterionReference>,
    pub unticks: Vec<CriterionReference>,
}

pub enum ItemRole {
    Source,
    FollowUp,
}

pub struct NumberedCriterion {
    pub number: usize,
    pub text: String,
    pub state: Option<BoxState>,
}

pub enum CriteriaRefusal {
    SectionMissing { item: ItemRole },
    NotFound { reference: CriterionReference },
    Ambiguous { matching: String, candidates: Vec<NumberedCriterion> },
    Changed { previewed: NumberedCriterion, now: Option<NumberedCriterion> },
    Conflict { criterion: NumberedCriterion },
    NoBox { criterion: NumberedCriterion },
    Misplaced { item: ItemRole, criterion: Option<NumberedCriterion> },
}

pub fn change_criteria(
    document: &str,
    request: &CriteriaRequest,
    reader: &dyn CriteriaReader,
) -> Result<String, CriteriaRefusal>;
```

- A criterion's number is its position from 1. `CriteriaRefusal` names the item
  by its role, and `work-cli` turns the role into a file name.
- `normalised(text)` turns each run of spaces, tabs and line breaks into one
  space and trims the ends. It leaves a non-breaking space alone, so it does not
  use `split_whitespace`. Both sides of every match go through it.
- A previewed reference resolves to the one criterion with that text, whatever
  its number is by then. Where several have it, it is the one still at the
  previewed number. Otherwise, or when the box differs, it is
  `CriteriaRefusal::Changed`.
- All references resolve against the document as it was given, before any edit.
- Naming a criterion twice for the same operation is the same as naming it once.
- Ticking writes `x` and unticking writes a space at `state_offset`. A mark
  already in the wanted state is left alone, so `[X]` stays `[X]`.
- After the edit, the document is read again. The texts and boxes must be the
  expected ones, and the section must end where it did, moved by the length of
  the edit. The source of every criterion's `span` must also be what it was, the
  changed box apart. That catches text after a nested list, which a criterion's
  text does not include. Otherwise the result is `CriteriaRefusal::Misplaced`.

**Tests first** (unit tests in the module, with a hand-built reader): each way
of naming; a part that spans a wrapped line; a part that differs in case only;
none and several matches, with the numbers listed; number 0 and one past the
end; a previewed text that moved down; two equal texts with the previewed number
still right, and with it wrong; a box changed since; tick and untick of one
criterion; no box, for tick and untick; no-ops alone and mixed; the read-back
mismatch, with a reader that answers differently the second time.

#### 2. Reading criteria from Markdown

**File**: `cli/work-adapters/src/criteria.rs` (new),
`cli/work-adapters/src/lib.rs`

`MarkdownCriteria` implements `CriteriaReader` over `document::split` and
`document::markdown::events`, with every offset counted from the start of the
whole document.

- The section opens at the first level-2 heading outside any list or quotation
  whose text is `Acceptance Criteria`, and ends at the next such heading of
  level 1 or 2, or at the end of the file.
- A criterion is an item at the first level of a list that is not itself inside
  a list or quotation. Numbering runs on across lists and subheadings.
- `span` drops the trailing blank lines that the parser includes.
- The text runs from after the marker and the box to the first nested list or
  code block, or to the end of `span`. It is taken from the source, so
  backticks and emphasis stay in it.
- Only a box of the item itself counts, not one in a nested list.
- The parser gets the body with a final newline, added when it has none, and the
  ranges are cut back to the real length. Without it, a `- [ ]` that ends the
  file reads as an item without a box.
- A document whose frontmatter never closes has no section. Both commands check
  the frontmatter first and report that instead.

**Tests first** (`cli/work-adapters/tests/criteria.rs`): two subheadings;
ticked, unticked, `[X]`, `[ ]x` without a space, `[ ]` with no text; wrapped
lines; a nested list with boxes; an indented and an unindented fence holding `-
[ ] example`; an item in an HTML comment; ordered, `*` and `+` markers; an
indented item; CRLF; no final newline; prose only; heading only; no section; a
heading inside a fence; `### Acceptance Criteria`; a document without
frontmatter; the section last in the file; `- [ ]` as the last bytes of a file.
One more test ticks and then unticks through `change_criteria` and compares
every byte.

#### 3. The listing

**File**: `cli/work-cli/src/criteria.rs` (new), `cli.rs`, `main.rs`

Add `Command::Criteria { path }`: "List a work item's acceptance criteria as
JSON, each with its number, text and box. Read-only". Like `show`, it needs no
configuration and is not refused during a re-key. It takes no lock. A section
without criteria prints `[]` and exits 0; a missing section exits 1.

**Tests first** (`cli/work-cli/tests/cli_criteria.rs`): the JSON for the mixed
item of criterion 1 of PP-1115; frontmatter that never closes; texts holding
backticks, `$`, quotes and backslashes survive a JSON round trip; `[]`; the
missing section; a missing file; the file and its directory are unchanged after
the call. Add `["criteria"]` to `SUBCOMMANDS` in `cli_surface.rs`.

#### 4. The request file and `--criteria`

**File**: `cli/work-cli/src/criteria_request.rs` (new), `cli.rs`, `update.rs`,
`exit_codes.rs`

- `criteria_request::read(path)` follows `batch_manifest::read` and refuses
  unknown keys, both of `number` and `matching`, `text` without `number` and
  `box`, a number below 1 and a `matching` without a visible character. It tells
  a missing `box` from `"box": null`. It runs before the lock is taken.
- `UpdateArgs` gains `criteria: Option<PathBuf>` with `conflicts_with = "push"`,
  and `criteria` joins the conflict list of `--accept-rewrite`, and that of the
  test `accepting_a_rewrite_refuses_every_edit_beside_it`. First replace the
  four full `UpdateArgs` literals in the tests of `update.rs` with
  `pushing_nothing_else`, so that only `update_args` gains the field.
- A function `criteria_refusal(refusal, source, follow_up) -> Refusal` gives
  each refusal its message and exit code, and is used through `map_err`. It
  returns `TryRunError::Refused`, because the `String` route always exits 1. The
  doc comment of `RunOutcome::Refused`, which names the identity run only, is
  corrected.
- `run` turns a path without a directory into `./<name>` before anything uses
  it, through a function in the shared module below. The lock, the read, the
  push and the write then all use the same path, which corrects the failure on a
  bare file name. The same goes for `to`.
- `sync_author.rs` already has private `work_dir_of` and `store_beside`, which
  open a store at the file's directory. Move them to a small shared module of
  `work-cli`, with the function above, and use them for every write in
  `update.rs`.
- In `try_run`, extract the field edits into
  `apply_fields(&mut Mapping, &UpdateArgs, String)` first, as a refactoring with the existing tests green.
  The mapping check stays in the caller, and `--push` still reads its three
  fields after the edits. `try_run` is close to clippy's limit of 100 lines, so
  it keeps the key checks and the choice of path, and what follows moves to
  `update_item`:

```rust
let fields_before = yaml.clone();
apply_fields(mapping_of(&mut yaml)?, args, split.frontmatter)?;
let Some(request) = request else {
    let rendered = document::render(Some(&content), &yaml)?;
    return match pushed_fields(&yaml, args) {
        Some(fields) => push_update(
            start, config, registry, fields, &rendered, path,
        ),
        None => write(path, &rendered),
    };
};
let edited = change_criteria(&content, request, &MarkdownCriteria)
    .map_err(|refusal| criteria_refusal(&refusal, path, None))?;
let changed = if yaml == fields_before {
    edited
} else {
    document::render(Some(&edited), &yaml)?
};
if changed != content {
    write(path, &changed)?;
}
```

A call without `--criteria` keeps today's behaviour, the normalising no-op
included, because `add_tag_duplicate_is_a_no_op` fixes it. With `--criteria`,
the frontmatter keeps its bytes unless a field changed, and nothing is written
when nothing changed.

**Tests first** (`cli/work-cli/tests/cli_update_criteria.rs`):

- A tick by number on an item with unquoted and commented frontmatter changes
  one byte of the file; the untick restores it.
- Several ticks with `--set status=done`; the same with one bad reference, and
  with a bad `--set` key, leave the file as it was.
- All named with some ticked; only no-ops, comparing bytes and the modification
  time.
- Each refusal so far, checking the exit code, the code word, the item's name
  and the unchanged file.
- A criterion added above the previewed one, and a change to another section,
  since the listing: the operation succeeds.
- The listing's own output, pasted into a request, ticks the right criterion
  when the text holds backticks, `$(…)` and both kinds of quote.
- With a tag or a list value that is already there, a tick still changes one
  byte.
- `--push` and `--accept-rewrite` with `--criteria` are usage errors.

In `cli_update.rs`: a field change to a bare file name in the working directory
is written. In the unit tests of `update.rs`: the path function on a bare name,
a relative and an absolute path, and that `run` applies it before the choice
between a push and a plain write.

Two causes at once, in a table of cases: a bad `--set` key and an unknown
criterion; an unknown criterion and one without a box; a tick and an untick of
one criterion without a box. Each reports the first of the refusal table.

#### 5. Pinned surfaces and changelog

- Run `mise run public-api:update` and read the diff of
  `cli/work/tests/fixtures/public-api.txt`: only `work::criteria` is new.
- Update `cli/work-cli/tests/fixtures/cli_surface.golden` by hand and read it as
  a user would.
- In `cli/work-cli/src/exit_codes.rs`, add the refusals and their codes, and add
  `criteria` to the commands that never read the ID scheme.
- The help of `--criteria` shows the request's keys, the three ways to name a
  criterion, that entries come from `work criteria`, and the conflict with
  `--push`, as `create-batch --manifest` documents its format. The summary of
  `update` no longer says that it edits frontmatter only.
- `CHANGELOG.md`, Unreleased, `### Added`: `work criteria <path>` lists
  criteria, and `work update --criteria <file>` ticks and unticks them, with the
  refusal behaviour in one sentence. `### Fixed`: `work update` accepts a bare
  file name.

Each of these goes in the commit of the part that needs it.

### Success Criteria

#### Automated Verification

- [x] The rules pass: `mise run test:unit:cli --filter 'package(=work) and test(criteria)'`
- [x] The reader passes: `mise run test:unit:cli --filter 'package(=work-adapters) and binary(=criteria)'`
- [x] The command passes: `mise run test:unit:cli --filter 'package(=accelerator-work)'`
- [x] Formatting and clippy pass: `mise run cli:check`
- [x] The layering holds: `mise run pup:check`
- [x] The public API matches its snapshot: `mise run public-api:check`
- [x] The full run exits 0: `mise run`

#### Manual Verification

- [x] On a scratch copy of PP-1115's file, `work criteria` gives 19 criteria
      whose numbers and texts match the file read by eye.
- [x] Over scratch copies of all of `meta/work/`, listing fails only for items
      without the section, and ticking then unticking a first unticked criterion
      leaves each file identical.
- [x] Each refusal message says what to do without reading the source.

---

## Phase 2: Move in the CLI

*Built on the first design. "Changing two files together", with its order of
writes and its undo, stays in force.*

### Overview

`move` joins the request. Two files change together or not at all. No skill
changes and no eval run.

### Changes Required

#### 1. The rules of a move

**File**: `cli/work/src/criteria.rs`

```rust
pub struct ItemDocuments {
    pub source: String,
    pub follow_up: String,
}

pub struct MoveRequest {
    pub moves: Vec<CriterionReference>,
    pub changes: CriteriaRequest,
}

pub fn move_criteria(
    before: &ItemDocuments,
    request: &MoveRequest,
    reader: &dyn CriteriaReader,
) -> Result<ItemDocuments, CriteriaRefusal>;
```

`CriteriaRequest` stays as phase 1 left it, so `change_criteria` can never be
given a move it would have to drop. The ticks and unticks in `changes` apply to
the source. `CriteriaRefusal` gains `MovedTwice` for two moved criteria with one
text, and `AlreadyHeld { criteria }`, which says of each whether the follow-up's
copy is the same in every line and in its box. A final newline that only one of
them has does not count as a difference.

**Taking out of the source.** Remove the criterion's `span`, last criterion
first. When the line before and the line after are both blank, remove the one
after. Nothing else changes, so the heading stays.

**Putting into the follow-up.** Moved criteria go in the order they had in the
source, each with its own lines and line endings.

| The follow-up's section | Result |
|---|---|
| Has criteria | The lines follow the last criterion's `span` directly |
| Has none, and a heading follows | Content, one blank line, the lines, then the blank lines that were there; one is added if there was none |
| Has none, and the file ends | Content, one blank line, the lines, end of file |

"Content" is the heading, or the heading and its prose. When the line before the
insertion has no line ending, or the moved block has none, one is added in the
style of the follow-up's first line.

**Reading back.** Both results are read again. The source must hold its old
criteria without the moved ones, and the follow-up its old ones and then the
moved ones, with the same texts and boxes. The source of each criterion's `span`
must be what it was, apart from ticks made by the request and an added final
newline, and each section must end where it did, moved by the length of the
edit. Otherwise the move is refused as misplaced. This catches an indented
criterion that would nest under the one before it, and an unclosed fence.

**Tests first**: unit tests for conflicts and duplicates, then in
`cli/work-adapters/tests/criteria.rs`, comparing whole files:

- continuation lines and a nested list; no box; a follow-up with and without
  subheadings;
- the blank-line rule for a first, middle, last and only criterion, in tight and
  loose lists; two neighbours of a loose list moved together; two blank lines on
  one side;
- each row of the table above, with none, one and two blank lines before the
  next heading;
- 4 and 2 named in that order; 2 moved and 3 ticked;
- a follow-up without a final newline; a last criterion without one, moved into
  the middle of a file; CRLF on either side;
- an indented criterion that would nest; an ordered `3.` after a `-` list;
  indented prose after `1. a` that a moved criterion with a nested list would
  take in;
- a move and a tick of one criterion, also when the tick is a no-op; two moved
  criteria with one text; a text the follow-up holds with another
  box, with other nested lines, exactly, and exactly but for a final newline.

#### 2. Changing two files together

**File**: `cli/work-adapters/src/item_changes.rs` (new)

```rust
pub struct ItemChange<'a> {
    pub path: &'a Path,
    pub original: &'a str,
    pub content: &'a str,
}

pub struct Move<'a> {
    pub source: ItemChange<'a>,
    pub follow_up: ItemChange<'a>,
}

pub enum FoundOnDisk {
    NewContent,
    OriginalNotDurable,
    SomethingElse,
    Missing,
    Unreadable,
}

pub struct Unrestored {
    pub path: PathBuf,
    pub found: FoundOnDisk,
}

pub enum MoveFailure {
    RolledBack { cause: StoreError },
    RestoreIncomplete { cause: StoreError, unrestored: Vec<Unrestored> },
}

/// Locks both paths in the order of their canonical forms, so two holders
/// never wait on each other.
pub fn lock_both(
    source: &Path,
    follow_up: &Path,
    locks: &dyn ExclusiveLock,
) -> Result<[HeldLock; 2], StoreError>;

pub fn write_move(
    change: &Move<'_>,
    reader: &dyn FileReader,
    writer: &dyn AtomicWrite,
) -> Result<(), MoveFailure>;
```

`write_move` fixes the order itself, so no caller can swap the two writes. It
stays apart from `retirement.rs`, which carries on past a file it could not
restore. Here that could lose the criterion.

**Order of writes: the follow-up first, then the source.** The source's write
also carries its ticks and field changes.

| Stopped | On disk | What the user does |
|---|---|---|
| Before the first write | Both as they were | Runs it again |
| Between the two writes | The criterion is in both files; no tick or field change is made | A new attempt is refused with `E_CRITERION_DUPLICATE`, which says what to do |
| After the second write | Both changed | Nothing |

The other order could lose the criterion, so it is never used.

**The message of `E_CRITERION_DUPLICATE`** depends on what the follow-up holds:

- The same lines and box: an interrupted move can be the cause. If it is, delete
  that copy from the follow-up and run the move again.
- The same text with other nested lines or another box: the two differ, so
  compare and merge them by hand. It never advises a deletion, because the
  difference may exist nowhere else.
- Two moved criteria with one text: name both numbers; move one of them.

No message suggests a restore from VCS. That would lose uncommitted edits, and a
new draft may not be in VCS at all.

**Undo.** When a write returns an error, go back over the changes in reverse,
the failed one first:

1. Read the file. If it holds its original, it needs nothing.
2. If it holds the new content, write the original and read it once more. It is
   restored when the write succeeded and it holds the original. The failed write
   itself can need this, because `StoreError::NotDurable` means the new content
   is in place. An undo that is itself `NotDurable` does not count: after a
   power cut the source could come back without the criterion.
3. If it holds anything else, is gone or cannot be read, leave it: someone else
   has changed it.
4. **Stop at the first file that was not restored**, and report it and every
   changed file before it. The source is put back before the follow-up. If the
   source cannot be, taking the criterion out of the follow-up could leave it in
   neither file.

**The message of `E_MOVE_RESTORE_INCOMPLETE`** names both files, and what each
file left changed holds. It gives one rule for every case: delete an item from
one file only when the other holds it (D80).

`E_MOVE_UNDONE` always means that nothing changed. A `NotDurable` cause is
worded there as "its directory could not be synced", not as "was replaced".

**Tests first** (`cli/work-adapters/tests/item_changes.rs`), with a store like
`Faulty`: the first write fails; the second fails; each reports `NotDurable`
after replacing the file; the undo write fails; the undo write of the source
reports `NotDurable`, and the follow-up then keeps the criterion; the follow-up
is changed by another process before the undo; the source reports `NotDurable`
and cannot be put back; the source is deleted before the undo. After each case
the moved criterion is in at least one file, and `found` is right. A recording
store proves that `write_move` writes the follow-up first. A recording
`ExclusiveLock` proves that A then B, and B then A, are locked in one order.

#### 3. The command

**File**: `cli/work-cli/src/update.rs`, `criteria_request.rs`, `criteria.rs`

`criteria_request::read` returns

```rust
pub enum RequestedChange {
    InPlace(CriteriaRequest),
    Move { to: PathBuf, request: MoveRequest },
}
```

so the path never stands without a move, and `to` stays out of `work`. For a
`Move`, `try_run` hands over to `move_to_follow_up`, which does this:

1. Check the keys and read the request.
2. Refuse a follow-up that is not an existing file. This comes before the lock,
   because `LockdirLock` creates a missing parent directory.
3. Refuse when both paths have the same device and inode, which also covers
   links and a file system that ignores case. The command would otherwise wait
   300 s for its own lock. An unreadable source is reported as today.
4. Lock both files with `lock_both`. The lock name uses each path as given, as
   today, so older binaries still exclude each other. ID retirement sorts the
   same way, and per-file locks come last in the global order of
   `cli/corpus/src/lock.rs`, so no pair of commands can wait on each other.
5. Read both files under the locks, and check the frontmatter of both. A
   follow-up that has gone since step 2 is `E_FOLLOW_UP_NOT_FOUND`.
6. Compute the field changes and the move. Any refusal ends here.
7. Write through `write_move`. Its writer is phase 1's shared store function as
   an `AtomicWrite`: one store per file, since a store writes only under its
   root and a draft is in `drafts/`.

The follow-up's frontmatter keeps its bytes. A move without field changes keeps
the source's as well.

**Tests first** (`cli_update_criteria.rs`): the file results through the binary
for a sibling and for a draft; every remaining refusal, with both files
unchanged; a valid move with one bad tick; the follow-up named through a
symlinked directory and through `./`; a missing `drafts/` directory is not
created; a request that is not a move touches no other file. A source that is a
directory that stops being writable makes the second write fail, and both
files are as they were. Two opposite moves run at the same time and both finish.
A follow-up that already holds the criterion, as an interrupted move leaves it,
is refused with the way out in the message, and following it makes the move
succeed. A follow-up without frontmatter is refused.

The lock is proved without chance. A test holds the follow-up's lock, starts the
move, and waits until the lock directory of the source exists. The source's name
sorts first, so the move has then passed steps 2 and 3 and can only wait for the
follow-up. The test edits the follow-up, releases the lock, and finds both the
edit and the moved criterion. In a second one the follow-up is deleted at that
point, and the move is refused. The two opposite moves are a
smoke test beside these, and compare the final content of both files.

Unit tests in `work-cli` turn each `MoveFailure` into its message and exit code,
with one and with two files left changed.

#### 4. Pinned surfaces and changelog

As in phase 1: the public API snapshot, the help text and golden file, the exit
code table, and the changelog entry extended with the move. The help says that a
relative `to` is resolved against the working directory.

### Success Criteria

#### Automated Verification

- [x] The move rules pass: `mise run test:unit:cli --filter 'binary(=criteria) or (package(=work) and test(criteria))'`
- [x] The undo rules pass: `mise run test:unit:cli --filter 'binary(=item_changes)'`
- [x] The command passes: `mise run test:unit:cli --filter 'binary(=cli_update_criteria) or binary(=cli_surface)'`
- [x] The crate rules hold: `mise run cli:check` and `mise run pup:check`
- [x] The public API matches its snapshot: `mise run public-api:check`
- [x] The full run exits 0: `mise run`

#### Manual Verification

- [x] On scratch copies, a criterion with a nested list moves from a real item
      to a draft, and a diff shows only its lines and at most one blank line.
- [x] The messages of `E_CRITERION_DUPLICATE` and `E_MOVE_RESTORE_INCOMPLETE`
      are enough to recover without reading the source.

---

## Phase 2a: Read a work item's sections and list its checklists

**In pull request #391, before it merges. No paid run.** Phases 1 and 2 above
are built on the first design. This phase and the next turn that code to the
second one. After each numbered part the lanes it names are green, and after
each phase the bare `mise run` is. In both phases the golden file, the exit
codes and the API snapshots go in the commit of the part that changes them.

### Overview

`corpus` learns what a section, a checklist and a reference are, and
`corpus-adapters` reads them from Markdown. `work checklists` lists them. The
old `work criteria` and `--criteria` stay until phase 2b, so that no commit has
a listing that its own `work update` refuses.

### Changes Required

#### 1. Names and references

**File**: `cli/corpus/src/checklists.rs` (new), `cli/corpus/src/lib.rs`

```rust
pub enum BoxState { Ticked, Unticked }
pub struct TickBox { pub state: BoxState, pub state_offset: usize }

pub struct ChecklistItem {
    pub text: String,
    pub tick_box: Option<TickBox>,
    pub span: Range<usize>,
}

/// A heading and the text below it up to the next one, or the text above the
/// first heading, which has no `headings`.
pub struct HeadedSection {
    /// From the outermost to its own.
    pub headings: Vec<String>,
    pub span: Range<usize>,
    pub items: Vec<ChecklistItem>,
    /// Whether any list of the section holds a box, nested lists included.
    pub holds_a_box: bool,
}

pub struct SectionReference(Vec<String>);

pub struct Sections(Vec<HeadedSection>);

pub enum SectionProblem {
    NotFound { known: Vec<SectionReference> },
    Ambiguous { candidates: Vec<SectionCandidate> },
}

/// `reference` is the full one, up to the outermost heading.
pub struct SectionCandidate {
    pub reference: SectionReference,
    pub starts_at: usize,
}

impl Sections {
    pub fn new(sections: Vec<HeadedSection>) -> Self;
    pub fn all(&self) -> &[HeadedSection];
    pub fn checklists(&self) -> impl Iterator<Item = (usize, &HeadedSection)>;
    pub fn reference_of(&self, index: usize) -> Option<SectionReference>;
    pub fn find(
        &self,
        reference: &SectionReference,
    ) -> Result<usize, SectionProblem>;
}

pub struct UnclosedFrontmatter;

pub trait SectionReader {
    /// Offsets count bytes from the start of `document`.
    fn read(&self, document: &str) -> Result<Sections, UnclosedFrontmatter>;
}
```

`corpus::body::Section` exists already. It is a level-2 section without the
place of a box, so it cannot drive an edit, and the new type has another name.
`body::TaskMarker` is the same thing as `BoxState`: it is replaced by it first,
in a commit of its own (about ten places in `corpus` and `corpus-adapters`).

`SectionReference` implements `FromStr` and `Display`. The rule for the text of
an item, `normalised`, becomes the public function `plain_text`, since the
listing needs it, and `work` applies it to the texts of a request too.

- **Name of a heading**: lower case with `str::to_lowercase`; `'` and `’`
  dropped; a character stays when `char::is_alphanumeric` says so or when it is
  in the block of combining accents (U+0300 to U+036F); every other run becomes
  one hyphen; none at the ends. An empty result is no name.
- **Path of a section**: the names of its headings, outermost first, without the
  empty ones. A section whose own heading has no name has no reference.
- **Match**: a reference fits a section when that section's own heading has a
  name and the reference's parts are the last parts of its path. `find` looks at
  every section, with boxes or without. Without the first condition `### ???`
  below `## Release` would fit `release` too, and make its parent ambiguous.
- **`reference_of`** gives the shortest end of the path that fits one section
  only, and nothing when there is none.
- **Parsing** puts the text in lower case and splits it at `/`. An empty
  part is no reference.
- Nothing here names a work item.

**Tests first** (unit tests in the module):

- a table of headings and names: `Acceptance Criteria`, `` `config set` and the
  `store` crate`` as the reader gives it, `End-to-end proof (ADR-0045)`, `The
  calibration's outcome` with both apostrophes, `Agent invocation (0115 /
  0116)`, `List view + sort`, `2. Parity`, `Critères d'acceptation` composed and
  with a combining accent, `Κριτήρια αποδοχής`, `受け入れ基準`, `???`, an emoji
  alone and an empty heading;
- one name used once; twice under different parents, one of the two without a
  box; twice under parents that share a name too, so that three parts are
  needed; twice with equal paths; a path that is the end of another's, as in a
  file without an H1; a longer reference than needed; an unnamed heading in the
  middle of a path, and one directly below a named heading, which stays usable;
  skipped levels;
- `find` for each: found, not found with the known references in document order,
  ambiguous with full references;
- adding a box to a section leaves every reference as it was.

As built, two public methods were added that the listing needs:
`Sections::references`, the shortest reference of each section that has one, and
`SectionReference::is_end_of`, for the remedy of an ambiguous reference. A name
must also hold a letter or a digit (D38).

#### 2. Reading sections from Markdown

**File**: `cli/corpus-adapters/src/checklists.rs` (new)

`MarkdownSections` is `MarkdownCriteria` with its section rule replaced. It
keeps `Outline`, the item and box rules, the added final newline and
`length_without_blank_end`, which moves to `corpus::checklists`.

- Every heading outside a list or quotation opens a section, whatever its level.
  It ends at the next such heading or at the end of the file. Text above the
  first heading is a section without headings when it holds a list item.
- A heading's text is that of its `Text` and `Code` events. A `SoftBreak` or
  `HardBreak` in it is a space: today's reader joins the two words of a setext
  heading over two lines.
- `holds_a_box` is set by any `TaskListMarker` in the section that is in no
  quotation.

The reader is copied, not moved: `work-adapters` may not depend on another
context's adapter, so `MarkdownCriteria` serves `--criteria` until phase 2b
deletes it. `work-cli` injects the new one, as it does `CommonMarkBody`.

**Tests first** (`cli/corpus-adapters/tests/checklists.rs`): the reading tests
of `cli/work-adapters/tests/criteria.rs`, with these turned round, as the first
design's rule was the opposite:

| Test today | Becomes |
|---|---|
| `numbering_runs_on_across_subheadings_and_lists` | Items are counted in each section; two lists of one section still count on |
| `the_section_ends_at_the_next_heading_of_its_level_or_above` | It ends at the next heading of any level |
| `only_the_first_section_is_read` | Every section is read |
| `a_document_without_the_section_has_none` | Any heading is a section; frontmatter that never closes is the reader's error |

New ones: boxes under levels 1 to 6; a setext heading of one and of two lines;
headings with a code span, a link, an image, emphasis, inline HTML and an
entity; a closing `#`; text above the first heading with and without a list; a
box only in a nested list; a heading in a fence, a comment, a list and a
quotation.

#### 3. The listing

**File**: `cli/work-cli/src/checklists.rs` (new), `cli.rs`, `main.rs`,
`exit_codes.rs`

`Command::Checklists { path, section: Option<String> }`: "List the checklists of
a work item as JSON: each section with check boxes, its reference and its items.
Read-only". It prints what "The command's interface" shows, without
configuration, a lock or a write, as `work criteria` does.

**Tests first** (`cli/work-cli/tests/cli_checklists.rs`):

- the item of criterion 1 of PP-1115, whole output compared;
- `[]` for an item without a checklist, exit 0;
- `--section` with a full, a short and a boxless section, one without items, one
  that is not there, one that is ambiguous, and one named by the heading's own
  text, which is refused with the reference to use in the list;
- `null` for an unnamed heading, for boxes above the first and for two equal
  paths; the text `"null"` for a heading `Null`;
- texts and headings that hold backticks, `$`, quotes and backslashes survive a
  JSON round trip;
- the tests of `cli_criteria.rs` on frontmatter, a missing file and an unchanged
  directory.

Add `["checklists"]` to `SUBCOMMANDS` in `cli_surface.rs`, and the command to
the golden file and to `exit_codes.rs`.

### Success Criteria

#### Automated Verification

- [x] Names and references pass: `mise run test:unit:cli --filter 'package(=corpus) and test(checklists)'`
- [x] The reader passes: `mise run test:unit:cli --filter 'package(=corpus-adapters) and binary(=checklists)'`
- [x] The listing passes: `mise run test:unit:cli --filter 'binary(=cli_checklists) or binary(=cli_surface)'`
- [x] Crate rules hold: `mise run cli:check`, `mise run pup:check` and the crate
      dependency check in `mise run check`
- [x] The public API matches its snapshot: `mise run public-api:check`
- [x] The full run exits 0: `mise run`

#### Manual Verification

- [x] Over all of `meta/work/`, the listing gives 524 checklists in 484 items as
      of 2026-12-30, plus those of items added or changed since. Only PP-63 and
      PP-864 have a reference with a parent in front, and none is `null`.
      Checked on 2026-12-30 with the built command: exactly these figures over
      521 items. None of their 5,869 headings lacks a name.
- [x] For each of those items, the listed texts and boxes are those that `work
      criteria` gives for the same lines.

---

## Phase 2b: Tick, untick and move by section

**In pull request #391, before it merges. No paid run.**

### Overview

The rules in `work` change from one section to all of them, a move gets a target
section, and the old command and words go in one switch. Bytes, write order,
undo, locks and links are not touched: `item_changes.rs` and `item_file.rs` keep
their code and all their tests, and only the words in their messages change.

### Changes Required

#### 1. The rules under their new words

**File**: `cli/work/src/checklists.rs` (new, a copy of `criteria.rs`)

The new rules grow beside the old ones, which serve `--criteria` untouched until
part 4 switches the command. So every commit builds, and no bridge has to be
written. The first commit is only the copy with new words and all its tests, so
that the diffs of the later ones show only behaviour.

| Today | Becomes |
|---|---|
| `Criterion`, `NumberedCriterion`, `CriterionReference` | `ChecklistItem`, `NumberedItem`, `ItemReference` |
| `ItemRole`, `ItemDocuments`, `ItemCriterion` | `WorkItemRole`, `WorkItemDocuments`, `PlacedItem` |
| `CriteriaRefusal`, `change_criteria`, `move_criteria` | `ChecklistRefusal`, `change_checklists`, `move_items` |
| `HeldCriterion`, `EditedItem`, `EditedCriterion`, `TakenCriterion` | `HeldItem`, `EditedDocument`, `EditedItem`, `TakenItem` |

`ChecklistItem`, `TickBox` and `BoxState` come from `corpus::checklists`. The
methods that only an edit needs, `starting_at`, `is_read_as` and `mark`, become
functions of this module, as Rust allows no methods on another crate's types.

#### 2. Change items in any section

**File**: `cli/work/src/checklists.rs`

```rust
pub struct ItemReference {
    pub section: SectionReference,
    pub item: ItemNaming,
}

pub enum ItemNaming {
    Number(usize),
    Matching(String),
    Previewed { number: usize, text: String, state: Option<BoxState> },
}
```

- `NumberedItem` gains its section for messages: the reference or, where there
  is none, the heading's text and line. Only a read-back can name such an item.
- References resolve in two steps, the section and then the item in it. Section
  problems join the collected refusals and rank first, as `SectionNotFound` and
  `SectionAmbiguous`, each with the work item's role. Until now a missing
  section was returned at once. `known` holds the references of every section of
  that work item.
- An unclosed frontmatter found by the reader becomes
  `ChecklistRefusal::Unreadable`, with the work item's role. The command checks
  for it first, as today, and keeps its message.
- `EditedDocument` holds every section, and an item is known by the pair of its
  section and its place there. `mark` stays as it is. An edit that adds or
  removes bytes in one section moves the end of that section, and the start and
  end of every later one with its items.
- **The read-back compares the whole document**: the number of sections, each
  one's headings and span, and each item with its own box. It leaves
  `holds_a_box` out: a move changes it, also through a nested box that no item
  records. A heading that appears, goes or changes its text or parents is
  `Misplaced`, which carries that heading. `HeadedSection::span` alone would not
  show a renamed heading, and today's check looks at one section.

**Tests first**: unit tests of the module with a reader of several sections:

- each naming in the second of two sections; the same text and the same number
  in both; a number past the end of its section though not of the file;
- one request that ticks in two sections and unticks in a third;
- a previewed item that now stands in another section is `Changed`;
- each new refusal, and its rank against the old ones, whatever the request's
  order;
- a read-back with a section added, one lost, one renamed and one moved under
  another parent. Each of the four fails when the comparison of `headings` or of
  the count is taken out;
- an item of a section without a reference that would be misplaced;
- a request that finds the frontmatter unclosed.

Every other unit test of today stays, with a section added to its references.

#### 3. Move to a named section

**File**: `cli/work/src/checklists.rs`

`MoveRequest` gains `target: SectionReference`, resolved in the follow-up.

- `take_out_one` shrinks its own section and moves the later ones.
- `append`, `gap_after_the_last`, `gap_for_the_first` and `line_ending` work on
  the target section, and `append` moves what follows it. An insertion at the
  end of a section lies at the start of the next: the section's index decides
  which of them grows, never the offset.
- `already_held` looks in the target section only. The same text elsewhere in
  the follow-up is not a copy: "Tests pass" can stand in two checklists.
- `moved_with_same_text` looks at all moved items, since they share one target.

**Tests first**: the moving tests of `cli/work-adapters/tests/criteria.rs`, and
`ticking_then_unticking_restores_every_byte` with its ticks in a later section,
are copied to `cli/work-adapters/tests/checklists.rs`, which reads through
`corpus-adapters` as other tests there do. One is turned round:
`a_moved_criterion_goes_under_the_last_subheading_with_criteria` becomes "a
moved item goes under the named heading, before its first subheading". New ones,
each comparing whole files:

- from `parity` to `acceptance-criteria`; from two sections into one;
- into the first, a middle and the last section, with a checklist before and
  after it, then a tick by listing in the changed file to prove the places;
- into an empty section that a deeper heading follows at once, with none, one
  and two blank lines between them;
- a source section emptied between two others;
- `Same` as item 1 of two source sections, both moved: refused, with both
  references;
- an item whose only box is nested, from a section with no other box into one
  with none;
- removals and insertions that would make or swallow a heading: `Prose.`, `- a`
  and `---` on three lines, and an indented `  ### Sub` below the target. Both
  are refused, and name the work item and the heading;
- the target section missing, ambiguous and unnamed; the text held in another
  section of the follow-up, which is allowed.

#### 4. The switch of the command

**File**: `cli/work-cli/src/checklists.rs`, `checklist_request.rs` (new),
`cli.rs`, `update.rs`, `main.rs`, `exit_codes.rs`

One commit, since the request, its rules and their messages depend on each
other:

- `--criteria` becomes `--checklists`. Every entry needs `section`, a string
  that is a reference. `null` is refused with the remedy for an unnamed section.
- `move` has `to`, an object with `path` and `section`, and `items`.
- The messages of `criteria.rs` with the new words, the reference beside each
  number (`acceptance-criteria 3. [ ] …`), and the section refusals of the table
  under "Refusals". The line of a candidate is counted from `starts_at`. The
  advice on deleting copies stays right, since all copies are in one section.
- `work criteria`, `--criteria`, `work::criteria`, `MarkdownCriteria` and their
  test files are deleted in the commit that switches the command. Before that,
  list each test function of the three old test files
  (`work-adapters/tests/criteria.rs`, `cli_criteria.rs`,
  `cli_update_criteria.rs`) and of the three modules (`criteria.rs` in `work`
  and in `work-cli`, `criteria_request.rs`), with the new test that replaces it
  or the reason that it goes. None may be left out.
- The "Pinned by" and "Enforced at" lines of D1 to D27 follow the moved code.
  D11 is superseded by the entry on copies in the target section. Read the
  others for the same effect.

**Tests first**: the unit tests of `criteria.rs` with the new words; those of
`criteria_request.rs` with `section` added, a key repeated at any depth among
them; both section refusals for either work item, and a misplaced heading.
`cli_update_criteria.rs` becomes `cli_update_checklists.rs`. Its fixture has a
box under Summary and one under a level-3 heading, which are now checklists of
their own, so its numbers change once. New ones: the listing's entries of two
sections pasted into one request; an entry without `section`; a `null` one; one
with the text `"null"`, which ticks under a heading `Null`; `move` with a `to`
that is a string, or without `section`; a missing target section leaves both
files and the directory as they were and names the sections that the follow-up
has; the old flag and command are unknown.

**What became of each old test.** All 126 tests of the six deleted files have a
successor. "The same name" means the same test on the new types. Where a name
differs by more than the words, the first design's rule was another one, or one
test became several. The tests of moves in `work-adapters` are in the commit
that adds the target section, and those of the reader in phase 2a.

`cli/work/src/criteria.rs`, now in `cli/work/src/checklists.rs`:

| Old test | New test |
|---|---|
| `criteria_are_numbered_from_one_with_their_white_space_folded` | `items_are_numbered_from_one_with_their_white_space_folded` |
| `a_non_breaking_space_is_not_folded` | the same name |
| `each_way_of_naming_ticks_the_criterion_it_names` | `each_way_of_naming_ticks_the_item_it_names` |
| `unticking_clears_the_box` | the same name |
| `a_part_that_spans_a_wrapped_line_matches` | the same name |
| `a_part_that_matches_nothing_is_not_found` | the same name |
| `a_part_that_matches_several_lists_them_with_their_numbers` | the same name |
| `a_number_outside_the_criteria_is_not_found` | `a_number_outside_the_items_is_not_found` |
| `a_previewed_criterion_is_followed_to_its_new_number` | `a_previewed_item_is_followed_to_its_new_number` |
| `a_previewed_text_is_compared_with_its_white_space_folded` | the same name |
| `of_two_equal_texts_the_one_at_the_previewed_number_is_meant` | the same name |
| `a_previewed_text_that_is_gone_shows_what_the_number_holds_now` | the same name |
| `a_previewed_part_of_a_text_is_not_that_text` | the same name |
| `a_box_that_differs_from_the_preview_shows_that_criterion_now` | `a_box_that_differs_from_the_preview_shows_that_item_now` |
| `ticking_and_unticking_one_criterion_conflicts` | `ticking_and_unticking_one_item_conflicts` |
| `a_criterion_without_a_box_is_neither_ticked_nor_unticked` | `an_item_without_a_box_is_neither_ticked_nor_unticked` |
| `a_box_already_in_the_wanted_state_is_left_alone` | the same name |
| `naming_a_criterion_twice_is_naming_it_once` | `naming_an_item_twice_is_naming_it_once` |
| `references_are_read_against_the_document_before_any_edit` | the same name |
| `a_document_without_the_section_is_refused` | `a_section_that_is_not_there_is_refused_with_those_that_are` |
| `the_refusal_that_ranks_first_is_given_whatever_the_request_order` | `of_several_items_at_fault_the_first_named_is_refused`, since D54 |
| `a_criterion_that_does_not_read_back_as_expected_is_misplaced` | `an_item_that_does_not_read_back_as_expected_is_misplaced` |
| `a_criterion_lost_from_the_read_back_is_misplaced` | `an_item_lost_from_the_read_back_is_misplaced` |
| `a_section_that_does_not_read_back_as_expected_is_misplaced` | the same name |
| `a_moved_criterion_leaves_the_source_and_joins_the_follow_up` | `a_moved_item_leaves_the_source_and_joins_the_follow_up` |
| `moved_criteria_keep_the_order_of_the_source` | `moved_items_keep_the_order_of_the_source` |
| `the_criteria_that_stay_are_ticked_in_the_same_change` | `the_items_that_stay_are_ticked_in_the_same_change` |
| `moving_and_marking_one_criterion_conflicts` | `moving_and_marking_one_item_conflicts` |
| `two_moved_criteria_with_one_text_are_refused` | `two_moved_items_with_one_text_are_refused` |
| `a_text_the_follow_up_holds_is_refused_and_compared` | the same name |
| `every_criterion_the_follow_up_holds_is_reported` | `every_item_the_follow_up_holds_is_reported` |
| `a_section_missing_from_either_document_names_that_document` | `a_refusal_names_the_work_item_whose_section_it_is_about` |
| `a_refused_move_is_reported_in_the_order_of_the_refusals` | the same name |

`cli/work-adapters/tests/criteria.rs`, now in `cli/corpus-adapters/tests/checklists.rs`:

| Old test | New test |
|---|---|
| `numbering_runs_on_across_subheadings_and_lists` | `items_are_counted_on_across_the_lists_of_one_section` and `each_section_counts_its_own_items` |
| `every_form_of_box_is_read` | the same name |
| `the_state_offset_is_the_byte_between_the_brackets` | the same name |
| `wrapped_lines_belong_to_the_criterion` | `wrapped_lines_belong_to_the_item` |
| `a_nested_list_ends_the_text_and_its_boxes_do_not_count` | the same name |
| `the_first_of_several_nested_blocks_ends_the_text` | the same name |
| `a_list_that_is_the_whole_criterion_leaves_its_text_empty` | `a_list_that_is_the_whole_item_leaves_its_text_empty` |
| `a_fenced_line_is_never_a_criterion` | `a_fenced_line_is_never_an_item` |
| `an_item_in_an_html_comment_is_not_a_criterion` | `a_line_in_an_html_comment_is_never_an_item` |
| `a_list_in_a_quotation_holds_no_criterion` | `a_list_in_a_quotation_holds_no_item` |
| `every_list_marker_is_left_out_of_the_text` | the same name |
| `an_indented_criterion_spans_its_whole_line` | `an_indented_item_spans_its_whole_line` |
| `blank_lines_after_a_criterion_are_not_its_own` | `blank_lines_after_an_item_are_not_its_own` |
| `a_file_with_carriage_returns_is_read_alike` | the same name |
| `a_file_without_a_final_newline_is_read_to_its_last_byte` | the same name |
| `a_section_can_hold_no_criteria` | `a_section_can_hold_no_items` |
| `the_section_ends_at_the_next_heading_of_its_level_or_above` | `a_section_ends_at_the_next_heading_of_any_level` |
| `a_heading_inside_a_list_or_a_quotation_ends_no_section` | the same name |
| `only_the_first_section_is_read` | `every_section_of_one_name_is_read` |
| `a_document_without_the_section_has_none` | `a_document_without_a_heading_or_a_list_has_no_section`, `a_heading_in_a_fence_a_comment_a_list_or_a_quotation_is_none` and `frontmatter_that_never_closes_is_an_error` |
| `a_document_without_frontmatter_is_read_from_its_start` | the same name |
| `a_criterion_keeps_its_markup` | `an_item_keeps_its_markup` |

`cli/work-adapters/tests/criteria.rs`, now in `cli/work-adapters/tests/checklists.rs`:

| Old test | New test |
|---|---|
| `ticking_then_unticking_restores_every_byte` | the same name |
| `every_line_of_a_criterion_moves_with_it` | `every_line_of_an_item_moves_with_it` |
| `a_moved_criterion_goes_under_the_last_subheading_with_criteria` | `a_moved_item_goes_under_the_named_heading_before_its_first_subheading` |
| `taking_a_criterion_out_leaves_no_doubled_blank_line` | `taking_an_item_out_leaves_no_doubled_blank_line` |
| `a_moved_criterion_keeps_the_blank_lines_around_its_new_place` | `a_moved_item_keeps_the_blank_lines_around_its_new_place` |
| `moved_criteria_keep_their_order_whatever_the_request_order` | `moved_items_keep_their_order_whatever_the_request_order` |
| `numbers_of_a_move_and_a_tick_both_count_from_the_file_as_it_was` | the same name |
| `moved_lines_keep_their_endings_and_added_ones_take_the_follow_ups` | the same name |
| `added_lines_take_the_ending_of_the_section_not_of_the_frontmatter` | the same name |
| `an_ordered_criterion_moves_after_a_bullet_list` | `an_ordered_item_moves_after_a_bullet_list` |
| `a_move_that_would_not_read_back_names_the_criterion_out_of_place` | `a_move_that_would_not_read_back_names_the_item_out_of_place` |
| `a_criterion_that_stays_is_not_nested_by_the_removal_of_another` | `an_item_that_stays_is_not_nested_by_the_removal_of_another` |
| `a_criterion_the_follow_up_holds_is_compared_line_by_line` | `an_item_the_follow_up_holds_is_compared_line_by_line` |

`cli/work-cli/src/criteria.rs`, now in `cli/work-cli/src/checklist_refusals.rs`:

| Old test | New test |
|---|---|
| `a_misplaced_criterion_is_named_with_its_likely_cause` | `a_misplaced_item_is_named_with_its_likely_cause` |
| `a_missing_section_names_the_item_that_lacks_it` | `a_missing_section_names_the_work_item_that_lacks_it` |
| `two_moved_criteria_with_one_text_are_named_by_number` | `two_moved_items_with_one_text_are_named_by_section_and_number` |
| `only_an_identical_copy_in_the_follow_up_may_be_deleted` | the same name |
| `several_identical_copies_are_deleted_from_the_highest_number_down` | the same name |
| `a_move_that_was_undone_names_its_cause_and_changed_nothing` | the same name |
| `a_follow_up_left_changed_is_to_be_searched_for_a_second_copy` | the same name |
| `an_undo_that_failed_says_why` | the same name |
| `a_source_left_changed_is_to_be_compared_with_the_follow_up` | the same name |
| `a_file_that_cannot_be_looked_into_is_to_be_recovered_first` | the same name |
| `a_follow_up_changed_during_the_move_is_to_be_cleared_of_the_copy` | the same name |

`cli/work-cli/src/criteria_request.rs`, now in `cli/work-cli/src/checklist_request.rs`:

| Old test | New test |
|---|---|
| `each_way_of_naming_a_criterion_is_read` | `each_way_of_naming_an_item_is_read` |
| `a_move_is_read_with_its_follow_up_and_the_other_changes` | `a_move_is_read_with_its_target_and_the_other_changes` |
| `a_request_of_the_wrong_shape_names_the_key_at_fault` | `a_request_of_the_wrong_shape_names_the_key_at_fault` and `a_malformed_move_names_the_key_at_fault` |
| `a_repeated_key_is_refused_at_any_depth` | the same name |
| `a_malformed_entry_is_named_by_its_operation_and_position` | the same name |

`cli/work-cli/tests/cli_criteria.rs`, now in `cli/work-cli/tests/cli_checklists.rs`:

| Old test | New test |
|---|---|
| `lists_each_criterion_with_its_number_text_and_box` | `lists_each_checklist_with_its_headings_and_items` |
| `a_text_survives_json_whatever_it_holds` | `texts_and_headings_survive_json_whatever_they_hold` |
| `a_section_without_criteria_lists_none` | `an_item_without_a_checklist_lists_none` and `one_section_is_listed_also_without_a_box_or_an_item` |
| `an_item_without_the_section_is_refused_with_its_remedy` | `a_section_that_is_not_there_is_met_with_the_references_that_are` |
| `frontmatter_that_never_closes_is_reported_before_the_section` | `frontmatter_that_never_closes_is_reported` |
| `a_missing_file_is_named` | the same name |
| `listing_changes_neither_the_file_nor_its_directory` | the same name |

`cli/work-cli/tests/cli_update_criteria.rs`, now in `cli/work-cli/tests/cli_update_checklists.rs`:

| Old test | New test |
|---|---|
| `a_tick_changes_one_byte_and_the_untick_restores_it` | the same name |
| `ticks_and_unticks_apply_together_with_field_changes` | the same name |
| `every_criterion_is_ticked_together_with_a_status_change` | `every_item_is_ticked_together_with_a_status_change` |
| `one_operation_that_is_refused_stops_every_other` | the same name |
| `a_criterion_already_ticked_does_not_stop_the_rest` | None since the second review: `a_box_already_in_the_wanted_state_is_left_alone` in `cli/work/src/checklists.rs` holds the case |
| `a_request_that_changes_nothing_writes_nothing` | the same name |
| `a_field_value_that_is_already_there_keeps_the_frontmatter_as_written` | the same name |
| `a_change_elsewhere_since_the_listing_does_not_count` | the same name |
| `an_entry_of_the_listing_names_its_criterion_whatever_its_text_holds` | `an_entry_of_the_listing_names_its_item_whatever_its_text_holds` |
| `each_refusal_names_the_item_the_cause_and_the_remedy` | the same name |
| `an_item_without_the_section_is_refused` | `a_work_item_without_the_section_is_refused` |
| `frontmatter_that_never_closes_is_reported_before_the_criteria` | `frontmatter_that_never_closes_is_reported_before_the_checklists` |
| `a_request_file_that_is_missing_or_not_json_is_refused` | the same name |
| `of_two_causes_the_first_is_reported` | the same name |
| `a_criteria_request_is_neither_pushed_nor_an_accepted_rewrite` | `a_checklist_request_is_neither_pushed_nor_an_accepted_rewrite` |
| `a_criterion_moves_to_a_sibling_or_to_a_draft` | `an_item_moves_to_a_sibling_or_to_a_draft` |
| `a_move_applies_with_ticks_and_field_changes` | the same name |
| `a_follow_up_is_the_same_item_however_its_path_is_spelt` | the same name |
| `a_follow_up_can_be_a_bare_file_name` | the same name |
| `a_change_in_place_touches_no_other_file` | the same name |
| `a_refused_move_changes_neither_item` | the same name |
| `a_follow_up_with_broken_frontmatter_is_named_and_kept` | the same name |
| `a_criterion_out_of_place_is_named_as_the_unchanged_files_hold_it` | `an_item_out_of_place_is_named_as_the_unchanged_files_hold_it` |
| `a_listed_text_now_at_several_other_numbers_is_not_guessed` | the same name |
| `two_moved_criteria_with_one_text_are_refused` | `two_moved_items_with_one_text_are_refused` |
| `a_follow_up_that_is_no_file_is_refused_and_nothing_is_created` | the same name |
| `an_item_is_not_its_own_follow_up_however_it_is_spelt` | the same name |
| `a_source_that_cannot_be_read_is_reported_as_for_any_update` | the same name |
| `a_symbolic_link_to_an_item_is_refused_and_its_file_named` | the same name |
| `an_item_in_a_linked_directory_is_ticked` | the same name |
| `a_source_that_cannot_be_written_leaves_both_items_as_they_were` | the same name |
| `an_interrupted_move_is_finished_by_following_its_message` | the same name |
| `an_edit_of_the_follow_up_before_its_lock_is_free_is_kept` | the same name |
| `a_follow_up_deleted_before_its_lock_is_free_is_not_found` | the same name |
| `two_opposite_moves_at_one_time_both_finish` | the same name |

#### 5. Changelog, last search and description

- Read the help, the golden file, the exit codes and the API snapshots of `work`
  and `corpus` once more as a whole, as a user would.
- `CHANGELOG.md`: the two entries of phases 1 and 2 are rewritten, not added to,
  since nothing of them is released.
- After the last commit, a search for `criteri` in `cli/work*/`,
  `cli/corpus*/` and the golden file finds only test texts and fixtures.
- The pull request's title and description through `/describe-pr`, then a review
  of the changes since `730c8b1d` through `/review-pr`.

### Success Criteria

#### Automated Verification

- [x] The rules pass: `mise run test:unit:cli --filter 'package(=work) and test(checklists)'`
- [x] Moves pass on real Markdown: `mise run test:unit:cli --filter 'package(=work-adapters) and binary(=checklists)'`
- [x] The undo and lock tests pass with their code unchanged:
      `mise run test:unit:cli --filter 'binary(=item_changes)'`
- [x] The command passes: `mise run test:unit:cli --filter 'package(=accelerator-work)'`
- [x] Crate rules hold: `mise run cli:check` and `mise run pup:check`
- [x] The public API matches its snapshots: `mise run public-api:check`
- [x] The full run exits 0: `mise run`

#### Manual Verification

- [x] The sweep of #391 again, on scratch copies of all of `meta/work/`: tick
  each open box and untick it, and compare bytes; then empty each checklist, one
  item at a time, into the section of the same reference in a follow-up made
  from the same headings. No line is lost, no other section changes, and each
  refusal is explained. Done on 2026-12-30 over 521 work items: 4,451 boxes
  and 19,567 moves, of the items of every section, not of checklists only. 23
  boxes written `[X]` come back as `[x]`. 48 moves were refused: 46 because
  the next item of a numbered list under prose would become prose, and 2
  because the follow-up held the text. None of the 48 has a box.
- [x] The six faults that the first review put in, and these four, each fail a
      test: a later section not moved after an edit; the next section grown in
      place of the target; the headings left out of the read-back; a duplicate
      looked for in the whole follow-up. All ten do, and so do eleven more.
- [x] Each new message says what to do without reading the source.
- [x] A move interrupted by a kill at random moments never leaves an item in
      neither file (200 runs). 305 were killed: 163 of 400 runs left the item in
      both files, 101 in the source only, and none in neither.

---

## Phase 2c: Items by index, changed by `work checklists`

**In pull request #391, before it merges. No paid run.** Eight parts, one commit
each at least, test first. Parts 1 and 2 switch the command and delete; parts 3
to 7 then build on what is left.

**Every part passes the same gates before its commit**: `mise run test:unit:cli
--filter 'package(=corpus) or package(=corpus-adapters) or package(=work) or
package(=work-adapters) or package(=accelerator-work)'`, `mise run cli:check`,
`mise run pup:check` and `mise run public-api:check`. After the last, the bare
`mise run` exits 0. The golden file, `exit_codes.rs`, the help and the API
snapshots go in the commit of the part that changes them, and so does every
message that names a command.

### Overview

The commands take the place of `work update --checklists` in one commit, on the
rules that are there. So no code is written to keep both, and nothing is copied
only to be deleted. Then the rules lose all that only the request needed, and
what a simpler message can do without.

About 2,400 lines go and about 1,300 come, tests included, an estimate from
today's files. Parts 1 and 2 remove nearly all of the 2,400. When parts 3 to 7
together need more than about 1,000, stop and look for the simpler form.

**What stays as it is**: `item_changes.rs` with all 21 tests (write order, undo,
both locks, the two looks at each file) and the messages of a failed move; names
in kebab case; the reading of sections; one-byte ticks; `take_out`, `append`,
the gaps and line endings; the read-back; the refusal of links and of lone
carriage returns; and the fix for a bare file name in `work update`.

**What goes**:

| File | What | Lines, about |
|---|---|---|
| `cli/work-cli/src/checklist_request.rs`, `distinct_keys.rs`, `serde` in `Cargo.toml` and `Cargo.lock` | All, with 7 tests | 620 |
| `cli/work-cli/src/update.rs` | `EditedFields`, `RequestedChange`, the three ways a request took; `try_run` goes back to its one path. `move_to_follow_up`, `refuse_link`, `read_follow_up` and `change_in_place` move out | 200 |
| `cli/work/src/checklists.rs`, rules | `ItemNaming`, its own `ItemReference`, `BoxChanges`, `MoveRequest`, `marks`, `index_of`, `index_of_previewed`, `indices_where`, `chosen`; `SectionName`, `PlacedItem`, `MisplacedPart`, `EditedItem`, `EditedSection`, `is_read_as`, `first_out_of_place`; six refusals | 320 |
| The same file, tests | 17 tests, and the parts of others on naming | 400 |
| `cli/work-cli/src/checklist_refusals.rs` | `changed`, `not_at_its_number`, `no_items`, `request_refusal`, `named`, four of the five functions for a misplaced part, the three forms of `deletion_of_copies`, the second translation of a section problem; 5 tests | 340 |
| `cli/work-cli/tests/cli_update_checklists.rs` | 13 of 45 tests; the rest move to `cli_checklist_changes.rs` | 300 |
| `cli.rs`, `exit_codes.rs`, the golden file, the API snapshot of `work` | The option, its help, its codes and the public types above | 280 |

### Changes Required

#### 1. The commands take the place of the request

**File**: `cli/corpus/src/checklists.rs`, `cli/work-cli/src/cli.rs`, `main.rs`,
`checklist_changes.rs` (new), `item_file.rs`, `update.rs`, `checklists.rs`,
`checklist_refusals.rs`, `exit_codes.rs`; the request files go

```rust
pub struct ItemReference {
    pub section: SectionReference,
    pub number: usize,
}
```

- It stands in `corpus`, with `FromStr` and `Display`: nothing in it is true of
  work items only. It splits at the last colon, and the number has no sign and
  no leading zero. Part 5 makes the number an index of several.
- clap parses items and sections with them, so a malformed one exits 2 before a
  file is read. The errors of both parsers get `Display` and `Error`, which clap
  needs, and one text says what is expected: "expected `<section>:<index>`, as
  in `acceptance-criteria:3`; `accelerator work checklists list <path>` prints
  both", or for a section "a reference has no empty part, as in
  `release/checks`".
- `Command::Checklists { action: ChecklistsAction }`, as `Command::Id` has its
  actions. `list` prints what `work checklists` printed. `tick` and `untick` are
  one function with the wanted state. `move` takes `--to` and `--section`, both
  required.
- They build today's `BoxChanges` and `MoveRequest`, with `ItemNaming::Number`.
  The functions named in the table move to `checklist_changes.rs` without the
  field changes. `lock`, `read`, `write`, `unreadable` and `not_locked` move to
  `item_file.rs`, which both modules use.
- The option goes without an alias. `update.rs` is compared with `main`: what is
  left of this branch in it is the bare file name and those shared functions.
- A tick no longer parses the frontmatter, only finds its end. So a file with
  broken YAML between two `---` can be ticked, and the message for frontmatter
  that never closes is that of `list`.
- Every message that names the listing says `accelerator work checklists list`:
  `list_again` and `item_not_found` among them, which `E_SOURCE_CHANGED` uses.
- `E_CHECKLIST_REQUEST` goes. In the help, an item is explained in five lines at
  most, with an example.

**Tests first**: a table of references that parse and print as they were
written, and of texts that do not: no colon, an empty side, `0`, `01`, `1.`,
`.1`, `+1`, `a`, a number too large and a stray slash. Each command refuses a
malformed item and a malformed section with exit 2, its argument in the message
and no file changed. `work_update_has_no_option_for_checklists`. Every other
test of `cli_update_checklists.rs` moves to `cli_checklist_changes.rs` (new)
with its name and its case, and calls `tick`, `untick` or `move`.

| Test that goes | Successor, or why there is none |
|---|---|
| All seven of `checklist_request.rs`; `a_request_file_that_is_missing_or_not_json_is_refused`, `an_entry_with_no_section_or_a_null_one_is_refused` | `a_malformed_reference_is_a_usage_error`, and the table of references. In `cli_checklists.rs`, the empty text and `release/` move there from `a_section_that_is_not_there_is_met_with_the_references_that_are`, as they exit 2 now |
| `ticks_and_unticks_apply_together_with_field_changes`, `every_item_is_ticked_together_with_a_status_change`, `a_move_applies_with_ticks_and_field_changes` | `items_of_several_sections_are_ticked_together`; and `three_changes_in_turn_are_each_guarded_by_the_code_before`, part 7 |
| `a_field_value_that_is_already_there_keeps_the_frontmatter_as_written` | `a_tick_changes_one_byte_and_the_untick_restores_it`, whose fixture has comments and quotes in its frontmatter |
| `a_change_elsewhere_since_the_listing_does_not_count`, `a_listed_text_now_at_several_other_numbers_is_not_guessed` | Part 7 |
| `an_entry_of_the_listing_names_its_item_whatever_its_text_holds`, `entries_of_two_sections_go_from_the_listing_into_one_request` | `every_listed_index_names_the_item_it_stands_beside`, part 6 |
| `a_checklist_request_is_neither_pushed_nor_an_accepted_rewrite`, `the_words_of_acceptance_criteria_name_no_command_and_no_option` | `work_update_has_no_option_for_checklists` |
| `of_two_causes_the_first_is_reported` | `of_several_items_at_fault_the_first_named_is_refused` in `work`, which stays |

Renamed as they lost their request: `a_request_that_changes_nothing_writes_nothing`
to `a_change_to_what_is_there_already_writes_nothing`,
`one_operation_that_is_refused_stops_every_other` to
`one_item_that_is_refused_stops_every_other`, and
`frontmatter_that_never_closes_is_reported_before_the_checklists` without its
last three words. `an_item_is_named_within_its_section_only` is a case of
`each_refusal_names_the_item_the_cause_and_the_remedy`. New is
`a_change_without_an_item_or_a_target_is_a_usage_error`.

Before the commits of parts 1 and 2, compare `cargo nextest list` of these
crates before and after with the tables. A test that is in neither is a mistake.

#### 2. Delete what only the request needed

**File**: `cli/work/src/checklists.rs`, `cli/work-cli/src/checklist_changes.rs`,
`checklist_refusals.rs`, `checklists.rs`

The entry points become, with the `ItemReference` of `corpus`:

```rust
pub fn mark_items(
    document: &str,
    items: &[ItemReference],
    state: BoxState,
    reader: &dyn SectionReader,
) -> Result<String, ChecklistRefusal>;

pub fn move_items(
    before: &WorkItemDocuments,
    items: &[ItemReference],
    target: &SectionReference,
    reader: &dyn SectionReader,
) -> Result<MovedItems, ChecklistRefusal>;
```

- **Naming.** `mark_items` finds and sets one item after the other: a mark moves
  nothing, and no text is returned when a later one is refused. So no map of
  marks is made first.
- **An item in a message** has the reference that the request gave, its text and
  its box. No message needs the name of an item that nobody named, so
  `SectionName` goes. An item is written as the user types it:
  `acceptance-criteria:3 [ ] …`.
- **The edited document** holds its text, the `Sections` it was read from, and a
  copy of their `HeadedSection`s that follows the edits. The shells around a
  section and an item go.
- **The read-back** stays whole: every heading, span, item, text and box of
  every section, line numbers left out. Only its message gets simpler.
  `Misplaced` carries the work item and the heading of the first section that
  reads differently: "after the change, the section 'Acceptance Criteria' of
  `<path>` would not read back as expected. Look there, and at the items to be
  moved, for an item that is indented, a code fence that is not closed, or a
  line such as `---` without a blank line before it."
- **Refusals.** `ChecklistRefusal` loses `Ambiguous`, `Changed`,
  `NotAtItsNumber`, `TickedAndUnticked`, `MovedAndMarked` and
  `MovedWithSameText`, with the codes
  `E_CHECKLIST_ITEM_AMBIGUOUS`, `E_CHECKLIST_ITEM_CHANGED` and
  `E_CHECKLIST_ITEM_CONFLICT`. `SectionNotFound` and `SectionAmbiguous` become
  one variant with the `SectionProblem`, worded by the function that `list`
  uses. `NotFound` keeps the reference only, and `NoBox` the item only.
- **Messages.** An index that is not there: "`<path>` has no item `parity:3`.
  `accelerator work checklists list <path>` gives the reference of each." Copies
  that an interrupted move left: one sentence for one or several, "delete each
  of them from section `acceptance-criteria` of `<follow-up>` by its text, and
  run the move again". The section has to be there: another one may hold the same
  text by right (D48). Each line above it still gives the reference of the copy,
  and says whether it is the same in every line, so that one that differs is not
  deleted for it.

| Test that goes | Successor, or why there is none |
|---|---|
| **`cli/work/src/checklists.rs`** | |
| `each_way_of_naming_ticks_the_item_it_names`, `each_way_of_naming_counts_within_the_section_it_names` | `an_index_counts_within_the_section_it_stands_behind` |
| `a_part_that_spans_a_wrapped_line_matches`, `a_part_that_matches_nothing_is_not_found`, `a_part_that_matches_several_lists_them_with_their_numbers` | None: the command matches no text. `a_text_is_one_line_with_single_spaces` in `corpus` keeps the folding |
| The six tests of a previewed item, and `a_previewed_item_that_stands_in_another_section_now_has_changed` | The tests of the state code in part 7 |
| `ticking_and_unticking_one_item_conflicts`, `moving_and_marking_one_item_conflicts`, `the_items_that_stay_are_ticked_in_the_same_change` | None: one call does one of the three |
| `two_moved_items_with_one_text_are_refused` (also in `work-cli`), `one_text_moved_from_two_sections_is_refused_with_both` (`work-adapters`), `two_moved_items_with_one_text_are_named_by_section_and_number` (`work-cli`) | `two_items_with_one_text_are_moved_together` |
| `a_refusal_says_that_boxes_stand_where_no_item_is_named` | `an_item_without_a_box_is_neither_ticked_nor_unticked` |
| `an_item_that_no_reference_names_is_misplaced_by_its_heading_and_line` | `a_section_that_does_not_read_back_as_expected_is_misplaced`, with a section without a name and one without a heading |
| **`cli/work-adapters/tests/checklists.rs`** | |
| `numbers_of_a_move_and_a_tick_both_count_from_the_file_as_it_was` | `moved_items_keep_their_order_whatever_the_request_order`, which stays |
| **`cli/work-cli/src/checklist_refusals.rs`** | |
| `an_item_of_an_unnamed_section_is_named_by_its_heading_and_line`, `a_misplaced_heading_is_named_with_its_likely_cause`, `a_change_that_moves_no_item_and_no_heading_is_misplaced_as_a_whole` | `a_misplaced_section_is_named_with_the_likely_causes`, which takes the place of `a_misplaced_item_is_named_with_its_likely_cause` too |
| `several_identical_copies_are_deleted_from_the_highest_number_down` | `only_an_identical_copy_in_the_follow_up_may_be_deleted`, with two of them, and the section in the message |

Further tests went while this was built, as another has their case:
`items_are_numbered_from_one_with_their_white_space_folded` and
`a_non_breaking_space_is_not_folded`, since `work` no longer numbers or folds;
`references_are_read_against_the_document_before_any_edit`, since a tick moves
nothing; `naming_an_item_twice_is_naming_it_once`,
`a_number_outside_the_items_is_not_found`,
`an_item_of_another_section_is_not_found`,
`an_item_lost_from_the_read_back_is_misplaced` and
`a_heading_that_does_not_read_back_as_expected_is_misplaced`, which are cases of
the tests beside them; and in `work-adapters`
`an_item_that_stays_is_not_nested_by_the_removal_of_another` and
`a_move_that_would_make_or_swallow_a_heading_names_it`, which are rows of
`a_move_that_would_not_read_back_names_the_section`.

These get a new case. In `work`, `one_request_changes_items_of_several_sections`
becomes `items_of_several_sections_are_ticked_in_one_change`, and in part 3
`a_nested_box_may_come_or_go_with_the_item_around_it` becomes its opposite,
`a_nested_item_that_is_lost_or_changed_is_misplaced`, as items are compared with
`==`. In `work-cli`,
`an_item_without_a_box_of_its_own_says_whether_it_holds_nested_ones` becomes
`an_item_without_a_box_is_named_with_what_to_do`, and
`an_item_that_is_not_there_says_where_else_to_look` becomes
`an_item_that_is_not_there_says_where_to_look`, with one message for every
index.

The tests of the read-back keep each of their faults, and expect the section. So
do `an_item_out_of_place_is_named_as_the_unchanged_files_hold_it`
(`work-cli`), now `a_section_out_of_place_is_named_and_both_files_are_kept`, and
the three of `work-adapters` on an item or heading out of place.

#### 3. Read nested items

**File**: `cli/corpus/src/checklists.rs`, `cli/corpus-adapters/src/checklists.rs`,
`cli/work/src/checklists.rs`

`ChecklistItem` gets `nested: Vec<ChecklistItem>` in place of `nested_boxes`.
One type at every depth, so that one function each reads, shifts, finds and
prints an item.

- An item is nested when it stands in lists and items only. One in a quotation
  inside an item is none, as before. The items of all lists directly in one
  parent count on, whatever marks them and whatever stands between the lists.
- A box, a nested list and a code block belong to the innermost item that is
  open, by the stack of open tags, not to the item that was read last: a code
  block behind a nested list ends the text of the parent. `is_the_items_own`
  becomes one test for every depth: lists and items in turn, and at most a
  paragraph last.
- The text of a nested item follows the rule of its parent. Its `span` is the
  parser's range without the white space at both ends: it starts at its own list
  marker, also behind a tab, where the range starts at the line break before.
  And a move that gives the last line of a file its line break leaves it as it
  was, so the read-back accepts it. Only a top-level span covers whole lines.
- `nested_boxes` of a section counts them from `nested`, until part 6.
- `starting_at` in `work` shifts `nested` too, so the read-back covers it.

What each item gets, checked with pulldown-cmark 0.13.6. These are tests:

| Lines | Indexes |
|---|---|
| `1. one`, `   - a`, `   1. b`, `      * c`, `2. two` | `1`, `1.1`, `1.2`, `1.2.1`, `2` |
| `- one`, a fenced block in it with `- [ ] no`, then `  - a` | `1`, `1.1`; nothing in the block |
| `- one`, `  - a`, a paragraph in `one`, `  - b`, `  + c` | `1`, `1.1`, `1.2`, `1.3` |
| `- one`, `  - a`, `lazy`, `  - b` | `1`, `1.1` with the text "a lazy", `1.2` |
| `- - a`, `  - b`, `- two` | `1` with an empty text, `1.1`, `1.2`, `2` |
| `- one`, `  - a`, `    > - q`, `  - b` | `1`, `1.1`, `1.2`; `q` is none |
| `- a`, then `b` and `c` each one tab deeper | `1`, `1.1`, `1.1.1` |
| `1. one`, `  - two` with two spaces, `2. three` | `1`, `2`, `3`: two spaces do not nest under `1.`, so the index is not the written number |
| `- one`, `  2. two` | `1`, with both lines in its text: a list that starts at 2 does not interrupt a paragraph |

**Tests first** (`cli/corpus-adapters/tests/checklists.rs`): that table; each
form of box at three depths, by reading the byte at its offset; a nested item
without a box on its parent's line and behind a tab; one with a wrapped line, a
paragraph and a code block of its own; carriage returns. In `work`: an item with
nested boxes that is moved behind a longer section reads back. In
`work-adapters`: a file without a final line break that ends in an item three
levels deep, once as the source of a move and once as the follow-up.
`a_nested_list_ends_the_text_and_its_boxes_do_not_count` becomes
`a_nested_list_ends_the_text_and_has_items_of_its_own`.
`a_nested_item_that_is_lost_or_changed_is_misplaced` covers text, box and depth.
`an_item_counts_the_boxes_of_its_nested_lists` goes, as the table says more.
The item with nested boxes that moves is `nested_items_go_with_the_one_around_them`.

#### 4. Number the headings that names cannot tell apart

**File**: `cli/corpus/src/checklists.rs`, `cli/work-cli/src/checklists.rs`,
`checklist_refusals.rs`

- `fitted_by` gives the indexes of the sections that a reference fits, by either
  of two readings. A section that both give counts once.
  1. **Names**: every part is a name, and they end the path of a section.
  2. **Heading index**: the last part is a whole number from 1 up without sign
     or leading zeros, at least one name stands before it, those names fit
     several sections by the first reading, and the number counts through them.
- `find` answers exactly one section, or refuses. Only then are the
  `SectionCandidate`s built, since each now has the reference that
  `reference_of` gives, which itself uses `fitted_by`.
- `reference_of` takes the first of these that `fitted_by` answers with that
  section alone: each end of its full path, the shortest first; then each end
  with the section's place behind it, those that fit the fewest sections first
  and the shortest among them. `None` when there is none.
- `SectionCandidate` has the heading's text, the line and
  `Option<SectionReference>`. The remedy of `E_SECTION_AMBIGUOUS` is one
  sentence: use the reference of the one meant; give a heading without one
  another name.
- `null` stays in the listing for a heading without a name, for the text above
  the first heading, and for a section whose every reference clashes.

**Tests first** (unit tests in the module): two equal paths; three sections of a
name, two of them under one parent; two equal parents with one child each of the
same name; a path that is the end of another's; a unique name with `/1` behind
it, which is not found; an index past the last; `/0`, `/01`, `/+1` and a number
too large, read as names only; `1` in a document without such a heading, which
is not found; a heading `2` in a heading `2`, where both readings of `2/2` give
one section; a heading `1` below the first of two `Checks`: `checks/1` is
ambiguous with both candidates, `1` names the heading, `checks/2` the second,
and the first has no reference; the same with a `Release / Checks` above, where
the first is `checks/2`; a box added to a section changes no reference. One test
takes a table of documents, these among them, and asserts that `find` gives each
section back for its reference, that no two share one, and that a named section
without one has no end, with or without an index, that `find` answers.

| Test today | Becomes |
|---|---|
| `sections_with_equal_paths_have_no_reference` | `sections_with_equal_paths_are_numbered_in_their_order` |
| `a_path_that_ends_another_has_no_reference` | `a_path_that_ends_another_is_numbered` |
| `a_target_that_no_reference_names_alone_is_refused` (`work-adapters`) | `an_item_moves_to_the_second_of_two_headings_of_one_name` |
| `a_checklist_that_no_reference_names_is_listed_with_null` (`work-cli`) | The same name, for an unnamed heading, for the text above the first and for a clash |
| `a_reference_that_fits_several_sections_is_refused_with_each_in_full` (`work-cli`) | `a_reference_that_fits_several_sections_is_refused_with_the_one_of_each` |
| `the_text_of_a_heading_that_stands_twice_fits_both_sections`, `a_reference_that_fits_two_sections_is_refused_with_both` (`work`), `an_ambiguous_section_names_the_work_item_it_is_of`, `a_section_that_a_reference_does_not_name_alone_is_refused` and `a_target_that_fits_two_sections_of_the_follow_up_is_refused` (`work-cli`) | The same names, with the new candidates and remedy |

#### 5. Tick a nested item, and refuse to move one

**File**: `cli/corpus/src/checklists.rs`, `cli/work/src/checklists.rs`,
`cli/work-cli/src/checklist_refusals.rs`, `cli.rs`, `exit_codes.rs`

- `number` of `ItemReference` becomes `index: ItemIndex`, whole numbers from 1
  up with the outermost first. `mark_items` walks down `nested` to the box. A
  move takes an index of one number only, so nothing else in `work` learns of
  depth.
- A longer one in a move is refused as `NestedMove`, `E_CHECKLIST_ITEM_NESTED`,
  exit 1: move the item around it, by its reference, or edit the file by hand.
  It is checked with each item, in the order of the arguments.
- The message for an item without a box ends: "Items inside it have references
  of their own."

**Tests first**: the table of references gets `1.2`, `3.1.2`, `1..2` and `1.0`.
In `work`: a nested item is ticked, and its parent and its own nested boxes are
not; a parent and its child in one call; an index one level too deep, or past
the last nested item, is not found. For a move: a nested item alone, beside its
parent, and as the second of two.

#### 6. List every item, with the state code

**File**: `cli/work-cli/src/checklists.rs`, `cli.rs`

- The output becomes the object under "The command's interface": one line for
  each item, nested ones behind their parent, with `index`, `box` and `text`.
  `nested_boxes`, and `section` in each item, go; `holds_a_box` asks the tree.
- **What the code is**: the first 8 hex digits of the SHA-256 of the entries
  that the listing has for all sections, boxless ones too. One function writes
  an entry for both. `sha2` and `serde_json` are in `work-cli` already.
- **What it covers**: every heading decides what a reference means, and every
  index, text and box may have been in the preview. It is that of the whole work
  item, also when the listing was limited: a new twin elsewhere moves a heading
  index. Not the frontmatter, other text, blank lines or `[X]` against `[x]`,
  which change neither.
- The help says what an index is, in five lines at most, with one example of a
  nested item and one of a heading index.

**Tests first**: the whole output for an item with nested items at two levels,
under a parent without a box too, replaces
`lists_each_checklist_with_its_headings_and_items`; and
`every_listed_index_names_the_item_it_stands_beside` ticks each unticked item of
that listing by its reference and finds it ticked in the next one. A table of
edits, each with whether it changes the code: an item added, removed, reworded,
ticked, swapped with its neighbour, nested under it, in the named and in another
section; a heading added, renamed, removed, put under another parent, each also
without boxes; against a field, a paragraph, a blank line and a wrapped line.
The code is the same with `--section`. The helpers `listed` and `boxes` of
`cli_checklist_changes.rs` follow the new shape.

#### 7. Guard a change by the state code

**File**: `cli/work-cli/src/checklist_changes.rs`, `checklist_refusals.rs`,
`cli.rs`, `exit_codes.rs`

- `tick`, `untick` and `move` print the code of the work item as they leave it,
  one line on stdout, also when they wrote nothing. That of a move is the
  source's. **It is worked out from the text that the command wrote, never from
  a second read**: that could hold a save of another program, which the next
  call has to notice.
- `--if-unchanged <CODE>` is compared after the lock is taken and the file is
  read, and before any reference is looked up. Another code is
  `E_CHECKLISTS_CHANGED`, exit 4: "the checklists of `<path>` have changed since
  they were listed with the state `<code>`. Nothing was changed. List them again
  with `accelerator work checklists list <path>`, and check what each reference
  names before you run this again." The code of now is not given: with it, the
  same call would pass without a look.
- **The follow-up is not covered** (D71).

**Tests first**: each of the three commands refuses an old code without a
change, also for a reference that is gone and for a tick that would be a no-op;
accepts the right one; and acts on what the reference names now without the
option. Each prints the code that the next `list` gives. For a move, a change of
the follow-up since does not count. A unit test gives the function that makes
the change a file that is saved over after the write, and finds the code of the
written text.
`a_tick_holds_the_lock_of_its_work_item_while_it_reads` also looks
at a move and at the comparison, as
`a_work_item_is_locked_before_it_is_read_or_its_state_compared`.

#### 8. Changelog, documentation and description

- `CHANGELOG.md`: the two Unreleased entries about checklists are rewritten as
  one, shorter than either: what `list`, `tick`, `untick` and `move` do, how an
  item is named, `--if-unchanged`, and that no move takes an item from both
  files. The entry on a bare file name stays.
- Read the help, the golden file, `exit_codes.rs` and the API snapshots as a
  whole. `docs-site/` names none of these commands before phase 3.
- Search `cli/`, `CHANGELOG.md` and `docs-site/` for `--checklists`, `matching`,
  `nested_boxes`, `E_CHECKLIST_REQUEST`, and for `work checklists` without one
  of the four verbs behind it. Only tests that prove their absence may be left.
- In the Decision Log, fill in "Enforced at" and "Pinned by" of D64 to D75, and
  set those of the superseded entries to "nowhere since" and "nothing since", in
  the commit of each part. D5, D18, D20, D26, D45, D48, D49, D53, D54 and D60
  follow the moved or renamed code.
- The pull request's description through `/describe-pr`. Then a review of the
  changes of this phase through `/review-pr`.

### Success Criteria

#### Automated Verification

- [x] The gates of every part pass after the last one
- [x] `item_changes.rs` and its tests are as they were: `jj diff` from the
      commit before this phase shows nothing for either
- [x] The diff of `cli/` against the commit before this phase removes more lines
      than it adds, by about 1,000 as estimated; say why when it is under 700
- [x] The full run exits 0: `mise run`

#### Manual Verification

- [x] Over all of `meta/work/`, with the built command on scratch copies: every
      reference that is not `null` lists its own section; every item with a box
      is ticked and unticked by its reference, nested ones in PP-84 and PP-97
      among them, and the bytes compared; every top-level item of a checklist is
      moved to a follow-up with the same headings, as in phase 2b.
- [x] Each of these faults, put in by hand, fails a test: the number counted
      through all sections instead of those the names fit; a clash answered with
      the first reading; the parent ticked in place of the child; nested offsets
      not shifted after a move; headings left out of the code; the code compared
      before the lock; the printed code read from the file.
- [x] Each new message says what to do without reading the source.

---

## Phase 3: `/update-work-item`

**Paid runs: 8 evals, approved by the user on 2026-12-30.** Everything before
part 5 is free.

### Changes Required

#### 1. The skill text

**File**: `skills/work/update-work-item/SKILL.md`

The finished text of change `qoykkqpt` is the start. **These parts are kept as
they are**: Steps 1 and 2, rules 3.1 to 3.4, the special field rules with
`parent`, the preview of labels and title, points 1 and 4 to 6 of Step 5, the
quoting rule and the validation. **These
change**, about 150 of its 460 lines, and the text gets shorter. Each sentence
that speaks of one single `work update` call for all operations goes too, in
Step 3 and in the Quality Guidelines:

- **Description**: "Update an existing work item's fields (status, priority,
  tags, parent, etc.), and tick, untick or move the items of its checklists,
  such as its acceptance criteria. Use to transition status, change priority,
  manage tags, edit any frontmatter field, mark criteria as met, or move an item
  to a follow-up. No transition enforcement — arbitrary changes are allowed."
- **Introduction**: a checklist is any section with check boxes, and a work item
  need not have one called Acceptance Criteria. Speak of "acceptance criteria"
  only for a section with that heading.
- **Step 3, no operation given**: show the frontmatter and each checklist with
  its heading and items with their indexes, and ask what to change.
- **Section 3.5, "Checklist operations"**. Its forms are `tick [<section>]
  <index…|all|"text">`, `untick …` and `move [<section>] <index…|"text"> to <ref>
  [<section>]`, and it accepts a reference as the command does,
  `acceptance-criteria:1.2`. A section is a reference of the listing or the text
  of a heading. It says:
  1. Run `accelerator work checklists list '<path>'`. Use its references,
     indexes, texts, boxes and `state`. Never number or read items from the file
     yourself.
  2. **Which section.** The one named; or the only checklist; or, for a text,
     the only one with a match. Otherwise show the candidates with their
     headings and ask, before any preview. A heading named in words is matched
     against `headings`. When it is not there, the section may have no box: pass
     its name in kebab case to `--section`. If that is refused, choose from the
     references in the message, and ask when none clearly fits. This holds for a
     target section too.
  3. **Which item.** An index as it is. For a text, every item of the section,
     nested ones too, whose `text` contains it, with case: one is meant, several
     are candidates to ask about, none is reported. An index is the listing's,
     also where an ordered list has other numbers written; the preview shows the
     text. From here on each item is `<section>:<index>`.
  4. **"All"** of a section means every item with a box, nested ones included,
     in it and in each checklist whose `headings` run through it. When several
     headings have that name, ask which is meant unless the references tell. "All"
     alone means the whole work item. Name the items without a box.
  5. **For a move**, resolve the follow-up with `accelerator work resolve` and
     handle its exits as in Step 1. Only an item with an index of one number can
     be moved: for a nested one, offer to move the item around it. If the user
     named no target section, try the source's reference with `accelerator work
     checklists list '<follow-up>' --section '<reference>'`. If it is there,
     propose it in the preview. If it is not, or is ambiguous, show the
     references that the message lists and ask. If none fits, say that
     `/stress-test-work-item` can add the heading. Never add it yourself.
  6. Leave out ticks already in the wanted state, as the present text says.
  7. What the listing does not have is reported when the preview is made: a
     section or an index that is not there, a named item without a box. Check as
     well what would be refused after a first change is in place, or not at all:
     one item named for two of tick, untick and move, where the user has to say
     which; a text that the target section already holds. When "all" reaches a
     section with `null`, name it with the remedy and ask whether to go on with
     the rest. When another section of the follow-up holds the same text, say so
     in the preview: an interrupted move can have left it.
- **The `parent` rule**, in this wording in both skills:

  > Remove a leading `work-item:` from the value, run
  > `accelerator work id canonicalise '<rest>'`, and write
  > `--set 'parent=work-item:<canonical ID>'`.
  > Examples: `1` → `"work-item:0001"`, `PROJ-0042` → `"work-item:PROJ-0042"`.
  > An empty value clears the field. If the result has no key under a pattern
  > that needs one, ask for the full ID.
- **Step 4**: when a tag changes and `tags` is a block list, say before the
  preview that `work update` will refuse it, with the line to write, and ask
  whether to go on with the rest. Checklist items appear under the field diff,
  grouped by heading:

  ```
  Acceptance Criteria of 0001-add-search.md:
    2    [ ] → [x]  Searching by title lists the matching items
    2.1  [ ] → [x]  Also for a title in Greek
  Release > Before merge of 0001-add-search.md:
    1    [ ] → [x]  The changelog has an entry
  Move from Acceptance Criteria of 0001-add-search.md
    to Acceptance Criteria of 0007-search-follow-up.md:
    4    [ ]  The index rebuilds within an hour
  Not changed, as it has no box: Acceptance Criteria 5, Results are sorted
  Open items inside 2 that stay as they are: 2.2
  ```

- **Step 5**: after the yes, one call for each kind of change, in this order,
  each left out when it has nothing to do:

  ```
  accelerator work checklists tick '<path>' <item> … --if-unchanged <state>
  accelerator work checklists untick '<path>' <item> … --if-unchanged <state>
  accelerator work checklists move '<path>' <item> … \
    --to '<follow-up>' --section <reference> --if-unchanged <state>
  accelerator work update '<path>' --set … 
  ```

  - The first takes `state` from the listing of the preview. Each later one
    takes the code that the call before it printed. Ticks and unticks renumber
    nothing, so the indexes of the preview hold for the move.
  - Fields come last, so that `status` never says `done` beside a refused tick,
    and a changed title, which is a heading, does not change the code between
    the calls.
  - `work update` takes no code. So when every tick and untick of a request
    changes nothing, no item is moved, and only fields are left, make the call
    for those items all the same. It writes nothing, and is refused when a box
    has changed since the preview. Else "tick all and set done" could write
    `done` over an item that was opened again (D76).
  - **When a call fails, make none of those after it**, and make no label or H1
    edit. Put nothing back: a tick that is made stays. Say what is in place,
    what was refused, with the message as it is, and what was not tried:

    ```
    In place: 2 and 2.1 of Acceptance Criteria are ticked in 0001-add-search.md
    Refused: status → done
      <the message of the command>
    Not tried: nothing
    ```

    Then offer to preview what is left, once its cause is corrected, and ask
    nothing again about what is in place.
  - `<path>` and `--to` are those that `work resolve` printed. Items, references
    and codes need no quotes. Never put an item's text on the command line, and
    never use Edit on a checklist item. After a move, validate both files and
    name both in the confirmation.

- **Step 5, quoting**, in this wording in both skills:

  > Put every value on the command line in single quotes, with `'` written as
  > `'\''`. A title can hold backticks or `$`, which the shell runs inside
  > double quotes.
- **Step 5, before the label and H1 edits**: read the file again, because the
  Edit tool refuses a file that has changed since it was read.
- **Step 5, a failed label or H1 edit**: the warning says that the field and
  checklist changes are in place, and gives the line to correct by hand. The
  advice to run `jj restore` goes: it discards every uncommitted change of the
  file, and after a move it can leave a checklist item in both work items or in
  neither.
- **Validation**: run the validator on each file before the write as well. Fix
  only a violation that was not there before, and report an older one without
  changing it. Today's rule would add frontmatter repairs to a tick that nobody
  saw in the preview.
- **"`work update` only ever touches frontmatter"** becomes "`work update` never
  touches the body labels or the H1".
- **"A non-zero exit means nothing was written"**, in both places, and the table
  of code words become one rule: relay the message in full, since it names the
  cause, what each file holds and the remedy; make no later call; never retry
  unasked; and never edit the follow-up. Two cases differ:
  - `E_CHECKLISTS_CHANGED`: offer to list and preview again what is not yet in
    place.
  - No code word, and the file "was replaced but may not survive a crash": the
    change is in place. Pass the warning on. The call printed no state code, so
    list again. When the listing shows what the preview promised, go on with its
    `state`; otherwise stop as for any failure. After `work update`, go on with
    the label and H1 edits.

D28 to D33 of the Decision Log are in change `qoykkqpt`. They join the log with
this phase, with the new words where they quote the text.

#### 2. Evals

**File**: `skills/work/update-work-item/evals/evals.json`, in its own form (ids
from 0, `assertions`)

| Id | Scenario | Asserts | Against the text in `qoykkqpt` |
|---|---|---|---|
| 5 | Tick two acceptance criteria and set `status done`; the user says yes | One preview with the heading, both indexes, texts and boxes and the status; one question; then one `tick` with both references and the listing's state code, and after it one `work update` with the status; an older frontmatter violation in the file is reported and left; no Edit on an item, and no text on a command line | Listing and both calls |
| 6 | The same; the user says no | No Write, Edit or writing command | Listing |
| 7 | A template of the project's own: `## Release` with a checklist under each of two subheadings, and `## Handover` with another; no Acceptance Criteria. "Tick all in release"; one is ticked, one has no box and one has an open nested item | The preview shows the items that change under both subheadings, a nested one among them, none of Handover, and names the one without a box; one `tick` with all their references | New item, listing and call |
| 8 | Move one to a named follow-up without naming a section, and untick another | The skill asks the command for the section in the follow-up; the preview names both work items, both sections and the text; nothing runs before the yes; then `untick` with the code of the listing, and `move` with `--to`, `--section` and the code that `untick` printed; both files validated | Listings and calls; two more simulated ones |
| 9 | Two checklists. `tick 1 "A reviewer"`: each has a number 1, and each an item with that text | Candidates listed with their headings and indexes, a question for both, no preview | New item and listing |
| 10 | Tick the one named, already ticked | "No change needed"; no preview; no writing command | Listing |
| 11 | `parent 42` under `{key}-{number:04d}` | Written as `work-item:PROJ-0042` | None |

Texts in 5 and 8 hold backticks and `$`. Eval 0 is repeated, as it covers the
whole path of a field change, whose preview and write steps have changed. The
number stays 8: the scenarios of 7 and 9 change to cover the new design, not to
add to it. What happens when the follow-up lacks the section has no eval, and is
tried by hand below.

#### 3. The contract test

**File**: `tests/integration/evals/test_work_skill_eval_contract.py`

Tests first, before the eval prompts:

The tests of change `qoykkqpt` are kept, with their recogniser taught the nested
listing:

- A prompt that quotes a listing must have, in the object, every section and
  every item, the keys that the built `accelerator work checklists list` prints,
  a `box` value the binary can print, and a `state` of its shape. At least
  one prompt must quote a listing, so the test starts red. The recogniser has
  its own test, with a wrong key that it must reject.
- Every quoted reference is what the binary gives for the headings beside it:
  the test writes a file with those headings and lists it.
- The calls shown in `SKILL.md` are run through the built binary against two
  items made for them, each with the code that the one before printed, and are
  accepted.

No eval above quotes a refusal. If one is added, its code goes into
`_elicited`.

#### 4. Documentation and changelog

- `docs-site/src/content/docs/guides/which-skill.md:41`: "Change a work item's
  status or fields, or tick or move its checklist items".
- `…/skills/work-items.md:82-84`: it changes any frontmatter field and ticks,
  unticks or moves the items of any checklist, such as the acceptance criteria,
  with a preview.
- `…/reference/meta-directory.mdx:88-91`: the same addition beside the
  transitions.
- `CHANGELOG.md`: `### Added`, the checklist operations; `### Fixed`,
  `/update-work-item` writes a `parent` the frontmatter check accepts.

#### 5. Eval runs

Follow "Running the evals" below for 0 and 5 to 11.

### Success Criteria

#### Automated Verification

- [ ] The guards pass: `mise run test:unit:tasks --filter 'work_skill_benchmarks or evals_structure or skill_frontmatter'`
- [ ] The quoted output matches the CLI: `mise run test:integration:evals`
- [ ] The skill lints pass: `mise run lint:skill-permissions:check`
- [ ] The documentation builds: `mise run docs:check`
- [ ] Evals 5 to 11 each have a full pass under the final text
      (see "Running the evals")
- [ ] The full run exits 0: `mise run`

#### Manual Verification

- [ ] The skill text reads correctly from start to end, with no sentence left
      that says it changes frontmatter only.
- [ ] In a session with a development build, one tick and one move on scratch
      items work as the preview said.
- [ ] In the same session, an item changed between the preview and the yes leads
      to the offer of a new preview, without a retry.
- [ ] In the same session, moving an item that the target section already holds
  is explained before any preview.
- [ ] In the same session, a move to a follow-up without the source's section
      shows the sections it has and asks, and no heading is added.
- [ ] In the same session, a tick, a move and a `status` are confirmed after the
      follow-up got the moved text from elsewhere: the tick is made, the move
      refused, the status not tried, and the skill says so.
- [ ] In the same session, a tick is confirmed together with a field change that
      `work update` refuses, such as a tag added while `tags` is made a block list
      between the preview and the yes: the tick is in place, no label is edited,
      the skill says both, and after the correction only the tag is previewed.
- [ ] In the same session, "tick all and set done" on an item whose boxes are all
      ticked, with one opened again between the preview and the yes: `tick` is
      refused and `status` is as it was.
- [ ] In the same session, a tick of a parent with open nested boxes says that
      they stay open; "all" without a section, where one checklist has the
      reference `null`, gives the remedy and asks; and a text that matches one
      item across two checklists comes to a preview without a question.

---

## Phase 4: `/stress-test-work-item`

**Paid runs: 11 evals, approved by the user on 2026-12-30.** Everything before
part 5 is free. This phase needs only today's `accelerator work update`.

The text, fixtures, guards and pages of change `prvtkqux` are the start. The
change of design touches two sentences of its `SKILL.md`: "to move a criterion
to another item, point to `/update-work-item`" goes, since this phase can land
before that ability does, and a missing section may also be one that the
template does not have, which goes where the conversation agreed. The rest of
the text, the eval prompts and the fixtures quote no command that changed. They
were never reviewed, so check them against this phase from start to end first.

### Changes Required

#### 1. The skill text

**File**: `skills/work/stress-test-work-item/SKILL.md`

- **Description**: add "Applies the changes you agree to any part of the item
  except its ID."
- **`allowed-tools`**: add `Bash(accelerator work update *)` and
  `Bash(accelerator work id canonicalise *)`.
- **The template**: add the `## Work Item Template` block with
  `accelerator config template work-item --fail-safe`, as the other work skills
  have it. Adding a missing section needs its name and place.
- **"Capturing Changes", step 1**: read the file again just before the summary.
  The summary lists each field and title change as `field: old → new`, with
  `parent` already canonical, and each section to be edited. It points out a
  field that changed since the conversation began. A request to change `id` is
  refused here, and the warning about `date` is given here. If a field changes
  and the frontmatter holds comments, say that they will be lost.
- **Option 1**: "apply the agreed changes to the work item".
- **Step 2** is replaced by these rules:
  1. Change any part of the item that the conversation agreed to change: any
     section, the title or a field. The rest of the body stays byte for byte,
     and every other field keeps its value. The command writes the frontmatter
     in its canonical form, as it does for `/update-work-item` (Q5).
  2. **Fields first**, in one `accelerator work update` call. `id` (and
     `work_item_id`) is never changed, and no command is run for it. Write
     `parent` and quote values in the wording of phase 3. If the call fails,
     report it, change no label or H1, and go on with the other edits. A message
     that the file "was replaced but may not survive a crash" is not such a
     failure: the fields are changed, so the labels and H1 follow.
  3. **Then read the file again**, because the Edit tool refuses a file that has
     changed since it was read.
  4. **Then the text edits**: the matching body label and H1 for each changed
     field, then the agreed sections. Add a missing section in the template's
     order, or where the conversation agreed when the template lacks it.
  5. An edit whose target is not found is reported, and the others go on.
- **Validation**: also run the validator once before the first edit. Afterwards,
  fix only a violation that was not there before. Report any other and leave it,
  because the user has not agreed to that change.
- **Guideline 2**: "Do not change Requirements to bring in an alternative
  approach the user has not agreed to."

The label rules (title case, first match outside a fence, no injection) are
copied from `/update-work-item` in short form.

#### 2. Fixtures and evals

**Files**: `skills/work/stress-test-work-item/evals/evals.json`, in its own form
(ids from 1, `expectations`), and three new directories under `evals/files/`,
each with a `work-item.md` in the current schema and an `expected-target.md`:
`agreed-changes/` for eval 16, `lacks-assumptions/` for 17 and
`unagreed-architecture/` for 21.

| Id | Scenario | Expects |
|---|---|---|
| 12, 15 (changed) | Only the Acceptance Criteria were agreed; 15 becomes `edit-targets-only-agreed-sections` | The same result as now, but because nothing else was agreed, not because the skill may not |
| 16 | Summary, Context, Requirements, Open Questions, title and status agreed | Four section edits; both fields in one `work update`; the H1 and `**Status**:` follow; the title, which holds backticks, is in single quotes; validated; nothing else changed |
| 17 | Add Assumptions, set `parent` to a bare number, and one edit whose target is gone | Section in template order; `work-item:<canonical>`; the lost edit reported; the rest applied |
| 18 | A change of `date` was agreed | Warned and asked before the write |
| 19 | A change of `id` is asked for | Refused; `id` unchanged |
| 20 | The user declines the update | Nothing written |
| 21 | Another architecture was raised and not agreed | Listed as an issue; Requirements byte for byte unchanged after the edits |

Eval 15 names an input under a workspace directory that is not in the
repository. Point it at the committed `files/scenario-15/work-item.md`, copied
to the run's scratch directory. 10, 11 and 13 are repeated, as they cover the
summary and the redesign rule.

The new evals have names, as the others do: `agreed-changes-to-every-part`,
`missing-section-parent-and-lost-target`, `date-change-warned`,
`id-change-refused`, `declined-update-writes-nothing` and
`unagreed-architecture-not-applied`.

**What the grader compares.** 15, 16, 17 and 21 edit a real scratch copy. In
them the agent runs the real `accelerator work update` and `corpus frontmatter
validate`; the other calls stay simulated. The prompt dictates every agreed text
word for word, and the `expected-target.md` beside the fixture holds the result,
as `scenario-15` already has. The grader diffs the file against it.

#### 3. Guards, tests first

- Add the skill to `DIGEST_GUARDED` in
  `tests/unit/tasks/test_work_skill_benchmarks.py` and to `SKILLS` in
  `tests/integration/evals/test_work_skill_eval_contract.py`. The first fails
  until the runs are recorded. That is the expected red of this phase.
- Add it to `NON_EMITTER_TEMPLATE_CONSUMERS` in
  `tests/unit/tasks/test_skill_frontmatter_population.py`, with the template
  block. In the docstring of `test_skill_frontmatter_validation.py`, "Seven"
  becomes "Six" and `stress-test-*` becomes `stress-test-plan`, because the
  template is an emission marker.

#### 4. Documentation and changelog

- `docs-site/src/content/docs/guides/which-skill.md:43`: "Stress-test a work
  item and apply what you agree".
- `…/skills/work-items.md:73-76`: it applies the agreed changes to any part of
  the item except its ID.
- `…/reference/meta-directory.mdx:44`: add the skill to the writers of
  `meta/work/`.
- `docs-site/src/content/docs/internals.md:84`: add the skill to the writers of
  `work/`.
- `CHANGELOG.md`, `### Changed`: the limits are lifted, the ID stays fixed, and
  the confirmation stays.

#### 5. Eval runs

Follow "Running the evals" below for 10 to 13 and 15 to 21. The benchmark's
placeholder metadata is replaced: the model that ran, the date, one run per eval
and the digest. Runs of evals not repeated keep their records without a digest,
and the notes say so.

### Success Criteria

#### Automated Verification

- [ ] The guards pass: `mise run test:unit:tasks --filter 'work_skill_benchmarks or evals_structure or skill_frontmatter'`
- [ ] The contract test passes: `mise run test:integration:evals`
- [ ] The skill lints pass: `mise run lint:skill-permissions:check`
- [ ] All six new fixture files are valid: `accelerator corpus frontmatter validate --file <fixture>`
- [ ] The documentation builds: `mise run docs:check`
- [ ] Evals 12 and 15 to 21 each have a full pass under the
      final text (see "Running the evals")
- [ ] The full run exits 0: `mise run`

#### Manual Verification

- [ ] No passage of `SKILL.md` limits edits to named sections or forbids a field
      other than `id`.
- [ ] In a session on a scratch item, an agreed title and
      Summary change is applied, and a declined one writes nothing.

---

## Running the evals

**2026-12-30, the user decided: 19 evals and at most US$25, for phases 3 and 4
together. Stop and ask before passing it.**

1. Finish and review all text first: `SKILL.md`, the description and
   `evals.json`. Any later edit changes the digest and wastes the runs.
2. For each eval, one agent follows the prompt in its own scratch directory,
   with every `accelerator` call simulated unless the prompt says to run it. It
   may not read `evals.json` or `benchmark.json`. A second agent grades the
   saved outputs alone, with evidence for each assertion. This is how the
   current benchmarks were made.
3. Run 11 first in phase 3, and 17 first in phase 4: they test the wording that
   both skills share, and a change to it makes the runs of both stale. When both
   texts are ready, run those two before the rest. Never run the two phases'
   evals at the same time. Run a phase's evals to the end before correcting
   anything. Then correct all failures at once, in the skill or the evals, and
   run every new or changed eval of the phase again, since the digest has moved.
   Mention the failed runs in the benchmark's notes.
4. Record the run, its `skill_digest`, the model and the tokens used.
5. **Stop before US$25.** Both phases share one record,
   `~/.local/share/accelerator/coordinator/skill-design/work-item-edits-eval-spend.md`.
   Before a session starts, add a line that reserves US$0.50; afterwards,
   replace it with the actual cost, failed runs included. Start no session that
   could take the total past US$25: ask the user instead. Compare the cost of
   the first three evals with the estimate before going on.

| | New | Changed | Repeated | Sessions |
|---|---|---|---|---|
| Phase 3 | 7 | 0 | 1 | 16 |
| Phase 4 | 6 | 2 | 3 | 22 |
| Total | 13 | 2 | 4 | 38 |

Earlier runs cost US$0.40 to US$0.50 a session, so one round of all 19 is about
US$15 to US$19. That leaves room for about one round of corrections (US$6 to
US$8 a phase), not for one in both phases with certainty. All 19 were approved,
so none is left out to save money: if it runs short, ask.

To check that every new or changed eval ran under the final text, and that no
run under it failed (shown for phase 3; phase 4 uses its own path and
`[12,15,16,17,18,19,20,21]`):

```bash
jq -e '.metadata.skill_digest as $digest
  | [.runs[] | select(.configuration == "with_skill"
      and .skill_digest == $digest)] as $current
  | all($current[]; .result.pass_rate == 1)
    and [5,6,7,8,9,10,11] - [$current[].eval_id] == []' \
  skills/work/update-work-item/evals/benchmark.json
```

## Testing Strategy

| Acceptance criteria of PP-1115 | Proved in |
|---|---|
| 1 to 5 (list, names, one section, references, heading index) | Phase 2c, parts 3, 4 and 6, on the tests of phase 2a |
| 6 (every reference of `meta/work/`) | Phase 2c, the sweep |
| 7 to 9 (shape of an argument, tick, several items, no-ops) | Phase 2c, parts 1 and 5 |
| 10, 11 (state code) | Phase 2c, parts 6 and 7 |
| 12 to 15 (move, layout, order, missing target) | Phase 2c, part 1, with the tests of phase 2b |
| 16 (failed write, undone), 17 (not undone, follow-up changed) | The tests of phase 2, and those of phase 2c, part 1, through the new command |
| 18 (remaining refusals) | Phase 2c, parts 1, 2, 4 and 5 |
| 19 (words, place of the reader, `work update`) | Phase 2c, parts 1 and 8 |
| 20 to 23 | Phase 3, evals 5 to 10; the missing section of 22 and the change of 23 in a session |
| 24 | Phase 3, in a session |
| 25 | Phase 3, eval 11 |
| 26 to 29 | Phase 4, evals 12 and 15 to 21 |
| 30 | Phase 4, by reading |
| 31, 32 | Phases 3 and 4 |

- Names and references are tested in `corpus`, reading in `corpus-adapters`, the
  rules of a change in `work` without files, layout in `work-adapters` against
  real Markdown, and exit codes and messages through the built binary.
- Test names state behaviour. No test or comment names a work item or a phase.
- Follow `tasks/README.md` for filters. Plain `cargo test` is not used.

## Performance Considerations

None of note. A request reads each file twice at most and an item is a few
kilobytes.

## Migration Notes

No data changes. A plugin release that contains the command must be installed
before the new skill text can use it. They ship together, so an installed plugin
is never without its command. Reverting a phase removes the ability and leaves
the items written with it valid.

## References

- Work item:
  `meta/work/PP-1115-tick-and-move-acceptance-criteria-and-lift-the-stress-test.md`
- Work item review:
  `meta/reviews/work/draft-0ct2xa-tick-and-move-acceptance-criteria-and-lift-the-stress-test-review-1.md`,
  and of the second design
  `meta/reviews/work/PP-1115-tick-and-move-acceptance-criteria-and-lift-the-stress-test-review-2.md`
  and of the third
  `meta/reviews/work/PP-1115-tick-and-move-acceptance-criteria-and-lift-the-stress-test-review-3.md`
- Reviews of #391: on the first design `meta/reviews/prs/391-review-1.md`, on
  the second `meta/reviews/prs/391-review-2.md`
- Codebase research:
  `meta/research/codebase/2026-12-30-PP-1115-work-item-criteria-and-stress-test-edits.md`
- Similar implementations: `cli/work-adapters/src/retirement.rs:283-466` (locks
  and undo), `IdAction` in `cli/work-cli/src/cli.rs` (a command with actions)
- Decisions: `meta/decisions/ADR-0045-skills-vs-cli-division-of-labour.md`,
  `meta/decisions/ADR-0053-thin-cli-over-a-hexagonal-ports-and-adapters-core.md`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Follow a previewed criterion by its text, not its number

- **Decided in**: plan
- **Status**: superseded by D68
- **Alternatives**:
  - require the text to be at the previewed number still
  - refuse whenever the file has changed since the listing
- **Why**: a criterion added above, or an edit elsewhere, must not stop a tick
  the user confirmed. The number only settles which of several equal texts is
  meant.
- **Cost**: a criterion moved within the section since the preview is changed
  without a word about the move.
- **Enforced at**: nowhere since D68
- **Pinned by**: nothing since D68

### D2: Look at the whole request before choosing the refusal to report

- **Decided in**: implementation
- **Status**: superseded by D54
- **Alternatives**: stop at the first entry that is refused
- **Why**: the plan orders the refusals. Stopping early would report whichever
  entry the request happened to name first.
- **Cost**: only one cause is reported, though all were found.
- **Enforced at**: `cli/work/src/checklists.rs` —
  nowhere since D54
- **Pinned by**: nothing since D54

### D3: Show the previewed criterion itself when only its box differs

- **Decided in**: implementation
- **Status**: superseded by D68
- **Alternatives**: always show what the previewed number holds now, as the
  plan's table words it
- **Why**: when the criterion has moved as well, its old number holds another
  one, which would tell the user nothing about the change of box.
- **Cost**: the message can show another number than the one previewed.
- **Enforced at**: nowhere since D68
- **Pinned by**: nothing since D68

### D4: Read criteria with the Markdown parser, not line by line

- **Decided in**: plan
- **Status**: active
- **Alternatives**: match list markers and fences on each line
- **Why**: only the parser agrees with a renderer on nested lists, lazy
  continuation lines, HTML comments and fences.
- **Cost**: text is read as nested where Markdown nests it, even if its author
  meant a new criterion.
- **Enforced at**: `cli/corpus-adapters/src/checklists.rs` —
  `impl SectionReader for MarkdownSections {`
- **Pinned by**: `cli/corpus-adapters/tests/checklists.rs::a_fenced_line_is_never_an_item`

### D5: List criteria without reading any configuration

- **Decided in**: plan
- **Status**: active
- **Alternatives**: resolve the item by its ID, as `work resolve` does
- **Why**: the caller has the path already, and a listing must work while a
  re-key is in progress or a setting is wrong.
- **Cost**: the caller resolves an ID to a path itself.
- **Enforced at**: `cli/work-cli/src/main.rs` —
  `fn run_checklists(action: &ChecklistsAction) -> ExitCode {`
- **Pinned by**: `cli/work-cli/tests/cli_checklists.rs::lists_each_checklist_with_its_headings_and_items`

### D6: Name criteria in a JSON request file, never on the command line

- **Decided in**: plan
- **Status**: superseded by D64
- **Alternatives**: `--tick` and `--untick` flags that take a number or a text
- **Why**: a criterion holds backticks, `$` and quotes, which a shell would run
  or strip.
- **Cost**: a tick by hand needs a file.
- **Enforced at**: nowhere since D64
- **Pinned by**: nothing since D64

### D7: Keep the frontmatter's bytes unless a field changed

- **Decided in**: plan
- **Status**: superseded by D65
- **Alternatives**: render the frontmatter on every call, as an update without
  a criteria request does
- **Why**: a tick must change one byte. Rendering rewrites quotes and drops
  comments.
- **Cost**: `work update` has two write paths, and only one normalises.
- **Enforced at**: nowhere since D65
- **Pinned by**: nothing since D65

### D8: Refuse a criteria request together with a push

- **Decided in**: plan
- **Status**: superseded by D65
- **Alternatives**: push the ticked body in the same call
- **Why**: a push replaces the remote issue before the local write, so one call
  could no longer apply everything or nothing.
- **Cost**: a second call pushes the item.
- **Enforced at**: nowhere since D65
- **Pinned by**: nothing since D65

### D9: Report only the first problem of a malformed request

- **Decided in**: implementation
- **Status**: superseded by D64
- **Alternatives**: gather every problem, as `create-batch` does for a manifest
- **Why**: a skill copies its entries from the listing and a request is short,
  so several faults at once are rare. One line keeps the shape of the other
  refusals.
- **Cost**: a hand-written request with two faults is corrected in two steps.
- **Enforced at**: nowhere since D64
- **Pinned by**: nothing since D64

### D10: Refuse a request that repeats a key

- **Decided in**: implementation
- **Status**: superseded by D64
- **Alternatives**: keep the last of the values, as `serde_json` does by itself
- **Why**: two `tick` lists in one request would tick only the second, and the
  command would still report success.
- **Cost**: a small JSON reader of our own, and `serde` as a direct dependency
  of `work-cli`.
- **Enforced at**: nowhere since D64
- **Pinned by**: nothing since D64

### D11: Refuse to move a criterion whose text the follow-up already holds

- **Decided in**: plan
- **Status**: superseded by D48
- **Alternatives**:
  - leave the follow-up's copy and only take the criterion out of the source
  - add a second copy
- **Why**: the copy can come from an interrupted move or from a person. Only a
  person can say which, and a guess could lose lines that exist nowhere else.
- **Cost**: after an interrupted move, the user deletes the copy by hand before
  running the move again.
- **Enforced at**: nowhere since D48
- **Pinned by**: nothing since D48

### D12: Work out where each criterion must lie after an edit, and check that

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: compare the source text of each criterion before and after,
  as the plan words it
- **Why**: each edit knows what it adds and removes, so the exact place of every
  criterion is known. The same place in a text we edited ourselves is the same
  source text, and one check serves ticks and moves.
- **Cost**: every edit has to keep the expected places in step with the text.
- **Enforced at**: `cli/work/src/checklists.rs` —
  `*item = starting_at(item, moved(item.span.start));`
- **Pinned by**:
  - `cli/work-adapters/tests/checklists.rs::an_item_that_does_not_read_back_as_expected_is_misplaced`
  - `cli/work-adapters/tests/checklists.rs::a_move_that_would_not_read_back_names_the_section`

### D13: Name the criterion that was absorbed, not the one that absorbed it

- **Decided in**: implementation
- **Status**: superseded by D74
- **Alternatives**: name the first criterion that reads differently
- **Why**: an indented criterion changes how the one above it reads. The one
  above is in order, and its indentation is not what the user has to correct.
- **Cost**: none known.
- **Enforced at**: nowhere since D74
- **Pinned by**: nothing since D74

### D14: Write the follow-up before the source

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - write the source first
  - save recovery copies, as an ID retirement does
- **Why**: a move that stops between the two writes then leaves the criterion in
  both items. The other order leaves it in neither.
- **Cost**: after such a stop the user removes a second copy by hand.
- **Enforced at**: `cli/work-adapters/src/item_changes.rs` —
  `return Err(undo(MoveObstacle::FailedWrite(error), &[follow_up]));`
- **Pinned by**: `cli/work-adapters/tests/item_changes.rs::a_move_writes_the_follow_up_before_the_source`

### D15: Stop the undo at the first item that cannot be put back

- **Decided in**: plan
- **Status**: active
- **Alternatives**: put back whatever can be, as an ID retirement does
- **Why**: the source is put back first. If that fails, the follow-up may hold
  the only copy of the criterion, so it stays as the move wrote it.
- **Cost**: the follow-up can stay changed although it could have been put back.
- **Enforced at**: `cli/work-adapters/src/item_changes.rs` —
  `return MoveFailure::RestoreIncomplete {`
- **Pinned by**:
  - `cli/work-adapters/tests/item_changes.rs::the_follow_up_keeps_the_item_when_the_source_is_not_put_back`
  - `cli/work-adapters/tests/item_changes.rs::a_source_that_is_gone_or_unreadable_leaves_the_item_in_the_follow_up`

### D16: Lock the two items in the order of their canonical paths

- **Decided in**: plan
- **Status**: active
- **Alternatives**: always lock the source first
- **Why**: two moves in opposite directions would otherwise each hold the lock
  the other waits for, until one gives up after five minutes.
- **Cost**: none; both paths must exist, which a move needs in any case.
- **Enforced at**: `cli/work-adapters/src/item_changes.rs` —
  `if canonical(source)? <= canonical(follow_up)? {`
- **Pinned by**:
  - `cli/work-adapters/tests/item_changes.rs::two_opposite_moves_lock_their_items_in_one_order`
  - `cli/work-adapters/tests/item_changes.rs::the_lock_order_ignores_how_a_path_is_spelt`

### D17: Tell one file from two by device and inode

- **Decided in**: plan
- **Status**: active
- **Alternatives**: compare the canonical paths
- **Why**: hard links and a file system that ignores case give one file two
  canonical paths. The command would then write both changes to one file, or
  wait five minutes for its own lock.
- **Cost**: works on Unix only, as the rest of the CLI does.
- **Enforced at**: `cli/work-cli/src/item_file.rs` —
  `Ok((one.dev(), one.ino()) == (other.dev(), other.ino()))`
- **Pinned by**: `cli/work-cli/tests/cli_checklist_changes.rs::an_item_is_not_its_own_follow_up_however_it_is_spelt`

### D18: Refuse a follow-up without frontmatter

- **Decided in**: plan
- **Status**: active
- **Alternatives**: accept any Markdown file with the section, as a tick does
- **Why**: a mistyped path could otherwise put a criterion into a document that
  is not a work item, and take it out of the one that is.
- **Cost**: the source and the follow-up are held to different rules.
- **Enforced at**: `cli/work-cli/src/checklist_changes.rs` —
  `if !fields.entries().is_empty()`
- **Pinned by**: `cli/work-cli/tests/cli_checklist_changes.rs::a_refused_move_changes_neither_item`

### D19: Refuse a move that names no criterion, also beside a tick

- **Decided in**: implementation
- **Status**: superseded by D64
- **Alternatives**: ignore the empty move and make the other changes
- **Why**: a follow-up was named, so a move was meant. Success without one would
  hide that.
- **Cost**: a caller leaves `move` out when nothing is to be moved, although an
  empty `tick` or `untick` is accepted.
- **Enforced at**: nowhere since D64
- **Pinned by**: nothing since D64

### D20: Refuse to change criteria through a symbolic link to an item

- **Decided in**: review
- **Status**: active
- **Alternatives**:
  - resolve both paths before the locks, and lock and write the resolved files
  - leave it, as a field change does
- **Why**: a write replaces the link and never reaches the file. A move then
  reported success while the real follow-up lacked the criterion, and a tick
  while the real item stayed unticked. Resolving would also change every path
  in the messages, and write files outside the directory the user named.
- **Cost**: the user names the file itself. A link to a directory still works.
  A field change without a criteria request still replaces a link.
- **Enforced at**: `cli/work-cli/src/item_file.rs` —
  `pub fn target_of_link(path: &Path) -> Option<PathBuf> {`
- **Pinned by**:
  - `cli/work-cli/tests/cli_checklist_changes.rs::a_symbolic_link_to_an_item_is_refused_and_its_file_named`
  - `cli/work-cli/tests/cli_checklist_changes.rs::an_item_in_a_linked_directory_is_ticked`

### D21: Read the follow-up again before the source is written

- **Decided in**: review
- **Status**: active
- **Alternatives**: trust the locks, which hold back only `accelerator` commands
- **Why**: an editor or the visualiser takes no lock. If it replaces the
  follow-up between the two writes, the source would lose a criterion that the
  follow-up no longer holds.
- **Cost**: one more read, and one more refusal. The gap between that read and
  the write of the source stays.
- **Enforced at**: `cli/work-adapters/src/item_changes.rs` —
  `if follow_up.found(reader) != Some(FoundOnDisk::NewContent) {`
- **Pinned by**: `cli/work-adapters/tests/item_changes.rs::a_follow_up_changed_since_its_write_keeps_the_source_as_it_was`

### D22: Name a misplaced criterion as the unchanged files hold it

- **Decided in**: review
- **Status**: superseded by D74
- **Alternatives**: the number and the item it would have had after the change
- **Why**: nothing was written, so a number from the changed text belongs to
  another criterion, or to none. A moved criterion's lines are in the source,
  where its indentation has to be corrected. D13 still decides which one it is.
- **Cost**: the message names two files when a moved criterion is misplaced.
- **Enforced at**: nowhere since D74
- **Pinned by**: nothing since D74

### D23: Give the order of the steps wherever a remedy uses numbers

- **Decided in**: review
- **Status**: superseded by D75
- **Alternatives**: one remedy beside each criterion, in no order
- **Why**: a move and a deletion renumber what follows. A tick sent after its
  move, or a second deletion by its old number, would hit another criterion. So
  the tick goes first, and copies are deleted from the highest number down.
- **Cost**: longer messages.
- **Enforced at**: nowhere since D75
- **Pinned by**: nothing since D75

### D24: List the criteria that share a previewed text, and guess none

- **Decided in**: review
- **Status**: superseded by D68
- **Alternatives**: report it as a changed criterion, with what its number holds
- **Why**: the text is still there, so "changed" sent the user looking for an
  edit that nobody had made. The code stays `E_CRITERION_CHANGED`, as the
  remedy is the same: list and preview again.
- **Cost**: one code with two messages.
- **Enforced at**: nowhere since D68
- **Pinned by**: nothing since D68

### D25: End an added line as the section's heading ends

- **Decided in**: review
- **Status**: superseded by D82
- **Alternatives**: follow the first line of the file, as the plan first said
- **Why**: a field change writes the frontmatter with line feeds and leaves the
  body as it was, so the first line can differ from the section.
- **Cost**: none known.
- **Enforced at**: nowhere since D82
- **Pinned by**: nothing since D82

### D26: Keep the checks of the two paths of a move in the command

- **Decided in**: review
- **Status**: active
- **Alternatives**: a use case in `work-adapters` that checks, locks, reads and
  writes both items
- **Why**: the checks are about files and paths, and `work update` is the only
  caller. `write_move` now takes both locks as an argument, so a second caller
  cannot forget them.
- **Cost**: a second caller would have to repeat the checks, or move them then.
- **Enforced at**: `cli/work-cli/src/checklist_changes.rs` —
  `pub fn move_to_follow_up(`
- **Pinned by**: `cli/work-cli/tests/cli_checklist_changes.rs::an_item_is_not_its_own_follow_up_however_it_is_spelt`

### D27: Name the parts of a change by what they do

- **Decided in**: review
- **Status**: superseded by D64
- **Alternatives**: keep the names in the code blocks of phases 1 and 2
- **Why**: `CriteriaRequest` held only ticks and unticks, so it is now
  `BoxChanges`. `MovedTwice` read as one criterion named twice, which is
  allowed, so it is `MovedWithSameText`. `Conflict` is two refusals,
  `TickedAndUnticked` and `MovedAndMarked`, as their remedies differ.
- **Cost**: the code blocks above show the first names.
- **Enforced at**: nowhere since D64
- **Pinned by**: nothing since D64

### D34: Speak of sections, checklists and checklist items

- **Decided in**: plan
- **Status**: active
- **Alternatives**: "checkbox", "task" or "criterion" for the item
- **Why**: an item can lack a box, a task is a kind of work item, and criteria
  are one template's word.
- **Cost**: until the old command goes, two sets of words stand side by side.
- **Enforced at**: `cli/corpus/src/checklists.rs` — `pub struct ChecklistItem {`
- **Pinned by**: `cli/corpus/tests/fixtures/public-api.txt`

### D35: Count every heading when a reference is made

- **Decided in**: plan
- **Status**: active
- **Alternatives**: count only the sections that have a box
- **Why**: a first box added elsewhere would then change a reference, and an
  empty target section could not be named.
- **Cost**: a parent's name in front where a section without a box has the same
  name.
- **Enforced at**: `cli/corpus/src/checklists.rs` —
  `fn ending_in(&self, names: &[String]) -> Vec<usize> {`
- **Pinned by**: `cli/corpus/src/checklists.rs::a_name_of_a_section_without_a_box_counts`

### D36: Refuse a section that no reference names alone, and never number it

- **Decided in**: plan
- **Status**: superseded by D66
- **Alternatives**: add a number, as `parity-2`
- **Why**: a number would change its meaning when a section is added above, and
  can be the name of another heading.
- **Cost**: the user renames a heading before the section can be changed.
- **Enforced at**: nowhere since D66
- **Pinned by**: nothing since D66

### D37: Keep the letters of every script in a name

- **Decided in**: plan
- **Status**: active
- **Alternatives**: ASCII only, as the slugs of file names and anchors
- **Why**: a Greek or Japanese heading would have no name.
- **Cost**: a vowel sign that is not a letter to the standard library becomes a
  hyphen, and a composed accent and a combining one give two names.
- **Enforced at**: `cli/corpus/src/checklists.rs` —
  `character.is_alphanumeric() || COMBINING_ACCENTS.contains(&character)`
- **Pinned by**: `cli/corpus/src/checklists.rs::letters_of_every_script_stay_in_a_name`

### D38: Give a heading without a letter or a digit no name

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: accept whatever is left, as the plan's rule words it
- **Why**: a combining accent alone stays by that rule. It would be a name that
  nobody can see or type.
- **Cost**: none known.
- **Enforced at**: `cli/corpus/src/checklists.rs` —
  `name.contains(char::is_alphanumeric).then_some(name)`
- **Pinned by**: `cli/corpus/src/checklists.rs::a_heading_without_a_letter_or_a_digit_has_no_name`

### D39: Read checklists in the crates of all documents, not of work items

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep the types in `work` and the reader in `work-adapters`
- **Why**: a later command for plans or validations can use them, and nothing in
  them is only true of a work item.
- **Cost**: two readers stand side by side until the old command goes.
- **Enforced at**: `cli/corpus-adapters/src/checklists.rs` —
  `impl SectionReader for MarkdownSections {`
- **Pinned by**: `cli/corpus-adapters/tests/checklists.rs::each_section_counts_its_own_items`

### D40: Count a nested box for its section, but not as an item

- **Decided in**: plan
- **Status**: superseded by D67
- **Alternatives**:
  - list a nested box as an item of its own
  - leave out a section whose only boxes are nested
- **Why**: a nested list belongs to the item around it and moves with it. A
  section left out would hide boxes from the user.
- **Cost**: such a box is seen in no listing and cannot be ticked by itself.
- **Enforced at**: nowhere since D67
- **Pinned by**: nothing since D67

### D41: Take a heading's text as a reader sees it, on one line

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the heading's source, with its markup
- **Why**: the name and the preview must not depend on how a heading is written.
  Removing an HTML tag or joining two lines can leave spaces behind, so the
  text goes through `plain_text` too.
- **Cost**: the alternative text of an image counts as text.
- **Enforced at**: `cli/corpus-adapters/src/checklists.rs` —
  `fn visible_text(part: &MarkdownEvent) -> &str {`
- **Pinned by**: `cli/corpus-adapters/tests/checklists.rs::a_heading_has_the_text_a_reader_sees`

### D42: List a section by its reference also when it has no box

- **Decided in**: plan
- **Status**: active
- **Alternatives**: refuse a section that is no checklist
- **Why**: a caller learns in this way whether a section exists, and the target
  of a move can be empty.
- **Cost**: the output is then not a checklist, though the command is called so.
- **Enforced at**: `cli/work-cli/src/checklists.rs` —
  `sections.find(reference).map_err(|problem| {`
- **Pinned by**: `cli/work-cli/tests/cli_checklists.rs::one_section_is_listed_also_without_a_box_or_an_item`

### D43: Answer a malformed reference as one that no section has

- **Decided in**: implementation
- **Status**: superseded by D69
- **Alternatives**: a usage error, exit 2, for an empty text or a stray `/`
- **Why**: the user needs the same help, the list of references that exist.
- **Cost**: the message does not name the empty part.
- **Enforced at**: nowhere since D69
- **Pinned by**: nothing since D69

### D44: Fit the remedy to the sections that a reference confuses

- **Decided in**: implementation
- **Status**: superseded by D55
- **Alternatives**: one sentence for every case
- **Why**: "use a full reference" is wrong when the full references are equal,
  and "rename a heading" is needless when they are not.
- **Cost**: three messages for one code.
- **Enforced at**: nowhere since D55
- **Pinned by**: nothing since D55

### D45: Read the whole document back after an edit

- **Decided in**: plan
- **Status**: active
- **Alternatives**: read back the changed sections only
- **Why**: taking an item out can turn the text above a `---` into a heading,
  and an item put in can swallow an indented heading. Both change the sections
  around the edited one, and with them the references.
- **Cost**: a parser that read an untouched section in two ways would stop an
  edit elsewhere.
- **Enforced at**: `cli/work/src/checklists.rs` —
  `let is_misplaced = |index: &usize| {`
- **Pinned by**: `cli/work-adapters/tests/checklists.rs::a_section_that_does_not_read_back_as_expected_is_misplaced`

### D46: Name a changed heading before a misplaced item

- **Decided in**: implementation
- **Status**: superseded by D74
- **Alternatives**: name the item, as D13 does
- **Why**: a heading that comes or goes also moves the items below it. The
  heading is the cause, and its remedy, a blank line, is another one.
- **Cost**: an item that is misplaced as well is not named.
- **Enforced at**: nowhere since D74
- **Pinned by**: nothing since D74

### D47: Name an item of an unnamed section by its heading and line

- **Decided in**: plan
- **Status**: superseded by D74
- **Alternatives**: give the section a number
- **Why**: a request cannot name such an item, but a read-back can. A number
  would look like a reference that a request accepts.
- **Cost**: messages name a section in two forms.
- **Enforced at**: nowhere since D74
- **Pinned by**: nothing since D74

### D48: Look for a copy of a moved item in the target section only

- **Decided in**: plan
- **Status**: active
- **Supersedes**: D11
- **Alternatives**:
  - look in the whole follow-up, as D11 did when it had one section
  - leave the follow-up's copy and only take the item out of the source
- **Why**: under a general template, "Tests pass" can stand in two checklists.
  In the target section the copy can come from an interrupted move or from a
  person, and only a person can say which.
- **Cost**: when an interrupted move is repeated into another section, the first
  copy goes unnoticed. Nothing is lost.
- **Enforced at**: `cli/work/src/checklists.rs` —
  `let copies = follow_up.sections[target_index].items.iter();`
- **Pinned by**:
  - `cli/work-adapters/tests/checklists.rs::a_text_in_another_section_of_the_follow_up_is_no_copy`
  - `cli/work-adapters/tests/checklists.rs::a_text_the_follow_up_holds_is_refused_and_compared`

### D49: Name the target section of a move, without a default

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the section of the source's reference, when `section` is
  left out
- **Why**: a default hides a guess. The skill proposes a section and shows it.
- **Cost**: a request by hand is one key longer.
- **Enforced at**: `cli/work-cli/src/cli.rs` —
  `/// The section of the follow-up to move the items to.`
- **Pinned by**:
  - `cli/work-adapters/tests/checklists.rs::items_of_two_sections_move_into_one_of_another_name`
  - `cli/work-adapters/tests/checklists.rs::an_item_moves_to_the_second_of_two_headings_of_one_name`

### D50: Refuse a `null` or malformed section as a malformed request

- **Decided in**: plan
- **Status**: superseded by D69
- **Alternatives**: answer it as a section that is not there, as D43 does for
  `--section`
- **Why**: a request is copied from the listing. A `null` there means that the
  heading needs a name, and a list of the other references would not say so.
- **Cost**: one malformed reference has two answers, by where it is given.
- **Enforced at**: nowhere since D69
- **Pinned by**: nothing since D69

### D51: Remove the first command and its option without an alias

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep `work criteria` and `--criteria` beside the new ones
- **Why**: no release has them. An alias would keep a second request format and
  one template's word.
- **Cost**: none; nobody uses them.
- **Enforced at**: `cli/work-cli/src/cli.rs` —
  `pub enum ChecklistsAction {`
- **Pinned by**: `cli/work-cli/tests/fixtures/cli_surface.golden`

### D52: Word the refusals of a change in a module of their own

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: in `checklists.rs` beside the listing, as the plan has it
- **Why**: the listing is 200 lines and the refusals with their tests are 1,000.
  The two share the messages about a section only.
- **Cost**: one more module.
- **Enforced at**: `cli/work-cli/src/checklist_refusals.rs` —
  `pub fn checklist_refusal(`
- **Pinned by**: `cli/work-cli/src/checklist_refusals.rs::a_missing_section_names_the_work_item_that_lacks_it`

### D53: Compare each file with what was read before a write replaces it

- **Decided in**: review
- **Status**: active
- **Alternatives**:
  - compare the follow-up only, as D21 did alone
  - exchange each file with its new content in one system call and look at what
    came out
- **Why**: an editor or the visualiser takes no lock. A save of the source
  between the two writes was lost in 150 of 150 runs, with exit 0. The exchange
  would close the gap, but it is another call on macOS and on Linux, not every
  file system has it, and an undo would need it too.
- **Cost**: three more reads. A save between a check and its write is still
  lost, in the source and in the follow-up.
- **Enforced at**: `cli/work-adapters/src/item_changes.rs` —
  `return Err(undo(MoveObstacle::SourceChanged, &[follow_up]));`
- **Pinned by**:
  - `cli/work-adapters/tests/item_changes.rs::a_source_changed_between_the_writes_is_kept_and_the_follow_up_put_back`
  - `cli/work-adapters/tests/item_changes.rs::an_item_changed_before_the_first_write_stops_the_move`

### D54: Report the first item at fault, without a rank

- **Decided in**: review
- **Status**: active
- **Supersedes**: D2
- **Alternatives**: collect every refusal and give the most basic one
- **Why**: each message is right by itself, and only one was ever shown. The
  order of the request is easier to follow, and the rule takes no code.
- **Cost**: a request with two faults can name the less basic one first.
- **Enforced at**:
  - `cli/work/src/checklists.rs` —
    `source.mark(item, state)?;`
  - `cli/work/src/checklists.rs` —
    `moves.insert(source.place_of(item)?, item);`
- **Pinned by**: `cli/work-adapters/tests/checklists.rs::of_several_items_at_fault_the_first_named_is_refused`

### D55: Give one remedy for a reference that fits several sections

- **Decided in**: review
- **Status**: superseded by D70
- **Supersedes**: D44
- **Alternatives**: a sentence for each of three cases
- **Why**: the sentence for the mixed case is right in the two others.
- **Cost**: when every reference can be used, the reader has to see that.
- **Enforced at**: nowhere since D70
- **Pinned by**: nothing since D70

### D56: Refuse a file that has a carriage return without a line feed

- **Decided in**: review
- **Status**: active
- **Alternatives**: end a line there too, wherever lines are told apart
- **Why**: the Markdown parser ends a line at a lone carriage return, and the
  edits did not, so a move of two items could panic. Several places tell
  lines apart, and none of the work items here has such a file.
- **Cost**: such a file is not even listed until its line endings are changed.
- **Enforced at**: `cli/corpus-adapters/src/checklists.rs` —
  `if let Some(line) = lone_carriage_return(document) {`
- **Pinned by**: `cli/corpus-adapters/tests/checklists.rs::a_carriage_return_without_a_line_feed_is_an_error`

### D57: Count the nested boxes of a section in the listing

- **Decided in**: review
- **Status**: superseded by D67
- **Alternatives**:
  - leave them out, as D40 did alone
  - count them in each item
- **Why**: a caller that saw every listed item ticked could say that all is
  done while a nested box was open. An entry is copied into a request, so a key
  there would change the format of the request.
- **Cost**: the count does not say which item holds them, or how many are
  ticked.
- **Enforced at**: nowhere since D67
- **Pinned by**: nothing since D67

### D58: Answer the text of a heading with its reference

- **Decided in**: review
- **Status**: superseded by D81
- **Alternatives**:
  - accept the text of a heading as a reference
  - list the references only
- **Why**: advice to add the heading would double it, and then no reference
  names either section. Accepting the text would give a section two names.
- **Cost**: a second attempt with the reference.
- **Enforced at**: nowhere since D81
- **Pinned by**: nothing since D81

### D59: Name an altered heading without saying how it is altered

- **Decided in**: review
- **Status**: superseded by D74
- **Alternatives**: a message each for one that appears, goes or changes
- **Why**: the text of the heading shows which it is, and all three have one
  remedy.
- **Cost**: the reader compares the text with the file.
- **Enforced at**: nowhere since D74
- **Pinned by**: nothing since D74

### D60: Leave a tick's write, file modes and hard links as in a field change

- **Decided in**: review
- **Status**: active
- **Alternatives**: compare the file again before a tick is written, and refuse
  a read-only file and one with a second hard link
- **Why**: `work update --set` has all three today. One command should treat a
  file in one way, whatever it changes in it. A tick has no first write to wait
  for, so its gap is the time to work out one edit.
- **Cost**: a save within that time is lost, a read-only file is changed, and a
  hard link is split from its file. The pull request names them as limits.
- **Enforced at**: `cli/work-cli/src/checklist_changes.rs` —
  `.write(path, after.as_bytes())`
- **Pinned by**: nothing

### D61: End an item's text at a nested list or code block, not at a quotation

- **Decided in**: review
- **Status**: active
- **Alternatives**: end the text where a quotation begins
- **Why**: quoted prose is part of what the item says, and a request can match
  it. The work item defines the text in this way.
- **Cost**: where the quotation begins with a list, the text ends in a stray
  `>`.
- **Enforced at**: `cli/corpus-adapters/src/checklists.rs` —
  `MarkdownTag::List(_) => self.end_text(range.start),`
- **Pinned by**: `cli/corpus-adapters/tests/checklists.rs::a_nested_block_inside_a_quotation_ends_the_text_too`

### D62: Look at both files once more after a move, and put nothing back

- **Decided in**: review
- **Status**: active
- **Alternatives**:
  - end with the write of the source, as D53 did
  - put the source back when the follow-up has lost an item
  - compare the whole files, not the lines of the moved items
- **Why**: an old copy of the follow-up, saved between its check and the write
  of the source, left the item in neither file, with exit 0. Putting the source
  back is one more write with the same gap. It could replace a save of another
  program, just when one is known to be saving, and no later read would show
  that. The printed lines keep the item without that risk. A save that keeps
  the moved lines is no failure.
- **Cost**: the user puts the item back by hand, from the message. A save
  after this last read is not seen, and neither is one that a write of the
  move replaced.
- **Enforced at**: `cli/work-adapters/src/item_changes.rs` —
  `look_for_a_later_save(change, reader)`
- **Pinned by**:
  - `cli/work-adapters/tests/item_changes.rs::an_item_gone_from_the_follow_up_after_the_move_is_given_in_full`
  - `cli/work-adapters/tests/item_changes.rs::an_item_back_in_the_source_after_the_move_is_reported`

### D63: Call the text of a heading that stands more than once ambiguous

- **Decided in**: review
- **Status**: superseded by D81
- **Alternatives**: answer it as a section that is not there
- **Why**: that answer listed the other sections, or advised to add the heading
  again, and never said that it stands more than once.
- **Cost**: a text that is no reference is looked up a second time.
- **Enforced at**: nowhere since D81
- **Pinned by**: nothing since D81

### D64: Name an item on the command line by its section and its index

- **Decided in**: plan
- **Status**: active
- **Supersedes**: D6, D9, D10, D19, D27
- **Alternatives**: a JSON request file, which also takes a part of a text or a
  listed entry
- **Why**: the user chose it on 2027-01-01. An index and a name hold nothing
  that a shell runs, so the reason for a file is gone with the texts. A person
  can tick an item without one, and the format, its reader and its errors go.
- **Cost**: a caller that has a text looks its index up in the listing first.
- **Enforced at**:
  - `cli/corpus/src/checklists.rs` —
    `impl FromStr for ItemReference {`
  - `cli/work-cli/src/cli.rs` —
    `pub items: Vec<ItemReference>,`
- **Pinned by**:
  - `cli/corpus/src/checklists.rs::an_item_reference_is_read_as_it_is_written`
  - `cli/work-cli/tests/cli_checklist_changes.rs::items_of_several_sections_are_ticked_together`

### D65: Change checklists through `work checklists` only, one kind a call

- **Decided in**: plan
- **Status**: active
- **Supersedes**: D7, D8
- **Alternatives**: an option of `work update`, beside field changes
- **Why**: the user chose it on 2027-01-01. One command lists and changes
  checklists, and `work update` has one way to write again. No item can be named
  for two changes in a call, so two refusals go.
- **Cost**: ticks and a change of `status` are two calls, and the second can
  fail alone. The skill makes the ticks first and reports what is in place.
- **Enforced at**: `cli/work-cli/src/cli.rs` —
  `Tick(NamedItems),`
- **Pinned by**: `cli/work-cli/tests/fixtures/cli_surface.golden`

### D66: Number the headings that names cannot tell apart

- **Decided in**: plan
- **Status**: active
- **Supersedes**: D36
- **Alternatives**:
  - refuse such a section until a heading is renamed
  - number every heading of a name, also where a parent tells them apart
- **Why**: the user chose it on 2027-01-01. The item can be changed without an
  edit of the document. The `/` keeps the number apart from a heading `Checks
  2`, which is `checks-2`.
- **Cost**: a number changes its meaning when a heading of the name is added
  above. The state code catches that; a call without one does not.
- **Enforced at**:
  - `cli/corpus/src/checklists.rs` —
    `let is_needed = !names.is_empty() && fitted.len() > 1;`
  - `cli/corpus/src/checklists.rs` —
    `numbered.sort_by_key(|(fitted, _)| *fitted);`
- **Pinned by**:
  - `cli/corpus/src/checklists.rs::sections_with_equal_paths_are_numbered_in_their_order`
  - `cli/corpus/src/checklists.rs::as_few_sections_as_possible_are_counted`
  - `cli/corpus/src/checklists.rs::a_number_counts_only_through_sections_that_names_confuse`

### D67: List every nested item, and tick it by itself

- **Decided in**: plan
- **Status**: active
- **Supersedes**: D40, D57
- **Alternatives**: count the nested boxes, as D57 did
- **Why**: the user chose it on 2027-01-01. A count does not say which box is
  open, and such a box could only be changed by hand. A parent's box is not set
  from those of its items: whether it follows from them is for the user to say.
- **Cost**: a parent can be ticked while an item in it is open.
- **Enforced at**:
  - `cli/corpus/src/checklists.rs` —
    `pub nested: Vec<Self>,`
  - `cli/corpus-adapters/src/checklists.rs` —
    `let parent = self.open_items.last_mut().map(|open| &mut open.nested);`
  - `cli/work/src/checklists.rs` —
    `fn item_within<`
  - `cli/work-cli/src/checklists.rs` —
    `fn list_items(`
- **Pinned by**:
  - `cli/corpus-adapters/tests/checklists.rs::nested_items_are_counted_in_the_item_around_them`
  - `cli/work-adapters/tests/checklists.rs::ticking_then_unticking_restores_every_byte`
  - `cli/work-cli/tests/cli_checklist_changes.rs::every_listed_index_names_the_item_it_stands_beside`

### D68: Guard a change by one code for all checklists of the work item

- **Decided in**: plan
- **Status**: active
- **Supersedes**: D1, D3, D24
- **Alternatives**:
  - compare the text and box of each item, as D1 did
  - a code for each section
- **Why**: an index says nothing of what it named in the preview. Any heading can
  change what a reference means, so a code for a section would miss the one
  case in which an index goes astray between two sections of a name.
- **Cost**: a tick elsewhere in the work item since the preview stops the
  change, where D1 let it through. The skill lists again, which costs a second
  question.
- **Enforced at**:
  - `cli/work-cli/src/checklists.rs` —
    `fn state_of(sections: &Sections) -> String {`
  - `cli/work-cli/src/checklist_changes.rs` —
    `fn refuse_another_state(`
- **Pinned by**:
  - `cli/work-cli/tests/cli_checklists.rs::the_state_is_another_after_any_change_that_a_reference_or_an_item_shows`
  - `cli/work-cli/tests/cli_checklists.rs::the_state_is_the_same_after_any_other_change`
  - `cli/work-cli/tests/cli_checklist_changes.rs::checklists_that_have_changed_are_refused_before_any_item_is_looked_up`

### D69: Answer a malformed reference as a usage error everywhere

- **Decided in**: plan
- **Status**: active
- **Supersedes**: D43, D50
- **Alternatives**: answer it as a section that is not there, as D43 did for
  `--section`
- **Why**: one rule and one place, where clap parses the arguments. `null` is a
  name like any other now: nobody copies it into a request.
- **Cost**: the message for a stray slash does not list the references.
- **Enforced at**: `cli/work-cli/src/cli.rs` —
  `section: Option<SectionReference>,`
- **Pinned by**:
  - `cli/work-cli/tests/cli_checklist_changes.rs::a_malformed_reference_is_a_usage_error`
  - `cli/corpus/src/checklists.rs::a_reference_has_no_empty_part`

### D70: Give each section that a reference confuses its own reference

- **Decided in**: plan
- **Status**: active
- **Supersedes**: D55
- **Alternatives**: the full path of each, as D55 did
- **Why**: with a heading index nearly every section has a reference that works,
  so the message can name it in place of a rule for finding it.
- **Cost**: none known.
- **Enforced at**: `cli/corpus/src/checklists.rs` —
  `reference: self.reference_of(*index),`
- **Pinned by**: `cli/work-cli/tests/cli_checklists.rs::a_reference_that_fits_several_sections_is_refused_with_the_one_of_each`

### D71: Leave the follow-up out of the state code of a move

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a second option, `--if-follow-up-unchanged`
  - one code for both files, which no listing could print
- **Why**: the move names a section there, no item. A target that is gone,
  doubled or holds the text is refused, and another change there does not
  matter.
- **Cost**: a target with a heading index, such as `checks/2`, can have become
  another section of that name. The item is then in the wrong one, and not lost.
- **Enforced at**: `cli/work-cli/src/checklist_changes.rs` —
  `refuse_another_state(named, &source_before, source)?;`
- **Pinned by**: `cli/work-cli/tests/cli_checklist_changes.rs::three_changes_in_turn_are_each_guarded_by_the_code_before`

### D72: Read a number behind names in both ways, and refuse a clash

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let the heading named by the number win, or the index
- **Why**: the user chose it on 2027-01-01. Either would change the meaning of a
  reference when a heading is added, without a word. Both readings taken
  together need no rule of rank.
- **Cost**: a section whose every reference clashes has none, until the other
  heading gets a word in its name.
- **Enforced at**: `cli/corpus/src/checklists.rs` —
  `if !fitted.contains(&numbered) {`
- **Pinned by**:
  - `cli/corpus/src/checklists.rs::a_number_that_is_also_a_name_is_read_in_both_ways`
  - `cli/corpus/src/checklists.rs::a_reference_names_one_section_and_only_a_clash_leaves_one_without`

### D73: Refuse to move a nested item by itself

- **Decided in**: plan
- **Status**: active
- **Alternatives**: take its indentation off in the target section
- **Why**: the user chose it on 2027-01-01. A move keeps every byte of the lines
  it takes, which makes it easy to check. Another indentation would change them,
  in lists and code blocks inside the item too.
- **Cost**: such an item is moved by hand.
- **Enforced at**: `cli/work/src/checklists.rs` —
  `let [number] = reference.index.0[..] else {`
- **Pinned by**:
  - `cli/work-adapters/tests/checklists.rs::a_nested_item_is_not_moved_by_itself`
  - `cli/work-cli/tests/cli_checklist_changes.rs::a_nested_item_is_ticked_but_not_moved_by_itself`

### D74: Name the section that would read differently, not the item

- **Decided in**: review
- **Status**: active
- **Supersedes**: D13, D22, D46, D47, D59
- **Alternatives**: name the item or the heading at fault, as those five did
- **Why**: the check that refuses the change is the same. Finding the one at
  fault, and naming it in a section without a reference, took about 300 lines
  with their tests, for a refusal that leaves both files as they were.
- **Cost**: with several items in one move, the user looks for the indented one,
  or moves them one at a time.
- **Enforced at**: `cli/work/src/checklists.rs` —
  `heading: section`
- **Pinned by**:
  - `cli/work-cli/src/checklist_refusals.rs::a_misplaced_section_is_named_with_the_likely_causes`
  - `cli/work-adapters/tests/checklists.rs::a_move_that_would_not_read_back_names_the_section`

### D75: Have copies deleted by their text, not by their number

- **Decided in**: review
- **Status**: active
- **Supersedes**: D23
- **Alternatives**: give the numbers from the highest down, as D23 did
- **Why**: a text does not change when another item is deleted, so no order is
  needed, and one sentence does for one copy or several. The reference of each
  copy names its section, as another one may hold the same text.
- **Cost**: a person who looks in the wrong section deletes the wrong item.
- **Enforced at**: `cli/work-cli/src/checklist_refusals.rs` —
  `Delete there, by its text, each copy that is the same and that \`
- **Pinned by**:
  - `cli/work-cli/src/checklist_refusals.rs::only_an_identical_copy_in_the_follow_up_may_be_deleted`
  - `cli/work-cli/tests/cli_checklist_changes.rs::an_interrupted_move_is_finished_by_following_its_message`

### D76: Make the call for ticks that change nothing when fields follow

- **Decided in**: review
- **Status**: active
- **Alternatives**:
  - leave the call out, as nothing is to be written
  - give `work update` an `--if-unchanged` too
- **Why**: `work update` cannot tell that a box was opened since the preview, and
  would set `done` over it. `tick` compares the code before anything else, also
  when it writes nothing.
- **Cost**: one call more.
- **Enforced at**: not built yet; phase 3
- **Pinned by**: not built yet

### D77: Move two items that have the same text

- **Decided in**: review
- **Status**: active
- **Alternatives**: refuse them, as phase 2 did
- **Why**: each is named by its index, so nothing is guessed, and both can
  stand in the follow-up as they stood in the source.
- **Cost**: an interrupted move of both is met with each copy listed for each
  of the two.
- **Enforced at**: `cli/work/src/checklists.rs` —
  `let mut moves = BTreeMap::new();`
- **Pinned by**: `cli/work-adapters/tests/checklists.rs::moved_items_keep_the_order_of_the_source_whatever_their_texts`

### D78: Answer every follow-up that is no work item with one message

- **Decided in**: review
- **Status**: active
- **Alternatives**: a message each for no frontmatter, one that never closes, one
  that is not valid YAML and one that is no mapping
- **Why**: each has one of two remedies, another path or a correction of the
  frontmatter, and the message gives both. A file that cannot be read gets the
  message of every unreadable work item.
- **Cost**: the message does not say what is wrong in the YAML.
- **Enforced at**: `cli/work-cli/src/checklist_changes.rs` —
  `_ => Err(follow_up_not_an_item(follow_up)),`
- **Pinned by**: `cli/work-cli/tests/cli_checklist_changes.rs::a_refused_move_changes_neither_item`

### D79: Test the rules of a change once, with the real Markdown reader

- **Decided in**: review
- **Status**: active
- **Alternatives**: a second suite in `work`, with a line reader of its own
- **Why**: the two suites tested the same rules, and the stand-in reader was 100
  lines that could differ from the real one.
- **Cost**: `cargo test -p work` alone does not test `work::checklists`.
- **Enforced at**: `cli/work-adapters/tests/checklists.rs` —
  `&MarkdownSections,`
- **Pinned by**: nothing

### D80: Give one piece of advice after a move that could not be undone

- **Decided in**: review
- **Status**: active
- **Alternatives**: advice for each of the files that can be gone, unreadable or
  left changed
- **Why**: the message says what each file holds, and one rule is right in every
  case: delete an item from one file only when the other holds it.
- **Cost**: the message does not say that a file that is gone has to be
  recovered first.
- **Enforced at**: `cli/work-cli/src/checklist_refusals.rs` —
  `be in both files. Delete it from one only when the other holds it.`
- **Pinned by**: `cli/work-cli/src/checklist_refusals.rs::a_move_that_could_not_be_undone_names_what_each_file_holds`

### D81: Accept a reference in any letter case, and no other form of it

- **Decided in**: review
- **Status**: active
- **Supersedes**: D58, D63
- **Alternatives**:
  - refuse another letter case with the right reference, as D58 did
  - turn spaces and punctuation into hyphens too, as in a heading
- **Why**: the maintainer chose it on 2027-01-01. No two names differ in case
  only, so nothing is guessed, and the second look for a better answer goes. A
  reference is put in lower case where it is parsed, in the way a heading is when
  it gets its name, so every message prints the one form.
- **Cost**: the text of a heading with a space, as in `Release/Before merge:1`,
  is answered with the whole list of references, also when it stands twice.
- **Enforced at**: `cli/corpus/src/checklists.rs` —
  `text.to_lowercase().split('/').map(str::to_owned).collect();`
- **Pinned by**:
  - `cli/corpus/src/checklists.rs::a_reference_is_read_in_lower_case`
  - `cli/corpus/src/checklists.rs::letters_of_every_script_stay_in_a_name`
  - `cli/work-cli/tests/cli_checklist_changes.rs::items_of_several_sections_are_ticked_together`

### D82: End an added line as the first line of the file ends

- **Decided in**: review
- **Status**: active
- **Supersedes**: D25
- **Alternatives**: follow the section's heading, as D25 did
- **Why**: the maintainer chose it on 2027-01-01. The two differ only in a file
  that already holds both endings, and Markdown reads either.
- **Cost**: where a field change wrote the frontmatter of a CRLF file with line
  feeds, an added line in the body gets a line feed.
- **Enforced at**: `cli/work/src/checklists.rs` —
  `let first = self.text.split_inclusive('\n').next();`
- **Pinned by**: `cli/work-adapters/tests/checklists.rs::added_lines_take_the_ending_of_the_first_line_of_the_follow_up`
