---
type: "plan"
id: "2026-12-29-PP-1098-allow-skill-scripts-through-a-project-settings-gate"
title: "Allow Skill Scripts Through a Project-Settings PreToolUse Gate Implementation Plan"
date: "2026-12-29T00:29:58+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1098"
parent: "work-item:PP-1098"
derived_from: ["codebase-research:2026-12-29-PP-1098-where-the-skill-script-gate-and-its-tests-live"]
tags: ["permissions", "skills", "hooks", "python", "testing"]
revision: "2158a381e24bf232ba1c1502a29e9bdbc3dab19f"
repository: "accelerator"
last_updated: "2026-12-29T00:50:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Allow Skill Scripts Through a Project-Settings PreToolUse Gate Implementation Plan

## Overview

This plan adds a standard-library Python gate,
`.claude/hooks/skill_script_gate.py`, registered as a `PreToolUse` hook for
`Bash` in a new, committed `.claude/settings.json`.

The gate returns `permissionDecision: "allow"` only for a local skill's own
script run plainly: directly, as `python3 <script>` or as `node <script>`.
The script must be a direct child of a skill's `scripts/`, `bin/` or
`tools/` folder, and no argument may name a path inside the project's
`.claude/`. For every other input the gate prints nothing and exits 0.

Its tests run in the existing `test:unit:tasks` lane, under both the pinned
interpreter and a Python 3.9 interpreter run as `-I -S`.

## Current State Analysis

These facts come from the codebase research document
`meta/research/codebase/2026-12-29-PP-1098-where-the-skill-script-gate-and-its-tests-live.md`.

- No `.claude/settings.json` and no `.claude/hooks/` exist. `.gitignore:15-16`
  ignores only `.claude/scheduled_tasks.lock` and
  `.claude/settings.local.json`.
- A Python gate run as `python3 -I <file>` does not touch the closed shell
  set (`tasks/shared/sources.py:41-44`).
- No lane collects tests under `.claude/`. One existing lane can take the
  gate's tests: `test:unit:tasks` (`tasks/test/unit.py:80-90`), which scans
  `tests/unit/tasks/`. It needs no build and, so far, no network. It runs
  in `test:unit`, in the bare `default` task, and in CI's `test-unit` job on
  `ubuntu-latest` and `macos-latest` (`.github/workflows/main.yml:22-26,
  100-105`).
- Only Python 3.14.4 is provisioned (`mise.toml:8`).
  - `uv` 0.11.6 (`mise.toml:7`) can find a 3.9 interpreter (macOS's
    `/usr/bin/python3` is 3.9.6) or download `cpython-3.9.x`.
  - Making the mise `python` pin a list would break
    `tests/unit/tasks/ci_experiment/test_gate_job.py:44-47`.
- ruff lints every `.py` outside `workspaces/` at `target-version = "py314"`
  with `select = ["ALL"]` (`pyproject.toml:83-115`).
  - A nested `ruff.toml` that extends the root, as
    `.claude/skills/explore-pr/ruff.toml` does, can lower the target for the
    gate.
  - The `PTH` rules fire on `os.stat`, `os.path.isabs`, `os.path.join` and
    `os.path.samefile`, but not on `os.path.realpath` or `os.access`. This
    was checked with the repository's ruff.
- This workspace predates PP-1097 (PR #363, merged 2026-12-29T00:01:11Z,
  merge commit `53b6f803`). Its skills still grant only
  `Bash(accelerator config *)`, plus `Bash(accelerator vcs *)` in
  explore-pr.
- On macOS's default APFS volume, names are case-insensitive. For example,
  `os.path.samefile(".claude", ".CLAUDE")` is `True` in this workspace, yet
  `os.path.realpath(".CLAUDE")` keeps the upper-case spelling. A string
  comparison of real paths is therefore not an identity test.
- `diagram-kit/tools/check-page.js`, `diagram-kit/tools/measure-fonts.js`
  and `explore-pr/scripts/smoke.js` accept `--chrome PATH` and pass it to
  `spawn`, through `diagram-kit/lib/browser.js:13-23` or its own launch. No
  skill body passes `--chrome`, and the `CHROME` environment variable also
  selects the browser.

## Desired End State

- `.claude/hooks/skill_script_gate.py` implements Requirements 2 to 5 of the
  work item
  `meta/work/PP-1098-allow-skill-scripts-through-a-gating-pretooluse-hook-in-the.md`.
  Two things are stricter than Requirement 2 states:
  - inside-`.claude/` is decided by file identity;
  - any `.claude` path component is refused.
- `.claude/hooks/ruff.toml` holds the gate to a py39 target.
- `.claude/settings.json` registers exactly one gate hook, with a timeout,
  and the hook fails open if the gate file is missing.
- `tests/unit/tasks/skill_script_gate/` holds the gate's tests. Every test
  that drives the gate runs once under the pinned interpreter as `-I` and
  once under a CPython 3.9 interpreter as `-I -S`.
- The root `CLAUDE.md` "Conventions and gotchas" section states the
  contributor rule and names the gate and its tests.
- The three browser-launching scripts no longer take `--chrome`, and
  `diagram.js` no longer takes `--notations`.
- The PR description records the `cwd` probe, the headless probes, the speed
  measurement and the script audit.

Verify with `mise run test:unit:tasks --filter skill_script_gate`, then the
bare `mise run`.

### Key Discoveries:

- Pytest runs in importlib mode with `pythonpath = ["."]`
  (`pyproject.toml:64-67`). Test directories have no `__init__.py`. A
  subdirectory of `tests/unit/tasks/` with its own `conftest.py` already
  exists: `tests/unit/tasks/ci_experiment/conftest.py`.
