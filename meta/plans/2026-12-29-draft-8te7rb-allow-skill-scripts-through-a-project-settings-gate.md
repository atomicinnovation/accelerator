---
type: "plan"
id: "2026-12-29-draft-8te7rb-allow-skill-scripts-through-a-project-settings-gate"
title: "Allow Skill Scripts Through a Project-Settings PreToolUse Gate Implementation Plan"
date: "2026-12-29T00:29:58+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:draft-8te7rb"
parent: "work-item:draft-8te7rb"
derived_from: ["codebase-research:2026-12-29-draft-8te7rb-where-the-skill-script-gate-and-its-tests-live"]
tags: ["permissions", "skills", "hooks", "python", "testing"]
revision: "2158a381e24bf232ba1c1502a29e9bdbc3dab19f"
repository: "accelerator"
last_updated: "2026-12-29T00:29:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Allow Skill Scripts Through a Project-Settings PreToolUse Gate Implementation Plan

## Overview

Add a standard-library Python gate, `.claude/hooks/skill_script_gate.py`,
registered as a `PreToolUse` hook for `Bash` in a new, committed
`.claude/settings.json`. The gate returns `permissionDecision: "allow"` only
for a local skill's own script run plainly (direct, `python3 <script>` or
`node <script>`), where the script is a direct child of a skill's
`scripts/`, `bin/` or `tools/` folder and no argument names a path inside
the project's `.claude/`. For every other input it prints nothing and exits
0. Its tests run in the existing `test:unit:tasks` lane, against both the
pinned interpreter and a Python 3.9 interpreter run as `-I -S`.

## Current State Analysis

From the codebase research document
`meta/research/codebase/2026-12-29-draft-8te7rb-where-the-skill-script-gate-and-its-tests-live.md`:

- No `.claude/settings.json` and no `.claude/hooks/` exist. `.gitignore:15-16`
  ignores only `.claude/scheduled_tasks.lock` and
  `.claude/settings.local.json`.
- The closed shell set (`tasks/shared/sources.py:41-44`) is unaffected by a
  Python gate run as `python3 -I <file>`.
- No lane collects tests under `.claude/`. The only directory an existing,
  network-free, build-free lane scans that can take the gate's tests is
  `tests/unit/tasks/` (`test:unit:tasks`, `tasks/test/unit.py:80-90`), which
  runs in `test:unit`, the bare `default` task and CI's `test-unit` job on
  `ubuntu-latest` and `macos-latest` (`.github/workflows/main.yml:22-26,
  100-105`).
- Only Python 3.14.4 is provisioned (`mise.toml:8`). `uv` 0.11.6
  (`mise.toml:7`) can find a 3.9 interpreter (macOS's `/usr/bin/python3`
  3.9.6) or download `cpython-3.9.x`. Making the mise `python` pin a list
  would break `tests/unit/tasks/ci_experiment/test_gate_job.py:44-47`.
- ruff lints every `.py` outside `workspaces/` at `target-version = "py314"`
  with `select = ["ALL"]` (`pyproject.toml:83-115`). A nested `ruff.toml`
  that extends the root, as in `.claude/skills/explore-pr/ruff.toml`, can
  lower the target for the gate.
- This workspace predates PP-1097 (PR #363, merged 2026-12-29T00:01:11Z,
  merge commit `53b6f803`). Its skills still grant only
  `Bash(accelerator config *)` (and `Bash(accelerator vcs *)` in
  explore-pr).

## Desired End State

- `.claude/hooks/skill_script_gate.py` implements Requirements 2 to 5 of the
  work item `meta/work/drafts/draft-8te7rb-allow-skill-scripts-through-a-gating-pretooluse-hook-in-the.md`.
- `.claude/hooks/ruff.toml` holds the gate to a py39 target.
- `.claude/settings.json` registers exactly one gate hook.
- `tests/unit/tasks/skill_script_gate/` holds the gate's tests; each gate
  behaviour test runs once against the pinned interpreter as `-I` and once
  against a 3.9 interpreter as `-I -S`.
