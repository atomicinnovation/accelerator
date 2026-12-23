---
type: "work-item"
id: "PP-1049"
external_id: "PP-1049"
aliases: ["draft-e6xtps"]
title: "Check coverage against the baseline inventory"
date: "2026-12-21T08:57:40+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022", "work-item:PP-1024", "work-item:PP-1018", "work-item:PP-1031"]
blocked_by: ["work-item:PP-1051", "work-item:PP-1027", "work-item:PP-1020"]
relates_to: ["work-item:PP-1015", "work-item:PP-1029", "work-item:PP-1021", "work-item:PP-1030", "work-item:PP-1040", "work-item:PP-1035", "work-item:PP-1038", "work-item:PP-1025", "work-item:PP-1032", "work-item:PP-1036"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "measurement", "confidence"]
last_updated: "2026-12-23T00:07:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1049: Check coverage against the baseline inventory

**Kind**: Story
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

As the user deciding PP-1014's gate changes, I want a coverage check that
compares later CI runs against the baseline inventory, so that before a gate
change merges or an evidence case is accepted, the CI timing tool's records show
that no baseline coverage was lost unless something accounts for it.

- Every baseline test still runs on each of its OSes, on pull requests or
  on `main`, unless a gate change or an ordinary removal or rename
  accounts for it.
- Every baseline check still runs on its OS, in a pipeline or scheduled
  workflow it ran in at the baseline, unless a gate change accounts for
  it.
- No lane's test count has fallen once those are applied.

The task, `measure:check-coverage`, lists whatever fails these with the
reason, and can print the full mapping from every baseline reference and
check to how it is accounted for. This item also extends the ledger's
"Gate change" template so the coverage check can read each entry's mappings.

## Context

Child of PP-1014, group "Tooling and preconditions". The epic's coverage
criterion requires every test and check in the baseline inventory to
still run, on the same platforms, except where the user approved a gate
change. Each approved gate change records in the ledger which baseline
tests its replacements cover, and no lane's test count may fall once
those mappings are applied.

Terms, as PP-1014 ("Confidence principles"), PP-1027 and PP-1051 define
them:

- A **lane** is one `mise run test:*` leaf on one OS.
- A **gate change** is anything that removes, moves, skips or weakens a
  test or check, except a removal or rename by a commit that is not a CI
  change (see Requirements), which the user's decision 2 below makes
  ordinary work.
- A **pipeline** is one of the two ways the `Main` workflow runs: on pull
  requests, or on pushes to `main`. A **scheduled workflow** is one run
  on a schedule, named by its file; at the baseline the only one is
  `runtime-pin-guard.yml`, and a gate change may move checks to another.
  A run of a scheduled workflow started by `workflow_dispatch` counts the
  same as one started by its schedule.
- A **qualifying run** of a pipeline is one the CI timing tool's record
  marks as qualifying. The coverage check relies on that recorded
  qualification alone, not on PP-1027's wording of it. PP-1050, which
  blocks PP-1027, makes the tool qualify a `main` run on its prerelease
  and the jobs that prerelease needs rather than on its release
  approval, matching PP-1027's "a `main` run with its prerelease", so
  relying on the recorded qualification loosens nothing.
- The **baseline commit** is the commit of the baseline `main` run, as
  PP-1051 derives it and the inventory records it.
- A **lane source run** is the run a lane's references and baseline count
  are taken from, and a **check source run** the run a pipeline's checks
  are taken from, as PP-1051 defines them. The **inventory's source runs**
  are these, every other run the inventory lists a check with, and the
  `runtime-pin-guard.yml` run it names.
- An **evidence case** is the case PP-1018 and PP-1031 put to the user for
  their gate changes, mapping every baseline test to where it still runs.

What this item builds on:

- PP-1051 builds the shared inventory module under
  `tasks/shared/ci_timing/` that writes and reads
  `PP-1014-baseline-inventory.json`, and the generator that writes it and
  the index document `PP-1014-baseline-inventory.md` under
  `meta/measurements/`. Each test is listed once with the OSes it runs
  on, and on each OS has a stable reference made of its leaf, that OS and
  its identity, with a one-line text form that parses back; each check
  has a key of its OS and mise task or step command, with a text form
  likewise. The JSON file holds each lane's baseline count and lane
  source run, the lanes each pipeline runs, each pipeline's check source
  run, every baseline check with where it ran and any not-run marker, and
  the `runtime-pin-guard.yml` run (PP-1051 "Where and how"). PP-1027
  records the real baseline with that generator. Both leave checking
  later runs against the inventory to this item.
