---
type: "pr-description"
id: "437"
title: "Bring the CI programme's work items up to date after v1.24.0-pre.168"
date: "2027-01-02T11:11:07+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
relates_to: ["work-item:PP-1014", "work-item:PP-1061", "work-item:PP-1103", "work-item:PP-1113", "work-item:PP-1114", "work-item:PP-1143", "work-item:PP-1144", "work-item:PP-1148", "work-item:PP-1149", "work-item:PP-1150"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/437"
pr_number: 437
tags: ["work-management"]
revision: "c0ed996063d6ba73153a165b80c29d3dbb02669e"
repository: "accelerator"
last_updated: "2027-01-02T11:11:07+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Bring the CI programme's work items up to date after v1.24.0-pre.168

## Summary

Records only. Two items are closed because the last prereleases prove them, and the others say what is still open. The trial of a CI job of its own for `test:unit:tasks` (PP-1149) comes to `main` with the user's decision.

## Changes

| Item | Status | Recorded | Still open |
|---|---|---|---|
| PP-1148 | in progress → done | Uploading 135 files took 103 s and the 65 checks 25 s. Finalise fell from 731 s to 135 and 104 s | Nothing |
| PP-1150 | in progress → done | One server build per target. Prepare took 359 s, before 474 s, both on 5 processors | Nothing |
| PP-1014 | draft → in progress | The user's decision of 1 January | Its criteria |
| PP-1144 | review | The times of the lane on `main`, before and after each of its two merges | Its last criterion, see below |
| PP-1143 | in progress | On `main` the browser tests run last on macOS, 606 s into the first job | Nothing in its criteria; the status is unchanged |
| PP-1114 | ready | 13 of 20 macOS jobs without a browser failure, since #418 | 7 more jobs |
| PP-1113 | in progress | Phases 1 to 6 have merged | Phases 7 to 9 |
| PP-1149 | new here, ready | The trial, its review and its ledger entries. Decision: no split now | To look at again when PP-1129's Mac runs jobs |
| PP-1103 | ready | PP-1125 no longer blocks it | The trial |

The Linear sync record also covers PP-1061, whose text was corrected earlier but not yet sent, and PP-1117 and PP-1151, which were already done.

## Context

| Run | Published | Proves |
|---|---|---|
| 53191115882, attempt 2 | `v1.24.0-pre.164` | PP-1148 |
| 53197026059 | `v1.24.0-pre.165` | PP-1150, and PP-1148 a second time |
| 53142740328 | `v1.24.0-pre.161` | PP-1143 |

## Testing

- [x] The figures were read from GitHub's jobs, job logs, releases and attestations
- [x] For both prereleases, the names and digests of the 135 attested files equal the published ones
- [x] `mise run check` exits 0
- [x] The sync was previewed first. It showed ten updates and no conflict, and then did exactly that
- [ ] This pull request's CI

## Notes for Reviewers

- **PP-1144 stays open on purpose.** Its limits are 60 s on Ubuntu and 120 s on macOS. From before its first merge to after its second, the lane is 80 s and 184 s shorter. But against the newest three runs macOS gains only 101 s, and neither merge meets both limits alone. The item now asks which runs decide.
- **PP-1150's gain is smaller than forecast:** 115 s on 5 processors, where the forecast was 340 s on 3. On 3 processors the median of prepare fell by about 210 s, over few runs.
- **`v1.24.0-pre.164` has PP-1150's source but not its build.** The job pulled the newest `main` after it had started with the older build code. So `v1.24.0-pre.165` is the proof.