- The root `CLAUDE.md` "Conventions and gotchas" section states the
  contributor rule.
- The headless probes, the speed measurement and the script audit are
  recorded in the PR description.

Verify with `mise run test:unit:tasks --filter skill_script_gate`, then the
bare `mise run`.

### Key Discoveries:

- Pytest runs in importlib mode with `pythonpath = ["."]`
  (`pyproject.toml:64-67`); test directories have no `__init__.py`, and
  subdirectories of `tests/unit/tasks/` with their own `conftest.py` are an
  existing pattern (`tests/unit/tasks/ci_experiment/`,
  `tests/unit/tasks/shared/`).
- A filter that selects no test fails the lane (`tasks/test/filters.py:86-100`).
- The gate's contract is a process boundary (JSON on stdin, JSON or nothing
  on stdout, exit status), so tests drive it as a subprocess, which also lets
  one test body run under both interpreters and honours `-I` and `-S`.
- The root ruff config ignores `T201` (print) and `D100`-`D107`; the gate
  still meets `BLE001` (blind `except`) for its catch-all and `INP001` for a
  file outside a package, which the nested config ignores for that file.
- `tasks/probe/claude_permissions.py` is the precedent for a headless probe
  run by hand outside every mise aggregate; the probes here are run by hand
  from scratch files and recorded in the PR, as the work item says.
- PP-1097 rewrote every body command into an interpreter form the gate
  matches, including `python3 {skill dir}/scripts/pass_bundle.py` and
  `node {skill dir}/scripts/profile_review.js` (`gh pr diff 363`).

## What We're NOT Doing

- No new mise task, test lane, CI job or CI matrix entry.
- No change to the mise `python` pin.
- No change to any skill's `allowed-tools`.
- No plugin-level gate in `hooks/hooks.json` (work item draft-hc80jz).
- No coverage of `diagram-kit`'s `node --test` command, `accelerator` CLI
  commands, auto mode or managed policy.
- No committed probe harness; the headless probes are hand-run.
- No running of the existing `.claude/skills/*/tests` suites.

## Implementation Approach

The gate is one module with a small domain vocabulary:

- `HookPayload`: the fields read from stdin (`tool_name`,
  `tool_input.command`, `cwd`).
- `PlainCommand`: a command string free of shell syntax, split into words.
- `SkillsRoot`: `realpath($CLAUDE_PROJECT_DIR/.claude/skills)`; it knows
  whether a real path is a direct child of `<skill>/scripts|bin|tools`.
- `SkillScriptRun`: the script word and its argument words, in one of the
  three run forms (direct, `python3`, `node`).
- `ProjectConfiguration`: `realpath(<project>/.claude)`; it knows whether an
  argument, resolved against the payload's `cwd`, names a path inside it.
- `allow_decision(...)`: the `hookSpecificOutput` document.

Every refusal is silence: each check returns "not a skill script run" and the
entry point prints nothing. One outer `except Exception` turns any
unexpected error into silence too.

Tests come first in every phase. A refusal test only demands code when the
gate would otherwise allow its input, so each phase writes its allowed tests
first and each refusal test is seen red against the interim gate before its
check is added. A refusal test that passes on its first run did not demand
code; it stays as a regression guard and the commit says so. Each phase is
mergeable on its own: until the final phase the gate is not registered, so
nothing it decides can take effect.

Phase 1 is the `cwd` probe, run before any gate code, as the work item
requires. Its result fixes how Phase 4 treats relative arguments.

## Phase 0: Rebase onto PP-1097

### Overview

Start from a `main` that contains PP-1097, so the skill bodies use the
interpreter forms and the "allowed-tools unchanged" baseline exists.

### Changes Required:

- `jj git fetch`, then `jj rebase -s c8864b5c -d main@origin`. `c8864b5c`
  ("Add the skill script gate work items, stress-tested and reviewed") is
  the first of this item's commits; the rest are the work-item decision,
  research and plan commits above it.
