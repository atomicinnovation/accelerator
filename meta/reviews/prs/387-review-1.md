---
type: "pr-review"
id: "387-review-1"
title: "[PP-1111] Pin build dependencies by one convention and let CI refuse lock drift"
date: "2026-12-30T10:40:30+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:387"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "security", "safety", "documentation", "compatibility"]
review_number: 1
pr_number: 387
tags: []
last_updated: "2026-12-30T10:40:30+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #387 - [PP-1111] Pin build dependencies by one convention and let CI refuse lock drift

**Verdict:** COMMENT

The convention is clear, the declarations follow it, and the drift check works. No locked version moves, and what installs does not get weaker. There are no critical findings. Two major ones are worth fixing before the merge: one test can still re-lock a drifted tree, and the README's pre-merge commands can pass on the old version. Both are small fixes.

### Cross-Cutting Themes

- **The freeze guard is narrower than its claim** (flagged by: correctness, test-coverage) — it misses a nested `uv run` in the test suite, and nothing holds `--frozen` on `uv sync`.
- **The manual gate has gaps** (flagged by: documentation, safety, security) — a person is the only protection for a `build` update, so the README's steps must test the new version and name every check that CI leaves out.

### Tradeoff Analysis

- **Safety vs speed of updates**: one open update at a time keeps combinations tested, but one stuck update stops the rest. The setting is reasonable. The README should say when to close an update.

### Strengths

- ✅ `uv lock --check` does the comparison, so the repository has no second version of it. The check turns frozen mode off for itself, so `UV_FROZEN=1` cannot silence it.
- ✅ The conformance rules fail as they should for a low floor, a wrong ceiling, a missing ceiling, an unexplained exact pin, a double declaration, and extras, markers or `~=`.
- ✅ Against `main`, `uv.lock` loses only `rich`, `markdown-it-py` and `mdurl`. Every other package entry is identical, except the project's own.
- ✅ Removing `rich` changes no behaviour. Only the optional `httpx` command line imports it, and that already failed because `click` is not installed.
- ✅ Dependabot's `increase` strategy does raise the floor, keeps a ceiling that still fits, and moves an ordinary ceiling correctly.
- ✅ The pinned `uv` 0.11.6 accepts a lock written by `uv` 0.14.0, the version Dependabot carries now.
- ✅ The new ban on pre-releases in the lock covers the existing `prerelease = "allow"` setting.

### General Findings

- 🔵 **Documentation**: Four documents still tell people to type an unfrozen `uv run`: `CLAUDE.md:159` and `:172`, `tasks/README.md:1910`, and `.claude/skills/orchestrate-work/reference/contributing.md:29`. `docs-site/src/content/docs/research.md:623` does too.
- 🔵 **Code Quality**: No task uses `tasks/shared/python_requirements.py`; only tests do. It is there for PP-1116, which is deferred. Keep a note of that in PP-1116, or move the module beside the tests.

### Additional Findings

- 🔵 `tasks/README.md:382` — Rule 3 allows a pin that rests on a security review, but the test refuses it; only the PR description says so (documentation)
- 🔵 `tasks/shared/python_requirements.py:169` — `Departure.UNRECOGNISED` is not reached by the conformance test (code-quality)
- 🔵 `tasks/shared/python_requirements.py:197` — `LockedPackage` repeats the key it is stored under (code-quality)
- 🔵 `tasks/shared/python_requirements.py:131` — `_bounds` fails in two ways and relies on a sort order (code-quality)
- 🔵 `tasks/lint/uv_lock.py:15` — Every `uv` failure is reported as lock drift (code-quality)
- 🔵 `tests/unit/tasks/test_python_dependency_pins.py:67` — A valid exact pin in another spelling fails with a bare `StopIteration` (code-quality)
- 🔵 `tests/unit/tasks/manifest_comments.py:33` — Any `mise` task counts as the check behind an exact pin, even an install task (test-coverage)
- 🔵 `tests/integration/tasks/test_uv_lock_drift.py:42` — The drifted cases resolve again, so they probably need the package index (architecture)

### Open on purpose

The drift check failing in a real CI run, and GitHub's own validation of `dependabot.yml`, cannot be shown before a throwaway branch or the merge.

## Inline Comments

### `tests/unit/tasks/test_frozen_uv_runs.py:12` — A test still runs an unfrozen `uv run` and can re-lock a drifted tree
**Severity**: major | **Confidence**: high | **Lens**: correctness, test-coverage

This guard scans only `tasks/`, and only for the text `uv run`. It misses `tests/unit/tasks/test_mise.py:617-632`, which runs `["uv", "run", "pytest", ...]` in the repository root with no `--frozen`. That test is in `test:unit:tasks`. The outer `uv run --frozen` does not help: the flag does not carry over to a nested `uv`.

I reproduced this on a scratch copy with the pinned `uv` 0.11.6. After an edit to a requirement, a plain `uv run` nested inside `uv run --frozen` rewrote `uv.lock`, and `uv lock --check` then passed.

**Impact**: The bare `mise run` starts `lint:check` and `test` with no order between them. On a drifted tree the test can repair the lock before `lint:uv-lock:check` reads it, so the local result depends on timing. `mise run test:unit:tasks` alone rewrites the lock silently. The README's "no task can re-lock a drifted tree before the check reads it" is not true yet. CI's `check-build-system` job is safe, because it runs no tests.

**Suggestion**: Add `"--frozen"` in `test_mise.py`. Extend this guard to `tests/` and to the list form. Cover `uv sync` too: `tasks/deps.py:32` and the `postinstall` hook in `mise.toml` run it before the check, and nothing holds their `--frozen` in place.

---

### `tasks/README.md:446-451` — The pre-merge commands can test the old version and pass
**Severity**: major | **Confidence**: high | **Lens**: documentation, safety

