---
type: "plan-review"
id: "2026-12-29-PP-1098-allow-skill-scripts-through-a-project-settings-gate-review-2"
title: "Plan Review: Allow Skill Scripts Through a Project-Settings PreToolUse Gate Implementation Plan"
date: "2026-12-29T13:35:25+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-29-PP-1098-allow-skill-scripts-through-a-project-settings-gate"
relates_to: ["plan-review:2026-12-29-PP-1098-allow-skill-scripts-through-a-project-settings-gate-review-1"]
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "standards", "test-coverage", "correctness", "security"]
review_number: 2
review_pass: 3
tags: ["permissions", "skills", "hooks", "security"]
last_updated: "2026-12-29T16:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Allow Skill Scripts Through a Project-Settings PreToolUse Gate Implementation Plan

**Verdict:** REVISE

This review follows the user's answers to Q1 to Q6. The plan applies
those decisions consistently, and the gate's core design still holds. That
design is isolation, silence as the only way to fail, containment judged by
file identity, and a casefolded name rule. The review also re-checked the
two major findings that review 1 addressed but never re-reviewed. The
`=`-value and short-option-tail rules are now mostly demanded by tests.
The headless-Chrome exception to the contributor rule exists only in the
audit text.

The verdict is REVISE because there are many major findings. Most of them
are about TDD sequencing and test mechanics, not design:

- the case table cannot be imported under importlib mode;
- the catch-all is written before any test demands it;
- the NUL case is placed in a phase that cannot reach it.

Others are breaches the audit would miss: write paths derived from the page
in `check-page.js` and `smoke.js`, and symlinks followed in
`export_trees.py`.

### Cross-Cutting Themes

- **`cases.py` cannot be imported** (flagged by: standards, test-coverage,
  correctness). Importlib mode leaves the test directory off `sys.path`,
  and `.claude` is not an identifier.
- **The catch-all and the NUL case are out of TDD order** (flagged by:
  correctness, test-coverage). The catch-all exists from the first green,
  so most malformed cases cannot fail first. The NUL-`cwd` case cannot
  reach `os.path.realpath` before Phase 4.
- **The headless-Chrome exception lives only in the audit** (flagged by:
  correctness, security). The pinned rule says "never load or run code …
  from a path named by its arguments". `check-page.js` and `smoke.js`
  open pages named by their arguments.
- **Page-steered screenshot paths** (flagged by: security, correctness).
  `check-page.js` joins a `data-graph` id supplied by the page into the
  `--shots` path. `smoke.js` does the same with a route supplied by the
  page.

### Tradeoff Analysis

- **Strict rule wording vs truthful rule**: the user's wording is broad.
  Narrowing it to "into its own runtime" would make it true of today's
  scripts, but it rewrites a decided rule. This is passed back as Q7.
- **Refusing `#` and `^` vs keeping `# note`**: Claude Code's command
  wrapper turns off zsh's `EXTENDED_GLOB`, `EQUALS` and related options
  before each command runs. That defuses the zsh glob route without
  narrowing the gate. This is passed back as Q8.

### Findings

#### Major

- 🟡 **Standards / Test Coverage / Correctness**: Test modules cannot
  import `cases.py` under importlib mode.
  **Location**: Phase 2: Tests first.
  No mechanism is specified, and a plain import fails at collection.
- 🟡 **Architecture**: Deleting the tests when PP-1099 lands assumes an
  answer that PP-1099 still leaves open.
  **Location**: Phase 2: Directory.
  PP-1099 asks whether both gates stay.
- 🟡 **Test Coverage**: No script case refuses another checkout's
  `.claude/skills`.
  **Location**: Phase 3: silent cases.
  A gate that matches a pattern instead of anchoring on
  `CLAUDE_PROJECT_DIR` would pass.
- 🟡 **Test Coverage**: Two properties of the `=` rule have no case that
  only they refuse.
  **Location**: Phase 4.
  No case pins `key=.claude/x` without `--`, or a split at the first `=`
  (`a=.claude/x=b`).
