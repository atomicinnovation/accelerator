---
type: "pr-description"
id: "352"
title: "Record the Linear sync of four pushes, two conflicts and two promotions"
date: "2026-12-27T14:30:00+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
relates_to: ["work-item:PP-1043", "work-item:PP-1075", "work-item:PP-1076", "work-item:PP-1077", "work-item:PP-1068", "work-item:PP-1029", "work-item:PP-1079", "work-item:PP-1080"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/352"
pr_number: 352
tags: ["work-items", "linear-sync"]
revision: "fa9cfa37af633cad4956cd3006e94dcc1e7986fe"
repository: "accelerator"
last_updated: "2026-12-27T14:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Record the Linear sync of four pushes, two conflicts and two promotions

## Summary

Records the sync baseline after a Linear sync run once PRs #347 to #351
had merged. It pushed four items, resolved two conflicts and promoted two
drafts. PP-1022 and `draft-pve89h` were left alone, as their changes are
not on `main` yet.

## Changes

- **Pushed**: PP-1043 (done via PR #348), PP-1075, PP-1076 and PP-1077
  (extended by PR #349).
- **Promoted**: `draft-r8d055` to PP-1079 (done, PR #347) and
  `draft-adaz61` to PP-1080 (in progress, PRs #350 and #351). Each file
  moved out of `meta/work/drafts/` to its `PP-…` name, with the draft id
  kept in `aliases`.
- **PP-1068 conflict, kept local**: the remote had the 20 s macOS budget
  the local file already holds; its only difference was a Dependencies
  section without the local "Related" paragraph on PP-1075 and PP-1076.
  Nothing on the remote side was lost.
- **PP-1029 conflict, kept remote**: Linear holds the refined item (from
  the unmerged reference-runs work), which descends from the local edit
  and rewrites its copies-root bullet: the baseline root is now checked,
  not copied. The pulled body says Ready while the Linear state, and so
  `status`, stays `draft`.
- **PP-1043**: Linear's only change was the move to Done, which the local
  file already had, so it was a plain push.
- **References**: promotion also rewrote draft ids in PR titles and
  historical prose (the PP-1077 defect). The titles and H1s of #347, #350
  and #351, and the prose in #347, #348, #349, #350, #351 and PP-1043,
  name the draft id again (#349 ends unchanged), with a dated "promoted to
  PP-…" note where the sentence has since changed. The PP-1014 experiment
  ledger's mention of `draft-adaz61` gains the same note. Links,
  `relates_to`, `parent`, `work_item_id` and paths stay on the new keys,
  and the abbreviated draft path in #348's description now names PP-1080.
- `last-sync.json` gains entries for PP-1079 and PP-1080 (482 to 484); no
  entry was lost.

No code changed.

## Testing

- [x] `mise run fix && mise run check` passes.
- [x] `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'`
  passes.
- [x] A final `--push-only --preview` lists only PP-1022 (a conflict, left
  alone) and PP-1002 (a remote change to pull, out of this sync's scope).
