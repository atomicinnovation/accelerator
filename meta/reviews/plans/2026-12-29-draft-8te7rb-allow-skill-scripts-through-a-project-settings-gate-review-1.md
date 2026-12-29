---
type: "plan-review"
id: "2026-12-29-draft-8te7rb-allow-skill-scripts-through-a-project-settings-gate-review-1"
title: "Plan Review: Allow Skill Scripts Through a Project-Settings PreToolUse Gate Implementation Plan"
date: "2026-12-29T00:40:41+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-29-draft-8te7rb-allow-skill-scripts-through-a-project-settings-gate"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "security", "standards", "portability"]
review_number: 1
review_pass: 3
tags: ["permissions", "skills", "hooks", "security"]
last_updated: "2026-12-29T01:20:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Allow Skill Scripts Through a Project-Settings PreToolUse Gate Implementation Plan

**Verdict:** REVISE

The plan's contract is sound and narrow. The gate is a pure decision
function behind a process boundary, refusal is silence, plain-command
checks run before any path is resolved, and tests drive the gate as a
subprocess under both interpreters. One flaw in the argument check
undermines the security the check exists for. "Inside `.claude/`" is decided
by comparing realpath strings by prefix, and on macOS case, firmlinks and
Unicode spellings defeat that comparison. Several smaller gaps follow from
the same silent-by-default design: tests can pass vacuously, the
fallback's value set is not fully specified, the import lists are
inconsistent, and pathlib-lint conflicts are unplanned.

### Cross-Cutting Themes

- **String-prefix containment is not identity** (flagged by: security,
  correctness, portability). On macOS's case-insensitive APFS,
  `--out=<project>/.CLAUDE/skills/s/scripts/planted.py` writes into the real
  `.claude/` but passes the check, and `export_trees.py` makes this a
  concrete plant-then-run chain. Firmlink and NFD spellings slip through the
  same way. A nested workspace's `.claude/` and a skills root symlinked
  outside `.claude/` are also unprotected.
- **Silence hides defects** (flagged by: code-quality, test-coverage,
  correctness). The catch-all and the default-silent design let a refusal
  test pass because of a crash or a broken fixture. Silent cases need
  paired allowed baselines, and the expected malformed shapes need explicit
  guards.
- **The 3.9 interpreter download** (flagged by: architecture, code-quality,
  test-coverage, portability). An unpinned request and an uncached download
  make a lane that was network-free depend on the network. The request
  should be pinned, the version asserted, the remedy named, and the
  dependency documented.
- **Inconsistent interface details** (flagged by: code-quality, standards,
  correctness). The import lists disagree across phases, `re` is missing,
  and `allow_decision` has three signatures.

### Tradeoff Analysis

- **Security vs Usability**: adding a `.claude`-component refusal and
  identity-based containment refuses more argument shapes. No current skill
  body passes any of them, so the tradeoff costs nothing today. Adopt both.
- **Requirement 4 vs visibility of defects**: one reviewer suggests writing
  a stderr diagnostic from the catch-all, but Requirement 4 says the gate
  "prints nothing". Keep the gate fully silent. Rely on explicit guards
  instead, plus one test, a NUL in `cwd`, that drives the catch-all.

### Findings

#### Critical

- 🔴 **Security / Correctness / Portability**: String-prefix containment is
  bypassable on macOS via case, firmlinks and Unicode spellings
  **Location**: Phase 4: Gate (`ProjectConfiguration.is_named_by`)
  `realpath` does not canonicalise case or firmlinks, so `.CLAUDE/...`
  passes as outside `.claude/`, and the chain reopens.

#### Major

- 🟡 **Security**: Audit and contributor rule miss argument-chosen
  executables, lib/ write sites and common write APIs
  **Location**: Phase 5, §4 Audit
  `--chrome PATH` in check-page.js, measure-fonts.js and smoke.js flows
  into `spawn`.
- 🟡 **Correctness**: The fallback rule's value set contradicts Phase 4's
  expected verdicts
  **Location**: Phase 1 Decision vs Phase 4 tests
