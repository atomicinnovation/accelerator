---
type: "pr-review"
id: "398-review-1"
title: "[PP-1129] Add the programs for one-job virtual machines on a Mac"
date: "2026-12-30T19:39:23+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:398"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["security", "correctness", "safety", "test-coverage"]
review_number: 1
pr_number: 398
tags: ["ci", "security", "virtual-machines"]
last_updated: "2026-12-30T19:39:23+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #398 - [PP-1129] Add the programs for one-job virtual machines on a Mac

**Verdict:** COMMENT

Merging this installs nothing and starts nothing, so the merge itself is safe. The set-up steps U3 to U7 should wait for fixes. The start rules for a VM are strong. The weak parts are the way back (undo, removal, escape) and the wall tests, where some rows can say "proved" without proof. Counts: 2 critical, 19 major, 21 minor; 10 are inline.

This is a review of the code. No VM, account or volume was made. The undo, the IPv6, range and device findings were reproduced with the PR's own code and stand-ins.

### Cross-Cutting Themes

- **Ownership is judged by name** (Safety, Correctness, Test Coverage): undo, removal and escape delete whatever is called `ci-vm`.
- **A row can be "proved" without a real control** (Correctness, Security, Test Coverage): IPv6, the address ranges, the restart and the devices. U7 decides whether jobs may run, so these come before U7.
- **Guards that end silently** (all lenses): the network watch after an unexpected error, and the keeper's VMs after an ordinary stop.

### Tradeoff Analysis

- **Speed of the escape vs certainty**: it must not stop for small errors, but it must say when a process, the volume or the evidence is not as expected. Let informing commands fail, and check the result of each deletion.

### Strengths

- ✅ Every start is checked against an exact set of switches. One list holds all block rules, and a missing fixed rule refuses the start.
- ✅ In the source of the pinned Softnet, the longest prefix wins, a block wins a tie, and frames other than ARP and IPv4 are dropped.
- ✅ All six pins match what their publishers show, and the program's sum in the description was built again with the same result.
- ✅ On the host, the runner's configuration passes only through memory, a socket and standard input. The log takes fixed words and a VM's name only.
- ✅ Both ends of the socket check the other account. `sudo` runs single commands and never a shell.
- ✅ After a crash, the keeper deletes left-over job and test VMs before it opens its socket.

### General Findings

- 🟡 **Security**: public reports on the pinned Softnet (pull requests 252 to 256 of its repository) have no fix and no answer from a maintainer. They do not open a way out of the VM in this set-up. They do matter for a hostile process in the VM account, because the program starts with root rights. "The risk that remains" in the plan should say so, and the maintainer should decide on it before U4.
- 🟡 **Correctness**: at this commit U7 cannot pass. The probe "allowed event" always fails, so both start-check rows are "not proved" (Decision D5 says why). Install from the pull request that adds the check, and say this in the description.
- 🔵 **Test Coverage**: the description names "the clean-up after a crash" and "an undo for the set-up steps" as covered. Both have the gaps listed here.

### Additional Findings

