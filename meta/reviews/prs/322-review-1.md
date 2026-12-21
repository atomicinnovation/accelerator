---
type: "pr-review"
id: "322-review-1"
title: "[PP-1015] Install the experiment gate's tools from a config the gate writes itself"
date: "2026-12-21T13:00:46+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:322"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "security", "safety", "test-coverage", "code-quality", "documentation"]
review_number: 1
pr_number: 322
tags: ["ci-experiment", "PP-1015"]
last_updated: "2026-12-21T13:00:46+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #322 - [PP-1015] Install the experiment gate's tools from a config the gate writes itself

**Verdict:** COMMENT

The fix is correct and should get the live gate past `uv: command not found`. Reading the pinned `jdx/mise-action@e6a8b39` source independently confirms the diagnosis. `setMiseToml` writes relative to `process.cwd()`, which is the checkout, and `working_directory` only sets where `mise install`, `mise ls` and `mise env` run. With `install: false` and no `mise_toml`, the action writes nothing. It downloads mise, checks it, puts mise's `bin` and `shims` on `GITHUB_PATH`, and runs `mise --version` and `mise ls` in the empty gate directory. The harness-owned `run:` step (default `bash -e`) then writes the gate's `mise.toml` from constants inside a quoted heredoc and runs `mise install` there, which reshims into the same shims directory that is already on PATH. The main issue is with claims, not behaviour. On the runner, trust is not limited to the gate's directory, and the paranoid-mode tests hide that.

### Cross-Cutting Themes

- **`MISE_YES=1` makes the trust list nominal** (flagged by: security, correctness, documentation, test-coverage). The action's `setEnvVars` exports `MISE_YES=1` to `GITHUB_ENV`. I checked locally that mise 2026.10.8 then auto-trusts any config file it reads unless `MISE_PARANOID=1` is set. The gate job never sets paranoid mode; the tests always do. So `MISE_TRUSTED_CONFIG_PATHS` restricts nothing on the runner. Today the checkout is kept out by config *discovery*: `runner.temp/gate` is not under the checkout, none of its ancestors holds a config, and the only entries copied into it are `ci_experiment/`, `pyproject.toml` and `uv.lock`. This is not exploitable today, but D96 and the PR text credit the wrong control. The same was already true under #320/D90.
- **The action model is narrower than it says** (flagged by: correctness, security, test-coverage). Its writes, working directory, install flag and export-only-if-unset rule all match `index.ts`. It leaves out the `MISE_GITHUB_TOKEN` (from `github.token`) and `MISE_LOG_LEVEL` exports and the `bin` PATH entry, and it ignores inputs it does not model.

### Tradeoff Analysis

- **Production fidelity vs strictness**: setting `MISE_PARANOID: "1"` in `MISE_TRUSTS_THE_GATE_DIRECTORY` makes the runner match the tests and makes the trust claim true. The cost is that paranoid mode has never run live on the runner, which adds a little risk to the Phase 9 retry. Rewording D96 and the PR text to say what actually keeps the checkout out is the zero-risk alternative.

### Strengths

- ✅ The root cause is read correctly from the pinned source, and the fix uses the action only for what it does safely: download, checksum, PATH.
- ✅ The new step builds its script only from `GATE_TOOLS` constants inside `<<'EOF'`. Nothing from the attempt is interpolated, and it fails closed under the default `bash -e`.
- ✅ Nothing writes the checkout. The action's `mise --version`/`mise ls` run in the gate directory, and `test_the_gate_steps_leave_the_checkout_as_it_was` pins this by hashing the files, with the repo's real `mise.toml` copied into the checkout.
- ✅ The guard still compares the whole gate job exactly (`gate.definition != canonical_gate_job(branch)`). New breakages cover the new step's `working-directory`/`run`/`env` and `install: true`.
- ✅ The regression test runs the real step text, in order, under real mise, and reproduces the live `{}` symptom against the old shape. The model fails when `VERIFIED_MISE_ACTION_REF` moves.
- ✅ The same aqua `uv 0.11.6` and `python 3.14.4` already install on GitHub-hosted runners in the main pipeline (root `mise.toml`), so the gate's network install path is well trodden.

