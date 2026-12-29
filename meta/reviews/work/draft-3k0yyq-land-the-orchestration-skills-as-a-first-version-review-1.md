---
type: "work-item-review"
id: "draft-3k0yyq-land-the-orchestration-skills-as-a-first-version-review-1"
title: "Work Item Review: Land the Orchestration Skills as a First Version"
date: "2026-12-29T13:51:14+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:draft-3k0yyq"
work_item_id: "draft-3k0yyq"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-29T13:53:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Land the Orchestration Skills as a First Version

**Verdict:** REVISE

The item is well bounded: its out-of-scope list, its known limits and its
PP-1098 relationship are stated plainly, and every requirement has a matching
criterion. It fell short on six major findings: the compaction hook's
single-session behaviour had no criterion, the glossary and test criteria were
open-ended, PP-1101's obligations were only partly checked, the
`allowed-tools` criterion did not say which skill carries a rule, and the
merged prerequisites sat only in Context.

### Cross-Cutting Themes

- **Prerequisites and neighbours not recorded as dependencies** (flagged by:
  dependency, clarity, completeness) — PP-1097 and PP-1101 appeared only in
  Context, PP-1101's local status reads `ready`, and PP-1086, PP-1093 and the
  follow-ups were not linked.
- **Open-ended criteria** (flagged by: testability, clarity) — "and the
  like" in the glossary criterion, "every test passes" with no per-script
  floor, and a "design decision" search with no pattern.
- **Compaction hook wording** (flagged by: clarity, scope, testability) —
  the hook was listed twice, "gated" clashed with the gating hook, "shared"
  settings was ambiguous, and "offers to install it only on confirmation"
  was self-contradictory.

### Findings

#### Major

- 🟡 **Testability**: Compaction hook's coordinating-session-only behaviour has no criterion
  **Location**: Acceptance Criteria
  Only the file's existence was checked; a no-op hook would pass.
- 🟡 **Testability**: Glossary criterion is open-ended and circular
  **Location**: Acceptance Criteria
  "And the like" leaves the set of terms open.
- 🟡 **Testability**: "Every test passes" holds even with almost no tests
  **Location**: Acceptance Criteria
  No criterion required each script to have tests.
- 🟡 **Testability**: PP-1101 obligations only partly turned into checks
  **Location**: Context
  The ruff `target-version` constraint was not a criterion.
- 🟡 **Clarity**: "That skill's allowed-tools" is ambiguous for scripts called from another skill
  **Location**: Acceptance Criteria
  The rule belongs to the skill whose document gives the command.
- 🟡 **Dependency**: PP-1097 and PP-1101 prerequisites appear only in Context
  **Location**: Dependencies
  "Blocked by: none" did not record the merged prerequisites.

#### Minor

- 🔵 **Completeness**: Context does not say what problem the skills solve
- 🔵 **Completeness**: Design drafts and review guide not referenced
- 🔵 **Completeness**: `relates_to` leaves out related items
- 🔵 **Scope**: Tracker housekeeping folded into the acceptance criteria
- 🔵 **Dependency**: Follow-ups PP-1086 to PP-1094 not listed as consumers
- 🔵 **Dependency**: Overlap with PP-1086 and PP-1093 not captured
- 🔵 **Dependency**: External runtime couplings not named
- 🔵 **Dependency**: Coordination with PP-1098 not captured as an ordering constraint
- 🔵 **Testability**: Search criterion lacks a defined pattern
- 🔵 **Testability**: Allowed-tools coverage checked by inspection
- 🔵 **Testability**: Interview's install offer cannot be checked from the diff
- 🔵 **Clarity**: "Shared" vs "project" settings unclear
- 🔵 **Clarity**: "Offers to install it only on the user's confirmation" is self-contradictory
- 🔵 **Clarity**: "Gated compaction hook" clashes with "gating hook"
- 🔵 **Clarity**: Skill terms used before the glossary is introduced
- 🔵 **Clarity**: PP-1101 described as on `main` but its item is not done

