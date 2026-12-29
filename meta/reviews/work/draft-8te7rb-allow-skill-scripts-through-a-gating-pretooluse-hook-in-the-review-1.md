---
type: "work-item-review"
id: "draft-8te7rb-allow-skill-scripts-through-a-gating-pretooluse-hook-in-the-review-1"
title: "Work Item Review: Allow Skill Scripts Through a Gating PreToolUse Hook in the Project Settings"
date: "2026-12-28T23:42:13+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:draft-8te7rb"
work_item_id: "draft-8te7rb"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 4
tags: []
last_updated: "2026-12-29T00:21:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Allow Skill Scripts Through a Gating PreToolUse Hook in the Project Settings

**Verdict:** REVISE

This review ran in delegated mode: the user was not present, so findings were
addressed without discussion.

The story is coherent and right-sized. Its requirements are precise about the
payload, the refused characters, the allowed shapes and the silent cases, and
the stress test backed its assumptions with evidence. The verdict is REVISE
because the acceptance criteria do not yet check several things:

- the full set of allowed shapes;
- the Python 3.9 floor;
- a defined timing method;
- an explicit list of malformed and hostile cases.

The probe set-up language is also undefined. The Claude Code behaviours the
gate depends on are not recorded as a dependency.

### Cross-Cutting Themes

- **Probe set-up and evidence** (flagged by: clarity, testability) — These are
  undefined: the probe project, the marker, the fixture skill, which criteria
  are probes, and the permission mode for each probe. The control does not
  cover the subagent probe. The deny and ask probes cannot tell an override
  from a silent gate.
- **What carries over to draft-hc80jz** (flagged by: scope, dependency,
  completeness) — It is not stated whether the follow-up reuses the
  specification, the tests or the code.
- **Frontmatter links** (flagged by: completeness, dependency) — PP-129 is
  missing from `relates_to`, and PP-1097 appears in no link field.
- **How the gate receives its root, and where the file lives** (flagged by:
  clarity, completeness).

### Findings

#### Major

- 🟡 **Testability**: Allowed shapes beyond python3/node under scripts/ have
  no criterion
  **Location**: Acceptance Criteria
  The direct form, the `bin/` and `tools/` folders, the draw-* `..` path and
  a quoted path with a space are never confirmed as allowed.
- 🟡 **Testability**: Tests criteria depend on "the test suite" for their own
  scope
  **Location**: Acceptance Criteria
  The malformed and hostile cases in Requirements 4 and 7 are not tied to any
  criterion.
- 🟡 **Testability**: Python 3.9 floor and stdlib-only constraint have no
  criterion
  **Location**: Requirements
  The tests run under mise's Python 3.14, so syntax newer than 3.9 would pass.
- 🟡 **Testability**: Speed criterion has no defined measurement method or
  environment
  **Location**: Acceptance Criteria
  It does not say which interpreter is used, whether each call is a fresh
  process, how warm-up runs are handled, or where the result is recorded.
- 🟡 **Dependency**: Claude Code version-specific behaviour is a load-bearing
  external dependency that Dependencies does not record
  **Location**: Dependencies
  The gate relies on the acceptEdits protection, on hooks firing in untrusted
  `-p` workspaces, on `CLAUDE_PROJECT_DIR`, and on deny and ask precedence.
  All of these were verified on 2.1.341 only.
- 🟡 **Clarity**: Probe set-up terms are undefined, and the preamble
  contradicts the acceptEdits criterion
  **Location**: Acceptance Criteria
  "Probe project", "marker" and "the same setup" are never defined, and the
  preamble fixes default mode while one probe uses `acceptEdits`.

#### Minor

- 🔵 **Completeness**: Frontmatter omits the blocked-by relationship and
  PP-129 (Frontmatter)
- 🔵 **Completeness**: Related items PP-917, PP-1010 and PP-129 are not
  explained (References)
- 🔵 **Completeness**: Requirements 1 and 5 and the direct form have no
  criterion (Acceptance Criteria)
- 🔵 **Dependency**: Merge ordering with PP-1097 is ambiguous (Dependencies)
- 🔵 **Dependency**: The artefact handed to draft-hc80jz is not identified
  (Dependencies)
- 🔵 **Dependency**: The probes need an authenticated Claude Code and the
  model service (Acceptance Criteria)
- 🔵 **Testability**: Hostile probes can give an unclear result when the
  model declines (Acceptance Criteria)
