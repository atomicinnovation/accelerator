---
type: "pr-review"
id: "368-review-1"
title: "[PP-1098] Let local skill scripts run unprompted through a project PreToolUse gate"
date: "2026-12-29T15:44:17+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:368"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["security", "correctness", "test-coverage", "code-quality", "documentation"]
review_number: 1
pr_number: 368
tags: ["permissions", "skills", "hooks"]
last_updated: "2026-12-29T15:44:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #368 - [PP-1098] Let local skill scripts run unprompted through a project PreToolUse gate

**Verdict:** COMMENT

The gate is narrow, small and well structured. Across five lenses no reviewer found a command string it allows that runs anything but the named skill script with its literal arguments, and its silent fail-open, the `|| true` registration and the paired allowed/refused test cases are strong. The open concerns are about what an allowed script can be pointed to write: Claude Code's own files outside `.claude/` (`CLAUDE.md`, `.mcp.json`, `~/.claude.json`) are not protected; the `:`/`,` list split is not applied to the value after `=` or a short option; and direct-form runs never have their arguments judged in a test. There are smaller test, naming and documentation gaps.

### Cross-Cutting Themes

- **What a gated script may write** (flagged by: security, correctness) — the argument check protects `.claude/` and a short list of self-running files. Control files outside that tree, the first list element of an `=` value, global git config and hard links to gated scripts all fall outside it. Some sit within the recorded residual risk (the user's option C); the `CLAUDE.md` and `.mcp.json` targets are not named there.
- **The page-supplied name guard** (flagged by: code-quality, correctness, test-coverage) — `shotPath` is duplicated in two scripts, refuses ids the kit accepts, and smoke.js's use of it is untested.
- **smoke.js's loopback origin against the rule's wording** (flagged by: documentation; already open with the user in the PR description).

### Tradeoff Analysis

- **Security vs usability**: the strict basename guard in check-page.js closes a page-steered write, but fails valid specs with spaces or colons in their ids. Mapping such ids to a derived safe name would keep both.

### Strengths

- ✅ The command shape is very narrow: every meaningful shell metacharacter, assignment prefixes and `=`-words are refused before splitting, and the script must be an absolute, realpath-checked direct child of a gated folder, so interpreter options cannot be smuggled in.
- ✅ Containment walks the resolved value and every ancestor by `(st_dev, st_ino)` and fails closed on any OSError other than not-found.
- ✅ The gate only allows or stays silent; `|| true` fails open, and user `deny`/`ask` rules still win (probes 17 and 18).
- ✅ Each refused test case is paired with an allowed baseline that differs only in the property under test, and every run is a real `-I -S` subprocess asserting exit 0 and empty stderr.
- ✅ `decision_for` reads as a pipeline of domain steps with injected stdin and environment.
- ✅ The removed `--chrome` and `--notations` options leave no stale references outside `meta/`, and failures point users at `CHROME`.
- ✅ The skill-script fixes come with tests using realistic hostile values that assert nothing was written outside.

### General Findings

- 🔵 **Correctness**: a hard link outside the tree to a gated script defeats identity containment, which compares only directories (also raised by security). It needs an existing hard link, so it is low likelihood; record it as a residual or refuse a resolved regular file with `st_nlink > 1`.
- 🔵 **Code Quality**: the four gate test modules have identical bodies apart from the group name; a shared helper or one parametrised test would remove the marker hook and the unused-group guard.

### Additional Findings

- 🔵 `.claude/hooks/skill_script_gate.py:285` — the catch-all could write a one-line diagnostic to stderr so a gate bug is visible (code-quality)
- 🔵 `.claude/hooks/skill_script_gate.py:222` — `contains()` reporting a non-missing OSError as contained is fail-closed by design but not named so (code-quality)
- 🔵 `.claude/hooks/skill_script_gate.py:230` — `SelfRunningFile` is an empty class, and `ProtectedTree.is_named_in` ignores the tree (code-quality)
- 🔵 `.claude/hooks/skill_script_gate.py:269` — the project directory is resolved before the command's syntax checks run, against Requirement 3's order (correctness)
- 🔵 `.claude/skills/explore-pr/scripts/export_trees.py:157` — the refusal message says "it leaves its tree" when a symlink caused it (code-quality)
- 🔵 `.claude/skills/explore-pr/scripts/smoke.js:188` — smoke.js reports an unknown option with a stack trace, unlike the other three scripts (code-quality)
- 🔵 `.claude/hooks/tests/conftest.py:124` — layout steps are dispatched by reflecting on class names (code-quality)
- 🔵 `.claude/skills/explore-pr/tests/test_pass_bundle.py:593` — a bare `SystemExit` assertion does not pin why the pass id was refused (test-coverage)
- 🔵 `CLAUDE.md:161` — the rule says nothing about how a SKILL.md command must be written to be allowed (documentation)
- 🔵 `.claude/skills/diagram-kit/SKILL.md:70` — `CHROME` and `DIAGRAM_KIT_NOTATIONS` are documented only in source header comments (documentation)

---
*Review generated by /review-pr*

## Inline Comments

### `.claude/hooks/skill_script_gate.py:230` — Claude Code config and instruction files outside `.claude/` are not protected
**Severity**: major | **Confidence**: medium | **Lens**: security

🟡 **Security**

The argument check refuses only values with a component that casefolds to exactly `.claude`, or that reach the project's `.claude/` by identity. Claude Code reads several equally sensitive files outside that tree, and none is refused: `~/.claude.json` (user-scope MCP server commands, per-project allowed tools), `<project>/.mcp.json`, `<project>/CLAUDE.md` and `<project>/CLAUDE.local.md`. `.claude.json` does not casefold to `.claude`. So `python3 <skills>/explore-pr/scripts/extract_diff.py BASE HEAD LIST <project>/CLAUDE.md` and `criteria_map.py PLAN REPO ~/.claude.json` (spelled absolute) are allowed unprompted, in every turn and subagent. The same holds for `build.py --out` and `diagram.js --out`.

**Impact**: A prompt-injected turn, for example one reading an attacker's PR during explore-pr, can overwrite `CLAUDE.md` with PR-derived text. That plants a lasting injection for future sessions. In default mode the Write tool would prompt for the same change. It can also corrupt or rewrite `.mcp.json` or `~/.claude.json`.

**Suggestion**: Treat Claude Code's own control files as protected too. Refuse a judged value whose final name casefolds to `.claude.json`, `.mcp.json`, `claude.md` or `claude.local.md`, and add hostile cases for each.

---

### `.claude/hooks/skill_script_gate.py:143` — List pieces are not taken from the `=` value or a short option's value, so the first list element escapes judgement
**Severity**: major | **Confidence**: medium | **Lens**: correctness

🟡 **Correctness**

`judged_values` applies each derivation (after `=`, the short-option suffixes, from the first `/`, the `:`/`,` pieces) only to the whole word, never to a value another derivation produced. For `--dirs=.claude,x` with `cwd` at the project root, the judged values are `--dirs=.claude,x`, `.claude,x`, `--dirs=.claude` and `x`. None resolves into `.claude` or has a `.claude` component, so the run is allowed. The same holds for `-d.claude,x`, `--dirs=.claude:x`, and `--dirs=meta/s,x` where `meta/s` is a symlink into a gated folder. Scripts here do split option values this way: `pass_bundle.ids_in` splits `--chapters=a,b`.

**Impact**: The stated invariant, that every value a script might split out of an argument is judged, does not hold for the first list element after `=` or after a short option.

**Suggestion**: Make the derivations compose, so the `/` suffix and the `:`/`,` pieces are taken from the `=` value and each short-option suffix as well as from the word. Add `--x=.claude,y`, `-x.claude,y` and `--x=<link>,y` to the hostile cases.

---

### `.claude/hooks/skill_script_gate.py:119` — Direct-form arguments are never judged in any test
**Severity**: major | **Confidence**: high | **Lens**: test-coverage

🟡 **Test Coverage**

Every protected-tree and self-running-file case uses the `python3` form, and the direct-form baselines take no arguments. If the direct branch of `from_words` dropped its arguments, every test would still pass, and `{root}/s/bin/a --out={project}/.claude/skills/s/scripts/planted.py` would be allowed unprompted, which is the chain the gate exists to stop.

**Impact**: A regression that widens the allow on the security-relevant path, and no lane runs these tests.

**Suggestion**: Add a direct-form baseline that takes arguments (allowed), plus refused variants for an absolute `.claude` path, an `--out=` value through the `link` symlink, and a `.pth` sink.

---

### `.claude/skills/explore-pr/scripts/smoke.js:3243` — smoke.js's refused-route wiring is untested; only `shotPath` is
**Severity**: major | **Confidence**: high | **Lens**: test-coverage

🟡 **Test Coverage**

`smoke-options.test.js` tests `shotPath` alone. Nothing tests that `captureWholePage` / `captureViewport` return `false` before any write, that the route is pushed to `report.refusedShots`, or that `report.ok` fails on it. If a capture function went back to `path.join(directory, name)`, or `report.ok` dropped the refused-shots term, every test would still pass. `check-page.js` has the equivalent Chrome-gated test; smoke.js has none.

**Suggestion**: Test the capture functions with a stub `cdp` and a hostile name (asserting `false`, no `Page.captureScreenshot` and an empty folder), or mirror check-page's `needsChrome` test with a fixture page whose route is `../escaped`.

---

### `.claude/hooks/skill_script_gate.py:126` — `reaches_protected_tree` also refuses self-running files, so its name understates what it checks
**Severity**: minor | **Confidence**: high | **Lens**: code-quality

🔵 **Code Quality**

`SkillScriptRun.reaches_protected_tree` returns True for an argument that reaches `.claude/` and also for one naming a `*.pth`, `sitecustomize.py` or `.git/…/config` file, which is unrelated to the protected tree. A reader of `decision_for` reasonably assumes only the `.claude/` check happens.

**Suggestion**: Name the concept both serve (for example `names_a_hazard`), or keep two predicates and call them side by side in `decision_for`.

---

### `.claude/skills/diagram-kit/tools/check-page.js:17` — `shotPath` and `PLAIN_FILE_NAME` are copied verbatim into check-page.js and smoke.js
**Severity**: minor | **Confidence**: high | **Lens**: code-quality

🔵 **Code Quality**

The basename guard that stops page-supplied ids forming a path is duplicated character for character in `diagram-kit/tools/check-page.js` and `explore-pr/scripts/smoke.js`. `shotPath` also returns a stem without `.png`, so the name says path while callers add the suffix.

**Impact**: The contributor rule depends on the two guards staying the same; a fix to one copy can drift from the other unnoticed.

**Suggestion**: Export the predicate once (explore-pr already uses diagram-kit's code) and require it from both, or at least rename both copies (for example `plainShotStem`) and keep them identical.

---

### `.claude/skills/diagram-kit/tools/check-page.js:17` — `check-page --shots` now fails pages whose drawing ids the kit accepts
**Severity**: minor | **Confidence**: medium | **Lens**: correctness

🔵 **Correctness**

`shotPath` accepts only ids matching `/^[A-Za-z0-9_.-]+$/`, but the kit accepts any non-empty string id (`lib/notations.js` checks only `typeof spec.id === 'string' && spec.id.trim()`). A valid spec with an id such as `order flow` or `c4:context` now has its picture skipped, its id goes into `refusedShots`, and the check exits 1 although nothing is wrong with the page.

**Suggestion**: Write such a picture under a derived safe name (index, sanitised or hashed) and report the mapping, or have the kit refuse such ids when the spec is checked, so the constraint sits where ids are made.

---

### `.claude/skills/explore-pr/scripts/recover_head.py:111` — Refusal reporting in `main()` is untested in recover_head, export_trees and export_commits
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

🔵 **Test Coverage**

The new tests call `recover()` and `export()` directly. Nothing tests that `recover_head.main` prints `refused: …` and goes on to the next head, or that `export_trees.main` / `export_commits.main` print one `refused …` line per refusal. Removing the `continue`, or dropping the stderr lines, would fail no test. `test_the_commits_folder_that_is_a_symlink_is_not_followed` also does not assert the returned `refused` list, unlike its siblings.

**Suggestion**: Add one `main()`-level test per script with stubbed seams and `capsys`, including a valid head listed after a hostile one; assert `refused` in the commits-folder symlink test.

---

### `CLAUDE.md:166` — The rule's "file-origin isolation" clause is already broken by smoke.js
**Severity**: minor | **Confidence**: high | **Lens**: documentation

🔵 **Documentation**

The rule says an argument-named page may be opened only in headless Chrome "with its default sandbox and file-origin isolation", but smoke.js's version-swap probe serves that page from a loopback HTTP server on `127.0.0.1`, so it runs under an `http://127.0.0.1` origin. The PR description leaves this open with the user; until it is settled, the rule as merged (and pinned by `test_contributor_rule.py`) describes a constraint the code does not meet.

**Suggestion**: Once decided, either widen the clause to name the loopback origin that serves only fixed paths (and update the pinned text), or change smoke.js so the clause holds.

---

### `.claude/hooks/skill_script_gate.py:246` — The list of self-running files covers repo git config but not global git config
**Severity**: minor | **Confidence**: medium | **Lens**: security

🔵 **Security**

`names_self_running_file` refuses a `config` under a `.git` component, but not `~/.gitconfig` or `$XDG_CONFIG_HOME/git/config`, which carry the same command-running keys (`core.fsmonitor`, `core.pager`, `core.sshCommand`, `!` aliases). Gated scripts then run `git` unprompted (`export_definitions.py`, and `gh` underneath). Today the scripts write JSON or HTML that git would reject, so this is mostly corruption, but the list is the gate's stated defence for this class of file.

**Suggestion**: Also refuse a final name of `.gitconfig`, and `config` under a parent `git` directory, or record these with the accepted residuals beside `.git/config.worktree`.

---

## Per-Lens Results

### Security

**Summary**: No allowed command string lets the shell run anything but the named script with its literal arguments; the denylist, assignment and `=` refusals, realpath-checked direct-child script and `|| true` fail-open hold. The remaining exposure is what a gated script can be pointed to write: Claude Code's control files outside `.claude/`, global git config, and existing hard links.

**Comments**: `skill_script_gate.py:230-235` (major, Claude Code files outside `.claude/`), `:246-252` (minor, global git config), `:218-228` (minor, hard links; folded into General Findings).

### Correctness

**Summary**: Control flow matches the Requirements. The `:`/`,` list split is applied only to the whole word, so the first list element after `=` or a short option escapes judgement. `check-page.js` now fails specs whose ids the kit accepts.

**Comments**: `skill_script_gate.py:143-153` (major), `:269-276` (suggestion, order of checks), `check-page.js:17-21` (minor); general finding on hard links.

### Test Coverage

**Summary**: Thorough paired cases through a real `-I -S` subprocess. Gaps: direct-form arguments are never judged in a test; smoke.js's refused-route wiring, `main()` refusal reporting, and a bare `SystemExit` assertion.

**Comments**: `skill_script_gate.py:119-120` (major), `smoke.js:3243` (major), `test_pass_bundle.py:593` (minor), `recover_head.py:111-115` (minor).

### Code Quality

**Summary**: Small, comment-free, well-named value objects with guard clauses and injected inputs. Naming issues in `reaches_protected_tree`, `judged_values` and `SelfRunningFile`; duplicated `shotPath`; inconsistent unknown-option handling; reflective dispatch in the test DSL.

**Comments**: `skill_script_gate.py:126-133`, `:143-153`, `:230-252`, `:285-291`, `:222-225`, `check-page.js:17-22`, `export_trees.py:157-159`, `smoke.js:188`, `conftest.py:124-127`; general finding on the four identical test modules.

### Documentation

**Summary**: Accurate and proportionate; no stale `--chrome` or `--notations` references outside `meta/`, and usage strings changed in step. Gaps: the rule's "file-origin isolation" clause against smoke.js, no guidance on how SKILL.md commands must be written, and the two environment variables documented only in source.

**Comments**: `CLAUDE.md:166-168`, `CLAUDE.md:161-173`, `diagram-kit/SKILL.md:70`.

---
*Review generated by /accelerator:review-pr*
