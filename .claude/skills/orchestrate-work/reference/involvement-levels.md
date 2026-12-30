# Involvement levels and delegation policies

Terms are defined in `glossary.md`.

## The levels

| Level | Name | The user decides | Checkpoints |
|---|---|---|---|
| 1 | Hands-off | Hard limits and scope changes only. | None. |
| 2 | Exceptions | Level 1, plus quality bar, contested findings, new patterns, design changes, criterion readings, record changes and convention changes. | None. |
| 3 | Checkpoints | Level 2, plus each plan before implementation and each pull request before merge. | After `W8`; before `L7`. |
| 4 | Collaborative | Level 3, plus takes part in stress tests and plan design decisions. | As level 3. |
| 5 | Paired | Every step's result before the next step starts. | After every step but `W14`. |

A level is set for the run and may be overridden per item (for example 4
for a risky item, 2 for the rest). Record every override in the decision
journal.

## Checkpoints

A checkpoint is not a delegated question: no policy lets a subagent decide it.
The step that ends at one also asks for the go-ahead.

- **The subagent** writes the go-ahead as a question of class `checkpoint` in
  the step's questions file. The user can always give it or ask for changes
  first. The subagent then sets the item `paused`, not `ready`, so that nothing
  dispatches the next step before the user has answered. The outcome stays
  `done`.
- **The coordinator** puts that question to the user. On the go-ahead it writes
  the journal entry, and then lets the item continue with `run_state.py continue
  <run dir> <key> --as coordinator`, which also ends the question. When the user
  asks for changes, it writes them to the answers file, sets `next` back to the
  step (to `repair` for a pull request), and goes on as with the answer to a
  `needs-user` question.
- **When a checkpoint is due and the subagent did not pause the item**, the
  coordinator sets it `paused` before any tick. When there is no question on
  file, it has one prepared (`briefs.md`, "Preparing a decision") and records
  its path and one sentence in the item's `questions` and `needs_user`.
- **After `W14`** there is no checkpoint, not even at level 5: a go-ahead would
  open the finished item again.

**The approval of a pull request** is asked for once, before the watch, when a
checkpoint is due there or the user chose PR review. On the go-ahead the
coordinator sets `items/<key>/approved` to `true` before it lets the item
continue. While that is set, no checkpoint is due after a landing stage.
`/land-pr` unsets it before it changes anything the user has seen. The tick
reads the level from the item's `level`, then from `settings/involvement`:
change both, in one `set`, when the user changes the level. A watch that already
runs reads the same fields before it merges. So when the user raises the level
or asks for PR review, write that at once: the watch ends, and the next tick
asks for the approval. When the user withdraws an approval, or asks you not to
merge one pull request yet, in one `set`, set the item's `open_decision`, and
its `approved` to `false`: an interruption between two writes would keep the
approval.

## Question classes

Every question a subagent meets, from a skill it runs or from its own
judgement, is put in one class. There is no catch-all: a question that
fits no class goes to the nearest one, and a question that could be either
a class the policy lets you decide or one it passes back is passed back.

| Class | What it covers |
|---|---|
| `evidence` | Answerable from the code, the project's documents, configuration or earlier decisions in the decision journal. |
| `hard-limit` | Anything that would touch an action on the hard-limits list. |
| `scope` | Adding, removing or splitting items or acceptance criteria. |
| `quality-bar` | Lowering check quality, test coverage or a verification the project's definition of done requires. |
| `contested-finding` | Declining a review finding that might be right: the subagent doubts it but cannot show it wrong. |
| `new-pattern` | Introducing a large new pattern, dependency, abstraction or guardrail. |
| `design-change` | A substantial change to the agreed design or plan. |
| `criterion-reading` | Whether the evidence meets an acceptance criterion's wording, when the reading is open to question. |
| `record-change` | Editing a merged or historical record: a landed document, an accepted ADR, a closed journal entry, a decision log entry. |
| `convention-change` | Changing a project rule or convention: CLAUDE.md, contributor documentation, lint or check configuration. |
| `design-choice` | A plan design decision between reasonable alternatives (the questions `/create-plan` puts to its user). |
| `stress-test` | A question a stress test puts to its user that evidence does not settle. |
| `implementation-choice` | A choice inside the agreed design and scope that affects only the item's own change and can be reversed within it: names, code structure within the design, test shape and order, commit order and messages, document wording, small refactors inside the change. Distinct from `design-choice`. |

