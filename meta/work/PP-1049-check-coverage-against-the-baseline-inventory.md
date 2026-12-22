---
type: "work-item"
id: "PP-1049"
external_id: "PP-1049"
aliases: ["draft-e6xtps"]
title: "Check coverage against the baseline inventory"
date: "2026-12-21T08:57:40+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022", "work-item:PP-1024", "work-item:PP-1018", "work-item:PP-1031"]
blocked_by: ["work-item:PP-1027", "work-item:PP-1020"]
relates_to: ["work-item:PP-1015"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "measurement", "confidence"]
last_updated: "2026-12-21T08:57:40+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1049: Check coverage against the baseline inventory

**Kind**: Story
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

As the user deciding PP-1014's gate changes, I want a check that compares
later CI runs against the baseline inventory, so that every baseline test
is shown, from the CI timing tool's records, to still run on its
platforms, on pull requests or on `main`, before a gate change merges or
an evidence case is accepted. The check reads PP-1027's committed
inventory, the experiment ledger's gate-change mappings and the records of
a named set of runs, and lists every baseline test that no longer runs
where it did, with the reason.

## Context

Child of PP-1014, group "Tooling and preconditions". The epic's coverage
criterion requires every test and check in the baseline inventory to
still run, on the same platforms, except where the user approved a gate
change; each approved gate change records in the ledger which baseline
tests its replacements cover; and no lane's test count falls once those
mappings are applied.

- PP-1027 records the baseline inventory under `meta/measurements/`: an
  index document, `PP-1014-baseline-inventory.md`, and a machine-readable
  file of the baseline tests, each with a stable reference made of its
  leaf, OS and identity, and each lane's count at the baseline commit.
  It leaves checking later runs against the inventory out of scope.
- PP-1020's CI timing tool (`tasks/shared/ci_timing/`, `measure:ci-run`,
  `measure:compare-ci`; see `tasks/README.md` "CI timing") builds a
  versioned record per run attempt holding, per lane, every test identity
  run, its count and the runner's reported count, and each job's OS and
  the run's qualification. It leaves applying gate-change test mappings to
  the ledger and the inventory.
- PP-1015's ledger, `meta/measurements/PP-1014-experiment-ledger.md`,
  holds one "Gate change" entry per approved gate change: the gate, what
  replaces it, and the baseline tests its replacements cover.
- The first gate changes to merge are PP-1022 (release-guard) and PP-1024
  (time-driven checks to a schedule); the evidence cases for PP-1018
  (path-based skipping) and PP-1031 (the macOS subset on pull requests)
  each need a mapping from every baseline test to where it still runs.

The user decided on 2026-12-21:

1. This check is a child of its own, blocked by PP-1027 and PP-1020, and
   blocking PP-1022, PP-1024 and the evidence cases of PP-1018 and
   PP-1031, rather than being built in PP-1027 or left to hand mapping.
2. A baseline test that a later ordinary change, one that is not a CI
   change, removes or renames counts as accounted for when the commit
   that removed or renamed it is named and is not a CI change.

## Requirements

### What the check reads

- PP-1027's committed baseline inventory: its baseline tests by reference,
  with their OSes, and its lanes and per-lane counts per OS.
- The records the CI timing tool builds for a named set of run attempts,
  pull-request runs, `main` runs or both. Where a baseline test runs is
  taken only from those records' lane identities and job OSes; nothing is
  mapped by hand.
- The ledger's "Gate change" entries. Each entry names, by baseline
  reference, the baseline tests its gate change removes, and, for each
  test its replacements cover, the replacement's leaf, OS and identity.
  The ledger template is extended so that this is read without
  interpretation.
- The named removal and rename commits: for a baseline test no run still
  names, the commit that removed or renamed it.

### What the check decides

- **Still runs.** A baseline test still runs when its leaf runs on each of
  its baseline OSes in at least one qualifying run of the set, on pull
  requests or on `main`, and that lane's record names its identity.
- **Covered by a gate change.** A baseline test whose gate change the
  ledger records is accounted for when each replacement it names is found
  by identity, on its OS, in a record of the set; or, for a test the gate
  change removes outright, when the entry names it as removed.
- **Removed or renamed by ordinary work.** A baseline test is accounted
  for when the commit that removed or renamed it is named, is reachable
  from the runs' commits, and is not a CI change. A CI change is a commit
  that changes a workflow under `.github/workflows/`, a `mise run`
  task's registration or its CI wiring, or a gate; such a commit must be
  an approved gate change recorded in the ledger instead.
- **Missing.** Every other baseline test is listed as missing, with its
  reference, its OSes and the OSes it was found on, if any.
- **macOS.** A baseline test that ran on macOS and is found only on
  ubuntu is missing on macOS, unless a gate change records its removal
  from macOS.
- **Lane counts.** Each lane's count in each run of the set is compared
  with its baseline count after applying the gate-change mappings and the
  accounted removals and renames; a lane whose count falls otherwise is
  reported.