Neither command installs the update first. In `mise.toml`, `vendor:verify-upstream-inputs` has no `depends`, and `build:cli:cross-compile` depends only on `deps:install:rust-targets`. Both use whatever `.venv` already holds.

**Impact**: A maintainer checks out the update's branch, runs the command as written, and gets a pass for the old `httpx`, `cryptography`, `ziglang` or `cargo-zigbuild`. Pull-request CI leaves these checks out, so nothing else catches the fault before the merge. It then appears in `assemble-runtime` or `prerelease` on `main`.

**Suggestion**: Write: "Check out the update's branch, read the `uv.lock` diff, run `mise run deps:install:python`, then run the check". Adding `deps:install:python` to the `depends` of both tasks would be safer, because nobody then has to remember it. The diff comes first because these commands run the new release with the maintainer's own credentials.

---

### `tasks/README.md:453-461` — Two likely failures have no repair here
**Severity**: minor | **Confidence**: high | **Lens**: compatibility, safety

**A `0.x` package that reaches 1.x.** Dependabot keeps the precision of the old ceiling. By its current source, `httpx>=0.28.1,<0.29` with 1.0.0 becomes `>=1.0.0,<1.1`. The convention wants `<2`, so `test_python_dependency_pins.py` fails. This list gives that test only one cause, and its repair does not fix a ceiling. Five packages are at `0.x` today. No stable 1.x of them is out yet.

**An update that nobody can fix now.** It holds the only slot, so it stops every other version update. A new `ruff` or `pyrefly` is a likely case.

**Suggestion**: Add two lines. "It also fails when a `0.x` package reaches 1.x: change the ceiling to `<2`, then run `uv lock`." And: "If you cannot fix an update soon, close it. Dependabot then moves on, and does not propose that version again."

---

### `tasks/README.md:439-441` — Say what the first weeks will look like
**Severity**: minor | **Confidence**: high | **Lens**: documentation

I compared the lock with PyPI on 2026-12-30. Fourteen of the 20 declared packages already have a release at least seven days old. Eight of those cross a ceiling or move an exact pin: `tomlkit`, `ziglang`, `cargo-zigbuild`, `httpx`, `cryptography`, `pydantic`, `ruff` and `pyrefly`.

**Impact**: Dependabot shuffles the packages, so the first pull request is a random one. With one slot and one run each weekday, the backlog takes about three weeks even if every update merges the same day. A maintainer who does not expect this may think that something is wrong.

**Suggestion**: Say in one sentence that packages come in no fixed order, and that a backlog clears at no more than one a weekday. To go faster, a person can raise an update by hand with the steps above.

---

### `tasks/README.md:391-397` — The reason given covers only part of the exposure
**Severity**: minor | **Confidence**: high | **Lens**: security

Two things are missing. Both exposures exist today, and this PR does not change them.

**`dev` updates.** The rule lets an in-range one merge on green CI, and names the signing key only for `build`. PP-1116's own open questions record a second route. Merged `dev` packages run on `main` in jobs that `prerelease` waits for. `prerelease` then restores caches from the same scope before it signs. Nobody has tested that route here.

**`build` updates.** The `prerelease` and `release` jobs also hold the releaser token and may push and attest, and every task there runs through `invoke`.

**Impact**: A maintainer may merge a `dev` update with little care, or look only for misuse of the signing key.

**Suggestion**: Add: "A merged `dev` package also runs on `main`, in jobs whose caches the release jobs restore, so read its diff too." For `build`, name the releaser token and the permission to push and attest.

---

### `tasks/README.md:436-437` — Say how to spot a transitive package that is too new
**Severity**: minor | **Confidence**: high | **Lens**: security

The warning is right, but it does not say what to look for, and no check covers it. Each artefact in `uv.lock` carries an `upload-time`, which answers the question.

**Impact**: A transitive `build` package published hours ago can reach the release jobs, because the reviewer saw only a version change.

**Suggestion**: Add: "Check the `upload-time` of every package that moved. Wait if one is less than seven days old, unless the update fixes a vulnerability."

---

### `tasks/README.md:451` — The table leaves out checks that pull-request CI does not run
**Severity**: minor | **Confidence**: high | **Lens**: documentation, safety

- **The server cross-compile.** The release jobs also build the visualiser server with `cargo zigbuild`. No pull-request job runs `build:server:cross-compile`.
- **`keepachangelog`.** Its one use is `keepachangelog.release(...)` in `tasks/changelog.py`. The release test mocks that call (`tests/integration/tasks/test_release.py:215`), and prereleases do not make it. A bad update would first run in a stable release, which commits the changelog. No newer version exists today.
- **Transitive packages.** An update to `httpcore` or `cffi` touches the same paths as `httpx` or `cryptography`, but matches no row.

**Suggestion**: Add `mise run build:server:cross-compile` to this row. Test the real `changelog.release` on a temporary file, so that `keepachangelog` needs no row. Say that a row also covers what its packages depend on.

---

### `tests/unit/tasks/test_dependabot_config.py:18-23` — The `ignore` guard accepts a range that covers every version
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage, safety

The helper checks only that `versions` is not empty. `versions: [">=0"]` passes, although Dependabot reads it as every version. Other unexpected keys on the entry pass too: an `allow` list naming one package leaves every test green.

**Impact**: A back-out entry written as a range could stop all later updates to a package, security fixes included. The plan says the test is there to prevent that.

**Suggestion**: Require each entry to be a plain version, for example with `PackageVersion.parse`, and add `[">=0"]` to the refused cases. Also assert that the entry's keys, apart from `ignore`, are exactly today's six.

---

### `tests/unit/tasks/test_python_dependency_pins.py:94-95` — A dependency declared outside the groups escapes every pin rule
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

