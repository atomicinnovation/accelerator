---
type: "pr-review"
id: "316-review-1"
title: "[PP-1015] Build a guarded CI experiment harness and ledger"
date: "2026-12-20T23:44:07+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:316"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "security", "safety", "correctness", "test-coverage", "code-quality", "usability", "standards"]
review_number: 1
pr_number: 316
tags: ["ci", "build-system", "security"]
last_updated: "2026-12-20T23:44:07+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #316 - [PP-1015] Build a guarded CI experiment harness and ledger

**Verdict:** COMMENT

A carefully built, well-layered harness. It has a pure core behind Protocol ports, a consistent refusal taxonomy, fail-closed budget readings, and tests that pin every guard rule and budget limit at its boundary. The destructive paths are narrowly scoped: cache deletion is filtered by the `ci-experiment-` prefix on GitHub's side and again locally, and pushes only ever name `ci-experiment/<slug>/<arm>/<n>` refs. The release secrets sit only in the `publish` environment, which admits `main` alone (checked live: there are no repository-level Actions secrets). The issues worth fixing before relying on the harness unattended are these: a gap in the guard's gate-bypass rule, every `gh` failure being classed as retryable, a jj push with no timeout while it holds the push lock, a fail-open read in `RunTracker`, and an untested production closure walk at the trust boundary. Nothing is critical.

### Cross-Cutting Themes

- **The guard's expression matching is narrower than GitHub's semantics** (flagged by: correctness, security) — The gate-bypass rule only refuses `always(`/`failure(`/`cancelled(`. `!success()` or `success() || true` also suppress GitHub's implicit `success()` and run after the gate fails. GitHub expressions are case-insensitive (`Always()`, `SECRETS.X`), and `_EXPRESSION`'s non-greedy match can stop at a `}}` inside a string literal.
- **The in-run gate is a safety net, not a boundary against hand pushes** (flagged by: architecture, security) — The gate copies `tasks/ci_experiment/` out of the very checkout it judges, and the rule that every job needs the gate is enforced by that same gate. Only the pre-push check (`_require_the_gate_untouched`) stops a branch that edits the gate or drops the gate job. The hard controls are the `publish` environment's main-only branch policy and push rights. The README's "its run's gate still applies the guard and the budget" overstates this.
- **The GitHub adapter code is copied, and the copies have drifted** (flagged by: code-quality, architecture) — `_read` and the paging loops exist in four adapters. `RunTracker` alone does not check an answer's shape, which gives the fail-open read below. A 404 is found by matching `"HTTP 404"` in error text.
- **Failure classification and exit codes** (flagged by: usability, code-quality) — Every `gh` failure, including a missing binary, an auth failure or a 4xx, exits 75 ("clears by waiting"). Every jj remote failure is reported as "could not reach origin". An agent loop that follows the documented contract retries setup errors forever.

### Tradeoff Analysis

- **Restore-only safety vs opt-in saving**: The default restore-only mode cannot touch `main`'s caches. `--save-caches` stays within its 20 GB prefix quota, but the repository is already over its 250 GB cache limit and GitHub evicts least-recently-used entries across the whole repository, so saving still pushes `main` entries out. Documenting this, or checking `actions/cache/usage` before a saving push, keeps the opt-in honest.

### Strengths

- ✅ Functional core and imperative shell: the guard, budget, run plan and schedule are pure, and all I/O goes through Protocol ports wired in `commands.py`.
- ✅ Fails closed everywhere it matters. Unknown run or job statuses count as in progress or queued, unlabelled runners count as macOS, unreadable plans count as the worst case, and an unreadable request record refuses.
- ✅ Cache deletion is filtered by prefix twice, deletes by id, tolerates a 404, and has a faithful dry-run. It is tested against a fake API that ignores the key filter.
- ✅ The pre-push check verifies that the `publish` environment admits only `main`, the control that actually guards the release secrets.
- ✅ The gate runs from a copied package under `python -E -s` with `uv --frozen`. Top-level `env`/`defaults` are refused, and annotations are escaped against workflow-command injection.
- ✅ The tests are exhaustive at the boundaries: around 70 named guard breakages with a meta-test that every rule is exercised, every budget limit at N and N+1, concurrent writers to the request record, and the gate run as a subprocess and through its real bash steps.
- ✅ Refusals print the exact command that resumes, and re-running a push resumes it.
- ✅ The comment policy is followed: no narrating comments, and no references to decision IDs or work items in the code.

