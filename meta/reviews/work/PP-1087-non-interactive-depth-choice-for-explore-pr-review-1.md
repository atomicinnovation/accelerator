---
type: "work-item-review"
id: "PP-1087-non-interactive-depth-choice-for-explore-pr-review-1"
title: "Work Item Review: Non-Interactive Depth Choice for explore-pr"
date: "2026-12-30T02:33:21+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1087"
work_item_id: "PP-1087"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-30T02:36:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Non-Interactive Depth Choice for explore-pr

**Verdict:** REVISE

The item describes one small, coherent change, and its three criteria are
observable. Its boundary is not settled: the Summary promises a page built
"without a prompt" while the Requirements remove one of four questions, a
`land-pr` change appears only in the size line, and `standard` and the
no-argument case have no criterion.

### Cross-Cutting Themes

- **The Summary promises more than the Requirements deliver** (flagged by:
  clarity, completeness, dependency, scope, testability) — only the depth
  question goes away; goal, views and delivery stay an open question.
- **`land-pr` appears only in the size line** (flagged by: all five lenses) —
  no requirement or criterion says what changes there.
- **Rejection of a bad value is under-specified** (flagged by: clarity,
  completeness, scope, testability) — it is absent from the Requirements, and
  a missing value cannot be named in the message.

### Findings

#### Major

- 🟡 **Clarity, Completeness, Scope, Testability**: The depth-only scope does
  not deliver the prompt-free outcome in the Summary
  **Location**: Summary, Open Questions, Acceptance Criteria
  Every criterion could pass while a coordinator still meets three other
  questions. Settle the open question and make the Summary match.
- 🟡 **Completeness** (minor from the other four lenses): The `land-pr` change
  appears only in the size estimate
  **Location**: Requirements, Technical Notes
  An implementer would omit it or have to ask what it should contain.
- 🟡 **Clarity** (minor from testability): "Each followed by a
  tests-and-records pass" has more than one reading
  **Location**: Acceptance Criteria
  The expected number of subagents differs between readings.
- 🟡 **Testability**: `--depth standard` has no success criterion
  **Location**: Acceptance Criteria
  One of the three supported values could be handled wrongly unnoticed.
- 🟡 **Testability**: "Behaviour is unchanged" without the argument has no
  defined check
  **Location**: Requirements
  The behaviours to compare are not named.

#### Minor

- 🔵 **Clarity, Testability**: The rejection message must name a value that may
  not exist
  **Location**: Acceptance Criteria
  A bare `--depth` has nothing to name.
- 🔵 **Completeness, Scope**: Rejection of an invalid depth is missing from the
  Requirements
  **Location**: Requirements
  The behaviour first appears at acceptance.
- 🔵 **Clarity**: Unclear whether "the argument" includes depth given as free
  text
  **Location**: Requirements
  The item does not say whether free text still counts, or which source wins.
- 🔵 **Testability**: Depth effects on views and chapters are not checked
  **Location**: Acceptance Criteria
  The criteria check only the passes and the recorded value.
- 🔵 **Completeness**: Context omits why a coordinator needs a prompt-free run
  **Location**: Context
  The reason is only in a file outside the repository.

#### Suggestions

- 🔵 **Clarity**: "Coordinator" is not defined
  **Location**: Summary
  A reader could take the coordinator for a person.
- 🔵 **Testability**: The `argument-hint` requirement has no criterion
  **Location**: Acceptance Criteria
  The argument could work and stay undiscoverable.
- 🔵 **Dependency**: The related decision-involvement item is not
  cross-referenced
  **Location**: Dependencies
  Both items could define ways to suppress the same question.

### Strengths

- ✅ One purpose, small enough for one person to deliver and roll back.
- ✅ The three depth values are named identically throughout.
- ✅ The criteria name an exact invocation and an observable outcome.
- ✅ The Technical Notes give the line limit, the places depth acts, the test
  and eval locations and a precedent for the argument form.
- ✅ "Blocked by: none" is credible.

### Recommended Changes

1. **Settle the scope** (addresses: prompt-free outcome) Narrow the Summary to
   the depth question, and say how the other questions are answered in a
   delegated run.
2. **State the `land-pr` change** (addresses: `land-pr` only in the size line)
   Add a requirement and a criterion.
3. **Complete the criteria** (addresses: `standard`, unchanged behaviour,
   views and chapters, pass counts, `argument-hint`) Cover each depth by the
   skill's own depth table, and name the behaviours that stay.
4. **Specify rejection and precedence** (addresses: missing value, free text)
   Separate a missing value from an unknown one, and say that the flag wins
   over free text.