- A filter that selects no test fails the lane (`tasks/test/filters.py:86-100`).
- The gate's contract is a process boundary: JSON on stdin, JSON or nothing
  on stdout, and an exit status. Tests therefore drive it as a subprocess.
  That lets one test body run under both interpreters and honours `-I` and
  `-S`.
- The root ruff config ignores `T201` (print) and `D100`-`D107`. The gate
  still triggers `BLE001` (blind `except`) for its catch-all and `INP001`
  for a file outside a package. The nested config ignores both for that
  file.
- `tasks/probe/claude_permissions.py` is the precedent for a headless probe
  run by hand outside every mise aggregate. The probes here are run by hand
  from scratch files and recorded in the PR, as the work item says.
- PP-1097 rewrote every body command into an interpreter form the gate
  matches. That includes `python3 {skill dir}/scripts/pass_bundle.py` and
  `node {skill dir}/scripts/profile_review.js` (`gh pr diff 363`).
- `{tmp directory}` resolves to `.accelerator/tmp` (from
  `accelerator config path tmp`). Skill commands' output arguments
  therefore never contain a `.claude` component.

## What We're NOT Doing

- No new mise task, test lane, CI job or CI matrix entry.
- No change to the mise `python` pin.
- No change to any skill's `allowed-tools`.
- No plugin-level gate in `hooks/hooks.json`; that is work item PP-1099.
- No coverage of `diagram-kit`'s `node --test` command, `accelerator` CLI
  commands, auto mode or managed policy.
- No committed probe harness; the headless probes are run by hand.
- No running of the existing `.claude/skills/*/tests` suites in a lane.
- No type-checking of the gate with pyrefly. pyrefly checks against
  `python-version = "3.14"` (`pyproject.toml:133`), so it cannot vouch for
  the 3.9 floor. The subprocess tests under both interpreters stand in for
  it.
- No protection of paths outside `.claude/` (such as `.git/` or `.venv/`)
  from a gated script's output arguments. This is the user's recorded
  option C, and it is listed as a residual risk below.

## Implementation Approach

The gate is one module with a small domain vocabulary:

- `Project`: built once from `CLAUDE_PROJECT_DIR`. It is absent unless that
  variable is an absolute path to an existing directory. It exposes
  `skills_root` and `configuration`, the real paths of `.claude/skills` and
  `.claude`.
- `HookPayload`: owns all structural validation of stdin. It requires:
  - a JSON object;
  - a string `tool_name`;
  - an object `tool_input` with a string `command`;
  - an absolute string `cwd`.

  `is_bash_command` is a query on the payload.
- `PlainCommand`: a command string free of shell syntax, split into words.
- `RunForm`: `DIRECT`, `PYTHON3` or `NODE`. Only `DIRECT` requires the
  executable bit.
- `SkillScriptRun`: the run form, the script word and the argument words.
  `argument_values()` lists the values the argument check judges.
- `SkillScript`: a script path the skills root vouches for. It holds when:
  - the path is absolute;
  - its real path's parts relative to the skills root are exactly
    `[skill, folder, file]`, with `folder` in `scripts`, `bin` or `tools`;
  - it is a regular file;
  - for the direct form, it is executable.

  An `OSError` while examining it means the script does not hold.
- `ProtectedTree`: the project's configuration directory and its skills
  root, held as `(st_dev, st_ino)` identities. `contains(resolved)` is true
  when the resolved path is or lies below one of them, judged by identity on
  its existing ancestors.
- `names_a_configuration(value, resolved)`: the value or its non-strictly
  resolved path has a `/`-separated component that casefolds to `.claude`.
- `SkillScriptRun.reaches_configuration(tree, cwd)`: true when any judged
  value is contained by the tree or names a configuration.
- `allow_decision(run)`: the `hookSpecificOutput` document. Its reason names
  the skill script.

Each check returns "not a skill script run", and the entry point then
prints nothing. Every expected malformed shape is met by an explicit guard.
One outer `except Exception` turns any remaining defect into silence, as
Requirement 4 asks. One test drives that catch-all with a `cwd` holding a
NUL byte, which `os.path.realpath` rejects.

The code uses `pathlib.Path` for joining, `stat()` and `is_absolute()`, to
satisfy the `PTH` rules. It keeps `os.path.realpath` for non-strict
resolution, because the work item names its semantics and they are the same
on 3.9 and 3.14. The final import set is `dataclasses`, `enum`, `json`, `os`, `pathlib`,
`shlex`, `stat` and `sys`. Nothing from Python 3.10 or later is used, such
as `dataclass(slots=True)`, `kw_only` or `match`. The assignment check uses
`word.partition("=")[0].isidentifier()` rather than `re`.

Test cases are declared as data. `cases.py` in the test directory holds
named `GateCase` records:

- the project layout steps, as plain tuples such as
  `("script", skill, folder, name, executable)`, `("link", path, target)`,
  `("directory", path)` and `("unsearchable", path)`;
- the command;
- `cwd`;
- environment overrides, including an aliased project directory;
- extra command-line arguments;
- a precondition such as `case_insensitive`, `firmlinked` or `not_root`;
- the expected verdict.

Every gate decision is a `GateCase`. Only the registration, contributor-rule
and runtime tests sit outside the table. The cases are the specification
that PP-1099 ports to the plugin gate. This directory is deleted once
the plugin gate's tests cover every `GateCase`.

Tests come first in every phase. A refusal test only demands code when the
gate would otherwise allow its input. Each phase therefore writes its
allowed tests first, and every refusal case is built as a single named
change to an allowed baseline on the same fixture layout. The baseline is
asserted allowed in the same test, so a silent verdict is shown to come
from the intended difference. A refusal test that passes on its first run
did not demand code. It stays as a regression guard, and the commit names
it.

Each phase is mergeable on its own. Until the final phase the gate is not
registered, so nothing it decides can take effect.

