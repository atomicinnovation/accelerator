---
type: "work-item"
id: "PP-1097"
external_id: "PP-1097"
aliases: ["draft-j3zfby"]
title: "Local Skills' Script Commands Missing From Their allowed-tools"
date: "2026-12-28T22:46:04+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "bug"
priority: "medium"
relates_to: ["work-item:PP-916", "work-item:PP-917", "work-item:PP-129"]
tags: ["permissions", "skills"]
last_updated: "2026-12-28T22:46:04+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1097: Local Skills' Script Commands Missing From Their allowed-tools

**Kind**: Bug
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

The repository's local skills under `.claude/skills/` tell the model to run
their own scripts, but their `allowed-tools` frontmatter has no rule for
those commands. Outside auto mode (the permission mode that approves calls
without asking) every such call stops: an interactive session prompts for
approval, and a headless `claude -p` run denies it ("This command requires
approval"). So `explore-pr`, `diagram-kit` and the `draw-*` notation skills (which
run the shared `diagram-kit` scripts) cannot run them even in the query
that invokes the skill, the only one a grant covers (see Assumptions).
Three `SKILL.md` bodies and one `explore-pr` reference brief also give a
command that cannot run or be matched as written, and those are corrected
alongside.

## Context

Headless probes (`claude -p --permission-mode default`, Claude Code
2.1.341) in a throwaway project established how a skill's `allowed-tools`
grants a script call:

- `Bash(${CLAUDE_SKILL_DIR}/scripts/*)` grants a script called directly;
- `Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/*)` grants one called through
  `python3`;
- `${CLAUDE_SKILL_DIR}` expands in the rule, and the
  `${CLAUDE_SKILL_DIR}/../<sibling skill>/` form also works;
- a skill with no entry for its script is denied.

A rule grants only the command form it spells: the interpreter prefix and
the path form must match what the body tells the model to run.

The permission lint from PP-129 walks only the plugin's `skills/` tree and
checks only `!` preprocessor commands, so it never saw these bodies. The
local skills are development tooling for this repository, not part of the
shipped plugin.

## Requirements

Reproduction (Claude Code 2.1.341):

1. In a project whose skill body runs `python3 ${CLAUDE_SKILL_DIR}/scripts/x.py`
   and whose `allowed-tools` lists only `Bash(accelerator config *)`, invoke
   the skill with `claude -p "/<skill>" --permission-mode default
   --output-format json`.
2. The call appears in the JSON result's `permission_denials` field and the
   script never runs.

Expected: in the query that invokes a local skill, the commands its body
gives run without approval. Actual: they are denied headless and prompt
interactively.

The `explore-pr` and `draw-*` bodies write the literal tokens `{skill dir}`
and `{kit}` in their commands, and name what each stands for once, on a line
the skill loader expands: `{skill dir}` is `${CLAUDE_SKILL_DIR}`, and `{kit}`
is `${CLAUDE_SKILL_DIR}/../diagram-kit`. The `diagram-kit` body writes
`${CLAUDE_SKILL_DIR}` inline. The affected command forms and the
rule each needs:

| Skill | Command form in the body | Rule |
|---|---|---|
| `explore-pr` | `python3 {skill dir}/scripts/<name>.py …` | `Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/*)` |
| `explore-pr` | `node {skill dir}/scripts/<name>.js …` | `Bash(node ${CLAUDE_SKILL_DIR}/scripts/*)` |
| the 22 `draw-*` notation skills (every `draw-*` skill except `draw-diagram`) | `node {kit}/bin/diagram.js …` | `Bash(node ${CLAUDE_SKILL_DIR}/../diagram-kit/bin/*)` |
| the 22 `draw-*` notation skills | `node {kit}/tools/check-page.js …` | `Bash(node ${CLAUDE_SKILL_DIR}/../diagram-kit/tools/*)` |
| `diagram-kit` | `node ${CLAUDE_SKILL_DIR}/bin/diagram.js …` | `Bash(node ${CLAUDE_SKILL_DIR}/bin/*)` |
| `diagram-kit` | `node ${CLAUDE_SKILL_DIR}/tools/<name>.js …` | `Bash(node ${CLAUDE_SKILL_DIR}/tools/*)` |
| `diagram-kit` | `node --test "${CLAUDE_SKILL_DIR}/tests/*.test.js"` | `Bash(node --test "${CLAUDE_SKILL_DIR}/tests/*)` |

The last rule's quote is deliberately left open: the trailing `*` covers the
rest of the quoted argument, `.test.js"`.

