---
type: "pr-review"
id: "391-review-1"
title: "[PP-1115] List, tick and move acceptance criteria from the CLI"
date: "2026-12-30T13:49:03+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:391"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["safety", "correctness", "test-coverage", "architecture", "code-quality", "usability", "documentation"]
review_number: 1
pr_number: 391
tags: ["work-management", "cli"]
last_updated: "2026-12-30T13:49:03+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #391 - [PP-1115] List, tick and move acceptance criteria from the CLI

**Verdict:** COMMENT

This review covers only the changes from `7d033d77` to `13fff655`. The core is sound. I could not make a tick, an untick or a move damage or lose a criterion, with one exception: a path that is a symbolic link. Two findings are major: that link, and a guard on the source that no test protects. The rest is minor, and most of it is about messages and documents that say slightly more, or something other, than what happened. Findings: 0 critical, 2 major, 22 minor, 6 suggestions.

### What was run

All on scratch copies, with the binary built from this branch.

- 6,000 generated pairs of items with nested lists, fences, HTML comments, tabs, CRLF, Unicode and no final newline. 2,682 moves succeeded: the listings were as expected, and no line was lost or added. 1,077 were refused and changed nothing. The other 2,241 pairs had nothing to move.
- 400 moves killed at random moments. The criterion was in the source only 214 times, in both items 61 times and in the follow-up only 125 times. It was never in neither, and no file was half written.
- 15 rounds of 12 moves at once in opposite directions. Every move finished and nothing was lost.
- About 35 malformed or unusual requests, among them repeated keys written with escapes. None was misread.
- 761 tests on a scratch copy, which all passed, then again with each of 19 single faults put into the code. 13 faults were caught. Six passed every test, and they are listed below. Faults in the undo, the locks, the follow-up's read-back, the previewed box and the repeated-key check were all caught.

### Cross-Cutting Themes

- **Messages after a refusal** (flagged by: Usability, Correctness, Safety): the cause is nearly always right, but some remedies use numbers that are out of date, or do not give the order of the steps. Agents will follow these messages in the later phases.
- **Claims without their exceptions** (flagged by: Documentation, Code Quality): the changelog, the help and `exit_codes.rs` each state a rule that the code does not fully keep.

### Strengths

- ✅ The expected result of an edit is worked out first and compared with a fresh reading of the document. Nesting, open fences and headings formed by a removal all become refusals, not silent damage.
- ✅ The follow-up is written first. The undo starts with the source and stops at the first file that it cannot restore.
- ✅ One file under two names is found by device and inode. Hard links, another case and `..` paths were all refused.
- ✅ The rules are pure and sit in the domain crate. The refusals carry data, and only the CLI words them.
- ✅ A tick changes one byte, also in files with CRLF or without a final newline.

### General Findings

- 🔵 **Safety**: Predates this change. In 2 of the 400 killed runs, a lock directory was left that the next command could not reclaim. That command gave up with `could not acquire the update lock`.
- 🔵 **Correctness**: Predates this change. `work update --set` on an item that starts with a byte order mark puts a second frontmatter block above the first one.

### Additional Findings

