---
type: "pr-description"
id: "363"
title: "[PP-1097] Grant the local skills' script commands in their allowed-tools"
date: "2026-12-28T23:01:57+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1097"
parent: "work-item:PP-1097"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/363"
pr_number: 363
tags: []
revision: "ffed95593e4e0f625909c7bf87738ab0d8100d52"
repository: "accelerator"
last_updated: "2026-12-28T23:09:40+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1097] Grant the local skills' script commands in their allowed-tools

## Summary

The local skills under `.claude/skills/` tell the model to run their own
scripts, but their `allowed-tools` named none of those commands. Outside
auto mode every call was denied in a headless run, or prompted in an
interactive one. Each affected skill now grants the exact interpreter and
path form its body gives, scoped to its `scripts/`, `bin/`, `tools/` or
`tests/` folder.

## Changes

- `explore-pr`: grants `Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/*)` and
  `Bash(node ${CLAUDE_SKILL_DIR}/scripts/*)`.
- The 22 `draw-*` notation skills (every `draw-*` skill except
  `draw-diagram`, which runs no script): grant
  `Bash(node ${CLAUDE_SKILL_DIR}/../diagram-kit/bin/*)` and
  `Bash(node ${CLAUDE_SKILL_DIR}/../diagram-kit/tools/*)`, matching the
  `node {kit}/…` commands they give.
- `diagram-kit`: grants `Bash(node ${CLAUDE_SKILL_DIR}/bin/*)`,
  `Bash(node ${CLAUDE_SKILL_DIR}/tools/*)` and
  `Bash(node --test "${CLAUDE_SKILL_DIR}/tests/*)`. The last rule leaves its
  quote open on purpose, so that the trailing `*` covers `.test.js"`. A
  one-line YAML comment above it says so, so that nobody takes it for a
  typo.
- Four invocations that could not run or be matched as written now use the
  same form as the other commands:
  - `explore-pr/SKILL.md` step 6: `{skill dir}/scripts/pass_bundle.py` was
    run directly, but the file is mode `0644`. It is now
    `python3 {skill dir}/scripts/pass_bundle.py`.
  - `explore-pr/reference/tests-pass-brief.md`: the same `pass_bundle.py`
    correction.
  - `explore-pr/SKILL.md`, reading notes back: the cwd-relative
    `scripts/profile_review.js` is now
    `node {skill dir}/scripts/profile_review.js`.
  - `diagram-kit/SKILL.md`: the cwd-relative `node tools/measure-fonts.js`
    is now `node ${CLAUDE_SKILL_DIR}/tools/measure-fonts.js`.
- `diagram-kit/vendor/README.md` gave the same cwd-relative font and test
  commands, and now gives them against the kit directory.
- `explore-pr/tests/test_documents.py`: the `SKILL.md` length ratchet goes
  from 360 to 363 lines, which is the growth from the two new rules and one
  rewrapped line.
- PP-1097's work item and its review, this PR's review, and the Linear
  sync baseline entry.

`clean-comments`, `raise-pr` and `draw-diagram` give no script command, so
they are unchanged.

## Context

Work item: `meta/work/PP-1097-local-skills-script-commands-missing-from-their-allowed.md`.
Related: PP-916 (a skill's grant lasts only for the query that invokes it),
PP-917 (exact-match versus wildcard rules), PP-129 (the permission lint,
which walks only `skills/` and checks only `!` commands, so it never saw
these bodies).

## Testing

- [x] Headless probes on Claude Code 2.1.341, each run as
  `claude -p "/<probe>" --permission-mode default --model haiku --output-format json`.
  Each probe was a throwaway project that copied the real skill's
  `allowed-tools` verbatim and put marker scripts at the same paths. Every
  probe returned an empty `permission_denials`, and every marker script
  appended its marker to a file:
  - `explore-pr` form: `python3 {skill dir}/scripts/marker.py` and
    `node {skill dir}/scripts/marker.js`.
  - `draw-*` form, with a sibling `diagram-kit`:
    `node {kit}/bin/diagram.js …` and `node {kit}/tools/check-page.js …`.
  - `diagram-kit` form: `node ${CLAUDE_SKILL_DIR}/tools/measure-fonts.js`
    and `node --test "${CLAUDE_SKILL_DIR}/tests/*.test.js"`.
- [x] Negative control: with its two script rules removed, the
  `explore-pr` probe denied both calls and no marker was written.
- [x] Traversal: under `Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/*)`, a
  command for `python3 <skill dir>/scripts/../../../../outside/evil.py` was
  denied and did not run, so a `..` path does not widen a folder rule.
- [x] Each `draw-*` rule string appears verbatim in 22 files. A search over
  `.claude/skills/*/SKILL.md` finds no other script command, no
  cwd-relative script path, and no script run without its interpreter.
- [x] `explore-pr` document tests: 39 passed. `diagram-kit` node tests: 393
  passed, 0 failed.
- [x] `mise run fix && mise run check` exits 0. No repository lint covers
  `.claude/skills/` frontmatter.

## Notes for Reviewers

- The grants cover only the query that invokes the skill. A script run
  after a later user reply, or after a background subagent completes, may
  still prompt. PP-916 tracks that limit for `accelerator` commands only;
  for local skill scripts it is not tracked.
- The commands in `explore-pr`'s reference briefs are run by subagents,
  which do not inherit the skill's `allowed-tools`, so they get no rule.
  The only brief change is the `pass_bundle.py` form, which could not run.
- The `draw-*` rules depend on `diagram-kit` staying a sibling directory
  with `bin/` and `tools/` folders.
- Review 1 (COMMENT) suggested naming each script so that `..` paths could
  not match. That was declined because the traversal probe above shows such
  paths are already refused. The `node --test` rule still admits extra
  arguments after the closing quote. That grant is kept because it is
  limited to the kit's maintenance command.
