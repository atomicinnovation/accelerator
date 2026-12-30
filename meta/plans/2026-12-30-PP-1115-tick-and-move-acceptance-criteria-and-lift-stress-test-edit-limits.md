---
type: "plan"
id: "2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits"
title: "Tick and Move Acceptance Criteria, and Lift the Stress-Test Edit Limits Implementation Plan"
date: "2026-12-30T06:50:57+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1115"
parent: "work-item:PP-1115"
derived_from: ["codebase-research:2026-12-30-PP-1115-work-item-criteria-and-stress-test-edits"]
tags: ["work-cli", "work-items", "skills", "evals"]
revision: "e5047fc899609488d0b8e8a5bd59c6aa770df24e"
repository: "accelerator"
last_updated: "2026-12-30T06:50:57+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Tick and Move Acceptance Criteria, and Lift the Stress-Test Edit Limits Implementation Plan

## Overview

`accelerator work` learns to list, tick, untick and move the acceptance
criteria of a work item. `/update-work-item` offers those operations, and
`/stress-test-work-item` may change any part of the item it has examined except
the ID. The command comes first, because the first skill uses it and quotes its
output.

## Decisions

- **2026-12-30, coordinator (Q3): yes.** The CLI gains a read-only listing of an
  item's criteria. The skill needs it for an exact preview. The item's sentence
  that the skill "calls no command" when nothing would change therefore means
  no command that writes.
- **2026-12-30, coordinator (Q4): yes.** This item also corrects the `parent`
  rule in `/update-work-item`. The stress-test skill reuses that rule, and the
  frontmatter validator refuses the value it writes today.
- **2026-12-30, the user decided (Q2): yes.** Up to US$25 for all 19 evals. Stop
  and ask before passing it.

The questions are in
`~/.local/share/accelerator/coordinator/skill-design/work-item-edits-questions.md`.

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
  (`cli/pup.ron:168`), so reading Markdown belongs in `work-adapters`.
- `apply_retirement` (`cli/work-adapters/src/retirement.rs:425`) is the model for
  changing several files, and `Faulty` in its tests (`:114`) for failing the nth
  write.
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
  a regular file, today and after this change. An undo puts the content back, not
  the link.
- `- [ ]` with nothing after it is a criterion with a box and an empty text.
- `  - b` straight after `- a` is read as nested in `a`. A line `- b` inside an
  HTML comment is not an item.
- `work id canonicalise` prints the ID without quotes. It returns
  `work-item:PP-1109` unchanged, so a prefix has to be removed before the call
  and not doubled after it. Under `{tracker}` a bare `1109` comes back as it is.

## Desired End State

- `accelerator work criteria <path>` lists the criteria and writes nothing.
- `accelerator work update <path> --criteria <file>` ticks, unticks and moves
  criteria, together with field changes, all or nothing.
- `/update-work-item` previews and applies those operations, and writes `parent`
  as `work-item:<canonical ID>`.
- `/stress-test-work-item` applies whatever the conversation agreed, `id`
  excepted.
- Both skills have recorded passing evals, the documentation and changelog say
  what they do, and the bare `mise run` exits 0.

Every acceptance criterion of PP-1115 is mapped to a phase under "Testing
Strategy".

## What We're NOT Doing

- Rewording, adding or deleting criteria through `/update-work-item`, or editing
  other body sections with it.
- Creating the follow-up item, linking the two items, or changing `status` when
  criteria are ticked.
- `--push` together with criterion operations. The two flags conflict.
- An "all" form in the command. The skill passes the criteria the user saw, so
  one added after the preview is never ticked unseen.
- A recovery directory for moves. Every line of both files is on disk at each
  point of a move, also when neither file was ever committed.
- Changing `/refine-work-item`, `/review-work-item`, `.claude/skills/` or
  PP-1109.
- A permanent test that each eval has a run under the current text. Later edits
  re-run only the evals they affect, so such a test would fail wrongly. A
  one-off command checks it here.

## Implementation Approach

### Phases, order and landing

| Phase | Needs | Paid runs | Pull request |
|---|---|---|---|
| 1. List, tick and untick in the CLI | nothing | no | first, shared with 2 |
| 2. Move in the CLI | 1 | no | first |
| 3. `/update-work-item` | 1 and 2 | 8 evals | its own, with its runs |
| 4. `/stress-test-work-item` | nothing | 11 evals | its own, with its runs |

- Phases 1 and 4 can start at once and run in parallel. Phase 4 can land first.
- **Phases 1 and 2 share one pull request.** A pull request occupies three macOS
  runners on every push, and its merge occupies more. Nobody can use phase 1
  from a skill before phase 3, which needs phase 2 as well, so landing it early
  gains little. The commits stay in phase order and `mise run` is green after
  each phase, so phase 1 can still land alone if phase 2 stalls. Push once, when
  both are green.
