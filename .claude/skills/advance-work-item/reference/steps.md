# The work-item pipeline

Terms are defined in `../../orchestrate-work/reference/glossary.md`. Each
row is one step; one subagent runs exactly one step. "Done" for the
pipeline means the project's definition of done, as CLAUDE.md and its
documentation state it.

| # | Step | Skill | Done when | Next |
|---|---|---|---|---|
| W1 | Create | `/create-work-item` | The item exists, with criteria and dependencies. | the next step in the step plan |
| W2 | Refine | `/refine-work-item` | The item is a size that finishes in reasonable time; children or a follow-up exist where it was split. | next in plan |
| W3 | Stress-test item | `/stress-test-work-item` | The stress test ran to its end and its agreed changes are applied. | W4 |
| W4 | Review item | `/review-work-item` | The verdict is `COMMENT` or `APPROVE`; the item's status is `ready`. | W5 |
| W5 | Research | `/research-codebase` | A research document for the item exists. | W6 |
| W6 | Plan | `/create-plan` | A plan exists, with phases and success criteria. | W7 or W8 |
| W7 | Stress-test plan | `/stress-test-plan` | The stress test ran to its end and its agreed changes are applied. | W8 |
| W8 | Review plan | `/review-plan` | The verdict is `COMMENT` or `APPROVE`. | W9.1 |
| W9.n | Implement phase n | `/implement-plan` | Phase n is implemented, its checks pass, its boxes are ticked and it is committed. | W9.n+1 or W10 |
| W10 | Validate | `/validate-plan` | A validation report exists and finds no unmet criterion, or the gaps are fixed. | W11 |
| W11 | Close criteria | `/update-work-item` | Every met criterion is ticked; status `done` only when all are met. | W12 |
| W12 | Land | `/land-pr` | — (the coordinator dispatches it, not this skill) | — |
| W13 | Sync | `/sync-work-items` | The item matches the tracker. | W14 |
| W14 | Clean up | — | The item workspace is removed, unless later evidence cites it. | none |

## Step by step

**W1 Create.** Only when the item does not exist. Take the title, kind,
summary and dependencies from the brief. Record the new id with
`run_state.py set <run dir> items/<id>/created_as '"<new id>"'` and say
so in the result block's `wrote:`.

**W2 Refine.** Split an item too big to finish in reasonable time. Split
off a follow-up item when a criterion needs a long external wait (a later
run, a release, a date, another team): one part delivers the change, the
follow-up verifies it. For each follow-up, return its trigger condition,
who can unblock it and when it is expected, in the step report, so the
coordinator adds the wait. Adding items is `scope`: pass it back unless the
brief's policy lets you decide it.

**W3 and W7 Stress tests.** See "Delegated stress tests" in SKILL.md.

**W4 and W8 Reviews.** Accept the lenses the skill suggests. Iterate:
review, apply the findings the authority block's review-findings rule lets
you fix (judged by the effect of the fix, never by the finding's severity),
re-review, until the verdict is `COMMENT` or `APPROVE`. Verify each
finding against the code or documents before acting on it; one shown to be
wrong is not fixed, and the step report says why. Three reviews without
reaching `COMMENT` or `APPROVE`: return `needs-user` with the remaining
findings in the questions file. At W4, set the item's status to `ready`
through `/update-work-item` when the verdict is reached.

**W5 Research.** Research the codebase for the item; name the item in the
brief to the skill.

**W6 Plan.** Name each document's type when you pass it to the skill
(work item, research, decision journal entries). The plan's phases become
`W9.1`…`W9.n`: record their count with `run_state.py set <run dir>
items/<id>/phases <n>`.

**W9.n Implement.** One phase only. Run every manual check the phase lists
that can run automatically; list those that cannot in the step report as
for the user. Keep the plan current: tick its boxes, and keep its decision
log as `/implement-plan` describes. Commit as `/implement-plan` and the
project's rules say, with the user's attribution rule.

**W10 Validate.** If the report finds a gap, fix it when the fix is within
the plan and the policy, then validate again; otherwise pass it back.

**W11 Close criteria.** Tick the criteria the validation shows met. Status
`done` only when every criterion is met; otherwise leave the status and
list the unmet criteria in the step report and `needs-user`.

**W13 Sync.** Only when a tracker integration is configured. A conflict
the sync cannot resolve is passed back.

**W14 Clean up.** Remove the item workspace through the session's VCS,
unless a later step report, a follow-up item or an open wait cites a path
in it; then say what cites it and leave it. Set the item's status `done`.