- 🟡 **Test Coverage**: Silent tests lack paired allowed controls
  **Location**: Phases 3-4 tests
- 🟡 **Test Coverage**: No boundary tests for the prefix and separator
  checks
  **Location**: Phase 4 tests; Phase 3 `SkillsRoot`
- 🟡 **Code Quality**: The blanket catch-all makes a crash look the same as
  a refusal
  **Location**: Implementation Approach; Phase 2 Gate
- 🟡 **Standards**: Planned `os.path`/`os.stat` calls trip the ruff PTH
  rules
  **Location**: Phases 3-4 Gate; nested ruff.toml
- 🟡 **Portability**: The registered command exits 2, which blocks, when
  the gate file is absent
  **Location**: Phase 5 Registration
- 🟡 **Portability / Architecture**: The unit lane gains an unpinned,
  uncached network download
  **Location**: Phase 2 `python_floor`
- 🟡 **Architecture**: The gate's test cases are not shaped for reuse by
  the Rust plugin gate
  **Location**: Phases 2-4 tests

#### Minor

- 🔵 **Correctness**: The "moot, take follows" rule picks the permissive
  branch without evidence (Phase 1)
- 🔵 **Security**: The cwd probe covers only the main thread (Phase 1)
- 🔵 **Correctness**: A relative or empty `cwd` or project directory is
  accepted (Phase 4)
- 🔵 **Correctness**: A skills root resolving outside `.claude/` is
  unprotected (Phases 3-4)
- 🔵 **Security**: Clustered short options, list values and file URLs are
  missed (Phase 4)
- 🔵 **Portability**: Nested jj workspaces' `.claude/` are unprotected
  (Phase 4)
- 🔵 **Security**: Arbitrary-path writes outside `.claude/` now last the
  whole session. This argues against the recorded option C decision.
- 🔵 **Code Quality**: Project resolution is duplicated; a `Project` concept
  is missing
- 🔵 **Code Quality**: Payload validation is split between parse and
  `decision_for`
- 🔵 **Code Quality / Architecture**: The run form and script examinability
  have no domain home
- 🔵 **Code Quality / Standards / Correctness**: The import lists and the
  `allow_decision` signature are inconsistent
- 🔵 **Code Quality**: The security module sits outside pyrefly
- 🔵 **Correctness**: Phase 2's red-first and both-interpreter claims cannot
  all hold
- 🔵 **Test Coverage**: The argument-value rules are only partly pinned
- 🔵 **Test Coverage**: The registered command is never executed
- 🔵 **Test Coverage**: The stdlib-only test uses a silent payload and does
  not pin the version
- 🔵 **Test Coverage**: Allowed verdicts are not checked against the exact
  document everywhere
- 🔵 **Test Coverage**: A test-first audit fix would land in a suite that no
  lane runs
- 🔵 **Standards**: The CLAUDE.md bullet form is unspecified
- 🔵 **Standards**: The `tests/unit/tasks/shared/` conftest precedent does
  not exist
- 🔵 **Architecture**: Test placement in the invoke-tasks lane is an
  unrecorded tradeoff
- 🔵 **Portability**: The floor interpreter differs by OS, and the request
  is underspecified
- 🔵 **Portability**: The symlinked-project test covers only the matched
  pairing

#### Suggestions

- 🔵 **Architecture**: Set a hook timeout, and do not pin the exact key set
- 🔵 **Correctness**: Compare parsed `allowed-tools` rather than whole-file
  diffs
- 🔵 **Test Coverage**: Reword the both-interpreters criterion
- 🔵 **Code Quality**: Make the tests discoverable from the gate
- 🔵 **Portability**: Measure speed for the `python3` that contributors
  resolve
- 🔵 **Portability**: Use `rg --glob` in the hand-run commands and avoid
  literal scratch paths

### Strengths

- ✅ The gate's contract is a process boundary, and behaviour tests drive it
  as a subprocess under 3.14 `-I` and 3.9 `-I -S`.