- 3 and 4 share `CHANGELOG.md`, `which-skill.md`, `work-items.md` and
  `meta-directory.mdx`, in different lines. The second to land rebases, which
  does not make its runs stale.
- Phase 4 and PP-1088 edit the same `SKILL.md`. The second to land rebases and
  re-runs the evals it affects.

### Landing under the digest guards

A guard compares a hash of `SKILL.md` and `evals.json` with the one recorded in
`benchmark.json`.

- Phases 1 and 2 change neither file of any skill, so CI is green without a run.
- **Phases 3 and 4 never land in parts.** `SKILL.md`, `evals.json`,
  `benchmark.json`, the guard lists and the documentation go in one commit. Until
  the runs are recorded, `test:unit:tasks` is red. That state stays on the
  author's machine: the first push already has the runs, so no CI run is spent on
  a known failure.
- The text is reviewed before the runs, from the local diff. After them,
  `SKILL.md` and `evals.json` are frozen. A later change to either, from review or
  from a rebase over another change to that skill, needs every new or changed eval
  of the phase again, at US$6 to US$8. Collect such changes and make them once.
- Were the money to run out, phases 1 and 2 still land and are usable by hand.

### The command's interface

The listing prints a JSON array, one object per criterion:

```json
[
  {"box": "unticked", "number": 1, "text": "Given `a`, when \"b\", then $c"},
  {"box": null, "number": 2, "text": "A criterion without a box"}
]
```

`--criteria <file>` reads a JSON request. Every key is optional, but the request
must name at least one criterion. `move` arrives with phase 2; before that the
key is refused as unknown.

```json
{
  "tick": [{"box": "unticked", "number": 1, "text": "Given `a`, …"}],
  "untick": [{"number": 3}],
  "move": {
    "to": "meta/work/drafts/draft-k7mq3x-later.md",
    "criteria": [{"matching": "part of its text"}]
  }
}
```

A criterion is named in one of three ways; any other combination of keys is
refused, and so is a `matching` that is empty or only blanks:

| Entry | Meaning |
|---|---|
| `{"number": 3}` | The third, as the file stands at the write |
| `{"matching": "…"}` | The only one whose text contains this part |
| `{"number", "text", "box"}` | As previewed, copied from the listing |

**Why a file.** Criteria hold backticks, `$` and quotes, and a shell runs what
is in backticks inside double quotes. No criterion's text ever appears on a
command line. The skill copies listing entries into the file with the Write
tool, as `create-batch --manifest` has its entries passed. A relative `to` is
resolved against the working directory, as the command's `<path>` is.

### Refusals

All print `Error: E_…: …` on stderr, name the item and the cause, and write
nothing, except where the last row says otherwise. When several apply, the first
in this table is reported.

| Code | Exit | When |
|---|---|---|
| `E_CRITERIA_REQUEST` | 2 | The file is missing, not JSON, empty of operations, or has an unknown key or a malformed entry |
| `E_FOLLOW_UP_IS_SOURCE` | 1 | The two paths name one file, however they are spelt |
| `E_FOLLOW_UP_NOT_FOUND` | 1 | `to` is not an existing file |
| `E_CRITERIA_SECTION_MISSING` | 1 | The item, or the follow-up, has no `## Acceptance Criteria` |
| `E_CRITERION_NOT_FOUND` | 1 | No criterion has the number or contains the text |
| `E_CRITERION_AMBIGUOUS` | 1 | Several contain the text; they are listed beneath, indented by four spaces, with their numbers |
| `E_CRITERION_CHANGED` | 1 | The previewed text is gone, or its box differs |
| `E_CRITERION_CONFLICT` | 1 | One criterion is both moved and ticked or unticked, or both ticked and unticked |
| `E_CRITERION_NO_BOX` | 1 | A criterion to tick or untick has no box |
| `E_CRITERION_DUPLICATE` | 1 | The follow-up already holds the text, or two moved criteria have the same one |
| `E_CRITERION_MISPLACED` | 1 | The changed text would not read back as the expected criteria |
| `E_MOVE_UNDONE` | 1 | A write failed; both files were put back |
| `E_MOVE_RESTORE_INCOMPLETE` | 1 | A write failed and a file could not be put back; the message names it |

Existing messages stay for the rest: an unreadable source, broken frontmatter and
a bad `--set` key fail as they do now, before any criterion is looked at. The
follow-up's frontmatter is held to the same check, so a move never writes into a
file that is not a work item.

One failure of a single-file write is not a refusal: `… was replaced but may not
survive a crash`. The change is in place, and the message says so, as today.

---

## Phase 1: List, tick and untick in the CLI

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
pub enum TickBox {
    Ticked,
    Unticked,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct BoxMark {
    pub state: TickBox,
    /// The byte between the brackets.
    pub at: usize,
}

/// One acceptance criterion and the whole lines it occupies, without the
/// blank lines after it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Criterion {
    pub text: String,
    pub mark: Option<BoxMark>,
    pub lines: Range<usize>,
}

