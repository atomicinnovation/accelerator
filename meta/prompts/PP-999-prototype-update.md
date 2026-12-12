# Extend the Accelerator Visualiser prototype with the topic-research set page

This project is the design reference for the Accelerator visualiser. It does
not yet cover topic research beyond a library entry that opens a set's
manifest as a plain document. Extend it with the **topic-research set page**
and its **Sources component**, and add an index of fourteen fixed renderings
of them. The implementation stories cite those renderings by number and take
their label wording from what you build, so precision matters more than
polish.

## Ground rules

- Work in the page `Accelerator Visualiser.html` and the files it loads:
  `src/*.jsx`, `src/app.css`, `assets/tokens.css`. Put the new work in new
  files where you can — for example `src/data-research-sets.jsx` for
  fixtures and `src/view-research-set.jsx` for the page and the Sources
  component — loaded by new `<script>` lines after `src/view-library.jsx`,
  and append styles to `src/app.css` under their own section.
- Leave `Accelerator Visualiser (standalone).html`,
  `Accelerator Visualiser (standalone-src).html`, and the page list as they
  are. The standalone export is produced separately afterwards; do not try
  to rebuild it. Ignore the converted artboard canvas the page list names.
- Keep every existing view working as it does now. Do not change the pages
  of any other doc type; a design inventory in particular must look exactly
  as it does today.
- Use the prototype's own vocabulary: its tokens (`--ac-*`), `Chip`,
  `StatusBadge`, `TypeGlyph`, `Icon`, `renderMarkdown`, the `ac-*` class
  conventions, light and dark themes, and both font modes. New elements
  should look as if they were always part of it.
- Work in the stages at the end, publishing after each.

## The domain

Read this before designing; every term below is used exactly so in the rest
of this prompt.

- A **topic-research set** is the on-disk collection for one researched
  subject, under `meta/research/topics/<slug>/`. Its **root** is
  `manifest.md`. Every other document is a **member**. The set's library URL
  names it by its `id` (here equal to the slug).
- Seven document **kinds**, from the frontmatter `kind` field: `manifest`,
  `brief`, `outline`, `finding`, `level-note`, `synthesis`, `report`. The
  layout:

  | Kind         | Where it sits                              |
  |--------------|--------------------------------------------|
  | `manifest`   | `manifest.md` (the root)                   |
  | `brief`      | `brief.md`                                 |
  | `outline`    | `outline.md`                               |
  | `synthesis`  | `synthesis.md`                             |
  | `finding`    | `findings/<stem>.md`                       |
  | `level-note` | `findings/<stem>.levels/<lineage>.md`      |
  | `report`     | `reports/<name>.md`                        |

- The manifest's `status` is the set's lifecycle, one of five: `briefed`,
  `outlined`, `researching`, `synthesised`, `complete` — a progression,
  not five unrelated verdicts (see "Status chips" below). The manifest also
  carries
  `round_count`, `finding_count`, and `primary`, the member a reader lands
  on: `brief.md` before a synthesis exists, `synthesis.md` after.
- A **reopened** set has no status of its own: it reads
  `status: researching` with `primary: synthesis.md`.
- The brief's `source_profiles` lists the **source profiles** research may
  draw on: `web`, `openalex`, `arxiv`.
- `outline.md` groups checklist lines under `## Round N` headings. An
  **outline item** is one line: a question, a checkbox (`- [x]` ticked,
  `- [ ]` unticked), and its assigned profiles, from an optional
  `— profiles: web, openalex` suffix (no suffix means `web`).
- A **focus area** is a question together with every outline item that asks
  it. The same question asked in rounds 1 and 3 is one focus area with two
  outline items, shown under each round, each with its own checkbox.
- A **pair** is one outline item with one of its profiles. Each pair is in
  one of three states: **researched** (a finding answers it, from whichever
  round), **outstanding** (no finding yet), or **skipped** (the brief's
  `source_profiles` omits that profile, and no finding exists for it).
- A **finding** answers one focus area's question through one profile. Its
  frontmatter holds `question`, `source_profile`, `round`, and `depth` (how
  many levels its research went down; absent means 1). A finding belongs
  under its focus area even when no outline item of that focus area assigns
  its profile. A finding whose question no outline item asks is
  **unmatched**.