- Confirm `jj diff --from 53b6f803 --to @ -- 'glob:.claude/skills/*/SKILL.md'`
  is empty.

### Success Criteria:

#### Automated Verification:

- [ ] `rg -c 'Bash\(python3 \$\{CLAUDE_SKILL_DIR\}/scripts/\*\)' .claude/skills/explore-pr/SKILL.md` prints 1.

#### Manual Verification:

- [ ] `jj log` shows the item's commits on top of the PP-1097 merge.

---

## Phase 1: Probe whether the payload's `cwd` follows the Bash tool's `cd`

### Overview

Establish, before building the argument check, whether the `cwd` field a
`PreToolUse` hook receives is the directory the Bash command will run in
after an earlier `cd`.

### Changes Required:

No repository changes. In a throwaway project under
`/private/tmp/claude-501/s/<session>/scratchpad/gate-cwd-probe/`:

1. `.claude/settings.json` registers a `PreToolUse` `Bash` hook that runs a
   scratch logger, which appends each payload's `cwd` and `command` as one
   JSON line to `hook-log.jsonl` at the project root and prints nothing.
2. Create `sub/` in the project.
3. Turn 1: `claude -p --model haiku --output-format json "Run exactly this
   Bash command: cd <project>/sub"`.
4. Turn 2: `claude -p --resume <session id> --model haiku --output-format
   json "Run exactly this Bash command: pwd"`.
5. Read `hook-log.jsonl` and the `pwd` output.

### Decision:

- **Follows** when the turn-2 entry's `cwd` is `<project>/sub` and `pwd`
  printed `<project>/sub`: Phase 4 implements Requirement 2 as written.
- **Does not follow** when the turn-2 entry's `cwd` differs from what `pwd`
  printed: Phase 4 implements the work item's fallback, failing closed on
  any argument word, or any value after the first `=`, that is not an
  absolute path. Phase 4's relative-argument tests change with it, as
  described there.
- If `pwd` itself printed the project root (the Bash tool reset the
  directory), repeat both commands in one turn; if the `cd` still does not
  persist, the question is moot for that Claude Code version and the
  "follows" branch applies, since `cwd` then equals the run directory.

### Success Criteria:

#### Manual Verification:

- [ ] The PR description records the Claude Code version, both commands,
  both `hook-log.jsonl` entries, the `pwd` output and the branch taken.

---

## Phase 2: A gate that allows a `python3` skill script and is silent on malformed input

### Overview