5. **Explain the coordinator** (addresses: Context, "coordinator", the related
   item) Define it in Context and cross-reference the related items.

## Per-Lens Results

### Clarity

**Summary**: Mostly precise, with an internal contradiction between the
Summary and the Requirements, and one criterion with two readings.

**Strengths**:

- The depth values are named identically throughout.
- Criteria name the skill as the actor and state observable outcomes.
- The Assumptions resolve the source's differing term.
- Context quotes the current `argument-hint` and instruction.

**Findings**:

- 🟡 **major** (high), Summary: "Without a prompt" contradicts the depth-only
  requirements. Decide the open question, then make the Summary match.
- 🟡 **major** (medium), Acceptance Criteria: "Each followed by a
  tests-and-records pass" has more than one reading. State how many such
  passes a deep run has and which passes they follow.
- 🔵 **minor** (high), Acceptance Criteria: the error message must name a
  rejected value that may not exist. Separate missing from unrecognised.
- 🔵 **minor** (medium), Requirements: unclear whether "the argument" includes
  free text. Name the flag, and state which source wins.
- 🔵 **minor** (high), Technical Notes: `land-pr` appears only in the size
  note. State what changes there or remove it.
- 🔵 **suggestion** (medium), Summary: "coordinator" is not defined.

### Completeness

**Summary**: Every expected section is present. The gaps are the `land-pr`
change, the open question and the missing motivation.

**Strengths**:

- The Summary gives action, beneficiary and benefit in one sentence.
- Three specific criteria with observable outcomes.
- The Technical Notes give a concrete starting point.
- The frontmatter is intact, and dependencies are recorded as none.

**Findings**:

- 🟡 **major** (high), Requirements: the `land-pr` change appears only in the
  size estimate. Add a requirement and criterion, or remove it.
- 🟡 **major** (medium), Open Questions: the open question decides whether the
  stated outcome is delivered. Resolve it before `ready`.
- 🔵 **minor** (medium), Context: omits why a coordinator needs a prompt-free
  run. Add one or two sentences.
- 🔵 **minor** (high), Requirements: rejection of an invalid depth, and the
  `--depth` form, are given only in the criteria.

### Dependency

**Summary**: No upstream blocker is implied. The downstream side is thinner.

**Strengths**:

- Both directions are stated, and nothing contradicts "Blocked by: none".
- The Technical Notes surface the 363-line limit and the build-time check.
- The coordinator is named as the consumer.

**Findings**:

- 🔵 **minor** (high), Dependencies: the coupling to `land-pr` appears only in
  the size note. State how the two skills relate.
- 🔵 **minor** (medium), Open Questions: the prompt-free outcome depends on
  work that is not tracked.
- 🔵 **suggestion** (low), Dependencies: the decision-involvement item is not
  cross-referenced. Say that neither blocks the other.

### Scope

**Summary**: One coherent, small change whose outer boundary is not settled.

**Strengths**:

- All requirements serve a single purpose.
- The work stays in skill documents and their tests.
- "Unchanged without the argument" bounds the change.
- One improvement is taken from a nine-item source list.

**Findings**:

- 🟡 **major** (medium), Open Questions: the depth-only scope does not deliver
  the prompt-free outcome. Decide it, and record what is out of scope.
- 🔵 **minor** (high), Technical Notes: `land-pr` edits appear only in the size
  estimate.
- 🔵 **minor** (high), Requirements: invalid-value handling is in the criteria
  but not the Requirements.

### Testability

**Summary**: Well-formed criteria with observable outcomes; coverage is the
weak point.

**Strengths**:

- The quick and deep criteria name an invocation and observable outcomes.
- The rejection criterion has a closed set of values and a clear stop.
- The deep criterion bounds the reading passes numerically.
- The Technical Notes give a practical route for checking.

**Findings**:

- 🟡 **major** (high), Acceptance Criteria: no criterion verifies the
  prompt-free outcome in the Summary.
- 🟡 **major** (high), Acceptance Criteria: `--depth standard` has no success
  criterion.
- 🟡 **major** (high), Requirements: "behaviour is unchanged" has no defined
  check. Name the depth question and the free-text case.
- 🔵 **minor** (high), Acceptance Criteria: the rejection message is undefined
  for a missing value.
- 🔵 **minor** (medium), Acceptance Criteria: the number of deep
  tests-and-records passes can be read two ways.
- 🔵 **minor** (high), Acceptance Criteria: effects on views and chapters are
  not checked.
- 🔵 **minor** (high), Technical Notes: the `land-pr` edit has no requirement
  or criterion.
- 🔵 **suggestion** (high), Acceptance Criteria: the `argument-hint`
  requirement has no criterion.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-30T02:35:18+00:00

