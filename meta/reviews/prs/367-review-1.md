---
type: "pr-review"
id: "367-review-1"
title: "[PP-1102] Land the orchestration skills as a first version"
date: "2026-12-29T14:16:31+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:367"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "security", "safety", "documentation", "standards"]
review_number: 1
pr_number: 367
tags: []
last_updated: "2026-12-29T14:16:31+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #367 - [PP-1102] Land the orchestration skills as a first version

**Verdict:** COMMENT

The scripts are carefully built at their boundaries: atomic, locked state writes; merges pinned to the head that passed; fail-closed required checks; list-form subprocess calls with validated arguments; and tests that inject their clocks and forges. The weak spot is the item state machine the tick enforces, which leaves the post-merge steps and the watch step unreachable or ambiguous, and a few places where merge authority rests on prose alone. Nothing is critical; the majors are worth fixing before the trial.

### Cross-Cutting Themes

- **The tick's state machine misses two transitions** (flagged by: architecture, documentation, correctness) — `landed` items with `W13`/`W14` to run are never dispatched, `L7` is printed as a dispatch with no mapping, and a stacked item is released for `L7` before its base lands.
- **Merge authority rests on prose** (flagged by: security, safety) — the coordinator runs a subagent-written watch command, any step can rewrite `settings/`, and an unprotected base makes every check optional.
- **The watch's failure contract** (flagged by: architecture, code-quality, safety, correctness) — crashes exit as "checks failing", the adapter's `gh` failures are handled four ways, and a failed rerun is reported as made.
- **The run-state lock** (flagged by: architecture, safety, correctness) — a killed holder leaves `.lock` behind and halts every write.

### Tradeoff Analysis

- **Safety vs autonomy**: tightening the watch (all checks required on an unprotected base, coordinator-built commands) costs some flexibility but keeps an unattended run from merging unverified code. Recommend the tighter form.

### Strengths

- ✅ Pure decision cores (`plan_tick`, `required_checks_from`, `merge`, `summarise`) sit apart from I/O, with injected `github`, clock and `derive` seams.
- ✅ Merges use `--match-head-commit`; an unreadable required set makes every check required.
- ✅ Every subprocess takes a list; PR numbers, `--repo` and `--method` are validated; branch names are URL-quoted; the HTML board escapes its output.
- ✅ `state.json` is written through a temp file and an atomic rename under a lock; run state is self-ignored.
- ✅ One glossary fixes the vocabulary of all five skills; the `ruff.toml` files and frontmatter follow the local-skill conventions.
- ✅ 118 deterministic, behaviour-named tests with exact assertions and boundary pairs.

### General Findings

- 🟡 **Test Coverage**: no CI lane runs the 118 skill tests; they run by hand until the skills move into the plugin (a stated limit of this first version).
- 🔵 **Security**: watch and progress output reaches the coordinator unframed; frame it as untrusted status, as the VCS context is.
- 🔵 **Code Quality**: status and outcome vocabularies are bare strings repeated across scripts.
- 🔵 **Architecture**: every state write depends on the `accelerator` CLI for the clock.
- 🔵 **Documentation**: two sources for journal-entry times, and the journal PR's watch command is never given.
- 🔵 **Test Coverage**: the `script` fixture is copied into three `conftest.py` files.

### Additional Findings

