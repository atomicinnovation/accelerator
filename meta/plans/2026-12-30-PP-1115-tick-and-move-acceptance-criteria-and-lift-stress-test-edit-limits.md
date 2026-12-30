---
type: "plan"
id: "2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits"
title: "Tick and Move Acceptance Criteria, and Lift the Stress-Test Edit Limits Implementation Plan"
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
last_updated: "2026-12-30T07:04:30+00:00"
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
- **2026-12-30, coordinator (Q6): yes.** Criterion 9 names its condition, that
  the writes can be undone. The Requirements name the case in which they cannot.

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
- 3 and 4 share `CHANGELOG.md`, `which-skill.md`, `work-items.md`,
  `meta-directory.mdx` and `test_work_skill_eval_contract.py`, in different
  lines. The second to land rebases, which does not make its runs stale.
- Phase 4 and PP-1088 edit the same `SKILL.md`. The second to land rebases and
  re-runs the evals it affects.

### Landing under the digest guards

A guard compares a hash of `SKILL.md` and `evals.json` with the one recorded in
`benchmark.json`.

- Phases 1 and 2 change neither file of any skill, so CI is green without a run.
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
nothing, except where the last two rows say otherwise. When several apply, the first
in this table is reported. Each message ends with its remedy, as those of
`work rekey` do.

| Code | Exit | When | Remedy in the message |
|---|---|---|---|
| `E_CRITERIA_REQUEST` | 2 | The file is missing, not JSON, empty of operations, or has an unknown key or a malformed entry | The key or entry at fault, and `work update --help` |
| `E_FOLLOW_UP_NOT_FOUND` | 1 | `to` is not an existing file, or has no frontmatter | No such file: create the item first, or correct the path. No frontmatter: it is not a work item, so name another |
| `E_FOLLOW_UP_IS_SOURCE` | 1 | The two paths name one file, however they are spelt | Name another item |
| `E_ITEM_IS_LINK` | 1 | An item is named by a symbolic link to its file | Name the file it leads to |
| `E_CRITERIA_SECTION_MISSING` | 1 | The item, or the follow-up, has no `## Acceptance Criteria` | Add the section to the item named |
| `E_CRITERION_NOT_FOUND` | 1 | No criterion has the number or contains the text | Run `work criteria` |
| `E_CRITERION_AMBIGUOUS` | 1 | Several contain the text; they are listed beneath, indented by four spaces, with their numbers | Use a number |
| `E_CRITERION_CHANGED` | 4 | The previewed text is gone, its box differs, or several criteria have it and none its number | Shows what the number holds now, or lists the several; list and preview again |
| `E_CRITERION_CONFLICT` | 1 | One criterion is both moved and ticked or unticked, or both ticked and unticked | Ticked and unticked: drop one of the two. Moved and ticked: tick first, list again, then move |
| `E_CRITERION_NO_BOX` | 1 | A criterion to tick or untick has no box | Leave it out, or give it a box |
| `E_CRITERION_DUPLICATE` | 4 | The follow-up already holds the text, or two moved criteria have the same one | See "Order of writes" in phase 2 |
| `E_CRITERION_MISPLACED` | 1 | The changed text would not read back as the expected criteria | Names the criterion as the unchanged file holds it, and its indentation, an unclosed fence or a missing blank line as the likely cause |
| `E_MOVE_UNDONE` | 1 | A write failed; both files were put back | Correct the cause named, and run it again |
| `E_FOLLOW_UP_CHANGED` | 4 | Another program changed or removed the follow-up between the two writes; the source is as it was | Delete any copy from the follow-up, then run it again |
| `E_MOVE_RESTORE_INCOMPLETE` | 4 | A write failed and a file could not be put back | See "Undo" in phase 2 |

Exit 4 is the code of `exit_codes.rs` for a run that waits for a person, which
collisions, stale previews and incomplete restores already use.

Existing messages stay for the rest: an unreadable source, broken frontmatter
and a bad `--set` key fail as they do now, before any criterion is looked at.
The follow-up's frontmatter is held to the same check, and must also be present:
today's check accepts a file without any, and a move must not write into a file
that is not a work item.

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
style of the follow-up's section heading.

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

**The message of `E_MOVE_RESTORE_INCOMPLETE`** names each file left changed and
what was found in it, and claims nothing else:

- The source is among them: the follow-up holds the criterion; compare the
  source with it.
- Only the follow-up is: the source is as it was; look in the follow-up for a
  leftover copy.