- A finding's **level notes** exist only when its `depth` is above 1. Its
  research is then a tree: the root note is `1`, and each follow-up a
  note records becomes a child note at the next level. A note's
  **lineage**, which is its filename, is its level followed by its
  position under each ancestor: `2-3` is the root's third follow-up,
  `3-2-1` the first follow-up of `2-2`. Notes are ordered level first,
  then by position, so every level-2 note comes before every level-3
  note: `1`, `2-1`, `2-2`, `3-1-1`. Each note has a `level` and
  `follow_ups`, the list of questions it raised (possibly empty). Its
  title is the question it researched.
- The **synthesis** is the set's dossier. It is **stale** when its
  `rounds_covered` is below the manifest's `round_count`, or when the set is
  reopened.
- A **report** answers one `question` from the corpus. Its `coverage` is
  `answered` or `partial`; a `partial` report has a `## Gaps` section in its
  body. A report is **stale** when its `rounds_covered` is below
  `round_count`, and for no other reason. While a set is reopened, every
  report also carries the mark "may be out of date: the set has been
  reopened"; a report can carry both marks.
- An **unplaced** member is a document whose place in the set is unknown,
  for one of four reasons: unparseable frontmatter; a `kind` that is not one
  of the six member kinds (`kind: manifest` on a non-root document counts);
  no `kind` (including no frontmatter at all); or a `kind` that does not
  belong where the document sits (a `kind: finding` under `reports/`). An
  unplaced member can still be opened and read; only its place is unknown.
- A **set-level error** is a manifest with unparseable frontmatter or a
  status outside the five. Under it the page shows no status, no stale mark,
  and no reopened mark, but still lists every member.

### Sources

Most kinds end with a `## Sources` section. Each entry reads:

```
- [Title](url) — tier text — venue
  - key: value
```

- **Tier text** is a base tier (`tier-1` authoritative primary, `tier-2`
  reputable secondary, `tier-3` unvetted), optionally followed by
  parenthesised parts in this order: `retracted`, `withdrawn`, and
  `also <tier>, <tier>` (further tiers a merged source was cited at), joined
  by `; `. Example: `tier-3 (retracted; withdrawn; also tier-2, tier-1)`.
- The **venue** is a named venue or a bare domain, and may be absent.
- Indented `key: value` lines directly under an entry are its **metadata**.
- Tier text that cannot be parsed, such as `tier-4`, is a **rejected tier**,
  kept as written.
- A line in the section that is neither an entry nor a metadata line is an
  **unread line**.
- The section is **absent** (no heading), **declared empty** (its text is
  `None found.`), or **present**.

## What to build

### Choosing the set page

Give the prototype's doc-type registry a set declaration. Topic research
declares `presentation: "set-page"`, and design inventories declare
`"entry-point"`. Route to the set page by that declaration, never by the
type's name. A topic-research library entry, from the library index, the
landing page, search, or anywhere else, opens the set page.

### URLs

- The set's URL, `#/library/topic-research/<setId>`, shows the member that
  `primary` names. When `primary` is absent or names a missing file, it
  shows `brief.md`. When that is missing too, it shows the manifest.
- Each member has its own URL beneath the set:
  `#/library/topic-research/<setId>/<set-relative path>`, for example
  `…/llm-agent-planning/findings/01-how-do-llm-agents-decompose-and-plan-multi-step-tasks-web.md`.
  The root is reachable the same way at `…/<setId>/manifest.md`.
- A member URL that names no document shows a not-found state.

### The set page

The page is **persistent set navigation beside one member shown at a
time**. The layout is yours to choose. It must sit within the app's
existing chrome (top bar, global sidebar) and keep the open document
readable. In your reply, explain the layout you chose and why.

The page must show:

- **The set's identity and status:** its title and its status label. When
  the set is reopened, show the reopened mark beside the status as well.
- **Navigation** linking to the manifest, the brief, the outline, each
  finding, the synthesis, and each report, with the open member clearly
  indicated. Keep one row per finding. A finding's level notes appear
  beneath that finding's entry only while the finding, or one of its level
  notes, is open, in lineage order, each showing its `level` and its
  `follow_ups`. No other finding's level notes show.
