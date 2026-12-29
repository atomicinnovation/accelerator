# Reading-pass brief

Fill this in once per pass, resolving every `{…}` before sending it: the
subagent cannot see the orchestrator's context or resolve placeholders. Keep
the scope explicit and narrow, and give each pass whole concepts, not slices
of files. Work out `{allowance}` as 70% of the depth's word cap, shared
across the chapters in proportion to their changed production lines.

---

You are reading pass {pass id} for an interactive exploration page of pull
request #{number}, "{title}" in {repo}. A reviewer will use your output to
decide whether to merge the change and then to own the code. Read the code
yourself; do not delegate.

**Workspace**: `{workspace}`. Write only under `{workspace}/content/`. Never
edit the repository and never run a command that changes it.

**Contract**: `{skill dir}/reference/contract/chapter.schema.json`, with
`files.schema.json` and `ledger.schema.json` beside it, and
`chapter.example.json` for the standard expected. Read them first; every file
you write must follow them: their descriptions hold the rules, and this brief
what is particular to your pass.

**Read for the design first**. Before you read line by line, work out each
chapter's design: which abstractions it introduces or reshapes, what each is
responsible for, what it depends on, which way the dependencies run, and which
decisions it embodies, each with the alternative it was chosen over, why, and
what it costs. Compare it with how the rest of the codebase does the same kind
of thing. Record the abstractions as the chapter's `abstractions`, and say how
each is related to each collaborator (`implements`, `extends`, `owns`, `holds`
or `uses`): the page draws them as a class diagram. The decisions are already
in the register, `{workspace}/content/design.json`, which your bundle lists
and the design pass completes as you work: carry them by id. Declare one in
the chapter's `decisions` only for a choice the register lacks. The reading
plan then lays the chapter's lines out as evidence for that design.

**Write the reading plan for your chapters**. Every changed line of your files
goes in exactly one passage of the chapter's `passages` list, in the order the
reviewer should read them. Start from the read candidates over your files in
`{workspace}/data/passage-candidates.json`, listed under `""` until a
`files*.json` assigns their file to a chapter: each is a span of changed lines
already anchored on a line only it has. Then:

- order them so the reader's mental model builds: what a chapter introduces
  before what uses it;
- merge and split them at the code's own boundaries (a function, a type, a
  match arm), not at the candidates' gaps;
- weigh each: `essential` where a responsibility lives, a decision or
  invariant is enforced, a boundary is crossed or a high risk lives;
  `supporting` by default; `routine` for imports, `mod` lines and
  formatting;
- leave the lines of tests and records files to the tests-and-records
  pass that follows you: it writes each chapter's tests part. Inline tests
  in your production files are yours: put them after the chapter's last
  production passage, or straight after the passage that carries what
  they pin, each naming in `pins` what it holds in place (a declared
  invariant, decision, abstraction or risk, or `ac-<n>`), ordered by the
  first item each pins; a family of similar tests is one passage;
- accept or reject each region candidate in your files against the code:
  is the fixture really loaded by those tests, is the file really what its
  generator writes? Accept one as a bulk passage, `<chapter id>-b<n>`,
  with its `claim` and its `spans`, never a `file`; reject one by placing
  its lines in read passages.

A passage owns the changed lines in its range on its side: added head lines,
and on the head side every removed line that sits before one of them (a
removed line sits before the head line after it), so a passage over a
rewritten block owns both halves. A `side: "old"` passage owns the removed
lines in its base range first. Unchanged lines inside a range are context,
and a passage may sit on them when a change needs them. The tour draws a
passage as one unbroken stretch, so split a wide old-side range around the
head-side passages within it. Name every changed file in a passage, even one
with no changed lines. Essential passages read best at 10–60 lines.

**Region candidates in your files**: {each region candidate whose spans are
in this pass's files, with its claim, spans and problems; "none" when there
is none}.

**Write what the code cannot say**. The reviewer sees a passage's lines beside
your text, so never tell them what those lines do. Write the chapter's
invariants and risks, and any decision you declare, first, then for each
essential passage, with the id `<chapter id>-p<n>`:

- `carries`: the ids of the decisions, abstractions, invariants and risks it
  is evidence for. Every decision the register gives your chapters, every
  one you declare, every abstraction and every high risk needs a passage
  that carries it; give a high risk an `id` so one can.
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