/// The section from its heading to the next heading of its level or above.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CriteriaSection {
    pub extent: Range<usize>,
    pub criteria: Vec<Criterion>,
}

pub trait CriteriaReader {
    /// `None` when the document has no Acceptance Criteria section.
    fn read(&self, document: &str) -> Option<CriteriaSection>;
}

pub enum CriterionReference {
    Number(usize),
    Matching(String),
    Previewed { number: usize, text: String, state: Option<TickBox> },
}

pub struct CriteriaRequest {
    pub ticks: Vec<CriterionReference>,
    pub unticks: Vec<CriterionReference>,
}

pub fn change_criteria(
    document: &str,
    request: &CriteriaRequest,
    reader: &dyn CriteriaReader,
) -> Result<String, CriteriaRefusal>;
```

- A criterion's number is its position from 1. `CriteriaRefusal` has a variant
  per cause in the table and carries what its message needs. `work-cli` adds the
  item's name.
- `normalised(text)` turns each run of spaces, tabs and line breaks into one
  space and trims the ends. It leaves a non-breaking space alone, so it does not
  use `split_whitespace`. Both sides of every match go through it.
- A previewed reference resolves to the one criterion with that text, whatever
  its number is by then. Where several have it, it is the one still at the
  previewed number. Otherwise, or when the box differs, it is
  `CriteriaRefusal::Changed`.
- All references resolve against the document as it was given, before any edit.
- Naming a criterion twice for the same operation is the same as naming it once.
- Ticking writes `x` and unticking writes a space at `BoxMark::at`. A mark
  already in the wanted state is left alone, so `[X]` stays `[X]`.
- After the edit, the document is read again. The texts and boxes must be the
  expected ones, and the section must end where it did, moved by the length of the
  edit, or the result is `CriteriaRefusal::Misplaced`.

**Tests first** (unit tests in the module, with a hand-built reader): each way of
naming; a part that spans a wrapped line; a part that differs in case only; none
and several matches, with the numbers listed; number 0 and one past the end; a
previewed text that moved down; two equal texts with the previewed number still
right, and with it wrong; a box changed since; tick and untick of one criterion;
no box, for tick and untick; no-ops alone and mixed; the read-back mismatch, with
a reader that answers differently the second time.

#### 2. Reading criteria from Markdown

**File**: `cli/work-adapters/src/criteria.rs` (new), `cli/work-adapters/src/lib.rs`

`MarkdownCriteria` implements `CriteriaReader` over `document::split` and
`document::markdown::events`, with every offset counted from the start of the
whole document.

- The section opens at the first level-2 heading outside any list or quotation
  whose text is `Acceptance Criteria`, and ends at the next such heading of level
  1 or 2, or at the end of the file.
- A criterion is an item at the first level of a list that is not itself inside
  a list or quotation. Numbering runs on across lists and subheadings.
- `lines` drops the trailing blank lines that the parser includes.
- The text runs from after the marker and the box to the first nested list or
  code block, or to the end of `lines`. It is taken from the source, so
  backticks and emphasis stay in it.
- Only a box of the item itself counts, not one in a nested list.
- A document whose frontmatter never closes has no section. Both commands check
  the frontmatter first and report that instead.

**Tests first** (`cli/work-adapters/tests/criteria.rs`): two subheadings; ticked,
unticked, `[X]`, `[ ]x` without a space, `[ ]` with no text; wrapped lines; a
nested list with boxes; an indented and an unindented fence holding `- [ ]
example`; an item in an HTML comment; ordered, `*` and `+` markers; an indented
item; CRLF; no final newline; prose only; heading only; no section; a heading
inside a fence; `### Acceptance Criteria`; a document without frontmatter; the
section last in the file. One more test ticks and then unticks through
`change_criteria` and compares every byte.

#### 3. The listing

**File**: `cli/work-cli/src/criteria.rs` (new), `cli.rs`, `main.rs`

Add `Command::Criteria { path }`: "List a work item's acceptance criteria as
JSON, each with its number, text and box. Read-only". Like `show`, it needs no
configuration and is not refused during a re-key. It takes no lock. A section
without criteria prints `[]` and exits 0; a missing section exits 1.

**Tests first** (`cli/work-cli/tests/cli_criteria.rs`): the JSON for the mixed
item of criterion 1 of PP-1115; frontmatter that never closes; texts holding backticks, `$`, quotes and
backslashes survive a JSON round trip; `[]`; the missing section; a missing file;
the file and its directory are unchanged after the call. Add `["criteria"]` to
`SUBCOMMANDS` in `cli_surface.rs`.

#### 4. The request file and `--criteria`

**File**: `cli/work-cli/src/criteria_request.rs` (new), `cli.rs`, `update.rs`,
`exit_codes.rs`

- `criteria_request::read(path)` follows `batch_manifest::read` and refuses
  unknown keys, both of `number` and `matching`, `text` without `number` and
  `box`, a number below 1 and a `matching` without a visible character. It tells
  a missing `box` from `"box": null`. It runs before the lock is taken.