- 🟡 `.claude/skills/land-pr/scripts/watch_pr.py:150` — The GitHub adapter handles `gh` failures four different ways (code-quality)
- 🟡 `.claude/skills/land-pr/scripts/watch_pr.py:382` — `--merge` has no authority check of its own (security)
- 🟡 `.claude/skills/report-progress/tests/test_render_progress.py:206` — The "changed summary is printed" test never changes the summary or uses `--if-changed` (test-coverage)
- 🟡 `.claude/skills/land-pr/scripts/watch_pr.py:119` — The real GitHub adapter is untested (test-coverage)
- 🔵 `.claude/skills/orchestrate-work/scripts/run_state.py:244` — The mkdir lock has no stale-lock recovery (architecture, safety, correctness)
- 🔵 `.claude/skills/orchestrate-work/scripts/run_state.py:152` — `tick` reads and changes its counters outside the lock (correctness)
- 🔵 `.claude/skills/orchestrate-work/scripts/run_state.py:205` — `lstrip("WL")` treats `L1`–`L4` as preparation steps (correctness, code-quality)
- 🔵 `.claude/skills/land-pr/scripts/merge_state_file.py:70` — A list entry changed on both sides is kept twice with no conflict (safety, correctness)
- 🔵 `.claude/skills/orchestrate-work/scripts/run_state.py:239` — Events-log lines can be forged with embedded newlines or tabs (security)
- 🔵 `.claude/skills/land-pr/scripts/watch_pr.py:324` — A rerun is reported even when the rerun request failed (code-quality, correctness)
- 🔵 `.claude/skills/land-pr/scripts/watch_pr.py:208` — Metadata parsing duplicated from `now.py`, with different failure behaviour (code-quality, standards)
- 🔵 `.claude/skills/orchestrate-work/scripts/compact_hook.py:60` — The "always exits 0" contract is only partly enforced (code-quality)
- 🔵 `.claude/skills/land-pr/SKILL.md:125` — Landing step `L6` is never named (standards, documentation)
- 🔵 `.claude/skills/orchestrate-work/SKILL.md:183` — The coordinator names its run-state script three ways (standards)
- 🔵 `.claude/skills/orchestrate-work/scripts/run_state.py:285` — Session-id fallback reads `CLAUDE_CODE_SESSION_ID`, the documents use `CLAUDE_SESSION_ID` (standards)
- 🔵 `.claude/skills/orchestrate-work/reference/scheduling.md:63` — The tick's preparation-step rule is stated the wrong way round (documentation)
- 🔵 `.claude/skills/report-progress/SKILL.md:34` — `run_state.py runs` cannot tell open runs from closed ones (documentation)
- 🔵 `.claude/skills/orchestrate-work/reference/involvement-levels.md:121` — "A tick finds the result file" describes behaviour the tick lacks (documentation)
- 🔵 `.claude/skills/advance-work-item/reference/steps.md:76` — Clean-up does not check for unpushed work first (safety)
- 🔵 `.claude/skills/land-pr/scripts/watch_pr.py:386` — Once a merge is requested, the watch never asks again (correctness)
- 🔵 `.claude/skills/report-progress/scripts/render_progress.py:67` — An events-log line with one tab crashes the renderer (correctness)
- 🔵 `various tests` — Edge cases untested: rerun dedup, non-matching transient log, stacked item without a base PR, wait at `now`, absent unset, merge conflict shapes, hook ordering, `--since` (test-coverage)
- 🔵 `.claude/skills/land-pr/SKILL.md:180` — Two prose lines exceed 80 columns (standards)

---
*Review generated by /review-pr*

## Inline Comments

### `.claude/skills/orchestrate-work/SKILL.md:223` — A merged item set `landed` with `next` `W13` is never dispatched
**Severity**: major | **Confidence**: high | **Lens**: architecture, documentation

🟡 **Architecture / Documentation**

On a merge the coordinator sets the item `landed` with `next` `W13` (or `W14`), but `run_state.py`'s `_dispatchable` only lists items whose status is `ready`, and `landed` counts as settled. No tick ever prints `dispatch <item> W13`, the flow state reads `finished` once every item has landed, and the run closes with sync and clean-up never done.

**Suggestion**: let the tick dispatch a `landed` item that still has a `next`, and pin it with a `plan_tick` test.

---

### `.claude/skills/orchestrate-work/SKILL.md:180` — `L7` has no place in the dispatch mapping, though the tick prints it
**Severity**: major | **Confidence**: medium | **Lens**: architecture, documentation

🟡 **Architecture / Documentation**

Each `/land-pr` stage ends with `next` `L7` and `status` `ready`, so the next tick prints `dispatch <item> L7`. Section 4 maps only W steps, and nothing says `L7` is the coordinator's own watch (section 5) rather than a dispatch, or that the item is in hand while its watch runs. Every tick re-emits the line, which invites duplicate watches.

**Suggestion**: say here that `L7` is never dispatched: it starts the watch in section 5, and the item is set `running` while the watch runs.

---

### `.claude/skills/orchestrate-work/SKILL.md:18` — The watch rule's path form differs from the recorded watch command
**Severity**: major | **Confidence**: medium | **Lens**: standards, documentation

🟡 **Standards / Documentation**

The rule grants `${CLAUDE_SKILL_DIR}/../land-pr/scripts/watch_pr.py *`, but `/land-pr` records the watch command "with absolute paths" from its own skill directory (`.../land-pr/scripts/watch_pr.py`). A rule grants only the exact command form the body runs, so the coordinator's most frequent script call may prompt.

**Suggestion**: have land-pr record the command in the coordinator's form, or record only the arguments and let the coordinator build the command.

---

### `.claude/skills/orchestrate-work/SKILL.md:216` — The coordinator runs a watch command a subagent wrote
**Severity**: major | **Confidence**: high | **Lens**: security

🟡 **Security**

The coordinator runs the command recorded in `items/<id>/watch`, which a land-pr subagent writes after reading untrusted PR comments and CI output. Only prose stops that command from already carrying `--merge`, another `--repo` or another PR number, and the coordinator's rule runs it without a prompt.

**Suggestion**: record only the watch's options (transient patterns, rerun budget, hold-while-busy) and have the coordinator build the command from `items/<id>/pr`, `settings/merge_method` and its own merge-authority decision.

---

### `.claude/skills/land-pr/scripts/watch_pr.py:288` — With no required checks on the base, `--merge` merges before or despite CI
**Severity**: major | **Confidence**: high | **Lens**: safety

