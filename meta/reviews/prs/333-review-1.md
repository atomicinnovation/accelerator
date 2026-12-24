---
type: "pr-review"
id: "333-review-1"
title: "[PP-1066] Give mise the job token in every CI workflow and withdraw its copy off main"
date: "2026-12-23T23:30:22+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:333"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "security", "test-coverage", "code-quality", "correctness", "safety", "standards", "compatibility"]
review_number: 1
pr_number: 333
tags: ["ci", "security", "github-actions"]
last_updated: "2026-12-23T23:30:22+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #333 - [PP-1066] Give mise the job token in every CI workflow and withdraw its copy off main

**Verdict:** COMMENT

The design is sound and carefully bounded. The withdrawal relies on the correct runner semantics: a `$GITHUB_ENV` write replaces the exported copy, `NAME=` sets an empty value, `always()` covers a failed or cancelled install, and post steps run after the copy is blank. The reach model fails closed, `main` is unchanged, and the invariant covers every workflow file and every rendered experiment. Two verified routes still let a later step off `main` get the job token, and neither is a hole in the withdrawal itself. Three `pull_request` jobs leave the token on disk through checkout's persisted credentials. And the generator's new refusal recognises only one spelling of the token, so an arm that leaves mise-action on its default `${{ github.token }}` is not refused. The rest is minor: test gaps, duplicated predicates and naming.

### Cross-Cutting Themes

- **The generator's "hands mise the job token" check fails open** (flagged by: security, compatibility, correctness, safety, architecture) — an arm that leaves out `github_token`, or spells the token another way, still has mise-action export the job token off `main`, and nothing refuses it at generation time. The test-side invariant has its own copy of the predicate (architecture, code quality), so the two definitions can drift further apart.
- **The guarantee is narrower than the wording** (flagged by: security) — the invariant shows that no later step reads *mise's exported copy*. It does not show that no later step can read the token. Persisted checkout credentials in three PR jobs are a verified counter-example, and on GitHub-hosted runners `sudo` access to Runner.Worker's memory is another that no workflow control prevents. This fits the accidental-exposure threat model in D14, and saying so in the rule text would stop readers taking the withdrawal for isolation of the token.
- **`installer_before` lives in the token module** (flagged by: architecture, standards, code quality) — it is step-ordering logic used as a predicate, so the CPU-count rules now depend on `job_token.py`.

### Tradeoff Analysis

- **A strict form at generation time vs a semantic check in the tests**: the generator recognises the withdrawal by exact equality, while `job_token_rules.py` evaluates `if:` reachability over every later step. Both choices are defensible. Make the exact form the contract, and consider running `job_token_findings` over each generated workflow so arms get the same semantic check as `main.yml`.

### Strengths

- ✅ The withdrawal step is defined once in `job_token_withdrawal()`. The gate, the generator, the recogniser and the tests all derive from it, so writer and checker cannot drift apart.
- ✅ The `always() && github.ref != 'refs/heads/main'` withdrawal runs after a failed, timed-out or cancelled install and never runs on `main`, so `main`, the release jobs and the sign steps behave exactly as before.
- ✅ `Run`/`Reach` fail closed: `||`, `!`, unknown terms and `cancelled()` after a failure all count as `MAY_RUN`, and a withdrawal is credited only when it definitely runs.
- ✅ The gate's tools step installs from a `mise.toml` it writes into `$RUNNER_TEMP/gate`, so code from the attempt cannot add config to the one later step that holds its own token.
- ✅ Pinning the audited mise-action ref and mise version means a bump cannot change what is exported without someone auditing it again.
- ✅ The invariant runs over the real workflow files and every rendered experiment workflow. The mutation fixtures assert exact findings, and the gate simulator now models `$GITHUB_ENV`, which proves the gate step sees a blank token.
- ✅ PP-1039's main-only rule was deleted outright rather than left as dead code, and the shared fixtures moved into `withdrawal_sequences.py` and `runner_expressions.py`.
- ✅ The rate-limit budget is quantified and comes with a signal, an operator response and a one-change rollback.

### General Findings