- 🟡 **Correctness / Test Coverage**: The catch-all written in Phase 2 lets
  most malformed cases pass without first failing.
  **Location**: Phase 2: Gate.
- 🟡 **Correctness / Test Coverage**: The NUL-byte `cwd` case cannot reach
  `os.path.realpath` until Phase 4.
  **Location**: Phase 2: test_malformed_input.py.
- 🟡 **Correctness / Security**: The headless-Chrome exception
  contradicts the pinned rule and the work item's criterion.
  **Location**: Phase 5 §3 and §5.
- 🟡 **Security / Correctness**: Names derived from the page are joined
  into the `--shots` path.
  **Location**: Phase 5 §5; Residual risks.
- 🟡 **Security**: `export_trees.py` follows symlinks below the workspace
  named by its argument.
  **Location**: Phase 5 §5.
- 🟡 **Security**: The refused-character set assumes bash, but zsh's
  `EXTENDED_GLOB` makes `#` and `^` into glob operators.
  **Location**: Phase 3; Stress-Test Assumptions.
- 🟡 **Security**: The assumption that a file a script writes needs an
  interpreter form to run is false. `.pth` files, `sitecustomize` and
  `.git/config` need no executable bit.
  **Location**: Stress-Test Assumptions; Residual risks.

#### Minor

- 🔵 **Architecture**: Phase 5 mixes the fixes for routes that load code
  from an argument with the gate registration.
- 🔵 **Architecture**: The case table's layout tuples duplicate the
  `SkillProject` vocabulary, and the test files' link to the table is
  unclear.
- 🔵 **Standards**: Naming `.claude/` "configuration" collides with
  Accelerator's own config.
- 🔵 **Standards**: The option removal leaves out the header usage
  comments, the other `--notations` test callers and a name for the
  smoke.js test file.
- 🔵 **Standards**: `from __future__ import annotations` is left over from
  the 3.9 floor.
- 🔵 **Architecture**: When phases merge separately, Phase 1's evidence has
  no PR to go in.
- 🔵 **Test Coverage**: The missing-gate registration test passes even
  when `python3` never runs.
- 🔵 **Test Coverage**: The extra-root argument is tested only in the
  direction that cannot widen the allow.
- 🔵 **Test Coverage / Correctness**: The unknown-option tests need new
  parsing, a named subcommand, and runs that do not depend on a browser.
- 🔵 **Security**: The relative clustered short option `-vo.claude/x` is
  not judged.
- 🔵 **Security**: The hook process's own working directory and
  interpreter are never probed.
