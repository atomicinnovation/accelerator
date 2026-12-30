# explore-pr content model

The page renders a **workspace**. `scripts/build.py` merges it, checks every
reference, and emits the page. Everything below is the contract between the
orchestrator, the reading passes and the page. Reading passes read
`reference/contract/`, schemas the tests keep equal to this document and the
build.

```text
<workspace>/
  explore.json            manifest: the PR, chapter order, layers, labels
  content/
    design.json           the design: summary, architecture figures, principles, extension points
    overview.json         lede, what changes, ways through the review
    chapter-<id>.json     one guided-tour chapter each
    tests-<id>.json       a chapter's tests part, from its tests-and-records pass
    ledger*.json          risky-operation rows (arrays, concatenated)
    files*.json           per-file summary, chapter and risk (arrays, concatenated)
    findings.json         prior review findings (scripts/parse_review.py)
    breaking.json         behaviour that changes for existing users
    ci.json               CI checks at head
    accepted-risks.json   risks the plan or description accepts by name
    criteria.json         acceptance criteria to tests (scripts/criteria_map.py)
    modmap.json           module map: layers, nodes, edges
    readiness.json        the recommended verdict and what would change it, written last
  data/diff.json          per-file diff (scripts/extract_diff.py)
  data/renames.json       each renamed or copied file's old path (scripts/export_trees.py)
  data/commits.json       per-commit hunks, traced onto the diff (scripts/extract_commits.py)
  data/decision-log.json  the plan's decision log, when it keeps one (scripts/decision_log.py)
  data/outside-definitions.json  definitions in unchanged files (scripts/export_definitions.py)
  views/*.js              PR-specific views (reference/custom-views.md)
  page.html               optional: a modified copy of assets/page.html
```

Every file except the manifest and the diff is optional: a view or section whose
data is absent is not shown. Line numbers are **head** line numbers (`side:
"new"`) unless a passage points at deleted code (`side: "old"`, base line
numbers). Paths are repository paths.

In `data/diff.json` a renamed file has `renamedFrom`, its old path. A file
that received code moved within or between files has `moves`, one per moved
block: its head lines `start`–`end`, `from` (`path`, and the base lines
`start`–`end` it left), and `runs`, each `[head line, base line, length]` of
lines that moved unchanged once spacing is ignored. Lines inside a block but
outside its runs are edits made as it moved. The page draws a moved block's
unchanged lines as moved, linked to where they came from, and its edits as
additions. The build never needs `moves`.

## Design before lines

The reviewer comes to this page to understand how the change is designed,
more than to read its lines. Lines are evidence; the design is what they will
approve, maintain and extend. So the content leads with design at every
level:

- **`design.json`** states the design of the whole change as an article:
  headed sections of prose, figures, short code excerpts and asides that
  link the decisions and abstractions, covering its shape, the principles
  of the existing architecture it follows or strains, and where the next
  change would go. It is the page's second view, before any chapter. The
  design pass writes it in two runs: a first beside the reading passes,
  from the change itself, and a revise run once the chapters are in
  (`reference/streaming.md`). In a streamed build `design.json` declares
  every decision, starting from the register the orchestrator writes before
  any pass, and the chapters carry them.
- **Every chapter names what it adds to the design**: the `abstractions` it
  introduces or reshapes (types, traits, modules, ports, file formats,
  protocols), with their responsibilities and collaborators, and the
  `decisions` it embodies, each with the alternatives it was chosen over, why,
  and at what cost. The page draws how the abstractions relate as a class
  diagram automatically. The build warns about a chapter with neither,
  unless a decision in `design.json` names it as its `chapter`.
  The Abstractions catalogue lists each abstraction once, merged by name
  across `design.json` and every chapter: the first declaration describes
  it, its collaborators are all of theirs, and it links to every chapter
  that declares it.
- **A passage names what it shows in one strip, and the tour badges where it
  shows each first.** A chapter opens with a strip naming what it introduces and
  decides, its domain terms included. Above each passage, a strip names the
  decisions, abstractions, invariants and risks it carries and the domain terms
  it uses; each opens in place, with its review control where it takes one, and
  the passage in tour order that first shows it badges it "new here". So order
  the passages that a decision's first carrying passage is where it is best
  explained. The catalogues in Reference hold every one of them again, and a
  decision's verdict is the same wherever it is given.
- **Passages are evidence for the design**, chosen to show where a
  responsibility lives or how a decision is enforced, not to walk every hunk.
  Every passage names what it is evidence for (`carries`) and the role its code
  plays in the design (`fit`): a reviewer who reads only the `fit` lines of a
  chapter should be able to trace how the change hangs together. A decision or
  abstraction may also name the passages that carry it, in `carriedBy`, which
  counts as if each of those passages carried it. The build warns about a
  passage without either, and about a decision, an abstraction or a high risk
  that no passage carries, in a chapter or in `design.json`.
- **A passage says what its code cannot.** The code is shown beside the text,
  so a sentence that says what the lines do is wasted on a reader who can
  see them. See "What a passage says".
- **Findings carry a level**: `design` (shape, boundaries, responsibilities,
  dependencies, decisions) or `implementation` (a line that is wrong). Design
  findings are the expensive ones to change later, so they come first.

## What a passage says

These rules are for `essential` passages; "The reading plan" below says
what a lighter passage says. The reviewer reads the code at a passage for
themselves. The text beside it is there for what they cannot get from those
lines:

- **`carries`**: the decisions, abstractions, invariants and risks this
  code is evidence for, by id. The page names each one above the passage and
  links to it, so the passage inherits a decision's alternatives and cost
  instead of repeating them, and each decision and abstraction lists the
  passages that show it.
- **`fit`**: the role the code plays in the design: the responsibility
  that lives here or the decision enforced here, and what in the change
  depends on it. Not who calls it; the chapter's figures draw that.
- **`why`**: why the code is shaped this way: the constraint that forced
  it, the alternative rejected at this spot, and what the slice cannot
  show (how the base behaved, what callers assume, what is deliberately
  absent, which test pins it).
- **`risk`**: what breaks if this code is wrong, how far it spreads, and
  whether it fails loudly or silently. Leave it out where nothing is at
  stake.
- **`checks`**: questions with a falsifiable answer. Each says what to
  look at (`question`), where (`where`, when it is one place) and what
  answer would be a problem (`problem`). "Confirm that X does Y" is not a
  check: it restates the code and has no failing answer.
- **`focus`**: the one or two lines that matter, each with a few words on
  why. The page marks them in the code. Use it where a narrated walk
  through the block would otherwise go: "`<`, not `<=`, deliberately" is a
  pointer, not a paragraph.

**The deletion test.** Before keeping a sentence in `fit`, `why` or
`risk`, ask whether the reviewer could have written it from the lines
shown. If so, delete it, or turn it into a `focus` on the line it is
about.

**Where the why comes from.** The plan's decision log first, when it keeps
one ("The decision log"); then the PR description, commit messages, ADRs,
the plan or work item, prior review findings, and the base copy of the
file. A why that none of them states and the code does not make evident
is not known: raise it as a `question` in `observations`, never as a reason
you inferred.

The build warns about a passage with no `why`, one that carries nothing or
carries an id nothing declares, one that states or carries a risk but has
no `checks`, a `focus` line outside the passage's range, and a passage that
still has the `note` or `check` these fields replaced. It leaves a `note:`
on a `why` that names four or more identifiers from its own lines: read
that passage again with the deletion test.

## The reading plan

A chapter's `passages` are a reading plan: between them, the chapters'
passages place every changed line of every changed file, each in exactly one
passage, in the order the reviewer should read them. A passage has a
**weight**, which says how much it needs to say:

| Weight | Says | The build needs |
|---|---|---|
| `essential` | `title`, `carries`, `fit`, `why` and the rest of "What a passage says" | everything that section asks for |
| `supporting` | a one-line `note`: what the lines show, by the deletion test; `carries` when it is evidence for something | the `note` |
| `routine` | nothing: imports, `mod` lines, formatting | no `note` and no `carries`; one that has either should be `supporting` |
| `bulk` | a `title`, a one-line `note` and the `claim` it is confirmed on; see "Bulk regions" | a `claim` and `spans` in place of `file` and lines |

A passage with no `weight` is `essential`. Give a passage the lightest weight
that is honest: essential where a decision or invariant is enforced or a high
risk lives, supporting by default.

**Ownership.** A changed line is an added head line (`new:n`) or a removed
base line (`old:o`). A removed line *sits before* the head line that follows
it in the diff; one removed after the file's last head line sits before that
last line. A passage on the head side owns the added lines in its
`start`–`end` and every removed line that sits before one of those head
lines, so a passage over a rewritten block owns both halves of it. A passage
with `side: "old"` owns the removed lines in its base range, ahead of any
head-side passage. Unchanged lines inside a passage are context: nothing
owns them and nothing needs to read them. The build emits what each passage
owns as `owns` (`["new:40-118", "old:52-60"]`), with its `number`
(`<chapter>.<passage>`, in reading order), its `chapter`, and its `part`.

**Placement.** Once any chapter declares `passages`, the build warns about
every changed line in no passage, every line in two, every changed file no
passage names (a binary file, or one with no changed lines), and every read
passage whose lines, in the diff's order, have another passage's lines among
them: the tour draws a passage as one unbroken stretch of rows, so a wide
`side: "old"` range across head-side passages is split around them:

```text
placement: src/a.rs: new:12-30, old:4 in no passage
placement: src/a.rs: new:40-44 owned by both engine-p3 and engine-p4
placement: img/logo.png is named by no passage
placement: src/a.rs: engine-p6 reaches across the lines of engine-p7; split it there, so each passage's lines run unbroken
```

