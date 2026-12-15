---
type: "pr-review"
id: "294-review-1"
title: "[PP-942] Reap dev-stack watcher process groups so teardown leaves no orphans"
date: "2026-12-14T09:29:45+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:294"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "safety", "portability", "standards"]
review_number: 1
pr_number: 294
tags: []
last_updated: "2026-12-14T09:29:45+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #294 - [PP-942] Reap dev-stack watcher process groups so teardown leaves no orphans

**Verdict:** COMMENT

A careful, well-layered change. Group signalling now fails closed. It skips reserved PIDs and the caller's own group. It reaps a live watcher's group only on a matching identity, and a dead watcher's group only when every live member carries this workspace's stack marker. No lens found a realistic way for it to signal a process outside the stack. What remains is one real gap in reach and one mutation gap in the tests, both major, plus a cluster of naming and reporting refinements. The gap in reach: a failed launch tears down without the identity of the watcher that failed, so that watcher's orphans can survive. The mutation gap: the change that carries a stale teardown's groups into `bring_up` is never exercised.

### Cross-Cutting Themes

- **The left-running report is hard to act on** (flagged by: code-quality, standards, safety, architecture). The "left process group N running …" sentence is built in two places around a clause from `OrphanedGroup.why_left_running()`. The printed line names the log only as a bare `dev.log`, and the next `mise run dev` or `dev:restart` clears that log. Nothing tells the user how to inspect or remove the group. `teardown` also deletes `dev.json`, so a later `dev:stop` cannot find the group again. The fail-safe is right, but the trail it leaves goes cold quickly.
- **The dead-leader reap rests on caller discipline** (flagged by: architecture, safety). `reap_session` given a dead leader is safe only if the caller has already proved ownership, and that rule lives in the docstring. Between the survey and the signal, `reap_session` reads `group_of(leader)` again. If that PID has come back to life, it falls through to the main path or `reap_tree` and signals a process nobody surveyed. A dedicated `reap_orphaned_group` entry point would put the rule into the types.
- **One concept, two names** (flagged by: standards, code-quality). The enum says `MemberOwnership.FOREIGN`, the field says `strangers`, and the user-facing text says "from outside this dev stack". Tests also build `OrphanedGroup` positionally from three anonymous tuples, so whether a fixture holds a stranger or an unreadable member can't be seen where it's built.
- **`left_running` threading is tested through mocks of the module's own functions** (flagged by: test-coverage, code-quality). The stale-teardown, failed-launch and restart tests patch `teardown`, `reuse_or_teardown`, `do_stop` and `bring_up`, all inside `lifecycle`. The new `bring_up` tests also repeat the setup that `_launchable_deps` already provides.

### Tradeoff Analysis

- **Safety vs Portability (macOS unreadable members)**: Safety endorses treating an unreadable or empty environment as unproven, which fails closed against a reused PGID. Portability points out this makes the fix asymmetric: on macOS, npm empties its readable environment when it rewrites its process title, so its group is left running where Linux would reap it. Portability floats a second proof (an unreadable member adjacent to a proven one, created after the watcher started). Recommendation: keep the rule as it is. Make the leftover actionable (see the first theme), and record the macOS asymmetry next to `_ownership_of`.
- **Architecture vs Standards (where `DevProcessOps` lives)**: Architecture praises declaring the protocol where it is used, in `lifecycle.py`, so `ProcessGroupOps` keeps its shape for `build_runner`. Standards notes that `group_member_pids` and `environment_of` are general process capabilities, implemented in `processes.py`, and that a new protocol there would also leave `ProcessGroupOps` untouched. Recommendation: either is defensible. If it stays put, consider naming it for the capability (`ProcessInspectionOps`) rather than for its consumer.

### Strengths