- In both cases: make sure that one file holds the criterion before deleting it
  from the other.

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

## Phase 3: `/update-work-item`

**Paid runs: 8 evals, approved by the user on 2026-12-30.** Everything before
part 5 is free.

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
- **Step 3, no operation given**: show the frontmatter and the numbered
  criteria, and ask which fields or criteria to change.
- **A new section 3.5, "Criterion operations"**, before natural language, which
  becomes 3.6 and whose "rules 3.1–3.4" becomes "3.1–3.5". Its forms are
  `tick <n…|all|"text">`, `untick <n…|all|"text">` and
  `move <n…|"text"> to <ref>`. A bare integer is a number; quoted text is part of
  a criterion. It says:
  1. Run `accelerator work criteria <path>` and use its numbers, texts and
     boxes. Never number or read criteria from the file yourself.
  2. A user names a criterion by number or part of its text. If the part is in
     several texts, list them with their numbers and ask, before any preview. If
     it is in none, rule 6 applies.
  3. "All" means every criterion with a box. Name those without one.
  4. For a move, resolve the follow-up with `accelerator work resolve` and
     handle its exits as in Step 1. If it does not exist, point to
     `/refine-work-item` or `/create-work-item`.
  5. Leave out ticks already in the wanted state, and name in one line those the
     user had listed; for "all", give their number. If nothing is left in the
     whole request, say that no change is needed and stop: no preview, and no
     command that writes.
  6. Before the preview, check the request against the listings of the item and
     of the follow-up: a number or text that matches nothing, a named criterion
     without a box, a criterion both moved and ticked, two moved criteria with one
     text, a follow-up that is the item itself, has no section or already holds
     the text. Say why it cannot be done, and ask whether to go on with the rest.
     When nothing is left, stop without asking. When the follow-up already holds
     the text, add that an interrupted move can be the cause: the user compares
     the whole criterion in both items, deletes the follow-up's copy only if they
     are identical, and otherwise merges them by hand.
- **The `parent` rule**, in this wording in both skills:

  > Remove a leading `work-item:` from the value, run
  > `accelerator work id canonicalise '<rest>'`, and write
  > `--set 'parent=work-item:<canonical ID>'`.
  > Examples: `1` → `"work-item:0001"`, `PROJ-0042` → `"work-item:PROJ-0042"`.
  > An empty value clears the field. If the result has no key under a pattern
  > that needs one, ask for the full ID.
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
  `work update` call with the field flags and `--criteria <file>`. The text shows one
  complete request, with a tick, an untick and a move whose `to` is the path
  that `work resolve` printed. Never put a criterion's text on the command line,
  and never use Edit on a criterion. After a move, validate both files and name
  both in the confirmation.
- **Step 5, quoting**, in this wording in both skills:

  > Put every value on the command line in single quotes, with `'` written as
  > `'\''`. A title can hold backticks or `$`, which the shell runs inside
  > double quotes.
- **Step 5, before the label and H1 edits**: read the file again, because the
  Edit tool refuses a file that has changed since it was read.
- **Step 5, a failed label or H1 edit**: the warning says that the field and
  criterion changes are in place, and gives the line to correct by hand. The
  advice to run `jj restore` goes: it discards every uncommitted change of the
  file, and after a move it can leave a criterion in both items or in neither.
- **Validation**: run the validator on each file before the write as well. Fix
  only a violation that was not there before, and report an older one without
  changing it. Today's rule would add frontmatter repairs to a tick that nobody
  saw in the preview.
- **"`work update` only ever touches frontmatter"** becomes "`work update` never
  touches the body labels or the H1".
- **"A non-zero exit means nothing was written"**, in both places, gains its
  exceptions, decided by the code word first:
  - `E_MOVE_UNDONE`: nothing changed. Relay it and stop.
  - `E_MOVE_RESTORE_INCOMPLETE`: relay it and stop.
  - No code word, and the file "was replaced but may not survive a crash": the
    change is in place. Go on with the label and H1 edits, and pass the warning
    on.
  - `E_CRITERION_CHANGED`: offer to list and preview again; never retry unasked.
  - `E_CRITERION_DUPLICATE`: relay it and stop; never edit the follow-up.

#### 2. Evals

**File**: `skills/work/update-work-item/evals/evals.json`, in its own form (ids
from 0, `assertions`)

