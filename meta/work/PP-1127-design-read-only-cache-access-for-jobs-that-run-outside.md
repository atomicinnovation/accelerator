---
type: "work-item"
id: "PP-1127"
external_id: "PP-1127"
aliases: ["draft-59m4b9"]
title: "Design read-only cache access for jobs that run outside packages"
date: "2026-12-30T12:56:47+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "spike"
priority: "medium"
relates_to: ["work-item:PP-1126", "work-item:PP-1017", "work-item:PP-1039", "work-item:PP-1015", "work-item:PP-1028", "work-item:PP-1016", "work-item:PP-1026"]
tags: ["ci", "security", "github-actions"]
last_updated: "2026-12-30T13:02:29+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1127: Design read-only cache access for jobs that run outside packages

**Kind**: Spike
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

`prerelease` and `release` restore a cargo build cache that every other job
running on `main` could write to. GitHub can stop that: a job that declares
`cache-mode: read` can restore cache entries but not save them. This spike
finds which jobs need it, how their own caches would stay warm, and what it
costs in CI time. As a check on the choice, it also compares two designs that do
not use `cache-mode`. It then gives the user the measured numbers. The user
decides before any of it is built.

## Context

An "outside package" is third-party code from a registry, such as an npm, PyPI
or crates.io package. "The user" is the maintainer, Toby Clemson. The "release
jobs" are `prerelease` and `release` in `.github/workflows/main.yml`.

**The decision so far.** On 2026-12-30 (UTC) the user decided to take two
measures to protect the release jobs. PP-1126 is the first: those jobs install
their tools fresh. This item is the second, and starts with a design and
measurements because its cost is not known.

**The risk that is left after PP-1126.** All jobs of a `main` run share one
cache scope. A harmful package in a test or check job could possibly save an
entry under a name that a release job restores. The release jobs still restore
their cargo cache, which holds crate sources, programs and compiled output.
Nothing checks it, and it is restored after the fresh tools, so it could change
those too. Nobody has tried this here, and there is no sign that it has
happened.

### What GitHub's documentation says

Read on 30 December 2026.

- **Name**: `cache-mode`, a key for a whole workflow or for one job
  (`jobs.<job_id>.cache-mode`). "A job-level value overrides the workflow-level
  value for that job."
- **Values**: `read` (restore, no save), `write` (both), `write-only` (save, no
  restore) and `none`.
- **Status**: announced on 10 September 2026. "This capability is now generally
  available on all plans."
- **Enforcement**: "Access is enforced with scoped cache tokens, so a job
  cannot restore or save caches beyond the mode it is granted."
- **Default**: `write` for a run started by a push or a schedule, among others.
  No workflow here sets the key, so every job on `main` can save.
- **When a save is not allowed**: "the cache step logs an informational message
  and continues. The job and workflow do not fail."
- **What it does not cover**: the mode applies to a job, not to entry names. A
  job that may save can save under any unused name. Deleting is a separate
  right: it needs the job token's `actions: write`.
- **No overwriting**: "You cannot change the contents of an existing cache."

### Where things stand

**Jobs.** The other jobs that can save on `main` today:

| Where | Jobs |
| --- | --- |
| `main.yml`, 16 jobs with a cache step | `test-unit`, `test-integration`, `test-e2e`, `test-visual-regression`, `check-build-system`, `check-visualiser-server`, `check-cli`, `check-supply-chain`, `check-architecture`, `check-attribution`, `check-visualiser-frontend`, `check-measure-harness`, `check-docs`, `assemble-runtime`, `smoke-runtime`, `build-docs` |
| `main.yml`, 3 jobs without one | `ci-passed`, `approve-release`, `deploy-docs` |
| `runtime-pin-guard.yml`, daily on `main` | `guard-pins` |
| Run by GitHub, with no workflow file here | CodeQL, which saves entries on `main`, and Dependabot and Copilot |

One job left out would leave the gap open, because a name is no barrier.

**A saving job is harder than it sounds.** The first idea was a separate job
that saves the caches and runs no outside package. That works for tools and
downloaded sources. It does not work for compiled output: compiling a crate
runs its build scripts and macros, which are outside packages. Compiled output
is what makes the cargo caches worth having. So a job that saves it carries
some of the risk, though only from the crates and not from npm or PyPI
packages. Finding the best answer to this is the main work of the spike.

**Mac runners are scarce.** Seven jobs use `macos-latest`: `test-unit`,
`test-integration`, `test-e2e`, `check-measure-harness`, `smoke-runtime` and
the two release jobs. Median job times on `main`, 24 to 30 December, all runs
together whether their caches were warm or not:

| Job on macOS | Runs | Median | Longest |
| --- | --- | --- | --- |
| `test-unit` | 30 | 23 min | 29 min |
| `test-integration` | 28 | 11 min | 23 min |
| `test-e2e` | 28 | 6 min | 8 min |
| `prerelease` | 12 | 34 min | 64 min |

