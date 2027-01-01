---
type: "work-item"
id: "PP-1111"
external_id: "PP-1111"
aliases: ["draft-hjm77r"]
title: "Dependency-pinning convention for the build tooling"
date: "2026-12-29T23:04:37+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "medium"
tags: ["build-system", "dependencies"]
last_updated: "2027-01-01T09:42:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
blocks: ["work-item:PP-1116"]
---
# PP-1111: Dependency-pinning convention for the build tooling

**Kind**: Task
**Status**: Done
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
   the ceiling is the next minor (`>=0.13.3,<0.14`). The floor is always the
   locked version, which is the one the code was last tested against; a floor
   below anything ever tested is a false claim.
3. **Exact pins only by exception.** `==` is used only where exact behaviour is
   tested (for example byte-for-byte golden output or an audited lint rule
   set) or a security review requires it, and each records its reason.
4. **CI refuses drift** between `pyproject.toml` and `uv.lock`.
5. **Updates are deliberate and regular.** One pull request per update, run
   against the full suite. An update that touches only the `dev` group and
   stays inside the declared range (a minor or patch update under rule 2) may
   merge on green CI. Nothing merges one automatically yet: until PP-1116, a
   person merges every update. Every other kind always needs a person: any
   update to the `build` group, security updates included, because the
   unattended prerelease job installs that group and has a step that holds the
   release signing key; one that crosses a ceiling or moves an exact pin (a
   major update, or the next minor of a `0.x` package); and one that moves only
   the lock. Where code relies on a library's internals, the tests are the
   real protection and the ceiling makes the upgrade a conscious step.

"Tested" in these rules means the suite has run green against that version;
the convention documentation states this next to the rules.

## Requirements

- Document the convention once, in the place the repository keeps comparable
  build-tooling conventions (chosen during planning from the existing
  documents), and point to it from `pyproject.toml` rather than restating it
  per dependency. The same documentation names the CI job that runs the drift
  check, and says that a person merges every update.
- Rewrite every requirement in the `build` and `dev` groups of
  `pyproject.toml` that is not kept as an exact pin under rule 3 to the
  tested-floor, next-major-ceiling form, with the floor set to the full
  version locked in `uv.lock` when this task lands. `semver` and `tomlkit`
  have the right shape today; `tomlkit`'s floor still moves from `0.13` to the
  locked `0.13.3`.
- Review each existing exact pin against rule 3: keep it, with a reason that
  names the test, lint lane or security review that depends on the exact
  version, or convert it to the floor-and-ceiling form.
  `pyyaml`, `httpx` and `cryptography` take the floor-and-ceiling form.
- Remove `rich`, which nothing imports and no locked package depends on, in a
  commit of its own.
- Declare a package that appears in more than one group the same way in each,
  or once.
- Add a test that holds `pyproject.toml` to rules 2 and 3 against `uv.lock`.
- Make CI fail when `uv.lock` does not satisfy `pyproject.toml` (for example
  with `uv lock --check`, or by installing with `uv sync --locked`), and keep
  every `uv run` under `tasks/` from re-locking a drifted tree first.
- Configure and document Dependabot as the mechanism that proposes updates to
  `pyproject.toml` and `uv.lock`: a daily check, one open version update at a
  time, and a seven-day cooldown on new releases, with security updates exempt
  from both limits. Its configuration covers only these two files.
- Document the accepted risk that two pull requests merged against the same
  `main` can land a combination no CI run checked.
- Keep every version resolved in `uv.lock` unchanged. Removing `rich` takes
  exactly `rich`, `markdown-it-py` and `mdurl` out of the lock; `pygments`
  stays, because `pytest` needs it. This task updates no dependency.

## Acceptance Criteria

- [x] Given the repository's documentation, when a contributor looks up how to
  declare a Python build dependency, then one section states the five rules
  above, and `pyproject.toml` refers to it.
- [x] Given `pyproject.toml`, when each requirement in the `build` and `dev`
  groups is read, then it is either `>=<floor>,<<ceiling>` with the ceiling at
  the next major (next minor for `0.x`), or an `==` pin whose recorded reason
  either names, by identifier, a test or lint lane that checks the package's
  exact behaviour (byte-for-byte output or an audited rule set) and says what
  it would detect if the version moved, or cites a security review that can be
  found from the reason.
- [x] Given each floor-and-ceiling requirement, when it is compared with
  `uv.lock` at the commit that lands this task, then its floor equals the
  full locked version of that package.
- [x] Given a package declared in both groups, when the declarations are
  compared, then they are identical or the package appears once.
- [x] Given `pyproject.toml` and `uv.lock`, when the unit tests run, then a
  test fails if any requirement in either group has a floor other than its
  locked version, a ceiling other than the next major (next minor for `0.x`),
  or an `==` pin without a recorded reason.
- [x] Given the resolved package names and versions in `uv.lock` before and
  after the change, when they are compared, then the only differences are that
  `rich`, `markdown-it-py` and `mdurl` are gone, and the pull request
  description lists them with the reason; the `[tool.uv]` table is unchanged
  and `uv.lock` resolves no pre-release.
