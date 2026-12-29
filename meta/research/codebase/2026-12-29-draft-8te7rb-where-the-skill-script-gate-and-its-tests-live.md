---
type: "codebase-research"
id: "2026-12-29-draft-8te7rb-where-the-skill-script-gate-and-its-tests-live"
title: "Where the skill script gate and its tests can live"
date: "2026-12-29T00:22:20+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "draft-8te7rb"
parent: "work-item:draft-8te7rb"
topic: "Where the skill script gate and its tests can live"
tags: ["research", "codebase", "hooks", "permissions", "skills", "test-lanes", "python"]
revision: "ec6b560bbfa7d800ca768bfdf05ac2210593c88a"
repository: "accelerator"
last_updated: "2026-12-29T00:22:20+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Where the skill script gate and its tests can live

**Date**: 2026-12-29T00:22:20+00:00
**Author**: Toby Clemson
**Git Commit**: ec6b560bbfa7d800ca768bfdf05ac2210593c88a
**Branch**: jj workspace `skill-script-gate` (no bookmark)
**Repository**: accelerator

## Research Question

For draft-8te7rb, where can the project-settings `PreToolUse` gate
(`.claude/hooks/skill_script_gate.py`) and its tests live, given the root
`CLAUDE.md` rules: the closed "surviving thin shell" set, pytest importlib
conventions, and which test lanes run what? Can an existing lane run the
gate's tests, including a run under Python 3.9, without a new lane or task?
How did PP-1097 shape the local skills' `allowed-tools`?

## Summary

- **The gate is not shell, so the closed shell set is untouched.**
  `SURVIVING_SHELL_SOURCES` (`tasks/shared/sources.py:41-44`) is exactly
  `bin/accelerator` and `hooks/launcher-link-refresh.sh`, pinned by
  `tests/unit/tasks/shared/test_sources.py:114-147`. No guard walks the tree
  for new Python or executable files.
- **No lane collects anything under `.claude/`.** Every pytest lane passes one
  explicit directory under `tests/` (`tasks/test/unit.py:80-112`,
  `tasks/test/integration.py:111-300`). The existing `.claude/skills/*/tests`
  suites (explore-pr pytest and node, diagram-kit and draw-* node) are run by
  no task and no CI job.
- **The one zero-new-lane home is `tests/unit/tasks/`.** `test:unit:tasks`
  runs `uv run pytest tests/unit/tasks -v` (`tasks/test/unit.py:80-90`,
  `mise.toml:322-328`), recursing with default discovery. It is in
  `test:unit`, the bare `default` task, and CI's `test-unit` job on
  `ubuntu-latest` and `macos-latest` (`.github/workflows/main.yml:22-26,
  100-105`). Its relaxed ruff rules apply (`pyproject.toml:124`). The lane is
  described as "pytest unit tests for invoke tasks", but it already tests
  repository artefacts that are not tasks, for example `CONTRIBUTING.md`
  prose in `tests/unit/tasks/test_contributing.py`.
- **No Python but 3.14 is provisioned anywhere.** `mise.toml:8` pins
  `python = "3.14.4"`; `pyproject.toml:6` says `requires-python = ">=3.14"`.
  There is no Python matrix in CI and no `uv python install`. On a
  contributor's Mac, `/usr/bin/python3` is 3.9.6 and `uv python list` finds
  it; uv can also download `cpython-3.9.25`. Ubuntu runners have no 3.9.
  Making `mise.toml`'s `python` a list would break readers that expect a
  string (`tests/unit/tasks/ci_experiment/test_gate_job.py:44-47`,
  `tasks/ci_experiment/gate_job.py:10`).
- **ruff lints `.claude/hooks/*.py` at the py314 target; pyrefly does not
  see it.** `pyproject.toml:86` excludes only `workspaces` (pinned by
  `tests/unit/tasks/test_python_coverage.py:37,81-84`); pyrefly covers only
  `tasks/**` (`pyproject.toml:157-160`). A nested `ruff.toml` that extends
  the root, as `.claude/skills/explore-pr/ruff.toml` does, can set
  `target-version = "py39"` and ignore `INP001`.
- **PP-1097 is merged on GitHub but not in this workspace.** PR #363 merged
  at 2026-12-29T00:01:11Z (merge commit `53b6f803`). The workspace's parent
  descends from `main` before it, so its skills still list only
  `Bash(accelerator config *)` (and `Bash(accelerator vcs *)` for
  explore-pr). The plan must rebase onto a `main` that contains PP-1097
  before the "allowed-tools unchanged" check can mean anything.

## Detailed Findings

### The closed shell set and the gate's runtime

- `tasks/shared/sources.py:41-44` defines `SURVIVING_SHELL_SOURCES`; shfmt,
  ShellCheck and the bashisms check consume it
  (`tasks/format/scripts.py:16`, `tasks/lint/scripts.py:17-19,102-104`).
