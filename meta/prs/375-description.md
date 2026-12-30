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
revision: "ea68a958263bc310dadb9cc79d49013acbcaec1c"
repository: "accelerator"
last_updated: "2026-12-30T17:38:37+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1107] Start every design-automation unit suite at once and split the slow ones

## Summary

`test:unit:design-automation` grew to a 41.52 s fast-class Ubuntu median (52.19 s on macOS), mostly real sleeping in five suites that the lane ran three files at a time. This PR starts every suite file at once, splits the three suites that in turn set the lane's wall time into files of their own, and shortens the incidental waits of the three controllable cases in the suite that sets it last. It also fixes an unstable idle-exit case in the same lane, seen failing on PR #374, and raises the limits that left less than the full contention allowance for a slow start-up, one of which failed on PR #379. Locally the lane at the runners' concurrency of 3 goes from 36.63 s to 31.97 s, and with every file at once from 20.02 s to 14.44 s; raising the limits then takes it to about 15.87 s. In CI, on this PR's head before the last rebase, the lane has a median of 18.61 s on fast-class Ubuntu runners (3 jobs) and 20.89 s on macOS (5 jobs).

**This PR is stacked on #394 (records only), and the two merge together.**

## Changes

- **Every suite file at once** (`tasks/test/unit.py`): the lane passes `--test-concurrency` equal to the number of suite files it discovers (D6), so its wall time is its slowest suite's. The suite floor now equals the number of suite files in the tree, pinned by a test (D4, D5, D11): 17 → 21 as the splits land; the case floor stays at 231.
- **`daemon-lifetime` split** into `daemon-lifetime`, `daemon-latest-request-record` and `daemon-browser-acquisition`, with the forked-daemon helpers in `__fixtures__/forked-daemon.js` (D7–D9).
- **`browser-warm-up` split**: the slow-first-launch describe moves to `browser-warm-up-slow-first-launch.test.js`, with the timing chain and runtime resolver in `__fixtures__/warm-up-runner.js` (D12, D13).
- **`supervised-daemon` split**: the phase-naming describe moves to `supervised-daemon-phases.test.js`, with the deadline, supervision and shared commands in `__fixtures__/supervised-daemons.js` (D14, D15); an unused identity-withholding handoff is deleted.
- **The slow-first-launch suite's three controllable cases** (D16–D20):
  - the load case runs on a runner that pays only its playwright-core load (≈14.2 s → 2.1 s);
  - the pair case's first launch is `CONTENTION_ALLOWANCE_MS + TIMER_GRANULARITY_MS`, just enough to tell it from a contended fast launch (≈13.2 s → 5.1 s);
  - the entry point's first launch is 1000 ms against a load pinned at no fake delay (≈2.1 s → 1.1 s).
