---
type: "codebase-research"
id: "2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling"
title: "Dependency pins, install paths and update mechanism for the Python build tooling"
date: "2026-12-29T23:21:13+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1111"
parent: "work-item:PP-1111"
topic: "Dependency pins, install paths and update mechanism for the Python build tooling"
tags: ["research", "codebase", "build-system", "dependencies", "uv", "dependabot", "renovate"]
revision: "1d64539ab5abdbe357e5bf46a4326c8b286c2a1e"
repository: "accelerator"
last_updated: "2026-12-29T23:21:13+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Dependency pins, install paths and update mechanism for the Python build tooling

**Date**: 2026-12-29T23:21:13+00:00
**Author**: Toby Clemson
**Git Commit**: 1d64539ab5abdbe357e5bf46a4326c8b286c2a1e
**Branch**: dependency-pins workspace, on `main@origin` (a8127354)
**Repository**: accelerator

## Research Question

For PP-1111: every dependency in `pyproject.toml` (build and dev groups) and
its locked version; why each exact pin exists and whether anything checks the
exact behaviour it claims to protect; how CI and mise install the Python
tooling and where a lock-drift check belongs; where comparable conventions are
documented; and which update mechanism fits this repository.

## Summary

- Of the six `==` pins, three have a check that would notice a version move:
  `pydantic` (committed byte-for-byte serialisation goldens), `ruff` (the lint
  lane under `select = ["ALL"]`, and `ruff format --check` over every committed
  Python file) and `pyrefly` (the strict type lane). `pyyaml`, `httpx` and
  `cryptography` have no exact-behaviour check and no security review on
  record; their tests go through public APIs with mock transports or
  ephemeral keys.
- Five floors claim versions nobody has tested: `invoke>=2.2.1` (locked
  3.0.3), `pathspec>=0.12` (locked 1.1.1, a different major), `psutil>=6`
  (7.2.2), `pytest>=8` (9.0.3) and `rich>=14.2.0` (15.0.0). `rich` is not
  imported anywhere in `tasks/` or `tests/`, and nothing in `uv.lock` depends
  on it.
- `uv lock --check` fails on **any** edit to a requirement in
  `pyproject.toml`, even one the locked version still satisfies, because
  `uv.lock` records every specifier under `[package.metadata.requires-dev]`
  (verified on a scratch copy: changing `invoke>=2.2.1` to `invoke>=3.0.3,<4`
  exits 1 with "The lockfile at `uv.lock` needs to be updated").
- No CI step checks the lock. Every install uses `--frozen`, and the inner
  `uv run ruff` / `uv run pyrefly` / `uv run pytest` calls carry no flag at
  all, so on a drifted tree they would re-lock silently in the CI workspace
  rather than fail.
- The repository already runs Dependabot: **security updates** are enabled in
  the repository settings (no `.github/dependabot.yml`), and Dependabot has
  opened uv pull requests here that raised a floor (`semver>=3.0.4,<4` to
  `>=3.1.3,<4`, commit 194c6a78). "Allow auto-merge" is on; the `main`
  ruleset requires a pull request with zero approvals and the "CI passed"
  status check.
- The natural home for the convention is a new H3 in `tasks/README.md` beside
  "Library-backed VCS dependency pins", with the one-line rule in
  `tasks/CLAUDE.md` pointing to it. The model for an enforcing test is
  `tests/unit/tasks/test_vcs_pin_lockstep.py`.

## Detailed Findings

### Every declared dependency against its locked version

