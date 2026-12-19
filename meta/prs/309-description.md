---
type: "pr-description"
id: "309"
title: "[PP-1039] Guard the cargo cache against an exact hit that recompiles"
date: "2026-12-19T08:42:52+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1039"
parent: "work-item:PP-1039"
relates_to: ["work-item:PP-1014"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/309"
pr_number: 309
tags: ["build-system", "ci", "caching", "rust", "rust-cache"]
revision: "992c9a09f2bed9f5d5b530cfb5321a958db66b69"
repository: "accelerator"
last_updated: "2026-12-19T08:42:52+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1039] Guard the cargo cache against an exact hit that recompiles

> **PR 2 of 2 for PP-1039.** PR 1 (#306, merged) keyed every rust-cache
> step on the inputs that make a cached build stale. This PR adds the guard
> that catches an exact cache hit that still recompiles third-party crates,
> so a key that drifts again corrects itself rather than slowing every run.

## Summary

Every compiling cargo call in the build system now goes through one helper,
`run_cargo`. In CI the helper hands each build's cargo messages to a cache
guard. When rust-cache reports an exact hit but cargo still rebuilt
third-party crates, the entry is stale. On a pull request the guard warns.
On `main` it deletes the job's stale entries, and it also fails a test or
check job. A workflow test fails on any compiling cargo call written outside
the helper, and on any cached job that does not hand the guard its inputs.

## Changes

- **The cargo helper** (`tasks/shared/cargo.py`, new). `run_cargo` runs a
  `CargoCommand` with a machine-readable message format. It echoes cargo's
  human-readable output without the JSON lines and passes the build to the
  guard. Two calls are reviewed exceptions and run unguarded:
  `cargo nextest list` and `cargo public-api`, because their stdout must stay
  byte-exact. Any other subcommand the helper does not know is refused.
- **The cargo command model** (`tasks/shared/cargo_command.py`, new). The
  helper and the guard read a command the same way: its subcommand, manifest,
  message format and target directory. `cargo_message` reads a cargo JSON
  message from the text drawn last on a line, so a pty's progress bar does
  not hide it.
- **The guard** (`tasks/shared/cargo_cache_guard.py`, new).
  - It rebuilds the job's cache prefix from the runner's own variables and the
    handed-over key input, and refuses an incomplete environment.
  - It counts only third-party crates that were rebuilt. A crate above a
    rebuilt path crate does not count, and a build whose target directory is
    outside `cli/target` and `cli/.pup` is skipped.
  - Verdict: no exact hit, or no recompile, means nothing happens. On a pull
    request it warns. On `main` a test or check job fails and deletes the
    job's entries. A `prerelease` or `release` job deletes and warns, because
    it builds a newer HEAD than rust-cache keyed.
  - Every fault in the guard (an unreadable build, a failed listing, no
    token) becomes a warning that neither fails the job nor deletes anything.
- **The Actions cache client** (`tasks/shared/github_actions_cache.py`,
  `tasks/shared/cache_entries.py`, new). Lists and deletes `main`'s
  rust-cache entries through `gh`. A cache entry that is already gone counts as
  deleted. Without the job token the client reports a fault and makes no
  `gh` call.
- **Dependency graph** (`tasks/shared/cargo_metadata.py`). Adds
  `DependencyGraph`, resolved at most once per process, for the
  path-crate rule.
- **Every compiling cargo call moved onto the helper**: `tasks/build.py`,
  `tasks/shared/dev_builds.py`, `tasks/lint/{cli,server}.py`,
  `tasks/pup.py`, `tasks/public_api.py`, `tasks/test/{unit,integration,cli}.py`.
  `cargo install` in `tasks/deps.py` runs in the same cargo environment
  without the job token.
- **The workflow** (`.github/workflows/main.yml`), in every cached job:
  - a step after rust-cache writes `ACCELERATOR_RUST_CACHE_HIT` and the key
    input (`ACCELERATOR_RUST_CACHE_KEY` or `_SHARED_KEY`) to `$GITHUB_ENV`;
  - `permissions: actions: write`, with `persist-credentials: false` on the
    checkout so the write token does not stay in the checkout;
  - each step that runs the guard gets `GH_TOKEN`, and mise-action gets
    `github_token`, **on `main` only**. On a pull request both are blank;
  - the three sign steps set `MISE_GITHUB_TOKEN: ""` so the job token never
    sits beside the signing secret.
- **Workflow rules** (`tests/unit/tasks/rust_cache_rules.py`,
  `test_rust_cache_workflow.py`, `task_call_graph.py`, `task_source_scan.py`).
  - **(f)** no compiling cargo command is written outside the helper.
  - **(g)** each cached job hands over the cache state after rust-cache.
  - **(h)** each cached job has `actions: write` and does not persist the
    checkout token.
  - **(i)** the main-only token reaches every step that runs the guard. The
    rule finds those steps by following calls from each task's invoke body
    to `run_cargo`.
  - **(j)** no step that holds the signing secret can receive the token.
- **Docs**: `tasks/README.md` gains "Compiling cargo calls";
  `tasks/CLAUDE.md` points to it.

## Context

- Work item: `meta/work/PP-1039-make-the-cargo-cache-self-correcting.md`
- Plan: `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
  (Phases 5–7; Phase 8 is the manual proof below). Each phase records where
  it departs from the plan.
- PR 1: #306 (merged as 81e65679).

## Testing

- [x] Each phase's new tests were red before their code and green after:
      `mise run test:unit:tasks --filter "cargo or cache"` (Phase 5),
      `--filter rust_cache` (Phase 6) and
      `--filter "rust_cache or workflows"` (Phase 7). This is recorded in the
      plan.
- [x] `mise run check` and the full `mise run` passed at the end of each
      phase, as recorded in the plan.
- [x] The cargo lanes behave as before, with no cargo JSON in their output:
      `test:unit:cli`, `test:unit:visualiser`, `lint:cli:check`,
      `pup:check`, `public-api:check`. Filtered lanes still select tests.
- [x] `build:cli:dev` shows rendered diagnostics and `Compiling` lines but
      no JSON.
- [ ] Every job on this PR's first run passes and logs the guard's prefix
      line, and that prefix is a prefix of the key in its rust-cache log.
      `GH_TOKEN` is empty and the guard makes no `gh` call.
- [ ] The probe run's warning jobs equal the expected warning jobs below.

## Expected warning jobs (probe)

Worked out from the code at this head. These are the jobs whose steps after
rust-cache reach a **guarded** `run_cargo` call that has a target directory
under `cli/target` or `cli/.pup`, and that no skip rule covers. Under the probe
(`RUSTFLAGS` set in the environment `run_cargo` passes, which the key cannot
see), each one should restore an exact hit, recompile third-party crates,
and write the guard's warning annotation and job-summary line. On a pull
request the guard only warns: these runs never carry the job token.

| Job | Legs | Guarded tasks reached |
|---|---|---|
| `test-unit` | ubuntu, macOS | `test:unit:cli`, `test:unit:visualiser` |
| `test-integration` | ubuntu, macOS | `build:cli:dev`, `build:cli:fixture-size`, `build:server:dev`, `test:integration:visualiser` |
| `test-e2e` | ubuntu, macOS | `build:server:dev` |
| `test-visual-regression` | — | `build:server:dev` |
| `check-visualiser-server` | — | `lint:server:check` (clippy) |
| `check-cli` | — | `lint:cli:check` (clippy) |
| `check-architecture` | — | `pup:check` (target `cli/.pup`) |

Not expected to warn:

- `check-attribution`: `notices:check` reaches no `run_cargo`.
- `check-architecture`'s `public-api:check`: a reviewed unguarded call. The
  job warns through `pup:check` only.
- `prerelease` and `release`: these run only on `push`, so they do not run on
  a pull request.

This matches the plan's expectation.

## Notes for Reviewers

**Pending (Phase 8, not yet done):**

- **The temporary probe** (Phase 8 steps 3–6). First, confirm that this PR's
  latest non-probe run saved an entry for every job with `full match: true`.
  Then push a temporary commit that sets
  `RUSTFLAGS="--cfg cargo_cache_guard_probe"` in `run_cargo`'s environment
  and runs "Run unit tests" with continue-on-error. Check that the warning
  jobs equal the table above and that nothing was deleted. Record the run ID
  here, then remove the probe commit and force-push.
- **The first `main` run after merge** (step 8). In each job, check that the
  logged prefix is a prefix of the rust-cache key, and that the guard logs its
  read-only listing count with the job token.
- **Whether a step's `env:` overrides a `$GITHUB_ENV` value.** The sign steps'
  blank `MISE_GITHUB_TOKEN` relies on a step's `env:` winning over the value
  mise-action exports through `$GITHUB_ENV`. This can only be observed on
  `main`, because pull requests carry no token to export.

Do not merge while the Actions cache is read-only, nor before the probe
evidence is recorded.

**Where to look:**

- `verdict` and `CacheGuard.inspect` in `cargo_cache_guard.py` hold the
  whole decision. Every guard fault is a warning by design (D29).
- On `main`, the job token reaches only the guard's steps and mise-action.
  `cargo` and `cargo install` run without it (D20). The sign steps
  explicitly blank it (D47).
- `UNGUARDED_CALLS` in `cargo.py` is the reviewed list of exceptions. A new
  compiling subcommand fails loudly until it is classified.
