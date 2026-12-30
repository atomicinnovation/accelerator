# A streamed build

At standard and deep depth the deck is published in cuts. The reviewer judges
the design first, so the design pass runs beside the reading passes and the
first cut carries the design, its decisions and the design-level prior
findings. Each chapter follows as its passes finish, and a revise run
reconciles the design with the chapters at the end. At quick depth there are
no passes: build and publish once.

## Before any pass

Do this at step 5, before anything is spawned, so that every pass starts
from the same ids.

1. **A stub for each chapter**, `content/chapter-<id>.json`:
   `{ "id": "engine", "title": "Paced sends", "oneLiner": "≤ 25 words" }`.
   A reading pass fills it in.
2. **The decision register**, `content/design.json`, holding only the
   decisions you named for each chapter:
   `{ "decisions": [{ "id": "d-engine-slot", "decision": "Hold the slot
   until the response", "chapter": "engine" }] }`. A decision one chapter
   owns is `d-<chapter>-…`; a cross-cutting one is `d-design-…`. Give every
   decision a `chapter`, the cross-cutting ones the chapter whose passages
   should show it first: until that chapter is in, the page says the
   decision's evidence is on its way and the build only notes it. With a
   decision log, each active entry is one register decision, naming it in
   `logged`.
3. **`pending`** in `explore.json` lists every chapter id. A pending chapter
   is a placeholder in the page, whatever its file holds.
4. **The prior findings that bear on a decision**: mark them by their lenses
   and location. They go to the design pass with the decisions each bears
   on; the rest go to their chapters' passes, as step 5 says.
5. **The bundles**, with `scripts/pass_bundle.py`, now that the register
   exists: each bundle lists the register's decisions for its chapters.

## First cut

1. Spawn the design pass's first run and the reading passes together, in
   the background (`design-pass-brief.md`, `reading-pass-brief.md`).
2. When the design pass lands, before any chapter is taken in:
   - write a first `content/overview.json`: the design's figure first, a
     lede that gives the design's assessment and says the chapters are being
     written, and paths that start at Design;
   - write a provisional `content/readiness.json` whose summary says the
     deck is partial and what the design alone already shows;
   - build to exit 0 and run the smoke check (step 9);
   - publish hosted (step 10), or give the standalone file's path;
   - tell the user what is ready to judge and what is still being written.

A pass that finishes before the first cut is out waits for it.

## As each pass finishes

1. When a group's reading pass finishes, spawn its tests-and-records pass
   (`{skill dir}/reference/tests-pass-brief.md`, on the model it names) for
   the same chapters. A chapter arrives once both its production part and
   its tests part are written; the `records` chapter arrives with whoever
   writes it.
2. When chapters arrive, run
   `python3 {skill dir}/scripts/build.py {workspace} --check --about <ids>`,
   with their ids and their ledger rows' prefix, and fix each warning at
   its source, against the code. A decision declared both in the register
   and in a chapter is deleted from the chapter, which carries it. A
   decision the design pass added that an arrived passage shows gets that
   passage in its `carriedBy`.
3. Take the chapters out of `pending` and build to exit 0. No smoke check:
   that waits for the final build.
4. Hosted: build `--hosted` and publish to the same artifact, with the
   version the last publish returned as its base. Open pages reload in
   place, keeping the reviewer's place and unsent changes. Standalone: the
   file is rebuilt in place, and the reviewer reloads it.
5. Tell the user which chapters arrived and which are still being written.

If the user stops the review early, stop the passes still running, leave
their chapters pending, and say what was left unbuilt. The partial deck
stays valid.

## Revise and finish

1. When every chapter is in, fill the design-pass brief's revise run with
   the chapters and every pass's final message, and spawn it.
2. It updates the article and the assessments against the chapters, moves
   each decision a chapter declared into `design.json` or merges it into a
   register decision with `replaces`, and never changes an id.
3. Write the final overview and readiness (step 8), then run step 9 in
   full (the smoke check, screenshots and spot-checks) and publish the
   last time.
4. Tell the user which decisions the revise run changed. The page marks a
   judged decision whose content changed "Revised since your verdict", and
   a merged decision keeps its verdict.

## What it costs

- The design pass's two runs and the three to five extra publishes add
  about $12–30 (7–18%) to a build's median of $167, as `build_cost.py`
  counted it until December 2026, when it put whole builds at about three
  to six times their cost at the list prices of 2026-12-30.
- The first cut comes about 20 minutes after the start: 5–8 to reconnoitre
  and agree the shape, 12–15 for the design pass. A build published whole
  takes a median of 46.
- A review that ends early can stop the passes, which are two thirds of a
  build's cost.
- Describe each spawn by its role and pass, as "Design pass, first run",
  "Design pass, revise run", "Reading pass a" or "Tests pass a", so that
  `scripts/build_cost.py` can attribute what each cost.
