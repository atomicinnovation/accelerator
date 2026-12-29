---
type: "work-item"
id: "PP-1095"
external_id: "PP-1095"
aliases: ["draft-7tsssr"]
title: "Account for the baseline references ordinary commits removed or renamed"
date: "2026-12-28T18:29:58+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022"]
relates_to: ["work-item:PP-1049", "work-item:PP-1051", "work-item:PP-1015", "work-item:PP-1027", "work-item:PP-1029"]
tags: ["build-system", "ci", "measurement", "confidence"]
last_updated: "2026-12-29T21:40:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1095: Account for the baseline references ordinary commits removed or renamed

**Kind**: Task
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

As the project owner judging CI gate changes against the PP-1014 baseline
inventory, I want every one of the 312 baseline references dropped since the
inventory's baseline commit `5682cc35` accounted for in the repository, so
that `measure:check-coverage` (PP-1049) reports `holds` again for every gate
change instead of `lost` on references no gate change in progress touched.
A reference is accounted for in one of three ways:

- by a committed record of the ordinary commit that removed or renamed it;
- by a gate change entry for the CI-change commit that dropped it;
- by correcting the inventory, where the inventory misread the test.

The title's "ordinary commits" is the premise the item was raised on. The
trace below shows that most of the 312 were dropped by CI changes.

## Context

On 2026-12-28 (UTC), PP-1022 ran `measure:check-coverage` over runs
52288254054/1 (PR #358's last pull-request run), 52295065038/3 (the merge's
push to `main`) and 52339719958/1 (the scheduled `runtime-pin-guard.yml`
run). Once PR #358's gate change entry listed its own 8 renames, the tool
reported `Coverage: lost (missing references 312, missing checks 0, fallen
lane counts 0, malformed entries 0, runs not read 0)`. None of the 312 is in
the release-guard lane, and PR #358 removed or renamed none of them. No gate
change entry and no `--removed` or `--renamed` argument accounted for any of
them. Re-run on 2026-12-29 from `main` at `c5a37b17`, the check reports the
same 312.

The 312 by lane:

- 310 in `test:unit:tasks`, 155 on each OS. Per OS:
  - 77 in `tests/unit/tasks/shared/ci_timing/test_comparison.py`;
  - 67 in the `tests/unit/tasks/ci_experiment/` suite;
  - 6 in the rest of `tests/unit/tasks/shared/ci_timing/`;
  - 5 in `test_git.py`, `test_rust_cache_workflow.py` and
    `test_cpu_count_report_workflow.py`.
- 1 in `test:integration:pup` (`test_import_rule.py`).
- 1 in `test:unit:frontend` (`src/styles/code-syntax.test.ts`).

A trace on 2026-12-29 followed each dropped identity back through the
history from `5682cc35` to the merge `d66ee540`. It found three kinds:

- **Dropped by CI-change commits.** PP-1049 counts a commit as a CI change
  when its first-parent diff touches a path under `.github/` or `tasks/`, or
  the root `mise.toml`. Every traced dropping commit in `test:unit:tasks`
  changes `tasks/`, because tests of the build system change alongside its
  code. One example is `20ff4f86`, which parametrised `test_comparison.py`'s
  `compare` fixture. Most of that file's 77 per OS still run, as
  `[per-speed-class]` and `[pooled]` ids: each is a split, one test replaced
  by two ids. Other dropping commits include `4730306f`, `c555f401`,
  `546182db`, `1a9b6e5a`, `08dbe910`, `a9691d30`, `7306b004`, `cd9d0a6b`,
  `97e6d286`, `8b0b6d6d` and `9d7fa942`. The trace was heuristic and did not
  attribute every reference, so the full mapping of reference to commit is
  part of this item.
- **Dropped by an ordinary commit.** `fbbaf691` dropped the
  `test:integration:pup` reference. It changes only `cli/pup.ron` and the
  test, neither under a CI-change path, so it is ordinary.
- **Misread by the inventory.** The `test:unit:frontend` reference is the
  ubuntu entry for `code-syntax.test.ts > code-syntax.global.css >
  .hljs-diff-deleted → var(--tk-ddel)`. In the committed inventory its arrow
  reads as three U+FFFD characters. The macOS entry reads correctly, no
  commit since `5682cc35` touches the file, and the test still runs. No
  commit dropped it.

