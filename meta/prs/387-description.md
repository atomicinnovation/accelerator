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
revision: "479a0a1c66d4b31f704a72ed4011deea77a9f421"
repository: "accelerator"
last_updated: "2026-12-30T10:32:45+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1111] Pin build dependencies by one convention and let CI refuse lock drift

## Summary

The build tooling's Python dependencies had no consistent pinning rule, and CI did not notice when `pyproject.toml` and `uv.lock` disagreed. This PR writes one convention down, brings every declaration in line with it, makes CI fail on drift, and asks Dependabot to propose updates. No dependency is updated here.

**After the merge, Dependabot starts to open version-update pull requests, one at a time. A person must merge each one.** Until someone merges or closes the open one, no further version update is proposed.

## Changes

- **The convention.** `tasks/README.md` has a new section, "Python build-dependency pins". It states the five rules, how to add or update a dependency, how updates arrive, what to run before merging one, and how to back one out. `pyproject.toml` and `tasks/CLAUDE.md` point to it.
- **The drift check.** `lint:uv-lock:check` runs `uv lock --check`. It is part of `build-system:check`, so the `check-build-system` job runs it on every pull request, and "CI passed" needs that job.
- **No silent relock.** Every `uv run` under `tasks/` now passes `--frozen`, so no task can repair a drifted lock before the check reads it. A test holds this. After editing `pyproject.toml`, run `uv lock` yourself.
- **The declarations.** Each requirement is now `>=<locked version>,<<next breaking release>`. The exceptions are `pydantic`, `ruff` and `pyrefly`, which stay exact, each with a comment that names the check that would notice a move. `pyyaml` is declared once, in `build`.
- **A conformance test.** `test_python_dependency_pins.py` fails if a floor is not the locked version, a ceiling is not the next breaking release, or an exact pin names no existing check. The small model behind it is `tasks/shared/python_requirements.py`.
- **`rich` is removed**, in a commit of its own, with no change of behaviour. Nothing imports it and no locked package depends on it.
- **Dependabot.** `.github/dependabot.yml` covers only `pyproject.toml` and `uv.lock`. It checks daily, keeps one version update open at a time, and waits until a release is seven days old. Security updates are bound by neither limit.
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

- [x] The bare `mise run` exited 0 on 792ce073. Since then only documents under `meta/`, the Linear sync record and two comments in `pyproject.toml` have changed
- [x] `mise run fix && mise run check` exits 0, and `fix` changed nothing. After the two comments changed, `mise run build-system:check` and the pin tests passed again
- [x] The new and changed tests: 202 unit tests and 4 integration tests passed
- [x] With a requirement edited and no relock, `mise run build-system:check` fails, says the lock "needs to be updated" and leaves `uv.lock` alone. On a scratch copy, `uv lock` then makes the check pass
- [x] The conformance test fails for a low floor, a wrong ceiling (next major, and next minor for `0.x`), an exact pin without a reason, and a package declared in both groups
- [x] `.github/dependabot.yml` passes the published Dependabot JSON schema. This is not GitHub's own validation
- [ ] The drift check failing in a real CI run. This has only been shown locally, because it needs a throwaway branch

These can only be checked after the merge:

- [ ] The repository's Dependabot tab shows the `uv` entry with no configuration error
- [ ] The first update pull request touches only `pyproject.toml` and `uv.lock`, raises one floor, keeps its ceiling and passes `check-build-system`

## Notes for Reviewers

- **Updates to the `build` group deserve care.** The unattended `prerelease` job installs that group and has a step that holds the release signing key. For `httpx`, `cryptography`, `ziglang` and `cargo-zigbuild`, pull-request CI leaves a check out, and the README names the command to run first.
- **Dependabot uses its own, newer `uv`.** If the pinned `uv` would lock something different, the drift check fails and a person runs `uv lock` on that branch.
- **Accepted risk.** Two pull requests merged against the same `main` can land a combination that no CI run checked. The README says how to recover.
- **A security-review pin is not supported yet.** The rules allow an exact pin that rests on a security review alone, but the test needs a named check. The first such pin will have to change the test.
