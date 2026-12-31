# Questions: {work-item ID} {step, or the decision}

Run: {run id}
Asked: {UTC time from now.py}
Commit: {only for the approval of a pull request: the full ID that `approval.py
question` prints; otherwise leave this line out}
Round: {n}
Raised by: {the skill, or the event, that raised them}

## Q{n}.1 — {short title}

Class: {question class, or `checkpoint` for a go-ahead}

### Target summary

{Write for a user who runs several items at once and has not looked at this one
for hours. They must be able to switch back to it and answer without opening
any file. A key, a number or a title alone is not a summary. For a decision
about the run, give the same four parts for the run and its items.}

- **What it is for.** {Work-item ID, never the record key, and title. Then, in
  a sentence or two of plain words, the problem it solves.}
- **Where it sits in the run.** {Which items depend on it, what it waits for,
  and its current step, each in words and not only by its key or number.}
- **What led here.** {What happened on it recently that raised this decision.}
- **What the decision touches.** {The pull request, plan section or criterion,
  with enough of its content quoted or paraphrased.}

### Context

{What was being done and what was found, and how often or how badly it matters.
Name files and documents by path, as evidence, not as something the user has to
read.}

### Problem

{What must be decided, and why it cannot stay as it is.}

### Options

1. **{option}** — {what it means}. Trade-offs: {gains and costs}. Size and
   reach: {how big it is, and whether it reaches beyond this item}.
2. **{option}** — {the same}.

### Recommendation

{Option number, or numbers}, because {reason}.

### Other information

{Anything else that helps the user decide. "None" if none.}

## Q{n}.2 — {short title}

{The same class line and headings, filled in for this question.}

## Assumptions made this round

{Each delegated question answered from evidence: the question, the answer,
the evidence. "None" if none.}