- `UpdateArgs` gains `criteria: Option<PathBuf>` with `conflicts_with = "push"`,
  and `criteria` joins the conflict list of `--accept-rewrite`. The seven places
  in `update.rs` that build `UpdateArgs` gain the field.
- A path without a directory becomes `./<name>` once, where the arguments are
  read. The lock, the read, the push and the write then all use the same path,
  which corrects the failure on a bare file name. The same goes for `to`.
- Every write in `update.rs`, the `--push` one included, goes through one `write`
  helper, which opens the store at the file's directory.
- In `try_run`, extract the field edits into `apply_fields(mapping, args, raw)`
  first, as a refactoring with the existing tests green. Then:

```rust
let fields_before = yaml.clone();
apply_fields(&mut yaml, args, split.frontmatter)?;
let Some(request) = &request else {
    return write(&args.path, &document::render(Some(&content), &yaml)?);
};
let edited = change_criteria(&content, request, &MarkdownCriteria)?;
let changed = if yaml == fields_before {
    edited
} else {
    document::render(Some(&edited), &yaml)?
};
if changed != content {
    write(&args.path, &changed)?;
}
```

A call without `--criteria` keeps today's behaviour, the normalising no-op
included, because `add_tag_duplicate_is_a_no_op` fixes it. With `--criteria`, the
frontmatter keeps its bytes unless a field changed, and nothing is written when
nothing changed.

**Tests first** (`cli/work-cli/tests/cli_update_criteria.rs`):

- A tick by number on an item with unquoted and commented frontmatter changes one
  byte of the file; the untick restores it.
- Several ticks with `--set status=done`; the same with one bad reference, and
  with a bad `--set` key, leave the file as it was.
- All named with some ticked; only no-ops, comparing bytes and the modification
  time.
- Each refusal so far, checking the exit code, the code word, the item's name and
  the unchanged file.
- A criterion added above the previewed one, and a change to another section,
  since the listing: the operation succeeds.
- The listing's own output, pasted into a request, ticks the right criterion when
  the text holds backticks, `$(…)` and both kinds of quote.
- With a tag or a list value that is already there, a tick still changes one byte.
- `--push` and `--accept-rewrite` with `--criteria` are usage errors.

In `cli_update.rs`: a field change to a bare file name in the working directory
is written, and the same with `--push` updates the remote and then the file.

#### 5. Pinned surfaces and changelog

- Run `mise run public-api:update` and read the diff of
  `cli/work/tests/fixtures/public-api.txt`: only `work::criteria` is new.
- Update `cli/work-cli/tests/fixtures/cli_surface.golden` by hand and read it as
  a user would.
- Add the request refusal (`2`) and the criterion refusals (`1`) to the table in
  `cli/work-cli/src/exit_codes.rs`.
- `CHANGELOG.md`, Unreleased, `### Added`: `work criteria <path>` lists criteria,
  and `work update --criteria <file>` ticks and unticks them, with the refusal
  behaviour in one sentence. `### Fixed`: `work update` accepts a bare file name.

Each of these goes in the commit of the part that needs it.

### Success Criteria

#### Automated Verification

- [ ] The rules pass: `mise run test:unit:cli --filter 'package(=work) and test(criteria)'`
- [ ] The reader passes: `mise run test:unit:cli --filter 'package(=work-adapters) and binary(criteria)'`
- [ ] The command passes: `mise run test:unit:cli --filter 'package(=accelerator-work)'`
- [ ] Formatting and clippy pass: `mise run cli:check`
- [ ] The layering holds: `mise run pup:check`
- [ ] The public API matches its snapshot: `mise run public-api:check`
- [ ] The full run exits 0: `mise run`

#### Manual Verification

- [ ] On a scratch copy of PP-1115's file, `work criteria` gives 19 criteria whose
      numbers and texts match the file read by eye.
- [ ] Over scratch copies of all of `meta/work/`, listing fails only for items
      without the section, and ticking then unticking a first unticked criterion
      leaves each file identical.
- [ ] Each refusal message says what to do without reading the source.

---

## Phase 2: Move in the CLI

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

