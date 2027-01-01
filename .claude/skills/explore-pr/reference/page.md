# The page and what is bundled

`scripts/build.py` builds the page from a workspace of JSON content
(`reference/content-model.md` is the contract). A view whose data is absent
is not shown.

## Views

The rail groups the views in five sections. A section with nothing in it is
not shown.

| Section | View | Gives the reviewer |
|---|---|---|
| Start | Overview | The chapters still being written, when any are, under the lede; the change at a glance as a figure, the design summary with a link to the article, a readiness strip (the recommendation and the gates by state, linking to Readiness), where you are, with your pace by layer from your own records, what you confirmed in bulk and the time left at your pace, the ways through it, each timed from what it reads at your pace, what changes, breaking changes before and after, accepted risks, CI |
| Start | Design | The design as an article: headed sections of prose, figures, short anchored code excerpts that claim no lines as read, and asides that open the decisions and abstractions in place; then the sign-off on the design as a whole. Without an article, the summary, the figures and links to the catalogues |
| Start | Attention map | A treemap of every changed line, shaded by risk, and a review-time budget at your own pace where you have one, and planning rates where you do not |
| Read | Guided tour | Chapters by design concept in reading order, each opening with its figures, then a strip naming the decisions, abstractions and domain terms it introduces; then its reading: each file shown whole as a frame, folded to the passages read in it (three unchanged lines kept either side, the rest a fold that opens in place, and lines another frame reads folded under a link to their passage), with each passage's note in the margin beside its lines, each essential note topped by a strip naming what it shows (the decisions, abstractions, invariants and risks it carries and the domain terms it uses), each opening in place and badged "new here" where the tour shows it first, then its role in the design, why it is shaped this way, what breaks if it is wrong and what to check, with the lines that matter marked and moved lines drawn as moved, linked to where they came from; a supporting passage shows only its one-line note and what it carries, and a routine one its number and control, with a run of adjacent routine passages sharing one note and one "Read all"; a bulk passage, drawn in each file it owns lines of, gives its claim in words, links to its evidence, its spans with their line counts and a Confirmed / Question / Issue control, with the lines its claim covers folded to "N lines covered by the claim · show" and the lines it leaves to read drawn with an amber edge; each passage's lines include the removed lines it owns, and take line marks as in All files; the frames of the tests part sit under "Tests that pin it", opening with a pin map of every item the chapter declares or its tests pin, each with its verdict mark, the passages that pin it and the tests named beside it, those nothing pins flagged, and a heading naming the item a run of test passages pins first wherever that first pin changes; the first test passage to use a shared helper or fixture carries "First used here": the helper as a peek to its definition with its owning passage's note (or, when that passage is routine, its declaration and doc comment), and the fixture as a link to its passage; a family of near-identical tests reads at full width: its summary, the cases grouped by the outcome each expects or, when they all expect one, tabled by what they vary, each case going to its code and each value the summary quotes checked ✓ or ✗ against that case's code, a ✓ a toggle that lights it there until chosen again (one value per family at a time; pointing at it previews it); then the statements every case holds; then the first case in full and each later case headed by its name and outcome, linking back to its group or row, showing only the lines where it differs beside the first case's, the rest folded to "N lines as in the first case", which open in place, with "Show the whole test"; folded lines are read with the first case's; `j` and `k` move between passages, `r` reads one and moves on, and `R` reads a routine run; then its invariants, risks, findings and tests one line each, each opening in place; a sign-off question per chapter. A chapter still being written is listed after the others, in the rail, the tour and the Overview's chapters, as its title and one-liner beside a grey skeleton of what is to come; its address opens a placeholder naming the decisions whose evidence it brings, above a skeleton of its passages. An identifier in the code peeks to its definition in place, whether in a file the PR changes or, marked "unchanged by the PR", one it leaves alone: its first lines, where it lives and the uses in the PR that can be that definition. A passage whose enclosing function or block is partly folded offers "Open enclosing", which unfolds that block alone and outlines it; each frame head offers "Whole file", then "Fold to passages", and "Names used here", the names its changed lines use, each a peek to its definition reachable by keyboard |
| Read | By commit | The All files navigator with each commit, in order, as a row holding the tree of the files it changes; the selected commit open and the rest folded. Beside it the commit's message and one of its files, or the whole commit, stepped through with `j`/`k` across commits and `J`/`K` between them; a verdict on a file within a commit reads only that commit's lines of it; lines marked one at a time, by block, by a file or a commit verdict, shared with All files and the tour; lines a later commit superseded shown but not counted |
| Read | All files | A navigator of every changed file: a directory tree by default, or grouped by role, chapter, risk or change type; sorted by path, lines still to read, size, risk, reading order or first commit; narrowed by progress, verdict, role, risk, change, chapter (every chapter that reads the file), the weight of the passages in it (or none), what mentions it, commit and a path search, each choice counted; sorting by reading order follows the tour, each file placed by its first passage, and grouping by chapter places a file in the chapter of its first passage; each folder totalling what is read beneath it; each row edged, when asked for, in the colour of the highest risk in it; the list widened by dragging its edge. Files can be selected one at a time, by shift-click range or by folder, and given Reviewed, Skimmed or no verdict together, leaving any file with an Issue as it is, with Undo. Keyboard shortcuts (`?` lists them) move between files, chunks of changed lines and unread lines, mark a chunk or the rest of a file read, give verdicts, raise an issue noting the chunk, select, filter and move through the tree. Beside it, the chosen file as one frame of the tour's kind holding every passage of the file in file order, each with a compact note beside its lines carrying its reading number, which opens it in the tour, and its control, so a verdict given here is the one the tour shows (an essential note gives its title, its role in the design and a link to the tour, and a bulk note its claim in words); passage and frame extras draw here as in the tour; changed lines in no passage are shown as plain rows, and ledger rows and prior findings noted after their lines; the diffs show which changed lines are read and which are still to read, with moved lines drawn as moved, linked to where they came from, and a renamed file naming its old path, marked one at a time, by block or from the tour, the ledger, a commit or a file verdict, with the commits that changed each file; an identifier in the code peeks to its definition, as in the tour; the enclosing block, the whole file and the names a frame uses open in place, as in the tour |
| Interact | Custom views | Whatever this PR needs: a simulator, a stepper, a state machine, an explorer |
| Decide | Readiness | The skill's recommended verdict, its assessment and the conditions that would change it, with each cited item linked; the gates worked out from the content and your records, each with its state, what is outstanding, each item linked and marked with your verdict on it, and a link that opens the matching catalogue already filtered; a decision-log gate, which reads *no decision log* when the plan keeps none; a chapters gate not met while a chapter is being written; your own verdict and what stands in the way |
| Decide | Your notes | Everything recorded, copyable as Markdown or as records to profile; under *Questions for Claude*, the questions still waiting for an answer and the answers kept to fold into the deck, copyable as Markdown |
| Reference | Findings | One set of findings from the prior review, the reading passes and the design pass, each with its source, filterable by it: each prior finding with an independent verdict against the code, each observation with what it builds on and where else it was raised, every one with its level (design or implementation) and a triage control. Each chapter lists the findings in it compactly |
| Reference | Decisions | Every design decision with its control, where the tour shows it or the chapter being written that will, filterable by assessment, chapter and your verdict; with a decision log, each decision's standing against it (holds, drifted, not enforced or not found, or not in the log) and a filter by it; fit with the existing architecture; where the next change goes |
| Reference | Abstractions | The diagram of how the key abstractions collaborate, and every abstraction, filterable by status and chapter |
| Reference | Invariants & risks | Every invariant with its control and what pins it, filterable by the reading pass's view, by whether a test or a test passage pins it, by chapter and by your verdict; then every risk, highest first |
| Reference | Tests | What the tests pin: every decision, abstraction, invariant, risk and criterion with the test passages that pin it, filterable to what nothing pins; acceptance criteria resolved to the tests that pin them; and every test named anywhere, a test passage's own tests included, with what names it |
| Reference | Domain terms | The change's vocabulary |
| Reference | The ledger | Every call site of the PR's riskiest class of operation: what guards it, what is held, what races it, what pins it |

