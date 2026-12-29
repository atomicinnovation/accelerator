---
type: "pr-description"
id: "366"
title: "[PP-1022] Record the second and third post-merge prereleases"
date: "2026-12-29T12:51:26+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1022"
parent: "work-item:PP-1022"
relates_to: ["work-item:PP-1014"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/366"
pr_number: 366
tags: ["build-system", "ci", "release-guard", "measurement"]
revision: "f8e34e8457e821a6ed3c4fec57a563a518eaeadd"
repository: "accelerator"
last_updated: "2026-12-29T13:44:53+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1022] Record the second and third post-merge prereleases

## Summary

PR #358 replaced release-guard's release builds with a test-loopback
canary and added release-path checks to `prerelease:prepare`, with a
22 s falsifier on the work those checks do on their own in each of the
first three post-merge prereleases. This PR records prereleases 2 and
3, the first two whose success lines are flushed and so timed exactly,
and judges the falsifier over all three: it does not fire, and every
new release-path check passed in each. On 2026-12-29 the user decided
(option A) that the falsifier is judged by the reading the plan
defines, with the wider 5.6-style readings kept as context.

## Changes

- **Ledger** (`meta/measurements/PP-1014-experiment-ledger.md`,
  `release-guard-canary-ubuntu`'s notes):
  - prerelease 2 (`v1.24.0-pre.147`, run 52413245303, job
    162143519568): the separately timed work is 5.6 s read as defined
    (13.9 s measured as 5.6 was); `prerelease:prepare` took 1458 s,
    the rise over prerelease 1 lying in the shipped cross-compiles;
  - prerelease 3 (`v1.24.0-pre.148`, run 52505697574, job
    162457197326): 4.6 s read as defined (12.9 s measured as 5.6 was),
    about 1.1 s below prerelease 2, nearly all of it in the canary
    builds (3.82 → 2.79 s); `prerelease:prepare` took 1193 s, the
    265 s fall from prerelease 2 again in the shipped cross-compiles;
  - the falsifier over the three: 15.6 s (an upper bound, from
    prerelease 1's buffered timestamps), 5.6 s and 4.6 s, none over
    22 s.
- **Plan** (`meta/plans/2026-12-26-PP-1022-redesign-release-guard.md`):
  Step 5's follow-through gains the two prereleases and the
  three-prerelease verdict; the open list drops the falsifier.
- **The user's decision** (2026-12-29, option A): a dated line in the
  ledger's decisions list and D43 in the plan's Decision Log record
  that the 22 s falsifier is judged as defined (at most 15.6 s, then
  5.6 s and 4.6 s), so it does not fire. Beside prerelease 1's 22.6 s
  in both, a note says it was inflated by block-buffered success lines,
  which `flush=True` in PR #359 fixed, and includes older work PP-1022
  did not add.
- **Validation**
  (`meta/validations/2026-12-26-PP-1022-redesign-release-guard-validation.md`):
  "The separately timed release-path work stays within 22 s in each of
  the first three post-merge prereleases" is ticked.
- **Work item** (`meta/work/PP-1022-redesign-or-remove-release-guard.md`):
  the post-merge comparison criterion's open note records all three
  prereleases. The criterion stays open, as it also waits on the next
  8 qualifying pull-request runs and the merge-to-prerelease
  comparison; the `measure:check-coverage` criterion stays open on
  PP-1095.

## Context

- Work item: `meta/work/PP-1022-redesign-or-remove-release-guard.md`
- Plan: `meta/plans/2026-12-26-PP-1022-redesign-release-guard.md`
  (Phase 3, step 3 defines the falsifier; Phase 7, step 5 the
  follow-through)
- Prior post-merge evidence: PR #359 (prerelease 1 and the
  `flush=True` change)
- PR #365, merged as `d586e6c2` and cut as prerelease 3, touches
  nothing on the release path.

## Testing

- [x] `mise run fix && mise run check` exit 0.
- [x] Every figure read from the two jobs' logs with `gh` (read-only):
  the canary builds' `Finished` lines, the success lines' timestamps,
  the shipped builds' `Finished` lines, the step and task durations,
  the speed probe, the rust-cache restore and the warnings. Prerelease
  2's recorded figures (5.6 s, 13.9 s, the 29.7 s window) reproduce
  from its log by the same parsing used for prerelease 3.

## Notes for Reviewers

- The verdict rests on the as-defined reading: the canary builds'
  `Finished` durations, each canary's `Finished` line to its scan line,
  and the last scan to the four-launcher line. Prerelease 1 read 15.6 s
  that way from block-buffered lines; buffering only delays a line's
  timestamp, so that figure is an upper bound.
- The 5.6-style reading, from each shipped build's `Finished` line,
  also holds pre-existing staging and cache-guard work. It read 22.6 s
  in prerelease 1 (0.6 s over the bound, on buffered timestamps), then
  13.9 and 12.9 s. The user decided on 2026-12-29 that it stays
  recorded as context beside the as-defined reading, not judged
  against the bound.
- The speed probe read slower in prerelease 3 (all-core 0.762 s
  against 0.688 s) although its shipped builds ran 250 s faster, so the
  probe explains neither prerelease's shipped-build time.
- No Linear sync: PP-1022 syncs at closure.