- 🔵 `cli/work-cli/src/criteria.rs:133` — With two criteria of one text, `E_CRITERION_CHANGED` says that the criterion changed, when it only moved and the command cannot tell which is meant. The help and `exit_codes.rs` leave this case out. Reproduced (Usability)
- 🔵 `cli/work-cli/src/criteria.rs:313` — When a file is gone or cannot be read, the restore advice still says to look in it or compare with it (Usability)
- 🔵 `cli/work-cli/src/cli.rs:381` — "Any key may be left out" holds only for `tick`, `untick` and `move`. `move` needs `to` and `criteria`, and an entry with `text` needs `box` (Documentation)
- 🔵 `cli/work-adapters/src/criteria.rs:167` — No test has a criterion with two nested blocks. Letting the last one end the text passes every test (Test Coverage)
- 🔵 `cli/work-cli/src/criteria.rs:96` — No test reports a fault of the source while a follow-up is given. Naming the follow-up instead passes every test (Test Coverage)
- 🔵 `cli/work-cli/src/update.rs:570` — No test has a follow-up whose frontmatter is not a mapping or not valid YAML. Deleting the check passes every test (Test Coverage)
- 🔵 `cli/work/src/criteria.rs:357` — No test finds more than one criterion already held. Reporting only the first passes every test (Test Coverage)
- 🔵 `cli/work/src/criteria.rs:636` — No test compares a held criterion that ends in CRLF. Dropping that case passes every test (Test Coverage)
- 🔵 `cli/work-cli/src/update.rs:508` — The rules of a move (the follow-up is an item, is not the source, and is read under both locks) sit in the command layer, so a second caller would get none of them (Architecture)
- 🔵 `cli/work-adapters/src/item_changes.rs:124` — `write_move` is safe only under both locks, but its signature does not ask for them. `apply_retirement` takes a guard as proof (Architecture)
- 🔵 `cli/work/src/criteria.rs:86` — `CriteriaReader::read` returns `None` both for a missing section and for frontmatter that never closes, so the right message depends on the order of calls (Architecture)
- 🔵 `cli/work/src/criteria.rs:166` — `MovedTwice` reads as one criterion named twice, which is allowed. It means two criteria with one text; `MovedWithSameText` would say so (Architecture, Code Quality)
- 🔵 `cli/work-cli/src/update.rs:576` — `update_item` is two operations behind an `Option`. With a request it ignores `push` without a word, and only the flag conflict prevents that (Code Quality)
- 🔵 `cli/work-adapters/src/criteria.rs:228` — The rule for a blank end is written here and in the domain, and the read-back needs both to agree (Code Quality)
- 🔵 `cli/work/src/criteria.rs:102` — `CriteriaRequest` holds only ticks and unticks, while "criteria request" elsewhere means the whole request. `BoxChanges` would be clearer (Architecture)
- 🔵 `cli/work/src/criteria.rs:23` — The offsets count bytes from the start of the whole document, and a mark is one byte. The port does not say so (Architecture)
- 🔵 `cli/work/src/criteria.rs:522` — `append` tests `is_first` three times to handle two cases. One function for each case would be easier to check (Code Quality)
- 🔵 `cli/work/src/criteria.rs:256` — Several bad references are reported one run at a time, and the message does not say that there are more (Usability)
- 🔵 `cli/work-cli/src/criteria.rs:154` — `E_CRITERION_NO_BOX` could also say how to add a box (Usability)
- 🔵 `cli/work-adapters/src/item_changes.rs:86` — `changed_by_another` also covers a file that cannot be read (Code Quality)

## Inline Comments

### `cli/work-cli/src/update.rs:514` — A move through a symbolic link leaves the real item unchanged and exits 0
**Severity**: major | **Confidence**: high | **Lens**: Safety

The checks accept a source or follow-up that is a symbolic link to a file under its own directory. The atomic write then replaces the link with a regular file. It does not write to the target.

Reproduced with the built binary, where `b.md` is a link to `real.md` in the same directory:

```
work update a.md --criteria move-1-to-b.json    # exit 0, no message
a.md      []                  the criterion is gone
b.md      [z, one]            now a regular file, no longer a link
real.md   [z]                 the real follow-up never got it
```

With the source as the link, the real source keeps the criterion and the follow-up has it too. The two names also take different locks.

**Impact**: The user is told that the move worked, but the real follow-up does not hold the criterion. The text is not lost, because it is in the file that replaced the link. Such links are rare. The plan records that the store replaces links, and that predates this change. What is new is that a second file loses text on the strength of that write.

**Suggestion**: Refuse a move when either path is itself a symbolic link, and name its target. Or resolve both paths before the locks, and lock and write the resolved files. A linked directory already works. A link to a file outside the directory is already refused, with both files unchanged.

---

### `cli/work/src/criteria.rs:251` — No test fails when the source is not read back after a move
**Severity**: major | **Confidence**: high | **Lens**: Test Coverage

I replaced `source.read_back(reader)?` with `source.text` in a scratch copy. All 761 tests of the criteria and update code still passed.

This read-back is the only guard against a criterion that stays behind being nested by the removal. Move criterion 2 of this source:

```
- a
 - b
  - c
```

All three are criteria. Without `b`, `c` nests under `a`. The binary refuses this today with `E_CRITERION_MISPLACED`, which is right. With the guard gone, the source would be written with one criterion fewer and exit 0.