A deck whose chapters hold only `stops` is not held to this. It gets one
`note:` saying how many changed lines are in no passage; the tour leaves them
to All files.

**Order.** Chapters follow `explore.json`'s `chapters`, and passages their
list order. A chapter reads in two parts: production, then the tests that pin
it. A **test passage** is one whose file is in the `tests` layer, or one
with `pins`. It names in `pins` what it holds in place: a declared
invariant, decision, abstraction or risk, or `ac-<n>` for entry `n` of
`criteria.json`. A routine test passage needs no `pins`. Test passages sit
after the chapter's last production passage, except that one may sit
straight after the passage that carries what it pins. A family of similar
tests is one passage. A tests-and-records pass writes a chapter's tests part
as `tests-<chapter>.json`, `{ chapter, passages, tests }`, with passage ids
`<chapter>-t<n>`; the build appends its passages to the chapter's and its
`tests` to the chapter's.

**How the tour shows it.** The tour reads each chapter as frames: a file shown whole, folded to the passages read in it, each passage's note in the margin beside its lines. An essential passage gets its full note, a supporting passage its one line and what it carries, and a routine passage its number and a control; a run of adjacent routine passages shares one note and reads with one gesture. The tests part sits under "Tests that pin it". So write a passage over the lines it explains, and let lines it does not explain be a lighter passage of their own.

**What the tests pin.** The build emits `pinnedIn` on every declared
invariant, decision, abstraction and risk and on every criterion: the ids of
the test passages whose `pins` name it. It emits `testsHeld`, `[{ name,
line }]`, on each test passage: the tests the symbol index declares inside
its span. An item is pinned when a test passage pins it, an invariant's
`pinnedBy` names a test, or a criterion's test resolves. The tests part
opens with a pin map: every item the chapter declares or its tests pin, with
its verdict mark, the passages that pin it and the tests named beside it,
and those nothing pins flagged. A heading names the item a run of test
passages pins first, where that first pin changes. The build never reorders
passages: order them by the first item each pins, in the order the chapter
declares them, helpers and fixtures first.

**First used here.** A helper is a declaration other than a test in a
tests-layer file; a fixture is a changed tests-layer file in no language the
symbol index reads. The first test passage in reading order whose changed
lines call a helper, or name a fixture's file (or that holds a test a
`fixture` claim's `loadedBy` names), carries a "First used here" strip, and
no later one does; a passage that owns the helper's declaration does not
count as its use. A helper's entry peeks to its definition, beside the note
or title of the passage that owns its declaration line. A routine owner has
neither, so the entry shows the helper's declaration line and its doc
comment from the code instead. A fixture's entry links to its passage. The
build emits `helpersHeld`, `[{ name, line }]`, on a test passage that holds
no test but declares helpers, in a language whose tests the index finds;
such a passage needs no `pins`. Give a block of shared helpers a supporting
note, written for the reader at the helper's first use: what it sets up or
asserts, not how.

**Families.** A test passage whose tests are near-identical cases is one
family, read as one passage under one `passage:<id>` verdict. The build
aligns every case after the first against the first, token by token, and
**detects** a family when each case is at least 0.7 alike to the first. A
pass may **declare** a looser family with `family: true`; the build
verifies it at a share of at least 0.6 of the first case's calls. A
declared family with a case below that, or with fewer than two tests, is
ignored with a note saying why, and its tests read as ordinary ones; `family`
on a passage that is not a test passage is a warning.

A pass may summarise a family in `familySummary`, `{ outcomes?, columns?,
byTest: { <test name>: { outcome, summary?, cells? } } }`: the outcome each
case expects, copied from its code; when the cases expect more than one
outcome, what each means; when they all expect the same, headings naming
what the cases vary and a cell under each per case. Every value from the
code, in a summary or a cell, is in backticks. The build checks each value
and each outcome against that case's code by its tokens, with strings split
into tokens too, so a value is found beside any punctuation and a run of
tokens such as `fetch arxiv` is found whole, but never as part of a longer
token. A value a case does not hold is a note, shown ✗ on the page; the
family stays. The summary counts towards the deck's words and a way
through's time, not towards the passage's note.

On a family the build emits `familyKind` (`detected` or `declared`),
`everyCase`, the statements every case holds, and `cases`, `[{ name, line,
end, likeness, differs, head?, runs?, firstDiffers?, values? }]`: `differs`
the `[line, from, to]` spans where a case's tokens differ from the first;
for each later case its `head`, the lines from the end of the case before to
its declaration, its `runs`, `{ kind: same|differs, lines, first }`, its
body's lines aligned with the first case's, and `firstDiffers`, the spans of
the first case's lines it changes; with a summary, each case's `values`,
`{ text, at }`, and `familyView`: `outcomes` when the cases expect more than
one outcome, else `scenarios`.

The tour reads a family at full width: the summary first, the cases grouped
by outcome or tabled as scenarios, each case a link to its code and each
value ✓ or ✗, choosing a ✓ lighting it in that case's code until it is
chosen again, one value per family at a time; then the statements every
case holds; then the first case in full and each later case headed by its
name and outcome, showing only the lines where it differs
beside the first case's, the rest folded to "N lines as in the first case".
A later case's folded lines and heading are read with the first case's
lines; opening a fold reads nothing. All files shows every line, the
differing tokens marked.

**Candidates.** `scripts/passages.py {workspace}` writes
`data/passage-candidates.json`: for each chapter `files*.json` assigns files
to (`""` for files it assigns to none), read candidates over its changed
lines, each `{ file, side, start, end, anchor, anchorLine?, lines, test,
family? }`, with `family: "detected"` on a test candidate whose tests form
one,
and the `regions` the build could confirm, each `{ claim, spans, covers,
toRead, problems }` with line counts. Changes at most eight unchanged lines
apart are one candidate (`--gap N` changes it), an isolated removal is an
old-side candidate, and an anchor is a line of the span no other line of the
file holds. A region's lines are in no read candidate, so written as they
stand the two place every line once; a pass orders, merges, splits, weights
and annotates them, and a region whose `problems` it cannot answer is
dropped and its lines read; a `reviewed-record` region whose `problems` ask
for the PR's commits needs them exported. The records' regions and lines
make a closing `records` chapter, written by the orchestrator: each region a
bulk passage, each other candidate a supporting passage with a one-line
note. `--unplaced` proposes read candidates for only the lines no passage
owns.

**Streaming.** `explore.json`'s `pending` lists the chapters still being
written. A pending chapter owns no lines, and placement warnings about the
files `files*.json` assigns to it are notes. List a chapter still written
as `stops` there until a pass rewrites it as passages; "What the build
requires" says what the page shows of it meanwhile.

## Bulk regions

A **bulk passage** confirms lines on a claim the build checks, rather than
asking for them to be read. It has one `claim` and a list of `spans`, each
`{ "file", "side", "start", "end", "anchor" }`. A span with a range needs an
`anchor`, as any passage; a span with only a `file` is the whole file. Two
claims over one file are two bulk passages.

```jsonc
{ "id": "records-b1", "weight": "bulk",
  "title": "The plan, as reviewed",
  "note": "Approved in review 1; lines changed since are left to read.",
  "claim": { "kind": "reviewed-record",
             "review": "meta/reviews/plans/2026-11-21-…-review-1.md" },
  "spans": [{ "file": "meta/plans/2026-11-21-….md" }] }
```

| `claim.kind` | Names | The build checks | It covers |
|---|---|---|---|
| `reviewed-record` | `review`: a changed file | the review's frontmatter `target` is `<type>:<id>` of each span file's frontmatter, its `status` is `complete` and its `verdict` `APPROVE`; `data/commits.json` is present | changed lines whose last commit comes no later, in the PR's commit order, than the last commit that changes the review. No date is compared |
| `generated` | `generator`; `checkedBy`: `{ "ci": name }` or `{ "test": "path::name" }`, as `explore.json`'s `generated` rule says | the CI check passed in `ci.json`, or the test is found and its file names the span file | every changed line |
| `fixture` | `loadedBy`: one or more `path::name` | each test is found, and some test's file names each span file | every changed line |
| `moved` | `from`: `path:start-end` in base lines; one ranged span, where it went | the two compared line by line, ignoring spacing; fewer than half matching is a warning | the lines that match, on both sides |
| `decision-log` | nothing beyond `data/decision-log.json`; one span, the plan | the plan holds one `## Decision Log` line, each entry starts at its `### <id>:` heading inside it, and no two entries overlap | the changed lines of entries a decision adopts |

**Ownership.** A line's owner is the highest of three levels that claims it.
*Explicit*: a `side: "old"` passage's base lines, a `moved` claim's `from`
lines and a `decision-log` claim's log section. *Ranged*: a head-side passage
or ranged span. *Whole file*: a span without a range, over every changed
line of its file nothing above owns. Two owners at one level are a
placement warning. So on a plan file the `decision-log` passage owns the log
section and the `reviewed-record` passage the rest, without overlap, and a
read passage on the same file takes its lines from the whole-file span.

**What is left to read.** The build emits `owns`, `covers` and `toRead` on a
bulk passage, each keyed by path (`{ "meta/plans/….md": ["new:1-2019"] }`),
and `toRead` is `owns` less `covers`. A view that reads `owns` takes a bulk
passage one file at a time through `ReadingFrames.legsOf`. A claim the build cannot verify is a
warning and covers nothing, so every line it owns is left to read. A bulk
verdict reads only what its claim covers; lines left to read are read with
line marks or a file verdict. A chapter of bulk passages and passages over
the `records` layer alone, such as the closing `records` chapter, needs no
figure and no design items.

