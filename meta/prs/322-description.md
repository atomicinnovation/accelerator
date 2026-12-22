---
type: "pr-description"
id: "322"
title: "[PP-1015] Install the experiment gate's tools from a config the gate writes itself"
date: "2026-12-21T12:51:35+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1015"
parent: "work-item:PP-1015"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/322"
pr_number: 322
tags: []
revision: "0a7374fcb5ca15a66dae466f3fe7b2e372c40f2c"
repository: "accelerator"
last_updated: "2026-12-21T14:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1015] Install the experiment gate's tools from a config the gate writes itself

## Summary

The second live run of the CI experiment harness, after #320, failed closed
again with `uv: command not found`. The pinned `jdx/mise-action` writes its
`mise_toml` input into the checkout, not the gate's directory where it runs
mise, so `mise install` ran with no config and installed nothing. This PR
uses the action only to install mise. A step the harness owns then writes
the gate's `mise.toml` into the gate's directory and installs the tools
from there.

## Changes

- **The defect.** In runs 50794145018 and 50794144508 the pinned mise
  downloaded and passed its checksum, but `mise install` reported every
  tool installed and `mise ls` listed none. The source of
  `jdx/mise-action@e6a8b39` (`src/index.ts`, `dist/index.js`) shows why.
  It writes `mise_toml` to `mise.toml` relative to its process's working
  directory, which is the checkout. `working_directory` only sets where it
  runs `mise install`, `mise ls` and `mise env`. So mise installed from an
  empty gate directory, and the action also overwrote the checkout's own
  `mise.toml` in the gate job.
- **The fix (D96, superseding D90's delivery of the config).** The
  canonical gate job in `tasks/ci_experiment/gate_job.py` now has three
  steps after the checkout:
  - "Install mise": the pinned action with `install: false` and no
    `mise_toml`. It downloads the pinned mise, checks its checksum and puts
    mise and its shims on `PATH`. Its `working_directory` stays the gate's
    directory, so its own `mise ls` never reads the checkout.
  - "Install the gate's tools": a `run:` step in `${{ runner.temp }}/gate`
    that writes the gate's `mise.toml` and runs `mise install` there.
  - "Run the experiment gate": unchanged; `uv` resolves through the shims
    from the same config.
- Nothing in the gate job writes the checkout. #320's verified action
  refs, pinned and checksum-verified mise, and exact comparison of the gate
  job by the guard all still hold.
- **What keeps the checkout's mise config out (D97).** Not trust: the
  action exports `MISE_YES=1`, which makes mise trust any config it reads,
  so `MISE_TRUSTED_CONFIG_PATHS` limits nothing on the runner. This was
  already true under #320. The protection is that mise never reads the
  checkout's config. The gate's directory sits beside the checkout, not
  under it. No directory above it holds a mise config. No gate step reads
  or writes the checkout's `mise.toml`, `.mise.toml` or `.tool-versions`.
  D96 and D90 now say so, and tests pin it. Paranoid mode or a `MISE_YES`
  override would add trust as a second control. Neither has run on a
  GitHub-hosted runner, so both are left as a later hardening, verified
  live on its own.
- **Guard breakages** in `test_guard.py` cover the new step. Changing its
  `working-directory`, `run` or `env`, dropping its `env`, setting
  `continue-on-error`, removing it, or moving it before "Install mise" or
  after the gate step all bypass the gate. Setting the mise step's
  `install` back to `true` is covered too.
- The compliant workflow fixture and the PP-1015 plan record the new step
  shape, the second failed attempt, and D96.

## Context

- Work item: `meta/work/PP-1015-build-the-ci-experiment-harness-and-ledger.md`
  (in progress). The Phase 9 live checks found this defect.
- Plan: `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
  (D96, which supersedes part of D90, and D97).
- Follows #320, which pinned mise and set its trust list but kept the
  action's `mise_toml` delivery.

## Testing

- [x] `tests/unit/tasks/ci_experiment/mise_action.py` models what the
      action does, based on its source. That covers which files it writes,
      where it runs mise, whether it installs, what it exports
      (`MISE_LOG_LEVEL`, `MISE_GITHUB_TOKEN`, `MISE_YES`,
      `MISE_TRUSTED_CONFIG_PATHS`, each only when the step leaves it
      unset) and what it adds to `PATH` (mise's `bin`, then its shims).
      The model fails when `VERIFIED_MISE_ACTION_REF` moves past the ref it
      was read at, or when the step sets an input it does not model.
- [x] `test_the_mise_action_installs_only_mise_leaving_the_tools_to_the_gate`:
      the action writes no files and installs nothing.
- [x] `test_the_gate_tools_resolve_where_the_gate_runs` runs the gate's real
      steps in order with real mise (`GATE_MISE_VERSION`) as the runner
      does: `MISE_YES=1` exported by the model, no paranoid mode, and a
      `PATH` without mise, so only the model's `bin` entry lets the steps
      find it. It checks that mise resolves the gate's pinned uv and Python
      in the gate's directory and that `python` resolves through the shims
      to the pinned version. Against the old step shape it failed with
      `{}`, the live symptom. The step interpreter fails on any action it
      does not model.
- [x] `test_the_gate_config_is_valid_and_trusted_by_its_path` runs the same
      steps in paranoid mode, which shows only that the gate's config is
      valid and trusted by its path.
- [x] `test_uv_resolves_through_the_gate_shims` installs uv from the
      network through the gate's steps and checks that `uv` resolves
      through the gate's shims to the pinned version. Where mise cannot
      complete that network install it skips and gives the reason. It
      passed in a Linux container (ubuntu 24.04, mise 2026.10.8). On the
      macOS development machine it skips: mise's sigstore client cannot
      load the TUF trust root there, although `curl` reaches it.
- [x] `test_mise_finds_no_config_between_the_gate_directory_and_the_root`
      (in a layout that mirrors a GitHub-hosted runner) and
      `test_no_gate_step_in_the_checkout_names_a_mise_config_file` pin
      what keeps the checkout's config out. Moving the gate's directory
      under the checkout, or copying the checkout's `mise.toml` into it,
      turns them red.
- [x] `test_the_gate_steps_leave_the_checkout_as_it_was`: the checkout's
      files hash the same before and after the gate's steps.
- [x] 6 mutations of the new step shape were killed by these tests.
- [x] A bare `mise run` passes.
- [ ] Re-run Phase 9 step 1 after merge to confirm the fix on GitHub-hosted
      runners.

## Notes for Reviewers

- **Residual uncertainty.** Two things can only be proven live:
  - The real network `mise install` on the runner. The main pipeline
    restores its tools from cache, so it does not show a fresh aqua uv
    install on a runner. The gate has no cache, and the Linux container
    run above is the closest evidence.
  - How faithful the model of the action is. It was read from the pinned
    source, but it is still a model.

  The Phase 9 retry after merge is the end-to-end check.
- **Cost of D96:** one more step in the canonical gate job, and the action
  model has to be re-read whenever `VERIFIED_MISE_ACTION_REF` moves (a
  test forces this).
