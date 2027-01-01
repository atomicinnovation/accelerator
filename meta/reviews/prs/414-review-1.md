---
type: "pr-review"
id: "414-review-1"
title: "[PP-1108] Run the unit tests of the tasks on two workers"
date: "2026-12-31T23:37:12+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:414"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage"]
review_number: 1
pr_number: 414
tags: []
last_updated: "2026-12-31T23:37:12+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #414 - [PP-1108] Run the unit tests of the tasks on two workers

**Verdict:** COMMENT

A brief review through two lenses, correctness and test coverage, by reading
only. The change to two workers is sound. No raised limit lets a test pass
that should fail, and nothing that reads or pins the lane's command or output
breaks. One test lost most of its margin and one README rule was incomplete.
Both are fixed in a commit that comes with the results of the experiments.

### Findings

- 🔵 `tests/unit/tasks/mac_vm/test_keeper.py:820` — the client's wait equalled
  the limit it must stay under. The case `nonsense` checks that a malformed
  configuration is refused at once and not after its limit of 60 s. The client
  now waits up to 60 s too, so little told the two apart. **Fixed:** the
  client's wait stays at its old 20 s in this test.
- 🔵 `tasks/README.md`, "Parallel pytest lanes" — the rule of 60 s left out its
  exception. **Fixed:** where a test checks that something was ended early, its
  wait stays shorter than that thing's own life or limit.

### Strengths

- ✅ Waits for a child process that ends by itself after 30 s go to 25 s, not
  60 s, so a missing kill still shows.
- ✅ The limits that check speed or behaviour are unchanged.
- ✅ No state shared between the two workers was found: sockets bind port 0,
  locks and sockets live in a folder per test, and environment changes go
  through `monkeypatch`.
- ✅ The recorded logs cover test names with classes and spaces, serial and
  parallel.