### General Findings

- 🔵 **Security**: The release-secret isolation assumes the secrets are scoped to an environment. That holds today (checked: no repository-level secrets), but nothing verifies it. Consider asserting it in the pre-push policy check, or documenting it.
- 🔵 **Security**: `run_by_experiment_pushes` ignores downstream triggers (`workflow_run`, `check_suite`, `status`), which run `main`'s workflow definitions with secrets. None exist today. Consider having the shared invariant flag them.
- 🔵 **Safety**: Opt-in `--save-caches` adds repository-wide eviction pressure on `main`'s entries while the repository is over its cache limit (see Tradeoffs).
- 🔵 **Test Coverage**: The gate-untouched check is tested against the in-memory `Revisions` fake. Only one real-jj `paths_changed` case exists, with no deletion or rename of a protected path.
- 🔵 **Usability**: Exit 1 does not distinguish a deliberate refusal from a crash or an argument error.
- 🔵 **Architecture**: The gate-closure walker is implemented twice, in production and in the test (see the inline comment on `harness.py`).

### Additional Findings

- 🔵 `tasks/README.md:1200` — A line starting with `1. ` in the exit-codes paragraph renders as an ordered list (standards)
- 🔵 `tests/unit/tasks/test_measure.py:1289` — The "no test reads `meta/`" convention is removed so `test_experiment_ledger.py` can read the live ledger, and the new rule is not stated anywhere (standards)
- 🔵 `tasks/ci_experiment/commands.py:200` — `push --dry-run` exits 0 when a budget limit is breached (usability)
- 🔵 `tasks/README.md:1198` — The exit-code docs promise a printed resume command that budget, request-limit and GitHub-read refusals do not print (usability)
- 🔵 `tasks/ci_experiment/commands.py:359` — `runs` reports an unknown or mistyped slug as an empty experiment (usability)
- 🔵 `tasks/README.md:1211` — The emergency stop has no command for background pushes and no durable kill switch, and the cancel listing is capped at 100 runs (usability, safety)
- 🔵 `tasks/README.md:1118` — The ledger has no template for the quota evictions the README says to record (usability)
- 🔵 `tasks/ci_experiment/commands.py:400` — `quota` deletes by default under a name that reads like a report (usability)
- 🔵 `tasks/ci_experiment/vcs.py:342` — Every jj fetch or push failure is reported as "could not reach origin", and `from None` drops the exception chain (code-quality)
- 🔵 `tasks/ci_experiment/vcs.py:211` — The refetch during push recovery is suppressed, then local commits are abandoned based on possibly stale state (code-quality)
- 🔵 `tasks/ci_experiment/gate_job.py:22` — `ActionNotPinnedError` and the `main.yml` load in `generate` sit outside the refusal hierarchy, so they produce tracebacks (code-quality)
- 🔵 `tasks/ci_experiment/publish_policy.py:42` — A 404 is detected by substring-matching `HTTP 404` (code-quality, architecture)
- 🔵 `tasks/ci_experiment/api_requests.py:30` — The exception constructor calls `stat()` and can itself raise (code-quality, safety)
- 🔵 `tasks/ci_experiment/budget.py:13` — The `BudgetLimit` texts hard-code numbers that `Budget` also holds. The thresholds are consistent today, but a custom `Budget` would print the wrong limits (code-quality)
- 🔵 `tasks/ci_experiment/push.py:230` — `_push_step` mixes the decide and act phases across dry-run and live paths (code-quality)
- 🔵 `tasks/ci_experiment/push.py:458` — The settings-conflict check uses a stringly keyed dict and truthiness (code-quality)
- 🔵 `tasks/ci_experiment/history.py:185` — `standing_of` is checked only through an aggregate sum, and the 5-minute boundary is untested (test-coverage)
- 🔵 `tasks/ci_experiment/cache_quota.py:140` — A cache deletion that fails for a reason other than 404 has no test showing it propagates (test-coverage)
- 🔵 `tasks/ci_experiment/branches.py:86` — The shared PP-1045 trigger rule lives in the branch-naming module and duplicates `workflow_model.ref_patterns` (architecture)
- 🔵 `tasks/ci_experiment/actions_state.py:205` — The domain state and the GitHub REST adapter share a module (architecture)
- 🔵 `tasks/ci_experiment/vcs.py:282` — The VCS adapter depends on the generator to interpret pushed attempts (architecture)
- 🔵 `tasks/ci_experiment/push.py:217` — The push lock bypasses the `ExperimentPorts` seam (architecture)
- 🔵 `tasks/__init__.py:27` — The package sits outside `tasks/shared/` without the README saying why (it must be self-contained for the gate copy) (standards)
- 🔵 `tasks/ci_experiment/guard.py:378` — Pin tolerance accepts any 40-hex SHA, including commits from forks; the token is read-only, so the risk is low (security)
- 🔵 Minor cleanups: `commands._hours` duplicates `budget._hours_and_minutes`; `VERIFIED_MISE_ACTION_REF` is used only by a test; the gate builds exceptions it never raises, only to reshape their reasons (code-quality)

