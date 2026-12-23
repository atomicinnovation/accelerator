---
type: "pr-description"
id: "329"
title: "[PP-1027] Record the CI baseline inventory with each test stored once per leaf"
date: "2026-12-23T00:10:34+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1027"
parent: "work-item:PP-1027"
relates_to: ["work-item:PP-1049", "work-item:PP-1029", "work-item:PP-1051", "work-item:PP-1014"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/329"
pr_number: 329
tags: ["build-system", "ci", "measurement"]
revision: "48fb158884afd0682f1321f35d55cbae10b3f0b1"
repository: "accelerator"
last_updated: "2026-12-23T00:10:34+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1027] Record the CI baseline inventory with each test stored once per leaf

## Summary

Records the PP-1014 CI baseline inventory under `meta/measurements/`, the
reference every later CI-speed experiment is judged against, and hardens
the offline generator so the recorded inventory can be vouched for from
its saved copies alone. The inventory moves to format 2, storing each test
once in a file per leaf. PP-1049's coverage check now holds against the
real baseline, so PP-1049 is closed here alongside PP-1027.

## What it records

- `PP-1014-baseline-inventory-choices.json` — the recorded choices, in
  format 2.
- `PP-1014-baseline-inventory.json` — the small inventory file, in
  format 2, recording each test file's digest.
- `PP-1014-baseline-inventory/tests/` — the 24 per-leaf test files.
- `PP-1014-baseline-inventory.md` — the index, in format 2.

**The set:** 5 `main` runs and 11 pull-request runs. The baseline `main`
run is `50716900970/1`; the cut-off is 2026-12-22T16:50:51Z; the
`runtime-pin-guard.yml` run is `50624496037/1`.

**Left out:** 64 runs, each with its reason — 54 that do not qualify, 6
whose pull request names an improvement, and 4 PR #319 heads that cannot
be verified.

## How it is vouched for

- **The generator's checks.** Qualification (including every
  `macos-latest` job running on 3 CPUs), the window, the workflow, the
  runner labels, the saved listings, the pull requests, contending runs,
  the read log and the API budget — 512 requests in all, 323 in the
  busiest hour.
- **The sealed copies root.** The 686 files the inventory is generated
  from, with a `SHA256SUMS`, are kept outside the repository and in the
  user's Time Machine backups. Their GitHub originals expire from about
  late March 2027; PP-1029 owns their long-term preservation (deadline
  about 2027-03-20).
- **Offline re-checks.** `--check` passes offline against the sealed root
  and prints `API requests: 0`, and a fresh checkout regenerates the
  committed files byte for byte.
- **Coverage.** PP-1049's `measure:check-coverage` reports
  `Coverage: holds` against the recorded inventory — PP-1049's last open
  criterion, which is why it is closed in this PR.

## Format 2

Format 1 repeated every test in every run that ran it. Format 2 stores
each test once, in a file per leaf, taking the inventory from 23.5 MB to
5.76 MB. A pinning test proves the 45,555 references derived from format 2
equal format 1's, and PP-1049's output over the inventory is
byte-identical across the two formats.

- The leaf file names are reversible encodings of the leaf name
  (`test%3Aunit%3Atasks.json`).
- **jj:** the largest test file (2.2 MiB) is over jj's default 2 MiB
  snapshot limit, so snapshotting it anew needs
  `--config snapshot.max-new-file-size=32MiB`.
- `.gitattributes` marks the inventory, its test files and the matching
  fixtures `-text`, since every read checks each test file's bytes
  against the digest the inventory records.

## Code changes

- **Recorded choices format 2** (`choices.py`, `recorded_choices.py`).
- **Remedy kinds on every refusal** (`errors.py`): each refusal is a
  subclass naming its remedy kind, which the base class requires at
  definition.
- **New checks and modules** in `tasks/shared/baseline_inventory/`:
  baseline qualification, window and window rules, workflow identity and
  jobs, runner labels, listing completeness, pull requests, improvement
  merges, contending runs and overlaps, the read-log audit, the API
  budget, run accounting, saved evidence, the scheduled run, staleness,
  verification and regeneration. `ci_timing/qualification.py` exposes
  `macos_cpu_reason` for reuse.
- **Index format 2** (`index_document.py`) and **inventory format 2**
  (`ci_timing/baseline_inventory.py`), with PP-1049's
  `baseline_coverage/inventories.py` reading the new format.
- `tasks/measure.py` and `tasks/README.md` updated for the new options
  and checks.

## Context

- Work item: `meta/work/PP-1027-record-the-ci-baseline-inventory.md`
- Plan: `meta/plans/2026-12-21-PP-1027-record-the-ci-baseline-inventory.md`
- Validation:
  `meta/validations/2026-12-21-PP-1027-record-the-ci-baseline-inventory-validation.md`
- Index: `meta/measurements/PP-1014-baseline-inventory.md`
- Also closes PP-1049
  (`meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`).

## Testing

- [x] Test-driven unit tests for every new module, task-level tests over
  saved copies, and the format 1 references pinning test.
- [x] `--check` passes offline with `API requests: 0`.
- [x] A fresh checkout regenerates the committed files byte for byte.
- [x] `measure:check-coverage` reports `Coverage: holds`.
- [x] The bare `mise run` exited 0 end to end after the PP-1060 fix
  merged.

## Notes for Reviewers

- The stack holds the planning, 8 implementation phases, two merges of
  `main`, the validation and the closures of PP-1027 and PP-1049. Most of
  the line count is the recorded data and its saved copies; the plan,
  validation and index carry the detail.
