---
type: "work-item"
id: "PP-1101"
external_id: "PP-1101"
aliases: ["draft-m4sm9b"]
title: "Run Local Skill Scripts on the mise-Declared Python"
date: "2026-12-29T10:11:04+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "medium"
relates_to: ["work-item:PP-1097"]
tags: ["skills", "python", "mise"]
last_updated: "2026-12-29T10:11:04+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1101: Run Local Skill Scripts on the mise-Declared Python

**Kind**: Task
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Write down, and pin with tests, the rule that makes every Python script under
`.claude/` run on the Python `mise.toml` declares (`python = "3.14.4"`): run
it as `python3 <path>`, or directly through a `#!/usr/bin/env python3`
shebang, from a working directory inside the repository. The mise shim picks
the interpreter by working directory, so that is what selects 3.14.4. There is
no older-Python floor (no "system Python 3.9" minimum version) to keep.

## Context

- Toby Clemson (the repository's owner) decided on 2026-12-29 that `.claude/`
  scripts target the mise-declared Python, because every contributor has run
  `mise install`, and that the shim's folder-based selection is correct:
  wrappers that ignore the working directory (`mise exec`, `uv run`) are not
  wanted for invoking skill scripts. `uv run` stays the way to run the
  skills' tests.
- `which -a python3` gives the mise shim, then Homebrew 3.15, then
  `/usr/bin/python3` 3.9.6. On Claude Code 2.1.341, a headless probe whose
  shell had moved outside the repository ran
  `python3 ${CLAUDE_SKILL_DIR}/scripts/ver.py` on Homebrew 3.15.0; the same
  command from inside the repository ran 3.14.4.
- On `main`, `explore-pr` is the only local skill with Python. Its
  `allowed-tools` holds `Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/*)` (added by
  PP-1097; `{skill dir}` in its documents means `${CLAUDE_SKILL_DIR}`). Its
  `ruff.toml` extends the root `pyproject.toml`, whose ruff `target-version`
  is `py314`. Its workspace lives under `.accelerator/tmp`, inside the
  repository. Its `SKILL.md` is held to 363 lines by
  `test_the_skill_stays_short_enough_to_load_whole`.
- Two unmerged pieces of work still assume a 3.9 floor: the orchestration
  skills (`land-pr`, `orchestrate-work`, `report-progress`, with
  `target-version = "py39"`) and the PP-1098 skill-script gate (a 3.9 test
  interpreter and a `python3 -I -S` hook). The author of this task reports the
  changes each needs to the coordinator of those streams; they are not changed
  here.

## Requirements

- The root `CLAUDE.md` "Conventions and gotchas" section gains one bullet
  that states: `.claude/` Python runs on the mise-declared Python; it is run
  as `python3 <path>`, or directly through its `#!/usr/bin/env python3`
  shebang, in whichever form the skill's `allowed-tools` rule names; it runs
  from a working directory inside the repository; there is no older-Python
  floor; and no `.claude/` `ruff.toml` sets a `target-version` below the root
  `pyproject.toml`'s.
- `explore-pr`'s `SKILL.md` tells the model to run every script from a working
  directory inside the repository, within its 363-line cap.
- `explore-pr`'s document tests enforce two things over `SKILL.md` and
  `reference/*.md`:
  - every `{skill dir}/scripts/*.py` command is written
    `python3 {skill dir}/scripts/…`, the one form its `allowed-tools` rule
    grants (a shebang-style command would need a different rule), which also
    sends it through the mise shim;
  - no line, in prose, an inline code span or a fenced block, runs `cd`
    (the token `cd` followed by whitespace, at the start of a line or after
    whitespace, a backtick, `;`, `&`, `|` or `(`), so no document moves the
    working directory at all.
- Record in the pull request description a headless probe confirming that the
  `python3` rule is granted and runs 3.14.4 end to end on the current Claude
  Code.

## Acceptance Criteria

- [ ] Given the root `CLAUDE.md`, when a contributor reads "Conventions and
  gotchas", then one bullet states each of: the mise-declared Python; the
  `python3 <path>` and shebang forms, matched to `allowed-tools`; a working
  directory inside the repository; no older-Python floor; no `.claude/`
  `ruff.toml` `target-version` below the root `pyproject.toml`'s.
- [ ] Given `explore-pr/SKILL.md`, then it contains "Run every script from a
  working directory inside the repository" and is at most 363 lines.
- [ ] Given a committed `explore-pr` document with a `{skill dir}/scripts/*.py`
  command not preceded by `python3 `, or with a `cd` on any line (for example
  `cd /tmp && python3 {skill dir}/scripts/x.py`, or a standalone `cd /tmp`
  step), when `uv run pytest .claude/skills/explore-pr/tests` runs from the
  repository root, then it fails; on the committed documents it passes, and
  `uv run python -V` there prints 3.14.4.
- [ ] Given every `ruff.toml` under `.claude/` (a one-off check), then none
  sets a `target-version` below the root `pyproject.toml`'s (`py314`).
- [ ] Given a throwaway project whose `mise.toml` pins `python = "3.14.4"`, with
  a probe skill whose `allowed-tools` is
  `Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/*)` and whose body runs
  `python3 ${CLAUDE_SKILL_DIR}/scripts/ver.py` (printing `sys.version`), when
  `claude -p "/<probe>" --permission-mode default --output-format json` runs
  from the project root, then `permission_denials` is empty and the result
  contains `3.14.4`. The run and its Claude Code version are recorded in the
  pull request description.
- [ ] `mise run check` exits 0.

## Open Questions

- None.

## Dependencies

- Blocked by: none.
- Coordinates with: PP-1098 must drop its 3.9 test interpreter and py39 target before it
  merges, or it reintroduces the floor this task rules out. Whichever merges
  second adapts to the other.
- Untracked: the orchestration skills (unmerged, no work item on `main`) must
  drop their `target-version = "py39"` and the 3.9 line in their
  contributing notes.
- External: mise installed and activated with its shims ahead of other
  Pythons on `PATH`; the Claude Code permission matcher (verified on
  2.1.341) and headless `claude -p` for the probe.

## Assumptions

- A session started outside the repository is out of contract. A working
  directory that moves during a session is in scope: the `SKILL.md`
  instruction and the no-`cd` test exist to stop it.

## Drafting Notes

- Node scripts (`diagram-kit`, `draw-*`) are out of scope: the decision covers
  Python, though mise also pins `node = "22.23.4"` and the same folder-based
  shim applies. No follow-up item exists for a Node rule.

## References

- Related: PP-1097 (added the `python3 ${CLAUDE_SKILL_DIR}/scripts/*` rule
  this task's tests pin)
- Related: PP-1098 (skill-script gate, unmerged, still planning a 3.9 floor)
