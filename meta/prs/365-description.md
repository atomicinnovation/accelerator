---
type: "pr-description"
id: "365"
title: "[PP-1101] Run explore-pr's scripts on the mise-declared Python"
date: "2026-12-29T10:18:19+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1101"
parent: "work-item:PP-1101"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/365"
pr_number: 365
tags: []
revision: "ed6bc89a52c3e0f52a8333aeda89e178515b5668"
repository: "accelerator"
last_updated: "2026-12-29T10:55:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1101] Run explore-pr's scripts on the mise-declared Python

## Summary

Python scripts under `.claude/` run on the Python `mise.toml` declares
(`python = "3.14.4"`). There is no "system Python 3.9" floor. The mise shim
chooses the interpreter by working directory, so the same `python3` command
gets another Python when it runs outside the repository. This PR writes the
rule down where skill authors and the model read it, and adds `explore-pr`
document tests that pin it.

## Changes

- **`CLAUDE.md`**: a new "Conventions and gotchas" bullet. A `.claude/` script
  runs as `python3 <path>`, or directly through its `#!/usr/bin/env python3`
  shebang, in whichever form the skill's `allowed-tools` rule names. It runs
  from a working directory inside the repository, and no skill document runs
  `cd` at all, since a `cd` persists for later commands. The bullet names the
  test command, `uv run pytest .claude/skills/<skill>/tests`. There is no older-Python floor, and a `.claude/` `ruff.toml`
  never sets a `target-version` below the root `pyproject.toml`'s.
- **`explore-pr/SKILL.md`**: tells the model to "Run every script from a
  working directory inside the repository", and so does each pass brief that
  runs a script. Bundled files are named as "the skill's bundled
  `scripts/build.py`" rather than as a `{skill dir}/scripts/build.py` path,
  which reads like a command without `python3`. `SKILL.md` stays at its
  363-line cap.
- **`explore-pr/tests/test_documents.py`**: tests run over `SKILL.md` and
  `reference/*.md`.
  - Every `{skill dir}/scripts/*.py` or `${CLAUDE_SKILL_DIR}/scripts/*.py`
    command, read from the start of its line or code span, is exactly
    `python3 {skill dir}/scripts/…`, the form `Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/*)`
    grants.
  - No line runs `cd`: inline, chained (`cd /tmp && …`, `true;cd /tmp`), in a
    subshell, or bare.
  - `SKILL.md` grants the rule in `allowed-tools` and states the
    working-directory rule, as does every brief that runs a script.
  - Fixture tests show that the two helpers catch a bare script path and both
    `cd` shapes.
- **`meta/`**: work item PP-1101, its review (COMMENT after one revision), and
  the Linear sync state that gave it its key (one entry added, none changed or
  lost).

## Context

- Work item: `meta/work/PP-1101-run-local-skill-scripts-on-the-mise-declared-python.md`.
- On `main`, `explore-pr` is the only local skill with Python. Its
  `ruff.toml` already extends the root `pyproject.toml`, which targets
  `py314`, so no `target-version` changes.
- The user rejected wrappers that ignore the working directory (`mise exec`,
  `mise -C <dir> exec`, `uv run`) as the way to invoke skill scripts.
  `mise -C` also moves the child's real working directory to `<dir>`, and
  `export_definitions.py` finds the repository through `Path.cwd()`.

## Testing

- [x] `uv run pytest .claude/skills/explore-pr/tests` from the repository
  root: 922 passed on Python 3.14.4. The new command-form and directory tests
  failed before the `SKILL.md` change.
- [x] `mise run fix && mise run check` exit 0.
- [x] The tests that read `CLAUDE.md`,
  `mise run test:unit:tasks --filter "registration_docs or ask_and_report_checks"`:
  132 passed.
- [x] Headless probe on Claude Code 2.1.341. A throwaway project's `mise.toml`
  pinned `python = "3.14.4"`. Its probe skill had `allowed-tools`
  `Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/*)` and ran
  `python3 ${CLAUDE_SKILL_DIR}/scripts/ver.py`. Running
  `claude -p "/probein" --permission-mode default --model haiku --output-format json`
  from the project root gave `permission_denials: []`
  and `VERSION 3.14.4`.
- [x] Control probe: same rule and command, but the shell first `cd`'d to a
  directory outside the project. The command was granted, but it printed
  Homebrew `3.15.0`. That is the failure the rule prevents.

## Notes for Reviewers

- Node scripts (`diagram-kit`, `draw-*`) are out of scope. mise pins
  `node = "22.23.4"` too, but outside the repository the node shim errors
  ("No version is set for shim: node") rather than quietly picking another
  version.
- Unmerged work still assumes a 3.9 floor: the orchestration skills (`py39`
  ruff targets) and the PP-1098 gate (a 3.9 test interpreter). Those changes
  are reported to their own streams, not made here.