- 🔵 **Security**: say what the invariant guarantees in its rule text or D14 note: it protects against accidental exposure through mise's exported copy only, not against hostile code a PR changes (see the cross-cutting theme above).
- 🔵 **Test Coverage**: no generator test covers a job whose last step is a mise-action step, or a job with a second mise-action step that has no withdrawal.

### Additional Findings

- 🔵 `tasks/ci_experiment/generator.py:206` — A `for` loop that only ever raises on its first item hides that this is a first-match guard (code-quality)
- 🔵 `tests/unit/tasks/ci_experiment/test_gate.py:499` — The simulator merges `$GITHUB_ENV` only after it yields, and its two branches yield values of different shapes (code-quality)
- 🔵 `tests/unit/tasks/job_token_rules.py:295` — 're_exports' and 'reexports' spelled two ways in one module (standards)
- 🔵 `tests/unit/tasks/job_token_rules.py:238` — `may_write_an_empty_copy` treats an assignment from a shell variable (`=$OTHER`) as certainly non-empty on main (correctness)
- 🔵 `tests/unit/tasks/test_job_token_workflow.py:536` — A hard-coded count of 18 mise jobs ties the test to the workflow's size (test-coverage)
- 🔵 `tests/unit/tasks/test_job_token_workflow.py:49` — The withdrawal step name is restated as a literal although `WITHDRAWAL_STEP_NAME` is exported (standards)
- 🔵 `tests/unit/tasks/test_job_token_workflow.py:53` — `MAIN_ONLY_JOB_TOKEN` and `SET_UP_THE_RUNNER` are defined again in several test modules instead of coming from `withdrawal_sequences.py` (code-quality)
- 🔵 `tests/unit/tasks/test_cpu_count_report_workflow.py:46` — Two adapter styles for one mutation list, one of which rewrites `__name__` (code-quality)
- 🔵 `tests/unit/tasks/job_token_rules.py:53` — Module-level `RUNS`/`MAY_RUN`/`SKIPPED` aliases duplicate the `Reach` members (code-quality)
- 🔵 `tests/unit/tasks/job_token_rules.py:34` — `JOB_TOKEN_READABLE_OFF_MAIN` reports both reading the copy and passing it on (code-quality)

## Inline Comments

### `.github/workflows/main.yml:379` — Checkout leaves the job token on disk for every later step in three pull_request jobs
**Severity**: major | **Confidence**: high | **Lens**: security

🟡 **Security**

`check-build-system` (line 373), `check-supply-chain` (line 579) and `check-visualiser-frontend` (line 797) run on `pull_request` and check out with `actions/checkout` without `persist-credentials: false`. So the job token stays in `.git/config` as a git credential header, and any step that runs after the withdrawal can read it. All three jobs have no `permissions:` block and no workflow-level one either, so the token has the repository's default scopes. In these three jobs the withdrawal guards one copy of the token while a second copy stays on disk. `job_token_rules.py` checks only `MISE_GITHUB_TOKEN` in env and `$GITHUB_ENV`, so it passes these jobs.

The problem predates this PR. But the PR description and the `JOB_TOKEN_READABLE_OFF_MAIN` rule say that off `main` no later step can read the token, and in these jobs it can. The other mise jobs already set `persist-credentials: false`.

**Suggestion**: add `persist-credentials: false` to these three checkouts. Extend the invariant so that every `actions/checkout` step in a job that runs mise-action off `main` must set it.

---

### `tasks/ci_experiment/generator.py:230-237` — Generator refusal misses an arm that leaves mise-action on its default token
**Severity**: major | **Confidence**: high | **Lens**: security, compatibility, correctness, safety, architecture

🟡 **Security / Compatibility / Correctness / Safety / Architecture**

`_installs_leaving_the_job_token_exported` refuses an install only when `hands_mise_the_job_token` is true. That is only when `github_token` is literally `${{ secrets.GITHUB_TOKEN }}` after whitespace is collapsed. At the pinned ref `e6a8b39`, mise-action's `action.yml` defaults `github_token` to `${{ github.token }}`, and `setEnvVars` exports any non-empty input as `MISE_GITHUB_TOKEN`. An arm whose mise-action step leaves the input out, writes `${{ github.token }}`, or writes `${{secrets.GITHUB_TOKEN}}` without the inner spaces exports the job token on the attempt branch. Attempt branches are always off `main`. Such an arm is not refused, and `_measured_setups` still accepts the step as the installer before the CPU-count report.