- PP-1020's CI timing tool (`tasks/shared/ci_timing/`, `measure:ci-run`,
  `measure:compare-ci`; see `tasks/README.md` "CI timing") saves a copy of
  each run attempt and rebuilds a versioned record from it. Per job, the
  record holds the job's OS, its steps by command and the mise tasks it
  ran. Per lane, it holds every test identity the lane ran, its count and
  the runner's reported count. Any of these may be recorded as not
  reported, with a reason. It also holds the run's head commit, event and
  qualification. The tool leaves applying gate-change test mappings to
  this item.
- PP-1015's ledger, `meta/measurements/PP-1014-experiment-ledger.md`,
  holds one "Gate change" entry per approved gate change. The current
  template's "Baseline tests its replacements cover" field is free text,
  and `tests/unit/tasks/test_experiment_ledger.py` checks each template's
  field names. No gate-change entry has been recorded yet.
- The first gate changes to merge are PP-1022 (release-guard) and PP-1024
  (time-driven checks to a schedule plus `main`). PP-1018 (path-based
  skipping on pull requests) and PP-1031 (a macOS subset on pull
  requests) each need the full mapping for their evidence cases.

The user decided on 2026-12-21:

1. This coverage check is a child of its own, blocked by PP-1027 and PP-1020,
   and blocking PP-1022, PP-1024 and the evidence cases of PP-1018 and PP-1031,
   rather than being built in PP-1027 or left to hand mapping.
2. A baseline test that a later ordinary change, one that is not a CI
   change, removes or renames counts as accounted for when the commit
   that removed or renamed it is named and is not a CI change.

## Requirements

### The unit the coverage check judges

- A **baseline reference** is one baseline test on one OS: its leaf, that
  OS and its identity, as PP-1051 defines it. A test that ran on ubuntu
  and macOS has two references. The coverage check judges, reports and maps each
  reference on its own, and it and the ledger name references by
  PP-1051's reference text form.
- A **baseline check** is one non-test check the inventory lists. It is
  keyed, as PP-1051 keys it, by its OS and either a mise task name, as a
  record's job `tasks` name it, or, for a step that runs no mise task,
  the step's command as the record names it, and named by PP-1051's check
  key text form. `test:*` tasks are lanes, never checks. The jobs that
  run a check are reported but are outside its key and not matched,
  since splitting or merging jobs is not a gate change.
- **Counted runs.** A commit **contains** the baseline commit when the baseline
  commit is its ancestor or itself. A **counted pipeline run** is a qualifying
  pull-request or `main` run whose commit contains the baseline commit, since
  earlier runs cannot show what later changes did. A run of a scheduled
  workflow, scheduled or by `workflow_dispatch`, which the tool never
  qualifies, is a **counted scheduled run for a
  baseline check** when its commit contains the baseline commit and the job that
  runs that baseline check completed, whatever its conclusion, since a
  time-driven check may fail on its own; so one scheduled run can count for some
  baseline checks and not others. Rules about references and lanes use counted
  pipeline runs only; rules about baseline checks use both. A run that does not
  count is listed apart with its reasons; a scheduled run is listed apart once,
  naming each baseline check it does not count for and the job that did not
  complete, or whose completion is recorded as not reported. A run whose commit
  the repository does not hold is listed apart with that reason.
- **The inventory's source runs.** Each of the inventory's source runs
  counts, whether or not its commit contains the baseline commit, for
  what the inventory takes from it, since the baseline was read from it:
  a lane source run for its lanes' references and counts, a pipeline's
  check source run or a run a check is listed with for those checks, and
  the `runtime-pin-guard.yml` run, when the job running a check
  completed, for its checks. For anything else it counts only under the
  rules above.
- **Readings not reported.** A lane's count is the record's lane `count`: the
  runner's reported count, or, where the runner reports none, the number of
  identities the lane names. Where the two disagree, the tool records the lane's
  identities as not reported and keeps the count, so the lane's count is still
  compared while none of its references is found in that run. Where a counted
  pipeline run records a job's lanes, or a lane's identities, as not reported,
  no reference in those lanes is found in that run; where it records a lane's
  count as not reported, the lane is listed as fallen in that run. Where any
  counted run records a job's OS or tasks as not reported, nothing that job ran
  is found in that run, and where it records a step's command as not reported,
  no baseline check identified by that command is found in it. Each is listed
  with the tool's reason.

### What the coverage check reads

