---
type: "pr-review"
id: "391-review-3"
title: "[PP-1115] List, tick and move checklist items by section from the CLI"
date: "2027-01-01T21:39:00+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:391"
relates_to: ["pr-review:391-review-2"]
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "safety", "architecture", "code-quality", "test-coverage", "usability", "documentation"]
review_number: 3
pr_number: 391
tags: ["work-management", "cli"]
last_updated: "2027-01-01T21:39:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #391 - [PP-1115] List, tick and move checklist items by section from the CLI

**Verdict:** COMMENT

A full review of the third design, `work checklists`, at `d6d83b34`, before it is
pushed. No critical or major finding: no reference named the wrong item, no
refused call changed a file, and no fault was found in the order of a move's
writes or its undo. What was wrong was size and wording. Both are corrected, and
in `cli/` the pull request now adds 7,123 lines in place of 8,491.

### What was run by hand

With the built command, in zsh and in bash, without quotes, and with the same
output in both:

- Over 30 references: another case, `_` for `-`, an index of `0`, `1.0`, `01`, one
  past the end and one too large for a number, no index, no section, an empty
  part, a leading `-`, and headings `2`, `2024` and `It's $HOME & rm (v1.2)`.
- `Checks` four times on two levels, with and without a parent that tells them
  apart, beside a heading `1`.
- Several items with one at fault, which changed nothing, and one item twice,
  which counted once.
- CRLF files, a file without a final newline, tabs, numbered lists that start at
  3, and a list after a code block.

### Findings, all corrected

- 🟡 **Usability**: many messages took three sentences or more, named paths that
  the caller had just typed, or advised on cases that did not apply. Each now
  gives the cause and what to do. The pull request's description lists them.
- 🟡 **Test coverage**: the rules of a change had two suites, one of them with a
  Markdown reader of its own, 100 lines long. There is one now, with the real
  reader. Tests of the command that repeated it are gone.
- 🟡 **Simplicity**: the message for a move that could not be undone had six
  branches of advice. One rule holds in all: delete an item from one file only
  when the other holds it.
- 🔵 **Simplicity**: a follow-up without usable frontmatter had four messages with
  one remedy. It has one.
- 🔵 **Usability**: an index of `0` was answered with the shape of an item only.
  The message now says that an index starts at 1.
- 🔵 **Architecture**: `HeadedSection::holds_a_box` and `Sections::references` were
  public for tests or for nobody, and `NamedItem` carried a box and a text for
  one message. All three are gone from the public API.
- 🔵 **Test strength**: a test of two racing threads asserted nothing in some of
  its 60 rounds. Three tests without a race cover the same save.
- 🔵 **Documentation**: the help of `move` explained the race of two writers in
  two long paragraphs. Four sentences say what a user has to know.

20 faults were put into the changed code and the code whose tests moved, one at a
time. Each fails a test.

### Open when reviewed

Line counts are estimates, with tests. The maintainer decided the first two on
2027-01-01. Together they made `cli/` 83 lines shorter.

- Accept a section in any case or spacing, so that `Acceptance-Criteria:3` works
  (about 60 lines fewer). D58 refuses it with the right reference.
  **Decided: accept any letter case.** D81 replaces D58. Spacing is not
  accepted: `'Release/Before merge:1'` is answered with the references that the
  work item has.
- End an added line as the file's first line ends (about 50 lines fewer). D25
  looks at the section's heading, for a file with both kinds of line ending.
  **Decided: the first line.** D82 replaces D25.
- Leave out the look at both files after a finished move (about 180 lines
  fewer). Not advised: an item that another program's save removes would then be
  lost without a message. Still open.

### Known and left

- In a file that starts with a byte-order mark, a heading on the first line is
  not read as one, so its items have no reference.
- An item that is moved from a CRLF file keeps its line endings, so the
  follow-up can hold both kinds. This is as the requirements say.
