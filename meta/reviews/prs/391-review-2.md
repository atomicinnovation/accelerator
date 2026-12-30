---
type: "pr-review"
id: "391-review-2"
title: "[PP-1115] List, tick and move checklist items by section from the CLI"
date: "2026-12-30T21:02:14+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:391"
relates_to: ["pr-review:391-review-1"]
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "safety", "usability", "test-coverage", "architecture"]
review_number: 2
pr_number: 391
tags: ["work-management", "cli"]
last_updated: "2026-12-30T21:02:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #391 - [PP-1115] List, tick and move checklist items by section from the CLI

**Verdict:** COMMENT

This is a full second review, of commit `2cee6b44`, because the design changed after the first one. The command now does what was asked: it lists any section with check boxes, whatever the template, and names it after its heading. One thing should change before the user's own review: a move can overwrite a save of the source and still exit 0. Findings: 0 critical, 1 major, 9 minor inline, and 10 smaller ones listed below.

### What was run

All on scratch copies, with the binary built from this commit.

- 10,000 generated pairs of items with fences, quotations, HTML, tabs, CRLF, nested lists, setext and repeated headings, and no final newline. 3,548 moves succeeded, and no line was lost, doubled or put out of order. 925 were refused and changed nothing. The others had nothing to move or no target.
- 6,000 more pairs that also had lone carriage returns. They found the panic below.
- 200 of the repository's work items: one box changed in each, by exactly one byte, and one move of up to four items between each and another item. 198 moves were right, and 2 were refused as duplicates.
- All 528 work items listed: 531 checklists, and every one has a reference.
- 250 moves killed at random moments: the item was in the source only 115 times, in both files 100 times and in the follow-up only 35 times. It was never in neither.
- 16 moves at once in opposite directions: all finished, and nothing was lost.
- A full disk, on a small disk image with four amounts of free space: always refused, both files unchanged, no temporary file left.
- Links, hard links to the source, another case of the file name, and a read-only directory: refused with both files unchanged.

### Cross-Cutting Themes

- **Programs that take no lock** (flagged by: Safety, twice): the follow-up is checked before the source is written, but neither file is checked against what was first read.
- **Remedies that lead astray in one case** (flagged by: Usability, Correctness): the cause is right, but the first piece of advice can make things worse or point to the wrong place.

### Tradeoff Analysis

- **Completeness vs size**: about 100 lines of production code could go with little loss (see below). The large part is the move, by estimate about 900 production lines. Listing and ticking do not need it. A split would make the review easier but cost rework of finished code, so I would keep it whole unless the size is a problem for the reader.

### Strengths

- ✅ The result of every edit is worked out first and compared with a fresh reading of the whole document. Nesting, open fences and headings that appear or go become refusals.
- ✅ A reference that could mean two sections is never guessed. It is refused, with the line of each.
- ✅ A listed item can be put into a request exactly as it was printed.
- ✅ The follow-up is written first, and the undo starts with the source. Full disks and kills confirm it.
- ✅ The rules are pure and know no Markdown parser. Sections and references know nothing of work items.
- ✅ The faults that no test caught in the first review now have tests.

### Additional Findings

- 🔵 `cli/work-adapters/src/item_changes.rs:145` — The first write of a move, and a tick, also overwrite a save made since the read. The window is shorter, and `--set` already had it. Read, not run (Safety)
- 🔵 `cli/work-cli/src/update.rs:575` — A follow-up with a second hard link is split from it without a message, as a symbolic link would be. Refuse it, or name it in the known limits. Read, not run (Safety)
- 🔵 `cli/work-cli/src/update.rs:594` — A read-only work item (mode 0444) is changed without a word, and its mode stays. `--set` does the same today; a move now does it to a second file. Reproduced (Safety)
- 🔵 `cli/work-cli/src/checklist_refusals.rs:405` — `E_FOLLOW_UP_NOT_FOUND` first says to create the item. It should say that a relative path starts at the working directory, and give "correct the path" first (Usability)
- 🔵 `cli/corpus-adapters/src/checklists.rs:132` — An item `See:` with a quoted list below it is listed as `See: >`. Reproduced (Correctness)
- 🔵 `cli/work/src/checklists.rs:196` — Ranking the refusals takes about 35 lines and 75 of tests. Returning the first one would do, though it might not be the most basic (Architecture)
- 🔵 `cli/work-cli/src/checklists.rs:146` — `remedy_for` picks one of three sentences; the last one is right in every case. About 17 lines (Architecture)
- 🔵 `cli/work/src/checklists.rs:127` — `HeadingChange` tells three cases apart that get one remedy. About 20 lines (Architecture)
- 🔵 `cli/corpus/src/checklists.rs:24` — `ChecklistItem.text` is raw, and every consumer folds its white space again. The reader could do it once (Architecture)
- 🔵 `cli/work-cli/tests/cli_update_checklists.rs` — `an_item_already_ticked_does_not_stop_the_rest`, `items_of_two_sections_move_together` and `a_move_that_would_make_a_heading_names_it` repeat tests of the layers below and could go. Judged by reading (Test Coverage)