🟡 **Safety**

When the base branch is unprotected and has no required-status rulesets, `required_checks_from` returns an empty set, so `blocking` is empty and the watch merges on its first mergeable poll, perhaps before any CI job has started.

**Suggestion**: treat an empty required set like an unreadable one, so that every check is required.

---

### `.claude/skills/land-pr/scripts/watch_pr.py:35` — Exit status 1 is both "checks failing" and a Python crash
**Severity**: major | **Confidence**: high | **Lens**: architecture, safety

🟡 **Architecture / Safety**

`CHECKS_FAILED = 1` is also Python's status for an uncaught exception. `base_busy` runs `gh` with `check=True`, several `json.loads` calls are unguarded, and `derived_utc_time` runs `accelerator` with `check=True`, so an infrastructure fault reads as failing checks and sends a repair agent to a healthy PR.

**Suggestion**: catch unexpected errors in `main` and return a distinct status, and add that row to the coordinator's exit table.

---

### `.claude/skills/orchestrate-work/scripts/run_state.py:191` — A stacked item is released for `L7` before the item it stacks on lands
**Severity**: major | **Confidence**: medium | **Lens**: correctness

🟡 **Correctness**

`_released` lets a stacked item through every step above 4 once the dependency has a PR. `L7` parses as step 7, so the stacked PR can be watched and merged into its dependency's branch and marked `landed` while none of its change is on the default branch, releasing its own dependants.

**Suggestion**: apply the stacking exemption only to steps before landing, and add a test for a stacked item at `L7`.

---

### `.claude/skills/orchestrate-work/scripts/run_state.py:72` — Any step subagent can rewrite the run's settings
**Severity**: major | **Confidence**: medium | **Lens**: security

🟡 **Security**

`update` accepts any path, and the step skills grant the run-state script, so a step subagent handling untrusted content can set `settings/merge_authority`, `settings/hard_limits` or `coordinator_session_id`. The coordinator re-reads settings from disk after a resume or hand-over.

**Suggestion**: limit what a step can write (its own item's fields), and keep `settings/` and the session id coordinator-only.

---

### `.claude/skills/orchestrate-work/reference/recovery-and-hand-over.md:32` — Resuming after a compaction can start a second agent or watch
**Severity**: major | **Confidence**: medium | **Lens**: safety

🟡 **Safety**

These steps apply after a compaction too, when background subagents and watches are still alive. Dispatching a resume agent for every `running` item and restarting every `L7` watch can put two agents on one workspace and two `--merge` watches on one PR.

**Suggestion**: after a compaction, resume only the agents and watches that have actually ended.

---

### `.claude/skills/orchestrate-work/reference/set-up-interview.md:90` — The shape of `settings/parallelism` is not given, and the obvious one breaks the tick
**Severity**: major | **Confidence**: high | **Lens**: documentation

🟡 **Documentation**

`plan_tick` reads `settings.parallelism.items`, so writing the natural `settings/parallelism 3` makes every tick fail with `AttributeError`. `reporting`, `hard_limits` and `local_files` have no stated shape either.

**Suggestion**: give each setting's JSON shape, as `involvement` has.

---

## Per-Lens Results

### Architecture

**Summary**: Fits the plugin's filesystem-as-memory design and keeps decision cores pure. Weakest at the tick's item state machine (post-merge steps and `L7`) and the watch's exit-status and timeout contract.

### Code Quality

**Summary**: Small, stdlib-only, well-factored scripts with injected seams. Error handling in the GitHub adapter and the compaction hook is inconsistent; status vocabularies and metadata parsing are duplicated.

### Test Coverage

**Summary**: 118 deterministic tests with exact assertions. Gaps: no CI lane, one mis-targeted `--if-changed` test, the real GitHub adapter untested, and several edge cases.

### Correctness

**Summary**: Atomic writes, a sound three-way merge and a consistent exit mapping. A stacked item is released for `L7` before its base lands; the lock, the tick's counters and list merges have smaller faults.

### Security

**Summary**: Careful at the subprocess boundary. Merge authority and run settings are enforced only in prose: a subagent-written watch command, unrestricted `run_state.py set`, and an ungated `--merge`.

### Safety

**Summary**: Head-pinned merges, fail-closed checks and atomic state. An unprotected base makes every check optional, and resuming after a compaction can duplicate agents and watches.

### Documentation

**Summary**: One well-kept glossary and accurate script docstrings. Several instructions describe behaviour the scripts lack: post-merge dispatch, `L6`/`L7`, the `parallelism` shape, open-run listing, and result-file pickup.

### Standards

**Summary**: Follows the local-skill layout and the PP-1101 ruff rule. The watch rule's path form, three names for the run-state script, two session-id variable names, and two over-long lines stray from the conventions.

---
*Review generated by /accelerator:review-pr*
