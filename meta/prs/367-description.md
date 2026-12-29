---
type: "pr-description"
id: "367"
title: "[PP-1102] Land the orchestration skills as a first version"
date: "2026-12-29T14:09:59+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1102"
parent: "work-item:PP-1102"
relates_to: ["work-item:PP-1103", "work-item:PP-1097", "work-item:PP-1101"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/367"
pr_number: 367
tags: ["skills", "orchestration"]
revision: "619b856219b3e6f5032fe3dc0fac40e0b16ebb40"
repository: "accelerator"
last_updated: "2026-12-29T17:31:31+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1102] Land the orchestration skills as a first version

## Summary

Adds five project skills under `.claude/skills/` that take a set of work items from the queue to merged pull requests under one coordinating Claude Code session: `orchestrate-work` (the coordinator), `advance-work-item` (the step runner), `land-pr`, `report-progress` and `create-decision-journal`. This is a first version: it gives the trial (PP-1103) and the orchestration follow-ups one reviewed baseline on `main`.

## Changes

- **`orchestrate-work`** — the coordinator. It runs a set-up interview, plans the run's items into lanes, ticks on a recurring `/orchestrate-work tick <run-id>` prompt, dispatches each item's next step to a subagent with a brief, runs each pull request's watch itself (building the command from the state file, and alone deciding on `--merge`), reports progress, and hands over or resumes. Only the coordinator changes the run's record outside each item's own fields (settings, waits, journal fields, session id, tick counts); it records a copy of the settings outside the state file, and a tick whose settings differ from that copy halts the run and names what changed. Its reference documents cover briefs, involvement levels, scheduling, the journal PR, recovery and hand-over, the set-up interview, and a glossary that fixes the vocabulary all five skills use.
- **`advance-work-item`** — runs one step of one item (research, planning, implementation and so on) through the existing core skills, and writes a step report, a questions file and an answers file from its templates.
- **`land-pr`** — raises, describes, reviews and responds to an item's pull request, records the options for its watch, and resolves conflicts in JSON state files with `merge_state_file.py`. Its `watch_pr.py` waits only on the base branch's required checks (every check, when the set cannot be read; none, when the base requires none) and merges the head that passed.
- **`report-progress`** — renders a run's progress with `render_progress.py`.
- **`create-decision-journal`** — records the decisions a run takes, through one journal PR per run.
- **Scripts** — `run_state.py` (the run's state file, ticks, claims; it refuses a change outside `items/`, and a `tick` or `claim`, unless the call passes `--as coordinator`, copies each coordinator change under `settings/` to `settings.lock.json`, and makes a tick print only `halt settings-changed <paths>` when the two differ), `now.py` (the clock), `compact_hook.py` (resumes only the coordinating session after a compaction), `watch_pr.py`, `merge_state_file.py` and `render_progress.py`. All are standard library only, keep a `#!/usr/bin/env python3` shebang, are tracked executable, and are called directly, so the direct-call `allowed-tools` rules match the command forms the bodies run, including a sibling skill's scripts through `${CLAUDE_SKILL_DIR}/../`.
- **Tests** — one test module per script (154 tests), with a contributing note giving the command to run them by hand.
- **Work items** — PP-1102 (this change, done, with its review and the user's decisions on coordinator-only settings and required checks, and the coordinator's extension of the first to the whole run record) and PP-1103, a draft for the end-to-end trial.

## Context

- Work item: `meta/work/PP-1102-land-the-orchestration-skills-as-a-first-version.md` (review: `meta/reviews/work/draft-3k0yyq-land-the-orchestration-skills-as-a-first-version-review-1.md`, verdict COMMENT).
- Follow-up: `meta/work/PP-1103-trial-the-orchestration-skills-end-to-end.md`, blocked by PP-1098 and this change.
- Meets PP-1097 (direct-call `allowed-tools` rules for local skill scripts) and PP-1101 (local skill scripts on the mise-declared Python): no skill document runs `cd`, and each `ruff.toml` extends the root `pyproject.toml` with no `target-version`.

## Testing

- [x] `uv run pytest .claude/skills/orchestrate-work/tests .claude/skills/land-pr/tests .claude/skills/report-progress/tests` from the repository root on the mise-declared Python (3.14.4): 154 passed.
- [x] `mise run fix && mise run check` exit 0.
- [x] The bare `mise run` exits 0.
- [x] Every script command the five skills' documents give is covered by a direct-call `Bash(${CLAUDE_SKILL_DIR}/...)` rule in the same skill's `allowed-tools`, checked by listing each command against the rules.
- [x] No comment, docstring or document in the five skills names a work item, ADR or plan phase, and none runs `cd`.
- [x] A step that changes a setting or any other field outside `items/` (session id, run id, waits, journal, tick counts, reporting time), or runs `tick` or `claim` without `--as coordinator`, is refused and changes nothing; a coordinator change, and a coordinator accepting a drifted value, both update the settings copy; a tick on drifted settings halts without counting a tick and names each changed path, nested ones included.
- [x] On a base that requires no check, the watch merges past a failing check and is ready while checks are still pending; a failing optional check is reported once.
- [ ] End to end: not yet run. The trial is PP-1103, after PP-1098.

## Notes for Reviewers

- **Known limits of a first version.** A skill's `allowed-tools` grant lasts only for the turn that invoked it, so script calls in later turns (user messages, subagent notifications, watch output) prompt as usual outside auto mode until PP-1098's gating hook is installed. The coordinator says so, and makes each tick a fresh invocation so the common case runs without prompting.
- **No lane runs the skill tests.** CI runs only ruff over `.claude/skills/`; the tests are run by hand until the skills move into the plugin.
- **The compaction hook is not installed here.** `compact_hook.py` ships, and the set-up interview offers to install it in `.claude/settings.local.json` or the committed `.claude/settings.json` once the user confirms. This change leaves both settings files alone.
- **Review fixes.** After the first review (`meta/reviews/prs/367-review-1.md`): the tick dispatches a landed item's post-merge steps, prints `watch <item>` for `L7`, and holds a stacked item's watch until its base lands. The watch exits 7 on its own faults. Events stay one line each.
- **The user's decisions on the open points.** Settings are coordinator-only: `run_state.py` refuses any `settings/…` change without `--as coordinator`, and the coordinator extended this to every field outside `items/` and to `tick` and `claim`; every step brief limits a step to its own item's record and the events log, and a tick halts on settings that differ from the coordinator's copy, which the coordinator then reports to the user. The watch follows the required-check rule literally.
- **Merges on an unprotected base do not wait for CI.** When the base branch requires no check, the watch waits for none and merges as soon as the forge allows, while checks still run or fail; it reports a failing optional check once. `land-pr`, the glossary's "required check" entry and the set-up interview say so; protect the base with required checks if merges must wait for CI.
- **Scripts never pass arguments to a shell.** Every subprocess takes a list of arguments, and arguments that reach another program (a pull request number, an `OWNER/NAME`) are validated, because the gating hook will make each script a trusted entry point.
- The branch was rebased onto `main` without conflicts.
