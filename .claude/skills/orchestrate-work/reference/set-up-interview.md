# The set-up interview

Terms are defined in `glossary.md`. Talk, do not prompt: for each topic
give a sentence of context, the options with their trade-offs, your
recommendation, and invite discussion. Group related topics into one
message where the user can answer them together. Never use a
discrete-option prompt tool.

Before the first message, read what the project already says, so you ask
only what it leaves open:

- CLAUDE.md and the project documentation it points to: the definition of
  done, build, test and check commands, commit and PR rules, attribution
  rules, forbidden actions.
- The skill-specific context above (this skill's customisation), and the
  same for `land-pr` (`accelerator config context --skill land-pr
  --fail-safe`): transient failures, merge method, rate limits, local files
  to copy into item workspaces.

## Topics

1. **Scope** — what the run covers (see `scheduling.md`). Settle it first;
   the rest depends on its size and risk.
2. **Involvement level** — recommend one from the scope's risk and the
   user's availability, and say which items, if any, deserve a different
   level. See `involvement-levels.md`.
3. **PR review** — whether the user wants a review deck and a review of
   each pull request before it merges. Recommend yes for cross-cutting or
   risky scopes.
4. **Merge authority** — may the coordinator merge once checks pass and
   any required approval is given? Name the merge method the project uses.
   Only required checks hold a merge: if the base branch requires none,
   say that merges will not wait for CI, and ask whether the user wants
   the branch protected first.
5. **Tick cadence** — how often the run ticks when nothing else wakes it.
   The recurring prompt is always `/orchestrate-work tick <run-id>`, so each
   tick re-invokes the skill and its script permissions apply. Set it up
   with whatever recurring-prompt facility the session offers. Say that
   other turns (the user's messages, notifications) run the scripts
   without prompting only once the project's gating hook is installed, and
   with the usual prompts otherwise.
6. **Reporting cadence** — how often to report (every tick, on change, or
   at fixed times), quiet hours, time zone, whether to notify and through
   what, and whether to keep a board.
7. **Parallelism budget** — how many items may run at once; any token or
   CI budget, and any external rate limit the documentation states.
8. **Hard limits** — propose the list from CLAUDE.md, configuration and
   the actions an unattended run must never take without the user (pushes
   to the default branch, force-pushes to shared branches, releases,
   deployments, approvals, merges without merge authority). Ask the user to
   add to it.
9. **Journal PR rollover** — the journal is committed through one journal
   PR per run, merged at the end and at each hand-over. Propose the
   default for long runs (once a run is two days old, merge it daily and
   open a fresh one) and ask whether it suits.
10. **Compaction hook** — offer to install the project hook that resumes
   this run on its own after a compaction. It acts only in the session
   that coordinates an open run and prints nothing anywhere else. Install
   it only once the user confirms, in the project's local settings
   (`.claude/settings.local.json`), or the shared settings if the team
   wants it. The entry is:

   ```json
   {
     "hooks": {
       "SessionStart": [
         {
           "matcher": "compact",
           "hooks": [
             {
               "type": "command",
               "command": "\"$CLAUDE_PROJECT_DIR\"/.claude/skills/orchestrate-work/scripts/compact_hook.py"
             }
           ]
         }
       ]
     }
   }
   ```

   Merge it into any existing `hooks` object; never replace one. The hook
   runs from the project directory and needs the mise shims on `PATH`, so
   that `python3` resolves to the mise-declared Python. Without
   the hook, the user resumes after a compaction with `/orchestrate-work
   resume <run-id>`.
11. **Hand-over weight** — the defaults (hand over at a weight of 40; each
    discussion round weighs 5 ticks) and whether they suit.
12. **Local files** — the untracked local configuration every item workspace
   needs, with its permissions.

## Recording the answers

- Write each setting with `run_state.py set <run dir> settings/<name>
  <value> --as coordinator`; the script refuses a setting without
  `--as coordinator` and copies each one to the settings copy:
  `scope`, `involvement` (`{"run": n, "items": {"<key>": n}}`, by record key),
  `pr_review` (`true` or `false`), `merge_authority` (`true` or `false`),
  `merge_method` (`"merge"`, `"squash"` or `"rebase"`), `reporting`
  (`{"cadence": "<every tick | on change | HH:MM,...>", "quiet_hours":
  "<HH:MM-HH:MM>", "time_zone": "<zone>", "notify": "<how, or none>",
  "board": true}`), `parallelism` (`{"items": n}`, with any other budget
  as further keys), `hard_limits` (a list of strings), `local_files` (a
  list of paths), and
  `journal/rollover_after_hours` and `journal/rollover_every_hours` when
  they differ from the defaults, and `handover/ticks` and
  `handover/discussion_weight` likewise.
- Write one decision-journal entry per topic the user decided, with the
  options you offered and the reason given.
- Read the settings back once with `run_state.py get <run dir> settings`
  and show them to the user in a short list before the first dispatch.
