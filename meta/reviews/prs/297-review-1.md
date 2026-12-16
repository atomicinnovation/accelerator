---
type: "pr-review"
id: "297-review-1"
title: "[PP-1011] Publish the frontend build by exchanging it into dist/ atomically"
date: "2026-12-15T13:01:58+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:297"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "portability", "safety", "documentation", "standards"]
review_number: 1
pr_number: 297
tags: []
last_updated: "2026-12-15T13:01:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #297 - [PP-1011] Publish the frontend build by exchanging it into dist/ atomically

**Verdict:** COMMENT

A well-built change. `DirectoryExchange` and `FrontendDist` are small, named for what they do, and inject every syscall. The lock order cannot deadlock, every failure path leaves `dist/` as it was, and the tests check the core guarantee (one whole build, always) with the real exchange on both platforms. No lens found anything critical. What remains is hardening: an exclusive lock wait with no upper bound, a shared temp-file name in the stub writer, no check that the staged tree holds a build, one unasserted `Exit` path, and a few places where the docs or a rule is stated twice or slightly wrong.

### Cross-Cutting Themes

- **The swap directory's name is derived in two places** (flagged by: architecture, code-quality, standards). `paths.FRONTEND_DIST_SWAP_DIR` and `FrontendDist.swap` both compute `dist.swap` with `with_name(...)`, and only a pin test keeps them equal. Cold-state deletion uses one and publishing uses the other. Give the rule one home.
- **The exclusive exchange-lock wait has no upper bound** (flagged by: architecture, safety). Readers hold the shared side for their whole command, including the live-network `test:integration:tracker-contract` suite, and `flock` gives the writer no priority. A hung reader in a concurrent `mise run` stalls `build:frontend` indefinitely after one waiting line. A deadline on the exclusive waits, or a narrower reader scope (compile only), would bound it.
- **Two concurrent stubs share `index.html.tmp`** (flagged by: safety, correctness). `atomic_write_at` opens a fixed temp name with `O_TRUNC` and no `O_EXCL`, so one stub can empty the file the other is about to rename into place. A per-writer temp name created with `O_EXCL` closes it.
- **`EXDEV` from overlayfs is not reported as "unsupported"** (flagged by: portability, documentation). The README lists the overlayfs lower-layer case and promises the `atomic directory exchange is unsupported` wording, but `EXDEV` takes the plain `DirectoryExchangeError` path. Either classify it as unsupported or soften the README sentence.
- **The non-blocking flock probe is copied into three test modules** (flagged by: code-quality, test-coverage, standards). `test_locking.py`, `shared/test_frontend_dist.py` and `test_stub_gated_tasks_hold_the_exchange_lock.py` each carry a slightly different copy; `tests/support/` is the natural home.

### Tradeoff Analysis

- **Portability vs safety**: portability would like a non-atomic opt-in so contributors on Docker Desktop bind mounts, WSL2 `/mnt/<drive>` or NFS can still finish a bare `mise run`; safety values that the build now fails closed instead of racing. Recommendation: keep failing closed, but say plainly in the README that those environments cannot run the default task, so the lock-in is a recorded decision.
- **Simplicity vs resilience in locking**: a deadline on the exclusive wait adds polling and a timeout to pick; leaving it unbounded keeps the lock code trivial. Since the stall needs two concurrent runs, a documented "the wait has no upper bound" may be enough for now.

### Strengths

- ✅ The exchange is a single `renameat2(RENAME_EXCHANGE)` / `renamex_np(RENAME_SWAP)` call behind a platform-neutral `DirectoryExchange`, so no reader can see `dist/` missing or holding parts of two builds. `Unavailable` is a value, so a missing C library is reported only when an exchange runs.
- ✅ Dependencies point the right way: `publish` takes a `build_into(Path)` callable, so the model never knows about npm or Vite, and the exchange, mkdir and lock acquisition are injected.
- ✅ Lock order is always publish then exchange, compiles take only the shared side, and nothing under the shared lock triggers a publish. No deadlock is possible, and every flock is released when its holder dies.
- ✅ Every failure path (a failed build, Ctrl-C, a refused lock or mkdir, a failed or unsupported exchange) discards only `dist.swap/` and leaves `dist/` and its stamp as they were. A `dist/` the publish created is removed only while still empty, so a stub placeholder written meanwhile survives.
- ✅ `ensure_placeholder` checks and writes through one directory handle, so a stub racing an exchange writes into the swapped-out tree, never over the new `index.html`.
- ✅ The stamp travels into `dist/` with the build it marks, dated to the build's start, so mise's freshness judgement stays correct and is covered by real-mise integration tests.
- ✅ The exchange tests run the real syscall on both CI platforms with no skip, and assert a single call with `(dist.swap, dist)`, which a two-rename swap would fail. A sampling reader thread checks the one-whole-build guarantee directly. Concurrency tests use `Event` handshakes rather than sleeps.
- ✅ `test_stub_gated_tasks_hold_the_exchange_lock` derives the gated set from `mise.toml`, so a new stub-gated task that skips the lock fails CI.
- ✅ `dist.swap/` is ignored everywhere `dist/` is, and each place is pinned by a test. The README's new exchange section and prerequisites are specific and match the code.
- ✅ The new production modules carry no explanatory comments; intent lives in names such as `publish`, `ensure_placeholder`, `held_for_compiling` and `_discard_staged_output`.