- PP-1027's committed `PP-1014-baseline-inventory.json`, read only
  through PP-1051's shared inventory module, never parsed on its own: the
  baseline commit and runs; its baseline references, each with the run
  it was taken from; each lane's baseline count and lane source run; the
  lanes each pipeline runs, per OS, marking any only some of its runs
  ran; each pipeline's check source run and the `runtime-pin-guard.yml`
  run; and its baseline checks, by key, with the pipelines and scheduled
  workflows each ran in, the jobs that ran it, and any not-run marker
  with its reason, which means the check is not expected to run.
- The records of a named set of run attempts, given as
  `<run-id>/<attempt>` arguments in `measure:ci-run`'s form. They may be
  pull-request runs, `main` runs, runs of scheduled workflows, or any
  mix. Each record is rebuilt from its saved copy, as `measure:compare-ci`
  does, fetching only what a copy lacks unless `--offline`. Where a
  baseline reference runs is taken only from those records' lane
  identities and job OSes; nothing is mapped by hand.
- The ledger's "Gate change" entries, in the extended template below. The
  coverage check applies every entry of the ledger it is given. The committed
  ledger holds approved gate changes, since a gate-change item adds its entry in
  the pull request whose gate change the user approves. Before the user decides,
  the gate-change item's author runs the coverage check on that pull request's
  ledger, to show the coverage the proposed entry would leave. Whoever runs the
  coverage check is its operator.
- The ordinary removals and renames, each given as an argument naming its
  kind, a baseline reference and a commit: `--removed <reference>=<commit>`
  or `--renamed <reference>=<commit>`. They are printed in the report and
  the full mapping, so the evidence a decision relies on is kept with it.
- The local repository's history, to decide whether a named commit is
  reachable and which paths it changes. A named commit the repository
  does not hold is not reachable. Pull-request runs' head commits live on
  branches a plain clone may not hold, so the operator fetches them, for
  example `refs/pull/*/head`, before running the coverage check.
- The inventory path, the ledger path, the repository and the saved
  copies' root default to the committed inventory, the committed ledger,
  the working repository and `.accelerator-measure/ci/`,
  and can each be given, so every rule can be shown against fixtures.

### The extended "Gate change" template

This item extends the template in
`meta/measurements/PP-1014-experiment-ledger.md` and its test. The
template keeps **Gate** and **Replaced by**, and replaces the free-text
**Baseline tests its replacements cover** with these fields, each a list
with one item per line, every reference in PP-1051's reference text form
and every check in its check key text form.
Beside each field the template states the field's item syntax and gives
one example item; this item's plan fixes the syntax, and this item's
first merge delivers the extended template and its test, ahead of the
check, before any gate-change item writes an entry.

- **Baseline references removed**: each reference the gate change stops
  running, with the pipelines it stops running in, or all of them. A
  reference removed from macOS only is its macOS reference.
- **Baseline references replaced**: each reference its replacements
  cover, with each replacement's leaf, OS and identity, and the pipelines
  it is replaced in, or all of them.
- **Lanes removed from a pipeline**: each lane the gate change stops
  running in a pipeline, marked `every run`, or `some runs` for a lane
  that pipeline runs only on some runs, such as a lane a pull request
  skips by path. This only changes how the lane's count is compared; its
  references must still run in another pipeline, or be listed under
  "Baseline references removed" or "Baseline references replaced".
- **Baseline checks removed**: each check it stops running, with the
  pipelines or scheduled workflows it stops running in, or all of them.
- **Baseline checks moved**: each check it moves, with every pipeline or
  scheduled workflow, by file, and OS where it now runs.

A field that does not apply holds `none`. The coverage check exits non-zero,
naming the entry and the field, for an entry with a field missing, an
item it cannot parse, a reference or check the inventory does not hold,
or a replacement without its leaf, OS or identity.

### What the coverage check decides

- **Still runs.** A baseline reference still runs when a counted
  pipeline run of the set ran its leaf on its OS and that lane's record
  names its identity.
- **Covered by a gate change.** A baseline reference listed under
  "Baseline references replaced" is accounted for when every replacement
  mapped to that reference is found by identity, in its leaf, on its OS,
  in a counted run of each pipeline it is replaced in; each replacement
  may be found in a different run. A reference replaced in one pipeline
  only must also still run in the other. A reference listed under
  "Baseline references removed" for every pipeline is accounted for by
  that entry; one removed from one pipeline only must still run in the
  other, and is listed as still running there, naming the entry.
- **Removed or renamed by ordinary work.** A baseline reference named by
  `--removed` or `--renamed` is accounted for when the commit is reachable from
  the commit of a counted pipeline run in the set and not from the baseline
  commit, and is not a CI change. A **CI change** is a commit that changes,
  against its first parent, any path under the repository root's `.github/` or
  `tasks/` directories, or the root `mise.toml`: the workflows, and the build
  system that holds the task registrations, their CI wiring and its own
  guards. The
  coverage check rejects such a commit; recording the change as an approved gate
  change in the ledger is its author's part. A renamed test's new identity is
  not matched to its old reference.
