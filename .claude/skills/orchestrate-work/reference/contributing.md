# Contributing to these skills

- **Permission rules match the command as the body runs it.** An
  `allowed-tools` rule grants only the exact command form a SKILL.md body
  tells the model to run. A body that runs `${CLAUDE_SKILL_DIR}/scripts/now.py`
  directly is covered by `Bash(${CLAUDE_SKILL_DIR}/scripts/*)`; a body that
  runs `python3 ${CLAUDE_SKILL_DIR}/scripts/now.py` is not. Keep the scripts
  executable and call them directly. The `${CLAUDE_SKILL_DIR}/../<sibling>/`
  form grants a sibling skill's scripts the same way.
- **A skill script never passes its arguments to a shell.** No
  `shell=True`, no `os.system`, no `eval` or `exec`, and no command built as
  a string: every subprocess takes a list of arguments. A gating hook
  allows these scripts in every turn, which makes each one a trusted entry
  point. A script that let its arguments reach a shell would let anything
  through that gate. Validate arguments that reach another program (a pull
  request number, an `OWNER/NAME`) so they cannot be read as its options.
- **One vocabulary.** Use the terms in `glossary.md`; add a term there
  before using it anywhere else.
- **One definition of a run item status.** `scripts/item_status.py` says what
  a status means for the run: settled, deferred or closed. `run_state.py` and
  `report-progress`'s `render_progress.py` both import it, the second from its
  own location. Never keep a second set of statuses.
- **Scripts** are Python standard library, written test-first, and run on
  the mise-declared Python, through the mise shim, from a cwd inside the
  repository. No skill document runs `cd`. Keep each script's shebang
  (`#!/usr/bin/env python3`) and call it directly, so the direct-call
  `allowed-tools` rule matches.
- **Run the tests by hand before every commit that touches a script or a
  document of these skills.** Some tests check the documents. No repository
  test lane covers skills under `.claude/skills/`; CI runs only ruff over
  them. From the repository root:

  ```
  uv run pytest .claude/skills/orchestrate-work/tests .claude/skills/land-pr/tests .claude/skills/report-progress/tests
  uv run pytest .claude/skills/report-progress/tests
  ```

  The second command is needed too: only on its own does it show that
  `render_progress.py` finds the shared module by itself. In the first, the
  other suites have already put its folder on the path.

  The gap closes when these skills move into the plugin, whose test lanes
  should then cover them.
