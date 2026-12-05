---
type: "pr-description"
id: "275"
title: "Fix explore-pr's scrolling, the m key and commit progress, and show reading progress on the map"
date: "2026-12-03T23:47:18+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/275"
pr_number: 275
tags: ["explore-pr", "skills", "review", "visualisation"]
revision: "cad1897bed0e4255322e46cf2c68d9445aab554c"
repository: "accelerator"
last_updated: "2026-12-03T23:47:18+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Fix explore-pr's scrolling, the m key and commit progress, and show reading progress on the map

## Summary

Reviewing PR #258 with a hosted explore-pr deck turned up six problems:

- The page had no scrollbar, so there was no telling how far through a view
  the reader was.
- A tour stop's code scrolled inside a fixed 560 px box, even beside a much
  taller column of notes.
- Peeked cards (decisions, invariants, risks, findings) almost always
  scrolled, even on a screen with room for all of them.
- The attention map said nothing about what had been read.
- After switching file, `m` sometimes marked the first unread chunk, did
  nothing, or unmarked a chunk the reader had marked.
- In By commit, a commit could stay unreviewed with every file in it read.
  A merge, or a commit whose every line a later commit rewrote, could never
  look done.

This PR fixes all six, each in its own commit.

## Changes

- **Page scrollbar**: the page's own scrollbar shows again. The left nav and
  the file tree still hide theirs.
- **Tour stops**: a stop's code grows to the height of its notes column before
  it scrolls, and never below 560 px. A `ResizeObserver` writes each notes
  column's height to `--note-h` on its stop. Below 980 px, where notes and code
  stack, the code keeps the plain 560 px limit.
- **Peeked cards** (`assets/peek-placement.js`, new): a card opens below its
  link if it fits there, else above, else beside the link (centred on it),
  else over the page. Only a card taller than the screen scrolls. There were
  two causes:
  - the card was squeezed into the space directly above or below its link;
  - the card was measured by `scrollHeight`, which leaves out its 1 px
    borders, while `max-height` is border-box. Even a card with room to spare
    came out 2 px short and scrolled.

  A card also moves again if its content grows after it opens.
- **The `m` key**: `m` acts on the chunk the reader chose with `]`, `[` or `n`.
  If none is chosen, it acts on the first chunk in the current file that still
  has unread lines (`chunkInHand` in `review-coverage.js`). Before, it fell back
  to the first chunk below the top bar, read or not. If the reader had marked
  that chunk, `m` unmarked it. The `?` list now says which chunk `m` takes.
- **Commit progress** (`commitProgress` in `review-coverage.js`):
  - A commit row counts lines read out of lines counted, as its bar and the
    folders already did. It used to count files with a verdict, so lines read
    in All files or the tour filled the bar but left the count at "0/3 files".
  - A commit, or a file in one, that counts no line has **nothing to review**
    and shows as done: a full bar, a "—" count, and done in the Commits meter
    and the "still to read" filter. That covers merges and commits whose
    every line was superseded. PR #258 has two of these: `8c0ecead` and
    `56dbdabd`.
  - The commit pane says "Nothing to review: later commits superseded all N
    lines."
- **Attention map**:
  - A pale band rises up each tile as its lines are read, and a fully read
    tile gets a ✓.
  - Tiles say "· 40% read" or "· read". The tooltip and a new **Read** column
    give "read/total · %".
  - The budget line adds how many hours are still to read, at the existing
    rates.
  - It all updates live as verdicts and marks change. The percentage
    (`percentRead`) says 100 only when every line is read, and 0 only when
    none is.
- **Docs**:
  - `reference/content-model.md` states when a commit is read and when it has
    nothing to review.
  - `reference/page.md` lists `assets/peek-placement.js`.

## Context

- Follows PR #257. Every change came from reviewing PR #258 with a deck built
  by the skill.
- The other feedback item, keeping a deck right through later pushes to the
  PR, is not in this PR. It covers stamping commit verdicts with a head,
  re-giving a stale verdict, writes that fail silently, and a flow for
  updating the deck after a fix pass. That is the next piece of work.

## Testing

- [x] Written test first. Each change was preceded by a smoke probe or node
  test that failed:
  - smoke: the page scrollbar; every tour stop of PR #258 for cramped or
    overgrown code; a peek of each kind for needless scrolling; `m` in All
    files and By commit; commit rows read through file verdicts and commits
    with nothing to count; map tiles, the Read column and the hours left
    after a verdict and after marking half a file;
  - node: 7 tests for `peek-placement`; tests for `chunkInHand`,
    `commitProgress`, `percentRead` and the navigator's "nothing to review"
    progress.
- [x] Skill suites pass: 349 pytest and 259 node tests
  (`uv run pytest -q .claude/skills/explore-pr/tests`,
  `node --test .claude/skills/explore-pr/tests/*.test.js`).
- [x] `uvx ruff format --check` is clean. `uvx ruff check` reports the same 40
  findings as on `main`, none in touched lines.
- [x] `scripts/smoke.js` reports `"ok": true` on a page built from PR #258
  after every commit. Before the first commit, its `arrowMoves` check failed on
  that page because the focused row in the file list was the last row. The
  check now steps up from the last row.
- [x] A hosted page for PR #258 was published to a test artifact, and the map
  and peek changes were checked by screenshot.
- [ ] `mise run` was not run: none of its tasks covers `.claude/skills/`, and
  it reformats in place.
- [ ] Smoke ran on one deck only (PR #258), in headless Chrome, in the light
  theme. The map's pale band uses `--panel`, so in the dark theme it dims a
  tile rather than paling it. That was not looked at.

## Notes for Reviewers

- ⚠️ A commit row's count now counts lines, not files with a verdict. A reader
  used to "2/5 files" will see "120/340".
- ⚠️ Commits with nothing to review now count as done in the Commits meter,
  so its total can rise without the reader doing anything.
- A peeked card that fits neither above nor below its link may open beside it
  or, failing that, over the page, covering the link. Escape, Close and a
  click outside still close it.
- `REVIEW_RATE` is now shared by the budget line and the hours left. The rates
  are unchanged.