## Links and where they land

Every item has an address, `#<view>/<item id>`: `#decisions/dec-cap-depth`,
`#tour-claims/passage-claims-p1`; an old `stop-<id>` item opens its passage.
Opening one lands the item just below the top bar and any filters, outlined
(a passage's notes tinted instead, beside their own edges) until the reader
next clicks or presses a key. A link to a line, such as a
peek's "Open at definition", opens All files with that line unfolded, centred
and lit until then; a definition the PR leaves alone opens on GitHub at its
lines. Back returns a view to where it was scrolled; a new view opens at its
top. A reload, or a republish its host reopens with or without the address,
returns to the view and scroll left, held there until the code has arrived.

A link to a decision, abstraction, invariant, risk, finding, test or domain
term opens it in place rather than leaving the page: a popover beside the link
on a wide screen, the card unfolded below its paragraph on a phone. The card
carries its review control, where it takes one, and a link to open it in its
catalogue. Esc, Close, the link
again or, for a popover, a click elsewhere closes it. A link to a passage or a
chapter navigates.

Every link to an item that takes a verdict (a passage, chapter, decision,
invariant, finding or ledger row) starts with a mark: an empty ring until the
reviewer records a verdict, then a filled dot in that verdict's tone carrying
✓, ?, ✕, ↻ or –, so it reads without colour. A passage whose lines were all read
elsewhere is marked read. Marks follow every verdict as it is given, wherever
it is given.

A link into a catalogue can open it already filtered: an element with
`data-jump="<route>"` and `data-filter="<json>"` sets that catalogue's filters
before it opens. On a phone a catalogue's filters fold into one row naming how
many are set and how many items are shown. An old link to `#criteria` opens
Tests.

## Content still to arrive

What a partial deck has not yet got, and anything still loading, is drawn
as a grey skeleton shaped like it: a chapter's number, counts and sign-off;
its placeholder, a figure and then passages, each a heading, lines of text
and a block of code; a decision's "Shown at"; a chapter in the Chapters gate,
in prose, or as the chapter of a file in the Attention map and All files; a
finding's re-check still to come from a chapter being written; a progress
count that more chapters will raise; an answer to a question just asked; the
code of a passage, an excerpt or a commit; and the page itself, as a heading,
text and a figure, until its content loads. The Guided tour is in the rail
from the first cut, when every chapter is still being written. The skeleton
pulses slowly, and holds still when the reader's system asks for reduced
motion. It is hidden from screen readers, inside a region marked busy that
still says what is being written or loading, and its links still open the
chapter's placeholder. Content that has arrived is never drawn as one, and
nor is what is empty by design: no findings, nothing marked blocking, a
verdict not yet given, filters that match nothing.

## Asking Claude

Under every margin note, decision card and finding card, **Ask** opens a box
for a question to Claude. A question is saved as soon as it is asked, shown
as plain text under what it asks about, and kept for the owner alone; one
being typed survives a reload. Claude answers when asked to answer the
questions, and each answer sits under its question with its cited lines as
links, marked stale when those lines changed since, and **Keep in the deck**
asks for it to be folded into the deck's own prose on the next run. A reader
who is not the owner sees the answers, but cannot ask.

## Bundled files

These ship with the skill, so the page's quality does not depend on
rebuilding them. Paths are relative to the skill directory.

| Path | Purpose |
|---|---|
| `assets/page.html` | The page shell: every core view including Design, the two figures the page draws itself (a comparison of two others, and raw SVG); every other figure is drawn by the diagram kit, the abstraction-collaboration diagram, review controls, highlighting, the treemap, the extension API |
| `assets/review-coverage.js` | Which changed lines the reviewer's verdicts have read (a bulk passage's covered lines and a logged decision's entry among them), and which of them a verdict from an earlier head still covers, inlined into every build |
| `assets/prose-references.js` | Turns a passage id or a chapter named in prose into a link to it, named by the passage's number and title (or its note) or the chapter's title, and one of a chapter still being written into a skeleton linking to its placeholder, inlined into every build |
| `assets/item-addresses.js` | The address of a view and an item within it, `#<view>/<item id>`, and the item a retired address (a stop's, or a replaced decision's) now names, inlined into every build |
| `assets/verdict-marks.js` | Every review control's verdicts, the target each linked item's verdict is recorded under, and the mark a link carries for it, inlined into every build |
| `assets/passage-terms.js` | Which domain terms each essential passage shows, read from its code and its text, the first passage that shows each, and which terms an abstraction already names, inlined into every build |
| `assets/passage-evidence.js` | Which decisions, abstractions, invariants and risks each passage carries, and which passages show each of them, inlined into every build |
| `assets/review-sections.js` | Which views the rail shows, in which of its five sections, and which route a retired hash now opens, inlined into every build |
| `assets/readiness.js` | The readiness gates, each met, needing the reviewer or not met, worked out from the content and the reviewer's records, inlined into every build |
| `assets/target-renames.js` | The verdicts on old targets (observations, stops), copied once to what they became under the kind it is recorded under, inlined into every build |
| `assets/file-navigator.js` | The All files navigator: the directory tree with its folder totals, the groupings and sorts, the facet filters with their counts and the path search, inlined into every build |
| `assets/bulk-verdicts.js` | What a bulk verdict writes, which files it leaves alone because they carry an Issue, and what undoing any verdict or line mark puts back, inlined into every build |
| `assets/reading-frames.js` | How the tour and All files lay the code out: a chapter's frames, each a file read by consecutive passages (a bulk passage read in each file it owns lines of, its covered lines folded), a file's one frame holding every passage in it, and each frame's segments (passages, context, folds and lines read elsewhere), its routine runs, the next and previous passage, and who owns a line, inlined into every build |
| `assets/review-keys.js` | The keyboard shortcuts of the tour, All files and By commit, what each key does on each view, and the list `?` shows, inlined into every build |
| `assets/peek-placement.js` | Where a peeked card opens: below or above its link, else beside it, else over the page, so that only a card taller than the screen scrolls, inlined into every build |
| `assets/saving.js` | The id each review record is stored under, shortened with a digest where the target is longer than the store allows; what the page does when the store refuses a write: ask again later, set that record aside, or stop writing; and the journal of changes the store has not taken, with which of them to send again after a reload, inlined into every build |
| `assets/rechecks.js` | What the reviewer raised that a later pass should re-check, and what each re-check at the current head found, inlined into every build |
| `assets/deck-release.js` | What of a partial deck is still being written: the pending chapters, whether a chapter is ready, every finding check from `finding-checks.json` and the chapters with the chapter it is listed in, the pending chapter a decision's evidence awaits, and the one a file belongs to or an unchecked finding's re-check awaits; what a visit has seen and what arrived since the last one; and whether a decision was revised since its verdict, inlined into every build |
| `assets/asking.js` | Questions for Claude: a question's id, the thread under a passage, decision or finding with each answer, the open questions and the kept answers still to fold, whether an answer's cited lines changed since it was given, the Markdown that carries them to Claude, and the length a question may run to, inlined into every build |
| `assets/place-memory.js` | The reviewer's place in the deck, the view and scroll they left, kept for the tab so a reload or a republish returns to it, whether its host reopens the page at that address, at none, or at the view of an item it named; the place anchored on the passage at the top of the view, returned to wherever a new version lays it out, when a place the store kept is resumed over the tab's, never one measured where nothing could be seen, and when a place seen later may replace it, inlined into every build |
| `assets/skeletons.js` | The shape of content still to arrive, drawn as a grey skeleton until it does: the widths of a paragraph's lines and the indents and widths of a code block's, the same each time the same content is drawn, inlined into every build |
| `assets/moved-lines.js` | Which diff rows are part of a moved block, where each came from or went to, and which row starts its block, inlined into every build |
| `assets/symbol-index.js` | Where each identifier in a code row is defined, ranked, where the PR uses it, and which identifiers link: only those used the way their definition is, and never a parameter of the enclosing function, and the smallest block enclosing a passage, inlined into every build |
| `assets/test-families.js` | A family's summary grouped by outcome or tabled as scenarios, each quoted value found or not; its later cases and the marks on each line, inlined into every build |
| `assets/test-pins.js` | Whether an item is pinned, by a named test, a test passage or a resolved criterion; the pin map of a chapter and of the whole deck; and the runs of test passages that share a first pin, inlined into every build |
| `assets/catalogue.js` | The Reference catalogues: every decision, abstraction, invariant, risk and named test, each with where it was declared or what names it, inlined into every build |
| `assets/review-pace.js` | How fast the reviewer reads, from their own records: sittings, the lines read at a measurable pace and those confirmed in bulk, pace per layer, hours left and a path's minutes, put in words; inlined into every build |
| `assets/review-activity.js` | What the reviewer opens and for how long: spans of active time on each view and item, when to write them, documents that fit the store, what to do when it refuses, and, read back, the time on each item and what was opened but not marked; inlined into every build, recorded for the owner alone and never shown |
| `../diagram-kit/` | The diagram kit, a skill beside this one: it checks and lays out every diagram of a kind a `draw-*` skill draws when the page is built, and its renderer, stylesheet and tracing are inlined into every build. Tracing follows a graph's arrows, outbound and inbound, from every box the reviewer has pressed; pressing a box again drops it and Esc clears them all |
| `assets/vendor/` | marked 12.0.2 and highlight.js 11.9.0, inlined by the standalone build |
| `scripts/export_trees.py` | Base and head copies of every changed file, and `data/renames.json`, through the GitHub API |
| `scripts/export_definitions.py` | `data/outside-definitions.json`: the definitions, in files the PR leaves alone, of the names its added lines call or name as types, read from the head commit through jj or git |
| `scripts/extract_diff.py` | `data/diff.json` from those trees, with blocks moved within or between files and renamed files' old paths |
| `scripts/export_commits.py` | Every file each commit leaves behind, through the GitHub API |
| `scripts/extract_commits.py` | `data/commits.json`: each commit's hunks, every changed line traced onto the whole diff |
| `scripts/recover_head.py` | `data/heads/<head>.json` and `data/heads/commits/<head>.json` for an earlier head the workspace kept nothing for, exported from GitHub and extracted as a build would have kept them |
| `scripts/parse_review.py` | `content/findings.json` from a review-pr review |
| `scripts/criteria_map.py` | `content/criteria.json` from a plan's acceptance-criterion map |
| `scripts/decision_log.py` | The plan's decision log, `data/decision-log.json`, when the plan keeps one: each entry, its status, its anchors and its lines in the plan |
| `scripts/passages.py` | `data/passage-candidates.json`: the read candidates over every changed line, by chapter, and the bulk regions the build could confirm; with `--unplaced`, only the lines no passage owns |
| `scripts/pass_bundle.py` | `briefs/bundle-<pass>-<n>.md` and `briefs/bundle-<pass>.json`: what one reading pass reads, in parts of at most 1,800 lines and 80 KB: the pass, its decisions and decision-log entries, the prior findings, the commits and the description, then each of its files with its candidates and moves and its changed lines in the block around each change, the rest folded; the manifest gives the parts and the changed lines |
| `scripts/symbols.py` | The declarations in each changed file, with their block extents and Rust's `impl` blocks, read by a regex heuristic outside strings and comments: the symbol index the build writes |
| `scripts/test_families.py` | The families of near-identical tests in a test passage: each case aligned against the first, what differs, the statements every case holds, and each value a summary quotes found among that case's tokens |
| `scripts/build.py` | The standalone page, or the hosted layout, with every reference checked, every passage and ledger row compared with the code it quotes, and each way through sized from what it reads; `--reanchor` moves those whose code shifted |
| `scripts/smoke.js` | Headless-Chrome check of every route, custom views included: errors, unresolved code, phone-width overflow, lines read flowing between the tour and All files, every kit diagram put through the kit's own checks (text inside its box, nothing overlapping, tracing, a box's ↗ control following its link), a passage named in prose linking to its chapter at that passage, a passage naming everything it carries and each name opening what it names in place, a decision named in the design opening in a popover whose verdict marks every link to it, Back returning a view to where it was scrolled, every link to an item that takes a verdict carrying its mark, every line a passage focuses on marked in its code, a moved block's rows drawn as moved and linked to where they came from, a verdict from an earlier head leaving rewritten lines unread, each catalogue drawing one card per item and a verdict given in one showing at the passage that first carries it, the design article drawn whole with its excerpts resolved, every observation listed in Findings and narrowed by source, the readiness gates matching their model and following a verdict, the verdict control driving the top bar, each decision met once in the tour, at phone width the top bar on one line, a catalogue's filters folded and stuck below it, an item opened by its address landing below both and a peek unfolding below its paragraph, your pace and the time left following verdicts, bulk confirmations named apart, the records copyable as JSON, each way through timed and quicker at a faster pace, activity recorded for the owner alone, apart from review saving, an identifier in the tour's code peeking to its definition and its uses, in a row of its own at phone width, opening at the definition landing on its line lit until the next click or key, no popover that fits the screen scrolling, a tests part opening with its pin map, unpinned items flagged there and in Tests, each run of test passages headed by what it pins and a verdict given in the map showing in Invariants, a family read at full width, its summary's values checked and lit in its code, a ✓ toggling its tokens lit one value at a time, each later case showing only what differs, its folds opening without reading anything and read with the first case, and one read claiming every case, a tour reopened by its host or with its code late returning to the scroll left, a passage returned to by Back marked without an edge beside its notes' own, a hand-drawn figure's strokes kept at their drawn width, the hosted layout served on 127.0.0.1 showing nothing marked `hidden` and filling the screen at both widths, screenshots (a tall view in 5,000 px tiles); fails rather than hangs when Chrome stops answering |
| `scripts/capture.js` | The smoke check's limits on Chrome: the tiles a tall screenshot is taken in, and the deadline on every DevTools call |
| `scripts/profile_review.js` | A review's profile from its exported records: sittings, pace per layer, what was confirmed in bulk and how the pace moves with the bulk cutoff, and, given the activity, the time on each view and item and what was opened but not marked; given the questions, how asking was used beside the notes (`reference/asking.md`, "How we judge asking") |
| `scripts/build_cost.py` | What a build cost, per pass, from the session's transcripts; used to judge changes to how decks are built |
| `scripts/compare_passes.py` | Two decks' tests parts set side by side, for choosing the tests-and-records pass's model: pins, finding checks, warnings and words, a blind sample of their notes for a reviewer to score, and the verdict on criteria fixed in advance |
| `reference/` | The content model, the reading-pass, tests-pass and design-pass briefs, the contract reading passes write to, and the custom-view guide |
| `examples/` | A real chapter at the expected standard, with its figures, abstractions and decisions; a real design article, written by the design pass for PR 250 (`examples/design-article.json`); and the PR 170 prune simulator with its specification |
| `evals/baselines/` | Profiles of finished reviews, with the records and content they were made from, and what past builds cost: the figures later changes are judged against |

The shell is a starting point. Copy `assets/page.html` to the workspace and
change it when the PR calls for something the shell cannot do; the build uses
the workspace copy.