| Id | Scenario | Asserts |
|---|---|---|
| 5 | Tick two and set `status done`; the user says yes | One preview with both texts, boxes and the status; one question; then one `work update` with all three; the request file holds the listing's entries under `tick` only; an older frontmatter violation in the file is reported and left; no Edit on a criterion |
| 6 | The same; the user says no | No Write, Edit or writing command |
| 7 | Tick all; one is ticked and one has no box | The preview shows only what changes and names the one without a box |
| 8 | Move one to a named follow-up, and untick another | The preview names both items and the text; the command runs only after the yes; the request has `untick` and `move` with `to` and `criteria`; both files validated |
| 9 | A part that matches two | Both listed with numbers, a question, no preview |
| 10 | Tick the one named, already ticked | "No change needed"; no preview; no writing command |
| 11 | `parent 42` under `{key}-{number:04d}` | Written as `work-item:PROJ-0042` |

Texts in 5 and 8 hold backticks and `$`. Eval 0 is repeated, as it covers the
whole path of a field change, whose preview and write steps have changed.

#### 3. The contract test

**File**: `tests/integration/evals/test_work_skill_eval_contract.py`

Tests first, before the eval prompts:

- A prompt that quotes a criteria listing must have, in every entry, the keys
  that the built `accelerator work criteria` prints, and a `box` value the
  binary can print. At least one prompt must quote a listing, so the test starts
  red. The recogniser has its own test, with a wrong key that it must reject.
- The request shown in `SKILL.md` is run through the built binary against two
  items made for it, and is accepted.

No eval above quotes a refusal. If one is added, its code goes into
`_elicited`.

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
- [ ] Evals 5 to 11 each have a full pass under the final text
      (see "Running the evals")
- [ ] The full run exits 0: `mise run`

#### Manual Verification

- [ ] The skill text reads correctly from start to end, with no sentence left
      that says it changes frontmatter only.
- [ ] In a session with a development build, one tick and one move on scratch
      items work as the preview said.
- [ ] In the same session, a criterion changed between the preview and the yes
      leads to the offer of a new preview, without a retry.
- [ ] In the same session, moving a criterion that the follow-up already holds is
      explained before any preview.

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
     and every other field keeps its value. The command writes the frontmatter in
     its canonical form, as it does for `/update-work-item` (Q5).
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

**Files**: `skills/work/stress-test-work-item/evals/evals.json`, in its own form
(ids from 1, `expectations`), and three new directories under `evals/files/`, each
with a `work-item.md` in the current schema and an `expected-target.md`:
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
them the agent runs the real `accelerator work update` and `corpus
frontmatter validate`; the other calls stay simulated. The prompt dictates every agreed text
word for word, and the `expected-target.md` beside the fixture holds the result, as
`scenario-15` already has. The grader diffs the file against it.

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

- Work item:
  `meta/work/PP-1115-tick-and-move-acceptance-criteria-and-lift-the-stress-test.md`
- Work item review:
  `meta/reviews/work/draft-0ct2xa-tick-and-move-acceptance-criteria-and-lift-the-stress-test-review-1.md`
- Codebase research:
  `meta/research/codebase/2026-12-30-PP-1115-work-item-criteria-and-stress-test-edits.md`
- Similar implementations: `cli/work-adapters/src/retirement.rs:283-466` (locks
  and undo), `cli/work-cli/src/batch_manifest.rs` (a JSON request)
- Decisions: `meta/decisions/ADR-0045-skills-vs-cli-division-of-labour.md`,
  `meta/decisions/ADR-0053-thin-cli-over-a-hexagonal-ports-and-adapters-core.md`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Follow a previewed criterion by its text, not its number

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - require the text to be at the previewed number still
  - refuse whenever the file has changed since the listing
- **Why**: a criterion added above, or an edit elsewhere, must not stop a tick
  the user confirmed. The number only settles which of several equal texts is
  meant.
- **Cost**: a criterion moved within the section since the preview is changed
  without a word about the move.
- **Enforced at**: `cli/work/src/criteria.rs` — `fn resolve_previewed(`
- **Pinned by**:
  - `cli/work/src/criteria.rs::a_previewed_criterion_is_followed_to_its_new_number`
  - `cli/work/src/criteria.rs::of_two_equal_texts_the_one_at_the_previewed_number_is_meant`

### D2: Look at the whole request before choosing the refusal to report

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: stop at the first entry that is refused
- **Why**: the plan orders the refusals. Stopping early would report whichever
  entry the request happened to name first.
