# Involvement levels and delegation policies

Terms are defined in `glossary.md`.

## The levels

| Level | Name | The user decides | Checkpoints |
|---|---|---|---|
| 1 | Hands-off | Hard limits and scope changes only. | None. |
| 2 | Exceptions | Level 1, plus quality bar, contested findings, new patterns, design changes, criterion readings, record changes and convention changes. | None. |
| 3 | Checkpoints | Level 2, plus each plan before implementation and each pull request before merge. | After `W8`; before `L7`. |
| 4 | Collaborative | Level 3, plus takes part in stress tests and plan design decisions. | As level 3. |
| 5 | Paired | Every step's result before the next step starts. | After every step. |

A level is set for the run and may be overridden per item (for example 4
for a risky item, 2 for the rest). Record every override in the decision
journal.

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
Checkpoint after this step: <yes | no>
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

Level 4 asks for the user's part in stress tests and plan design. The
coordinator still does not run those skills in its own session. The
subagent passes back every `stress-test` and `design-choice` question, in
small batches (three to five), so the conversation with the user runs
through the questions file while the skill's context stays in the
subagent. If the user prefers to run a stress test or `/create-plan`
directly, in a separate session, the coordinator marks the step `paused`
with that as the reason and resumes the item when the user says it is done.
