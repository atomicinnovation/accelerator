---
type: "pr-description"
id: "375"
title: "[PP-1107] Start every design-automation unit suite at once and split the slow ones"
date: "2026-12-29T23:42:08+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1107"
parent: "work-item:PP-1107"
relates_to: ["work-item:PP-1080", "work-item:PP-1022"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/375"
pr_number: 375
tags: ["build-system", "design-automation", "performance", "tests"]
revision: "78aadc14905fb10f434b8f31c3286735e85d7472"
repository: "accelerator"
last_updated: "2026-12-30T01:31:31+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1107] Start every design-automation unit suite at once and split the slow ones

## Summary

`test:unit:design-automation` grew to a 41.52 s fast-class Ubuntu median (52.19 s on macOS), mostly real sleeping in five suites that the lane ran three files at a time. This PR starts every suite file at once, splits the three suites that in turn set the lane's wall time into files of their own, and shortens the incidental waits of the three controllable cases in the suite that sets it last. It also fixes an unstable idle-exit case in the same lane, seen failing on PR #374. Locally the lane at the runners' concurrency of 3 goes from 36.63 s to 31.97 s, and with every file at once from 20.02 s to 14.44 s; on the runners, where only 2–3 files ran at a time, the plan expects about 16–19 s.

## Changes

- **Every suite file at once** (`tasks/test/unit.py`): the lane passes `--test-concurrency` equal to the number of suite files it discovers (D6), so its wall time is its slowest suite's. The suite floor now equals the number of suite files in the tree, pinned by a test (D4, D5, D11): 17 → 21 as the splits land; the case floor stays at 231.
- **`daemon-lifetime` split** into `daemon-lifetime`, `daemon-latest-request-record` and `daemon-browser-acquisition`, with the forked-daemon helpers in `__fixtures__/forked-daemon.js` (D7–D9).
- **`browser-warm-up` split**: the slow-first-launch describe moves to `browser-warm-up-slow-first-launch.test.js`, with the timing chain and runtime resolver in `__fixtures__/warm-up-runner.js` (D12, D13).
- **`supervised-daemon` split**: the phase-naming describe moves to `supervised-daemon-phases.test.js`, with the deadline, supervision and shared commands in `__fixtures__/supervised-daemons.js` (D14, D15); an unused identity-withholding handoff is deleted.
- **The slow-first-launch suite's three controllable cases** (D16–D20):
  - the load case runs on a runner that pays only its playwright-core load (≈14.2 s → 2.1 s);
  - the pair case's first launch is `CONTENTION_ALLOWANCE_MS + TIMER_GRANULARITY_MS`, just enough to tell it from a contended fast launch (≈13.2 s → 5.1 s);
  - the entry point's first launch is 1000 ms against a load pinned at no fake delay (≈2.1 s → 1.1 s).
- **Two idle-exit cases no longer race their own start-up** (D22). "A daemon that goes idle and exits on its own lets the supervision settle" gave its daemon a 300 ms idle budget, which starts when the daemon publishes itself. When the supervisor looked later than that, the daemon had already gone idle and withdrawn `server-info.json`, so the start-up was reported as failed. `daemon.test.js`'s idle case had the same fault. Both now use `IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS`, 2000 ms. `daemon.test.js`'s case also waits for the stop record instead of sleeping for 1500 ms, which would now end too early, and its timeout rises from 5 s to 30 s to leave room for that.
- No production code, no allowance and no real-timing bound changes, and no margin is shortened. `DEADLINE_MS` and `daemon-lifetime`'s idle budgets count as margins (D1). PP-1080's warm-up, cold-start deadlines and bounds stay as they are. Each split moves cases unchanged. The only lines not found verbatim in the new files are imports and, in the `daemon-lifetime` split, `run.js`'s relative path.

## Context

- Work item: `meta/work/PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md`
- Plan, with the classification of every slow case, the shared-state lists, the mutation runs, the measurements and the Decision Log (D1–D22): `meta/plans/2026-12-29-PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md`
- Research: `meta/research/codebase/2026-12-29-PP-1107-design-automation-unit-suite-real-waits.md`
- Validation: `meta/validations/2026-12-29-PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites-validation.md`
- TAP output of each phase's full-concurrency lane: `meta/measurements/2026-12-29-PP-1107-*-lane-all.tap`

## Testing

- [x] `mise run fix && mise run check` exit 0 on the rebased code. The bare `mise run` exited 0 at the end of Phase 5; it has not been run again since the review and idle-budget fixes.
- [x] Each phase's lane executes 231 cases, 231 passing, none skipped. The sorted case names equal the baseline's after every phase.
- [x] 20 consecutive `mise run test:unit:design-automation` runs pass after each phase, and again on the rebased code with the idle-budget fix: 231 cases each, median 15.14 s (14.86–16.06 s).
- [x] The idle-exit failure is reproduced on demand: with the observer looking only every 1000 ms, both cases fail at a 300 ms budget, the supervised one with the message CI gave, and both pass at 2000 ms.
- [x] Both idle-exit cases still fail when `daemon.js` never exits on idle. The change adds 0.18 s to the lane's median of three runs (14.98 s to 15.16 s).
- [x] Every converted case fails under each of its mutations, before and after shortening, and passes once restored (per-case table in the plan's notes).
- [ ] Contention evidence: at least 2 `test-unit` jobs per OS on this PR's head pass (see Notes).
- [ ] At least 5 final-code `test-unit` jobs per OS pass `test:unit:design-automation`, and at least 5 fast-class Ubuntu runs compared with the baseline through `measure:compare-ci` have a median of at most 21.5 s.

Local lane figures (16-core Mac, node v22.23.4). Each timing started at a one-minute load below 16, with the loads recorded before and after:

| Point | `--test-concurrency=3` (load before / after) | Every file at once (load before / after) | 20 `mise run` lane runs: median (range), loads at start |
|---|---|---|---|
| Baseline (17 files) | 36.63 s (10.0 / 6.8) | 20.02 s at 17 (6.8 / 6.0) | 20.56 s (20.48–22.18), 3.9–15.5 |
| Phase 1: every file at once | — | — | 20.57 s (20.48–21.28), 4.9–14.8 |
| Phase 2: `daemon-lifetime` split | 32.52 s (2.7 / 13.5) | 19.91 s at 19 (13.5 / 11.1) | 20.04 s (19.94–21.53), 2.7–10.1 |
| Phase 3: `browser-warm-up` split | 33.17 s (4.0 / 6.6) | 18.20 s at 20 (6.6 / 8.1) | 18.50 s (18.29–20.72), 7.15–15.96 |
| Phase 4: `supervised-daemon` split | 31.41 s (8.6 / 7.3) | 14.41 s at 21 (7.3 / 7.0) | 14.97 s (14.83–15.16), 2.35–15.40 |
| Phase 5: controllable cases | 31.97 s (3.9 / 4.1) | 14.44 s at 21 (4.1 / 4.3) | 15.00 s (14.80–17.55), 7.42–15.88 |

Locally the 16-core Mac already ran 15 files at once, so the flag barely moves the local figure; its saving shows on the 3–4 CPU runners. Phase 5 saves no wall time, as the plan expected, because the slow-first-launch suite's real-timing case (`:86`, 14.3 s) holds it. The loop ends there: that suite has no controllable case left.

Start-up burst (peak live daemons × 0.07 CPU-s for one daemon's start-up and stop, the median of 5 measured after Phases 1 and 4, over the runner's CPUs), measured against half the allowance, 2.5 s:

| Point | Peak daemons (load) | Burst over 4 CPUs (Ubuntu) | Over 3 CPUs (macOS) |
|---|---|---|---|
| Phase 1 (17 files) | 29 (5.4–6.0) | 0.51 s | 0.68 s |
| Phase 4 (21 files) | 61 (7.0–7.3) | 1.07 s | 1.42 s |
| Phase 5 (21 files) | 56 (4.1–4.3) | 0.98 s | 1.31 s |

The burst stays under 2.5 s on each OS. At three times the per-daemon CPU, to allow for the runners' slower cores, Phase 4's burst would be 3.20 s (Ubuntu) and 4.27 s (macOS), which is over 2.5 s. So CI settles it (D3).

## Notes for Reviewers

- **The contention evidence comes from this PR's own CI runs** (D21, the user's decision). The criteria that asked for 2 `test-unit` jobs per OS on each phase's commit now read as jobs on this PR's head, which carries the flag and the largest burst together. The coordinator reads those runs before merging, and the PR does not merge if they show trouble. A margin-bound failure reverts the phase whose suite failed.
- **The branch has been rebased onto `main` twice, so commit ids in the plan's notes are from before a rebase.** The second rebase, after #373, brought no change under `skills/design/` or to `tasks/test/unit.py`. It also takes the Linear sync record, `last-sync.json`, out of this PR; it is synced separately.
- **Two moved cases have new full names.** The load case and the pair case now sit under the describes "a runner that pays only its playwright-core load" and "a runner whose first launch only just outlasts a contended fast one", as the plan specifies. Their case names, and every other full name, are unchanged.
- **`browser-warm-up.test.js` takes 11.5 s run alone, not the plan's ≈8 s.** Its top-level describes run one after another, so the two new describes add their time. It stays below the slow-first-launch suite's 14.2 s.
- **The pair case now trusts that no contended fast launch reaches 5 s** (D18), the same allowance every bound in these suites trusts.
- **The entry point's mutation margin is at least 947 ms.** Its real load under the full lane measured 2–3 ms in five runs.
- **The first review** (`meta/reviews/prs/375-review-1.md`, verdict COMMENT) led to three fixes. The lane's concurrency test now discovers more suites than the floor, so a concurrency taken from the floor constant fails it. The forked-daemon fixture's state dirs take a `forked-daemon-` prefix. The README states the burst threshold itself. The other six threads are now decided:
  - the burst under co-tenancy and the concurrency cap (two threads): no cap and no lane ordering now. This PR's CI runs decide, and both threads stay open until those runs are read;
  - the pair case's threshold (D18): unchanged, because the failure message lists every cold start's `launchMs`;
  - shared protocol commands, a shared warm-up supervision helper and the pair case's describe wording: accepted, and moved to PP-1113, which edits the same fixtures next.
- **Still open on the item:** the CI criteria above and the post-merge observation (the next 20 `test-unit` jobs per OS).