`JOB_TOKEN_NOT_HANDED_TO_MISE` would flag these steps, but it runs only over this repository's own files and rendered designs. It does not run over an arm at generation time. So for experiment arms the refusal fails open, which is weaker than D21's aim that branches get the confinement `main.yml` has.

**Suggestion**: decide by what the step exports, not by matching one spelling. Treat a mise-action step as exporting the token unless `github_token` is explicitly blank or is the old main-only expression, and require the withdrawal after every other step. Or accept only `JOB_TOKEN` and the main-only expression, and refuse every other value. Add generator tests for a missing input and for `${{ github.token }}`. `hands_mise_the_job_token` has no direct unit test today.

---

### `tests/unit/tasks/job_token_rules.py:16-25` — The config scan omits config files that mise-action itself treats as mise config
**Severity**: minor | **Confidence**: medium | **Lens**: security, test-coverage

🔵 **Security / Test Coverage**

`MISE_CONFIG_PATTERNS` matches `.config/mise.toml`, `.mise/config.toml` and `mise/config.toml`. It does not match the `.config/mise.*.toml`, `.mise/config.*.toml` or `mise/config.*.toml` variants, which mise-action's own `MISE_CONFIG_FILE_PATTERNS` at `e6a8b39` lists as mise config. A committed config in one of those places could set an `[env]` value from the token. `mise env --json` would export it to `$GITHUB_ENV` under another name, which the withdrawal does not clear, and `test_no_mise_config_reexports_the_job_token` would not fail.

The tests also write configs only to `mise.toml` and `.config/mise/config.toml`, and no case uses the `[[env]]` array-of-tables form that `_reexports_the_job_token` handles.

**Suggestion**: mirror mise-action's root-level patterns, the `.local`/`.*` variants included. Parametrise the config-location tests over one path for each pattern, and add an `[[env]]` `_.source` case.

---

### `tests/unit/tasks/job_token_rules.py:152-153` — The invariant re-implements the production 'hands mise the job token' predicate
**Severity**: minor | **Confidence**: high | **Lens**: architecture, code-quality

🔵 **Architecture / Code Quality**

`MiseInstall.is_handed_the_job_token` and its `_normalised` helper repeat the comparison in `tasks/ci_experiment/job_token.py::hands_mise_the_job_token`, and `job_token.py` was added to hold exactly this concept. If one copy changes, for example to treat a missing input as exporting (see the generator comment), the workflow invariant and the generator's refusal will quietly disagree.

**Suggestion**: have `is_handed_the_job_token` call `hands_mise_the_job_token(self.step)`, and move the shared normalisation into `job_token.py`.

---

### `.github/workflows/main.yml:1344` — PR bursts now share the job-token budget that release needs between its irreversible steps
**Severity**: minor | **Confidence**: medium | **Lens**: safety

🔵 **Safety**

Pull-request installs now draw on the same per-repository job-token budget as the `release` job. That job calls the GitHub API with `GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}` in its finalise and prerelease steps. The plan's "Rate-limit budget" section covers re-running failed CI jobs. It does not cover a release that has published its stable cut and then hits a 403 before the post-stable prerelease step.

**Suggestion**: before the first irreversible release step, add a cheap `gh api rate_limit` guard that fails early when the remaining budget is below what one release needs. Or add a recovery note for a half-finalised release to the plan's rate-limit response.

---

### `tasks/ci_experiment/job_token.py:34-42` — installer_before is measured-setup logic housed in the token module and used only as a predicate
**Severity**: minor | **Confidence**: medium | **Lens**: architecture, standards, code-quality

🔵 **Architecture / Standards / Code Quality**

`installer_before` answers "does a mise install, optionally followed by one withdrawal, set up this step?". That is a question about the shape of a measured setup (install, then CPU-count report, then probe), not about the job token. Its callers (`_measured_setups` and `follows_mise_once_its_tools_are_installed`) only test `is not None`. The function also rejects the case where `steps[index]` is itself the withdrawal, which you only discover by reading its body. The CPU-count rules now depend on the token module, and if a second step were ever allowed in that gap, the change would land in `job_token.py`.

