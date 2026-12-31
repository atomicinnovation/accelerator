---
type: "codebase-research"
id: "2026-12-30-PP-1129-macos-jobs-in-one-job-virtual-machines"
title: "What serving macOS test jobs from one-job virtual machines touches"
date: "2026-12-30T15:25:50+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1129"
parent: "work-item:PP-1129"
topic: "What serving macOS test jobs from one-job virtual machines touches in the workflow and the CI tools, and what Tart, Softnet and GitHub really guarantee"
tags: ["research", "codebase", "ci", "security", "github-actions", "macos", "runners"]
revision: "74e36d7e252a7d89421f01db991515a2202f95e6"
repository: "accelerator"
last_updated: "2026-12-30T15:25:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What serving macOS test jobs from one-job virtual machines touches

**Date**: 2026-12-30T15:25:50+00:00
**Author**: Toby Clemson
**Git Commit**: 74e36d7e252a7d89421f01db991515a2202f95e6 (`main` at 51a301ba plus
the PP-1129 work item)
**Branch**: workspace `local-macos-runner`
**Repository**: accelerator

## Research Question

PP-1129 wants the maintainer's Mac to run macOS test jobs in virtual machines
(VMs) that live for one job. What in this repository must change? Do Tart,
Softnet and GitHub give the guarantees that the item relies on?

Nothing was installed, started or changed. "Read in source" means read in the
tool's public source through a page reader. It was not run. "To prove" means
that only a live test can settle it.

## Summary

The item's design holds, but six facts change its details. Four are about
security.

1. **A failed start check does not stop the whole job.** GitHub's documents say
   that the job will not run. In the runner's source, a failed pre-job script is
   treated like any failed step, so steps with `if: always()` still run. All our
   test jobs have such steps. A refusal must therefore end the runner's worker
   process, not only return an error.
2. **Softnet lets a VM reach the host by default.** The host's address on the VM
   network is open on every port. Tart's FAQ says the opposite. The source
   settles it.
3. **Closing the host also closes name lookups**, because Softnet names the host
   as the VM's DNS server. The image needs public resolvers of its own.
4. **A standard macOS account can look into the maintainer's home folder.** New
   accounts join the group `staff`, and macOS gives that group read access to
   home folders by default. The VM account must not be in `staff`.
5. **A chain of skipped jobs can silently skip a release.** GitHub skips a job
   when a job it needs was skipped. The final wiring must leave no skipped job
   above `prerelease`.
6. **The timing tools drop the new label silently in some places and count it in
   others.** The run's critical path and total time do count it.

The approval setting for fork pull requests is already
`all_external_contributors` (read at 15:20 UTC on 30 December 2026).

## Detailed Findings

### The workflow

- `test-unit`, `test-integration` and `test-e2e` each have a matrix over Ubuntu
  and macOS (`.github/workflows/main.yml:20`, `:113`, `:219`). Each holds
  `actions: write`, which the cargo cache guard uses.
- Each ends with an `if: always()` step that prints the job's annotations. A
  second `always()` step withdraws the job token.
- `ci-passed` (`main.yml:941`) needs twelve jobs and passes only when every one
  is `success`. A skipped job fails it.
- `prerelease` (`main.yml:1109`) needs the same jobs and has no status function
  in its `if`. So one skipped job anywhere above it skips the prerelease.
- The matrix cannot be conditional without an expression. `fromJSON` in a
  matrix breaks the baseline tools (see below). A separate job with a literal
  label does not.

### Rules in the tests that a new job meets

| Rule | Where | Effect |
| --- | --- | --- |
| The gate needs every job that is not `continue-on-error` or push-only | `tests/unit/tasks/test_workflows.py:927` | A trial job is `continue-on-error`. The final wiring adds jobs to the gate |
| What the gate needs, `prerelease` needs too | `tests/unit/tasks/shared/ci_timing/test_qualification.py:564` | New gate jobs must also succeed on `main` |
| A job that reaches `test:unit:cli` is a cargo-cache job | `tests/unit/tasks/shared/test_cache_pins.py` | It would have to hold `actions: write` |
| A cargo-cache job may delete caches | `tests/unit/tasks/rust_cache_rules.py:324` | Conflicts with the item. The rules need a class of job with no cargo cache |
| Every literal label names a stratum | `tests/unit/tasks/shared/ci_timing/test_stratum.py:38` | Needs an exception for the label |
| Every job is classed for experiments | `tests/unit/tasks/ci_experiment/test_generator.py:168` | Add the new jobs |
| CPU count, speed probe, token withdrawal, no persisted credentials, pinned actions | the workflow tests | The new job must follow them |