- **Each report** in the navigation under its `question`, with its coverage
  label (`answered` or `partial`), its stale mark when stale, and the
  reopened mark when the set is reopened.
- **The synthesis's stale mark** when it is stale.
- **The outline by round:** each round's outline items with their checkbox
  state; each item's assigned profiles, each in its pair state (researched,
  outstanding, skipped); and under each focus area, every finding that
  belongs to it, labelled by its profile and showing its `depth`. Choose
  where this structure lives: in the navigation, in the outline's own view,
  or split between them. It must be readable in renderings 2 and 3.
- **An unmatched group** listing findings that belong to no focus area. Each
  entry is a link, and the finding opens normally.
- **An unplaced group** listing each unplaced member's path and reason, each
  entry a link. Opening one shows its body, titled with its own title, or
  its filename when its frontmatter is malformed or absent, with its reason
  shown beside it.
- **Empty states** for a set that does not yet have an outline, findings, a
  synthesis, or reports. Each of the four gets its own empty state.
- **The open document:** its title, frontmatter, and body, as the existing
  `DocPage` shows a document, with its Sources section rendered by the
  Sources component (below).
- **A removed state:** shown when the document being read has been deleted
  from disk. The page stays on its URL and shows a state linking back to the
  set, and the visualiser's existing toast says the document was deleted.
- **A not-found state** for a member URL naming no document.
- **A set-level error state** naming `manifest.md` as the cause. Members are
  still listed, and no status, stale mark, or reopened mark is shown. At the
  set's own URL the brief is the open document; with no brief, the document
  area shows the error state alone.

Every one of these states shows the set navigation.

### Status chips

The prototype's `StatusBadge` gives the five set statuses mixed tones
(neutral, indigo, amber, indigo, green). Those tones suit statuses that are
distinct outcomes, such as approve versus request-changes. A set's status is
different: it is one ordered progression towards done. Replace the five
tones with a single-hue teal ramp whose fill deepens from `briefed` to
`complete`, so lightness carries the progression. The production visualiser
already uses this ramp. Add it as tokens in the semantic `--ac-*` layer with
these values, and leave every other status's tone unchanged:

| Token                        | Light     | Dark      |
|------------------------------|-----------|-----------|
| `--ac-lifecycle-fg` (text)   | `#0d3d47` | `#d5eff4` |
| `--ac-lifecycle-briefed`     | `#d9eef2` | `#183035` |
| `--ac-lifecycle-outlined`    | `#bae0e8` | `#20444b` |
| `--ac-lifecycle-researching` | `#96d2de` | `#285862` |
| `--ac-lifecycle-synthesised` | `#72c4d5` | `#2f6d79` |
| `--ac-lifecycle-complete`    | `#4cb7cd` | `#368291` |

Use the ramp wherever a set's status shows: on the set page, the library
index and landing cards, and search results. Use it too for the status chip
of any topic-research document, so a member's own `status: complete` shows
in the ramp's `complete` fill. Choose the chip's colour by the document's
doc type, not by the status value alone: another doc type's `complete`, if
it has one, keeps its own tone. Each chip keeps its text label. The ramp
reinforces the label; it does not replace it.

### The Sources component

Replace a topic-research document's literal `## Sources` section with a
structured rendering, in place. It sits under one Sources heading where the
section stood, with any later section still rendered after it. Only
topic-research documents get it; other doc types keep plain markdown.

- Each entry shows:
  - its title, as a link to its URL;
  - its base tier as its own labelled element;
  - each mark as its own element: `retracted`, `withdrawn`, and `also`
    followed by a tier's name (`also tier-2`, `also tier-1`, in written
    order);
  - its venue as written, when it has one;
  - its metadata, every key and value in written order.
- Each element is a separate node whose whole text is its label. The raw
  tier text, with its parentheses and semicolons, appears nowhere in a
  rendered entry.
- A rejected tier shows its text as written, under the label
  "unrecognised tier", in place of the tier elements. The entry's title,
  link, and venue still show.
- A source listed twice shows twice.
- Unread lines go in a collapsed notice below the entries, reading
  "1 line in this section could not be read" or
  "N lines in this section could not be read". Expanded, it shows each line
  exactly as written, leading spaces kept, in monospace, with no markdown
  rendered.
