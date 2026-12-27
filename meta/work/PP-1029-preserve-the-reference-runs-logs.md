---
type: "work-item"
id: "PP-1029"
external_id: "PP-1029"
aliases: ["draft-c3fa56"]
title: "Preserve the reference runs' logs"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "ready"
kind: "task"
priority: "high"
parent: "work-item:PP-1014"
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1027", "work-item:PP-1020", "work-item:PP-1039", "work-item:PP-1033", "work-item:PP-1046", "work-item:PP-1050"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "measurement", "deadline"]
last_updated: "2026-12-27T14:10:51+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1029: Preserve the reference runs' logs

**Kind**: Task
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

Copy the saved copies of the 27 reference run attempts the CI timing
tool reads into a new sealed archive on the operator's machine, so they
outlive GitHub's deletion of the runs' logs. Deletion starts in
mid-February 2027 with the seven failed November prereleases, whose
copies are already complete. Six of the copies were taken while a
release approval was pending, so read those six again once their runs
complete, before sealing. Also confirm that PP-1027's existing sealed
baseline copies still reproduce the baseline inventory, which is how
PP-1027 asked for the baseline runs to be preserved.

Once the logs have gone, the accuracy check, the release estimate
(PP-1046) and the judging of the cargo cache fix (PP-1039) and the
prerelease race fix (PP-1033) against these runs depend on the archive
alone.

## Context

This item comes from the "Appendix: Reference runs" of the PP-1014
research. It has no number in the research's ranked list. GitHub keeps a
public repository's run logs for 90 days after a run is created. CPU
counts, `Finished in` task times, `Compiling` crate counts and failure
messages exist only in those logs. Once a log has gone, the figures it
supports cannot be derived again.

The CI timing tool (PP-1020, done) reads a run attempt into a saved copy:
the raw API responses and job logs, in a directory
`<run-id>/attempt-<n>/` holding a `copy.json` manifest. It builds the
run's record from the copy alone. A record alone is therefore not
enough: preserving a run means keeping its saved copy. The tool marks a
copy taken while a run waits on an environment approval as provisional,
printing a `Provisional:` line when it reads it. A provisional copy lacks
the jobs that had not yet run, and an online read fetches it again once
the run completes.

The accuracy check, `mise run measure:check-ci-accuracy`, judges every
figure in `tasks/shared/ci_timing/reference_figures.toml` against the
records of the run attempts that file names. With `--offline --copies
<root>` it reads a copies root, makes no request and writes nothing to
the root.

A copies root is a directory of saved copies in the tool's layout.
Sealing it means making it and its digest file read-only, with a
`SHA256SUMS` file beside the root whose entries are relative to the root.
The operator is the person whose machine holds the copies, and who runs
this item's commands there.

Three sets of copies already exist on that machine:

- PP-1027's baseline copies at
  `~/.local/share/accelerator/pp-1014-baseline/copies`, sealed, with
  `SHA256SUMS` beside them. They hold every run the baseline inventory
  names, PP-1050's four evidence runs included.
- PP-1050's evidence copies at `~/.local/share/accelerator/ci-copies/`,
  sealed, with `SHA256SUMS` inside it.
- All 27 reference attempts, saved on 2026-12-24 by an online accuracy
  check in the `runner-speed` jj workspace, under its
  `.accelerator-measure/ci/`. That directory is gitignored scratch, lost
  when the workspace is removed, and it also holds unrelated runs.

The first two must not be written. Time Machine holds the second copy of
everything under `~/.local/share/accelerator`, so no second disk is
needed.

"No network access", in the criteria below, does not mean turning the
machine's networking off: other agents and experiments run on it. It
means the command runs with `--offline` where the task takes it, with
`HTTPS_PROXY`, `HTTP_PROXY` and `ALL_PROXY` pointed at
`http://127.0.0.1:9` and a dummy `GH_TOKEN`, so any request it attempted
would fail loudly, and that it reports `API requests: 0`.

## Requirements

- Preserve exactly the 27 run attempts in the `runs` fields of
  `reference_figures.toml`, run IDs 44266399827 to 49881498629: the ten
  pull-request runs, the macOS re-runs `49655686661/4` and
  `49856472226/2`, the eight successful prereleases and the seven failed
  November prereleases. The eight successful prereleases are also the
  runs PP-1046's release estimate reads. Out of scope: the window figures
  (every `Main` run from 16 September to 16 December, whose oldest logs
  have already gone) and the other 22 prereleases of the race window,
  which the figures file leaves out.
- Copy the 27 run directories, unchanged, from the `runner-speed`
  workspace's `.accelerator-measure/ci/` into a new copies root,
  `~/.local/share/accelerator/reference-runs/copies`, leaving the source
  in place. Do this first, and re-fetch none of the 21 complete copies.
  Before sealing, confirm with `diff -r` that each of the 21 archived
  run directories is identical to its source.