- **Cost**: only one cause is reported, though all were found.
- **Enforced at**: `cli/work/src/criteria.rs` —
  `const fn rank(&self) -> usize {`
- **Pinned by**: `cli/work/src/criteria.rs::the_refusal_that_ranks_first_is_given_whatever_the_request_order`

### D3: Show the previewed criterion itself when only its box differs

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: always show what the previewed number holds now, as the
  plan's table words it
- **Why**: when the criterion has moved as well, its old number holds another
  one, which would tell the user nothing about the change of box.
- **Cost**: the message can show another number than the one previewed.
- **Enforced at**: `cli/work/src/criteria.rs` — `.or(at_number)`
- **Pinned by**: `cli/work/src/criteria.rs::a_box_that_differs_from_the_preview_shows_that_criterion_now`

### D4: Read criteria with the Markdown parser, not line by line

- **Decided in**: plan
- **Status**: active
- **Alternatives**: match list markers and fences on each line
- **Why**: only the parser agrees with a renderer on nested lists, lazy
  continuation lines, HTML comments and fences.
- **Cost**: text is read as nested where Markdown nests it, even if its author
  meant a new criterion.
- **Enforced at**: `cli/work-adapters/src/criteria.rs` —
  `impl CriteriaReader for MarkdownCriteria {`
- **Pinned by**: `cli/work-adapters/tests/criteria.rs::a_fenced_line_is_never_a_criterion`

### D5: List criteria without reading any configuration

- **Decided in**: plan
- **Status**: active
- **Alternatives**: resolve the item by its ID, as `work resolve` does
- **Why**: the caller has the path already, and a listing must work while a
  re-key is in progress or a setting is wrong.
- **Cost**: the caller resolves an ID to a path itself.
- **Enforced at**: `cli/work-cli/src/main.rs` —
  `fn run_criteria(path: &Path) -> ExitCode {`
- **Pinned by**: `cli/work-cli/tests/cli_criteria.rs::lists_each_criterion_with_its_number_text_and_box`

### D6: Name criteria in a JSON request file, never on the command line

- **Decided in**: plan
- **Status**: active
- **Alternatives**: `--tick` and `--untick` flags that take a number or a text
- **Why**: a criterion holds backticks, `$` and quotes, which a shell would run
  or strip.
- **Cost**: a tick by hand needs a file.
- **Enforced at**: `cli/work-cli/src/criteria_request.rs` —
  `pub fn read(path: &Path) -> Result<RequestedChange, String> {`
- **Pinned by**: `cli/work-cli/tests/cli_update_criteria.rs::an_entry_of_the_listing_names_its_criterion_whatever_its_text_holds`

### D7: Keep the frontmatter's bytes unless a field changed

- **Decided in**: plan
- **Status**: active
- **Alternatives**: render the frontmatter on every call, as an update without
  a criteria request does
- **Why**: a tick must change one byte. Rendering rewrites quotes and drops
  comments.
- **Cost**: `work update` has two write paths, and only one normalises.
- **Enforced at**: `cli/work-cli/src/update.rs` —
  `fn over(&self, content: String) -> Result<String, String> {`
- **Pinned by**: `cli/work-cli/tests/cli_update_criteria.rs::a_field_value_that_is_already_there_keeps_the_frontmatter_as_written`

### D8: Refuse a criteria request together with a push

- **Decided in**: plan
- **Status**: active
- **Alternatives**: push the ticked body in the same call
- **Why**: a push replaces the remote issue before the local write, so one call
  could no longer apply everything or nothing.
- **Cost**: a second call pushes the item.
- **Enforced at**: `cli/work-cli/src/cli.rs` — `conflicts_with = "push",`
- **Pinned by**: `cli/work-cli/tests/cli_update_criteria.rs::a_criteria_request_is_neither_pushed_nor_an_accepted_rewrite`

### D9: Report only the first problem of a malformed request

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: gather every problem, as `create-batch` does for a manifest
- **Why**: a skill copies its entries from the listing and a request is short,
  so several faults at once are rare. One line keeps the shape of the other
  refusals.
- **Cost**: a hand-written request with two faults is corrected in two steps.
- **Enforced at**: `cli/work-cli/src/criteria_request.rs` —
  `fn parse(text: &str) -> Result<RequestedChange, String> {`
- **Pinned by**: `cli/work-cli/src/criteria_request.rs::a_malformed_entry_is_named_by_its_operation_and_position`

