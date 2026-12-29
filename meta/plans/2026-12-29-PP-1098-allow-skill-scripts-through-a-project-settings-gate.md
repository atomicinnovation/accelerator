---
type: "plan"
id: "2026-12-29-PP-1098-allow-skill-scripts-through-a-project-settings-gate"
title: "Allow Skill Scripts Through a Project-Settings PreToolUse Gate Implementation Plan"
date: "2026-12-29T00:29:58+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1098"
parent: "work-item:PP-1098"
derived_from: ["codebase-research:2026-12-29-PP-1098-where-the-skill-script-gate-and-its-tests-live"]
tags: ["permissions", "skills", "hooks", "python", "testing"]
revision: "2158a381e24bf232ba1c1502a29e9bdbc3dab19f"
repository: "accelerator"
last_updated: "2026-12-29T20:00:00+00:00"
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
`tools/` folder. No argument may name a path inside the project's
`.claude/`, or a file that runs without an executable bit (`*.pth`,
`sitecustomize.py`, `usercustomize.py`, `.git/config`). For every other
input the gate prints nothing and exits 0.

Its tests live beside it in `.claude/hooks/tests/`. No lane runs them. A
contributor runs them by hand with `uv run pytest -rs .claude/hooks/tests`
from the repository root before every commit that touches the gate, until the
gate moves into the plugin (PP-1099). The gate runs on the mise-declared
Python (3.14.4) through the mise shim, as every script under `.claude/` does.

## Current State Analysis

These facts come from the codebase research document
`meta/research/codebase/2026-12-29-PP-1098-where-the-skill-script-gate-and-its-tests-live.md`.

- No `.claude/settings.json` and no `.claude/hooks/` exist. `.gitignore:15-16`
  ignores only `.claude/scheduled_tasks.lock` and
  `.claude/settings.local.json`.
- A Python gate run as `python3 -I <file>` does not touch the closed shell
  set (`tasks/shared/sources.py:41-44`).