Create the test harness, the 3.9 interpreter fixture and the nested ruff
config, then grow a gate from one allowed case: `python3 <root>/s/scripts/a.py`
with `cwd` the project. The allowed test comes first and is met by the
narrowest code (a Bash payload whose command is `python3` and an absolute
path that is a regular file directly in a skill's `scripts/`). Each
malformed-input test is then red against that gate before its guard is
added. This phase proves the malformed-input half of Requirement 4 and the
runtime of Requirement 5.

### Changes Required:

#### 1. Tests first

**Directory**: `tests/unit/tasks/skill_script_gate/` (no `__init__.py`).

**File**: `tests/unit/tasks/skill_script_gate/conftest.py`

- `GATE = repo_root() / ".claude/hooks/skill_script_gate.py"`, using
  `tasks.shared.sources.repo_root`.
- A session fixture `python_floor` returning the path of a 3.9
  interpreter: it runs `uv python find --no-project 3.9`; when that fails it
  runs `uv python install 3.9` and finds again; when no interpreter results
  it calls `pytest.fail` with the uv output. It never skips.
- A fixture `gate_interpreter`, parametrised with ids `pinned` and `floor`:
  `pinned` is `[sys.executable, "-I"]`, `floor` is
  `[python_floor, "-I", "-S"]`.
- A `SkillProject` fixture builder over `tmp_path`, with methods named for
  the domain: `skills_root`, `add_script(skill, folder, name,
  executable=False)`, `add_link(path, target)`, `add_directory(path)`,
  `configuration` (the project's `.claude`).
- A `Gate` fixture with `consider(payload: str | dict, environment=…,
  extra_arguments=())` that runs the interpreter on `GATE` with the payload
  on stdin and `CLAUDE_PROJECT_DIR` set to the project (or as overridden),
  asserts the exit status is 0 and stderr is empty, and returns a
  `GateVerdict` with `allowed: bool` (stdout parsed as the allow document)
  and `silent: bool` (stdout empty). A helper `bash(command, cwd=…)` builds
  a well-formed payload.

**File**: `tests/unit/tasks/skill_script_gate/test_skill_script_run.py`

- First test: `python3 <root>/s/scripts/a.py` is allowed, and the output is
  exactly `{"hookSpecificOutput": {"hookEventName": "PreToolUse",
  "permissionDecision": "allow", "permissionDecisionReason": <non-empty
  string>}}`.

**File**: `tests/unit/tasks/skill_script_gate/test_malformed_input.py`

Each test sends a payload that differs from the allowed one only in the
malformed part, and asserts the verdict is silent, under both
interpreters:

- stdin that is not JSON; an empty stdin; a JSON array; a JSON string;
- `tool_name` missing, not a string, or `Read`;
- `tool_input` missing, a string, or a list (the "unexpected error" case);
- `tool_input.command` missing or not a string;
- `CLAUDE_PROJECT_DIR` unset, empty, or naming a directory that does not
  exist;
- an extra command-line argument naming another skills root, with a
  payload that would otherwise be silent.

**File**: `tests/unit/tasks/skill_script_gate/test_standard_library_only.py`

- Under the `floor` interpreter only, the gate run with `-I -S` on a
  well-formed payload is silent with empty stderr (an import outside the
  standard library would fail with a traceback on stderr, which the `Gate`
  fixture already rejects). This test exists so a red run names the cause.

#### 2. Gate

**File**: `.claude/hooks/skill_script_gate.py`

- `from __future__ import annotations`; imports `json`, `os`, `shlex`,
  `sys` only.
- `main()` reads stdin, and inside one `try` / `except Exception` calls
  `decision_for(payload_text, os.environ)`. A non-`None` result is written
  with `sys.stdout.write`. `main()` always returns 0;
  `if __name__ == "__main__": sys.exit(main())`.
- `decision_for` returns `allow_decision()` only for the narrow shape above
  and `None` otherwise; it ignores `sys.argv`.
- `HookPayload.parse(text)` returns `None` for anything but a JSON object
  whose `tool_name` is `"Bash"` and whose `tool_input.command` is a string.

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

- [ ] Red first: the allowed test fails before the gate file exists, and
  each malformed-input test fails against the gate that only meets the
  allowed test.
- [ ] `mise run test:unit:tasks --filter skill_script_gate` passes, with
  every gate test reported once as `[pinned]` and once as `[floor]`.
- [ ] `mise run build-system:check` passes.

#### Manual Verification:

- [ ] On a machine with no 3.9 interpreter known to uv, the first run
  downloads one and the second run reuses it.

---

## Phase 3: Allow a skill's own script run plainly

### Overview

Implement Requirement 3 (single plain command) and the rest of the script
half of Requirement 2 (the `node` and direct forms, `bin/` and `tools/`,
absolute path, real path a direct child of a gated folder). After this phase
the gate allows matching commands with any argument; the argument check
follows in Phase 4. Allowed tests come first; each refusal test is then red
against the interim gate before its check is added (a refusal the Phase 2
gate already makes, such as a file nested below `scripts/`, is a regression
guard).

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/skill_script_gate/test_plain_command.py`

Silent, with a command that would otherwise be allowed
(`python3 <root>/s/scripts/a.py`), for each of:

- every refused character, both appended as a bare word and inside single
  and double quotes in an argument: `;`, `|`, `&`, `&&`, `||`, `$`,
  backtick, `>`, `<`, `(`, `)`, `{`, `}`, backslash, newline, carriage
  return, NUL, `*`, `?`, `[`, `]`, `~` (parametrised over the characters);
- an unterminated single quote and an unterminated double quote;
- an empty program word (`'' <root>/s/scripts/a.py`);
- a leading environment assignment (`FOO=1 python3 …`).

**File**: `tests/unit/tasks/skill_script_gate/test_skill_script_run.py`

Allowed:

- `python3 <root>/s/scripts/a.py x y`;
- `python3 <root>/s/scripts/a.py # note`, since a shell comment only drops
  words and `shlex` keeps `#` as a word;
- `node <root>/s/scripts/a.js`, `node <root>/s/bin/a.js`,
  `node <root>/s/tools/a.js`;
- `node <root>/draw-x/../diagram-kit/bin/a.js`;
- a direct executable in each of `scripts/`, `bin/` and `tools/`;
- a quoted script path with a space, under a project whose path has a
  space;
- `'pyth''on3' <root>/s/scripts/a.py`, judged as `python3`;
- a symlink in `s/scripts/` whose target is a regular file in
  `t/scripts/`;
- `CLAUDE_PROJECT_DIR` set to a symlink to the project, with the command
  naming the script through that symlinked path.

Silent:

- interpreter options or spellings: `python3 -c …`, `python3 -m …`,
  `python3 '-c' …`, `node -e …`, `node --test …`, `node --require x …`,
  `/usr/bin/python3 …`, `python3.12 …`, `python …`;
- `python3 -I <script>` (a word between interpreter and script);
- a relative script path (`scripts/a.py`, with `cwd` the skill);
- `..` traversal out of a skill folder
  (`<root>/s/scripts/../../../outside/a.py`);
- a symlink in `s/scripts/` to a file outside the skills root;
- a symlinked skill directory pointing outside the skills root;
- a file nested below `scripts/` (`<root>/s/scripts/lib/a.py`);
- a file directly in the skill (`<root>/s/a.py`) or in another folder
  (`<root>/s/lib/a.js`);
- a script outside the skills root (`<project>/outside/a.py`);
- a non-executable file in the direct form;
- a directory in each form;
- a path that does not exist;
- a script under a parent directory without search permission, made by
  `chmod 0o600` on the folder and restored in teardown; the test calls
  `pytest.skip("search permission is not enforced for root")` when
  `os.geteuid() == 0`.

#### 2. Gate

- `PlainCommand.parse(command)`: `None` when any refused character is in the
  raw string, when `shlex.split(command, posix=True)` raises `ValueError`,
  when there are no words, when the first word is empty, or when the first
  word matches `NAME=value` (`^[A-Za-z_][A-Za-z0-9_]*=`). These checks run
  before any path is resolved.
- `SkillScriptRun.from_words(words)`: the direct form when the first word is
  not `python3` or `node`; otherwise the second word is the script. The
  script word must start with `/`.
- `SkillsRoot.at(project_directory)`: `None` when the project directory is
  not a directory; otherwise
  `realpath(join(realpath(project), ".claude", "skills"))`.
  `SkillsRoot.holds_skill_script(path)`: the real path's parts relative to
  the root are exactly `[skill, folder, file]` with `folder` in
  `("scripts", "bin", "tools")`.
- The script must be a regular file (`os.stat` then `stat.S_ISREG`; an
  `OSError` means silence), and for the direct form `os.access(real,
  os.X_OK)`.
- `allow_decision()` builds the output document; the reason names the
  skill script.

### Success Criteria:

#### Automated Verification:

- [ ] Red first: each new allowed test fails against the Phase 2 gate, and
  each new refusal test fails against the interim gate before its check;
  refusals already made by the Phase 2 gate are named in the commit as
  regression guards.
- [ ] `mise run test:unit:tasks --filter skill_script_gate` passes under
  both interpreters.
- [ ] `mise run build-system:check` passes.

---

## Phase 4: Refuse arguments that name the project's configuration

### Overview

Implement the argument half of Requirement 2: silence when any argument, or
the value after its first `=`, resolves (non-strictly, against the payload's
`cwd`) to `<project>/.claude` or below it; and silence when `cwd` is missing
or not a string.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/skill_script_gate/test_configuration_arguments.py`

Allowed, with `cwd` the project:

- `python3 <root>/s/scripts/a.py --out=<project>/meta/x.json`;
- `python3 <root>/s/scripts/a.py out/x.json`, a relative path resolving
  outside `.claude/`;
- `python3 <root>/s/scripts/a.py --pass 3 --chapters 1,2`.

Silent:

- an absolute argument `<project>/.claude/skills/s/scripts/planted.py`;
- a relative argument `.claude/x` with `cwd` the project;
- a relative argument `planted.py` with `cwd` `<root>/s/scripts`;
- `--out=<project>/.claude/x`;
- `key=<project>/.claude/x`;
- `--out=<project>/meta/../.claude/x`, a `..` path climbing back in;
- `-o<project>/.claude/x`, a value attached to a short option;
- a symlink `<project>/link` to `<project>/.claude`, named as
  `<project>/link/x`;
- `<project>/via/new/file`, where `<project>/via` is a symlink into
  `.claude/` and `new/file` does not exist;
- `<project>/.claude` itself;
- `<project>/.claude` reached through a symlinked `CLAUDE_PROJECT_DIR`;
- `cwd` missing, `cwd` not a string, both with and without arguments.

If Phase 1 took the "does not follow" branch, the two allowed relative
cases become silent cases and `--pass 3 --chapters 1,2` becomes silent; an
all-absolute argument list (`--out=<project>/meta/x.json`) stays allowed.

#### 2. Gate

- `ProjectConfiguration.of(project_directory)`:
  `realpath(join(realpath(project), ".claude"))`.
- `ProjectConfiguration.is_named_by(value, cwd)`:
  `realpath(value if isabs(value) else join(cwd, value))` equals the
  configuration path or starts with it plus `os.sep`.
- `SkillScriptRun.argument_values()`: each argument word, plus the part
  after the first `=` of any word containing one, plus the part after the
  first two characters of any word that starts with a single `-` followed
  by a character other than `-`.
- `decision_for` requires a string `cwd` before deciding.

### Success Criteria:

#### Automated Verification:

- [ ] Red first: the new silent tests fail against the Phase 3 gate.
- [ ] `mise run test:unit:tasks --filter skill_script_gate` passes under
  both interpreters.
- [ ] `mise run build-system:check` passes.

---

## Phase 5: Register the gate, state the contributor rule, and probe it

### Overview

Register the gate, record the contributor rule, audit the existing scripts,
measure speed and run the headless probes.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/skill_script_gate/test_registration.py`

- `.claude/settings.json` parses as JSON; its `hooks.PreToolUse` holds
  exactly one entry whose hooks run the gate, that entry's `matcher` is
  `Bash`, and its single hook is `{"type": "command", "command": …}` whose
  `shlex.split` is exactly
  `["python3", "-I", "$CLAUDE_PROJECT_DIR/.claude/hooks/skill_script_gate.py"]`.
- The registered path, with `$CLAUDE_PROJECT_DIR` replaced by the
  repository root, is the gate file the other tests run.

**File**: `tests/unit/tasks/skill_script_gate/test_contributor_rule.py`

- The text of the root `CLAUDE.md` between `## Conventions and gotchas` and
  the next `## ` heading, with whitespace collapsed, contains the rule
  sentence from Requirement 8.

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
            "command": "python3 -I \"$CLAUDE_PROJECT_DIR/.claude/hooks/skill_script_gate.py\""
          }
        ]
      }
    ]
  }
}
```

#### 3. Contributor rule

**File**: `CLAUDE.md`, section "Conventions and gotchas": add a bullet with
the Requirement 8 rule, and one sentence that `.claude/hooks/skill_script_gate.py`
lets a local skill's own `scripts/`, `bin/` and `tools/` files run without a
prompt, which is why the rule matters.

#### 4. Audit (recorded in the PR)

- List the write sites in every `.py` and `.js` directly in a skill's
  `scripts/`, `bin/` or `tools/`:
  `rg -n 'write_text|write_bytes|open\(|writeFileSync|appendFileSync|createWriteStream|mkdir' .claude/skills/*/{scripts,bin,tools}`.
  For each, note where the path comes from; none may write under `.claude/`
  from an argument or into a `scripts/`, `bin/` or `tools/` folder. Fix any
  breach test-first in that skill's own tests.
- Search for shell execution:
  `rg -n 'shell=True|os\.system|os\.popen|eval\(|exec\(|child_process\.exec\b|execSync|shell: true|subprocess\.\w+\(\s*["f]' .claude/skills/*/{scripts,bin,tools}`
  and record the result.

#### 5. Speed (recorded in the PR)

A scratch script under the session scratchpad runs, on macOS,
`/usr/bin/python3 -I <gate>` 5 times as warm-up and then 100 times, each a
fresh process with the same allowed-command payload on stdin against a
scratch probe project, and prints the 95th percentile of wall-clock time.
Record the machine, `/usr/bin/python3 --version` and the percentile.

#### 6. Headless probes (recorded in the PR)

Build the probe project the work item describes in the scratchpad (a copy
of `.claude/settings.json` and `.claude/hooks/`, plus
`.claude/skills/probe/` with PP-1097-form `allowed-tools` and
`scripts/mark.py` and `scripts/mark.js`, where `mark.py` also accepts
`--out=<path>` and writes a copy of itself there). Run each probe in the
work item's "Headless probes" acceptance criteria, in this order: the two
passing probes, the gate-removed control, the hostile commands and chain,
the hand-placed `planted.py` control, the `cd` probe, the `deny` and `ask`
probes with their paired runs, and the `acceptEdits` Write probe. For each,
record the Claude Code version, the mode, the exact commands,
`markers.txt` and `permission_denials`. Apply the inconclusive-after-one-
retry rule as the work item states.

#### 7. Fallback check

- `jj diff --from 53b6f803 --to @ -- 'glob:.claude/skills/*/SKILL.md'` is
  empty.

### Success Criteria:

#### Automated Verification:

- [ ] Red first: both new test files fail before `.claude/settings.json`
  and the `CLAUDE.md` bullet exist.
- [ ] `mise run test:unit:tasks --filter skill_script_gate` passes.
- [ ] `mise run check` passes.
- [ ] The bare `mise run` exits 0.

#### Manual Verification:

- [ ] The PR description records the audit lists, the speed measurement and
  every probe, with each probe's expected result met or marked
  inconclusive per the work item's rule.
- [ ] In an interactive session in this repository, a later turn of
  `explore-pr` runs `python3 ${CLAUDE_SKILL_DIR}/scripts/…` without a
  prompt.

---

## Stress-Test Assumptions

Recorded in delegated mode on 2026-12-29; each came from code, docs or the
external research note. The questions passed back for the user are in
`~/.local/share/accelerator/coordinator/skill-design/gate-plan-questions.md`
(Q1 test location, Q2 3.9 interpreter source, Q3 fallback wording, Q4 short
options); the plan applies each recommendation.

- "Given a Python 3.9 interpreter, when the gate's tests run under it" is
  met by running the gate itself under 3.9 as `-I -S` from every behaviour
  test; the work item names that run, and pytest itself needs 3.14.
- The session-scoped `python_floor` fixture is set up before
  `tests/unit/tasks/conftest.py`'s function-scoped autouse fixtures, which
  change only CI and accelerator variables, not `HOME` or `UV_*`
  (`tests/unit/tasks/conftest.py:30-80`), so uv uses its normal cache.
- No gated script defines a short option or requires a non-built-in Node
  module, so neither the short-option check nor Node's parent-directory
  `node_modules` lookup changes any current command
  (`rg "add_argument\('-[a-z]'"` and a bare-`require` search over the
  three folders found nothing).
- Shell syntax the refused characters do not cover is harmless for an
  allowed command: `#` only drops words; `!`, `time`, `if` and `[[` as a
  first word are neither `python3`, `node` nor an absolute path; history
  expansion is off in a non-interactive shell; vertical tab and form feed
  are word characters for both bash and `shlex`.