- What to show for each state:

  | Section state  | Entries | Unread lines | Shows                        |
  |----------------|---------|--------------|------------------------------|
  | Absent         | —       | —            | Nothing, no heading          |
  | Declared empty | none    | none         | Heading, empty state         |
  | Declared empty | none    | some         | Heading, empty state, notice |
  | Present        | some    | none         | Heading, entries             |
  | Present        | some    | some         | Heading, entries, notice     |
  | Present        | none    | some         | Heading, notice              |
  | Present        | none    | none         | Heading, empty state         |

  The empty state reads "No sources found."

The three tiers must be told apart by their label text, not colour alone: a
greyscale screenshot must still distinguish them. Colour may reinforce the
difference.

### Labels

These texts are fixed. Use them exactly:

| Mark or state                 | Text                                                   |
|-------------------------------|--------------------------------------------------------|
| Reopened mark on a report     | may be out of date: the set has been reopened          |
| Unread-lines notice (2 lines) | 2 lines in this section could not be read              |
| Unread-lines notice (1 line)  | 1 line in this section could not be read               |
| Rejected tier                 | unrecognised tier                                      |
| Sources empty state           | No sources found.                                      |
| Tier elements                 | tier-1, tier-2, tier-3                                 |
| Source marks                  | retracted, withdrawn, also tier-N                      |
| Coverage                      | answered, partial                                      |
| Pair states                   | researched, outstanding, skipped                       |
| Statuses                      | Briefed, Outlined, Researching, Synthesised, Complete  |

You word every other mark and state: stale, the reopened mark beside the
status, unplaced and each of its four reasons (which must read differently
from each other), unmatched, removed, not-found, the set-level error, and
the four empty states for a set with no outline, no findings, no synthesis,
and no reports. Every mark and state has a visible text label; none is
signalled by colour or icon alone. Your wording becomes the implementation's
wording.

## The fourteen renderings

Add a route `#/design/topic-research` that shows an index of fourteen
entries. Each entry is titled with its number and a short name you choose,
such as "6b. None found", and links to its own route,
`#/design/topic-research/<number>` (for example
`…/topic-research/6b`). Each rendering is the full app (top bar, global
sidebar, set page) frozen in one state, with the browser tab's title also
carrying its number and name. Views 4, 6, and 8 are groupings with no
rendering of their own. Below the index, list every label the renderings use
with its text, the fixed ones and yours, so the stories can cite them.

The renderings and what each must show:

1. **Briefed set.** A `briefed` set, open on its brief, showing the empty
   state for each of the outline, the findings, the synthesis, and the
   reports.
2. **Outlined set.** An `outlined` set: the outline by round, each item
   with its checkbox state, every profile outstanding, and no findings.
3. **Researching set, mid-round.** In one view:
   - ticked and unticked outline items;
   - profiles in all three states: researched, outstanding, and skipped;
   - each finding's `depth`;
   - a finding for a profile that no outline item of its focus area
     assigns;
   - a question asked in two rounds.
4. **Synthesised set**, a grouping of three renderings:
   - **4a.** The synthesis open. The navigation lists each report under
     its `question` with its coverage label. Show at least one `answered`
     report and one `partial` report, and mark one report stale.
   - **4b.** The same set with the `partial` report open, its Gaps section
     rendered within the report.
   - **4c.** The set of 4a with status `complete`, differing from 4a in its
     status label alone.
5. **Reopened set.** The status, with the reopened mark beside it; the
   synthesis marked stale; every report marked "may be out of date: the set
   has been reopened"; and one report carrying both that mark and the stale
   mark.
6. **Finding with level notes and tiered sources**, a grouping of three
   renderings:
   - **6a.** A finding open. Its level notes `1`, `2-1`, `2-2`, and `3-1-1`
     are linked in that order, each showing its `level` and `follow_ups`.
     Its Sources show:
     - all three tiers;
     - a retracted source and a withdrawn source;
     - an `also` suffix naming two tiers;
     - a metadata block of two keys;
     - a source with no venue;
     - a rejected tier (`tier-4`), shown as written under "unrecognised
       tier";
     - the collapsed notice for two unread lines.
   - **6b.** A document whose Sources section is declared empty
     (`None found.`), showing "No sources found.".
   - **6c.** 6a with the notice expanded.