- ✅ The decision function is pure, I/O stays in `main()`, and the gate
  ignores `sys.argv`.
- ✅ Plain-command checks run on the raw string before splitting or path
  resolution.
- ✅ Domain vocabulary follows the work item. Registration comes last, so
  each phase can merge on its own.
- ✅ The `cwd` probe comes first and has a fail-closed fallback.
- ✅ The plan respects the closed shell set, the no-new-lane decision and
  the nested-ruff precedent.
- ✅ The symlinked-project fixture reproduces macOS's `/tmp` shape on Linux.

### Recommended Changes

1. **Decide containment by identity and refuse any `.claude` component**
   (addresses: the critical finding, nested workspaces, skills root outside
   `.claude/`, clustered options). Walk the non-strictly resolved value's
   existing ancestors and compare `(st_dev, st_ino)` with the
   configuration and the skills root. Also refuse any value with a
   `/`-separated component that casefolds to `.claude`. Add the case,
   firmlink, nested-workspace and clustered-option tests.
2. **Pin down the fallback's judged values and the probe's default**
   (addresses: fallback contradiction, moot rule, subagent cwd). Run the
   probe in one stream-json process, a resumed process and a subagent, and
   take fail-closed when the evidence is unclear.
3. **Pair every silent case with an allowed baseline and add boundary
   cases** (addresses: vacuous passes, boundary tests, partly pinned
   rules).
4. **Use explicit guards and drive the catch-all with a NUL in `cwd`**
   (addresses: catch-all, red-first claims).
5. **Pathlib idiom and one import list** (addresses: PTH, imports).
6. **Pin and assert the floor interpreter, and document the network
   dependency** (addresses: the download findings).
7. **Make the registration fail open, set a timeout, and execute the
   command in a test** (addresses: exit 2, the registered command never
   being executed, timeout).
8. **Widen the audit and handle `--chrome`** (addresses: the audit
   finding), passed back as a question.
9. **Smaller tidy-ups**: a `Project` object, `RunForm`, `SkillScript`, a
   declarative case table, the exact CLAUDE.md bullet, the conftest
   citation, parsed `allowed-tools`, `rg --glob`, and a speed note.

## Per-Lens Results

### Architecture

**Summary**: The gate puts one narrow process contract around a
security-sensitive decision, separates a pure function from a thin entry
point and leaves registration until last. Its weaknesses are in how it will
change over time: an unpinned network fetch in a unit lane, test cases tied
to the Python harness, and placement tradeoffs that are not stated.

**Findings**:
- major/medium: The unit lane gains an unpinned, uncached network toolchain
  dependency. (Phase 2 `python_floor`)
- major/medium: Gate test cases are not shaped for reuse by the Rust plugin
  gate. (Phases 2-4)
- minor/high: Placing the tests in the invoke-tasks lane is an unrecorded
  boundary tradeoff.
- minor/medium: The script-file and run-form checks have no owning domain
  concept.
- suggestion/low: No hook timeout is set, and the registration test would
  forbid adding one.

### Code Quality

**Summary**: The vocabulary is good and so is the contract-level harness.
The main risk is the catch-all that makes a crash look like a refusal.
Smaller issues: project resolution is duplicated, validation is split,
some checks have no home, and pyrefly does not cover the gate.

**Findings**:
- major/high: The blanket catch-all makes crashes indistinguishable from
  refusals.
- minor/high: Project resolution is duplicated; a `Project` concept is
  missing.
- minor/medium: Payload validation is split between `HookPayload.parse` and
  `decision_for`.
- minor/medium: The run form and script examinability have no home.
- minor/high: The gate interface details are inconsistent across sections.
- minor/medium: The module falls outside pyrefly.
- minor/medium: `python_floor` hides an interpreter install.
- suggestion/medium: The tests are hard to find from the gate.

### Test Coverage

**Summary**: The tests are rightly shaped around the contract and run under
both interpreters. Silent tests can pass vacuously, and some boundary
mutations would survive.

