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
- **One definition of what a record means.** `scripts/item_status.py` says what
  an item's record means for the run: settled, deferred, closed, waited for,
  approved, or overtaken by its deferral. `run_state.py`, `recovery.py`,
  `approval.py` and `retest.py` import it, and so do `watch_pr.py` of `/land-pr`
  and `render_progress.py` of `/report-progress`, each from its own location.
  Never keep a second set of statuses.
- **A rule about the record belongs in a script.** `run_state.py tick`,
  `continue`, `landed` and `recover`, and `retest.py`, decide what a record
  allows, in one write each, and their tests cover every status. The documents
  say when to run them.
- **What must hold for every record is tested over every record.**
  `tests/test_record_invariants.py` builds each combination of status, step,
  hold, question, wait, approval and base. Add a new field or status there
  first. These always hold:
  1. After a restart, a step that was running gets an agent, unless the deferral
     of its item overtakes it. No item gets two.
  2. Every open item has something that moves it: an agent or a watch, a line
     from `tick` or `recover`, a wait, a question, or a dependency that can
     still land.
  3. No watch starts or goes on while the item is on hold, a decision about it
     is open, an approval is due, or its next step is another one. No watch
     merges a head that is not the approved commit, where one is required:
     `test_watch_pr.py` tests that, since no record holds the head.
  4. A wait or a question ends with its cause: each is recorded in one place,
     and what ends it removes that record. A new approval removes the
     `lapsed_approval` that its question was about. An item that continues loses
     its `merge_as_it_stands`.
  5. The report says `moving` only when something moves, and `finished` only
     when nothing is left to do.
  6. Who withdraws an approval never does so in vain: the watch merges only while
     it holds the record's lock, so the withdrawal comes before its last reading
     or after GitHub has answered.

  The first, second, third and fifth are tested there. The fourth depends on
  what the user did, which no record shows: the documents state it. The sixth
  has tests in `test_watch_pr.py` and `test_withdrawal_during_a_merge.py`.
  `test_record_invariants.py` leaves out `split_off` and `proposals`, which have
  tests of their own, and items that depend on each other in a circle, which the
  agreed graph rules out.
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
  uv run --frozen pytest .claude/skills/orchestrate-work/tests .claude/skills/land-pr/tests .claude/skills/report-progress/tests
  uv run --frozen pytest .claude/skills/report-progress/tests
  ```

  The second command is needed too: only on its own does it show that
  `render_progress.py` finds the shared module by itself. In the first, the
  other suites have already put its folder on the path.

  The gap closes when these skills move into the plugin, whose test lanes
  should then cover them.
