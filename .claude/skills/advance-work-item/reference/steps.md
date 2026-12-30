# The work-item pipeline

Terms are defined in `../../orchestrate-work/reference/glossary.md`. Each
row is one step; one subagent runs exactly one step. "Done" for the
pipeline means the project's definition of done, as CLAUDE.md and its
documentation state it.

| # | Step | Skill | Done when | Next |
|---|---|---|---|---|
| W1 | Create | `/create-work-item` | The item exists, with criteria and dependencies. | `W1.1` when the new ID is a draft ID, otherwise the next step in the step plan |
| W1.1 | Sync draft | `/sync-work-items` | The item has its tracker key. Only for an item with a draft ID. | next in plan |
| W2 | Refine | `/refine-work-item` | The item is a size that finishes in reasonable time; children or a follow-up exist where it was split. | next in plan |
| W3 | Stress-test item | `/stress-test-work-item` | The stress test ran to its end and its agreed changes are applied. | W4 |
| W4 | Review item | `/review-work-item` | The verdict is `COMMENT` or `APPROVE`; the work-item status is `ready`. | W5 |
| W5 | Research | `/research-codebase` | A research document for the item exists. | W6 |
| W6 | Plan | `/create-plan` | A plan exists, with phases and success criteria. | W7 or W8 |
| W7 | Stress-test plan | `/stress-test-plan` | The stress test ran to its end and its agreed changes are applied. | W8 |
| W8 | Review plan | `/review-plan` | The verdict is `COMMENT` or `APPROVE`. | W9.1 |
| W9.n | Implement phase n | `/implement-plan` | Phase n is implemented, its checks pass, its boxes are ticked and it is committed. | W9.n+1 or W10 |
| W10 | Validate | `/validate-plan` | A validation report exists and finds no unmet criterion but one that a follow-up item verifies, or the gaps are fixed. | W11 |
| W11 | Close criteria | `/update-work-item` | Every met criterion is ticked; the work-item status is `done` only when all are met. | W12 |
| W12 | Land | `/land-pr` | — (the coordinator dispatches it, not this skill) | — |
| W13 | Sync | `/sync-work-items` | The item matches the tracker. | W14 |
| W14 | Clean up | — | The item workspace is removed, unless later evidence cites it. | none |

## Step by step

**W1 Create.** Only when the item does not exist. Take the title, kind, summary
and dependencies from the brief and run `/create-work-item`. Where
`work.id_pattern` is `{tracker}`, decline its offer to push: `W1.1` does that.
Commit the new file, and name no branch yet. Record the ID with `run_state.py
set <run dir> items/<key>/work_item <ID>`. When the next step is not `W1.1` and
the waits register holds a wait for this item, end `blocked` instead of `ready`,
as at `W1.1`.

**W1.1 Sync draft.** Only for an item whose ID starts `draft-`, whatever its
work-item status. Nothing is named after the item, and it has no branch,
until this step has its tracker key. An interrupted `W1.1` that is resumed runs
to its end, even when the ID is already a tracker key.

1. If the item is already in this workspace under its tracker key, with the
   draft ID in its `aliases`, an earlier attempt was interrupted after the
   promotion: go to step 3. Otherwise, if the brief gives an item file, copy it
   unchanged to the `drafts/` folder of the work items directory in the item
   workspace, and commit it. It is the item's first commit.
2. Run `/sync-work-items --target <draft ID>`. Never run it without the target:
   it would promote every draft in the workspace.
3. Once it reports the draft `promoted` or `already-promoted`, or `resumed`,
   which completes a promotion that an earlier run left unfinished, record the
   tracker key (for `resumed`, the `<new>` of its `<old>-><new>`) with
   `run_state.py set <run dir> items/<key>/work_item <tracker key>`. Commit the
   promotion: the move of the file, the references it rewrote and the tracker's
   sync record. Then, as the last act, name the branch at that commit `<tracker
   key>-<short kebab-case slug of the title>`, which `/raise-pr` adopts at `L1`.
4. When you record the result, the next step is the record's `after_sync` when
   it has one, in place of the next one in the plan. The status is `blocked`
   instead of `ready` when the waits register (`run_state.py get <run dir>
   waits`) holds a wait for this item. A checkpoint's `paused` comes before
   both. Write the step and the status in one write, and only then unset
   `items/<key>/after_sync`.