- `tests/unit/tasks/shared/test_sources.py:114-147` asserts the tuple's exact
  value, existence, `0755` mode and README mention;
  `tests/unit/tasks/test_bootstrap_coverage.py:26-41` also reads it.
- A Python gate run as `python3 -I <file>` needs no executable bit and adds
  nothing to this set. `lint:claude-coupling` scans only `cli/` and five named
  files (`tasks/lint/claude_coupling.py:36-43`), so `CLAUDE_PROJECT_DIR` in a
  `.claude/hooks/` file trips nothing.
- No `.claude/settings.json` and no `.claude/hooks/` exist today.
  `.gitignore:15-16` ignores only `.claude/scheduled_tasks.lock` and
  `.claude/settings.local.json`, so both new paths are trackable.

### Test lanes

- Pytest configuration is `pyproject.toml:64-67`:
  `addopts = "--import-mode=importlib"`, `pythonpath = ["."]`, and
  `filterwarnings = ["error::pytest.PytestAssertRewriteWarning"]`. There are
  no `testpaths`; each lane passes its directory.
- `run_pytest_lane` (`tasks/test/filters.py:86-100`) adds `-k` only for
  `--filter`. A filter that selects nothing fails the lane, so
  `mise run test:unit:tasks --filter skill_script_gate` is the inner loop.
- `tests/unit/tasks/conftest.py:35-80` holds autouse fixtures that strip CI
  cache variables and stub `ACCELERATOR_BIN` and similar. None affects a
  subprocess run of a standalone gate.
- `tests/integration/hooks` (`tasks/test/integration.py:234-246`) is for the
  repository-root `hooks/` and depends on `build:cli:dev`; it is the wrong
  home for a `.claude/hooks/` file.
- `tests/unit/tasks/test_mise.py:424,734` guard lane registration (every
  multi-test leaf declares `--filter`; every integration task is in the
  roll-up). They matter only if a lane is added.
- `.claude/skills/explore-pr/tests/conftest.py:14-22` loads scripts by path
  with `importlib.util.spec_from_file_location`, a precedent for loading a
  file that is not a package. A subprocess call is the better fit for the
  gate, because its contract is stdin, stdout and exit code.

### A Python 3.9 interpreter for the gate's tests

- `uv` (0.11.6, `mise.toml:7`) can locate or download a 3.9 interpreter with
  `uv python find 3.9` and `uv python install 3.9`. `uv run --python 3.9`
  inside the project would fail on `requires-python >=3.14`, so a test must
  ask uv for the interpreter path, not run the project under it.
- No environment sets `UV_PYTHON_DOWNLOADS`, `UV_OFFLINE` or a Python
  preference (searched `mise.toml`, `pyproject.toml`, `.github`, `tasks`).
- The bare `default` task already needs the network (Playwright runtimes,
  `CLAUDE.md`), so a one-time interpreter download in a test fixture adds no
  new kind of dependency. A missing interpreter must fail, not skip: the
  design-automation lanes treat a skip as failure
  (`tasks/test/unit.py:165-171`), while `test_python_coverage.py:73-77`
  skips on a missing tool, so both styles exist.

### Lint and format coverage

- `lint:build-system:check` runs `uv run ruff check` from the root
  (`tasks/lint/build_system.py:12-13`); `format:build-system:check` runs
  `ruff format --check` (`tasks/format/build_system.py:13`). Both are in
  `build-system:check` (`mise.toml:767-769`) and so in `check` and CI.
- Root ruff: `select = ["ALL"]`, `target-version = "py314"`
  (`pyproject.toml:83`). At that target ruff would push idioms that fail on
  3.9 (`zip(strict=)`, `datetime.UTC`, PEP 604 unions at runtime), and
  `INP001` fires outside `tests/**`.
- `.claude/skills/explore-pr/ruff.toml` extends the root and adds per-file
  ignores; a `.claude/hooks/ruff.toml` can do the same and set
  `target-version = "py39"`.

### The local skills and PP-1097

- Workspace state (pre-PP-1097): explore-pr `SKILL.md:13-15` grants
  `Bash(accelerator config *)` and `Bash(accelerator vcs *)`; 22 draw-*
  skills grant `Bash(accelerator config *)`; diagram-kit, draw-diagram,
  clean-comments and raise-pr have no `allowed-tools`.
- PR #363 (`gh pr diff 363`) adds:
  - explore-pr: `Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/*)` and
    `Bash(node ${CLAUDE_SKILL_DIR}/scripts/*)`;
  - each of 22 draw-* skills:
    `Bash(node ${CLAUDE_SKILL_DIR}/../diagram-kit/bin/*)` and
    `Bash(node ${CLAUDE_SKILL_DIR}/../diagram-kit/tools/*)`;
  - diagram-kit: `Bash(node ${CLAUDE_SKILL_DIR}/bin/*)`,
    `Bash(node ${CLAUDE_SKILL_DIR}/tools/*)` and
    `Bash(node --test "${CLAUDE_SKILL_DIR}/tests/*)`.