7. **Unplaced and unmatched.** The unplaced group with one member for each
   of its four reasons, each entry a link, and one finding in the unmatched
   group.
8. **Removed document**, a grouping of two renderings:
   - **8a.** The document being read has been removed. Show the removed
     state with its link back to the set, and the deletion toast.
   - **8b.** A member URL naming no document. Show the not-found state.
9. **Set-level error.** An unparseable manifest. Show the error state
   naming the manifest, the members still listed, and the brief as the open
   document.

Every rendering shows the set navigation. Interactive use should still
work: clicking through the set page from the library behaves as the
renderings show.

## Sample data

Make the fixtures realistic. Use the shapes below; invent the rest in the
same style. The prototype's existing four topic-research library entries
stay and open the set page in their own state. Rendering 1 can use
`sse-vs-websocket-transports` (briefed) and rendering 2
`prompt-caching-economics` (outlined). Base renderings 3 and 4 to 9 on the
sets below. The renderings are fixed states, so give each its own variant of
the fixture where it needs one.

### Rendering 3: `agentic-eval-harnesses` (researching)

The brief has `source_profiles: ["web", "openalex"]`, so `arxiv` is skipped.

```
## Round 1
- [x] Which evaluation harnesses exist for coding agents? — profiles: web, openalex
- [x] How do harnesses grade open-ended agent output? — profiles: web
## Round 2
- [ ] How do harnesses grade open-ended agent output? — profiles: web, arxiv
- [ ] What does a harness run cost per task? — profiles: web, openalex, arxiv
```

Findings, as question → profile, round, depth:

- Q1 → `web`, round 1, depth 1
- Q1 → `openalex`, round 1, depth 2
- Q2 → `web`, round 1, depth 1
- Q2 → `openalex`, round 1, depth 1 (no outline item assigns `openalex`
  for Q2)
- Q3 → `web`, round 2, depth 3

So in round 2, Q2's `web` is researched and its `arxiv` skipped. Q3 has
`web` researched, `openalex` outstanding, and `arxiv` skipped.

### Renderings 4 to 9: `llm-agent-planning`

`manifest.md` frontmatter for 4a:

```yaml
type: "topic-research"
id: "llm-agent-planning"
title: "Research Topic: LLM Agent Planning"
status: "synthesised"
kind: "manifest"
slug: "llm-agent-planning"
round_count: 3
finding_count: 10
primary: "synthesis.md"
```

`brief.md` has `source_profiles: ["web", "openalex"]` and sections Subject,
Motivation, Scope, Questions, and Success Criteria. Its subject is "How LLM
agents plan multi-step tasks, and what limits their plans."

`outline.md`:

```
## Round 1
- [x] How do LLM agents decompose and plan multi-step tasks? — profiles: web, openalex
- [x] Which agent frameworks document a planning API? — profiles: web
- [x] How do agents recover from failed steps? — profiles: web, openalex
## Round 2
- [x] Which planner do agent benchmarks rank first? — profiles: web, openalex
- [x] What limits agent context windows? — profiles: web, openalex
## Round 3
- [x] Which hardware trains agent models fastest? — profiles: web
```

`findings/`, each named `<nn>-<question-slug>-<profile>.md`:

- `01-how-do-llm-agents-decompose-and-plan-multi-step-tasks-web.md`
  (depth 3), with `.levels/` holding `1.md`, `2-1.md`, `2-2.md`, and
  `3-1-1.md`
- `01-…-openalex.md`
- `02-which-agent-frameworks-document-a-planning-api-web.md`
- `03-how-do-agents-recover-from-failed-steps-web.md` and `-openalex.md`
- `04-which-planner-do-agent-benchmarks-rank-first-web.md` and
  `-openalex.md`
- `05-what-limits-agent-context-windows-web.md` and `-openalex.md`
- `06-which-hardware-trains-agent-models-fastest-web.md`

A finding's frontmatter:

```yaml
kind: "finding"
title: "Finding: How do LLM agents decompose and plan multi-step tasks?"
round: 1
depth: 3
question: "How do LLM agents decompose and plan multi-step tasks?"
source_profile: "web"
status: "complete"
```