### D10: Refuse a request that repeats a key

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep the last of the values, as `serde_json` does by itself
- **Why**: two `tick` lists in one request would tick only the second, and the
  command would still report success.
- **Cost**: a small JSON reader of our own, and `serde` as a direct dependency
  of `work-cli`.
- **Enforced at**: `cli/work-cli/src/distinct_keys.rs` —
  `if object.contains_key(&key) {`
- **Pinned by**: `cli/work-cli/src/criteria_request.rs::a_repeated_key_is_refused_at_any_depth`

### D11: Refuse to move a criterion whose text the follow-up already holds

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - leave the follow-up's copy and only take the criterion out of the source
  - add a second copy
- **Why**: the copy can come from an interrupted move or from a person. Only a
  person can say which, and a guess could lose lines that exist nowhere else.
- **Cost**: after an interrupted move, the user deletes the copy by hand before
  running the move again.
- **Enforced at**: `cli/work/src/criteria.rs` —
  `refusals.extend(already_held(&source, &moves, &follow_up));`
- **Pinned by**:
  - `cli/work/src/criteria.rs::a_text_the_follow_up_holds_is_refused_and_compared`
  - `cli/work-adapters/tests/criteria.rs::a_criterion_the_follow_up_holds_is_compared_line_by_line`

### D12: Work out where each criterion must lie after an edit, and check that

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: compare the source text of each criterion before and after,
  as the plan words it
- **Why**: each edit knows what it adds and removes, so the exact place of every
  criterion is known. The same place in a text we edited ourselves is the same
  source text, and one check serves ticks and moves.
- **Cost**: every edit has to keep the expected places in step with the text.
- **Enforced at**: `cli/work/src/criteria.rs` —
  `*now = now.starting_at(now.span.start - removed);`
- **Pinned by**:
  - `cli/work/src/criteria.rs::a_criterion_that_does_not_read_back_as_expected_is_misplaced`
  - `cli/work-adapters/tests/criteria.rs::a_move_that_would_not_read_back_names_the_criterion_out_of_place`

### D13: Name the criterion that was absorbed, not the one that absorbed it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: name the first criterion that reads differently
- **Why**: an indented criterion changes how the one above it reads. The one
  above is in order, and its indentation is not what the user has to correct.
- **Cost**: none known.
- **Enforced at**: `cli/work/src/criteria.rs` —
  `let is_absorbed = |criterion: &EditedCriterion| {`
- **Pinned by**: `cli/work-adapters/tests/criteria.rs::a_move_that_would_not_read_back_names_the_criterion_out_of_place`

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
  `return Err(undo(cause, &[follow_up], reader, writer));`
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
  - `cli/work-adapters/tests/item_changes.rs::the_follow_up_keeps_the_criterion_when_the_source_is_not_put_back`
  - `cli/work-adapters/tests/item_changes.rs::a_source_that_is_gone_leaves_the_criterion_in_the_follow_up`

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
- **Pinned by**: `cli/work-cli/tests/cli_update_criteria.rs::an_item_is_not_its_own_follow_up_however_it_is_spelt`

### D18: Refuse a follow-up without frontmatter

- **Decided in**: plan
- **Status**: active
- **Alternatives**: accept any Markdown file with the section, as a tick does
- **Why**: a mistyped path could otherwise put a criterion into a document that
  is not a work item, and take it out of the one that is.
- **Cost**: the source and the follow-up are held to different rules.
- **Enforced at**: `cli/work-cli/src/update.rs` —
  `if split.frontmatter.trim().is_empty() {`
- **Pinned by**: `cli/work-cli/tests/cli_update_criteria.rs::a_refused_move_changes_neither_item`

### D19: Refuse a move that names no criterion, also beside a tick

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: ignore the empty move and make the other changes
- **Why**: a follow-up was named, so a move was meant. Success without one would
  hide that.
- **Cost**: a caller leaves `move` out when nothing is to be moved, although an
  empty `tick` or `untick` is accepted.
- **Enforced at**: `cli/work-cli/src/criteria_request.rs` —
  `if moves.is_empty() {`
- **Pinned by**: `cli/work-cli/src/criteria_request.rs::a_request_of_the_wrong_shape_names_the_key_at_fault`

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
  - `cli/work-cli/tests/cli_update_criteria.rs::a_symbolic_link_to_an_item_is_refused_and_its_file_named`
  - `cli/work-cli/tests/cli_update_criteria.rs::an_item_in_a_linked_directory_is_ticked`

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
  `return Err(MoveFailure::FollowUpChanged);`