- [x] Given a `pyproject.toml` edited so that `uv.lock` no longer satisfies it,
  when the drift check's command is run, then it exits non-zero and its output
  says the lock needs updating; after `uv lock` it exits zero. The
  `check-build-system` job, which the documentation names, runs that same
  command on every pull request: it runs `mise run build-system:check`, which
  depends on `lint:uv-lock:check` (`[tasks."build-system:check"]` in
  `mise.toml`). "CI passed" needs that job (the `needs` list of `ci-passed` in
  `.github/workflows/main.yml`).
- [x] Given the update mechanism's committed configuration, when it is read,
  then it covers only `pyproject.toml` and `uv.lock`, checks daily, allows one
  open version update at a time, one update per pull request, and waits seven
  days after a release before proposing it; and the configuration passes the
  tool's own validator.
  *Evidence (2026-12-31):* the user looked at the Dependabot tab. It lists
  `uv.lock` alone and shows no configuration error. Two jobs there say
  "Dependabot cannot open any more pull requests". That is this file's own limit
  of one open update at work, because #393 was open.
- [x] Given the change, when `mise run` runs, then it exits 0.

## Open Questions

None. The Decision Log records the answers to the questions this item opened
with: the update mechanism, whether an update raises the floor, and whether a
test enforces rules 2 and 3.

## Dependencies

- Blocked by: none.
- Sequence after: PP-1104 (PR #371), which rewrites the same `invoke` line.
  Starting before it merges means redoing or conflicting with that change.
- Blocks: PP-1116, which merges in-range `dev` updates automatically. The user
  deferred it.
- Order within this task: the CI drift check lands before the update mechanism
  is switched on, so it checks every update.
- External: Dependabot relocks with its own copy of `uv`, while CI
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
- The `prerelease` and `release` jobs install only the `build` group
  (`postinstall` in `mise.toml`, and those jobs in
  `.github/workflows/main.yml`). The `dev` group
  arrives only through `deps:install:python` (`tasks/deps.py:32`) and the
  `uv run --frozen` calls that name no group, none of which those jobs reach.
- `uv.lock` records groups only for direct dependencies
  (`[package.dev-dependencies]`), so a transitive package's group comes from
  walking the lock. `pygments` is reached from both groups today, through
  `rich` and `pytest`; once `rich` is removed only `dev` reaches it.
- `rich` is listed only by the project's own `build` group in `uv.lock`;
  `markdown-it-py` is listed only by `rich`, and `mdurl` only by
  `markdown-it-py`.

## Drafting Notes

- Kind is `task`: the change is tooling and documentation with no end-user
  story.
- "Tested" is read as "the suite has run green against it". For this task that
  is the version locked when it lands, which is what the floor criterion
  checks.
- Rule 5's "minor" and "major" are read as "inside the declared range" and
  "crosses a ceiling or moves an exact pin", so a `0.x` minor update needs a
  person, as a major does. The user confirmed this reading.
- Out of scope: updating any dependency to a newer version. The regular
  updates the task sets up start after it lands.
- `pyyaml`, `httpx` and `cryptography` have no check that depends on their
  exact version, so rule 3 does not cover them; rule 5 keeps a person on every
  update to them, because all three are in the `build` group.
- The mechanism that proposes updates stays in this task, as agreed. Merging
  them automatically moved to PP-1116, with its two criteria.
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
- 2026-12-30 (UTC): the user decided that only `dev`-group updates inside
  their declared range merge without a person. Every `build`-group update
  needs one, security updates included, because the unattended prerelease job
  installs the build group and has a step that holds the release signing key.
  This narrows rule 5. `pyyaml`, `httpx` and `cryptography` take the
  floor-and-ceiling form.
- 2026-12-30 (UTC): the user decided to add the conformance test, and that a
  floor always equals the locked version. Rule 2's "usually" becomes "always".
- 2026-12-30 (UTC): the user decided on a daily check, one open update at a
  time and a seven-day cooldown, with security updates exempt from both limits.
  The risks that two merges land an untested combination, and that an automatic
  merge starts no push run on `main`, are accepted and documented.
- 2026-12-30 (UTC): the user decided that these readings of the rules stand,
  as narrowed by the decisions above: the floor is tested and the ceiling is
  where compatibility stops being assumed; an update inside its range may
  merge on green CI and any other needs a person; the floor is the full locked
  version; "tested" means the suite has run green against that version; and
  lock-only updates wait for a person.
- 2026-12-30 (UTC): the user decided to remove `rich` in this item, in its own
  commit, because no installed package behaves differently here without it.
- 2026-12-30 (UTC): the user decided to finish this item after Phase 4 of its
  plan. Automatic merging of in-range `dev` updates moves to PP-1116, which the
  user deferred until some weeks of updates show how much work merging by hand
  is. Until then a person merges every update.
- 2026-12-30 (UTC): the user accepted the local proof of the drift check and its
  CI wiring in place of a failing CI run on a drifted branch, which nobody has
  seen.

## References

- Related: PP-1104 (PR #371), which sets `invoke>=3.0.3,<4`.
- Follow-up: PP-1116,
  `meta/work/PP-1116-merge-in-range-dev-dependency-updates-automatically.md`.
- `pyproject.toml`, `uv.lock`, `mise.toml`, `.github/workflows/main.yml`.