The tests read requirements only from `[dependency-groups]`. I added `dependencies = ["requests"]` under `[project]` in memory, and no rule objected. The same holds for `[project.optional-dependencies]`. Once relocked, the drift check passes as well.

**Suggestion**: Assert that `MANIFEST.outside_the_groups["project"]` has neither `dependencies` nor `optional-dependencies`.

---

### `tests/unit/tasks/test_python_dependency_pins.py:21-23` — One unusual locked version stops the whole unit lane
**Severity**: minor | **Confidence**: high | **Lens**: architecture, code-quality

`uv.lock` is parsed when this module is imported. `Lockfile.parse` raises if any package, transitive ones included, has a version form the model does not know, such as `1.0+local`, or is locked twice.

**Impact**: Collection fails, which stops all of `test:unit:tasks`. For a version, the message does not name the package, so a maintainer has to search the lock. With updates arriving automatically, this may first happen on a Dependabot pull request.

**Suggestion**: Load the lock in a module-scoped fixture, and add the package's name to the error.

---

## Per-Lens Results

These are the reviewers' own results. Three were rated major there and are minor
above. The `dev`-update exposure exists already, is recorded in PP-1116 and has
not been tested. The `keepachangelog` gap has no newer version to trigger it. The
`uv sync` gap is a possible future mistake, and is part of the first major
finding.

### Architecture

**Summary**: The structure is sound. A pure model in tasks/shared/python_requirements.py holds the version rules, thin tests apply them to the real files, and a separate lint task leaves lock drift to uv itself. The main trade-offs are recorded in the plan. I found two small coupling points in the tests and nothing that should block the merge.

**Strengths**:
- The model does no I/O. It takes text and returns values, so its rules are tested without the real pyproject.toml or uv.lock.
- An unknown requirement shape becomes UnrecognisedRequirement and fails the convention, so the narrow parser fails closed.
- Drift detection uses `uv lock --check` rather than a second implementation of uv's comparison. It forces frozen mode off, so a caller's environment cannot silence it.
- Freezing every `uv run` under tasks/ removes a hidden order dependency. No parallel lane can repair a drifted lock before the check reads it, and a source scan keeps it so.
- The drift check follows the existing lint-gate pattern and is wired into both `build-system:check` and `lint:check`. The `CI passed` job needs both the job that runs it and the job that runs the conformance test.
- The README is the single statement of the convention. pyproject.toml, tasks/CLAUDE.md and the conformance test's failure messages point to it.
- The cache-pin and drift tests no longer depend on the current circus and semver versions, so routine updates will not break them.

**Comments**:

#### `tests/unit/tasks/test_python_dependency_pins.py:21` — One unusual locked package stops the whole unit test lane
**Severity**: minor | **Confidence**: high

🔵 **Architecture**

The real `uv.lock` is parsed when this module is imported. `Lockfile.parse` raises if any package, transitive ones included, has a version form the model does not support, such as `1.0+local`. It also raises if a name is locked twice, which `uv` can do when it resolves differently per platform or Python version.

**Impact**: Such a relock would raise during pytest collection. By default that stops all of `test:unit:tasks`, not just the pin tests, and the error does not point to the convention.

**Suggestion**: Keep the strict parser, but load the lock in a module-scoped fixture, so the failure stays inside the tests that use it. The manifest can stay at module level, because parametrisation needs it and its unknown requirements do not raise.

#### `tests/integration/tasks/test_uv_lock_drift.py:42` — The drift tests probably depend on the package index
**Severity**: suggestion | **Confidence**: medium

🔵 **Architecture**

These tests edit a requirement and then run real `uv lock --check` and `uv lock`. The plan says the check needs no network when nothing has drifted. Here the lock has drifted, so `uv` must resolve again and will probably contact PyPI. I did not run this offline.

**Impact**: A PyPI outage could fail `test:integration:tasks` for a reason unrelated to the change under test. The `needs to be updated` assertion would then fail on a network error.

**Suggestion**: Run the two drifted cases once with the network off and an empty `uv` cache. If they fail, either accept the dependency and list it with the network prerequisites in `tasks/README.md`, or point the scratch project at a small local index.

**General Findings**:
None.

### Code Quality

**Summary**: The change is readable and well named, and its narrow parser refuses anything it does not recognise. I found no critical or major problems. The minor findings cover a requirement model slightly larger than its one user needs, and three failure messages that would slow a maintainer down.

**Strengths**:
- The three requirement types and the Departure names use the convention's own words, so a failing test reads as a broken rule.
- The values are immutable and the functions pure, and Manifest and Lockfile parse text rather than paths. The model can be tested without files or uv.
- The drift check is a thin task over `uv lock --check` and does not reimplement uv's comparison.
- comment_above was moved to a shared helper and its old copy deleted, so there is no duplicate.
- The long rationale comments in pyproject.toml are gone. Those that remain are short, and the exact-pin ones have a form that a test checks.

**Comments**:

#### `tests/unit/tasks/test_python_dependency_pins.py:67` — A valid exact pin in another spelling fails with a bare StopIteration
**Severity**: minor | **Confidence**: high

🔵 **Code Quality**

The comment lookup rebuilds the manifest line from the normalised name, as `"{name}==`. The parser also accepts spellings such as `"pydantic == 2.14.2"` or `"Py_YAML==6.0.3"`. For those, `comment_above` finds no line and its `next(...)` raises `StopIteration` with no message.

**Impact**: The conformance test passes the pin, then this test fails without naming the package, the text it looked for or the convention.

**Suggestion**: Make `comment_above` fail with a message that names the missing text, for example by giving `next` a `None` default and raising `AssertionError(f"no line starts with {needle!r}")`. The other callers of the helper benefit too.