- **Missing.** Every other baseline reference is missing. It is reported
  with its reference, the OSes its test was found on in the set, if any,
  and the reason: not found; not reported in a run, with the tool's
  reason; a replacement mapped to it not found in a pipeline the entry
  replaces it in, naming the replacement, even where the reference still
  runs in another pipeline;
  or its named commit a CI change, not reachable from any counted
  pipeline run's commit, or reachable from the baseline commit.
- **macOS.** Because each OS is its own reference, a test found only on
  ubuntu is missing on macOS unless a gate-change entry or a named
  commit accounts for its macOS reference under the rules above. An entry
  that removes or replaces it in pull requests only, as PP-1031 may,
  leaves it required to run on macOS on `main`.
- **Lane counts.** Each lane's count in each counted pipeline run is
  compared with
  its expected count for that run's pipeline. The expected count is the
  baseline count, the lane's count in its lane source run as the
  inventory records it, less every reference in the lane that a gate-change entry
  removes from or replaces in that pipeline, or that `--removed`
  accounts for; plus every distinct replacement identity that gate-change
  entries map into the lane for that pipeline and that is not itself a
  baseline reference. A `--renamed` reference is
  not subtracted, since the renamed test
  still runs and still counts, so a rename that in fact removed a test
  shows as a fallen count. A lane the pipeline ran at the baseline that
  the run did not run counts zero, unless a gate-change entry lists it
  under "Lanes removed from a pipeline" for that pipeline. A lane listed
  `every run` is not compared in that pipeline; a lane listed `some runs`,
  or one the inventory marks as run by only some of that pipeline's runs,
  is compared in each run of that pipeline that ran it. A lane whose
  count is below its expected count is reported with the lane, its OS,
  the run and both counts.
- **Checks.** A baseline check still runs when a counted run, of either
  pipeline it ran in at the baseline or of the scheduled workflow it ran
  in, ran it on its OS. A check listed under "Baseline checks
  removed" for everywhere it ran is accounted for by that entry; one
  removed from some of them only must still run in another of them, and is
  reported as still running there. A check listed under "Baseline checks
  moved" is accounted for when, for every destination the entry names, a
  counted run of that pipeline or scheduled workflow ran it on that
  destination's OS; otherwise it is missing, naming each destination
  where it was not found. A move to "a schedule plus `main`" thus needs
  both. A check
  the inventory marks as not run is not expected to run: it is reported
  as not run at the baseline, with the marker's reason, and never as
  missing. A scheduled-workflow check with no counted
  scheduled run for it in the set is missing, with that reason.

### How it is run

- A `measure:` task, kept out of `check`, `default` and every GitHub
  workflow
  like the rest of the namespace, through the guard in
  `tests/unit/tasks/test_workflows.py`, and documented in
  `tasks/README.md` beside "CI timing".
- Its only inputs are the inventory, the ledger, the named runs with
  their saved copies, the named removals and renames, and the
  repository's history. It reports `API requests: <n>`; with every copy
  saved and `--offline`, it makes none, and with `--offline` and a copy
  missing it exits non-zero naming the run.
- It exits non-zero when any baseline reference or check is missing, any
  lane's count falls, any gate-change entry is malformed, or a run's copy
  is missing under `--offline`, and prints a report listing each with its
  reason. Runs listed apart and checks not run at the baseline do not on
  their own make it exit non-zero.
- The task is `measure:check-coverage`. With `--mapping` it prints the
  full mapping: every baseline reference and check once, with its
  accounting, which is one of still runs, replaced by a gate change,
  removed by a gate change, moved by a gate change, removed by a named
  commit, renamed by a named commit, not run at the baseline or missing
  with its reason. A reference or check a gate change removes from some
  pipelines only, and that still runs in another, is still runs, naming
  the entry; a reference a gate change replaces in some pipelines only,
  whose replacements are found there and which still runs in another, is
  replaced by a gate change, naming the entry and both. Each is printed with
  the counted runs and OSes where it still runs or the entry or commit
  that accounts for it. With `--json` it prints its output, the report
  and, with `--mapping`, the mapping too, as one JSON document with
  `schema_version: 1`, holding everything the text output prints.

### Out of scope

- Building the inventory model and generator, which PP-1051 does, and
  recording the baseline inventory, which PP-1027 does with them.