- 🔵 **Testability**: The deny and ask probes do not show that the gate
  allowed the call (Acceptance Criteria)
- 🔵 **Testability**: The probe fixture and control coverage are
  underspecified (Acceptance Criteria)
- 🔵 **Testability**: The contributor-rule criterion leaves the search method
  and location open (Acceptance Criteria)
- 🔵 **Clarity**: The control criterion points forward to a probe not yet
  introduced (Acceptance Criteria)
- 🔵 **Clarity**: It is unclear how the gate receives its skills root
  (Requirements)
- 🔵 **Clarity**: The hostile-command criterion does not say who refuses the
  commands (Acceptance Criteria)
- 🔵 **Clarity**: "Any other spelling" conflicts with the quote-concatenation
  assumption (Requirements)
- 🔵 **Clarity**: "An unreadable file" has no clear referent (Requirements)
- 🔵 **Clarity**: Three different names are used for where the contributor
  rule is recorded (Requirements)
- 🔵 **Scope**: The contributor rule and the script audit sit alongside the
  gate (Requirements)

#### Suggestions

- 🔵 **Scope**: The acceptEdits probe guards platform behaviour, not the gate
  (Acceptance Criteria)
- 🔵 **Scope**: It is unclear what the plugin follow-up reuses (Dependencies)
- 🔵 **Dependency**: PP-129 is missing from `relates_to` (Frontmatter)
- 🔵 **Completeness**: The gate file's location is given only as a
  "possible" command (Requirements)
- 🔵 **Clarity**: "The gate covers the same scripts after that turn"
  misstates the coverage (Context)
- 🔵 **Clarity**: The verb "write" is ambiguous in the draw-* note, and the
  jargon is unexplained (Technical Notes)

### Strengths

- ✅ The Summary, Requirements and Acceptance Criteria describe one unit of
  work, and the Out of scope list is explicit.
- ✅ Requirement 3 lists every refused character and says the checks run
  before any path is resolved.
- ✅ The markers are ground truth and a no-gate control exists, so a false
  pass is ruled out.
- ✅ The Assumptions are sourced from probes, docs and code.
- ✅ The deny, ask and acceptEdits probes test the security assumptions
  rather than taking them on trust.

### Recommended Changes

1. **Restructure the Acceptance Criteria into unit-test criteria and
   probe criteria** (addresses: allowed shapes, test-suite scope, 3.9 floor,
   speed method, probe set-up, control coverage, deny/ask evidence, hostile
   declines, contributor-rule search)
   - Name the positive and negative cases.
   - Pin the timing procedure.
   - Define the probe fixture and the mode for each probe.
   - Add a gate decision log, used only for the probes.
2. **Record Claude Code as an external dependency, with the behaviours the
   gate relies on** (addresses: Claude Code dependency, probe credentials)
3. **State the merge ordering with PP-1097 and the artefact handed to
   draft-hc80jz** (addresses: merge ordering, hand-off, follow-up reuse)
4. **Name the gate file and say how it receives its root. Tighten the
   referents in Requirements 2, 4 and 8.** (addresses: root, file location,
   interpreter spelling, unreadable file, rule location)
5. **Fix the frontmatter and References links** (addresses: frontmatter
   links, unexplained related items)

## Per-Lens Results

### Clarity

**Summary**: The item is mostly clear. The gaps are the undefined probe
set-up terms and the preamble's mode, which contradicts the acceptEdits
criterion. Smaller gaps are how the gate receives its root, who refuses the
hostile commands, and some referents in Requirements 2, 4 and 8 and in the
Technical Notes.

**Findings**: one major and eight minor or suggestion findings, as listed
above.

### Completeness

**Summary**: The item is thoroughly populated. Its gaps are the frontmatter
links, the unexplained related items, three requirements with no matching
criterion, and the gate file's location.

**Findings**: three minor findings and one suggestion, as listed above.

### Dependency

**Summary**: The internal couplings are named. The main gap is that the
Claude Code behaviour the gate relies on, verified only on 2.1.341, is not
recorded. Smaller gaps are the PP-1097 ordering, the hand-off to the
follow-up, the probe credentials and PP-129.

**Findings**: one major, three minor and one suggestion, as listed above.

### Scope

**Summary**: The story is coherent and right-sized, with clear boundaries.
The small signals are the contributor-rule audit, the platform-guard probe,
and the unclear reuse by the follow-up.

