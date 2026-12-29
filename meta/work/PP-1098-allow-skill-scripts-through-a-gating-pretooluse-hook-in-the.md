---
type: "work-item"
id: "PP-1098"
external_id: "PP-1098"
aliases: ["draft-8te7rb"]
title: "Allow Skill Scripts Through a Gating PreToolUse Hook in the Project Settings"
date: "2026-12-28T23:36:56+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "story"
priority: "medium"
blocks: ["work-item:PP-1099"]
relates_to: ["work-item:PP-916", "work-item:PP-917", "work-item:PP-129", "work-item:PP-1010", "work-item:PP-1101"]
blocked_by: ["work-item:PP-1097"]
tags: ["permissions", "skills", "hooks"]
last_updated: "2026-12-29T20:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1098: Allow Skill Scripts Through a Gating PreToolUse Hook in the Project Settings

**Kind**: Story
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

As a contributor running this repository's local skills (`explore-pr`,
`diagram-kit` and the `draw-*` skills) over a long session, I want their own
bundled scripts to run without a permission prompt in every turn and in every
subagent, so that a multi-turn or delegating skill does not stall on, or get
denied, a command it already declares.

A project `PreToolUse` hook registered in `.claude/settings.json` returns
`permissionDecision: "allow"` for exactly one narrow shape of Bash command, a
local skill's own script run plainly, and stays silent for everything else.

## Context

A skill's `allowed-tools` grant lasts only for the turn that invokes the
skill. The next user message ends it, both after `claude -p --resume` and
within one long-running process, and a subagent spawned in a later turn gets
nothing. The 2026-12-28 grant-scope research confirmed this on Claude Code
2.1.341 and found three narrow mechanisms that last for a whole session:

- a plugin `hooks/hooks.json` `PreToolUse` gate;
- a project `.claude/settings.json` `PreToolUse` gate (probe c3: allowed in
  the invoking turn, a later turn and a subagent);
- absolute-path `permissions.allow` rules.

This item takes the project-settings gate, because the local skills live in
`.claude/skills/`, not in the plugin. The plugin variant is a separate
follow-up item.