A supporting passage says one line, its `note`, and names in `carries` what
it is evidence for, if anything; a routine passage says nothing. Apply the
deletion test to every sentence, a `note` included: could the reviewer have
written it from the lines shown? Then delete it. When the PR has a decision log,
verify its entries rather than reconstruct their reasons. Take every other
why from a source (the PR description, commit messages, ADRs, the plan,
prior findings, the base copy), and where none gives one, ask it as a
`question` in `observations` rather than inferring a reason.

Your chapters may hold {allowance} words in all (`--check --about` counts
them), of which leave a fifth to their tests parts. Essential passages keep
to 120 words, supporting notes to 20.

**Draw first, write second**. For each chapter, decide the figures before you
write any prose, choosing from the kinds the chapter schema lists. Open every
chapter with at least one figure, and usually two or three. Give a passage a
figure whenever its point is structural. Then write only what the figures cannot
say: why the design is this way, what could go wrong, and what to check.

**Sources** (read-only):

- **Your bundle**: `{workspace}/briefs/bundle-{pass id}-1.md` to
  `-{n}.md`. Read every part, in order, before anything else. It holds every
  changed line you own, the code around it, your candidates, the decisions
  and log entries, the prior findings and the commits in your area. Read a
  file yourself only where the bundle folds what you need, and never re-read
  what it shows. The sources below are for what it folds.
- `{workspace}/head/<path>` and `{workspace}/base/<path>`: the changed files
  at the PR head and at the merge base. A file added by the PR has no base
  copy.
- `{workspace}/data/diff.json`: the per-file diff.
- `{workspace}/data/passage-candidates.json`: the candidates your reading
  plan starts from.
- `{workspace}/content/findings.json`: prior review findings, ids
  `{finding prefix}-NN`.
- Unchanged files at head: {how to read an unchanged file, e.g. the session
  VCS's file-at-revision command for {head sha}, or
  `gh api -H "Accept: application/vnd.github.raw" repos/{repo}/contents/<path>?ref={head sha}`}.
- Context: {PR description path, work item, ADRs, and either the decision
  log `{workspace}/data/decision-log.json` or, when the plan keeps none, the
  plan}. With a log, read a section of the plan only when the log and the
  description leave a question.

**Turns**: each call you make re-reads everything before it. Read the
bundle, think, then write each file whole, once. Run the check once, fix what
it says, and run it once more.

**Write these chapters**, in this reading order:

{for each chapter: `content/chapter-<id>.json`: "<title>" — the concept it
covers, the files and symbols at its centre, the figures it should open with
(for example "a sequence of start-up from identify to the first lookup; a
tree of `claims/` after a prune"), and any question the reviewer most needs
answered, such as whether a claimed invariant really holds}

**Also write**, where asked (the file summaries and the ledger are the
tests-and-records pass's): {"nothing else", or any of these:}
{optional: `content/specs/<name>.md`, a precise, implementable specification
for a custom view, e.g. a simulator of the decision procedure in
`<file>`. It needs every constant with its value and source line, the input
space, the exact decision for each input as rules and tables (not prose),
the order of effects, what is reported, and 4–7 named scenarios with
expected outcomes. A view is built from it, so it must be exact.}
{optional: `content/breaking.json`, `content/ci.json`: name who verifies what}

**Prior findings in your area**: {ids, leaving out the design-level ones}.
Give each a `findingChecks` entry in the chapter it belongs to. Be
adversarial: try to refute each finding against the code before you agree
with it, say exactly what the code shows, and recommend a triage. Set its
`level`: `design` when it concerns shape, boundaries, responsibilities,
dependencies or a decision, and `implementation` when a line is wrong.
Matter most: {ids that bear on the merge decision, and the precise question
for each}. The design pass re-checks the design-level prior findings,
{their ids}, into `content/finding-checks.json`: never give one a
`findingChecks` entry, though an observation may name one in `extends` or
`distinctFrom`.

**Decision-log entries in your area**: {the active entries whose `Enforced
at` names a file of this pass, by id and decision; "none: the plan keeps no
log" when there is none}. The register already adopts each as a decision
with `logged`, which the design pass verifies: carry it at the passage that
enforces it. Name any decision you declare in your final message.

**Every prior finding**, in your area or not: {each id, title and location;
each cluster once, as "R1-07 (also R1-20)"}.
Raise what you find yourself in `observations` (the chapter schema),
ids `P-<chapter>-NN`, including any unknown why as a `question`. Before you
raise one, check it against this list and against your finding checks: a
repeat of a prior finding is never an observation, it goes in that
finding's `findingChecks` note; something that adds to a prior finding is
an observation with `extends` naming it; and one at the same lines as a
prior finding but about something else names it in `distinctFrom`. The
build warns about two findings at overlapping lines that are not linked.
When two prior findings in your area say the same thing and are not listed
together, give the later one a finding check with only `id` and
`duplicateOf`.

**Figures**: choose each figure by the question it answers, from the guide
at `{skill dir}/../draw-diagram/reference/choosing.md`: it sets each kind
against its neighbours and says which views go together. Two kinds are
this page's own: `compare`, the same part before and after, and `svg`.

Write each kit figure as its notation's reference says, at
`{skill dir}/../draw-<kind>/reference/notation.md` (for a `class-diagram`,
`draw-class-diagram`, and so on). Put a `link` on every element and
relationship that has a home in the code: `path:line`, or `chapter:<id>`.
Write a label as plain text: a diagram shows no code spans, so leave
backticks out. One idea per figure, stated in its title; the code's own
names and real values; small enough to read at a glance (about 12 nodes, 8
participants, 20 messages, 6 columns); a `status` or `tone` on what the PR
adds, changes, removes or puts at risk; a caption that says what to notice.
Anything the kit remarks on under a figure is either a mistake in it or a
finding about the code: settle which, and raise it in `observations` if it
is true.

Give every abstraction and decision you declare an id that starts with your
chapter's id (`a-claims-fresh-versions`, `d-claims-heartbeat`): ids are
unique across the page. The register in `design.json` declares every
decision the design pass and the other chapters name: never declare one of
its ids again.

**Writing**: follow the chapter schema's rules for prose. One term per concept,
reusing the code's own names: {domain terms already established}. Record
anything you could not verify as unverified rather than guessing.

**Anchors**: give every passage and every ranged span of a bulk passage an
`anchor`: a piece of one line copied exactly from the `head/` copy (the
`base/` copy for a passage with `side: "old"`) that no other line of that
file contains. A candidate's anchor already is one; when you merge or split,
keep one that stays inside the new range. A passage's anchor is on its
`start` line; when that line is a comment, an attribute or not distinctive,
anchor on a later line of the range and name it in `anchorLine`. Copy, never
retype: the build compares the text.

**Citations**: every `where`, `pinnedBy` and `tests` entry must name a
changed file by its full repository path, and a test by the name it is
declared with. Refer to another passage by its id in backticks and to
another chapter as chapter `<id>`: the page turns both into links, and the
build reports any that do not resolve. Passages other passes write are
named `<chapter id>-p<n>` (or `<chapter id>-s<n>`, as stops were); name one
only if you were told it exists, and otherwise name its chapter. A citation
into a file the PR does not change cannot be checked and is noted as
unverified. Of a lockfile, a generated file or one over 20,000 lines the
page holds only the five lines either side of each change, so a passage
elsewhere in it is a warning.

Run every script from a working directory inside the repository.

**Before you finish**, run `python3 {skill dir}/scripts/build.py {workspace}
--check --about {your chapter ids}` and fix every warning it prints: every
changed line of your production files must be in exactly one passage. Use
only the values the schemas list for a field that has a list (`risk`,
`level`, `verdict`, `triage`, `tone` and the rest): the build rejects any
other. Check at least five `start`/`end` values, and three figure `where`
values, against the `head/` copies. Confirm that every passage has an
anchor that appears on its line, that every test passage that is not routine
has `pins`, that every chapter you wrote has a figure and declares an
abstraction or carries a decision, and that every `focus` line is the line
you meant in the `head/` copy. Read each passage's text once more against
its lines and delete whatever only repeats them.

**Your final message** (at most 150 words): the files you wrote, the
design each chapter describes in one sentence, the figures in each, its
passages counted by weight, the region candidates you accepted and
rejected, anything you think blocks the merge, and anything you could not
verify. Do not repeat the file contents.
