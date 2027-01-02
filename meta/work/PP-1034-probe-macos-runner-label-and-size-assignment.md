---
type: "work-item"
id: "PP-1034"
external_id: "PP-1034"
aliases: ["draft-m7ehee"]
title: "Probe macOS runner label and size assignment"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "abandoned"
kind: "spike"
priority: "low"
parent: "work-item:PP-1014"
blocked_by: ["work-item:PP-1020", "work-item:PP-1015"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1027", "work-item:PP-1129", "work-item:PP-1133"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "macos", "runners", "experiments"]
last_updated: "2027-01-02T13:21:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1034: Probe macOS runner label and size assignment

**Kind**: Spike
**Status**: Abandoned
**Priority**: Low
**Author**: Toby Clemson

## Summary

Almost every macOS job here gets 3 processors, and a few get 5. The label
does not explain the difference: both kinds asked for `macos-latest`. This
spike asks one small question that is still open: does another free arm64
label, `macos-15` or `xcode-27`, give 5 processors reliably? If one does, the
macOS unit test job could fall from about 17 minutes on the newest code to
about 10, which 3 earlier jobs on 5 processors took. The evidence makes that
unlikely, so the spike is short and ends at a fixed point.

**Outcome (2027-01-02): abandoned. The user closed this spike without running
the probe, so `macos-latest` stays.** See "Outcome" below.

## Context

Child of PP-1014, group "Stage 1: tuning what exists", reference [15] in the
research's ranked list. See the epic for the targets and the guardrails.

The macOS integration and E2E tests now run only on pushes to `main`
(PP-1133). On a pull request, the unit test job is the long macOS job that is
left, so a faster machine would help that job most.

### What the job logs show

Measured on 2 January 2027 from the logs of our successful macOS unit,
integration and prerelease jobs that started from 19 December to 2 January.
The processor count was read in 529 jobs.

| | 3 processors | 5 processors |
| --- | --- | --- |
| Jobs | 523 (98.9%) | 6 (1.1%) |
| Label | `macos-latest` | `macos-latest` |
| Image | `macos-26-arm64` | `macos-26-arm64` |
| Region in the log | `westus` | `westus` |
| Unit test job, median | 19.4 min (281 jobs) | 9.5 min (3 jobs) |

- All 6 jobs with 5 processors started between 23:32 UTC on 31 December and
  21:08 UTC on 1 January. In the same hours, most jobs got 3, some of them
  within the same minute.
- Before that window, from 19 December, none of the jobs got 5. The research
  saw some in mid-December.
- Image version, macOS version, runner version and the version of GitHub's
  hosting agent were the same for the 6 jobs and for the jobs around them.
- So nothing that a job can read or choose tells the two kinds apart. The
  times fit spare capacity that GitHub uses now and then, but that is a guess.
- On the newest code, after pull request #425, the unit test job takes
  16.9 minutes on 3 processors.

### What GitHub offers

Read in GitHub's documentation on 2 January 2027.

| Labels | Processor | Price for this public repository |
| --- | --- | --- |
| `macos-latest`, `macos-26`, `macos-15`, `xcode-27` | 3, arm64 | Free |
| `macos-15-intel`, `macos-26-intel` | 4, Intel | Free |
| `macos-latest-xlarge`, `macos-15-xlarge`, `macos-26-xlarge`, `xcode-27-xlarge` | 5, arm64 | $0.102 a minute |
| `macos-latest-large`, `macos-15-large`, `macos-26-large` | 12, Intel | $0.077 a minute |

The last two rows are "larger runners". They are billed for public
repositories too, and need a Team or Enterprise Cloud plan. This organisation
is on the Free plan, and the epic rules out paid runners. So no free label
promises 5 processors.

We use `macos-latest` in every macOS job but one. The `darwin-x64` leg of
`smoke-runtime` uses `macos-15-intel`, because it tests the Intel build.

## Requirements

**Question**: does `macos-15` or `xcode-27` give 5 processors in at least 8
of 10 jobs?

`macos-26` is left out, because `macos-latest` already gives that image. The
Intel labels are left out, a choice made in the first draft of this item: the
tests should run on the kind of Mac that most users have.

**Time-box**: half a working day, not counting the wait for machines.

**Method**:

1. Use PP-1015's experiment harness, on a `ci-experiment/**` branch. Measure
   the macOS leg of `check-measure-harness`, which takes about 1.4 minutes and
   already reports its processor count.
2. Run up to 10 jobs for each label: at most 5 on one date (UTC), and at
   least an hour between the starts of two jobs of the same label. Keep to the
   epic's experiment budget and pause rule.
3. Stop a label as soon as 3 of its jobs show fewer than 5 processors. It can no longer
   reach 8 of 10, so its answer is no.
4. Record for each job: run ID, label, start time, image and processor count.
5. A job without a processor count does not count. List it and run another in
   its place. If a label has neither 10 counted jobs nor 3 below 5 processors
   when the time-box ends, its answer is "not shown", which has the same result
   as no.

**Cost**: at most 20 counted macOS jobs, about 30 minutes of machine time, and
no money. If the answer is no, probably 6 jobs. Each
job takes one of the few macOS places for about 1.4 minutes.

**What follows from the result**:

- A label that gives 5 in at least 8 of 10 jobs: write one work item to move
  the unit test job to it. If both do, it takes the one nearer to today's
  image. That item must test the whole unit lane on the
  label first, because the image has another macOS or Xcode version. It must
  also settle how the epic judges its targets, which today counts only runs
  on 3 processors.
- Any other result: the answer is no. Keep `macos-latest`, and do not repeat
  the probe unless GitHub documents 5 processors for a free arm64 label.

Out of scope: changing a label in `main.yml`, paid runners, Intel runners for
tests, and the maintainer's own Mac, which is PP-1129.

## Acceptance Criteria

- [ ] The experiment ledger has an entry that lists every job, with its run
      ID, label, start time, image and processor count, and names the jobs
      without a count.
- [ ] For each label the entry shows 10 counted jobs, or 3 jobs with
      fewer than 5 processors, or says that the time-box ended first and how
      much working time was spent. The start times keep
      to the limits in step 2.
- [ ] The entry answers the question for each label with yes, no or "not
      shown", by the rules above.
- [ ] If the answer is yes for a label, a work item for the move exists and
      the entry names it. If it is yes for neither, the entry says that the
      labels stay as they are.
- [ ] No commit for this item changes a label in
      `.github/workflows/main.yml`, and no job ran on a paid runner.

## Outcome

On 2 January 2027 the user decided to close this item on the evidence above.

- **5 processors are rare here.** Only 6 of the 529 macOS jobs that were read had
  them, all within 22 hours, and nothing that a job can choose tells them apart.
- **GitHub promises no more than 3.** Its documentation gives 3 processors for
  every free arm64 label.
- **The probe was not run.** Whether `macos-15` or `xcode-27` ever gives 5 is not
  measured, so the criteria above stay open.
- **When to look again:** only if GitHub documents 5 processors for a free arm64
  label.

## Open Questions

- None.

## Dependencies

- Blocked by: none any more. PP-1015 (the harness) and PP-1020 (the timing
  tool) are done, and so is PP-1027, whose baseline had to come before any
  change of label.
- Blocks: none.
- Related: PP-1129 runs the same unit test job on the maintainer's Mac. If
  that becomes the normal route, this spike is worth less.
- Shared: the jobs use the same few macOS places and the same experiment
  budget as real runs and the epic's other experiments. Real runs go first, so
  the spike can take more than two days.
- External: GitHub's choice of machine, which it does not document.

## Assumptions

- Ten jobs are enough to reject a label that is not reliable. One that gave 5
  processors in half of its jobs would still reach 8 of 10 about 5% of the
  time. The follow-up item tests the label again, so a wrong yes is caught.
- A label that gives 5 in fewer than 8 of 10 jobs is not worth a move: the
  run time would vary more, and GitHub promises only 3.

## Technical Notes

**Size**: XS — at most 20 short jobs on a branch and one ledger
entry; no change to `main.yml`.

- The harness refuses an operating system that is not in the job's matrix
  (`tasks/ci_experiment/generator.py:154-158`). So keep `macos-latest` in the
  matrix and map it to the label under test inside `runs-on`, as
  `test-e2e` does for Ubuntu in `main.yml`.
- Each arm keeps its own `runs-on` (`generator.py:398-409`), so the two labels
  can be the two arms of one experiment. Push one repetition at a time, and no
  more for a label that has stopped.
- `mise run host:cpu-counts` prints `logical CPUs (psutil): <n>`.

## Drafting Notes

- The draft of 16 December gave 30.7 minutes on 3 processors and 12.1 on 5
  for macOS integration, and a saving of 15 minutes. Those figures no longer
  apply: the job is faster now and no longer runs on pull requests.
- The draft also asked whether the time of day matters. The logs answer that
  as far as they can: the 6 jobs fall in one window of 22 hours, at different
  hours, so no time of day stands out.
- In 7 more jobs of the period the log had no processor count, and the logs of
  37 more could not be read because GitHub answered with server errors. They
  are not in the table.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- Experiment ledger: `meta/measurements/PP-1014-experiment-ledger.md`, whose
  template gives the fields of an entry
- Related: PP-1015, PP-1129, PP-1133
- GitHub-hosted runners: <https://docs.github.com/en/actions/reference/runners/github-hosted-runners>
- Larger runners: <https://docs.github.com/en/actions/reference/runners/larger-runners>
- Prices: <https://docs.github.com/en/billing/reference/actions-runner-pricing>
