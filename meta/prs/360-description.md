---
type: "pr-description"
id: "360"
title: "[PP-1086..PP-1094] Capture nine orchestration follow-ups in Linear"
date: "2026-12-28T18:15:09+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
relates_to: ["work-item:PP-1086", "work-item:PP-1087", "work-item:PP-1088", "work-item:PP-1089", "work-item:PP-1090", "work-item:PP-1091", "work-item:PP-1092", "work-item:PP-1093", "work-item:PP-1094"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/360"
pr_number: 360
tags: ["work-items", "linear-sync"]
revision: "c207fdf6f9bc6c57cda97e96713f9a384a8408b9"
repository: "accelerator"
last_updated: "2026-12-28T18:23:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1086..PP-1094] Capture nine orchestration follow-ups in Linear

## Summary

Records nine follow-up work items that came out of running long,
coordinator-driven orchestrations, and pushes them to Linear so each one has
its tracker key. Seven are improvements to core skills so they can run
delegated or unattended; one is a bug in `update-body`, and one is a merge
helper for the tracker sync records.

## Changes

- Adds the nine items, drafted first under provisional `draft-` IDs and then
  promoted by a targeted, push-only `/sync-work-items` run:
  - PP-1086 (was draft-0gxap0): a journal document type, starting with the
    decision journal.
  - PP-1087 (was draft-87wpm5): a depth argument for `explore-pr`, so it can
    run without a prompt.
  - PP-1088 (was draft-answ8g): a delegated mode for the stress-test skills.
  - PP-1089 (was draft-dhpar9): an autonomous mode for the review skills.
  - PP-1090 (was draft-gsey76): a short result block for delegated skill
    runs.
  - PP-1091 (was draft-kmxmmd): per-phase `implement-plan` runs that
    automate the manual checks they can.
  - PP-1092 (was draft-mxb7vb): one decision-involvement setting read by
    every interactive skill.
  - PP-1093 (was draft-qfeeh6): a merge helper for machine-managed sync state
    files, under PP-167.
  - PP-1094 (was draft-rvr5dv): `update-body` posts the description's
    frontmatter into the PR body (bug).
- The promotion renamed each file to `PP-NNNN-<slug>.md` out of
  `meta/work/drafts/`, set `id` and `external_id`, kept the draft ID in
  `aliases`, and rewrote the cross-links between the nine onto the new keys.
- Updates `.accelerator/state/integrations/linear/last-sync.json` with the
  nine new baseline entries.
- Corrects the items after the first review
  (`meta/reviews/prs/360-review-1.md`): the review skills' verdicts are REVISE, not REQUEST_CHANGES (PP-1089); the
  stress-test skills ask in conversation, not through `AskUserQuestion`
  (PP-1088); per-phase runs must also settle commit granularity without
  asking (PP-1091); a merge driver cannot help a PR merged on GitHub
  (PP-1093); and the decision journal can name a skill as the decider
  (PP-1086). PP-1088, PP-1089, PP-1090 and PP-1092 now link to each other,
  and the revised items are pushed to Linear.

## Context

The items capture what got in the way of a coordinator running for days
without a user present: prompts that cannot be answered, long skill output
filling the coordinator's context, decisions with no record, and sync-record
conflicts between parallel PRs.

## Testing

- [x] `accelerator work sync --push-only --preview` with the nine targets
  planned exactly nine promotions and nothing else; the apply run promoted
  all nine as `synced`, exit 0.
- [x] `accelerator corpus frontmatter validate` passes for each promoted file.
- [x] Every `work-item:` link in the nine files resolves to a file in
  `meta/work/`.
- [x] Checked the promotion's prose rewrites (the PP-1077 defect): every
  rewritten draft ID was a live reference to one of the nine, none was quoted
  or historical text, so none needed restoring.

## Notes for Reviewers

Whether PP-1088, PP-1089, PP-1090 and PP-1092 share one vocabulary for
unattended runs is left to refinement; PP-1092's open questions say to settle
it before any of them is planned.

The run was targeted, so `draft-pve89h` (promoted to PP-1100 on 2026-12-29),
which is also in `meta/work/drafts/`, was left as a draft and not pushed. Only
documentation and sync state change; no code is touched.
