---
type: "pr-description"
id: "276"
title: "Keep explore-pr review state right across pushes, and re-check what the reviewer raised"
date: "2026-12-04T12:18:29+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/276"
pr_number: 276
tags: ["explore-pr", "skills", "review", "visualisation"]
revision: "512f7fe1a805c0e4a57ca38e9f65ca4b959f9c27"
repository: "accelerator"
last_updated: "2026-12-04T12:18:29+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Keep explore-pr review state right across pushes, and re-check what the reviewer raised

## Summary

A review deck is usually updated after a fix pass, and sometimes after that
its saved state seemed corrupted: marking a file reviewed failed, or reading
done earlier quietly disappeared. There was no single bug. Four separate
faults each lost or mangled review state, and this PR fixes each one:

- one refused write stopped all saving;
- giving a verdict again skipped or cleared it rather than re-recording it;
- a rebase orphaned every commit verdict;
- a build could overwrite the diff kept for an earlier head.

It also adds the flow the update exists for: after a push, the skill
re-checks everything the reviewer raised against the new code, and the deck
shows what each re-check found.

Stacked on #275.

## Changes

- **Saving survives a refused write** (`assets/saving.js`, new):
  - The store rejects a document id longer than 200 bytes with
    `invalid_argument`. The page used to turn writing off for the whole
    session and show a "Read-only" banner, so every later mark was lost.
    Other failed writes were dropped from `pending`, so the next snapshot put
    the old record back. PR #258's longest id is 195 bytes.
  - An id over 200 bytes is now kept under its first characters and a digest
    of the whole. The record's `target` field still holds the full target,
    and ids within the limit are unchanged.
  - A busy or unreachable store is asked again, waiting from 0.5 s up to
    30 s. A record refused outright is set aside and named in the banner,
    while the others carry on saving. Only a refusal of permission makes the
    page read-only. The banner also counts the changes waiting to be saved.
- **Giving a verdict again re-records it at this head**
  (`VerdictMarks.needsRecording` and `afterPress`):
  - `r` and bulk verdicts skipped a verdict whose status was unchanged, so a
    verdict given at an earlier head could never be refreshed.
  - Pressing the button of such a verdict cleared it.
  - Now a verdict given at an earlier head is given again at this one, by
    key, bulk or button. The button still clears a verdict given at this head.
- **Commit verdicts survive a rewrite**:
  - Commit and commit-file verdicts record the whole-diff lines they read,
    file by file, as `claimed: [{ path, lines }]`. A verdict whose commit no
    longer exists still reads those lines, carried through lineage
    (`commitReadLines`, `orphanedCommitClaims`).
  - Each build keeps a digest of every commit's added and removed lines in
    `data/heads/commits/<head>.json`, ignoring line numbers and context. A
    commit no longer in the PR whose digest exactly one current commit shares
    passes its `commit:`, `commitfile:` and `lines:commit:` records on to that
    commit (`commit_renames`, `TargetRenames.ofCommits`).
- **Lineage is never lost**:
  - `remember_head` keeps a head once and never overwrites it. If
    `data/diff.json` is not the diff kept for `pr.head`, the build warns.
    Before, building after a re-export but before updating `pr.head` saved
    the new diff under the old head, so every verdict from that head claimed
    the wrong lines.
  - `scripts/recover_head.py` (new) exports an earlier head from GitHub,
    which keeps force-pushed commits reachable by SHA, and runs it through
    the build's own extraction. It writes that head's diff and commit
    digests.
- **Re-checks after a fix pass** (`assets/rechecks.js`, new):
  - The skill writes `content/rechecks.json`:
    `[{ target, outcome: addressed|partly|open, said, head }]`. The build
    checks each entry and leaves out any with an outcome it cannot show.
  - What counts as raised: a concern, question or issue, or a note, given
    before the PR moved. *Follow-up*, *reject*, agreement and the overall
    verdict are left out.
  - A re-check stands only at the head it names, so the next push leaves it
    stale rather than carried over.
  - The page shows each outcome under the item's control. **Your notes**,
    the banner and the Markdown export sort what was raised into addressed,
    partly addressed, still open and not re-checked yet.
- **Docs**:
  - `SKILL.md` says a filled-in deck can always be updated.
  - `reference/re-running.md` adds the steps: recover missing heads, set
    `pr.head` before building, re-check what the reviewer raised.
  - `reference/content-model.md` covers storage ids, failed writes,
    re-giving verdicts, commit claims, commit renames and `rechecks.json`.
  - `reference/page.md` lists the new modules and script.

## Context

- Follows #275, from the same round of feedback on reviewing PR #258.
- Checked end to end on the PR #258 deck, moved from `0868b4bc` to `ff818d3e`
  and published:
  - The branch had been rebased, so none of the 82 old commit SHAs
    survived. 76 commits passed on their verdicts by unchanged patch, and the
    other 6 kept the lines they read.
  - All 33 of the reviewer's stop verdicts still cover their lines at the
    new head.
  - `recover_head.py` reproduced the kept diff and commit digests for
    `0868b4bc` byte for byte.

## Testing

- [x] Written test first. Each change was preceded by a failing node test,
  pytest test or smoke probe:
  - smoke: a fake store that refuses one record outright and is unavailable
    twice for another; a verdict from an earlier head given again by key,
    button and bulk, with the button still clearing one from this head; a
    vanished commit's verdict still reading its lines; re-checks shown with
    the item, summarised, announced and exported;
  - pytest: commit renames, a kept head never overwritten, recovering a head,
    `rechecks.json` checks;
  - node: `saving`, `rechecks`, verdict re-giving, bulk plans, commit claims
    and renames, and the notes export.
- [x] Skill suites pass: 368 pytest and 290 node tests
  (`uv run pytest -q .claude/skills/explore-pr/tests`,
  `node --test .claude/skills/explore-pr/tests/*.test.js`).
- [x] `uvx ruff format --check` is clean. `uvx ruff check` reports the 40
  findings already on the parent branch, plus the missing copyright notice
  (CPY001) on the four new files, which every existing script and test in
  the skill also lacks.
- [x] `scripts/smoke.js` reports `"ok": true` after each commit, on the
  PR #258 deck at `0868b4bc`, and on the same deck moved to `ff818d3e`.
- [x] The store's 200-byte limit was confirmed against the real store: a
  probe write with a 200-character id was refused, and nothing was written.
- [ ] `mise run` was not run: none of its tasks covers `.claude/skills/`, and
  it reformats in place.
- [ ] A re-check pass was run on one deck only (PR #258), whose fix pass
  touched only the proof tests: 1 of 33 raised items was addressed.

## Notes for Reviewers

- ⚠️ Pressing the button of a verdict given at an earlier head now gives it
  again instead of clearing it. Clearing such a verdict takes two presses.
- ⚠️ A build now exits 1 when `data/diff.json` is not the diff kept for
  `pr.head`, until `pr.head` is set to the head the diff was exported at.
- A commit verdict's `claimed` is a list of `{ path, lines }` objects, while
  a stop's or file's stays a list of line ranges. Records written before
  this PR have no commit claims, so a vanished commit's old verdict reads
  nothing.
- Commit renames need an exact match: if two current commits share a patch,
  neither takes the old commit's records. A commit whose patch changed keeps
  only the lines it read, not its verdict on the new commit.
- `recover_head.py` uses GitHub's compare API, which returns at most 250
  commits and 300 files.
- `SKILL.md` is at its 360-line limit after the update note.
