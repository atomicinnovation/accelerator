---
type: "work-item"
id: "PP-1015"
external_id: "PP-1015"
aliases: ["draft-0fgbcx"]
title: "Build the CI experiment harness and ledger"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1043", "work-item:PP-1022", "work-item:PP-1021", "work-item:PP-1041", "work-item:PP-1024", "work-item:PP-1017", "work-item:PP-1028", "work-item:PP-1030", "work-item:PP-1034", "work-item:PP-1038", "work-item:PP-1040", "work-item:PP-1016", "work-item:PP-1031", "work-item:PP-1025", "work-item:PP-1018", "work-item:PP-1032", "work-item:PP-1026", "work-item:PP-1042", "work-item:PP-1023", "work-item:PP-1035", "work-item:PP-1019", "work-item:PP-1036"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "experiments", "caching", "security"]
last_updated: "2026-12-17T09:24:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1015: Build the CI experiment harness and ledger

**Kind**: Story
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

A branch-only workflow on `ci-experiment/**` that runs only the jobs under test, with a repetitions matrix and paired arms from the same base commit, guarded so experiments cannot reach release secrets or pollute `main`'s caches; plus the experiment ledger under `meta/` that records every loop iteration.

## Context

Child of PP-1014, group "Tooling and preconditions". Research ranked-list
reference: research experiment harness. See the epic for the targets,
decision rule and
guardrails this item is judged by.

## Requirements

- Experiment caches restore from `main` but never write its entries; saves
  use the experiments' own key prefix within a 20 GB quota, as the
  confirmed cache plan sets out.
- Enforce the agent budget the user confirmed on the epic, including its
  off-peak rule: off-peak means no real run has been queued or in progress
  for the last 30 minutes.
- A test pins that no experiment workflow contains a release job, declares
  a secret-holding environment or references a release secret.
- A separate check pins the experiments' cache key prefix.
- The ledger records hypothesis, predicted saving, falsifier, run IDs,
  decision, measured saving and post-merge comparison.

## Acceptance Criteria

Skeleton; detailed criteria are left to `/refine-work-item`.

- [ ] The harness runs a chosen subset of jobs with repetitions from a
      `ci-experiment/**` branch.
- [ ] A test fails if any experiment workflow contains a release job,
      declares a secret-holding environment or references a release
      secret.
- [ ] A check fails if any experiment workflow saves a cache outside the
      experiments' own prefix.
- [ ] The experiment ledger exists under `meta/`.

## Open Questions

- Refinement (epic): the guard derives its secrets and environments from
  the real workflows, and each check is shown failing on a violating
  fixture.

## Dependencies

- Blocked by: A writable Actions cache. The user will raise the
  organisation's Actions budget when it is needed.
- The release-secrets precondition is met: PR #301 merged and the release
  secrets live only in the main-only `publish` environment; one
  prerelease after the repository-level copies' deletion remains to
  confirm it.
- Blocks: PP-1043, PP-1022, PP-1021, PP-1041,
  PP-1024, PP-1017, PP-1028, PP-1030, PP-1034,
  PP-1038, PP-1040, PP-1016, PP-1031, PP-1025,
  PP-1018, PP-1032, PP-1026, PP-1042, PP-1023,
  PP-1035, PP-1019, PP-1036

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