#### `tasks/shared/python_requirements.py:218` — An unsupported locked version is reported without its package
**Severity**: minor | **Confidence**: high

🔵 **Code Quality**

`Lockfile.parse` reads the version of every locked package, transitive ones included. If one has an unsupported form, such as `1.0+local`, the error is only `'1.0+local' is not a supported package version`. `test_python_dependency_pins.py` parses the lock at import, so this appears as a collection error, not a failed test.

**Impact**: A maintainer has to search `uv.lock` for the version to learn which package caused it. The package may be one that nobody declared.

**Suggestion**: Add the package name where it is known: catch `UnsupportedPackageVersionError` here and raise it again with `f"{name}: {error}"`. The duplicate-package error just above already names its package.

#### `tasks/shared/python_requirements.py:197` — LockedPackage repeats the key it is stored under
**Severity**: minor | **Confidence**: high

🔵 **Code Quality**

`Lockfile.packages` maps a name to a `LockedPackage`, which holds that same name and a version. The only non-test-of-itself user, `test_python_dependency_pins.py`, reads `.version` by name, and reads `.name` once while looping over the values.

**Impact**: The type adds a layer and a second copy of the name, but no behaviour.

**Suggestion**: Remove `LockedPackage` and make the field `versions: Mapping[str, PackageVersion]`. The pre-release test can loop over `.items()`.

#### `tasks/shared/python_requirements.py:169` — The UNRECOGNISED departure is never reached by the conformance test
**Severity**: suggestion | **Confidence**: high

🔵 **Code Quality**

`departures` returns `Departure.UNRECOGNISED` for an `UnrecognisedRequirement`. The conformance test, its only caller outside the model's own tests, asserts that the requirement is recognised before it calls `departures`. It has to, because an unrecognised requirement has no name to look up in the lock.

**Impact**: The same case is represented twice, and a reader must work out which one takes effect.

**Suggestion**: Let `departures` accept only `RangedRequirement | ExactRequirement`, and remove `Departure.UNRECOGNISED` and its test case. The type then says that only a recognised requirement can be compared with the lock.

#### `tasks/shared/python_requirements.py:131` — _bounds signals failure in two ways and relies on an unstated sort order
**Severity**: suggestion | **Confidence**: high

🔵 **Code Quality**

`_bounds` returns an empty list for a malformed bound but raises for an unsupported version, and `parse` turns both into the same result. It also sorts by operator text, so `parse` can match `[("<", ceiling), (">=", floor)]` only because `<` sorts before `>=`.

**Impact**: A reader has to follow both failure paths and spot the sort order to see why the match works. Someone who removes the sort or adds an operator could break it without seeing the link.

**Suggestion**: Use one failure path, for example by returning `None` in both cases. Drop the sort and match both orders with an or-pattern: `case [("<", ceiling), (">=", floor)] | [(">=", floor), ("<", ceiling)]`.

#### `tasks/lint/uv_lock.py:15` — Every uv failure is reported as lock drift
**Severity**: suggestion | **Confidence**: medium

🔵 **Code Quality**

Any non-zero exit from `uv lock --check` produces "uv.lock does not match pyproject.toml". An invalid `pyproject.toml` or a failed index request would be reported in the same way.

**Impact**: The last line of the log can name the wrong cause and advise a relock that will not help. uv's own error is still printed above it, so the cost is small.

**Suggestion**: Make the message conditional, for example: "`uv lock --check` failed; if uv.lock needs to be updated, run `uv lock` and commit the result". The existing unit test's assertion on "run `uv lock`" would still hold.

**General Findings**:

#### The requirement model sits in tasks/shared but only tests use it
**Severity**: suggestion

🔵 **Code Quality**

No task imports `tasks/shared/python_requirements.py` (221 lines). Its only users are its own unit tests and `tests/unit/tasks/test_python_dependency_pins.py`. The plan says it is there for PP-1116, which is deferred. The plan also records why the parser is hand-written rather than taken from `packaging`, and that reasoning is sound for two accepted shapes.

**Impact**: A reader will expect a task to depend on this module. If PP-1116 is dropped, it stays as production code with no production user.

**Suggestion**: Either move it beside the conformance test, as `manifest_comments.py` is, and promote it when a task needs it, or keep it and have PP-1116 record that the module moves if that work is dropped. This need not block the merge.

### Test Coverage

**Summary**: The conformance, drift and Dependabot tests fail when the main rules break: a low floor, a wrong ceiling, an unexplained exact pin, a double declaration or an edited manifest without a relock. One gap matters: dropping `--frozen` from the `uv sync` that runs before the drift check would hide drift, and no test would notice. The other gaps are narrower. The changes to test_cache_pins.py, test_vcs_pin_lockstep.py and test_pytest_lanes.py weaken nothing. This review is from reading the source; no tests were run.

**Strengths**:
- Unusual requirement forms (extras, markers, `~=`, wildcards, extra bounds, include-group) parse as unrecognised and fail the conformance test, so they are not skipped silently.
- The drift integration test runs the real `uv` on a copy of the project. It checks the error text and that `uv.lock` is unchanged, and it covers `UV_FROZEN=1`.
- test_mise.py holds the new check in both `build-system:check` and `lint:check`, so it cannot be unwired from either roll-up unnoticed.
- The new cache-pin test keeps the old coverage without depending on today's `circus` version. `_set_pin` asserts that it rewrites exactly one entry, so the test cannot pass without making a change.
- `comment_above` moved to a shared helper with its body unchanged, and the lane tests now also require `--frozen`.

**Comments**:

#### `tests/unit/tasks/test_frozen_uv_runs.py:5` — The frozen scan misses the `uv sync` that runs before the drift check
**Severity**: major | **Confidence**: high

🟡 **Test Coverage**