- Deciding or recording gate changes, which each gate-change item does in
  the ledger for the user's decision.
- Running the coverage check in CI; it stays operator-run, like the rest of the
  `measure:` namespace.
- Preserving runs' saved copies past GitHub's log expiry.

## Acceptance Criteria

Every criterion is shown against fixture inventories, ledgers, records
and repositories, except the first, which uses the recorded baseline,
and the criteria on the committed ledger template and on the task's
documentation and registration.

- [x] With the saved copies of the runs below present, or their logs
      still served by GitHub, given PP-1027's baseline inventory and the
      records of the inventory's source runs, named by
      `<run-id>/<attempt>`: the baseline `main` run, every other lane
      source run, each pipeline's check source run, every other run the
      inventory lists a check with, and the `runtime-pin-guard.yml` run;
      when the coverage check runs, then it lists no missing reference, no
      missing check and no fallen lane count, lists each check marked as
      not run as not run at the baseline, and exits 0. This criterion
      shows the wiring to real data; the fixture criteria show the
      judgement. Run with no path arguments, the coverage check reads the
      committed inventory and ledger.
      Met on 2026-12-23 against PP-1027's committed inventory, format 2:
      `mise run measure:check-coverage -- --run 50716900970/1 --run 51046993132/7 --run 50624496037/1 --offline --copies ~/.local/share/accelerator/pp-1014-baseline/copies`,
      over the baseline `main` run, the pull-request check source run
      and the `runtime-pin-guard.yml` run, which are every source run
      the inventory names, reported `Coverage: holds` with no missing
      reference, check or fallen lane, listed the `release:` checks as
      not run at the baseline, reported `API requests: 0` and exited 0,
      with every proxy pointed at a closed port. PP-1027's validation
      records the same result.
- [x] Given a fixture run set in which every baseline reference, check
      and lane either still runs or is accounted for, by every kind of
      accounting, then the coverage check reports nothing missing or fallen and
      exits 0.
- [x] Given a record set in which one baseline reference's identity is absent
      from its lane, with no gate change and no named commit, then the coverage
      check lists that reference, with the reason not found and the OSes
      its test was found on.
- [x] Given a counted pipeline run whose lane identities are recorded as not
      reported, then each reference of that lane not found in another counted
      pipeline run is reported missing, naming the lane and the tool's reason.
      Given a counted pipeline run whose lane count is recorded as not reported,
      then the lane is reported fallen in that run with the tool's reason. Given
      a job whose OS or tasks are recorded as not reported, then nothing that
      job ran is found in that run. Given a job whose lanes are recorded as
      not reported, then no reference in them is found in that run; given
      a step whose command is recorded as not reported, then no baseline
      check identified by that command is found in that run.
- [x] Given a scheduled run whose commit does not contain the baseline
      commit and that is not the inventory's `runtime-pin-guard.yml`
      run, then it is listed apart and accounts for no baseline check;
      given that run, a `workflow_dispatch` run, then it counts for the
      checks whose job completed in it.
- [x] Given a pipeline run whose commit does not contain the baseline
      commit and that is not one of the inventory's source runs, then it
      is listed apart and nothing in it is found. Given a lane source run
      whose commit does not contain the baseline commit, then its lanes'
      references are found in it and their counts compared, and nothing
      else in it is found; given a pipeline's check source run whose
      commit does not contain the baseline commit, then the checks the
      inventory takes from it are found in it, and no reference or lane
      count is.
- [x] Given a baseline test that ran on macOS and is found only on ubuntu
      in the set, then its macOS reference is reported missing, unless a
      gate-change entry removes or replaces it in every pipeline, or a
      named commit accounts for it; an entry removing or replacing it in
      pull requests only does not account for it without a counted `main`
      run on macOS.
- [x] Given a baseline reference found on its OS only in a run that does
      not qualify, then it is reported missing, and the run is listed
      apart with its reasons; given a test found on ubuntu only in a
      pull-request run and on macOS only in a `main` run, then both its
      references are reported as still running, each naming its run.
- [x] Given a gate-change entry removing a macOS reference from pull
      requests only, then it is accounted for when a counted `main` run
      ran it on macOS, and otherwise reported missing; and the expected
      count of its lane falls by one for pull-request runs but not for
      `main` runs.
- [x] Given a gate-change entry replacing a baseline reference with a
      replacement leaf, OS and identity, when a counted record names that
      replacement, then the reference is accounted for by that entry; when
      none does, then the reference is reported missing, naming the
      replacement it expected. Given a reference mapped to two
      replacements found in different counted runs, then it is accounted
      for; with one of them absent, it is missing, naming that one. Given
      an entry replacing a reference in pull requests only and a counted
      pull-request run naming the replacement, then the reference is
      accounted for only if a counted `main` run also ran it, and the
      replacement raises its own lane's expected count for pull-request
      runs only.
