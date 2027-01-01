---
type: "pr-description"
id: "421"
title: "[PP-1143] Keep a browser's sampling from delaying the cases beside it"
date: "2027-01-01T14:06:00+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1143"
parent: "work-item:PP-1143"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/421"
pr_number: 421
tags: ["design-automation", "daemon", "tests", "flakes"]
revision: "2a897fad"
repository: "accelerator"
last_updated: "2027-01-01T14:06:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1143] Keep a browser's sampling from delaying the cases beside it

## Summary

This corrects a flake that #418 brought in. "Or why they could not be read, with
the failure it would have been without them" expected a rejection after about
12 s and got it after 17.8 s in
[a macOS unit job](https://github.com/atomicinnovation/accelerator/actions/runs/53146736123/job/164576555783).

It also names the roll-up `test:integration-without-browser`, new in #418, in
the list in `CLAUDE.md` of the roll-ups that ignore `--filter`.

## Cause

When a cold start fails, the test supervisor now samples the browser. That
reading is synchronous and can take up to 5 s. The cases of a suite share one
event loop, so one case's reading held back the deadlines of the cases beside
it. In the failed job the three cases with a bound of 12 s all ended together,
at about 17.7 s.

## Changes

- **Supervised cases**: they leave the sampling out, unless they test it.
- **A suite of its own**: the one supervised case that samples a real process
  is now in `supervised-daemon-browser-sample.test.js`, where it delays no
  other case. The floor of suites goes from 27 to 28.
- **The default**: a new case pins that the supervisor samples by default.
- **`CLAUDE.md`**: the new roll-up is in the list, and the text says that the
  roll-ups run all their tests. The new one does not run everything.

No assertion is weaker. Only the test supervisor's tests change; the daemon that
a real crawl runs does not.

## Testing

- [x] With a reading of 7 s in a throwaway copy, the old suite fails with the
  same message (19,141 ms, expected about 12,000 ms), and the new one passes.
- [x] The unit lane passes with 319 tests, and the runtime lane with 40.
- [x] `mise run fix` changes nothing, and `mise run check` and the bare
  `mise run` exit 0.
- [ ] The macOS unit job of this pull request passes.
