---
type: "pr-review"
id: "320-review-1"
title: "[PP-1015] Trust the experiment gate's directory and pin main's mise for its tools"
date: "2026-12-21T09:33:16+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:320"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "security", "safety"]
review_number: 1
pr_number: 320
tags: []
last_updated: "2026-12-21T09:33:16+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #320 - [PP-1015] Trust the experiment gate's directory and pin main's mise for its tools

**Verdict:** COMMENT

A small, well-reasoned fix that keeps the gate fail-closed and narrows its trust rather than loosening it. `MISE_TRUSTED_CONFIG_PATHS` is set at step level to `${{ runner.temp }}/gate` alone, and the pinned `jdx/mise-action` (`e6a8b39`, `src/index.ts`) exports its workspace default only `if (!process.env[k])`. So both gate steps trust the copied gate directory and nothing else. The new `env` and `version` are part of `canonical_gate_job`, which the guard compares for exact equality, so an attempt cannot widen or drop them. The remaining findings are minor. They concern where `NO_VERDICT` lives in the vocabulary, how the refusal message is built, and how closely the real-mise test is tied to the version it claims to verify.

### Cross-Cutting Themes

- **`NO_VERDICT` is inferred by the harness but sits in the vocabulary the gate writes** (flagged by: architecture, code-quality). `GateReason.from_title` parses every `GateFault` member, so a `NO_VERDICT` annotation would be read as an ordinary transient reason rather than raising `GateReachedNoVerdictError`.
- **The real-mise test models `jdx/mise-action` by hand** (flagged by: architecture, code-quality, test-coverage). The export-unless-set rule is hand-copied and expressed two different ways. Nothing ties it to `VERIFIED_MISE_ACTION_REF`, and the post-merge Phase 9 re-run remains the only end-to-end check.

### Tradeoff Analysis

- **Single source of truth vs attempt-proof pin**: architecture notes that the gate takes its mise-action *ref* from the pipeline but its mise *version* from a constant. Security sees the constant as a strength: a candidate `main.yml` cannot move the gate's mise, and the drift test catches divergence. Recommendation: keep the constant and add a sentence to D90 saying why the version is deliberately not derived.

### Strengths

- ✅ Trust is scoped to the copied gate directory only. In the run step this is *narrower* than before, because the action's exported workspace trust no longer applies there. The copy step uses fixed names, so no attempt-owned `mise.toml`/`.tool-versions` can land at the gate root.
- ✅ The new step `env` and `version` are fixed parts of the canonical gate job, compared wholesale by the guard (only `uses` pins are tolerated), so an attempt cannot loosen them.
- ✅ `GATE_MISE_VERSION` is a protected constant, and `test_the_gate_installs_its_tools_with_the_mise_main_uses` compares sets, so it cannot pass vacuously: an empty `main.yml`, a step missing `version`, or a gate missing `version` all fail.
- ✅ `test_the_gate_tools_resolve_where_the_gate_runs` really does discriminate. I checked mise 2026.10.8 under `MISE_PARANOID=1` with isolated dirs. Trusting only the workspace (with `MISE_YES=1`) and setting no trust variable both fail with "not trusted", and trust is not carried between calls through the shared state dir. Dropping the step env from either step would turn the test red.
- ✅ `NO_VERDICT` replaces a loose "no reason" string with a domain name. Fail-closed behaviour and exit 75 are unchanged, and the `test_push` conditional assertion became unconditional.
- ✅ D90/D91 record alternatives, costs and what could not be reproduced.

### General Findings

- 🔵 **Security** (pre-existing, outside this diff): `_with_tolerated_pin` in `tasks/ci_experiment/guard.py` accepts *any* full commit SHA for the gate's `jdx/mise-action` step, not only `VERIFIED_MISE_ACTION_REF`. Action code chosen by the attempt runs in the gate job before the gate step and could rewrite `GITHUB_ENV`/`GITHUB_PATH`, which would undo this PR's trust scoping and version pin. Consider requiring the verified ref in the guard, or record in D4 why any same-action SHA is acceptable.
- 🔵 **Test Coverage**: the runner failure itself (`mise install` OK, `mise ls` empty under 2026.12.14) is not reproduced. The version-pin test is the real regression guard and the resolution test is defence in depth. Keep the Phase 9 step 1 re-run as a required follow-up.
- 🔵 **Safety**: the "Exit codes" section of `tasks/README.md` does not mention a gate that names no reason (`NO_VERDICT`, exit 75), or that one can be deterministic, for example on a base that predates this fix.
- 🔵 **Code Quality**: `_gate_steps()` now exists in both `test_gate.py` (dict keyed by name) and `test_gate_job.py` (`list[Step]`) with different shapes. Consider distinct names.

---
*Review generated by /review-pr*


## Inline Comments

### `tasks/ci_experiment/gate_reasons.py:17`

🔵 **Architecture / Code Quality** — minor

`GateFault` has been the vocabulary of reasons the gate *writes* as annotations, and `GateReason.from_title` parses every member through `_VOCABULARIES`. `NO_VERDICT` is different: the harness *infers* it when no recognised annotation exists. Adding it to the same enum means an annotation titled `NO_VERDICT` would be parsed as an ordinary transient reason, and `gate_reasons` would return it instead of raising `GateReachedNoVerdictError`. One concept would then have two routes.

**Suggestion**: exclude it from the parsed vocabulary (for example, skip it in `from_title`) or model it as a separate harness-side outcome. If keeping one enum is deliberate, add a test, or a line in D91, that pins it.

---

### `tasks/ci_experiment/runs.py:83-87`

