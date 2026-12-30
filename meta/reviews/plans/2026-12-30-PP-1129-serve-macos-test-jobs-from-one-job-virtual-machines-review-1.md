---
type: "plan-review"
id: "2026-12-30-PP-1129-serve-macos-test-jobs-from-one-job-virtual-machines-review-1"
title: "Plan Review: Serve macOS Test Jobs from One-Job Virtual Machines Implementation Plan"
date: "2026-12-30T15:35:54+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-30-PP-1129-serve-macos-test-jobs-from-one-job-virtual-machines"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["security", "correctness", "safety", "test-coverage"]
review_number: 1
review_pass: 3
tags: ["ci", "security", "github-actions", "macos"]
last_updated: "2026-12-30T15:41:26+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Serve macOS Test Jobs from One-Job Virtual Machines Implementation Plan

**Verdict:** REVISE

The layers are right: one-job runners, a VM that is deleted, explicit network
rules, a separate account, and walls that are proved before any link to GitHub.
The job graph always leads back to GitHub's machines. But a colleague's commit
could enter under the maintainer's name, a start check that cannot start lets
steps run, a moved job could take the next runner, and several wall tests could
pass without a wall.

Four reviewers returned 31 findings: no critical, 15 major and 16 minor. Some
overlap, so the 15 major ones are 12 separate problems.

### Cross-Cutting Themes

- **Moved jobs stay queued** (flagged by: safety, correctness) — with one shared
  label they take later runners, hold the only place and stop the service.
- **Root trusts a folder that others can change** (flagged by: security, safety)
  — the archives are checked before they are copied, not after.
- **A test must fail for the right reason** (flagged by: test coverage,
  security) — the live start check and four rows of the wall table had weak
  controls.

### Tradeoff Analysis

- **Speed vs proof**: the short path gives up three criteria of the work item
  for the first use. The maintainer decides. No wall is part of the bargain.
- **A second network wall vs one more system change**: a firewall rule for the
  VM account would narrow what an escaped job reaches. It needs another change
  with root rights. It is left as an open decision.

### Findings

#### Critical

None.

#### Major

- 🟡 **Security**: A collaborator's commit is admitted when the maintainer
  triggers the next event
  **Location**: The start check
  The author, the sender and the actor are then the maintainer, and the code is
  somebody else's.
- 🟡 **Security**: The start check fails open if its script never launches
  **Location**: The start check; Phase B
  Nothing ends the runner's worker, and `if: always()` steps still run.
- 🟡 **Security / Safety**: Root installs archives that were checked in a folder
  that the maintainer's account can change
  **Location**: Stage 1, U4
  One of these programs then gets root rights.
- 🟡 **Security**: The work item claims that a collaborator cannot pass the start
  check
  **Location**: Work item, section 1
  The maintainer would approve an understated risk.
- 🟡 **Safety / Correctness**: A moved job stays queued, takes the next runner,
  holds the only place and can stop the service
  **Location**: The jobs in use; Phases B and D
  Each stale job makes the next one late.
- 🟡 **Safety**: The base VM has its name server closed before it has another
  **Location**: Stage 1, U5
  The maintainer would be stuck, and tempted to lower the walls.
- 🟡 **Safety**: Deleted VM disks can stay in Time Machine snapshots
  **Location**: Phase C; Part D
  A working day could fill the Mac's disk.
- 🟡 **Correctness**: The default path cannot meet the work item in this order
  **Location**: Part F; Phase F
  Two of three jobs and the second VM come after the first use.
- 🟡 **Test Coverage**: The live start-check test can pass for the wrong reason
  **Location**: Stage 2
  A check that refuses everything gives the same result.
- 🟡 **Test Coverage**: Controls run from the host do not prove that the VM's try
  would have worked
  **Location**: Phase C, wall tests
- 🟡 **Test Coverage**: The IPv6 and false-sender rows can fail inside the VM,
  before the wall
  **Location**: Phase C, wall tests
- 🟡 **Test Coverage**: The image's inspection has no test
  **Location**: Phase C, wall tests

#### Minor

- 🔵 **Security**: The network can change while a VM runs; the switched-off check
  of the live test has no bounds; the separate account is no wall for the home
  network.
- 🔵 **Safety**: A lost helper job on `main` skips a prerelease; the account's
  removal is never rehearsed; test addresses and the restart can disturb other
  work; an upgrade has no way back.
- 🔵 **Correctness**: The choosing job's full rule is not written down; the
  8-minute limit does not guarantee a start before 12; no verdict for a second
  attempt; four existing checks are not named; the rehearsal pull request and
  the watcher differ from the item.
- 🔵 **Test Coverage**: Some rows bundle several checks; the person rule is never
  tried live; integration and E2E have no comparison; the switch and the choosing
  job have no listed cases.