PP-1049's tool accepts ordinary removals and renames only as per-run
arguments (`--removed <reference>=<commit>`, `--renamed
<reference>=<commit>`). So every gate-change item (PP-1022, PP-1024,
PP-1018's and PP-1031's evidence cases, and the stage loops' gate changes)
would have to rediscover and re-pass the same references. The number grows
with every ordinary commit that removes or renames a test. PP-1022's
`measure:check-coverage` criterion waits on this item.

## Requirements

1. Each of the 312 baseline references is accounted for in exactly one of
   three ways:
   - by the commit that removed or renamed it, where that commit is
     reachable from the counted runs' commits and is not a CI change, as
     PP-1049 defines an ordinary removal or rename;
   - by a gate change entry, where the commit that dropped it is a CI
     change;
   - by a correction of the inventory, where the inventory misread the
     test.

   Alternatively, as the user worded it, the coverage baseline moves to a
   later commit whose inventory no longer holds them. This item does not
   move it (see Assumptions). A reference whose removing commit is a
   CI change is accounted for only by a gate change entry.
2. The accounting is kept in the repository, so a later run of
   `measure:check-coverage` applies it without the operator re-passing it.
3. Whichever way is chosen keeps PP-1049's guarantee: a reference that a CI
   change removes or renames is still reported unless a gate change entry
   accounts for it. This holds for the window a baseline move skips. The
   baseline moves only to a commit at which `measure:check-coverage`
   against the old baseline reports `holds`, every reference dropped
   between the two attributed to an ordinary commit or a gate change
   entry.
4. The way chosen is documented where `measure:check-coverage` is
   documented. The documentation includes how later ordinary removals and
   renames are kept accounted for.
5. Each CI-change commit that dropped baseline references gets its own
   retrospective gate change entry in the experiment ledger. The entry:
   - names the commit in its heading;
   - lists exactly the references that commit removed or replaced;
   - gives a split as one replacement per new id.

   A rename or a split is recorded in the ledger's "Baseline references
   replaced" field.

   The user approves the entries, as for any gate change.
6. The misread inventory entry is corrected so that it names the test that
   ran. If PP-1051's generator caused the misreading, the generator is fixed
   test-first, and the inventory still regenerates as PP-1051 requires.
7. The committed record of ordinary removals and renames is a new section
   of the experiment ledger, read by `measure:check-coverage`. Its entries
   are judged by the rules that apply to `--removed` and `--renamed` today.
   The arguments stay, and they add to the recorded set.

## Acceptance Criteria

- [x] Given the runs 52288254054/1, 52295065038/3 and 52339719958/1, and
      the ledger with PR #358's amended gate change entry, when
      `measure:check-coverage` runs over them with no `--removed` or
      `--renamed` arguments, then it reports `Coverage: holds` with
      `missing references 0`, and it refuses no recorded entry.
- [x] Given a CI change that removes or renames a baseline reference with
      no gate change entry for it, when the coverage check runs, then the
      reference is still reported missing (a test shows it).
- [x] Given an entry in the ledger's record of ordinary removals and
      renames whose commit is a CI change, when the coverage check runs,
      then it refuses the entry, naming the CI paths, and still reports the
      reference missing (a test shows it).
- [x] If the baseline moves, given the old baseline and the new baseline
      commit, the coverage check against the old baseline reports `holds`
      at the new commit, each dropped reference attributed to an ordinary
      commit or a gate change entry.
      Not applicable, by the user's decision of 2026-12-29 (UTC): the
      baseline did not move. The references were recorded instead, by the
      user's decision 6 (option A of Q1). The condition did not arise.
- [x] Given each of the 311 references that commits dropped, the commit
      accounting for it is named in the repository, in one ordinary record
      or one retrospective gate change entry, and in no more than one.
      `measure:check-coverage --mapping` over the three runs shows how each
      is accounted for.
- [x] Given each retrospective gate change entry, the commit it names is a
      CI change. The references the entry lists equal the baseline
      references whose test ids are collected at the commit's first parent
      but not at the commit. Each replacement it gives is found in the
      counted runs.
- [x] The ubuntu inventory entry for `code-syntax.test.ts > … >
      .hljs-diff-deleted → var(--tk-ddel)` reads U+2192, as the macOS entry
      does. If the generator produced the U+FFFD characters, a test feeds
      it the misread report and shows the arrow kept.
- [x] Each of the following is shown by a test:
      - given a record that does not parse, it is listed as malformed;
      - given a record whose commit the baseline already contains, it is
        refused with its reason, and the reference stays missing;
      - given a record whose commit the checkout does not hold, it is
        reported "not applied" with its reason; given a `--removed` or
        `--renamed` argument naming such a commit, it is refused with its
        reason, and the reference stays missing;
      - given a record whose commit no counted run contains, it is listed
        as not applied, and the reference is judged by the runs;
      - given the same reference and commit both recorded and passed as an
        argument, it counts once;
      - given the same reference with two different commits, it is refused;
      - given a record for one OS's reference, it does not account for the
        other OS's reference.
- [x] `tasks/README.md`'s coverage section covers:
      - the ledger section's name and item format;
      - that records are per OS;
      - how records combine with `--removed` and `--renamed`;
      - that a gate change's author records, in the same change, any
        ordinary removals and renames the check lists.
- [x] `mise run` exits 0.

## Open Questions

- Resolved (Q1): on 2026-12-29 (UTC) the user decided option A. PP-1049's
  CI-change definition stays, and each of the 16 CI-change commits gets a
  retrospective gate change entry carrying a dated note of the user's
  decision. The 7 ordinary references go in the new record section. The
  ledger's convention widens so that a gate change entry recorded after
  its commit merged may carry the dated note, as one amended after its
  merge may. The user approves the entries in the pull request.
- Resolved (Q2): on 2026-12-29 (UTC) the user decided option A. A recorded
  correction in the inventory's choices names the damaged identity, the
  identity it stands for and the reason, and the generator applies it. The
  choices format is bumped, and the inventory format only if its output
  shape changes; every file the generator writes is regenerated and
  committed, and `measure:baseline-inventory --check` stays exact. The root
  cause, invoke's per-chunk decode, is a separate item.
- Resolved (Q3): on 2026-12-29 (UTC) the user decided option A.
  `e94535710672`'s 4 references are recorded as ordinary, by PP-1049's
  per-commit rule, though its pull request #322 also holds the CI change
  `5129bdca62b4`.
- Resolved (criterion wording, decision 15): on 2026-12-29 (UTC) the user
  decided option A. A ledger record whose commit the checkout lacks is
  reported "not applied" with its reason, and a `--removed` or `--renamed`
  argument naming such a commit is refused with its reason; the criterion
  above is reworded to say so.
- Resolved: record in the repository rather than move the baseline (see
  Assumptions).
- Resolved (baseline-move criterion): on 2026-12-29 (UTC) the user
  decided option A. The criterion "If the baseline moves…" is not
  applicable, its text unchanged: the baseline did not move. The
  references were recorded instead, by the user's decision 6 (option A of
  Q1). The condition did not arise.

