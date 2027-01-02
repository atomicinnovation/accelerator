---
type: "pr-description"
id: "436"
title: "Read every mise task of a step, and free the release tests from the clock"
date: "2027-01-02T02:05:49+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/436"
pr_number: 436
tags: ["testing", "build-system", "ci"]
revision: "609cb1ebdf42b7d1cf23b0723962cdccc3afffe4"
repository: "accelerator"
last_updated: "2027-01-02T02:05:49+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Read every mise task of a step, and free the release tests from the clock

## Summary

Two faults in our own tests. Nothing that ships changes.

## Changes

- **The reader of `mise run` in the workflow tests.** It took an option for the
  task, so `test:unit:tasks` failed with `KeyError: '--continue-on-error'` on
  every generated experiment workflow. It also saw only the first task of
  `mise run a ::: b`. A second reader in the same module did both correctly; it
  is now the only one.
- **The test of an upload that outlasts its limit.** It shortened the limit to
  3 s for every upload, so the retry also had to finish in 3 s. The limit now
  expires only on the call that hangs.
- **That test also passed without any limit**, after 60 s, because the stand-in
  for `gh` ended its own hang. The stand-in now hangs until its caller ends it,
  and the test checks that the limit was the reason for the retry.
- **Two neighbours raced a clock too.** The interrupted upload gave the stand-in
  30 s to start; the interrupted check had to be interrupted before all the
  checks were over. Both now wait for the event itself.

## Testing

| Made slow or broken on purpose | Before | Now |
| --- | --- | --- |
| Each `gh` call 4 s slower | Fails | Passes |
| First `gh` call 31 s slower, interrupted upload | Fails (every call slowed) | Passes |
| Interrupt 8 s late, interrupted check | Fails | Passes |
| No upload limit | Passes after 63 s | Fails in 1 s |
| No retry | Not run | Fails in 1 s |

- [x] The changed test files, three times with four busy loops per core: 178 passed
      each time, in under 20 s
- [x] `mise run fix` changes nothing; `mise run check` and `mise run` exit 0

## Notes for Reviewers

The reader still takes the value of an option for a task, as in
`mise run -j 4 lint`. No workflow does that, and the task graph would fail on it
with a `KeyError`.
