---
type: "work-item"
id: "PP-1111"
external_id: "PP-1111"
aliases: ["draft-hjm77r"]
title: "Dependency-pinning convention for the build tooling"
date: "2026-12-29T23:04:37+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "medium"
tags: ["build-system", "dependencies"]
last_updated: "2026-12-29T23:04:37+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1111: Dependency-pinning convention for the build tooling

**Kind**: Task
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

The build tooling's Python dependencies are declared in `pyproject.toml` with
no consistent rule: some carry an untested floor, some a ceiling, some an
exact pin, and nothing checks that `pyproject.toml` and `uv.lock` agree. This
task writes one convention down, brings every declaration in line with it,
makes CI refuse drift between the two files, and sets up the mechanism that
proposes updates, so a reader can tell from `pyproject.toml` which version
the code has been tested against and where compatibility stops being assumed,
and every update is a deliberate step.

## Context

Today `pyproject.toml` mixes styles. `invoke>=2.2.1` declares a floor the lock
(3.0.3) has long moved past, so it claims the code works with versions nobody
has tested. `rich>=14.2.0` has a floor and no ceiling; `semver>=3.1.3,<4` and
`tomlkit>=0.13,<0.14` already follow a floor-and-ceiling shape; and
`pyyaml==6.0.3`, `httpx==0.28.1`, `cryptography==50.0.0`, `pydantic==2.14.2`,
`ruff==0.15.16` and `pyrefly==1.0.0` are exact pins, each with an inline reason
of differing strength.

CI installs with `uv run --frozen`, which uses `uv.lock` as is but does not
check that the lock still satisfies `pyproject.toml`. An edit to
`pyproject.toml` without a relock therefore passes CI while the declared and
installed versions disagree.

There is no automated update mechanism (no Renovate or Dependabot), so updates
happen ad hoc.

