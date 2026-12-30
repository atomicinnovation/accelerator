---
type: "work-item"
id: "PP-1138"
external_id: "PP-1138"
aliases: ["draft-emp36s"]
title: "Keep the job's identity out of build steps"
date: "2026-12-30T23:23:36+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "high"
relates_to: ["work-item:PP-1119", "work-item:PP-1126", "work-item:PP-1127"]
tags: ["ci", "security", "github-actions"]
last_updated: "2026-12-30T23:23:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1138: Keep the job's identity out of build steps

**Kind**: Task
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

The two release jobs may ask GitHub for a token that proves which job they are.
Only the attestation step needs that. This task makes sure that the programs
which the `run` steps of these jobs start are not handed the means to ask for
it. Programs that an action starts are not covered.

## Context

"Release jobs" are `prerelease` and `release` in `.github/workflows/main.yml`.
The "identity" is the short-lived token that GitHub issues to a job with the
permission `id-token: write`. An attestation signed with it says that our
workflow built a file.

GitHub grants the permission to a whole job, and gives every step two
environment variables with which to use it. The release jobs also compile Rust
code and install npm packages. Both can run code from outside packages. Our
tasks already remove the job's GitHub token from cargo's environment, but not
these two variables.

`deploy-docs` holds the same permission, to publish the site. It builds and
installs nothing, but the new test covers it too.

There is no sign that anybody has misused this.

**The decision.** On 2026-12-30 the user, the maintainer Toby Clemson, chose to
make this small change now and to defer the full protection, a separate job for
the build. That is the item "Compile release files in a job without the identity
permission".

## Requirements

1. In a job that may request an identity token, no command of a `run` step
   passes the two variables to a program that builds code or installs packages.
   This covers cargo in every form, rustup, uv, Python and npm.
2. The variables are named and removed in one place, not once for each tool.
3. The attestation steps keep working unchanged.
4. A test fails when a step of such a job starts a program in a way that goes
   round that place. It counts a job as able to request a token when the
   permission comes from the job, from the workflow, or from `write-all`.
5. `tasks/README.md` says what is removed, where, and what this does not cover.
   The limits are stated in general terms.

Out of scope:

- A separate job for the build.
- Actions (`uses:` steps). GitHub hands them the variables directly, and a
  workflow cannot take them away. This includes the action that installs the
  pinned tools, and whatever it starts.
- The cargo cache that the release jobs restore: PP-1127.

## Acceptance Criteria

- [ ] Given both variables are set, when any task runs through `mise run`, or a
      command through `mise exec`, in this repository, then the started program
      has neither. A test shows this with the real mise.
- [ ] Given every workflow file, when the new test reads the jobs that may
      request an identity token, then each command of each `run` step,
      including one inside `$(…)`, is `mise run` or `mise exec` with this
      repository's configuration in force, or is on a short list of plain shell
      commands. Any other mise subcommand fails the test.
- [ ] Given a copy of `main.yml` in which a release job runs cargo, npm, uv,
      rustup or pip directly, when the test runs, then it fails and names the
      job and the step.
- [ ] Given the change, when `main.yml` is compared with its earlier version,
      then the attestation steps and the permissions are the same.
- [ ] Given `tasks/README.md`, when its section on the release jobs is read,
      then it says what is removed, where, and what is not covered.
- [ ] Given the change, when `mise run` runs locally, then it exits 0.
- [ ] After the merge: given the next ordinary `prerelease` run on `main`, when
      its log is read, then "Prepare prerelease" and "Attest binary provenance"
      have both passed. Nobody starts or approves a run for this.

## Open Questions

None.

## Dependencies

- Blocked by: none.
- Blocks: none.
- PP-1126 has merged and holds the list of actions that a release job may use.

## Assumptions

- No task in a release job needs the identity. They sign with `minisign` and
  publish with `gh`. `cosign` runs only in `assemble-runtime`, which has no
  permissions.

## Technical Notes

**Size**: S — two lines of configuration, the cache-key command in the workflow
and the existing test rule that fixes its text, one test module and a README
section.

- An empty value in a step's `env:` does not work: GitHub's runner sets both
  variables after it reads that block.
- mise removes a variable from every task, every `mise exec` and every shim when
  its `[env]` table sets the variable to `false`.
- This limits what is handed over. It does not replace a separate job.

## Drafting Notes

- "Handed" is meant literally: present in the started program's environment.
- The parent is empty on purpose, as for PP-1119 and PP-1126.

## References

- Related: PP-1119, PP-1126, PP-1127
- GitHub on identity tokens: <https://docs.github.com/en/actions/concepts/security/openid-connect>
- mise on environments: <https://mise.jdx.dev/environments/>
