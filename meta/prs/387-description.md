---
type: "pr-description"
id: "387"
title: "[PP-1111] Pin build dependencies by one convention and let CI refuse lock drift"
date: "2026-12-30T10:31:47+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1111"
parent: "work-item:PP-1111"
relates_to: ["work-item:PP-1116"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/387"
pr_number: 387
tags: ["build-system", "dependencies", "uv", "dependabot"]
revision: "7a6b8b2da83b3663dde1c13bb459e545db140621"
repository: "accelerator"
last_updated: "2026-12-30T12:35:55+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1111] Pin build dependencies by one convention and let CI refuse lock drift

## Summary

The build tooling's Python dependencies had no consistent pinning rule, and CI did not notice when `pyproject.toml` and `uv.lock` disagreed. This PR writes one convention down, brings every declaration in line with it, makes CI fail on drift, and asks Dependabot to propose updates. No dependency is updated here.

**After the merge, Dependabot starts to open version-update pull requests, one at a time. A person must merge each one.** Until someone merges or closes the open one, no further version update is proposed. Expect a backlog: 14 of the 20 declared packages have an update waiting now, and eight of those cross a ceiling or move an exact pin. At one a weekday, that takes about three weeks or more.

## Changes

- **The convention.** `tasks/README.md` has a new section, "Python build-dependency pins". It states the five rules, how to add or update a dependency, how updates arrive, what to run before merging one, how to repair one, when to give one up, and how to back one out. `pyproject.toml` and `tasks/CLAUDE.md` point to it.
- **The drift check.** `lint:uv-lock:check` runs `uv lock --check`. It is part of `build-system:check`, so the `check-build-system` job runs it on every pull request, and "CI passed" needs that job.
- **No silent relock.** Every `uv run` and `uv sync` in `tasks/`, `tests/`, `mise.toml` and the workflows passes `--frozen`, so no task or test can repair a drifted lock before the check reads it. A test holds this, and holds the commands in the `.claude/` documents and the root `CLAUDE.md` to it. After editing `pyproject.toml`, run `uv lock` yourself.
- **`CLAUDE.md`.** Its two hand-run test commands, for a skill's tests and for `.claude/hooks/tests`, now take `--frozen`. The user approved this change on 2026-12-30. Nothing else in the file changes.
- **The declarations.** Each requirement is now `>=<locked version>,<<next breaking release>`. The exceptions are `pydantic`, `ruff` and `pyrefly`, which stay exact, each with a comment that names the check that would notice a move. `pyyaml` is declared once, in `build`.
- **A conformance test.** `test_python_dependency_pins.py` fails if a floor is not the locked version, a ceiling is not the next breaking release, an exact pin names no existing check, or a dependency is declared outside the groups. The small model behind it is `tasks/shared/python_requirements.py`.
- **`rich` is removed**, in a commit of its own, with no change of behaviour. Nothing imports it and no locked package depends on it.
- **Dependabot.** `.github/dependabot.yml` covers only `pyproject.toml` and `uv.lock`. It checks daily, keeps one version update open at a time, and waits until a release is seven days old. Security updates are bound by neither limit. A test refuses any setting that would quietly narrow the updates, such as an `ignore` range.
- **A test for the changelog release.** `keepachangelog` now runs for real in a unit test. Until now it first ran in a stable release.
- **Two tests freed from today's versions.** The cache-pin and drift tests no longer depend on the current `circus` and `semver` versions, so an update to either will not break them.

### Every `uv.lock` difference

No locked version moves and no package is added.

| Difference | Reason |
|---|---|
| `rich` 15.0.0 is gone, with its two entries under the project | Nothing imports it, and no locked package depends on it |
| `markdown-it-py` 4.0.0 is gone | Only `rich` needed it |
| `mdurl` 0.1.2 is gone | Only `markdown-it-py` needed it |
| The project's `dev` list loses `pyyaml`, in both places it appears | It was declared in both groups and is now declared once, in `build`. It stays locked at 6.0.3 |
| Ten `build` specifiers change: `cargo-zigbuild`, `circus`, `cryptography`, `httpx`, `keepachangelog`, `pathspec`, `psutil`, `pyyaml`, `tomlkit`, `ziglang` | The lock records each requirement as declared, and these now have the tested floor and the ceiling |
| Five `dev` specifiers change: `jsonschema`, `pytest`, `pytest-mock`, `pytest-xdist`, `types-pyyaml` | The same |
| `revision` goes from 5 to 3 | This is `uv`'s own number for the lock format. A newer `uv` wrote 5, and the version pinned in `mise.toml` writes 3. The drift check accepts either |

`pygments` stays, because `pytest` needs it. `[tool.uv]` is unchanged, and the lock holds no pre-release.

## Context

- Work item: `meta/work/PP-1111-dependency-pinning-convention-for-the-build-tooling.md`
- Plan: `meta/plans/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling.md`
- Validation: `meta/validations/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling-validation.md`
- Follow-up: PP-1116 would merge in-range `dev` updates automatically. It is deferred. This PR carries its work item, its plan and its Linear sync record.

## Testing

- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0 at the top of the stack, which is this PR with all the others below it. `fix` changed nothing. Only the stack's PR descriptions changed after that run
- [x] The skill suites that CI does not run pass there too: 531 tests of the orchestration skills, 1130 of `explore-pr` and 330 of `.claude/hooks`
- [x] With a requirement edited and no relock, `test_mise.py` leaves `uv.lock` alone. Without the fix, the same test rewrote it
- [x] With an unsupported version in `uv.lock`, only the tests that read the lock fail, and each names the package
- [x] With a requirement edited and no relock, `mise run build-system:check` fails, says the lock "needs to be updated" and leaves `uv.lock` alone. On a scratch copy, `uv lock` then makes the check pass
- [x] The conformance test fails for a low floor, a wrong ceiling (next major, and next minor for `0.x`), an exact pin without a reason, and a package declared in both groups
- [x] `.github/dependabot.yml` passes the published Dependabot JSON schema. This is not GitHub's own validation
- [x] `check-build-system` runs `mise run build-system:check` on every pull request, that task includes the drift check, and "CI passed" needs that job. This is read from `main.yml` and `mise.toml`

Nobody has seen the drift check fail in a real CI run. On 2026-12-30 the user accepted the local proof and the wiring in its place.

These can only be checked after the merge:

- [ ] The repository's Dependabot tab shows the `uv` entry with no configuration error
- [ ] The first update pull request touches only `pyproject.toml` and `uv.lock`, raises one floor, keeps its ceiling and passes `check-build-system`

## Notes for Reviewers

- **Stacked, and merged together through #387.** #388, #386, #380, #385, #389, #383 and #387 are stacked in this order on #384. This PR sits on #383 and holds the commits below it until they merge. #387 is merged with a merge commit, which brings all seven to `main`.
- **Updates to the `build` group deserve care.** The unattended `prerelease` job installs that group and has a step that holds the release signing key. For `httpx`, `cryptography`, `ziglang` and `cargo-zigbuild`, pull-request CI leaves checks out. The README gives the steps, and installing the update comes before the check: the commands do not install Python packages, so on their own they would test the old version.
- **Why those commands do not install it themselves.** `assemble-runtime` runs one of them just before it assembles the runtime archives. A task dependency would install the `dev` group in that job.
- **Dependabot uses its own, newer `uv`.** If the pinned `uv` would lock something different, the drift check fails and a person runs `uv lock` on that branch.
- **Accepted risk.** Two pull requests merged against the same `main` can land a combination that no CI run checked. The README says how to recover.
- **A security-review pin is not supported yet.** The rules allow an exact pin that rests on a security review alone, but the test needs a named check. The first such pin will have to change the test.