### General Findings

- 🔵 **Portability**: Platform-specific build behaviour is now a hard prerequisite. The build system moves from "any POSIX filesystem" to "macOS 10.12+ on APFS/HFS+, or Linux with glibc 2.28+ / musl 1.2.6+ on a local filesystem", plus `flock`. Today's CI and release runners are unaffected; check `build:frontend` first if a containerised lane, a self-hosted runner on network storage, or a devcontainer workflow is added.
- 🔵 **Code Quality**: Two test modules are named `test_frontend_dist.py` with different subjects (`tests/unit/tasks/` guards the gitignore/Biome/mise config; `tests/unit/tasks/shared/` tests the model). Renaming the older one, e.g. `test_built_spa_stays_untracked.py`, would stop them being confused.

### Additional Findings

- 🔵 `tasks/shared/frontend_dist.py:76` — No escape hatch for contributors on filesystems without the atomic exchange (portability)
- 🔵 `tasks/shared/directory_exchange.py:56` — Unsupported-exchange error names neither the paths nor the prerequisites to check (portability)
- 🔵 `tasks/shared/frontend_dist.py:122` — Preparatory discard of `dist.swap/` swallows every error (code-quality)
- 🔵 `tests/unit/tasks/conftest.py:34` — Autouse fixture's isolation depends on callers using the module attribute (code-quality)
- 🔵 `tests/unit/tasks/test_frontend_dist.py:56` — Two hand-maintained lists of stub-gated tasks (code-quality)
- 🔵 `tests/unit/tasks/test_stub_gated_tasks_hold_the_exchange_lock.py:29` — Third copy of the flock probe (code-quality)
- 🔵 `tasks/shared/frontend_dist.py:136` — `_remove_if_empty`'s re-raise and ENOENT branches are untested (test-coverage)
- 🔵 `tasks/shared/frontend_dist.py:99` — Exchanged files carry mtimes older than their publication, which can mislead cargo freshness for a concurrent unlocked release build (correctness, low confidence)
- 🔵 `tasks/shared/locking.py:159` — Blocking flock waits have no upper bound (safety; see cross-cutting theme)
- 🔵 `tests/unit/tasks/shared/test_frontend_dist.py:296` — Line exceeds the 80-column limit (standards)
- 🔵 `tasks/README.md:222` — Not every exchange the platform cannot do gives the documented "unsupported" message (documentation; see cross-cutting theme)
- 🔵 `tasks/shared/directory_exchange.py:37` — `ExchangeCall | Unavailable` union forces a type check in `__call__` (code-quality)
- 🔵 `tests/unit/tasks/test_frontend_dist.py:86` — Hand-rolled JSONC comment stripper is untested parsing logic inside a test (code-quality)
- 🔵 `tasks/build.py:277` — Seven call sites hand-wrap their command in `held_for_compiling()` (code-quality)
- 🔵 `tasks/shared/locking.py:146` — The no-fcntl branch of the blocking flock holds is untested (test-coverage)
- 🔵 `tests/support/c_library_doubles.py:6` — Test double raises `KeyError` at import on any platform other than Darwin or Linux (portability)
- 🔵 `tasks/README.md:1225` — Elliptical "where `flock` is" reads as the opposite of what is meant (documentation)
- 🔵 `cli/visualiser/frontend/biome.jsonc:16` — The `dist.swap` ignore comment describes only its state after the swap (documentation)
- 🔵 `tasks/shared/directory_exchange.py:11` — Sibling flag constants use different literal notations (standards)
- 🔵 `tasks/shared/frontend_dist.py:32` — Swap-directory naming rule defined in two places (standards; see cross-cutting theme)
- 🔵 `tasks/shared/paths.py:31` — `BUILD_LOCKS_DIR` is named for its contents, not its location (standards)