- ✅ Ownership of a dead watcher's group is proven member by member with a workspace-specific marker. Foreign or unreadable members block the reap, so a reused PGID fails safe. Anything left running is logged and carried on every result.
- ✅ `_reap_watcher_group` orders its checks correctly. A matching identity holds the PID, so the group ID can't have been reused. A live PID with another identity proves the original group is gone. Only the dead-watcher case needs the survey.
- ✅ `is_safe_group_target` replaces the duplicated reserved-PID / own-group rule in `build_group`. `reap_session` refuses leaders 0 and 1 outright, so a corrupt `dev.json` cannot reach `killpg(0)` or `killpg(1)`.
- ✅ `reap_session`'s two paths share one closing step, `_kill_group_if_it_outlives`. Its deadline is fixed at the first SIGTERM and it sends SIGKILL only to a group that is still alive, which narrows SIGKILL's reach.
- ✅ `group_alive` ignores zombies and scans twice, so it reads the same on Linux and macOS. The `FakeProcs` doubles model both kernels' zombie semantics, so CI pins both even though each leg runs one OS.
- ✅ `WatcherIdentity`, `WatcherName` (a `Literal` with `assert_never`), `_tear_down_failed_launch` and `UpResult.preceded_by` replace bare tuples, untyped strings and three duplicated abort blocks.
- ✅ Test coverage matches the risk. Each branch of the ownership survey has its own test. Timed group signals pin the shared grace. The D24 race is forced deterministically. The integration suite now reproduces the orphan bug end to end, and the harness has its own tests.
- ✅ No new comment mentions a work item, ADR or decision ID, and comments that restated code were removed rather than updated.

### General Findings

- 🔵 **Test Coverage**: The `left_running` propagation tests patch functions in the module under test, not its boundaries. Where `FakeProcs` can already produce an orphaned group holding a stranger, one unmocked test per path (stale teardown, failed launch, restart) would guard the wiring.
- 🔵 **Safety**: Any stack descendant started with a cleaned environment (`env -i`, `Command::env_clear`) makes its group unreapable, by design. That is the right rule. Consider recording such groups so a later `dev:stop` or `dev:status` can report them again.
- 🔵 **Architecture**: `group_alive` now means "has a non-zombie member" for every `ProcessGroupOps` consumer. Consider stating that meaning on the protocol method, so doubles and future implementations keep to it.
- 🔵 **Architecture**: The user-facing wording is split. `OrphanedGroup.why_left_running()` returns half a sentence, and both `tasks/dev.py` and the `lifecycle` log line wrap it. (Moved here from `tasks/dev.py:17-26`, which lies outside the diff. See the inline comment on `tasks/dev.py:91`.)
- 🔵 **Code Quality**: `reap_session` checks the reserved-PID rule twice: its early `leader < _FIRST_ORDINARY_PID` return, then `is_safe_group_target`. A small `_is_reserved_pid` would give the rule one spelling.

### Additional Findings

- 🔵 `tasks/shared/dev/lifecycle.py:111` — Group-ownership logic could be its own module (`ownership.py`); `lifecycle.py` is ~1150 lines (architecture)
- 🔵 `tasks/shared/dev/lifecycle.py:52` — `DevProcessOps` declared in a consumer module rather than beside the other process protocols (standards)
- 🔵 `tasks/shared/dev/lifecycle.py:649` — `_tear_down_failed_launch` hides a teardown inside a `raise` expression (code-quality)
- 🔵 `tasks/shared/dev/lifecycle.py:764` — The watcher set is still listed separately in `snapshot_targets`, `DevState` and the INI (architecture)
- 🔵 `tasks/shared/dev/lifecycle.py:878` — The compound guard encodes "group outlived its watcher" without naming it (code-quality)
- 🔵 `tasks/shared/dev/lifecycle.py:878` — Watcher-group reaping depends on circus starting watchers with `setsid`, which nothing states or checks (portability)
- 🔵 `tasks/shared/dev/lifecycle.py:1135` — Who owns the diagnostic log is split between `do_restart` and a `fresh_log` flag on `bring_up` (architecture)
- 🔵 `tasks/shared/dev/lifecycle.py:686` — `_running_watcher` is named as a noun but asks the arbiter for an identity; consider `_identify_running_watcher` (standards)
- 🔵 `tasks/shared/dev/circus.py:104` — The marker value is a raw path that circus's INI and `$VAR` parsing can transform (portability)
- 🔵 `tasks/shared/processes.py:17` — `_GROUP_SCANS` sits under `START_TIME_TOLERANCE`'s comment block (standards)
- 🔵 `tests/unit/tasks/shared/dev/test_lifecycle.py:379` — `OrphanedGroup` is built positionally from three bare tuples (also `tests/unit/tasks/test_dev.py:16`) (code-quality, standards)
- 🔵 `tests/unit/tasks/shared/dev/test_lifecycle.py:1347` — The restart test pins keeping the log by checking the call, not the log (test-coverage)
- 🔵 `tests/unit/tasks/shared/dev/test_lifecycle.py:1337` — The mock named `bring_up` shadows the imported function; neighbouring tests use `bu` (standards)
- 🔵 `tests/unit/tasks/shared/dev/test_lifecycle.py:1239` — The lost-state diagnostic assertion only checks for the word "frontend" (test-coverage)
- 🔵 `tests/integration/dev/test_dev_integration.py:46` — The second half of the `CIRCUS_ESCALATION_PATIENCE` comment restates `DRIVER_TIMEOUT / 2` (standards)
- 🔵 `tests/integration/dev/test_dev_integration.py:696` — A test sends a real SIGKILL to a PGID it knows is dead; signal 0 would exercise the same branch (safety)