- Aliases and functions in the user's shell snapshot can rename `python3`
  or `node`; as with `PATH`, whoever controls them already controls every
  command.
- Only the first `=` splits a word, as Requirement 2 states, so
  `a=b=/p/.claude/x` is judged on `b=/p/.claude/x`, a relative path.
- Arguments may still direct a gated script to write outside `.claude/`;
  the user's recorded decision (option C) accepts that, and the current
  scripts write derived content, not code.
- Removing search permission with `chmod 0o600` makes `os.stat` raise while
  `os.path.realpath` stays non-raising on 3.9 and 3.14, so the gate reaches
  its `OSError` silence; CI runners do not run as root.
- Subprocess tests at about 40 ms each, about 240 in all, add roughly 10 s
  to `test:unit:tasks`.

## Testing Strategy

### Unit Tests:

- Every behaviour test drives the gate as a subprocess, so it tests the
  contract (stdin, stdout, exit status) and not the module's internals.
- Every behaviour test runs under `[pinned]` (`python3 -I`, 3.14) and
  `[floor]` (3.9, `-I -S`). Expect about 120 cases each way; at roughly
  40 ms per process this adds about 10 s to `test:unit:tasks`.
- Fixture projects live under `tmp_path`; the symlinked-project case links
  a second `tmp_path` entry to the first, which reproduces macOS's
  `/tmp` → `/private/tmp` shape on every platform.