- 🟡 `tasks/mac_vm/steps/facts.py:76` — An unmounted volume counts as gone; a second one with the same name can be made (Safety)
- 🟡 `tasks/mac_vm/steps/u4_programs.py:61` — Unpacked files keep the archive's owner until a later command (Security)
- 🟡 `tasks/mac_vm/tart.py:279` — One failed `tart list` gives up the deletion, and the place is free although the VM is still there (Correctness)
- 🟡 `tasks/mac_vm/keeper.py:186` — Free space is read once at the start; a job can use about 50 GB after it (Safety)
- 🟡 `tasks/mac_vm/guest/probe.py:324` — A start-check rehearsal that crashed counts as a refusal (Correctness)
- 🟡 `tasks/mac_vm/step_runner.py:316` — Most exceptions skip the closing commands and `sudo -k` (Correctness, Safety)
- 🟡 `tasks/mac_vm/step_runner.py:388` — The undo says "taken back" without a check (Safety)
- 🟡 `tasks/mac_vm/keeper.py:411` — The readings behind the account walls have no test, and their controls use another instrument (Test Coverage)
- 🟡 `tests: test_keeper.py:383` — The clean-up after a crash is tested neither through `serve()` nor with a running VM (Test Coverage)
- 🟡 `tests: test_keeper.py:171` — Four of the five secret-on-failure cases inject no failure (Test Coverage)
- 🟡 `tests: test_setup_steps.py:222` — The `--print` test compares only `sudo` and the tool's name (Test Coverage)
- 🔵 `tasks/mac_vm/steps/facts.py:102` — "Only root can change the programs" also says yes when `find` fails (Security)
- 🔵 `tasks/mac_vm/steps/facts.py:146` — A changed Softnet setting stays, and `remove --check` calls it gone (Correctness)
- 🔵 `tasks/mac_vm/walls.py:622` — Text from the VM account is printed raw (Security)
- 🔵 `tasks/mac_vm/walls.py:248` — Nothing shows that the closed VM's network worked during its own tries (Correctness)
- 🔵 `tasks/mac_vm/steps/u7_wall_tests.py:196` — The undo removes a loopback address that was there before (Safety)
- 🔵 `tasks/mac_vm/steps/u3_account_and_volume.py:126` — U3 can be undone while the program with root rights is still installed (Safety)
- 🔵 `tasks/mac_vm/steps/x1_upgrade.py:37` — A stop halfway through the last deletion lets the undo restore a broken program (Safety)
- 🔵 `tasks/mac_vm/steps/u6_job_image_and_keeper.py:49` — A left-over socket file counts as a running keeper (Correctness)
- 🔵 `tasks/mac_vm/step_runner.py:445` — A clock correction may look like a restart; `kern.bootsessionuuid` is safer (not tried) (Correctness)
- 🔵 `tasks/mac_vm/keeper.py:284` — The time limit stands still while the Mac sleeps (Correctness)
- 🔵 `tasks/mac_vm/keeper.py:425` — A second keeper deletes the VMs of the first (Correctness)
- 🔵 `tasks/mac_vm/keeper.py:130` — A full volume loses the job's last answer (Correctness)
- 🔵 `tasks/mac_vm/keeper.py:254` — A client that sends no configuration is not tested (Test Coverage)
- 🔵 `tasks/mac_vm/channel.py:85` — Sending has no time limit (Correctness)
- 🔵 `tasks/mac_vm/image.py:88` — The base needs more disk than its check asks for (Safety)
- 🔵 `tasks/mac_vm/image.py:119` — An image that did not shut down is recorded as good (Correctness)
- 🔵 `tasks/mac_vm/image.py:164` — A closed terminal can leave a base or image VM running, and no clean-up looks for it (Correctness)
- 🔵 `tasks/mac_vm/image_record.py:34` — The image's sum leaves out missing files without a word (Correctness)
- 🔵 `tasks/mac_vm/guest/job.py:26` — Giving up root before the runner starts is never tested (Test Coverage)
- 🔵 `tests: test_image.py:127` — The base and image VMs are not tested for the Mac's own addresses (Test Coverage)
- 🔵 `tests: test_setup_steps.py:285` — No test makes a deletion fail in an undo, the removal or the escape (Test Coverage)

## Inline Comments

### `tasks/mac_vm/steps/u3_account_and_volume.py:89-114` — The undo deletes a volume or account that this step did not make
**Severity**: critical | **Confidence**: high | **Lens**: Safety, Correctness, Test Coverage

`delete_the_volume()` asks only whether something is mounted at `/Volumes/ci-vm`. `delete_the_account()` asks only whether the name exists.

Sequence, reproduced with the PR's own stand-ins: a volume named `ci-vm` belongs to somebody else. U3 refuses correctly. The runner then prints "take it back with mise run mac-vm:u3 --undo". That undo deletes the foreign volume and reports success. `remove` did the same; `escape` shares the code. An existing `ci-vm` account in `staff` takes the same path: the refusal itself says to run the undo.

**Impact**: permanent loss of data by following the program's own advice. The plan says such a volume "is never touched".