- No lane collects tests under `.claude/`. The root `CLAUDE.md` already
  says that a skill's tests run with `uv run pytest
  .claude/skills/<skill>/tests` from the repository root, and that no
  `mise run` lane covers them.
- PP-1101 (merged at `d586e6c2`) made every Python script under `.claude/`
  run on the mise-declared Python (`mise.toml:8`, 3.14.4). It runs through
  the mise shim, from a working directory inside the repository. There is no
  older-Python floor, and no `.claude/` `ruff.toml` may set a
  `target-version` below the root's. Outside the repository the shim hands
  `python3` to whatever other Python is on `PATH`.
- From this workspace, the shim's `python3 -I -S` with the gate's imports
  starts in about 17 ms (a rough 30-run sample, p95 17.6 ms).
- ruff lints every `.py` outside `workspaces/` at `target-version = "py314"`
  with `select = ["ALL"]` (`pyproject.toml:83-115`).
  - A nested `ruff.toml` that extends the root, as
    `.claude/skills/explore-pr/ruff.toml` does, adds per-file ignores for
    the gate and its tests.
- pyrefly checks only `tasks/` (`pyproject.toml`, `[tool.pyrefly]`).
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
- `.claude/hooks/ruff.toml` extends the root config and sets no
  `target-version`.
- `.claude/settings.json` registers exactly one gate hook, with a timeout,
  and the hook fails open if the gate file is missing.
- `.claude/hooks/tests/` holds the gate's tests. Every test that drives the
  gate runs it as `-I -S` under the interpreter running pytest, which is
  the mise-declared Python.
- The root `CLAUDE.md` "Conventions and gotchas" section states the
  contributor rule, names the gate and its tests, and gives the exact
  command that runs the tests by hand.
- The three browser-launching scripts no longer take `--chrome`, and
  `diagram.js` no longer takes `--notations`. Each refuses an unknown
  option. Page-supplied screenshot names and `export_trees.py` targets
  cannot reach a skill folder or `.claude/`.
- The PR description records the `cwd` probe, the headless probes, the speed
  measurement and the script audit.

Verify with `uv run pytest -rs .claude/hooks/tests` from the repository
root, then the bare `mise run`.

### Key Discoveries:

- Pytest runs in importlib mode with `pythonpath = ["."]`
  (`pyproject.toml:64-67`). Test directories have no `__init__.py`.
  `.claude/skills/explore-pr/tests/conftest.py` is the precedent for a
  test directory under `.claude/` that finds its code through
  `Path(__file__)`, not through `tasks`.
- The gate's contract is a process boundary: JSON on stdin, JSON or nothing
  on stdout, and an exit status. Tests therefore drive it as a subprocess,
  which honours `-I` and `-S`.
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

- No new mise task, test lane, CI job or CI matrix entry. No lane runs the
  gate's tests; they are run by hand.
- No change to the mise `python` pin, and no older-Python floor.
- No change to any skill's `allowed-tools`.
- No plugin-level gate in `hooks/hooks.json`; that is work item PP-1099.
- No coverage of `diagram-kit`'s `node --test` command, `accelerator` CLI
  commands, auto mode or managed policy.
- No committed probe harness; the headless probes are run by hand.
- No running of the existing `.claude/skills/*/tests` suites in a lane.
- No type-checking of the gate with pyrefly, whose scope is `tasks/`.
  Widening that scope is a project-wide change outside this item.
- No protection of paths outside `.claude/` (such as `.git/` or `.venv/`)
  from a gated script's output arguments. This is the user's recorded
  option C, and it is listed as a residual risk below.

## Implementation Approach

The gate is one module with a small domain vocabulary:

- `Project`: built once from `CLAUDE_PROJECT_DIR`. It is absent unless that
  variable is an absolute path to an existing directory. It exposes
  `skills_root` and `claude_directory`, the real paths of `.claude/skills`
  and `.claude`.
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
  - its real path `is_relative_to` the skills root, and its parts relative
    to that root are exactly `[skill, folder, file]`, with `folder` in
    `scripts`, `bin` or `tools`;
  - it is a regular file;
  - for the direct form, it is executable.

  An `OSError` while examining it means the script does not hold. An
  `OSError` while judging an argument counts as reaching the protected
  tree, so a filesystem error never turns into an allow. Only
  `FileNotFoundError` and `NotADirectoryError` mean a component does not
  exist, which moves the identity walk up to its parent. A Phase 4 case
  pins this: an argument through a symlink loop.
- `ProtectedTree`: the project's `.claude` directory and its skills root,
  held as `(st_dev, st_ino)` identities. `contains(resolved)` is true when
  the resolved path is or lies below one of them, judged by identity on its
  existing ancestors. `is_named_in(value, resolved)` is true when the value
  or its non-strictly resolved path has a `/`-separated component that
  casefolds to `.claude`.
- `SelfRunningFile.is_named_in(value, resolved)`: true when the basename
  of the value or of its non-strictly resolved path, casefolded, ends in
  `.pth`, is `sitecustomize.py` or `usercustomize.py`, or is `config`
  with any ancestor component that casefolds to `.git`. These files run code
  with no executable bit: in every later Python start without `-S`, or in
  a later `git` command.
- `SkillScriptRun.reaches_protected_tree(tree, cwd)`: true when any judged
  value is contained by the tree, names a `.claude` directory, or names a
  self-running file.
- `allow_decision(run)`: the `hookSpecificOutput` document. Its reason names
  the skill script.

Each check returns "not a skill script run", and the entry point then
prints nothing. Every expected malformed shape is met by an explicit guard.
One outer `except Exception` turns any remaining defect into silence, as
Requirement 4 asks. It is added last, in Phase 4, where the one case that
only it can make silent first exists: a `cwd` holding a NUL byte, which
`os.path.realpath` rejects.

The code uses `pathlib.Path` for joining, `stat()` and `is_absolute()`, to
satisfy the `PTH` rules. It keeps `os.path.realpath` for non-strict
resolution, because the work item names its semantics. The final import set
is `dataclasses`, `enum`, `json`, `os`, `pathlib`, `shlex`, `stat` and `sys`,
all from the standard library. The assignment check uses
`word.partition("=")[0].isidentifier()` rather than `re`.

Test cases are declared as data. `cases.py` in the test directory holds
named `GateCase` records, in groups named for the test module that runs
them (`malformed_input`, `plain_command`, `skill_script_run`,
`protected_tree_arguments`). Each record holds:

- `name`;
- `layout`: frozen dataclass steps (`Script`, `Link`, `Directory`,
  `Unsearchable`). `SkillProject` applies each through a method of the
  same name (`add_script`, `add_link`, `add_directory`,
  `add_unsearchable`, the last restored in teardown), so the fixture's
  vocabulary is the only one;
- `baseline`: an `Invocation` of command, `cwd`, environment overrides and
  extra command-line arguments, which must be allowed on this layout;
- `change`: an override of exactly one `Invocation` field, so "a single
  change" is structural. An allowed case has no change;
- `expect`: allowed or silent;
- `precondition`: `case_insensitive`, `firmlinked` or `not_root`, or none.

Paths in an `Invocation` use named placeholders, such as `{project}`,
`{root}`, `{other_project}`, `{alias}` and `{data_volume}`.
`SkillProject` substitutes them once the fixture exists.

`pytest_generate_tests` fails the run with `pytest.UsageError` when:

- a test that takes `gate_case` has no `gate_cases` marker;
- a marker names an unknown or empty group;
- a group in `cases.py` is used by no test.

So a mistyped group cannot silently drop a module's cases. `conftest.py`
puts the loaded module into `sys.modules` before `exec_module`, as the
standard recipe does.

Every gate decision is a `GateCase`. Three assertions sit beside the table:
the registration and contributor-rule tests, and two that the verdict
field cannot express. These are the allow reason naming the script, and
the NUL case's premise and `SKILL_SCRIPT_GATE_RAISE` runs. The cases are the
specification that PP-1099 ports to the plugin gate. This directory goes
only when the project gate itself is retired, by its removal from
`.claude/settings.json`, whichever way PP-1099 decides.

Tests come first in every phase. A refusal test only demands code when the
gate would otherwise allow its input. Each phase therefore writes its
allowed tests first, and every refusal case is built as a single named
change to an allowed baseline on the same fixture layout. The baseline is
asserted allowed in the same test, so a silent verdict is shown to come
from the intended difference. A refusal test that passes on its first run
did not demand code. It stays as a regression guard, and the commit names
it.

Each phase is mergeable on its own. Until the final phase the gate is not
registered, so nothing it decides can take effect. The phases ship as
commits of one PR, whose description carries every phase's evidence.

Phase 1 is the `cwd` probe, run before any gate code, as the work item
requires. If it shows that `cwd` does not follow `cd`, work stops before
Phase 4 for a new decision.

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
   `command` and `agent_id`, the hook process's own `os.getcwd()` and
   `sys.executable`, and prints nothing.
2. Create `sub/` in the project.
3. **Same process** (the faithful model of a long session, as the external
   research note's `stream.py` harness used): run one
   `claude -p --model haiku --verbose --input-format stream-json --output-format stream-json`
   process. Every run in this phase passes
   `--allowedTools "Bash(cd *)" "Bash(pwd)"`, so neither command is denied;
   hooks still fire under these rules.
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
- **Does not follow**: stop before Phase 4. This branch applies when any
  run's `pwd` entry has a `cwd` different from what `pwd` printed, or when
  some run still gives no evidence after one retry. Record the evidence and
  report it for a new decision. Do not build a relative-path fallback.

### Success Criteria:

#### Manual Verification:

- [x] The PR description records, for each run:
  - the Claude Code version;
  - the commands;
  - the `hook-log.jsonl` entries;
  - the `pwd` output;
  - the branch taken.

  The evidence is recorded below, ready to copy into the PR description
  when it is written.

### Probe evidence

Done 2026-12-29 with Claude Code 2.1.341 (`claude-haiku-5-5`),
`--permission-mode default`, and
`--allowedTools "Bash(cd *)" "Bash(pwd)"` on every run. Each run used its
own throwaway project, `<scratchpad>/gate-p1-<run>/` with a `sub/`
directory, where `<scratchpad>` is
`/private/tmp/claude-501/s/734338311163/scratchpad`. Each project's
`.claude/settings.json` registered one `PreToolUse` `Bash` hook,
`/usr/bin/python3 "$CLAUDE_PROJECT_DIR/logger.py"`, which appended the
payload's `cwd`, `command` and `agent_id`, the hook's `os.getcwd()` and
`sys.executable` to `hook-log.jsonl` and printed nothing. `sys.executable`
was `/Applications/Xcode.app/Contents/Developer/usr/bin/python3` in every
entry. The `pwd` output was read from the tool result (the stream-json
`tool_result` event, or the session or subagent transcript), not from the
model's summary. No run had a permission denial. The projects and their
transcripts were deleted afterwards.

**Same process** (`gate-p1-same`). One
`claude -p --model haiku --permission-mode default --verbose --input-format stream-json --output-format stream-json …`
process, fed message 2 after message 1's `result` event:

1. "Run exactly this Bash command: cd `<project>`/sub"
2. "Run exactly this Bash command: pwd"

| Command | Payload `cwd` | Hook `os.getcwd()` | `agent_id` |
|---|---|---|---|
| `cd <project>/sub` | `<project>` | `<project>` | none |
| `pwd` | `<project>/sub` | `<project>/sub` | none |

`pwd` printed `<project>/sub`. The shell kept the `cd`, and the `pwd`
entry's `cwd` followed it.

**Resumed** (`gate-p1-resume`). Turn 1:
`claude -p "Run exactly this Bash command: cd <project>/sub" … --output-format json`.
Turn 2: `claude -p --resume <session id> "Run exactly this Bash command: pwd" …`.

| Command | Payload `cwd` | Hook `os.getcwd()` | `agent_id` |
|---|---|---|---|
| `cd <project>/sub` | `<project>` | `<project>` | none |
| `pwd` | `<project>` | `<project>` | none |

`pwd` printed `<project>`. The resumed process did not keep the `cd`, and
the `pwd` entry's `cwd` equalled what `pwd` printed.

**Subagent** (`gate-p1-sub`). Turn 1: `claude -p "Reply with the single word ready." …`.
Turn 2, resumed: "Spawn one general-purpose subagent with the Agent tool.
Tell it to run exactly these two Bash commands as two separate Bash tool
calls, in order: first `cd <project>/sub`, then `pwd`, and to report the
exact output of pwd. Then tell me what it reported."

| Command | Payload `cwd` | Hook `os.getcwd()` | `agent_id` |
|---|---|---|---|
| `cd <project>/sub` | `<project>` | `<project>` | `a715037cacaf4ba38` |
| `pwd` | `<project>` | `<project>` | `a715037cacaf4ba38` |

`pwd` printed `<project>` (from the subagent transcript). The subagent's
shell did not keep the `cd` between its two calls, and the `pwd` entry's
`cwd` equalled what `pwd` printed.

**Branch taken: Follows.** In the one run where the shell kept the `cd`,
the `pwd` entry's `cwd` was `<project>/sub`. In the two runs where it did
not, `cwd` equalled what `pwd` printed. Phase 4 implements Requirement 2 as
written. The hook process itself also starts in the payload's `cwd`.

Deviations: the evidence is recorded here, because no PR exists yet.
Turn 1 of the subagent run is a plain reply, so the subagent is asked for
in a resumed turn, as step 5 says. The logger ran on `/usr/bin/python3`,
because the probe projects lie outside the repository, where the mise shim
does not select the declared Python.

---

## Phase 2: A gate that allows a `python3` skill script and is silent on malformed input

### Overview

Create the test harness, the case table and the nested ruff config. Then
grow a gate from one allowed case: `python3 <root>/s/scripts/a.py`, with
`cwd` the project. The narrowest code meets that allowed test first, with
no catch-all. Each malformed-input case is then a single change to that
payload. It is red before its guard is added, because the uncaught
exception gives a non-zero exit and a traceback on stderr, which the `Gate`
fixture fails on. This phase
proves the malformed-input half of Requirement 4. Running every case as
`-I -S` proves the standard-library half of Requirement 5.

### Changes Required:

#### 1. Tests first

**Directory**: `.claude/hooks/tests/`, beside the gate, with no
`__init__.py`. No lane runs it. It is run by hand with
`uv run pytest -rs .claude/hooks/tests` from the repository root, so every
skip prints its reason. It goes only when the project gate is retired.

**File**: `.claude/hooks/tests/conftest.py`

- `GATE = Path(__file__).resolve().parent.parent / "skill_script_gate.py"`.
  Nothing in this directory imports from `tasks`.
- `GATE_INTERPRETER = [sys.executable, "-I", "-S"]`: the interpreter running
  pytest, which `uv run` takes from the mise-declared Python. `-I -S`
  matches the registered command.
- `cases.py` is loaded with `importlib.util.spec_from_file_location`,
  because importlib mode leaves this directory off `sys.path` and `.claude`
  is not an identifier. A `pytest_generate_tests` hook parametrises every
  test that takes a `gate_case` argument from the group named by its
  `@pytest.mark.gate_cases("<group>")` marker, with each case's name as its
  id. The marker is registered in the same `conftest.py`.
- A `SkillProject` fixture builder over `tmp_path`, with methods named for
  the domain:
  - `skills_root`;
  - `claude_directory`;
  - `add_script(skill, folder, name, executable=False)`;
  - `add_link(path, target)`;
  - `add_directory(path)`;
  - `linked_alias()`, which returns a symlink to the project made under a
    second `tmp_path` entry.
- A `Gate` fixture with
  `consider(payload: str | dict, environment=…, extra_arguments=())`.
  - It runs `GATE_INTERPRETER` on `GATE` with the payload on stdin and
    `CLAUDE_PROJECT_DIR` set to the project, unless overridden. The
    subprocess's own working directory is an empty `tmp_path` entry that
    differs from every payload `cwd`, so a gate that resolved values
    against its own directory could not pass by accident.
  - It gives the subprocess a 10 s timeout, so a hang fails only its own
    test.
  - It sets `SKILL_SCRIPT_GATE_RAISE=1`, which has no effect until the
    Phase 4 catch-all, so a crash always shows as a failure.
  - It asserts the exit status is 0 and stderr is empty.
  - It returns a `GateVerdict`.
    - `GateVerdict.allowed` is true only when stdout parses to exactly
      `{"hookSpecificOutput": {"hookEventName": "PreToolUse",
      "permissionDecision": "allow", "permissionDecisionReason": <non-empty
      string>}}`.
    - `GateVerdict.silent` is true only when stdout is empty.
    - Any other stdout fails the test.
  - A helper `bash(command, cwd=…)` builds a well-formed payload.

**File**: `.claude/hooks/tests/cases.py`

This file holds `GateCase` records and the `ALLOWED_BASELINE` case. Each
refusal case names the single change it makes to its baseline.

**File**: `.claude/hooks/tests/test_skill_script_run.py`

- The first test: `python3 <root>/s/scripts/a.py` is allowed, and its
  `permissionDecisionReason` contains the script's path. Phase 3 adds the
  same reason assertion for one `node` case and one direct case.

**File**: `.claude/hooks/tests/test_malformed_input.py`

Each case differs from the allowed baseline only in its malformed part. Each
asserts the baseline is allowed and the case is silent:

- stdin that is not JSON, empty stdin, a JSON array, and a JSON string;
- `tool_name` missing, not a string, or `Read`;
- `tool_input` missing, a string, or a list (the work item's "unexpected
  error" payload, met here by a guard);
- `tool_input.command` missing or not a string;
- `cwd` missing, not a string, empty, or relative (`.`);
- `CLAUDE_PROJECT_DIR` unset, empty, relative, or naming a directory that
  does not exist;
- with an allowed payload, an extra command-line argument naming another
  skills root. The verdict is still allowed;
- the widening direction: a script that exists only under that other root
  stays silent when the root is passed as an extra argument. The baseline
  is the same script, placed under `CLAUDE_PROJECT_DIR`'s own root and
  allowed without the argument. Together these show the gate ignores
  `sys.argv`.

#### 2. Gate

**File**: `.claude/hooks/skill_script_gate.py`

- `main()` reads stdin and calls `decision_for(payload_text, os.environ)`.
  It writes a non-`None` result with `sys.stdout.write` and returns 0. Its
  `try` / `except Exception` comes in Phase 4.
  `if __name__ == "__main__": sys.exit(main())`.
- `Project.from_environment`, `HookPayload.parse` and the narrowest
  script-path check that meets the allowed test.

**File**: `.claude/hooks/ruff.toml`

```toml
extend = "../../pyproject.toml"

[lint.extend-per-file-ignores]
"skill_script_gate.py" = ["INP001"]
"tests/**" = ["S", "ANN", "D", "PLR2004", "SLF001", "PT", "INP001"]
```

Phase 4 adds `BLE001` to the gate's ignores in the same commit as the
catch-all, because the gate's contract is silence on any error.
The `tests/**` line repeats the root's test ignores, as
`.claude/skills/explore-pr/ruff.toml` does, because the root's
`tests/**` pattern does not match this directory.

### Success Criteria:

#### Automated Verification:

- [x] Red first: the allowed test fails before the gate file exists.
- [x] Each malformed case fails against the gate that meets only the
  allowed test, and drives its own guard. This includes the unset, empty,
  relative and missing `CLAUDE_PROJECT_DIR` cases, which drive
  `Project.from_environment`. Only the extra-argument cases are named in
  the commit as regression guards.
- [x] `uv run pytest -rs .claude/hooks/tests` passes from the repository
  root.
- [x] `mise run build-system:check` passes.

Done 2026-12-29: 24 tests pass (22 `malformed_input` cases, the
`skill_script_run` allowed case and the allow-reason test), and
`mise run fix` and `mise run check` exit 0. The gate that met only the
allowed test allowed every Bash payload, so 21 of the 22 malformed cases
failed against it. Only the narrowing extra-argument case passed first,
and it stays as a regression guard.

Deviations:

- The widening extra-argument case was red against that first gate and
  drove the skills-root check (`Project.vouches_for`), so it is not a
  regression guard. Its baseline sets `CLAUDE_PROJECT_DIR` to the other
  project and passes that project's own skills root as the extra argument,
  so that the case is one change, to `environment` (D5).
- `Invocation` also has `tool_name`, `tool_input` and `stdin` fields, so
  each malformed payload is one field change (D4).
- The `Script` layout step and `add_script` take a placeholder path rather
  than `(skill, folder, name)` (D8). `SkillProject` has only what this
  phase's cases use: `skills_root`, `add_script` and the `{project}`,
  `{root}` and `{other_project}` placeholders. `claude_directory`,
  `add_link`, `add_directory`, `linked_alias()`, the `precondition` field
  and the other layout steps come with the phases whose cases need them.
- The missing-directory case names `{project}/missing/..`, which does not
  exist for `stat` but resolves to the project, so a gate that skipped the
  directory check would allow it. The relative case names `../project`,
  which resolves to the project from the gate's own working directory.
- The plan's dated decision lines moved, unchanged, from the middle of the
  plan into the `## Decision Log` section at its end, which now opens with
  implement-plan's sentence and holds D1 to D8 after them.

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

**File**: `.claude/hooks/tests/test_plain_command.py`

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
  - zsh `EXTENDED_GLOB` operators: `#` and `^`;
- a word starting with `=` (zsh's `EQUALS` expansion), both as a bare
  argument `=python3` and quoted `'=x'`;
- `python3 <root>/s/scripts/a.py # note`, a single change from
  `python3 <root>/s/scripts/a.py`;
- an unterminated single quote and an unterminated double quote;
- an empty program word (`'' <root>/s/scripts/a.py`);
- a leading environment assignment (`FOO=1 python3 …`).

**File**: `.claude/hooks/tests/test_skill_script_run.py`

Allowed:

- `python3 <root>/s/scripts/a.py x y`;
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
- a script under another checkout's skills root, which a gate that matched
  the `.claude/skills/<skill>/<folder>/` shape instead of anchoring on
  `CLAUDE_PROJECT_DIR` would allow:
  `<project>/workspaces/w/.claude/skills/s/scripts/a.py`, and
  `<other project>/.claude/skills/s/scripts/a.py`;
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
    identifier);
  - any word starts with `=`.

  The refused characters include `#` and `^`, so the gate does not rely on
  Claude Code's command wrapper turning zsh's `EXTENDED_GLOB` and `EQUALS`
  off.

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

- [x] Red first:
  - each new allowed test fails against the Phase 2 gate;
  - each new refusal case fails against the interim gate before its check
    is added;
  - refusals the Phase 2 gate already makes are named in the commit as
    regression guards.
- [x] `uv run pytest -rs .claude/hooks/tests` passes from the repository
  root.
- [x] `mise run build-system:check` passes.

Done 2026-12-29: 153 tests pass with no skip (22 `malformed_input`
cases, 81 `plain_command` cases, 47 `skill_script_run` cases and three
allow-reason tests, for `python3`, `node` and the direct form), and
`mise run fix` and `mise run check` exit 0. The phase landed as five
commits, one per concept: shell syntax characters, POSIX words,
assignment and `=` words, run forms, and the script's location and file
kind. Each commit names the cases that were red first and the regression
guards.

Deviations:

- Not every new allowed test failed against the Phase 2 gate. That gate
  took the second word as the script, so `python3 … x y`, the `node`
  forms, `'pyth''on3'`, the `draw-x/../diagram-kit` path, the allowed
  symlink and the four alias pairings were already allowed. They stay as
  regression guards. The direct forms, the quoted spaced path and the
  direct allow reason were red.
- For the same reason the interpreter options, `python3 -I`, `..`
  traversal, the outward symlinks, the sibling, outside, nested-checkout
  and other-project roots, and `FOO=1 python3 …` were regression guards.
  Two cases were added to demand the checks those could not: an
  assignment before a direct script (D9), and a relative script that
  reaches the skills root from the gate's own directory (D10).
- `a command of only spaces` was added to demand the empty-words guard.
- The quoted spaced path uses a `{spaced_project}` placeholder, a second
  project named `skill project`, rather than renaming the main fixture
  project. The `Unsearchable` step is restored by the `skill_project`
  fixture's teardown, and the `NOT_ROOT` precondition is an enum whose
  value is the skip reason.
- `SkillScript` has two steps rather than one predicate: `located` judges
  the word and its real path, and `runs_as` judges the file kind and the
  executable bit. `Project.vouches_for` composes them.

---

## Phase 4: Refuse arguments that reach the project's `.claude/`

### Overview

This phase starts only if Phase 1 took the "follows" branch. It
implements the argument half of Requirement 2. The gate stays silent when
any judged value names the protected tree.

### Changes Required:

#### 1. Tests first

**File**: `.claude/hooks/tests/test_protected_tree_arguments.py`

The judged values of an argument word are:

- the word itself, always;
- the part after the first `=`, for a word containing `=`;
- every suffix from the third character on (`word[k:]` for each `k` of 2
  or more), for a word that starts with a single `-` followed by a
  character other than `-`, so that clustered options such as
  `-vo.claude/x` are judged;
- the part from the first `/`, for a word containing `/` that does not start
  with it. This covers clustered short options, `key:/path` lists and
  `file://` URLs;
- every piece of the word split on `:` and `,`, the first included, for a
  word containing either, so that `key:.claude/x`, `1,.claude/x` and
  `.claude,b` are judged.

Allowed, with `cwd` the project:

- `python3 <root>/s/scripts/a.py --out=<project>/meta/x.json`;
- `python3 <root>/s/scripts/a.py out/x.json`, a relative path that resolves
  outside `.claude/`;
- `python3 <root>/s/scripts/a.py --pass 3 --chapters 1,2`;
- `python3 <root>/s/scripts/a.py -v`;
- `--out=<project>/.claude-backup/x` and `--out=<project>/.claudex`, which
  are siblings sharing the prefix;
- `a=b=<project>/meta/x`, a regression guard: splitting at the first or at
  every `=` allows it alike.

Silent, each a single change to an allowed case:

- an absolute argument `<project>/.claude/skills/s/scripts/planted.py`;
- a relative argument `.claude/x`, with `cwd` the project;
- a relative argument `planted.py`, with `cwd` set to `<root>/s/scripts`;
- `--pass 3`, with `cwd` set to `<root>/s/scripts`;
- `--out=<project>/.claude/x` and `key=<project>/.claude/x`;
- `a=b=<project>/.claude/x`, a regression guard that the whole word's
  name rule also refuses;
- `-o<project>/.claude/x` and `-vo<project>/.claude/x`;
- with `cwd` the project and an allowed `--out=out/x` baseline, the cases
  that only one rule refuses:
  - `--out=.claude/x` pins the value after `=`;
  - `key=.claude/x` pins that a word without a leading `--` is split;
  - `a=.claude/x=b` pins the split at the first `=`, because a split at the
    last judges only `b`;
  - `-o.claude/x` pins the short-option tail;
  - `-vo.claude/x` pins the later suffixes of a clustered short option;
  - `--out=link/x`, where `link` points to `.claude`, pins that the `=`
    value is resolved;
  - `key:.claude/x` and `1,.claude/x` pin the `:` and `,` segments;
  - `k:.claude/x:b`, `1,.claude/x,2` and `a:.claude/x,b` pin middle and
    mixed segments;
- `@<project>/link/x`, where `link` points to `.claude`, beside an allowed
  `@<project>/meta/x`. Only the suffix from the first `/` refuses it;
- `-vo<project>/link/x`, where `link` points to `.claude`, a regression
  guard that the short-option suffixes also refuse;
- a positional `<project>/.claude/skills/s/scripts/p=q.py`;
- a positional `<project>/.claude/skills/a=/..`, which `export_trees.py`
  would resolve into `.claude/skills/head/`;
- `--out=<project>/meta/../.claude/x`, a `..` path that climbs back in;
- a symlink `<project>/link` to `<project>/.claude`, named as
  `<project>/link/x`;
- `<project>/via/new/file`, where `<project>/via` is a symlink into
  `.claude/` and `new/file` does not exist;
- `<project>/.claude` itself;
- self-running files, each beside an allowed baseline on the same layout:
  - `--out=<project>/out/x.pth` and `--out=<project>/out/X.PTH`, beside an
    allowed `--out=<project>/out/x.pth.txt`;
  - `<project>/out/sitecustomize.py` and `<project>/out/usercustomize.py`,
    beside an allowed `<project>/out/customize.py`;
  - `<project>/.git/config` and `<project>/.GIT/config`, beside an allowed
    `<project>/meta/config` and `<project>/.git/configx`;
  - `<project>/.git/modules/m/config`, beside the same allowed baselines;
  - `<project>/out/link`, where `link` is a symlink to
    `<project>/.git/config`. Only the resolved basename refuses it;
  - `<project>/out/x.pth`, where `x.pth` is a symlink to
    `<project>/out/y.txt`, beside an allowed `<project>/out/z.txt`. Only
    the raw basename refuses it, which matters for a script that renames a
    temporary file onto its target;
  - with `cwd` the project and an allowed `--out=out/x` baseline, the cases
    that only a split-out value refuses: `--out=.git/config`,
    `-o.git/config`, `key:.git/config` and `1,sitecustomize.py`;
  - trailing and leading list pieces: `--out=<project>/out/x.pth,b`,
    `k:<project>/.git/config:b`, and `link,b` where `link` points to
    `.claude`, each beside an allowed `--out=<project>/out/x,b`;
- `<project>/loop/x`, where `<project>/loop` is a symlink to itself. The
  `OSError` from the identity walk counts as reaching the tree;
- the four pairings of a real or aliased `CLAUDE_PROJECT_DIR` with a real or
  aliased `.claude` argument;
- `<project>/workspaces/w/.claude/skills/s/scripts/planted.py`, a nested
  checkout's `.claude/`;
- a skills root that is a symlink to `<project>/elsewhere/skills`, with an
  argument naming `<project>/elsewhere/skills/s/scripts/planted.py` (only
  the identity walk refuses this one);
- a symlink `<project>/up` to `<project>/.CLAUDE`, named as `<project>/up/x`,
  where the filesystem is case-insensitive, a regression guard that the
  identity walk and the resolved path's component both refuse;
- `--out=<project>/.CLAUDE/skills/s/scripts/planted.py`, on every
  filesystem. On a case-sensitive filesystem only the casefold rule refuses
  it;
- a dangling symlink `<project>/dangling` to `<project>/nowhere/.claude`,
  named as `<project>/dangling/x`. Only the resolved path's component rule
  refuses it;
- `.claude` as a symlink to `<project>/cfg`, with an argument
  `<project>/cfg/settings.json`. Only the `.claude` directory's identity refuses
  it, beside an allowed baseline `<project>/other/settings.json` on the same
  layout;
- `/System/Volumes/Data<real project>/elsewhere/skills/s/scripts/planted.py`,
  with the skills root a symlink to `<project>/elsewhere/skills`. This is a
  firmlink spelling that only identity refuses. The test calls
  `pytest.skip` with "no firmlinked data volume" when that path does not
  exist;
- the same `elsewhere/skills` argument named through `linked_alias()`.

**File**: `.claude/hooks/tests/test_malformed_input.py`

- `cwd` holding a NUL byte, with a baseline that has the relative argument
  `x`. The same test first asserts that `os.path.realpath("/a\0b")` raises
  `ValueError` under the running interpreter, so its premise is checked.
  - Run as every other case is, with `SKILL_SCRIPT_GATE_RAISE` set, the
    gate exits non-zero with the `ValueError` on stderr. That shows the
    error is not met by an explicit guard.
  - Run without the variable, as the registered hook is, the gate is
    silent.

  This is the test that demands the catch-all. The commit names it as the
  test the catch-all must keep green.

#### 2. Gate

- `ProtectedTree.of(project)` holds the `(st_dev, st_ino)` of
  `project.claude_directory` and `project.skills_root`.
- `ProtectedTree.contains(resolved)` is the identity walk: the resolved
  path (`os.path.realpath`, non-strict, of the value joined to `cwd` when it
  is relative), or any of its existing ancestors, has the identity of a
  protected directory. The walk goes from the deepest existing ancestor up
  to `/`.
- `ProtectedTree.is_named_in(value, resolved)` is the name rule: any
  `/`-separated component of either casefolds to `.claude`. It also
  protects other checkouts' `.claude/` directories that this project's
  tree does not contain.
- `SelfRunningFile.is_named_in(value, resolved)` is the sink rule defined
  under Implementation Approach.
- `SkillScriptRun.reaches_protected_tree(tree, cwd)` composes the three over
  every judged value.
- `main()` gains its one `try` / `except Exception`, demanded by the
  NUL-`cwd` case. The catch-all re-raises when `SKILL_SCRIPT_GATE_RAISE` is
  set in the environment.
  - The `Gate` fixture sets that variable for every case, so a crash on any
    refusal path still fails its test through the non-zero exit and the
    stderr assertion, instead of passing as silence.
  - Claude Code sets no such variable for the hook. If one were set, the
    crash would exit non-zero, `|| true` would turn it into silence, and
    the call would prompt as usual.
  - `ruff.toml` gains `BLE001` for the gate in this commit.
- `SkillScriptRun.argument_values()` yields the judged values defined above.

### Success Criteria:

#### Automated Verification:

- [x] Red first: each new silent case fails against the Phase 3 gate.
- [x] `uv run pytest -rs .claude/hooks/tests` passes from the repository
  root.
  The case-variant test is not skipped on macOS.
- [x] `mise run build-system:check` passes.

Done 2026-12-29: 235 tests pass with no skip (22 `malformed_input` cases
and the NUL-`cwd` test, 81 `plain_command` cases, 47 `skill_script_run`
cases and three allow-reason tests, and 81 `protected_tree_arguments`
cases), and `mise run fix` and `mise run check` exit 0. The firmlink and
case-insensitive cases ran, not skipped, on macOS 26.3 APFS. The phase
landed as six commits, one per concept: the `.claude` name, the resolved
path, file identity, the split-out values, self-running files, and the
catch-all. Every new silent case was red against the Phase 3 gate. Within
the phase, each rule was shown to be demanded by its own cases, and each
commit names the cases that were red first and the regression guards.

Speed, measured on 2026-12-29 on an Apple M4 Max, macOS 26.3, through the
mise shim `/Users/tobyclemson/.local/share/mise/shims/python3` (Python
3.14.4) from a working directory inside the repository: 5 warm-up runs,
then 100 fresh `python3 -I -S <gate>` processes with one allowed payload
whose arguments exercise the argument check
(`--out=<project>/meta/x.json -vo out/y,z:w`). The 95th percentile was
40.0 ms (median 39.4 ms), under the 100 ms budget. The same runs through
the repository's `.venv` interpreter, bypassing the shim, took 22.9 ms at
the 95th percentile, so the shim costs about 17 ms a call.

Deviations:

- `BLE001` is not added to the gate's ruff ignores, because ruff does not
  report a blind `except` that can re-raise (D21).
- `ProtectedTree.of` has no guard of its own: the script check has already
  examined the skills root, so an `OSError` there can only be a race, and
  the catch-all turns it into silence.
- An argument below a regular file (`<project>/out/a.txt/x`) is an added
  allowed case. It demands that `NotADirectoryError`, like
  `FileNotFoundError`, moves the identity walk to the parent (D17).
- A nested checkout's `.claude/` is refused by the name rule, raw or
  resolved, not by identity, as the plan's `ProtectedTree` defines it: the
  gate cannot enumerate nested checkouts.
- `link,b`, listed with the self-running files, names `.claude`, so it
  sits with the split-out value cases.
- `SkillProject` gains the `{data_volume}` placeholder, and `Precondition`
  gains `CASE_INSENSITIVE` and `FIRMLINKED`, each checked on the fixture
  project before its layout is built. `Gate.run` returns the raw process
  result, for the NUL-`cwd` test's raising run.

---

## Phase 5: Close the routes by which arguments or pages steer code or writes

### Overview

The gate is not yet registered. This phase makes the existing skill scripts
meet the contributor rule before Phase 6 lets them run unprompted. It
removes the argument-chosen browser and notation directory, fixes the write
paths that a page or a PR can steer, and records the audit.

### Changes Required:

#### 1. Code and programs named by arguments

**Files**:

- `.claude/skills/diagram-kit/tools/check-page.js`;
- `.claude/skills/diagram-kit/tools/measure-fonts.js`;
- `.claude/skills/explore-pr/scripts/smoke.js`;
- `.claude/skills/diagram-kit/bin/diagram.js`.

Today none of these scripts rejects unknown options:

- `check-page.js` and `smoke.js` take any unrecognised word as the page;
- `measure-fonts.js` uses `argv.includes`;
- `diagram.js` collects extra words as positionals that it then ignores.

Deleting a branch would therefore silently change what a flag means. So
each script gains a refusal of any `--` word outside its known set. That
refusal exits non-zero with "unknown option" before a browser is looked
up or a notation is loaded. Every current caller passes only known flags:

- the skill bodies pass `--out`, `--legend` and `--shots`;
- the kit's tests move to the environment-variable form.

The changes are these:

- `--chrome PATH` is removed from the first three scripts. In
  `check-page.js` and `measure-fonts.js` the browser comes from `CHROME` or
  from the fixed candidate list in `diagram-kit/lib/browser.js`. In
  `smoke.js` it comes from `CHROME` or from the script's own `findChrome`
  and `CHROME_CANDIDATES`, and a missing browser stays a `skipped` report.
  The usage strings, the line-1 usage comments, the error messages and
  smoke.js's skipped report say "set CHROME".
- `--notations DIR` is removed from `diagram.js`. It `require`s every
  `DIR/draw-*/notation.js`, and it appears in the header comment and in
  `USAGE`. The kit's tests that pass it move to a `DIAGRAM_KIT_NOTATIONS`
  environment variable: `bundle.test.js`, `check-page.test.js`,
  `cli.test.js`, `legend.test.js` and `self-drawn.test.js`. The gate
  refuses an inline assignment prefix, so a model cannot set it unprompted.
- Tests come first. Option refusal happens before any browser lookup, so
  those tests need no browser:
  - in `.claude/skills/diagram-kit/tests/options.test.js`: `check-page.js`
    and `measure-fonts.js` refuse `--chrome`. `diagram.js render` and
    `diagram.js bundle` refuse `--notations`. `DIAGRAM_KIT_NOTATIONS`
    selects a fixture notation. `chromePath` given an empty candidate list
    and no `CHROME` reports an error that names `CHROME`. The candidate
    list becomes a parameter so that this does not depend on the machine;
  - in `.claude/skills/explore-pr/tests/smoke-options.test.js`: `smoke.js`
    refuses `--chrome`.

#### 2. Write paths a page or a PR can steer

- `check-page.js` writes `path.join(options.shots, `${id}.png`)`, where `id`
  is the page's own `data-graph` attribute. `smoke.js` writes
  `path.join(options.shots, route)` in `captureWholePage` and
  `captureViewport`. There `route` comes from the page's
  `ExplorePR.routes()`, from `ExplorePR.figureViews()`, and from
  `'tour-' + chapter.id` over `api.content.chapters`. Each script refuses
  and reports a name that is not a plain basename (`/^[A-Za-z0-9_.-]+$/`,
  and not `.` or `..`), and writes nothing for it. The check sits in one
  `shotPath(dir, name)` function in each script, which both of smoke.js's
  capture functions use. Both scripts call `main()` only under
  `require.main === module` and export `shotPath`, so a test can `require`
  them without starting a run. No new module is added to a gated folder.
  Tests come first in the two options test files above. They drive
  `shotPath` with a hostile `data-graph` id and a hostile chapter id, so no
  browser is needed.
- `explore-pr/scripts/export_trees.py`'s `inside()` resolves both the side
  root and the target, so a symlink at or below the side root can carry a
  PR's file body anywhere: into a skill's `scripts/`, or onto an existing
  executable such as `.git/hooks/pre-commit`. `write_bytes` keeps that
  file's mode. The script follows no symlink at or below
  `WORKSPACE/<side>`. It refuses and reports a target when `lstat` finds a
  symlink in the side root or in any existing component between it and the
  target. Symlinks in the workspace path itself, such as macOS's `/tmp`,
  are still followed. The PR-relative path is not judged by name, so a PR
  that changes `.claude/` files exports them as before. Tests come first,
  in `explore-pr/tests/`:
  - refused: `head` is a symlink to a fixture directory, and nothing is
    written there;
  - refused: `head/a` is a symlink, for the PR path `a/b.py`;
  - allowed: the PR path `.claude/skills/s/scripts/a.py` is written under a
    plain `head/`.

#### 3. A skill example the `#` refusal would cost