- [x] Given `--removed` or `--renamed` naming a commit that is reachable
      from a counted pipeline run's commit and not from the baseline
      commit, and changes no path under the root `.github/` or `tasks/`
      and not the root `mise.toml`, then the reference is reported
      accounted for, with the commit and its kind; a commit changing only
      a nested `mise.toml` or a `tasks/` directory below the root is not a
      CI change. Given a named commit that changes such a path against its
      first parent, including a merge commit, or is reachable only from a
      run that does not count, or from no run, or is reachable from the
      baseline commit, then the reference is reported missing with that
      reason, and a `--removed` reference so rejected does not lower its
      lane's expected count.
- [x] Given a lane with baseline count 10 and three separate gate-change
      entries, each applying to every pipeline (one removing one of the
      lane's references, one replacing another with a replacement in
      another lane, and one replacing a reference of another lane with a
      new replacement in this lane), with a `--removed` reference whose
      named commit accounts for it and a `--renamed` reference, then the
      expected count is 8 in either
      pipeline: a counted pipeline run whose count for the lane is 8
      passes, and one whose count is 7 is reported with the lane, its OS,
      the run and both counts. Given two entries mapping the same new
      replacement identity into the lane, it is added once; given a
      replacement that is itself a baseline reference, it is not added.
      Given a lane the inventory lists for pull requests only, with
      baseline count N from its lane source run, a counted pull-request
      run counting N-1 is listed as fallen.