---
*Review generated by /review-pr*

## Inline Comments

### `tests/unit/tasks/test_stub_gated_tasks_hold_the_exchange_lock.py:96` — Exit is suppressed, so the restructured exit-code checks are never asserted
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

🔵 **Test Coverage**

This PR moves each stub-gated task's `context.run` inside `held_for_compiling()` and checks `result.exited` after the block. This test runs a non-zero outcome through every task but wraps the call in `contextlib.suppress(Exit, UnexpectedExit)`, so it never checks that a non-zero exit still fails the task. For `lint:cli:check` nothing else checks it either: `tests/unit/tasks/test_lint.py` has a non-zero → `Exit` test for `lint_server.check` but not for `lint_cli.check`.

**Impact**: If the `if result.exited != 0: raise Exit(...)` in `tasks/lint/cli.py` were lost or mis-indented during this restructure, clippy findings would pass CI silently, and no test would fail.

**Suggestion**: For the `_exiting_non_zero` case, assert `pytest.raises(Exit)` for the tasks that judge exit codes (`lint:cli:check`, `lint:server:check`, `pup:check`, and the lane runners), and keep the suppression only for the `fix` tasks. Alternatively, add a `test_a_clippy_finding_fails_the_check` alongside `TestWorkspaceClippyTask`.

---

### `tasks/shared/frontend_dist.py:83-89` — Staged tree is published without checking it holds a build
**Severity**: minor | **Confidence**: medium | **Lens**: safety

🔵 **Safety**

`publish` swaps whatever `dist.swap/` holds into `dist/` as soon as `build_into` exits 0. It never checks that a non-empty `index.html` actually landed there. Vite's output only reaches `dist.swap/` because `--outDir` is appended to the last command of `package.json`'s `"build": "tsc -b && vite build"` script. If that script ever gains a trailing step, Vite falls back to writing into `dist/` directly, and the exchange then publishes a tree holding only `.build-complete`.

**Impact**: The live `dist/` would carry a fresh stamp but no build, so mise treats `build:frontend` as up to date. A later stub then writes the lint placeholder into `dist/`, and a local `build:server:release` that skips the 'fresh' frontend build could embed the placeholder rather than failing.

**Suggestion**: Before taking the exchange lock, fail closed if `self.swap / "index.html"` is missing or empty. Raise a clear error so the outer handler discards the staged output and leaves `dist/` untouched.

---

### `tasks/shared/files.py:20-30` — Fixed temp name lets concurrent stubs collide on `index.html.tmp` (safety, correctness)
**Severity**: minor | **Confidence**: medium | **Lens**: safety, correctness

🔵 **Safety / Correctness**

`atomic_write_at` always stages through `f"{name}.tmp"`, opened with `O_TRUNC` and without `O_EXCL`. Two `build:frontend:stub` runs from concurrent `mise run`s that both find no `index.html` share one inode. If stub B opens the temp file after A has written it but before A's `os.replace`, B's `O_TRUNC` empties the file that A then publishes as `index.html`. B's own `os.replace` then fails with `FileNotFoundError`, and its cleanup unlinks a name it no longer owns before re-raising. The fixed name is inherited from the old `atomic_write_text` stub, but this PR rewrites the writer specifically to make concurrent runs safe.

**Impact**: A reader can briefly see an empty `index.html`, and one of the concurrent stub tasks fails spuriously, for example after a fresh clone or a cold measurement.

**Suggestion**: Give each writer its own temp name, created exclusively, e.g. `f"{name}.{os.getpid()}.{uuid.uuid4().hex}.tmp"` opened with `O_CREAT | O_EXCL | O_WRONLY`. Keep the same `dir_fd`-relative replace and cleanup, so cleanup only ever unlinks its own temp file.

---

### `tasks/shared/frontend_dist.py:85-88` — Exclusive exchange lock waits with no limit while readers hold the lock for their whole command
**Severity**: minor | **Confidence**: medium | **Lens**: architecture (also raised by safety at `tasks/shared/locking.py:159`)

🔵 **Architecture / Safety**