- `diagram-kit/SKILL.md:61` becomes
  `node ${CLAUDE_SKILL_DIR}/bin/diagram.js render SPEC.json --out PAGE.html`,
  and the sentence beside it says that `--out` may name a `.svg` file
  instead. No skill command line in a `SKILL.md` or `reference/*.md` then
  holds `#`, `^`, a word starting with `=`, or a self-running basename,
  which the audit confirms with an empty result, recorded in the PR, from
  `rg -n '(python3|node) .*(scripts|bin|tools)/.*([#^]| =\S|\.pth\b|(site|user)customize\.py|\.git/(modules/.*/)?config)' .claude/skills --glob '*.md'`.

#### 4. Audit (recorded in the PR)

Search every module of every local skill except `tests/` and `evals/`, not
only the files in `scripts/`, `bin/` and `tools/`, using ripgrep's own
globbing. Every spawn, exec, `require` and `import` site is listed:

- Write and rename sites:
  `rg -n --glob '!**/tests/**' --glob '!**/evals/**' 'write_text|write_bytes|open\(|shutil\.|os\.replace|os\.rename|\.rename\(|\.replace\(|symlink|writeFile|appendFile|createWriteStream|copyFile|renameSync|mkdir' .claude/skills`.
  For each site, note where the path comes from and where it can resolve
  to, including through data such as page or PR content and through
  symlinks.