---
*Review generated by /review-pr*

## Inline Comments

### `tasks/ci_experiment/guard.py:396-403` — Gate-bypass rule misses status expressions that run after the gate fails
**Severity**: major | **Confidence**: high | **Lens**: correctness, security

🟡 **Correctness / Security**

`_gated_job_findings` only rejects conditions that match `always(`, `failure(` or `cancelled(`. GitHub adds the implicit `success() &&` only when a condition names *no* status-check function, so `if: ${{ !success() }}` or `if: success() || true` names `success`, gets no implicit guard, and is true when `experiment-gate` fails. Expression function names are also case-insensitive, so `if: Always()` slips past this case-sensitive regex.

**Impact**: A candidate's `main.yml` job can start its repetitions after the gate rejects the run, for example for a budget breach. This is the gate-bypass rule the PR asks reviewers to look at closely.

**Suggestion**: Invert the rule so it accepts only safe forms. Refuse any job condition that mentions `success|failure|always|cancelled` (case-insensitive) unless it is a top-level conjunction beginning with `success()`, or simply refuse every status function. Add breakages for `!success()`, `success() || true` and `Always()`.

---

### `tasks/ci_experiment/refusals.py:18-21` — Every gh failure, including a missing binary or a logged-out session, exits 75 ('clears by waiting')
**Severity**: major | **Confidence**: high | **Lens**: usability

🟡 **Usability**

`GhRequestFailedError` subclasses `TransientRefusalError`, and `run_gh` raises it for every non-zero exit, timeout and `OSError`. So `gh` not being installed, not being logged in, or answering 403/404/422 all exit 75, which the README defines as "clears by waiting".

**Impact**: An agent loop following the documented contract retries a setup problem that waiting can never fix.

**Suggestion**: Treat only timeouts, 5xx, rate limits and network failures as transient. Map `OSError` (binary missing), authentication failures and other 4xx answers to a `ChangeRequiredError`, with a hint such as `gh auth status`.

---

### `tasks/ci_experiment/vcs.py:348-361` — jj subprocess has no timeout and does not handle a missing binary, unlike run_gh
**Severity**: major | **Confidence**: medium | **Lens**: code-quality

🟡 **Code Quality**

`_jj` calls `subprocess.run` with no `timeout` and catches only `CalledProcessError`. `jj git push` and `jj git fetch` are network calls made inside `held_push_lock`.

**Impact**: A stalled SSH push or fetch hangs indefinitely while holding the per-repo push lock, which blocks every other workspace's push. A missing `jj` produces a raw `FileNotFoundError` traceback instead of a refusal.

**Suggestion**: Mirror `run_gh`: bound the remote calls with a timeout, map `TimeoutExpired` to `RemoteUnreachableError`, and map `OSError` to `JjFailedError`.

---

### `tasks/ci_experiment/runs.py:274-278` — RunTracker silently treats malformed GitHub answers as empty instead of failing closed
**Severity**: major | **Confidence**: high | **Lens**: code-quality

🟡 **Code Quality**

`_listed` returns `[]` when the answer is not a mapping or lacks the key. `_gate_job_of` then returns `None`, which `_classified` maps to `FAILED_TO_START`. `int(run["id"])` is also unguarded. The sibling adapters (`GhActions._pages`, `GhExperimentCaches._pages`) raise `GhRequestFailedError` in the same situation.

**Impact**: A truncated or changed API answer is silently read as an attempt that failed to start, which feeds `standing_of` and can trigger a re-push or a misleading message. A missing id gives a raw `KeyError` traceback.

**Suggestion**: Make `_listed` raise `GhRequestFailedError(endpoint, ...)` like the other adapters, ideally through one shared `gh` reading and paging helper so the copies cannot drift again.

---