`check-measure-harness` and `smoke-runtime` take about a minute and a half each.
`release` had no completed run in the period.

The names of the cargo entries changed about five times in ten days, by the
entries still held on `main`.

## Requirements

**Time-box**: two working days, not counting the wait for runs or for the
user's answers. It ends when the numbers and the recommendation reach the user.
If it runs out first, the user gets what is known, with the gaps named.

**Order of work.** First, find a safe way to do the branch run in question 3 and
ask the user to agree to it. Do not wait for it. Then compare all five designs
on who can still save and on a rough cost from existing logs. Keep at most three
for the full cost table, always with b and c among them, and give the reason for
each one dropped. If time runs short, questions 1, 2 and 6 come before 3, and 3
before 4 and 5.

The spike answers these questions:

1. **Which jobs need `cache-mode: read`?** Class every job in the table above,
   the two release jobs, and any added since, as `read`, `none`, `write` or
   `write-only`, with the reason. Say whether to set `read` for the whole
   workflow and give the right to save only to named jobs, so that a new job
   starts without it. Say what the jobs run by GitHub can save, and whether that
   matters, since no file here can limit them.
2. **How do the other jobs' caches stay warm?** Describe at least these
   designs, and for each say who can still save an entry that a release job
   restores. In a, b, c and e the release jobs still save their own cargo
   entries:
   - a. No saving job. The other jobs save nothing on `main`, and build cold.
   - b. A saving job for tools and downloaded sources only, which runs no
     outside package. Compiled output is built cold.
   - c. As b, and a job that compiles and saves compiled output. It runs build
     scripts and macros, but no npm or PyPI package and no test.
   - d. The release jobs restore no cargo cache either, and the other jobs keep
     the right to save.
   - e. The other jobs keep the right to save, and a release job checks its
     cargo entry, before unpacking it, against a digest that an earlier release
     job recorded where other jobs cannot write.

   Designs d and e do not use `cache-mode`. They are here because they protect
   the same thing, perhaps for less. The user has chosen `cache-mode`, so the
   recommendation comes from a, b or c. If d or e protects as much for less,
   the report says so beside the recommendation, and the user chooses.
3. **Does the limit hold here in practice?** Use a run on a branch, not on
   `main`, whose jobs set `cache-mode: read`. For each pinned action that uses
   the cache, `mise-action`, `rust-cache` and `actions/cache`, show two cases:
   an exact match, which is restored; and a miss, after which the action would
   normally save. The second case is the proof, because these actions save
   nothing after an exact match in any mode. Saving must be switched on in the
   action, so that only `cache-mode` can stop it. As the control, a job in the
   same run differs only in `cache-mode: write` and in a cache name of its own,
   and does save. Look for each name in the cache list. Record what happens,
   whether or not it is what GitHub describes.
4. **What does the pinned actionlint need?** `actionlint` 1.7.12, our pin and
   the newest release, rejects the key for a workflow and for a job. Support is
   proposed in its pull request 745, which is open. Choose between waiting for a
   release and an exception in `tasks/lint/workflows.py`, like the one that
   hides actionlint's complaint about the newer `queue` key. An exception also
   hides a wrong value, so say which test checks the values.
5. **Can `actions: write` go at the same time?** Eight jobs hold it so that the
   cargo cache guard can delete a stale entry on `main`, which is one that
   matched exactly but still made cargo compile other people's crates again:
   `test-unit`, `test-integration`, `test-e2e`, `test-visual-regression`,
   `check-visualiser-server`, `check-cli`, `check-architecture` and
   `check-attribution`. For each design, say whether it can go. For the
   recommended one, also say what the guard does without it, who deletes a stale
   entry instead, and which rule in `tests/unit/tasks/rust_cache_rules.py`
   changes.
6. **What does each design cost?** Give the numbers in the table below, for the
   designs kept.

| Number, for each design kept | Split by | Must have a number? |
| --- | --- | --- |
| Job time with a warm and with a cold cache: median, shortest, longest and number of runs | Job and operating system | For the macOS jobs |
| How often a job would start cold, per week | Job, on `main` and on pull requests | For the macOS jobs |
| Runner minutes added or saved per week | macOS and Linux | Yes |
| Time from a push to `main` until `prerelease` starts, and until it ends | - | Yes |
| Time from a push to a pull request until its checks end | - | No |
| Cache storage added or saved | - | No |

**Terms and period.**

- **Warm** is an exact match in the log, **partial** a match on a shorter name,
  and **cold** no match. The tools cache and the cargo cache are classed apart.
  Partial matches are left out of the warm and cold times, and their number is
  given beside them.