| Group | Requirement today | Locked | Notes |
|---|---|---|---|
| build | `invoke>=2.2.1` | 3.0.3 | floor below anything tested; PP-1104 sets `>=3.0.3,<4` |
| build | `pathspec>=0.12` | 1.1.1 | floor in an older major |
| build | `circus>=0.19.0` | 0.19.0 | no ceiling; 0.x |
| build | `psutil>=6` | 7.2.2 | floor in an older major |
| build | `keepachangelog>=2.0.0` | 2.0.0 | no ceiling |
| build | `rich>=14.2.0` | 15.0.0 | unused; floor in an older major |
| build | `semver>=3.1.3,<4` | 3.1.3 | conforms |
| build | `tomlkit>=0.13,<0.14` | 0.13.3 | shape conforms; floor shorter than the locked version |
| build | `ziglang>=0.16.0` | 0.16.0 | no ceiling; 0.x |
| build | `cargo-zigbuild>=0.22.3` | 0.22.3 | no ceiling; 0.x |
| build | `pyyaml==6.0.3` | 6.0.3 | exact; also `pyyaml>=6` in dev |
| build | `httpx==0.28.1` | 0.28.1 | exact |
| build | `cryptography==50.0.0` | 50.0.0 | exact |
| build | `pydantic==2.14.2` | 2.14.2 | exact |
| dev | `pytest>=8` | 9.0.3 | floor in an older major |
| dev | `pytest-mock>=3.14` | 3.15.1 | floor below the lock |
| dev | `pytest-xdist>=3` | 3.8.0 | floor below the lock |
| dev | `pyyaml>=6` | 6.0.3 | duplicate of the build declaration |
| dev | `types-pyyaml>=6` | 6.0.12.20260518 | floor below the lock |
| dev | `jsonschema>=4` | 4.26.0 | floor below the lock |
| dev | `ruff==0.15.16` | 0.15.16 | exact |
| dev | `pyrefly==1.0.0` | 1.0.0 | exact |

`uv.lock` resolves no pre-release, and no locked package depends on `rich`,
`pyyaml`, `httpx`, `cryptography` or `pydantic` transitively, so each
declaration is the only thing holding its package in the lock.

### Why each exact pin exists, and what checks it