**Findings**: one minor and two suggestions, as listed above.

### Testability

**Summary**: The item is mostly testable, with markers as ground truth and a
control run. The gaps are the allowed-shape coverage, criteria that take
their scope from the suite, the 3.9 floor, the timing method, hostile
declines, deny and ask evidence, the fixture definition, and the search
method.

**Findings**: four major and four minor, as listed above.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-28T23:45:40+00:00

**Verdict:** COMMENT

### Previously Identified Issues

All 29 pass-1 findings are resolved, except two that are partially resolved:

- 🔵 **Completeness**: Requirements 1 and 5 had no criterion. Partially
  resolved in pass 2, then fully fixed: the settings criterion now checks the
  `python3 -I` command with no further arguments.
- 🔵 **Scope**: The acceptEdits probe guards platform behaviour. Partially
  resolved in pass 2, then fixed: it is now a check at delivery only, and
  re-running it after an upgrade is recorded as good practice.

### New Issues Introduced

These minor findings were all fixed after pass 2:

- 🔵 **Testability**: Resolving the skills root had no positive case. Added a
  case where `CLAUDE_PROJECT_DIR` is reached through a symlink.
- 🔵 **Testability**: Two silent-path inputs had no reliable set-up. Named
  triggers were added, with a root skip.
- 🔵 **Testability**: The no-gate control could pass when the model never
  attempted the call. It now needs evidence of the attempt, and the
  inconclusive rule applies.
- 🔵 **Testability**: The stdlib-only check depended on installed packages.
  The lane now runs `python3 -I -S`.
- 🔵 **Dependency**: The Python 3.9 interpreter was not listed as a
  dependency. It is now recorded under Toolchain.
- 🔵 **Clarity**: The probe placeholders were inconsistent. `<probe>`,
  `<project>` and `<root>` are now defined.
- 🔵 **Clarity**: "Each malformed input" included something that is not an
  input. The cases are now named.
- 🔵 **Completeness**: `last_updated` had not changed. It is now updated.

### Assessment

No critical or major findings remain, and the item is acceptable as
written. It stays `draft` only because Open Question Q1 is passed back to
the user and is blocking. Q1 asks whether gated script arguments may name
paths inside `.claude/`.

## Re-Review (Pass 3) — 2026-12-29T00:21:00+00:00

**Verdict:** REVISE

The user decided Q1 on 2026-12-29: option C, plus option B's rule. The item
now carries the argument check. This pass reviewed that change.

### New Issues Introduced

- 🟡 **Testability**: The chain's control run wrote the `hostile` marker
  that the criterion forbids.
- 🟡 **Clarity**: The gate cannot enforce "never write under `.claude/`",
  and the existing scripts' write sites were not checked.
- 🟡 **Dependency**: The item assumed, without saying so, that the payload's
  `cwd` matches the Bash tool's working directory, and nothing checked it.
- 🔵 **Scope**: Skills that pass `.claude/` paths as arguments were not
  considered.
- 🔵 **Clarity**: How `realpath` treats a path that does not exist was not
  stated.
- 🔵 **Clarity**: It was unclear which words containing `=` have their
  value checked.
- 🔵 **Testability**: The missing-`cwd` case had no positive counterpart.

## Re-Review (Pass 4) — 2026-12-29T00:21:00+00:00

**Verdict:** COMMENT

### Previously Identified Issues

All seven pass-3 findings are resolved:

- The chain control is now a separate criterion with its own label.
- Requirement 8 says the check supports the rule but does not enforce it,
  and a criterion lists the scripts' write sites.
- The `cwd` assumption is stated, a `cd` probe checks it, and there is a
  fallback that fails closed.
- The search of the skill bodies is recorded.
- Resolution no longer requires the path to exist, and the rule for `=` is
  explicit.
- The gate stays silent whenever `cwd` is missing.

### New Issues Introduced

These three minor findings were fixed after pass 4:

- 🔵 **Clarity**: The assumption about a `cwd` inside `.claude/` was
  overstated. It is now reworded.
- 🔵 **Dependency**: The fallback for a failed `cwd` probe was tied to the
  wrong phase. The probe now runs first, during implementation.
- 🔵 **Clarity**: The scope of the inconclusive-after-retry rule was
  unclear. It is now in the probes' introduction, with its probes named.

### Assessment

No critical or major findings remain, and no question is still open. The
item is ready.
