---
type: "work-item"
id: "PP-1102"
external_id: "PP-1102"
aliases: ["draft-3k0yyq"]
title: "Land the Orchestration Skills as a First Version"
date: "2026-12-29T13:47:51+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "story"
priority: "medium"
blocks: ["work-item:PP-1103"]
relates_to: ["work-item:PP-1097", "work-item:PP-1101", "work-item:PP-1086", "work-item:PP-1093"]
tags: ["skills", "orchestration"]
last_updated: "2026-12-29T17:30:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1102: Land the Orchestration Skills as a First Version

**Kind**: Story
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

As the repository's owner, I want the five orchestration skills on `main` as
a first version, so that a later trial can run them end to end and the
follow-up work has one shared, reviewed baseline to change.

The skills take a set of work items from the queue to merged pull requests
under one coordinating Claude Code session. `orchestrate-work` (the
coordinator) plans the run, dispatches each item's next step to a subagent,
and ticks on a recurring prompt. `advance-work-item` (the step runner) runs
one step of one item, such as research, planning or implementation, through
the existing core skills. `land-pr` watches a pull request's checks and
merges it. `report-progress` renders a run's progress. `create-decision-journal`
records the decisions a run takes, and the coordinator invokes it. The skills
live in `.claude/skills/`, as project skills, until they move into the
plugin. Their vocabulary (run, tick, watch, step report, set-up interview
and the rest) is defined in `orchestrate-work/reference/glossary.md`.

## Context