## Inline Comments

### `tasks/shared/dev/lifecycle.py:657` — Failed-launch teardown cannot reap the groups of watchers it never recorded
**Severity**: major | **Confidence**: high | **Lens**: correctness

🟡 **Correctness**

`_tear_down_failed_launch` runs `teardown(launched.state, ...)`, and `reap_watcher_groups` only reaches watchers recorded in that state. The server is recorded only after `_readiness_gate` passes (line 493). The frontend is recorded only at the end of `start_frontend` (line 536). So the readiness-timeout abort, the "did not become active" abort and the "became active then stopped" abort all tear down with no identity for the watcher in question.

The last of those is the orphan scenario itself. The npm watcher has died, and vite/esbuild may live on in its group, reparented to init and so beyond `reap_descendants`' walk of the arbiter. On these paths no group is reaped and none reaches `left_running`.

**Impact**: A failed `mise run dev` can still leave a watcher's children running and unreported, for example holding the frontend port, and the next launch then trips over them. This is the outcome PP-942 sets out to remove.

**Suggestion**: Before the teardown, identify the watchers that are not yet recorded, the same way `_stop_without_state` does (`_identify_running_watchers`, perhaps skipping those already noted). Also record the frontend's identity as soon as `_await_frontend_active` succeeds, before the settle window, so that a frontend that goes active then stops still has its group reaped.

*(Severity raised from minor after confirming the recording order in the code.)*

---

### `tasks/shared/dev/lifecycle.py:285` — Stale teardown's left-running groups reaching bring_up is untested
**Severity**: major | **Confidence**: high | **Lens**: test-coverage

🟡 **Test Coverage**

`reuse_or_teardown` now returns `ReuseOutcome("proceed", stop_result=result)`, so `_bring_up_locked` can carry a stale teardown's `left_running` onto the launch result. Both tests of that behaviour (`test_groups_a_stale_teardown_left_running_are_reported` and `test_groups_left_running_by_the_stale_teardown_and_the_launch_add_up`) mock `reuse_or_teardown` itself. Revert this line to `ReuseOutcome("proceed")` and every unit and integration test still passes.

**Impact**: Running `mise run dev` after an out-of-band kill is the main way a user meets an orphaned group. The report of it could disappear with nothing failing, even though D23 promises that every group a command leaves running reaches its result.

**Suggestion**: Add one `bring_up` test that mocks nothing. Set up a recorded stale state whose arbiter is unreachable and whose frontend PID is dead, with a live member of that group carrying a stranger's environment. Launch with `_launchable_deps` and assert that `result.left_running` names the group.

---

### `tasks/dev.py:91-99` — Make the left-running report self-contained and actionable
**Severity**: minor | **Confidence**: high | **Lens**: code-quality, standards, safety, architecture

🔵 **Code Quality**: The "Left process group N running: it outlived its watcher but …" sentence is put together here and again in `_reap_watcher_group`'s log line. Each time it wraps a clause from `OrphanedGroup.why_left_running()` that only makes sense after "but", and that clause is empty unless the caller has checked `holds_unproven_members` first. Have `OrphanedGroup` own the whole description, and let each site add only its own prefix or suffix. *(Architecture made the same point about wording split between the domain value and two presentation sites.)*

🔵 **Standards**: Every other log reference printed by this module is a full path (`Logs: {_SERVER_LOG}`, `{result.dev_dir}/frontend.log`). This one says "See the dev diagnostic log, dev.log." `_DIAGNOSTIC_LOG` is right above it.

🔵 **Safety**: The next `mise run dev`, or a `dev:restart`, clears `dev.log`, and the message offers no recovery step. A deliberate fail-safe can then quietly become a leak. Consider printing the members (PID and command) and a next step, e.g. `inspect with 'pgrep -lg {pgid}'; if it is this stack, 'kill -- -{pgid}'`, so the terminal output stands on its own.

---

