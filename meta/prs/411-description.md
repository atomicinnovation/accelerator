---
type: "pr-description"
id: "411"
title: "[PP-1121] Warn when a run's Chromium cold starts are slow"
date: "2026-12-31T21:04:08+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1121"
parent: "work-item:PP-1121"
relates_to: ["work-item:PP-1114"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/411"
pr_number: 411
tags: ["design-automation", "playwright", "ci", "flakes"]
revision: "1805b93a44d8cb5ef9760ef32eff1632c64a7c94"
repository: "accelerator"
last_updated: "2026-12-31T21:04:08+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1121] Warn when a run's Chromium cold starts are slow

## Summary

**This is the lower of two stacked pull requests: this one and #412.** They
merge together through the top one, #412, which holds the commits of both and
whose base is `main`. Do not merge this one by itself.

The design-automation runtime lane now raises one warning annotation when the
median Chromium cold start of an unfiltered run is above 10 s. The warning fails
nothing.

A daemon test tolerates up to 32 s of cold start. A Chromium or Playwright
update that made every start take 25 s would leave the lane green and minutes
slower, and nobody would be told. The usual start takes about 3 s.

This is the third and last phase of PP-1121. #409 merged the first two, which
show why a single start hung.

## What the job shows

A run with cold starts of 3, 9, 12 and 25 s gives:

```text
::warning title=Chromium cold starts are slow in the design-automation lane::The median of 4 cold starts was 10500ms, above 10000ms.
```

| Run | Warning |
|---|---|
| Median above 10 s, all tests pass | yes, and the lane passes |
| Median above 10 s, a test fails | yes, and the lane fails as before |
| Median of 10 s or less, even with one start of 30 s | no |
| Filtered with `--filter` | no |
| No finished cold start | no |
| Slow warm-up, usual cold starts | no |

## Changes

- **The warning**: `tasks/test/cold_starts.py` reads the `# cold start <n>ms`
  lines that the suites already print. `design_automation` calls it before it
  decides the lane's result. A test holds the pattern to the line that the
  supervisor renders.
- **An annotation that cannot be written**: the error goes to stderr and the
  lane's result stands. The dev build's retry already did this, so
  `annotate_or_report` now holds it for both.
- **Documentation**: `tasks/README.md` states the threshold and when the
  warning appears. A test holds the figure to the code's.
- **Work item**: PP-1121 no longer says that a browser waiting for a disk is
  slow. #409 had changed the README and the evidence to say that such a wait
  settles nothing.

No workflow changes. The `test-integration` job already prints the annotations
in its last step.

## Why the median, and why 10 s

One contended start would trip a limit on the slowest. Over the 32 macOS jobs
read for PP-1114 (1053 cold starts), the median of a job was 1.9 to 4.4 s, even
in the job with a start of 21.6 s. So 10 s is more than twice the highest job
median, and a third of the 32 s bound.

It would not have caught the hang of 2026-12-31, because one slow start does
not move a median.

## Context

- Work item: `meta/work/PP-1121-show-why-a-chromium-cold-start-was-slow-in-the-design.md`
- Plan and its Decision Log (D12 to D14 are new):
  `meta/plans/2026-12-30-PP-1121-make-slow-chromium-cold-starts-visible.md`
- Validation:
  `meta/validations/2026-12-30-PP-1121-make-slow-chromium-cold-starts-visible-validation.md`

## Testing

- [x] 13 new cases for the lane, and two for `annotate_or_report`
- [x] The runtime lane on macOS, with the real Playwright: 40 cases, and no
      warning
- [x] `mise run fix` changes nothing, and `mise run check` and the bare
      `mise run` exit 0
- [ ] The Ubuntu integration job of this pull request passes, with no cold-start
      warning unless its median is above 10 s
- [ ] The same for the macOS integration job, which first runs after the merge

## Notes for Reviewers

- Start with `tasks/test/cold_starts.py`, then its call in
  `tasks/test/integration.py`.
- No test makes a real runner slow. The tests feed the lane made-up
  output, and one ties its form to what the supervisor renders.