**Findings**:
- major/high: Silent tests lack paired allowed controls.
- major/high: There are no boundary tests for the path-prefix and separator
  checks (`.claude-backup`, `.claudex`, `skills-other`).
- minor/high: The argument-value rules are only partly pinned (`a=b=`,
  `-v`, `--pass 3` with `cwd` in a skill).
- minor/medium: The registered command is never executed.
- minor/medium: The stdlib-only test uses a silent payload and does not pin
  the version.
- minor/medium: Allowed verdicts are not checked against the exact document
  everywhere.
- minor/medium: A test-first audit fix would land in a suite that no lane
  runs.
- minor/low: The floor download is a source of flakiness.
- suggestion/medium: The both-interpreters criterion is not enforced.

### Correctness

**Summary**: The plan maps Requirements 1, 3 and 4 cleanly. The script
check is sound. The argument check's string comparison fails on macOS, and
the sections disagree on the fallback and the imports.

**Findings**:
- critical/high: The string-prefix realpath comparison misses `.claude/` on
  case-insensitive macOS.
- major/high: The fail-closed fallback refuses the `--out=<abs>` case that
  Phase 4 says stays allowed.
- minor/medium: The "moot, take follows" rule picks the permissive branch
  without evidence.
- minor/medium: A relative or empty `cwd` is accepted.
- minor/low: A skills root resolving outside `.claude/` is unprotected.
- minor/high: The import lists disagree.
- minor/high: Phase 2's red-first and both-interpreter claims cannot all
  hold.
- suggestion/medium: The whole-file SKILL.md diff is stricter than
  "allowed-tools unchanged".

### Security

**Summary**: The gate is careful and silent by default, but its containment
check can be defeated on macOS. The audit misses executables chosen by an
argument.

**Findings**:
- critical/high: The string-prefix containment check is bypassable on macOS
  via case, firmlinks and Unicode spellings (concrete chain through
  `export_trees.py`).
- major/medium: The audit and the contributor rule miss argument-chosen
  executables (`--chrome`), lib/ write sites and common write APIs.
- minor/medium: The argument-value extraction misses clustered short
  options, list values and file URLs.
- minor/medium: Unprompted arbitrary-path writes now last the whole
  session. This reverses the recorded option C, so record it as a residual
  risk.
- minor/low: The cwd probe covers only the main thread.

### Standards

**Summary**: The plan follows conventions closely. The pathlib lint
conflict and some small inconsistencies need fixing.

**Findings**:
- major/high: The planned `os.path`/`os.stat` calls conflict with the ruff
  PTH rules (verified: PTH116, PTH117, PTH118 and PTH121 fire;
  `os.path.realpath` and `os.access` do not).
- minor/high: The stated import set disagrees across sections and omits
  `re`.
- minor/medium: The CLAUDE.md bullet's form is unspecified.
- minor/high: The claimed `tests/unit/tasks/shared/` conftest precedent
  does not exist.

### Portability

**Summary**: The design is portable apart from filesystem semantics, the
registered command's failure mode and the floor download.

**Findings**:
- major/high: Case-insensitive filesystems defeat the string-prefix check.
- major/medium: The registered command exits 2, which blocks, when the gate
  file is absent.
- major/medium: The 3.9 fixture adds an uncached network download.
- minor/medium: The floor interpreter differs by OS, and the request is
  underspecified.
- minor/medium: Nested jj workspaces' `.claude/` are unprotected.
- minor/medium: The symlinked-project test covers only the matched pairing.
- suggestion/medium: Measure speed for the `python3` that contributors
  resolve.
- suggestion/high: The hand-run commands assume a shell layout.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-29

**Verdict:** REVISE

### Previously Identified Issues
- 🔴 **Security / Correctness / Portability**: String-prefix containment is
  bypassable on macOS. Resolved: the plan now uses an identity walk and a
  casefolded `.claude` component rule.
- 🟡 **Security**: The audit misses argument-chosen executables. Partially
  resolved: `--chrome` is removed, but code-loading sinks were missed.