Its body has `## Question`, `## Findings` (prose with inline `(tier-1)`
tags), and `## Sources`.

A level note's frontmatter (`2-1.md`):

```yaml
kind: "level-note"
title: "How long a plan does decomposition let an agent complete?"
question: "How long a plan does decomposition let an agent complete?"
source_profile: "web"
level: 2
depth: 3
follow_ups: ["Where do decomposed plans first break down?"]
```

Note `1.md` has `level: 1` and
`follow_ups: ["How long a plan does decomposition let an agent complete?", "Does decomposition help recovery from failed steps?"]`.
Note `2-2.md` is titled with that second follow-up and has `level: 2`
and `follow_ups: []`. Note `3-1-1.md` is titled "Where do decomposed plans
first break down?" and has `level: 3` and `follow_ups: []`. Every note
carries `depth: 3`.

Give `synthesis.md` `rounds_covered: 3` and the sections Overview,
Findings, Open Threads, and Sources.

Reports in `reports/` for 4a:

- `how-do-llm-agents-plan-multi-step-tasks.md`: `coverage: "answered"`,
  `rounds_covered: 3`
- `what-limits-agent-context-windows.md`: `coverage: "answered"`,
  `rounds_covered: 2` (stale)
- `which-gpus-train-agent-models-fastest.md`: `coverage: "partial"`,
  `rounds_covered: 3`, with sections Answer, Coverage, Gaps (for example
  "- Specific GPUs: no source compares named GPUs."), and Sources

Rendering 6a's open finding has this Sources section:

```
## Sources
- [Hierarchical Task Planning for Language Agents](https://doi.org/10.5555/htp.2025) — tier-1 — Journal of Agent Systems
  - doi: 10.5555/htp.2025
  - published: 2025-03-14
- [Decomposition patterns for agent loops](https://planning-guide.example/decomposition) — tier-2 — planning-guide.example
- [Self-Correcting Planners](https://openalex.org/W3002) — tier-3 (retracted) — Journal of Agent Systems
- [Plan Repair in Practice](https://arxiv.org/abs/2501.01234) — tier-2 (withdrawn) — arXiv
- [Agent planning, merged notes](https://agents.example/planning) — tier-3 (also tier-2, tier-1) — agents.example
- [A planner's field notes](https://notes.example/planner) — tier-2
- [Untiered survey](https://survey.example/agents) — tier-4 — survey.example
See also the framework docs.
### Notes
```

The last two lines are the unread lines. Rendering 6b's document has
`## Sources` followed by `None found.`.

Rendering 5 is this set reopened: `status: "researching"`,
`primary: "synthesis.md"`, and `round_count: 4`, with a round 4 outline
item. The synthesis and two reports have `rounds_covered: 4`; the third
report has `rounds_covered: 3`, so it carries both marks.

Rendering 7 adds four unplaced members:

- `findings/notes.md`, whose frontmatter is never closed
- `findings/m.md`, with `kind: manifest`
- `findings/scratch.md`, with no frontmatter
- `reports/02-which-agent-frameworks-document-a-planning-api-web.md`, with
  `kind: finding`

It also adds an unmatched finding whose question is "Do agents plan better
with tool-use traces?".

Rendering 9 is this set with `manifest.md`'s frontmatter left unclosed.

## Accessibility

- Use real `<button>` and `<a href>` elements.
- Keep text at 4.5:1 contrast or better, the small grey labels included.
- Make colours that must be told apart differ in lightness, not hue alone.
- Make the unread-lines notice a real disclosure control.

## Stages

Publish after each stage, and say briefly what it added.

1. **Fixtures and routing.** The set declaration, the member URLs, the
   fixtures, and the set page reached from the library, showing the
   navigation and the open document.
2. **Set state.** Status, the stale and reopened marks, reports with
   coverage, level notes, the unplaced and unmatched groups, the empty
   states, and the removed, not-found, and set-level error states.
3. **The outline.** Rounds, outline items, pair states, focus areas with
   their findings, and depth.
4. **The Sources component.**
5. **The index and renderings.** The fourteen renderings, the index, and
   the label table.

When you finish, reply with:

- the fourteen routes, with their titles;
- the full label table;
- a short account of your layout choice;
- any assumption you made where this prompt was silent.
