---
type: "work-item"
id: "draft-0fgbcx"
title: "Build the CI experiment harness and ledger"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:draft-ydjsy4", "work-item:draft-6vrc83", "work-item:draft-6aywba", "work-item:draft-ry2x6v", "work-item:draft-8dr057", "work-item:draft-24edks", "work-item:draft-bqv8qn", "work-item:draft-d05re5", "work-item:draft-m7ehee", "work-item:draft-p2xpr8", "work-item:draft-rwj4sv", "work-item:draft-1ph14y", "work-item:draft-f0zbfj", "work-item:draft-a0jznn", "work-item:draft-512cjy", "work-item:draft-gye7sz", "work-item:draft-a0vaya", "work-item:draft-s07m7g", "work-item:draft-777g22", "work-item:draft-n51n2k", "work-item:draft-5s06ee", "work-item:draft-nep66z"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "experiments", "caching", "security"]
last_updated: "2026-12-17T09:08:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-0fgbcx: Build the CI experiment harness and ledger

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
  use the experiments' own key prefix within a 20 GB quota.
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

- Blocked by: The confirmed cache plan (epic open question); A writable
  Actions cache (organisation Actions budget).
- The release-secrets precondition is met: PR #301 merged and the release
  secrets live only in the main-only `publish` environment; one
  prerelease after the repository-level copies' deletion remains to
  confirm it.
- Blocks: draft-ydjsy4, draft-6vrc83, draft-6aywba, draft-ry2x6v,
  draft-8dr057, draft-24edks, draft-bqv8qn, draft-d05re5, draft-m7ehee,
  draft-p2xpr8, draft-rwj4sv, draft-1ph14y, draft-f0zbfj, draft-a0jznn,
  draft-512cjy, draft-gye7sz, draft-a0vaya, draft-s07m7g, draft-777g22,
  draft-n51n2k, draft-5s06ee, draft-nep66z

## Drafting Notes

Extracted from source documents without interactive enrichment.
Acceptance criteria, dependencies, and kind may need refinement before
promoting from `draft` to `ready`.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