The scan matches only the literal text `uv run`. `lint:uv-lock:check` depends on `deps:install:python`, which runs `uv sync --all-groups --frozen` (`tasks/deps.py:32`). A `uv sync` without `--frozen` also re-locks a drifted tree. No test covers `install_python`, or the `uv sync` in the `mise.toml` `postinstall` hook.

**Impact**: If someone drops `--frozen` from that one line, the lock is repaired just before `uv lock --check` reads it. CI then passes on a drifted commit, and every test stays green.

**Suggestion**: Match `uv sync` as well as `uv run`, and accept `--frozen` anywhere in the command, because `deps.py` puts it last. Apply the same check to `mise.toml`, which holds the `postinstall` command.

#### `tests/unit/tasks/test_python_dependency_pins.py:94` — Dependencies declared outside the groups escape every pin test
**Severity**: minor | **Confidence**: high

🔵 **Test Coverage**

The conformance tests read requirements only from `[dependency-groups]`. Everything else goes into `outside_the_groups`, where only `[tool.uv]` is checked. A requirement in `[project] dependencies` or `[project.optional-dependencies]` is never examined.

**Impact**: `dependencies = ["requests"]` under `[project]`, once relocked, has no floor or ceiling, yet both the drift check and the pin tests pass. A package declared there and in a group also escapes the double-declaration test.

**Suggestion**: Assert that `MANIFEST.outside_the_groups["project"]` has neither `dependencies` nor `optional-dependencies`.

#### `tests/unit/tasks/test_dependabot_config.py:51` — Unexpected Dependabot settings pass unnoticed
**Severity**: minor | **Confidence**: high

🔵 **Test Coverage**

The tests check the known settings one by one and refuse only `groups`. Any other key on the `uv` entry is accepted. An `allow` list naming one package, or a `target-branch` other than `main`, leaves every test green.

**Impact**: Regular updates could stop for most packages, or go to the wrong branch, while the tests still say the configuration is sound.

**Suggestion**: Assert that the entry's keys, apart from an optional `ignore`, are exactly the ones in use today: `package-ecosystem`, `directory`, `schedule`, `versioning-strategy`, `open-pull-requests-limit` and `cooldown`. This also covers `groups`.

#### `tests/unit/tasks/test_dependabot_config.py:18` — An ignore range that blocks every version is accepted
**Severity**: minor | **Confidence**: high

🔵 **Test Coverage**

`_names_one_package_and_its_versions` checks only that `versions` is not empty. Dependabot accepts ranges there, so `versions: [">=0"]` passes although it blocks every version of the package. The refusal cases do not include a range.

**Impact**: A package can be shut out of version updates for good while `test_only_named_versions_of_one_package_are_kept_out` stays green.

**Suggestion**: Require each entry to be a plain version, for example by parsing it with `PackageVersion.parse`, and add `[">=0"]` to the refused cases.

#### `tests/unit/tasks/manifest_comments.py:33` — Any mise task counts as the check behind an exact pin
**Severity**: suggestion | **Confidence**: high

🔵 **Test Coverage**

The helper accepts any task declared in `mise.toml`. A comment such as `# Exact pin: deps:install:python: must not move` passes, although that task checks nothing.

**Impact**: An exact pin can meet the test without naming anything that would notice the version moving, which is what rule 3 asks for.

**Suggestion**: Accept only tasks that end in `:check` or start with `test:`, and add a refused case for an install or fix task. Whether the named check really depends on the version still needs a reviewer.

**General Findings**:
None.

### Correctness

**Summary**: The drift check is sound in CI: `check-build-system` runs it in its own job, and every `uv` call in the workflows, `mise.toml` and `tasks/` is frozen. One gap remains locally. An existing unit test starts an unfrozen `uv run` in the repository root, so the bare `mise run` can rewrite a drifted `uv.lock` before or while the check reads it. The version parser, the declared ranges and the removal of `rich` are correct.

**Strengths**:
- `mise run check` and `mise run fix` reach no command that can rewrite `uv.lock`. The install step that the check depends on uses `uv sync --all-groups --frozen`, and the mise postinstall hook is frozen too.
- The check sets `UV_FROZEN=false` for its own command, so a caller's `UV_FROZEN=1` cannot turn it off. The integration test exercises this case against real `uv`.
- All declared floors and exact pins equal the versions in `uv.lock`, and every ceiling is the next major, or the next minor for a `0.x` package. This was checked entry by entry.
- The parser handles the edge cases safely. `0.0.x` gets a `0.1` ceiling, trailing zeros compare equal, and post releases stay distinct. Epochs, local versions, wildcards, `===`, extras and markers are refused rather than misread.
- Removing `rich` changes no behaviour. No repository Python file imports it. `httpx/_main.py` does import it, but imports `click` first, and `click` is not in the lock. That optional import therefore already failed, and `httpx/__init__.py` catches the error.

**Comments**:

#### `tests/unit/tasks/test_frozen_uv_runs.py:12` — An unfrozen `uv run` in the test suite can still re-lock a drifted tree
**Severity**: major | **Confidence**: high

🟡 **Correctness**

This guard scans only `tasks/`, and only for the text `uv run`. It misses `tests/unit/tasks/test_mise.py` lines 617-632, where `test_a_pytest_lane_s_filter_example_selects_a_test_in_it` runs `["uv", "run", "pytest", ...]` with `cwd=REPO_ROOT` and no `--frozen`. That test is part of `test:unit:tasks`. The outer `uv run --frozen` does not help, because a command-line flag does not carry over to a nested `uv` process.

**Impact**: On a drifted tree, `mise run test:unit:tasks` silently rewrites `uv.lock`. The bare `mise run` lists `lint:check` and `test` as sibling dependencies with no order between them, so the test can repair the lock before `lint:uv-lock:check` reads it. The result then depends on scheduling, and the README's claim that no task can re-lock a drifted tree before the check reads it is not true. CI's `check-build-system` job is not affected, because it does not run the tests.

