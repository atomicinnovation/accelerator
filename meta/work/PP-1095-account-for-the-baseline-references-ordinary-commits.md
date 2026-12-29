---
type: "work-item"
id: "PP-1095"
external_id: "PP-1095"
aliases: ["draft-7tsssr"]
title: "Account for the baseline references ordinary commits removed or renamed"
date: "2026-12-28T18:29:58+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022"]
relates_to: ["work-item:PP-1049", "work-item:PP-1051"]
tags: ["build-system", "ci", "measurement", "confidence"]
last_updated: "2026-12-28T18:29:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1095: Account for the baseline references ordinary commits removed or renamed

**Kind**: Task
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

As the project owner judging CI gate changes against the PP-1014 baseline
inventory, I want the baseline references that ordinary commits have removed
or renamed since the inventory's baseline commit `5682cc35` recorded, or the
coverage baseline moved forward past them, so that `measure:check-coverage`
(PP-1049) can report `holds` again for every gate change instead of `lost`
on references no gate change touched.

## Context

On 2026-12-28 (UTC), PP-1022 ran `measure:check-coverage` over runs
52288254054/1 (PR #358's last pull-request run), 52295065038/3 (the merge's
push to `main`) and 52339719958/1 (the scheduled `runtime-pin-guard.yml`
run). Once its gate change entry listed PR #358's own 8 renames, the tool
reported `Coverage: lost (missing references 312, missing checks 0, fallen
lane counts 0, malformed entries 0, runs not read 0)`. None of the 312 is in
the release-guard lane or was removed or renamed by PR #358: all were
removed or renamed since `5682cc35` by commits the run names none of. The
tool does not say which commit removed each one, so whether every one of
those commits is ordinary rather than a CI change is not yet known.

The 312 by lane: 310 in `test:unit:tasks`, 155 on each OS, of which per OS
77 are in `tests/unit/tasks/shared/ci_timing/test_comparison.py`, 67 in the
`tests/unit/tasks/ci_experiment/` suite, 6 in the rest of
`tests/unit/tasks/shared/ci_timing/` and 5 in `test_git.py`,
`test_rust_cache_workflow.py` and `test_cpu_count_report_workflow.py`; 1 in
`test:integration:pup` (`test_import_rule.py`); and 1 in
`test:unit:frontend` (`src/styles/code-syntax.test.ts`).

PP-1049's tool accepts ordinary removals and renames only as per-run
arguments (`--removed <reference>=<commit>`, `--renamed
<reference>=<commit>`), so every gate-change item would have to rediscover
and re-pass the same 312, and the count grows with every ordinary commit
that removes or renames a test. PP-1022's `measure:check-coverage`
criterion waits on this item.

## Requirements

1. Each of the 312 baseline references is accounted for by the commit that
   removed or renamed it, reachable from the counted runs' commits and not a
   CI change, as PP-1049 defines an ordinary removal or rename; or the
   coverage baseline moves to a later commit whose inventory no longer holds
   them. A reference whose removing commit is a CI change is accounted for
   only by a gate change entry.
2. The accounting is kept in the repository, so a later run of
   `measure:check-coverage` applies it without the operator re-passing it.
3. Whichever way is chosen keeps PP-1049's guarantee: a reference a CI
   change removes or renames is still reported unless a gate change entry
   accounts for it. This holds for the window a baseline move skips: the
   baseline moves only to a commit at which `measure:check-coverage`
   against the old baseline reports `holds`, every reference dropped
   between the two attributed to an ordinary commit or a gate change
   entry.
4. The way chosen is documented where `measure:check-coverage` is
   documented, including how later ordinary removals and renames are kept
   accounted for.

## Acceptance Criteria

- [ ] Given the runs 52288254054/1, 52295065038/3 and 52339719958/1, when
      `measure:check-coverage` runs over them with no `--removed` or
      `--renamed` arguments, then it reports `Coverage: holds`.
- [ ] Given a CI change that removes or renames a baseline reference with
      no gate change entry for it, when the coverage check runs, then the
      reference is still reported missing (a test shows it).
- [ ] Given a recorded ordinary removal or rename whose commit is a CI
      change, when the coverage check runs, then it refuses the record and
      still reports the reference missing (a test shows it).