### Strengths

- ✅ Any verdict but `passed` or `failed` leads to GitHub's machine, a crashed
  watcher included.
- ✅ The network rules do not rely on the tool's defaults.
- ✅ The runner's configuration never touches an argument, a file or a log.
- ✅ The plan finds by itself that a skipped job above `prerelease` stops a
  release.
- ✅ Commands with a password are printed, never run, and each has an undo.
- ✅ A wall counts only when its control succeeded.

### Recommended Changes

1. **Ask who pushed, and admit only `opened` and `synchronize`** (addresses: a
   collaborator's commit; the item's claim).
2. **End the worker unless the check says "allowed"** (addresses: fails open).
3. **Give each run a label of its own** (addresses: moved jobs).
4. **Check the sums in root's folder** (addresses: installation).
5. **Give the VMs a volume of their own** (addresses: snapshots).
6. **Use an open and a closed run in a test copy of the image** (addresses: the
   wall tests).
7. **Write the order for both paths** (addresses: the default path).

## Per-Lens Results

### Security

**Summary**: The layers are strong. Two admission gaps and one installation gap
would remain. None reaches the host alone, but each removes a layer in front of
the VM.

**Findings**: four major, three minor, as listed above.

### Correctness

**Summary**: The job graph is sound in every combination that was traced. The
flaw is what happens after a move, and the order of the default path.

**Findings**: three major, five minor, as listed above.

### Safety

**Summary**: The plan contains harm well. Four realistic problems need a fix
before the approval.

**Findings**: four major, four minor, as listed above.

### Test Coverage

**Summary**: Decisions are pure functions, and tools have stand-ins. Several rows
could pass without the wall being the cause.

**Findings**: four major, four minor, as listed above.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-30

**Verdict:** REVISE

Two fresh reviewers read the changed plan and the changed item.

### Previously Identified Issues

- 🟡 **Security**: A collaborator's commit is admitted — Resolved, with a new
  minor point on the kinds of change and their tests
- 🟡 **Security**: The start check fails open — Partially resolved: the workflow's
  own variables were not covered
- 🟡 **Security / Safety**: Root installs changeable archives — Resolved
- 🟡 **Security**: The item's claim about collaborators — Resolved
- 🟡 **Safety / Correctness**: Moved jobs — Resolved, with one label per run
- 🟡 **Safety**: The base VM's name server — Resolved
- 🟡 **Safety**: Snapshots — Partially resolved: nothing enforced the new place
- 🟡 **Correctness**: The order of the default path — Resolved
- 🟡 **Test Coverage**: Live start check — Resolved
- 🟡 **Test Coverage**: Controls from the host — Partially resolved: local names
- 🟡 **Test Coverage**: IPv6 and false sender — Resolved
- 🟡 **Test Coverage**: Image inspection — Resolved
- 🔵 Minor findings — Resolved, but two: the bundled rows (partially), and the
  missing second wall for the home network, which is an open decision

### New Issues Introduced

- 🟡 **Security**: A changed workflow may reach the start check through `env:`
- 🟡 **Security**: The response to an escape trusts the lost account
- 🟡 **Test Coverage**: The range tests can pass because of another rule
- 🟡 **Correctness**: One push by somebody else can stop the whole service
- 🟡 **Test Coverage**: No test compares the Mac VM job's steps with `test-unit`
- 🔵 Five minor: the place of the VMs is not enforced; the pusher rule is not
  exact; the upgrade forgets the keeper; the walls command cannot end in success
  on every Mac; the base commit is not always `main`

### Assessment

All ten were then fixed in the plan, and three of them in the item too. The
runner's source at 2.339.1 was read for the first one: the pre-job script gets an
empty set of variables. The plan adds a second layer and a live test.

## Re-Review (Pass 3) — 2026-12-30

**Verdict:** COMMENT

One more reviewer read only the last fixes.

### Previously Identified Issues

- 🟡 and 🔵 All ten of pass 2 — Resolved

### New Issues Introduced

- 🔵 **Safety**: The escape list does not check that the account is gone — Fixed
- 🔵 **Safety**: The escape list deletes the evidence — Fixed: the log is copied
- 🔵 **Correctness**: A VM's own start changes interfaces and routes — Fixed: the
  VM network's own ones are left out
- 🔵 **Correctness**: Complete removal leaves small things behind — Fixed
- 🔵 **Correctness**: The upgrade row has a wrong time and an incomplete way back
  — Fixed: it is a list of its own

### Assessment

No critical and no major finding is open. These five small fixes were not read
again. The plan can be built. What only a live test can settle is named in the
plan, and each has a stop or a decision behind it. Three passes gave 46 findings:
20 major and 26 minor.