**Suggestion**: Add `"--frozen"` after `"run"` in `test_mise.py`. Extend this guard to `tests/` and to the list form, for example by also matching `"uv",\s*"run",(?!\s*"--frozen")` over the whole file text. It is worth covering `uv sync` as well, because `tasks/deps.py` runs it immediately before the check and nothing holds its `--frozen` in place.

**General Findings**:
None.

### Security

**Summary**: The PR does not widen what installs today: no locked version moves, the lock keeps its hashes, and the installs use --frozen. The main gap is in the README. It lets a `dev` update merge on green CI, and explains only `build` updates as reaching the signing job, although PP-1116's own work item records that merged `dev` packages can reach it too. That exposure exists already and this PR does not create it, but the PR writes down the lighter rule without the warning.

**Strengths**:
- Moving httpx, cryptography and pyyaml from exact pins to ranges does not weaken what installs. `uv sync --frozen` and `uv run --frozen` install the hashed versions in uv.lock, and the conformance test fails if a relock moves a declared package without raising its floor.
- A Dependabot pull request reaches little in CI before a person looks. The workflow uses `pull_request`, the release, assemble-runtime and smoke jobs run only on push, the release secrets sit in the `publish` environment, checkout credentials are not persisted, and mise's copy of the job token is withdrawn after install. This PR changes none of that.
- `[tool.uv] prerelease = "allow"` is an existing setting that would let a relock pick a pre-release. The new test refuses any pre-release in uv.lock, including a transitive one, so this PR closes that route in practice.
- Tree archives from assemble-runtime are checked against reviewed digests in the signing job's own checkout. A bad httpx or cryptography in the assembly job alone therefore cannot substitute a runtime archive.
- The seven-day cooldown, one package per pull request and the removal of rich, markdown-it-py and mdurl all reduce supply-chain exposure. The README says plainly that security updates skip the wait.

**Comments**:

#### `tasks/README.md:391` — The rule implies that dev updates cannot reach the signing job
**Severity**: major | **Confidence**: high

🟡 **Security**

Rule 5 lets an in-range `dev` update merge on green CI, and gives the signing key as the reason only `build` updates need review. The open questions in PP-1116 record that `dev` packages have a route too. After a merge they run on `main` in jobs such as `test-unit` and `check-build-system`. `prerelease` waits for those jobs, then restores the mise and cargo caches from the same `main` cache scope before it signs. `check-build-system` also declares no `permissions`, and PP-1116 records the repository default as `write`. On `main`, mise's copy of that job token is not withdrawn, so ruff and pyrefly run with it in scope. The cache route is a known technique that nobody has tested here. All of this exists today and this PR does not change it.

**Impact**: A maintainer who follows this rule may merge a malicious `dev` release with little scrutiny, believing it cannot affect a release or write to the repository.

**Suggestion**: State the exposure here, and require a person to review `dev` updates until PP-1116 settles it. For example: "A merged `dev` package also runs on `main`, in jobs whose token and caches could affect a release, so read its diff too." Giving `contents: read` to the jobs that declare no permissions is a small, separate follow-up.

#### `tasks/README.md:395` — The README names only part of what a build package can reach
**Severity**: minor | **Confidence**: high

🔵 **Security**

The README says a `build` update needs review because `prerelease` has a step that holds the signing key. The real reach is wider. Every task in that job runs through `invoke`, which is itself a `build` package. The job has `id-token: write`, `attestations: write` and `contents: write`. Its Finalise step also holds the releaser app token used for the push. The `release` job has the same access, and the daily runtime pin guard runs the group with `issues: write`. This exposure exists already and this PR does not change it.

**Impact**: A reviewer may look only for misuse of the signing key, and miss code that mints an OIDC token, writes an attestation or pushes to the repository.

**Suggestion**: Widen the reason. For example: "because the `prerelease` and `release` jobs run that group with the signing key, the releaser token, and permission to push and to attest".

#### `tasks/README.md:436` — The README does not say how to spot a transitive package that is too new
**Severity**: minor | **Confidence**: high

🔵 **Security**

The README rightly warns that a relock can move transitive packages newer than the seven-day wait, and says to read the `uv.lock` diff. It does not say what to look for, and no check covers it. Each artefact in `uv.lock` already carries an `upload-time`, which gives the answer directly.

**Impact**: A transitive `build` package published hours earlier could reach the release jobs because the reviewer saw only a version change.

**Suggestion**: Add one sentence: "Check the `upload-time` of every package that moved, and wait if one is less than seven days old, unless the update fixes a vulnerability." A test could enforce this later. PP-1116 already proposes that rule for automatic merging.

#### `tasks/README.md:446` — The pre-merge check runs an unreviewed release on the maintainer's machine
**Severity**: minor | **Confidence**: medium

🔵 **Security**

Before merging a `httpx`, `cryptography`, `ziglang` or `cargo-zigbuild` update, the README tells the maintainer to run a `mise` task on that branch. This installs and runs the new release locally, outside CI, with the maintainer's own logins and files in reach. The section does not say to read the diff first. A security update may be only hours old, because it skips the seven-day wait.

**Impact**: A malicious release could take a maintainer's credentials before anyone has reviewed it. Those may be worth more than anything pull-request CI exposes.

**Suggestion**: Put the review first: "Read the `uv.lock` diff and the release notes before you run this, because it runs the new version with your own credentials." A later improvement is to run these two checks in a pull-request job with no credentials.

**General Findings**:
None.

### Safety

**Summary**: The design is cautious: a person merges every update, and most bad `build` updates would stop the prerelease before anything is signed. Two gaps weaken the manual gate. The documented pre-merge commands can test the old version, and `keepachangelog` is missing from the table although no test runs it. The repair and back-out steps are otherwise consistent with the convention's own tests.