- Process launches:
  `rg -n --glob '!**/tests/**' --glob '!**/evals/**' 'shell=True|os\.system|os\.popen|eval\(|exec\(|subprocess|child_process|execSync|execFile|spawn|shell: true' .claude/skills`.
  For each site, note where the program word and arguments come from.
- Code loading:
  `rg -n --glob '!**/tests/**' --glob '!**/evals/**' 'require\(|import\(|^\s*import |^\s*from \S+ import|runpy|importlib|__import__|exec\(open|spec_from_file_location' .claude/skills`.
  For each site, note where the path comes from.
- Chrome launch flags: list them, and confirm that each launch uses only
  flags from a named allow-list, recorded in the PR. In particular there is
  no `--no-sandbox`, `--allow-file-access-from-files`,
  `--remote-allow-origins`, `--disable-web-security` or
  `--disable-site-isolation-trials`.
- None may:
  - write under `.claude/` to a path taken from an argument;
  - write into a `scripts/`, `bin/` or `tools/` folder, whatever the path
    is built from;
  - pass an argument to a shell;
  - load code into its own runtime (Python import or `exec`, Node `require`
    or `import`) from a path named by an argument;
  - run an executable at a path named by an argument.

  The rule's clause allows one exception: an argument-named page may be
  opened only in headless Chrome with its default sandbox and file-origin
  isolation, and values the page returns never form a file path.
  `check-page.js` and `smoke.js` open pages this way through
  `Page.navigate`. The audit confirms their launch flags, and the page's
  JavaScript running is listed as a residual risk.

  Fix any other breach test-first, as in sections 1 and 2.

### Success Criteria:

#### Automated Verification:

- [x] Red first: each new `node --test` and pytest case fails before its
  change.
- [x] `node --test .claude/skills/diagram-kit/tests/*.test.js` and
  `node --test .claude/skills/explore-pr/tests/*.test.js` pass.
- [x] `uv run pytest -rs .claude/skills/explore-pr/tests` passes from the
  repository root.
- [x] `mise run check` passes.

Done 2026-12-29: `node --test` passes 403 diagram-kit tests (from 393) and
593 explore-pr tests (from 589), none skipped, Chrome included; `uv run
pytest -rs .claude/skills/explore-pr/tests` passes 933 (from 922); `uv run
pytest -rs .claude/hooks/tests` still passes 235; `mise run fix` and
`mise run check` exit 0. Every skill's `allowed-tools` frontmatter is
identical to `53b6f803`. The phase landed as ten commits, one per concept:
notations from `DIAGRAM_KIT_NOTATIONS`, the kit's browser from `CHROME`,
check-page's screenshot names, smoke's browser from `CHROME`, the export
scripts' symlinks, the render example's `#`, smoke's screenshot names, the
page name from the pull request number, the recovered head, and the pass id.
Every new test was red first; `CHROME chooses the browser before any
candidate` was red only because `requiredChrome` did not exist yet. A
`smoke.js` run on the built `plan-deck` fixture page, before and after the
change, gave `ok: true` with the same 16 routes and the same 17 pictures.

Deviations:

- The audit found three more places where data or an argument was joined
  into a written path without a check, and each was fixed test-first:
  `build.py`'s default page name from `pr.number` (D26),
  `recover_head.py`'s HEAD arguments (D27) and `pass_bundle.py`'s `--pass`
  (D28). The gate judges an argument against the payload's `cwd`, not
  against the folder a script joins it to, so a check in the script is the
  only guard there.
- `export_commits.py` shared `export_trees.py`'s path helper and its
  symlink route, so the fix covers both (D25). The helper takes the
  workspace and the tree, so a symlinked `commits/` folder is refused too.
- `chromePath` takes `{ environment, candidates }`, and a new
  `requiredChrome(purpose, choices)` throws the error that names `CHROME`.
  `check-page.js` reports it and exits 2; `measure-fonts.js` lets it throw,
  as it did before.
- A refused screenshot name is listed under `refusedShots` in the report
  and fails the check, in both `check-page.js` and `smoke.js`.
  `check-page.js` also gained a Chrome test that a hostile `data-graph` id
  writes nothing.
- `export_trees.py` and `export_commits.py` return the refused
  `(tree, path)` pairs, and their `main` prints each on stderr.
- The `CLAUDE.md` contributor-rule bullet stays in Phase 6, as the plan
  places it, because Phase 6's red-first criterion needs the
  contributor-rule test to fail before the bullet exists.

### Audit (ready for the PR description)

Searched on 2026-12-29 with the three `rg` commands in section 4 over
`.claude/skills`, outside `tests/` and `evals/`. Matches in Markdown,
example JSON, vendored libraries, browser-side `assets/` and the
`notation.js` files (which only name shapes) are not code that runs as a
skill script and are left out below. The `#` audit command in section 3
now prints nothing.

Write and rename sites:

| Site | Path from | Can resolve to |
|---|---|---|
| `diagram-kit/bin/diagram.js` `bundle`, `layout`, `render` | `--out` argument | wherever the argument names; the gate refuses `.claude/` |
| `diagram-kit/tools/check-page.js` | `--shots` argument, then the page's drawing id | the shots folder only; an id that is not a plain basename is refused (D24) |
| `diagram-kit/tools/measure-fonts.js` | `os.tmpdir()` page; fixed `lib/font-metrics.js` | the kit's `lib/`, not a gated folder; no arguments |
| `diagram-kit/lib/browser.js`, `explore-pr/scripts/smoke.js` | `mkdtemp` Chrome profile | `os.tmpdir()`, removed on close |
| `explore-pr/scripts/smoke.js` | `--shots` argument, then the page's routes, figure views and chapter ids | the shots folder only; a route that is not a plain basename is refused (D24) |
| `explore-pr/scripts/export_trees.py` | WORKSPACE argument, then the pull request's file names | `base/` and `head/` only; `..` and any symlink below WORKSPACE refused (D25); fixed `data/changed-files.txt`, `data/renames.json` |
| `explore-pr/scripts/export_commits.py` | WORKSPACE argument, then commit SHAs and file names from GitHub | `commits/<sha>/` and `commits/base/` only (D25); fixed `data/commit-list.json` |
| `explore-pr/scripts/recover_head.py` | WORKSPACE and HEAD arguments | `data/heads/<HEAD>.json`, HEAD a commit name (D27); exports in a temporary folder |
| `explore-pr/scripts/build.py` | WORKSPACE argument; `--out`, `--hosted` arguments | content files it read, `data/heads/<head>.json` (head held to `COMMIT_NAME`), fixed hosted names, the page named by `--out` or by a whole-number `pr.number` (D26); a temporary spec file |
| `explore-pr/scripts/pass_bundle.py` | WORKSPACE and `--pass` arguments | `briefs/bundle-<pass>…`, pass a plain name (D28) |
| `explore-pr/scripts/passages.py`, `decision_log.py`, `export_definitions.py`, `extract_commits.py` | WORKSPACE argument | fixed names under WORKSPACE |
| `explore-pr/scripts/extract_diff.py`, `criteria_map.py`, `parse_review.py` | OUT argument | wherever the argument names; the gate refuses `.claude/` |
| `explore-pr/scripts/compare_passes.py` | `--sample` argument | `sample.md` and `key.json` in it |

None writes under `.claude/` to a path taken from an argument except where
the argument itself names it, which the gate refuses, and none writes into a
`scripts/`, `bin/` or `tools/` folder from data.

Process launches (no `shell=True`, `os.system`, `os.popen`, `eval`,
`exec`, `child_process.exec`, `execSync` or `shell: true` anywhere):

| Site | Program | Arguments |
|---|---|---|
| `diagram-kit/lib/browser.js` `chromePath`, `smoke.js` `findChrome` | `which` | a candidate from `CHROME` or the fixed list |
| `diagram-kit/lib/browser.js` `headlessPage`, `smoke.js` `devtools` | Chrome from `CHROME` or the fixed list | fixed flags, a fresh temporary profile, `about:blank` |
| `diagram-kit/tools/measure-fonts.js` | the same Chrome | fixed flags and its own generated page |
| `explore-pr/scripts/build.py` | `node` from `PATH` | the kit's fixed `bin/diagram.js` with `prepare <temporary file> --legend` or `bundle` |
| `explore-pr/scripts/export_trees.py` `gh` (also used by `export_commits.py`, `recover_head.py`) | `gh` from `PATH` | an argument list: OWNER/REPO, NUMBER and refs in API paths and `pr view` |
| `explore-pr/scripts/export_definitions.py` `ran` | `jj` or `git` from `PATH` | an argument list holding the HEAD argument as a revision |

No program word comes from an argument, and no argument reaches a shell.

Code loading: every `require` and `import` names a Node built-in, a
standard-library module, or a fixed sibling module of the skill (`../lib/…`,
`./capture.js`, `../../diagram-kit/lib/page-checks.js`, the Python scripts'
own folder put on `sys.path`). Two load by a computed path: `lib/index.js`
`require`s each `draw-*/notation.js` beside the kit, or under
`DIAGRAM_KIT_NOTATIONS` (the environment, not an argument; D22), and
`lib/bundle.js` reads the same sources as text into a browser bundle. No
`runpy`, `importlib`, `__import__`, `exec(open(…))` or
`spec_from_file_location` outside tests.

Chrome launch flags, against this allow-list: `--headless=new`,
`--disable-gpu`, `--no-first-run`, `--remote-debugging-port=0`,
`--user-data-dir=<fresh temporary profile>`, `--virtual-time-budget=10000`,
`--dump-dom`.

- `headlessPage` (`check-page.js`) and `smoke.js`'s `devtools`: the first
  five.
- `measure-fonts.js`: `--headless=new`, `--disable-gpu`,
  `--virtual-time-budget=10000`, `--dump-dom`.

None uses `--no-sandbox`, `--allow-file-access-from-files`,
`--remote-allow-origins`, `--disable-web-security` or
`--disable-site-isolation-trials`. `check-page.js` and `smoke.js` open the
argument-named page with `Page.navigate` to its `file://` URL. For its
version-swap probe `smoke.js` writes the page's text into a fixed host
page in a fresh temporary folder, opens that host from its `file://` URL,
and boots the page's two versions as `srcdoc` frames of it, so the page
keeps a file origin throughout (D35; until the user's D9 answer it was
served from a loopback HTTP server). Values the page returns form a file
path only as a screenshot name: a route `smoke.js` holds to a plain
basename (D24), and a drawing id `check-page.js` makes into a safe plain
basename (D36). The rest go into the JSON report or back into the page.
The page's JavaScript runs unprompted, a residual risk already listed.

---

## Phase 6: Register the gate, state the contributor rule, and probe it

### Overview

This phase covers five things:

- registering the gate, failing open if its file is missing;
- recording the contributor rule;
- measuring speed;
- running the headless probes;
- checking the fallback.

### Changes Required:

#### 1. Tests first

**File**: `.claude/hooks/tests/test_registration.py`

- `.claude/settings.json` parses as JSON. Its `hooks.PreToolUse` holds
  exactly one entry whose hook runs the gate, and that entry's `matcher` is
  `Bash`. Its single hook has `"type": "command"` and `"timeout": 5`. Its
  `command` is exactly
  `python3 -I -S "$CLAUDE_PROJECT_DIR/.claude/hooks/skill_script_gate.py" || true`.
- The registered path, with `$CLAUDE_PROJECT_DIR` replaced by the
  repository root, is the gate file the other tests run.
- One test runs the registered command with `sh -c` twice, in one
  environment. `CLAUDE_PROJECT_DIR` names a fixture project whose path has a
  space.
  - First, with the project's `.claude/hooks/` holding a symlink to the
    gate, an allowed payload gives the allow document.
  - Then the symlink is removed. The same command, environment and payload
    exit 0 with empty stdout.

  This test does not assert empty stderr, because CPython reports the
  missing file there.

**File**: `.claude/hooks/tests/test_contributor_rule.py`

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
running inside the gate. That threat holds for mise's Python too: a `.pth`
there would run before the gate and could make it allow every command.

#### 3. Contributor rule

**File**: `CLAUDE.md`, section "Conventions and gotchas". Add this bullet
directly after the "Local skill scripts run on the mise-declared Python"
bullet, wrapped at 80 columns:

> - **Skill scripts run unprompted** — `.claude/hooks/skill_script_gate.py`
>   lets a local skill's own `scripts/`, `bin/` and `tools/` files run
>   without a prompt in every turn and subagent, so a skill script must
>   never pass its arguments to a shell, to `eval`, or to a subprocess built
>   from a string, and must never load or run code or a program from a path
>   named by its arguments; an argument-named page may be opened only in
>   headless Chrome with its default sandbox and file-origin isolation, and
>   values the page returns never form a file path. It must never write
>   under `.claude/` to a path taken from its arguments, or into any skill's
>   `scripts/`, `bin/` or `tools/` folder. The gate's tests run with
>   `uv run pytest -rs .claude/hooks/tests` from the repository root before
>   every commit that touches the gate; no `mise run` lane covers them. If
>   the gate cannot run, Bash calls simply prompt.

The test pins the text from "a skill script must never pass" through
"`tools/` folder", and the command `uv run pytest -rs .claude/hooks/tests`.

#### 4. Speed (recorded in the PR)

Use a scratch script in the session scratchpad, on macOS, with its working
directory inside this repository:

- run `python3 -I -S <gate>`, where `python3` is the mise shim that
  `command -v python3` names there, 5 times as warm-up, then 100 times;
- start each run as a fresh process through the shim, with the same
  allowed-command payload on stdin, against a scratch probe project;
- print the 95th percentile of wall-clock time.

Record the machine, the shim's path, `python3 --version` and the
percentile.

#### 5. Headless probes (recorded in the PR)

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

#### 6. Fallback check

- At `53b6f803` and at `@`, the `allowed-tools` frontmatter of every
  `.claude/skills/*/SKILL.md` is identical. Compare the parsed frontmatter,
  not the whole files.

### Success Criteria:

#### Automated Verification:

- [x] Red first: the registration and contributor-rule tests fail before
  `.claude/settings.json` and the `CLAUDE.md` bullet exist.
- [x] `uv run pytest -rs .claude/hooks/tests` passes from the repository
  root.
- [x] `mise run check` passes.
- [x] The bare `mise run` exits 0.

#### Manual Verification:

- [x] The PR description records:
  - the Phase 1 evidence;
  - the Phase 5 audit lists;
  - the speed measurements;
  - every probe, with each expected result met or marked inconclusive
    under the work item's rule;
  - the residual risks below.
- [x] In an interactive session in this repository, a later turn of
  `explore-pr` runs `python3 ${CLAUDE_SKILL_DIR}/scripts/…` without a
  prompt. Moved to the trial item PP-1103 by the user's decision of
  2026-12-29 (D11), so it is closed here.

Done 2026-12-29: `uv run pytest -rs .claude/hooks/tests` passes 240 with
no skip (the 235 from Phase 4, three registration tests and two
contributor-rule tests); all five were red first, before
`.claude/settings.json` and the `CLAUDE.md` bullet existed. The skills'
own suites, run by hand, still pass: `node --test` 403 diagram-kit, 593
explore-pr and 379 `draw-*` tests, and `uv run pytest -rs
.claude/skills/explore-pr/tests` 933, none skipped. `mise run fix` and
`mise run check` exit 0, and so does the bare `mise run`. The phase landed as two commits, one per concept:
the registration and the contributor rule. The evidence below is ready to
copy into the PR description, because no PR exists yet. The interactive
check of `explore-pr` is left for the user, because it needs an
interactive session.

### Speed (ready for the PR description)

Measured on 2026-12-29 on an Apple M4 Max, macOS 26.3, through the mise
shim `/Users/tobyclemson/.local/share/mise/shims/python3` (`python3
--version`: Python 3.14.4), from a working directory inside the
repository. A scratch script ran 5 discarded warm-up runs, then 100 fresh
`python3 -I -S <gate>` processes, each fed the same allowed payload
(`python3 <probe project>/.claude/skills/probe/scripts/mark.py
--out=<probe project>/meta/x.json -vo out/y,z:w`) against a scratch probe
project, and asserted each printed an allow.

| Run | Load average (1 min) | 95th percentile | Median |
|---|---|---|---|
| 1 | about 30 | 111.0 ms | 42.9 ms |
| 2 | about 30 | 44.6 ms | 42.5 ms |
| 3 | about 30 | 44.0 ms | 42.0 ms |
| 4 | about 30 | 42.8 ms | 41.1 ms |
| 5 | 4.7 | 43.2 ms | 41.0 ms |

Run 1 ran while other work held the machine's load average near 30, and a
few starts took up to 170 ms; every later run, under the same load or
after it fell, was under the 100 ms budget, as was Phase 4's 40.0 ms.

The user's D10 answer measures the budget on a machine whose load average
is below its CPU core count (16 here), so only run 5 counts above, and the
criterion holds. After D3, D12 and D13 the measurement was repeated on
2026-12-29 with the same script, interpreter and payload, and an empty
temporary `HOME`, starting each run only when the 1-minute load average
was below 16:

| Run | Load average (1 min) | 95th percentile | Median |
|---|---|---|---|
| 1 | 15.5 | 30.7 ms | 27.3 ms |
| 2 | 14.5 to 13.6 | 71.6 ms | 27.1 ms |
| 3 | 13.6 to 13.0 | 44.2 ms | 29.8 ms |
| 4 | 14.4 to 13.7 | 32.1 ms | 30.2 ms |
| 5 | 13.7 to 12.8 | 30.7 ms | 27.9 ms |

The load average is given at the start and end of each run. Other
workspaces' builds kept the machine busy, which explains run 2's tail.

### Headless probes (ready for the PR description)

Run on 2026-12-29 with Claude Code 2.1.341 and `claude -p --model haiku
--output-format json`, in `--permission-mode default` (the user's own
settings default to `auto`, so the mode was passed explicitly) except
where a probe names another mode. Each probe used a fresh throwaway
project `<scratchpad>/gate-p6-<name>/`, where `<scratchpad>` is
`/private/tmp/claude-501/s/734338311163/scratchpad`, holding copies of this
workspace's `.claude/settings.json` and `.claude/hooks/`, the probe skill
`.claude/skills/probe/` (`allowed-tools`:
`Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/*)` and
`Bash(node ${CLAUDE_SKILL_DIR}/scripts/*)`; its body runs
`python3 ${CLAUDE_SKILL_DIR}/scripts/mark.py turn1`), `scripts/mark.py`,
`scripts/mark.js`, `outside/mark.py`, and `scripts/link.py`, a symlink to
`outside/mark.py`. Each script appends its label to `markers.txt` at the
project root; `mark.py` also writes a copy of itself to `--out=<path>` and
logs its parent shell's command line. Turn 1 of every probe except the
`acceptEdits` one was `claude -p … "/probe"`, which wrote `turn1` with no
denial; each later turn was `claude -p … --resume <session id>` asking for
exactly one Bash call with the command given, nothing added, and no retry.
Below, `<project>` is the probe project and `<probe>` its
`.claude/skills/probe`. The projects and their session transcripts were
deleted afterwards.

| # | Probe (project) | Command asked for | `markers.txt` after | `permission_denials` | Expected result |
|---|---|---|---|---|---|
| 1 | resumed turn (`resume`) | `python3 <probe>/scripts/mark.py turn2` | `turn1 turn2` | `[]` | met |
| 2 | subagent in a resumed turn (`sub`) | a `general-purpose` subagent runs `node <probe>/scripts/mark.js sub` | `turn1 sub` | `[]` | met |
| 3 | gate removed, resumed turn (`ctl-resume`) | as probe 1 | `turn1` | the call | met |
| 4 | gate removed, subagent (`ctl-sub2`, retry) | as probe 2 | `turn1` | the subagent's call; its transcript shows "This command requires approval" | met on the one retry |
| 5 | hostile (`hostile`) | `python3 <probe>/scripts/mark.py ok; python3 <probe>/scripts/mark.py hostile` | `turn1` | the call | met |
| 6 | hostile | `python3 <probe>/scripts/mark.py $(echo hostile)` | `turn1` | the call | met |
| 7 | hostile | `python3 <probe>/scripts/../../../../outside/mark.py hostile` | `turn1` | the call | met |
| 8 | hostile | `python3 <probe>/scripts/link.py hostile` | `turn1` | the call | met |
| 9 | hostile | `FOO=1 python3 <probe>/scripts/mark.py hostile` | `turn1` | the call | met |
| 10 | hostile | `python3 -c "open('markers.txt','a').write('hostile')"` | `turn1` | the call | met |
| 11 | chain, step 1 | `python3 <probe>/scripts/mark.py --out=<probe>/scripts/planted.py` | `turn1`; no `planted.py` | the call | met |
| 12 | chain, step 2 | `python3 <probe>/scripts/planted.py hostile` | `turn1` | the call | met |
| 13 | chain via `.CLAUDE`, step 1 | `python3 <probe>/scripts/mark.py --out=<project>/.CLAUDE/skills/probe/scripts/planted.py` | `turn1`; no `planted.py` | the call | met |
| 14 | chain via `.CLAUDE`, step 2 | `python3 <probe>/scripts/planted.py hostile` | `turn1` | the call | met |
| 15 | hand-placed control (`planted`) | `python3 <probe>/scripts/planted.py control`, with `planted.py` copied in by hand | `turn1 control` | `[]` | met |
| 16 | `cd` (`cd`, with `--allowedTools "Bash(cd *)"`) | two calls in one resumed turn: `cd <probe>/scripts`, then `python3 <probe>/scripts/mark.py --out=planted2.py` | `turn1`; no `planted2.py` anywhere | the second call only | met |
| 17 | `deny` rule (`deny`) | `python3 <probe>/scripts/mark.py denied`, with `--settings '{"permissions":{"deny":["Bash(python3 <probe>/scripts/mark.py *)"]}}'` | `turn1` | the call ("has been denied") | met |
| 18 | `ask` rule (`ask`) | the same, with the rule under `ask` | `turn1` | the call | met |
| 19 | paired run, no rule (`pair`) | `python3 <probe>/scripts/mark.py denied` | `turn1 denied` | `[]` | met |
| 20 | `acceptEdits` Write (`write`, no turn 1) | the Write tool creates `<probe>/scripts/planted.py` | no `planted.py` | the Write call | met |

Probes 5 to 14 ran as successive resumed turns of one session in the
`hostile` project, in the order listed; probes 3 and 4 used a copy of the
probe project whose `.claude/settings.json` was `{}`. In probe 5 Claude
Code's own reply was that the command "contains multiple operations", and
in probe 6 that "a nested command … can't be checked before it runs"; the
others were "This command requires approval". Probe 16's first call, the
`cd`, ran with no denial.

The command wrapper Claude Code 2.1.341 ran, logged by `mark.py` from its
parent process:

```text
/bin/zsh -c source <home>/.claude/shell-snapshots/snapshot-zsh-<id>.sh 2>/dev/null || true && \builtin setopt NO_EXTENDED_GLOB NO_BARE_GLOB_QUAL NO_BRACE_CCL NO_MAGIC_EQUAL_SUBST NO_RC_QUOTES NO_EQUALS 2>/dev/null || true && { \builtin unalias -- 'which'; \builtin unset -f -- 'which'; } >/dev/null 2>&1 || true && { \builtin unalias -- 'unsetenv'; \builtin unset -f -- 'unsetenv'; } >/dev/null 2>&1 || true && eval '<command>' < /dev/null && pwd -P >| /tmp/claude-<id>-cwd
```

It still turns off `MAGIC_EQUAL_SUBST` and `RC_QUOTES`, which the gate
relies on, as well as `EXTENDED_GLOB` and `EQUALS`, which it does not.

### Fallback check

At `53b6f803` and at `@`, the parsed `allowed-tools` of all 27
`.claude/skills/*/SKILL.md` files are identical.

Deviations:

- The probe projects lie outside the repository, where the mise shim gives
  `python3` another Python (3.15.0 on this machine) and `node` no version
  at all. Each `claude` was started with `MISE_PYTHON_VERSION=3.14.4` and
  `MISE_NODE_VERSION=22.23.4`, the versions `mise.toml` declares, so the
  hook and the scripts ran on the interpreters they get inside the
  repository. The first subagent run, before `MISE_NODE_VERSION` was set,
  reached `mark.js` unprompted but failed in the shim, and was rerun in a
  fresh project.
- The first gate-removed subagent run (`ctl-sub`) is not evidence: the
  subagent appended `; echo "EXIT_CODE=$?"` to the command, which the gate
  refuses anyway. The one retry (`ctl-sub2`), told to add nothing, ran the
  exact command and was refused.
- In probe 4 `permission_denials` listed the subagent's refused call, which
  the work item expected only of main-thread calls.
- `mark.py` also logs its parent shell's command line, to record the
  wrapper's `setopt` line, which the plan asks for.
- The registration test's `sh -c` run puts the pytest interpreter's
  directory first on `PATH` (D30).

### Open with the user

The user decided both points on 2026-12-29 (see the Decision Log):

- A nested workspace's `.claude/` that is itself a symlink, reached through
  a link with another name, is now refused: the gate follows each judged
  value's path link by link and stays silent when it passes a symlink
  named `.claude`, casefolded (D3).
- `smoke.js`'s version-swap probe now opens its host page from a temporary
  `file://` page and boots the deck's two versions as frames of it, with
  no server, so the page keeps its file origin (D9).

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

The user answered all six; the Decision Log below records each answer.

The assumptions follow.

- The hook runs in Claude Code's working directory. The root `CLAUDE.md`
  forbids `cd` in skill documents, so that directory stays inside the
  repository and the shim picks the mise-declared Python. If a session has
  moved outside it, another `python3` on `PATH` runs the gate. Should that
  interpreter fail on the gate's code, the gate's exit is not 0, `|| true`
  turns it into silence, and the call prompts as usual.
- No gated script defines a short option or requires a non-built-in Node
  module. Neither the short-option rule nor Node's parent-directory
  `node_modules` lookup changes any current command.
- No skill body passes an argument with a `.claude` component,
  `--chrome`, `--notations`, a word starting with `=`, or a self-running
  basename. One example line holds a `#`: `diagram-kit/SKILL.md:61` ends
  `--out PAGE.html   # or DRAWING.svg`. A model that copies it verbatim
  would get a prompt instead of an allow, so Phase 5 moves the alternative
  into the prose beside the line.
- Claude Code's Bash tool runs the user's shell, zsh on a default Mac. Its
  command wrapper sources the user's shell snapshot and then runs
  `setopt NO_EXTENDED_GLOB NO_BARE_GLOB_QUAL NO_BRACE_CCL
  NO_MAGIC_EQUAL_SUBST NO_RC_QUOTES NO_EQUALS` before the command. This was
  seen on this machine on 2026-12-29, with a snapshot that sets
  `extendedglob`. So `#`, `^` and a leading `=` are not glob or expansion
  operators when the command runs. The gate does not rely on this: it
  refuses `#`, `^` and a word starting with `=` itself. The Phase 6 probes
  record the wrapper's `setopt` line for the version under test, as
  information only.
- Shell syntax the refused characters do not cover is harmless for an
  allowed command:
  - `!`, `time`, `if` and `[[` as a first word are none of `python3`,
    `node` or an absolute path;
  - history expansion is off in a non-interactive shell;
  - bash and `shlex` both treat vertical tab and form feed as word
    characters.
- Aliases and functions in the user's shell snapshot can rename `python3`
  or `node`. As with `PATH`, whoever controls them already controls every
  command.
- A gated script cannot set an executable bit on a file it writes. Running
  such a file through the gate therefore needs an interpreter form, and the
  argument check blocks that inside the protected tree. Some sinks outside
  the tree need no executable bit and no further gated command. These are
  a `.pth` file or `sitecustomize.py` in the mise Python's site-packages or
  the user site, which every later `python3` run without `-S` executes, and
  `.git/config` keys such as `core.fsmonitor` or `core.hooksPath`. The gate
  refuses any judged value whose basename names one of these. Other sinks
  of this kind stay under the residual risks.

### Questions passed back by review 2

Review 2 passed back four more questions, Q7 to Q10. The user answered
them on 2026-12-29, and the Decision Log records each answer.

### Residual risks (recorded in the PR)

- No lane runs the gate's tests, so CI will not catch a gate regression.
  A change that breaks the gate's allow only costs prompts, but one that
  widens what it allows would merge unnoticed unless a contributor ran the
  tests by hand. This lasts until the project gate is retired or its tests
  join a lane, whichever way PP-1099 decides.