**Suggestion**: move it next to `Step` in `workflow.py`, or into a small measured-setup module, as a boolean predicate with a domain name. Have `job_token.py` supply only the withdrawal it steps over.

---

### `tests/unit/tasks/job_token_rules.py:219-223` — re_exports_the_token's fallback for unparsed writes is never what makes a test fail
**Severity**: minor | **Confidence**: medium | **Lens**: test-coverage

🔵 **Test Coverage**

When `github_env_writes` cannot parse a write, `re_exports_the_token` falls back to `_mentions_the_copy_and_github_env`. Every off-main fixture that reaches this fallback has its own `MISE_GITHUB_TOKEN`, so `passes_its_own_token_on` flags it anyway. The only unparseable `tee -a` fixture runs on `main` only. Replacing the fallback with `return False` would leave every test green, and an off-main step such as `env: {T: ${{ secrets.GITHUB_TOKEN }}}` with `echo MISE_GITHUB_TOKEN=$T | tee -a "$GITHUB_ENV"` would then pass.

**Suggestion**: add that step as an off-main fixture placed after the report, and expect `JOB_TOKEN_READABLE_OFF_MAIN` on it.

---

### `tests/unit/tasks/job_token_rules.py:11` — Two MISE_ACTION constants with different meanings now sit side by side
**Severity**: minor | **Confidence**: medium | **Lens**: standards

🔵 **Standards**

This module imports `MISE_ACTION` from `tasks.ci_experiment.workflow`, where it is the bare action name compared with `Step.action`. `rust_cache_rules.py` and `cpu_count_report_rules.py` use the `MISE_ACTION` from `tests.unit.tasks.workflow_model`, where it is the `uses:` prefix `jdx/mise-action@`. After this PR, `cpu_count_report_rules.py` depends on both: the prefix directly, and the action name through `installer_before`. If an edit picks up the wrong one, the check silently matches nothing.

**Suggestion**: rename the `workflow_model` constant to say what it is (for example `MISE_ACTION_USES_PREFIX`), or have its helpers compare `Step(step).action` with the one canonical constant.

---

### `tests/unit/tasks/test_job_token_workflow.py:708` — Generated workflows are rendered when pytest collects the module
**Severity**: minor | **Confidence**: medium | **Lens**: test-coverage

🔵 **Test Coverage**

`GENERATED_WORKFLOWS = _generated_workflows()` renders every combination of job, OS and cache policy when the module is imported. If the generator raises for any one combination, for example `JobTokenNotWithdrawnError` after a `main.yml` edit, the whole module fails to collect. Every test in the file is then hidden behind one collection error that does not say which combination failed.

**Suggestion**: parametrise over the (job, OS, policy) triples and call `experiment_workflow` inside the test, so a failure is confined to one combination and named by its test id.

---

### `tests/unit/tasks/job_token_rules.py:65-87` — Status functions written in another case or with spaces get an implicit success()
**Severity**: minor | **Confidence**: low | **Lens**: correctness

🔵 **Correctness**

`_STATUS_CHECK` and the `match` in `_value_of` recognise only `always()`, `success()`, `failure()` and `cancelled()`, written exactly so. GitHub matches function names case-insensitively, so a condition such as `Always()` or `failure( )` gets `success()` appended. In the failed-install run, `reaches` then returns `SKIPPED` for a step the runner would actually run. That causes a false negative only in combination with a withdrawal that is not certain to run, so the current workflows are unaffected.

**Suggestion**: match status functions case-insensitively and allow whitespace inside the parentheses. Or return `MAY_RUN` whenever a condition contains a function call the evaluator does not recognise.

---

## Per-Lens Results

### Security

**Summary**: The withdrawal mechanism is sound against the runner semantics that matter. Two verified routes are missed: persisted checkout credentials in three pull_request jobs, and the generator's literal-token check, which lets an arm on mise-action's default token through. Everything else traced is conservative.

**Comments**:
- `.github/workflows/main.yml:379` (major, high): checkout persists the job token for later steps in check-build-system, check-supply-chain and check-visualiser-frontend.
- `tasks/ci_experiment/generator.py:230-237` (major, high): the generator refusal misses mise-action steps that leave out `github_token`.
- `tests/unit/tasks/job_token_rules.py:16-25` (minor, medium): the config scan misses some mise config locations.

