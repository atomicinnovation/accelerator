---
name: report-progress
description: Show where an orchestration run stands — its flow state (moving,
  slow, halted or finished) and why, each open item's step, status, pull
  request and checks, what finished since the last report, the settled
  items, the deferred items, the items the run added and the waits
  register — rendered by script from the run's state file, optionally with
  an HTML board. Use when the user asks how an
  orchestration run is going, or when orchestrate-work reports on its
  cadence.
argument-hint: "[run-id] [--board]"
allowed-tools:
  - Bash(accelerator config *)
  - Bash(${CLAUDE_SKILL_DIR}/scripts/*)
  - Bash(${CLAUDE_SKILL_DIR}/../orchestrate-work/scripts/*)
---

# Report Progress

!`accelerator config context --skill report-progress --fail-safe`

**Orchestration state directory**: `.accelerator/state/orchestration`
**Renderer**: `${CLAUDE_SKILL_DIR}/scripts/render_progress.py`
**Run-state script**: `${CLAUDE_SKILL_DIR}/../orchestrate-work/scripts/run_state.py`
**Glossary**: `${CLAUDE_SKILL_DIR}/../orchestrate-work/reference/glossary.md`

**IMPORTANT**: Wherever `{renderer}`, `{run-state}` or `{run dir}` appears
below, substitute the resolved path.

The report is rendered by script from the state file, never written by
hand and never assembled by reading step reports, logs or diffs.

## Steps

1. **Find the run.** With a run id, the run directory is
   `.accelerator/state/orchestration/<run-id>`. Without one, list the runs
   with `{run-state} runs .accelerator/state/orchestration`; take the
   newest, or ask which when several are open.
2. **Render.**

   ```
   {renderer} {run dir}
   ```

   Add `--board {run dir}/board.html` when the user asked for the board.
   Add `--if-changed` only when called on a cadence; then an unchanged run
   prints nothing, and you report nothing.
3. **Relay the output as it is.** Do not reword, summarise or extend it.
   If the user asked for the board, give its path.

## Reading the summary

- The first line is the run's flow state: **moving**, **slow** with what is in
  trouble (`stuck` names an item that nothing in the run moves), **halted** with
  what holds it, or **finished**, which means that every item is settled or
  deferred, no step is left, and nothing is on hold or waits for the user's
  decision.
- `run needs you:` names a decision about the run itself.
- Then one line per open item: its step, status, pull request and checks,
  why it is on hold, what it needs from the user and what blocks it, followed
  by what it finished since the last report. An item that is on hold has a line
  even when it is settled or deferred.
- An item is named by its work-item ID, or by its record key while it has
  none.
- `settled:` lists items that landed or are done.
- `deferred:` lists items the user left to a future run.
- `added:` lists every item the run added, each with its status. One that is
  still open has its own line above as well.
- `waits:` lists each wait: what it waits for, who can unblock it, what
  the user can do now, and when it is expected.

The terms are defined in the glossary.

!`accelerator config instructions report-progress --fail-safe`