**A logged decision's lines.** A decision whose `logged` names an entry gets
`logLines`, the entry's changed lines in the plan; its verdict reads them as
well.

**How the tour shows it.** A bulk passage is drawn in each file it owns
lines of. Its note gives its claim in words, links to the evidence, its
spans with their line counts and a Confirmed / Question / Issue control. In
the code, covered lines fold to "N lines covered by the claim · show", and
lines left to read are drawn with an amber edge.

### Word budgets

Every sentence that remains must make the code faster to read, and a
passage never restates what it carries: the strip beside it already links
the decision. The build counts each passage's words against its weight's
budget, leaving out `title`:

| Weight | Prose counted | Budget |
|---|---|---|
| `essential` | `fit`, `why`, `risk`, `checks`, `focus` | 120 words |
| `supporting` | `note` | 20 |
| `routine` | `note` | 0 |
| `bulk` | `note` | 20 |

and the whole deck's prose (overview, design, chapters, ledger, file
summaries and readiness; figures are not counted) against the cap its
`depth` sets:

| `depth` | Deck cap |
|---|---|
| `quick` | 8,000 words |
| `standard` | 20,000 |
| `deep` | 30,000 |

In a deck that uses passages, a passage over its budget, a deck over its
cap and an unknown `depth` are warnings, and a sentence restating a carried
decision is a `note:`. In a deck of stops alone, each stop is held to the
essential budget and all of these are notes. Without a `depth`, one note
says the cap is not checked.

A pass checks its own work with `build.py {workspace} --check --about
<chapter id>,<ledger prefix>`: it prints only the remarks naming those ids,
and their words against the budgets, and writes no page.

## Pictures first

A figure is worth more than any amount of prose about the same thing. A
reviewer takes in a sequence diagram of five steps at a glance, and needs
three readings of the paragraph that says the same. So the content is drawn
first and written second:

- **Every chapter opens with at least one figure**, and usually two or three,
  each chosen by the question it answers ("Choosing a figure"): how what
  the change introduces is put together, the order things happen in, the
  state it leaves behind, the decision it makes, or what is different. The
  build warns about a chapter without one.
- **The overview opens with the change at a glance**: usually a before/after
  comparison of the part of the system the PR changes. The build warns if it
  is missing.
- **A passage whose point is structural carries a figure**: a call order, a
  layout on disk, a branch in a decision. A drawing too wide for the
  column beside the code is shown across the row, above the code.
- **Prose says what the figure cannot**: why the design is this way, what
  could go wrong, and what to check. If a paragraph describes boxes and
  arrows, draw the boxes and arrows and delete the paragraph.
- When a mechanism deserves more than a static figure (a reviewer would want
  to vary the inputs and watch the outcome), build a custom view
  (`reference/custom-views.md`).

## Writing rules for every prose field

- British English. The reader is a senior engineer fluent in the stack, deciding
  whether to merge and preparing to own the code.
- Markdown, inline only unless stated: backticks on every identifier, path and
  literal, and around anything in angle brackets (`<version>` unquoted is read
  as an HTML tag and vanishes); no headings; no emoji (the page renders
  severity as chips). Diagrams go in figures, not in ASCII art.
- Keep `purpose` to 2–3 sentences and `mechanism` to about 120 words when a
  figure carries the mechanism, which it should.
- Lead with the point; 1–3 sentences per field of a passage. Quantify. Name
  specifics (`store.rs:212`, not "the relevant code").
- Use the PR's own domain terms, one term per concept, exactly as the code
  names them. Define each in its chapter's `domain`. The page names the
  chapter's terms in its opening strip, and shows a term at every passage whose
  code names its `code` identifier or whose text uses the term, unless an
  abstraction there already names it. Each meaning opens on its own, so it
  must stand on its own; a passage need not define a term it uses.
- Refer to a passage by its id (`claims-p3`) and to a chapter as chapter
  `claims` or the `claims` chapter, in backticks. The page replaces each with
  a link named by the passage's number and title or the chapter's title, so
  never write a passage number or a chapter title out by hand. The build warns
  about a passage or chapter named this way that does not exist.
- State only what was verified by reading the code. Mark the rest unverified,
  or make it a `question`.

## What the build requires

`scripts/build.py` exits 1 while any `warning:` remains, and prints each one
with the file or item it concerns. A `note:` may stand and does not fail the
build. Before it checks anything else, the build makes sure the page can use
the content, and leaves out what it cannot:

- every content file is valid JSON of the kind shown here: an object, or an
  array for `ledger*`, `files*`, `findings`, `breaking`, `accepted-risks`
  and `criteria`;
- a chapter has an `id`; a passage has `id`, `file`, `start` and `end`; a
  ledger row has `id`, `file` and `line`; a file summary has `path`; a
  finding, a finding check and an accepted risk have an `id`. Line numbers
  are whole numbers, not text;
- a collaborator given as an object has a `name`;
- a field holds the kind of value shown here: text for an `id`, `file`,
  `where` or `anchor`, a whole number for a line, a list of ids for
  `findings`, `refs`, `pinnedBy`, `carries`, `carriedBy` and `pins`. A
  field of the wrong kind is reported and ignored; `null` is read as absent;
- an article section has an `id`, a `heading` and a list of `blocks`; a
  block's `kind` is `prose`, `figure`, `code` or `aside`, and a code block
  has `file`, `start`, `end` and `anchor`. A malformed section or block is
  reported and left out. The build also warns about a `design.json` with no
  `article`, an article with no figure, an excerpt longer than 15 lines or
  outside its file, and an aside that names an id nothing declares; a prose
  block over 150 words is noted;
- a field whose values this document lists with `|` between them holds one
  of those values: `side`, `weight`, `status`, `assessment`, `holds`,
  `level`, `verdict`, `triage`, `risk`, `severity`, `state`, a check's
  `status`, and every `tone`. An abstraction's `kind` is free text;
- once any chapter declares `passages`, every changed line is in exactly
  one passage and every changed file is named by one; a supporting passage
  has a `note`, a routine one neither a `note` nor `carries`, and a test
  passage that is not routine has `pins` naming what is declared, and sits
  in its chapter's tests part. "The reading plan" sets these out;
- each passage keeps to its weight's word budget and the deck to its
  depth's cap, as "Word budgets" sets out.

**A partial deck.** A chapter `explore.json`'s `pending` lists is a
placeholder: whatever its file holds, a stub of `{ "id", "title",
"oneLiner" }` or a pass's output half written, the page gets only those
three fields, in `content.json`'s `pending`, and the build checks nothing
else in it. A pending chapter with no file, or none it can read yet, is
listed under its id, with a note. It and every id named as its own
(`<chapter>-…`, or that after `d-`, `a-` or `P-`) count as known: a
reference to one, in prose, a `carriedBy`, `carries`, `pins`, `link`,
aside, path `reads`, finding link or readiness `ref`, is a note. So is a
decision or abstraction that nothing carries yet whose `chapter` is pending
or whose `carriedBy` names one of its passages, a collaborator with no kind,
and a missing `readiness.json`; and the build notes how many chapters are
pending. `--check --about <ids>` builds the chapters it names in full,
pending or not, so a pass checks its own chapter before it leaves
`pending`.

## References the build checks

Every citation must open something. `scripts/build.py` warns about:

