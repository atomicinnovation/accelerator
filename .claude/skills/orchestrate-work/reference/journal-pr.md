# The journal workspace and the journal PR

Terms are defined in `glossary.md`. The decision journal is committed
through one dedicated journal PR per run. Only the journal PR touches the
journal, so item PRs never conflict on it: no item workspace, step
subagent or item PR ever writes the journal.

## State

The `journal` object in the state file, written by the coordinator alone
with `run_state.py set <run dir> journal/<field> <value> --as coordinator`:

| Field | Holds |
|---|---|
| `journal/path` | the journal file's path, relative to the repository root |
| `journal/workspace` | the journal workspace's absolute path |
| `journal/branch` | the journal PR's branch |
| `journal/pr` | the open journal PR's number, or `null` between PRs |
| `journal/opened_at` | when the open journal PR was opened |
| `journal/last_merged_at` | when a journal PR last merged |
| `journal/unpublished` | `true` when entries are committed but not pushed |

Settings, agreed at set-up:

| Setting | Default | Meaning |
|---|---|---|
| `settings/journal/rollover_after_hours` | `48` | how old a run must be before its journal PR rolls over |
| `settings/journal/rollover_every_hours` | `24` | how often it then rolls over |

So, by default, a run older than two days merges its journal PR once a
day and opens a fresh one, continuing the same journal file.
`run_state.py tick` prints `journal-rollover` when one is due.

## Opening the run's journal

1. Create the journal workspace: an isolated workspace from the latest
   default branch (fetch first), through the session's VCS, beside the main
   checkout, named `<run-id>-journal`. Never an item workspace. Copy the
   local files the project needs into it, keeping their permissions.
2. Create the journal there with `/create-decision-journal`, giving it the
   run id, the scope and the journal workspace.
3. Name the branch `<run-id>-journal` at the commit that adds the journal.
4. Record `journal/path`, `journal/workspace` and `journal/branch`, and set
   `journal/unpublished` to `true`.
5. Publish it (below); the first publication opens the journal PR as a
   draft.

## Each entry

Append the entry with `/create-decision-journal` in the journal
workspace. It commits the entry locally at once. Set `journal/unpublished`
to `true`. Do not push for each entry.

## At each report

If `journal/unpublished` is `true`, dispatch the "Publishing the journal"
brief (`briefs.md`): it pushes the journal branch by name, opens the draft
journal PR if there is none, and runs `/describe-pr` for it. Record the
number in `journal/pr` and `journal/opened_at`, and set
`journal/unpublished` to `false`.

## Merging the journal PR

The journal PR merges when the run finishes, at a hand-over, and at each
`journal-rollover`. It follows the same rules as any other PR: merge
authority, the required checks, and any approval the involvement level
calls for.

1. Publish any unpublished entries, with "ready for review" in the brief,
   so the subagent marks the draft ready and refreshes the description
   through `/describe-pr`.
2. Run the watch on the journal PR, built as for an item (SKILL.md, section 5)
   from `journal/pr`, with no options but `--subject run`, without `--run`,
   since no item's record decides this merge, and with `--merge` only under
   merge authority; without it, ask the user to merge and add a wait with the
   user as unblocker.
3. When it merges, set `journal/last_merged_at` to the time from
   `now.py`, `journal/pr` to `null`, and bring the journal workspace onto
   the latest default branch with a fresh `<run-id>-journal-<n>` branch,
   recorded in `journal/branch`. The next publication opens the next
   journal PR, for the same journal file.

When the watch ends with failing checks, a refused merge, requested changes or a
base that moved, dispatch the brief "Repairing the journal PR" (`briefs.md`),
and then start the watch again. The journal PR is no item: a landing stage would
write a record for it, and the run could not finish.