- 🔵 **Correctness**: Statements left stale after the decision edits
  (PP-1097 "open", "stricter than Requirement 2", "no script fixes
  now").
- 🔵 **Correctness**: The Phase 1 probe lacks `--verbose`, Bash
  permissions and a retry rule.

#### Suggestions

- 🔵 **Standards**: Place the new `CLAUDE.md` bullet beside the PP-1101
  bullet and word it the same way.
- 🔵 **Test Coverage**: Test a `:` or `,` segment in the middle of a word.
- 🔵 **Test Coverage**: Pass `-rs` so that skips are visible, and run the
  gate subprocess from a neutral working directory.
- 🔵 **Correctness**: Use `is_relative_to` so that a path outside the root
  is an explicit refusal.
- 🔵 **Correctness**: Describe the `a=b=` and `up → .CLAUDE` cases as
  regression guards.
- 🔵 **Security**: Add a CODEOWNERS entry for `.claude/hooks/` and
  `.claude/settings.json`.

### Strengths

- ✅ The plan applies the user's six decisions consistently, and its
  Decision Log matches the work item's.
- ✅ The gate is isolated (`-I -S`, no root argument), fails only to
  silence (`|| true`, a 5 s timeout), and judges containment by file
  identity plus a casefolded name rule.
- ✅ Each judged-value rule now has at least one case that only that rule
  refuses. This settles review 1's first unreviewed major.
- ✅ The nested `ruff.toml` follows the explore-pr precedent and sets no
  `target-version`.
- ✅ Every refusal is one named change to an allowed baseline, asserted in
  the same test.
- ✅ The registration test runs the exact hook string through `sh -c`.

### Recommended Changes

1. Load `cases.py` in `conftest.py` with `spec_from_file_location`, and
   parametrise the tests from named groups through `pytest_generate_tests`.
2. Add the catch-all last, in Phase 4, driven by the NUL-`cwd` case. Let
   each malformed case drive its explicit guard in Phase 2.
3. Add the missing cases:
   - other checkouts' skills roots;
   - `key=.claude/x` and `a=.claude/x=b`;
   - `-vo.claude/x`, judging every suffix after a single dash;
   - middle `:` and `,` segments;
   - the extra root in the widening direction.
4. Treat the two page-steered paths and the `export_trees.py` symlink
   follow as audit breaches, and fix them test first.
5. Correct the `.pth` assumption and the residual risk.
6. Record that the Claude Code wrapper turns off the zsh glob options.
7. Tie the tests' deletion to the retirement of the project gate.
8. Split the closures into their own phase.
9. Apply the minor fixes and the stale-text fixes.

## Per-Lens Results

### Architecture and Standards

**Summary**: The plan fits the project's conventions. Its gaps are the
`cases.py` import, a deletion trigger that assumes PP-1099's open answer,
and a Phase 5 that bundles unrelated changes.

**Findings**: These are the architecture and standards findings listed
above. The two majors are the `cases.py` import and the deletion trigger.
The minors are the Phase 5 split, the case-table vocabulary, the
"configuration" name, the option-removal file list, the `__future__`
import and where Phase 1's evidence goes. The suggestion is the placement
of the `CLAUDE.md` bullet.

### Test Coverage

**Summary**: The strategy holds, and the tests can be run by hand from the
repository root. The gaps are the `cases.py` import, the missing
other-checkout script case and two unpinned properties of the `=` rule.

**Findings**: These are the test-coverage findings listed above. The four
majors are the `cases.py` import, the other-checkout case, the `=`
properties and the NUL case. The minors are the missing-gate test, the
extra-root direction and the unknown-option tests. The suggestions are the
middle segments and running with `-rs` from a neutral working directory.

### Correctness

**Summary**: The decision logic is sound. Phase 2's TDD sequencing is
impossible as written, the Chrome exception is inconsistent across the
documents, and some text went stale after the edits.

**Findings**: These are the correctness findings listed above. The three
majors are the catch-all order, the NUL case and the Chrome exception. The
minors are the page-steered paths, the unknown-option parsing, the stale
text, the `cases.py` import and the Phase 1 probe flags. The suggestions
are `is_relative_to` and relabelling the regression guards.

### Security

**Summary**: The gate is carefully hardened. The gaps that remain lie
mostly outside the argument check: write paths derived from data, the
shell model, and sinks that need no executable bit.

**Findings**: These are the security findings listed above. The four
majors are the `--shots` paths, the `export_trees.py` symlinks, the zsh
globs and the `.pth` assumption. The minors are the relative cluster, the
Chrome exception and the hook's working directory. The suggestion is
CODEOWNERS.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-29

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Standards / Test Coverage / Correctness**: `cases.py` cannot be
  imported. Resolved.
- 🟡 **Architecture**: The deletion assumed PP-1099's answer. Resolved.
- 🟡 **Test Coverage**: No case covered another checkout's skills root.
  Resolved.
- 🟡 **Test Coverage**: Two properties of the `=` rule were unpinned.
  Resolved.
- 🟡 **Correctness**: The catch-all came before the malformed cases.
  Resolved.
- 🟡 **Correctness**: The NUL case sat in Phase 2. Resolved.
- 🟡 **Correctness / Security**: The Chrome exception contradicted the
  pinned rule. Deferred to Q7, and the plan states the tension.
- 🟡 **Security**: Page-steered `--shots` paths. Resolved. A gap remained
  for smoke.js's chapter ids and figure views, and is now fixed.
- 🟡 **Security**: `export_trees.py` followed symlinks. Partially resolved
  in this pass, and now fixed (see below).
- 🟡 **Security**: The zsh globs. Deferred to Q8, with the observed
  `setopt` line of Claude Code's wrapper as the evidence.
- 🟡 **Security**: The `.pth` assumption. Resolved, and refusing such
  basenames is deferred to Q9.
- 🔵 Every minor finding and suggestion is resolved, except CODEOWNERS,
  which is deferred to Q10.

### New Issues Introduced
- 🟡 **Correctness**: The casefolded `.claude` rule in `export_trees.py`
  would have dropped every PR file under `.claude/`. Addressed. The script
  now follows no symlink at or below the side root and does not judge the
  PR-relative path by name. That also closes the
  `.git/hooks/pre-commit` overwrite route. It needs no project anchor, and
  there is an allowed case for `.claude/` PR paths.
- 🟡 **Test Coverage**: From Phase 4 on, the catch-all let a crash pass as
  silence. Addressed. The catch-all re-raises under
  `SKILL_SCRIPT_GATE_RAISE`, which the `Gate` fixture sets for every case.
  The NUL case runs both ways, so it uniquely demands the catch-all.
- 🔵 These minor findings are addressed:
  - the browser-not-found test now gets an injectable candidate list;
  - smoke.js's own `findChrome` is named;
  - the `/`-suffix rule is pinned by `@<project>/link/x`;
  - an `OSError` while judging an argument counts as reaching the tree,
    pinned by a symlink-loop case;
  - the `GateCase` schema now has `Invocation`, `change` and placeholders;
  - `pytest_generate_tests` fails on a missing, unknown or empty group;
  - `shotPath` is exported under a `require.main` guard;
  - the Phase 2 regression-guard wording is corrected;
  - the residual risk now ends on retirement or a lane;
  - `BLE001` is added in Phase 4;
  - the Q7 to Q10 list and the Phase 4 entry condition have moved.

### Assessment
Two major findings were new in this pass, below the REVISE threshold of
three. Both are applied to the plan. The plan is acceptable for
implementation once the user answers Q7 to Q10, each of which currently
stands at its conservative option.

## Re-Review (Pass 3) — 2026-12-29

**Verdict:** COMMENT

This was a focused pass, using the security and test-coverage lenses, on
the user's answers to Q7 to Q10. The plan now includes:

- the clause for pages opened in headless Chrome;
- refusals of `#`, `^` and a leading `=`;
- the rule for self-running files (`.pth`, `sitecustomize.py`,
  `usercustomize.py`, `.git/config`);
- no CODEOWNERS file.

### Previously Identified Issues
- 🟡 **Correctness / Security**: The Chrome exception contradicted the
  rule. Resolved by the Q7 clause.
- 🟡 **Security**: The zsh globs. Resolved by the Q8 refusals.
- 🔵 **Security**: The `.pth` sinks. Resolved by the Q9 rule.
- 🔵 **Security**: CODEOWNERS. Closed by the Q10 decision. The residual
  risk is kept.

### New Issues Introduced
- 🟡 **Test Coverage**: No case for a self-running file was refused only
  by a value split out of a word. Addressed with `--out=.git/config`,
  `-o.git/config`, `key:.git/config` and `1,sitecustomize.py`.
- 🔵 These minor findings and suggestions are addressed:
  - a case that only the raw basename refuses: an `x.pth` symlink;
  - every `:` or `,` piece is now judged, the first included, with
    trailing-piece cases;
  - `.git` now matches any ancestor, with a `.git/modules/m/config` case,
    and `config.worktree` and a `gitdir:` file are named as residual
    risks;
  - the claim about the wrapper is narrowed: `MAGIC_EQUAL_SUBST` and
    `RC_QUOTES` are listed as dependent on it;
  - the Chrome launch flags are checked against an allow-list, and
    `--disable-web-security` and `--disable-site-isolation-trials` are
    named;
  - the Q9 log entries are aligned;
  - the audit's `rg` command now covers words starting with `=` and the
    sink basenames.

### Assessment
One major finding, below the REVISE threshold, and it has been applied.
No question remains open, and the plan is ready for implementation.