- Six of those copies are provisional: prereleases 47553420469,
  47709790479, 48289911300, 48438126905, 48971018390 and 49681181761.
  Each waits on a release approval that GitHub times out 30 days after
  the run, between about 4 and 15 January 2027. Once a run has
  completed, read it again online with `mise run measure:ci-run
  <run-id>/1` in the checkout the operator works in, which saves a fresh
  copy under that checkout's `.accelerator-measure/ci/`, and replace the
  run's directory in the archive with it.
- Read the six by 28 February 2027, before the oldest of their logs
  expires in early March. If a run is still waiting on 28 February, keep
  its provisional copy and record that in the Drafting Notes.
- Keep these reads under 1,000 GitHub API requests in any hour, counting
  every other reader of the same token. Before each read, take the
  `core` remaining count from `gh api rate_limit`, and start the read
  only if at least 200 are left. The cold accuracy check read all 27
  attempts, the six provisional ones included, in 599 requests, so no
  single read comes near 200. Take each read's count from the `API
  requests: <n>` line it writes to stderr.
- Seal the archive once all 27 copies are in it: write
  `~/.local/share/accelerator/reference-runs/SHA256SUMS` for every file
  under `copies/`, then remove owner write permission from every file
  and directory under `reference-runs/`, `reference-runs/` itself
  included.
- Do not put the copies under `meta/`. That keeps 105 MB of raw logs out
  of the repository's history, and the copies use the same sealed-root
  form as PP-1027's baseline copies.
- Write nothing in the two existing sealed roots. For the baseline runs,
  this item only shows that PP-1027's sealed root still reproduces the
  inventory.
- Record in the Drafting Notes: the time the work started; the result of
  the seal checks of the two existing roots before the work; the time
  the 27 directories were copied and the `diff -r` result; and, for each
  of the six reads, the remaining count before it, its start and end
  times and its API request count.

## Acceptance Criteria

- [ ] Given `~/.local/share/accelerator/reference-runs/copies`, then it
      holds exactly 27 run directories, one per run in
      `reference_figures.toml`, each with an `attempt-<n>/copy.json` for
      the attempt that file names.
- [ ] Given `~/.local/share/accelerator/reference-runs/copies`, when
      `shasum -a 256 -c ../SHA256SUMS` runs there, then every entry
      reports `OK`, and `SHA256SUMS` has an entry for every file under
      `copies/`.
- [ ] Given the archive, then no file or directory in it, `SHA256SUMS`
      included, is writable by its owner; `tmutil isexcluded
      ~/.local/share/accelerator/reference-runs` reports `[Included]`;
      and a Time Machine backup listed by `tmutil listbackups` holds
      `reference-runs/SHA256SUMS` with the same digest as the archive's.
- [ ] Given no network access, when `mise run measure:check-ci-accuracy
      --offline --copies ~/.local/share/accelerator/reference-runs/copies`
      runs, then it exits 0, judges every figure in
      `reference_figures.toml` that is not left out as passing, and
      reports `API requests: 0`.
- [ ] Given no network access, when `mise run measure:ci-run
      <run-id>/<attempt> --offline --copies
      ~/.local/share/accelerator/reference-runs/copies` runs for each of
      the 27 attempts, then each exits 0 and prints no `Provisional:`
      line, unless the Drafting Notes record that run as still waiting
      on 28 February 2027; and afterwards the archive's `SHA256SUMS`
      check still passes.
- [ ] Given the Drafting Notes, then each of the 21 complete copies was
      found identical to its source by `diff -r`; each of the six reads
      ended by 28 February 2027; each began with at least 200 requests
      remaining; and no 60-minute window overlaps reads whose request
      counts sum to 1,000 or more.
- [ ] Given no network access, when `mise run measure:baseline-inventory
      --check --copies ~/.local/share/accelerator/pp-1014-baseline/copies`
      runs, then it exits 0 and reports `API requests: 0`, which shows the
      baseline root holds a copy of every run the inventory names with
      the digest its index records.
- [ ] Given the two existing sealed roots, then their `SHA256SUMS`
      checks pass before the work and after it, no file in them is newer
      than the recorded start of the work, and `tmutil isexcluded`
      reports `[Included]` for both.

## Open Questions

- None.

## Dependencies

- Blocked by: none. The CI timing tool (PP-1020) and the baseline
  inventory (PP-1027) are both done.
- Waits on: the six provisional prereleases completing, expected 4 to 15
  January 2027, before the archive is sealed.
- Needed by, once the runs' logs have expired: the release estimate
  (PP-1046), the judging of PP-1039 and PP-1033 against the reference
  runs, any later accuracy check, and any regeneration of the baseline
  inventory. None of these waits on this item while the logs last, so
  none is recorded as blocked. A run that PP-1046 cites outside the
  eight prereleases is PP-1046's to keep.
- Discharges: PP-1050's follow-up to adopt its four evidence copies. They
  are kept in PP-1027's sealed baseline root and in `ci-copies/`, which
  this item checks and leaves as they are. It does not discharge
  PP-1020's follow-up cold accuracy check after the six complete, which
  stays with PP-1020.
- External: GitHub's 90-day log retention for a public repository; an
  authenticated `gh` able to read the repository's Actions runs and logs;
  the cap of 1,000 API requests an hour, shared with every other reader
  of the same token, which the `rate_limit` count before each read
  accounts for; the operator's machine and its Time Machine backup; and
  the `runner-speed` workspace's saved copies, until they are copied.

## Assumptions

- The copies the tool saves today hold everything the accuracy check
  needs. The offline check against the archive proves this.

## Drafting Notes

- Work started: 2026-12-24T15:13:23Z (`work-started`). Operator script
  `~/.local/share/accelerator/reference-runs/reference-runs.sh`, digest
  `44dd09dd9d49267ae184b2953b1b110802e37d5981d51e9c68dc697b28dc787c`,
  rehearsed under `/bin/bash` 3.2.57 by the stub driver: 93 rows, every
  one `pass`, the rehearsed digest equal to the one above.
- Seal checks before the work (`start`, 2026-12-24T15:13:21Z): baseline
  root `pp-1014-baseline/copies`: 686 entries OK; evidence root
  `ci-copies/`: 129 entries OK; both `[Included]` by `tmutil isexcluded`.
- Copy of the 27 directories and `diff -r` of the 21: copied
  2026-12-24T15:13:25Z from the `runner-speed` workspace's
  `.accelerator-measure/ci/`; `diff -r`: all 27 identical to their
  source, the 21 complete among them (21 complete, 6 provisional). 644
  files, 105 MB, no `record.json`.
- Complete copies' digest: `complete-copies-SHA256SUMS` (340 files of
  the 21 complete copies) has digest
  `54e70988c517a103f6962596b71ee58af2a389ca6dfa9aa38a48dbc30b7a31a6`;
  `seal` requires this as `COMPLETE_COPIES_DIGEST`. The six provisional
  copies' `provisional-copies-SHA256SUMS` (304 files) has digest
  `d757627eab8fe9c331c60cf29779236997f5a9c871719d019a21428a543cb09c`.
- Offline check (`check_offline`, 2026-12-24T15:13:32Z, checkout
  `reference-logs` at `92050d02da61`, run through `without_network`):
  accuracy check exit 0, figures 140, ok 140, MISS 0, `API requests:
  0`; the 27 offline reads each exit 0 with `API requests: 0`, the 21
  `complete` and the six named prereleases `provisional`;
  `measure:baseline-inventory --check` over the baseline root exit 0,
  `API requests: 0`; no `record.json` written into the checkout or the
  archive.
- Backup holding `complete-copies-SHA256SUMS`: confirmed.
  `backup_check complete-copies` at 2026-12-24T19:28:54Z (script digest
  `44dd09dd9d49267ae184b2953b1b110802e37d5981d51e9c68dc697b28dc787c`):
  "backup
  /Volumes/.timemachine/EF303F88-FEEF-42BB-810A-268DFA6B9D72/2026-12-24-183921.backup/2026-12-24-183921.backup
  holds complete-copies-SHA256SUMS with digest
  54e70988c517a103f6962596b71ee58af2a389ca6dfa9aa38a48dbc30b7a31a6".
  The earlier run at 15:19:32Z refused, as no listed backup then
  postdated the copy. The listed backups had to be mounted, by opening
  the Time Machine browser, before the check could see them. As far as
  PP-1029 is concerned, the `runner-speed` workspace may now be
  removed.
- Reads of the six provisional prereleases: none yet. Add a row per
  read: run, remaining count before it, start time, end time, API
  request count.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  ("Appendix: Reference runs")
- CI timing tool: `meta/work/PP-1020-build-the-ci-timing-tool.md`
- Baseline inventory: `meta/work/PP-1027-record-the-ci-baseline-inventory.md`
  and `meta/measurements/PP-1014-baseline-inventory.md`
- Release estimate: `meta/work/PP-1046-estimate-the-release-time-from-prerelease-runs.md`
- Evidence copies: `meta/work/PP-1050-qualify-a-main-run-on-its-prerelease-not-on-its-release.md`
- Reference figures: `tasks/shared/ci_timing/reference_figures.toml`