- **Two idle-exit cases no longer race their own start-up** (D22). "A daemon that goes idle and exits on its own lets the supervision settle" gave its daemon a 300 ms idle budget, which starts when the daemon publishes itself. When the supervisor looked later than that, the daemon had already gone idle and withdrawn `server-info.json`, so the start-up was reported as failed. `daemon.test.js`'s idle case had the same fault. Both now use `IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS`, first 2000 ms and now 5000 ms (D25). `daemon.test.js`'s case also waits for the stop record instead of sleeping for 1500 ms, which would now end too early, and its timeout rises from 5 s to 30 s to leave room for that.
- **Limits that paid a fixed wait out of the allowance now add it on top** (D23, the user's decision of 2026-12-30; D24). Starting every suite at once slows each daemon's start-up on the runners, and these limits had less than the 5 s allowance to absorb it:
  - a daemon stopped during a launch that never returns: 6000 → 9000 ms (1000 start-up + 3000 forced exit + 5000);
  - a daemon that goes idle and exits: 6000 → 11000 ms (1000 + 5000 idle budget + 5000), and its inner wait for the exit 5000 → 10000 ms;
  - a warm-up whose launch never returns: 3000 → 6000 ms (1000 + 5000);
  - the declared suite's command that never settles: a 4000 → 7000 ms timeout, which is a 6000 ms deadline plus the 1000 ms diagnosis allowance;
  - five `daemon-browser-acquisition` cases wait for a late launch, a late load or the forced exit for that long plus the allowance, instead of for the allowance alone.
- **The lane's remaining short limits** (D25), by the same arithmetic: 1000 ms start-up where one is inside the limit, any fixed wait, and the 5000 ms allowance. No passing case sets a longer lane time.
  - `withDaemon`'s, the orphaned daemon's and `daemon.test.js`'s wait for a start-up: 5000 → 6000 ms. At the largest overhead seen, 4.52 s, `withDaemon` now has about 1.2 s of room, against about 0.2 s;
  - `daemon.test.js`'s timeouts of 5000 and 8000 ms: 11300 ms (6000 + 5000 + a 300 ms clean-up pause), and 23600 ms for the case that starts two daemons. A daemon that never starts is now reported as that, not as a timed-out test;
  - `daemon-stop` waits up to 5000 ms for the stop record instead of sleeping for 2000 ms;
  - `WARM_UP_DEADLINE_MS`: 18000 → 19000 ms; two supervised cold starts: 6000 → 6300 and 6500 ms;
  - idle budgets of 2000–4000 ms, acquisition budgets of 1000–4000 ms and the 3000 ms wall-clock backstop that an ordinary command runs under: 5000 ms. The commands and launches that must outlast them rise with them.
- No production code and no allowance changes, and no margin or real-timing bound is shortened. `DEADLINE_MS` and `daemon-lifetime`'s idle budgets count as margins (D1). Apart from the warm-up case above, PP-1080's warm-up, cold-start deadlines and bounds stay as they are. Each split moves cases unchanged. The only lines not found verbatim in the new files are imports and, in the `daemon-lifetime` split, `run.js`'s relative path.

## Context

- Work item: `meta/work/PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md`
- Plan, with the classification of every slow case, the shared-state lists, the mutation runs, the measurements and the Decision Log (D1–D25): `meta/plans/2026-12-29-PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md`
- Research: `meta/research/codebase/2026-12-29-PP-1107-design-automation-unit-suite-real-waits.md`
- Validation: `meta/validations/2026-12-29-PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites-validation.md`
- TAP output of each phase's full-concurrency lane: `meta/measurements/2026-12-29-PP-1107-*-lane-all.tap`

## Testing

- [x] `mise run fix && mise run check` exit 0 with the raised limits. Both, and the bare `mise run`, exit 0 again on this PR as rebased onto #394.
- [x] Each phase's lane executes 231 cases, 231 passing, none skipped. The sorted case names equal the baseline's after every phase.
- [x] 20 consecutive `mise run test:unit:design-automation` runs pass after each phase, again with the idle-budget fix, and again with the raised limits: 231 cases each, median 15.54 s (15.11–16.57 s). Three more pass after the rebase onto `main`: 15.97, 15.30 and 16.41 s.
- [x] The idle-exit failure is reproduced on demand: with the observer looking only every 1000 ms, both cases fail at a 300 ms budget, the supervised one with the message CI gave, and both pass at 2000 ms.
- [x] Both idle-exit cases still fail when `daemon.js` never exits on idle. The change adds 0.18 s to the lane's median of three runs (14.98 s to 15.16 s).
- [x] The short limits are reproduced on demand. With the daemon's identity handed over 3 s late (4 s for the idle case), all four cases fail at their old limits, the first with the message CI gave on #379, and pass at the new ones, also with 4.5 s. The five acquisition cases fail and pass the same way when the event they wait for comes late.
- [x] Each case with a raised limit still fails when the behaviour it checks is broken (per-case table in the plan's notes). The raise adds 0.41 s to the lane's median of three runs (15.46 s to 15.87 s).
- [x] Every converted case fails under each of its mutations, before and after shortening, and passes once restored (per-case table in the plan's notes).
- [x] Contention evidence: 5 `test-unit` jobs per OS passed on head `229469e1` (run 52717142161), each with 231 lane cases passing and none skipped. No job failed; the other macOS jobs were cancelled because they got no runner. That head is from before the last rebase, which changed no file of the lane; in `tasks/test/unit.py` it only adds `--frozen` to three other lanes.
- [x] Every limit raised last is reproduced on demand: with the start-up, first request, load, launch, evaluation, signal or stop record delayed, the case fails before and passes after. A daemon that never starts still fails with "server-info.json did not appear". Eleven mutations of `daemon.js` each still fail their cases (tables in the plan's notes).
- [x] The lane passes five times with these limits, 231 cases each: 16.99, 19.06, 19.73, 17.28 and 16.80 s on a busy machine.
- [ ] Final-code runs: 20 local runs in a row and 5 `test-unit` jobs per OS, with the limits raised last. The ten jobs above ran before that change, so this PR's next jobs count towards it.
- [ ] At least 5 fast-class Ubuntu runs compared with the baseline through `measure:compare-ci` have a median of at most 21.5 s. Only 3 of the 5 Ubuntu jobs ran on fast-class runners, so 2 more are needed. The next ordinary runs of pull requests and `main` give them after the merge. Their median is 18.61 s, against 41.52 s. The slow-class median is 19.08 s (2 jobs, against 43.92 s) and the macOS median is 20.89 s (5 jobs, against 52.19 s).

Local lane figures (16-core Mac, node v22.23.4). Each timing started at a one-minute load below 16, with the loads recorded before and after:

| Point | `--test-concurrency=3` (load before / after) | Every file at once (load before / after) | 20 `mise run` lane runs: median (range), loads at start |
|---|---|---|---|
| Baseline (17 files) | 36.63 s (10.0 / 6.8) | 20.02 s at 17 (6.8 / 6.0) | 20.56 s (20.48–22.18), 3.9–15.5 |
| Phase 1: every file at once | — | — | 20.57 s (20.48–21.28), 4.9–14.8 |
| Phase 2: `daemon-lifetime` split | 32.52 s (2.7 / 13.5) | 19.91 s at 19 (13.5 / 11.1) | 20.04 s (19.94–21.53), 2.7–10.1 |
| Phase 3: `browser-warm-up` split | 33.17 s (4.0 / 6.6) | 18.20 s at 20 (6.6 / 8.1) | 18.50 s (18.29–20.72), 7.15–15.96 |
| Phase 4: `supervised-daemon` split | 31.41 s (8.6 / 7.3) | 14.41 s at 21 (7.3 / 7.0) | 14.97 s (14.83–15.16), 2.35–15.40 |
| Phase 5: controllable cases | 31.97 s (3.9 / 4.1) | 14.44 s at 21 (4.1 / 4.3) | 15.00 s (14.80–17.55), 7.42–15.88 |

Locally the 16-core Mac already ran 15 files at once, so the flag barely moves the local figure; its saving shows on the 3–4 CPU runners. Phase 5 saves no wall time, as the plan expected, because the slow-first-launch suite's real-timing case (`:86`, 14.3 s) holds it. The loop ends there: that suite has no controllable case left. With the raised limits, `browser-warm-up.test.js` takes about 14.7 s and sets the wall time by about 0.4 s; its controllable cases are the three already shortened.

Start-up burst (peak live daemons × 0.07 CPU-s for one daemon's start-up and stop, the median of 5 measured after Phases 1 and 4, over the runner's CPUs), measured against half the allowance, 2.5 s:

| Point | Peak daemons (load) | Burst over 4 CPUs (Ubuntu) | Over 3 CPUs (macOS) |
|---|---|---|---|
| Phase 1 (17 files) | 29 (5.4–6.0) | 0.51 s | 0.68 s |
| Phase 4 (21 files) | 61 (7.0–7.3) | 1.07 s | 1.42 s |
| Phase 5 (21 files) | 56 (4.1–4.3) | 0.98 s | 1.31 s |

These figures were too low for the runners. In CI, the median overhead a case's start-up pays, against a quiet local run, is:

| macOS `test-unit` jobs | Files at once | Median overhead per job | Largest |
|---|---|---|---|
| `main`, 6 jobs | 2 | 0.03–0.38 s | 0.81 s |
| This PR, 6 jobs before the limits were raised | 21 | 1.72–2.05 s | 3.21 s |
| This PR, 5 jobs on head `229469e1` | 21 | 1.95, 2.00, 2.29, 3.34 and 3.73 s | 4.52 s |
| PR #379, job 163069632891 (failed) | 23 | 2.63 s | 3.12 s |

The Ubuntu jobs on that head have medians of 1.21–1.54 s. Two of this PR's macOS jobs are over 2.5 s, as #379's is. The user made that level a warning (D25).

## Notes for Reviewers

- **The start-up burst is accepted, with a warning level** (D25, the user's decision of 2026-12-30). Two of the five macOS jobs had a median overhead over the plan's 2.5 s: 163279016531 with 3.34 s and 163306270312 with 3.73 s. Both passed. A real start-up failure is the reason to act, and a cap of 4 files at once on macOS stays the fallback. The last short limits are raised too. A 7500 ms allowance was tried first and dropped: passing cases wait it out, so the lane went from 16.16 s to 20.63 s, and one case stopped catching its fault.
- **There is no concurrency cap** (D23, the user's decision of 2026-12-30). The burst stays as it is, and the limits leave room for it. A cap of 4 files at once on macOS is the fallback, if another start-up failure appears in this lane or a later change adds another suite that forks daemons.
- **Three limits stay short because production values bound them.** Two cases stop a daemon during a slow launch or load, which must end before the daemon's 3000 ms forced exit. The third is the 1000 ms diagnosis allowance.
- **The contention evidence comes from this PR's own CI runs** (D21, the user's decision). The criteria that asked for 2 `test-unit` jobs per OS on each phase's commit now read as jobs on this PR's head, which carries the flag and the largest burst together. Those runs, on head `229469e1`, have been read: every job passed, with the burst as the first note says. A margin-bound failure reverts the phase whose suite failed.
- **The branch has been rebased three times, so commit ids in the plan's notes are from before a rebase.** The last rebase put it on #394, with no conflict and with this PR's own changes the same. In the Linear sync record, `last-sync.json`, this PR changes only PP-1107's entry.
- **Two moved cases have new full names.** The load case and the pair case now sit under the describes "a runner that pays only its playwright-core load" and "a runner whose first launch only just outlasts a contended fast one", as the plan specifies. Their case names, and every other full name, are unchanged.
- **`browser-warm-up.test.js` takes 11.5 s run alone, not the plan's ≈8 s.** Its top-level describes run one after another, so the two new describes add their time. The raised warm-up limit adds 3 s to that.
- **The pair case now trusts that no contended fast launch reaches 5 s** (D18), the same allowance every bound in these suites trusts.
- **The entry point's mutation margin is at least 947 ms.** Its real load under the full lane measured 2–3 ms in five runs.
- **The first review** (`meta/reviews/prs/375-review-1.md`, verdict COMMENT) led to three fixes. The lane's concurrency test now discovers more suites than the floor, so a concurrency taken from the floor constant fails it. The forked-daemon fixture's state dirs take a `forked-daemon-` prefix. The README states the burst threshold itself. The other six threads are now decided:
  - the burst under co-tenancy and the concurrency cap (two threads): no cap and no lane ordering; the short limits are raised instead (D23). The user confirmed that after the two macOS jobs in the first note (D25);
  - the pair case's threshold (D18): unchanged, because the failure message lists every cold start's `launchMs`;
  - shared protocol commands, a shared warm-up supervision helper and the pair case's describe wording: accepted, and moved to PP-1113, which edits the same fixtures next.
- **Still open on the item:** the final-code runs and the fast-class comparison above, and the post-merge observation (the next 20 `test-unit` jobs per OS).