PP-1104 (PR #371, not yet merged) sets `invoke>=3.0.3,<4` under the
floor-and-ceiling rule below; the snapshot above is from before it merges.
This task generalises that one decision to the whole file.

The agreed convention:

1. **Two layers, one job each.** `mise.toml` and `uv.lock` decide exactly what
   is installed. `pyproject.toml` states only the versions the code is known
   to work with: the floor is a version the code has been tested against, and
   the ceiling is where compatibility stops being assumed. Versions between
   them are expected to work, not claimed as tested.
2. **Tested floor, next-major ceiling.** Each `pyproject.toml` requirement is
   `>=<tested>,<<next major>` (for example `>=3.0.3,<4`); for a `0.x` package
   the ceiling is the next minor (`>=0.13.3,<0.14`). The floor is a version the
   code was tested against, usually the locked one; a floor below anything ever
   tested is a false claim.
3. **Exact pins only by exception.** `==` is used only where exact behaviour is
   tested (for example byte-for-byte golden output or an audited lint rule
   set) or a security review requires it, and each records its reason.
4. **CI refuses drift** between `pyproject.toml` and `uv.lock`.
5. **Updates are deliberate and regular.** One pull request per update, run
   against the full suite. An update that stays inside the declared range (a
   minor or patch update under rule 2) may merge on green CI; an update that
   crosses a ceiling or moves an exact pin (a major update, or the next minor
   of a `0.x` package) needs a person. Where code relies on a library's
   internals, the tests are the real protection and the ceiling makes the
   upgrade a conscious step.

"Tested" in these rules means the suite has run green against that version;
the convention documentation states this next to the rules.

## Requirements

- Document the convention once, in the place the repository keeps comparable
  build-tooling conventions (chosen during planning from the existing
  documents), and point to it from `pyproject.toml` rather than restating it
  per dependency. The same documentation names the CI job that runs the drift
  check and any repository setting the update mechanism relies on.
- Rewrite every requirement in the `build` and `dev` groups of
  `pyproject.toml` that is not kept as an exact pin under rule 3 to the
  tested-floor, next-major-ceiling form, with the floor set to the full
  version locked in `uv.lock` when this task lands. `semver` and `tomlkit`
  have the right shape today; `tomlkit`'s floor still moves from `0.13` to the
  locked `0.13.3`.
- Review each existing exact pin against rule 3: keep it, with a reason that
  names the test, lint lane or security review that depends on the exact
  version, or convert it to the floor-and-ceiling form.
- Declare a package that appears in more than one group the same way in each,
  or once.
- Make CI fail when `uv.lock` does not satisfy `pyproject.toml` (for example
  with `uv lock --check`, or by installing with `uv sync --locked`).
- Choose, configure and document the mechanism that proposes updates to
  `pyproject.toml` and `uv.lock`, one per pull request on a stated schedule,
  with automatic merging only for updates inside the declared range. Its
  configuration covers only these two files.
- Keep every version resolved in `uv.lock` unchanged unless a change cannot be
  avoided, and list any such change, with its reason, in the pull request
  description. This task sets out to update no dependency.

## Acceptance Criteria

- [ ] Given the repository's documentation, when a contributor looks up how to
  declare a Python build dependency, then one section states the five rules
  above, and `pyproject.toml` refers to it.
- [ ] Given `pyproject.toml`, when each requirement in the `build` and `dev`
  groups is read, then it is either `>=<floor>,<<ceiling>` with the ceiling at
  the next major (next minor for `0.x`), or an `==` pin whose recorded reason
  either names, by identifier, a test or lint lane that checks the package's
  exact behaviour (byte-for-byte output or an audited rule set) and says what
  it would detect if the version moved, or cites a security review that can be
  found from the reason.
- [ ] Given each floor-and-ceiling requirement, when it is compared with
  `uv.lock` at the commit that lands this task, then its floor equals the
  full locked version of that package.
- [ ] Given a package declared in both groups, when the declarations are
  compared, then they are identical or the package appears once.
- [ ] Given the resolved package names and versions in `uv.lock` before and
  after the change, when they are compared, then they are identical, or every
  difference is listed with its reason in the pull request description; the
  `[tool.uv]` table is unchanged and `uv.lock` resolves no pre-release.
- [ ] Given a `pyproject.toml` edited so that `uv.lock` no longer satisfies it,
  when the CI drift check's command is run, then it exits non-zero and its
  output says the lock needs updating; after `uv lock` it exits zero. A CI run
  on a branch carrying that edit fails the named job, which runs on every pull
  request and is named in the documentation.
- [ ] Given the update mechanism's committed configuration, when it is read,
  then it covers only `pyproject.toml` and `uv.lock`, opens one pull request
  per update on a stated schedule, allows automatic merging only for updates
  inside the declared range, and requires a person for any other; the
  configuration passes the tool's own validator; and each repository setting
  the documentation names (for example the drift job as a required check) is
  confirmed applied before automatic merging is switched on, with each
  setting's observed value recorded in the pull request description. If the
  plan chooses an in-repo task instead, this criterion is replaced by a linked
  follow-up item and the documented choice.
- [ ] Given the change, when `mise run` runs, then it exits 0.

## Open Questions

- Which update mechanism: Renovate (supports `uv.lock`, grouped or per-update
  pull requests, and automerge rules by update type), Dependabot (native to
  GitHub, supports `uv`, coarser automerge control), or a scheduled in-repo
  task? The plan decides, with its reasons. Choosing an in-repo task means
  building new tooling, so that choice would move the mechanism to a
  follow-up item and leave this one with the convention, rewrite and drift
  check.
  Answered on 2026-12-29: Dependabot (see the Decision Log).
- Does an update inside the declared range also raise the `pyproject.toml`
  floor to the newly locked version (keeping the floor the version CI last
  tested), or move only `uv.lock`? Either way it stays inside the range, so it
  remains eligible for automatic merging. The plan proposes one.
- Should a test enforce rules 2 and 3 mechanically (every requirement has a
  floor and ceiling or a recorded `==` reason)? The plan proposes it as an
  option for the requester to accept or decline; it is not required by this
  item, and declining it leaves the item complete.

## Dependencies

- Blocked by: none.
- Sequence after: PP-1104 (PR #371), which rewrites the same `invoke` line.
  Starting before it merges means redoing or conflicting with that change.
- Order within this task: the CI drift check lands before the update mechanism
  is switched on, so no automatic merge happens without it.
- External: the update mechanism may need repository settings that only an
  administrator can change (an installed GitHub App, "Allow auto-merge",
  required status checks); the plan names each, and who applies it.
- External: the update mechanism relocks with its own copy of `uv`, while CI
  and the drift check use the `uv` pinned in `mise.toml`. The plan checks the
  two produce the same lock and says what happens when they differ.

## Assumptions

- The convention covers the Python build tooling declared in `pyproject.toml`
  and locked in `uv.lock`. `mise.toml` tool pins keep their exact pins (rule 1
  makes them an install layer) and are not covered by the update mechanism;
  Cargo and npm manifests are out of scope.
- The `ruff` and `pyrefly` exact pins meet rule 3, because their audited rule
  sets are exact behaviour the lint lanes depend on.
- `[tool.uv] prerelease = "allow"` stays as it is; `uv.lock` resolves no
  pre-release today, and this task does not change that setting.

## Technical Notes

- CI installs at `.github/workflows/main.yml` through `uv run --frozen
  --only-group build`; `mise.toml` runs `uv sync --only-group build --frozen`
  on install.
- `pyyaml` appears in both groups (`==6.0.3` in `build`, `>=6` in `dev`).

## Drafting Notes

- Kind is `task`: the change is tooling and documentation with no end-user
  story.
- "Tested" is read as "the suite has run green against it". For this task that
  is the version locked when it lands, which is what the floor criterion
  checks.
- Rule 5's "minor" and "major" are read as "inside the declared range" and
  "crosses a ceiling or moves an exact pin", so a `0.x` minor update needs a
  person, as a major does.
- Out of scope: updating any dependency to a newer version. The regular
  updates the task sets up start after it lands.
- The `pyyaml`, `httpx`, `cryptography` and `pydantic` pins give reasons ("a
  relock must not silently move …") that rules 4 and 5 may already cover
  (rule 5 makes every move a reviewed pull request; rule 4 stops a lock that
  disagrees with `pyproject.toml`); whether each still needs `==` is left to the
  research and plan rather than decided here.
- The update mechanism stays in this task, as agreed, rather than a follow-up
  item.
- PP-1104 is named in the body but not in `relates_to`: its work item is not
  yet on `main`, so a typed link would dangle until PR #371 merges.

## Decision Log

- 2026-12-29 (UTC): the coordinator decided (Q4, option A) that Dependabot,
  not Renovate, proposes updates to `pyproject.toml` and `uv.lock`. No new
  third party gains write access, and the merge rules are tested code in
  the repository.
- 2026-12-29 (UTC): the coordinator decided (Q6, option A) that every
  `uv run` under `tasks/` takes `--frozen`, and a source-scan test keeps it
  so. No lane can re-lock a drifted tree before the drift check reads it.
  After editing `pyproject.toml`, a contributor runs `uv lock`.

## References

- Related: PP-1104 (PR #371), which sets `invoke>=3.0.3,<4`.
- `pyproject.toml`, `uv.lock`, `mise.toml`, `.github/workflows/main.yml`.