## Dependencies

- Blocked by: nothing. The user approved the retrospective gate change
  entries (Requirement 5) on 2026-12-29 (UTC).
- Blocks: PP-1022's `measure:check-coverage` criterion. Every later gate
  change's coverage check also needs it: PP-1024, PP-1018's and PP-1031's
  evidence cases, and the stage loops' gate changes.
- Extends: PP-1049's input contract (the ledger's new section) and
  PP-1015's experiment ledger template, with its test
  `tests/unit/tasks/test_experiment_ledger.py`.
- Couples to:
  - PP-1027's committed inventory and PP-1051's regeneration and
    format-version rule (Requirement 6);
  - the baseline runs' saved copies (PP-1029), or GitHub's logs while they
    are served, if the inventory is regenerated;
  - the work items behind each CI-change commit, which the research maps.
- The acceptance run needs the three runs' saved copies, or GitHub's logs
  while they are served, and PR #358's head `9be8eda1` held in the
  checkout.

## Assumptions

- Moving the baseline forward is acceptable only if the inventory's other
  uses (PP-1014's comparisons) are not weakened. Otherwise recording the
  removals and renames is preferred.
- The removals and renames are recorded in the repository, and the
  baseline does not move. A move would still need every dropped reference
  attributed (Requirement 3), so it saves no work, and it would change what
  PP-1014's comparisons judge against. This answers the first Open
  Question. Requirement 3 and the baseline-move criterion stay as the user
  worded them, for any later move.
- PP-1049's CI-change definition stays unchanged (Q1's default).
- The ledger is already the coverage check's accounting source, so the
  record of ordinary removals and renames belongs there. It is parsed the
  way `## Gate changes` is.
- A recorded entry is judged exactly as `--removed` and `--renamed` are
  now:
  - the checkout holds its commit;
  - the baseline does not contain it;
  - a counted pipeline run's commit contains it;
  - it is no CI change.

  A refused entry is listed with its reason, and its reference stays
  missing.
- Each OS's reference is recorded on its own, since a reference names its
  OS.
- As traced so far, the persisted record has one entry (`fbbaf691`'s).
  The full mapping decides how many there are. It is built now
  because Requirement 2 asks for it and later ordinary removals will add
  to it.
- The inventory correction stays in this item, not a separate one,
  because the first criterion cannot hold without it. This is Q2's
  default.
- The tooling and the retrospective entries can land as separate changes
  under this item, so the tooling need not wait on the approvals.

## Drafting Notes

- Raised on 2026-12-28 on the user's decision (option A in PP-1022's
  ledger notes: raise a new item rather than pass the 312 as arguments)
  for PP-1022's 312 unrelated missing references. The user left the
  choice between recording them and moving the baseline open.
- Revised on 2026-12-29 after the stress test and the first review. The
  trace showed most of the 312 are CI changes and one is an inventory
  misreading. The pass-back questions Q1 and Q2 are with the user.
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
- Related: PP-1014, PP-1015, PP-1022, PP-1027, PP-1029, PP-1049, PP-1051