### General Findings

- 🔵 **Test Coverage**: the model ignores inputs that would change behaviour (`env`, `bootstrap`, `reshim`, `install_dir`, `add_shims_to_path`, `mise_dir`). `_boolean` treats unparseable values as false, where `getBooleanInput` throws. Consider raising on unmodelled inputs.
- 🔵 **Documentation**: D90's title and Why still say "trusting only the gate's directory". Correct this when D96's wording changes.
- 🔵 **Code Quality**: `test_the_gate_installs_its_tools_with_the_mise_main_uses` now asserts on "Install mise", which no longer installs the tools. `_mise_install` selects by action, not by name.

### Additional Findings

- 🔵 `tests/unit/tasks/ci_experiment/test_gate.py:447` — `step_environment` means two things at one call site, and `_mise_environment(step)` is computed twice (code-quality)
- 🔵 `tasks/ci_experiment/gate_job.py:74` — the heredoc depends on `_gate_mise_toml()` ending in a newline; consider a named builder (code-quality)
- 🔵 `tests/unit/tasks/ci_experiment/test_gate.py:518` — the `runner` fixture returns an anonymous `(Path, Path, Path)` (code-quality)
- 🔵 `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md:3386` — Pinned by does not say paranoid mode differs from production (documentation)
- 🔵 `tests/unit/tasks/ci_experiment/test_guard.py:590` — no breakages for removing or reordering the new step, dropping its `env`, or `continue-on-error` (test-coverage)

---
*Review generated by /review-pr*

## Inline Comments

### `tasks/ci_experiment/gate_job.py:71-76` — Trust scoping is nominal: the exported MISE_YES=1 auto-trusts any config
**Severity**: major | **Confidence**: high | **Lens**: Security, Correctness

🟡 **Security / Correctness**

This step's `MISE_TRUSTED_CONFIG_PATHS` does not limit trust on the runner. The earlier "Install mise" step runs `setEnvVars` in the pinned action, which exports `MISE_YES=1` to `GITHUB_ENV`. With `MISE_YES=1`, mise 2026.10.8 auto-trusts any config file unless `MISE_PARANOID=1` is set. I checked this locally: an untrusted `mise.toml` is rejected without `MISE_YES`, accepted with `MISE_YES=1`, and rejected again with `MISE_YES=1 MISE_PARANOID=1`. The gate job never sets paranoid mode.

The checkout is still excluded today, but discovery is what does it. `runner.temp/gate` is not under the checkout, its ancestors hold no config, and the only entries copied into it are `ci_experiment/`, `pyproject.toml` and `uv.lock`. Nothing is exploitable, but any later step that runs mise with its working directory in the checkout would silently trust the attempt's `mise.toml`, including its `[env]` and hooks. The paranoid-mode tests would not catch that.

**Suggestion**: add `MISE_PARANOID: "1"` to `MISE_TRUSTS_THE_GATE_DIRECTORY`, so the runner matches the tests and the guard's exact comparison pins it. Alternatively, set `MISE_YES: "0"` on the action step: `set()` only exports a variable when it is unset or empty, so an empty string would *not* stop the export. Or reword D96 and the PR text to name the real control.

---

### `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md:3369-3376` — D96: "exports nothing that widens trust" is not true on the runner
**Severity**: major | **Confidence**: high | **Lens**: Documentation, Correctness

🟡 **Documentation / Correctness**

The action always exports `MISE_YES=1` (`set('MISE_YES', '1')` in `setEnvVars`), and that makes mise 2026.10.8 auto-trust any config outside paranoid mode. The step env only stops the `MISE_TRUSTED_CONFIG_PATHS` export. "Trusting only that directory" therefore holds only in the paranoid-mode tests. The repo's own model lists `MISE_YES` among the exports, so the record contradicts the model it cites.

**Suggestion**: either make it true (`MISE_PARANOID: "1"` in the gate steps) or rewrite it to say that config discovery is what keeps the checkout out, and why that is acceptable. D90's title and Why carry the same claim.

---

### `tests/unit/tasks/ci_experiment/test_gate.py:352` — The gate-step tests run mise in paranoid mode; production does not
**Severity**: major | **Confidence**: high | **Lens**: Test Coverage