### `tasks/ci_experiment/harness.py:13-22` — Production gate_closure is never asserted; its transitive walk is unprotected
**Severity**: major | **Confidence**: high | **Lens**: test-coverage, architecture

🟡 **Test Coverage**

`gate_closure()` decides which modules `admission._require_the_running_gate` compares between the base and the running harness, but no test calls it. `test_gate_closure.py` compares `EXPECTED_CLOSURE` with its own copy of the walk (`_gate_closure()`). The only indirect check is the `budget.py`-differs push case, and `gate.py` imports `budget` directly. If `gate_closure` stopped recursing, every test would still pass, and modules reached only transitively (`publishing`, `cache_actions`, `gate_job`, `annotations`) could differ from the base without a `HarnessDiffersError`.

**Suggestion**: Assert `gate_closure(running_harness()) == EXPECTED_CLOSURE`, keep only the absolute-import scan local to the test, and add a push case where a module reached only transitively differs at the base.

---

### `tasks/README.md:1123-1144` — In-run gate is self-referential; it is a safety net, not a boundary against hand pushes
**Severity**: minor | **Confidence**: high | **Lens**: architecture, security

🔵 **Architecture / Security**

The README says a hand-pushed branch "skips the pre-check, though its run's gate still applies the guard and the budget", and that nothing in the candidate can "change what the gate runs". But the gate job copies `tasks/ci_experiment/` out of the attempt checkout it judges, and the rule that every job `needs` the gate is enforced by that same gate. A hand push that edits `gate.py`, or drops the `experiment-gate` job, is checked by nothing in the run. Only `admission._require_the_gate_untouched`, which a hand push bypasses, would catch it.

**Impact**: Readers, and Phase 9 check 7, may treat the gate as hard enforcement against direct pushes. The real controls are the `publish` environment's main-only branch policy (which does hold: the release secrets are scoped to that environment) and push rights.

**Suggestion**: State this tradeoff in the README. If careless or adversarial direct pushes are in scope, the control belongs outside the run, for example a ruleset restricting who may push `ci-experiment/**`.

---

### `tasks/ci_experiment/guard.py:42-46` — Secret regex is case-sensitive and the expression scan stops at the first }}
**Severity**: minor | **Confidence**: medium | **Lens**: security

🔵 **Security**

`_SECRET_OTHER_THAN_THE_JOB_TOKEN` is case-sensitive, but GitHub's expression contexts are not, so `${{ SECRETS.X }}` passes. `_EXPRESSION`'s non-greedy `(.*?)\}\}` stops at a `}}` inside a string literal (`format('}}{0}', secrets.X)`).

**Impact**: Nothing is exposed today, because there are no repository-level secrets and the release secrets are scoped to the `publish` environment. It weakens a rule the PR presents as a guardrail, though, and would matter the moment a repository-level secret is added.

**Suggestion**: Compile with `re.IGNORECASE`, compare `GITHUB_TOKEN` case-insensitively, and search the whole string for `secrets` rather than only the text between delimiters. Add breakages for both forms.

---

### `tasks/ci_experiment/cache_quota.py:95-107` — A cache trim that fails partway does not report the deletions it already made
**Severity**: minor | **Confidence**: medium | **Lens**: safety

🔵 **Safety**

`trim_to_quota` deletes in a loop and returns the `QuotaTrim` only after the whole loop. A `delete` can raise partway (`ApiRequestLimitReachedError`, or a 5xx `GhRequestFailedError`), and then `quota_report` never runs.

**Impact**: Deletions cannot be undone, and the user is not told which entries, or which slugs' entries, were already removed, so an experiment can silently start cold.

**Suggestion**: Report each deletion as it happens, through a progress callback, or catch the failure, report what was evicted so far, and re-raise. A test where the Nth delete raises would pin this, along with the untested path where a non-404 delete failure propagates.

---

### `tasks/ci_experiment/generator.py:159-166` — Guard does not follow reusable workflows or local composite actions
**Severity**: minor | **Confidence**: medium | **Lens**: security

🔵 **Security**

The guard only inspects steps written in the experiment workflow. A job under test that is a reusable workflow call (`jobs.<id>.uses: ./.github/workflows/x.yml`), or a step using a local composite action (`uses: ./.github/actions/y`), runs code the guard never checks. That code could declare an environment, save a cache under any key, or run release commands. `_why_it_cannot_repeat_alone` does not refuse a job with `uses:`.