- **Period**: the 14 days before the spike starts, the same for every design.
  The run ids used are recorded.
- **Baseline**: today's workflows with PP-1126 in place, whether or not it has
  merged. "Added or saved" is against that.
- **Sample**: at least five runs for each warm and each cold figure. A smaller
  sample is marked. An estimate gives its inputs and how it was worked out.
- **The macOS jobs** that must have numbers are `test-unit`, `test-integration`,
  `test-e2e` and `prerelease`. A cell with no runs in the period says so, and
  the release jobs have none for pull requests.

**How to measure.** Use the logs and timings of runs that have already
happened first. They cost nothing and need no permission. Only where they
cannot answer, propose an experiment with PP-1015's harness, which runs on
branches of its own, cannot save on `main` and refuses the release jobs. It
starts only once the user agrees to it. An unmerged workflow on such a branch is
allowed then. Nobody starts, re-runs or approves a `main` run or a release for
this spike.

**What it delivers**: the answers and numbers, with one recommended design; then
the user's decision. Both are recorded in this item, under a new heading in
Technical Notes, "Findings and decision". Building the chosen design is a new
item, written after the decision.

Out of scope:

- Merging any change to the workflows, the lint task, the tests or the guard.
- The release jobs' tools, which are PP-1126's.
- The total size of the caches, which is PP-1017's, except for the effect of
  each design on it.
- The repository's settings, which only the user changes.

## Acceptance Criteria

- [ ] Given a recorded commit of `main`, when the finished job table is
      compared with the job ids in every file in `.github/workflows` that can
      run on `main`, then none is missing, and each has a proposed mode and a
      reason. The table also says whether each of CodeQL, Dependabot and
      Copilot can save on `main`, how that is known, and whether it matters.
      It says whether `read` is set for the whole workflow, and why.
- [ ] Given each of designs a to e, when its description is read, then it says
      which jobs could still save an entry that a release job restores, how
      each job's caches are filled, whether it fits PP-1126's test as written,
      its rough cost with the source, and why it was kept or dropped for the
      full cost table.
- [ ] Given a branch run that happened, with `mise-action`, `rust-cache` and
      `actions/cache` at the pinned versions, when the answer to question 3 is
      read, then for each action and
      each case it records the run id, whether the entry was restored, whether
      a save was tried and what the log said, whether the cache list then held
      a new entry, and whether the job passed. It shows that saving was
      switched on, and that the control job saved. It says whether the limit
      held. If it did not, or a job failed, it says what that means for the
      recommendation.
- [ ] Given a branch run that has not happened ten working days after the user
      was first asked, for whatever reason, or no safe way to do one, when the
      item is read, then it gives the reason and marks the limit as unproven
      here. The first step of the build is then to prove it. The spike does not
      wait longer.
- [ ] Given the actionlint question, when the answer is read, then it names the
      choice. For an exception, it gives the exact messages hidden and the test
      that would check the values. For waiting, it names the release waited for
      and says what happens to the build until then.
- [ ] Given the eight jobs with `actions: write`, when the answer is read, then
      it says for each design whether the right can go. For the recommended
      design it also says what the guard then does, what deletes a stale entry,
      and which test rule changes.
- [ ] Given the cost table in question 6, when it is read, then every cell
      marked as needing a number has one, for each design kept, with its number
      of runs and whether it was measured or estimated, by the rules under
      "Terms and period". Any other empty cell says why. The macOS numbers are
      given on their own.
- [ ] Given the recommendation, when it is read, then it says why each other
      design was not chosen, by who could still save and by its cost: from the
      cost table for a design kept, and the rough cost for one dropped. It also
      says what it means for PP-1017's plan.
- [ ] Given a time-box that ran out first, when the item is read, then it lists
      each unanswered question and what an answer needs, and the user's choice
      to decide, go on or stop is recorded.
- [ ] Given the finished numbers, when they are put to the user with one
      recommendation, then the user's decision, its date and the answers to
      both open questions are recorded in this item. **Until then nothing is
      built**: no change to `.github/workflows`, `tasks/` or `tests/` is merged
      under this item.
- [ ] Given a decision to build, when this item closes, then a new item for the
      build exists. Given a decision not to, then this item records what stays
      unprotected.

## Open Questions

None blocks the start. The user answers both with the final decision.

1. **May a job that compiles crates save entries on `main`?** This is the
   choice between design c and designs a and b. The crates include some that
   only tests use, so they are more than the release jobs compile themselves.
   Recommendation: wait for the numbers. If a or b costs little macOS time,
   choose the cheaper of the two.
2. **How much added macOS time is acceptable?** Recommendation: set a limit in
   minutes per week when the numbers are known.

## Dependencies