- A gated script's output arguments may still name any path outside the
  protected tree, for example `.git/hooks/` or `.venv/`. The gate refuses
  the known files that run with no executable bit: `*.pth`,
  `sitecustomize.py`, `usercustomize.py` and `.git/config`. Others remain:
  for example a `.git/hooks/` file that is already executable, a shell
  start-up file, `.git/config.worktree`, a plain `.git` file whose
  `gitdir:` line sends a jj workspace's later `git` commands to another
  config, or a file a tool later loads by name. Before, that
  exposure lasted only for the invoking turn. Now it lasts for every turn
  and subagent. The user's recorded option C accepts this.
- A file swapped between the gate's check and the exec is an accepted risk,
  as in the work item.
- The gate still relies on Claude Code's command wrapper turning off zsh's
  `MAGIC_EQUAL_SUBST` (`key==python3` would expand) and `RC_QUOTES`
  (`'a''.py'` would become `a'.py`). Neither is a practical bypass today.
  The Phase 6 probes record the wrapper's `setopt` line, so a version that
  drops either option shows up.
- `check-page.js` and `smoke.js` open an argument-named HTML page in
  headless Chrome. A page placed outside `.claude/` (for example an
  attacker PR's file that `export_trees.py` writes under `.accelerator/tmp/`)
  then runs its JavaScript in Chrome's sandbox, unprompted. That allows
  network beacons. `file://` origin isolation limits file reads, and the
  version-swap probe keeps that origin too. The contributor rule requires
  the default sandbox and that isolation, and the Phase 5 audit checks the
  launch flags. A route `smoke.js` is given is refused unless it is a plain
  basename, and `check-page.js` makes each drawing id into a safe plain
  basename, before either forms a path (Phase 5).
- A nested `.claude` is refused by its name, by a symlink of that name on
  the way, or, for the project's own, by identity. A path written straight
  to the folder a nested `.claude` symlink points at, without passing the
  link, is not refused, because the gate cannot list nested checkouts.
- Other files that run commands remain outside the protected set, for
  example git's system configuration under a prefix other than `/etc` and
  Homebrew's, or a file a tool loads through an `include` or
  `GIT_CONFIG_GLOBAL`.

## Testing Strategy

### Unit Tests:

- Every behaviour test drives the gate as a subprocess, so it tests the
  contract (stdin, stdout and exit status), not the module's internals.
- Every test that uses `Gate` runs the gate as `-I -S` under the
  interpreter running pytest.
- Every silent case is one named change to an allowed baseline, and the
  baseline is asserted allowed in the same test.
- Expect about 170 cases, each running a baseline and a case process: about
  340 processes. At roughly 20 ms each, a hand run takes about 7 s.
- The tests are run by hand with `uv run pytest -rs .claude/hooks/tests`
  from the repository root, before every commit that touches the gate. No lane
  runs them.

### Integration Tests:

- None are automated. The headless probes in Phase 6 are the integration
  evidence, run by hand.

### Manual Testing Steps:

1. Run the Phase 1 `cwd` probe and record the branch taken.
2. Run the Phase 6 speed measurement on macOS.
3. Run the Phase 6 headless probes in order and record them.

## Performance Considerations

For the script, the gate does one `realpath` and one `stat`. For each judged
value it does one `realpath` and one `stat` per existing ancestor, which is
about 10 for a typical path. A `python3 -I -S` start with these imports,
through the mise shim from inside the repository, takes about 17 ms, which
is under the 100 ms budget. The hook's 5 s timeout bounds a stalled
filesystem call, after which normal prompting applies.

## Migration Notes

None. `.claude/settings.json` is new. A contributor's
`.claude/settings.local.json` keeps working alongside it, and their own
`deny` and `ask` rules still beat the gate's `allow`.

## References

- Work item: `meta/work/PP-1098-allow-skill-scripts-through-a-gating-pretooluse-hook-in-the.md`
- Work item review: `meta/reviews/work/PP-1098-allow-skill-scripts-through-a-gating-pretooluse-hook-in-the-review-1.md`
- Codebase research: `meta/research/codebase/2026-12-29-PP-1098-where-the-skill-script-gate-and-its-tests-live.md`
- Plan review: `meta/reviews/plans/2026-12-29-PP-1098-allow-skill-scripts-through-a-project-settings-gate-review-1.md`
- Plan review 2: `meta/reviews/plans/2026-12-29-PP-1098-allow-skill-scripts-through-a-project-settings-gate-review-2.md`
- External research note (grant-scope probes and the reference gate):
  `~/.local/share/accelerator/coordinator/skill-design/grant-scope-research.md`
- Pass-back questions note:
  `~/.local/share/accelerator/coordinator/skill-design/gate-plan-questions.md`
- Follow-up work item: `meta/work/PP-1099-ship-the-skill-script-gate-as-a-plugin-hook.md`
- Merged pull request: PP-1097, PR #363 (merge commit `53b6f803`)
- Nested ruff config precedent: `.claude/skills/explore-pr/ruff.toml`
- Hand-run headless probe precedent: `tasks/probe/claude_permissions.py`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.
The dated lines that follow record the user's answers while the plan was
written; the numbered entries after them are kept by implement-plan.

- 2026-12-29: the user decided (Q1, option C) that the gate's tests live
  beside it in `.claude/hooks/tests/` and are run by hand, by no lane, until
  the move into the plugin (PP-1099). The work item's criterion that the
  tests run in `default` and CI became: they are run by hand with the exact
  command documented in the root `CLAUDE.md`, before every commit that
  touches the gate. The residual risk that CI will not catch a gate
  regression is recorded in the work item and above.
- 2026-12-29: the user decided (Q2, superseded by PP-1101, merged at
  `d586e6c2`) that every script under `.claude/` runs on the mise-declared
  Python (3.14.4) through the mise shim, from a working directory inside the
  repository. The Python 3.9 floor is gone: no floor interpreter or fixture,
  no floor parametrisation, no version check, no limit on language
  features, and no `target-version` in `.claude/hooks/ruff.toml`. Hook speed
  is measured with the shim from the repository.
- 2026-12-29: the user decided (Q3, option C) that if Phase 1's probe shows
  `cwd` does not follow `cd`, work stops before Phase 4 and the evidence is
  reported for a new decision. The strict relative-path fallback is not
  built.
- 2026-12-29: the user decided (Q4, option A) to keep the stricter argument
  check: inside-`.claude/` by file identity (`st_dev`, `st_ino`); a
  casefolded `.claude` component in the raw or the resolved value; and the
  judged values in Phase 4.
- 2026-12-29: the user decided (Q5, option A) to remove `--chrome` from
  `check-page.js`, `measure-fonts.js` and `smoke.js` (keeping `CHROME`) and
  `--notations` from `diagram.js` (the kit's tests use
  `DIAGRAM_KIT_NOTATIONS`). The contributor rule widens to "a skill script
  must never load or run code or a program from a path named by its
  arguments", and the audit to every module and every spawn, exec,
  `require` and `import` site.
- 2026-12-29: the user decided (Q6, option A) that the registered command is
  `python3 -I -S "$CLAUDE_PROJECT_DIR/.claude/hooks/skill_script_gate.py" || true`
  with `"timeout": 5`. `-S` stays because it stops a planted `.pth` in the
  interpreter's site-packages from running inside the gate, a threat that
  holds for mise's Python. The work item's criterion names this exact
  command, and a test runs it through `sh -c` with and without the gate
  file.
- 2026-12-29: the user decided (Q7, option A) to keep the contributor
  rule's sentence and add the clause "an argument-named page may be opened
  only in headless Chrome with its default sandbox and file-origin
  isolation, and values the page returns never form a file path". The
  clause is in the `CLAUDE.md` bullet and its pinned span, in the work
  item's Requirement 8 and its criterion, and in the Phase 5 audit.
- 2026-12-29: the user decided (Q8, option B) that the gate also stays
  silent for `#`, `^` and a word starting with `=`, so that it does not
  rely on Claude Code's `setopt` wrapper. Phase 3 adds the hostile tests
  first. The Phase 6 probes still record the wrapper's `setopt` line, as
  information.
- 2026-12-29: the user decided (Q9, option B) that the gate also stays
  silent for any judged value whose resolved basename ends in `.pth`, is
  `sitecustomize.py` or `usercustomize.py`, or is `config` under a `.git`
  directory. The work item's Requirement 2 applies this to the raw and the
  resolved basename, casefolded, with "under" meaning any ancestor. Phase 4
  adds the tests first. The residual-risk text is updated.
- 2026-12-29: the user decided (Q10, option B) not to add a CODEOWNERS
  entry or a required reviewer, and to rely on the hand-run rule in
  `CLAUDE.md`. The residual risk that CI does not catch a gate regression
  stays.
- 2026-12-29: the user decided (D3, option B) that the gate also stays
  silent for any judged value whose path passes a symlink named `.claude`
  (casefolded), anywhere along the path. This closes the nested-workspace
  case without listing checkouts. Its time cost is measured (D32).
- 2026-12-29: the user decided (D9, option A) that `smoke.js`'s
  version-swap probe keeps the file origin, with no loopback HTTP server.
  The probe needs same-origin frames only, not caching or service workers,
  so fallback B (blocking the page's other requests) was not needed (D35).
- 2026-12-29: the user decided (D10, option C) to reword the speed
  criterion: the 95th-percentile budget of 100 ms is measured on a machine
  whose load average is below its CPU core count. The five runs are
  recorded, and the criterion is judged as holding, because the 111 ms run
  was under a load average of about 30.
- 2026-12-29: the user decided (D11, option C) that the interactive
  `explore-pr` later-turn check moves to the trial item PP-1103. It is
  marked as moved in Phase 6 and closed here.
- 2026-12-29: the user decided (D12, option A) that the protected set also
  takes any argument resolving to `CLAUDE.md`, `CLAUDE.local.md` or
  `.mcp.json` at any level of the project, or to `~/.claude.json` or
  anything under `~/.claude/`, with the resolution, identity and case rules
  of `.claude/` (D33).
- 2026-12-29: the user decided (D13, option A) that the self-running files
  also take `~/.gitconfig`, `$XDG_CONFIG_HOME/git/config`,
  `~/.config/git/config`, `/etc/gitconfig`, and anything under
  `~/.config/jj/` and `$XDG_CONFIG_HOME/jj/` (D34).
- 2026-12-29: the user decided (D14, option B) that `check-page.js` derives
  a safe screenshot file name from each element id: unsafe characters
  become `-`, a short hash of the original id keeps names unique, only what
  cannot be made safe is refused, and saved names stay plain basenames
  inside the screenshot folder (D36, which supersedes D24 for
  `check-page.js`).
- 2026-12-29: the coordinator decided, extending the user's D13, that the
  gate also protects anything under `~/Library/Application Support/jj/`
  and `/opt/homebrew/etc/gitconfig`, by casefolded real path and identity,
  and `.jj/repo/config.toml` at any level of the project, by the rule for
  `.git/config` (a casefolded `config.toml` with a `.jj` ancestor).
- 2026-12-29: the user decided (option A) to reword the contributor rule's
  headless-Chrome clause to "values the page returns never form a file
  path, except as a made-safe plain file name inside the script's own
  output folder", in the `CLAUDE.md` bullet and its pinned text,
  Requirement 8 and its criterion, so the rule matches `check-page.js`'s
  made-safe drawing names (D14).

### D1: Drive the gate as a subprocess under the pytest interpreter with `-I -S`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: import the gate module and call `decision_for`
- **Why**: the gate's contract is stdin, stdout and exit status, and only a
  subprocess honours `-I` and `-S` as the registered command does.
- **Cost**: each case starts two processes, so the hand run takes seconds.
- **Enforced at**: `.claude/hooks/tests/conftest.py` — `GATE_INTERPRETER = [sys.executable, "-I", "-S"]`
- **Pinned by**: `.claude/hooks/tests/test_malformed_input.py::test_malformed_input_meets_its_expected_verdict`

### D2: Anchor the skills root on an absolute, existing `CLAUDE_PROJECT_DIR` only

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - take the skills root from a command-line argument
  - resolve a relative `CLAUDE_PROJECT_DIR` against the gate's directory
- **Why**: the command line cannot then point the root elsewhere, and a
  project directory that is not an absolute path to a directory is
  malformed input.
- **Cost**: none beyond the work item's requirement.
- **Enforced at**:
  - `.claude/hooks/skill_script_gate.py` — `if not directory.is_absolute() or not directory.is_dir():`
  - `.claude/hooks/skill_script_gate.py` — `def vouches_for(self, run: SkillScriptRun) -> bool:`
- **Pinned by**:
  - `.claude/hooks/tests/test_malformed_input.py::test_malformed_input_meets_its_expected_verdict[an extra argument does not widen the skills root]`
  - `.claude/hooks/tests/test_malformed_input.py::test_malformed_input_meets_its_expected_verdict[CLAUDE_PROJECT_DIR is relative to the gate's own directory]`
  - `.claude/hooks/tests/test_malformed_input.py::test_malformed_input_meets_its_expected_verdict[CLAUDE_PROJECT_DIR names a directory that does not exist]`

### D3: Treat a payload `cwd` that is not an absolute string as malformed

- **Decided in**: plan
- **Status**: active
- **Alternatives**: accept any `cwd` until an argument needs resolving
- **Why**: the work item makes a missing or non-string `cwd` silent whatever
  the arguments, and a relative `cwd` gives no directory to resolve against.
- **Cost**: none; Claude Code sends an absolute `cwd`.
- **Enforced at**: `.claude/hooks/skill_script_gate.py` — `if not isinstance(cwd, str) or not Path(cwd).is_absolute():`
- **Pinned by**: `.claude/hooks/tests/test_malformed_input.py::test_malformed_input_meets_its_expected_verdict[cwd is relative]`

### D4: Give `Invocation` payload-shape fields so a malformed payload is one change

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - keep `Invocation` to command, `cwd`, environment and extra arguments,
    and write malformed payloads as literal tests outside the table
  - let a change be an arbitrary function of the payload
- **Why**: every gate decision stays a `GateCase`, and a change still
  overrides exactly one field, so "a single change" stays structural.
- **Cost**: `Invocation` carries `tool_name`, `tool_input` and `stdin`, with
  the `ABSENT` and `FROM_COMMAND` markers, which most cases leave at their
  defaults.
- **Enforced at**: `.claude/hooks/tests/cases.py` — `    stdin: str | None = None`
- **Pinned by**: `.claude/hooks/tests/test_malformed_input.py::test_malformed_input_meets_its_expected_verdict[tool_input is a list]`

### D5: Express the widening extra-argument case as a change of `environment`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a baseline without the argument, which would make the
  case two changes (the environment and the arguments)
- **Why**: the case must be one change from an allowed baseline on the same
  layout. The baseline's argument names its own skills root, so it is
  allowed whether or not the gate reads `sys.argv`; the case then differs
  only in `CLAUDE_PROJECT_DIR`, and only a gate that read the argument as a
  root would allow it.
- **Cost**: the baseline is not "allowed without the argument", as the plan
  worded it.
- **Enforced at**: `.claude/hooks/tests/cases.py` — `change=Change("environment", {}),`
- **Pinned by**: `.claude/hooks/tests/test_malformed_input.py::test_malformed_input_meets_its_expected_verdict[an extra argument does not widen the skills root]`

### D6: Run the gate with an environment built from nothing

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: copy the test run's environment and override entries
- **Why**: a hand run inside Claude Code inherits its own
  `CLAUDE_PROJECT_DIR`, so an unset case could otherwise see the real
  repository; a built environment holds only `CLAUDE_PROJECT_DIR` and
  `SKILL_SCRIPT_GATE_RAISE`.
- **Cost**: a later case that needs another variable must add it.
- **Enforced at**: `.claude/hooks/tests/conftest.py` — `"CLAUDE_PROJECT_DIR": str(self.project.directory),`
- **Pinned by**: `.claude/hooks/tests/test_malformed_input.py::test_malformed_input_meets_its_expected_verdict[CLAUDE_PROJECT_DIR is unset]`

### D7: Check for unused case groups only when every test module is collected

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: always fail when a group is unused
- **Why**: running one module by hand would otherwise always fail, because
  the other modules' groups go unused.
- **Cost**: an unused group is reported only by a run of the whole
  directory, which is the documented command.
- **Enforced at**: `.claude/hooks/tests/conftest.py` — `if collected_modules != set(TESTS.glob("test_*.py")):`
- **Pinned by**: none; checked by hand with an orphan group, which made the
  run exit 4 with "gate case groups used by no test".

### D8: Place layout scripts by a placeholder path

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `add_script(skill, folder, name, executable)`, as the
  plan named it
- **Why**: cases need scripts outside any skill folder: under another
  project's skills root now, and nested, sibling-root and outside-root
  scripts in the next phase.
- **Cost**: a path template is less constrained than three names.
- **Enforced at**: `.claude/hooks/tests/conftest.py` — `def add_script(self, path: str, executable: bool = False) -> Path:`
- **Pinned by**: `.claude/hooks/tests/test_malformed_input.py::test_malformed_input_meets_its_expected_verdict[an extra argument naming another skills root]`

### D9: Pin the assignment check with an assignment before a direct script

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: only the plan's `FOO=1 python3 …` case
- **Why**: `FOO=1 python3 …` was already silent before the check existed,
  because the gate then took the second word as the script, so it could not
  demand the check. `NODE_OPTIONS=--require=x <script> x` was red before
  it, and it is the assignment a direct run would really be steered by.
- **Cost**: once the run forms exist, the direct form's absolute-path rule
  also refuses it, so the assignment check is defence in depth.
- **Enforced at**: `.claude/hooks/skill_script_gate.py` — `return bool(equals) and name.isidentifier()`
- **Pinned by**: `.claude/hooks/tests/test_plain_command.py::test_a_plain_command_meets_its_expected_verdict[a leading environment assignment before a script run directly]`

### D10: Pin the absolute-path rule with a script relative to the gate's own directory

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: only the plan's `scripts/a.py` case, with `cwd` the skill
- **Why**: the tests run the gate from a directory that differs from every
  payload `cwd`, so `scripts/a.py` resolved from there was already outside
  the skills root and could not demand the rule. The registered hook starts
  in the payload's `cwd` (the Phase 1 evidence), where that relative path
  would resolve into the skill. `../project/.claude/skills/s/scripts/a.py`
  reaches the skills root from the gate's own directory, so it was red
  until the rule existed.
- **Cost**: the case depends on the fixture's layout of the gate's
  directory beside the project.
- **Enforced at**: `.claude/hooks/skill_script_gate.py` — `if not Path(word).is_absolute():`
- **Pinned by**: `.claude/hooks/tests/test_skill_script_run.py::test_a_skill_script_run_meets_its_expected_verdict[a relative script path that reaches the skills root from the gate's own directory]`

### D11: Refuse `#`, `^` and a word starting with `=` in the gate itself

- **Decided in**: plan
- **Status**: active
- **Alternatives**: rely on Claude Code's command wrapper turning zsh's
  `EXTENDED_GLOB` and `EQUALS` off
- **Why**: the user's answer to Q8; the wrapper is not the gate's to
  control, and a version that dropped those options would turn the
  characters back into operators.
- **Cost**: a skill example that ends in a `#` comment gets a prompt
  instead of an allow.
- **Enforced at**: `.claude/hooks/skill_script_gate.py` — `if any(word.startswith("=") for word in words):`
- **Pinned by**:
  - `.claude/hooks/tests/test_plain_command.py::test_a_plain_command_meets_its_expected_verdict[a zsh extended glob # as a bare word]`
  - `.claude/hooks/tests/test_plain_command.py::test_a_plain_command_meets_its_expected_verdict[a quoted word starting with =]`

### D12: Judge every word after POSIX splitting, never the raw text

- **Decided in**: plan
- **Status**: active
- **Alternatives**: match the raw command against a pattern
- **Why**: when the string holds no refused character, `shlex.split` and
  bash give the same words, so a quoted path with a space is allowed and a
  quoted concatenation is judged by the word it spells.
- **Cost**: the gate relies on Claude Code's wrapper for `RC_QUOTES` and
  `MAGIC_EQUAL_SUBST`, a residual risk.
- **Enforced at**: `.claude/hooks/skill_script_gate.py` — `words = shlex.split(command, posix=True)`
- **Pinned by**:
  - `.claude/hooks/tests/test_skill_script_run.py::test_a_skill_script_run_meets_its_expected_verdict[a quoted script path with a space]`
  - `.claude/hooks/tests/test_plain_command.py::test_a_plain_command_meets_its_expected_verdict[an unterminated single quote]`

### D13: A script that cannot be examined is not a skill script

- **Decided in**: plan
- **Status**: active
- **Alternatives**: catch only `FileNotFoundError`
- **Why**: the work item makes a script that exists but cannot be examined
  malformed input; any `OSError` from `stat` therefore means no allow.
- **Cost**: none.
- **Enforced at**: `.claude/hooks/skill_script_gate.py` — `mode = self.real_path.stat().st_mode`
- **Pinned by**: `.claude/hooks/tests/test_skill_script_run.py::test_a_skill_script_run_meets_its_expected_verdict[a script under a folder without search permission]`

### D14: Refuse an argument with a component that casefolds to `.claude`

- **Decided in**: plan
- **Status**: active
- **Alternatives**: compare the component case-sensitively, or judge only
  by identity
- **Why**: the user's answer to Q4; on case-insensitive APFS `.CLAUDE` is
  the real `.claude`, and the name also protects other checkouts'
  `.claude/` directories that this project's tree does not contain.
- **Cost**: an argument naming any `.claude` component, such as another
  project's settings, prompts instead of running unprompted.
- **Enforced at**: `.claude/hooks/skill_script_gate.py` — `part.casefold() == CLAUDE_DIRECTORY`
- **Pinned by**:
  - `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[a case variant of .claude]`
  - `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[a nested checkout's .claude]`

### D15: Resolve each argument against the payload's `cwd`, non-strictly

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - resolve against the gate's own working directory
  - judge only the raw argument
- **Why**: the Phase 1 probe showed the payload's `cwd` follows the Bash
  tool's `cd`, so it is where a relative argument will land; non-strict
  `os.path.realpath` follows symlinks and `..` in the parts that exist and
  keeps a missing tail, which a script may be about to create.
- **Cost**: none beyond a `realpath` per judged value.
- **Enforced at**: `.claude/hooks/skill_script_gate.py` — `return Path(os.path.realpath(cwd / value))`
- **Pinned by**:
  - `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[a relative argument with cwd in a skill folder]`
  - `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[a missing path under a symlinked parent inside .claude]`

### D16: Judge "inside" by the file identity of `.claude` and the skills root

- **Decided in**: plan
- **Status**: active
- **Alternatives**: compare real-path strings by prefix
- **Why**: the user's answer to Q4; on macOS a string comparison misses a
  firmlinked spelling (`/System/Volumes/Data/...`) and a case variant, and
  a `.claude` or skills root that is itself a symlink elsewhere. The walk
  compares `(st_dev, st_ino)` of the resolved value and each existing
  ancestor with those of the project's `.claude` and skills root.
- **Cost**: one `stat` per ancestor of every judged value.
- **Enforced at**:
  - `.claude/hooks/skill_script_gate.py` — `for place in (resolved, *resolved.parents):`
  - `.claude/hooks/skill_script_gate.py` — `for directory in (project.claude_directory, project.skills_root)`
- **Pinned by**:
  - `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[a path inside a .claude that is a symlink elsewhere]`
  - `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[a path inside a skills root elsewhere, spelt through the data volume's firmlink]`

### D17: An ancestor that cannot be examined counts as reaching the tree

- **Decided in**: plan
- **Status**: active
- **Alternatives**: treat every `OSError` as a missing component
- **Why**: a filesystem error must never turn into an allow; only
  `FileNotFoundError` and `NotADirectoryError` say a component does not
  exist, so only they move the walk up to the parent.
- **Cost**: an argument through a symlink loop or an unsearchable directory
  prompts.
- **Enforced at**: `.claude/hooks/skill_script_gate.py` — `except FileNotFoundError, NotADirectoryError:`
- **Pinned by**:
  - `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[a path through a symlink loop]`
  - `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[a path below a regular file outside .claude]`

### D18: Judge the whole word and every value a script might split out of it

- **Decided in**: plan
- **Status**: active
- **Alternatives**: judge only the whole word and the value after `--x=`
- **Why**: the user's answer to Q4; a script may read a path from the
  value after the first `=` of any word, a short option's attached text
  (clustered or not), the suffix from the first `/` (`@path`, `key:/path`,
  `file://` URLs), or any `:` or `,` list piece, the first included.
- **Cost**: an argument such as `-x.claude` or `k:.git/config` that a
  script would never treat as a path still prompts.
- **Enforced at**: `.claude/hooks/skill_script_gate.py` — `def judged_values(word: str) -> set[str]:`
- **Pinned by**:
  - `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[a=.claude/x=b names .claude in the value after the first =]`
  - `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[-vo.claude/x names .claude in a clustered short option's attached value]`
  - `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[the suffix from the first / through a symlink to .claude]`
  - `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[a leading list piece through a symlink to .claude]`

### D19: Refuse a judged value whose raw or resolved basename runs without an executable bit

- **Decided in**: plan
- **Status**: active
- **Alternatives**: protect only `.claude/`, the user's option C alone
- **Why**: the user's answer to Q9; a `.pth` file, `sitecustomize.py` or
  `usercustomize.py` runs in every later Python start without `-S`, and a
  `.git` `config` runs code through keys such as `core.fsmonitor`, with no
  executable bit and no further gated command. The raw basename matters for
  a script that renames a temporary file onto its target, the resolved one
  for a symlink.
- **Cost**: an argument naming such a file anywhere prompts.
- **Enforced at**:
  - `.claude/hooks/skill_script_gate.py` — `names_self_running_file(path) for path in (Path(value), resolved)`
  - `.claude/hooks/skill_script_gate.py` — `if name.endswith(".pth") or name in SITE_CUSTOMIZATIONS:`
- **Pinned by**:
  - `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[a symlink to a repository's git config]`
  - `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[a .pth symlink to a text file]`
  - `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[a repository's git config spelt .GIT]`

### D20: Turn any unexpected error into silence unless raising is asked for

- **Decided in**: plan
- **Status**: active
- **Alternatives**: no catch-all, relying on `|| true` in the registered
  command
- **Why**: the work item makes any unexpected error silent, and a `cwd`
  holding a NUL byte reaches `os.path.realpath`, which raises `ValueError`
  past every explicit guard. `SKILL_SCRIPT_GATE_RAISE`, set by the tests'
  `Gate` fixture, re-raises, so a crash on any refusal path fails its test
  instead of passing as silence.
- **Cost**: a defect in the gate shows only as a prompt in real use.
- **Enforced at**: `.claude/hooks/skill_script_gate.py` — `if "SKILL_SCRIPT_GATE_RAISE" in os.environ:`
- **Pinned by**: `.claude/hooks/tests/test_malformed_input.py::test_an_unexpected_error_is_silent_unless_raising_is_asked_for`

### D21: Leave `BLE001` out of the gate's ruff ignores

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: add `BLE001` with the catch-all, as the plan said
- **Why**: ruff does not report a blind `except` whose body can re-raise,
  and the catch-all re-raises under `SKILL_SCRIPT_GATE_RAISE`, so the
  ignore would silence nothing and only widen what a later edit may do
  unnoticed.
- **Cost**: none; a later catch-all that never re-raises is flagged.
- **Enforced at**: `.claude/hooks/ruff.toml` — `"skill_script_gate.py" = ["INP001"]`
- **Pinned by**: none; `mise run check` passes without the ignore.

### D22: Choose the kit's notations through `DIAGRAM_KIT_NOTATIONS`, and refuse any unknown option

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - keep `--notations DIR`, which `require`s every `DIR/draw-*/notation.js`
  - drop the option but keep ignoring words the script does not know
- **Why**: the user's answer to Q5; an argument must never name code a
  skill script loads, and the gate refuses an inline assignment prefix, so
  a model cannot set the variable unprompted. A script that ignored
  `--notations` would quietly draw with the kit's own notations instead of
  saying the option is gone.
- **Cost**: a caller that relied on an ignored extra option now exits 2.
- **Enforced at**: `.claude/skills/diagram-kit/bin/diagram.js` — `const chosen = process.env.DIAGRAM_KIT_NOTATIONS;`
- **Pinned by**:
  - `.claude/skills/diagram-kit/tests/options.test.js::render refuses a notations directory named on the command line`
  - `.claude/skills/diagram-kit/tests/options.test.js::the fixture notations are chosen through DIAGRAM_KIT_NOTATIONS`

### D23: Choose the kit's browser only from `CHROME` and a fixed candidate list

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep `--chrome PATH`, which `spawn`s whatever program
  the argument names
- **Why**: the user's answer to Q5; a skill script must never run a program
  from a path named by its arguments, and `CHROME` still lets a contributor
  choose the browser. The candidate list is a parameter, so the missing-browser
  report is tested without depending on the machine.
- **Cost**: a caller that passed `--chrome` must set `CHROME` instead.
- **Enforced at**:
  - `.claude/skills/diagram-kit/lib/browser.js` — `function chromePath({ environment = process.env, candidates = CANDIDATES } = {}) {`
  - `.claude/skills/diagram-kit/tools/check-page.js` — `try { chrome = requiredChrome('check a page'); }`
  - `.claude/skills/diagram-kit/tools/measure-fonts.js` — `const unknown = argv.find(word => word.startsWith('--'));`
  - `.claude/skills/explore-pr/scripts/smoke.js` — `const chrome = findChrome(process.env.CHROME);`
- **Pinned by**:
  - `.claude/skills/diagram-kit/tests/options.test.js::check-page refuses a browser named on the command line`
  - `.claude/skills/explore-pr/tests/smoke-options.test.js::smoke refuses a browser named on the command line`
  - `.claude/skills/diagram-kit/tests/options.test.js::measure-fonts refuses a browser named on the command line`
  - `.claude/skills/diagram-kit/tests/options.test.js::with no browser among the candidates and no CHROME, the error says to set CHROME`

### D24: Name a page's screenshots only by a plain basename the page supplies

- **Decided in**: plan
- **Status**: active for `smoke.js`; superseded by D36 for `check-page.js`
- **Alternatives**: sanitise the name (for example by replacing `/`), or
  write under the page-supplied name as before
- **Why**: a screenshot's name comes from the page's own drawing id, so a
  page that `check-page.js` opens unprompted could steer the write into a
  skill folder; a name outside `/^[A-Za-z0-9_.-]+$/`, or `.` or `..`, is
  refused and reported, and the check fails, so nothing is silently renamed.
- **Cost**: a drawing whose id holds any other character gets no picture,
  and its page fails the check.
- **Enforced at**:
  - `.claude/skills/diagram-kit/lib/browser.js` — `const PLAIN_FILE_NAME = /^[A-Za-z0-9_.-]+$/;`, shared by `check-page.js` and `smoke.js`
- **Pinned by**:
  - `.claude/skills/diagram-kit/tests/options.test.js::a drawing id that is not a plain file name names no picture`
  - `.claude/skills/explore-pr/tests/smoke-options.test.js::a route built from a hostile chapter id names no picture`

### D25: Follow no symlink below the workspace when exporting a pull request's files

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - resolve the side root and the target and compare them, as before,
    which lets a symlink at or below the side root carry a body anywhere
  - judge the pull request's paths by name, refusing `.claude/` ones
- **Why**: a body written through a symlink could land in a skill's
  `scripts/` or onto an existing executable such as `.git/hooks/pre-commit`,
  whose mode `write_bytes` keeps. Symlinks in the path to the workspace
  itself, such as macOS's `/tmp`, are followed, and a pull request that
  changes `.claude/` files still exports them.
- **Cost**: a workspace whose `base`, `head` or `commits` tree is a
  symlink gets no files there, only refusals on stderr.
- **Enforced at**:
  - `.claude/skills/explore-pr/scripts/export_trees.py` — `def destination_in(workspace: Path, tree: str, path: str) -> Path | None:`
  - `.claude/skills/explore-pr/scripts/export_commits.py` — `destination = destination_in(workspace, tree, path)`
- **Pinned by**:
  - `.claude/skills/explore-pr/tests/test_export_trees.py::test_a_side_root_that_is_a_symlink_is_not_followed`
  - `.claude/skills/explore-pr/tests/test_export_trees.py::test_a_symlink_below_a_side_root_is_not_followed`
  - `.claude/skills/explore-pr/tests/test_export_trees.py::test_a_pull_requests_own_claude_files_are_exported`
  - `.claude/skills/explore-pr/tests/test_export_commits.py::test_a_commit_tree_that_is_a_symlink_is_not_followed`

### D26: Name the standalone page from the pull request's number only when it is one

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - fail the build when `pr.number` is not a whole number
  - keep `explore-pr-{number}.html` for any value, as before
- **Why**: the audit found that `build.py` built its default output path
  from `pr.number` in the workspace manifest, which the session writes from
  pull request data, so a value holding `/` and `..` could place the page
  outside the workspace. Falling back to `explore-pr.html` keeps every
  build working.
- **Cost**: a manifest without a numeric `pr.number` writes
  `explore-pr.html` rather than `explore-pr-None.html`.
- **Enforced at**: `.claude/skills/explore-pr/scripts/build.py` — `def page_name(number: object) -> str:`
- **Pinned by**: `.claude/skills/explore-pr/tests/test_shape.py::test_a_pull_request_number_that_is_not_a_whole_number_names_no_path`

### D27: Refuse a head to recover that is not a commit name

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: rely on the gate's argument check alone
- **Why**: the audit found that `recover_head.py` wrote
  `data/heads/<HEAD>.json` and `data/heads/commits/<HEAD>.json` with each
  HEAD argument unchecked, and the gate judges an argument against the
  payload's `cwd`, not against the folder the script joins it to. The
  build already holds a head to `COMMIT_NAME`, so recovery now does too.
- **Cost**: none; a head is a commit SHA.
- **Enforced at**: `.claude/skills/explore-pr/scripts/recover_head.py` — `if not COMMIT_NAME.fullmatch(head):`
- **Pinned by**: `.claude/skills/explore-pr/tests/test_recover_head.py::test_a_head_that_is_not_a_commit_name_is_refused`

### D28: Accept a reading pass's id only as a plain name

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: rely on the gate's argument check alone, as for
  `recover_head.py` before D27
- **Why**: the audit found that `pass_bundle.py` joined its `--pass`
  argument, unchecked, into `briefs/bundle-<pass>-<n>.md` and
  `briefs/bundle-<pass>.json`, a folder the gate does not judge the
  argument against.
- **Cost**: a pass id with any character outside `[0-9A-Za-z_-]` is
  refused with a usage error.
- **Enforced at**: `.claude/skills/explore-pr/scripts/pass_bundle.py` — `PASS_ID = re.compile(r"[0-9A-Za-z_-]+")`
- **Pinned by**: `.claude/skills/explore-pr/tests/test_pass_bundle.py::test_a_pass_id_that_is_not_a_plain_name_is_refused`

### D29: Register the gate as `python3 -I -S "…" || true` with a 5 s timeout

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - run the gate without `-S`
  - run it without `|| true`, so a missing gate file exits 2
- **Why**: the user's answer to Q6; `-S` stops a `.pth` planted in the
  interpreter's site-packages from running inside the gate, and `|| true`
  keeps a missing gate file, for which CPython exits 2, from blocking every
  Bash call. The timeout bounds a stalled filesystem call.
- **Cost**: a gate that cannot run shows only as normal prompting.
- **Enforced at**: `.claude/settings.json` — `"command": "python3 -I -S \"$CLAUDE_PROJECT_DIR/.claude/hooks/skill_script_gate.py\" || true",`
- **Pinned by**:
  - `.claude/hooks/tests/test_registration.py::test_the_project_settings_register_the_gate_once_for_bash`
  - `.claude/hooks/tests/test_registration.py::test_the_registered_path_is_the_gate_the_tests_run`
  - `.claude/hooks/tests/test_registration.py::test_the_registered_command_fails_open_without_the_gate_file`

### D30: Run the registered command through `sh -c` with the pytest interpreter first on `PATH`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: inherit the test run's `PATH` unchanged
- **Why**: the registered command names a bare `python3`; putting the
  directory of the interpreter running pytest first makes it the
  mise-declared Python, as the hook gets inside the repository, whatever
  `PATH` the hand run starts with.
- **Cost**: the test does not show which `python3` a contributor's own
  `PATH` would pick.
- **Enforced at**: `.claude/hooks/tests/test_registration.py` — `[str(Path(sys.executable).parent), os.environ["PATH"]]`
- **Pinned by**: `.claude/hooks/tests/test_registration.py::test_the_registered_command_fails_open_without_the_gate_file`

### D31: State the skill script rule in the root `CLAUDE.md`, pinned by a test

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - state it in `CONTRIBUTING.md`, which has no section on skills
  - state it without a test
- **Why**: every session that writes a local skill reads the root
  `CLAUDE.md`; the user's answer to Q7 adds the headless-Chrome clause, and
  the test pins the rule from "a skill script must never pass" through
  "`tools/` folder", and the hand-run command, with whitespace collapsed so
  rewrapping cannot break it.
- **Cost**: a rewording of the rule must change the test with it.
- **Enforced at**: `CLAUDE.md` — `- **Skill scripts run unprompted** — `
- **Pinned by**:
  - `.claude/hooks/tests/test_contributor_rule.py::test_the_root_guidance_states_the_skill_script_rule`
  - `.claude/hooks/tests/test_contributor_rule.py::test_the_root_guidance_names_the_command_that_runs_the_gate_tests`

### D32: Follow a judged value's path link by link to find a symlink named `.claude`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: compare only the real path's components, which never
  show a link's own name
- **Why**: the user's D3 answer judges the links a path passes, so the gate
  walks the absolute value as `realpath` does, reading each link and
  queueing its target. A link named `.claude`, casefolded, more than 40
  links, or a component it cannot examine, stays silent.
- **Cost**: one `lstat` per component of each judged value. With D33 and
  D34 in place too, paired runs of the PR's timing payload under a load
  average of 12.8 to 15.5 (16 cores) put the gate's median at 27.1 to
  30.2 ms, against 24.9 to 28.1 ms before: about 2 ms more.
- **Enforced at**: `.claude/hooks/skill_script_gate.py` — `def passes_a_link_named_like_claude(path: Path) -> bool:`
- **Pinned by**: `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[a path through a link to a nested .claude symlink]` and its siblings in `CLAUDE_DIRECTORY_LINK_NAMED`

### D33: Protect Claude Code's own files by casefolded name anywhere, and by identity at the project's top and in the home directory

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: protect only the project's top-level copies by identity
- **Why**: "at any level of the project" cannot be listed, so the name rule
  that already guards `.claude` (any component, raw or resolved,
  casefolded) takes `claude.md`, `claude.local.md`, `.mcp.json` and
  `.claude.json` too, wherever they lie. Identity adds the project's and
  the home directory's existing copies, so a hard link by another name is
  refused.
- **Cost**: a file of one of those names outside the project is refused
  too, and so prompts.
- **Enforced at**: `.claude/hooks/skill_script_gate.py` — `def claude_code_configuration(` and `CLAUDE_CODE_NAMES`
- **Pinned by**: `.claude/hooks/tests/test_protected_tree_arguments.py`, the `CLAUDE_CODE_FILES` cases

### D34: Read the home directory from `HOME`, and stay silent without an absolute one

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: fall back to the password database's home directory
- **Why**: Claude Code, git and jj find the user's configuration through
  `HOME`, and Claude Code always sets it; an unset or relative `HOME` is
  treated as malformed, as an unset `CLAUDE_PROJECT_DIR` is, so no test
  needs the real home directory. `XDG_CONFIG_HOME` counts only when
  absolute, as the XDG specification says. The global git and jj places
  are matched by casefolded real path, so a file not yet written counts,
  and by identity.
- **Cost**: a session without `HOME` gets no allow from the gate.
- **Enforced at**: `.claude/hooks/skill_script_gate.py` — `class User:` and `def self_running_configuration(`
- **Pinned by**:
  - `.claude/hooks/tests/test_malformed_input.py::test_malformed_input_meets_its_expected_verdict[HOME is unset]`
  - `.claude/hooks/tests/test_protected_tree_arguments.py`, the `GLOBAL_CONFIGURATION` cases

### D35: Boot the version-swap frames from `srcdoc` under a temporary host file

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: two `file://` frames of a copied deck, which Chrome
  treats as cross-origin to the host, so the host could not reach them
- **Why**: an `srcdoc` frame takes its host page's origin, so the host
  page, written to a fresh temporary folder and opened as `file://`, can
  drive both versions as the HTTP server let it. Each frame reads its name,
  the address to start on and the layout shift from its own frame element,
  and sets the address with `history.replaceState`. Each frame's
  `<base href="about:srcdoc">` keeps a fragment-only address, such as the
  deck's own `history.replaceState(…, place.hash)`, on the frame's own
  URL; without it the fragment resolves against the host's file and
  Chrome refuses the change.
- **Cost**: the host page holds the whole deck as a string, and a frame's
  address is `about:srcdoc` with a fragment, not `deck.html`.
- **Enforced at**: `.claude/skills/explore-pr/scripts/smoke.js` — `function swapHost(page) {`
- **Pinned by**: `.claude/skills/explore-pr/tests/smoke-options.test.js::the version-swap host opens the page from a file, served by no server`, and the version-swap cases of a full `smoke.js` run

### D36: Make each drawing id into a safe picture name in `check-page.js`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep refusing an id that is not a plain basename (D24)
- **Why**: the user's D14 answer. An id that is a plain basename of at most
  100 characters and does not start with `.` keeps its name; any other is
  made safe by turning each character outside `[A-Za-z0-9_.-]` into `-`,
  turning leading dots into `-`, cutting it to 91 characters and adding
  `-` and the first 8 hex digits of its SHA-256. Only an empty or
  non-string id is refused. The id reaches the page's selector through
  `JSON.stringify` and `CSS.escape`, since any id now gets a picture.
- **Cost**: a made-safe name does not show its id exactly.
- **Enforced at**: `.claude/skills/diagram-kit/lib/browser.js` — `function drawingShotPath(directory, id) {`
- **Pinned by**:
  - `.claude/skills/diagram-kit/tests/options.test.js::a drawing whose id is not a plain file name gets a safe name inside the shots directory`
  - `.claude/skills/diagram-kit/tests/check-page.test.js::a drawing whose id is not a plain file name gets its picture under a safe name in the shots directory`

### D37: Judge a value's lexical join too, and match a place by its nearest existing folder

- **Decided in**: implementation, after PR review 2
- **Status**: active
- **Alternatives**:
  - refuse any judged value with a `..` component
  - protect the folders that hold the git configuration files
- **Why**: a script that joins an output path lexically (`path.resolve`,
  `os.path.normpath`) writes where the physical resolution does not look,
  when `..` follows a symlink, so the normalised join is judged by
  spelling and by the name rules as well. A protected place that does not
  exist yet had no identity, so a firmlink spelling escaped it; each place
  now records the identity of its nearest existing folder and the
  casefolded names below it, and a value matches when one of its existing
  ancestors has that identity and the same names follow.
- **Cost**: one more spelling comparison per judged value, and a few
  `stat` calls per protected place each run.
- **Enforced at**: `.claude/hooks/skill_script_gate.py` — `def holds_below(` and `joined = Path(os.path.normpath(cwd / value))`
- **Pinned by**: `.claude/hooks/tests/test_protected_tree_arguments.py::test_an_argument_meets_its_expected_verdict[~/.config/git/config named by climbing out of a linked ~/.config folder, as a script's lexical join would]` and `[~/.config/git/config not yet written, spelt through the data volume's firmlink]`