`publish` takes the exchange lock exclusively with a blocking `flock` and no deadline, after printing one waiting line. Readers hold the shared side for their entire invoke command, not just the compile. That includes `test:integration:tracker-contract` (a nextest suite against a live remote tracker) and the whole `test:integration:pup` pytest lane. flock gives the waiting writer no priority, so a stream of compiles from overlapping runs can keep pushing the exchange back. The README covers the delay and the lack of priority, but it does not say the wait has no upper limit.

**Impact**: A slow or hung reader in a concurrent `mise run`, such as a network-bound contract run, can stall `build:frontend` indefinitely after a single log line. Nothing in the failure mode tells the user to cancel the other run.

**Suggestion**: Bound the wait. Add an optional deadline to `held_exclusive_flock`, for example by polling with `LOCK_NB` until the deadline passes, then raise an error that names the lock file, so the publish fails closed with `dist/` untouched. Alternatively, narrow the readers' lock scope to their compile step, e.g. `cargo nextest run --no-run` under the lock and then run the tests unlocked. At minimum, say in the README that the wait has no upper bound.

---

### `tasks/shared/frontend_dist.py:96-103` — Staged output is discarded twice on a failed exchange
**Severity**: minor | **Confidence**: high | **Lens**: code-quality

🔵 **Code Quality**

`_exchange_into_live` calls `self._discard_staged_output()` in its `except BaseException`. It then re-raises into `publish`, whose own `except BaseException` calls `_discard_staged_output()` again. So `dist.swap/` is discarded twice on every failed exchange, and the cleanup responsibility is split across two methods.

**Impact**: A reader has to trace both handlers to work out who owns cleanup, and a future change to one handler can easily leave the other out of step.

**Suggestion**: Let `publish` be the single owner of discarding the staged output. Narrow `_exchange_into_live`'s handler to the one thing only it knows, which is removing a `dist/` it created (`if created_live: _remove_if_empty(self.live)`).

---

### `tasks/shared/paths.py:27-29` — Swap directory path is derived in two places (code-quality, architecture, standards)
**Severity**: minor | **Confidence**: high | **Lens**: code-quality, architecture, standards

🔵 **Code Quality / Architecture / Standards**

`FRONTEND_DIST_SWAP_DIR` derives `dist.swap` with `with_name(f"{name}.swap")`, and `FrontendDist.swap` (`frontend_dist.py:32-34`) re-derives it the same way from `live`. `of_checkout` passes `live` and both locks from `paths` but ignores `FRONTEND_DIST_SWAP_DIR`. The cold-state deletions use the `paths` constant, while the publish uses the model's property. Only a pin test keeps the two in agreement.

**Impact**: Renaming the swap convention needs two coordinated edits. If only one changes, the cold-state cleanup stops deleting the directory the publish actually writes to, and the pin test is the only safety net. Every other checkout path has one home.

**Suggestion**: Keep one definition. Either make `swap` a field of `FrontendDist` that `of_checkout` fills from `paths.FRONTEND_DIST_SWAP_DIR`, or drop the `paths` constant and have `COLD_DELETIONS` read `FrontendDist.of_checkout().swap`, removing the pin test that exists only to keep the copies in sync.

---

### `tasks/README.md:190-191` — "mise rightly skips" after a failed run contradicts the tested rerun behaviour
**Severity**: minor | **Confidence**: medium | **Lens**: documentation

🔵 **Documentation**

The sentence says a failed run leaves the earlier build's stamp "and mise rightly skips until a source changes". But a run that failed was normally started by a source newer than that stamp, and that source is still newer, so mise reruns next time. `test_a_change_whose_build_failed_is_built_again` and `test_a_change_whose_exchange_failed_is_built_again` assert exactly that, and the PR description says the same: "a failure never leaves a new stamp in dist/, so mise reruns the build". As written, the sentence suggests a failed build is skipped on the next run.

**Impact**: A contributor checking freshness behaviour could conclude that a failed frontend build needs `--force`, or think the README and the integration tests disagree.

**Suggestion**: Say what actually happens, e.g. "so a failed run leaves the live stamp of a whole earlier build; the source change that started it is still newer than that stamp, so the next run rebuilds."

---

### `tasks/shared/directory_exchange.py:9` — EXDEV from an overlayfs lower layer is not reported as unsupported
**Severity**: suggestion | **Confidence**: medium | **Lens**: portability (also raised by documentation at `tasks/README.md:222`)

