---
type: "work-item"
id: "PP-1099"
external_id: "PP-1099"
aliases: ["draft-hc80jz"]
title: "Ship the Skill Script Gate as a Plugin Hook"
date: "2026-12-28T23:37:33+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "story"
priority: "medium"
blocked_by: ["work-item:PP-1098"]
relates_to: ["work-item:PP-916", "work-item:PP-1087", "work-item:PP-1088", "work-item:PP-1089", "work-item:PP-1090", "work-item:PP-1091"]
tags: ["permissions", "skills", "hooks"]
last_updated: "2026-12-28T23:37:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1099: Ship the Skill Script Gate as a Plugin Hook

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

As an Accelerator user running a multi-turn or delegating plugin skill, such
as the orchestration skills once they move into the plugin, I want the
plugin's own bundled skill scripts to run without a permission prompt in every
turn and every subagent. Then a long-running coordinator does not stall on, or
get denied, its own scripts after its first turn.

The gate ships as a plugin `PreToolUse` hook in `hooks/hooks.json`, built as a
`cli/` sub-binary. It gates `${CLAUDE_PLUGIN_ROOT}/skills/<skill>/scripts/`
with the same rules as the project-settings gate.

## Context

The project-settings gate (PP-1098) covers only this repository's local
skills in `.claude/skills/`. The orchestration skills are planned to move into
the plugin, where a skill's `allowed-tools` grant still lapses after the
invoking turn. Plugins cannot ship `permissions.allow`. The 2026-12-28
grant-scope research found that a plugin `hooks/hooks.json` `PreToolUse` gate
(probe c8) is the only distributable option that lasts for the whole session.
It covered a later turn, a subagent and `--resume`.

The plugin already dispatches its hooks through `bin/accelerator` into `cli/`
sub-binaries, for example `vcs guard` and `research guard`. Earlier, 0169
limited the plugin's PreToolUse hooks to deny or warn, so returning `allow`
from the plugin reverses that stance.

## Requirements

- A `PreToolUse` hook with matcher `Bash` in `hooks/hooks.json` dispatches
  through `${CLAUDE_PLUGIN_ROOT}/bin/accelerator` to a `cli/` sub-binary. The
  sub-binary is registered per the checklist in `tasks/README.md`.
- It applies the project gate's rules unchanged, rooted at
  `${CLAUDE_PLUGIN_ROOT}/skills`:
  - a single plain command;
  - a real path that is a direct child of `<skill>/scripts/`;
  - the same interpreter forms;
  - silence, with exit 0, for everything else, including malformed input.
- User `deny` and `ask` rules still take precedence.
- The decision to return `allow` from a plugin hook is recorded in an ADR
  that supersedes or amends 0169's stance.

## Acceptance Criteria

- [ ] Given the plugin is loaded, when a plugin skill's script runs in a later
  turn (`claude -p --resume`) and in a subagent, then it runs with no prompt
  and its marker is written.
- [ ] Given hostile commands of the kinds the project gate's tests cover, when
  they are run, then none is allowed.
- [ ] Given a user `deny` rule for a plugin skill script, when the gate allows
  that script, then the call is denied.

## Open Questions

- Is the plugin gate limited to `scripts/`, or does it also cover `bin/` and
  `tools/`, as the project gate does?
- Does the plugin gate replace the project gate, or do both stay?

## Dependencies

- Blocked by: PP-1098 (the project-settings gate and its rules).
- Blocked by: the move of the orchestration skills into the plugin.

## Assumptions

## Technical Notes

- Research reference `hooks.json` entry:
  `"${CLAUDE_PLUGIN_ROOT}/bin/accelerator" hook skill-script-grant`.
- `${CLAUDE_PLUGIN_ROOT}` expands in a hook's `command`, but it is not present
  in the environment of Bash tool commands.

## Drafting Notes

- Created as a draft follow-up only. It is not stress-tested, reviewed or
  planned.
- Linked to PP-1087 to PP-1091, the non-interactive, delegated and
  per-phase items, which describe skills that run long or unattended.
  They are the ones that would hit the lapsed grant. The links do not
  imply a dependency.

## References

- Research: `~/.local/share/accelerator/coordinator/skill-design/grant-scope-research.md`
- Related: PP-1098, PP-916, PP-1087, PP-1088, PP-1089, PP-1090, PP-1091
