---
type: "pr-review"
id: "422-review-1"
title: "[PP-1113] Keep a daemon's slow start-up out of the tests' deadlines"
date: "2027-01-01T15:14:42+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:422"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "code-quality", "documentation"]
review_number: 1
pr_number: 422
tags: []
last_updated: "2027-01-01T15:14:42+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #422 - [PP-1113] Keep a daemon's slow start-up out of the tests' deadlines

**Verdict:** COMMENT

A review through four lenses: correctness, test coverage, code quality and
documentation. No critical finding. The review ran on the change before
it was pushed. Its findings are corrected in this PR, apart from two that are
left open below.

**The main question: can the stopped clock hide a hang, a missed deadline or a
fault of the daemon?** No way was found. The limit of 10 s runs in real time and
moves the clock past the longest deadline a case can have. A start that fails or
is aborted always lets the clock run again. Ten faults put into the supervisor
and the daemon were all caught; the description lists the counts. For the six
faults also tried on the old code, every case that caught one before still does.
Only a slow start-up is caught by fewer cases, which is the purpose.

**Corrected**

- 🟡 A new test gave its daemon 6 s to start, so a runner as slow as the one in
  the failed job would have failed it. It now allows 11 s.
- 🔵 "The deadline still passes once the daemon has started" also passed when the
  daemon never started. It now checks the phase, and fails then.
- 🔵 In "two daemons starting cold at once…", one daemon's start-up could count
  towards the other's cold start, which is measured in real time. Both daemons
  now start before the first cold command, and `tasks/README.md` says so.
- 🔵 The floor of executed cases was 316 while 348 run. It is now 348.
- 🔵 The README and the description gave 6.9 s as the time to start. It is the
  time to start and receive the first command.

**Open**

- 🔵 Three cases about a daemon wedged in its shutdown pass when their daemon
  never starts. They did before this change too, and phase 6 converts them.
- 🔵 A named constant could replace `CASE_TIMEOUT_MS + START_UP_LIMIT_MS`, which
  many cases repeat. It is left as it is, since it says what the time is for.