🔵 **Portability / Documentation**

The README lists "a `dist/` inherited from a lower overlayfs layer (the exchange fails with `EXDEV`)" as a ruled-out environment, and says "an exchange the platform cannot do fails with `atomic directory exchange is unsupported`". However, `_UNSUPPORTED_ERRNOS` holds only EINVAL/ENOTSUP/ENOSYS, so EXDEV takes the generic `DirectoryExchangeError` path and is not described as missing support. `swap` is always a sibling of `live`, so EXDEV here can only mean the filesystem or mount layout cannot exchange the two.

**Impact**: In the most likely container scenario, such as a CI or devcontainer image built with `dist/` present, the failure does not carry the wording the README tells contributors to look for.

**Suggestion**: Treat EXDEV as unsupported, ideally with a reason that mentions overlay or mount boundaries. Alternatively, soften the README sentence so it matches the message EXDEV actually produces.

---

### `tasks/README.md:247-250` — A direct `npm run build`, as the frontend README recommends, still empties dist/ in place
**Severity**: minor | **Confidence**: medium | **Lens**: documentation

🔵 **Documentation**

The list of what the lock does not reach covers readers outside `tasks/` but no writers. `cli/visualiser/frontend/README.md` ("Building") still tells developers to run `npm run build`. That makes Vite empty and rewrite `dist/` in place, outside the exchange and both locks, so for its duration it brings back the missing-`index.html` window this PR removes.

**Impact**: A frontend developer following the frontend README loses the "dist/ always holds one whole build" guarantee, and nothing in the docs tells them.

**Suggestion**: Add a bullet here for a direct `npm run build` writing `dist/` in place, and change the frontend README's "Building" section to point to `mise run build:frontend`, or at least note that a plain `npm run build` bypasses the atomic swap.

---

### `tests/unit/tasks/shared/test_frontend_dist.py:124-134` — Flock-probe helpers are duplicated across three test files (test-coverage, standards, code-quality)
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage, standards, code-quality

🔵 **Test Coverage / Standards / Code Quality**

The non-blocking flock probe is written three times with small differences: `_try_flock` here, `_try_flock`/`_exclusive_granted`/`_shared_granted` in `test_locking.py`, and `_exclusive_granted` in `test_stub_gated_tasks_hold_the_exchange_lock.py`. Some copies create the lock file and its parent and some do not. `HANDSHAKE_TIMEOUT` and the `UNSUPPORTED` phrase are duplicated the same way. This PR already makes `tests/support/` the home for shared doubles.

**Impact**: If the lock mechanics change, three copies must change in step, and the create-or-not difference is exactly the kind of drift that makes one suite pass where another would fail.

**Suggestion**: Extract one `exclusive_granted(lock)` / `shared_granted(lock)` pair, creating the parent and the file, into e.g. `tests/support/flock_probes.py`, and import it from all three test files.

---

## Per-Lens Results

### Architecture

**Summary**: The architecture holds up well. Domain-named modules each do one job: a platform-neutral `DirectoryExchange`, a `FrontendDist` model that owns the dist directory's lifecycle (placeholder, reader lock, publish), and general-purpose shared and exclusive flock helpers in `locking.py`. The build tool stays out of the model because callers pass in a `build_into` callable. A test derived from mise.toml keeps the lock-holding call sites in step with the stub-gated task set. The main gap is resilience: the exclusive exchange lock waits with no limit while readers hold it for their whole command, and that includes a live-network contract suite. A smaller issue is that the swap-directory naming rule is defined in two places.

**Strengths**:
- Dependencies point the right way: `publish` takes a `build_into(Path)` callable; the exchange, mkdir and lock acquisition are injected.
- `DirectoryExchange` is a small generic abstraction; `Unavailable` is a value, so a missing C library is reported only when an exchange runs.
- `test_stub_gated_tasks_hold_the_exchange_lock` derives the stub-gated set from mise.toml's `depends`.
- Lock ordering cannot deadlock; every flock is released when its holder dies; a killed publish leaves only a `dist.swap/` the next publish discards.
- Quality-attribute trade-offs are stated explicitly in tasks/README.md; the fallback is deliberately asymmetric.

**Comments**:
- `tasks/shared/frontend_dist.py:85-88` (RIGHT) — minor / medium — Exclusive exchange lock waits with no limit while readers hold the lock for their whole command. (Body as in Inline Comments.)
- `tasks/shared/paths.py:27-29` (RIGHT) — suggestion / high — Swap-directory naming rule is derived independently in paths.py and FrontendDist.swap. (Merged into the inline comment above.)