- **pyyaml** (`pyproject.toml:21-25`, added in 6d86e2e7 "Generate per-skill
  docs reference pages"). The stated reason is that the docs generator's output
  "feeds the strict docs build". The generated pages are gitignored
  (`.gitignore:28`), `tests/unit/tasks/test_docs_generate.py:156-196` checks
  substrings only, and the strict docs build fails only on broken links or
  Astro errors. `tasks/ci_experiment/workflow.py:141,201-219` does lean on
  PyYAML internals (a `SafeDumper` subclass, and YAML 1.1 reading the `on:` key
  as `True`), but its test (`tests/unit/tasks/ci_experiment/test_generator.py:409`)
  compares two dumps from the same run. No check would notice a version move.
- **httpx** (`pyproject.toml:26-29`, 47782dd6 "Switch the vendored-runtime
  HTTP client from requests to httpx"). The stated reason is that "a relock
  must not silently move the fetcher a trust check depends on". Tests use
  `httpx.MockTransport` and a `SyncByteStream` subclass
  (`tests/unit/tasks/test_vendor_fetch.py:16-31`) and check behaviour through
  the public API. The live fetch runs only in the push-only `assemble-runtime`
  job (`.github/workflows/main.yml:966-1006`, `if: github.event_name ==
  'push'` at 969), so a dependency pull request would not exercise it.
- **cryptography** (`pyproject.toml:30-33`, 6b951017 "Add requests and
  cryptography for upstream-input verification"). The stated reason is "the
  same trust-anchor reason". `tasks/shared/vendor/npm.py:33-35,107-117`
  verifies the npm registry's ECDSA P-256 signature through public hazmat
  APIs. `tests/unit/tasks/test_vendor_npm.py:27-64` uses an ephemeral key; no
  known-answer vector uses the committed `keys/npm-registry.pem`. No security
  review requiring the exact version was found
  (`meta/plans/2026-08-11-PP-726-design-vendored-runtime-distribution.md:222-225`
  records only that it was exact-pinned).
- **pydantic** (`pyproject.toml:34-37`, 856de045 "Add Pydantic and the
  build-measurement record base"). Exact behaviour is checked:
  `tests/unit/tasks/shared/ci_timing/test_record.py:244`,
  `test_comparison.py:1746`, `test_compare_ci_golden.py:280,303` and
  `test_baseline_inventory.py:1168` compare `model_dump_json` output with
  committed fixtures byte for byte, and
  `tests/unit/tasks/shared/build_measurement/test_record.py:593-597`
  (`test_every_committed_build_record_is_readable`) parses all 25 committed
  `meta/measurements/build_*.json` records.
- **ruff** and **pyrefly** (`pyproject.toml:55-61`, 7faf1e4e and 09d6875e).
  The lanes are the check: `lint:build-system:check`
  (`tasks/lint/build_system.py:13`), `format:build-system:check`
  (`tasks/format/build_system.py:13`) and `types:build-system:check`
  (`tasks/types/build_system.py:16`), all in `build-system:check`, which CI runs
  in `check-build-system` (`main.yml:369-402`). `tasks/CLAUDE.md:3-4` already
  states this rule. Neither tool is provisioned by `mise.toml`.

### Code relying on library internals (non-exact dependencies)

- **invoke**: `invoke.runners.Result` (`tasks/format/scripts.py:4`),
  `Runner.default_encoding` monkeypatched (`tests/unit/tasks/test_notices.py:273`),
  `invoke.parser.Parser`/`ParserContext` (`tests/unit/tasks/test_measure.py`),
  `Task.body` (`tests/unit/tasks/mise_task_graph.py:39`).
- **circus**: the INI schema and wire shapes (`tasks/shared/dev/circus.py:74-188`),
  `circus.util.parse_env_dict` in `tests/unit/tasks/shared/dev/test_circus.py:120`;
  `tests/integration/dev/` drives a real `circusd`.
- **pytest / pytest-xdist**: `tasks/shared/ci_timing/runner_reports.py:48-60`
  regex-parses `pytest -v` and xdist output, but its tests read committed
  fixtures, so they would not notice a format change; `tasks/test/filters.py:61`
  relies on exit code 5.
- **tomlkit**: `tomlkit.items.Table` (`tasks/shared/ci_timing/calibration_file.py:11-12`);
  round-trip tests check substrings (`tests/unit/tasks/test_version.py:198`).
- **pathspec, psutil, keepachangelog, semver, jsonschema, pytest-mock,
  ziglang, cargo-zigbuild**: public API only. `keepachangelog`'s only test
  mocks it (`tests/integration/tasks/test_release.py:215`).

### How the Python tooling is installed and run

- `mise.toml:7-8` pins `uv = "0.11.6"` and `python = "3.14.4"`;
  `tasks/ci_experiment/gate_job.py:10` repeats them by hand.
- `mise.toml:55-56`: `postinstall = "uv sync --only-group build --frozen"`
  (asserted by `tests/unit/tasks/test_host_cpu_counts.py:79-83`).
- `deps:install:python` (`mise.toml:58-60` → `tasks/deps.py:29-32`) runs
  `uv sync --all-groups --frozen`; every Python lane depends on it.
- The ten `uv run --frozen --only-group build` sites in `main.yml` (71, 162,
  263, 335, 458, 543, 668, 769, 1187, 1378) all compute cache keys through
  `tasks/shared/cache_pins.py`, which reads locked versions from `uv.lock`
  (`:108-112`, `:158-166`).
- Inside invoke, `uv run ruff`, `uv run pyrefly` and `uv run pytest` carry no
  `--frozen` or `--locked` (`tasks/lint/build_system.py:13,26`,
  `tasks/format/build_system.py:13,25`, `tasks/types/build_system.py:16`,
  `tasks/test/unit.py:87,98,109`, `tasks/test/integration.py:116-249`).
- Nothing runs `uv lock` or `uv lock --check`. `tasks/ci_experiment/admission.py:19`
  treats `pyproject.toml` and `uv.lock` as protected files.
- No mise `[env]` sets `UV_FROZEN` or `UV_LOCKED`. Setting `UV_LOCKED=1`
  globally would also turn `uv lock` into a check, which would stop a
  contributor relocking, so a dedicated check task is the safer shape.

### Where a drift check would go

- A lint module following `tasks/lint/git_tokens.py:29-56` (a pure function
  plus a thin `@task def check`), or shelling out like
  `tasks/lint/build_system.py:9-19`. It is exported from
  `tasks/lint/__init__.py`, added to the `lint` collection in
  `tasks/__init__.py:99-119`, declared as a mise task like
  `[tasks."lint:git-tokens:check"]` (`mise.toml:757-760`) and added to
  `build-system:check.depends` (`mise.toml:769`) and `lint:check.depends`
  (`mise.toml:923`).
- `tests/unit/tasks/test_mise.py:50-56` lists `_BUILD_SYSTEM_CHECK_GATES`, and
  tests at `:143-156` assert each gate is wired into both aggregates, so a new
  gate is named there first.
- CI picks it up through `check-build-system` (`main.yml:369-405`) with no new
  job, which keeps `ci-passed.needs` and its guard
  (`tests/unit/tasks/test_workflows.py:839-880`) unchanged.

### Where comparable conventions are documented

- `tasks/README.md:285-363`, "Library-backed VCS dependency pins": a bold rule,
  its reason, then the enforcing test named by path
  (`tests/unit/tasks/test_vcs_pin_lockstep.py`). It sits among the H3s that
  follow "## Conventions (learn once)" (`tasks/README.md:65`).
- `tasks/CLAUDE.md:3-4`: the one existing statement of Python pinning policy
  (ruff and pyrefly exact).
- Inline reasons above pins in `pyproject.toml:21-61`, `cli/Cargo.toml:64-234`
  ("the exact-pin discipline", "behaviour-stable, so the exact-pin discipline
  is not warranted") and `mise.toml:6-53`.
- `RELEASING.md:205-304` and `pins.toml` cover vendored-runtime trust anchors,
  not package-manager pins. `CONTRIBUTING.md` and `README.md` say nothing
  about pins.
- `meta/decisions/ADR-0050-mise-invoke-task-runner.md:32-34,76`: tools pinned
  exactly in `mise.toml`. No ADR covers Python dependency pinning.

### Enforcing-test precedents

- `tests/unit/tasks/test_vcs_pin_lockstep.py`: reads manifests with `tomllib`,
  asserts specifier shape (`startswith("=")`, `startswith("~")`, lines 69-85),
  cross-checks `mise.toml` against `Cargo.toml` (60-66), and asserts the
  rationale comment above a pin survives (`_comment_above`, 44-57).
- `tests/unit/tasks/test_python_coverage.py:59-89` parses `pyproject.toml`
  and pins tool configuration exactly.
- `tests/unit/tasks/test_host_cpu_counts.py:71-83` parses build-group names.

### Repository settings and the update mechanism

- `gh api repos/atomicinnovation/accelerator`: `allow_auto_merge: true`,
  Dependabot security updates enabled, no `.github/dependabot.yml`.
- Ruleset "Default" on the default branch: pull request required, 0 approving
  reviews, required status check "CI passed"; bypass for organisation admins,
  a repository role, and one integration. There is no CODEOWNERS file.
- Dependabot history on `main`: uv pull requests 7ebed143 (lock only),
  4cb67add (`tornado`, transitive), 194c6a78 (`semver` floor raised); npm pull
  requests f9eea952, 4f7126b6, fdf43f94, cc31593a.
- Renovate (from the web research below): the `pep621` manager reads
  `[dependency-groups]` and updates `uv.lock` with `uv lock --upgrade-package`;
  `enabledManagers: ["pep621"]` keeps it off Cargo, npm and mise; it takes its
  `uv` version from `constraints.uv` or `[tool.uv] required-version`; automerge
  is built in by update type, and labels a `0.x` minor update "minor", so it
  must be excluded with `matchCurrentVersion: "!/^0/"`; it has a config
  validator. It needs the Mend GitHub App, or a self-hosted action with an app
  token (pull requests opened with `GITHUB_TOKEN` do not trigger CI).
- Dependabot version updates: `package-ecosystem: uv` is generally available;
  GitHub chooses its `uv` (documented as 0.11, matching the `mise.toml` minor);
  one pull request per dependency unless grouped; automerge needs a workflow
  using `dependabot/fetch-metadata` and `gh pr merge --auto`; whether `uv`
  honours `versioning-strategy` is disputed between sources, though the
  `semver` pull request here did raise the floor.
- `.github/workflows/runtime-pin-guard.yml` is an in-repo scheduled guard for
  vendored-runtime pins only (`tasks/shared/vendor/pin_guard/guard.py:81-121`);
  it touches no Python pins.

## Code References

- `pyproject.toml:10-62` — both dependency groups and their inline reasons
- `pyproject.toml:69-70` — `[tool.uv] prerelease = "allow"`
- `uv.lock:42-80` — `[package.metadata.requires-dev]`, the recorded specifiers
- `mise.toml:7-8,55-60` — uv/python pins, postinstall sync, `deps:install:python`
- `mise.toml:757-769,923` — a lint gate's registration and the aggregates
- `tasks/deps.py:29-32` — `uv sync --all-groups --frozen`
- `tasks/lint/git_tokens.py:29-56` — model for a small check task
- `tests/unit/tasks/test_mise.py:50-56,143-156` — gate wiring guard
- `tests/unit/tasks/test_vcs_pin_lockstep.py:39-144` — model for a pin test
- `.github/workflows/main.yml:369-405,931-958` — `check-build-system`, `ci-passed`
- `tasks/README.md:285-363` — the pin-convention section to sit beside
- `tasks/CLAUDE.md:3-4` — the existing ruff/pyrefly rule

## Architecture Insights

- The repository already separates "what is installed" (exact pins in
  `mise.toml`, hash-pinned `mise.lock`, `uv.lock`, `Cargo.lock`) from "what is
  declared". The Cargo workspace already has the convention PP-1111 wants for
  Python: exact only where behaviour is sensitive, with the reason written
  above the pin, and a test that keeps the reason.
- The pins whose reason is "a relock must not silently move …" predate any
  drift check. Once the lock is checked and every update arrives as its own
  reviewed pull request, a relock cannot move them silently, which is the
  concern those comments name.
- The live trust path (`httpx` fetch, `cryptography` signature check) runs
  only after merge, on push. An update pull request for either package is
  covered by unit tests only.

## Historical Context

- `meta/plans/2026-06-10-PP-120-repo-wide-linting-formatting-static-analysis.md` —
  the strict mandate that exact-pinned ruff and pyrefly.
- `meta/plans/2026-07-10-PP-723-make-the-docs-amazing.md:53,199-203` — PyYAML
  added "version-pinned".
- `meta/plans/2026-08-11-PP-726-design-vendored-runtime-distribution.md:222-225` —
  cryptography exact-pinned for the npm signature check.
- `meta/plans/2026-10-09-PP-755-scheduled-advisory-and-age-guards.md` — httpx
  fetch client and the runtime pin guard.
- `meta/plans/2026-10-30-PP-960-build-performance-measurement-harness.md:459` —
  "Add Pydantic … with an exact pin to the latest stable".
- `meta/plans/2026-08-03-PP-718-library-backed-vcs-adapter.md:766-794` — the
  Cargo exact/tilde reasoning for jj-lib and gix.
- `meta/decisions/ADR-0050-mise-invoke-task-runner.md` — mise owns tool pins.

## Related Research

- `meta/research/codebase/2026-06-09-PP-120-repo-wide-linting-formatting-static-analysis.md`
- `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
- `meta/research/codebase/2026-10-09-PP-755-scheduled-advisory-and-age-guards.md`

## External sources

- Renovate pep621 manager: https://docs.renovatebot.com/modules/manager/pep621/
- uv and Renovate: https://docs.astral.sh/uv/guides/integration/renovate/
- Renovate uv processor: https://raw.githubusercontent.com/renovatebot/renovate/main/lib/modules/manager/pep621/processors/uv.ts
- Renovate configuration options: https://docs.renovatebot.com/configuration-options/
- Renovate automerge: https://docs.renovatebot.com/key-concepts/automerge/
- Renovate config validation: https://docs.renovatebot.com/config-validation/
- Dependabot options: https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference
- Dependabot uv GA: https://github.blog/changelog/2025-03-13-dependabot-version-updates-now-support-uv-in-general-availability/
- Dependabot supported ecosystems: https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories
- Automating Dependabot with Actions: https://docs.github.com/en/code-security/dependabot/working-with-dependabot/automating-dependabot-with-github-actions
- dependabot-core #12162 (uv versioning-strategy): https://github.com/dependabot/dependabot-core/issues/12162
- dependabot-core #14073 (uv lockfile-only transitive updates): https://github.com/dependabot/dependabot-core/issues/14073
- uv CLI reference (`lock --check`, `--locked`, `--frozen`): https://docs.astral.sh/uv/reference/cli/
- uv locking and syncing: https://docs.astral.sh/uv/concepts/projects/sync/
- GitHub auto-merge: https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/automatically-merging-a-pull-request

## Open Questions

- Which update mechanism: Dependabot version updates (already trusted here,
  no new app, automerge through an in-repo workflow) or Renovate (richer
  native rules, needs a third-party app with write access or a self-hosted
  action with an app token).
- Whether `httpx` and `cryptography` keep `==` under rule 3's "security
  review" limb; no review exists today.
- Whether to remove `rich`, which nothing imports.
- Whether Dependabot's `uv` ecosystem honours `versioning-strategy` reliably;
  observed behaviour here is that it raised a floor.