🟡 **Test Coverage**

`_isolated_mise` merges `MISE_PARANOID=1` into every step. Neither the canonical gate job nor `compliant.yml` sets it. Paranoid mode cancels the auto-trust that the modelled `MISE_YES=1` export gives on the runner, so these tests check a trust boundary the runner does not have.

**Suggestion**: make the test and production agree. Either set paranoid mode in the gate job, or run the step sequence without paranoid mode as the main case and keep paranoid mode as an extra strictness check.

---

### `tests/unit/tasks/ci_experiment/test_gate.py:537-541` — The regression test proves python resolves through the shims, but not uv, the tool that failed live
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

🔵 **Test Coverage**

The live symptom was `uv: command not found`, but the test asserts only that a `python` shim resolves and runs. For `uv` it checks `mise ls --current`, which shows the config resolves, not that a `uv` shim is on PATH. The PR says this can only be proven live, which is fair offline. Note that the main pipeline already installs the same aqua uv on runners.

**Suggestion**: make the gap visible in test output. Add a `uv` shim and `uv --version` assertion behind a network marker, or an explicit `pytest.skip` with the reason, rather than leaving it out silently.

---

### `tests/unit/tasks/ci_experiment/mise_action.py:37` — The model leaves out the MISE_GITHUB_TOKEN and MISE_LOG_LEVEL exports
**Severity**: minor | **Confidence**: high | **Lens**: Correctness, Security, Test Coverage

🔵 **Correctness / Security / Test Coverage**

At the pinned ref, `setEnvVars` also exports `MISE_LOG_LEVEL` (default `info`) and `MISE_GITHUB_TOKEN` (the `github_token` input defaults to `${{ github.token }}`), each only when unset. The token reaches every later step in the gate job. That is no new exposure today, because the gate step already gets `GH_TOKEN` and the job only holds `contents: read`/`actions: read`. Live, the token is also what keeps aqua and python-build-standalone fetches under GitHub's rate limits. The PR describes the model as covering "what it exports".

**Suggestion**: model both exports from the inputs and their `action.yml` defaults, or narrow the model's stated scope.

---

### `tests/unit/tasks/ci_experiment/mise_action.py:51` — The model leaves the mise bin directory off PATH, and the harness hides the gap
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

🔵 **Test Coverage**

`setupMise` calls `core.addPath(<miseDir>/bin)` and `setEnvVars` adds `<miseDir>/shims`. The model returns only `shims`. Meanwhile `_isolated_mise` already puts the developer's mise directory on PATH, so the new step's bare `mise install` would find mise even if the model added nothing.

**Suggestion**: model both entries, and start the harness PATH without mise, so that `mise` resolving in "Install the gate's tools" depends on the modelled `addPath`.

---

### `meta/prs/322-description.md:56-59` — "Trust limited to the gate's directory" is listed as a guarantee that still holds
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

🔵 **Documentation**

See the gate_job.py comment: on the runner, `MISE_YES=1` auto-trusts any config, so this guarantee holds only in the paranoid-mode tests. Correct it, or add the gap to Notes for Reviewers.

---

### `tests/unit/tasks/ci_experiment/test_gate.py:465-468` — The step interpreter silently skips action steps it does not model
**Severity**: minor | **Confidence**: high | **Lens**: Code Quality

🔵 **Code Quality**

`_run_the_steps_before_the_gate` handles `MISE_ACTION` and `run:` steps, and every other `uses:` step falls through. Today that is only the checkout, which the `runner` fixture stands in for. If an action is added before the gate later, these tests would keep passing without simulating it.

**Suggestion**: skip `CHECKOUT_ACTION` explicitly and raise on any other unmodelled action.

---

### `tests/unit/tasks/ci_experiment/test_gate.py:428-438` — Three helpers repeat the same subprocess.run boilerplate
**Severity**: minor | **Confidence**: high | **Lens**: Code Quality

🔵 **Code Quality**

`_run`, `_version_the_gate_runs` and `_tools_mise_resolves` each repeat `subprocess.run(..., stdin=DEVNULL, capture_output=True, text=True, check=False)` plus a returncode assertion, and their failure messages differ (`stdout + stderr` vs `stderr`).