**General Findings**: state the scope of the invariant's guarantee (accidental exposure through mise's copy only).

### Correctness

**Summary**: `installer_before` and the over-approximating `Run.reaches` are correct. The remaining gaps are narrow.

**Comments**:
- `tasks/ci_experiment/generator.py:230-237` (minor, medium): the refusal misses the default token (merged into the major finding).
- `tests/unit/tasks/job_token_rules.py:65-87` (minor, low): status functions written in another case or with spaces.
- `tests/unit/tasks/job_token_rules.py:238-247` (suggestion, low): a `$VAR` assignment is treated as non-empty.

### Test Coverage

**Summary**: Coverage is strong and matches the risk. There are small gaps in some predicate branches and in the test infrastructure.

**Comments**:
- `tasks/ci_experiment/job_token.py:29-31` (minor): `hands_mise_the_job_token` has no direct tests (folded into the generator finding).
- `tests/unit/tasks/job_token_rules.py:219-223` (minor): the unparsed-write fallback is never what makes a test fail.
- `tests/unit/tasks/job_token_rules.py:319-328` (suggestion): the `[[env]]` list form and most config locations are untested (merged into the config-scan finding).
- `tests/unit/tasks/test_job_token_workflow.py:708` (minor): generated workflows are rendered at collection time.
- `tests/unit/tasks/test_job_token_workflow.py:536` (suggestion, low): the hard-coded count of 18.

**General Findings**: no generator test covers a job whose last step is mise-action, or one with two installs.

### Architecture

**Summary**: Bringing the concept into `job_token.py` is the right structure. There are two definitions of "hands mise the token", and `installer_before` is misplaced.

**Comments**:
- `tasks/ci_experiment/job_token.py:29-31` (minor): the generator check is narrower than the invariant (merged into the generator finding).
- `tests/unit/tasks/job_token_rules.py:152-153` (minor, high): the predicate is re-implemented.
- `tasks/ci_experiment/job_token.py:34-42` (suggestion): `installer_before` is placed in the token module.

**General Findings**: the invariant is enforced in two places with different strategies (see Tradeoff Analysis).

### Code Quality

**Summary**: The change is well structured, with a single source for the withdrawal step. The findings are minor duplication and idiom issues.

**Comments**: generator.py:206 (a loop that raises on its first item); job_token.py:29-31 (predicate defined twice); job_token.py:34-42 (`installer_before` returns a value that no caller uses); job_token_rules.py:53-61 (`Reach` aliases); job_token_rules.py:34-37 (one rule covers two failures); test_gate.py:499-508 (simulator yield shape); test_cpu_count_report_workflow.py:46-50 (two adapter styles); test_job_token_workflow.py:53-55 (repeated constants); test_job_token_workflow.py:70-83 (`_compliant` mostly a no-op; dropped).

### Safety

**Summary**: Carefully bounded, and `main` is unchanged. The residual risks are the shared rate-limit budget during a release and the generator failing open.

**Comments**: main.yml:1344 (release budget between irreversible steps); job_token.py:29-31 (generator fails open; merged).

**General Findings**: the automatic re-run on a 403 can amplify rate-limit exhaustion until PP-1024 lands (dropped: the PR already tracks this as a follow-up).

### Standards

**Summary**: Follows the house conventions for rules modules, errors and noqa. The findings are small naming inconsistencies.

**Comments**: job_token_rules.py:11 (two `MISE_ACTION` constants); job_token_rules.py:295 (re_exports vs reexports); test_job_token_workflow.py:49 (restated step name); job_token.py:35 (`installer_before` placement; merged).

### Compatibility

**Summary**: Mostly backward-compatible. Old arms still generate, and the blank-value withdrawal fits mise-action's `set()` semantics.

**Comments**: job_token.py:29-31 (major, medium): the generator misses the default-input and `github.token` spellings (merged into the generator finding).

**General Findings**: experiments in flight lose gate admission until rebased, and old arms stay unauthenticated (dropped: the PR description already documents this trade-off).