- Blocked by: none. It can start before PP-1126 is done.
- Needs from the user: agreement to one branch run for question 3, asked for at
  the start; agreement to any cost experiment, if the logs are not enough; and
  the final decision, with the answers to both open questions.
- That run also needs a way to try a save. PP-1015's harness turns saving off
  unless an experiment asks for it, and such an experiment waits until the
  repository has 20 GB of cache room. On 30 December it had none: 268.8 GB were
  used of a 250 GB limit. So the run needs room, or another safe way that the
  plan for it shows. Whether the harness accepts the `cache-mode` key is not
  known either. The spike does not wait for PP-1017, nor PP-1017 for the spike.
- Blocks: the item that builds the chosen design, not written yet.
- Relates to PP-1126, the first half of the decision. Its test allows only named
  actions in the release jobs, limits their `rust-cache` step, and keeps other
  jobs off their cargo names. A design that does not fit it, as e would not,
  must say which row of the table in PP-1126's requirement 3 changes.
- Relates to PP-1026, which may split `prerelease` into several jobs. If it
  does, each new job that builds or signs what we ship is a release job, and
  the timings here must be looked at again.
- Relates to PP-1116 (not on `main` yet), whose open question 1 first named the
  risk. Its cargo half stays open until the chosen design is built.
- Relates to PP-1017, which plans to save the Rust cache only on `main`. If the
  test jobs on `main` may not save, that plan has no job left to save it. The
  two must agree on who saves, so whichever is refined second takes the other's
  answer.
- PP-1119 (pull request #390, open) removes write rights from five other jobs'
  tokens. It does not touch the eight in question 5.
- PP-1039 built the cargo cache guard, and PP-1015 the experiment harness. Both
  are done.
- PP-1028 and PP-1016 plan new caches or shared compiled output, which would
  need a job that may save.
- Outside systems: GitHub's cache service; an actionlint release that knows the
  key; and `mise-action`, `rust-cache` and `actions/cache` as pinned. If one
  handles a refused save badly, the build must first change its version.

## Assumptions

- `cache-mode` keeps the behaviour that GitHub documents now.
- A pull-request run cannot write to `main`'s cache scope. GitHub's
  documentation says so, so only runs on `main` matter for the release jobs.
  Pull requests matter for the cost, because they restore what `main` saves.

## Technical Notes

**Size**: M — reading logs and timings for about 20 jobs, five designs to
compare, and possibly one experiment. No production code.

- **Cold and warm release builds.** "Prepare prerelease", the longest step of
  the `prerelease` job, took 40 and 49 minutes in the two runs that found no
  cargo entry, against a median of about 18 with a full match. This is the first
  number for design d.
- **Tools cost little.** PP-1126 found that installing the tools without a
  cache takes about as long as restoring them, on macOS. If that holds for the
  other jobs, the tools caches may not be worth a saving job.
- **Which entries are cargo's.** The names start with `v0-rust-`. `rust-cache`
  saves at the end of a job and only when no exact match was found.
- **Where to look.** `tasks/shared/ci_timing/` reads job times and `rust-cache`
  keys from runs. `tasks/shared/cargo_cache_guard.py` is the guard.
  `tests/unit/tasks/rust_cache_rules.py` requires `actions: write` in each job
  that runs it.
- **Job token and cache mode are separate.** `assemble-runtime` and
  `smoke-runtime` have `permissions: {}` and yet use the default cache mode,
  because the mode does not come from the job's permissions.
- **The mode in scripts.** GitHub sets `ACTIONS_CACHE_MODE` only for actions,
  not for `run:` steps. The limit itself is in the token, so it holds there
  too, by GitHub's description.
- **actionlint's messages**, from a trial on 30 December: `unexpected key
  "cache-mode" for "workflow" section` and `unexpected key "cache-mode" for
  "job" section`.

## Drafting Notes

- The kind is spike, because the result is a design, numbers and a decision,
  not a change. The user asked for exactly that order.
- Designs d and e are this draft's additions, for comparison.
- The two-day time-box is this draft's choice.
- PP-1116 and PP-1119 are named in the text but not linked in the frontmatter,
  because their files are not on `main` yet.
- No parent is set, as for PP-1126. PP-1014, the CI epic, is about speed and
  reliability.

## References

- Related: PP-1126, PP-1116, PP-1017, PP-1119, PP-1039, PP-1015, PP-1016,
  PP-1026 and PP-1028
- Runs without a cargo entry in `prerelease`: 51679214501 and 52227536253
- GitHub, `cache-mode` syntax:
  <https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#cache-mode>
- GitHub, controlling cache access:
  <https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching#controlling-cache-access-with-cache-mode>
- GitHub, the announcement:
  <https://github.blog/changelog/2026-09-10-control-github-actions-cache-access-with-cache-mode>
- actionlint, support for the key:
  <https://github.com/rhysd/actionlint/pull/745>