**Suggestion**: have `_run` return the completed process and build the other two on top of it.

---

### `tests/unit/tasks/ci_experiment/test_guard.py:631-632` — Breakage labels still say "tool install" for the mise-install step
**Severity**: minor | **Confidence**: high | **Lens**: Code Quality

🔵 **Code Quality**

"another action at the tool install's position" and "a tool install at another full SHA" (line 642) now mutate "Install mise". The new breakages use "the gate tool install's …" for a different step, so a failing case points at the wrong one.

**Suggestion**: relabel them as "mise install".

---

## Per-Lens Results

### Correctness

**Summary**: Traced `index.ts` for the gate's inputs. On ubuntu-latest, uv and Python should install and resolve through `~/.local/share/mise/shims`, which the action adds to `GITHUB_PATH` and `mise install` reshims into. The gate's `contents: read`/`actions: read` permissions and the default `github.token` are enough, because the main pipeline installs the same aqua uv and Python with a read-only token. What remains is whether the model and the trust claims are faithful, not whether the gate works.

**Comments**: D96's "exports nothing that widens trust" is false because of `MISE_YES=1` (minor, merged into the D96 and gate_job.py comments). The action model leaves out the `MISE_GITHUB_TOKEN`/`MISE_LOG_LEVEL` exports and the `bin` PATH entry (minor, merged).

**Dropped**: the suggested alternative `MISE_YES: ""` would not work. The action's `set()` exports when `!process.env[k]`, and an empty string is falsy, so the export would still happen. `MISE_YES: "0"` is the working override.

### Security

**Summary**: The new run step does not widen what the attempt can influence. Its script uses only constants inside a quoted heredoc. The gate directory is not under the checkout, and its copied entries keep fixed names that admission protects. The guard still compares the gate job exactly. The real weakness is that `MISE_YES=1` makes `MISE_TRUSTED_CONFIG_PATHS` nominal: a latent defence-in-depth gap, not exploitable today.

**Comments**: trust scoping is nominal (minor here, raised to major in the curated review because of the stated guarantee). The model leaves out the `MISE_GITHUB_TOKEN`/`MISE_LOG_LEVEL` exports (suggestion).

### Safety

**Summary**: The gate still fails closed. The new step runs under the default `bash -e` (the guard rejects workflow `defaults`). A failed write or a failed `mise install` fails the job, dependent jobs are skipped, and nothing writes the checkout.

**Dropped**: the strength "trust still covers only the gate's directory" is incorrect on the runner, because of `MISE_YES` auto-trust.

### Test Coverage

**Summary**: The regression test is solid: the real step text, real mise, the old shape reproducing `{}`, and a hash check on the checkout. But the tests differ from production in paranoid mode, in what the model exports and adds to PATH (the harness PATH hides the gap), and in uv resolution, which is never shown offline.

**Comments**: paranoid mode differs from production (major). The uv shim is not asserted (major, downgraded to minor because the PR acknowledges it and the main pipeline proves aqua uv on runners). The model is missing the bin-dir PATH entry (minor). The model is missing exports (minor). No guard breakages for removing or reordering the step (suggestion). Unmodelled inputs are ignored (minor, general).

### Code Quality

**Summary**: The change is small and well structured. The model is extracted as a frozen dataclass and the canonical steps are interpreted, not hard-coded. There are maintainability nits in the test helpers.

**Comments**: subprocess boilerplate repeated three times. Unmodelled actions silently skipped. The `step_environment` name is overloaded. Stale breakage labels. The heredoc depends on a trailing newline. The `runner` fixture returns a tuple. One test name is stale. All minor or suggestion.

### Documentation

**Summary**: The claims about the action's writes, working directory, checksum and PATH match `index.ts`, and the Enforced at/Pinned by references resolve. The trust claim is wrong on the runner.

**Comments**: D96's "exports nothing that widens trust" (major). The PR description's "trust limited to the gate's directory" (major, curated to minor because it duplicates the D96 comment). Pinned by does not say the tests run in paranoid mode (minor). D90 still carries the same claim (minor, general).

---
*Review generated by /accelerator:review-pr*
