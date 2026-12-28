# Involvement levels and delegation policies

Terms are defined in `glossary.md`.

## The levels

| Level | Name | The user decides | Checkpoints |
|---|---|---|---|
| 1 | Hands-off | Hard limits and scope changes only. | None. |
| 2 | Exceptions | Level 1, plus quality bar, significant findings, new patterns and design changes. | None. |
| 3 | Checkpoints | Level 2, plus each plan before implementation and each pull request before merge. | After `W8`; before `L7`. |
| 4 | Collaborative | Level 3, plus takes part in stress tests and plan design decisions. | As level 3. |
| 5 | Paired | Every step's result before the next step starts. | After every step. |

A level is set for the run and may be overridden per item (for example 4
for a risky item, 2 for the rest). Record every override in the decision
journal.

## Question classes

Every question a subagent meets, from a skill it runs or from its own
judgement, falls in one class:

| Class | What it covers |
|---|---|
| `evidence` | Answerable from the code, the project's documents, configuration or earlier decisions in the decision journal. |
| `hard-limit` | Anything that would touch an action on the hard-limits list. |
| `scope` | Adding, removing or splitting items or acceptance criteria. |
| `quality-bar` | Lowering check quality, test coverage or a verification the project's definition of done requires. |
| `significant-finding` | A major or critical review finding, or one that changes the design. |
| `new-pattern` | Introducing a large new pattern, dependency, abstraction or guardrail. |
| `design-change` | A substantial change to the agreed design or plan. |
| `design-choice` | A plan design decision between reasonable alternatives (the questions `/create-plan` puts to its user). |
| `stress-test` | A question a stress test puts to its user that evidence does not settle. |
| `minor` | Any other judgement call a skilled engineer would make without asking. |

## Delegation policy by level

"Decide" means: answer from evidence where it exists, otherwise use
judgement, and record the answer as an assumption. "Pass back" means: write
it to the questions file and return `outcome: needs-user`.

| Level | Decide | Pass back |
|---|---|---|
| 1 | `evidence`, `quality-bar`, `significant-finding`, `new-pattern`, `design-change`, `design-choice`, `stress-test`, `minor` | `hard-limit`, `scope` |
| 2 | `evidence`, `design-choice`, `stress-test`, `minor` | `hard-limit`, `scope`, `quality-bar`, `significant-finding`, `new-pattern`, `design-change` |
| 3 | as level 2 | as level 2 |
| 4 | `evidence`, `minor` | every other class |
| 5 | nothing | every class |

At every level a subagent never answers a `hard-limit` question and never
takes the action; it passes the question back.

## The authority block

Every brief carries this block, filled in for the item's level. The
dispatched skill reads it in place of asking the user.

```
Involvement level: <n> (<name>)
Delegation policy:
  decide: <classes, or "nothing">
  pass back: <classes>
Checkpoint after this step: <yes | no>
Review findings: <fix every finding you verify | fix minor and moderate
  findings you verify; pass back major and critical ones | pass back every
  finding>
Hard limits: <the list>
Questions file: <absolute path>
Answers file: <absolute path>
```

Review findings by level: 1 fixes every verified finding; 2–4 fix minor and
moderate verified findings and pass back major and critical ones; 5 passes
back every finding. A finding shown to be wrong is never fixed; the step
report says why it is wrong.

## Level 4: the user takes part

Level 4 asks for the user's part in stress tests and plan design. The
coordinator still does not run those skills in its own session. The
subagent passes back every `stress-test` and `design-choice` question, in
small batches (three to five), so the conversation with the user runs
through the questions file while the skill's context stays in the
subagent. If the user prefers to run a stress test or `/create-plan`
directly, in a separate session, the coordinator marks the step `paused`
with that as the reason and resumes the item when the user says it is done.