- a `where` (or a breaking change's `changelog`) that is not `path:line` or
  `path:start-end`, that names a file the PR does not change, that matches
  more than one changed file, or whose lines fall outside the file. A path
  may be a suffix (`store.rs:212`) only while it matches one changed file;
- a test in `pinnedBy`, a ledger row's `tests` or a chapter's `tests` whose
  file the PR does not change, whose name does not appear in that file at
  head, or whose `line` falls outside it. Write tests as `path::name`; only
  the last `::` segment is looked for;
- a `chapter` on a file summary, a figure box, a module-map box, an
  abstraction or a decision that names no chapter;
- prose that names a passage or chapter that does not exist, or a backticked
  decision or abstraction id (`d-…`, `a-…`) that nothing declares;
- a `carriedBy` that names a passage the tour does not have;
- an observation's `sameAs`, `extends` or `distinctFrom` that names no
  finding, or a `sameAs` that names a prior finding: a repeat of a prior
  finding goes in that finding's `findingChecks` note, never in
  `observations`;
- two findings, at least one of them an observation, that cite overlapping
  lines of one file without being linked by `sameAs`, `extends` or
  `distinctFrom`;
- a `duplicateOf` that names anything but a prior finding, or a chain of
  them that comes back on itself: those findings are left apart;
- a bulk passage's claim that does not hold, as "Bulk regions" sets out: a
  review that is not a changed file, does not approve, is not complete or
  targets another record; a CI check that did not pass; a test not found,
  or whose file does not name what it vouches for; a move that mostly does
  not match; a decision log whose entries moved or overlap.

**One findings set.** The page shows the prior findings, the reading passes'
observations and the design pass's as one set in **Findings**, each with its
source. A `sameAs` group is shown once, as the first in tour order, with the
chapters that also raised it, and the others' ids still lead to it. A
cluster of prior findings is one card too, led by its first, with every
member's lenses and place; a verdict on any member before the merge carries
to it, and one that disagrees stays in sight. An
observation id may be cited wherever a finding id may: a passage's `findings`,
a risk's `refs`, a ledger row's `findings`. A chapter's old `ownNotes` are
still read, each as a finding `N-<chapter>-<n>`, with a note that
`observations` is the new name.

Prose that names a declared decision, abstraction or invariant id, bare or
in backticks, links to its entry in Reference, named by what it says.

The workspace holds only the files the PR changes, so a citation into an
unchanged file cannot be checked or opened: the page shows it as plain text
and the build reports it in a note as *not a changed file; unverified*.

A changed file is carried whole, so any line of it can be cited and shown,
with two exceptions: a lockfile or generated file, and a file of more than
20,000 lines. Of those the page holds only the five lines either side of
each change. A passage or ledger row on other lines is a warning, since the
page cannot show them, and a test named there is noted as unverified.
Keep one only when the point cannot be made from a changed file, and verify
it by hand.

## Anchors

Line numbers alone go stale without anyone noticing: a range a few lines off
still falls inside its file, and when the PR's head moves every passage below
the edit points at other code. So each passage, ledger row, article excerpt and
answer cite quotes the code it stands on. The `anchor` is a piece of one line, copied from
the code and never retyped or paraphrased, that no other line of the file
contains: a signature, a constant's declaration, the call a ledger row is about.
Spacing is ignored. A passage's, excerpt's or cite's anchor sits on its `start` line, or
on `anchorLine` when the range opens on a comment, an attribute or a line that
is not distinctive; a ledger row's sits on its `line`.

The build compares each anchor with the code and warns when:

- there is none: every passage, ledger row and excerpt needs one;
- it is on one other line of the file: the code moved, and the warning gives
  the shift. `build.py --reanchor` applies every such move, shifting
  `start`, `end`, `anchorLine`, `line` and a passage's or excerpt's `focus`
  lines together and rewriting the content files, `design.json` and a cite's
  `where` in `answers.json` included;
- it is on several lines: choose a line only that code has;
- it is nowhere in the file: the code changed, so read it again and rewrite
  the passage or row.

Re-anchoring restores the position, not the prose. A passage that moved cleanly
may still describe lines that were edited, so after a head move check each
moved passage's range and `focus` lines against the new diff before trusting
what it says.

## The decision log

A plan implemented by implement-plan ends with a `## Decision Log`: each
choice the implementer could have made differently, the alternatives, why,
what it costs, and anchors where the code enforces it.
`scripts/decision_log.py` reads it into `data/decision-log.json`. When the
PR's plan keeps one, the passes verify it rather than reconstruct the
reasons:

- every active entry is adopted by exactly one decision, which names it in
  `logged` and takes its `alternatives`, `rationale` and `consequences` from
  the entry, tightened but never contradicted. A superseded entry is
  history, and is never adopted;
- `logCheck` says what the code shows at the entry's anchors: `holds`;
  `drifted`, when it does something else there; `not-enforced`, when the
  anchor is there but nothing there enforces the choice; or `not-found`,
  when an anchor is not in its file at head. `logNote` says what was seen,
  for any but `holds`;
- a logged reason is sourced: never raise a `question` about it;
- a decision the code embodies that no entry records is declared without
  `logged`, and the page marks it *not in the log*.

A plan without the section is normal. No file is written, the reasons are
reconstructed as before, the build says nothing about it, and the Readiness
gate reads *no decision log*. A plan with the section and no entries is an
empty log, so every decision found is *not in the log*.

The build warns about an active entry no decision adopts, or two adopt; a
`logged` that names no entry or a superseded one; a logged decision without
`logCheck`; a `logCheck` the anchors contradict (`not-found` while every
anchor is in its file, or anything else while one is not); a `logged` in a
PR with no log; and an entry whose lines in the plan moved since it was
read (run the script again). It notes problems in the log itself, decisions
not in the log, and an anchor in a file the PR does not change
(*unverified*). A verdict on a logged decision also reads its entry's lines
in the plan.

## Symbols and context

The build indexes the declarations in every changed file, so the page can
peek an identifier in its code to where it is defined. The index is built
from `data/diff.json` with every build, never authored, and written to
`symbols.json` beside `diff.json` in the hosted layout, or inlined in the
standalone page.

- **Languages.** Rust, Python, JavaScript and TypeScript, Go and shell, told
  apart by file suffix. Other files, binary files and bulk files kept only
  in part are not read.
- **Kinds.** `function`, `type` (a struct, enum, union, type alias,
  TypeScript interface or Go type), `trait` (a Rust trait or Go interface),
  `constant`, `module`, `macro`, `class` and `test` (a Rust `#[test]`, a
  Python `test_` function, a JavaScript `test(` or `it(` call, a Go
  `TestX(t *testing.T)`).
- **Extents.** Each declaration runs to the end of its block: its matching
  brace, skipping strings and comments, or in Python the last line indented
  deeper than its `def` or `class`. A declaration with no body ends on its
  own line. A method is qualified by its `impl`, trait, class or Go receiver.
  A Rust `impl` block is indexed as a block of kind `impl`, named for the
  type it implements: it encloses its methods but is never a definition.
- **Enclosing blocks.** A passage's enclosing block is the smallest
  declaration on its side that holds all its lines. The tour offers to open
  it in place when part of it is folded.
- **Both sides.** Every head declaration is indexed. A base declaration is
  indexed where the head has no twin of it (same kind, name and qualifier in
  the same file) or where it holds a removed line.
- **Budget.** Above 300 KB the outside excerpts are left out first, then
  the base declarations, and the build notes each.

An identifier in a code row links to its definition only when it is used the
way that definition is: called (`name(`, `.name(`, `name!(`), type-shaped (an
upper-case initial) or path-qualified (`Type::name`, `module::name`). A
parameter or closure argument of the enclosing function never links, and
another local binding (a `let`, a loop variable, a pattern) links only where
it is called. The peek lists where the PR uses the name: code lines in its
changed files of the definition's language, outside strings and comments,
that can be that definition. A method counts `Type::name` (and `Self::name`
inside its type) and a method call `.name(` in a file holding no other
definition of the name; a free function or type counts its bare uses and
paths through its module. When several definitions share the name, the peek
says so.

**Outside the changed files.** `scripts/export_definitions.py` reads the
head commit from the local repository and writes
`data/outside-definitions.json`: the definitions in files the PR leaves
alone of the names its added lines call (`name(`, `Type::name(`,
`module::name(`, `name!(`) or name as types (`CamelCase`), and no changed
file declares. A method call through a value (`.name(`) and an attribute
(`#[derive(…)]`) want nothing. Each definition carries an excerpt to its
block's end or 40 lines; a name with more than three definitions is left
out as ambiguous. It reads through jj whenever a jj workspace holds the
directory it runs in, colocated or not, and through git otherwise, from the
repository's root, so a jj workspace nested in a git checkout never reads
the outer repository. It never reads `.git`, `.jj`, `node_modules`,
`target`, `.venv`, `vendor` or the workspace's tmp directory. When the head
is not local it names the head and how to fetch it, and writes nothing.
The build uses the file only when its `head` is `pr.head`, and notes it
otherwise; the peek marks these definitions "unchanged by the PR".

## `explore.json`

```jsonc
{
  "title": "PR 170 Review Desk",              // page name: 2–4 words, no explanation
  "pr": {
    "number": 170, "title": "…", "author": "…",
    "repo": "owner/name",                     // gives the GitHub links
    "head": "<sha>", "base": "<merge-base sha>", "branch": "…", "commits": 81
  },
  "depth": "quick|standard|deep",             // the depth agreed with the user; it sets the deck's word cap
  "chapters": ["identity", "claims", "…"],    // reading order; others follow by name
  "layers": [                                 // optional; default: prod, tests, build, records
    { "id": "prod", "label": "Production code", "match": ["^src/"] },
    { "id": "rest", "label": "Everything else", "fallback": true }
  ],
  "pathAliases": [["very/long/prefix/", "prefix/"]],
  "ledger": {
    "title": "Deletion ledger",               // rail label and eyebrow
    "short": "Removals",                      // top-bar meter label
    "heading": "Every place the launcher deletes something",
    "lede": "…",                              // optional extra sentence
    "noun": "production call site",
    "facets": [{ "key": "root", "label": "Root" }],
    "labels": { "context": "Lock held", "concurrency": "Race", "guards": "Guards", "onFailure": "On failure" }
  },
  "findings": { "source": "review-1", "title": "Review-1, re-checked against the code" },
  "tour": { "lede": "One sentence on the arc of the chapters." },
  "pending": ["engine"],                      // optional: chapters still being written; see The reading plan
  "generated": [{                             // optional: files a tool writes; see Bulk regions
    "match": "^api/.*\\.txt$", "generator": "cargo public-api",
    "checkedBy": { "ci": "public-api" }       // or { "test": "path::name" }
  }],
  "views": ["prune-simulator.js"]             // optional order for views/*.js
}
```

Layers decide the attention map's grouping. Rules are regular expressions
tried in order; the `fallback` layer takes what nothing else matches. The
`prod` layer id is what "production lines only" sizes by.

## `design.json`

```jsonc
{
  "title": "How the change is designed",       // optional heading
  "summary": "md, 3–5 sentences: the shape of the change in design terms: the new abstractions, how responsibility is divided, which way dependencies run, and what makes it safe or testable. Bold the key abstractions. It opens the Design view and the overview's design teaser.",
  "article": [{                                // the Design view, read top to bottom
    "id": "shape",
    "heading": "≤ 8 words: the point of the section",
    "blocks": [
      { "kind": "prose", "md": "md, ≤ 150 words" },
      { "kind": "figure", "figure": { /* any figure; see Figures */ } },
      { "kind": "code", "file": "path", "side": "new",
        "start": 40, "end": 52, "anchor": "pub trait Disk",
        "anchorLine": 41, "focus": [{ "line": 44, "why": "…" }],
        "caption": "md, 1 sentence: what to notice" },   // ≤ 15 lines
      { "kind": "aside", "refs": ["d-claim-heartbeat", "a-design-store"] }
    ]
  }],
  "figures": [ /* the architecture, chosen by the guide; a before/after compare */ ],
  "abstractions": [ /* system-level ones no single chapter owns; same shape as a chapter's, with "carriedBy" */ ],
  "decisions": [ /* every decision in a streamed build, cross-cutting ones otherwise; same shape as a chapter's, with
                    "chapter" if one owns it or shows it first, "carriedBy", and "replaces": ["d-old"] for the decisions it merges */ ],
  "principles": [{                              // the existing architecture's rules, from CLAUDE.md, ADRs and the code
    "principle": "Ports and adapters: core logic reaches I/O only through ports",
    "verdict": "holds|strained|broken",
    "evidence": "md, ≤ 2 sentences, with finding ids where they apply",
    "where": "path:line"
  }],
  "extension": [{                               // for owning it: where the next change goes
    "change": "Support a group-shared root", "where": "path:line", "how": "md, ≤ 2 sentences"
  }],
  "observations": [ /* the design pass's own findings, ids D-NN; same shape as a chapter's */ ],
  "signOff": "md: the question to answer about the design as a whole"
}
```

The article reads as one piece, and someone who reads only it should be able
to explain the change's shape, its key decisions and where the next change
goes. The arc is recommended, not enforced: the problem and the system
before; the shape after; one section per central idea; the fit with the
existing architecture; where the next change goes. Lead with figures and use
an excerpt only where a few lines show the shape better than a picture: an
excerpt is quoted and anchored like a passage, but claims no lines as read, and
one longer than 15 lines belongs at a passage. An aside names decisions,
abstractions or invariants by id and links each to its entry in Reference.
`principles` and `extension` are drawn as tables in the Decisions
catalogue; say what matters about them in the article.
`examples/design-article.json` is a real article at the standard expected,
from the design pass for PR 250: eight sections in the recommended arc,
four figures, two short excerpts and an aside in most sections.

Declare each decision once, in `design.json` or in the chapter that owns
it. One declared in both is a warning that names both places. When two
decisions turn out to be one, keep one and list the others' ids in its
`replaces`. A verdict given to a replaced decision then carries over once,
with its note and head, and an address of the replaced decision opens the
one that replaced it. A replaced id that is still declared is a warning.

## `readiness.json`

Written last, from the reconciled findings, the design assessment and CI.
**Readiness**, the first view under Decide, shows it above the gates the page
works out for itself (CI, design decisions, fit with the architecture,
findings, high-risk files, invariants, criteria, breaking changes, accepted
risks, the ledger and chapters, each `met`, `needs-you` or `not-met`) and the
reviewer's own verdict.

```jsonc
{
  "recommendation": "approve|request-changes|comment",
  "summary": "md, ≤ 3 sentences: the assessment behind it",
  "conditions": [{
    "when": "before-merge|would-improve",
    "text": "md: what has to happen",
    "refs": ["R1-06", "claims-i1", "d-claim-heartbeat"]   // findings, invariants, decisions, passages or chapters
  }]
}
```

The build warns when the file is absent, and about a `ref` that names no
finding, observation, declared item, passage or chapter.

## `overview.json`

```jsonc
{
  "figures": [ /* the change at a glance: one or two figures, see Figures */ ],
  "lede": "md, 2 short paragraphs: what the PR does and the headline assessment",
  "whatChanges": "md bullet list: one bullet per concept, bold label first",
  "paths": [{
    "title": "Merge decision",
    "body": "md, numbered steps through the page",
    "reads": ["design", "chapter:guard", "findings", "readiness",
              { "ref": "view:guard-explorer", "minutes": 10 }]
  }]
}
```

`reads` lists everything the path has the reviewer read, and the page times
the path from it: prose at 200 words a minute, 45 seconds a figure, code at
the reviewer's own pace or the planning rate until there is one. The kinds of
reference are:

- `design`: the article.
- `chapter:<id>`: a chapter whole.
- `chapter:<id>:figures`: its figures and opening prose alone.
- `chapter:<id>:tests`: its tests part, each passage's prose and the lines
  it owns.
- `passage:<id>`: one passage, its prose and the lines it owns.
- `decisions`, `invariants`, `findings`, `ledger`, `readiness`: those
  catalogues.
- `layer:<id>`: the changed lines of a layer that no passage owns.
- `view:<id>`: a custom view, with the `minutes` it takes, since a view has
  no words or lines to count.

A reference read twice, or a chapter's part read with the whole chapter, is
counted once. The build warns about a reference nothing declares and a path
with no `reads`. Leave out `time`: the page works it out.

## `chapter-<id>.json`

```jsonc
{
  "id": "claims",
  "title": "Version claims",                  // ≤ 5 words, a label not a teaser
  "oneLiner": "…",                            // ≤ 25 words: what this code does
  "figures": [ /* at least one; shown first, before any prose. See Figures */ ],
  "abstractions": [{                          // what this chapter adds to the design
    "id": "a-fresh-versions", "name": "FreshVersions",
    "kind": "type|trait|enum|module|port|adapter|function|file format|protocol",
    "status": "new|changed|removed|existing",
    "responsibility": "≤ 25 words: what it is for, in domain terms",
    "collaborators": ["Clock", { "name": "Disk", "kind": "port", "relation": "implements" }],
                                              // what it relates to: an abstraction's name, or an
                                              // object. "kind" is needed for one that is not an
                                              // abstraction. "relation" is implements|extends|
                                              // owns|holds|uses, and "uses" when left out
    "where": "path:line",
    "carriedBy": ["claims-p5"]                // optional: passages that carry it without naming it
  }],
  "decisions": [{                             // design choices this chapter embodies
    "id": "d-claim-heartbeat", "decision": "≤ 15 words: what was chosen",
    "alternatives": ["what it was chosen over"],
    "rationale": "md: why",
    "consequences": "md: what it costs, and what it makes easy or hard later",
    "where": "path:line", "adr": "path to an ADR, if one records it",
    "assessment": "sound|questionable|unsound", "note": "md: the reading pass's view, ≤ 2 sentences",
    "carriedBy": ["claims-p1"],               // optional: passages that carry it without naming it
    "logged": "D3",                           // optional: the decision-log entry this verifies
    "logCheck": "holds|drifted|not-enforced|not-found",
                                              // with logged: what the code shows at the entry's anchors
    "logNote": "md, ≤ 2 sentences: what the code shows, unless it holds"
  }],
  "purpose": "…",                             // md, 2–3 sentences: the problem it solves
  "mechanism": "…",                           // md, ≤ ~120 words: what the figures cannot show
  "beforeAfter": [{ "aspect": "…", "before": "…", "after": "…" }],
  "domain": [{ "term": "version claim", "meaning": "≤ 25 words", "code": "VersionClaim" }],
  "invariants": [{
    "id": "claims-i1", "text": "…", "where": "path:line",
    "pinnedBy": ["path/to/test.rs::test_name"],
    "holds": "yes|partly|unsure", "why": "md, only when partly or unsure"
  }],
  "risks": [{ "id": "claims-r1",              // needed on a high risk, so a passage can carry it
    "level": "high|medium|low", "text": "md", "where": "path:line", "refs": ["R1-06"] }],
  "passages": [{                              // the reading plan, in order; see The reading plan
    "id": "claims-p1", "file": "path", "side": "new", "start": 120, "end": 160,
    "weight": "essential",                    // essential|supporting|routine|bulk; essential is the default
    "anchor": "fn claim_version(",            // code copied from the anchor line; see Anchors
    "anchorLine": 124,                        // optional: the line it is on; defaults to start
    "title": "≤ 8 words",
    "carries": ["d-claim-heartbeat", "claims-i1"],
                                              // ids of the decisions, abstractions, invariants and
                                              // risks this code is evidence for; at least one
    "fit": "md, 1–2 sentences: the role this code plays in the design: the responsibility that lives here or the decision enforced here, and what depends on it. Not who calls it",
    "why": "md, 1–3 sentences: why it is shaped this way: the constraint, the alternative rejected here, what these lines cannot show",
    "risk": "md, optional, 1–2 sentences: what breaks if this is wrong, how far it spreads, loudly or silently",
    "checks": [{                              // needed when the passage states or carries a risk
      "question": "md: something with a falsifiable answer",
      "where": "path:line, optional: where to look",
      "problem": "md: the answer that would be a problem"
    }],
    "focus": [{ "line": 131, "why": "md, ≤ 20 words: why this line matters" }],
                                              // optional: lines inside start–end, marked in the code
    "figure": { /* optional, one figure shown beside the code; see Figures */ },
    "findings": ["R1-06"]
  }, {
    "id": "claims-p2", "file": "path", "start": 3, "end": 9, "anchor": "pub mod claim;",
    "weight": "supporting", "note": "md, one line: what these lines show"
  }, {
    "id": "claims-p3", "file": "path", "start": 1, "end": 6, "anchor": "use crate::claim::",
    "weight": "routine"                       // no note, nothing carried
  }, {
    "id": "claims-p9", "file": "tests/claims.rs", "start": 40, "end": 118,
    "anchor": "fn a_stale_claim_is_retaken(", "weight": "supporting",
    "note": "Six cases; only the age differs.",
    "pins": ["claims-i1", "ac-4"],            // what the test holds in place; needed on a test passage
    "family": true,                           // optional: declares a looser family of cases; the build verifies it
    "familySummary": {                        // optional, on a family: values from the code in backticks, each checked
      "outcomes": { "E_STALE": "≤ 10 words" },  // when the cases expect more than one outcome
      "columns": ["≤ 4 headings"],            // when they all expect the same
      "byTest": { "a_stale_claim_is_retaken": { "outcome": "E_STALE", "summary": "≤ 15 words", "cells": ["one per column"] } }
    }
  }],
  "tests": [{ "file": "path", "name": "test_fn", "line": 123, "proves": "≤ 20 words" }],
  "findingChecks": [{                         // every prior finding in this chapter's area not re-checked in finding-checks.json
    "id": "R1-06", "verdict": "confirmed|partly|disputed|unverified",
    "note": "md, ≤ 3 sentences: what the code shows",
    "triage": "block|fix-now|follow-up|drop", // a recommendation; the reviewer decides
    "level": "design|implementation",         // design: shape, boundaries, dependencies, decisions
    "duplicateOf": "R1-07"                    // optional: this prior finding says what that one says; it then needs no verdict of its own
  }],
  "observations": [{                         // what this pass found that no prior finding says
    "id": "P-claims-01",                      // P-<chapter>-NN; the design pass writes D-NN
    "severity": "critical|major|minor|suggestion|question",
    "level": "design|implementation",
    "title": "≤ 12 words",
    "summary": "md, ≤ 3 sentences",
    "where": "path:line or path:start-end",   // optional; without it the finding is general
    "extends": "R1-06",                       // optional: adds to that finding without repeating it
    "sameAs": ["P-store-02"],                 // optional: another pass's observation of the same thing
    "distinctFrom": ["R1-07"]                 // optional: a finding at overlapping lines that is different
  }],
  "signOff": "md, 1–2 sentences: the question to answer before signing this chapter off"
}
```

`examples/chapter-version-claims.json` is a real chapter at the expected
standard: three chapter figures (a timeline, a sequence diagram and a tree),
three abstractions, two decisions with their alternatives and costs, a figure on
a passage, an anchor on every passage, and a level on each finding check. Each
of its essential passages says what it carries, why its code is shaped as it
is, what is at risk and how to check it, with the lines that matter marked,
and none says what the code does; a supporting passage, a routine one and a
tests part that pins an invariant show the lighter weights. Essential
passages cover what a reviewer must read to own the chapter; ranges of 10–60
lines read best, and the rest of the chapter's lines go to supporting and
routine passages. A passage may sit on unchanged
lines of a changed file when the change cannot be understood without them.

A chapter written before passages holds a `stops` list instead. The build
still reads it, as essential passages with the same ids (`<chapter>-s<n>`);
a chapter that holds both is reported, and its `stops` are left out.

## Figures

The page draws every figure from data, laid out and coloured for light and
dark themes, each shown where it explains something: in the overview, the
Design view, its chapter or its passage.

### Choosing a figure

Choose by the question a reviewer has, not by the subject. The guide the
diagram skills keep, at `{skill dir}/../draw-diagram/reference/choosing.md`,
gives the question each kit diagram answers, how to tell neighbouring
kinds apart, and which views go together for a new abstraction, a
lifecycle, a schema change, anything that handles a secret, a parser or a
change in how code is organised. Read it before sketching a chapter's
figures.

Two kinds are this page's own, and the guide does not cover them:

- `compare`: the same part of the system before and after, as two figures
  of any kind side by side. The overview usually opens with one.
- `svg`: the rare picture nothing else draws.

`flow`, the page's old boxes and arrows, is no longer drawn, and the build
warns about one. What it showed is a `block-diagram`, or better the kind
the guide names for it.

### How the page draws them

Pressing boxes in a diagram that has arrows traces them, those a box sends
in one colour and those it receives in another, and dims the rest; pressing
a box again drops it from the trace, and Esc clears it. A box with a `link`
opens it from its own ↗ control, not from the box.

Under every figure the kit draws is a legend, closed until the reviewer
opens it, headed by the kind of diagram it is: what each symbol of that notation means, drawn as it appears in
the figure, with the symbols the figure does not use behind a switch, and
how to trace and open things. The build writes it. So a caption never
needs to explain the notation: it says what to notice.

Every figure has:

```jsonc
{ "id": "claims-f1",                          // unique across the page
  "kind": "class-diagram|object-diagram|domain-model|context-map|component-diagram|package-diagram|deployment-diagram|c4-diagram|entity-relationship-diagram|dependency-graph|data-flow-diagram|sequence-diagram|state-machine|activity-diagram|flowchart|decision-tree|byte-field-diagram|railroad-diagram|block-diagram|tree|matrix|timeline|compare|svg",
  "title": "≤ 8 words: the point, not the topic ('Start-up claims before any lookup')",
  "caption": "md, 1–2 sentences: what to notice",
  "wide": false }                             // optional: span the full row; a drawing too wide for half of it does anyway
```

| Kind | Draw it for | Shape |
|---|---|---|
| `class-diagram` | How types relate: what implements, extends, owns, holds or uses what | A UML class diagram: classes with stereotypes, attributes and operations, and the six relationships with multiplicities and roles; drawn by the diagram kit |
| `object-diagram` | One case at one moment: a worked example, an edge case, what is on disk | A UML object diagram: named instances with their values, and the links between them; drawn by the diagram kit |
| `domain-model` | The domain a change models and its boundaries | Aggregates as boundaries around their root, entities and value objects, with services, repositories and events beside them; the kit remarks on a broken aggregate rule |
| `context-map` | Whose model sets the terms between bounded contexts | Contexts joined by upstream and downstream relationships and the pattern each side follows; the kit remarks on a strategic smell |
| `component-diagram` | The replaceable parts and the interfaces they plug together through | A UML component diagram: components, subsystems, and provided and required interfaces; drawn by the diagram kit |
| `package-diagram` | How the source is organised and which package may use which | A UML package diagram: nested folders with dependencies, imports, accesses and merges; drawn by the diagram kit |
| `deployment-diagram` | What runs or lives where, and what crosses a boundary | A UML deployment diagram: nested nodes, the artefacts on them, communication paths; drawn by the diagram kit |
| `c4-diagram` | The big picture: who uses the system, what it works with, and its containers | A C4 context or container diagram; drawn by the diagram kit |
| `entity-relationship-diagram` | What is stored and how it relates; what a migration changes | A crow's foot diagram: entities with their attributes, types and keys, and how many at each end of every relationship; drawn by the diagram kit |
| `dependency-graph` | What depends on what: modules, crates, packages, layers | Nested boxes joined by UML dependencies, with every cycle marked; drawn by the diagram kit (see "Diagrams the kit draws") |
| `data-flow-diagram` | Where data goes, what handles and keeps it, and which trust boundaries it crosses | Processes, stores and external entities joined by named flows, inside dashed trust boundaries; the kit lists every flow that crosses one; drawn by the diagram kit |
| `state-machine` | A lifecycle: the states one thing can be in and what moves it between them | A UML state machine: states with `entry`, `do` and `exit`, transitions labelled `event [guard] / action`, initial and final states, choices, composite states; drawn by the diagram kit |
| `activity-diagram` | What is done, in what order, and by whom; what runs in parallel | A UML activity diagram: actions, decisions and merges, forks and joins, in swimlanes when it has partitions; drawn by the diagram kit |
| `flowchart` | A procedure step by step, with its loops and where paths rejoin | Terminators, processes, decisions with the question inside, inputs and outputs, subprocesses; drawn by the diagram kit |
| `decision-tree` | Which conditions lead to which outcome: every case of one decision | Questions, the answers branching from each, and the outcome every path ends in; drawn by the diagram kit |
| `byte-field-diagram` | How a binary format, a wire frame or a register is laid out | Fields side by side on a scale of bits or bytes, wrapped into rows, with a broken row for a field of no fixed size; drawn by the diagram kit |
| `railroad-diagram` | What a grammar, a command line or a pattern accepts | One track per rule: terminals and references to rules joined by rail, with branches for choices, bypasses for optional parts and loops for repeats; drawn by the diagram kit |
| `block-diagram` | How a few things connect when no kind above fits: a derivation, a pipeline of transformations | Named boxes, optionally grouped, joined by labelled arrows; it has no rules of its own, so reach for it last; drawn by the diagram kit |
| `sequence-diagram` | Protocols, start-up order, lock ordering, races, retries: one scenario, in time order | A UML sequence diagram: lifelines, numbered messages with replies, activation bars, `alt`, `opt`, `loop`, `par` and `break` frames, notes; drawn by the diagram kit |
| `tree` | Layouts on disk, config trees, module trees, what a run leaves behind | An indented listing with added, removed, changed and kept states; drawn by the diagram kit |
| `matrix` | Decision tables, permission and configuration matrices, gates | A table of rows by columns, each cell a short outcome with a tone; drawn by the diagram kit |
| `timeline` | Ages, windows, timeouts, backoff, ordering in time | An axis (linear or log) with spans in lanes and labelled marks; drawn by the diagram kit |
| `compare` | Anything the PR changes shape: before on the left, after on the right | Two figures side by side |
| `svg` | The rare picture none of the above can draw | Inline SVG you write; use `currentColor` and `var(--ink)`, `var(--accent)`, `var(--bad)`, `var(--ok)` so it works in both themes |

```jsonc
// compare
{ "kind": "compare", "before": { /* any figure */ }, "after": { /* any figure */ } }

// svg
{ "kind": "svg", "svg": "<svg viewBox='0 0 600 200'>…</svg>" }
```

### Diagrams the kit draws

A figure whose `kind` is a notation one of the `draw-*` skills draws is
written in that notation's own terms, checked and laid out by the diagram
kit when the page is built, and drawn by the kit's renderer. Today those
are the kinds in the table above that say "drawn by the diagram kit".

- Write it as the notation's reference says. Each kind has a skill beside
  this one, named `draw-<kind>` (`draw-state-machine` for `state-machine`,
  `draw-flowchart` for `flowchart`, and so on). Its notation reference is
  the spec, and beside it is an example at the standard expected: for a
  class diagram, `../draw-class-diagram/reference/notation.md`. A kit
  diagram takes the same `id`, `title`, `caption` and `wide` as any
  figure.
- A `matrix` and a `tree` are drawn as a table and a listing, in HTML, so
  they reflow and scroll as text does; a `timeline` is a drawing. In a
  tree's items, write `link` where this page once took `where`.
- A sequence diagram is one scenario written as a call tree: a call holds,
  as its `steps`, what its receiver does before answering, and its `reply`
  if what comes back matters.
- Every element may carry a `status` (`new`, `changed`, `removed`,
  `existing`), a `tone` (`risk`, `ok`) and a `link`.
- A `link` is where the element lives: `path:line` opens the file,
  `chapter:<id>` opens a chapter, and a web address opens as it is. The
  build checks a `path:line` and a chapter exactly as it checks a `where`.
- Anything the kit finds wrong with a diagram is a build warning naming
  the figure, and the figure is not drawn until it is fixed.
- A dependency graph with more than about twice as many dependencies as
  modules should set `"reduce": true`.
- A class diagram makes one point about a design with the types that
  point needs; an object diagram shows one case at one moment; a domain
  model shows aggregates and what crosses their boundaries.
- An activity diagram with `partitions`, or a flowchart with `lanes`, is
  drawn in swimlanes down the page. A decision tree is written nested, as
  it is drawn.
- What the kit remarks on under a figure (a state that cannot be reached,
  a decision with nothing to decide by, a question whose answers all lead
  to one outcome, a reference into an aggregate past its root) is either a
  mistake in the figure or a finding about the code: settle which against
  the code, and raise it in `observations` if it is true.

The build writes two diagrams for you. The Abstractions catalogue's diagram
of how the abstractions work together is a class diagram drawn from their
`collaborators`: each abstraction is a class with its `kind` as the
stereotype, and each collaborator's `relation` decides the line.

| `relation` | Drawn as | Say it when |
|---|---|---|
| `implements` | A dashed line to a hollow triangle | The abstraction implements the collaborator: an adapter and its port, a type and its trait |
| `extends` | A solid line to a hollow triangle | It is a more specific kind of the collaborator |
| `owns` | A filled diamond on the abstraction | The collaborator is part of it and does not outlive it |
| `holds` | A hollow diamond on the abstraction | It keeps the collaborator, which has a life of its own |
| `uses` | A dashed arrow | It calls or depends on the collaborator; the default |

Where two declarations of the same pair disagree, the first stands and the
build notes it. The module map is a dependency graph drawn from
`modmap.json`.

The build needs Node 22 to lay diagrams out. Without it, the build warns
and no kit diagram is drawn.

What makes a figure worth its space:

- **One idea per figure**, stated in its title. Two ideas make two figures.
- **The code's own names** on boxes, actors and paths, and real values on
  axes and in cells: `CLAIM_WINDOW` at 14 d, not "the window".
- **Small enough to read at a glance**: up to about 12 nodes, 8
  participants, 20 messages, 6 columns. Split anything bigger.
- **Tone marks what changed**: `new` for what the PR adds, `changed`,
  `removed`, and `risk` for where it can go wrong. The page draws a legend.
- **`where` on everything that has a home in the code**, so a click opens it.
- **A caption that says what to notice**, never one that restates the title.

## `ledger*.json`

One row per production call site in the class of operation the ledger tracks:
deletions, migrations, writes to shared state, authorisation decisions,
external side effects — whatever this PR can do that is hard to undo.

```jsonc
{
  "id": "L-tree-01",
  "file": "path", "line": 561,                // head line of the call
  "anchor": "fs::remove_dir_all(",            // code copied from that line; see Anchors
  "start": 548, "end": 563,                   // optional: the call and the guards read with it; defaults to line
  "op": "unlink",                             // short operation name; counted in the lede
  "subject": "≤ 15 words: what is affected",
  "facets": { "root": ["relocated"], "trigger": ["verb", "cold-store"] },  // "any" matches every filter
  "context": "≤ 20 words: locks, transactions or permissions held at the call",
  "guards": ["≤ 15 words each: every condition that must hold to reach the call"],
  "concurrency": "md ≤ 3 sentences: the concurrent actor and why it is safe, or not",
  "onFailure": "≤ 15 words",
  "tests": ["path::test_name"],
  "findings": ["R1-34"],
  "concern": null                             // or { "level": "major|minor|question", "text": "md" }
}
```

## `files*.json`

One entry per changed file.

```jsonc
{ "path": "src/a.rs", "chapter": "claims", "risk": "high|medium|low|skim",
  "summary": "≤ 20 words: what changed and why",
  "prodLines": 215, "testLines": 381 }       // added lines in production and inline-test code
```

Risk tiers: `high` destroys or rewrites data, decides trust or access, or sits
on a hot path; `medium` is wiring or logic a bug could hide in; `low` is tests
and support code; `skim` is docs, lockfiles, generated or mechanical change.

## `findings.json`

Produced by `scripts/parse_review.py` from a review-pr review: its inline
comments, the summary's General Findings and Additional Findings, and the
per-lens lists. Any other source can be mapped to the same shape:

```jsonc
{ "id": "R1-06", "severity": "critical|major|minor|suggestion", "lenses": ["safety"],
  "file": "path or null", "start": 138, "end": 138,
  "kind": "inline|comment|general", "title": "…", "summary": "md", "body": "md or absent",
  "duplicateOf": "R1-03 or absent" }
```

`parse_review.py` marks a finding that repeats another at the same lines, or
in the same words, as a duplicate of the first. The page shows the cluster
once.

## Smaller files

```jsonc
// breaking.json
[{ "id": "B1", "title": "≤ 8 words", "before": "md", "after": "md",
   "affects": "≤ 20 words: who notices", "where": "path:line", "changelog": "CHANGELOG.md:line" }]

// ci.json
{ "checks": [{ "name": "…", "status": "pass|fail|cancelled|skipped", "cause": "md or null", "fix": "md or null" }] }

// accepted-risks.json
[{ "id": "AR1", "title": "…", "gist": "≤ 40 words", "findings": ["R1-12"] }]

// criteria.json — scripts/criteria_map.py
[{ "n": 1, "label": "…", "phase": "4", "note": "md or null",
   "tests": [{ "ref": "name as written", "hits": [{ "name": "…", "file": "…", "line": 10 }] }] }]

// modmap.json — ≤ 12 nodes; edges point from caller to callee; drawn as a dependency graph, a group per layer
{ "title": "How the modules fit", "caption": "…",
  "layers": [{ "id": "entry", "label": "Entry", "sub": "…" }],
  "nodes": [{ "id": "start_up", "layer": "entry", "label": "start_up", "sub": "…", "isNew": true, "chapter": "identity" }],
  "edges": [["start_up", "root_retention"]] }

// finding-checks.json — design-level prior findings, re-checked before the chapters are written
[{ "id": "R1-12", "verdict": "confirmed|partly|disputed|unverified", "note": "md, ≤ 3 sentences",
   "triage": "block|fix-now|follow-up|drop", "level": "design",
   "chapter": "engine",                     // optional: the chapter it is also listed in; pending allowed
   "decisions": ["d-engine-slot"] }]        // the declared decisions it bears on

// answers.json — Claude's answers to the reviewer's questions
[{ "ask": "q-mbx3k9-4f2a",                   // the question's id
   "target": "passage:engine-p3",            // passage:, design:, finding: or chapter:
   "question": "the question as asked",
   "answer": "md, ≤ 150 words",
   "cites": [{ "where": "path:start-end", "anchor": "copied from the start line",
               "anchorLine": 133 }],          // optional, as a passage's
   "head": "<sha answered at>", "answeredAt": "ISO",
   "folded": "passage:engine-p3#why",        // optional: where a kept answer went
   "outdated": "md" }]                       // optional: why it no longer holds

// rechecks.json — written when the deck is updated after a fix pass (re-running.md)
[{ "target": "finding:R1-12", "outcome": "addressed|partly|open",
   "said": "md, one or two sentences: what changed, naming the line", "head": "the head re-checked at" }]
```

A re-check stands only at the head it names, so the next push leaves it
stale rather than carried over. The page shows it under the item's control,
and **Your notes** and the banner sort what the reviewer raised before the
pull request moved (a concern, question or issue, or a note; not *follow-up*,
*reject* or the overall verdict) into addressed, partly addressed, still open
and not re-checked yet (`assets/rechecks.js`).

A check in `finding-checks.json` is shown as a chapter's would be, and in
its `chapter`'s findings when it names one. The build holds it to the
`findingChecks` values, warns about a `decisions` id nothing declares, a
`chapter` that names no chapter (a pending one is a note) and a finding
re-checked both here and in a chapter.

An answer is shown under its question wherever its `target` is shown. The
build warns about a `target` that names nothing (a pending one is a note), a
cite outside a changed file or whose anchor has moved or gone (a gone anchor
is a note once `outdated` says why), and a `folded` that is not
`<target>#<field>` naming a field the item has; it notes an answer over 150
words. A cite names a changed file's lines; code outside the change is named
in prose.

## Review state

Every review control writes one record keyed by its target: `decision` (the
overall verdict), `design-overall`, `design:<decision id>`, `chapter:<id>`,
`passage:<id>`, `inv:<id>`, `finding:<id>` (an observation's id included),
`ledger:<id>`, `file:<path>`, `commit:<sha>`, `commitfile:<sha>:<path>` (a
file's verdict within one commit, which reads only that commit's lines of
it), and `lines:<path>` for the
lines marked one at a time (its `lines` field lists them as `new:12-15` or
`old:4`; `<path>` is `commit:<sha>:<path>` for a superseded line). The
page renames an old `own:<chapter>-<n>` record to `finding:N-<chapter>-<n>`
when it loads, copying its verdict, note and head once and leaving the old
record in place, ignored. A `stop:<id>` record, from before stops became
passages, is copied the same way to `passage:<id>`, taking the kind
`passage` and keeping its `head` and `claimed`; a re-check in
`rechecks.json` that names `stop:<id>` is read as naming `passage:<id>`. It
does the same for a commit a rewrite gave a new
SHA without changing its patch: each build keeps a digest of every commit's
added and removed lines in `data/heads/commits/<head>.json`, and a commit no
longer in the pull request whose digest exactly one commit now has passes its
`commit:`, `commitfile:` and `lines:commit:` records to that commit. The freeform box at the top of **Your notes**
writes `notes:general`, of kind
`notes`, with only a `note`; the Markdown export opens with it. Each
record carries `target`, `kind`, `status`, `note`, `label`, `where`,
`updatedAt`, the `head` its verdict was given at and, for a passage, ledger row
or file, the lines it `claimed` there. Hosted on claude.ai, records live in
the artifact's `reviews` collection, with `/` in a target written as `~2f`.
The store refuses an id longer than 200 bytes, so a longer target is kept
under its first characters and a digest of the whole (`assets/saving.js`); the
record's `target` field always holds it in full. A write the store cannot take
yet is asked again, waiting longer each time; one it refuses outright is set
aside and named in a banner, and the others carry on saving. Only a refusal of
permission makes the page read-only.
Opened as a file, they live in the browser's local storage under
`explore-pr:<repo>#<number>`.

**Revised since your verdict.** The build gives every decision a `digest` of
its `decision`, `alternatives`, `rationale`, `consequences`, `assessment` and
`logCheck`, and a verdict on it records that digest as `seen`. When a later
build changes any of those fields, the control reads *Revised since your
verdict* until the verdict is given again. Pressing the same verdict then
gives it again, rather than taking it back. A note alone keeps the `seen` of
the verdict it sits beside.

**Across a republish or a reload.** The reviewer keeps their place and their
unsent changes, in the tab's session storage:

- `…:place` holds the view and scroll they left. A reload returns to it, and
  a page that arrives with no address returns to the last view they had.
  One opened at an address lands there instead.
- Hosted, for the owner, the place is also kept in the store, since the
  tab's storage need not survive a host swapping in a new version: the
  `activity` document `place`, `{ hash, anchor, offset, scrollY, head,
  savedAt }`, written a second after the reader's scroll stops and on a
  change of view they make. `anchor` is the passage, decision or figure
  at the top of the view, or `top` above the first of them, so a new
  version returns to it however its layout moved. A page that arrives
  with no place in the tab kept more than five seconds after it, and no
  other address, takes it, unless the reader has already moved.
- **A place is only kept where the reader could see it.** A host swaps
  versions by booting the new one in a second frame held hidden,
  revealing it, then hiding and removing the old one, so neither frame
  can measure a place while hidden, without a viewport or unloading:
  the tab's place is written from the last scroll measured on screen,
  the store's is never written as the page is hidden or unloads, and a
  write is skipped when the store holds a place seen as late or later.
  A stored place with no anchor at the very top is one nobody could have
  seen, and is not resumed. A page held hidden as it boots returns to
  its place once it is revealed.
- `place-found`, beside it, records what the last load found: its
  address, whether it had a history entry, whether it was hidden as it
  booted, whether tab and local storage could be read and held a place
  and what was seen, whether the store held a place, when it was seen,
  whether it was rejected as unseen, which place it took, whether
  returning to it waited for the page to be revealed, and where it
  landed.
- `…:unsent`, hosted only, holds each change the store has not taken yet,
  set-aside ones included. After a reload each is sent again, once, unless
  the store already holds that target as late or later.

`…:seen`, in local storage, holds the chapters, decisions and findings of
the last load. A banner names whatever arrived since, until it is dismissed;
a first visit names nothing.

**Questions.** Every passage, decision and finding offers **Ask**. A question
is one record, written as soon as it is asked:

```jsonc
{ "id": "q-mbx3k9-4f2a", "target": "passage:engine-p3", "label": "…", "where": "path:120-160",
  "question": "plain text, ≤ 2,000 characters", "askedAt": "ISO", "head": "<sha>",
  "keep": false,          // the reviewer pressed Keep in the deck on its answer
  "withdrawn": false, "updatedAt": "ISO" }
```

Hosted, questions live in the `asks` collection, read and written only for
the artifact's owner, under `Saving`'s id of the question's `id`; opened as a
file, under `explore-pr:<repo>#<number>:asks`. A question is shown as text,
never markup. A question being typed is kept in `…:drafts` in session
storage, so it survives a reload, and a write the store has not taken is
journalled in `…:unsent-asks` and sent again after one. An answer whose
cited lines changed since the head it was given at reads as stale. **Your
notes** lists the open questions, and the answers kept but not yet folded,
under *Questions for Claude*, and its Markdown carries them. Its records copy
is `{ reviews, activity, asks }`, each question as `{ id, data }`. Opening
the composer is activity on item `ask:<target>`, never listed as opened but
not marked.

**Activity.** Hosted, the page records for its owner alone what is opened
and for how long, in the `activity` collection: one document per visit
(`<visit>`, then `<visit>-2` … as one fills), holding
`{ visit, head, spans: [{ route, item, from, activeMs }] }`. Only documents
with `spans` are visits; the profiler reads no other. Opened as a
file, it keeps the same under `explore-pr:<repo>#<number>:activity`.

- Only time while the page is visible and in use counts, and glances under
  five seconds are dropped.
- The page writes when a span ends, at most every thirty seconds, and when
  it is hidden.
- It stops at a thousand documents, or when the store refuses for any
  reason but a busy moment.
- It shows none of this. `scripts/profile_review.js` reports it.

### Lines read

Which changed lines the reviewer has read is derived from those records, never
stored. A verdict of any kind on a passage claims the lines it owns, removed
lines included (content built before `owns` claims its `start`–`end` on its
`side`); on a bulk passage, the lines its claim covers, file by file; on a
logged decision, its entry's lines in the plan; on a ledger row, its `start`–`end`, or its `line` alone; on a file,
the whole file; on a commit, every line it changes; and a `lines` record, the
lines it lists. A file's changed lines are its added head lines and removed
base lines; context never needs reading. **All files** shows each file read in
full, in part or not at all, marks each changed line in the code as read (a
green edge, a tick, faded text, and what read it) or still to read (an amber
edge), and the Files meter counts files read in full. In the other direction, a passage, ledger row or
file whose lines other verdicts have already read shows as *read via* them,
without a verdict of its own. In **By commit**, each line a commit changes is traced onto the whole diff, so
it is the same line there as in All files and the tour. A line a later commit
rewrites or removes, a line removed after an earlier commit added it, and a
change a later commit restores are **superseded**: they can be read and
marked, but are not counted. A commit, or a file in one, is read once every
line it counts is read, by whatever verdict or mark; one that counts no line,
a merge or a commit whose every line was superseded, has nothing to review and
shows as done. `assets/review-coverage.js` is the model; **Your
notes** ends with the lines still to read.

### When the head moves

A verdict is about the code as it stood at one head. Each build keeps its
diff in `data/heads/<head>.json`, and the page carries a `lineage` from every
earlier head it finds there: for each file, which changed lines still stand
unchanged and where they are now. A verdict recorded at an earlier head then
claims only the lines that survive, at their new places, so:

- a line added or rewritten since is unread again, in every view;
- a passage, ledger row or file whose lines changed since its verdict says so
  under its control, as does a chapter any of whose files changed, and the
  overall and design verdicts when any file changed;
- a banner counts the verdicts recorded before the head moved, and **Your
  notes** marks each one;
- line marks move with their lines;
- giving the verdict again records it at the current head, whether by its
  button, its key or a bulk verdict: pressing the button of a verdict given
  at an earlier head gives it again rather than taking it back. Adding a
  note does not.

A line the move adds is in no passage, so the build reports it until one
takes it; `scripts/passages.py --unplaced` proposes candidates for those
lines alone.

A commit that is still in the pull request needs none of this: its lines are
traced onto whatever the whole diff now is. A commit's or a commit file's
verdict also records, in `claimed`, the lines it read in the whole diff, file
by file (`[{ path, lines }]`), so that when a rewrite gives the commit a new
SHA the verdict still reads the lines that survive, where they now are. A
verdict from a head with no kept diff claims no lines,
and one recorded before heads were kept counts as given at the current head.
`pr.head` in `explore.json` names the head, so keep it current and never
delete `data/heads/`.