- 🟡 **Correctness**: The fallback value set contradicts Phase 4. Partially
  resolved.
- 🟡 **Test Coverage**: Silent tests lack paired controls. Resolved.
- 🟡 **Test Coverage**: No boundary tests. Resolved.
- 🟡 **Code Quality**: The catch-all hides defects. Resolved.
- 🟡 **Standards**: PTH conflict. Resolved.
- 🟡 **Portability**: The registered command exits 2. Resolved.
- 🟡 **Portability / Architecture**: Network download. Partially resolved:
  the download is pinned and documented, and the CI download is accepted
  under Q2.
- 🟡 **Architecture**: Test cases are not reusable. Partially resolved.
- Most minor findings are resolved. The pyrefly rationale and the import
  list were partially resolved.

### New Issues Introduced
- 🔴 **Security / Correctness**: The judged values dropped the whole word,
  so `<project>/.claude/skills/a=/..` with `export_trees.py` reopens the
  chain.
- 🔴 **Security**: `diagram.js --notations DIR` `require`s code from a path
  named by an argument, and neither the audit nor the rule covers it.
- 🟡 **Test Coverage**: The casefold and resolved-path component rules have
  no test that only they can fail.
- 🔵 Minor findings:
  - the clustered short option through an alias;
  - the `.pth` route without `-S`;
  - the NUL case's mechanism on 3.9;
  - the fallback wording against Q3;
  - the configuration's identity is unpinned;
  - firmlink and alias cases never test identity;
  - the lane-time estimate and a test timeout;
  - the allow reason's content;
  - `holds` folds two rules together;
  - the pyrefly rationale;
  - `enum`/`dataclasses` are missing from the import list;
  - where the README note goes;
  - `--no-bin`;
  - the directory's fate;
  - not every decision is a `GateCase`.

### Assessment
The pass-1 critical is fixed, but the edits introduced a new critical, and
the review found a second sink. Both are addressed in the plan:

- the whole word is always judged, plus the value after the first `=`, the
  short-option tail and the suffix from the first `/`;
- `--notations` is removed and the rule and audit now cover code loading
  (passed back as Q5);
- `-S` is added to the registered command (Q6);
- every minor finding above is applied.

A third pass follows.

## Re-Review (Pass 3) — 2026-12-29

**Verdict:** COMMENT

### Previously Identified Issues
- 🔴 **Security / Correctness**: The judged values dropped the whole word.
  Resolved. The `a=/..` and `p=q.py` positionals pin the whole-word rule.
- 🔴 **Security**: `diagram.js --notations` loaded code from an
  argument-named path. Resolved. The flag is removed, and the rule and audit
  now cover code loading.
- 🟡 **Test Coverage**: No test pinned the casefold and resolved-path
  component rules. Resolved, through the `.CLAUDE` case (Ubuntu) and the
  dangling-symlink case.
- 🔵 All other pass-2 minor findings are resolved. The NUL mechanism was
  partially resolved and is now fixed.

### New Issues Introduced
- 🟡 **Test Coverage**: No test demanded the `=`-value or short-option-tail
  rule. Addressed: relative `--out=.claude/x`, `-o.claude/x`,
  `--out=link/x`, `key:.claude/x` and `1,.claude/x` cases now pin each rule.
- 🟡 **Correctness**: The widened rule contradicted `check-page.js` and
  `smoke.js`, which open argument-named pages in headless Chrome. Addressed:
  the rule is scoped to code loaded into the script's own runtime and to
  executables. The sandboxed page load is recorded as a residual risk.
- 🔵 **Security**: Relative values after `:` or `,` were not judged.
  Addressed: these segments are now judged values.
- 🔵 **Correctness**: The NUL mechanism was described two ways. Addressed:
  there is now one mechanism, `os.path.realpath`'s `ValueError`.

### Assessment
No critical findings remain and no working bypass was found. The two major
findings were below the REVISE threshold, and both have been applied to the
plan. The plan is acceptable for implementation, subject to the user's
answers to the passed-back questions Q1 to Q6.