### `tasks/shared/dev/lifecycle.py:111-121` — MemberOwnership.FOREIGN vs OrphanedGroup.strangers: two names for one concept
**Severity**: minor | **Confidence**: high | **Lens**: standards, code-quality

🔵 **Standards / Code Quality**

The survey classes a member without the marker as `MemberOwnership.FOREIGN`, but `OrphanedGroup` stores those members in `strangers`, and `_survey_orphaned_group` translates between the two (`strangers=tuple(members[MemberOwnership.FOREIGN])`). The other categories map one to one (`OURS`→`ours`, `UNREADABLE`→`unreadable`). The tests and PR prose say "stranger", and the user-facing text says "from outside this dev stack".

**Impact**: Under the repo's strict-DDD convention, a reader searching for "stranger" won't find where the classification happens, and the translation step suggests two concepts where there is one.

**Suggestion**: Pick one term, e.g. `MemberOwnership.STRANGER` with `strangers`.

---

### `tests/unit/tasks/shared/dev/test_lifecycle.py:292-308` — New bring-up tests repeat the setup _launchable_deps already provides
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage, code-quality

🔵 **Test Coverage / Code Quality**

This PR adds `_launchable_deps(tmp_path)`. Yet the new `left_running` tests in `TestBringUp` and `test_a_restart_clears_the_log_and_still_launches` each rebuild the same `FakeProcs` / `FakeWorld` / `_orch_deps` / `FakeLauncher` / `dataclasses_replace` block, about 15 lines each. They differ only in a keyword or two (`activate_on_start=False`, `write_info=False`, `reachable=False`).

**Impact**: Any change to how a launchable world is assembled now means editing several copies, as happened when `child_ct` split into `server_ct` and `frontend_ct`. The one meaningful difference per test is also hard to spot.

**Suggestion**: Let `_launchable_deps` take overrides, e.g. `_launchable_deps(tmp_path, world=dict(activate_on_start=False), launcher=dict(write_info=False))`, returning the world where a test needs it.

---

### `tasks/shared/dev/lifecycle.py:140` — The combined reason (strangers and unreadable members) is untested
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

🔵 **Test Coverage**

`why_left_running` joins two reasons with `" and "` when a group holds both members from outside the stack and members whose environment can't be read. Every test, in `test_lifecycle.py` and `test_dev.py`, builds a group with only one of the two, so this branch never runs.

**Impact**: If the join were dropped, or the second reason replaced the first, the user would be told only half of why their group was left running, and no test would notice.

**Suggestion**: Add a case with `OrphanedGroup(9002, ours=(), strangers=(9004,), unreadable=(9005,))` and assert that both reasons appear.

---

### `tasks/shared/dev/lifecycle.py:805-808` — A group left running loses every durable trace once the stop completes
**Severity**: minor | **Confidence**: high | **Lens**: safety

🔵 **Safety**

When `reap_watcher_groups` leaves a group running, `teardown` still returns `clean`, and `remove_artifacts` deletes `dev.json`, which holds the watcher PIDs needed to find the group again. The members go only to `dev.log`, and the next launch clears that file.

**Impact**: Running `dev:stop` again can't retry the group. After another launch, the only record of the PGID is a terminal line the developer may never have seen, so leftover vite, esbuild or server children can hold resources until a reboot.

**Suggestion**: Either make the printed report enough on its own (see the comment on `tasks/dev.py:91`), or keep the PGIDs of groups left running in a small file that launches don't truncate, so a later `dev:stop` or `dev:status` can report them again.

---

### `tasks/shared/processes.py:221-236` — The dead-leader reap's safety rests on a docstring precondition
**Severity**: minor | **Confidence**: medium | **Lens**: architecture, safety

🔵 **Architecture**: `reap_session` now has two contracts. With a live leader, it is safe to call unconditionally. With a dead leader, it signals any live group with that ID, and is safe only if the caller has already proved the group is its own. That rule lives only in this docstring. Nothing in the signature warns a future caller, such as a `build_runner` path given a persisted PGID.

🔵 **Safety**: `_reap_watcher_group` surveys the group, then calls `reap_session(group.pgid, …)`, which reads `group_of(leader)` again. If that PID has meanwhile come back to life (the group emptied and the PID was reused), the call falls through to the main path's group signals or to `reap_tree`, which signals a process that was never surveyed. Sequential PID allocation makes this vanishingly unlikely, but the code does not rule it out.