**Strengths**:
- A bad `httpx` or `cryptography` update that breaks the live fetch or signature check fails in `assemble-runtime`. That job holds no signing key, and `prerelease` needs it, so the failure stops the release.
- A bad `ziglang` or `cargo-zigbuild` update that breaks the build fails in the Prepare step, before the Sign step receives the signing key.
- The seven-day cooldown, one open version update at a time and one package per pull request keep each update small and easy to revert.
- `uv run --frozen` throughout `tasks/`, together with `uv lock --check`, stops a task from silently repairing a drifted lock before CI sees it.
- The back-out step works with the convention's tests: the documented `ignore` entry has the shape that `test_dependabot_config.py` accepts.
- Pull-request tests exercise the main uses of `circus` (a real `circusd`), `semver` and `tomlkit` (version bump and round-trip tests). Leaving these out of the pre-merge table is reasonable.

**Comments**:

#### `tasks/README.md:446` — The pre-merge commands can test the old version
**Severity**: major | **Confidence**: high

🟡 **Safety**

Neither command in this table installs the updated packages first. In `mise.toml`, `vendor:verify-upstream-inputs` has no `depends`, and `build:cli:cross-compile` depends only on `deps:install:rust-targets`. Both run `invoke` from the existing `.venv`. A reviewer who checks out the update branch and runs the command as written tests whatever version was installed before.

**Impact**: The check can pass without running the new version. The fault then appears after the merge, in `assemble-runtime` or the `prerelease` job, and blocks prereleases until someone backs the update out.

**Suggestion**: Tell the reader to check out the update branch and run `mise run deps:install:python` before the command. Adding `deps:install:python` to the `depends` of both tasks would be safer, because nobody then has to remember it.

#### `tasks/README.md:448` — `keepachangelog` is untested in CI and missing from the table
**Severity**: major | **Confidence**: high

🟡 **Safety**

The table omits `keepachangelog`, but pull-request CI never runs it. Its only use is `keepachangelog.release(...)` in `tasks/changelog.py`, called from `release_prepare`. The only test that reaches that call replaces `tasks.changelog.release` with a mock (`tests/integration/tasks/test_release.py`, line 215). The prerelease job does not call it either.

**Impact**: A bad update passes CI and every prerelease, then first runs in a stable release. If it raises an error, the release stops. If it writes the wrong content without an error, the release commits and pushes a damaged `CHANGELOG.md`.

**Suggestion**: Add a test that runs the real `changelog.release` on a temporary changelog and checks the result. Pull-request CI then covers the package and the table needs no new row. Until that test exists, list the package here with a manual check.

#### `tasks/README.md:448` — The table does not cover transitive updates to the same tools
**Severity**: minor | **Confidence**: medium

🔵 **Safety**

The table names only declared packages. A lock-only update to a package beneath one of them, such as `httpcore` or `certifi` under `httpx`, or `cffi` under `cryptography`, affects the same live fetch and signature path. The `httpx` unit tests use `httpx.MockTransport`, which bypasses the real network transport.

**Impact**: A reviewer of such an update, which may be a security update that skips the cooldown, finds no matching row and may merge without the live check.

**Suggestion**: Add a sentence saying that each row also applies to an update that moves a dependency of the named package in `uv.lock`.

#### `tasks/README.md:453` — No documented way out for an update that cannot be fixed now
**Severity**: minor | **Confidence**: medium

🔵 **Safety**

This section only says to fix a failing update on its branch and merge it. It covers two failures: lock drift and a security update that moves the lock alone. It does not cover a wrong ceiling after a breaking release, an exact-pin update that fails its named check (`pydantic`, `ruff` or `pyrefly`), or an update that needs work nobody can do yet.

**Impact**: Only one version update can be open at a time, so one stuck update stops every other version update until someone acts.

**Suggestion**: Add a line for a wrong ceiling: set it to the next breaking release, then run `uv lock`. Add another saying that an update which cannot be fixed soon should be closed, so that the next one can be proposed.

#### `tests/unit/tasks/test_dependabot_config.py:18` — The `ignore` guard accepts a range that covers every version
**Severity**: minor | **Confidence**: high

🔵 **Safety**

This guard is meant to allow only named bad versions of one package. It checks only that `versions` is not empty, so `versions: [">=0"]` passes. The plan says a broader entry must be refused because it would stop updates, security updates among them, without anyone noticing.

**Impact**: A back-out entry written as a range could silently stop all later updates to that package, including security fixes, while the test stays green.

**Suggestion**: Require each entry in `versions` to be a plain version, for example by parsing it with `PackageVersion.parse`, which refuses operators and wildcards. Add `[">=0"]` to the refused cases.

**General Findings**:
None.

### Documentation

**Summary**: The new README section is accurate in almost every claim checked, and its task names and test paths are real. A maintainer can follow it to add, repair and back out an update. The main gap is in the pre-merge step: followed as written on a checked-out branch, its commands can test the old packages and pass.

**Strengths**:
- The convention is written once in tasks/README.md. pyproject.toml, tasks/CLAUDE.md and the pin test's failure messages all point to it.
- The section explains why a plain `uv lock` can miss the floor and gives the exact `--upgrade-package` command to use instead.
- It says what is enforced by a test and what rests on human review, and it states the accepted risk with a recovery step.
- The `ignore` example matches what test_dependabot_config.py accepts, so a maintainer who copies it will not fail the suite.
- The exact-pin comments in pyproject.toml are now short, and each names a check that exists.
- The roll-up table, the CI job table and the mise task descriptions were updated with the new check.

**Comments**:

#### `tasks/README.md:446` — The pre-merge commands can test the old package versions
**Severity**: major | **Confidence**: high