**General Findings**: none.

### Code Quality

**Summary**: The PR adds a cohesive domain model. `FrontendDist` names the live, swap and lock concepts. `DirectoryExchange` sorts its failures into clear categories. The lock helpers take their collaborators as parameters, and the invoke tasks that use them are one-line call sites. The concerns are small and local: one cleanup step runs twice on the failure path, two places derive the swap path, the preparatory discard swallows errors, and the tests repeat the same lock probes and lists of stub-gated tasks. A module-level singleton is redirected in tests only because callers reach it through the module attribute.

**Strengths**:
- `DirectoryExchange` separates "the platform cannot do this" from other failures.
- `held_shared_flock` / `held_exclusive_flock` are intention-revealing entry points over a private `_Mode` enum; `on_wait` keeps waiting visible.
- Awkward collaborators are injected as defaulted keyword parameters.
- `FrontendDist` gathers logic previously scattered through `build.py`.
- Stub-gated tasks wrap only the `context.run` call, keeping lock scope minimal.

**Comments**:
- `tasks/shared/frontend_dist.py:96-103` — minor / high — Staged output is discarded twice on a failed exchange.
- `tasks/shared/frontend_dist.py:122-123` — minor / medium — Preparatory discard of `dist.swap/` swallows every error. Split into a `_clear_staging()` that tolerates only `FileNotFoundError` before the build, keeping `ignore_errors=True` for post-failure cleanup.
- `tasks/shared/paths.py:27-29` — minor / high — Swap directory path is derived in two places.
- `tests/unit/tasks/conftest.py:34-43` — minor / medium — Autouse fixture's isolation depends on callers using `frontend_dist.FRONTEND_DIST` via the module attribute; a `from ... import FRONTEND_DIST` would silently bypass it. Suggest an accessor or a guard test.
- `tasks/shared/directory_exchange.py:37-52` — suggestion / medium — `ExchangeCall | Unavailable` union forces an `isinstance` check in `__call__`; give `Unavailable` a raising `__call__`.
- `tests/unit/tasks/test_stub_gated_tasks_hold_the_exchange_lock.py:29-38` — minor / high — The same flock probe is copied into three test modules.
- `tests/unit/tasks/test_frontend_dist.py:56` — minor / medium — `_NEEDS_DIST_STUB` and `_STUB_GATED_TASKS` are two hand-maintained lists of the same seven tasks.
- `tests/unit/tasks/test_frontend_dist.py:86-108` — suggestion / medium — Hand-rolled JSONC comment stripper is untested parsing logic inside a test.
- `tasks/build.py:277-281` — suggestion / low — Seven call sites hand-wrap their command in `held_for_compiling()`; consider a decorator.

**General Findings**:
- suggestion — Two test modules named `test_frontend_dist.py` with different subjects.

### Test Coverage

**Summary**: Test coverage is unusually thorough and proportionate to the risk. The atomic exchange runs for real, with no skips, on both CI platforms. Inode and single-call assertions tell a true exchange apart from a two-rename swap. A sampling reader checks that dist/ always holds one whole build. Every lock interaction is driven by real flocks with Event-based handshakes, and a real-mise integration lane covers stamp freshness across failed builds and failed exchanges. The gaps left are small: an Exit path the restructure touched is suppressed rather than asserted, two cleanup and unsupported-platform branches have no test, and flock-probe helpers are duplicated across three test files.

**Strengths**:
- Real renameat2/renamex_np with no skip; inode swap and single-call assertions.
- Sampling reader thread across a publish tests the core guarantee directly.
- Event handshakes and `HANDSHAKE_TIMEOUT` rather than sleep-based ordering.
- Stub-gated set derived from mise.toml; lock-holding test parametrised over success, non-zero and `UnexpectedExit`.
- Broad failure-path coverage, each asserting `dist/` unchanged including the stamp's mtime.
- Rewritten regression test for the changed stamp semantics plus real-mise integration tests.
- `atomic_write_at` tests cover the directory-handle property and cleanup.