**Suggestion**: Give the dead-leader case its own entry point, e.g. `reap_orphaned_group(pgid, …)`, that does only the leaderless reap and returns at once if `group_of(pgid) is not None`. It could also take a proof value that only the ownership survey can build. `reap_session` would then refuse, or fall back to a tree reap, when the leader is gone.

---

### `tasks/shared/dev/lifecycle.py:1062-1074` — Lost-state diagnostic calls a stopped watcher 'running'
**Severity**: minor | **Confidence**: medium | **Lens**: code-quality

🔵 **Code Quality**

`_running_watcher` returns `None` in four situations: the arbiter is unreachable, circus lists no PIDs, the watcher is stopped, or `create_time` fails. So `_identify_running_watchers` logs one message that lists the possible causes and always calls the watcher "running". In the case `test_lost_state_reaps_only_the_watchers_the_arbiter_names` covers (frontend `stopped`), `dev.log` says "the running frontend watcher could not be identified … so its process group cannot be reaped", though nothing was running.

**Impact**: Someone reading `dev.log` can't tell an expected outcome (the watcher was stopped) from a real gap (the arbiter vanished mid-stop).

**Suggestion**: Let `_running_watcher` say which outcome happened, with a small result or reason enum. Then soften or skip the line for a watcher circus simply lists none for, and drop "running" from the wording.

---

### `tasks/shared/dev/lifecycle.py:922-932` — Ownership proof via environ() differs by OS, and 'empty = unreadable' rests on truthiness
**Severity**: minor | **Confidence**: medium | **Lens**: portability, code-quality

🔵 **Portability**: `psutil.Process.environ()` reads `/proc/<pid>/environ` on Linux, so the marker survives a process rewriting its title. On macOS it parses the `KERN_PROCARGS2` argv+env block, and once libuv rewrites `process.title`, psutil returns an empty environment. Such a member is classed `UNREADABLE`, so on macOS the stop leaves the group running where Linux would reap it. The dev suite can't see this, because its fake watchers never rewrite their titles.

🔵 **Code Quality**: The rule that an empty environment counts as unreadable rests entirely on `if not environment`. A tidy-up to `if environment is None` would quietly reclassify such members as `FOREIGN`, and only the parametrised `empty` test case guards against it.

**Suggestion**: Make both visible in the code. One way is for `environment_of` to return `None` for an empty environment, which states the contract at the platform boundary, while `_ownership_of` checks `is None`. Optionally, add a dev-suite fake that sets its title on macOS, so the asymmetry is tested rather than assumed.

---

## Per-Lens Results

### Architecture

**Summary**: Architecturally the PR is in good shape. Process-group mechanics stay in the shared `processes` module, and the dev-specific ownership policy sits in `lifecycle` behind a narrow protocol that its consumer owns (`DevProcessOps`). The ownership check fails safe, with its trade-offs documented in D8–D13. The main structural weakness is that `reap_session`'s safety now depends on a precondition stated only in its docstring. Smaller points: the already large `lifecycle.py` keeps growing, and the set of watchers is still listed in several places.

**Strengths**:
- `DevProcessOps` is declared where it is used (D9), so `ProcessGroupOps` keeps its shape for `build_runner` and `build_group`.
- `is_safe_group_target` replaces a duplicated reserved-PID / own-group rule with one shared rule.
- Both `reap_session` paths end in a single `_kill_group_if_it_outlives`, whose deadline is fixed at the first SIGTERM.
- `dev_stack_marker` is the single source of the marker's name and value, so the INI and the check cannot disagree.
- The ownership policy fails safe and reports every group it leaves running.
- `_tear_down_failed_launch` and `UpResult.preceded_by` make it hard for a new failure path to drop `left_running`.
- `WatcherName` (a `Literal` with `assert_never`) and `WatcherIdentity` bring watcher identity into the type system.

