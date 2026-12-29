---
type: "plan-validation"
id: "2026-12-29-PP-1098-allow-skill-scripts-through-a-project-settings-gate-validation"
title: "Validation Report: Allow Skill Scripts Through a Project-Settings PreToolUse Gate Implementation Plan"
date: "2026-12-29T15:32:30+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-29-PP-1098-allow-skill-scripts-through-a-project-settings-gate"
tags: ["permissions", "skills", "hooks"]
last_updated: "2026-12-29T15:32:30+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Allow Skill Scripts Through a Project-Settings PreToolUse Gate Implementation Plan

### Implementation Status

✓ Phase 0: Rebase onto PP-1097 - Fully implemented
✓ Phase 1: Probe whether the payload's `cwd` follows the Bash tool's `cd` - Fully implemented (it does)
✓ Phase 2: A gate that allows a `python3` skill script and is silent on malformed input - Fully implemented
✓ Phase 3: Allow a skill's own script run plainly - Fully implemented
✓ Phase 4: Refuse arguments that reach the project's `.claude/` - Fully implemented
✓ Phase 5: Close the routes by which arguments or pages steer code or writes - Fully implemented
✓ Phase 6: Register the gate, state the contributor rule, and probe it - Implemented; one manual check left for the user

### Automated Verification Results

✓ Gate tests pass: `uv run pytest -rs .claude/hooks/tests` (240 passed, none skipped)
✓ `mise run check` and the bare `mise run` exit 0 at `7f5f8d7c`, as the plan records; re-run after the rebase onto `main@origin`
✓ No `--chrome`, `--notations`, `--no-sandbox`, `--allow-file-access-from-files` or `--disable-web-security` remains in any local skill module outside its tests

### Code Review Findings

#### Matches Plan:

- `.claude/hooks/skill_script_gate.py` is one standard-library file, run as `python3 -I -S`, that reads only `CLAUDE_PROJECT_DIR` and takes no root argument
- It refuses every Requirement 3 character before splitting, judges the POSIX words, refuses an assignment prefix and a word starting with `=`, and picks the run form from the program word
- A script is allowed only when its real path is a direct child of a skill's `scripts/`, `bin/` or `tools/`, a regular file, and executable in the direct form
- Arguments are judged as whole words and as every value a script might split out of them, resolved non-strictly against the payload's `cwd`, and refused by file identity, by a `.claude` component (casefolded) or by a self-running basename
- Any unexpected error is silent unless `SKILL_SCRIPT_GATE_RAISE` is set; the gate never exits 2 and never returns `deny` or `ask`
- `.claude/settings.json` registers exactly one `PreToolUse` `Bash` hook with the planned command, `|| true` and `"timeout": 5`
- The root `CLAUDE.md` holds the contributor rule and the test command, pinned by `test_contributor_rule.py`
- Every local skill's `allowed-tools` is unchanged from PP-1097

#### Deviations from Plan:

- The probe projects ran outside the repository with `MISE_PYTHON_VERSION` and `MISE_NODE_VERSION` set to the `mise.toml` pins, so the hook and the scripts ran on the interpreters they get inside the repository
- In probe 4 `permission_denials` listed the subagent's refused call, which the work item expected only of main-thread calls

#### Potential Issues:

- One of five speed runs had a 95th percentile of 111.0 ms under a load average of about 30; the other four were 42.8 to 44.6 ms. Whether that meets the 100 ms criterion as worded is a reading for the user
- A nested workspace's `.claude` is refused by name only, so one reached through a symlink with another name escapes the check (open with the user)
- `smoke.js`'s version-swap probe serves the page from an `http://127.0.0.1` origin, which may not match the rule's "file-origin isolation" clause (open with the user)
- No lane runs the gate's tests until PP-1099; this is a recorded residual risk

### Manual Testing Required:

1. Interactive session:
  - [ ] In an interactive session in this repository, a later turn of `explore-pr` runs `python3 ${CLAUDE_SKILL_DIR}/scripts/…` without a prompt

### Recommendations:

- Settle the two open points and the speed reading with the user before closing PP-1098
- Run `uv run pytest -rs .claude/hooks/tests` by hand before every commit that touches the gate