**Comments**:
- `tests/unit/tasks/test_stub_gated_tasks_hold_the_exchange_lock.py:96` — minor / high — Exit is suppressed, so the restructured exit-code checks are never asserted.
- `tasks/shared/frontend_dist.py:136-141` — minor / medium — `_remove_if_empty`'s re-raise and ENOENT branches are untested; a cleanup failure could hide the original `DirectoryExchangeError`.
- `tasks/shared/locking.py:146-151` — suggestion / medium — The no-fcntl branch of `_held_flock` is untested; `held_for_compiling`'s fallback depends on it.
- `tests/unit/tasks/shared/test_frontend_dist.py:124-134` — suggestion / high — Flock-probe helpers are duplicated across three test files.

**General Findings**: none.

### Correctness

**Summary**: The publish/exchange model holds up. The lock order is always publish then exchange, and compiles take only the shared exchange lock, so there is no deadlock. Every failure path discards the staged tree and leaves dist/ as it was. The stamp moves into dist/ with the build it marks. Two subtle issues remain: exchanged files carry mtimes older than their appearance in dist/, which can mislead cargo's mtime-based freshness for a concurrent unlocked release build; and `atomic_write_at` uses a fixed temp-file name, so two concurrent stubs can collide.

**Strengths**:
- Single-call exchange with correct flag and `AT_FDCWD` constants for each platform.
- `ensure_placeholder` checks and writes through one directory handle.
- Consistent lock order; Vite runs outside the exchange lock; no lock cycle constructible.
- Failed-exchange cleanup treats ENOTEMPTY, EEXIST and ENOENT as "leave it in place".
- The stamp reaches dist/ only through the exchange, dated to the build start.
- `held_for_compiling` catches `UnsupportedFlockError` only around taking the lock, not around the yield.

**Comments**:
- `tasks/shared/frontend_dist.py:99` — minor / low — Exchanged files carry mtimes older than their publication. A release build outside the lock (`build:server:release` / `build:server:cross-compile` in a concurrent run) that fingerprints between Vite finishing and the exchange can later be judged fresh and keep a stale or placeholder frontend. Suggest `os.utime(self.live)` right after the exchange.
- `tasks/shared/files.py:20-30` — minor / medium — Fixed temp-file name lets two concurrent stubs collide on `index.html.tmp`.

**General Findings**: none.

### Portability

**Summary**: The frontend build now depends on a platform-specific atomic directory exchange (renameat2/RENAME_EXCHANGE on Linux, renamex_np/RENAME_SWAP on macOS) through ctypes, and on flock on a local filesystem. The coupling is wrapped behind an injectable seam and documented clearly. Every CI and release runner supports both calls, and the glibc 2.28 floor matches what Node 22 already needs. The remaining concerns are about contributor environments: no fallback for the ruled-out filesystems, so `mise run` can no longer pass there, and some unsupported cases produce errors that do not point to the cause.

**Strengths**:
- All platform-specific code sits in `directory_exchange.py` behind `DirectoryExchange`; loader and call are injectable.
- Missing support is detected at run time with a consistent message; other errnos stay distinct.
- Prerequisites and ruled-out environments are written down in "System prerequisites".
- The glibc 2.28 floor narrows nothing in practice given Node 22.
- Real-syscall tests on both CI platforms with no skip.
- `held_for_compiling` falls back to unlocked compiles with a warning.

**Comments**:
- `tasks/shared/frontend_dist.py:76` — minor / medium — No escape hatch for contributors on filesystems without the atomic exchange; suggest an explicit opt-in non-atomic mode, or a README statement that those environments cannot run the default task.
- `tasks/shared/directory_exchange.py:56-59` — minor / medium — Unsupported-exchange error names neither the paths nor the prerequisites to check.
- `tasks/shared/directory_exchange.py:9` — suggestion / medium — EXDEV from an overlayfs lower layer is not reported as unsupported.
- `tests/support/c_library_doubles.py:6-9` — suggestion / high — Test double raises `KeyError` at import on any platform other than Darwin or Linux; derive the name from `DirectoryExchange.of_this_platform().function_name`.

**General Findings**:
- suggestion — Platform-specific build behaviour is now a hard prerequisite of the task system; treat it as a recorded lock-in decision.

### Safety

**Summary**: A clear safety improvement. Vite builds into a staged sibling directory, swapped into `dist/` in one atomic exchange, so readers never see a missing `index.html`. Every failure path leaves `dist/` as it was and fails closed instead of racing. The issues left are small hardening gaps: nothing checks the staged tree before it goes live, the placeholder writer uses a fixed temp-file name, and the lock waits have no upper bound.