**Impact**: The environment, cache-prefix and release rules can be bypassed by indirection. Environment branch policies still limit the release path.

**Suggestion**: Refuse jobs with `uses` and steps whose `uses` starts with `./` (as an `UnsupportedJobError` or a guard finding), or have the guard load and check the referenced local files.

---

### `tasks/ci_experiment/generator.py:329-333` — --timeout is silently ignored for jobs with their own timeout-minutes
**Severity**: minor | **Confidence**: medium | **Lens**: correctness

🔵 **Correctness**

`bound_by_timeout` uses `setdefault`, so a job that already sets `timeout-minutes` keeps its own value. `main.yml` sets 20 and 10 on two jobs. The settings recorded for the attempt read the workflow's value back, so a later push that repeats the same `--timeout` can be refused as conflicting with the recorded value.

**Suggestion**: Either let a requested timeout override the job's own value, or refuse `--timeout` up front for jobs that set their own and say why.

---

## Per-Lens Results

### Architecture

**Summary**: Well layered: pure core, ports wired in one place, a pinned gate closure. Weaknesses: the gate judges code taken from its own tree; the trigger rule shared with PP-1045 lives in the branch-naming module; GitHub REST concerns are spread across four modules; the VCS adapter depends on the generator; the push lock bypasses ExperimentPorts.

### Security

**Summary**: Destructive actions are tightly scoped; generated permissions are minimal; the publish policy is verified before every push. Gaps are in the guard's own matching (case-sensitive regexes, early stop of the expression scan), no handling of reusable workflows or composite actions, tolerance of any SHA pin, and unchecked assumptions about where secrets are scoped and about downstream triggers.

### Safety

**Summary**: Fails closed throughout; cache deletion is filtered by prefix twice; dry-run is faithful; waits are bounded. Gaps: a partial trim goes unreported; there is no durable kill switch and the cancel listing is capped; a stat() can crash the record refusal; saving adds eviction pressure on main's caches.

### Correctness

**Summary**: Budget arithmetic, the rolling-hour record and history standings hold at their boundaries. Gaps: the gate-bypass rule misses `!success()` and `success() || true`; --timeout is ignored for jobs that set their own. (A zero or negative max-parallel/timeout finding was dropped as moot.)

### Test Coverage

**Summary**: Strong and visibly test-first: every guard rule and budget limit is tested at its boundary, and the gate is tested at three levels. Gaps: production gate_closure is not asserted; standing_of is checked only as an aggregate; a non-404 delete failure is untested; only one real-jj paths_changed case.

### Code Quality

**Summary**: Well decomposed, with a clear refusal taxonomy and strict comment discipline. Gaps: RunTracker fails open; the gh read and paging code is duplicated; the jj call has no timeout; jj failures are misclassified; recovery suppresses the refetch; some errors sit outside the refusal hierarchy; 404 is found by string matching; duplicated constants and formatters; _push_step is complex.

### Usability

**Summary**: Flags are discoverable and refusals are actionable, with resume commands; re-running resumes. Gaps: every gh failure exits 75; a breached dry-run exits 0; some transient refusals lack a resume command; runs accepts unknown slugs; the emergency stop is incomplete; there is no ledger template for evictions; quota deletes by default.

### Standards

**Summary**: Registration follows the existing patterns, there is no __init__.py under tests, and the comment and line-width rules are followed. Gaps: the no-meta/-reads test convention is changed without stating the new rule; the package sits outside tasks/shared/ without saying why; a README wrap starting with '1.' renders as a list.

## Findings Dropped During Verification

- Correctness: zero or negative `max-parallel`/`timeout-minutes` in run plans (`run_plan.py:134`). Dropped as moot: a hand push can bypass the gate more simply, and GitHub validates these values.
- Code Quality: the 'off-by-one' in `BudgetLimit.BUSY_PIPELINE` versus `real_runs_in_progress = 2`. Not a bug: the check is a strict `>`, so 3 or more real runs breach it, as documented. Only the duplicated-numbers point is kept.
- Standards: 'first unit test reading meta/' was merged into the test_measure.py convention finding, and both were downgraded to minor.
- Security: 'release secrets may be repository-level'. Checked live: there are no repository-level Actions secrets, both release secrets are scoped to the `publish` environment (custom branch policy: `main`), `release` admits only `main` and needs reviewers, and `github-pages` admits `main` and `force-deploy-docs`. Kept only as a suggestion to verify this.

---
*Review generated by /accelerator:review-pr*
