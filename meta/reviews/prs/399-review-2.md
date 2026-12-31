---
type: "pr-review"
id: "399-review-2"
title: "[PP-1129] Choose the machine of the macOS unit tests, Mac switched off"
date: "2026-12-31T00:07:36+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:399"
relates_to: ["pr-review:397-review-1", "pr-review:398-review-1", "pr-review:399-review-1"]
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["security", "correctness", "safety", "test-coverage"]
review_number: 2
pr_number: 399
tags: ["ci", "security", "github-actions", "macos"]
last_updated: "2026-12-31T00:07:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #399 - [PP-1129] Choose the machine of the macOS unit tests, Mac switched off

**Verdict:** COMMENT

Second, short review. It judges only what changed since the first reviews of #397, #398 and #399, up to local commit c0df2837, which is two commits ahead of the pushed head.

**Safe to merge with the switch off: yes**, once both unit test jobs are green at the final head. On the pushed head, macOS is green. Ubuntu ran to its end and failed one test of 15,106, `test_marks_that_were_left_are_found`. The local commit 3ed25f20 replaces that test, but it has not run on Linux yet.

**The set-up steps U2 to U7 need no code change first.** Two gaps in the undo should be closed soon (inline). **Before the switch goes on**, the registrar must exist, and the escape must not report success while the volume is still there (inline).

### Are the serious findings solved?

| Finding | Now |
| --- | --- |
| Tests end GitHub's runner | Solved. Each test hook names a random worker of its own. Both unit test jobs now run to their end |
| Rules did not cover everything that decides which code runs | Solved in the rules, both readers, the start check and the job's condition. Another base, a base in a fork, a changed base and a missing field are refused |
| Undo deletes what others made | Solved for the volume, the account and the group. Not for the folder `/opt/ci-vm` (inline) |
| IPv6 rows "proved" when open | Solved for the table as a whole. Single rows still can be wrong (inline) |
| Range rows tested another rule | Solved |
| Keeper's stop, VM without a network, failed deletion, errors of the network watch | Solved |
| Time limit on a push had no test | Solved |

### What was checked

- **Breakages:** 24 in a scratch copy, each against single test files. 22 were caught. The two others are below.
- **Damaged records:** ten forms (empty, cut off, wrong shape, wrong identity) with U3, its undo, the removal and the escape. Nothing was deleted, and none reported success.
- **Caches:** the VM job has none, also not inside its two actions. A local action or a changed cache switch fails the workflow test. GitHub accepts `cache-mode: none`, because the workflow ran with it.
- **Switch off:** the pull request changes or removes no existing line of `main.yml`. No job needs `choose-mac`. If it fails, the VM job is skipped and `CI passed` is not affected. If it gets no machine, `CI passed` still reports, but the run stays unfinished until GitHub gives up. Any other Linux job can already cause that.
- **Softnet:** the official version and the accepted risk are written in the plan (D42 and "The risk that remains") and in the description of #398.

### Additional Findings

- 🔵 `tasks/mac_vm/walls.py:413` — No test fails when `left.succeeded` is removed from the control of the IPv6 host rows. A packet that never left the VM could then count as proof (test-coverage)
- 🔵 `tasks/mac_vm/network_watch.py:81` — No test fails when `self.stop_vm()` is removed. The keeper still ends the VM, but only at its next look at the reason, which can be some minutes later while a VM starts (test-coverage)
- 🔵 `tasks/mac_vm/step_runner.py:132` — The notes are overwritten in place. A power loss during any later note can lose the identities of U3. Nothing is deleted wrongly then, but undo, removal and escape all refuse. Write a new file and rename it (safety)

### Not checked

No VM, account or volume was made. The set-up steps ran only against the tests' pretended Mac. No test was run on Linux.

## Inline Comments

### `tasks/mac_vm/steps/made_here.py:49` — A renamed volume counts as deleted

**Severity**: major | **Confidence**: high | **Lens**: safety

`_volumes` looks for the name first and only then compares the identity. If the volume `ci-vm` has another name, for example after a rename in Finder, it is not found although its identity is noted.

I tried this with the tests' pretended Mac: U3, then a rename. The undo, `remove` and `escape` each end with code 0 and "Done". The volume is still there, and its note is deleted.

**Impact**: up to 150 GB stays without a word. After an escape, the check says that the Mac may go online again while the VMs' data is still on it. Nothing foreign is deleted.

**Suggestion**: also count a volume whose `APFSVolumeUUID` is the noted one, whatever its name is. Add a test with a renamed volume for all three steps.

---

### `tasks/mac_vm/steps/u3_account_and_volume.py:48` — The folder `/opt/ci-vm` is still deleted by its name

**Severity**: minor | **Confidence**: high | **Lens**: safety

U4 refuses a folder `/opt/ci-vm` that is not ours and rightly names no undo. But this check then tells the person to run `mac-vm:u4 --undo`, and that deletes the folder without a look at what it is. `remove` and `escape` do the same.

I tried all three with a foreign folder on the tests' pretended Mac. Its content was gone each time, and each step reported success.

**Impact**: small, because such a folder is unlikely. It is the same fault as the one that was fixed for the volume and the account.

**Suggestion**: before the deletion, ask for the sign that U4 uses, `program/COMMIT`, or note the folder's identity. Until then, check before U3 that no `/opt/ci-vm*` exists.

---

### `tasks/mac_vm/guest/probe.py:225` — Some IPv6 rows can still say "proved" when the way is open

**Severity**: minor | **Confidence**: medium | **Lens**: correctness

The VM gets the made-up address `fd00:77::2`. The host has no route back to it. If IPv6 were open, a TCP connection to one of the host's global addresses could not complete, so `accept` would count nothing. The try fails, the packet left the card, and the row says "proved". The row for the public address has the same limit.

This follows from the code. It was not tried in a VM.

**Impact**: the table as a whole does not pass, because the UDP row for the same address counts the packet when it arrives. Only the single rows mislead.

**Suggestion**: count TCP packets on the host's side with a capture, or give the host a route back for the test. Otherwise say in the report that the UDP row decides.

---

## Per-Lens Results

### Security

**Summary**: The gap in the rules is closed at each of its places, and each place has a test that needs it. The VM job uses no cache.

### Correctness

**Summary**: The keeper ends and deletes its VM in each case that was named. Some single IPv6 rows still say more than they show.

**Comments**:

- 🔵 `tasks/mac_vm/guest/probe.py:225` — Some IPv6 rows can still say "proved" when the way is open

### Safety

**Summary**: Volume, account and group are deleted by identity only. The look for them still starts at a name.

**Comments**:

- 🟡 `tasks/mac_vm/steps/made_here.py:49` — A renamed volume counts as deleted
- 🔵 `tasks/mac_vm/steps/u3_account_and_volume.py:48` — The folder `/opt/ci-vm` is still deleted by its name
- 🔵 `tasks/mac_vm/step_runner.py:132` — The notes are overwritten in place

### Test Coverage

**Summary**: 22 of 24 breakages were caught.

**Comments**:

- 🔵 `tasks/mac_vm/walls.py:413` — Nothing needs `left.succeeded` in the IPv6 host rows
- 🔵 `tasks/mac_vm/network_watch.py:81` — Nothing needs `self.stop_vm()`
