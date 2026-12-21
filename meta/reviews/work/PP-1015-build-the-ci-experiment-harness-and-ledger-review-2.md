---
type: "work-item-review"
id: "PP-1015-build-the-ci-experiment-harness-and-ledger-review-2"
title: "Work Item Review: Build the CI experiment harness and ledger"
date: "2026-12-20T17:26:19+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:PP-1015"
relates_to: ["work-item-review:PP-1015-build-the-ci-experiment-harness-and-ledger-review-1"]
work_item_id: "PP-1015"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["dependency", "testability", "clarity"]
review_number: 2
review_pass: 2
tags: ["build-system", "ci", "experiments"]
last_updated: "2026-12-20T17:26:19+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Build the CI experiment harness and ledger

**Verdict:** REVISE

This review follows the user's credentials decision of 2026-12-20: live runs
use the user's own `gh` login and SSH key, and the 1,000-requests-an-hour
limit counts only the harness's own requests. The item otherwise remained
strong. The update left the API budget's scope unclear and conflicting with
an assumption, and three testability gaps surfaced: a criterion that
contradicted the guard's publish rule, unbounded polling during macOS
alternation, and a cache-restore criterion that could pass vacuously.

### Cross-Cutting Themes

- **Scope of the API-request budget** (flagged by: clarity, dependency,
  testability) — counting only harness requests left it unclear whether the
  epic's budget is met, given that PP-1020's tool and the user share the login.

### Findings

#### Major

- 🟡 **Clarity**: The 1,000-requests-an-hour limit no longer clearly means the epic's budget
  **Location**: Requirements
- 🟡 **Dependency**: API-request budget ignores PP-1020's and the user's use of the shared login
  **Location**: Assumptions
- 🟡 **Testability**: "Every job in main.yml passes the guard" contradicts the publish-job rule
  **Location**: Acceptance Criteria
- 🟡 **Testability**: API-request limit is untested for the long-running macOS alternation
  **Location**: Acceptance Criteria
- 🟡 **Testability**: Cache-restore criterion can pass without testing anything
  **Location**: Acceptance Criteria

#### Minor

- 🔵 **Clarity**: "Without any risk to releases" conflicts with the credential risk
- 🔵 **Clarity**: "The harness" as actor hides which command produces and pushes attempts
- 🔵 **Clarity**: "The requests the push itself will make" is ambiguous given SSH pushes
- 🔵 **Clarity**: How the gate job counts towards the concurrency limits is unclear
- 🔵 **Dependency**: Unattended stage loops inherit a dependency on the user's personal credentials
- 🔵 **Dependency**: Deferred live cache-prefix check is handed to an unnamed child
- 🔵 **Dependency**: Confirming prerelease gates closure but has no owner
- 🔵 **Testability**: Concurrent harness invocations missing from the persisted-count criterion
- 🔵 **Testability**: Live pause-rule criterion does not say how to set up the pause state
- 🔵 **Testability**: Overlap and A/A criteria are exposed to external scheduling noise
- 🔵 **Testability**: Daily limits have no day-boundary test

#### Suggestions

- 🔵 **Clarity**: Loose referents in the post-closure exceptions and Context
- 🔵 **Dependency**: Partial unblocking of restore-only children not shown in Blocks
- 🔵 **Testability**: Quota boundary depends on the GB unit and on recency ties
- 🔵 **Testability**: The request-budget assumption conflicts with the item's boundary with PP-1020

### Strengths

- ✅ The credentials decision is recorded with its date and reasoning, and is reflected in Requirements and Assumptions.
- ✅ Guard, gate and quota boundaries are tested on fixtures and simulated states.
- ✅ The release-secrets precondition and the Actions-budget risk are stated precisely.

### Recommended Changes

1. Present the API limit as the epic's budget applied to experiment traffic, by the user's decision; keep the count in a shared, atomically updated record; count polling requests; and record the shared-login rate-limit risk.
2. Limit the produced-workflow criterion to jobs the harness can test, and have the harness refuse the rest.
3. Add an offline check that restore keys are equal, and give the live restore check a precondition.
4. Settle the minors: overlap preconditions, the live pause trigger, UTC midnight, bytes and tie-breaks, gate-job counting, named owners, and blocking by the prerelease.

## Per-Lens Results

### Dependency

**Summary**: Couplings are mapped well. The new credentials decision introduced a shared-login API-budget gap and a dependency on the user's credentials for unattended loops.

### Testability

**Summary**: Criteria are mostly concrete with boundaries; the gaps are the publish-job contradiction, polling outside the budget, and a vacuous restore check.

### Clarity

**Summary**: Terms are precise; the credentials change left the budget's meaning and the Summary's no-risk claim inconsistent.

## Re-Review (Pass 2) — 2026-12-20

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Clarity**: Meaning of the 1,000-an-hour limit — Resolved
- 🟡 **Dependency**: API budget vs shared login — Resolved
- 🟡 **Testability**: Every-job criterion vs publish rule — Resolved
- 🟡 **Testability**: Polling during macOS alternation — Resolved
- 🟡 **Testability**: Vacuous cache-restore criterion — Resolved
- 🔵 Minors and suggestions — Resolved, except the harness-as-actor clarity finding and partial unblocking in Blocks (partially resolved)

### New Issues Introduced
- 🟡 **Testability**: The overlap criterion's precondition conflicted with gate-job counting — fixed after this pass: the gate job adds nothing to a run's contribution, and a simulated case shows two runs at 2 admitted and a third refused
- 🔵 **Clarity**: Ambiguous "It" in the guard paragraph — fixed
- 🔵 **Testability**: Timeout and default-repetition criteria missing — fixed
- 🔵 **Dependency**: The live restore criterion needs `main` entries under current keys — fixed in the Actions-budget risk
- 🔵 **Clarity**: Which command produces the workflow — fixed (the push command)
- 🔵 **Testability**: Quota bound stated without a point in time — fixed

### Assessment
No critical findings. The single major from this pass is fixed, so the work
item stays ready.
