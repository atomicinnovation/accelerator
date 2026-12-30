---
type: "work-item"
id: "PP-1110"
external_id: "PP-1110"
aliases: ["draft-7eq3pp"]
title: "Read every lane's test layout in the changes-the-test-file rule"
date: "2026-12-29T22:12:50+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "bug"
priority: "medium"
parent: "work-item:PP-1014"
blocked_by: ["work-item:PP-1095"]
relates_to: ["work-item:PP-1049", "work-item:PP-1027", "work-item:PP-1051"]
tags: ["build-system", "ci", "measurement", "confidence"]
last_updated: "2026-12-30T02:18:06+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1110: Read every lane's test layout in the changes-the-test-file rule

**Kind**: Bug
**Status**: Done
**Priority**: Medium
**Author**: Toby Clemson

## Summary

PP-1095 added the "changes the test file" rule to `measure:check-coverage`:
an ordinary removal or rename recorded in the experiment ledger is accepted
only if its commit changes the file that held the test. The rule finds that
file from the test id, but it knows only two id layouts, pytest
(`path.py::test`) and the frontend's Vitest layout, and reads every other
lane as pytest. A correct record for a nextest or Playwright test is
therefore always refused, with a reason that names a file that does not
exist. This item teaches the rule the nextest, Playwright and libtest
layouts the repository's lanes use, gives every lane an explicit layout or an explicit
"unknown", guards that table against lanes added later, and makes the rule
refuse a lane whose layout it does not know with the reason "unknown test
layout".

## Context

- PP-1049 built `measure:check-coverage`, which judges each gate change
  against the PP-1014 baseline inventory.
- PP-1095 let the ledger record the ordinary commits that removed or renamed
  baseline references, and added the rule that such a record's commit must
  change the reference's test file
  (`NamedCommitRule.CHANGES_THE_TEST_FILE` in
  `tasks/shared/baseline_coverage/named_commits.py`).
- `test_file_of` looks the lane up in a table holding only
  `test:unit:frontend`; every other lane falls back to "pytest at the
  repository root".
- Today every record in the ledger is for a pytest test, so nothing is
  refused wrongly yet. On 2026-12-29 (UTC) the user decided to fix it now
  rather than wait for the first nextest or Playwright record.

## Requirements

Reproduction steps (shown with a fixture ledger record and fixture commit, since
no such record exists today):

1. Record in the experiment ledger an ordinary removal of the
   `test:unit:cli` baseline reference
   `accelerator config_command::core::context::tests::a_whitespace_only_body_trims_to_empty`,
   naming a commit that changes only
   `cli/launcher/src/config_command/core/context.rs`.
2. Run `measure:check-coverage`.

Expected: the record is accepted, because its commit changes the file that
held the test.

Actual: the record is rejected by "changes the test file" with the reason
"the recorded commit does not change accelerator
config_command::core::context::tests::a_whitespace_only_body_trims_to_empty,
the reference's test file; …", reading the whole nextest id as a path. The
same happens for a `test:e2e:visualiser` record such as
`[chromium] › e2e/cross-refs.spec.ts › <titles>`.

Terms: a *lane* here is a mise task leaf such as `test:unit:cli`, whatever
the OS (PP-1049's lanes are a leaf on one OS; the layout depends only on
the leaf). A *record* is an entry in the ledger's ordinary removals and
renames; the `--removed` and `--renamed` arguments are not held to this
rule today and stay that way.

Requirements:

1. The rule holds an explicit layout decision for every lane in
   `LANE_RUNNERS` (`tasks/shared/ci_timing/lanes.py`), the table of lanes
   whose CI logs the baseline inventory is read from. The baseline
   inventory's lanes are among them, and a lane added there can enter a
   later inventory. Each lane is given a layout or marked unknown:

   | Lanes | Layout | Test file |
   |---|---|---|
   | `test:unit:tasks`, `test:unit:vcs`, `test:unit:frontend-licenses`, `test:integration:dev`, `test:integration:entrypoint`, `test:integration:tasks`, `test:integration:release-guard`, `test:integration:skill-invocation`, `test:integration:eval-fixtures`, `test:integration:evals`, `test:integration:hooks`, `test:integration:research`, `test:integration:conformance`, `test:integration:deny`, `test:integration:pup` | pytest, as today | the id's text before its first `::`, from the repository root |
   | `test:unit:frontend` | Vitest, as today | the id's text before its first ` > `, under `cli/visualiser/frontend/` |
   | `test:unit:cli` | nextest | the files on the test's module path (Requirement 2) |
   | `test:e2e:visualiser`, `test:e2e:visualiser:docker` | Playwright | the id's second ` › ` field, under `cli/visualiser/frontend/` |
   | `test:unit:visualiser`, `test:integration:visualiser` (`cargo test`) | libtest | the file on the test's module path (Requirement 2) from the root file the id names, under `cli/visualiser/server/` |
   | `test:unit:design-automation`, `test:integration:design-automation` (TAP names with no file), `test:integration:fixture-size`, `test:integration:measure` (single checks) | unknown | none |

   At run time a lane absent from the table is treated as unknown; a test
   keeps the table's lanes equal to `LANE_RUNNERS`' lanes, so no declared
   lane is absent in practice.

2. A nextest id is `<binary> [<module path>::]<test>`; the module path
   may be empty, and then the test's files are the root files alone. The binary names a
   workspace crate by its package name, mapped to the crate's directory
   through the `cli/` workspace's member manifests, and a target in it,
   each with Cargo's default layout:

   | Binary | Root files | Module directory |
   |---|---|---|
   | `<crate>` (library) | `src/lib.rs` | `src/` |
   | `<crate>::bin/<name>` | `src/main.rs`, `src/bin/<name>.rs`, `src/bin/<name>/main.rs` | each root file's own directory |
   | `<crate>::<name>` (integration test) | `tests/<name>.rs`, `tests/<name>/main.rs` | each root file's own directory |

   As in Rust, a root file's modules sit in its own directory. The test's
   files are the root files and, for each module on the module path, the
   module's file `<dir>/<m1>/…/<mj>.rs` or `<dir>/<m1>/…/<mj>/mod.rs`,
   for each root file's directory `<dir>`. Only the modules of the target's
   own root file are searched: the last of its root files, in the table's
   order, that the tree of the record's commit's first parent holds, or all
   of them when it holds none. The test's file is the deepest of the files
   searched that the same tree holds, and the crate map is read from that
   parent's manifests. That file must also hold the test function's name,
   as a whole word; if it does not, the test's file cannot be located and
   the record is rejected by "changes the test file" with a reason saying
   so. Otherwise the record is accepted when its commit changes that file.
   A libtest id's file is held to the name in the same way. The candidates
   for
   `accelerator config_command::core::context::tests::<test>` (crate
   `accelerator` at `cli/launcher`) are, in full:
   `cli/launcher/src/lib.rs`,
   `cli/launcher/src/config_command.rs`,
   `cli/launcher/src/config_command/mod.rs`,
   `cli/launcher/src/config_command/core.rs`,
   `cli/launcher/src/config_command/core/mod.rs`,
   `cli/launcher/src/config_command/core/context.rs`,
   `cli/launcher/src/config_command/core/context/mod.rs`,
   `cli/launcher/src/config_command/core/context/tests.rs`,
   `cli/launcher/src/config_command/core/context/tests/mod.rs`.
3. A Playwright id is `[<project>] › <spec file> › <titles>`; the test file
   is `cli/visualiser/frontend/<spec file>`.
4. A rename record is judged against the file that held the baseline
   reference, as for removals today, not the replacement's file.
5. A record in a lane marked unknown, or absent from the table, is rejected
   by "changes the test file" with a reason containing "unknown test
   layout" and the lane, rather than naming a file.