**Impact**: The code is right, but a later change could drop the main protection of the source and no test would show it.

**Suggestion**: Add this case to `cli/work-adapters/tests/criteria.rs`, and expect `Misplaced` with `ItemRole::Source` and the text `c`.

---

### `cli/work-cli/src/criteria.rs:148` — "Make two requests" can tick the wrong criterion
**Severity**: minor | **Confidence**: high | **Lens**: Usability

The message does not say which request goes first. Take an item with criteria one to four, and a request that ticks and moves number 3. It is refused with this message. Send the move first and then the tick, still with number 3: both exit 0, and criterion `four` is now ticked. I reproduced this.

If the tick goes first and the criterion is named by its listed entry, the move is refused with `E_CRITERION_CHANGED`, because its box has changed.

**Suggestion**: For a conflict with a move, say "Tick or untick it first, list the criteria again, then move it". For tick against untick, say only "Drop one of the two".

---

### `cli/work-adapters/src/item_changes.rs:130` — The visualiser server can overwrite the follow-up during a move
**Severity**: minor | **Confidence**: medium | **Lens**: Safety

Found by reading, not reproduced. `write_frontmatter` in `cli/visualiser/server/src/file_driver.rs` changes an item's status under a mutex inside its own process. It never takes the `.lockdir` lock.

1. The visualiser reads the follow-up for a status change.
2. The move writes the follow-up with the criterion.
3. The visualiser replaces the follow-up with its own copy, made from the bytes of step 1.
4. The move writes the source without the criterion and exits 0.

**Impact**: The criterion is then in neither file, and nothing is reported. The window is a few milliseconds and needs a status change of that same item, so I rate it minor. The missing lock predates this change. The description says that the locks do not hold back an editor, but does not name the visualiser.

**Suggestion**: Read the follow-up again just before the source write, and stop if it is not `follow_up.content`. This also narrows the window for editors. Let the visualiser take the file lock in a later change, and name it in the known limits until then.

---

### `cli/work-cli/src/criteria.rs:209` — Advice to delete several criteria by number goes stale after the first
**Severity**: minor | **Confidence**: high | **Lens**: Usability

After an interrupted move of two criteria, the message says "delete criterion 2 ... delete criterion 3". A number is a position, so the first deletion moves the later ones up. If someone has added a criterion after the two copies, "criterion 3" is then that new one. The quoted text warns a careful reader. An agent that works by number may delete a criterion that exists nowhere else.

Each line also says to run the move again, which works only once every copy is gone.

**Suggestion**: List the copies, then give the advice once: "If an interrupted move left these copies, delete them all, the highest number first, then run the move again".

---

### `cli/work-cli/src/criteria.rs:171` — E_CRITERION_MISPLACED can name the wrong number and the wrong cause
**Severity**: minor | **Confidence**: high | **Lens**: Correctness, Usability

Both cases were reproduced:

- The section holds `Para`, then `1. [ ] a`, then `2. [ ] b`, with no blank line. Moving `a` is refused, and the message names `1. [ ] b`. The file did not change, so `b` is still criterion 2. The number comes from `read_back`, which counts after the removal. The cause given is indentation or an open fence. The real cause is the missing blank line: a list that starts at 2 cannot interrupt a paragraph.
- The source holds `  - [x] two`, indented by two spaces. The message says `criterion "2. [x] two" of ./b.md` and "Check its indentation". `b.md` has no criterion 2, and the line to fix is in the source.

**Impact**: Nothing is written, but the user looks in the wrong file or acts on the wrong number.

**Suggestion**: Give each criterion the number it has in the source, name the file whose lines need the fix, and add the missing blank line to the causes.

---

### `CHANGELOG.md:445` — The entry promises more than the command does
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

- "Both items change or neither does" has exceptions. A process stopped between the writes, or an undo that fails, leaves the follow-up changed and the source not. In 400 runs that I killed at random moments, 61 ended with the criterion in both items. `exit_codes.rs` and the description name these cases. The changelog is what users read.
- "without a box or changed since it was listed refuses the whole request" is true only in part. A criterion without a box can be moved. A change is noticed only when the criterion is named by its listed entry, not by number.

**Suggestion**: "A failed move is undone. If it is cut short, or cannot be undone, a criterion can be in both items, never in neither, and the command or the next attempt says so." Also "without a box to tick" and "named by its listed entry and changed since".