- PR #363 also rewrote the bodies' bare calls into interpreter forms:
  `{skill dir}/scripts/pass_bundle.py` became `python3 {skill dir}/...`
  (explore-pr `SKILL.md`, `reference/tests-pass-brief.md`),
  `scripts/profile_review.js` became `node {skill dir}/scripts/...`, and
  `node tools/measure-fonts.js` became `node ${CLAUDE_SKILL_DIR}/tools/...`.
  It added `meta/work/PP-1097-...md` and a document test in
  `.claude/skills/explore-pr/tests/test_documents.py`, which no lane runs.
- Folder contents (direct children only, none nested):
  - `explore-pr/scripts/`: 17 `.py` and 3 `.js`, mode `0644`, no shebangs;
  - `diagram-kit/bin/diagram.js`: mode `0755`, `#!/usr/bin/env node`;
  - `diagram-kit/tools/check-page.js` and `measure-fonts.js`.
- Write sites taking a path from argv: `diagram.js` `--out`
  (`bin/diagram.js:30,67,89,95,97`), `check-page.js` `--shots` (`:20,37,41`),
  `smoke.js` `--shots`, and most explore-pr scripts' `{workspace}` or
  `--out`/`--hosted`/`--sample`. The only fixed write inside the skills tree
  is `measure-fonts.js:73` to `lib/font-metrics.js`. No script writes into a
  `scripts/`, `bin/` or `tools/` folder unless an argument points there.
- Shell execution: none. Every subprocess call takes an argument list
  (`build.py:1370,5140`, `export_trees.py:30-31`,
  `export_definitions.py:49-53`, `diagram-kit/lib/browser.js:16,23`,
  `measure-fonts.js:60`, `smoke.js:195,202`).
- Arguments under `.claude/` in bodies: only diagram-kit's
  `node --test "${CLAUDE_SKILL_DIR}/tests/*.test.js"`, which is out of scope.
  Every other argument is under `{tmp directory}` or `{workspace}`.

### Hand-run headless probes

- `tasks/probe/claude_permissions.py:1-17` is a precedent for a headless
  Claude Code probe run by hand outside every mise aggregate
  (`uv run python -m tasks.probe.claude_permissions`). The work item's probes
  are run by hand and recorded in the PR; they need no task.

## Code References

- `tasks/shared/sources.py:41-44` - `SURVIVING_SHELL_SOURCES`
- `tests/unit/tasks/shared/test_sources.py:114-147` - shell-set guards
- `pyproject.toml:64-67` - pytest importlib configuration
- `pyproject.toml:83,86,124,157-160` - ruff target, exclude, test ignores,
  pyrefly includes
- `mise.toml:322-328` - `test:unit:tasks`
- `tasks/test/unit.py:80-90` - `test:unit:tasks` body
- `.github/workflows/main.yml:22-26,100-105` - `test-unit` OS matrix
- `tests/unit/tasks/ci_experiment/test_gate_job.py:44-47` - reads
  `tools["python"]` as a string
- `.claude/skills/explore-pr/ruff.toml` - nested ruff config precedent
- `tasks/probe/claude_permissions.py` - hand-run headless probe precedent

## Architecture Insights

- Lanes are explicit paths; discovery is recursion inside a lane's
  directory. Adding a test location without a lane means choosing a
  directory an existing lane already scans.
- The gate's contract is a process boundary (JSON on stdin, JSON or nothing
  on stdout, exit 0), so testing it as a subprocess tests behaviour, lets
  the same test body run under 3.14 and 3.9, and honours `-I`/`-S`.
- Lint is repository-wide for Python through ruff, so a file outside
  `tasks/` still meets `mise run check`; type-checking is not.

## Historical Context

- `meta/work/PP-195-retire-shell-tooling-and-ci-guards.md` and
  `meta/plans/2026-08-28-PP-195-empty-scripts-retire-shell-tooling.md`
  define the surviving thin shell.
- `meta/plans/2026-05-15-PP-80-workspace-worktree-boundary-detection.md`
  records that tests outside the collected subtrees did not run in CI, the
  failure mode this research avoids.
- `meta/decisions/ADR-0048-four-toolchain-split.md` sets the four
  toolchains.
- `meta/plans/2026-05-06-design-skill-localhost-and-mcp-issues.md` notes the
  local design skills are not run on shared CI.

## Related Research

- `~/.local/share/accelerator/coordinator/skill-design/grant-scope-research.md`
  (2026-12-28): grant duration probes and the reference gate.

## Open Questions

- Whether placing the gate's tests in `tests/unit/tasks/`, a lane named for
  invoke tasks, is acceptable as a convention until the gate moves into the
  plugin.
- Whether "when the gate's tests run under [Python 3.9]" is met by running
  the gate itself under 3.9 (`-I -S`) from pytest on 3.14, which is the only
  form the existing lane allows.