🔵 **Code Quality / Safety** — minor

*Code Quality*: the `title: text: detail` prefix is built by hand here, repeating the format `GateReason.annotation` and `GateReasons.described` already own. The message also says the same thing twice ("did not run to a verdict: ... failed without naming a reason").

*Safety*: at `push`, this exits 75 and appends `re-running continues the experiment: ...`. Some NO_VERDICT causes are deterministic, though, such as a harness defect or a base that predates this fix. A retry loop driving pushes would spend the daily run budget on attempts that cannot land, as D91's Cost admits.

**Suggestion**: render the message through the shared reason format with a shorter detail. Add a line telling the operator that if this repeats, they should read the gate job's log, because waiting will not clear it.

---

### `tests/unit/tasks/ci_experiment/test_gate.py:379`

🔵 **Test Coverage** — minor

This runs whatever `mise` is on PATH. The repo's `mise.toml` sets only `min_version = "2026.10.8"`, so a developer on a newer mise, perhaps the 2026.12.14 that broke the runner, gets a result that says nothing about `GATE_MISE_VERSION`. A missing `mise` fails with a bare `FileNotFoundError`.

**Suggestion**: assert that `mise --version` starts with `GATE_MISE_VERSION`, with a message naming the mismatch, so the test verifies the version the gate actually pins.

---

### `tests/unit/tasks/ci_experiment/test_gate.py:407-411`

🔵 **Code Quality / Architecture / Test Coverage** — minor

The action's "export `MISE_TRUSTED_CONFIG_PATHS` only when the step has not set it" rule (which matches `src/index.ts` at the pinned ref) is modelled two ways here: by merge order for the install step, and by this filtering comprehension for the run step. It is also hand-copied from `jdx/mise-action`, and nothing ties it to `VERIFIED_MISE_ACTION_REF`.

**Suggestion**: put it in one named helper, for example `_left_in_the_job_by_mise_action(step_env, workspace)`, used the same way for both steps. Make it name the verified ref, so a ref bump prompts a re-check of the model.

---

### `tasks/ci_experiment/commands.py:420`

🔵 **Architecture** — suggestion

The mapping from "gate failed without a reason" to `NO_VERDICT` is now built both here and in `GateReachedNoVerdictError.__init__`. Let the error carry its `reason: GateReason` and render `failed.reason.title` here, so that `runs.py` alone owns the classification.

---

### `tasks/ci_experiment/gate_job.py:66`

🔵 **Security** — suggestion

The version is now pinned, but the downloaded mise binary is not integrity-checked. The pinned `jdx/mise-action` has a `sha256` input ("The SHA256 checksum of the mise binary to verify the download"). This step installs the `uv`/Python the gate then runs, so consider a protected `GATE_MISE_SHA256` constant beside `GATE_MISE_VERSION`. Matching main.yml is the low-cost alternative if the checksum should stay per-OS.

---

## Per-Lens Results

### Architecture
**Summary**: A focused fix that keeps the gate isolated from the attempt it judges. It fits the existing constant-plus-drift-test pattern.
**Comments**: NO_VERDICT shares the vocabulary the gate writes (minor, gate_reasons.py:17); the no-verdict classification is duplicated in commands.py:420 (suggestion); the gate takes its ref from the pipeline but its version from a constant (suggestion, gate_job.py:66, presented as a tradeoff).
**General**: the test models mise-action's exports by hand (minor).

### Code Quality
**Summary**: Reads well, with named single-source constants and a clearer domain name.
**Comments**: NO_VERDICT in the parsed vocabulary (minor); the message hand-builds its prefix and repeats itself (minor, runs.py:83-88); the export rule is modelled two ways in the test (minor, test_gate.py:406-422).
**General**: `_gate_steps` has a different shape in each of two test modules (suggestion).

### Test Coverage
**Summary**: Focused tests. The version-drift test cannot pass vacuously.
**Comments**: no opposite-case test (raised as major; REFUTED on verification and dropped: mise 2026.10.8 in paranoid mode refuses the untrusted config with or without MISE_YES, and shared state does not carry trust); mise on PATH is not checked against GATE_MISE_VERSION (minor, kept); MISE_OFFLINE is not set (minor; dropped as unsubstantiated, since `mise ls --current` on exact pins needs no network); hand-copied action exports (suggestion, merged).
**General**: the runner failure is not reproduced; the Phase 9 re-run remains the end-to-end check (minor).

### Correctness
**Summary**: No correctness defects. Step-level env overrides GITHUB_ENV, the fixture and guard stay consistent, and the control flow is unchanged.
**General**: install-step trust depends on the action not overriding a pre-set MISE_TRUSTED_CONFIG_PATHS (minor; REFUTED and dropped: at the pinned ref, `set()` exports only `if (!process.env[k])`).

### Security
**Summary**: The trust change is narrow and sound. Only the gate directory is trusted, and the guard compares the whole gate job.
**Comments**: the mise binary is not checksum-verified (suggestion, gate_job.py:66; the action has a `sha256` input).
**General**: the pre-existing pin tolerance accepts any mise-action SHA in the gate (minor, guard.py `_with_tolerated_pin`; verified).

### Safety
**Summary**: The gate still fails closed. The new env and version are contract, not tolerance. A transient NO_VERDICT is acceptable and bounded by the run budget.
**Comments**: NO_VERDICT tells the operator to re-run even when re-running cannot help (minor, runs.py:83-88).
**General**: the README exit-code contract omits NO_VERDICT (suggestion).

---
*Review generated by /accelerator:review-pr*