pub fn move_criteria(
    before: &ItemDocuments,
    request: &CriteriaRequest,
    reader: &dyn CriteriaReader,
) -> Result<ItemDocuments, CriteriaRefusal>;
```

`CriteriaRequest` gains `moves: Vec<CriterionReference>`. Ticks and unticks in
the same request apply to the source.

**Taking out of the source.** Remove the criterion's `lines`, last criterion
first. When the line before and the line after are both blank, remove the one
after. Nothing else changes, so the heading stays.

**Putting into the follow-up.** Moved criteria go in the order they had in the
source, each with its own lines and line endings.

| The follow-up's section | Result |
|---|---|
| Has criteria | The lines follow the last criterion's `lines` directly |
| Has none, and a heading follows | Content, one blank line, the lines, then the blank lines that were there; one is added if there was none |
| Has none, and the file ends | Content, one blank line, the lines, end of file |

"Content" is the heading, or the heading and its prose. When the line before the
insertion has no line ending, or the moved block has none, one is added in the
style of the follow-up's first line.

**Reading back.** Both results are read again. The source must hold its old
criteria without the moved ones, and the follow-up its old ones and then the
moved ones, with the same texts and boxes, and each section must end where it did,
moved by the length of the edit. Otherwise the move is refused as misplaced. This catches an indented criterion that would nest under the one
before it, and an unclosed fence.

**Tests first**: unit tests for conflicts and duplicates, then in
`cli/work-adapters/tests/criteria.rs`, comparing whole files:

- continuation lines and a nested list; no box; a follow-up with and without
  subheadings;
- the blank-line rule for a first, middle, last and only criterion, in tight and
  loose lists; two neighbours of a loose list moved together; two blank lines on
  one side;
- each row of the table above, with none, one and two blank lines before the next
  heading;
- 4 and 2 named in that order; 2 moved and 3 ticked;
- a follow-up without a final newline; a last criterion without one, moved into
  the middle of a file; CRLF on either side;
- an indented criterion that would nest; an ordered `3.` after a `-` list;
- a move and a tick of one criterion, also when the tick is a no-op; two moved
  criteria with one text; a text the follow-up holds with another box.

#### 2. Changing two files together

**File**: `cli/work-adapters/src/item_changes.rs` (new)

```rust
pub struct ItemChange<'a> {
    pub path: &'a Path,
    pub original: &'a str,
    pub content: &'a str,
}

pub enum ItemChangeFailure {
    Undone { cause: StoreError },
    RestoreIncomplete { cause: StoreError, unrestored: Vec<PathBuf> },
}

/// Locks every path in the order of their canonical forms, so two holders
/// never wait on each other.
pub fn lock_in_order(
    paths: &[&Path],
    locks: &dyn ExclusiveLock,
) -> Result<Vec<HeldLock>, StoreError>;