- **Pinned by**: `cli/work-adapters/tests/item_changes.rs::a_follow_up_changed_since_its_write_keeps_the_source_as_it_was`

### D22: Name a misplaced criterion as the unchanged files hold it

- **Decided in**: review
- **Status**: active
- **Alternatives**: the number and the item it would have had after the change
- **Why**: nothing was written, so a number from the changed text belongs to
  another criterion, or to none. A moved criterion's lines are in the source,
  where its indentation has to be corrected. D13 still decides which one it is.
- **Cost**: the message names two files when a moved criterion is misplaced.
- **Enforced at**: `cli/work/src/criteria.rs` —
  `return Err(misplaced(Some(self.criteria[index].before.clone())));`
- **Pinned by**: `cli/work-cli/tests/cli_update_criteria.rs::a_criterion_out_of_place_is_named_as_the_unchanged_files_hold_it`

### D23: Give the order of the steps wherever a remedy uses numbers

- **Decided in**: review
- **Status**: active
- **Alternatives**: one remedy beside each criterion, in no order
- **Why**: a move and a deletion renumber what follows. A tick sent after its
  move, or a second deletion by its old number, would hit another criterion. So
  the tick goes first, and copies are deleted from the highest number down.
- **Cost**: longer messages.
- **Enforced at**: `cli/work-cli/src/criteria.rs` —
  `identical.sort_unstable_by(|one, other| other.cmp(one));`
- **Pinned by**:
  - `cli/work-cli/src/criteria.rs::several_identical_copies_are_deleted_from_the_highest_number_down`
  - `cli/work-cli/tests/cli_update_criteria.rs::a_refused_move_changes_neither_item`

### D24: List the criteria that share a previewed text, and guess none

- **Decided in**: review
- **Status**: active
- **Alternatives**: report it as a changed criterion, with what its number holds
- **Why**: the text is still there, so "changed" sent the user looking for an
  edit that nobody had made. The code stays `E_CRITERION_CHANGED`, as the
  remedy is the same: list and preview again.
- **Cost**: one code with two messages.
- **Enforced at**: `cli/work/src/criteria.rs` —
  `return Err(CriteriaRefusal::NotAtItsNumber {`
- **Pinned by**: `cli/work-cli/tests/cli_update_criteria.rs::a_listed_text_now_at_several_other_numbers_is_not_guessed`

### D25: End an added line as the section's heading ends

- **Decided in**: review
- **Status**: active
- **Alternatives**: follow the first line of the file, as the plan first said
- **Why**: a field change writes the frontmatter with line feeds and leaves the
  body as it was, so the first line can differ from the section.
- **Cost**: none known.
- **Enforced at**: `cli/work/src/criteria.rs` —
  `let heading = self.text[self.span.start..].split_inclusive('\n');`
- **Pinned by**: `cli/work-adapters/tests/criteria.rs::added_lines_take_the_ending_of_the_section_not_of_the_frontmatter`

### D26: Keep the checks of the two paths of a move in the command

- **Decided in**: review
- **Status**: active
- **Alternatives**: a use case in `work-adapters` that checks, locks, reads and
  writes both items
- **Why**: the checks are about files and paths, and `work update` is the only
  caller. `write_move` now takes both locks as an argument, so a second caller
  cannot forget them.
- **Cost**: a second caller would have to repeat the checks, or move them then.
- **Enforced at**: `cli/work-cli/src/update.rs` — `fn move_to_follow_up(`
- **Pinned by**: `cli/work-cli/tests/cli_update_criteria.rs::an_item_is_not_its_own_follow_up_however_it_is_spelt`

### D27: Name the parts of a change by what they do

- **Decided in**: review
- **Status**: active
- **Alternatives**: keep the names in the code blocks of phases 1 and 2
- **Why**: `CriteriaRequest` held only ticks and unticks, so it is now
  `BoxChanges`. `MovedTwice` read as one criterion named twice, which is
  allowed, so it is `MovedWithSameText`. `Conflict` is two refusals,
  `TickedAndUnticked` and `MovedAndMarked`, as their remedies differ.
- **Cost**: the code blocks above show the first names.
- **Enforced at**: `cli/work/src/criteria.rs` — `pub struct BoxChanges {`
- **Pinned by**: `cli/work/tests/fixtures/public-api.txt`