#### Suggestions

- 🔵 **Scope**: Say why `create-decision-journal` belongs in the baseline
- 🔵 **Scope**: `compact_hook.py` appears in two requirements
- 🔵 **Scope**: No parent epic for the orchestration theme
- 🔵 **Completeness**: Reference documents and templates not listed
- 🔵 **Testability**: No presence check for named reference files
- 🔵 **Clarity**: Small mismatches between requirements and criteria
- 🔵 **Clarity**: "The follow-up work" has no named referent
- 🔵 **Dependency**: Trial should be blocked on this item too

### Strengths

- ✅ Every requirement names a concrete artefact, and the out-of-scope list
  matches the stated limits one for one.
- ✅ The PP-1098 relationship separates a soft coupling from a blocker.
- ✅ Most criteria are Given/When/Then checks with an exact command or file.
- ✅ The five skills are bundled for a stated reason: they call one
  another's scripts.

### Recommended Changes

1. **Name the hook's behaviour as a criterion** (addresses: compaction hook
   criterion, hook wording) — state what the tests show for the coordinating
   session and every other case, and describe the hook once.
2. **Close the open-ended criteria** (addresses: glossary, test floor,
   search patterns) — list the glossary terms, require a test module per
   script, and give the search patterns.
3. **Record the prerequisites and neighbours** (addresses: dependency
   findings) — list PP-1097 and PP-1101 as merged, PP-1098 as coordinating,
   PP-1086 to PP-1094 as consumers, the trial as blocked, and the external
   couplings.
4. **Say which skill carries a rule** (addresses: allowed-tools ambiguity).
5. **Move the trial out of the criteria** (addresses: tracker housekeeping)
   — link the trial draft through `blocks` instead.

## Per-Lens Results

### Clarity

**Summary**: Clear overall; the risks were the ambiguous "that skill",
the hook's settings wording, and terms used before the glossary.

### Completeness

**Summary**: Every section present; gaps were the problem statement, the
design references and the `relates_to` links.

### Dependency

**Summary**: PP-1098 well stated; prerequisites, consumers, overlaps and
external couplings missing.

### Scope

**Summary**: One coherent unit with explicit boundaries; tracker housekeeping
sat among the criteria.

### Testability

**Summary**: Mostly concrete checks; gaps in the hook's behaviour, the
glossary, the per-script test floor and the PP-1101 obligations.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-29T13:53:43+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Testability**: Compaction hook behaviour has no criterion — Resolved
- 🟡 **Testability**: Glossary criterion open-ended — Resolved (18 terms listed)
- 🟡 **Testability**: "Every test passes" with almost no tests — Resolved (a module per script)
- 🟡 **Testability**: PP-1101 obligations partly checked — Resolved (ruff criterion)
- 🟡 **Clarity**: "That skill's allowed-tools" ambiguous — Resolved
- 🟡 **Dependency**: Prerequisites only in Context — Resolved
- 🔵 Minor findings from pass 1 — Resolved, apart from the design notes living
  outside the repository, which is accepted

### New Issues Introduced

- 🔵 **Clarity**: Drafting note glossed an unused phrase — fixed
- 🔵 **Clarity**: "Claimed" versus "coordinates" — fixed (one term, defined)
- 🔵 **Scope**: Conventions only in the criteria — fixed (a requirement added)
- 🔵 **Testability**: "Ignored" input had no observable outcome — fixed
- 🔵 **Testability**: The local settings check could pass vacuously — fixed
- 🔵 **Dependency**: Claude Code version not named — fixed (the v2.1.144 floor)
- 🔵 **Dependency**: PP-1098 not in `relates_to` — not linkable: it has no
  file on `main`, so the link would dangle; named in References instead
- 🔵 **Testability**: Behaviour of five scripts only covered by their tests —
  accepted for a first version; the trial (draft-b5rn2k) exercises them
- 🔵 **Scope**: Kind story versus task — kept as story

### Assessment

No major findings remain. The item is ready for implementation.