## Delegation policy by level

"Decide" means: answer from evidence where it exists, otherwise use
judgement, and record the answer as an assumption. "Pass back" means: write
it to the questions file and return `outcome: needs-user`.

| Level | Decide | Pass back |
|---|---|---|
| 1 | `evidence`, `quality-bar`, `contested-finding`, `new-pattern`, `design-change`, `criterion-reading`, `record-change`, `convention-change`, `design-choice`, `stress-test`, `implementation-choice` | `hard-limit`, `scope` |
| 2 | `evidence`, `design-choice`, `stress-test`, `implementation-choice` | `hard-limit`, `scope`, `quality-bar`, `contested-finding`, `new-pattern`, `design-change`, `criterion-reading`, `record-change`, `convention-change` |
| 3 | as level 2 | as level 2 |
| 4 | `evidence`, `implementation-choice` | every other class |
| 5 | nothing | every class |

At every level a subagent never answers a `hard-limit` question and never
takes the action; it passes the question back. At level 1 a
`criterion-reading`, `record-change` or `convention-change` question is
decided, unless the subagent judges that it touches a hard limit; then it
is a `hard-limit` question.

## The authority block

Every brief carries this block, filled in for the item's level. The
dispatched skill reads it in place of asking the user.

```
Involvement level: <n> (<name>)
Delegation policy:
  decide: <classes, or "nothing">
  pass back: <classes>
Checkpoint after this step: <yes | no; always no for W14>
Review findings: <fix every verified finding; decide contested ones
  yourself | fix every verified finding whose fix needs no pass-back class;
  pass back the rest, and any finding you would decline that might be
  right | pass back every finding>
Hard limits: <the list>
Questions file: <absolute path>
Answers file: <absolute path>
```

Review findings are classified by the effect of their fix:

- **Level 1** fixes every verified finding, and decides contested findings
  itself, recording why.
- **Levels 2–4** fix every verified finding whose fix needs no pass-back
  class. A finding is passed back only when its fix needs a pass-back
  class (`scope`, `quality-bar`,
  `new-pattern`, `design-change`, `record-change`, `convention-change`,
  …), or when the subagent would decline a finding that might be right
  (`contested-finding`).
- **Level 5** passes back every finding.

A finding shown to be wrong is never fixed, at any level; the step report
says why it is wrong. That is not a contested finding: it is shown wrong.

## Level 4: the user takes part

Level 4 asks for the user's part in stress tests (`W3`, `W7`) and in the
design decisions of `/create-plan` (`W6`).

**Default: a live session.** The user talks to the skill directly, in a
session of its own, so the coordinator's context stays clean:

1. The coordinator writes the live-session brief (`briefs.md`, "A live
   session") to `<run dir>/items/<key>/live/<step>-brief.md`: the skill,
   the item's document paths, the authority block, and the paths of the
   step report and the result file.
2. It marks the item `paused` with the reason `live session`, in one write and
   before the session opens, so that no tick dispatches the same step. Other
   items continue in parallel.
3. It prepares the command that starts the session in the item workspace with
   that brief, or in the main checkout when the item has no workspace yet. Where
   the environment can open a session or a terminal for the user (an IDE
   integration that starts an agent session or opens a terminal tab with a
   command ready to run; detect it from the session's tools and skills, never
   assume one), it opens it. Otherwise it gives the user the command, ready to
   paste.
4. The live session runs `/advance-work-item` in live mode: the user
   answers the pass-back questions in person, put by the glossary's decision
   protocol; the session writes the updated document, the assumptions and the
   step report to the item's files, writes the result block to the result
   file, and ends with it.
5. When the user says the session is done, or a tick finds the result
   file, the coordinator reads the result file, and only it, and continues
   the item as for any result block.
6. If the user stops halfway, the item stays `paused` until they resume the
   session or tell the coordinator to move on, which it records in the
   decision journal.

**Fallback: pass-back through the questions file**, when the user is away
or prefers it. The dispatched subagent passes back every `stress-test` and
`design-choice` question, by the same protocol, in batches of three to five by
default, or one question at a time for a dense or intricate design point.