- `actionlint` 1.7.12 was run on a scratch workflow. It accepts YAML anchors for
  shared steps. It refuses an unknown fixed label unless `.github/actionlint.yaml`
  names it. It accepts a label that ends with the run's id, without that file. It refuses `cache-mode` with
  `unexpected key "cache-mode" for "job" section`. `tasks/lint/workflows.py:16`
  already ignores one such out-of-date message.
- The cargo guard does nothing when `ACCELERATOR_RUST_CACHE_HIT` is not set. A
  job without the cargo cache therefore runs normally.
- `Swatinem/rust-cache` puts the job's id into its key. A job with a new id does
  not find the old entries.

### The timing tools

| Place | Today, for the new label |
| --- | --- |
| `tasks/shared/ci_timing/runner_os.py:12` | "No system label" |
| `figure_gathering.py:257`, `speed_calibration.py:251`, `baseline_inventory/figures.py:135` | Dropped, with no message |
| `qualification.py:113-131` | Ignored, so the run still qualifies |
| `job_graph.py:173`, `:205`, `:239`, `:255` | **Counted** in the path, the queue and the total time |
| `baseline_inventory/workflow_jobs.py:49` | Raises `UnreadableRunnerOsError` |
| `baseline_inventory/workflow_jobs.py:84` | Raises for a `runs-on` expression that it does not know |
| `baseline_inventory/runner_labels.py:68` | Refuses a sample set that mixes workflows with and without the label |

- `ci_timing` may import only from `tasks.shared`. The gate modules of
  `ci_experiment` may import only the standard library and yaml. One definition
  that serves both is a constant in `tasks/ci_experiment/run_plan.py`, exported
  again by a small module under `tasks/shared/`.
- Reports print a reason's text, so a new reason appears without more code. A
  count needs a new line.

### The experiment tools

- `actions_state.py:107`: a label that is neither macOS nor Ubuntu counts as
  macOS. A Mac VM job would use up the limit on macOS jobs (`budget.py:194`), and
  one that waits would block experiments (`budget.py:178`).
- `generator.py:264` refuses a job that needs another job. If the final wiring
  makes the macOS unit job need the choosing job, experiments on it stop
  working, unless the generator learns to remove that need.

### Tart 2.43.0 and Softnet 0.26.0

Both are the newest versions. Both licences are FSL-1.1, which allows internal
use. Softnet needs macOS 26 on the host.