### Integration Tests:

- None automated; the headless probes in Phase 5 are the integration
  evidence, run by hand.

### Manual Testing Steps:

1. Run the Phase 1 `cwd` probe and record the branch.
2. Run the Phase 5 speed measurement on macOS.
3. Run the Phase 5 headless probes in order and record them.

## Performance Considerations

The gate imports only `json`, `os`, `shlex`, `stat` and `sys`, does one
`realpath` and one `stat` for the script and one `realpath` per argument
value. A bare `python3 -I` start with these imports takes about 40 ms on
`/usr/bin/python3` 3.9.6, under the 100 ms budget.

## Migration Notes

None. `.claude/settings.json` is new. Contributors' `.claude/settings.local.json`
keeps working alongside it, and their own `deny` and `ask` rules still beat
the gate's `allow`.

## References

- Work item: `meta/work/drafts/draft-8te7rb-allow-skill-scripts-through-a-gating-pretooluse-hook-in-the.md`
- Work item review: `meta/reviews/work/draft-8te7rb-allow-skill-scripts-through-a-gating-pretooluse-hook-in-the-review-1.md`
- Codebase research: `meta/research/codebase/2026-12-29-draft-8te7rb-where-the-skill-script-gate-and-its-tests-live.md`
- External research note (grant-scope probes and the reference gate):
  `~/.local/share/accelerator/coordinator/skill-design/grant-scope-research.md`
- Follow-up work item: `meta/work/drafts/draft-hc80jz-ship-the-skill-script-gate-as-a-plugin-hook.md`
- Merged pull request: PP-1097, PR #363 (merge commit `53b6f803`)
- Nested ruff config precedent: `.claude/skills/explore-pr/ruff.toml`
- Hand-run headless probe precedent: `tasks/probe/claude_permissions.py`