## Inline Comments

### `cli/work-adapters/src/item_changes.rs:150` — A save of the source during a move is overwritten, with exit 0
**Severity**: major | **Confidence**: high | **Lens**: Safety

Before the source is written, only the follow-up is read again. The source is replaced with text worked out from the first read, so anything saved to it in between is gone.

Reproduced with the built binary. A second program added a line to `a.md` as soon as `b.md` had changed, which is the worst moment. In 138 of 150 runs the added line was gone afterwards, and the move exited 0 without a message.

**Impact**: Any line of the source can be lost, not only the moved item. The known limits in the description speak only of the item and the follow-up. The visualiser and every editor write without the lock.

**Suggestion**: Just before the source is written, check that it still holds `source.original`. If it does not, put the follow-up back and refuse, for example with `E_SOURCE_CHANGED`. Check both files once before the first write too, so that most cases need no undo. The gap that stays is one write long; name the source in the known limits.

---

### `cli/work-cli/src/update.rs:607` — No test fails when a tick does not hold the file lock
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

I released the lock directly after taking it, in `change_in_place` only (`drop(lock(path)?);`). Every test of the update and the checklists still passed. The lock tests all run a move, or `--set` without `--checklists`.

**Impact**: Without the lock, a tick can overwrite the change of another `accelerator` command. The code is right today, but a later edit could drop the lock and no test would show it.

**Suggestion**: Hold the item's lock in a test, start a tick, edit the file, release the lock, and expect both the edit and the tick.

---

### `cli/corpus-adapters/src/checklists.rs:270` — A box after two tabs cannot be ticked
**Severity**: minor | **Confidence**: high | **Lens**: Correctness

`range.start + 1` assumes that the range of the box starts at `[`. After a marker with wide white space that includes a tab, the parser starts the range earlier.

Reproduced with `-\t\t[ ] a` and with `-   \t[ ] a`. Both are listed as unticked. A tick is refused with `E_CHECKLIST_ITEM_MISPLACED`, and the message sends the reader to look for an open code fence. The file is unchanged.

**Suggestion**: Count from the end, which always stands just after `]`: `range.end - 2`. Add this case to the test of the state offset.

---

### `cli/corpus-adapters/src/checklists.rs:286` — A lone carriage return in the text can make a move panic
**Severity**: minor | **Confidence**: high | **Lens**: Correctness

The Markdown parser ends a line at a lone `\r`, but `line_start` looks only for `\n`. Two items on one such line then get overlapping spans.

Reproduced: in `text\r- [ ] a\r- [ ] b\n- [ ] c\n`, moving items 1 and 2 panics at `cli/work/src/checklists.rs:613` with `byte index 46 is out of bounds` and exit 101. A single move from such a file is refused with advice that does not fit. Both files stay unchanged in every case that I tried, and such files are rare.

**Suggestion**: End a line at `\r`, `\n` or `\r\n` in `line_start`, or refuse a document that has a lone `\r` with a message that says so.

---

### `cli/work-cli/src/checklist_refusals.rs:189` — "Add its heading" is the wrong first remedy when the section exists
**Severity**: minor | **Confidence**: high | **Lens**: Usability

Reproduced: `"section": "Acceptance Criteria"` for a follow-up that has `## Acceptance Criteria` gives "has no section 'Acceptance Criteria' to move to, and a move creates none. Add its heading to ./b.md, or use one of the references it has: … acceptance-criteria".

**Impact**: An agent that takes the first remedy adds the heading a second time. After that, no reference names either section, and nothing in them can be changed.

**Suggestion**: Give the references first, and the heading only for the case that none of them is the section meant. If the kebab-case form of the given text fits a section, name that reference.

---

### `cli/work-cli/src/checklist_refusals.rs:205` — The remedy for a missing item can show an empty section
**Severity**: minor | **Confidence**: high | **Lens**: Usability