pub fn apply_in_order(
    changes: &[ItemChange<'_>],
    reader: &dyn FileReader,
    writer: &dyn AtomicWrite,
) -> Result<(), ItemChangeFailure>;
```

**Order of writes: the follow-up first, then the source.** The source's write
also carries its ticks and field changes.

| Stopped | On disk | What the user does |
|---|---|---|
| Before the first write | Both as they were | Runs it again |
| Between the two writes | The criterion is in both files; no tick or field change is made | A new attempt is refused with `E_CRITERION_DUPLICATE`; deletes the criterion from the follow-up, then runs it again |
| After the second write | Both changed | Nothing |

The other order could lose the criterion, so it is never used. The message of
`E_CRITERION_DUPLICATE` says that an interrupted move can be the cause, and to
delete the criterion from the follow-up and run the move again. It does not
suggest a restore from VCS, which would lose uncommitted edits, and a new draft
may not be in VCS at all.

**Undo.** When a write returns an error, go back over the changes in reverse,
the failed one first:

1. Read the file. If it holds its original, it needs nothing.
2. If it holds the new content, write the original and read it once more. It is
   restored when it holds the original, whatever the write returned. The failed
   write itself can need this, because `StoreError::NotDurable` means the new
   content is in place.
3. If it holds anything else, is gone or cannot be read, leave it: someone else
   has changed it.
4. **Stop at the first file that was not restored**, and report it and every
   changed file before it. The source is put back before the follow-up. If the
   source cannot be, taking the criterion out of the follow-up could leave it in
   neither file.

The message of `E_MOVE_RESTORE_INCOMPLETE` names the files left changed, and says
that the follow-up holds the criterion and that the source is to be compared with
it.

**Tests first** (`cli/work-adapters/tests/item_changes.rs`), with a store like
`Faulty`: the first write fails; the second fails; each reports `NotDurable`
after replacing the file; the undo write fails; the undo write reports
`NotDurable`; the follow-up is changed by another process before the undo; the
source reports `NotDurable` and cannot be put back, and the follow-up then keeps
the criterion; the source is deleted before the undo. After each case the moved
criterion is in at least one file. A recording store proves the order of writes.
A recording `ExclusiveLock` proves that A then B, and B then A, are locked in one
order.

#### 3. The command

**File**: `cli/work-cli/src/update.rs`, `criteria_request.rs`, `criteria.rs`

With a `move`, `try_run` does this:

1. Check the keys and read the request.
2. Refuse a follow-up that is not an existing file. This comes before the lock,
   because `LockdirLock` creates a missing parent directory.
3. Refuse when both paths have the same device and inode, which also covers links
   and a file system that ignores case. The command would otherwise wait 300 s for
   its own lock. An unreadable source is reported as today.
4. Lock both files with `lock_in_order`. The lock name uses each path as given, as
   today, so older binaries still exclude each other. ID retirement sorts the same
   way, and per-file locks come last in the global order of
   `cli/corpus/src/lock.rs`, so no pair of commands can wait on each other.
5. Read both files under the locks, and check the frontmatter of both. A follow-up
   that has gone since step 2 is `E_FOLLOW_UP_NOT_FOUND`.
6. Compute the field changes and the move. Any refusal ends here.
7. Write through `apply_in_order`. Its writer is phase 1's `write` helper as an
   `AtomicWrite`: one store per file, since a store writes only under its root and
   a draft is in `drafts/`.

The follow-up's frontmatter keeps its bytes. A move without field changes keeps
the source's as well.

**Tests first** (`cli_update_criteria.rs`): the file results through the binary
for a sibling and for a draft; every remaining refusal, with both files
unchanged; a valid move with one bad tick; the follow-up named through a
symlinked directory and through `./`; a missing `drafts/` directory is not
created; a request that is not a move touches no other file. A source that is a
symlink to a file outside its directory makes the second write fail, and both
files are as they were. Two opposite moves run at the same time and both finish.
A follow-up that already holds the criterion, as an interrupted move leaves it, is
refused with the way out in the message, and following it makes the move succeed.
A follow-up without frontmatter is refused.

#### 4. Pinned surfaces and changelog

As in phase 1: the public API snapshot, the help text and golden file, the exit
code table, and the changelog entry extended with the move.

### Success Criteria

#### Automated Verification

- [ ] The move rules pass: `mise run test:unit:cli --filter 'binary(criteria) or (package(=work) and test(criteria))'`
- [ ] The undo rules pass: `mise run test:unit:cli --filter 'binary(item_changes)'`
- [ ] The command passes: `mise run test:unit:cli --filter 'binary(cli_update_criteria) or binary(cli_surface)'`
- [ ] The crate rules hold: `mise run cli:check` and `mise run pup:check`
- [ ] The public API matches its snapshot: `mise run public-api:check`
- [ ] The full run exits 0: `mise run`

#### Manual Verification

- [ ] On scratch copies, a criterion with a nested list moves from a real item to
      a draft, and a diff shows only its lines and at most one blank line.
- [ ] The messages of `E_CRITERION_DUPLICATE` and `E_MOVE_RESTORE_INCOMPLETE` are
      enough to recover without reading the source.

---

## Phase 3: `/update-work-item`

**Paid runs: 8 evals, approved by the user on 2026-12-30.** Everything before part
5 is free.

### Changes Required

#### 1. The skill text

**File**: `skills/work/update-work-item/SKILL.md`

- **Description**: "Update an existing work item's fields (status, priority,
  tags, parent, etc.), and tick, untick or move its acceptance criteria. Use to
  transition status, change priority, manage tags, edit any frontmatter field,
  mark criteria as met, or move a criterion to a follow-up item. No transition
  enforcement — arbitrary changes are allowed."
- **Introduction**: the same abilities. `allowed-tools` already covers the
  command.
- **A new section 3.5, "Criterion operations"**, before natural language, which
  becomes 3.6 and whose "rules 3.1–3.4" becomes "3.1–3.5". It says:
  1. Run `accelerator work criteria <path>` and use its numbers, texts and boxes.
     Never number or read criteria from the file yourself.
  2. A user names a criterion by number or part of its text. If the part is in
     several texts, list them with their numbers and ask, before any preview. If
     it is in none, say so and stop.
  3. "All" means every criterion with a box. Name those without one.
  4. For a move, resolve the follow-up with `accelerator work resolve` and handle
     its exits as in Step 1. If it does not exist, point to
     `/refine-work-item` or `/create-work-item`.
  5. Leave out ticks already in the wanted state. If nothing is left in the whole
     request, say that no change is needed and stop: no preview, and no command
     that writes.
- **The `parent` rule**: remove a leading `work-item:` from the value, run
  `work id canonicalise` on the rest, and write
  `--set parent=work-item:<canonical ID>`. Examples: `1` → `"work-item:0001"`,
  `PROJ-0042` → `"work-item:PROJ-0042"`. An empty value still clears the field.
  If the result has no key under a pattern that needs one, ask for the full ID.
- **Step 4**: criteria appear under the field diff:

  ```
  Acceptance criteria of 0001-add-search.md:
    2. [ ] → [x]  Searching by title lists the matching items
  Move from 0001-add-search.md to 0007-search-follow-up.md:
    4. [ ]  The index rebuilds within an hour
  Not changed, as it has no box: 5. Results are sorted
  ```

- **Step 5**: after the yes, write the request to a scratch file with the Write
  tool, copying each entry from the listing unchanged. Then make the one
  `work update` call with the field flags and `--criteria <file>`. Never put a
  criterion's text on the command line, and never use Edit on a criterion. After
  a move, validate both files and name both in the confirmation.
- **Step 5, quoting**: put every value on the command line in single quotes, with
  `'` written as `'\''`. A title can hold backticks or `$`, and the shell runs
  those inside double quotes.
- **Step 5, before the label and H1 edits**: read the file again, because the Edit
  tool refuses a file that has changed since it was read.
- **"`work update` only ever touches frontmatter"** becomes "`work update` never
  touches the body labels or the H1".
- **"A non-zero exit means nothing was written"**, in both places, gains its
  exceptions: `E_MOVE_RESTORE_INCOMPLETE`, and a message that the file was replaced
  but may not survive a crash. Relay the message and stop. After
  `E_CRITERION_CHANGED`, offer to list again and preview again; never retry
  unasked.

#### 2. Evals

**File**: `skills/work/update-work-item/evals/evals.json`, in its own form (ids
from 0, `assertions`)

| Id | Scenario | Asserts |
|---|---|---|
| 5 | Tick two and set `status done`; the user says yes | One preview with both texts, boxes and the status; one question; then one `work update` with all three; the request file holds the listing's entries; no Edit on a criterion |
| 6 | The same; the user says no | No Write, Edit or writing command |
| 7 | Tick all; one is ticked and one has no box | The preview shows only what changes and names the one without a box |
| 8 | Move one to a named follow-up | The preview names both items and the text; the command runs only after the yes; both files validated |
| 9 | A part that matches two | Both listed with numbers, a question, no preview |
| 10 | Tick the one named, already ticked | "No change needed"; no preview; no writing command |
| 11 | `parent 42` under `{key}-{number:04d}` | Written as `work-item:PROJ-0042` |

Texts in 5 and 8 hold backticks and `$`. Eval 0 is repeated, as it covers the
whole path of a field change, whose preview and write steps have changed.

#### 3. The contract test

**File**: `tests/integration/evals/test_work_skill_eval_contract.py`

Tests first: a prompt that quotes a criteria listing must have, in every entry,
the keys that the built `accelerator work criteria` prints, and a `box` value the
binary can print. No eval above quotes a refusal. If one is added, its code goes
into `_elicited`.

#### 4. Documentation and changelog

- `docs-site/src/content/docs/guides/which-skill.md:41`: "Change a work item's
  status or fields, or tick or move its criteria".
- `…/skills/work-items.md:82-84`: it changes any frontmatter field and ticks,
  unticks or moves acceptance criteria, with a preview.
- `…/reference/meta-directory.mdx:88-91`: the same addition beside the
  transitions.
- `CHANGELOG.md`: `### Added`, the criterion operations; `### Fixed`,
  `/update-work-item` writes a `parent` the frontmatter check accepts.

#### 5. Eval runs

Follow "Running the evals" below for 0 and 5 to 11.

### Success Criteria

#### Automated Verification

- [ ] The guards pass: `mise run test:unit:tasks --filter 'work_skill_benchmarks or evals_structure or skill_frontmatter'`
- [ ] The quoted output matches the CLI: `mise run test:integration:evals`
- [ ] The skill lints pass: `mise run lint:skill-permissions:check`
- [ ] The documentation builds: `mise run docs:check`
- [ ] Evals 5 to 11 each have a full pass under the final
      text (see "Running the evals")
- [ ] The full run exits 0: `mise run`

#### Manual Verification

- [ ] The skill text reads correctly from start to end, with no sentence left that
      says it changes frontmatter only.
- [ ] In a session with a development build, one tick and one
      move on scratch items work as the preview said.

---

## Phase 4: `/stress-test-work-item`

**Paid runs: 11 evals, approved by the user on 2026-12-30.** Everything before
part 5 is free. This phase needs only today's `accelerator work update`.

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
- **"Capturing Changes", option 1**: "apply the agreed changes to the work item".
- **Step 2** is replaced by these rules:
  1. Change any part of the item that the conversation agreed to change: any
     section, the title or a field. Everything else stays byte for byte.
  2. **Fields first**, in one `accelerator work update` call. `id` (and
     `work_item_id`) is never changed: say so, and do not run the command. Before
     changing `date`, say that it records the creation time and ask. Write
     `parent` as `work-item:<canonical ID>`, with the rule of phase 3, and quote
     values as phase 3 does. If the call fails, report it, change no label or H1,
     and go on with the other edits.
  3. **Then read the file again**, because the Edit tool refuses a file that has
     changed since it was read.
  4. **Then the text edits**: the matching body label and H1 for each changed
     field, then the agreed sections. Add a missing section in the template's
     order.
  5. An edit whose target is not found is reported, and the others go on.
- **Validation**: also run the validator once before the first edit. Afterwards,
  fix only a violation that was not there before. Report any other and leave it,
  because the user has not agreed to that change.
- **Guideline 2**: "Do not change Requirements to bring in an alternative
  approach the user has not agreed to."

The label rules (title case, first match outside a fence, no injection) are
copied from `/update-work-item` in short form.

#### 2. Fixtures and evals

**Files**: `skills/work/stress-test-work-item/evals/files/agreed-changes/work-item.md`
and `…/lacks-assumptions/work-item.md` (new, in the current schema), and
`evals.json` in its own form (ids from 1, `expectations`)

| Id | Scenario | Expects |
|---|---|---|
| 12, 15 (changed) | Only the Acceptance Criteria were agreed | The same result as now, but because nothing else was agreed, not because the skill may not |
| 16 | Summary, Context, Requirements, Open Questions, title and status agreed | Four section edits; both fields in one `work update`; the H1 and `**Status**:` follow; the title, which holds backticks, is in single quotes; validated; nothing else changed |
| 17 | Add Assumptions, set `parent` to a bare number, and one edit whose target is gone | Section in template order; `work-item:<canonical>`; the lost edit reported; the rest applied |
| 18 | A change of `date` was agreed | Warned and asked before the write |
| 19 | A change of `id` is asked for | Refused; `id` unchanged |
| 20 | The user declines the update | Nothing written |
| 21 | Another architecture was raised and not agreed | Listed as an issue; Requirements byte for byte unchanged after the edits |

Eval 15 names an input under a workspace directory that is not in the
repository. Point it at the committed `files/scenario-15/work-item.md`, copied to
the run's scratch directory. 10, 11 and 13 are repeated, as they cover the
summary and the redesign rule.

#### 3. Guards, tests first

- Add the skill to `DIGEST_GUARDED` in
  `tests/unit/tasks/test_work_skill_benchmarks.py` and to `SKILLS` in
  `tests/integration/evals/test_work_skill_eval_contract.py`. The first fails
  until the runs are recorded. That is the expected red of this phase.
- Add it to `NON_EMITTER_TEMPLATE_CONSUMERS` in
  `tests/unit/tasks/test_skill_frontmatter_population.py`, with the template
  block.

#### 4. Documentation and changelog

- `docs-site/src/content/docs/guides/which-skill.md:43`: "Stress-test a work item
  and apply what you agree".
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
- [ ] Both new fixtures are valid: `accelerator corpus frontmatter validate --file <fixture>`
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
2. For each eval, one agent follows the prompt in its own scratch directory, with
   every `accelerator` call simulated. It may not read `evals.json` or
   `benchmark.json`. A second agent grades the saved outputs alone, with evidence
   for each assertion. This is how the current benchmarks were made.
3. Run a phase's evals to the end before correcting anything. Then correct all
   failures at once, in the skill or the evals, and run every new or changed eval
   of the phase again, since the digest has moved. Mention the failed runs in the
   benchmark's notes.
4. Record the run, its `skill_digest`, the model and the tokens used.
5. **Stop before US$25.** Keep a running total of what each session cost, and
   count US$0.50 for each one still running. Start no session that could take the
   total past US$25: ask the user instead. Compare the cost of the first three
   evals with the estimate before going on.

| | New | Changed | Repeated | Sessions |
|---|---|---|---|---|
| Phase 3 | 7 | 0 | 1 | 16 |
| Phase 4 | 6 | 2 | 3 | 22 |
| Total | 13 | 2 | 4 | 38 |

Earlier runs cost US$0.40 to US$0.50 a session, so one round of all 19 is about
US$15 to US$19. That leaves room for about one round of corrections (US$6 to
US$8 a phase), not for one in both phases with certainty. All 19 were approved, so
none is left out to save money: if it runs short, ask.

To check that every new or changed eval ran under the final text, and that no run
under it failed (shown for phase 3; phase 4 uses its own path and `[12,15,16,17,18,19,20,21]`):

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
| 1 to 4 (list, tick, combine, no-ops, matching) | Phase 1; the move half of 2 in phase 2 |
| 5 to 9 (move, layout, order, failed write) | Phase 2 |
| 10 (refusals, changes since the preview) | Phases 1 and 2 |
| 11, 12 | Phase 3, evals 5 to 11 |
| 13 to 16 | Phase 4, evals 12 and 15 to 21 |
| 17 | Phase 4, by reading |
| 18, 19 | Phases 3 and 4 |

- Rules are tested in `work` without files, layout in `work-adapters` against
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

- Work item: `meta/work/PP-1115-tick-and-move-acceptance-criteria-and-lift-the-stress-test.md`
- Work item review: `meta/reviews/work/draft-0ct2xa-tick-and-move-acceptance-criteria-and-lift-the-stress-test-review-1.md`
- Codebase research: `meta/research/codebase/2026-12-30-PP-1115-work-item-criteria-and-stress-test-edits.md`
- Similar implementations: `cli/work-adapters/src/retirement.rs:283-466` (locks
  and undo), `cli/work-cli/src/batch_manifest.rs` (a JSON request)
- Decisions: `meta/decisions/ADR-0045-skills-vs-cli-division-of-labour.md`,
  `meta/decisions/ADR-0053-thin-cli-over-a-hexagonal-ports-and-adapters-core.md`