---

### `cli/work-cli/src/exit_codes.rs:172` — Not every refusal has a code and a remedy
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

The comment says that `work update --criteria` prints `Error: <code>: <what>. <remedy>` for every refusal. These exit 1 in another form:

```
Error: cannot move criteria of ./a.md to ./b.md: unterminated frontmatter block
Error: cannot move criteria of ./a.md to ./b.md: frontmatter is not a mapping
could not read ./zz.md: No such file or directory (os error 2)
could not acquire the update lock: cannot write under 'r/b.md.lockdir': ...
```

The `--help` text also says that a refusal "names its remedy".

**Impact**: The later skill phases will read these codes, and an author who trusts the comment will miss these cases.

**Suggestion**: Limit the sentence to the codes listed, and say that read, frontmatter and lock failures exit 1 with a plain message.

---

### `cli/work/src/criteria.rs:625` — A CRLF follow-up gets LF lines once its frontmatter was changed
**Severity**: minor | **Confidence**: high | **Lens**: Correctness

`line_ending_of` looks at the document's first line. `work update --set` writes the frontmatter with LF and leaves the body in CRLF. After that, a move into an empty section adds LF lines to the CRLF body. Reproduced:

```
## Acceptance Criteria\r\n\r\n\n- [ ] one\n\r\n## Next\r\n
```

The blank line added before the criterion takes LF from the first line of the file. The criterion's own LF came from the source, as intended.

**Impact**: The body has mixed line endings. It still reads correctly.

**Suggestion**: Take the ending from the section's heading line, and fall back to the first line of the document.

---

### `cli/work-adapters/src/item_changes.rs:77` — The error of a failed undo is dropped
**Severity**: minor | **Confidence**: high | **Lens**: Code Quality

When `put_back` cannot restore a file, the `StoreError` of that second write is thrown away. `E_MOVE_RESTORE_INCOMPLETE` then gives only the cause of the first failed write.

**Impact**: This is the one outcome that a person must repair by hand, and the message does not say why the undo failed. The two causes can differ.

**Suggestion**: Keep the error in `Unrestored` and print it beside the state of that file.

---

## Per-Lens Results

### Safety

**Summary**: The write order, the undo and the locks hold. A symbolic link and the visualiser's unlocked write are the gaps.

**Comments**:

- 🟡 `cli/work-cli/src/update.rs:514` — A move through a symbolic link leaves the real item unchanged and exits 0 (major, high confidence; full text above)
- 🔵 `cli/work-adapters/src/item_changes.rs:130` — The visualiser server can overwrite the follow-up during a move (minor, medium confidence; full text above)

### Correctness

**Summary**: No input was found that corrupts or loses a criterion. Three minor faults: a wrong number and cause in one refusal, and LF lines in a CRLF body.

**Comments**:

- 🔵 `cli/work-cli/src/criteria.rs:171` — E_CRITERION_MISPLACED can name the wrong number and the wrong cause (minor, high confidence; full text above)
- 🔵 `cli/work/src/criteria.rs:625` — A CRLF follow-up gets LF lines once its frontmatter was changed (minor, high confidence; full text above)

### Test Coverage

**Summary**: The tests are strong and compare whole documents. Six single faults survive, and the source's read-back is the one that matters.

**Comments**:

- 🟡 `cli/work/src/criteria.rs:251` — No test fails when the source is not read back after a move (major, high confidence; full text above)
- 🔵 `cli/work-adapters/src/criteria.rs:167` — No test has a criterion with two nested blocks. Letting the last one end the text passes every test (minor)
- 🔵 `cli/work-cli/src/criteria.rs:96` — No test reports a fault of the source while a follow-up is given. Naming the follow-up instead passes every test (minor)
- 🔵 `cli/work-cli/src/update.rs:570` — No test has a follow-up whose frontmatter is not a mapping or not valid YAML. Deleting the check passes every test (minor)
- 🔵 `cli/work/src/criteria.rs:357` — No test finds more than one criterion already held. Reporting only the first passes every test (minor)
- 🔵 `cli/work/src/criteria.rs:636` — No test compares a held criterion that ends in CRLF. Dropping that case passes every test (minor)

### Architecture