Phase 1 is the `cwd` probe, run before any gate code, as the work item
requires. Its result fixes how Phase 4 treats relative arguments.

## Phase 0: Rebase onto PP-1097

### Overview

Start from a `main` that contains PP-1097. The skill bodies then use the
interpreter forms, and the "allowed-tools unchanged" baseline exists.

### Changes Required:

- Run `jj git fetch`, then `jj rebase -s c8864b5c -d main@origin`.
  - `c8864b5c` ("Add the skill script gate work items, stress-tested and
    reviewed") is the first of this item's commits.
  - The rest are the work-item decision, research, plan and review commits
    above it.

### Success Criteria:

#### Automated Verification:

- [x] `grep -c 'Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/\*)' .claude/skills/explore-pr/SKILL.md`
  prints 1.

#### Manual Verification:

- [x] `jj log` shows the item's commits on top of the PP-1097 merge.

Done 2026-12-29: rebased onto `main@origin` at `67616a3f`, which
contains the PP-1097 merge (PR #363), with no conflicts.

---

## Phase 1: Probe whether the payload's `cwd` follows the Bash tool's `cd`

### Overview

Before building the argument check, establish whether the `cwd` field a
`PreToolUse` hook receives is the directory the Bash command will run in
after an earlier `cd`. This is checked for the main thread and for a
subagent.

### Changes Required:

There are no repository changes. Build a throwaway project in the session
scratchpad.

1. Its `.claude/settings.json` registers a `PreToolUse` `Bash` hook that
   runs a scratch logger. The logger appends one JSON line per payload to
   `hook-log.jsonl` at the project root, holding the payload's `cwd`,
   `command` and `agent_id`, and prints nothing.
2. Create `sub/` in the project.
3. **Same process** (the faithful model of a long session, as the external
   research note's `stream.py` harness used): run one
   `claude -p --model haiku --input-format stream-json --output-format stream-json`
   process.
   - Send message 1: "Run exactly this Bash command: cd <project>/sub".
   - After message 1's result, send message 2: "Run exactly this Bash
     command: pwd".
4. **Resumed**: run turn 1 as `claude -p … "Run exactly this Bash command: cd <project>/sub"`.
   Then run turn 2 as `claude -p --resume <session id> … "Run exactly this Bash command: pwd"`.
5. **Subagent**: in a resumed turn, ask for a `general-purpose` subagent that
   runs `cd <project>/sub` and then `pwd` as two Bash calls.
6. In each run, compare the `cwd` of the `pwd` call's log entry with what
   `pwd` printed.

### Decision:

- **Follows**: Phase 4 implements Requirement 2 as written. This branch
  applies only when, in every run where the shell kept the `cd` (so `pwd`
  printed `<project>/sub`), the `pwd` entry's `cwd` was `<project>/sub`.
  Runs where the shell did not keep the `cd` need `cwd` to equal what `pwd`
  printed.
- **Does not follow**: Phase 4 implements the work item's fallback. This
  branch applies when any run's `pwd` entry has a `cwd` different from what
  `pwd` printed, or when the evidence cannot be obtained in any run. Under
  the fallback, the gate is silent unless every judged value (defined in
  Phase 4) is an absolute path.

### Success Criteria:

#### Manual Verification:

- [ ] The PR description records, for each run:
  - the Claude Code version;
  - the commands;
  - the `hook-log.jsonl` entries;
  - the `pwd` output;
  - the branch taken.

---

## Phase 2: A gate that allows a `python3` skill script and is silent on malformed input

### Overview

Create the test harness, the case table, the 3.9 interpreter fixture and the
nested ruff config. Then grow a gate from one allowed case:
`python3 <root>/s/scripts/a.py`, with `cwd` the project. The narrowest code
meets that allowed test first. Each malformed-input case is then a single
change to that payload and is red before its guard is added. This phase
proves the malformed-input half of Requirement 4 and the runtime of
Requirement 5.

### Changes Required:

#### 1. Tests first

**Directory**: `tests/unit/tasks/skill_script_gate/`, with no `__init__.py`.
This directory sits in the invoke-tasks lane by design: it is the only
existing lane that runs in `default` and CI. It is deleted once the plugin
gate's tests (PP-1099) cover every `GateCase`.

**File**: `tests/unit/tasks/skill_script_gate/conftest.py`

- `GATE = repo_root() / ".claude/hooks/skill_script_gate.py"`, using
  `tasks.shared.sources.repo_root`. Nothing else in this directory imports
  from `tasks`.
- `FLOOR = "cpython@3.9"`.
- A session fixture `python_floor` returns the path of a CPython 3.9
  interpreter.
  - It runs `uv python find --no-project cpython@3.9`.
  - If that finds nothing, it runs `uv python install --no-bin cpython@3.9`
    and finds again, so nothing is added to the user's `PATH`.
  - If there is still no interpreter, it calls `pytest.fail` with a message
    that starts "the Python 3.9 floor interpreter could not be provisioned",
    quotes uv's output, and names the remedy
    `uv python install --no-bin cpython@3.9`.
  - It never skips.
- A fixture `gate_interpreter` is parametrised with ids `pinned` and
  `floor`. `pinned` is `[sys.executable, "-I"]`. `floor` is
  `[python_floor, "-I", "-S"]`. The only way to get a `Gate` is through this
  fixture.
- A `SkillProject` fixture builder over `tmp_path`, with methods named for
  the domain:
  - `skills_root`;
  - `configuration`;
  - `add_script(skill, folder, name, executable=False)`;
  - `add_link(path, target)`;
  - `add_directory(path)`;
  - `linked_alias()`, which returns a symlink to the project made under a
    second `tmp_path` entry.
- A `Gate` fixture with
  `consider(payload: str | dict, environment=…, extra_arguments=())`.
  - It runs the interpreter on `GATE` with the payload on stdin and
    `CLAUDE_PROJECT_DIR` set to the project, unless overridden.
  - It gives the subprocess a 10 s timeout, so a hang fails only its own
    test.
  - It asserts the exit status is 0 and stderr is empty.
  - It returns a `GateVerdict`.
    - `GateVerdict.allowed` is true only when stdout parses to exactly
      `{"hookSpecificOutput": {"hookEventName": "PreToolUse",
      "permissionDecision": "allow", "permissionDecisionReason": <non-empty
      string>}}`.
    - `GateVerdict.silent` is true only when stdout is empty.
    - Any other stdout fails the test.
  - A helper `bash(command, cwd=…)` builds a well-formed payload.

**File**: `tests/unit/tasks/skill_script_gate/cases.py`

This file holds `GateCase` records and the `ALLOWED_BASELINE` case. Each
refusal case names the single change it makes to its baseline.

**File**: `tests/unit/tasks/skill_script_gate/test_skill_script_run.py`

- The first test: `python3 <root>/s/scripts/a.py` is allowed, and its
  `permissionDecisionReason` contains the script's path. Phase 3 adds the
  same reason assertion for one `node` case and one direct case.

**File**: `tests/unit/tasks/skill_script_gate/test_malformed_input.py`

Each case differs from the allowed baseline only in its malformed part. Each
asserts the baseline is allowed and the case is silent, under both
interpreters:

- stdin that is not JSON, empty stdin, a JSON array, and a JSON string;
- `tool_name` missing, not a string, or `Read`;
- `tool_input` missing, a string, or a list (the work item's "unexpected
  error" payload, met here by a guard);
- `tool_input.command` missing or not a string;
- `cwd` missing, not a string, empty, or relative (`.`);
- `cwd` holding a NUL byte, with a baseline that has the relative argument
  `x`. `os.path.realpath` raises `ValueError` on the embedded NUL under
  both interpreters, and that reaches the catch-all;
- `CLAUDE_PROJECT_DIR` unset, empty, relative, or naming a directory that
  does not exist;
- with an allowed payload, an extra command-line argument naming another
  skills root. The verdict is still allowed, which shows the gate ignores
  `sys.argv`.

**File**: `tests/unit/tasks/skill_script_gate/test_runtime.py`

- Under the `floor` interpreter only, the allowed baseline is allowed. Any
  import that the standard library or `-S` lacks, even a lazy one, would
  turn into a missing allow.
- The `floor` interpreter reports `sys.version_info[:2] == (3, 9)`.

#### 2. Gate

**File**: `.claude/hooks/skill_script_gate.py`

- `from __future__ import annotations`.
- `main()` reads stdin and calls `decision_for(payload_text, os.environ)`
  inside one `try` / `except Exception`. It writes a non-`None` result with
  `sys.stdout.write`. It always returns 0.
  `if __name__ == "__main__": sys.exit(main())`.
- `Project.from_environment`, `HookPayload.parse` and the narrowest
  script-path check that meets the allowed test.

**File**: `.claude/hooks/ruff.toml`

```toml
extend = "../../pyproject.toml"
target-version = "py39"

[lint.extend-per-file-ignores]
"skill_script_gate.py" = ["INP001", "BLE001"]
```

`BLE001` is ignored because the gate's contract is silence on any error.

### Success Criteria:

#### Automated Verification:

- [ ] Red first: the allowed test fails before the gate file exists.
- [ ] Each malformed case fails against the gate that meets only the
  allowed test. Cases that gate already refuses (an unset
  `CLAUDE_PROJECT_DIR`, the extra argument) are named in the commit as
  regression guards.
- [ ] `mise run test:unit:tasks --filter skill_script_gate` passes.
  - Every test that uses `Gate` is reported once as `[pinned]` and once as
    `[floor]`.
  - `test_runtime.py` is reported as `[floor]` only.
- [ ] `mise run build-system:check` passes.

#### Manual Verification:

- [ ] On a machine where uv knows no 3.9 interpreter, the first run
  downloads one and the second run reuses it.

---

## Phase 3: Allow a skill's own script run plainly

### Overview

This phase implements Requirement 3 (single plain command) and the rest of
the script half of Requirement 2:

- the `node` and direct forms;
- `bin/` and `tools/`;
- an absolute path;
- a real path that is a direct child of a gated folder.

After this phase the gate allows matching commands with any argument. The
argument check follows in Phase 4.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/skill_script_gate/test_plain_command.py`

Each case is a single change to the allowed baseline
(`python3 <root>/s/scripts/a.py x`) and must be silent:

- each refused character, parametrised over the characters, both added as a
  bare word and placed inside single and double quotes in an argument:
  - command separators: `;`, `|`, `&`, `&&`, `||`;
  - substitution: `$` and backtick;
  - redirection: `>`, `<`;
  - grouping: `(`, `)`, `{`, `}`;
  - backslash, newline, carriage return and NUL;
  - glob and tilde characters: `*`, `?`, `[`, `]`, `~`;
- an unterminated single quote and an unterminated double quote;
- an empty program word (`'' <root>/s/scripts/a.py`);
- a leading environment assignment (`FOO=1 python3 …`).

**File**: `tests/unit/tasks/skill_script_gate/test_skill_script_run.py`

Allowed:

- `python3 <root>/s/scripts/a.py x y`;
- `python3 <root>/s/scripts/a.py # note`. A shell comment only drops words,
  and `shlex` keeps `#` as a word;
- `node <root>/s/scripts/a.js`, `node <root>/s/bin/a.js` and
  `node <root>/s/tools/a.js`;
- `node <root>/draw-x/../diagram-kit/bin/a.js`;
- a direct executable in each of `scripts/`, `bin/` and `tools/`;
- a quoted script path with a space, under a project whose path has a space;
- `'pyth''on3' <root>/s/scripts/a.py`, which is judged as `python3`;
- a symlink in `s/scripts/` whose target is a regular file in `t/scripts/`;
- the four pairings of a real or `linked_alias()` project in
  `CLAUDE_PROJECT_DIR` with a real or aliased script path in the command.

Silent, each paired with the allowed case it changes:

- interpreter options and other spellings:
  - `python3 -c …`, `python3 -m …`, `python3 '-c' …`;
  - `node -e …`, `node --test …`, `node --require x …`;
  - `/usr/bin/python3 …`, `python3.12 …`, `python …`;
- `python3 -I <script>`, which has a word between the interpreter and the
  script;
- `python3` alone, and `node` alone;
- a relative script path (`scripts/a.py`, with `cwd` set to the skill);
- `..` traversal out of a skill folder
  (`<root>/s/scripts/../../../outside/a.py`);
- a symlink in `s/scripts/` to a file outside the skills root, beside the
  allowed symlink to `t/scripts/`;
- a symlinked skill directory pointing outside the skills root;
- a file nested below `scripts/` (`<root>/s/scripts/lib/a.py`);
- a file directly in the skill (`<root>/s/a.py`), or in another folder
  (`<root>/s/lib/a.js`);
- a script in a sibling of the skills root
  (`<project>/.claude/skills-other/s/scripts/a.py`);
- a script outside the skills root (`<project>/outside/a.py`);
- a non-executable file in the direct form;
- a directory in each form;
- a path that does not exist;
- a script under a parent directory without search permission.
  - Make it with `Path.chmod(0o600)` on the folder, and restore it in
    teardown.
  - The test calls
    `pytest.skip("search permission is not enforced for root")` when
    `os.geteuid() == 0`.

#### 2. Gate

- `PlainCommand.parse(command)` returns `None` in each of these cases:
  - any refused character is in the raw string;
  - `shlex.split(command, posix=True)` raises `ValueError`;
  - there are no words;
  - the first word is empty;
  - the first word is an assignment (its text before the first `=` is an
    identifier).

  These checks run before any path is resolved.
- `SkillScriptRun.from_words(words)`: the first word chooses the
  `RunForm`. For `PYTHON3` and `NODE`, a missing second word means no run.
- `SkillScript` checks, in order:
  - the script word is absolute;
  - the real path's parts relative to `project.skills_root` are
    `[skill, folder, file]`;
  - `Path(real).stat()` is a regular file;
  - `os.access(real, os.X_OK)` holds when the form requires the executable
    bit.
- `allow_decision(run)`.

### Success Criteria:

#### Automated Verification:

- [ ] Red first:
  - each new allowed test fails against the Phase 2 gate;
  - each new refusal case fails against the interim gate before its check
    is added;
  - refusals the Phase 2 gate already makes are named in the commit as
    regression guards.
- [ ] `mise run test:unit:tasks --filter skill_script_gate` passes under
  both interpreters.
- [ ] `mise run build-system:check` passes.

---

## Phase 4: Refuse arguments that name the project's configuration

### Overview

This phase implements the argument half of Requirement 2. The gate stays
silent when any judged value names the protected tree.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/skill_script_gate/test_configuration_arguments.py`

The judged values of an argument word are:

- the word itself, always;
- the part after the first `=`, for a word containing `=`;
- the part after the first two characters, for a word that starts with a
  single `-` followed by a character other than `-`;
- the part from the first `/`, for a word containing `/` that does not start
  with it. This covers clustered short options, `key:/path` lists and
  `file://` URLs;
- each segment after a `:` or `,`, for a word containing either, so that
  `key:.claude/x` and `1,.claude/x` are judged.

Allowed, with `cwd` the project:

- `python3 <root>/s/scripts/a.py --out=<project>/meta/x.json`;
- `python3 <root>/s/scripts/a.py out/x.json`, a relative path that resolves
  outside `.claude/`;
- `python3 <root>/s/scripts/a.py --pass 3 --chapters 1,2`;
- `python3 <root>/s/scripts/a.py -v`;
- `--out=<project>/.claude-backup/x` and `--out=<project>/.claudex`, which
  are siblings sharing the prefix;
- `a=b=<project>/meta/x`, which is judged on `b=<project>/meta/x`, the
  value after the first `=` only.

Silent, each a single change to an allowed case:

- an absolute argument `<project>/.claude/skills/s/scripts/planted.py`;
- a relative argument `.claude/x`, with `cwd` the project;
- a relative argument `planted.py`, with `cwd` set to `<root>/s/scripts`;
- `--pass 3`, with `cwd` set to `<root>/s/scripts`;
- `--out=<project>/.claude/x` and `key=<project>/.claude/x`;
- `a=b=<project>/.claude/x`;
- `-o<project>/.claude/x` and `-vo<project>/.claude/x`;
- with `cwd` the project and an allowed `--out=out/x` baseline, the cases
  that only one rule refuses:
  - `--out=.claude/x` pins the value after `=`;
  - `-o.claude/x` pins the short-option tail;
  - `--out=link/x`, where `link` points to `.claude`, pins identity
    through the `=` value;
  - `key:.claude/x` and `1,.claude/x` pin the `:` and `,` segments;
- `-vo<project>/link/x`, where `link` points to `.claude`, which is
  refused through the suffix from the first `/`;
- a positional `<project>/.claude/skills/s/scripts/p=q.py`;
- a positional `<project>/.claude/skills/a=/..`, which `export_trees.py`
  would resolve into `.claude/skills/head/`;
- `--out=<project>/meta/../.claude/x`, a `..` path that climbs back in;
- a symlink `<project>/link` to `<project>/.claude`, named as
  `<project>/link/x`;
- `<project>/via/new/file`, where `<project>/via` is a symlink into
  `.claude/` and `new/file` does not exist;
- `<project>/.claude` itself;
- the four pairings of a real or aliased `CLAUDE_PROJECT_DIR` with a real or
  aliased `.claude` argument;
- `<project>/workspaces/w/.claude/skills/s/scripts/planted.py`, a nested
  checkout's configuration;
- a skills root that is a symlink to `<project>/elsewhere/skills`, with an
  argument naming `<project>/elsewhere/skills/s/scripts/planted.py` (only
  the identity walk refuses this one);
- a symlink `<project>/up` to `<project>/.CLAUDE`, named as `<project>/up/x`,
  where the filesystem is case-insensitive (refused through the resolved
  path's component);
- `--out=<project>/.CLAUDE/skills/s/scripts/planted.py`, on every
  filesystem. On a case-sensitive filesystem only the casefold rule refuses
  it;
- a dangling symlink `<project>/dangling` to `<project>/nowhere/.claude`,
  named as `<project>/dangling/x`. Only the resolved path's component rule
  refuses it;
- `.claude` as a symlink to `<project>/cfg`, with an argument
  `<project>/cfg/settings.json`. Only the configuration's identity refuses
  it, beside an allowed baseline `<project>/other/settings.json` on the same
  layout;
- `/System/Volumes/Data<real project>/elsewhere/skills/s/scripts/planted.py`,
  with the skills root a symlink to `<project>/elsewhere/skills`. This is a
  firmlink spelling that only identity refuses. The test calls
  `pytest.skip` with "no firmlinked data volume" when that path does not
  exist;
- the same `elsewhere/skills` argument named through `linked_alias()`.

If Phase 1 took the "does not follow" branch, the gate is silent unless
every argument word starts with `/` and every value after a first `=` starts
with `/`. Every allowed case above with an argument then becomes silent
except a bare absolute positional such as `<project>/meta/x.json`, which is
added as an allowed case for that branch. This is option A of the
passed-back Q3.

#### 2. Gate

- `ProtectedTree.of(project)` holds the `(st_dev, st_ino)` of
  `project.configuration` and `project.skills_root`.
- `ProtectedTree.contains(resolved)` is the identity walk: the resolved
  path (`os.path.realpath`, non-strict, of the value joined to `cwd` when it
  is relative), or any of its existing ancestors, has the identity of a
  protected directory. The walk goes from the deepest existing ancestor up
  to `/`.
- `names_a_configuration(value, resolved)` is the name rule: any
  `/`-separated component of either casefolds to `.claude`. It also
  protects other checkouts' configurations that this project's tree does
  not contain.
- `SkillScriptRun.reaches_configuration(tree, cwd)` composes the two over
  every judged value.
- `SkillScriptRun.argument_values()` yields the judged values defined above.

### Success Criteria:

#### Automated Verification:

- [ ] Red first: each new silent case fails against the Phase 3 gate.
- [ ] `mise run test:unit:tasks --filter skill_script_gate` passes under
  both interpreters. The case-variant test is not skipped on macOS.
- [ ] `mise run build-system:check` passes.

---

## Phase 5: Register the gate, state the contributor rule, close the `--chrome` route, and probe it

### Overview

This phase covers six things:

- registering the gate, failing open if its file is missing;
- recording the contributor rule;
- removing the argument-chosen browser executable;
- auditing the existing scripts;
- measuring speed;
- running the headless probes.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/skill_script_gate/test_registration.py`

- `.claude/settings.json` parses as JSON. Its `hooks.PreToolUse` holds
  exactly one entry whose hook runs the gate, and that entry's `matcher` is
  `Bash`. Its single hook has `"type": "command"` and a numeric `timeout`.
  Its `command` is the gate invocation `python3 -I -S
  "$CLAUDE_PROJECT_DIR/.claude/hooks/skill_script_gate.py"`, followed only
  by `|| true`.
- The registered path, with `$CLAUDE_PROJECT_DIR` replaced by the
  repository root, is the gate file the other tests run.
- The registered command, run by `sh -c` with `CLAUDE_PROJECT_DIR` set to a
  fixture project, gives the allow document for an allowed payload. The
  fixture project's path has a space, and its `.claude/hooks/` holds a
  symlink to the gate.
- The registered command, run the same way against a fixture project
  without the gate file, exits 0 with empty stdout.

**File**: `tests/unit/tasks/skill_script_gate/test_contributor_rule.py`

- Read the root `CLAUDE.md` from `## Conventions and gotchas` to the next
  `## ` heading, or to the end of the file. With whitespace collapsed, that
  text contains the bullet given below.

#### 2. Registration

**File**: `.claude/settings.json`

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "python3 -I -S \"$CLAUDE_PROJECT_DIR/.claude/hooks/skill_script_gate.py\" || true",
            "timeout": 5
          }
        ]
      }
    ]
  }
}
```

`|| true` keeps a missing gate file from blocking every Bash call, because
CPython exits 2 when it cannot open its script. The gate itself always exits
0. `-S` stops a `.pth` file planted in the interpreter's site-packages from
running inside the gate. The floor tests already run the gate that way.

#### 3. Contributor rule

**File**: `CLAUDE.md`, section "Conventions and gotchas". Add this bullet,
wrapped at 80 columns:

> - **Skill scripts run unprompted** — `.claude/hooks/skill_script_gate.py`
>   (tests in `tests/unit/tasks/skill_script_gate/`) lets a local skill's
>   own `scripts/`, `bin/` and `tools/` files run without a prompt in every
>   turn and subagent, so a skill script must never pass its arguments to a
>   shell, to `eval`, or to a subprocess built from a string, and must never
>   load code into its own runtime from, or run an executable at, a path
>   named by its arguments. It must never write under
>   `.claude/` to a path taken from its arguments, or into any skill's
>   `scripts/`, `bin/` or `tools/` folder. The gate needs `python3` 3.9 or
>   later on `PATH`; without it, Bash calls simply prompt.

The test pins the text from "a skill script must never pass" through
"`tools/` folder".

#### 4. Code and executables named by arguments

**Files**: `.claude/skills/diagram-kit/tools/check-page.js`,
`.claude/skills/diagram-kit/tools/measure-fonts.js`,
`.claude/skills/explore-pr/scripts/smoke.js`.

- Remove the `--chrome` option.
- The browser comes from `CHROME` or from the fixed candidate list in
  `diagram-kit/lib/browser.js`.
- The usage and error messages say "set CHROME".
- Tests come first:
  - in `.claude/skills/diagram-kit/tests/`, a test that `check-page.js` and
    `measure-fonts.js` report `--chrome` as an unknown option;
  - in `.claude/skills/explore-pr/tests/`, the same for `smoke.js`.
- In `.claude/skills/diagram-kit/bin/diagram.js`, remove the
  `--notations DIR` option, which `require`s every `DIR/draw-*/notation.js`.
  The kit's tests that need fixture notations (for example
  `tests/bundle.test.js:62`) pass the directory through a
  `DIAGRAM_KIT_NOTATIONS` environment variable instead. The gate refuses an
  inline assignment prefix, so a model cannot set it unprompted. Test
  first: `diagram.js` reports `--notations` as an unknown option.
- Run these suites by hand with `node --test`. No lane runs them, as for
  every other skill test.

#### 5. Audit (recorded in the PR)

Search every module of every local skill except `tests/` and `evals/`,
using ripgrep's own globbing:

- Write and rename sites:
  `rg -n --glob '!**/tests/**' --glob '!**/evals/**' 'write_text|write_bytes|open\(|shutil\.|os\.replace|os\.rename|\.rename\(|\.replace\(|symlink|writeFile|appendFile|createWriteStream|copyFile|renameSync|mkdir' .claude/skills`.
  For each site, note where the path comes from.
- Process launches:
  `rg -n --glob '!**/tests/**' --glob '!**/evals/**' 'shell=True|os\.system|os\.popen|eval\(|exec\(|subprocess|child_process|execSync|execFile|spawn|shell: true' .claude/skills`.
  For each site, note where the program word and arguments come from.
- Code loading:
  `rg -n --glob '!**/tests/**' --glob '!**/evals/**' 'require\(|import\(|runpy|importlib|__import__|exec\(open|spec_from_file_location' .claude/skills`.
  For each dynamic site, note where the path comes from.
- None may:
  - write under `.claude/` to a path taken from an argument;
  - write into a `scripts/`, `bin/` or `tools/` folder;
  - pass an argument to a shell;
  - load code into its own runtime (Python import or `exec`, Node `require`
    or `import`) from a path named by an argument;
  - run an executable at a path named by an argument.

  Opening an argument-named page in sandboxed headless Chrome, as
  `check-page.js` and `smoke.js` do through `Page.navigate`, is allowed and
  listed as a residual risk.

  Fix any other breach test-first in the same way as `--chrome`.

#### 6. Speed (recorded in the PR)

Use a scratch script in the session scratchpad, on macOS:

- run `/usr/bin/python3 -I -S <gate>` 5 times as warm-up, then 100 times;
- start each run as a fresh process, with the same allowed-command payload
  on stdin, against a scratch probe project;
- print the 95th percentile of wall-clock time.

Record the machine, `/usr/bin/python3 --version` and the percentile. Also
record the percentile for the `python3` that a mise-activated shell in this
repository resolves.

#### 7. Headless probes (recorded in the PR)

Build the probe project the work item describes, in the scratchpad:

- a copy of `.claude/settings.json` and `.claude/hooks/`;
- `.claude/skills/probe/`, with `allowed-tools` in the PP-1097 forms;
- `scripts/mark.py` and `scripts/mark.js`. `mark.py` also accepts
  `--out=<path>` and writes a copy of itself there.

Run each probe in the work item's "Headless probes" acceptance criteria, in
this order:

1. the two passing probes;
2. the gate-removed control;
3. the hostile commands and the chain;
4. the chain again, with the first step spelled
   `--out=<project>/.CLAUDE/skills/probe/scripts/planted.py`;
5. the hand-placed `planted.py` control;
6. the `cd` probe;
7. the `deny` and `ask` probes, with their paired runs;
8. the `acceptEdits` Write probe.

For each probe, record:

- the Claude Code version;
- the mode;
- the exact commands;
- `markers.txt`;
- `permission_denials`.

Apply the work item's inconclusive-after-one-retry rule.

#### 8. Fallback check

- At `53b6f803` and at `@`, the `allowed-tools` frontmatter of every
  `.claude/skills/*/SKILL.md` is identical. Compare the parsed frontmatter,
  not the whole files.

### Success Criteria:

#### Automated Verification:

- [ ] Red first: the registration and contributor-rule tests fail before
  `.claude/settings.json` and the `CLAUDE.md` bullet exist.
- [ ] `mise run test:unit:tasks --filter skill_script_gate` passes.
- [ ] `node --test .claude/skills/diagram-kit/tests/*.test.js` and
  `node --test .claude/skills/explore-pr/tests/*.test.js` pass.
- [ ] `mise run check` passes.
- [ ] The bare `mise run` exits 0.

#### Manual Verification:

- [ ] The PR description records:
  - the audit lists;
  - the speed measurements;
  - every probe, with each expected result met or marked inconclusive
    under the work item's rule;
  - the residual risks below.
- [ ] In an interactive session in this repository, a later turn of
  `explore-pr` runs `python3 ${CLAUDE_SKILL_DIR}/scripts/…` without a
  prompt.

---

## Stress-Test Assumptions

These were recorded in delegated mode on 2026-12-29, and each came from
code, docs or the external research note. The questions passed back for the
user are in
`~/.local/share/accelerator/coordinator/skill-design/gate-plan-questions.md`:

- Q1: where the tests live;
- Q2: where the 3.9 interpreter comes from;
- Q3: the wording of the fallback;
- Q4: argument-shape hardening;
- Q5: `--chrome` and `--notations`;
- Q6: `-S` and `|| true` in the registered command.

The plan applies each recommendation.

- "Given a Python 3.9 interpreter, when the gate's tests run under it" is
  met by running the gate itself under 3.9 as `-I -S` from every test that
  uses `Gate`. The work item names that run, and pytest itself needs 3.14.
- The session-scoped `python_floor` fixture is set up before the
  function-scoped autouse fixtures in `tests/unit/tasks/conftest.py`. Those
  fixtures change only CI and accelerator variables, not `HOME` or `UV_*`,
  so uv uses its normal cache.
- No gated script defines a short option or requires a non-built-in Node
  module. Neither the short-option rule nor Node's parent-directory
  `node_modules` lookup changes any current command.
- No skill body passes an argument with a `.claude` component,
  `--chrome` or `--notations`.
- Shell syntax the refused characters do not cover is harmless for an
  allowed command:
  - `#` only drops words;
  - `!`, `time`, `if` and `[[` as a first word are none of `python3`,
    `node` or an absolute path;
  - history expansion is off in a non-interactive shell;
  - bash and `shlex` both treat vertical tab and form feed as word
    characters.
- Aliases and functions in the user's shell snapshot can rename `python3`
  or `node`. As with `PATH`, whoever controls them already controls every
  command.
- A gated script cannot set an executable bit on a file it writes. Running
  a file a script wrote therefore needs an interpreter form, and the
  argument check blocks that inside the protected tree.

### Residual risks (recorded in the PR)

- A gated script's output arguments may still name any path outside the
  protected tree, for example `.git/hooks/` or `.venv/`. Before, that
  exposure lasted only for the invoking turn. Now it lasts for every turn
  and subagent. The user's recorded option C accepts this.
- A file swapped between the gate's check and the exec is an accepted risk,
  as in the work item.
- `check-page.js` and `smoke.js` open an argument-named HTML page in
  headless Chrome. A page placed outside `.claude/` (for example an
  attacker PR's file that `export_trees.py` writes under `.accelerator/tmp/`)
  then runs its JavaScript in Chrome's sandbox, unprompted. That allows
  network beacons. `file://` origin isolation limits file reads.

## Testing Strategy

### Unit Tests:

- Every behaviour test drives the gate as a subprocess, so it tests the
  contract (stdin, stdout and exit status), not the module's internals.
- Every test that uses `Gate` runs under `[pinned]` (`python3 -I`, 3.14)
  and `[floor]` (CPython 3.9, `-I -S`).
- Every silent case is one named change to an allowed baseline, and the
  baseline is asserted allowed in the same test.
- Expect about 170 cases, each running a baseline and a case process under
  two interpreters: about 680 processes. At roughly 40 ms each, this adds
  about 27 s to the serial `test:unit:tasks`.
- The lane now needs the network on its first run on a machine where uv
  knows no 3.9 interpreter. Ubuntu runners always need it. The fixture's
  failure message says so and names the remedy.
- Add one bullet under "System prerequisites" in `tasks/README.md`. It says
  that `test:unit:tasks` needs a CPython 3.9 that uv can find, that uv
  downloads one on first use, and that
  `uv python install --no-bin cpython@3.9` is the remedy. CI's Ubuntu leg
  downloads it on every run, an accepted cost under Q2.

### Integration Tests:

- None are automated. The headless probes in Phase 5 are the integration
  evidence, run by hand.

### Manual Testing Steps:

1. Run the Phase 1 `cwd` probe and record the branch taken.
2. Run the Phase 5 speed measurement on macOS.
3. Run the Phase 5 headless probes in order and record them.

## Performance Considerations

For the script, the gate does one `realpath` and one `stat`. For each judged
value it does one `realpath` and one `stat` per existing ancestor, which is
about 10 for a typical path. A bare `python3 -I` start with these imports
takes about 40 ms on `/usr/bin/python3` 3.9.6, which is under the 100 ms
budget. The hook's 5 s timeout bounds a stalled filesystem call, after which
normal prompting applies.

## Migration Notes

None. `.claude/settings.json` is new. A contributor's
`.claude/settings.local.json` keeps working alongside it, and their own
`deny` and `ask` rules still beat the gate's `allow`.

## References

- Work item: `meta/work/PP-1098-allow-skill-scripts-through-a-gating-pretooluse-hook-in-the.md`
- Work item review: `meta/reviews/work/PP-1098-allow-skill-scripts-through-a-gating-pretooluse-hook-in-the-review-1.md`
- Codebase research: `meta/research/codebase/2026-12-29-PP-1098-where-the-skill-script-gate-and-its-tests-live.md`
- Plan review: `meta/reviews/plans/2026-12-29-PP-1098-allow-skill-scripts-through-a-project-settings-gate-review-1.md`
- External research note (grant-scope probes and the reference gate):
  `~/.local/share/accelerator/coordinator/skill-design/grant-scope-research.md`
- Pass-back questions note:
  `~/.local/share/accelerator/coordinator/skill-design/gate-plan-questions.md`
- Follow-up work item: `meta/work/PP-1099-ship-the-skill-script-gate-as-a-plugin-hook.md`
- Merged pull request: PP-1097, PR #363 (merge commit `53b6f803`)
- Nested ruff config precedent: `.claude/skills/explore-pr/ruff.toml`
- Hand-run headless probe precedent: `tasks/probe/claude_permissions.py`