**Strengths**:
- `publish` catches `BaseException` and discards only `dist.swap/`.
- Cleanup removes only a `dist/` the publish created, and only while empty.
- Fails safe in the right direction: publishes refuse, compiles degrade with a warning.
- Deletion is limited to one derived path; `rmtree` does not follow a symlink there.
- The previous build stays in `dist.swap/` until the next publish, allowing manual recovery.
- `ensure_placeholder` races safely through one directory handle.
- Waiting lines name the lock file.
- No self-deadlock: nothing holding the shared lock invokes `build:frontend` or `mise`.

**Comments**:
- `tasks/shared/frontend_dist.py:83-89` — minor / medium — Staged tree is published without checking it holds a build.
- `tasks/shared/files.py:20-30` — minor / medium — Fixed temp name lets concurrent stubs truncate the published `index.html`.
- `tasks/shared/locking.py:159-161` — suggestion / low — Blocking flock waits have no upper bound; consider a deadline on the exclusive waits only.

**General Findings**: none.

### Documentation

**Summary**: The documentation is thorough and mostly accurate. The new "The frontend build's exchange" section covers both locks, their waiting lines, the trade-off and the readers the lock cannot reach. Prerequisites are specific, and every place that names `dist/` was updated together. The remaining issues are small accuracy gaps: one freshness sentence suggests a failed build is skipped, the promised "unsupported" message is not what the overlayfs case produces, one clause is elliptical, and the frontend README's direct `npm run build` still bypasses the guarantee without saying so.

**Strengths**:
- The new exchange subsection matches `frontend_dist.py` closely.
- "System prerequisites" names exact C library versions and ruled-out environments.
- Freshness documentation updated alongside the behaviour change.
- Every list of build output was updated together.
- The `locking.py` module docstring separates `workspace_lock` from the waiting helpers.
- mise task descriptions describe the swap.

**Comments**:
- `tasks/README.md:190-191` — minor / medium — "mise rightly skips" after a failed run contradicts the tested rerun behaviour.
- `tasks/README.md:222-223` — minor / medium — Not every exchange the platform cannot do gives the documented "unsupported" message (EXDEV).
- `tasks/README.md:1225-1227` — suggestion / high — Elliptical "where `flock` is" reads as "where flock is present"; repeat "missing".
- `tasks/README.md:247-250` — minor / medium — A direct `npm run build`, as the frontend README recommends, still empties dist/ in place.
- `cli/visualiser/frontend/biome.jsonc:16` — suggestion / medium — The `dist.swap` ignore comment describes only its post-swap state; use e.g. `// build:frontend's staging dir, swapped with dist/`.

**General Findings**: none.

### Standards

**Summary**: The PR follows the build system's conventions closely: path constants in `paths.py`, new modules under `tasks/shared/` with mirrored tests, behaviour-describing test names, and a freshness test that copies `test_mise_freshness.py`'s structure. Almost no comments in production code, and every `dist/` ignore now covers `dist.swap/`, each pinned by a test. Findings are minor: one 82-column line, a few naming and notation inconsistencies, and the swap-directory rule in two places.

**Strengths**:
- `dist.swap/` added everywhere `dist/` is ignored, each pinned by a test.
- New path constants live in `paths.py`; `locations.py` uses them.
- The freshness test mirrors `test_mise_freshness.py`.
- No explanatory comments in the new production modules.
- `# noqa: BLE001` and the section divider follow existing precedent.
- The stub-gated test uses the repo's coherence-guard pattern.

**Comments**:
- `tests/unit/tasks/shared/test_frontend_dist.py:296` — minor / high — Line exceeds the 80-column limit (82); passes only because ruff's E501 skips single-word lines.
- `tasks/shared/directory_exchange.py:11-12` — suggestion / medium — `_RENAME_EXCHANGE = 2` and `_RENAME_SWAP = 0x2` use different notations.
- `tasks/shared/frontend_dist.py:32-34` — suggestion / medium — Swap-directory naming rule defined in two places.
- `tasks/shared/paths.py:31` — suggestion / low — `BUILD_LOCKS_DIR` is named for its contents, not its location (`.accelerator/tmp/build`).
- `tests/unit/tasks/shared/test_frontend_dist.py:124-134` — minor / medium — Flock probe and test constants copied across three test files despite the new `tests/support/` home.

**General Findings**: none.

---
*Review generated by /accelerator:review-pr*