- [ ] If the baseline moves, given the old baseline and the new baseline
      commit, the coverage check against the old baseline reports `holds`
      at the new commit, each dropped reference attributed to an ordinary
      commit or a gate change entry.
- [ ] Given each of the 312 references, the commit accounting for it (or
      the new baseline commit) is named in the repository, and the
      tool's report or full mapping shows it.
- [ ] `tasks/README.md` (or wherever the coverage check is documented)
      says how ordinary removals and renames are recorded from now on.
- [ ] `mise run` exits 0.

## Open Questions

- Record the 312 (and later) ordinary removals and renames in a committed
  file the tool reads, or move the baseline inventory forward to a later
  commit (regenerating it with PP-1051's generator)?

## Dependencies

- Blocked by: none
- Blocks: PP-1022's `measure:check-coverage` criterion

## Assumptions

- Moving the baseline forward is acceptable only if the inventory's other
  uses (PP-1014's comparisons) are not weakened; otherwise recording the
  ordinary removals and renames is preferred.
- The removals and renames are recorded in the repository, and the
  baseline does not move. A move would still need every dropped
  reference attributed (Requirement 3), so it saves no work, and it
  would change what PP-1014's comparisons judge against. This answers
  the Open Question.
- Most of the 312 were dropped by commits that PP-1049 counts as CI
  changes, not by ordinary commits. Every dropping commit traced on
  2026-12-29 changes `tasks/`, except `fbbaf691` (`test_import_rule.py`,
  which also changes `cli/pup.ron`). `20ff4f86` parametrised
  `test_comparison.py`'s `compare` fixture, so most of that file's 77
  per OS still run, under `[per-speed-class]` and `[pooled]` ids. Others
  include `4730306f`, `c555f401`, `546182db`, `1a9b6e5a`, `08dbe910`,
  `a9691d30`, `7306b004`, `cd9d0a6b`, `97e6d286`, `8b0b6d6d` and
  `9d7fa942`. Under Requirement 1 these are accounted for by gate change
  entries. Pending the user's answer, the default is one retrospective
  gate change entry per CI-change commit, which names its commit, lists
  its references and gives a split as one replacement per new id.
  PP-1049's CI-change definition stays unchanged.
- The `test:unit:frontend` reference is not a removal. The inventory's
  ubuntu entry for `code-syntax.test.ts > … .hljs-diff-deleted →
  var(--tk-ddel)` reads its arrow as three U+FFFD characters, its macOS
  entry is correct, and the test still runs. Pending the user's answer,
  the default is to correct the inventory entry, and to fix the
  generator test-first if the generator caused the misreading.
- The committed record of ordinary removals and renames is a new
  section of the experiment ledger, parsed the way `## Gate changes`
  is. The ledger is already the coverage check's accounting source.
- A recorded removal or rename is judged exactly as `--removed` and
  `--renamed` are now: the same reachability rules, and the same
  CI-change rule (a path under `.github/` or `tasks/`, or the root
  `mise.toml`, in the commit's first-parent diff). A refused record is
  listed with its reason, and its reference stays missing. A record
  that does not parse is listed as malformed.
- `--removed` and `--renamed` stay, and they add to the recorded set.
  The same reference and commit given both ways counts once. The same
  reference given with two different commits is refused.
- Each OS's reference is recorded on its own, since a reference names
  its OS.
- From now on, the author of a gate change records any ordinary
  removals or renames that `measure:check-coverage` lists in the same
  change. `tasks/README.md` says so.

## Drafting Notes

- Raised on 2026-12-28 on the user's decision (option A) for PP-1022's
  312 unrelated missing references; the user left the choice between
  recording them and moving the baseline open.
- Kind task: it changes the coverage tooling's inputs, not user-facing
  behaviour.

## References

- Coverage check: `meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`
- Inventory generator: `meta/work/PP-1051-build-the-baseline-inventory-model-and-generator.md`
- Raised by: `meta/work/PP-1022-redesign-or-remove-release-guard.md`
- Evidence: `meta/measurements/PP-1014-experiment-ledger.md`,
  `release-guard-canary-ubuntu`'s notes ("Post-merge,
  `measure:check-coverage`")
- Tooling: `tasks/shared/baseline_coverage/`
- Related: PP-1014, PP-1022, PP-1049, PP-1051