**Verdict:** COMMENT

All five lenses ran again. One major finding remains, below the threshold of
two.

### Previously Identified Issues

- ✅ **Clarity, Completeness, Scope, Testability**: The depth-only scope does
  not deliver the prompt-free outcome — Resolved
- ✅ **All lenses**: The `land-pr` change appears only in the size line —
  Resolved
- ✅ **Clarity, Testability**: Two readings of the tests-and-records passes —
  Resolved
- ✅ **Testability**: `--depth standard` has no criterion — Resolved
- ✅ **Testability**: "Behaviour is unchanged" has no check — Resolved
- ✅ **Clarity, Completeness, Scope, Testability**: Rejection of a missing or
  unknown value — Resolved
- ✅ **Clarity**: Free text and precedence — Resolved
- ✅ **Testability**: Views, chapters and `argument-hint` not checked —
  Resolved
- ✅ **Clarity, Completeness**: The coordinator and the need for the change —
  Resolved
- 🔵 **Dependency**: The decision-involvement item is not cross-referenced —
  Partially resolved: PP-1092 is named, but its scope is misdescribed

### New Issues Introduced

- 🟡 **Testability**: The existing-workspace criterion does not check the depth
  the run uses — a run could print the right message and still work at the
  `--depth` value
- 🔵 **Clarity, Completeness, Testability**: It is unclear whether `land-pr`'s
  mapping from change to depth exists or must be written, and its other
  answers are not listed
- 🔵 **Clarity, Testability**: Several depth criteria omit the no-workspace
  precondition, which conflicts with the recorded-depth rule
- 🔵 **Dependency**: PP-1092 covers only skills under `skills/`, so it does not
  cover `explore-pr`
- 🔵 **Dependency**: PP-1098, which removes the permission prompts an unattended
  run meets, is not named
- 🔵 **Clarity, Completeness, Scope**: Two choices are written as settled but
  await the user
- 🔵 **Clarity**: Context does not say how `land-pr` hands over its answers
- 🔵 **Clarity, Testability**: `explore-pr`'s terms, and the questions asked at
  each depth, are not explained
- 🔵 **Scope**: The Summary omits the `land-pr` change
- 🔵 **Scope**: Two criteria restate each depth's behaviour, and full runs cost
  more than the size suggests
- 🔵 **Testability**: The eval cases must exist but need not pass
- 🔵 **Completeness, Dependency**: The frontmatter has no `relates_to` and an old
  `last_updated`
- 🔵 **Clarity**: "Missing value" is ambiguous when focus text follows
  `--depth`
- 🔵 **Clarity**: "Review deck step" is not linked to the review page

### Assessment

The item is acceptable as it stands. The findings are cheap to address and are
fixed before it moves on; the two choices for the user stay as stated defaults.

## Re-Review (Pass 3) — 2026-12-30T02:36:43+00:00

**Verdict:** COMMENT

Clarity and testability ran again, since the second round of fixes changed
mostly wording and criteria. Completeness, dependency and scope did not.

### Previously Identified Issues

- ✅ **Testability**: The existing-workspace criterion does not check the depth
  the run uses — Resolved
- ✅ **Clarity, Testability**: `land-pr`'s mapping and its other answers —
  Resolved
- ✅ **Clarity, Testability**: The no-workspace precondition — Resolved
- ✅ **Clarity, Testability**: `explore-pr`'s terms and the questions at each
  depth — Resolved
- ✅ **Clarity**: How `land-pr` hands over its answers — Resolved
- ✅ **Clarity**: The two choices awaiting the user — Resolved as stated
  defaults
- ✅ **Clarity**: "Missing value" beside focus text, and "review deck step" —
  Resolved
- 🔵 **Testability**: The eval cases need not pass — Partially resolved: they
  must pass, but no record is named

### New Issues Introduced

- 🟡 **Testability** (minor from clarity): The early-stop rule cuts off evidence
  the standard and deep criterion needs — tests-and-records passes and custom
  views come after the permitted stop
- 🔵 **Testability**: The contradicted-recommendation criterion has no fixed
  input
- 🔵 **Testability**: No criterion covers `--depth` with an optional focus
- 🔵 **Clarity, Testability**: A workspace with no recorded depth is left to
  inference
- 🔵 **Clarity**: `land-pr`'s categories overlap for a small but risky change
- 🔵 **Clarity**: The `--depth=<value>` form is not covered
- 🔵 **Testability**: The `land-pr` criterion checks wording, not the invocation

### Assessment

The item is ready to plan. All but one of the new findings are fixed after this
pass. The overlap in `land-pr`'s categories is left alone: it is that skill's
existing rule, which this item does not change.
