---
type: "pr-description"
id: "320"
title: "[PP-1015] Trust the experiment gate's directory and pin main's mise for its tools"
date: "2026-12-21T09:23:33+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1015"
parent: "work-item:PP-1015"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/320"
pr_number: 320
tags: []
revision: "4457468369e2ade80624b9db5df4e1fa0b5fe1ba"
repository: "accelerator"
last_updated: "2026-12-21T10:07:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1015] Trust the experiment gate's directory and pin main's mise for its tools

## Summary

The first live run of the CI experiment harness failed closed: every gate
job died with `uv: command not found` before it could judge the attempt.
This PR makes mise trust the directory the gate writes its tools to, pins
the gate's mise to the version `main.yml` uses, and names a gate that
crashes before judging as `NO_VERDICT` instead of "no reason". In
response to review, the gate also runs only the action refs the harness
verified and checks its mise binary against the release checksum.

## Changes

- **Trust the gate's directory (D90).** `jdx/mise-action` sets
  `MISE_TRUSTED_CONFIG_PATHS` to the workspace unless the step already sets
  it. The gate writes its `mise.toml` to `${{ runner.temp }}/gate`, which is
  outside the workspace. Both gate steps ("Install the gate's tools" and
  "Run the experiment gate") now set `MISE_TRUSTED_CONFIG_PATHS` at step
  level, to the gate's directory only (`MISE_TRUSTS_THE_GATE_DIRECTORY` in
  `tasks/ci_experiment/gate_job.py`). Trusting only the copied gate keeps
  the attempt's own `mise.toml` out of the gate, so neither the guard nor
  the gate gets looser.
- **Pin the gate's mise (D90).** The install step had no `version`, so the
  action fetched the newest mise (2026.12.14). It now passes
  `version: GATE_MISE_VERSION` (`2026.10.8`), the version `main.yml` pins.
  A test fails if the two diverge.
- **Run only verified actions in the gate (D92).** The guard used to accept
  any full commit SHA for the gate's checkout and mise-action steps, and
  took its canonical refs from the attempt's own `main.yml`. An attempt
  could therefore choose action code that runs in the gate job before the
  gate, which could rewrite `GITHUB_ENV`/`GITHUB_PATH`. The canonical gate
  now names `VERIFIED_CHECKOUT_ACTION_REF` and `VERIFIED_MISE_ACTION_REF`,
  and the guard compares the gate job exactly. Tests fail when `main.yml`
  moves either action. `ActionNotPinnedError` and the generator's base
  pipeline are gone, because the gate no longer reads a pipeline.
- **Verify the gate's mise binary (D93).** The install step passes the
  action's `sha256` input: the linux-x64 binary checksum from mise
  2026.10.8's `SHASUMS256.txt`. A test keeps the version and checksum
  together.
- **Name a gate that reaches no verdict (D91, D94, D95).** A new fault,
  `GateFault.NO_VERDICT`, covers a gate that fails without writing a reason
  annotation. `GateFailedWithoutReasonError` is renamed
  `GateReachedNoVerdictError`. It carries its `GateReason`, and its message
  is built by the shared reason format: `NO_VERDICT: the gate job <id>
  failed without naming a reason, as when its tools fail to install, it
  times out or the harness has a defect; read the gate job's log before
  re-running, ...`. `NO_VERDICT` is inferred by the harness and is never
  read from an annotation title. `runs` prints `NO_VERDICT` where it used
  to print "no reason". `push` still refuses with exit code 75, and the
  README's exit codes say the cause can be deterministic.
- The compliant workflow fixture and PP-1015's plan record the new step
  shape and decisions D90 to D95, along with what happened on the failed
  attempt.

## Context

- Work item: `meta/work/PP-1015-build-the-ci-experiment-harness-and-ledger.md`
  (in progress). The Phase 9 live checks found this defect.
- Plan: `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
  (decisions D90 to D95; D92 supersedes D4).
- Review: `meta/reviews/prs/320-review-1.md`.
- Failed attempt: runs 50765005041 and 50765005104. Both gate jobs stopped
  at "Run the experiment gate" with `uv: command not found`, so every
  repetition was skipped. No repetition ran, nothing was cached, and
  nothing was left running.

## Testing

- [x] Bare `mise run` exits 0
- [x] The guard refuses a gate whose checkout or mise-action sits at
      another full SHA, including when the attempt's `main.yml` moves with
      it (`BYPASSES_THE_GATE`)
- [x] `test_the_gate_verifies_its_mise_binary_against_its_release_checksum`
      fails when the version moves without its checksum
- [x] `test_the_gate_installs_its_tools_with_the_mise_main_uses` checks that
      the gate's mise version matches every mise-action step in `main.yml`
- [x] `test_mise_trusts_the_directory_the_gate_writes_its_tools_to` checks
      that both steps in the gate directory trust exactly that directory
- [x] `test_the_gate_tools_resolve_where_the_gate_runs` runs real `mise`
      offline in paranoid mode (`MISE_PARANOID=1`) against the gate's
      layout. It applies the action's own exports, then each step's `env`,
      and checks that `uv` and Python resolve to the gate's pinned versions
      in both steps. It skips when `mise` is missing, fails naming both
      versions unless the local mise is `GATE_MISE_VERSION`, and fails when
      `VERIFIED_MISE_ACTION_REF` moves past the modelled action.
- [ ] Re-run Phase 9 step 1 after merge to confirm the fix against the real
      action on GitHub-hosted runners

## Notes for Reviewers

- **What I could not reproduce:** I could not reproduce locally exactly how
  mise 2026.12.14 dropped the config. Its binary download was not
  permitted, so the local test runs 2026.10.8. On the runner, 2026.12.14's
  `mise install` reported every tool installed, but `mise ls` listed none.
  2026.10.8 reads a tools-only config whether or not it is trusted, and
  refuses an untrusted one in paranoid mode. The fix removes both suspected
  causes, the untrusted directory and the unpinned mise. The Phase 9 step 1
  re-run after merge will confirm it against the real action.
- **Cost of D91:** a deterministic harness defect also exits 75, so a retry
  loop would repeat it. The message and the README now say to read the
  gate job's log before re-running. The canonical gate job belongs to the
  harness, not the experimenter, so no change to the attempt could fix it.
- **Cost of D92:** a bump of `actions/checkout` or `jdx/mise-action` on
  `main` fails a test until the matching constant moves with it.
- **Cost of D90:** the gate's mise version is now a constant next to
  `VERIFIED_MISE_ACTION_REF`. When `main.yml` moves to a new mise, the
  version test fails until the constant is updated. It is a constant, not
  read from the pipeline, so that an attempt cannot move it.