- [x] Given a pull-request run that did not run a lane the pull-request
      pipeline ran at the baseline, then the lane is reported at count
      zero, unless a gate-change entry lists the lane under "Lanes removed
      from a pipeline" for pull requests. Given the lane listed `some
      runs`, a pull-request run that did not run it is not listed, and
      one that ran it with a count below its expected count is. Given the
      lane listed `every run`, a pull-request run that ran it with a lower
      count is not listed. Given a lane the inventory marks as run by only
      some pull-request runs, a pull-request run that did not run it is
      not listed.
- [x] Given a baseline check that no counted run of its pipelines or
      workflow ran on its OS, with no gate change, then it is reported
      missing. Given an entry removing it from everywhere it ran, then it
      is accounted for by that entry; given an entry removing it from pull
      requests only, then it is accounted for when a counted `main` run
      ran it, and otherwise reported missing. Given an entry moving it to
      a scheduled workflow, then
      it is accounted for when a counted run of that workflow ran it, and
      otherwise reported missing, naming where it was expected. Given a
      check the inventory marks as not run and no run in the set runs it,
      then it is reported as not run at the baseline, with the marker's
      reason, and not as missing. Given a baseline
      check whose mise task now runs in a differently named job on the
      same OS, then it still runs, naming the new job; given a check with
      no mise task, then it is matched by its step command, and is
      missing when that command differs in every counted run.
- [x] Given a scheduled run whose job running a check completed with a
      failure, then that baseline check still runs; given one whose job did not
      complete, then the run is listed apart and does not account for the
      check; given a set with no counted scheduled run, then each
      scheduled-workflow check is reported missing with that reason.
- [x] Given a gate-change entry with a field missing, an item the coverage check
      cannot parse, a reference or check the inventory does not hold, or a
      replacement without its leaf, OS or identity, then the coverage check
      names the entry and the field. Given a ledger whose only gate-change
      entry is the example extracted, at test time, from the committed
      ledger's "Gate change" template, over a fixture inventory holding its
      references and checks, then every field parses. The fixture
      inventories are written and read, and the entries' references and
      check keys parsed, through PP-1051's shared inventory module.
- [x] The coverage check exits non-zero for each missing reference or check,
      fallen lane count, malformed gate-change entry, and run missing its
      saved copy under `--offline`; a run set whose only other outcomes
      are runs listed apart or checks not run at the baseline exits 0.
- [x] Given an entry moving a check from ubuntu to macOS, then it is
      accounted for when a counted run ran it on macOS, and otherwise
      reported missing, naming macOS; given an entry moving a check to a
      scheduled workflow plus `main`, then it is missing unless counted
      runs of both ran it; given a baseline check found only on an OS
      other than its own, with no entry, then it is reported missing.
- [x] Given a scheduled run in which the job running check A completed
      and the job running check B did not, then A still runs in that run,
      and the run is listed apart for B with the job.
- [x] Given `--removed` naming a commit the repository does not hold, then
      the reference is reported missing as not reachable; given a run
      whose commit the repository does not hold, then the run is listed
      apart with that reason.
- [x] Given complete saved copies of every run, none taken while a run
      awaited an approval (such a copy is incomplete and the tool fetches
      it again), and no `--offline`, then the coverage check
      reports `API requests: 0`; given a run with no saved copy, then it
      reads the run through the CI timing tool and reports the tool's
      request count.
- [x] The ledger's "Gate change" template names Gate, Replaced by,
      Baseline references removed, Baseline references replaced, Lanes
      removed from a pipeline, Baseline checks removed and Baseline checks
      moved, and `tests/unit/tasks/test_experiment_ledger.py` asserts them.
- [x] Given `--mapping`, then every baseline reference and check is
      printed once with its accounting, and a fixture exercising every
      kind of accounting shows each. With `--mapping --json`, the document
      carries `schema_version: 1`, lists exactly the inventory's
      references and checks, each once, with the same accounting as the
      text mapping, and holds the same findings as the text report.
      Given an entry removing a reference from pull requests only and a
      counted `main` run that ran it, the mapping shows it as still runs,
      naming that run and that entry. Given `--json` alone, over a fixture
      with a missing reference, a fallen lane, a run listed apart and a
      malformed entry, the document holds each, as the text report does,
      and no mapping.
- [x] Given the saved copies of every run in the set and `--offline`,
      then the coverage check completes and reports `API requests: 0`; given one
      run with no saved copy and `--offline`, then it exits non-zero
      naming that run and reports `API requests: 0`.
- [x] The task is documented in `tasks/README.md`, is reachable from
      neither `check`, `default` nor any workflow, and `mise run` exits 0.

## Open Questions

None is open. The question on PP-1027's machine-readable output, which
this item needed at its unit (each lane's baseline count, the lanes each
pipeline runs per OS, and checks keyed per OS per mise task or step
command, not per job, pull-request-only lanes included), is answered by
PP-1051's "Where and how" and its criteria on
`PP-1014-baseline-inventory.json`.

The user settled the item's placement and the removal rule on
2026-12-21. The two scope calls made in drafting, extending the ledger's
"Gate change" template and covering the inventory's non-test checks,
were accepted the same day. The definition of a CI change and the per-OS
reference are settled in Requirements.

## Dependencies

- Blocked by: PP-1051, the shared inventory module and generator, through
  which the coverage check reads `PP-1014-baseline-inventory.json`, names
  tests by the reference text form and keys checks by OS and mise task
  or step command, with jobs reported but outside the key; this item's
  build waits only on PP-1051's merge. PP-1027, the recorded baseline
  inventory, which only the first acceptance criterion, acceptance
  against the real baseline, waits on. PP-1020, done, the CI timing tool
  whose records it reads.
- Depends on PP-1050's qualification of `main` runs on their prerelease
  (see Context), through the recorded qualification it relies on.
- Blocks: the first gate changes to merge, PP-1022 and PP-1024's gate
  change moving policy checks to a schedule plus `main` (not its flake
  fixes); and PP-1018 and PP-1031, whose evidence cases need its full
  mapping. Each of them
  writes its gate-change entry in the extended template, as does any gate
  change proposed later.
- Blocks, through its first merge, the extended template only: PP-1021
  and PP-1030 if they change a lane or the step command of a check that
  runs no mise task, and any gate change the stage loops propose (see
  Coordination actions).
- PP-1051's shared inventory module, with its reference and check key
  text forms, the CI timing tool's identity rule in
  `lanes.py`, and its record fields (each job's `os`, `tasks`, `steps`
  and `lanes`, their not-reported reasons, and the run's
  `qualification`) are a shared contract: a change to either side needs
  this coverage check changed with it. PP-1018 is known to extend the
  record.
- PP-1024 and PP-1022 may move checks to a new scheduled workflow; a
  "Baseline checks moved" item names it by file, so the coverage check
  needs no change for it.
- Used by, without blocking: the epic's coverage criterion at its close,
  and the children that restructure jobs or test binaries, such as
  PP-1021, PP-1030, PP-1040 and PP-1035. Any of them that merges before
  this coverage check exists is checked with it when the epic closes.
- PP-1015: owns the ledger and its template test, and is in progress.
  This item makes the "Gate change" template extension; PP-1015, and any
  item writing ledger entries while it is open, leaves that template as
  it is.
- PP-1029: the baseline runs' saved copies are gitignored under
  `.accelerator-measure/ci/` in the workspace that recorded PP-1027, and
  GitHub serves their logs for about 90 days after each run. The first
  acceptance criterion reads those copies from a copies root given to
  the coverage check, as `measure:ci-run`'s `--copies` is, or
  re-fetches while GitHub still serves the logs, so it is to be shown
  within about 90 days of the earliest baseline run unless PP-1029
  preserves the copies.

### Coordination actions

Whoever coordinates PP-1014's children for the user (the
**coordinator**) is to make these notes in other items, which this item
may not edit; each is done when the named item carries the note.

- **PP-1015**: this item owns the "Gate change" template's fields and
  their test assertions.
- **PP-1022, PP-1024, PP-1018, PP-1031**: their entries use the extended
  fields.
- **The stage loops (PP-1038, PP-1025, PP-1032, PP-1036)**, the epic's
  per-stage improvement loops: a gate change one proposes waits on this
  coverage check and writes its entry in the extended template.
- **PP-1029**: its refinement adds the baseline runs and names PP-1027
  and this item as depending on it.
- **PP-1035, PP-1040**: either becomes blocked by this item if its
  refinement skips tests on `main` or changes test identities.
- **PP-1024**: when it is split, this item's block moves to the gate
  change only.
- **PP-1021, PP-1030**: changing a lane, or the step command of a check
  that runs no mise task, needs a gate-change entry under this item's
  unit, so such a change waits on this item's first merge, the extended
  template.
- **PP-1018**: its extension of the record keeps the shared contract
  above.

## Assumptions

- The inventory's references and each record's lane identities use the same
  identity rule, so a baseline reference can be matched to a record's
  identity without translation.
- Fetching what a copy lacks uses the CI timing tool's `gh` login and
  stays within the epic's budget of 1,000 GitHub API requests an hour.

## Technical Notes

- `tasks/shared/ci_timing/record.py` holds the record format: each job's
  `os`, `steps`, `tasks` and `lanes`, each lane's `leaf` and
  `identities`, and the run's `head_sha`, `event` and `qualification`.
  `lanes.py` builds lane identities; `comparison.py` already rebuilds
  records from copies and compares lane counts within a stratum, an OS
  and runner CPU count.
- The coverage check applies no stratum filter of its own; a run with a macOS
  job off 3 CPUs does not count because it does not qualify.
- The tool's qualification gives a scheduled-workflow run the reason "no
  required-checks gate", which is why scheduled runs are counted by the
  completion of the job that runs each baseline check instead.
- The ledger's "Gate change" section is empty, so extending the template
  needs no migration of existing entries.

## Drafting Notes

- Took a CI change to mean a commit touching the root `.github/`,
  `tasks/` or `mise.toml`, so that it is recognisable from paths alone and
  ordinary test refactors count under the user's removal rule, while CI
  changes must go through the ledger.
- Required a named commit to come after the baseline commit and to be
  reachable from a counted pipeline run's commit, so a commit that
  predates the baseline
  cannot account for a test.
- Made the operator name a removal or a rename, and subtracted only
  removals from the expected lane count, so a mislabelled removal still
  shows as a fallen count.
- Required the ledger's gate-change mapping to name references and replacement
  identities explicitly, since the current template's free text cannot be read
  by the coverage check, and let entries name the pipelines a removal applies
  to, since PP-1018 and PP-1031 change pull requests only.
- Let a baseline reference or check count as still running if it runs on
  either pipeline, as the epic allows, while each OS is its own
  reference.
- Matched checks by mise task or command and OS, not job, since the epic
  says splitting or merging jobs is not a gate change.
- Judged scheduled-workflow checks against runs of that workflow in the
  set, so that moving time-driven checks to a schedule (PP-1024) is
  checked like any other move.
- Kept the item whole rather than splitting commit classification and the
  full mapping out: the removal rule is part of the epic's coverage
  criterion that PP-1022 and PP-1024 rely on too, and the full mapping is
  the same accounting printed in full.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Related: PP-1051
  (`meta/work/PP-1051-build-the-baseline-inventory-model-and-generator.md`,
  "Where and how"),
  PP-1027 (`meta/work/PP-1027-record-the-ci-baseline-inventory.md`),
  PP-1020 (`tasks/shared/ci_timing/`, `tasks/README.md` "CI timing"),
  PP-1015 (`meta/measurements/PP-1014-experiment-ledger.md`,
  `tests/unit/tasks/test_experiment_ledger.py`), PP-1029, PP-1022,
  PP-1024, PP-1018, PP-1031, PP-1021, PP-1030, PP-1040, PP-1035; each
  under `meta/work/`