**Comments**:
- `tasks/shared/processes.py:221-234` — minor / medium — `reap_session`'s dead-leader safety rests on a docstring precondition. Suggests a separate `reap_orphaned_group(proof: OwnedGroup, …)` entry point. *(Merged inline with Safety.)*
- `tasks/shared/dev/lifecycle.py:111-140` — minor / medium — Group ownership is a separate concern added to an already very large `lifecycle.py`. Suggests a `tasks/shared/dev/ownership.py` module exposing `survey_orphaned_group`.
- `tasks/shared/dev/lifecycle.py:764-772` — suggestion / medium — The watcher set is still listed separately in `snapshot_targets`, `_note_watcher`, the `DevState` field pairs and the INI sections, and only `_note_watcher` is checked for completeness. Suggests a `DevState.watcher_identity(name)` accessor so callers can iterate `WATCHERS`.
- `tasks/shared/dev/lifecycle.py:1135-1138` — suggestion / low — Who owns clearing the diagnostic log is split between `do_restart` (its own lock) and `bring_up(fresh_log=…)`. Suggests one `start_diagnostic_session` per top-level command, or a domain-typed policy in place of a bare boolean.
- `tasks/dev.py:17-26` — suggestion / low — User-facing wording is split between the domain value and two presentation sites. *(Lines fall outside the diff, so this moved to General Findings and was merged into the inline comment on `tasks/dev.py:91`.)*

**General Findings**:
- suggestion — The shared `group_alive` change alters a contract every process-group consumer relies on. State "a non-zombie member exists" on the protocol method.

### Code Quality

**Summary**: The change is well structured. The new teardown path is split into small, well-named steps, and the PR leaves several areas tidier than it found them. The remaining issues are small: the left-running sentence is built in two places, the survey's field names drift from its enum, the failed-launch helper has a side effect its call sites hide, one diagnostic misreports a stopped watcher, and the new tests repeat setup a helper already provides.

**Strengths**:
- `WatcherIdentity` replaces anonymous tuples and the comment that explained them.
- `_note_watcher` matches on `WatcherName` and ends in `assert_never`, where the old if/else silently sent an unknown name down the frontend branch.
- `_kill_group_if_it_outlives` removes a duplicated poll loop.
- `is_safe_group_target` is shared between `build_group` and the dev stop path.
- `_tear_down_failed_launch` merges three nearly identical abort blocks.
- `_member_pids` is the single group scan behind `group_alive`, `group_members` and `group_member_pids`.
- `MemberOwnership` and a dict keyed by it keep `_survey_orphaned_group` flat.
- The dead spawn-child switches are removed (`EXPECTED_ROLES`), and `EscalationRecorder._note` removes a duplicated record write.

**Comments**:
- `tasks/dev.py:91-99` — minor / high — The left-running sentence is assembled in two places around `why_left_running()`. *(Merged inline.)*
- `tasks/shared/dev/lifecycle.py:111-121` — minor / high — `MemberOwnership.FOREIGN` maps to `OrphanedGroup.strangers`. *(Merged inline with Standards.)*
- `tasks/shared/dev/lifecycle.py:649-667` — minor / medium — `_tear_down_failed_launch` hides a teardown inside a `raise` expression. Suggests `_abort_launch(...) -> NoReturn`, or a teardown at each call site plus a pure builder for the exception.
- `tasks/shared/dev/lifecycle.py:1062-1074` — minor / medium — The lost-state diagnostic calls a stopped watcher "running". *(Inline.)*
- `tasks/shared/dev/lifecycle.py:878-879` — suggestion / medium — The compound guard encodes "the group outlived its watcher" without naming it. Suggests a `_group_outlived_its_watcher` predicate.
- `tasks/shared/dev/lifecycle.py:925-929` — suggestion / low — `if not environment` quietly carries the rule that an empty environment is unreadable. *(Merged inline with Portability.)*
- `tests/unit/tasks/shared/dev/test_lifecycle.py:292-308` — minor / high — The new bring-up tests repeat the `_launchable_deps` setup. *(Merged inline with Test Coverage.)*
- `tests/unit/tasks/shared/dev/test_lifecycle.py:379-380` — suggestion / high — `OrphanedGroup` is built positionally from three bare tuples. Use keywords or small builders.

**General Findings**:
- suggestion — The reserved-PID rule is checked twice in `reap_session` (the early return, then `is_safe_group_target`). Extract `_is_reserved_pid` and move the constant beside it.

### Test Coverage

**Summary**: Test coverage is strong and matches the risk. The reap safety rules are pinned branch by branch using fakes that model Linux and macOS zombie semantics, and real-psutil tests cover the zombie-only group, the second scan and reading the environment. The dev integration suite now reproduces the orphan bug end to end. One clear gap would let a mutation through: the stale teardown's groups reaching `bring_up` is never exercised, because its only test mocks the function that changed.