Forms that cannot run or be matched as written, and their corrections:

| Where | Before | After |
|---|---|---|
| `explore-pr/SKILL.md`, step 6 | `{skill dir}/scripts/pass_bundle.py …` (file is mode `0644`) | `python3 {skill dir}/scripts/pass_bundle.py …` |
| `explore-pr/SKILL.md`, reading notes back | run `scripts/profile_review.js` (cwd-relative, no interpreter) | `node {skill dir}/scripts/profile_review.js` |
| `explore-pr/reference/tests-pass-brief.md` | `{skill dir}/scripts/pass_bundle.py …` | `python3 {skill dir}/scripts/pass_bundle.py …` |
| `diagram-kit/SKILL.md`, working on the kit | `node tools/measure-fonts.js` (cwd-relative) | `node ${CLAUDE_SKILL_DIR}/tools/measure-fonts.js` |

`clean-comments`, `raise-pr` and `draw-diagram` give no command that runs a
script from a skill directory.

## Acceptance Criteria

- [ ] Each skill in the Requirements' first table holds, verbatim in its
  `allowed-tools`, the rule beside each of its command forms (a search for
  each `draw-*` rule string counts 22 files).
- [ ] A search of `.claude/skills/*/SKILL.md` for `{skill dir}/`, `{kit}/`
  and `${CLAUDE_SKILL_DIR}/` finds no command outside the first table that
  runs a script under `scripts/`, `bin/`, `tools/` or `tests/`.
- [ ] Every new entry is scoped to a `scripts/`, `bin/`, `tools/` or
  `tests/` folder, never to a whole skill directory.
- [ ] The body and brief changes are exactly the four in the Requirements'
  second table, each listed in the pull request.
- [ ] A search of `.claude/skills/*/SKILL.md` for script paths under
  `scripts/`, `bin/`, `tools/` or `tests/` ending `.py` or `.js` finds no
  command whose path lacks a `{skill dir}/`, `{kit}/` or
  `${CLAUDE_SKILL_DIR}/` prefix, or whose script lacks its `python3` or
  `node` interpreter.
- [ ] Given a throwaway probe project per case, each copying the real
  skill's `allowed-tools` verbatim, with marker scripts at the same paths
  relative to the skill directory (and a sibling `diagram-kit` directory for
  the `draw-*` case), and a body that gives the commands exactly as the
  first table's command-form column does, when each is invoked with
  `claude -p --permission-mode default --output-format json` on Claude Code
  2.1.341, then `permission_denials` is empty and each marker script has
  appended its marker (a fixed string) to a file in the probe project. The cases are: `explore-pr` (one `python3` and
  one `node` script under `scripts/`), one `draw-*` notation skill (one
  script each under the kit's `bin/` and `tools/`), and `diagram-kit` (one
  script under `tools/` and the quoted `node --test` form).
- [ ] `mise run fix && mise run check` exits 0.

## Open Questions

- None.

## Dependencies

- Blocked by: none
- Blocks: none
- External: the Claude Code permission matcher, whose rule semantics here
  were verified on 2.1.341 only, and headless `claude -p` access for the
  probes.
- Untracked: a grant that outlasts the invoking turn for local skill
  scripts; PP-916 covers only `accelerator` commands.

## Assumptions

- A skill's grant lasts only for the query that invokes it, so a script run
  in a later turn may still prompt. PP-916 tracks that limit for
  `accelerator` commands only; for local skill scripts it is untracked and
  out of scope here.
- Subagents spawned by `explore-pr` do not inherit the skill's
  `allowed-tools` (anthropics/claude-code #14714, #37730, cited in PP-916).
  The commands its reference briefs give are not part of a `SKILL.md` body
  and need no entry; only the `pass_bundle.py` form, which cannot run, is
  corrected there.
- Extending the permission lint to `.claude/skills/` is out of scope: the
  lint checks `!` commands only, and these bodies give fenced and inline
  commands.

## Technical Notes

- `diagram-kit`'s quoted `node --test` form puts a flag before the path and
  quotes it. A probe on 2.1.341 showed the rule with the open quote matching
  it, so the body keeps its form.

## Drafting Notes

- Treated the diagram kit's `node --test` command as in scope, since its
  body lists it among the commands to run.
- Limited the fix to `allowed-tools` rather than adding a project-level
  permission in `.claude/settings.json`, so the grant travels with each
  skill.

## References

- Related: PP-916 (a skill's grant lasts one query), PP-917 (exact-match
  versus wildcard rule semantics), PP-129 (the permission lint over
  `skills/`)