| Fact | Source |
| --- | --- |
| Softnet needs root to start. It drops to the calling user after the network is set up. It accepts the set-user-ID bit or sudo without a password | [Softnet](https://github.com/openai/softnet) |
| By default a VM may send to public IPv4 addresses and to the host's VM-network address. All IPv6 is dropped. A false sender address is dropped | [vm.rs](https://github.com/openai/softnet/blob/main/lib/proxy/vm.rs) |
| Rules take address ranges and the names `@host` and `@peers`. The longest prefix wins. On a tie, a block wins | [main.rs](https://github.com/openai/softnet/blob/main/src/main.rs) |
| With plain block rules alone, the VM's answers to the host are dropped too. We need no network from the host to the VM, so this is good | read in source, to prove |
| Address assignment is Softnet's own and is not affected by the rules. It names the host as DNS server | [dhcp_server](https://github.com/openai/softnet/blob/main/lib/dhcp_server/mod.rs) |
| Sound and the shared clipboard are **on** unless switched off | [Run.swift](https://github.com/openai/tart/blob/main/Sources/tart/Commands/Run.swift) |
| `tart exec -i` passes standard input into a VM without a network, through the guest agent | [guest agent](https://github.com/openai/tart-guest-agent) |
| Apple's image leaves the Setup Assistant to be clicked through by hand. An API for this exists only from macOS 27 | [Tart](https://tart.run/quick-start/) |
| Tart needs an unlocked login keychain | [FAQ](https://tart.run/faq/) |
| Copies of an image share disk blocks until they change | Tart's documents |
| Use from an account that is not an administrator | **Not documented. To prove first** |

Both tools publish archives with SHA-256 sums:

- Tart: `5816bc7d7c292bea1255a0f6a394d3765b07fe776ed899cf8e8de4459a2c1411`
- Softnet: `8469759f9cdfaaba52a150b629877985129308461702bc074c3ad7727837db82`

GitHub's release service gave the same two sums (read at about 15:35 UTC on 30
December 2026).

**Homebrew is the wrong installer here.** It puts the programs in a folder that
the maintainer's own account can write to, and it upgrades them. A program that
starts with root rights should be in a folder that only root can write to, at a
fixed version.

### GitHub's runner service

| Fact | Status |
| --- | --- |
| A just-in-time runner takes one job. Registration needs admin rights and the `repo` scope | [Documented](https://docs.github.com/en/rest/actions/self-hosted-runners) |
| The runner can read its configuration from the variable `ACTIONS_RUNNER_INPUT_JITCONFIG`, and removes it before the job starts | [Read in source](https://github.com/actions/runner/blob/main/src/Runner.Listener/CommandSettings.cs) |
| A job can read the runner's one-job credentials in the runner's folder | Read in source. They are worth nothing after the job |
| A workflow's `env:` does not reach the pre-job script | [Read in source](https://github.com/actions/runner/blob/v2.339.1/src/Runner.Worker/JobHookProvider.cs) at the newest version, to prove |
| The pre-job script must be a shell or PowerShell file | Read in source |
| The list of repository activity names the account behind each push to a branch | [Documented](https://docs.github.com/en/rest/repos/repos#list-repository-activities), and one answer was read |
| `if: always()` steps run after the pre-job script fails | [Read in source](https://github.com/actions/runner/blob/main/src/Runner.Worker/StepsRunner.cs), to prove |
| GitHub writes the event that the script reads. The job's name and the workflow's path are true, but a changed branch can put any steps behind them | Documented and by reasoning |
| `cache-mode: read` is enforced in the job's cache token | [Documented](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) |
| "Re-run failed jobs" keeps the outputs of jobs that passed | [Documented](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs) |
| A queued job waits up to 24 hours. Its time limit does not count the wait | [Documented](https://docs.github.com/en/actions/reference/limits), in part |
| How soon GitHub fails a job whose machine vanished | **Not documented. To measure** |
| Anyone with write access can **set** a repository variable, not only clear it | [Documented](https://docs.github.com/en/organizations/managing-user-access-to-your-organizations-repositories/managing-repository-roles/repository-roles-for-an-organization) |
| How old a runner program may be | GitHub's pages disagree: 30 days or 63. Plan for 30 |

### Who is told apart by what

The person check is the only part of the start check that stops an attacker. The
path and the job name only stop mistakes, because a changed branch can use any
name. Account names on GitHub can change and be taken again. The event also
holds the account's number, which cannot. The check should use the numbers.

## Code References

- `.github/workflows/main.yml:20` - `test-unit`
- `.github/workflows/main.yml:941` - the gate
- `.github/workflows/main.yml:1109` - `prerelease`
- `tasks/lint/workflows.py:16` - the message that the linter already ignores
- `tasks/shared/ci_timing/runner_os.py:12` - from label to system
- `tasks/shared/ci_timing/job_graph.py:173` - the critical path
- `tasks/ci_experiment/actions_state.py:107` - unknown labels count as macOS
- `tasks/ci_experiment/generator.py:264` - jobs that cannot repeat alone
- `tests/unit/tasks/rust_cache_rules.py:324` - the demand for `actions: write`
- `tasks/shared/sources.py` - the list of shell files that may exist

## Architecture Insights

- **A watcher in the same run is safer than one on `main`.** A workflow on
  `main` that cancels and restarts runs needs `actions: write` and stops healthy
  jobs too. A job in the same run needs only `actions: read`. It costs one small
  Linux machine while the Mac works.
- **One macOS job can be both the normal choice and the way back.** It runs
  unless the watcher says "passed" or "failed". Any other state, a crash of the
  watcher included, leads to GitHub's machine.
- **New shell files are unwelcome.** The repository keeps exactly two. The host
  program and its set-up steps fit in Python, with the standard library alone.

## Historical Context

- `meta/work/PP-1129-serve-macos-test-jobs-from-the-maintainer-s-mac-in-one-job.md`
  - the item and its decision
- `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md:229`
  - "No paid or self-hosted runners"
- `meta/plans/2026-12-30-PP-1119-give-package-installing-ci-jobs-a-read-only-token.md`
  - the job token rules that a new job must follow

## Related Research

- `meta/research/codebase/2026-12-29-PP-1106-rust-cache-rule-analysis-parsing.md`
- `meta/research/codebase/2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling.md`

## Open Questions

Each needs a live test. The plan says where it is answered.

1. Does Tart run from an account that is not an administrator, outside `staff`?
2. Does ending the runner's worker stop every step, `always()` steps included?
3. How soon does GitHub fail a job whose machine vanished?
4. Are the conditions of the jobs read again on "re-run failed jobs"?
5. Does a just-in-time runner get only the label that was asked for?