**Suggestion**: record what the step made (the volume's UUID, the account's GeneratedUID, the group's number). Before a deletion, read them again and stop unless they match, then delete the volume by its UUID, not by its path. Stop U3 before its first change if the name exists and is not recorded. Look the volume up with `diskutil apfs list -plist`, so that an unmounted one is not reported as gone (`steps/facts.py:76`). Add tests that run the undo, `remove` and `escape` with foreign parts present.

---

### `tasks/mac_vm/walls.py:328-343` — The IPv6 rows say "proved" when IPv6 is open
**Severity**: critical | **Confidence**: high | **Lens**: Correctness, Security

The try goes to TCP port 47123, and nothing listens there. `host_answers_itself` opens another port at another moment, and returns `True` unchecked for `fe80` addresses. If IPv6 got through, the Mac would refuse the connection, the probe would record a failed try, and the control ("a packet left the card") would succeed. Calling `_version_6_rows` with exactly these answers gives `proved` for both rows. The public row has the same fault. The addresses are also read before the VM starts, so the VM bridge's own link-local address may never be tried.

The pinned Softnet does drop every frame that is neither ARP nor IPv4, so I expect the wall to hold. This test cannot show it.

**Suggestion**: read the addresses while the VM runs. Hold `site.listener(address, PORT)` open during the try and pass `arrived` to the row. Give the VM a source address that the host can answer. Count a refused connection as reached. Use a port that the public target serves. Narrow the capture filter to the target. Add a test where the host refuses and the row must be OPEN.

---

### `tasks/mac_vm/host_state.py:44-52` — The eleven range rows test an extra /32 rule, not the range rule
**Severity**: major | **Confidence**: high | **Lens**: Correctness

`own_rules` skips addresses in `127.0.0.0/8`, not the loopback interface. U7 puts the temporary addresses on `lo0` first, so the closed VM also gets `10.213.77.1/32` and so on. The opened run lifts exactly that `/32`. I confirmed this by running the code.

**Impact**: if the rule for `10.0.0.0/8` had no effect, its row would still say `proved`. The plan says that "only the rule of their range can stop a try".

**Suggestion**: skip by interface (`lo*`), and add a test with a temporary address on `lo0` that expects no own rule for it.

---

### `tasks/mac_vm/keeper.py:438-451` — An ordinary stop of the keeper leaves its VM running with no limit and no watch
**Severity**: major | **Confidence**: medium | **Lens**: Security, Correctness, Safety

On SIGTERM `serve` returns and the process ends with code 0. The VMs live in daemon threads, so their `finally` blocks (stop, kill, delete) do not run. `tart run` has its own session, and launchd does not restart after a successful exit. So `/opt/ci-vm/u6 --undo`, which is also the first step of an upgrade, can report success while a job's VM runs on.

This follows from the code; the behaviour under launchd was not tried.

**Impact**: no 60-minute limit and no VPN or network watch, until a later keeper starts.

**Suggestion**: on stop, end each VM, join the threads with a limit, run `clean_up()`, then remove the socket. Set launchd's `ExitTimeOut` to match. Let the undo fail while a `tart run` is left. Add a test that stops `serve` during a job.

---

### `tasks/mac_vm/keeper.py:245-265` — A VM without a network is "ready" and holds the only job place for an hour
**Severity**: major | **Confidence**: high | **Lens**: Correctness

`wait_until_running` uses `tart exec`, which goes through the VM's control socket and not through its network. A VM with no address therefore passes, the keeper answers `ready`, and the one-time configuration is used. GitHub's runner then cannot connect, and the VM ends only at the 60-minute limit. Upstream reports describe this fault on macOS 27 (openai/softnet issue 247).

**Impact**: the keeper is not blocked for ever, but each such start costs an hour, a registration and a waiting job, and the reason says "longer than its limit".

**Suggestion**: before `ready`, let the VM open an HTTPS page of GitHub within a short limit. If that fails, end with a reason of its own, such as "the VM has no network". After such a failure, refuse new jobs until a check passes.

---

### `tasks/mac_vm/steps/u4_programs.py:109-116` — A second run of U4 works as root inside a folder that the VM account controls
**Severity**: major | **Confidence**: medium | **Lens**: Security

On a second run, the recursive commands also enter `/opt/ci-vm/run`, which belongs to `ci-vm`. Root should never walk through a folder that a less trusted account can change at the same time.

**Suggestion**: unpack and set owners and modes inside the folder that only root can enter, then move the finished parts into place. At the least, name the parts and leave `run` out. Unpack with `--no-same-owner --no-same-permissions`, so that no file belongs to another account before the `chown`. Add a test that no recursive command gets a path that contains `run`.

---

### `tasks/mac_vm/wall_site.py:415-419` — The restart row is "proved" even if no VM was there before the restart
**Severity**: major | **Confidence**: high | **Lens**: Correctness, Test Coverage

The control is the constant `Try(succeeded=True, fact="noted before the restart")`, but nothing is noted. `hold_a_vm_until_the_restart` (`setup_work.py:209`) drops the keeper's answer. If the keeper refuses the VM (battery, disk, VPN), U7 still asks for the restart, finds an empty list afterwards, and says `proved`.

**Suggestion**: require `READY`, see the VM in the keeper's list, note its name, and build the control from that note. Test a refused VM.

---

### `tasks/mac_vm/walls.py:445-452` — A device that was seen open can end as "not applicable"
**Severity**: major | **Confidence**: high | **Lens**: Correctness

When the control VM does not start, the row carries only the excuse, and `closed[device]` is dropped. `device_vm` returns `None` for any `VM_FAILED`, also for a slow start. With every device visible in the closed VM and a failing control VM, the code gives five times "not applicable", and `holds()` is true.

**Suggestion**: always pass `closed=closed[device]`, and let `verdict` say OPEN before it looks at the excuse. Accept the excuse only for a specific sign from Tart; everything else is "not proved".

---

### `tasks/mac_vm/network_watch.py:65-76` — An unexpected error ends the network watch, and the VM runs on
**Severity**: major | **Confidence**: high | **Lens**: Correctness, Security, Safety

The thread handles only the errors that it expects. A broken HTTP answer raises `http.client.HTTPException`, which is neither `OSError` nor `ValueError`. The daemon thread then ends, `reason` stays `None`, and nothing notices.

**Impact**: for the rest of the job, a VPN or a new network does not stop the VM. The trigger is rare, but the guard fails open.

**Suggestion**: treat any exception as a finding: set a reason and call `stop_vm()`. Let `_watch_the_job` also check that the thread is alive. Catch `HTTPException` in `public_address`.

---

### `tasks/mac_vm/steps/x2_escape.py:53-79` — The escape can stop halfway, and it can lose its only evidence
**Severity**: major | **Confidence**: medium | **Lens**: Security, Safety

This step assumes that the account is hostile, but:

- It kills once and does not check that no process is left. The crontab goes only after the kill. A survivor can keep the volume busy, and then the step stops before it deletes the programs and the account.
- `find` only informs, but it has no `may_fail`. It returns an error when a temporary file vanishes while it looks, and then the account stays.
- If the copy of the log fails, nothing says so, the volume is deleted, and the text still says where the log is.
- "Offline" looks only for an IPv4 route.

**Suggestion**: remove the crontab first, repeat the kill until `ps -U ci-vm` is empty, let `find` fail without a stop, ask before the deletion when the log was not copied, and check IPv6 too.

## Per-Lens Results

### Security

**Summary**: The start rules are strong. The gaps are root's work in a folder of the VM account, the IPv6 rows, the ordinary stop of the keeper and the escape.

**Comments**:

- 🔴 `tasks/mac_vm/walls.py:328` — The IPv6 rows say "proved" when IPv6 is open
- 🟡 `tasks/mac_vm/keeper.py:438` — An ordinary stop of the keeper leaves its VM running with no limit and no watch
- 🟡 `tasks/mac_vm/steps/u4_programs.py:109` — A second run of U4 works as root inside a folder that the VM account controls
- 🟡 `tasks/mac_vm/network_watch.py:65` — An unexpected error ends the network watch, and the VM runs on
- 🟡 `tasks/mac_vm/steps/x2_escape.py:53` — The escape can stop halfway, and it can lose its only evidence
- 🟡 `steps/u4_programs.py:61` — Unpacked files keep the archive's owner until a later command
- 🔵 `steps/facts.py:102` — "Only root can change the programs" also says yes when `find` fails
- 🔵 `walls.py:622` — Text from the VM account is printed raw

### Correctness

**Summary**: The keeper's normal path is sound and its guest calls have limits. Several wall rows can report success without evidence.

**Comments**:

- 🔴 `tasks/mac_vm/steps/u3_account_and_volume.py:89` — The undo deletes a volume or account that this step did not make
- 🔴 `tasks/mac_vm/walls.py:328` — The IPv6 rows say "proved" when IPv6 is open
- 🟡 `tasks/mac_vm/host_state.py:44` — The eleven range rows test an extra /32 rule, not the range rule
- 🟡 `tasks/mac_vm/keeper.py:438` — An ordinary stop of the keeper leaves its VM running with no limit and no watch
- 🟡 `tasks/mac_vm/keeper.py:245` — A VM without a network is "ready" and holds the only job place for an hour
- 🟡 `tasks/mac_vm/wall_site.py:415` — The restart row is "proved" even if no VM was there before the restart
- 🟡 `tasks/mac_vm/walls.py:445` — A device that was seen open can end as "not applicable"
- 🟡 `tasks/mac_vm/network_watch.py:65` — An unexpected error ends the network watch, and the VM runs on
- 🟡 `tart.py:279` — One failed `tart list` gives up the deletion, and the place is free although the VM is still there
- 🟡 `guest/probe.py:324` — A start-check rehearsal that crashed counts as a refusal
- 🟡 `step_runner.py:316` — Most exceptions skip the closing commands and `sudo -k`
- 🔵 `steps/facts.py:146` — A changed Softnet setting stays, and `remove --check` calls it gone
- 🔵 `walls.py:248` — Nothing shows that the closed VM's network worked during its own tries
- 🔵 `steps/u6_job_image_and_keeper.py:49` — A left-over socket file counts as a running keeper
- 🔵 `step_runner.py:445` — A clock correction may look like a restart; `kern.bootsessionuuid` is safer (not tried)
- 🔵 `keeper.py:284` — The time limit stands still while the Mac sleeps
- 🔵 `keeper.py:425` — A second keeper deletes the VMs of the first
- 🔵 `keeper.py:130` — A full volume loses the job's last answer
- 🔵 `channel.py:85` — Sending has no time limit
- 🔵 `image.py:119` — An image that did not shut down is recorded as good
- 🔵 `image.py:164` — A closed terminal can leave a base or image VM running, and no clean-up looks for it
- 🔵 `image_record.py:34` — The image's sum leaves out missing files without a word

### Safety

**Summary**: The forward direction is careful. The undo direction deletes by name.

**Comments**:

- 🔴 `tasks/mac_vm/steps/u3_account_and_volume.py:89` — The undo deletes a volume or account that this step did not make
- 🟡 `tasks/mac_vm/keeper.py:438` — An ordinary stop of the keeper leaves its VM running with no limit and no watch
- 🟡 `tasks/mac_vm/network_watch.py:65` — An unexpected error ends the network watch, and the VM runs on
- 🟡 `tasks/mac_vm/steps/x2_escape.py:53` — The escape can stop halfway, and it can lose its only evidence
- 🟡 `steps/facts.py:76` — An unmounted volume counts as gone; a second one with the same name can be made
- 🟡 `keeper.py:186` — Free space is read once at the start; a job can use about 50 GB after it
- 🟡 `step_runner.py:316` — Most exceptions skip the closing commands and `sudo -k`
- 🟡 `step_runner.py:388` — The undo says "taken back" without a check
- 🔵 `steps/u7_wall_tests.py:196` — The undo removes a loopback address that was there before
- 🔵 `steps/u3_account_and_volume.py:126` — U3 can be undone while the program with root rights is still installed
- 🔵 `steps/x1_upgrade.py:37` — A stop halfway through the last deletion lets the undo restore a broken program
- 🔵 `image.py:88` — The base needs more disk than its check asks for

### Test Coverage

**Summary**: The rules, refusals and verdicts are tested well. The undo of foreign parts, the crash clean-up and most secret-on-failure cases are not.

**Comments**:

- 🔴 `tasks/mac_vm/steps/u3_account_and_volume.py:89` — The undo deletes a volume or account that this step did not make
- 🟡 `tasks/mac_vm/wall_site.py:415` — The restart row is "proved" even if no VM was there before the restart
- 🟡 `keeper.py:411` — The readings behind the account walls have no test, and their controls use another instrument
- 🟡 `tests: test_keeper.py:383` — The clean-up after a crash is tested neither through `serve()` nor with a running VM
- 🟡 `tests: test_keeper.py:171` — Four of the five secret-on-failure cases inject no failure
- 🟡 `tests: test_setup_steps.py:222` — The `--print` test compares only `sudo` and the tool's name
- 🔵 `keeper.py:254` — A client that sends no configuration is not tested
- 🔵 `guest/job.py:26` — Giving up root before the runner starts is never tested
- 🔵 `tests: test_image.py:127` — The base and image VMs are not tested for the Mac's own addresses
- 🔵 `tests: test_setup_steps.py:285` — No test makes a deletion fail in an undo, the removal or the escape

---
*Review generated by /accelerator:review-pr*
