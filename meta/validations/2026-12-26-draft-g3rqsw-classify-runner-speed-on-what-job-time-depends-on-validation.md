---
type: "plan-validation"
id: "2026-12-26-draft-g3rqsw-classify-runner-speed-on-what-job-time-depends-on-validation"
title: "Validation Report: Classify Runner Speed on What Job Time Actually Depends On Implementation Plan"
date: "2026-12-26T19:35:34+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-26-draft-g3rqsw-classify-runner-speed-on-what-job-time-depends-on"
tags: ["build-system", "ci", "measurement", "speed-classes"]
last_updated: "2026-12-26T19:35:34+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Classify Runner Speed on What Job Time Actually Depends On Implementation Plan

### Implementation Status

✓ Phase 1: Promote, then evaluate the candidates offline - Implemented;
  promotion pending (D1)
✓ Phase 2A: Record the search in the ledger - Fully implemented
✓ Phase 3A: Point the README at the ledger entry - Fully implemented
✓ Phase 4A: Hand the search to a follow-up and close - Implemented, with
  the edge move replaced by the user's decision (D5)
– Path B (Phases 2B–6B): not taken, as no candidate qualifies

### Automated Verification Results

✓ Evaluation reproduced: the K0 block diffed first, then the whole output,
  both identical to the research document's expected output, with no
  request (`CopySource(root, writable=False)`, `offline=True`, transport
  `None`)
✓ Ledger entry carries the eight template labels once each, and K0–K7
  and G1–G3 each have a non-empty "fails" cell
✓ `mise run test:unit:tasks --filter experiment_ledger`: 28 passed (6
  seen failing first)
✓ `mise run build-system:check` and `mise run check` exit 0
✓ `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'`
  exits 0
✓ Bare `mise run` exits 0 (12393 tasks unit tests passed, 1 skipped; every
  lint, type, integration and e2e lane green)
✓ `tasks/README.md` gains only the four pointer lines and loses none;
  no other file under `tasks/` changes
✓ Calibration sha256 still
  `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`
✓ Every Decision Log anchor (D1–D5) appears on exactly one line of its
  file
✓ Frontmatter validates for the plan, this item, the follow-up, its
  review, PP-1014, PP-1065 and PP-1068
✗ Phase 1's draft-ID grep: every reference still names `draft-g3rqsw`,
  as promotion is pending (accepted deviation, D1). A sync on 2026-12-27
  promoted draft-g3rqsw to PP-1075 and draft-awnxed to PP-1076.

### Code Review Findings

#### Matches Plan:

- A "Classifying measure search" template and a "Classifying measure
  searches" section between the calibrations and the probe checks, with
  the intro naming the kind (planning decision 6)
- The entry records the calibration in force, the source runs, S1–S4 with
  planning decision 3's reading, the K0–G3 table, the outcome, a
  reproduction pinned to jj change `tppuxwxs` valid until about
  2027-03-24, and the follow-up
- The structure tests pin the new kind, section, opening paragraph and a
  "fails" cell in every candidate row
- Follow-up PP-1076 is a story under PP-1014, cites the ledger
  entry, names the re-fetch deadline, may change the probe, record or
  grouping, and relates to PP-1063 and PP-1022; reviewed to COMMENT over
  three passes
- This item is done; PP-1014 lists it and the follow-up; PP-1065 and
  PP-1068 name the follow-up as the item that may change the calibration

#### Deviations from Plan:

- Promotion pending (D1): `linear.token_cmd` timed out on every try
  (two for this item 60 s apart, then the follow-up's push dry-run and
  sync preview, and a final retry), so both items keep draft IDs, which
  resolve locally and which promotion rewrites
- The follow-up does not block PP-1022 and PP-1022 is not edited (D5,
  the user's decision of 2026-12-26); this item records that PP-1022's
  design note must state the classes cannot reliably judge differences
  under about 10% until the follow-up lands, against PP-1022's ~30%
  expected saving
- The README pointer closes the classifying part's paragraph rather than
  sitting mid-paragraph, so the README diff only adds lines (D4)
- The plan's design-time decisions were relabelled P1–P11 under
  "Planning Decisions", so the implementation Decision Log could be the
  plan's last section

#### Potential Issues:

- The README pointer, ledger heading and PP-1014 entries name draft IDs
  until a sync promotes them; the README's D4 anchor follows the rename
- The ledger's reproduction names a jj change that a rebase keeps but
  that must be replaced by its `main` commit after merge

### Manual Testing Required:

1. Linear, once the token command works:
  - [ ] `accelerator work sync --push-only --target draft-g3rqsw` and
        `--target draft-awnxed` (preview first), then sync PP-1014,
        PP-1065 and PP-1068
  - [ ] Check PP-1022 relates to both items and is blocked by neither
2. PP-1022's owning workspace:
  - [ ] Add the design note this item records

### Recommendations:

- Promote both drafts before merge if Linear recovers, and confirm the
  rewrite covers the README pointer and the ledger heading
- Replace the reproduction's jj change with its `main` commit after merge