If the tracker is unreachable (`tracker-unreachable`), nothing was sent: return
`blocked` and leave `next` at `W1.1`. If the sync stops for the user, meets a
conflict it cannot resolve or refuses for any other reason, return `needs-user`
with the recovery the skill names. In particular, never repeat a run that
reported `remote-may-exist`: it could create a second issue.

**W2 Refine.** Split an item too big to finish in reasonable time. Split off a
follow-up item when a criterion needs a long external wait (a later run, a
release, a date, another team): one part delivers the change, the follow-up
verifies it. Adding items is `scope`, which every level passes back. The
questions file gives, for each proposed item, its title, kind, purpose and
dependencies and, for a follow-up, its trigger condition, who can unblock it and
when it is expected: the coordinator schedules the item from that file.

Once the user agrees, split with `/refine-work-item`. It derives an item's kind
from its parent, and leaves `blocked_by` out of a draft. So set the agreed kind
and dependencies of each item you split off with `/update-work-item`, and with
it each follow-up's work-item status `blocked`. Name the criterion a follow-up
verifies in the step report. Then move the file of each item you split off,
unchanged, out of this workspace to `<run dir>/items/<this item's
key>/split-off/` before you commit: it belongs on its own item's branch, not on
this one. Name each file in the result block's `wrote:`. Before you set `next`,
record the folder with `run_state.py set <run dir> items/<key>/split_off
<folder>`. The coordinator adds each item in it to the run's scope and
dependency graph, and names the file in the brief of its first step.

**W3 and W7 Stress tests.** See "Delegated stress tests" in SKILL.md.

**W4 and W8 Reviews.** Accept the lenses the skill suggests. Iterate:
review, apply the findings the authority block's review-findings rule lets
you fix (judged by the effect of the fix),
re-review, until the verdict is `COMMENT` or `APPROVE`. Verify each
finding against the code or documents before acting on it; one shown to be
wrong is not fixed, and the step report says why. Three reviews without
reaching `COMMENT` or `APPROVE`: return `needs-user` with the remaining
findings in the questions file. At `W4`, set the work-item status to
`ready` through `/update-work-item` when the verdict is reached.

**W5 Research.** Research the codebase for the item; name the item to the
skill by its work-item ID.

**W6 Plan.** Name each document's type when you pass it to the skill
(work item, research, decision journal entries). The plan's phases become
`W9.1`…`W9.n`: record their count with `run_state.py set <run dir>
items/<key>/phases <n>`.

**W9.n Implement.** One phase only. Run every manual check the phase lists
that can run automatically; list those that cannot in the step report as
for the user. Keep the plan current: tick its boxes, and keep its decision
log as `/implement-plan` describes. Commit as `/implement-plan` and the
project's rules say, with the user's attribution rule.

**W10 and W11 with a follow-up item.** A criterion that a follow-up item was
split off to verify does not stop this item at `W10` or `W11`. The step report
of this item's `W2` names it. Leave it unticked and the work-item status as it
is, name the follow-up in the step report, and return `done`.

**W10 Validate.** If the report finds a gap, fix it when the fix is within
the plan and the policy, then validate again; otherwise pass it back.

**W11 Close criteria.** Tick the criteria the validation shows met. No work-item
skill ticks a criterion yet. Until one does, change `[ ]` to `[x]` by hand, and
nothing else: this is the one exception to the rule that only the work-item
skills change an item. Set the work-item status `done` through
`/update-work-item`, but only when every criterion is met. Otherwise leave it,
and list the unmet criteria in the step report and, unless a follow-up item
verifies them all, `needs-user`.

**W13 Sync.** Only when a tracker integration is configured. Run
`/sync-work-items --target <work_item>`, and never without the target: it would
promote every draft in the workspace, and move the sync record's own timestamp,
which then conflicts between branches. A conflict the sync cannot resolve is
passed back.

**W14 Clean up.** Remove the item workspace through the session's VCS,
unless a later step report, a follow-up item, a deferred item or an open wait
cites a path in it; then say what cites it and leave it. Set the run item
status `done` with `run_state.py set <run dir> items/<key>/status done`. Leave
the work-item status as it is: `W11` has seen to it.