**Strengths**:
- Each branch of the ownership survey has its own behaviour test (ours, stranger, refused or empty environment, exiting member, another workspace's marker, only unreadable members, recycled PID, own group, reserved PIDs).
- The zombie test runs under both Linux and macOS semantics.
- `TimedGroupSignal` and `test_the_closing_kill_shares_the_grace_of_the_first_sigterm` pin when signals go out, not only their order.
- `test_a_member_forked_after_the_first_scan_began_keeps_it_alive` forces the D24 race on every run.
- The integration suite reproduces the bug (`kill_out_of_band` now kills one process, and the childless workaround is dropped).
- The harness has its own tests, so a broken harness cannot quietly hide failures.
- D15 is pinned by checking the log itself, backed by recorded mutation analysis.

**Comments**:
- `tasks/shared/dev/lifecycle.py:285` — major / high — The stale teardown's left-running groups reaching `bring_up` is untested. *(Inline.)*
- `tests/unit/tasks/shared/dev/test_lifecycle.py:295-308` — minor / high — The new `bring_up` tests repeat `_launchable_deps` setup. *(Merged inline.)*
- `tasks/shared/dev/lifecycle.py:140` — minor / high — The combined reason (strangers plus unreadable members) is untested. *(Inline.)*
- `tests/unit/tasks/shared/dev/test_lifecycle.py:1347` — suggestion / medium — The restart test pins keeping the log through `bring_up.assert_called_once_with(deps, fresh_log=False)`, a call check rather than the log itself. Extend the unmocked restart test so the stop writes a diagnostic, and assert that it survives.
- `tests/unit/tasks/shared/dev/test_lifecycle.py:1239` — suggestion / medium — The lost-state diagnostic assertion only checks for the word "frontend". Assert a phrase unique to that diagnostic.

**General Findings**:
- minor — The left-running propagation tests mock functions in the same module (`teardown`, `reuse_or_teardown`, `do_stop`, `bring_up`). Produce `left_running` through `FakeProcs` at the process boundary instead, with one unmocked test per path.

### Correctness

**Summary**: The stop-path logic holds up under close reading. The ownership rule for a dead watcher's group is sound. The shared closing step and the zombie-aware `group_alive` keep the invariants they claim, and `left_running` reaches every result without being counted twice. One real gap: the failed-launch teardown cannot reach the groups of watchers that were never recorded.

**Strengths**:
- `_reap_watcher_group` orders its checks correctly: a matching identity, then a recycled live PID, then the dead-watcher survey.
- `_ownership_of` sorts members correctly across platforms: zombies and exited members count as GONE, and unreadable live members block the reap.
- `reap_session` fixes its deadline before the first group SIGTERM on both paths, and the closing SIGKILL depends on whether the group is still alive.
- A zombie-only group now reads the same on both kernels, and every existing caller wants "no live member" to mean gone.
- `left_running` is threaded through without loss or duplication; the survivor and refused paths return before any reap.
- The lost-state path records identities before `quit` and reuses `reap_watcher_groups`.

**Comments**:
- `tasks/shared/dev/lifecycle.py:657` — minor / medium (raised to major / high in synthesis after the recording order was checked at lines 493 and 536) — The failed-launch teardown cannot reap the groups of watchers it never recorded. *(Inline.)*

**General Findings**: none.

### Safety

**Summary**: Group signalling is guarded in layers: reserved PIDs and the caller's own group are skipped, a live watcher's group is reaped only on a matching identity, and a dead watcher's group only on a marker carried by every live member. Unreadable or foreign members block the reap, so it fails closed. I found no realistic way to signal a process outside the stack. What remains is a theoretical gap between the survey and the signal, and groups left running becoming untraceable.

**Strengths**:
- Member-by-member proof of ownership, failing closed on unreadable or foreign members.
- `is_safe_group_target` plus the early return for leaders 0 and 1 make `killpg(0)` and `killpg(1)` impossible.
- The recycled-PID skip relies correctly on the POSIX/XNU rule that a PID is not reallocated while a group with that ID exists.
- The closing group SIGKILL now depends on the group still being alive.
- Anything left running is logged and carried on every result.
- When the arbiter survives or the stop is refused, dev-state and sockets are kept, so the stop can be re-run.

**Comments**:
- `tasks/shared/processes.py:226-238` — suggestion / low — `reap_session` can switch from a leaderless-group reap to killing a PID's tree after the caller's survey. *(Lines clipped to the hunk and merged inline with Architecture at 221-236.)*
- `tasks/shared/dev/lifecycle.py:805-808` — minor / high — A group left running loses every durable trace once the stop completes. *(Inline.)*
- `tasks/dev.py:91-99` — suggestion / medium — The left-running report points at a log the next launch erases and gives no recovery step. *(Merged inline.)*
- `tests/integration/dev/test_dev_integration.py:696-705` — suggestion / low — A test sends a real SIGKILL to a PGID it knows is dead. Signal 0 exercises the same "not recorded" branch.

**General Findings**:
- minor — Any stack process that clears its environment makes its group unreapable, by design. Keep the rule, and consider recording such groups so they can be reported again.

### Portability

**Summary**: The PR deliberately reconciles the differences between Linux and macOS in zombie group membership and `getpgid`, in both the stop path and its doubles. The remaining risk is that ownership is proven through `psutil.environ()`, which behaves differently on each OS: on macOS, groups belonging to the stack are left running where Linux would reap them. The stop also depends, without saying so, on circus's `setsid` and on how circus parses environment values in its INI file.

**Strengths**:
- `group_alive` treats a zombie-only group the same way on both kernels, verified in a Linux container.
- `FakeProcs` follows either kernel's zombie semantics, and the watcher-group tests run under both.
- `_member_pids` matches members with `getpgid` alone and reads no command line.
- A zombie leader takes the right path on each kernel (the normal leader path on Linux, the guarded leaderless path on macOS).
- The marker value is the absolute resolved dev directory, which tells jj workspaces apart.
- Every point where the platforms diverge fails safe.

**Comments**:
- `tasks/shared/dev/lifecycle.py:922-932` — minor / medium — Proving ownership through `environ()` is weaker on macOS than on Linux. *(Merged inline with Code Quality.)*
- `tasks/shared/dev/lifecycle.py:878` — suggestion / high — Watcher-group reaping depends on circus's undocumented `setsid`. Record `group_of(pid)` at bring-up, or make the assumption explicit; consider moving `dev_stack_marker` out of the circus module.
- `tasks/shared/dev/circus.py:104-108` — suggestion / low — The marker value is a raw path that passes through circus's INI parsing (` ;` comments) and `$VAR` substitution. Use a hex digest of the dev directory, or add a test with such a path.

**General Findings**: none.

### Standards

**Summary**: The code follows the project's conventions closely: domain names are rich, test names describe behaviour, and no new comment cites a work item, decision ID or plan phase. The issues are small consistency slips: FOREIGN versus strangers, where the new protocol is declared, how the log is named in the new message, and a few naming and placement details.

**Strengths**:
- No added comment or docstring references an ADR, work item, plan phase or decision ID.
- Comments that restated code were removed rather than updated (the `TargetSet` comment, `# neither` / `# both` / `# lose the cache`).
- `is_safe_group_target` names the reserved-PID rule in one place.
- New test names read as behaviour specifications.
- The `WatcherName` `Literal` with `assert_never` replaces a branch on a raw string.
- The comments that remain record external constraints (Linux zombies, the fork race, circus counting its timeout in polls).

**Comments**:
- `tasks/shared/dev/lifecycle.py:113` — minor / high — One concept, two names: FOREIGN vs strangers. *(Merged inline.)*
- `tasks/shared/dev/lifecycle.py:52` — minor / medium — The process-inspection protocol is declared in a consumer module rather than beside `ProcessOps` and `ProcessGroupOps`. Suggests `ProcessInspectionOps` in `processes.py`.
- `tasks/dev.py:96-98` — minor / medium — The left-running report names the log as a bare filename. *(Merged inline.)*
- `tasks/shared/dev/lifecycle.py:686` — suggestion / medium — `_running_watcher` is named as a noun but asks the arbiter for an identity. Suggests `_identify_running_watcher`.
- `tasks/shared/processes.py:17` — suggestion / medium — `_GROUP_SCANS` sits under `START_TIME_TOLERANCE`'s comment block, while `_FIRST_ORDINARY_PID` is defined in another place.
- `tests/unit/tasks/shared/dev/test_lifecycle.py:1337` — suggestion / medium — A mock named `bring_up` shadows the imported function; neighbouring tests use `bu`.
- `tests/unit/tasks/test_dev.py:16` — suggestion / low — `OrphanedGroup` is built positionally from three anonymous tuples.
- `tests/integration/dev/test_dev_integration.py:46-50` — suggestion / low — The second half of the `CIRCUS_ESCALATION_PATIENCE` comment restates `DRIVER_TIMEOUT / 2`.

**General Findings**: none.

---
*Review generated by /accelerator:review-pr*