6. A record whose id does not fit its lane's layout (a nextest id with no
   binary, a binary naming no workspace crate, a Playwright id with fewer
   than three ` › ` fields) is rejected by "changes the test file" with a
   reason containing "does not fit the <layout> layout" and the lane. For a
   binary naming no workspace crate, the reason adds that the commit may be
   later than the one that renamed or removed the crate.
7. A rejection for a lane with a known layout, an id that fits it and a
   test file that can be located names every file the rule would have
   accepted.
8. The description of the rule in `tasks/README.md` names each layout and
   the "unknown test layout" rejection.

## Acceptance Criteria

- [x] Given the reproduction's record, when its commit changes the file
      that held the test, the deepest of the nine files listed in
      Requirement 2 that its parent holds (tried with the test in
      `src/lib.rs`, in an intermediate `mod.rs`, and in the innermost
      module's file), then "changes the test file" accepts it.
- [x] Given the same record, when its commit changes only
      `cli/launcher/src/config_command/core/get.rs`, then the rule rejects
      it with a reason naming the file that held the test.
- [x] Given a `test:unit:cli`, `test:unit:visualiser` or
      `test:integration:visualiser` record whose commit was made after the
      module file that held the test was deleted, when that commit changes
      only `src/lib.rs`, which does not hold the test function's name, then
      the rule rejects it with a reason containing "cannot locate".
- [x] Given a record of `accelerator-work::bin/accelerator-work <m>::<test>`
      (crate at `cli/work-cli`), when its commit changes only
      `cli/work-cli/src/main.rs` or only `cli/work-cli/src/<m>.rs`, then
      the rule accepts it; when it changes only
      `cli/work-cli/src/lib.rs`, the rule rejects it.
- [x] Given a record of `accelerator-work::cli_show <test>` (an integration
      test), when its commit changes only `cli/work-cli/tests/cli_show.rs`,
      then the rule accepts it; when it changes only
      `cli/work-cli/tests/cli_list.rs`, the rule rejects it.
- [x] Given a removal or rename record of a `test:e2e:visualiser` or
      `test:e2e:visualiser:docker` reference, when its commit changes
      `cli/visualiser/frontend/<spec file>`, then the rule accepts it; when
      it does not, the rule rejects it naming that path.
- [x] Given a rename record of the `test:e2e:visualiser` reference
      `[chromium] › e2e/cross-refs.spec.ts › <title>` whose commit changes
      only `cli/visualiser/frontend/e2e/navigation.spec.ts`, the replacement's
      file, then the rule rejects it naming
      `cli/visualiser/frontend/e2e/cross-refs.spec.ts`.
- [x] Given a `test:unit:visualiser` or `test:integration:visualiser`
      record such as `src/lib.rs activity_feed::tests::<test>`, when its
      commit changes the file that held the test under
      `cli/visualiser/server/`, then the rule accepts it; when it does
      not, the rule rejects it naming that file.
- [x] PP-1095's existing tests of the rule for pytest and Vitest records
      pass with their expectations unchanged.
- [x] Given a record in `test:unit:design-automation`, or in a lane absent
      from the table, when the coverage check runs, then the record is
      rejected by "changes the test file" with a reason containing
      "unknown test layout" and the lane.
- [x] Given a `test:unit:cli` record with no binary (`a_test_with_no_binary`)
      or whose binary names no workspace crate (`no-such-crate a::b`), or a
      Playwright record with fewer than three ` › ` fields, then the rule
      rejects it with a reason containing "does not fit the nextest layout"
      or "does not fit the Playwright layout" and the lane.
- [x] The rule's table holds exactly Requirement 1's decisions, and given a
      lane in `LANE_RUNNERS` absent from the table, or a table lane absent
      from `LANE_RUNNERS`, a test fails naming that lane.
- [x] `tasks/README.md`'s description of the rule names the pytest,
      Vitest, nextest, Playwright and libtest layouts and the "unknown test
      layout" rejection.
- [x] `mise run` exits 0.

## Open Questions

None. The questions raised during planning are settled:

- 2026-12-29: the coordinator decided (Q1, option B) that a nextest id is
  matched to the exact test file in the record's commit's parent tree, and
  that the crate map comes from that parent, not the current checkout.
- 2026-12-29: the coordinator decided (Q4, option A) that, with Q1's
  answer, only a genuinely wrong crate name reaches "does not fit the
  nextest layout", so Requirement 6 and its criterion stay as worded.
- 2026-12-29: the coordinator decided (Q2) that the visualiser's
  `cargo test` lanes get a libtest layout; Requirement 1's table and the
  criteria say so.
- 2026-12-29: the coordinator decided (Q3) that the "unknown test layout"
  rejection tells the author to give the lane a test layout before
  recording its references.
- 2026-12-30: the coordinator decided (Q5, option B) that only the modules
  of the target's own root file are searched, so that a module file of
  another target cannot be taken for the test's; Requirement 2 says so.
- 2026-12-30: the coordinator decided that the file found must also hold
  the test function's name, so that a commit made after the test's file was
  deleted is not accepted; Requirement 2 says so.
- 2026-12-30: the coordinator decided that a crate missing from the parent
  tree still does not fit the nextest layout, and that the reason adds that
  the commit may be too late, since a correct crate name can reach this
  outcome too; Requirement 6 says so.

## Dependencies

- Blocked by: PP-1095's PR #370, which adds the rule. While it is unmerged,
  this work is stacked on its branch `pp-1095-baseline-references`.
- Blocks: none today. Any gate change that records an ordinary removal or
  rename of a nextest or Playwright reference needs this item first.
- Couples to: the baseline inventory's lane set (PP-1027's committed
  inventory, PP-1051's generator); `LANE_RUNNERS`, which reads the lanes'
  CI logs; the `cli/` workspace's crate names and target layout, read from
  its manifests when the check runs; and the Playwright spec root
  `cli/visualiser/frontend/`.
- Used by, without blocking: any later child of PP-1014 that removes or
  renames a `test:unit:cli` or Playwright test in an ordinary commit.

## Assumptions

- "The repository's lanes" means the lanes in `LANE_RUNNERS`; the PP-1014
  baseline inventory's lanes are among them.
- The deepest module-path file that the commit's parent holds is the file
  that held the test, bar `#[path]` modules and explicit target paths;
  research found it held the test function for all 8,850 nextest ids in
  the baseline inventory. Of the parent, only its path list, its `cli/`
  manifests and the file found are read, and that file only for the test
  function's name.

## Technical Notes

- `test_file_of` and `_TEST_FILE_LAYOUTS` in
  `tasks/shared/baseline_coverage/named_commits.py`.
- `LANE_RUNNERS` in `tasks/shared/ci_timing/lanes.py` maps each lane to the
  runner whose log the inventory read its ids from.
- Lane ids by lane are recorded in
  `meta/measurements/PP-1014-baseline-inventory/tests/`.
- Codebase research:
  `meta/research/codebase/2026-12-29-PP-1110-test-id-layouts-of-the-repositorys-lanes.md`.

## Drafting Notes

- Kind is bug: the rule wrongly refuses correct records, even though no
  record is affected today.
- Priority is medium: nothing needs it now, but the next nextest or
  Playwright record would be refused with a misleading reason.
- "Unknown test layout" is a rejection by the existing "changes the test
  file" rule, not a new rule, so the coverage report's rule names stay as
  PP-1095 left them.
- The visualiser's `cargo test` lanes were first marked unknown because
  the user's decision named nextest and Playwright; the coordinator's Q2
  decision gave them a libtest layout, since their ids carry the target's
  root file.

## References

- Related: PP-1095, PP-1049, PP-1027, PP-1051
- Source: `meta/work/PP-1095-account-for-the-baseline-references-ordinary-commits.md`
- Coverage check: `meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`