**Summary**: The rules are pure, and dependencies point inward. A few rules of a move sit in the command layer, and some names could say more.

**Comments**:

- 🔵 `cli/work-cli/src/update.rs:508` — The rules of a move (the follow-up is an item, is not the source, and is read under both locks) sit in the command layer, so a second caller would get none of them (minor)
- 🔵 `cli/work-adapters/src/item_changes.rs:124` — `write_move` is safe only under both locks, but its signature does not ask for them. `apply_retirement` takes a guard as proof (minor)
- 🔵 `cli/work/src/criteria.rs:86` — `CriteriaReader::read` returns `None` both for a missing section and for frontmatter that never closes, so the right message depends on the order of calls (minor)
- 🔵 `cli/work/src/criteria.rs:166` — `MovedTwice` reads as one criterion named twice, which is allowed. It means two criteria with one text; `MovedWithSameText` would say so (minor)
- 🔵 `cli/work/src/criteria.rs:102` — `CriteriaRequest` holds only ticks and unticks, while "criteria request" elsewhere means the whole request. `BoxChanges` would be clearer (suggestion)
- 🔵 `cli/work/src/criteria.rs:23` — The offsets count bytes from the start of the whole document, and a mark is one byte. The port does not say so (suggestion)

### Code Quality

**Summary**: Well-built, with typed refusals and small traits. The findings are a dropped error, some names and small duplicates.

**Comments**:

- 🔵 `cli/work-adapters/src/item_changes.rs:77` — The error of a failed undo is dropped (minor, high confidence; full text above)
- 🔵 `cli/work/src/criteria.rs:166` — `MovedTwice` reads as one criterion named twice, which is allowed. It means two criteria with one text; `MovedWithSameText` would say so (minor)
- 🔵 `cli/work-cli/src/update.rs:576` — `update_item` is two operations behind an `Option`. With a request it ignores `push` without a word, and only the flag conflict prevents that (minor)
- 🔵 `cli/work-adapters/src/criteria.rs:228` — The rule for a blank end is written here and in the domain, and the read-back needs both to agree (minor)
- 🔵 `cli/work/src/criteria.rs:522` — `append` tests `is_first` three times to handle two cases. One function for each case would be easier to check (suggestion)
- 🔵 `cli/work-adapters/src/item_changes.rs:86` — `changed_by_another` also covers a file that cannot be read (suggestion)

### Usability

**Summary**: Listed entries can be pasted into a request, and most refusals name a next step. Some remedies fail when followed to the letter.

**Comments**:

- 🔵 `cli/work-cli/src/criteria.rs:148` — "Make two requests" can tick the wrong criterion (minor, high confidence; full text above)
- 🔵 `cli/work-cli/src/criteria.rs:209` — Advice to delete several criteria by number goes stale after the first (minor, high confidence; full text above)
- 🔵 `cli/work-cli/src/criteria.rs:171` — E_CRITERION_MISPLACED can name the wrong number and the wrong cause (minor, high confidence; full text above)
- 🔵 `cli/work-cli/src/criteria.rs:133` — With two criteria of one text, `E_CRITERION_CHANGED` says that the criterion changed, when it only moved and the command cannot tell which is meant. The help and `exit_codes.rs` leave this case out. Reproduced (minor)
- 🔵 `cli/work-cli/src/criteria.rs:313` — When a file is gone or cannot be read, the restore advice still says to look in it or compare with it (minor)
- 🔵 `cli/work/src/criteria.rs:256` — Several bad references are reported one run at a time, and the message does not say that there are more (suggestion)
- 🔵 `cli/work-cli/src/criteria.rs:154` — `E_CRITERION_NO_BOX` could also say how to add a box (suggestion)

### Documentation

**Summary**: The codes and their exit numbers match the code. The changelog, the help and `exit_codes.rs` each leave out exceptions.

**Comments**:

- 🔵 `CHANGELOG.md:445` — The entry promises more than the command does (minor, high confidence; full text above)
- 🔵 `cli/work-cli/src/exit_codes.rs:172` — Not every refusal has a code and a remedy (minor, high confidence; full text above)
- 🔵 `cli/work-cli/src/cli.rs:381` — "Any key may be left out" holds only for `tick`, `untick` and `move`. `move` needs `to` and `criteria`, and an entry with `text` needs `box` (minor)
