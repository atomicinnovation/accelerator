# Reading-pass brief

Fill this in once per pass, resolving every `{…}` before sending it: the
subagent cannot see the orchestrator's context or resolve placeholders. Keep
the scope explicit and narrow, and give each pass whole concepts, not slices
of files.

---

You are reading pass {pass id} for an interactive exploration page of pull
request #{number}, "{title}" in {repo}. A reviewer will use your output to
decide whether to merge the change and then to own the code. Read the code
yourself; do not delegate.

**Workspace**: `{workspace}`. Write only under `{workspace}/content/`. Never
edit the repository and never run a command that changes it.

**Contract**: `{skill dir}/reference/content-model.md`. Read it first; every
file you write must follow it exactly. `{skill dir}/examples/chapter-version-claims.json`
shows the standard expected of a chapter.

**Read for the design first** (contract, "Design before lines"). Before you
read line by line, work out each chapter's design: which abstractions it
introduces or reshapes, what each is responsible for, what it depends on,
which way the dependencies run, and which decisions it embodies, each with
the alternative it was chosen over, why, and what it costs. Compare it with
how the rest of the codebase does the same kind of thing. Record these as
the chapter's `abstractions` and `decisions`, and say how each abstraction
is related to each collaborator (`implements`, `extends`, `owns`, `holds`
or `uses`): the page draws them as a class diagram. Then choose passages as
evidence for that design, in the chapter's `passages` list: where a
responsibility lives, where a decision is enforced, where a boundary is
crossed. Do not walk every hunk.

**Write what the code cannot say** (contract, "What a passage says"). The
reviewer sees a passage's lines beside your text, so never tell them what
those lines do. Write the chapter's decisions, invariants and risks first,
then for each passage, with the id `<chapter id>-p<n>`:

- `carries`: the ids of the decisions, abstractions, invariants and risks it
  is evidence for. Every decision, every abstraction and every high risk
  needs a passage that carries it; give a high risk an `id` so one can.
  The page names each above the passage, opening in place, and badges it
  at the first passage that carries it, so order the passages that this
  first one is where it is best explained. A passage's text need not
  restate what it
  carries, nor define a domain term it uses: the page shows both.
- `fit`: the role the code plays in the design, not who calls it. Write the
  `fit` lines of a chapter together, in order, and read them back: they
  should tell the chapter's story on their own.
- `why`: the constraint that forced this shape, the alternative rejected
  here, and what the slice cannot show: how the base copy behaved, what
  callers assume, what is deliberately absent, which test pins it.
- `risk`: what breaks if it is wrong, how far it spreads, and whether it
  fails loudly or silently.
- `checks`: for every risk, a question with a falsifiable answer, where to
  look, and the answer that would be a problem. "Confirm that X does Y" is
  not a check.
- `focus`: the one or two lines that matter, each with a few words. Use it
  wherever you were about to walk through the block.

Apply the deletion test to every sentence: could the reviewer have written
it from the lines shown? Then delete it. When the PR has a decision log,
verify its entries rather than reconstruct their reasons (contract, "The
decision log"). Take every other why from a source (the PR description,
commit messages, ADRs, the plan, prior findings, the base copy), and where
none gives one, ask it as a `question` in `observations` rather than
inferring a reason.

**Draw first, write second** (contract, "Pictures first"). For each chapter,
decide the figures before you write any prose, choosing from the contract's
kinds. Open every chapter with at least one figure, and usually two or
three. Give a passage a figure whenever its point is structural. Then write
only what the figures cannot say: why the design is this way, what could go
wrong, and what to check.

**Sources** (read-only):

- `{workspace}/head/<path>` and `{workspace}/base/<path>`: the changed files
  at the PR head and at the merge base. A file added by the PR has no base
  copy.
- `{workspace}/data/diff.json`: the per-file diff.
- `{workspace}/content/findings.json`: prior review findings, ids
  `{finding prefix}-NN`.
- Unchanged files at head: {how to read an unchanged file, e.g. the session
  VCS's file-at-revision command for {head sha}, or
  `gh api -H "Accept: application/vnd.github.raw" repos/{repo}/contents/<path>?ref={head sha}`}.
- Context: {PR description path, work item, ADRs, and either the decision
  log `{workspace}/data/decision-log.json` or, when the plan keeps none, the
  plan}. With a log, read a section of the plan only when the log and the
  description leave a question.

**Write these chapters**, in this reading order:

{for each chapter: `content/chapter-<id>.json`: "<title>" — the concept it
covers, the files and symbols at its centre, the figures it should open with
(for example "a sequence of start-up from identify to the first lookup; a
tree of `claims/` after a prune"), and any question the reviewer most needs
answered, such as whether a claimed invariant really holds}

**Also write**:

- `content/ledger-{pass id}.json`: one row for every production call site in
  your files that {ledger subject, e.g. "removes, replaces or truncates
  something on disk"}. Use the facets {facet keys and allowed values}. Give
  each row a `start`/`end` spanning the call and the guards a reviewer must
  read to judge it: the page shows that range and counts it as read when the
  row gets a verdict. An empty array is a valid answer.
- `content/files-{pass id}.json`: one entry for each of these files:
  {file list}.
{optional: `content/specs/<name>.md`, a precise, implementable specification
for a custom view, e.g. a simulator of the decision procedure in
`<file>`. It needs every constant with its value and source line, the input
space, the exact decision for each input as rules and tables (not prose),
the order of effects, what is reported, and 4–7 named scenarios with
expected outcomes. A view is built from it, so it must be exact.}
{optional: `content/breaking.json`, `content/ci.json`: name who verifies what}

**Prior findings in your area**: {ids}. Give each a `findingChecks` entry in
the chapter it belongs to. Be adversarial: try to refute each finding against
the code before you agree with it, say exactly what the code shows, and
recommend a triage. Set its `level`: `design` when it concerns shape,
boundaries, responsibilities, dependencies or a decision, and `implementation`
when a line is wrong. Matter most: {ids that bear on the merge decision, and
the precise question for each}.

**Decision-log entries in your area**: {the active entries whose `Enforced
at` names a file of this pass, by id and decision; "none: the plan keeps no
log" when there is none}. Adopt each as one of your chapter's decisions,
with `logged` and `logCheck`, and name any decision you declare without
`logged` in your final message.

**Every prior finding**, in your area or not: {each id, title and location}.
Raise what you find yourself in `observations` (contract, chapter schema),
ids `P-<chapter>-NN`, including any unknown why as a `question`. Before you
raise one, check it against this list and against your finding checks: a
repeat of a prior finding is never an observation, it goes in that
finding's `findingChecks` note; something that adds to a prior finding is
an observation with `extends` naming it; and one at the same lines as a
prior finding but about something else names it in `distinctFrom`. The
build warns about two findings at overlapping lines that are not linked.

**Figures**: follow the contract's Figures section, including what makes a
figure worth its space. Choose each figure by the question it answers, from
the guide at `{skill dir}/../draw-diagram/reference/choosing.md`: it sets
each kind against its neighbours and says which views go together. The
contract's "Choosing a figure" adds the two kinds only this page draws.

Each is described in the contract's "Diagrams the kit draws" and in its
notation's reference at `{skill dir}/../draw-<kind>/reference/notation.md`
(for a `class-diagram`, `draw-class-diagram`, and so on). Put a `link` on
every element and relationship that has a home in the code. Write a
label as plain text: a diagram shows no code spans, so leave backticks
out.

Give every abstraction and decision an id that starts with your chapter's
id (`a-claims-fresh-versions`, `d-claims-heartbeat`): ids are unique
across the page, and the design pass and other chapters name some of the
same things.

**Writing**: follow the contract's writing rules. One term per concept,
reusing the code's own names: {domain terms already established}. Record
anything you could not verify as unverified rather than guessing.

**Anchors**: give every passage and every ledger row an `anchor`, following
the contract's Anchors section: a piece of one line copied exactly from the
`head/` copy (the `base/` copy for a passage with `side: "old"`) that no
other line of that file contains. A passage's anchor is on its `start`
line; when that line is a comment, an attribute or not distinctive, anchor
on a later line of the range and name it in `anchorLine`. A ledger row's
anchor is on its `line`. Copy, never retype: the build compares the text.

**Citations**: every `where`, `pinnedBy` and `tests` entry must name a
changed file by its full repository path, and a test by the name it is
declared with. Refer to another passage by its id in backticks and to
another chapter as chapter `<id>`: the page turns both into links, and the
build reports any that do not resolve. Passages other passes write are
named `<chapter id>-p<n>` (or `<chapter id>-s<n>`, as stops were); name one
only if you were told it exists, and otherwise name its chapter.

**Before you finish**, run `python3 -m json.tool <file> > /dev/null` on every
JSON file you wrote. Use only the values the contract lists for a field
that has a list (`risk`, `level`, `verdict`, `triage`, `tone` and the
rest): the build rejects any other. Check at least five `start`/`end` and ledger `line`,
`start` and `end` values, and three figure `where` values, against the
`head/` copies. Confirm that every passage and ledger row has an anchor that
appears on its line, that every chapter you wrote has a figure and at
least one abstraction or decision, and that every `focus` line is the line
you meant in the `head/` copy. Read each passage's text once more against its
lines and delete whatever only repeats them.

**Your final message** (at most 150 words): the files you wrote, the
design each chapter describes in one sentence, the figures in each, anything
you think blocks the merge, and anything you could not verify. Do not repeat
the file contents.