Reproduced: in an item with `## S`, then `### Sub` and its boxes, item 1 of `s` gives "section 's' has no item 1. List its items with `… --section s`". That listing succeeds with `"items":[]`.

**Impact**: The agent can conclude that the section has no checklist, while its boxes stand under `sub`.

**Suggestion**: When the section has no item of its own, say so, say that items under a heading below it belong to that heading, and point to the listing without `--section`.

---

### `cli/work-cli/src/checklist_refusals.rs:110` — Nothing tells the caller that a nested box is there and cannot be ticked
**Severity**: minor | **Confidence**: high | **Lens**: Usability

Reproduced with `- Group` and `  - [ ] Child` below it. The listing shows `Group` with `"box": null` and never mentions `Child`. Ticking `Group` gives "put `[ ]` after its list marker", and matching `Child` gives "no item … contains "Child"".

**Impact**: An agent that is asked to tick everything can report that all is done while `Child` is still open, or it gives `Group` a box that nobody wanted. That nested boxes have no entry is a recorded decision; that it stays invisible need not be.

**Suggestion**: Say in this message, when the item holds a nested box, that such a box is changed in the file by hand. Consider a count of nested boxes in the listed item, so that a caller can see them.

---

### `cli/work-cli/src/cli.rs:413` — The help names no exit code, and one sentence is not always true
**Severity**: minor | **Confidence**: high | **Lens**: Usability

Two points for a reader who has only `--help`:

- "see `exit_codes`" names a Rust source module. The help never says that a refusal exits 1, 2 or 4, or that 4 asks for a person. The messages also begin with `Error: E_…`, not with the `E_` code.
- "An item already in the wanted state is left as it is" does not hold for a listed entry. If the same request is sent twice, the second is refused with `E_CHECKLIST_ITEM_CHANGED` and exit 4, because the box has changed.

**Suggestion**: Give the three exit codes in one sentence, and limit the other sentence to items named by `number` or `matching`.

---

### `cli/work-cli/src/checklist_refusals.rs:509` — Several messages and branches have no test
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

I put these single faults into the code, together with the one about the lock, and ran the 3,150 tests of the five crates. No test of this change failed:

- `failed_write(cause)` replaced by `cause` here, in the message for a move that could not be undone. Its tests use a full disk only, not a directory that could not be synced. This is the message a person acts on by hand, so it matters most.
- The message for a misplaced change without a named part, emptied (`misplaced_items`).
- The number of candidates in `E_CHECKLIST_ITEM_AMBIGUOUS`, one too high.
- A follow-up that exists but cannot be read, reported as not found (`cli/work-cli/src/update.rs:584`).
- The range of combining accents in `cli/corpus/src/checklists.rs:9`, cut to its first one.
- A nested list or code block in a quotation, no longer ending the text (`cli/corpus-adapters/src/checklists.rs:132` and `155`).
- The rank of `MovedAndMarked`, put after an item without a box.

**Suggestion**: Most need one more row in a test that exists. Where a case does not matter, simplify the code instead.

---

### `cli/work-cli/src/checklists.rs:142` — Line counting stands twice because a section carries only an offset
**Severity**: minor | **Confidence**: high | **Lens**: Architecture

`line_at` is the same function as in `cli/work/src/checklists.rs`. `SectionCandidate` has the offset `starts_at`, so each consumer needs the whole document to give a line, and `ReadWorkItem` carries both documents into the wording of the messages for this alone.

**Suggestion**: Let the reader give each section its `line`, and use that in `SectionCandidate`. Both functions, `ReadWorkItem` and the `document` parameters can then go, about 25 lines, and nothing is lost.

---

## Per-Lens Results

### Correctness

**Summary**: No input was found that loses an item, ticks the wrong box or writes a damaged document. The defects are a wrong box offset after wide white space, a panic on lone carriage returns, and a stray `>` in one kind of text.

### Safety

**Summary**: The order of the writes, the undo and the locks hold in every failure that was traced or run. The gap is a program that takes no lock: neither file is compared with what was first read.

### Usability

**Summary**: The listing and the request have one shape, and most refusals name the item, the cause and a remedy that works. The remedies for a missing section, a missing item and a nested box mislead in particular cases, and the help gives no exit codes.

### Test Coverage

**Summary**: Most single faults would fail a test. The stand-in readers of the domain tests hide no disagreement with the real reader, because the same rules are tested again with it.

### Architecture

**Summary**: The placement is sound and every dependency points inward. About 100 production lines could go with little loss.

---
*Review generated by /accelerator:review-pr*