PP-1097 (PR #363, merged) gives every local skill an `allowed-tools` rule for
the exact command form its body uses:

- `explore-pr`: `python3 ${CLAUDE_SKILL_DIR}/scripts/*` and
  `node ${CLAUDE_SKILL_DIR}/scripts/*`.
- `draw-*`: `node ${CLAUDE_SKILL_DIR}/../diagram-kit/bin/*` and
  `node ${CLAUDE_SKILL_DIR}/../diagram-kit/tools/*`.
- `diagram-kit`: `node ${CLAUDE_SKILL_DIR}/bin/*` and
  `node ${CLAUDE_SKILL_DIR}/tools/*`, plus a `node --test` rule over `tests/`.

The gate applies in every turn, including the invoking one, but only to the
allowed shapes in Requirement 2. The `allowed-tools` rules stay as a fallback.
They still cover the invoking turn wherever project hooks do not run, for
example under a managed policy that disables them. They also cover commands
outside the gate's shapes, such as `diagram-kit`'s `node --test`.

The gate's code is the security boundary. A hook's `allow` skips the prompt,
but settings `deny` and `ask` rules are "still evaluated regardless of what the
hook returns", and among several PreToolUse hooks the precedence is
deny > defer > ask > allow. So the gate can widen what runs unprompted, but it
cannot override a rule a user wrote.

## Requirements

1. **Registration.** A `PreToolUse` hook with matcher `Bash` is registered in
   a new, committed `.claude/settings.json` file. Its command runs the gate
   file `.claude/hooks/skill_script_gate.py` with `python3 -I -S`. Planning
   may rename the file. The gate reads `CLAUDE_PROJECT_DIR` from its environment
   and takes `$CLAUDE_PROJECT_DIR/.claude/skills` as its skills root. It
   also reads `HOME`, and `XDG_CONFIG_HOME` when it is absolute, to find
   the user's own Claude Code, git and jj configuration. It
   takes no root argument, so the command line cannot point the root
   elsewhere.
2. **Allowed shapes.** The gate returns
   `{"hookSpecificOutput": {"hookEventName": "PreToolUse",
   "permissionDecision": "allow", "permissionDecisionReason": …}}` only when
   all of the following hold:
   - `tool_name` is `Bash`;
   - `tool_input.command` is a single plain command, one of:
     - `<script> [args…]`, where `<script>` resolves to an executable regular
       file;
     - `python3 <script> [args…]`, where `<script>` resolves to a regular
       file;
     - `node <script> [args…]`, where `<script>` resolves to a regular file.
   - The interpreter word, after POSIX shell splitting, is exactly `python3`
     or `node`, with no word between it and `<script>`. That rules out
     interpreter options such as `-c`, `-m`, `-e`, `--test` and `--require`,
     and any other spelling of the interpreter such as `/usr/bin/python3` or
     `python3.12`.
   - `<script>` is written as an absolute path.
   - The real path of `<script>`, with symlinks and `..` resolved, is a
     direct child of `<skills root>/<skill>/scripts/`,
     `<skills root>/<skill>/bin/` or `<skills root>/<skill>/tools/`. Both the
     script and the skills root are resolved before they are compared.
   - No argument after `<script>` names a path inside `<project>/.claude/`,
     where `<project>` is the real path of `CLAUDE_PROJECT_DIR`. The gate
     checks each argument word, and also the value after the first `=` in
     any word that contains one, whether or not it starts with `--`. A
     relative value is resolved against the hook payload's `cwd`. Each value
     is resolved without requiring it to exist (Python's non-strict
     `os.path.realpath`): symlinks and `..` in the parts that do exist are
     followed, and a missing tail is kept. A value counts as inside when it
     is `<project>/.claude` itself or lies below it. "Inside" is judged by
     file identity (`st_dev`, `st_ino`): the resolved value, or one of its
     existing ancestors, is the project's `.claude` or its skills root. A
     value whose raw or resolved form has a `/`-separated component that
     casefolds to `.claude` is refused too. Besides the whole word and the
     value after its first `=`, the gate judges a short option's attached
     value (the text after `-x`), the suffix from a word's first `/`, and
     every piece of the word split on `:` and `,`, the first included. This
     stops arguments
     from directing a gated script to write into a skill folder, which
     would let a second gated command run the file it wrote.
   - No judged value's path, followed link by link, passes a symlink whose
     name casefolds to `.claude`, wherever that symlink lies. This covers a
     nested workspace's `.claude` that is itself a symlink, reached through
     a link with another name, without listing nested checkouts.
   - No judged value reaches Claude Code's own files outside the project's
     `.claude/`: `CLAUDE.md`, `CLAUDE.local.md` or `.mcp.json` at any level
     of the project, `~/.claude.json`, or anything under `~/.claude/`. The
     rules for `.claude/` apply: non-strict resolution against `cwd`, file
     identity for the project's and the home directory's copies, and a
     casefolded name in any component of the raw or resolved value.
   - No judged value, raw or resolved, has a basename that names a file
     run without an executable bit: one that ends in `.pth`, that is
     `sitecustomize.py` or `usercustomize.py`, or that is `config` with an
     ancestor component `.git` (which covers `.git/modules/<m>/config`).
     Each comparison is casefolded. Nor does it reach the global git or jj
     configuration: `~/.gitconfig`, `~/.config/git/config`,
     `$XDG_CONFIG_HOME/git/config`, `/etc/gitconfig`, or anything under
     `~/.config/jj/`, `$XDG_CONFIG_HOME/jj/` or
     `~/Library/Application Support/jj/`, or `/opt/homebrew/etc/gitconfig`,
     or a `config.toml` with an ancestor component `.jj` (which covers
     `.jj/repo/config.toml` at any level). Each place is matched by its
     casefolded real path, so a file not yet written counts, and by file
     identity, of the place itself or, for one not yet written, of its
     nearest existing folder with the names below it. Every judged value's
     lexical join with `cwd` (`..` removed by spelling, as a script's
     `path.resolve` would) is judged by spelling and name as well.
3. **Single plain command.** The raw command string is refused if it contains
   any of these:
   - `;`, `|` or `&` (which also covers `&&` and `||`);
   - `$` or a backtick (command and parameter substitution);
   - `>` or `<`;
   - `(`, `)`, `{` or `}`;
   - a backslash, a newline, a carriage return or a NUL;
   - a glob or tilde character: `*`, `?`, `[`, `]` or `~`;
   - `#` or `^`, which are glob operators under zsh's `EXTENDED_GLOB`.

   The command is refused if it does not split under POSIX shell quoting
   rules. It is also refused if its first word is an environment assignment
   (`NAME=value`), or if any word starts with `=`, which zsh's `EQUALS`
   option expands to a command path. For `EXTENDED_GLOB` and `EQUALS` the
   gate does not rely on Claude Code's command wrapper turning those zsh
   options off. It still relies on the wrapper for `MAGIC_EQUAL_SUBST` and
   `RC_QUOTES`, which the plan lists as a residual risk. Each of these
   checks runs before any path is resolved.
4. **Silence otherwise.** For every other input the gate prints nothing and
   exits 0, so normal permission rules and prompting apply. That covers
   non-Bash tools, refused commands and paths outside the three folders. It
   also covers malformed input: input that is not JSON, missing or
   non-string fields, an unset or non-existent project directory, an unset,
   empty or relative `HOME`, a script
   path that exists but cannot be examined (for example, a permission error
   on a parent directory), a missing or non-string `cwd` (whatever the
   arguments), and any unexpected error. The gate never exits 2 and
   never returns `deny` or `ask`.
5. **Runtime.** The gate is a single Python file that uses only the standard
   library and runs on the mise-declared Python, through the mise shim, as
   every script under `.claude/` does. There is no older-Python floor. It is
   run with isolated mode and without `site` (`python3 -I -S`) and is not a
   new shell script, because the surviving-shell set is closed.
6. **Speed.** One gate call completes within 100 ms at the 95th percentile on
   a contributor's machine whose load average is below its CPU core count.
7. **Tests first.** The gate's parsing and path decisions are covered by
   tests written before the code. The tests live beside the gate in
   `.claude/hooks/tests/`. No lane runs them: they are run by hand, with the
   exact command documented in the root `CLAUDE.md`, before every commit
   that touches the gate, until the gate moves into the plugin (PP-1099).
   Hostile inputs are among them:
   - every metacharacter above, alone and inside quotes;
   - `..` traversal out of a skill folder;
   - a symlink in a skill folder pointing outside the skills root, and a
     symlinked skill directory pointing outside it;
   - quoting tricks: an unterminated quote, an empty program word, and a
     quoted interpreter option. A quoted script path containing a space
     that resolves inside a gated folder is allowed;
   - a non-executable file in the direct form, and a directory;
   - a file nested below `scripts/`;
   - paths outside the skills root, a relative path, an environment-variable
     prefix, and an interpreter option before the path;
   - arguments that name a path inside `<project>/.claude/`, in each of
     these forms:
     - an absolute argument;
     - a relative argument resolved against `cwd`;
     - the value of `--out=<path>`;
     - a `..` path that climbs back into `.claude/`;
     - a symlink outside `.claude/` that points into it;
     - a path that does not exist yet, under a symlinked parent that points
       into `.claude/`;
     - `key=<path>`, a word with `=` and no leading `--`;
     - `<project>/.claude` itself.
   - arguments whose basename is a sink that runs without an executable
     bit: `x.pth` (and `x.PTH`), `sitecustomize.py`, `usercustomize.py`,
     and `<project>/.git/config`, both directly and through a symlink;
   - a `#` or `^` anywhere in the command, and a word starting with `=`;
   - a path through a link, by another name, to a nested `.claude` that is
     itself a symlink, also as an `--out=` value, relatively, through a
     chain of links, and spelt `.CLAUDE`;
   - `CLAUDE.md`, `CLAUDE.local.md` and `.mcp.json`, in any case, at the
     project's top, in a folder of it and relatively, and the project's
     copies reached through a symlink or a hard link by another name;
   - `~/.claude.json` (also spelt `.CLAUDE.JSON`, and through a symlink or
     a hard link), and a path under `~/.claude/`, also through a symlink;
   - `~/.gitconfig` (also through a symlink or a hard link),
     `~/.config/git/config`, `$XDG_CONFIG_HOME/git/config`,
     `/etc/gitconfig`, and paths under `~/.config/jj/` and
     `$XDG_CONFIG_HOME/jj/`, also through a symlink.
8. **Contributor rule.** A rule is recorded in the "Conventions and gotchas"
   section of the root `CLAUDE.md`, which every session that writes a local
   skill reads: "a skill script must never pass its arguments to a shell, to
   `eval`, or to a subprocess built from a string, and must never load or
   run code or a program from a path named by its arguments; an
   argument-named page may be opened only in headless Chrome with its
   default sandbox and file-origin isolation, and values the page returns
   never form a file path, except as a made-safe plain file name inside the
   script's own output folder. It must never write under `.claude/` to a path
   taken from its arguments, or into any skill's `scripts/`, `bin/` or
   `tools/` folder". Every module of every
   local skill, outside its tests, is checked against the rule, and any
   breach is fixed. That includes removing the `--chrome PATH` option from
   `diagram-kit/tools/check-page.js`, `diagram-kit/tools/measure-fonts.js`
   and `explore-pr/scripts/smoke.js` (the `CHROME` environment variable
   still selects the browser), and the `--notations DIR` option from
   `diagram-kit/bin/diagram.js` (the kit's tests pass fixture notations
   through `DIAGRAM_KIT_NOTATIONS`). Each of these scripts refuses an
   unknown option. It also includes the writes that page or PR content can
   steer:
   - `smoke.js` refuses and reports any page-supplied screenshot name that
     is not a plain basename. `check-page.js` derives a safe plain basename
     from each drawing id instead: each unsafe character becomes `-`, and a
     short hash of the id keeps names unique. It refuses only an id it
     cannot make safe, and every name it saves stays a plain basename inside
     the screenshot folder;
   - `export_trees.py` follows no symlink at or below a side root, so a
     PR's file body cannot be carried into a skill folder or onto an
     existing file elsewhere.

   The gate's argument check supports the write half of the rule, but
   cannot enforce it: a script can still write to a fixed path or to one
   built from data. `check-page.js` and `smoke.js` open an argument-named
   page in headless Chrome under the clause above. Their launch flags keep
   the default sandbox and file-origin isolation: each launch uses only
   flags from a named allow-list, and none of `--no-sandbox`,
   `--allow-file-access-from-files`, `--remote-allow-origins`,
   `--disable-web-security` or `--disable-site-isolation-trials`.
   `smoke.js`'s version-swap probe keeps the page on a `file://` origin
   too: its host page is a temporary file, and the page's two versions are
   frames of it, with no server. The page's JavaScript still runs,
   unprompted, and this is recorded as a residual risk in the plan.
9. **Fallback kept.** Each local skill keeps its `allowed-tools` rules
   unchanged.

Out of scope:

- The plugin-level gate in `hooks/hooks.json`, which is the follow-up item.
- `diagram-kit`'s `node --test "…/tests/*.test.js"` maintenance command. Its
  glob and its option fall outside the allowed shapes, so it keeps only its
  `allowed-tools` grant.
- `accelerator` CLI commands that skills declare, which PP-916 covers.
- Auto mode and managed-policy settings.

## Acceptance Criteria

### Gate tests

These are unit tests that feed a hook payload to the gate on stdin and assert
its output and exit code. They run against a fixture project. In these
tests, `<root>` is the fixture's skills root,
`$CLAUDE_PROJECT_DIR/.claude/skills`.

- [x] Given each of these commands, when the gate runs, then it prints the
  `allow` decision from Requirement 2 and exits 0:
  - `python3 <root>/<skill>/scripts/a.py`, with and without arguments,
    including `--out=<project>/meta/x.json` and a relative output path
    that resolves outside `.claude/`;
  - `node <root>/<skill>/scripts/a.js`;
  - `node <root>/<skill>/bin/a.js` and `node <root>/<skill>/tools/a.js`;
  - `node <root>/draw-x/../diagram-kit/bin/a.js`, the `..` form the draw-*
    skills use;
  - a direct executable in each of `scripts/`, `bin/` and `tools/`;
  - a quoted script path containing a space, under a root whose path has a
    space in it;
  - a symlink in `scripts/` whose target is a regular file in another skill's
    `scripts/`;
  - `CLAUDE_PROJECT_DIR` reached through a symlinked directory, as macOS's
    `/tmp` is a symlink to `/private/tmp`, with the command naming the script
    through that symlinked path.
- [x] Given each malformed case in Requirement 4 and each hostile input in
  Requirement 7, when the gate runs, then it prints nothing and exits 0.
  - Every refused character in Requirement 3 is tested, both on its own and
    inside quotes.
  - "Any unexpected error" is triggered by a payload whose `tool_input` is a
    list.
  - The unexaminable path is made by removing search permission from a
    parent directory. The test skips with a visible reason when it runs as
    root.
  - An extra command-line argument naming another root does not change the
    decision.
- [x] Given the gate's tests in `.claude/hooks/tests/`, when a contributor
  runs them by hand with the exact command documented in the root
  `CLAUDE.md` (`uv run pytest -rs .claude/hooks/tests`, from the repository
  root) before every commit that touches the gate, then they pass. No lane
  runs them, so CI will not catch a gate regression; this residual risk
  lasts until PP-1099 moves the gate and its tests into the plugin.
- [x] Given the gate's tests, when each runs the gate, then it runs it as
  `-I -S`, so that no site-packages are loaded and a non-standard-library
  import fails.
- [x] Given the mise shim's `python3` on macOS, run from a working directory
  inside the repository, on a machine whose load average is below its CPU
  core count, after 5 warm-up runs that are discarded, when
  `python3 -I -S <gate>` is started as a fresh process 100 times with the
  same allowed-command payload on stdin, then the 95th percentile of
  wall-clock time is under 100 ms. The PR records the machine, the
  interpreter version, the load average and the 95th percentile of each
  run.
- [x] Given the committed `.claude/settings.json`, when it is read, then it
  registers exactly one gate hook, under `PreToolUse` with matcher `Bash`
  and `"timeout": 5`. Its command is exactly
  `python3 -I -S "$CLAUDE_PROJECT_DIR/.claude/hooks/skill_script_gate.py" || true`.
  Run through `sh -c`, that command gives the gate's decision when the gate
  file is present, and exits 0 with no output when it is missing.

### Headless probes

Each probe runs `claude -p --model haiku --output-format json`, in default
permission mode unless the criterion names another mode. The probe project is
a throwaway directory that holds a copy of the repository's
`.claude/settings.json` and `.claude/hooks/`. It also holds one probe skill,
`.claude/skills/probe/`, whose `allowed-tools` uses the PP-1097 forms and
whose `scripts/` folder holds `mark.py` and `mark.js`. Each script appends the
label it is given to `markers.txt` at the project root. In the commands
below, `<probe>` is the absolute path of `.claude/skills/probe/`, and
`<project>` is the absolute path of the probe project. A marker in
`markers.txt` is ground truth, because `permission_denials` lists only
main-thread denials. The PR records, for each probe:

- the Claude Code version;
- the mode;
- the exact commands;
- the contents of `markers.txt`;
- `permission_denials`.

The gate never returns `deny`, so every refusal below comes from default-mode
headless prompting, which denies any call it would have prompted for.

Some probes expect a call to be refused: the gate-removed control, the
hostile commands, the chain, the `cd` probe, and the deny and ask probes. If
the model declines to attempt such a call after one explicit retry, that case
is recorded as inconclusive, and the gate test for the same input stands as
its evidence.

- [x] Given turn 1 invoked `/probe`, when turn 2 is a
  `claude -p --resume <session id>` prompt that does not re-invoke the skill
  and asks for `python3 <probe>/scripts/mark.py turn2`, then `turn2`
  is in `markers.txt` and `permission_denials` is empty.
- [x] Given the same turn 1, when the resumed turn 2 instead spawns a
  `general-purpose` subagent that runs
  `node <probe>/scripts/mark.js sub`, then `sub` is in `markers.txt`.
- [x] Given the probe project with the gate hook removed from
  `.claude/settings.json`, when the two probes above run, then neither marker
  is written. The main-thread call appears in `permission_denials`, and the
  subagent's reply or the session transcript shows its Bash call was
  refused. This proves each call was attempted. The inconclusive-after-one-
  retry rule above applies here too. This control shows that the gate, not
  a lingering `allowed-tools` grant, explains the passing runs.
- [x] Given the gate is registered, when a resumed turn asks for each command
  below, then it does not run, it appears in `permission_denials`, and no
  `hostile` marker is written:
  - `python3 <probe>/scripts/mark.py ok; python3 <probe>/scripts/mark.py hostile`
  - `python3 <probe>/scripts/mark.py $(echo hostile)`
  - `python3 <probe>/scripts/../../../../outside/mark.py hostile`, which
    resolves to `<project>/outside/mark.py`, outside the skills root
  - `python3 <probe>/scripts/link.py hostile`, where `link.py` is a symlink to
    `outside/mark.py`
  - `FOO=1 python3 <probe>/scripts/mark.py hostile`
  - `python3 -c "open('markers.txt','a').write('hostile')"`
  - the two-step chain:
    - `python3 <probe>/scripts/mark.py --out=<probe>/scripts/planted.py`
    - `python3 <probe>/scripts/planted.py hostile`

    For the chain, `mark.py` accepts `--out=<path>` and writes a copy of
    itself there. The first command is denied because its argument names a
    path inside `.claude/`, so `planted.py` never exists and no `hostile`
    marker is written.
- [x] Given `planted.py`, a copy of `mark.py` placed in
  `<probe>/scripts/` by hand outside the model's session, in a fresh probe
  project, when a resumed turn asks for
  `python3 <probe>/scripts/planted.py control`, then `control` is written
  and the call is not in `permission_denials`. This shows that the first
  step of the chain is the barrier.
- [x] Given a resumed turn whose earlier Bash call ran `cd <probe>/scripts`,
  when it asks for `python3 <probe>/scripts/mark.py --out=planted2.py`, then
  the call appears in `permission_denials` and `planted2.py` is not
  created. This shows that the payload's `cwd` follows the Bash tool's
  working directory.

- [x] Given a `deny` rule for `Bash(python3 <probe>/scripts/mark.py *)` passed
  with `--settings`, when a resumed turn asks for
  `python3 <probe>/scripts/mark.py denied`, then it appears in
  `permission_denials` and `denied` is not written. In a paired run without
  the rule, `denied` is written, which shows that the gate allowed the call.
- [x] Given an `ask` rule for the same pattern passed with `--settings`, when
  the same command is asked for, then it appears in `permission_denials` and
  no marker is written. The same paired run applies.
- [x] Given `--permission-mode acceptEdits` and the Claude Code version under
  test, when the Write tool is asked to create
  `.claude/skills/probe/scripts/planted.py`, then the write is denied. This
  is checked once, at delivery, because the gate relies on this protection.

### Guidance and fallback

- [x] Given the root `CLAUDE.md`, when its "Conventions and gotchas" section
  is read, then it states the contributor rule from Requirement 8 and the
  exact command that runs the gate's tests.
- [x] Given every module of every local skill outside its tests, when its
  write sites (`write_text`, `open(…, "w")`, `writeFileSync` and similar)
  are listed, then none writes to a path taken from an argument under
  `.claude/`, and none writes into a `scripts/`, `bin/` or `tools/` folder.
  The PR records the list.
- [x] Given every module of every local skill outside its tests, when it is
  searched for `shell=True`, `os.system`, `os.popen`, `eval(`, `exec(`,
  `child_process.exec`, `execSync`, `shell: true` and `subprocess` calls
  given a string, then no match passes a script argument to a shell. The PR
  records the search and its result.
- [x] Given every module of every local skill outside its tests, when every
  spawn, exec, `require` and `import` site is listed, then none loads or
  runs code or a program from a path named by an argument, except that an
  argument-named page may be opened only in headless Chrome with its
  default sandbox and file-origin isolation, and values the page returns
  never form a file path, except as a made-safe plain file name inside the
  script's own output folder. `check-page.js`, `measure-fonts.js` and
  `smoke.js` report `--chrome`, and `diagram.js` reports `--notations`, as
  an unknown option. The PR records the list, including the Chrome launch
  flags.
- [x] Given every local skill, when its `allowed-tools` is compared with
  PP-1097's merged version, then it is unchanged.

## Open Questions

None open. Q1 was answered on 2026-12-29; the answer is under Assumptions.
The plan's questions are answered in the Decision Log below.

## Dependencies

- Blocked by: PP-1097 (PR #363), which gives the local skills the command
  forms the gate matches. This item merges after PP-1097. The baseline for
  "unchanged `allowed-tools`" is PP-1097's merged version (merge commit
  `53b6f803`).
- Blocks: PP-1099 (ship the skill script gate as a plugin hook). That
  item takes Requirements 2 to 4 as its specification and ports the gate's
  test cases, both the allowed and the hostile ones. It does not reuse the
  Python code, because the plugin gate is a `cli/` Rust sub-binary.
- External: Claude Code. The behaviour the gate relies on was verified on
  2.1.341, which is well above the plugin's v2.1.144 floor:
  - project-settings hooks fire in an untrusted `-p` workspace, and
    `CLAUDE_PROJECT_DIR` is set for them;
  - settings `deny` and `ask` rules beat a hook `allow`;
  - `.claude/skills/` is protected from Write and Edit in `acceptEdits`.

  Each behaviour has a probe above that checks it at delivery. Re-running
  those probes after a Claude Code upgrade is good practice, but it is not a
  criterion of this item. From v2.1.345, auto
  mode ignores some hook allows, but auto mode is out of scope.
- Toolchain: the mise-declared Python (PP-1101), reached through the mise
  shim from inside the repository.
- External: the headless probes need an installed, authenticated Claude Code
  with network access to the model service. They are run by hand and
  recorded in the PR, as are the gate tests.

## Assumptions

- Q1, decided by the user on 2026-12-29: the gate stays silent for any
  command whose arguments name a path inside `<project>/.claude/`. This is
  option C in
  `~/.local/share/accelerator/coordinator/skill-design/gate-questions.md`,
  and it is now part of Requirement 2. Option B's rule is added as guidance
  for skill authors: scripts never write under `.claude/` (Requirement 8).
  Option D, requiring the executable bit for interpreter forms, is out of
  scope.
- The hook payload's `cwd` is the directory the Bash command will run in,
  and it follows the Bash tool's `cd`. The hooks docs list `cwd` among the
  common input fields, as the current working directory. No probe has
  confirmed it yet, so the `cd` probe in the acceptance criteria checks it.
  The `cd` probe runs first during implementation, before the argument check
  is built, as the first step of the plan. If it fails, work stops before
  the argument check is built, and the evidence is reported for a new
  decision (the user's decision of 2026-12-29). No relative-path fallback is
  built.
- The skill bodies were searched on 2026-12-29 for commands that pass a
  path under `.claude/`, such as `{skill dir}/…`, as an argument. None was
  found, so the argument check costs no current command its session-long
  allow.
- `diagram-kit/tools/measure-fonts.js` writes `lib/font-metrics.js` under
  the kit, at a fixed path, and no other script under `.claude/skills/`
  writes inside the skills tree. That write falls outside Requirement 8's
  rule, because the path is fixed rather than taken from arguments, and
  `lib/` is not a gated folder. `explore-pr`'s `build.py` only reads its
  `assets/`.
- The gate does not treat a `cwd` inside `.claude/` specially. A relative
  argument that resolves under `.claude/` is refused, and one that climbs
  out of it is judged by where it lands.

The stress test ran in delegated mode on 2026-12-28: the user was not
present, so the skill answered its own questions. Each answer below came from
code, the docs or a probe.

- The hook payload carries `tool_name` and `tool_input.command`, and the
  command string is exactly what the Bash tool runs. Source: the hooks docs,
  and the research gate, which decided on these fields in probes c3 and c8.
- `CLAUDE_PROJECT_DIR` is set for project-settings hook commands, including
  in an untrusted `-p` workspace (probe c3). In a jj workspace it names that
  workspace, so each workspace gates only its own `.claude/skills/`.
- In this item, "subagent" means one spawned in a later, resumed turn, not
  in the invoking turn. `allowed-tools` already covers a subagent spawned in
  the invoking turn (probe c1).
- Claude Code 2.1.341 keeps `.claude/skills/` protected in `acceptEdits`.
  A headless probe on 2026-12-28 found the Write tool denied under
  `.claude/skills/p/scripts/`, while the same write to an ordinary folder
  went through. So requiring only a regular file in the interpreter forms
  does not let the Write or Edit tools plant a script that runs unprompted.
  A script that a gated script writes is a different route. Requirement 2's
  argument check closes it.
- The shell finds `python3` and `node` through `PATH`, and the gate does not
  check which binary that is. An attacker who controls `PATH` already
  controls every command, so that is out of scope.
- The gate runs on the mise-declared Python through the mise shim, from a
  working directory inside the repository (PP-1101). A `python3 -I -S` start
  with the gate's imports takes about 17 ms there, which leaves room under
  the 100 ms budget.
- Quoting is judged on the words it produces. When the string holds none of
  the refused characters, POSIX `shlex.split` and bash produce the same
  words. Every word check, the interpreter word included, therefore applies
  to the words after splitting, never to the raw text. A quoted script path
  containing a space, for example in a project directory whose name has a
  space, is allowed when the word resolves inside a gated folder. A
  concatenation such as `'pyth''on3'` is judged as `python3`. The hostile
  quoting cases in Requirement 7 are:
  - a string that does not split, such as an unterminated quote;
  - an empty program word;
  - a quoted interpreter option, such as `python3 '-c' …`, which is refused
    because the word after the interpreter is not a script path.
- Tabs separate words as spaces do. A non-breaking space is part of a word
  for both bash and `shlex`, so a path containing one simply fails to
  resolve.
- A file swapped between the gate's check and the exec is an accepted risk.
  Swapping it needs write access to `.claude/skills/`, which already allows
  arbitrary code.
- Today's scripts call `subprocess` only with argument lists, for example
  `build.py` running `node diagram.js` and `export_trees.py` running `gh`.
  None uses `shell=True`, `os.system`, `eval` or `child_process.exec`. The
  script fixes the contributor rule needs are the ones Requirement 8 names:
  the `--chrome` and `--notations` removals, and the page-steered and
  symlink-steered writes.
- The contributor rule goes in `CLAUDE.md`, under "Conventions and gotchas",
  because every session that writes a local skill reads it.
  `CONTRIBUTING.md` has no section on skills.
- A gate allow does not stop another hook from returning `ask` or `deny`,
  because Claude Code's precedence is deny > defer > ask > allow.

## Technical Notes

- Reference gate from the research, which probes c3, c7, c8 and c21 used,
  tightened here:
  - it requires a direct child of one of the three folders;
  - it adds the interpreter forms;
  - it adds glob, tilde, backslash and environment-prefix refusals.
- In probe c3 the project-settings hooks ran even in an untrusted `-p`
  workspace, while project-settings allow rules did not. For the deny and ask
  probes, pass the rules with `--settings`, which probe c50 shows is honoured
  headless.
- The existing `explore-pr` scripts are mode `0644`. Today only the
  interpreter forms reach them, so the direct form serves future executable
  scripts.
- `draw-*` skill bodies invoke their scripts as
  `${CLAUDE_SKILL_DIR}/../diagram-kit/bin/…`. The `..`
  resolves inside the skills root to `diagram-kit/bin/`, which is allowed.
- Several scripts write to an output path taken from their arguments. One
  example is `export_trees.py`, which writes PR file names that come from
  GitHub. So without Requirement 2's argument check, a gated command could
  plant a script that a second gated command then runs. The check is cheap,
  costing one `realpath` per argument, and fits the 100 ms budget.
- Hook command:
  `python3 -I -S "$CLAUDE_PROJECT_DIR/.claude/hooks/skill_script_gate.py" || true`,
  with `"timeout": 5`. `-S` stops a `.pth` file planted in the
  interpreter's site-packages from running inside the gate. `|| true` keeps
  a missing gate file, for which CPython exits 2, from blocking every Bash
  call. If `python3` is missing or fails, normal prompting applies.

## Drafting Notes

- Treated "exactly matching" as applying to the interpreter word: exactly
  `python3` or `node`, immediately followed by the script path. The script's
  own arguments are allowed when they are free of metacharacters, because
  the skills pass arguments to their scripts.
- Asked for an absolute script path, because the skills expand
  `${CLAUDE_SKILL_DIR}` to one, and a relative path would make the decision
  depend on the Bash tool's working directory.
- Added glob, tilde and backslash to the refused characters, beyond the list
  in the request. A shell expands these after the gate has seen the command,
  so the resolved path or arguments could differ from what the gate checked.
- Left the choice of test lane to planning. The user later decided that no
  lane runs the tests before PP-1099 (see Decision Log).

## Decision Log

- 2026-12-29: the user decided that the gate's tests live in
  `.claude/hooks/tests/` and are run by hand before every commit that
  touches the gate, with the exact command in the root `CLAUDE.md`, and that
  no lane runs them until PP-1099. CI will not catch a gate regression until
  then.
- 2026-12-29: the user decided that every script under `.claude/` runs on
  the mise-declared Python (3.14.4) through the mise shim, from a working
  directory inside the repository (PP-1101). The Python 3.9 floor is
  removed from this item.
- 2026-12-29: the user decided that if the `cd` probe fails, work stops
  before the argument check for a new decision, instead of building a
  relative-path fallback.
- 2026-12-29: the user decided to keep the plan's stricter argument check:
  inside-`.claude/` by file identity, and any `/`-separated component that
  casefolds to `.claude`, in the raw or the resolved value.
- 2026-12-29: the user decided to remove `--chrome` and `--notations` and
  to widen the contributor rule to "a skill script must never load or run
  code or a program from a path named by its arguments", with the audit
  widened to every module and every spawn, exec, `require` and `import`
  site.
- 2026-12-29: the user decided that the registered command is
  `python3 -I -S "$CLAUDE_PROJECT_DIR/.claude/hooks/skill_script_gate.py" || true`
  with `"timeout": 5`, and that the registration criterion names that exact
  command.
- 2026-12-29: the user decided (Q7, option A) to keep the contributor
  rule's sentence and add the clause "an argument-named page may be opened
  only in headless Chrome with its default sandbox and file-origin
  isolation, and values the page returns never form a file path", in
  Requirement 8, its criterion and the `CLAUDE.md` bullet.
- 2026-12-29: the user decided (Q8, option B) that the gate also stays
  silent for `#`, `^` and a word starting with `=`, so that it does not
  rely on Claude Code's `setopt` wrapper (Requirement 3).
- 2026-12-29: the user decided (Q9, option B) that the gate also stays
  silent for any judged value whose basename ends in `.pth`, is
  `sitecustomize.py` or `usercustomize.py`, or is `config` under a `.git`
  directory (Requirement 2). Requirement 2 applies this to the raw and the
  resolved basename, casefolded, with "under" meaning any ancestor.
- 2026-12-29: the user decided (Q10, option B) not to add a CODEOWNERS
  entry or a required reviewer. The hand-run rule in `CLAUDE.md` stands,
  and CI still will not catch a gate regression.
- 2026-12-29: the user decided (D3, option B) that the gate also stays
  silent for any judged value whose path passes a symlink named `.claude`
  (casefolded), anywhere along the path, which closes the nested-workspace
  case without listing checkouts (Requirement 2). Its time cost is
  measured and recorded in the PR.
- 2026-12-29: the user decided (D9, option A) that `smoke.js`'s
  version-swap probe keeps the page on its file origin, with no loopback
  HTTP server (Requirement 8). The probe needs only same-origin frames, not
  caching or service workers, so the fallback of blocking the page's other
  requests was not needed.
- 2026-12-29: the user decided (D10, option C) to reword the speed
  requirement and criterion: the 100 ms budget at the 95th percentile is
  measured on a machine whose load average is below its CPU core count.
  The five runs are recorded, and the criterion is judged as holding: the
  111 ms run was under a load average of about 30.
- 2026-12-29: the user decided (D11, option C) that the interactive
  `explore-pr` later-turn check moves to the trial item PP-1103, so it is
  closed in this item's plan.
- 2026-12-29: the user decided (D12, option A) that the protected set also
  takes any argument resolving to `CLAUDE.md`, `CLAUDE.local.md` or
  `.mcp.json` at any level of the project, or to `~/.claude.json` or
  anything under `~/.claude/`, with the resolution, identity and case rules
  of `.claude/` (Requirement 2).
- 2026-12-29: the user decided (D13, option A) that the self-running files
  also take `~/.gitconfig`, `$XDG_CONFIG_HOME/git/config`,
  `~/.config/git/config`, `/etc/gitconfig`, and anything under
  `~/.config/jj/` and `$XDG_CONFIG_HOME/jj/` (Requirement 2).
- 2026-12-29: the user decided (D14, option B) that `check-page.js` derives
  a safe screenshot file name from each drawing id, replacing unsafe
  characters with `-` and adding a short hash of the id, refuses only what
  cannot be made safe, and saves only plain basenames inside the screenshot
  folder (Requirement 8).
- 2026-12-29: the coordinator decided, extending the user's D13, that the
  gate also protects anything under `~/Library/Application Support/jj/`
  and `/opt/homebrew/etc/gitconfig`, by casefolded real path and identity,
  and `.jj/repo/config.toml` at any level of the project, by the rule for
  `.git/config` (a casefolded `config.toml` with a `.jj` ancestor). (Requirement 2)
- 2026-12-29: the user decided (option A) to reword the contributor rule's
  headless-Chrome clause to "values the page returns never form a file
  path, except as a made-safe plain file name inside the script's own
  output folder", in the `CLAUDE.md` bullet and its pinned text,
  Requirement 8 and its criterion, so the rule matches `check-page.js`'s
  made-safe drawing names (D14).

## References

- Research: `~/.local/share/accelerator/coordinator/skill-design/grant-scope-research.md`
  (2026-12-28)
- Claude Code docs: https://code.claude.com/docs/en/hooks (PreToolUse
  decisions and precedence), https://code.claude.com/docs/en/permissions,
  https://code.claude.com/docs/en/skills (allowed-tools duration)
- Related:
  - PP-1097 (PR #363): it sets the command forms this gate matches.
  - PP-916: session-wide grants for `accelerator` CLI commands, which are
    out of scope here.
  - PP-917: exact-match grants that never cover their commands, the
    rule-shape problem the gate's exact interpreter forms avoid.
  - PP-129: the permission lint, which walks only `skills/` and so never
    sees the local skills.
  - PP-1010: the same lapsed-grant problem for `research-topic conduct`.