The skills were designed in a series of drafts and a review guide whose
questions are all decided (see References). They were written as 18 commits
in a separate jj workspace and are rebased onto `main` for this change.
`main` has since gained the direct-call `allowed-tools` rules for local skill
scripts (PP-1097, merged in PR #363) and the rule that local skill scripts
run on the mise-declared Python (PP-1101, merged in PR #365); this change has
to meet both. The skills are already in line with PP-1101: their ruff
configuration sets no `target-version`, and their contributing note names no
older-Python floor.

Three limits are known and accepted for a first version:

- A skill's `allowed-tools` grant lasts only for the turn that invoked it.
  Script calls in later turns (the user's messages, subagent notifications,
  the output of a background pull request watch) run without prompting only
  once the gating hook of PP-1098 is installed, or under auto mode. Until
  then those turns prompt as usual.
- No `mise run` lane or CI lane runs the skills' script tests. They are run by
  hand until the skills move into the plugin, whose test lanes then cover
  them. CI runs only ruff over them.
- The skills have not yet run end to end. A trial follows PP-1098, as a
  separate work item (PP-1103).

## Requirements

- Add the five skills under `.claude/skills/<name>/`, each with a `SKILL.md`
  whose `name` matches its directory, and the reference documents and
  templates their bodies name.
- Add the scripts the skills run: `run_state.py` and `now.py`
  (orchestrate-work), `watch_pr.py` and `merge_state_file.py` (land-pr), and
  `render_progress.py` (report-progress), plus the compaction hook script
  below. Each imports only the standard library or a sibling script, keeps
  its `#!/usr/bin/env python3` shebang, is tracked executable, and is called
  directly. The skill whose body or reference document gives a command
  carries the direct-call `allowed-tools` rule that matches it, including
  for a sibling skill's script reached through `${CLAUDE_SKILL_DIR}/../`.
- Add a test module for each script, written test-first, and a contributing
  note that says how to run the tests by hand and that no lane runs them yet.
- Add the glossary that fixes the skills' vocabulary
  (`orchestrate-work/reference/glossary.md`).
- Add the compaction hook script, `orchestrate-work/scripts/compact_hook.py`.
  After a compaction it tells the session that has claimed an open run (the
  coordinator session id in the run's state file) which run to resume, and prints nothing in any other session. The
  orchestrate-work set-up interview offers to install it, in
  `.claude/settings.local.json` or the committed `.claude/settings.json`, and
  writes it only once the user confirms. This change commits no hook to
  either file.
- State the known limits in the skills where a reader meets them: the
  gating-hook dependency in the coordinator, and the missing test lane in the
  contributing note.
- Follow the repository's conventions for local skills: no skill document
  runs `cd`, and no comment or docstring names a work item, ADR or plan
  phase.

### Out of scope

- The gating hook itself (PP-1098).
- An end-to-end trial (PP-1103).
- Moving the skills into the plugin, and a test lane for them.
- Committing the compaction hook to either settings file.

## Acceptance Criteria

- [x] Given `main` after the merge, when `.claude/skills/` is listed, then it
  holds `orchestrate-work`, `advance-work-item`, `land-pr`,
  `report-progress` and `create-decision-journal`, each with a `SKILL.md`
  whose frontmatter `name` equals the directory name, and every
  `reference/` or `templates/` path the five skills' documents name resolves
  to a file in the change.
- [x] Given each of the six scripts (`run_state.py`, `now.py`,
  `compact_hook.py`, `watch_pr.py`, `merge_state_file.py`,
  `render_progress.py`), when it is inspected, then it starts with
  `#!/usr/bin/env python3`, is tracked executable (`0755`), and imports only
  the standard library or a sibling script.
- [x] Given every command a skill's `SKILL.md` or `reference/*.md` tells the
  model to run one of those scripts with, then the `allowed-tools` of that
  same skill holds a `Bash(${CLAUDE_SKILL_DIR}/...)` rule whose prefix,
  with `*` spanning `/`, matches the command as written.
- [x] Given the repository root and the mise-declared Python, when
  `uv run pytest .claude/skills/orchestrate-work/tests
  .claude/skills/land-pr/tests .claude/skills/report-progress/tests` runs,
  then every test passes, and each of the six scripts has its own
  `tests/test_<script>.py` module from which pytest collects at least one
  test.
- [x] Given `compact_hook.py`, when its tests run, then they show that the
  session that claimed an open run is told that run's id; that any other
  session, a closed run, or a project with no runs gets no output and exit
  0; and that hook input that is not JSON gives no output and exit 0.
- [x] Given `orchestrate-work/reference/contributing.md`, when it is read,
  then it gives that test command and says no repository lane runs the
  tests until the skills move into the plugin.
- [x] Given `orchestrate-work/reference/glossary.md`, then it has an entry
  for each of: run, coordinator, tick, dispatch, brief, step, step report,
  result block, watch, compaction hook, gating hook, hand-over, involvement
  level, decision journal, journal PR, merge authority, parallelism budget
  and reporting cadence.
- [x] Given the change, when its diff is inspected, then neither
  `.claude/settings.json` changes nor a `.claude/settings.local.json` is
  added (the local file is untracked), and the
  set-up interview in `orchestrate-work/reference/set-up-interview.md` asks
  whether to install the compaction hook, names both settings files as
  destinations, and writes it only once the user confirms.
- [x] Given the coordinator's `SKILL.md`, when it is read, then it states
  that script calls in turns that did not invoke the skill prompt until the
  gating hook is installed.
- [x] Given each `ruff.toml` under the five skills, then it extends the root
  `pyproject.toml` and sets no `target-version`.
- [x] Given the five skills' files, when they are searched, then no line
  holds the token `cd` followed by whitespace after the start of a line,
  whitespace, a backtick, `;`, `&`, `|` or `(`; and no comment or docstring
  matches `\bPP-\d+\b`, `\bADR-?\d+\b` or `\b[Pp]hase \d+\b`.
- [x] Given the change, when `mise run check` and the bare `mise run` run
  from the repository root, then both exit 0.

## Open Questions

None.

## Dependencies

- Blocked by: none. PP-1097 and PP-1101 are merged prerequisites this change
  meets.
- Blocks: PP-1103 (the end-to-end trial), which is also blocked by
  PP-1098.
- Coordinates with: PP-1098. Its gating hook is needed for unprompted
  later-turn script calls outside auto mode, not for landing these skills.
  Whichever of the two merges second brings the coordinator's gating-hook
  statement and the glossary's gating hook entry into line with the hook as
  built.
- Baseline for: PP-1086 to PP-1094, the orchestration follow-ups that change
  these skills or the core skills they call. PP-1086 (the journal document
  type) will replace `create-decision-journal`'s ad hoc template, and
  PP-1093 (the merge helper for sync-state files) may replace
  `merge_state_file.py`.
- External: Claude Code's permission matcher expanding `${CLAUDE_SKILL_DIR}`
  (and its `../` form) in `allowed-tools`, and its `SessionStart` hook with
  matcher `compact`, at the plugin's floor of Claude Code v2.1.144; mise
  shims ahead of
  other Pythons on `PATH`; the `gh` CLI, which `watch_pr.py` calls.

## Assumptions

- A first version may land without an end-to-end run, because the skills are
  project skills that only their owner invokes, and the trial is tracked
  separately.

## Technical Notes

- The skills address one another's scripts through
  `${CLAUDE_SKILL_DIR}/../<sibling>/scripts/`, which the direct-call
  `allowed-tools` rules grant.

## Drafting Notes

- Read "tests run by hand" as the `uv run pytest` command that `CLAUDE.md`
  and the skills' contributing note give, run on the mise-declared Python.
- The compaction hook is unrelated to PP-1098's gating hook: it only tells
  the coordinating session which run to resume, and the set-up interview
  offers it rather than this change committing it.
- The follow-up trial is recorded as a draft item this item blocks, not as an
  acceptance criterion, so that "done" depends only on the change.
- On 2026-12-29 the user decided that the run's settings are
  coordinator-only: `run_state.py` refuses any `settings/…` change unless
  the call names the coordinator (`--as coordinator`), a step subagent
  writes only its own item's record and the events log, and every step
  brief says so. The coordinator keeps a copy of the settings outside the
  state file (`settings.lock.json`); a tick whose settings differ from it
  halts the run with `halt settings-changed <paths>`, and the coordinator
  tells the user. Settings changes the user makes go through the
  coordinator, which updates both.
- On 2026-12-29 the coordinator extended the user's decision on settings,
  within its intent that a step subagent cannot write the coordinator's
  run state: `run_state.py` refuses any change outside `items/` (the
  waits register, the journal fields, `coordinator_session_id`, the run
  id, the tick counts, the reporting time) unless the call names the
  coordinator, and `tick` and `claim` need `--as coordinator` too.
- On 2026-12-29 the user decided that the watch follows the required-check
  rule literally: only required checks block a merge, and when the base
  requires no check the watch waits for none, so merges on an unprotected
  branch do not wait for CI. A failing optional check is still reported
  once.

## References

- Design: `~/.local/share/accelerator/coordinator/skill-design/workflow-draft-v3.md`
  and its review guide, `skills-v1-review-guide.md`, in the same folder (the
  owner's local design notes, outside the repository)
- Related: PP-1097 (direct-call `allowed-tools` rules for local skill
  scripts), PP-1101 (local skill scripts on the mise-declared Python),
  PP-1098 (skill-script gating hook, on an unmerged branch, so not linked
  in the frontmatter), PP-1086 to PP-1094 (orchestration
  follow-ups), PP-1103 (end-to-end trial)