🟡 **Documentation**

The section tells a maintainer to run `vendor:verify-upstream-inputs` or `build:cli:cross-compile` before merging, but not to check out the branch and install its packages first. Neither task depends on `deps:install:python` in `mise.toml`: the first has no dependencies, and the second depends only on `deps:install:rust-targets`. Both use whatever is already in `.venv`.

**Impact**: A maintainer who checks out the update branch and runs the listed command can get a pass for the old `httpx`, `cryptography`, `ziglang` or `cargo-zigbuild`. This is the only check of these updates before the merge, and pull-request CI does not cover it.

**Suggestion**: Say: "Check out the update's branch, run `mise run deps:install:python`, then run the check that pull-request CI leaves out". Adding `deps:install:python` to both tasks' `depends` would remove the need to remember it.

#### `tasks/README.md:451` — The zig row leaves out the server cross-compile
**Severity**: minor | **Confidence**: high

🔵 **Documentation**

For `ziglang` and `cargo-zigbuild`, the table names only `build:cli:cross-compile`. The visualiser server is also built with `cargo zigbuild`, through the same `_cross_compile` helper in `tasks/build.py`, by `build:server:cross-compile`. No workflow step runs either task by name, and the release jobs cross-compile both the server and the cli.

**Impact**: A maintainer can follow the table, merge, and first learn from the unattended `prerelease` job that the server no longer links.

**Suggestion**: List both commands in this row: `mise run build:cli:cross-compile` and `mise run build:server:cross-compile`. If the cli build is thought to be enough, say why.

#### `tasks/README.md:382` — Rule 3 allows a security-review pin that the test refuses
**Severity**: minor | **Confidence**: high

🔵 **Documentation**

Rule 3 allows an exact pin because a security review requires it, and says the reason should point to the review. The enforcing test accepts a pin only if its comment names an existing `mise` task or test file. A pin that rests on a review alone therefore fails. The pull request description admits this, but the README does not.

**Impact**: The first maintainer to add such a pin will follow the rule and fail `test_python_dependency_pins.py` without knowing whether the rule or the test is wrong. They may name an unrelated check just to pass.

**Suggestion**: Add one sentence to rule 3: "The test does not yet accept a pin that rests on a review alone; the first one must extend it." Or remove the security-review case until it is supported.

**General Findings**:

#### Other documents still tell people to type an unfrozen `uv run`
**Severity**: minor

🔵 **Documentation**

The new section warns that a `uv run` typed by hand may rewrite `uv.lock`. Several documents still give that form as the command to type: `CLAUDE.md` lines 159 and 172, `tasks/README.md` line 1910, and `.claude/skills/orchestrate-work/reference/contributing.md` line 29.

**Impact**: Someone who edits `pyproject.toml` and then follows one of these commands can relock without meaning to. A plain relock may also pick a version above the declared floor, which the pin test then refuses.

**Suggestion**: Add `--frozen` to these four commands, so the written instructions match the convention.

### Compatibility

**Summary**: Read against Dependabot's own updater source, the pull requests it writes satisfy the convention's tests for in-range updates, ordinary ceiling crossings, exact pins and security updates to a declared package. One kind does not: a 0.x package moving to 1.x gets the ceiling `<1.1`, where the convention wants `<2`, and the README does not cover that failure. I found no test or task that hard-codes a current Python dependency version in a way that the first updates would break. This review was by reading only: no uv version was run, so the claim that the pinned uv accepts a lock written by uv 0.14.0 rests on the PR's own evidence.

**Strengths**:
- `versioning-strategy: increase` maps to Dependabot's bump-versions path, which raises the floor to the new version and leaves a ceiling that still admits it. In-range updates therefore meet the floor and ceiling rules without a manual edit.
- Ordinary ceiling crossings also conform. By the updater's arithmetic, `<4` with 4.1.2 becomes `<5`, and `<0.20` with 0.20.1 becomes `<0.21`. Both match `next_breaking_release()`.
- Exact pins are rewritten in place, and only the quoted requirement changes, so the `# Exact pin:` comment above stays and its test still passes.
- The requirement parser accepts the bounds in either order and ignores trailing zeros, so it does not depend on how Dependabot formats a range.
- The cache-pin and lock-drift tests now read the current version from the files. Updates to `circus`, `semver`, `ziglang` or `cargo-zigbuild` will not break them.
- The README tells maintainers that Dependabot uses a newer uv than `mise.toml` pins, and gives the repair (`uv lock`) if the two resolve differently.

**Comments**:

#### `tasks/README.md:459` — A 0.x to 1.x update from Dependabot always fails the pin test, and the README does not say so
**Severity**: minor | **Confidence**: high

🔵 **Compatibility**

When a `0.x` package reaches 1.x, Dependabot writes a ceiling that the convention refuses. Its `update_greatest_version` keeps the precision of the old ceiling, so `httpx>=0.28.1,<0.29` with 1.0.0 becomes `>=1.0.0,<1.1`. `next_breaking_release()` expects `<2`, so `test_python_dependency_pins.py` fails with `CEILING_IS_NOT_THE_NEXT_BREAKING_RELEASE`. This entry gives only one cause for that test failing, a security update that moves the lock alone, and its repair does not fix the ceiling.

**Impact**: Five ranged packages are at `0.x` today: `circus`, `tomlkit`, `ziglang`, `cargo-zigbuild` and `httpx`. The first 1.x update to any of them fails CI, and because only one version update is open at a time, it holds up the others until someone works out the repair.

**Suggestion**: Keep the test as it is and add this case to the list, for example: "It also fails when a `0.x` package reaches 1.x, because Dependabot writes `<1.1`. Change the ceiling to `<2`, then run `uv lock`."

**General Findings**:
None.