- **Checks.** Every non-test check the inventory lists, by job, OS and
  mise task, is shown to still run in a record of the set, or is
  accounted for by a gate change.

### How it is run

- A `measure:` task, kept out of `check`, `default` and every workflow
  like the rest of the namespace, documented in `tasks/README.md` beside
  "CI timing".
- It reads only the committed inventory, the ledger and the runs' saved
  copies or records, so it makes no API request beyond what
  `measure:ci-run` already makes, and reports `API requests: <n>`.
- It exits non-zero when any baseline test or check is missing or any
  lane's count falls, and prints a report listing each with its reason.
- It can print the full mapping, every baseline reference with where it
  still runs or how it is accounted for, as the mapping the evidence cases
  for PP-1018 and PP-1031 need, and as a versioned JSON document.

### Out of scope

- Recording the baseline inventory, which PP-1027 does.
- Deciding or recording gate changes, which each gate-change item does in
  the ledger for the user's decision.
- Running the check in CI; it stays operator-run, like the rest of the
  `measure:` namespace.

## Acceptance Criteria

- [ ] Given the baseline inventory and the records of the inventory's own
      baseline `main` run, when the check runs, then it reports no
      missing test, no missing check and no fallen lane count.
- [ ] Given a record set in which one baseline test's identity is absent
      from its lane on one of its OSes, with no gate change and no named
      commit, then the check exits non-zero and lists that test's
      reference and the OS it is missing on.
- [ ] Given a baseline test that ran on macOS and is found only on ubuntu
      in the set, then it is reported missing on macOS, unless a ledger
      gate change records its removal from macOS.
- [ ] Given a ledger gate-change entry mapping a baseline reference to a
      replacement leaf, OS and identity, when a record in the set names
      that replacement, then the baseline test is accounted for and the
      lane comparison applies the mapping; when no record names it, then
      the baseline test is reported missing with the replacement it
      expected.
- [ ] Given a baseline test removed or renamed by a named commit that is
      not a CI change, then it is reported accounted for, with that
      commit; given the named commit is a CI change, or names no commit
      reachable from the runs' commits, then the test is reported missing
      with that reason.
- [ ] Given a lane whose count falls below its baseline count after the
      mappings and accounted removals are applied, then the check exits
      non-zero and reports the lane, its OS, the run and both counts.
- [ ] Given a non-test check the inventory lists that no record in the set
      runs on its OS, with no gate change, then it is reported missing.
- [ ] Given the full-mapping option, then every baseline reference is
      printed once with where it still runs, or how it is accounted for,
      and the same as a versioned JSON document.
- [ ] Every finding comes from the CI timing tool's records, the committed
      inventory and the ledger; no mapping is supplied by hand outside the
      ledger.
- [ ] The task is documented in `tasks/README.md`, is reachable from
      neither `check`, `default` nor any workflow, and `mise run` exits 0.

## Dependencies

- Blocked by: PP-1027, the baseline inventory the check reads; PP-1020,
  the CI timing tool whose records it reads.
- Blocks: PP-1022 and PP-1024, the first gate changes to merge; PP-1018
  and PP-1031, whose evidence cases need its mapping from every baseline
  test to where it still runs.
- PP-1015: the ledger's "Gate change" template is extended so its
  mappings name baseline references and replacement identities that the
  check reads.

## Assumptions

- PP-1027's machine-readable test file and each record's lane identities
  use the same identity rule, so a baseline reference can be matched to a
  record's identity without translation.
- A CI change can be recognised from the paths a commit touches, such as
  `.github/workflows/` and the task registrations under `tasks/`.

## Technical Notes

- `tasks/shared/ci_timing/lanes.py` and `record.py` hold the lane
  identities and record format; `comparison.py` already compares lane
  counts within a stratum.
- The check needs only lane identities and OSes, so it may read records
  of any stratum; qualification decides only which runs count.

## Drafting Notes

- Took a CI change to mean a commit touching a workflow, a task
  registration or its CI wiring, or a gate, so that ordinary test
  refactors count under the user's removal rule while CI changes must go
  through the ledger.
- Required the ledger's gate-change mapping to name references and
  replacement identities explicitly, since the current template's free
  text cannot be read by the check; the extension is part of this item.
- Let a baseline test count as still running if it runs on either
  pipeline, as the epic allows, while still requiring each of its
  baseline OSes.
- Included the inventory's non-test checks, since the epic's criterion
  covers every test and check.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Related: PP-1027 (`meta/work/PP-1027-record-the-ci-baseline-inventory.md`),
  PP-1020 (`tasks/shared/ci_timing/`, `tasks/README.md` "CI timing"),
  PP-1015 (`meta/measurements/PP-1014-experiment-ledger.md`), PP-1022,
  PP-1024, PP-1018, PP-1031
