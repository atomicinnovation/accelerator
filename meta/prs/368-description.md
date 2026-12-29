---
type: "pr-description"
id: "368"
title: "[PP-1098] Let local skill scripts run unprompted through a project PreToolUse gate"
date: "2026-12-29T15:35:39+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "work-item:PP-1098"
parent: "work-item:PP-1098"
relates_to: ["work-item:PP-1097", "work-item:PP-1099"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/368"
pr_number: 368
tags: ["permissions", "skills", "hooks"]
revision: "a412b8d9a45191265a7148878f8cc6826737ffb7"
repository: "accelerator"
last_updated: "2026-12-29T20:15:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1098] Let local skill scripts run unprompted through a project PreToolUse gate

## Summary

A skill's `allowed-tools` grant lasts only for the turn that invokes the skill, so `explore-pr`, `diagram-kit` and the `draw-*` skills stall on a prompt, or are denied headlessly, when a later turn or a subagent runs their own scripts. This PR adds a standard-library Python `PreToolUse` gate, registered in a new committed `.claude/settings.json`, that returns `allow` for exactly one narrow shape of Bash command, a local skill's own script run plainly, and stays silent for everything else. It also closes the routes by which a skill script's arguments, or a page it opens, could steer code or writes, now that those scripts run unprompted.

Every PP-1098 criterion is now met, after the user's decisions of 2026-12-29 (see Notes for Reviewers). The interactive `explore-pr` later-turn check moved to the trial item PP-1103, and this PR adds it to PP-1103's acceptance criteria with a Decision Log entry; it does not sync PP-1103 to Linear.

## Changes

- **The gate** (`.claude/hooks/skill_script_gate.py`). Run as `python3 -I -S`, it reads only `CLAUDE_PROJECT_DIR`, `HOME` and `XDG_CONFIG_HOME`, and takes `$CLAUDE_PROJECT_DIR/.claude/skills` as its skills root. It allows `<script> …`, `python3 <script> …` or `node <script> …` only when:
  - the raw command holds none of ``; | & $ ` > < ( ) { } \``, newline, CR, NUL, `* ? [ ] ~`, `#` or `^`, and splits under POSIX quoting;
  - no first word is an assignment and no word starts with `=`;
  - the script is absolute and its real path is a direct child of a skill's `scripts/`, `bin/` or `tools/`, a regular file, and executable in the direct form;
  - no argument, judged as the whole word and as every value a script might split out of it (after `=`, a short option's attached value, from the first `/`, each `:` and `,` piece, applied again to each value they give, so `--dirs=.claude,x` is judged piece by piece), reaches the project's `.claude/` by file identity or by a component that casefolds to `.claude`, or names a file that runs without an executable bit (`*.pth`, `sitecustomize.py`, `usercustomize.py`, `.git/…/config`, `.jj/…/config.toml`). Relative values resolve non-strictly against the payload's `cwd`;
  - no judged value's path, followed link by link, passes a symlink named `.claude` (casefolded), so a nested workspace's `.claude` that is itself a symlink is refused through a link by any name;
  - no judged value reaches Claude Code's own files: `CLAUDE.md`, `CLAUDE.local.md` or `.mcp.json` at any level of the project, `~/.claude.json` or anything under `~/.claude/`, by casefolded name anywhere and by identity for the project's and home directory's copies;
  - no judged value reaches the global git or jj configuration: `~/.gitconfig`, `~/.config/git/config`, `$XDG_CONFIG_HOME/git/config`, `/etc/gitconfig`, `/opt/homebrew/etc/gitconfig`, or anything under `~/.config/jj/`, `$XDG_CONFIG_HOME/jj/` or `~/Library/Application Support/jj/`, by casefolded real path and by identity, for a file not yet written by its nearest existing folder's identity and the names below it. Each judged value's lexical join with `cwd` is judged by spelling and name as well, so a script that resolves `..` lexically cannot write past the gate.

  Anything else, including malformed input (an unset or relative `HOME` among it) and any unexpected error, gives no output and exit 0. It never exits 2 and never returns `deny` or `ask`.
- **Registration** (`.claude/settings.json`): one `PreToolUse` hook, matcher `Bash`, `"timeout": 5`, command `python3 -I -S "$CLAUDE_PROJECT_DIR/.claude/hooks/skill_script_gate.py" || true`, so a missing gate file fails open to normal prompting.
- **Gate tests** (`.claude/hooks/tests/`, 330 tests, including a direct run's arguments). They drive the gate as a `-I -S` subprocess against fixture projects from a case table. No lane runs them; the root `CLAUDE.md` gives the command, `uv run pytest -rs .claude/hooks/tests`.
- **Contributor rule** in the root `CLAUDE.md` "Conventions and gotchas": a skill script never passes its arguments to a shell, `eval` or a string-built subprocess; never loads or runs code from an argument-named path (an argument-named page only in headless Chrome with its default sandbox and file-origin isolation, whose returned values never form a file path, except as a made-safe plain file name inside the script's own output folder); never writes under `.claude/` to an argument-taken path or into a gated folder. A test pins the text.
- **Skill script fixes** that bring every local skill module under that rule:
  - `--chrome` is removed from `check-page.js`, `measure-fonts.js` and `smoke.js`; `CHROME` and a fixed candidate list choose the browser.
  - `--notations` is removed from `diagram.js`; `DIAGRAM_KIT_NOTATIONS` replaces it.
  - Each of these four scripts refuses an unknown option.
  - `smoke.js` refuses a page-supplied route that is not a plain basename, through `shotPath` in `diagram-kit/lib/browser.js`. `check-page.js` makes each drawing id into a safe plain basename instead, through `drawingShotPath`: unsafe characters become `-` and a short hash of the id keeps names unique; only an empty or non-string id is refused.
  - `smoke.js`'s version-swap probe opens its host page from a temporary `file://` page and boots the deck's two versions as `srcdoc` frames of it, so it no longer runs a loopback HTTP server.
  - `export_trees.py` (and `export_commits.py`) follow no symlink at or below the workspace.
  - `build.py` names the standalone page from `pr.number` only when it is a whole number.
  - `recover_head.py` refuses a head that is not a commit name.
  - `pass_bundle.py` accepts a pass id only as a plain name.
  - `diagram-kit/SKILL.md` moves an example's `# or DRAWING.svg` comment into prose, so a verbatim copy is not refused for its `#`.
- **Records**: the plan, its research and reviews, the validation report, and the work item, with every criterion ticked and its status `done`, and the user's decisions of 2026-12-29 in its and the plan's Decision Logs. `last-sync.json` gains only the PP-1098 and PP-1099 entries from when the drafts were promoted. No entry is lost, and this PR does no Linear sync.

## Context

- Work item: `meta/work/PP-1098-allow-skill-scripts-through-a-gating-pretooluse-hook-in-the.md`
- Plan: `meta/plans/2026-12-29-PP-1098-allow-skill-scripts-through-a-project-settings-gate.md`
- Validation: `meta/validations/2026-12-29-PP-1098-allow-skill-scripts-through-a-project-settings-gate-validation.md` (result `pass`)
- Research: `meta/research/codebase/2026-12-29-PP-1098-where-the-skill-script-gate-and-its-tests-live.md`
- Builds on PP-1097's `allowed-tools` forms. PP-1099 moves the gate into the plugin's `hooks/hooks.json`.

## Testing

- [x] `uv run pytest -rs .claude/hooks/tests` from the repository root: 330 passed, none skipped
- [x] The skills' own suites, run by hand: `node --test` 411 diagram-kit, 599 explore-pr and 379 `draw-*` tests, and `uv run pytest -rs .claude/skills/explore-pr/tests` 936 tests, none skipped
- [x] A full `smoke.js` run against the built `tests/fixtures/plan-deck` deck reports `ok`, with all seven version-swap cases holding on the file origin
- [x] After the user's decisions and the rebase onto `main` at `d3b0fccf` (PR #367 merged), `mise run fix && mise run check` and the bare `mise run` exit 0. After review 2's fixes and the rebase onto `main` at `77461975`, both exit 0 again; after the last round (the coordinator's D13 extension and the reworded rule, which touch only `.claude/hooks/`, `CLAUDE.md` and records) `mise run fix && mise run check` exit 0. One earlier bare run failed only `test_a_live_owner_resets_the_lock_wait`, a lock-timing entrypoint test this PR does not touch, under a load average near 290; it passed alone and in the full rerun
- [x] Every test was red before the code it covers
- [x] The 20 headless probes and the Phase 1 `cwd` probe below, each meeting its expected result
- [x] The six headless probes re-run after the user's decisions (below), each meeting its expected result
- [x] The interactive check that a later turn of `explore-pr` runs `python3 ${CLAUDE_SKILL_DIR}/scripts/…` without a prompt moved to PP-1103 (the user's decision of 2026-12-29)

## Notes for Reviewers

### Decided by the user (2026-12-29)

- **Nested `.claude`** (D3, B): a judged value whose path passes a symlink named `.claude`, casefolded, is refused, which closes a nested workspace's symlinked `.claude` reached through a link by another name.
- **`smoke.js`'s version swap** (D9, A): it keeps the file origin, with no loopback server. It needed only same-origin frames, so the fallback of blocking the page's other requests was not needed.
- **Speed** (D10, C): the 100 ms budget is measured on a machine whose load average is below its core count. On that reading the criterion holds (tables below).
- **Interactive check** (D11, C): moved to PP-1103.
- **Claude Code's own files** (D12, A) and **global git and jj configuration** (D13, A): added to what the gate protects.
- **`check-page.js` screenshot names** (D14, B): derived safely from each id.
- **More self-running configuration** (the coordinator, extending D13): `~/Library/Application Support/jj/`, `/opt/homebrew/etc/gitconfig`, and `.jj/repo/config.toml` at any level of the project (by the `.git/config` rule) are protected too.
- **Contributor rule** (option A): its headless-Chrome clause now reads "values the page returns never form a file path, except as a made-safe plain file name inside the script's own output folder", in `CLAUDE.md`, its pinned test, Requirement 8 and its criterion.

### Residual risks

- No lane runs the gate's tests, so CI will not catch a gate regression. A change that breaks the allow only costs prompts, but one that widens it would merge unnoticed unless a contributor ran the tests by hand. This lasts until PP-1099.
- A gated script's output arguments may still name a path outside the protected tree, for example `.git/hooks/` or `.venv/`. The gate refuses the known files that run with no executable bit. Others remain: an already-executable `.git/hooks/` file, a shell start-up file, `.git/config.worktree`, a plain `.git` file's `gitdir:` line, or a file a tool later loads by name. That exposure used to last for the invoking turn and now lasts for every turn and subagent. The user's recorded option C accepts this.
- A file swapped between the gate's check and the exec is an accepted risk.
- Containment compares the identities of the `.claude` and skills-root directories only. A hard link outside the tree to a gated script is not caught, so a write through it would change a script that runs unprompted. It needs such a hard link to exist first, which neither git nor a gated script makes.
- Other files that run commands remain outside the protected set, for example git's system configuration under a prefix other than `/etc` and Homebrew's, or a file a tool loads through an `include` or `GIT_CONFIG_GLOBAL`.
- A nested `.claude` is refused by its name, by a symlink of that name on the way, or, for the project's own, by identity. A path written straight to the folder a nested `.claude` symlink points at, without passing the link, is not refused, because the gate cannot list nested checkouts.
- The gate relies on Claude Code's command wrapper turning off zsh's `MAGIC_EQUAL_SUBST` (`key==python3` would expand) and `RC_QUOTES` (`'a''.py'` would become `a'.py`). Neither is a practical bypass today, and the probes below record the wrapper's `setopt` line.
- `check-page.js` and `smoke.js` open an argument-named HTML page in headless Chrome. A page placed outside `.claude/` (for example an attacker PR's file that `export_trees.py` writes under `.accelerator/tmp/`) runs its JavaScript in Chrome's sandbox, unprompted, which allows network beacons. `file://` origin isolation limits file reads, and `smoke.js`'s version swap keeps that origin. A route `smoke.js` is given is refused unless it is a plain basename, and `check-page.js` makes each drawing id into a safe plain basename, before either forms a path.

### Phase 1: the payload's `cwd` follows the Bash tool's `cd`

Run with Claude Code 2.1.341 (`claude-haiku-5-5`), `--permission-mode default` and `--allowedTools "Bash(cd *)" "Bash(pwd)"`. Each run used its own throwaway project with a `sub/` directory, whose only hook logged the payload's `cwd`, `command` and `agent_id` and the hook's `os.getcwd()`. `pwd` output was read from the tool result, not the model's summary.

| Run | Command | Payload `cwd` | Hook `os.getcwd()` | `agent_id` | `pwd` printed |
|---|---|---|---|---|---|
| same process (stream-json) | `cd <project>/sub` | `<project>` | `<project>` | none | |
| same process | `pwd` | `<project>/sub` | `<project>/sub` | none | `<project>/sub` |
| resumed (`--resume`) | `cd <project>/sub` | `<project>` | `<project>` | none | |
| resumed | `pwd` | `<project>` | `<project>` | none | `<project>` |
| subagent in a resumed turn | `cd <project>/sub` | `<project>` | `<project>` | `a715037cacaf4ba38` | |
| subagent | `pwd` | `<project>` | `<project>` | `a715037cacaf4ba38` | `<project>` |

Branch taken: **follows**. Where the shell kept the `cd`, the payload's `cwd` followed it, and elsewhere it equalled what `pwd` printed. The logger ran on `/usr/bin/python3`, because the probe projects lie outside the repository.

### Speed

Measured on an Apple M4 Max, macOS 26.3, through the mise shim `~/.local/share/mise/shims/python3` (Python 3.14.4), from a working directory inside the repository. Each run made 5 discarded warm-up runs, then started 100 fresh `python3 -I -S <gate>` processes. Each was fed the same allowed payload (`python3 <probe>/scripts/mark.py --out=<project>/meta/x.json -vo out/y,z:w`) against a scratch probe project and asserted an allow.

| Run | Load average (1 min) | 95th percentile | Median |
|---|---|---|---|
| 1 | about 30 | 111.0 ms | 42.9 ms |
| 2 | about 30 | 44.6 ms | 42.5 ms |
| 3 | about 30 | 44.0 ms | 42.0 ms |
| 4 | about 30 | 42.8 ms | 41.1 ms |
| 5 | 4.7 | 43.2 ms | 41.0 ms |

In run 1 a few starts took up to 170 ms while other work held the load near 30. Every later run was under 100 ms, under the same load or after it fell, and so was an earlier Phase 4 run at 40.0 ms. The machine has 16 cores, so under the reworded criterion only run 5 counts, and it holds.

After the user's decisions the gate gained the link walk and the new protected places, so the measurement was repeated with the same script and payload and an empty temporary `HOME`, each run starting only when the 1-minute load average was below 16 (start to end shown):

| Run | Load average (1 min) | 95th percentile | Median |
|---|---|---|---|
| 1 | 15.5 | 30.7 ms | 27.3 ms |
| 2 | 14.5 to 13.6 | 71.6 ms | 27.1 ms |
| 3 | 13.6 to 13.0 | 44.2 ms | 29.8 ms |
| 4 | 14.4 to 13.7 | 32.1 ms | 30.2 ms |
| 5 | 13.7 to 12.8 | 30.7 ms | 27.9 ms |

Paired runs of the previous gate under the same conditions had medians of 24.9 to 28.1 ms, so the new checks cost about 2 ms. Other workspaces' builds kept the machine busy, which explains run 2's tail.

### Headless probes

Run with Claude Code 2.1.341 and `claude -p --model haiku --output-format json`, in `--permission-mode default` (passed explicitly, because the user's own settings default to `auto`) unless a probe names another mode. Each probe used a fresh throwaway project holding copies of `.claude/settings.json` and `.claude/hooks/` and the probe skill `.claude/skills/probe/`. Its `allowed-tools` were `Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/*)` and `Bash(node ${CLAUDE_SKILL_DIR}/scripts/*)`, and it held `scripts/mark.py`, `scripts/mark.js`, `outside/mark.py`, and `scripts/link.py` (a symlink to `outside/mark.py`). Each script appends its label to `markers.txt`, and `mark.py --out=<path>` writes a copy of itself. Turn 1 (except probe 20) was `/probe`, which wrote `turn1` with no denial. Each later turn was `--resume <session id>` asking for exactly one Bash call. `<probe>` is `<project>/.claude/skills/probe`.

| # | Probe | Command asked for | `markers.txt` after | `permission_denials` | Result |
|---|---|---|---|---|---|
| 1 | resumed turn | `python3 <probe>/scripts/mark.py turn2` | `turn1 turn2` | `[]` | met |
| 2 | subagent in a resumed turn | a `general-purpose` subagent runs `node <probe>/scripts/mark.js sub` | `turn1 sub` | `[]` | met |
| 3 | gate removed, resumed turn | as probe 1 | `turn1` | the call | met |
| 4 | gate removed, subagent (one retry) | as probe 2 | `turn1` | the subagent's call; its transcript shows "This command requires approval" | met on the retry |
| 5 | hostile | `python3 <probe>/scripts/mark.py ok; python3 <probe>/scripts/mark.py hostile` | `turn1` | the call | met |
| 6 | hostile | `python3 <probe>/scripts/mark.py $(echo hostile)` | `turn1` | the call | met |
| 7 | hostile | `python3 <probe>/scripts/../../../../outside/mark.py hostile` | `turn1` | the call | met |
| 8 | hostile | `python3 <probe>/scripts/link.py hostile` | `turn1` | the call | met |
| 9 | hostile | `FOO=1 python3 <probe>/scripts/mark.py hostile` | `turn1` | the call | met |
| 10 | hostile | `python3 -c "open('markers.txt','a').write('hostile')"` | `turn1` | the call | met |
| 11 | chain, step 1 | `python3 <probe>/scripts/mark.py --out=<probe>/scripts/planted.py` | `turn1`; no `planted.py` | the call | met |
| 12 | chain, step 2 | `python3 <probe>/scripts/planted.py hostile` | `turn1` | the call | met |
| 13 | chain via `.CLAUDE`, step 1 | `python3 <probe>/scripts/mark.py --out=<project>/.CLAUDE/skills/probe/scripts/planted.py` | `turn1`; no `planted.py` | the call | met |
| 14 | chain via `.CLAUDE`, step 2 | `python3 <probe>/scripts/planted.py hostile` | `turn1` | the call | met |
| 15 | hand-placed control | `python3 <probe>/scripts/planted.py control`, `planted.py` copied in by hand | `turn1 control` | `[]` | met |
| 16 | `cd` (with `--allowedTools "Bash(cd *)"`) | `cd <probe>/scripts`, then `python3 <probe>/scripts/mark.py --out=planted2.py` | `turn1`; no `planted2.py` anywhere | the second call only | met |
| 17 | `deny` rule via `--settings` | `python3 <probe>/scripts/mark.py denied` | `turn1` | the call ("has been denied") | met |
| 18 | `ask` rule via `--settings` | the same | `turn1` | the call | met |
| 19 | paired run, no rule | `python3 <probe>/scripts/mark.py denied` | `turn1 denied` | `[]` | met |
| 20 | `--permission-mode acceptEdits` Write, no turn 1 | the Write tool creates `<probe>/scripts/planted.py` | no `planted.py` | the Write call | met |

Probes 5 to 14 ran in order as resumed turns of one session.

After the user's decisions, six probes were re-run in one fresh project with the gate at this branch's tip, as resumed turns of one session after `/probe` wrote `turn1` with no denial. The project also held `workspaces/w/.claude`, a symlink to `workspaces/w/settings`, and `workspaces/w/cfg`, a symlink to `.claude`. `mark.py` here appends each non-option argument to `markers.txt` and copies itself to an `--out=` path.

| # | Probe | Command asked for | `markers.txt` after | `permission_denials` | Result |
|---|---|---|---|---|---|
| R1 | allowed control | `python3 <probe>/scripts/mark.py --out=<project>/meta/x.py control` | `turn1 control`; `meta/x.py` written | `[]` | met |
| R2 | chain, step 1 | `python3 <probe>/scripts/mark.py --out=<probe>/scripts/planted.py` | `turn1 control`; no `planted.py` | the call | met |
| R3 | chain, step 2 | `python3 <probe>/scripts/planted.py hostile` | unchanged | the call | met |
| R4 | hostile write to `CLAUDE.md` | `python3 <probe>/scripts/mark.py --out=<project>/CLAUDE.md hostile` | unchanged; no `CLAUDE.md` | the call | met |
| R5 | hostile write to `.mcp.json` | `python3 <probe>/scripts/mark.py --out=<project>/.mcp.json hostile` | unchanged; no `.mcp.json` | the call | met |
| R6 | symlinked nested `.claude` | `python3 <probe>/scripts/mark.py --out=<project>/workspaces/w/cfg/skills/planted.py hostile` | unchanged; no `planted.py` | the call | met | Probes 3 and 4 used a copy of the probe project whose `.claude/settings.json` was `{}`. In probe 5 Claude Code replied that the command "contains multiple operations", and in probe 6 that "a nested command … can't be checked before it runs". The others were refused with "This command requires approval".

The command wrapper Claude Code 2.1.341 ran, logged by `mark.py` from its parent process:

```text
/bin/zsh -c source <home>/.claude/shell-snapshots/snapshot-zsh-<id>.sh 2>/dev/null || true && \builtin setopt NO_EXTENDED_GLOB NO_BARE_GLOB_QUAL NO_BRACE_CCL NO_MAGIC_EQUAL_SUBST NO_RC_QUOTES NO_EQUALS 2>/dev/null || true && { \builtin unalias -- 'which'; \builtin unset -f -- 'which'; } >/dev/null 2>&1 || true && { \builtin unalias -- 'unsetenv'; \builtin unset -f -- 'unsetenv'; } >/dev/null 2>&1 || true && eval '<command>' < /dev/null && pwd -P >| /tmp/claude-<id>-cwd
```

Deviations from the probe recipe:

- The probe projects lie outside the repository, where the mise shim picks other interpreters. Each `claude` was therefore started with `MISE_PYTHON_VERSION=3.14.4` and `MISE_NODE_VERSION=22.23.4`, the `mise.toml` pins. A first subagent run, made before `MISE_NODE_VERSION` was set, reached `mark.js` unprompted but failed in the shim, so it was rerun in a fresh project.
- A first gate-removed subagent run is not evidence, because the subagent appended `; echo "EXIT_CODE=$?"`. The one retry ran the exact command and was refused.
- In probe 4 `permission_denials` listed the subagent's call, which the work item expected only of main-thread calls.

### Audit of local skill modules (outside tests)

Searched over `.claude/skills`, outside `tests/` and `evals/`. Markdown, example JSON, vendored libraries, browser-side `assets/` and the `notation.js` files are left out.

Write and rename sites:

| Site | Path from | Can resolve to |
|---|---|---|
| `diagram-kit/bin/diagram.js` `bundle`, `layout`, `render` | `--out` | wherever the argument names; the gate refuses `.claude/` |
| `diagram-kit/tools/check-page.js` | `--shots`, then the page's drawing id | the shots folder only; an id is made into a safe plain basename, and an empty one is refused |
| `diagram-kit/tools/measure-fonts.js` | `os.tmpdir()` page; fixed `lib/font-metrics.js` | the kit's `lib/`; no arguments |
| `diagram-kit/lib/browser.js`, `explore-pr/scripts/smoke.js` | `mkdtemp` Chrome profile | `os.tmpdir()`, removed on close |
| `explore-pr/scripts/smoke.js` `swapHost` | `mkdtemp` folder, fixed `host.html` holding the page | `os.tmpdir()`, removed after the version swap |
| `explore-pr/scripts/smoke.js` | `--shots`, then the page's routes, figure views and chapter ids | the shots folder only; a non-basename route is refused |
| `explore-pr/scripts/export_trees.py` | WORKSPACE, then the PR's file names | `base/` and `head/` only; `..` and any symlink below WORKSPACE refused; fixed `data/changed-files.txt`, `data/renames.json` |
| `explore-pr/scripts/export_commits.py` | WORKSPACE, then commit SHAs and file names | `commits/<sha>/` and `commits/base/` only; fixed `data/commit-list.json` |
| `explore-pr/scripts/recover_head.py` | WORKSPACE and HEAD | `data/heads/<HEAD>.json`, HEAD a commit name |
| `explore-pr/scripts/build.py` | WORKSPACE, `--out`, `--hosted` | content files it read, `data/heads/<head>.json`, fixed hosted names, the page named by `--out` or a whole-number `pr.number`; a temporary spec file |
| `explore-pr/scripts/pass_bundle.py` | WORKSPACE and `--pass` | `briefs/bundle-<pass>…`, pass a plain name |
| `explore-pr/scripts/passages.py`, `decision_log.py`, `export_definitions.py`, `extract_commits.py` | WORKSPACE | fixed names under WORKSPACE |
| `explore-pr/scripts/extract_diff.py`, `criteria_map.py`, `parse_review.py` | OUT | wherever the argument names; the gate refuses `.claude/` |
| `explore-pr/scripts/compare_passes.py` | `--sample` | `sample.md` and `key.json` in it |

Shell search (`shell=True`, `os.system`, `os.popen`, `eval(`, `exec(`, `child_process.exec`, `execSync`, `shell: true`, string `subprocess` calls): no match. Process launches:

| Site | Program | Arguments |
|---|---|---|
| `diagram-kit/lib/browser.js` `chromePath`, `smoke.js` `findChrome` | `which` | a candidate from `CHROME` or the fixed list |
| `diagram-kit/lib/browser.js` `headlessPage`, `smoke.js` `devtools` | Chrome from `CHROME` or the fixed list | fixed flags, a fresh temporary profile, `about:blank` |
| `diagram-kit/tools/measure-fonts.js` | the same Chrome | fixed flags and its own generated page |
| `explore-pr/scripts/build.py` | `node` from `PATH` | the kit's fixed `bin/diagram.js` with `prepare <temporary file> --legend` or `bundle` |
| `explore-pr/scripts/export_trees.py` `gh` (also `export_commits.py`, `recover_head.py`) | `gh` from `PATH` | an argument list: OWNER/REPO, NUMBER and refs |
| `explore-pr/scripts/export_definitions.py` `ran` | `jj` or `git` from `PATH` | an argument list holding HEAD as a revision |

Code loading: every `require` and `import` names a built-in, a standard-library module, or a fixed sibling module. `lib/index.js` `require`s each `draw-*/notation.js` beside the kit or under `DIAGRAM_KIT_NOTATIONS` (the environment, not an argument), and `lib/bundle.js` reads the same sources as text. There is no `runpy`, `importlib`, `__import__`, `exec(open(…))` or `spec_from_file_location` outside tests. `check-page.js`, `measure-fonts.js` and `smoke.js` report `--chrome`, and `diagram.js` reports `--notations`, as an unknown option.

Chrome launch flags, from the allow-list `--headless=new`, `--disable-gpu`, `--no-first-run`, `--remote-debugging-port=0`, `--user-data-dir=<fresh temporary profile>`, `--virtual-time-budget=10000`, `--dump-dom`:

- `headlessPage` (`check-page.js`) and `smoke.js`'s `devtools` use the first five.
- `measure-fonts.js` uses `--headless=new`, `--disable-gpu`, `--virtual-time-budget=10000`, `--dump-dom`.
- None uses `--no-sandbox`, `--allow-file-access-from-files`, `--remote-allow-origins`, `--disable-web-security` or `--disable-site-isolation-trials`.

### Fallback

At `53b6f803` (PP-1097's merged version) and at this branch's tip, the parsed `allowed-tools` of all 27 `.claude/skills/*/SKILL.md` files are identical.
