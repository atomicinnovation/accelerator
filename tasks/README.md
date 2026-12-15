# Task tree

The repo's dev tasks are declared in `mise.toml` (run them with
`mise run <task>`) and implemented as [invoke](https://www.pyinvoke.org/) tasks
in this package. `mise tasks` lists every leaf with its description; this file
documents the *shape* of the tree so it only has to be learned once, and
carries the checklists for registering a dispatched sub-binary and a library
crate.

## Per-component checks

Each component has a `<component>:check` roll-up that folds that component's
format + lint (+ type-check where applicable):

| Component      | Roll-up              | Folds                                                                                                           |
|----------------|----------------------|-----------------------------------------------------------------------------------------------------------------|
| Frontend       | `frontend:check`     | format + lint + types (Biome, tsc)                                                                              |
| Rust server    | `server:check`       | format + lint (rustfmt, clippy)                                                                                 |
| Rust cli       | `cli:check`          | format + lint (rustfmt, workspace-wide clippy)                                                                  |
| Python tooling | `build-system:check` | format + lint + types (ruff, pyrefly), plus workflow lint, the dispatch-coherence guard and the `uv.lock` check |
| Shell          | `scripts:check`      | format + lint (shfmt, ShellCheck + bashisms)                                                                    |

`build-system` is the repo-root Python automation toolchain (this `tasks/`
package + its tests) — unrelated to the `build:*` artifact namespace. Its task
descriptions name Python/ruff/pyrefly so `mise tasks | grep -i python` finds it.

`cli:check` runs **one workspace-wide** `cargo clippy --workspace` pass that
covers every member declared in `cli/Cargo.toml` `[workspace].members`, so new
members join enforcement with no per-member wiring. `format:cli:*` and
`lint:cli:*` each depend on `deps:install:rust-components` — mise's `[tools]`
rust `components` field is silently skipped for an already-present toolchain, so
rustfmt/clippy are provisioned explicitly. `lint:cli:fix` applies only clippy's
machine-rewritable subset (lints such as `unwrap_used` cannot be auto-fixed), so
`cli:check` must still be run for the remainder. It also folds seven Python
guards over the same tree — `lint:vendor-shims:check`,
`lint:store-duplication:check`, `lint:claude-coupling:check`,
`lint:vcs-settings:check`, `lint:config-test-support:check`,
`lint:crate-dependencies:check` and `lint:corpus-identity:check`. All seven
are wired into `lint:check` as well:
`cli:check` is what CI runs, but the bare `default` task depends on
`lint:check` and not on `check`, so a `cli:check`-only
guard stays green in a full local run however badly its invariant is broken.
`tests/unit/tasks/test_mise.py` pins both placements. `build-system:check`
carries `lint:dispatch-coherence:check` under the same reasoning: it is a
skills-tree guard rather than a Python one, but `build-system:check` is what CI
runs, and it is wired into `lint:check` as well so a bare `mise run` reaches it
too. Beyond `cli:check`, Rust
enforcement also spans standalone entity tasks wired directly into the top-level
`check` (they sit outside the `cli:` roll-up, mirroring `version:*` /
`github:*`): `deny:check` (cargo-deny supply-chain), `pup:check` (cargo-pup
architecture), `public-api:check` (cargo-public-api surface pin) and
`notices:check` (third-party attribution of the `cli/` closure and the frontend
production tree, paired with `notices:update`). `pup:check`/`public-api:check`
are the build steps that run on the isolated nightly lane — see "The Rust nightly lane" below. `pup.ron` carries one rule per
domain boundary plus `vcs_adapters_library_reads_in_process`, which scopes the
library-backed VCS adapter's imports to a permit list and denies `std::process`
— see "Library-backed VCS dependency pins" below.

## Family aggregates

`format:check`, `lint:check`, and `types:check` run the corresponding family
across every component; `check` runs all of them (this is what CI runs). `fix`
applies `format:fix` + `lint:fix` (mechanical changes only).

## Conventions (learn once)

- A component name **leads** its roll-up (`server:check`, entity-first, like
  `version:*` / `github:*`) but **trails** in the families
  (`format:server:check`).
- `scripts` and `server` have no `types:*` — only `frontend` and `build-system`
  type-check. `lint:scripts:check` nests one level deeper (shellcheck +
  bashisms) because shell has two linters.
- There are `<component>:check` roll-ups but **no** `<component>:fix`. Fix one
  component via `format:<component>:fix` + `lint:<component>:fix`, or run the
  top-level `fix`. Shell has no autofixer, so `scripts` is absent from
  `lint:fix` — run `mise run scripts:check` for remaining shell findings.

The `lint:<language>` task naming requested by work item 0098 is satisfied by
these `<component>:check` roll-ups, and its aggregate `lint` / `format`
acceptance criteria by the family aggregates above.

### Task options

A test lane that takes `--filter` (or any other option) declares it in two
places and forwards it between them:

- Declare the flag in the mise task's `usage`, e.g.
  `flag "--filter <filterset>" help="…"`. mise names the variable after the
  flag's long name (`usage_filter`), not after its value placeholder.
- Forward it with `${usage_filter+--filter="$usage_filter"}`. mise leaves the
  variable unset when the flag is absent, so this set (not non-empty) form
  passes `--filter ''` through to the task, which refuses it, rather than
  silently running everything. Keep the `=`: mise runs `sh`, and macOS's
  bash 3.2 `sh` drops a quoted empty word inside an unquoted `${…+…}`,
  leaving invoke a bare `--filter`. The form survives values holding a space,
  `&` or `'`.
- Declare the option on the invoke task, with a trailing underscore when its
  name is a Python builtin: invoke maps a `filter_` parameter to `--filter`.
  Give it the same help as the mise flag.
- Build the `Selection` through `selection_from(filter_)` in
  `tasks/test/filters.py`, which turns an empty expression into a one-line
  `Exit`. Every lane's tests include a `filter_=""` case.

Once a task's `usage` declares a flag or argument, mise refuses any
undeclared word (exit 1) before running anything, instead of appending it
to `run`, and a task's `depends` never receive the flag. A `usage` holding
only metadata (`about`, `long_about`) or nothing does not count. A roll-up
that has only `depends` and no `run` (`test:unit`, `test:integration`,
`test:integration-without-browser`, `test:e2e`, `test`) therefore ignores extra
arguments silently: `mise run test:unit --filter x` runs the whole roll-up
unfiltered. Each of those roll-ups says so in its description, which `mise
tasks` shows. A mise bump must re-check that `usage_<name>` is still named
after the flag's long name and still unset when the flag is absent.

Which lanes take `--filter`, in which syntax, is in "Running a subset of
tests" below. `test_every_multi_test_leaf_declares_a_filter` in
`tests/unit/tasks/test_mise.py` fails when a new `test:*` leaf has no
`--filter`, until it gets one or joins that test's exempt set.

### Running a subset of tests

Every multi-test `test:*` leaf takes `--filter`, in its own runner's syntax.
`mise run <task> --help` names the syntax and gives an example:

| Task | Syntax | Example |
|---|---|---|
| `test:unit:cli` | nextest filterset | `binary_id(vcs-adapters::classify)` |
| `test:integration:tracker-contract` | nextest filterset, within the contract binary | `test(the_conformance_set_passes_against_a_live_team)` |
| `test:unit:tasks`, `:frontend-licenses`, `:vcs`; `test:integration:tasks`, `:dev`, `:entrypoint`, `:evals`, `:pup`, `:hooks`, `:research`, `:research-exhaustive` | pytest `-k` expression | `filter and not empty` (`test:unit:tasks`); each lane's `--help` names one of its own |
| `test:unit:visualiser`, `test:integration:visualiser` | libtest substring of the test path | `path_normalisation`, `spa_route` |
| `test:unit:frontend` | Vitest `-t` test-name regex | `copyText` |
| `test:unit:design-automation`, `test:integration:design-automation` | node `--test-name-pattern` regex | `judges as the corpus says`, `ping: exits 0` |
| `test:e2e:visualiser`, `:docker`, `:docker:update` | Playwright `--grep` regex over the titles joined by spaces | `kanban renders all seven default columns`, `chip-showcase` |

These take no `--filter`:

- **Guards:** `test:integration:release-guard`, `:deny`, `:fixture-size`,
  `:measure`, `:skill-invocation` and `:conformance`.
- **Single-test lanes:** `test:integration:visualiser-os-watcher` and
  `:arxiv-queue-stress`.
- **Roll-ups:** `test:unit`, `test:integration`,
  `test:integration-without-browser`, `test:e2e` and `test`. A
  filter applies to a leaf only; a roll-up ignores `--filter` and runs
  everything (see "Task options").

A filter that runs no test fails the lane with `--filter '<expression>'
selected no tests`, and an empty `--filter ''` is refused. `test:unit:cli`
finds it in its `cargo nextest list` before building anything. The pytest
lanes and `tracker-contract` read the runner's exit code. The others match
the runner's output text, so a bump of that runner must re-check its lane:

- **libtest:** the `test result:` lines, summed across every binary.
- **Vitest:** the `Tests` summary line, after stripping ANSI colour codes.
- **node:** the top-level TAP points, against the suite files' names, since
  node reports a file with no matching test as a passing point named after
  it.
- **Playwright:** "No tests found".

A filtered `test:unit:cli` builds a shared VCS family whenever a selected
test's binary consumes it, even if that test never reads the family:
`--filter 'test(the_log_is_capped_at_five_entries)'` still builds the
status-log set (2.4–3.2 s on a loaded host). When a broad filter catches a
consumer binary you do not need, `& !binary_id(<binary>)` drops that binary
and, with it, its family's build.

Plain `cargo test` is not a supported way to run the tests `test:unit:cli`
runs (the `cli/` workspace apart from the visualiser): it builds no shared
fixtures and does not give each test its own process as nextest does. The
visualiser lanes run `cargo test` themselves, and are unaffected.

Running a test runner directly is a last resort, for diagnosis. For `cli/`,
`cargo nextest run` directly still passes: with nothing handed over, each
test builds its fixtures privately and logs nothing.

### Waits that guard against a hang

In `tests/unit/tasks`, a wait that only guards against a hang is long, 60 s as
a rule, since a busy runner can be slow to start a process. Where a test checks
that something was ended early, the wait stays shorter than that thing's own
life or limit.

### Task freshness

A task that declares `sources` and `outputs` in `mise.toml` is skipped when
no source changed since its last run and every output is newer than every
source. Outputs take three forms: a glob (`docs:build`, `docs:generate`),
`{ auto = true }` (`deps:install:docs-playwright`), or a single marker file
(`deps:install:docs`, `deps:install:node`, `build:frontend`).

When something other than the task also writes its output directory, the
task declares a marker file that only the real producer writes:
`node_modules/.package-lock.json` for `npm ci`, `dist/.build-complete` for
the Vite build. So a deleted `node_modules`, or a `dist/` holding only
`build:frontend:stub`'s `index.html`, counts as stale. `npm ci` removes
its marker before it runs and writes it only once it succeeds. The
frontend's stamp is written into `dist.swap/` and arrives in `dist/` with
the whole tree in the exchange (see "The frontend build's exchange"
below), so a failed run leaves the live stamp of a whole earlier build.
The source change that started the failed run is still newer than that
stamp, so the next run builds again. `build.frontend` dates its
stamp to when the build started, so a source saved during the build is
newer than the stamp and the next run rebuilds.

No source may match a file its task writes, or the task invalidates itself
on every run. `tests/unit/tasks/test_task_freshness.py` enforces this for
the frontend tasks, and checks that every `sources` pattern matches a file.

`mise run --force <task>` forces a rerun. `deps:install:node` does not see
the Node pin in `mise.toml`, so after a Node bump run
`mise run --force deps:install:node`.

`tests/integration/tasks/test_mise_freshness.py` runs the real mise over
`stamped_build` (`tasks/shared/build_stamp.py`) alone. It checks that an
unchanged task is skipped, and that a saved source, a missing stamp, a
failed build or a source saved mid-build reruns it.
`tests/integration/tasks/test_frontend_dist_freshness.py` runs it over
`build:frontend`'s publish (`FrontendDist.publish`, over a fake Vite
build): an unchanged rerun is skipped, a source saved mid-build reruns
the next one, and a change whose exchange or build step failed is built
again. A mise bump that changes any of this fails the lane.

### The frontend build's exchange

`build:frontend` never writes into `cli/visualiser/frontend/dist/`. It
discards `dist.swap/` beside it, has Vite build into `dist.swap/`
(`npm run build -- --outDir`), writes the stamp there, and then swaps the
two directories in one atomic exchange (`renameat2(RENAME_EXCHANGE)` on
Linux, `renamex_np(RENAME_SWAP)` on macOS, through `ctypes`). `dist/`
therefore always holds one whole build, and `dist.swap/` the one before
it, which the next run discards. On any failure the run discards
`dist.swap/` and leaves `dist/` as it was; an exchange the platform
cannot do fails with `atomic directory exchange is unsupported`. The
model lives in `tasks/shared/frontend_dist.py`.

Two `flock` locks under `.accelerator/tmp/build/` guard it:

- **The exchange lock.** Every stub-gated task (each that depends on
  `build:frontend:stub`) holds it shared for its whole command, since its
  `rust-embed` derive reads `dist/` somewhere inside it. `build:frontend`
  holds it exclusively only from making a missing `dist/` through the
  exchange, so compiles never wait for Vite. When it cannot take the lock
  at once it prints one line, `build:frontend: waiting for stub-gated
  tasks to release …`, naming the lock file.
- **The publish lock.** `build:frontend` holds it from discarding
  `dist.swap/` until the exchange and any cleanup are done, so a second
  `build:frontend` in the same checkout waits for the first, printing
  `build:frontend: another build:frontend in this checkout is publishing
  …`, and then starts from its result. No compile takes it.

The trade-off: the exchange now waits for every stub-gated task already
holding the exchange lock, for as long as its whole command runs,
including time queued on cargo's build-directory lock. `flock` gives the
waiting exchange no priority over compiles that start meanwhile. The
waiting line makes the delay visible in the run's output.

The wait has no upper bound, so a hung reader in a concurrent `mise run`
(a contract suite stuck on the live tracker, say) stalls `build:frontend`
until that reader ends. A deadline would not help: a healthy reader can
hold the lock for minutes, so any deadline short enough to end a hang
would also fail a slow but healthy run. The waiting line says the wait
is unbounded; stopping the other `mise run` in the checkout ends it.

The locks do not reach every reader or writer of `dist/`:

- readers outside `tasks/`: a direct `cargo` build, rust-analyzer, or the
  dev-frontend server and its browser;
- a direct `npm run build` in `cli/visualiser/frontend/`, which has Vite
  empty `dist/` and rewrite it in place, outside the exchange and both
  locks, so for as long as it runs `dist/` may hold no `index.html`;
- across concurrent `mise run`s, the tasks that depend on
  `build:frontend` directly (`build:server:release`,
  `build:cli:cross-compile`, `test:unit:visualiser` and the e2e
  lanes, which serve `dist/` for the whole suite). Inside one run they
  start only after the exchange, but an exchange from a second,
  concurrent run can land while they read.

### Surviving thin shell

The shell surface is two thin-wrapper files, enumerated in
`SURVIVING_SHELL_SOURCES` (`tasks/shared/sources.py`):

- `bin/accelerator` — the launcher bootstrap every skill invokes.
- `hooks/launcher-link-refresh.sh` — the SessionStart hook wrapper.

Both stay **bash-3.2-safe** (ADR-0049): macOS ships bash 3.2, so bash-4
constructs are banned. The Python bashisms task (`tasks/lint/scripts.py`) plus
shfmt and ShellCheck guard exactly these two, all fed from
`SURVIVING_SHELL_SOURCES` — the authoritative single source, which this section
documents rather than co-defines. Both files are tracked-executable (`0755`):
Claude Code invokes them as bare commands. `scripts:check` runs the three
guards in CI as a step of the `check-build-system` job.

### Library-backed VCS dependency pins

`cli/vcs-adapters` reads git through `gix` and jj through `jj-lib` in-process.
Those two pins are **not independent**, and neither is bumped alone.

**The coupling is six-way**: `jj-lib` (exact, `=0.43.0`), `gix`
(tilde, `~0.85.0`), `prost` and `pollster` (jj-lib's own, adopted as direct
edges), the Rust toolchain, and `mise.toml`'s `jj` CLI pin. The CLI
writes the repository format the library reads, so a skew between them surfaces
as an apparently wrong detection answer rather than as a version mismatch;
`jj-lib`'s MSRV moved 1.85 → 1.88 → 1.89 across eight releases, so a bump drags
the toolchain too. The asymmetry is deliberate: `jj-lib` is exact because the
design leans on its declared-unstable loader internals, while `gix` takes a
tilde so a RustSec fix is a lock update rather than a pin edit. `gix` also sets
`default-features = false`, which is what keeps `gix-credentials` — whose
helpers spawn `git credential-*` programs — out of a module that exists to avoid
spawning. Widening that feature list is how a consumer adds a capability.

`prost` and `pollster` are the newest two, and they are **jj-lib's, not ours**.
They exist so the jj working-copy commit id can be read without constructing a
settings value: `prost` decodes `jj_lib::protos::local_working_copy::Checkout` (a
public module, so this is API rather than a private wire format) and `pollster`
drives the `OpStore` trait's async reads, which jj-lib itself drives with
pollster. Both were already in the lock through jj-lib, so adopting them added
two edges and no packages. They are pinned to the majors jj-lib requires, because
the decoded type comes *from* jj-lib — a major mismatch would put two `prost`
graphs in the lock and the generated code would stop matching the decoder. Move
them when `jj-lib` moves, never on their own.

Two committed checks hold this together:
`tests/unit/tasks/test_vcs_pin_lockstep.py` (the declarations agree and keep
their inline rationale) and `tests/integration/deny/test_vcs_library_graph.py`
(versions, single gix graph, a single `prost`/`pollster` version each, the
enabled feature set, no TLS in the subtree on any of deny.toml's five targets,
MSRV, and a build-script/proc-macro snapshot).
That the *binary* building fixtures matches the pin is asserted by the fixture
harness, not by these.

**Two enforcement mechanisms, with a clean division of labour.** cargo-pup owns
**import** prohibitions; the `tasks/` source guards own **usage** prohibitions
imports cannot express — `RestrictImports` resolves `use` paths, so a
fully-qualified `jj_lib::settings::UserSettings::from_config(…)` or a
`Workspace::load` method call is invisible to it. That is the whole
justification for the extra Python machinery over a one-line `denied` clause.

`lint:vcs-settings:check` (`tasks/lint/vcs_settings.py`) is that guard: no code
in `cli/vcs-adapters` may construct a `UserSettings` or call `Workspace::load`,
whose defaults are private to jj-lib and were discovered one panic at a time.
It **strips comments before matching**, so the crate can document why it avoids
them without flagging itself. It rides both `cli:check` and `lint:check`, for
the same bare-`default` reason as the other `cli/`-scoped guards.

**Break-glass for a supply-chain failure.** Both transitive trees enter
cargo-deny's `advisories` scope under `unmaintained = "all"` with
`yanked = "deny"`, over a ~60-crate closure no repo code calls, and the advisory
DB is fetched fresh every run. One upstream advisory there turns
`check-supply-chain` red for every unrelated PR — and that job is in
`prerelease.needs`, so it also stops releases. Recovery is a scoped, dated
`[advisories].ignore` entry, written as a table with a
`review-by: YYYY-MM-DD` in its `reason`;
`tests/integration/deny/test_advisory_ignores.py` asserts every entry carries
one and that none has lapsed.

**The break-glass is scoped to the `unmaintained`, `yanked` and `notice`
classes only.** A `vulnerability`-class advisory takes the escalation path —
upgrade, patch or vendor — never an ignore, regardless of release pressure,
because this closure reaches the publicly distributed signed
`accelerator-visualiser` binary. cargo-deny's `ignore` list is flat with no
class distinction, so the scoping has to be written down or the pre-authorised
action silently covers every class.

**The licence side has no `ignore` mechanism at all.** `[licenses].allow` is
pruned to exactly the licences the current closure carries, so a transitive
crate acquiring or replacing one is a hard failure needing either an `allow`
addition (permissive) or a justified `[[licenses.exceptions]]` (copyleft), with
the `uluru` MPL-2.0 entry as the template. A licence bump that changes the
distributed closure also changes the shipped attribution notice, so regenerate
it with `mise run notices:update` (its `accepted` list in `cli/about.toml`
mirrors this `allow` plus the `uluru` MPL-2.0 exception).

The frontend half of that notice has its own list, `ACCEPTED_FRONTEND_LICENCES`
in `tasks/notices.py`, pruned the same way. `notices:check` and
`notices:update` fail, naming every offending package, when a production
package declares no licence, declares one the list does not accept, ships no
licence text, or is required but not installed. There is no exception
mechanism: accept a new permissive licence by adding it to the list, or replace
the package.

### Python build-dependency pins

The build tooling's Python dependencies are declared in the `build` and `dev`
groups of `pyproject.toml` and locked in `uv.lock`. Five rules govern them.
"Tested" in these rules means that the suite has run green against that
version.

1. **Two layers, one job each.** `mise.toml` and `uv.lock` decide exactly what
   is installed. `pyproject.toml` states only the versions the code is known to
   work with: the floor is a tested version, and the ceiling is where
   compatibility stops being assumed. Versions between them are expected to
   work, not claimed as tested.
2. **Tested floor, next-breaking ceiling.** A requirement is
   `>=<locked version>,<<next breaking release>`. The next breaking release is
   the next major (`>=3.0.3,<4`), or the next minor for a `0.x` package
   (`>=0.13.3,<0.14`). The floor is always the full locked version, because a
   floor below anything tested is a false claim.
3. **Exact pins only by exception.** `==` is for a package whose exact
   behaviour is tested, such as byte-for-byte golden output or an audited lint
   rule set, or whose exact version a security review requires. The comment
   above the pin reads `# Exact pin: <check>: <reason>`, where `<check>` is the
   test path, or the `mise` task ending in `:check` or starting with `test:`,
   that would notice the version moving. Where a security review requires the
   pin, the reason says where to find the review. No pin rests on a review
   alone yet, and the test below refuses one, so the first must extend it.
4. **CI refuses drift** between `pyproject.toml` and `uv.lock`.
5. **Updates are deliberate and regular.** Each update is one pull request, run
   against the full suite, and raises the floor to the version it locks. Moving
   a declared package in `uv.lock` alone is therefore not a valid update. An
   update may merge on green CI if it changes only the `dev` group and stays
   inside the range declared before it. Read its `uv.lock` diff even so: once
   merged, it also runs on `main`, in jobs whose caches the release jobs
   restore. Every other update needs a person to review it:
   - any update to the `build` group, security updates included, because the
     unattended `prerelease` job and the `release` job install that group, and
     they hold the release signing key and the releaser token and may push and
     attest;
   - one that crosses a ceiling or moves an exact pin;
   - one that moves only the lock, as an update to a transitive package does.

**To add or update a dependency:**

1. Edit its requirement in `pyproject.toml`, with the version you want as the
   floor. A package goes in `build` if a task imports or runs it, and in `dev`
   if only the tests and checks need it. Declare it in one group only.
2. Run `uv lock --upgrade-package '<name>==<version>'` with that same version.
   A plain `uv lock` picks the newest version in the range, which may be above
   the floor.
3. Run `mise run deps:install:python`, then `mise run`.
4. Commit `pyproject.toml` and `uv.lock` together.

After any other edit to a requirement, or to remove one, a plain `uv lock` is
enough: it keeps every locked version that still satisfies its requirement.

**Enforcement:** `lint:uv-lock:check` holds rule 4. It runs `uv lock --check`,
which fails when `uv.lock` no longer matches `pyproject.toml`. It is part of
`build-system:check`, which CI's `check-build-system` job runs on every pull
request. Every `uv run` and `uv sync` in `tasks/`, `tests/`, `mise.toml` and the
workflows passes `--frozen`, so no task or test can re-lock a drifted tree
before the check reads it; `tests/unit/tasks/test_frozen_uv_runs.py` holds them,
and the commands in the `.claude/` documents, to that. One typed by hand without
`--frozen` is outside that guard and may rewrite `uv.lock`. `tests/integration/tasks/test_uv_lock_drift.py` proves the
check against real `uv`. It resolves again, so it needs the package index
unless `uv` has it cached.

`tests/unit/tasks/test_python_dependency_pins.py` holds rules 2 and 3: every
requirement has the locked version as its floor and the next breaking release
as its ceiling, or is an exact pin whose comment names an existing check. The
`# Exact pin:` comments in `pyproject.toml` list the current exact pins and
their reasons. The same test refuses a package declared in both groups or
outside them under `[project]`, a pre-release in `uv.lock` and a change to
`[tool.uv]`.

`tests/unit/tasks/test_dependabot_config.py` holds the settings that rule 5
relies on in `.github/dependabot.yml`. Which updates may merge rests on review.

**How updates arrive:** Dependabot looks for new versions every weekday and
proposes one package at a time, raising its floor and relocking. It waits until
a release is seven days old, so that a bad or malicious one has time to be
found. The relock can also move transitive packages, which may be newer than
that. Check the `upload-time` in `uv.lock` of every package that moved, and wait
if one is less than seven days old, unless the update fixes a vulnerability.

Only one version update is open at a time. Nothing further is proposed until a
maintainer merges or closes it, and Dependabot reports the limit as an error
meanwhile. Security updates are bound by neither the wait nor that limit.

Expect a backlog at first. When Dependabot was set up, 14 of the 20 declared
packages had an update waiting, and eight of those crossed a ceiling or moved an
exact pin. Packages come in no fixed order, and at most one a weekday when each
is merged the same day, so clearing the backlog takes about three weeks or more.
To go faster, update a package by hand with the steps above.

A person merges every update. Rule 5 lets an in-range `dev` update merge on
green CI alone, but nothing does that yet.

**Before merging an update** to a package below, or to one it depends on, run
the check that pull-request CI leaves out:

1. Read the `uv.lock` diff first. The next steps run the new release on your
   machine, with your own credentials in reach.
2. Check out the update's branch.
3. Run `mise run deps:install:python`. The commands below do not install
   Python packages, so without this step they test the old version and can pass.
4. Run every command in the package's row.

| Package                     | Commands                                 |
| --------------------------- | ---------------------------------------- |
| `httpx`, `cryptography`     | `mise run vendor:verify-upstream-inputs` |
| `ziglang`, `cargo-zigbuild` | `mise run build:cli:cross-compile`       |

**When an update fails its checks**, fix it on its branch and merge it by hand:

- `lint:uv-lock:check` fails when the pinned `uv` would lock something
  different. Dependabot relocks with its own, newer `uv`. Run `uv lock`. A
  different `revision` at the top of `uv.lock` is not a failure: Dependabot
  writes 5, the pinned `uv` writes 3, and the check accepts either.
- `test_python_dependency_pins.py` fails when a security update moves a
  declared package in `uv.lock` alone. Raise its floor in `pyproject.toml` to
  the locked version, then run `uv lock`.
- The same test fails when a `0.x` package reaches 1.x, because Dependabot keeps
  the precision of the old ceiling and writes one such as `<1.1`. Change the
  ceiling to `<2`, then run `uv lock`.

**When nobody can fix a version update soon**, close it, because it holds the
only slot. Dependabot then moves on to another package, and proposes this one
again at its next release.

**To back out an update**, revert it, and in the same pull request add an
`ignore` entry to `.github/dependabot.yml` that names the package and the bad
version. Without it, Dependabot may propose the same version again. Remove the
entry once a fixed release exists.

```yaml
    ignore:
      - dependency-name: <name>
        versions: ["<bad version>"]
```

**Accepted risk:** two pull requests merged against the same `main`, such as an
update and a person's change, or a version update and a security update, can
land a combination that no CI run checked. If that leaves the lock drifted, run
`uv lock` on the tip of `main` and raise a pull request with the result.

### Contract-suite filtering

Any crate's `tests/contract.rs` is excluded from the default test run —
`test:unit:cli`'s `cargo nextest run`/`cargo llvm-cov nextest` — by
`cli/.config/nextest.toml`, the first `.config/` directory in the tree (every
other `cli/` tool config is flat: `rustfmt.toml`, `clippy.toml`, `deny.toml`,
`pup.ron`). Its `profile.default.default-filter` is `not binary(=contract)`,
matched by binary name rather than crate, so a contract crate's *unit* tests
(e.g. `tracker-test-support`'s own `src/lib.rs` tests) keep running in the
default pass while its behavioural contract harness needs an explicit
opt-in. `binary(=contract)` is the exact-match form — bare `binary(contract)`
is a substring predicate that would silently pull a future
`contract_helpers`/`contract_smoke` binary into the contract profile too.

Run the excluded suite with `mise run test:integration:tracker-contract`,
which selects `profile.contract` (`binary(=contract)`) and sets
`ACCELERATOR_TRACKER_CONTRACT=1`. That variable is a second, independent
gate owned by the harness itself: **every** entry point that touches the
tracker checks it and errors, rather than skips, when it is unset — not
`run_all` alone, since a caller reaching a property function directly must
not thereby reach a live provider. Belt and braces, because the filter is
one line of config standing between a plain test run and a contract harness
that, once real provider clients exist, makes live remote calls. Each
function returns `Result<(), ContractGateError>`, so `-D warnings` plus
`must_use` makes an ignored gate a compile error rather than a silent
bypass.

`tests/unit/tasks/test_nextest_filter.py` guards the filter's exact spelling
and that `tasks/test/cli.py` passes neither `--profile` nor
`--ignore-default-filter`, either of which would bypass it silently.

The lane is **out of the `test:integration` roll-up and out of `default`**,
recorded with its reason in `_NOT_IN_INTEGRATION_ROLLUP`
(`tests/unit/tasks/test_mise.py`). Its dependencies are external and cannot be
guaranteed: a real tenant, credentials no CI job holds, and network egress.
Because it is only ever invoked deliberately, an unconfigured run **fails**
naming the variables it wants rather than skipping.

What enforces the port's invariants continuously is each provider client's
`tests/contract_offline.rs`, which runs the same conformance properties
against a mock server in the default profile. This lane is the live-tenant
assurance beside it, and what proves it ran is the committed evidence file.

### Shared VCS fixtures

`test:unit:cli` builds three shared families once per run, the VCS fixture
matrix, the status-log set and the stalled-migration set, and hands them to
every test that needs them, rather than letting each test build its own.
Before nextest's test phase it compiles the workspace tests with the same
arguments nextest uses (so nextest compiles nothing afterwards, and the task
fails if it does), builds once more if that build compiled anything, finds
the `shared-fixtures` bin in that build's unit
listing and runs it once. The stalled-migration set runs migrate, so the task
also finds the `accelerator-migrate` bin in the same listing and names it to
the builder through `ACCELERATOR_SHARED_FIXTURES_MIGRATE`. Each family builds
on its own thread, and the task prints one `built in` line per family as well
as the combined one. Under coverage the bin runs in the instrumented
environment, so the builder code it exercises still counts towards the floor.

The second build exists because cargo can leave a build unsettled. When a
build reruns a dependency's build script, as one restored from a partial CI
cache does when the script's fingerprint is missing, cargo has already judged
the dependency's dependants fresh, and only the next build finds them stale.
Without the second build, that next build is nextest's, and the task fails.

The trees live under one root per user,
`<temp>/accelerator-shared-fixtures-<uid>/` with mode `0700`, where `<temp>`
is the resolved system temp directory: `<run-id>.lock` beside
`<run-id>/{matrix,status-log,stalled-migration,workbenches}/`. A run holds an
`flock` on its lock for its lifetime, and each run starts by sweeping the
directories of runs whose lock nobody holds, so a killed run's leftovers go on
the next run. The root is refused if it is a symlink, not a directory, owned
by someone else, writable by group or world, or inside a checkout; move it
aside and the next run recreates it.

The task hands the trees over through `ACCELERATOR_SHARED_MATRIX`,
`ACCELERATOR_SHARED_STATUS_LOG` and `ACCELERATOR_SHARED_STALLED_MIGRATION`,
the directory tests open their workbenches under through
`ACCELERATOR_SHARED_WORKBENCHES`, and the fixture log through
`ACCELERATOR_FIXTURE_LOG`. The task owns all five: never export them, and an
exported value never reaches the run. Every build, adoption, copy and private
build is logged to `cli/target/vcs-fixture-logs/<run-id>.jsonl`, which
outlives the run (the newest 20 are kept). When the run ends, pass or fail,
the task digests each tree again, removes the run's directory and prints the
fixture summary, which names the log and the resolved root.

The task seals each tree read-only once it is built, so a test that writes
into one fails at the write. The run also fails when a shared tree changed
during the run anyway, when a test built a shared family privately, when a
copy still names the shared tree it came from, or when the log disagrees
with the consumer list in `tasks/shared/shared_fixtures/consumers.py`.

To read a shared family in a test, adopt it:

```rust
let workbench = Workbench::for_this_test()?;
let matrix = workbench.matrix()?;
```

`workbench.status_log_states()?` adopts the status-log set the same way. A
workbench holds one fixture, so a test that needs two opens two
workbenches. Treat an adopted family as read-only, and write any scratch files
under `workbench.path()`.

A test that changes the states it reads, as anything that snapshots a jj
working copy does, takes a writable copy of part of the status-log set
instead:

```rust
let states =
    workbench.writable_status_log_states(StatusLogPart::Conflicts)?;
let env = workbench.hermetic();
```

The parts are `Everything`, `PlainGit` and `Conflicts`. The copy lands in the
workbench's own directory, beside its hermetic environment, and keeps each
file's contents, mode and times to the nanosecond, so git and jj see their
recorded working-copy state as unchanged; it also gains its owner's write
permission, which the sealed shared tree lacks. The status-log builders record
no absolute path, so the copy reads exactly as a private build would. After
copying, the workbench scans the copy for any file naming the shared tree
(`path_scan::files_naming`); a hit is logged with the copy and fails the
test, because the copy would read or write the shared tree through it. The
matrix is never copied: it records absolute paths throughout, and every
matrix consumer only reads it. One consumer,
`vcs-test-support::matrix_private_build`, adopts the matrix only to compare
it with a private build, and builds a second one itself when nothing is
handed over.

The stalled-migration set holds four jj repositories on which migrate's 0007
run has stalled, one per colocation (`Pure`, `Colocated`) and parent shape
(`SingleParent`, `MergeWithSibling`). Its one consumer,
`accelerator-migrate::guarded_resume`, copies the stall each test needs by its
`StallKey`, passing the migrate binary a private build would run:

```rust
let stalls = workbench.writable_stalled_migrations(
    key,
    &MigrateBinary(PathBuf::from(env!("CARGO_BIN_EXE_accelerator-migrate"))),
)?;
let stall = stalls.stall(key)?;
```

A stall that does not stall fails the whole build step, naming its key,
migrate's exit code and its stderr. That is deliberate: a private build would
fail the same way, so falling back to one would turn one failure naming the
cause into the same failure in every `guarded_resume` test.

The build step runs before any test, so the recipe it follows cannot live in
`migrate-cli`'s tests. `vcs-test-support`'s `stalled_migration` module holds
all of migrate's test knowledge instead: the corpus the run stalls on, how a
test invokes migrate, and the ordered ledger of every migration in
`stalling_corpus::MIGRATIONS`. Adding a migration means appending it there.

The private sets (the cap, bookmark and parity states) are never shared.
Pass their builder to the workbench, which builds the set in its directory
and logs it under "private sets":

```rust
let states = workbench.private_states(status_log::build_cap_states)?;
```

- Open the workbench with `Workbench::for_this_test()`, never
  `Workbench::with`: an explicit hand-over hides the test's builds from the
  run's log. A guard (`tests/unit/tasks/test_fixture_builds.py`) refuses it
  outside the files that test the workbench itself, refuses `copy_part`
  outside the copy's own tests, and refuses a direct call to a private-set
  builder anywhere in a test. It also permits `copy_private_tree`, which
  copies without logging, only in the files listed beside it in
  `GUARDED_CALLS`, each copying a template its own test built; list a new
  caller there.
- A test binary that uses a shared family for the first time goes in
  `CONSUMERS` in `tasks/shared/shared_fixtures/consumers.py`, with the
  families it consumes. Until it does, the run fails naming the binary and
  that file.

A failing shared build stops the lane before any test runs. Fixture builds
are deterministic and the builder's error names the family and its cause, so
running the rest of the suite would add a partial flow for little gain. To
see the other tests while diagnosing, run `cargo nextest run` directly: with
nothing handed over, each test builds its own fixtures and logs nothing.

`mise run test:unit:cli --filter '<filterset>'` lists the selected tests with
`cargo nextest list` first, then builds only the families whose consumer
binaries have a selected test, and skips the coverage report, sweep and
floor. A filter that selects no test, or that nextest cannot parse, fails
before anything is built. "Running a subset of tests" covers `--filter`
across every lane, and why plain `cargo test` is not supported here.

A nextest bump must re-check that nextest still sets `NEXTEST_BINARY_ID` and
`NEXTEST_TEST_NAME` for every test, because every event's test and binary
come from them, and must recapture
`tests/unit/tasks/fixtures/shared-fixtures/nextest-list.json` (and its
`.version`), because filtered runs read that listing's schema.

Two switches exist only as fault injection for checking the build step by
hand. Neither is for CI.

| Variable | Effect |
|---|---|
| `ACCELERATOR_SHARED_FIXTURES_FAIL` | The builder fails the named family (`matrix`, `status-log` or `stalled-migration`) without building it; any other value is refused. |
| `ACCELERATOR_SHARED_FIXTURES_HOLD` | A directory: after the build step the task writes `held` there and waits up to 30 minutes for `release`. Refused when `CI` is set. |

### The gix/jj-lib link-ratio guard

`build:cli:fixture-size` catches a linker-drop regression. The host-native VCS
reference artefact links its `gix`/`jj-lib` trees, so it must be at least 3× the
size of a stubbed twin that links neither. A future edit that stops printing a
query result — letting the linker drop `gix`/`jj-lib` — is caught on the PR path
rather than first firing during a release.

It plays two roles. The **host-native ratio floor** runs in the
`test:integration` roll-up through the `test:integration:fixture-size` leaf, a
depends-only shim that keeps the roll-up's every-member-is-`test:integration:*`
invariant intact while giving the guard a home the local CI mirror reaches. The
**cross-compile** applies the same ratio on every triple plus an absolute byte
floor on **musl only**; the darwin stripped delta clears that floor by ~9%, and
every triple is stripped, so gating darwin would put a 9%-margin heuristic on
`prerelease:prepare`'s critical path.

When it fires: re-measure, then adjust the constants in `tasks/build.py` only if
the drop is understood.

### One cross-compile for every shipped binary

`build:cli:cross-compile` builds the whole `cli/` workspace once per triple, and
every shipped binary comes from that build, the visualiser server included.
Cargo unifies features over all the packages it builds together, so each library
in a shipped binary has every feature that any member asks for. A server built
alone, as `build:server:release` and the `test:*:visualiser` lanes build it, can
therefore lack a feature that the shipped one has. To list the features of a
selection without building, run `RUSTC_BOOTSTRAP=1 cargo build --release -Z
unstable-options --unit-graph` with it. Leaving the server out of the build with
`--exclude` would take features away from the other binaries.

### The test-loopback release guard

`build:cli:cross-compile` refuses to stage a binary carrying a
`*_TEST_LOOPBACK_MARKER`, and gives its staged file name in the error. It
prints one flushed line for each binary that passes:

```text
test-loopback scan: accelerator-visualiser-darwin-arm64 (aarch64-apple-darwin) carries no marker
```

Each seamed binary takes that marker, and the `compile_error!` that refuses
`test-loopback` in a release build, from `declare!` in
`cli/test-loopback-seam`, not from its own `main.rs`.

The task scans every unarchived binary a release attaches, and the
`accelerator-verify` shims it builds. Those shims are not attached: the
plugin ships the copies in `bin/`, which `build:vendor-verify-shims` refreshes
from the staged ones on demand. The debug archives are not scanned separately,
because each wraps a staged server that was. The third-party `driver` and
`browser` archives are not scanned. They are pinned by digest.

The server has no `test-loopback` feature, but the scan would catch a marker
if it ever took the seam.

`test:integration:release-guard` proves the scan on
`cli/test-loopback-canary`, a never-shipped binary whose whole graph is the
seam: it builds the canary as a release binary, with and without the
feature, and checks the scan sees the marker in one and not the other, and
judges byte-patched copies of each the other way. Each build turns debug
assertions back on, which is the one way a release build slips past the
feature's `compile_error!`. The lane then checks the canary is faithful:
`tasks/shared/release_fidelity.py` resolves the canary's effective release
profile and each seamed package's as the prerelease and release jobs build
them, refuses any difference and any profile source it does not model, and
checks the rustc flags cargo passed for the canary match what it resolved. It
still runs the release `cargo check` over the five seamed binaries, which
proves the compile guard refuses each.

The builds go to `cli/target/release-guard`, so a binary that trusts a test
seam never lands in `cli/target/release/`. The lane cleans the canary and the
seam there before building them, so it always compiles both.

On the release path, `cli_cross_compile` also cross-compiles the canary with
`test-loopback` on each triple, with the shipped artefacts' `cargo zigbuild`
command, into `cli/target/canary-cross`, and stops unless the scan sees its
marker, so the scan is proven on the `zigbuild` link path it guards. Its
debug assertions come from a `--config` on that command alone, the cache
rule's one admitted override (see
[Compiling cargo calls](#compiling-cargo-calls)). Both prepare tasks then
check the staged launchers. `build.assert_staged_launchers_built_from`
checks each embeds the release version and HEAD's commit. Then
`_verify_launcher_build_stamps` checks the host launcher's `version` report
carries a build timestamp between HEAD's commit time and the check, each
bound widened by five minutes for clock skew, and that each of the four
staged launchers embeds such a timestamp in its bytes. The launcher passes
its commit and its build timestamp through `greppable`, which keeps each one
run of bytes on every target. No pull-request lane builds a release-profile
launcher, so the build-stamp checks first run on a release job's prepare
step. `RELEASING.md` says what to remove if one keeps refusing.

### Debug builds for the test lanes

`tasks/shared/dev_builds.py` models every dispatched cli binary, for
release-guard and the evals. From that model it selects `DEV_BUILD`, which
`build:cli:dev` builds in one `cargo build`. Every integration lane and eval
that runs one of those binaries depends on the leaf; the tasks suites build
the shim themselves and carry no edge. `_LANES_RUNNING_DEV_BINARIES` and
`_EVALS_RUNNING_DEV_BINARIES` in `tests/unit/tasks/test_mise.py` pin those
edges. `claim_task_built` refuses any binary outside `DEV_BUILD`, and
`test_eval_toolchain.py` holds the evals' binaries to it.

No test lane under `tests/` or `tasks/test/` runs a dev-build binary from
`cli/target/debug/` itself: a concurrent `cargo build` uplifts that path, and
a process started in the gap fails with "No such file or directory". It runs a
claimed copy instead. The operator-run evals are the exception: they still
run `cli/target/debug/` through `Toolchain.debug`, so an eval started during a
concurrent build can still fail that way.
`tasks/shared/dev_binary_claims.py` holds the claim: it copies the binary
into a temporary directory kept for the life of the process, retrying
through the gap for up to five seconds before failing with
"not built: <path>", and refuses any binary outside `DEV_BUILD`. Tasks claim
with `claim_or_exit`, which exits with that message and no traceback; the
test-lane overlay `accelerator_env()` does so for `ACCELERATOR_BIN` and
`ACCELERATOR_CORPUS_BIN` unless they are set. Suites claim with
`claim_task_built`, or with `overridden_or_task_built` where an
`ACCELERATOR_*_BIN` override may name another build. The guard in
`tests/unit/tasks/test_cargo_output_readers.py` fails on any expression
under `tests/` or `tasks/test/` that names cargo's output path for a
dev-build binary, or for a binary whose name is only known at run time, any
`Toolchain.debug` rooted at the repository, and any use of
`cargo_output_path`; only the claim helpers in `tests/support/` and the
guard's own fixtures are exempt.

`build_launcher()` runs the same build, without the `json-render-diagnostics`
message format that `run_cargo` adds for the cache guard (see
[Compiling cargo calls](#compiling-cargo-calls)). The message format changes
no fingerprint, so after the mise build it rebuilds nothing. A narrower
selection would relink the launcher.

`build_shim()` builds the shim's package alone. Its units are a subset of the
dev build's only while no member enables a feature on `minisign-verify`, which
`test_dev_builds.py` pins.

`build:server:dev` and `build:cli:dev` retry their cargo call once, and
only when a build script fails with exit status 126 and the shell's
"cannot execute binary file" message for that same file: on macOS the
kernel refused the file as not an executable, which a runner defect has
caused. Before the retry the task prints the build script's evidence to the
step's log (size, inode, link count, mode, timestamps, and `xxd -l 64`,
`file`, `otool -h` and `shasum -a 256` for the script and its original
`build_script_build-<hash>`), a "Retrying:" line, and a warning annotation
titled "Retried a build whose build script could not execute". The second
result is final; the signature on both attempts also raises an error
annotation, "A build script still could not execute after the retry", naming
the build script the second attempt reported. An annotation that cannot be
written is reported on stderr and never stops the retry. Release builds never
retry. On glibc Linux the kernel's refusal surfaces as "Exec format error (os
error 8)" rather than the shell's message, so there the build fails without a
retry or evidence. Because the dev builds raise annotations, any job that runs
them must end with the step that prints the annotations file, which
`test_rust_cache_workflow.py` enforces.

The entrypoint and skill-invocation lanes carry the edge, so their
`build_shim()` and `build_launcher()` calls are freshness checks. The calls
stay so the suites run standalone, and so entrypoint can test `build_shim()`
itself. The tasks suites have no edge and build the shim in full.

The hooks lane claims the shim instead, overriding `shim_bin` with
`claim_task_built("accelerator-verify")` in its `conftest.py`, and refuses any
build there. A lane that need not run standalone can do the same.

Five packages declare `test-loopback`: the launcher, `jira`, `linear`,
`research` and `shortcut`; `test-loopback-canary` is a sixth, never shipped.
The dev build carries the launcher's and `research`'s. Release-guard builds
the canary, and checks that the feature's compile guard refuses a release
build of each of the five.

A debug launcher therefore trusts the test release key for a plain `http`
release URL on `127.0.0.1`. Never point one at a cache root an installed
release also uses, such as a shared `ACCELERATOR_CACHE_DIR`, so test-signed
entries and the releases' own never meet in one root.

### Compiling cargo calls

Every cargo call in a task that compiles goes through `run_cargo` in
`tasks/shared/cargo.py`, built as a `CargoCommand`
(`tasks/shared/cargo_command.py`). The helper asks cargo for
`json-render-diagnostics` messages, echoes everything but those messages, and
hands them to the cache guard, which catches a rust-cache exact hit that
still recompiles third-party crates. It runs cargo without the job token
(`GH_TOKEN`, `GITHUB_TOKEN`, `MISE_GITHUB_TOKEN`). The guard is idle unless
a workflow step hands it the cache state, so it never acts locally.

The dev builds wrap `run_cargo` in
`run_cargo_retrying_an_unexecutable_build_script` (see
[Debug builds for the test lanes](#debug-builds-for-the-test-lanes)), and
`test_build.py` holds every other task to `run_cargo`.

A subcommand the helper does not know is refused. To add one, give it a
message format in `MESSAGE_FORMATS`, or, when its stdout cannot carry
cargo's messages, add it to `UNGUARDED_CALLS` with the reason;
`test_cargo.py` pins that list, so the addition is a reviewed test change.

`tests/unit/tasks/test_rust_cache_workflow.py` enforces the rule: it fails
on any compiling cargo command written as a string or an argv literal
anywhere under `tasks/` but the helper. Its one exclusion is
`tasks/measure.py`, an operator-run namespace, and the same test fails if a
job that restores the cargo cache ever reaches that module. The test finds
the steps that run the guard by following each task's calls to `run_cargo`.
It follows only a call within a module, an imported name, an attribute of
an imported `tasks` module, or a function passed as a value, so a new route
to `run_cargo` must be one of those.

A task never sets a variable cargo fingerprints (the rustflags variables,
`CARGO_PROFILE_*`, `CARGO_INCREMENTAL`, `CARGO_BUILD_TARGET`), nor passes a
`--config` that sets one of those settings (a `profile` key,
`build.rustflags`, `build.rustdocflags`, `target.<triple>.rustflags`,
`build.incremental` or `build.target`), in any argument form: no rust-cache
key input covers either, so cached units would rebuild.
`test_rust_cache_workflow.py` enforces it. A `--config` whose value the rule
cannot read is refused too, whatever tool it is passed to; a `--config`
naming a config file, or setting anything else (`jj --config
git.colocate=false`), is not. The two admitted cases are `test:unit:cli`'s
`RUSTFLAGS` under `cargo-llvm-cov`, and the cross-compiled canary's
`profile.release.debug-assertions=true`, admitted once, in a command
selecting `test-loopback-canary` alone and its own target dir, while the
canary compiles workspace members alone. Adding one is a reviewed test
change in `test_rust_cache_workflow.py`.

If the guard keeps failing `main`, stop it by removing the "Hand the cache
state to the cargo guard" step from the affected job, which leaves the
guard idle. Then find the dirty crate with `cargo build -v`, whose `Dirty`
lines say why each unit rebuilt.

### The release jobs' caches

`prerelease` and `release` install their mise tools fresh on every run
(`cache: false` on their `jdx/mise-action` step). `mise.lock` checks what mise
downloads, not what a cache restores, and test jobs that run third-party
packages can write to the caches of `main`.

`mise.lock` holds a checksum for 13 of the 15 tools. `rust` and `cosign` have
only a pinned version. rustup checks its downloads against Rust's own release
list, and the release jobs never run `cosign`.

Every `jdx/mise-action` step checks mise itself against a pinned checksum for
its platform. If `sha256` is empty, the action checks nothing, without a word.
So a runner that the pinned checksums do not cover gets a text that no
checksum matches, and the step fails.

In a job that keeps its tools cache, the action asks a restored mise for its
version before it checks the checksum. So a changed copy in the cache would
run once before the check, and the other restored tools are not checked again.
`cache: false` closes this for the two release jobs only.

mise releases after 2026.11.14 have no `ubi` source, and `cosign` still comes
from it. Move `cosign` first, or every install fails.

When you upgrade mise, change these together. A test fails for each one you
forget, with one exception: `runtime-pin-guard.yml` runs only on Linux on x64,
so nothing compares its other three checksums.

- `min_version` in `mise.toml`, and `version` in every `jdx/mise-action` step
- `PINNED_MISE_SHA256` in each workflow file, and the table in
  `tests/unit/tasks/mise_release_checksums.py`. Take the four checksums from
  the release's `SHASUMS256.txt`: the lines for the program itself, not for
  the archives
- `GATE_MISE_VERSION` and `GATE_MISE_LINUX_X64_SHA256` in
  `tasks/ci_experiment/gate_job.py`, and the same two values in the fixture
  `tests/unit/tasks/fixtures/ci-experiment/compliant.yml`
- `TOKEN_EXPORTS_AUDITED_WITH_MISE` in `tests/unit/tasks/job_token_rules.py`,
  after you check which variables the action and this mise version export the
  job token under

When you upgrade `minisign`, follow [Locking the tools](#locking-the-tools),
and see that `mise.lock` has a checksum on all four platforms.

Both jobs still restore a cargo cache, `v0-rust-…-prerelease-…` and
`v0-rust-…-release-…`. No other job uses those names, but a name is not a
barrier: any `main` job that may write to the cache could save an entry under
them. The cargo cache is restored after the tools and could change them too.
So fresh tools protect against a changed tools cache, and not against a
changed cargo cache.

`test_workflows.py` fails if a release job gets a tools cache, uses an action
the test does not list, or shares its cargo cache names. It reads only the
files in `.github/workflows`, and does not look inside local actions
(`uses: ./…`). There is no `.github/actions` folder today. Before you add an
action to the list in `release_cache_rules.py`, check that it restores no
cache. Count any new job that builds or signs what we ship as a release job,
in `RELEASE_BUILDING_JOB_KEYS`. When the version of `mise-action` or
`rust-cache` changes, check again what it restores.

`assemble-runtime` is the exception. It builds the driver and browser archives
that the release jobs sign, but it keeps the shared tools cache and is not in
that list. This is safe because both release jobs check its archives against
`pins.toml` before they sign anything.

If a download fails in the "Install dependencies" step, mise retries it three
times; the download of mise itself is tried once. If that step still fails, the
job has signed and published nothing. The next push to `main` makes a new
prerelease. For a stable release, re-run the failed job. A re-run uses the files
of its own commit, so it helps only when a download failed.

This advice is for that step only. `release` downloads again after "Finalise
stable release", when the stable release is already public. If it fails there,
do not re-run it: see "If a prepare-time check refuses" in
[`RELEASING.md`](../RELEASING.md#if-a-prepare-time-check-refuses).

To empty the cargo cache, a maintainer deletes the two jobs' `v0-rust-…`
entries on `main` by hand. The next build is then cold.

### The job's identity

`prerelease`, `release` and `deploy-docs` hold the permission
`id-token: write`. With it a job can ask GitHub for a token that proves which
job it is. Only the attestation and Pages actions need that.

`[env]` in `mise.toml` removes the two variables that a program needs to ask.
So every `mise run` and `mise exec` starts without them, whatever tool it runs:
cargo, npm, rustup, uv or Python. That table is the one place that names them.
A step's `env:` cannot do this, because GitHub sets both after it reads that
block.

In a job with the permission, every command of a `run` step must therefore be
`mise run <task>`, `mise exec -- <command>` or one of a few plain shell
commands. `test_job_identity.py` fails on anything else, and also runs the real
mise to see that the variables are gone. It also refuses
`working-directory`, `defaults` and every `MISE_` variable but
`MISE_GITHUB_TOKEN` there, because mise may then not read our `[env]`. Do not
add a program to `PLAIN_SHELL_COMMANDS` in `job_identity_rules.py` if it can
start another one.

This limits what our tasks are handed. It does not cover actions, which GitHub
hands the variables directly, or what an action starts. It also does not
replace a separate job for the build, because GitHub gives the permission to
the whole job.

### Locking the tools

The committed `mise.lock` hash-pins the tools in `[tools]`, except `rust` and
`cosign`. After **any** `[tools]` edit, lock the edited tool alone, for all
four platforms, and commit the result:

```sh
mise lock --platform linux-x64,linux-arm64,macos-x64,macos-arm64 <tool>
```

Without a tool name the command also moves unrelated tools to other files.
Read the diff before you commit it. When GitHub refuses its requests, `mise
lock` writes an entry with no platforms and still exits 0, and the next locked
install fails.

`minisign` 0.12 was published without checksums, so `mise lock` writes none
for it. If that is so again after an upgrade, add the four `checksum` lines by
hand:

1. Download the Linux archive, which serves both Linux platforms, and the
   macOS archive, which serves both macOS ones, each with its `.minisig` file.
   The macOS archive of 0.12 holds an ARM program only. An Intel Mac installs
   it but cannot run it, so do the next step on another machine.
2. Check both signatures with the `minisign` you already have and this key,
   which signed 0.12:
   `RWQf6LRCGA9i53mlYecO4IzT51TGPpvWucNSCh1CBM0QTaLn73Y7GFO3`. If they need
   another key, stop: do not take a new key from the release you are checking.
3. Write each archive's SHA-256 as `checksum = "sha256:…"` for its two
   platforms.

At every upgrade of `minisign`, check that the Linux archive still holds the
two folders that `bin_path` in `mise.toml` names. No job runs `minisign` on
Linux on ARM, so nothing else would find a wrong one there.

`test_workflows.py` fails if any tool but `rust` and `cosign` has no checksum on
one of the four platforms. If `mise lock` writes none for a new tool, take it
from a source that records them, or add them by hand as for `minisign`. Add a
tool to the exceptions in `tool_lock_rules.py` only with a reason, and give the
reason here.

### The measure namespace

`measure:*` and `test:integration:measure` drive two harnesses in
`tasks/measure.py`: the warm-dispatch latency harness (analysis in
`tasks/shared/measurement.py`) and the build-timing harness behind
`measure:build` (in `tasks/shared/build_measurement/`), plus the CI timing
tool behind `measure:ci-run`, `measure:compare-ci`,
`measure:calibrate-speed`, `measure:check-ci-accuracy`,
`measure:baseline-inventory`, `measure:check-coverage` and
`measure:estimate-release`. They are
deliberately in **neither** the
aggregate `check` nor the bare `default` task, and
`test:integration:measure` is out of the `test:integration` roll-up too. A
warm-dispatch run dispatches through the real bootstrap, so it needs network
egress and a published signed release for the tree's own version, and it is
judged against instrument floors no shared runner reliably clears.
`measure:build` is an operator-run, macOS-only build session of 20 minutes or
more that no CI job owns. A transitive-closure guard in
`tests/unit/tasks/test_mise.py` keeps every task that runs `tasks/measure.py`
out of `check` and `default`, keyed on the `run` string rather than the task
name — `test:integration:measure` does not carry the
`measure:` prefix, and it is the one live-dispatch path the guard exists to
contain.

**Who runs what.** `measure:warm-dispatch` is operator-run on a quiet host,
`measure:build` is operator-run on a macOS host, and `measure:compare-builds`
and `measure:test-durations` are operator-run on any host.
`test:integration:measure` is the namespace's owner against rot — n = 2, floors
only, no gating figure — and belongs to its own non-blocking CI job, because a
module no automated path executes rots invisibly against volatile external
contracts: the digest-backend selection, the cache-root derivation, the
launcher's cache/verify layout, the hook envelope shape, `jj`'s colocation
default, and a revset anchoring two deleted files. `measure:teardown` is the
documented escape from the stale-manifest start-up refusal.

#### Launcher size and summary latency

`measure:launcher-size` builds the launcher with the shipped (stripped) release
profile for `aarch64-apple-darwin` and prints its byte size with the host model,
OS and load. `measure:summary-latency` builds the release launcher and
`accelerator-vcs`, then times `accelerator config summary --format=hook` in a
git, a non-colocated jj and a colocated jj fixture repository, each tracking an
owner-only `.accelerator/config.local.md`. Each repository is timed in two
modes, 3 discarded warm-ups then 20 timed runs apiece, reported as median and
p90. **Cold** gives every run a fresh empty launcher cache and a fresh
repository copy; it means a cold launcher cache, not a cold filesystem cache.
**Warm** repeats against one shared cache and repository. The tracking path is
pinned so that before and after a change time the same question:
`ACCELERATOR_VCS_BIN` points at the locally built `accelerator-vcs`,
`ACCELERATOR_RELEASE_BASE_URL` points at a refusing loopback address, and a run
whose output lacks the tracked-file warning, or carries a "was not checked"
note, fails the task rather than recording a figure. `--repository <path>
--revision <rev>` also times a snapshot of that revision of a realistically
sized repository: the commit's history is fetched into a fresh bare store, so
the source is never written, and checked out in the source's own engine. The
report records the commit, the index entry count and, for jj, the operation-log
length. Before and after figures are comparable only when taken on the same
host.

#### Warm dispatch

**What a warm-dispatch run requires.** A quiet darwin-arm64 host with no other
Claude Code session active against the same plugin root; no `ACCELERATOR_*`
override set except `ACCELERATOR_RELEASE_BASE_URL`; a clean `jj diff` over
`keys/ bin/ hooks/ scripts/ cli/`; `jj` at the `mise.toml` pin; both digest
backends resolvable (`sha256sum` and Perl `shasum`, the latter needed for the
fallback cells, which are otherwise recorded not applicable); network egress to
the release base URL; ~8 minutes, up to ~30 if the interval escalates, inside a
35-minute wall-clock budget. The artefact manifest lives at
`.accelerator-measure/manifest.json` under the plugin root — gitignored, and
deliberately **not** under `bin/`, which is the launcher's live cache root whose
entry set is itself an integrity witness. Delete it by hand only as a last
resort; `mise run measure:teardown` is the supported path.

**linux-arm64 is a calibrated platform too.** Run it on a native aarch64 guest
(a Colima `vz` VM on a darwin-arm64 host, or bare metal), never an emulated one,
which invalidates every timing figure. The dispatch-latency figures need only
the same tool set as darwin; the `verifier::sha256_hex` throughput decomposition
additionally needs the musl cross-target toolchain — `musl-tools` for `musl-gcc`,
`CARGO_BUILD_TARGET=aarch64-unknown-linux-musl`, and
`CARGO_TARGET_AARCH64_UNKNOWN_LINUX_MUSL_LINKER=musl-gcc` — because that one term
is built in-session while the warm-dispatch artefact itself is fetched, not
built. Its ceilings and its ratio budget are **VM-scoped and provisional**
pending a bare-metal or CI-hosted aarch64 confirmation. Its dispatch-overhead
ratio is a larger multiple than darwin's — the linux shell baseline is far
faster, so the same dispatch cost is a larger multiple of it — so `linux-arm64`
carries its own `ratio_threshold`/`ratio_target` rather than the global 1.4 /
0.0036, leaving darwin's tighter guard untouched.

**Before a real run, rehearse.** `mise run measure:warm-dispatch -- --rehearse`
drives the whole path — recovery, fixture, both farms, floors, pilot, sampling,
the composition budget and teardown — at a token sample count, records the
violations it would otherwise refuse on, and stamps its record non-gating. It is
a smoke run and never evidence; its record is gitignored for that reason.

**The composition budget.** `close_the_budget` sums seven measured terms and
reports the residual against `max(±1.5 ms, propagated)`. Sub-operations of a
summed term — `verifier::sha256_hex` and `TrustedKeys::verifies` are both inside
`reverify` — are recorded as context and never summed, or the budget would
double-count them. The residual is expected to be **negative and outside the
band**: the bootstrap's shell logic beyond bash startup and the two
`sha256_file` calls is not separately measurable without editing the script, so
it shows up as an unattributed share rather than being hidden inside a derived
term. That share is reported as `uncross_checked_fraction`, which is the honest
form of the limitation.

**`verifier::sha256_hex` throughput.** The harness reports the term's latency,
not its rate. It also emits the size it timed over — the dispatched sub-binary's
byte length — which `tasks/measure.py` persists as `asset_bytes` under
`record["terms"]`, beside `cache_root_bytes`. The throughput is then a recorded
derivation, not a hand-division:

```text
verifier::sha256_hex throughput (decimal MB/s) =
    asset_bytes / (median_ms * 1000)
```

#### Build timing

`measure:build` times `mise run default`, or with `--isolate` each named task
alone: one priming run, whose wall-clock is recorded and discarded (none under
`--cache-state cold`), then `--runs` timed runs (default 3). Per task it
records duration, queueing delay, cargo unit counts, lock wait and nextest
phase; per run, CPU busy in 30-second buckets and the CPU-seconds of
`syspolicyd`, `XprotectService`, the IDE and `fsnotifier`. It needs no quiet
host: it samples idle load for 30 seconds first and records and prints it
instead. Each session writes its logs and `record.json` to a run directory under
`.accelerator-measure/build/`; `--keep` also writes the record to
`meta/measurements/<run id>.json` for the operator to commit, unless the record
holds a fetch failure. The harness never commits. `--ide-pattern` replaces the
IntelliJ and RustRover defaults with a regex searched in each process's full
command line; anchor it on the main executable, as the defaults are, so the
IDE's helpers are not counted as IDE time. Per-process CPU is a lower bound:
one-second sampling misses short-lived processes, and the tail after a build
ends is not counted.

**Isolation mode.** `--isolate <task>` runs each named task alone with
`mise run --skip-deps`, one after another, under the same priming and repeat
rules, and reports each one's start and end within the run; it does not run
`default`. Each isolated task has its own log, with `:` in the task name
written as `_`, so `test:unit:cli` logs to `run-2-test_unit_cli.log`. A name
mise does not know is refused, with its closest match, before anything runs.

**Cache states.** `--cache-state` picks what each timed run starts from, and
defaults to `warm-no-op`. `--cache-state incremental` touches
`cli/kernel/src/lib.rs` before each timed run, leaving its contents unchanged,
and refuses to start when that file is missing or not a regular file.
`--cache-state cold` skips priming and deletes `cli/target`,
`cli/visualiser/frontend/node_modules`, `cli/visualiser/frontend/dist` and
`cli/visualiser/frontend/dist.swap` before each timed run. It takes about 25
minutes at `--runs 3`, fetches npm packages every run, and is refused with
`--isolate`. Every deleted directory passes through the run directory's
`cold-trash-<n>/`, so the checkout only ever holds a directory whole or not at
all. When that trash cannot be removed, the harness names it with its size and
the cause; if timed runs remain it stops before the next one, and otherwise the
summary reports it. Every preflight lists the trash earlier sessions left, by
path and size, and all of it is safe to delete. With `.accelerator-dev-launcher`
present, hooks using this checkout's dev launcher fail open while `cli/target`
is gone, until the launcher is rebuilt with the `cargo build` in
`CONTRIBUTING.md`'s "Local development"; a cold session warns of this in the
preflight, and again however it ends once it has deleted anything.

**Comparing build records.** `measure:compare-builds <previous> <current>` takes
two record files, each a run directory's `record.json` or a kept
`meta/measurements/<run id>.json`, and applies the comparability rule, the
host-settings label included: its first line names every condition that differs,
with both values, or says `conditions match`, and the next two give both
records' run ids, each introduced by its host-settings label when the labels
differ. It exits 0 whenever both records parse, so the reader decides what may
differ; a baseline-to-final comparison must show none differing. Each change is
given in seconds and as a ratio, and is within noise when the current median
lies in the previous record's [min, max]; it is not judged when the previous
record has a single run. A figure absent or flagged on either side is named in
words, and a process tracked by different patterns is named but not compared.
`--task <name>` adds that task's duration and nextest-phase changes. The cargo
unit totals, with their total, are compared when every run in each record agrees
on them; otherwise the report names the record whose runs vary.

**Per-test durations.** `measure:test-durations` reads nextest's pass lines
(`PASS`, `TRY n PASS` and `LEAK`, the final attempt winning) and prints, for
each `--binary`, every test's duration in each run and its median, the binary's
total test-seconds and its slowest test. `--record <run id>` reads a run
directory's `run-*-test_unit_cli.log` files and adds each run's phase end and
last three finishers; `--log <path or glob>` reads alone-run logs instead,
taken with `mise run test:unit:cli --filter 'binary_id(<binary>)' 2>&1 | tee
<log>`. A figure is combined within each run before its median is taken:
`--charge '<binary> <checker>=<binary> <target>'` adds a state-equality test's
duration to the test whose state it checks, and `--served-by
<binary>=<family>` adds a shared fixture family's build time, read from the
build step's per-family `built in` lines, to the binary's test-seconds. After
the binaries it prints each built family's build time the same way. It reads
from exactly one of `--record` and `--log`, needs at least one `--binary`, and
refuses a figure no run can supply, such as a target and its checker that
never pass in the same run.

**Run directories.** The `build_*` run directories under
`.accelerator-measure/build/` are never pruned. They hold the only raw logs
behind a kept record, and are safe to delete by hand when no `measure:build`
session is running. Leave `.lock` and `build.pgid` beside them: `build.pgid` is
the only trace of a build orphaned by a killed session. The logs alone cannot
be turned back into a record, since the task graph, provenance and settings are
not kept there.

**Reading a build record.** A record is named
`build_<UTC time>_<hostname>_<cache state>_<host settings>`, the last being the
`--host-settings` value, with `_isolated` appended in isolation mode, its fields
joined by `_` so each boundary is unambiguous; a counter would collide across
jj workspaces.
The commit is the nearest first-parent commit that changes anything outside
`meta/measurements/`, so a kept record, committed or not, leaves the measured
commit unchanged. Every per-run time is seconds from that run's start, and
`process_cpu_seconds` is CPU-seconds. `conditions` is the comparability key:
two records compare only when every field of their `conditions` is equal, and a
field that could not be read never compares equal. `presence` says whether a
figure has a spread and, if not, why: its `standing` is `measured`, `flagged`
with `caveats`, or `absent` with an `absence`, and only that variant's fields
appear. A process `flagged` as `unreadable` had a failed `ps` tick in some run,
so its CPU there could not be measured. A task's `outcome` is `succeeded`,
`failed`, `skipped`, `not-run` (it has a `run` but printed nothing) or `silent`
(a roll-up). A value that could not be read is `{"argv": [...]}`, the command
that failed; elsewhere `null` means no value was observed.

**The record's schema.** An additive field carries a default and keeps version
1. A breaking change bumps the version and must add to `parse_record` an
upgrade from the older version's raw JSON, applied before validation, so
committed records stay readable; version 1 needs none, so none exists yet. A
record is read by code at least as new as the code that wrote it.

Taking a baseline or condition record (one taken under a changed host setting,
to compare with the baseline):

- `--host-settings` is required. It names the settings already in force and
  changes nothing: `none`, `devtools` (the terminal and IDE are in the
  Developer Tools list in System Settings › Privacy & Security) or
  `devtools+ide-exclusion` (the IDE also excludes the build's output folders).
  Omitted, it records `unspecified`, which compares with no other record. The
  steps for each setting are in
  [Faster local builds on macOS](../CONTRIBUTING.md#faster-local-builds-on-macos).
- keep the IDE open on the project, so the IDE and `fsnotifier` are measured.
- record `none` first, since undoing the exemption can need a reboot.
- run nothing heavy in any other workspace of the repository; the session lock
  covers only this one.
- if a session is refused because an earlier session's build is still running,
  check the members the message lists: stop them with the kill commands it
  gives if they are that build, or delete `build.pgid` if none of them is.
- retake on any fetch failure, or when `syspolicyd`, `ide` or `fsnotifier` in
  the record's `summary.processes` is `absent`, or `flagged` as
  `absent-in-some-runs` or `unreadable`. `XprotectService` is exempt: under
  the Developer Tools exemption it is expected not to run.
- to re-measure the baseline after an OS or settings change, run from the
  baseline commit (`jj new <commit>` or `git checkout <commit>`) without
  `--keep`, go back to the current checkout, then copy the run directory's
  `record.json` to `meta/measurements/<run id>.json` and commit it there.
- before pushing or describing the change that holds a kept record (under jj
  it joins the working-copy commit at once), compare it with the previous kept
  record of the same condition using `measure:compare-builds`, and look into
  any change beyond noise. A condition's first record has nothing to compare
  with, so the step is skipped.
- the baseline commit's launcher release must stay published while records
  are still compared with the baseline: a re-measurement from that commit
  downloads it in the hooks smoke test.

#### CI timing

`measure:ci-run` reads one GitHub Actions run attempt into a saved copy
and a CI run record (`tasks/shared/ci_timing/`), `measure:compare-ci`
compares two sets of runs under the decision rule,
`measure:calibrate-speed` calibrates a stratum's runner speed classes,
`measure:check-ci-accuracy` checks the tool against the reference runs,
`measure:baseline-inventory` regenerates the PP-1014 baseline inventory,
`measure:check-coverage` checks a set of runs still covers it, and
`measure:estimate-release` estimates the release time from Main runs. All
seven are operator-run on
any host and, like the rest of the namespace, reachable from neither `check`
nor `default`; a guard in `tests/unit/tasks/test_workflows.py` also keeps
them out of every workflow, keyed on the invoke target so an alias is caught
too. A second guard there keeps every `measure:*` task out of every workflow
by its name: a step may not run one, alone, among parallel tasks or through
a task that depends on one. `test:integration:measure`, which the
`check-measure-harness` job runs on purpose, is outside that prefix.

```bash
mise run measure:ci-run -- <run-id>[/<attempt>] [--offline] \
  [--copies <root>] [--record <path>] [--signatures <path>] \
  [--repository <owner>/<name>]
```

It needs a `gh` login that can read the repository's Actions (`gh auth
login`; check it with `gh auth status`). Every request is one `gh api`
invocation, and every invocation ends by writing `API requests: <n>` to
stderr, on success and on refusal alike, so stdout carries only the report.
`--repository` defaults to `atomicinnovation/accelerator`.

**The saved copy.** A read first saves GitHub's raw responses, byte for byte,
under `.accelerator-measure/ci/<run-id>/attempt-<n>/`, then reads only that
copy:

```text
attempt.json            GET runs/{id}/attempts/{n}
jobs/page-<k>.json      GET runs/{id}/attempts/{n}/jobs?per_page=100&page=<k>
jobs-all/page-<k>.json  GET runs/{id}/jobs?filter=all&per_page=100&page=<k>,
                        only when a job was carried over
logs/attempt-<m>.zip    GET runs/{id}/attempts/{m}/logs, one per attempt a
                        job ran in
logs/job-<job-id>.txt   GET actions/jobs/{id}/logs, one per job that ran, in
                        place of the zips while the run awaits an approval
workflow/<commit>.yml   GET contents/{path}?ref={commit}, raw
concurrency/job-<job-id>/runs-page-<k>.json
concurrency/job-<job-id>/run-<id>-jobs-page-<k>.json
copy.json               the manifest, written last
```

Jobs are read page by page until a short page. A re-run attempt lists a job
carried over from an earlier attempt as a new job whose `started_at` precedes
its `created_at`; its log is in the zip of the attempt that ran it, found
through the every-attempt listing by name, `runner_name` and `started_at`. A
carried-over job matching no earlier job, or several, has its log recorded as
not reported, with the reason. A pull-request run executes
its merge commit's workflow file, read from the `git log -1` line
`actions/checkout` prints; when GitHub no longer serves that commit, the head
commit's is read instead, and `copy.json` names which. The `concurrency/`
queries are the holder lookups for a job that waited on a concurrency group.

`copy.json` holds `layout_version: 1`, the repository, run, attempt, the
workflow commit and its source, whether the copy was taken while the run
awaited an approval, and each file's path, endpoint and accept header. It
is the contract copies are preserved under once GitHub stops serving their
logs, so its fields are fixed: an unknown field or another
`layout_version` makes the copy unreadable, and neither a fetch nor a read
accepts a manifest of a newer layout. Layout 1 is the paths, endpoints,
page sizes and holder lookback above, and a copy is read only when its
manifest records exactly the requests this checkout's layout 1 would make
for it. The golden copies under
`tests/unit/tasks/fixtures/ci-timing/layout-v1/` pin it: each must read
back to the `record.json` beside it, and fetching its run must make the
requests and save the files its manifest records, so changing any of them
fails unless the layout version changes too. A copy is complete when
nothing the manifest lists, nor anything the saved responses show is
needed, is missing; an interrupted fetch resumes by requesting only what is
missing, and a complete copy of a completed run costs no request.

**Unfinished runs.** A run attempt that has not completed is refused,
saving nothing, unless its only unfinished jobs are waiting on an
environment approval, as a prerelease's `Approve release` job does. Such a
run is read: each job awaiting approval, and the run's conclusion, are
recorded as not reported, with the reason. GitHub serves no logs zip until
a run completes, so each job that ran has its own log fetched. The copy is
marked as taken awaiting approval, `measure:ci-run` prints a `Provisional:`
line for it, offline too, and the record's `provisional` is true. An
online read of a marked copy fetches the attempt again, replacing the copy
whole once the run completes; a run that has since started another job is
refused, and the marked copy is kept.

**Roots.** `--offline` makes no request and reads the default root. A
`--copies` root other than the default is read-only: a run absent from it,
or an incomplete copy in it, is refused rather than fetched. Without an
attempt, a read makes one request for the run's latest attempt, or, offline
or from a `--copies` root, reads the highest saved attempt.

**The record.** The record is built from the saved copy alone, so a
rebuild with `--offline` writes the same bytes without a request. It is
written to `.accelerator-measure/ci/<run-id>/attempt-<n>/record.json`,
under the default root even when the copy was read from another `--copies`
root, or wherever `[--record <path>]` names. The record is an output for
people and later tools, never an input: every reader rebuilds it from the
copy. It holds, per job, the runner's OS and labels, the logical CPU count
the job's log reports, the runner speed the job's probe line reports (each
part's figure, lowest and highest repeat, read only when the line's
checksum is the pinned one), its queue and execution times and conclusion;
per step, its execution time and the workflow command it ran; and per mise
task, the step that ran it, its `Finished in` time, its outcome, the
distinct third-party crates it compiled (a `Compiling` line whose source is
not under the checkout's `cli/`) and each cargo build it ran, timed by
cargo's `Finished` line, with the workspace crates the build compiled. A
value that applies but cannot be read is recorded as `not reported` with its
reason, never dropped: a job whose log was not read records its tasks and
lanes as not reported, not as none. A log line belongs to the
step it was printed in: the walk advances at a step's own opening line
(`##[group]Run <command>` or `Post job cleanup.`) or once a line's second is
past the step's end, and skipped steps receive none. A job's execution time
runs from its start to its completion, less the probe step's duration (the
steps whose command is `mise run host:runner-speed`; one that was skipped or
has no timestamps counts nothing), and the critical path sums those
probe-free times, so a probe never decides which chain is critical; the
probe step stays among the job's steps, but the probe yields no task figure.
The record is at `schema_version` 3. A change to the record's shape bumps its
`schema_version`, adding a reason to the not-reported reasons included, and
no older version is upgraded: the record is never an input, so a copy saved
under an earlier version simply rebuilds at the current one, a copy saved
before the probe reading every job's speed as not reported.

**Runner speed probe.** `mise run host:runner-speed` times a fixed workload
built into the task, reading nothing from the repository, a cache or the
network, so it runs the same way locally as on a runner. It is the very
next step of every `main.yml` job that runs `mise run host:cpu-counts`, and
so of every experiment repetition job, which copies the job under test:

```yaml
- name: Probe the runner's speed
  run: mise run host:runner-speed
  timeout-minutes: 2
```

Like the CPU-count step, it needs only what mise's postinstall installs, and
it is unconditional with no `continue-on-error`. The jobs that report their
CPU count in the shell form, without mise, run no probe. It times three
parts in worker processes: a pool of one per logical CPU, and one lone
worker. Its all-core part runs one unit of iterated SHA-256 in every worker
of the pool at once, and times the pool's wall time. Its single-core part
runs one unit in one worker, the lone one, so it reads the speed of one core
apart from how the cores share work. Its memory part, in the lone worker,
rotates a 64 MiB buffer, larger than a
runner's last-level cache, from one buffer into another pass after pass,
so its time is set by how fast one core moves memory. The worker builds
the two buffers once, in the warm-up repeat, so a timed repeat only moves
memory. For each part one
warm-up repeat is discarded, and the figure is the median of the next
five. The parts are sized to take at most 20 s on every ubuntu runner,
slow runners included, and at most 20 s on a 3-CPU macOS runner. It prints
one line, the parts in that order:

```text
runner speed: all-core 0.5703 s (lowest 0.5365 s, highest 0.5888 s); single-core 0.0660 s (lowest 0.0631 s, highest 0.0677 s); memory 0.0239 s (lowest 0.0235 s, highest 0.0249 s); checksum cd057ad050d3ab64
```

The checksum is taken over each part's name, whether it runs on every CPU
or on one, and the unit digest the run produced, and every
worker's digest must agree with the task's own, so it is the same on every
runner whatever its CPU count. It is
pinned in `tasks/shared/ci_log_contract.py`, and changes only when the
workload does. The probe never fails its step: a workload error, or a
measurement still unfinished 60 s after the pool starts, prints
`runner speed: not measured (<why>)` instead and exits 0, with every worker
killed. The record reads that line as not reported because the probe did
not measure, keeping the probe's `<why>`, apart from a log with no runner
speed line at all. The step's `timeout-minutes: 2` is the backstop for a hang the task
cannot catch, so a hung probe cannot hold a job for GitHub's 360-minute
default.

**Qualification.** A run qualifies when its required jobs (the jobs the
`CI passed` gate needs) all finished, succeeding or failing, its macOS jobs
all ran on 3-CPU runners, and it ended green. A workflow with no
`CI passed` gate never qualifies. A `main` run (a `push` run whose
workflow defines a `prerelease` job) is judged instead on the prerelease
and every job it needs, transitively, and on every job the gate needs:
they must all have succeeded, and only their macOS jobs are held to 3
CPUs. Its required jobs must still have finished. The run's own result and
every other job, such as the release approval the run waits on, do not
count, so a `main` run's record is final for qualification while the run
still awaits approval.

A pull-request run has no macOS `test-integration` or `test-e2e` job (see
[Test jobs and their systems](#test-jobs-and-their-systems)), and qualifies
without them. So a qualifying pull-request run is no proof that the full suite
ran, and its time to `CI passed` is not comparable with that of an earlier
pull-request run that had them. `measure:check-coverage` accounts for the
missing lanes through the ledger's gate change.

**Failures.** A failed job's record names where it failed and why: the
failing step (the first whose conclusion is `failure`), the first task mise
reported failing in it, and, when that task is a lane, the first test its
runner names as failing. It also names every task mise reported failing in
any failing step, in the order mise first reported each, with the first test
its lane's runner names as failing: none for a task that is not a lane, and
`not reported` for a lane whose runner names none. The cause is the first
signature, in file order,
that matches the failure; a failure no signature matches is recorded as
`unmatched` with its `##[error]` lines and the 10 lines of the failing step
before the first of them. Signatures are read from
`tasks/shared/ci_timing/failure_signatures.toml`, or the file
`[--signatures <path>]` names, as `[[signature]]` entries, each with a
`name` and any of `step`, `task` and `pattern`: `step` names the failing
step, `task` lists task names of which the failing task is any one, and
`pattern` is a regular expression searched for in each of the failing
step's lines, colour removed. A signature matches only when every field it
declares holds, and declares at least one. A failed job with no failing step
names none, and its whole log stands in for the failing step's lines. The
record names the signatures file and its SHA-256, so it says which
signatures its causes were matched with.

**Comparing runs.** `measure:compare-ci` rebuilds each run's record from its
copy, fetching what a copy lacks unless `--offline`, and compares a baseline
set of runs with a candidate set:

```bash
mise run measure:compare-ci -- --baseline <run-ref> [--baseline <run-ref> ...] \
  --candidate <run-ref> [--candidate <run-ref> ...] \
  --os <os> [--cpus <n>] --figure <figure> [--qualifying-only] \
  [--set-aside <job-id> ...] [--pooled-stratum] [--offline] \
  [--copies <root>] [--signatures <path>] [--repository <owner>/<name>] \
  [--json]
```

A run reference is `<run-id>[/<attempt>]`; the report and the JSON name each
run as the `<run-id>/<attempt>` it resolved to. References resolving to the
same run attempt, in one arm or across both, are refused, so no run counts
twice. The comparison is within one
stratum: `--os` is `ubuntu`, `macos` or `macos-intel`, and a `macos` stratum
also names its runners' CPU count, as in `--os macos --cpus 3`; `--cpus` is
refused with any other OS. A stratum selects jobs, not runs. A job of the
stratum's OS is left out when it did not complete or, in a `macos` stratum,
ran at another CPU count or with no reported CPU count. A run's critical path
is compared only in a `macos` stratum, admitted when every `macos` job on it
that ran did so at the stratum's CPU count, and arms mixing pull-request and
`main` critical paths are refused. The record reports a critical path only
when its last job ran in the attempt and every job on it succeeded, so a run
cut short by a cancelled or failed job gives no path. `--qualifying-only`
leaves out every run that does not qualify. `--set-aside` names, by its
GitHub job ID, a job of a run given that `ci-experiment:push` set aside for
a re-run (see **Failed repetitions**); repeat it once per job. The
comparison takes the named jobs on trust, so name only jobs
`ci-experiment:runs` lists as set aside. A set-aside job is left out of
every figure, speed class, critical path and the test-count guard, and its
failing tasks do not reject; each set-aside job of the stratum's OS is
listed once, with its job ID and the reason `set aside by
ci-experiment:push for a re-run`, whatever else would have left it out, and
a run still qualifies or not as without the flag. Text that is not a bare
job ID, a job ID of no run given, or one given twice, is refused. Every
left-out run, job,
critical path or value is listed with its run and reason: a value the
record does not report (a job's time, a task's `Finished in` time, a lane's
count, or the tasks and lanes of a job whose log was not read) is listed
with the record's reason, never dropped.

Figures are spelt the same way in `--figure`, the report and the JSON:
`job:<job>` (execution time), `task:<job>/<task>[#<step>]` (a task's
`Finished in` time, with the step only when the task ran in more than one),
`crates:<job>/<task>[#<step>]` (its third-party crates), `lane:<leaf>` (the
tests a run's admitted jobs ran in the lane, summed) and `critical-path`. The
figure under test is a `job:`, `task:` or `critical-path` figure. Each figure
is reported per speed class and per arm as its median, minimum and maximum,
computed exactly from the decimals the logs print; a lane's count is judged
only by the test-count guard, over the whole stratum.

**Speed classes.** Every admitted job of the stratum is placed in a speed
class of the stratum's entry in
`tasks/shared/ci_timing/runner_speed_calibration.toml` by its classifying
part's figure, or left out for its runner speed, with the first reason that
holds: its speed not reported (its probe printed no line, did not measure,
or ran another probe), the entry calibrated on another probe, its runner
label not the one calibrated, its figure between two class spans
(unclassified) or beyond every class span. Since the shell-form jobs
(`CI passed`, `Approve release` and `Deploy documentation site`) never run
the probe, their figures are always left out. A left-out line for an unclassified job, or one
beyond the spans, gives its classifying figure and the nearest class spans.
A critical path is judged in a class when every job on it is placed in a
class of its own stratum, those of the stratum in that class: a `macos`
path's ubuntu jobs are placed by the ubuntu entry. A path through a job left
out for speed is left out with it, one through a job that reports no OS as
in no stratum, and one through two classes of any stratum as spanning them.
A class's paths are judged only when the jobs of each other stratum on them
fall in one class of that stratum across both arms; otherwise every path of
the class is left out, as crossing another stratum's speed classes, so a
path figure is never decided by another stratum's runner draw. Another
stratum with no entry places its jobs in its one uncalibrated class. A stratum with no
entry, such as every macOS stratum until `measure:calibrate-speed --write`
gives it one, is judged as one class, `every runner (uncalibrated)`, by the
same rules as a calibrated class, the 2 s floor included: the report opens
with `stratum not calibrated: every runner is judged as one class`, its
class line and verdict line end `uncalibrated: judged as one class of
unmeasured speed`, and its document has `stratum_uncalibrated` true and
`pooled_across_speed_classes` false; on ubuntu that means the committed
entry is missing. Only an entry on another
probe or a figure beyond the class spans sets `recalibration_needed`, and
the report then names the jobs and figures that set it and points to
`measure:calibrate-speed`; a runner label not calibrated never sets it.



`tests/unit/tasks/fixtures/ci-timing/compare-ci-golden/` pins the report
and the JSON byte for byte, from synthetic records in each stratum and from
saved copies through the task, so a change to the comparison code that
alters either fails `test_compare_ci_golden.py`. The synthetic records are
judged uncalibrated and, as `records-ubuntu-calibrated`, against the
fixture calibration `fixtures/ci-timing/runner-speed-calibration.toml`; the
saved copies predate the probe, so against it every job is left out as
speed not reported. The `pooled-*` goldens pin `--pooled-stratum`, each
text the rule from before speed classes with the pooled warning added. The baseline inventory's
single-set figures reuse that code, so the goldens also guard them. When a
change to the output is intended, write each failing test's new output
over its golden file and review the diff before committing it.

An experiment run names each repetition of its job under test
`<slug> / <arm> / <os> / rep <n>` and its gate job
`<slug> / <arm> / gate / attempt <n>`. Every repetition is one value, in
its arm, of the figures of `<slug> / <os>`, whichever run it landed in:
`job:<slug> / <os>`, `task:<slug> / <os>/<task>[#<step>]`,
`crates:<slug> / <os>/<task>[#<step>]` and `lane:<slug> / <os>/<leaf>`, the
lane counted per repetition rather than summed over the run. So five
repetitions in one run are five values, and a top-up attempt's repetitions
add to its arm. A run given as one arm that holds a repetition of the other
is refused, naming the run and the job. Two slugs or two OS labels are never
pooled: runs that mix them are compared, not refused, with each slug and OS
giving separate figures of its own. Gate jobs give no figure, are never left
out and fail no candidate.

The decision rule. Each speed class is judged on its own. A run, or in an
experiment a repetition, counts towards a class's arm when it gives a value
of the figure under test placed in the class; a class with no run in either
arm is not listed, each job placed in it left out as `no run of the figure
under test was placed in the job's speed class`, and one with fewer than 5 counted runs in an arm is
**too thin**, reported with the runs each arm needs and the top-up:
re-run `ci-experiment:push`, which tops up the class needing the fewest
runs. In a judged class every figure with at least 5 values
in each arm is judged, and one with fewer is listed as not judged. A job
regresses when the candidate median is more than 2 s above the baseline
maximum, and the critical path when it is above the baseline maximum at
all; a task's time regresses when the candidate median is both more than
5% and more than 2 s above the baseline median, and its crates when they
are more than 5% above, so a rise of exactly 5% does not and any rise of
crates from zero does. The 2 s floor keeps a short, noisy task from being
rejected for a rise of a second or so, and the report states it; `--pooled-stratum` judges by the
rule from before speed classes, with no floor. A class is rejected when anything in it regressed,
accepted when the candidate median of the figure under test is below the
baseline minimum, and within noise when it is not.

Two guards are judged over the whole stratum, whatever a job's speed class.
The test-count guard reads every admitted job, whatever its speed class or
speed reading, and judges a lane once the baseline has a count for it: a
lane's count falls when the candidate's lowest is below the baseline's
lowest, and a lane no admitted candidate job ran is absent from the
candidate; a lane the candidate ran with no reported count is listed as not
judged, and one only the candidate ran is not judged. A run's count sums its
admitted jobs of the stratum's OS, and a run admitting such jobs, none of
which ran the lane, counts zero. A run gives no count when a job that ran
the lane in any compared run was left out of it by the stratum, when an
admitted job's log was not read, or when a failing task cut the lane short.
A summed lane's count leaves out a set-aside job's tests, so setting aside a
job that ran the lane lowers its run's count, but never stops the run giving
a count. A set-aside repetition job gives no count of its own.
And any task that failed in a candidate run, even one `--qualifying-only`
left out, rejects, unless its job was set aside.

The verdict is **rejected** when a guard rejects or any judged class is
rejected, naming each cause, so a failed task rejects even when no class is
judged; otherwise **too few runs** when no class is judged, and the report
counts the jobs left out for speed by reason and arm; otherwise
**accepted** when every judged class is accepted, and **within noise** when
it is not. Every verdict exits 0; a refusal exits 1. `--json` prints the
comparison document instead of the report, comparison document version 2
(`schema_version` 2): the stratum, the figure under test, whether only
qualifying runs were compared (`qualifying_only`), each arm's runs, the
judgement, the left-out entries (each with the record's `not_reported`
reason when it gives one, a job left out for speed with its `speed`
placement, and a set-aside job with its `job_id`, a key no other entry
carries), the failing candidate tasks, the verdict,
`pooled_across_speed_classes` and `stratum_uncalibrated`, true exactly when
the judgement is per speed class with no calibration. Version 2 has gained a
left-out reason and the optional `job_id` key without a new version, so a
reader of version 2 accepts a left-out reason or key it does not know. The
judgement is either per speed class,
with its calibration source (the file's path and sha256, the runner label
and the classifying part, or none when uncalibrated), each class's runs,
needs, spreads, regressions, figures not judged and verdict, the
test-count guard's regressions and lanes not judged, and
`recalibration_needed`; or pooled across speed classes, with the spreads,
regressions and figures not judged of the rule from before speed classes.

`--pooled-stratum` judges the whole stratum as one pool by the rule from
before speed classes: no job is left out for its speed and no calibration
is read, an arm of fewer than 5 counted runs gives too few runs before a
failed task can reject, and lanes are judged with the other figures, with
their 5-value minimum. It is never the default, and nothing falls back to
it. Its report opens with `pooled across speed classes: runner speed is not
judged, so the verdict may have been decided by the runner draw`, its
verdict line ends `(pooled across speed classes)`, and its document has
`pooled_across_speed_classes` true. It exists only for the one exception
the PP-1014 epic records, PP-1017, whose ledger entry says the comparison
was pooled. An experiment or run set from before the probe, such as E1, is
not judged with it: it is finished and judged from a workspace at its base,
whose `measure:compare-ci` is the rule it was planned under.

**The accuracy check.** `measure:check-ci-accuracy` checks that the tool
reproduces every figure of the CI pipeline speed research's reference-runs
appendix (`meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`):

```bash
mise run measure:check-ci-accuracy [-- [--offline] [--copies <root>] \
  [--repository <owner>/<name>]]
```

Each figure is an entry of `tasks/shared/ci_timing/reference_figures.toml`
naming the runs it reads, each with its attempt, the appendix text it quotes
and the token it claims there, and either an output (a selector reading a
record value in the appendix's unit, combined over its runs as a value,
median, sum, range, each or count), the expected value and a tolerance, or
the allowed reason it is `left_out`. A duration is within 5% of the expected
value, judged in exact arithmetic; a count, CPU count, cache key fragment,
flag or signature matches exactly. A unit test tokenises the appendix and
holds every figure in it to exactly one entry. The check reads every
reference run attempt the way `measure:ci-run` does, fetching what a copy
lacks unless `--offline`, then prints a line per figure led by `ok`, `MISS`,
`UNMAPPED`, `UNALLOWED` or `UNREADABLE`, a tally, and the failing figures
again with their expected and measured values; it exits 1 when any figure
fails. A run that cannot be read leaves its figures `UNREADABLE`; a run
waiting only on an environment approval is read provisionally, as above.
A cold check makes at most 500 requests plus, for each run read
provisionally, its per-job log requests and holder lookups. A re-run reads
each complete copy of a completed run without a request, but, unless
`--offline`, fetches each provisional run's attempt and jobs listing again
to see whether it has completed.

The appendix's December runs' logs expire around early to mid-March 2027,
and the November prerelease failures' around mid-February 2027, after which
GitHub serves no log to fetch, so the reference copies are to be preserved
before then; check against them with `--offline --copies <root>`, which
reads the preserved copies without a request and never writes to them.

**Pinned `gh`.** The adapter relies on two behaviours of the pinned `gh`:
`gh api` writes the logs zip to a pipe unchanged, and a missing resource
prints `(HTTP 404)` on stderr. A `gh` pin bump must keep both; re-capture
`tests/unit/tasks/fixtures/ci-timing/gh-not-found.stderr` with it. Newer `gh`
refuses to print a text response holding escape sequences without
`--allow-escape-sequences`; no request the tool makes returns one.

##### Runner speed calibration

`measure:calibrate-speed` reads an A/A experiment's repetitions and works
out the runner speed classes of one stratum from their probe figures:

```bash
mise run measure:calibrate-speed -- --experiment <slug> \
  [--run <run-ref>]... --os <os> [--cpus <n>] [--write] [--offline] \
  [--copies <root>] [--signatures <path>] [--repository <owner>/<name>]
```

The experiment is an A/A experiment: the harness's own push with both arms
at one commit, `--base X --candidate X`. The task resolves the slug's runs
through the harness: its attempts are read with jj (fetched from `origin`,
or as last fetched with `--offline`), and their settled runs through the
`gh` login, as `ci-experiment:runs` reads them. Without `--run` every
settled run of the slug is read, and the report lists them; `--run`
narrows the set. Each run's record is rebuilt from its saved copy, as
`measure:compare-ci` rebuilds it. `--offline` makes no request and needs
`--run`, and since no run standings exist offline, the arms' counts toward
the target (repetitions landed or pending) are unknown. Among its
refusals are `UnknownSlugError` (a slug with no attempts),
`InvalidStratumError` (a missing or invalid `--os` or `--cpus`),
`NotAnAaExperimentError` (an attempt whose baseline and candidate differ),
`RunNotInExperimentError` (a `--run` that is no settled run of the slug),
`RunsRequiredOfflineError`, `NoRepetitionInTheStratumError` (no
repetition of the stratum to consider, naming why any were left out),
`MixedRunnerLabelsError` (usable repetitions that do not share one
single runner label) and, under `--write`,
`UnreadableCalibrationFileError`; a refusal exits 1.

Only repetition jobs of the stratum that ran are considered, ordered by
repetition number, baseline before candidate, and the first 40 are taken;
later ones are listed as ignored, and those that did not run or that the
stratum leaves out are listed apart. A considered repetition with no probe
reading or no `test:integration:release-guard` `Finished in` figure is
unusable: it is listed with every reason, and still holds its place among
the 40. A usable repetition is warm when its rust-cache reading is reported,
holds a restore, and every restore fully matched; any other is cold, and
the report says which of the three it lacks. Only warm repetitions
are grouped. Sorted by their release-guard figures, they split into speed
groups wherever the next figure is more than 10% above the one before. A
part's guard band is the widest spread (highest less lowest) of its
repeats among the warm repetitions. A part separates the groups when its
figures order them as the release-guard figures do and every adjacent gap
is more than twice its guard band; with a guard band of 0, any positive
gap separates. The classifying part is the separating part with the widest
narrowest gap, ties going to the earlier part (all-core first). Classes are
named fastest first: `one group`, or `fast` and `slow`, with `middle 1`,
`middle 2` … between. A class's span is its observed span of classifying
figures widened by the guard band on both sides. All arithmetic is exact.
Why ubuntu is still classified on single-core, and the other measures
judged on the probe's recorded figures, are recorded in
`meta/measurements/PP-1014-experiment-ledger.md` under "Classifying
measure searches", in its `ubuntu against speed-calibration-ubuntu-2`
entry.

The result is one of five:

- **holds**: a part separates the groups; the report names it and why.
- **one group observed**: one speed group, classified by the all-core
  part.
- **fails**: no part separates the groups; the report gives each part's
  overlap or shortfall, and a group order that does not match.
- **too few warm yet**: fewer than 20 warm, with room left among the 40;
  the report prints the `ci-experiment:push` command whose
  `--repetitions` is the total each arm should reach: the larger arm's
  count toward the target (repetitions landed or pending) plus half the
  warm still needed, rounded up. Under `--offline` the counts are unknown,
  so it prints no command and says to calibrate online for it.
- **too cold**: 20 warm can no longer be reached within the first 40; the
  report says to push a new A/A slug once the arms' rust caches are warm.

Every result exits 0. Without `--write` the task writes nothing, and its
last line says what `--write` would write. With `--write`, holds, and one
group observed outside macOS, write the stratum's entry into
`tasks/shared/ci_timing/runner_speed_calibration.toml`, replacing only that
stratum's table, and the last line names what it replaced; any other
result writes nothing and says why. The file holds `format_version = 1`
and one `[[stratum]]` table per calibrated stratum (its OS, CPU count on
macOS, runner label, probe checksum, outcome, classifying part and why,
guard band, grouping task, experiment and runs) with a `[[stratum.class]]`
table per class holding its name, observed span and class span. Seconds
are decimal strings, so they reproduce exactly. The loader refuses unknown
keys, a stratum named twice, a missing field, a malformed decimal, a
class span whose lowest is above its highest, classes not listed fastest
first with their spans apart, and any `format_version` but 1: a change to the file's shape bumps
`format_version`, and a file of another version is regenerated, never
upgraded.

**When to recalibrate.** Recalibrate when the runner label changes, when
the probe workload or the pinned Python changes, when GitHub announces
a change to the runner image, and when a comparison reports it
(`recalibration_needed`). Recalibrating is a deliberate commit of the
file's entry with its ledger entry.

`ubuntu` is the exception: it cannot be recalibrated until PP-1076 lands,
because no task of the job now separates its runners well enough to group
them. When a comparison reports `recalibration_needed` for `ubuntu`, keep
the committed classes and push no calibration experiment. Its likely result
is one group observed, which `--write` would save in place of the two
committed classes. Avoid a change to its runner label or probe, which would
leave it with no usable classes. The reason is recorded in
`meta/measurements/PP-1014-experiment-ledger.md` under "Classifying measure
searches", in its `ubuntu grouping tasks against speed-calibration-ubuntu-2`
entry.

##### Baseline inventory

`measure:baseline-inventory` regenerates the PP-1014 baseline inventory,
the inventory file `PP-1014-baseline-inventory.json`, its test files under
`PP-1014-baseline-inventory/tests/` and its index
`PP-1014-baseline-inventory.md`, from saved copies and the operator's
recorded choices:

```bash
mise run measure:baseline-inventory [-- [--copies <root>] \
  [--choices <path>] [--output <directory>] [--check]]
```

It reads three things. The copies root (default `.accelerator-measure/ci/`)
is always read read-only and offline, so a run absent from it, or an
incomplete copy, is refused rather than fetched. Beside the run copies the
root holds the saved evidence, each answer as GitHub gave it and
`gh api --paginate --slurp` saved it, and the read log:

| Saved file | The `request` of its read |
|---|---|
| `listings/<name>.json` | `listing <name> <API path>` |
| `pull-requests/<n>/pull.json` | `pull request <n>` |
| `pull-requests/<n>/commits.json` | `pull request <n> commits` |
| `contending-runs/<run-id>/attempt-<n>/jobs.json` | `jobs of <run-id>/<n>` |
| `<run-id>/attempt-<n>/` | `measure:ci-run <run-id>/<attempt>` |
| `reads/api-reads.jsonl` | none: one API read a line |

The committed inventory's copies root is not in the repository. The
operator who recorded the baseline keeps it in a baseline directory
outside any checkout, with a `SHA256SUMS` of its files, beside the
operator script `pp-1014-baseline.sh` that gathered it. The script makes
every read and logs it in the read log: `save_listing` saves a listing
slice, `save_pull_request <n>` a pull request, `save_contending_jobs` a
contending run's jobs page, and `fetch_run` then `copy_fetched_run` a run
copy. `seal` makes the root read-only, the sealed root that the task reads
and that a damaged or lost file is restored from. A remedy that asks for a
new save runs `reopen`, and `reopen_run <id>` for a run already saved, to
open the reopened root, makes the save through the script, then runs
`seal` again. GitHub keeps a run's logs for about 90 days, so the GitHub
originals of the committed inventory's copies expire from about late
March 2027; after that, the sealed root is the only source the inventory
regenerates from.

A listing slice's API path carries its scope, every workflow
(`actions/runs`) or one (`actions/workflows/<file>/runs`), and its
`created=<from>..<to>` dates, which the task reads from the slice's read.
The recorded choices
(default `meta/measurements/PP-1014-baseline-inventory-choices.json`,
`format_version` 3) name the runs in the set, the runs left out, the
`runtime-pin-guard.yml` run and every fact the operator recorded about
them. Git, or jj, is read for the ancestry check: a recorded containment is
refused when both commits are in the checkout and the history contradicts
it, and used as recorded otherwise. The task runs offline and always
reports `API requests: 0`. Every file is written to `--output` (default
`meta/measurements/`). With `--check` it writes nothing, and exits 1
naming the first file that is missing or differs from what it would write,
or an unlisted test file in the test directory.

The inventory is stored in inventory format version 2, which holds each
baseline test once. The inventory file holds the `format_version`, the
baseline commit and `main` run, the runs, the `runtime-pin-guard.yml` run,
the lanes, the pipelines, the checks and `test_files`: for every leaf the
lanes list, sorted by leaf, the `leaf`, the `file` that holds its tests,
relative to the inventory file, and that file's `digest`, as
`sha256:<hex>` of its bytes. Each test file,
`<inventory file's stem>/tests/<name>.json`, holds one leaf's tests, each
named once with the OSes it ran on; a leaf whose lanes hold no test still
has one. A test file's name is the leaf's UTF-8 bytes with every byte other
than a lower-case ASCII letter, a digit or a hyphen percent-encoded in
uppercase hex, then `.json`, so `test:unit:tasks` is stored as
`test%3Aunit%3Atasks.json`. A test's per-OS references are not stored:
each is derived from the lane sources, the test on each of its OSes
sourced from that lane's `source` run. The test files are written first
and the inventory file last, so a write cut short leaves digests that
refuse the half-written files; then any other file in the test directory,
but names starting with `.`, is removed. Reading checks every listed test
file against its digest, and reads no other. A copy of the inventory keeps
its file name and its `<stem>/tests/` directory beside it. Some test files
are larger than jj's default `snapshot.max-new-file-size` of 2 MiB, and jj
does not snapshot a new file over that limit but only warns of it, so a
regenerated inventory committed without the option can leave a test file
behind, which a fresh checkout then refuses. Run every jj command that
snapshots the regenerated files with
`--config snapshot.max-new-file-size=32MiB`.

The recorded choices are written by hand, and
`tests/unit/tasks/fixtures/baseline-inventory/choices.json` is a complete
example. `the_set` lists the runs the inventory is built from, each as
`<run-id>/<attempt>`; `runs_left_out` lists each run left out with the
`reason` that left it out: one of the five window rules
(`before-opening-marker`, `after-first-improvement-merge`,
`after-the-cut-off`, `experiment-branch`,
`pull-request-names-an-improvement`), `does-not-qualify`,
`superseded-scheduled-run` or `unverifiable-pull-request-head`;
`runtime_pin_guard_run` names the
`runtime-pin-guard.yml` run. `window_opening` names the run and the merged
marker that open the window, and the window starts at that run's attempt
time. The rest records what the operator checked: the `cut_off`; the
`listing`, with the time it was `taken_at`, the listing `files` read and
the `contending_workflows`; the `first_improvement_merge`; the
`children_checked`, with each improvement's number and pull request; every
`api_reads` request, with its `span`, its `requests_made`, how they were
`counted_by` (`tool`, `pages`, `single-request`, `rate-limit` or
`copy-manifest`) and the run it `fetched`; the `pull_request_evidence`
that each pull-request run's pull request merged; the `contract_fixes` and
`contract_bugs` found; the `misread_identities`; the `contending_runs`,
each an experiment, probe or harness run; and the `ancestry` of each run
against the named `ancestry_markers`. A marker is `merged`, with its commit and `merged_at`,
or `not merged`, with when that was checked, and a run never contains a
marker that is not merged. Which contending runs overlapped each run in
the set is derived, not recorded: a run in the set spans from its attempt
time to its last job's completion, and a contending run from its first
job's creation to its last job's completion, or to the set's last job
completion while any of its jobs is unfinished. Each run is named once, in
exactly one of `the_set`, `runs_left_out` and `runtime_pin_guard_run`, and
every run a succeeded read fetched is named.

A misread identity corrects a test identity the runner's log damaged. A
saved copy is sealed and its log cannot be edited, and the inventory must
regenerate from it byte for byte, so the correction is recorded instead.
Each names its `run` and `lane`, the identity `as_read`, the identity
`as_ran` and the `cause`. `as_read` holds U+FFFD, and `as_ran` differs from
it only by one character in place of each span of U+FFFD, a character at
least as long in UTF-8 as its span, since each U+FFFD stands for at least
one damaged byte. Each identity is corrected at most once in a run's lane.

Every refusal ends with what to do next, then `(remedy: <kind>)`, where the
kind is one of four: `choices`, correct the recorded choices; `evidence`,
gather what the task reads but lacks, a saved copy or evidence file or the
repository's history; `regenerate`, run the task without `--check` and
commit its output; `stop`, a gap no edit closes, to raise as a bug or
report to the coordinator before recording goes on.

Before it builds any record, the task refuses choices whose checks are
stale: the `children_checked`, and every `not merged` marker, must have
been checked at or after the cut-off. It refuses an opening marker other
than the latest contract fix's, when any contract fix is recorded. Once
the records are built, it refuses:

- a run of the wrong workflow: every run in the set, and every run left
  out but as `superseded-scheduled-run`, must be a
  `.github/workflows/main.yml` run, and the scheduled run and every
  `superseded-scheduled-run` a `.github/workflows/runtime-pin-guard.yml`
  run;
- a run in the set that does not qualify for the baseline. It must
  qualify as `measure:ci-run` judges it, and every `macos-latest` job
  that ran, judged or not, ran on 3 CPUs, with its CPU count reported;
  the Intel class is outside the rule. `measure:ci-run`'s own
  qualification is unchanged. A run may be left out as
  `does-not-qualify` only when it does not qualify for the baseline;
- a run in the set outside the window. The window opens at the opening
  run's attempt time, and nothing in the set may start before it. Every
  run in the set must contain the opening marker, and must have started
  before the first improvement merged;
- a `cut_off` other than the latest attempt time in the set, printing
  the one to record;
- a change of runners: each job instance's labels, resolved from its
  `runs-on` (a literal, `${{ matrix.os }}`, or
  `${{ matrix.os == '<a>' && '<b>' || matrix.os }}`), must be the same
  in every set run's workflow as in the baseline `main` run's workflow,
  and every job that ran must have run on them. A `runs-on` that
  resolves to no labels stops the inventory.

It also checks the saved evidence. Before any record is built, every copy
and saved file must have exactly one succeeded read naming it in the read
log, and `api_reads` must hold every line of the read log, unchanged. The
one exception is a `copy-manifest` read, which counts a copy whose fetch
the log does not hold: at most one for each such copy, counting its saved
responses plus 2. No hour, of any 60 minutes, may hold more than 1,000
requests among `api_reads`. Each listing slice must hold every run its
`total_count` says, and at most 1,000, and `listing.taken_at` must be the
latest end among the reads of the slices `listing.files` names. The
`first_improvement_merge`, and the standing of each marker named for an
improvement, must agree with the improvement merges the saved pull
requests show, each read at or after the cut-off. Once the records are
built, it refuses:

- a listing slice of a repository other than the recorded `repository`,
  a listing slice whose runs lie outside its scope or dates, a scope
  whose slices leave a required day uncovered (`main.yml` from 30 days
  before the window to the cut-off, every workflow to the set's last job
  completion, `runtime-pin-guard.yml` from 2 days before the window to
  the baseline `main` run), and a slice read before the set's last job
  completed;
- every listed attempt of `main.yml` the window requires but has no copy,
  and every such attempt copied but in no list;
- an earlier push run on `main` that already contains the opening marker;
- a scheduled run other than the latest `runtime-pin-guard.yml` run
  created before the baseline `main` run, and a `superseded-scheduled-run`
  that no `runtime-pin-guard.yml` slice lists;
- a pull-request run in the set, or one left out as
  `pull-request-names-an-improvement` or `unverifiable-pull-request-head`,
  whose pull request is not its own: its listed number, when the listing
  gives one, and the head branch of the saved pull request must be the
  run's;
- a pull-request run in the set whose head commit its saved pull request's
  commits no longer hold, since whether that commit names an improvement
  cannot be checked; it is left out as `unverifiable-pull-request-head`,
  which is refused when the commits do hold the head;
- a pull-request run in the set whose saved pull request's title, body,
  head branch or any commit message names an improvement other than [1]
  and [2], as `PP-NNNN` or `[n]`;
- a contending run listed between the window's start and the set's last
  job completion, on a `ci-experiment/` branch or of a
  `contending_workflows` workflow, with an attempt whose jobs page is not
  saved, or saved but not in `contending_runs`;
- a run left out for a window rule its evidence does not confirm.

The index, in index format version 3, lists the listing slices, the
improvement patterns each pull-request run was checked for, each misread
identity, as read and as it ran, with its cause, the busiest hour, and
each saved evidence file's digest. The task applies every misread identity
to its run's records before anything is derived from them, so the
inventory names the identity that ran. It refuses a misread identity its
run's lane does not report, or one whose leg also reports the identity it
stands for.

The regeneration fixture under
`tests/unit/tasks/fixtures/baseline-inventory/` holds synthetic saved
copies, their recorded choices, the expected files and
`format-digests.toml`. A unit test regenerates the expected files from it
byte for byte. The copies are written by `inventory_fixture.py` beside the
test. To refresh the fixture, rewrite the copies, then regenerate the
expected files from them, in that order:

```bash
uv run --frozen python -m tests.unit.tasks.shared.baseline_inventory.inventory_fixture
mise run measure:baseline-inventory -- \
  --copies tests/unit/tasks/fixtures/baseline-inventory/copies \
  --choices tests/unit/tasks/fixtures/baseline-inventory/choices.json \
  --output tests/unit/tasks/fixtures/baseline-inventory/expected
```

`format-digests.toml` pins each released format by a digest that depends
on the format alone, never on the fixture's data. The inventory's digest is
the SHA-256 of the schemas of its two stored documents,
`InventoryDocument` and `LeafTestsDocument`, and of the test files' layout,
the paths a probe inventory gives a few fixed leaves, serialised together
with sorted keys. The index's digest is the SHA-256 of the index
`index_format_probe.py` renders from the synthetic runs of the assembly
tests. A refresh of the fixture's copies or choices therefore changes
neither. When a digest test fails, the format changed: bump
`INVENTORY_FORMAT_VERSION` for a change to the JSON's shape, which also
changes the index, whose header prints it, or `INDEX_FORMAT_VERSION` for a
change to the index alone, and add the new version's digest, which the
failure prints, to `format-digests.toml`. Never edit the digest of a
version that has been merged. A change to the assembly tests' synthetic
runs that changes the probe's index, with no change to how the index
renders, re-pins the current index digest instead.

The record-building code in `tasks/shared/ci_timing/` can change what a
copy reads as. So after a change to `tasks/shared/ci_timing/`, whoever holds
the baseline copies reruns the task with `--check` to confirm the committed
inventory still regenerates.

##### Coverage against the baseline inventory

`measure:check-coverage` checks that a set of CI runs still runs every test
and check of the PP-1014 baseline inventory, or that something accounts for
each one that no longer runs:

```bash
mise run measure:check-coverage -- --run <run-ref> \
  [--run <run-ref> ...] [--removed '<leaf>|<os>|<identity>=<commit>' ...] \
  [--renamed '<leaf>|<os>|<identity>=<commit>' ...] [--mapping] [--json] \
  [--offline] [--copies <root>] [--inventory <path>] [--ledger <path>] \
  [--checkout <path>] [--signatures <path>] [--repository <owner>/<name>]
```

A `<run-ref>` is `<run-id>`, or `<run-id>/<attempt>` for one attempt;
the run id alone names its latest attempt. Name each attempt once.

It reads four things. Each run is read the way `measure:ci-run` reads it,
fetching what its copy under `.accelerator-measure/ci/` lacks unless
`--offline`, or from a preserved copies root with `--copies`, which is never
written to. The inventory (default
`meta/measurements/PP-1014-baseline-inventory.json`) is read only through
the shared inventory module, `tasks/shared/ci_timing/baseline_inventory.py`,
with the test files beside it. An inventory given with `--inventory` keeps
its file name, and its `<stem>/tests/` directory sits beside it.
The experiment ledger (default
`meta/measurements/PP-1014-experiment-ledger.md`) gives the gate changes,
under its `## Gate changes` section, and the ordinary change records, under
its `## Ordinary removals and renames` section. The checkout's history (default the
working repository, or `--checkout`) is read through jj or git, read-only;
for a record of a nextest or libtest reference, that includes the paths of
the recorded commit's first parent, and for a nextest one its `cli/`
manifests.

**What counts.** A run of `main.yml` for `pull_request` or `push` counts for
its pipeline when it qualifies and its commit contains the baseline commit. A
`schedule` or `workflow_dispatch` run of another workflow counts for the
checks its completed jobs ran when its commit contains the baseline commit;
when a job did not complete it is also listed apart, naming the checks it
does not count for. Every other run is listed apart with its reasons. The
inventory's own source runs count for what the inventory takes from them,
whatever their commit or qualification, since the baseline was read from
them: a lane's source for that lane, each run of the set for its pipeline's
checks, and the `runtime-pin-guard.yml` run for its workflow's checks. So a
gate-change author names later runs, which show what changed since: a set of
source runs alone only judges the baseline against itself.

**Gate changes.** Each entry of the ledger's `## Gate changes` follows the
ledger's "Gate change" template, which states each list field's item syntax
and gives an example item. An entry with a field missing or an item that
does not parse is listed as malformed, and its well-formed items still
apply. A replacement test is not expected in a pipeline that an entry removes
its lane from on every run.

**Ordinary removals and renames.** A test removed or renamed by an ordinary
commit, rather than a gate change, is recorded in the ledger's
`## Ordinary removals and renames`, one entry per commit following the
ledger's "Ordinary removal or rename" template, which states its item
syntax and gives an example item. An entry names the commit by its full
40-character SHA in its Commit field and by its first 12 characters at the
start of its heading, and lists the references it removed or renamed.
References are per OS, so a test removed on both OSes is listed once for
each. A record applies to every later check with no argument. A record that
does not parse, that names a reference an earlier record already names, or
that names a reference a gate change entry accounts for in every pipeline
it ran in, is listed as malformed. A ledger with no
`## Ordinary removals and renames` section is refused, as one with no
`## Gate changes` section is.

The same claim can be passed for one check with `--removed` or `--renamed`,
as the reference and the full SHA of the commit, split at the last `=`.
Quote it, since reference text holds `|`. A removal also lowers its lane's
expected count; a rename does not, since the renamed test still runs in
the lane, and nothing checks that the new name runs:

```bash
mise run measure:check-coverage -- --run 123/1 \
  --removed '<leaf>|<os>|<identity>=<commit>'
```

An argument adds to the records. One making the same claim as a record
counts once, as the argument; one naming a recorded reference with another
commit or kind is refused, naming the record.

A commit is accepted only when the checkout holds it, the baseline commit
does not already contain it, a counted pipeline run's commit contains it,
and it is no CI change: its first-parent diff touches no path under
`.github/` or `tasks/` and not the root `mise.toml`. A CI change goes
through a gate change instead. A record is not applied, rather than
rejected, when no counted run contains its commit yet, as when the checkout
does not hold it; its reference is then judged by the runs. Any other
broken rule rejects a record or an argument, and its reference is missing.

A record, though not an argument, is also held to one more rule, that it
changes the test file: the first-parent diff touches the file that held
the reference's test, found from the test's identity by its lane's test
layout:

- The pytest layout, used by the pytest lanes, takes the identity's text
  before its first `::`, from the repository root.
- The Vitest layout, used by `test:unit:frontend`, takes the text before
  the first ` > `, under `cli/visualiser/frontend/`.
- The Playwright layout, used by the Playwright lanes, takes the spec, the
  second ` › ` field of `[<project>] › <spec> › <titles>`, under
  `cli/visualiser/frontend/`.
- The nextest layout, used by `test:unit:cli`, finds the file in the first
  parent of the recorded commit. The package in `<binary> <test path>` is
  mapped to its crate's directory through that tree's `cli/` workspace
  manifests, and the binary names a library, a binary or an integration
  test in Cargo's default layout. The file is the deepest that the tree
  holds among the target's root file and the files of the test path's
  modules beside it. Of several root files the tree holds, the one most
  particular to the target is its own: `src/bin/<name>/main.rs`, then
  `src/bin/<name>.rs`, then `src/main.rs`, and for an integration test
  `tests/<name>/main.rs`, then `tests/<name>.rs`. When the tree holds none
  of them, the modules beside all of them are searched.
- The libtest layout, used by the visualiser's `cargo test` lanes, takes
  the target's root file from `<root file> <test path>`, under
  `cli/visualiser/server/`, and searches its modules in the first parent
  of the recorded commit as the nextest layout does, reading no manifest.

The file a nextest or libtest search finds must also hold the test
function's name, as a whole word, or the test's file cannot be located.
This refuses a commit made after the test's file was deleted, for which the
search finds only an ancestor module's file. The search has three limits:

- A `path` set on a `[[bin]]` or `[[test]]`, and a `#[path]` module, are
  not followed. A test reached only that way is looked for in Cargo's
  default layout, so its record is normally rejected.
- An inline module can share its name with another target's file, since
  targets share `src/` and `tests/`. That file is then searched instead of
  the one with the inline module, so the test's correct record is rejected.
- The name is matched as text, not read as Rust. A file that holds the same
  word for another reason, such as a second test of that name, can still be
  taken for the test's file.

Every other lane has no known layout, and a record in one, or in a lane the
table does not name, is rejected by "changes the test file" with a reason
saying the lane has an unknown test layout. A record whose identity does not
fit its lane's layout, such as a pytest identity with no `::`, a Playwright
one with no title, a nextest one naming no crate of the workspace or a
libtest one naming no Rust source file, is rejected by the same rule with a
reason saying why it does not fit. A nextest record of a commit later than
the one that renamed or removed its crate is rejected this way too. A
nextest or libtest record is also rejected by the rule when the test's file
cannot be located, because the tree holds none of the files the test could
be in, the file found does not hold the test's name or, for a nextest one,
the tree's workspace cannot be read. Each lane's layout is decided in
`tasks/shared/baseline_coverage/test_layouts.py`.

A gate change's author records, in the same change, every ordinary removal
or rename the check lists as missing, and records a reference that a CI
change removed or renamed in a gate change entry for that change.

**The report.** It lists the runs counted, listed apart and not read, the
"Malformed ledger entries" with the section each is in, the named commits
with each one's verdict (accepted, rejected or not applied, with its
reason) and its origin (an argument, or the record it is recorded in), the
readings not reported that could hide a test or check, the missing
references and checks with their reasons, the lanes whose count fell below
the count expected after the gate changes and accepted removals, and the
checks not run at the baseline. `--mapping` also prints how every baseline
reference and check is accounted for, naming the record a named commit is
recorded in, and `--json` prints the versioned document
(`schema_version` 2) instead. It exits 1 when it lists a missing reference,
a missing check, a fallen lane count, a malformed entry or a run not read;
runs listed apart, checks not run at the baseline and records not applied
alone leave it at 0. A refusal (no `--run`, a run attempt named more than
once, an unreadable inventory, ledger, `--removed` or `--renamed`, an
argument that conflicts with a record, a baseline commit the checkout does
not hold, or a checkout whose history cannot be read) exits 1 naming its
remedy. A `--run` that does
not parse is listed under the runs not read.
Every invocation writes `API requests: <n>` to stderr.

**Fetching pull-request heads.** A pull-request run's commit is often not in
the checkout, and such a run is listed apart until it is fetched. In a git
checkout:

```bash
git fetch origin '+refs/pull/*/head:refs/remotes/origin/pull/*'
```

In a jj workspace, which has no `.git` of its own:

```bash
git --git-dir="$(jj git root)" fetch origin \
  '+refs/pull/*/head:refs/remotes/origin/pull/*'
jj git import
```

`jj git fetch` does not fetch `refs/pull/*`, and `jj git import` makes the
fetched commits visible to jj's revsets.

##### Release estimate

`measure:estimate-release` estimates the time from release approval to
publication from saved Main runs:

```bash
mise run measure:estimate-release -- --run <run-id>[/<attempt>] \
  [--run <run-id>[/<attempt>] ...] [--workflow <path>] [--allowances <path>] \
  [--offline] [--copies <root>] [--signatures <path>] \
  [--repository <owner>/<name>]
```

**The release path.** It reads the workflow file (default
`.github/workflows/main.yml`, the checked-out file; it never reads a commit
through VCS) and walks from the `approve-release` job's approval up to and
including the `release` job. Where the path branches, the report counts the
longest chain of jobs, judged by the times of their timed steps, and marks
the jobs off it; a tie counts the job first in the workflow. While any step
has no time, filling it in may change which chain is counted.

**Matching steps.** Each `--run` is a `<run-id>`, or `<run-id>/<attempt>`,
and is read the way `measure:ci-run` reads it. A path step takes its time
from the `prerelease` job's steps in those runs, matched by what the step
does rather than its name:

- a `run` made only of `mise run` invocations, split on new lines and `&&`,
  by its tasks in order, arguments included, with ` ::: ` separating the
  tasks of one parallel invocation;
- a `uses` step by its action without its version or inputs;
- any other step by its command text.

A matched step takes the median of every recorded execution of the matching
prerelease steps, from runs whose prerelease job succeeded, whether or not
the run qualifies. A step running several tasks that each match a
prerelease step takes the sum of their medians. A step its own `if:` skips
on every Main run, with the same `if:` on its prerelease match, both in the
workflow file and in the workflow each run ran under, counts as zero and is
named as skipped by its condition. A skip recorded under any other `if:`
leaves the step without a time. The runner-speed probe is excluded and
named. A step with no recorded time marks the estimate incomplete.

**Allowances.** A release-only step, one matching no prerelease step, takes
its allowance from `tasks/shared/ci_timing/release_step_allowances.toml`
(or `--allowances`). The file is strict TOML at `format_version = 1`, and
each `[[allowance]]` names its step by one of `tasks` (a list of task
names), `action` or `command`, and gives its `seconds` as a quoted positive
decimal string. Each is backed by exactly one of two tables:

```toml
[allowance.citation]
run = "<run-id>/<attempt>"
job = "<job name>"
step = "<step name>"
measured_seconds = "<the step's time in that run>"
why = "<why this measurement stands in>"

[allowance.acceptance]
accepted_by = "<who>"
why = "<why the figure is accepted>"
```

A cited allowance counts only while the cited job succeeded, the re-read
measurement equals `measured_seconds`, and the allowance lies within 5% of
it. The cited run is re-read from the same copies root, so its saved copy
must sit in the `--copies` root given. A cited run that cannot be read
leaves its step incomplete and says how to restore the copy. A release-only
step with no allowance is listed under "Incomplete" with a citation stanza
to paste into the file; an allowance no release-only step uses is listed as
unused.

**The report.** It opens with the total in minutes beside the 10-15 minute
aim, which any total of 15 minutes or under meets. When any path step has
no time it opens with `INCOMPLETE` instead, the total as "at least", how
many of the counted steps (the probe aside) are timed, and how many have no
time, with any untimed step off the counted chain counted apart. Either way
it says how much of the total comes from allowances. It lists every path
step with its source and its time in minutes and seconds, an allowance's
source opening with `allowance:` and its `why`; then what is incomplete,
the unused allowances, and each run read with its qualification and
whether its prerelease job succeeded.

It states what the estimate assumes: each matched step takes as long as the
prerelease job's run of it, even after earlier work in the same release
job, so the post-stable `prerelease:prepare`, which follows
`release:prepare`'s compile in the same job and `target/`, is timed as a
first compile, which no release has measured. It ends with what the
estimate leaves out: job setup, post steps, the runner queue, the wait for
the `accelerator-release` lock, and the `approve-release` job after its
approval, its runner's setup and its steps.

An estimate, complete or not, exits 0, as every `measure:*` command that
reports a measurement does; only a check (a `check-*` command, or a
`--check` run) exits 1 on what it finds. A caller that must refuse an "at least" figure reads the
`INCOMPLETE` in the first line. A refusal (no `--run`, a run that cannot be
read, an unreadable workflow or allowances file, or a workflow with no
release path or no `prerelease` job) exits 1 naming the fault. Every
invocation writes `API requests: <n>` to stderr.

### The eval namespace

An `eval:*` task judges a skill's behaviour through headless `claude -p`
sessions, so it needs the claude CLI, network egress and model usage. Every
eval is in **neither** the aggregate `check`, the bare `default` task nor the
`test` roll-up. A transitive-closure guard in `tests/unit/tasks/test_mise.py`,
keyed on the `invoke eval.` run string, enforces that for any new eval task.
The `test:integration:eval-fixtures` lane, not an eval, runs the reference
corpus's pre-flight: with the debug CLI builds and no model, it checks that
every variant of `skills/research/research-topic/evals/` validates and that
every scenario reaches the gate and setup it declares.

#### eval:citing-once

`eval:citing-once` checks that composers and `synthesise` follow the
citing-once rule (`skills/research/outputters/citing-once/SKILL.md`) across
36 sessions. Run it after changing the rule, a carrier (the `composer` agent,
`synthesise`, or the finding outputter), or the model.

- **Dev toolchain.** Sessions and the judge run the working tree's debug builds
  of the launcher and the `corpus` and `research` sub-binaries
  (`tasks/eval/toolchain.py`), since `synthesise` calls subcommands a released
  binary may lack. The launcher runs them only beside the gitignored
  `.accelerator-dev-launcher` marker, the operator's consent to unverified
  binaries: a run refuses without it, though a `--check-only` re-judge starts no
  session and does not need it. The task never creates or removes it, and
  reminds you to remove it, since `mise run` fails while it exists. A session's
  `PATH` starts with this checkout's `bin/`, so an installed launcher earlier on
  it, such as a `~/.local/bin/accelerator` link, cannot run a released CLI in
  its place.

- **Fixtures** live beside the rule, in `evals/*.json`: each composition lists
  its criteria, each criterion its citations, the note or finding each sits
  in, and the entries it expects. The unit suite runs the rule's reading
  (`tasks/eval/documents/rule.py`) over every fixture, so a fixture whose
  criteria share a source, or that the rule does not predict, fails `check`
  rather than a paid run.
- **Sessions** load this repository with `--plugin-dir` and disable the
  installed `accelerator@atomic-innovation-prerelease` through `--settings`,
  so the working tree's agent, skills and rule are the ones under test.
  Composer sessions spawn `accelerator:composer` as `conduct` does;
  `synthesise` sessions run `/accelerator:research-topic synthesise`.
- **Judging** compares every written Sources entry with the predicted one, title
  to block, and checks the log: a composer reads the rule and runs no
  command, and `synthesise` reads the rule with `Read` before writing
  `synthesis.md` and spawns nothing. Each output must also pass
  `accelerator corpus frontmatter validate`.

`--family C1,S2` narrows a run, `--jobs` sets how many sessions run at once,
and `--check-only --out <dir>` re-judges a finished run without spending
anything. Projects, logs and `results.json` go to `--out`, or a new temporary
directory.

#### eval:ask-and-report

`eval:ask-and-report` checks research-topic's `ask` and `report` verbs across
131 multi-turn sessions over a reference corpus, in about 20 minutes at the
default `--jobs 6`. Run it after changing either verb, the consulting steps
they share, the citing-once rule or the model.

- **Fixtures** live under `skills/research/research-topic/evals/`: a project
  holding the `llm-agent-planning` set, two variants overlaid on it, and
  `scenarios/*.json`. Each scenario names its setup, the gate it reaches, and
  its turns: the reply each sends and what each must show. `check` cannot
  build a project, so the `test:integration:eval-fixtures` lane runs the
  pre-flight with the debug builds: every variant validates, every scenario
  reaches its gate and setup, every Sources expectation is the rule's merge,
  every freshness refusal names `consultable`'s mismatches, and every new
  report takes `report-path`'s path. The task runs the same pre-flight first.
- **Sessions** are one `claude -p` conversation each: the opening turn runs
  the verb under a pre-assigned `--session-id`, and each later turn sends a
  reply with `--resume`. The harness snapshots the project after every turn.
  - The dev toolchain runs as for `eval:citing-once`, so the
    `.accelerator-dev-launcher` marker must exist for the run and be removed
    after it: `test_dev_launcher_marker_is_gitignored_and_unshipped` fails
    `mise run` while it exists.
  - Every turn loads project settings only (`--setting-sources project`) and
    no MCP server (`--strict-mcp-config`). Its `--allowedTools` is the skill's
    declared grant, its `${CLAUDE_PLUGIN_ROOT}` filled in, less `research
    fetch`, re-passed on every turn since a skill's own grant lasts one
    query. It holds no `Skill`: the opening slash command loads the skill
    without one, so a turn holds no more than a user's session would.
  - Sessions inherit the environment and config dir unless `--config-dir`
    names one. Under project-only settings, authenticate with that config
    dir's own login or provider variables exported in the shell;
    authentication in user settings (`apiKeyHelper`, an `env` block) does
    not load.
- **Judging** matches the fixed lines the skill prints
  (`tasks/eval/ask_and_report/formats.py`), with no model-graded judge. Each
  turn's criteria (`verdicts.py`) read its text, events and snapshot diff.
  Every turn also meets the global checks (`checks.py`): no `Grep`, `Glob`
  or `LS` search, no read outside the set but the rule, no other skill or
  plugin, no spawn, coverage only after reading the rule, writes only where
  declared, no permission denial, and only one simple command from a strict
  Bash allow-list. A broken check ends the conversation at that turn. Level
  notes are read only to settle a gap, so a scenario declares whether a turn
  reads one (`level_notes`); the canary in the reference corpus's level notes
  marks a turn that repeats one it should not have read.
- **Errored or failed.** A turn is errored when it exits non-zero, times out,
  leaves no log, exit status or snapshot, logs no init event, or ends
  `is_error`. A session that broke a criterion or check is failed; otherwise one
  with an errored turn is errored.

`--family`, `--verb` and `--scenario` narrow a run and combine, `--jobs` sets
how many sessions run at once, `--model` and `--config-dir` reach every turn,
and `--check-only --out <dir>` re-judges a finished run, skipping every gate but
the pre-flight. A filter name that matches no scenario is refused, with the
valid names, before any gate, and a run or re-judge that selects no session
fails rather than passing on nothing judged. Before any session, the task checks
the marker, a Claude Code of at least 2.1.144, the pre-flight, then a one-turn
authentication probe. `--rerun-errored --out <dir>` moves each errored session
aside to `<session>.errored-<n>/` just before rerunning it, so an interrupted
rerun leaves the rest in place, and reruns it with the run's recorded `--model`
and `--config-dir`, refusing on another Claude Code version or on a run that
never recorded its `results.json`. It never reruns a failed session: rerunning
one until it passed would let a 2/3 judgement pass as 3/3. Both keep the run's
recorded settings in `results.json`; a re-judge of a run that recorded none
records empty settings, which constrain no rerun. A narrowed re-judge or rerun
replaces only the sessions it judged.

### The runtime pin guard

`vendor:guard-pins` checks the vendored runtime's pins and trust-anchor
keyring, and files a GitHub issue for each finding. The names line up:
the task `vendor:guard-pins` runs the package `tasks/shared/vendor/pin_guard/`,
which the `runtime-pin-guard` workflow schedules, and every issue it opens
carries the `runtime-pin-guard` label.

- **Networked.** It reads GitHub issues through `gh`, so it is in neither
  `check` nor `default`. A transitive-closure guard in
  `tests/unit/tasks/test_mise.py`, keyed on the `run` string as for `measure`,
  enforces that.
- **Dry by default.** It prints the issues it would open and writes nothing
  unless `--open-issues` is passed, which only `runtime-pin-guard.yml` does.
  It still lists the existing issues, so `gh` must be authenticated.
  `--today <date>` evaluates as of another date and is refused with
  `--open-issues`.
- **Trusted author.** Only issues authored by `github-actions[bot]` count for
  deduplication, so a change to the workflow's token identity needs
  `--issue-author` to match.
- **Issue cap.** More than `--maximum-new-issues` (default 10) new findings in
  one run opens a single `guard-tripped` issue instead, and fails the run. The
  workflow's `maximum-new-issues` dispatch input raises the cap for one run.

Try it against a throwaway repository:

```bash
GH_REPO=<owner>/<throwaway> mise run vendor:guard-pins -- --open-issues --issue-author <your-login>
```

### The ci-experiment namespace

The CI experiment harness (`tasks/ci_experiment/`) measures a change to one
`main.yml` job against the job as it is: it pushes a baseline arm and a
candidate arm as attempt branches `ci-experiment/<slug>/<arm>/<attempt>`,
whose runs repeat the job under test. The experiment drops the job's own
job-level `if:` and `continue-on-error`, so every repetition runs and must
pass: a run concludes `success` only when every repetition job did.

- **`ci-experiment:generate`** prints an attempt's workflow from the working
  copy's `main.yml`, offline.
- **`ci-experiment:push`** pushes an experiment. A first push names
  everything; any later push of the slug takes the base, candidate, job,
  OSes, timeout and cache policy from the slug's history, and refuses a
  value that conflicts with it:

  ```bash
  mise run ci-experiment:push -- --slug aa-check-cli --base main@origin \
    --candidate main@origin --job check-cli --os ubuntu-latest
  mise run ci-experiment:push -- --slug aa-check-cli --arm candidate \
    --repetitions 6
  ```

  A first push may also name the lanes the experiment measures, one
  `--measured-lane <task>` each, as `mise` tasks the CI timing tool knows
  as lanes (`LANE_RUNNERS` in `tasks/shared/ci_timing/lanes.py`); an
  unknown lane refuses. They are recorded on every attempt as
  `Experiment-Measured-Lane` trailers and fixed after the first push like
  the job: a later push naming other lanes refuses, one naming the same
  lanes in any order or none keeps them, and the command that starts a
  new slug carries them. A slug that names none measures no lane. A slug
  that names measured lanes may have a baseline failure outside them set
  aside and re-run once (see **Failed repetitions**). A first push naming
  measured lanes refuses a base whose harness has no
  `tasks/ci_experiment/failed_repetitions.py`
  (`BaseCannotJudgeMeasuredLanesError`), since that harness does not set
  failures aside. Beyond that, the harness of the workspace that pushes
  decides: a newer one refuses a slug any of whose attempts stops at the
  first failed task (see **Failed repetitions**), and an older one ignores
  the measured lanes and pushes such attempts, so a slug begun from a
  newer harness must be finished from one too.

  `--repetitions` (default 5) is a per-arm target of *landed*
  repetitions in one speed class of each stratum the experiment runs on,
  with a cap of three times it per arm. Every push, ubuntu or macOS,
  first waits for the slug's pending repetitions, printing `waiting for
  <n> pending repetitions`, so that each counts where it lands. It then
  places each landed repetition's job, admitted by its stratum as
  `measure:compare-ci` admits it, in a class of the committed calibration
  (`tasks/shared/ci_timing/runner_speed_calibration.toml`; a stratum it
  does not calibrate is one class). In each stratum whose target is not
  met in any class, the class topped up is the one with the smallest
  shortfall summed over the arms (the faster on a tie), and each arm
  pushes its largest shortfall over those strata, up to its room under
  the cap: three times the target less its landed repetition numbers,
  whatever their class or OS. A repetition that did not land takes no
  room; one that landed but is left out for its speed, unclassified or
  beyond the class spans takes room and lands in no class. Every push
  opens with its target line (`target: 5 landed repetitions per arm in
  one speed class of each stratum, at most 15 per arm`, or for an A/A
  experiment `target: 5 landed repetitions per arm`), and each step
  prints each stratum's class counts per arm with the calibration's path
  and sha256. A per-class target below the 5 runs per arm that
  `measure:compare-ci` judges a class by is pushed, but the target line,
  and the report when it is met, warn that compare-ci will call every
  class too thin. A slug begun before speed classes changes meaning on its
  next push: its `--repetitions` becomes this per-class target.

  When no named arm has anything to push, the push says why and exits 0:
  the target is met in a class of every stratum ("to add more, raise
  `--repetitions`"); or `nothing to push for <arm>; the <other> arm can
  push <n>: <command>`, the command pushing that arm; or `cap reached (<cap> per arm): the experiment cannot be
  judged at this target`, with the class counts and a short-form command
  whose `--repetitions` gives every short arm room for its shortfall at
  that target. At the cap, record the experiment as too few runs, or raise
  `--repetitions`, and with it the cap, with that command. Two refusals stop the top-up, exiting 1:
  `RepetitionsCannotBePlacedError`, when an arm has at least the target
  of landed repetitions in a stratum since the last one placed there (or
  since the first, when none was), a repetition with no job on the
  stratum's OS counting among them, naming the commonest reason and its
  remedy: recalibrate with `measure:calibrate-speed` for an entry on
  another probe or runners beyond the class spans (and for runners
  between the spans, if it persists); for arms that ran another probe,
  push from a workspace whose probe matches the arms', or start a new
  slug from a base that runs the current probe; for arms begun before
  the probe, which print no runner speed line, finish the slug from a
  workspace at its base or start a new slug; fix the probe for one that
  did not measure; start a new slug with the calibrated `--os` for a
  runner label not calibrated, or once runners of the stratum's CPU
  count are back for runners off it; look in a repetition job's log for
  its logical CPUs line when no CPU count is reported; and otherwise
  read the run with `measure:ci-run`. And `RepetitionsNotLandingError`,
  when an arm's last 3 attempts in one invocation landed nothing.

  An experiment whose `--base` and `--candidate` are the same commit, an
  A/A experiment such as a calibration, a probe check or a noise check,
  keeps the landed count instead, printing `A/A experiment: counting
  landed repetitions, not speed classes`: it tops each arm up to
  `--repetitions` repetitions landed or pending, with no cap beyond it,
  and places nothing, since it measures the runners the classes are
  drawn from. A repetition has landed when its attempt's run was
  not rejected by its gate, cancelled as a whole or failed to start, and
  every job of the repetition (one per OS) concluded `success`. It is
  pending when its attempt was pushed under 5 minutes ago and has no run
  listed yet, or its run is in flight and one of its jobs is queued, in
  progress or not yet listed; a push waits for a pending repetition, so it
  is not pushed again unless it ends without landing, and a dry run, which
  does not wait, counts it toward an A/A target but in no class. Every
  command prints the two counts apart, under "landed" and "pending". A
  repetition whose jobs were cancelled, skipped or
  missing from a completed run is owed again, and so is a failed one that
  is set aside; any other failure rules the slug out (see **Failed
  repetitions**). A push pushes only what each named arm lacks, so
  re-running any push of a slug resumes it after an interruption, a
  rejected attempt, a partial pair, or a repetition cancelled, skipped,
  missing from its run or set aside, unless a failure rules the slug out;
  a repetition number is never reused. `--dry-run` reads everything, waits for nothing,
  pushes nothing, and prints each attempt it would push, each re-run it
  would mark (`would re-run baseline rep 3 of run <id> as rep 12`), and
  the headroom against every budget limit.
- **`ci-experiment:runs`** lists each attempt with its repetitions, run,
  status and, for a run its gate rejected, the rule or limit the gate
  named, then each arm's landed repetitions and how many are pending. For
  an attempt whose run passed its gate or is in flight and has a
  repetition that did not land, the line adds how many landed and how many
  are pending, and each that did not land, with its reason (`cancelled`,
  `failed`, `skipped`, `missing`) and job. `cancelled` also covers any
  other unsuccessful conclusion, such as `neutral` or `action_required`,
  and a job a completed run left unfinished; when what GitHub showed
  differs from the reason, it follows in brackets, as in
  `rep 2 cancelled [action_required]`. A rejected, cancelled or
  failed-to-start attempt lands none of its repetitions, as its run status
  says, and its line names only a repetition that failed. For a slug
  with measured lanes it then prints each set-aside as the push does,
  each failure held while its run is in flight, and, per arm, the runs
  that count (the completed runs with a landed repetition and no
  set-aside job), any run holding a set-aside job beside landed
  repetitions apart from them, with its set-aside jobs (both are the runs
  to give `measure:compare-ci`, the latter with `--set-aside` for each job
  listed beside it; see **Failed repetitions**), and the arm's set-aside
  job IDs, and names each failure that rules the slug out, a run re-run
  on GitHub included, with its reasons, as `ruled out: ` and the line the
  push's refusal gives it. For a slug naming no measured lane, any
  failure rules the slug out, and only its attempt's line names it. When
  a failure rules the slug out, the output ends by saying the push
  refuses the slug, and that the next step is to fix the task and start
  a new slug.
- **`ci-experiment:quota`** deletes cache entries under the experiments'
  key prefix, `ci-experiment-`, least recently used first (the oldest
  created among ties), until they total at most 20 × 10^9 bytes. It prints
  what it deleted, the slugs that lost entries (record an eviction that
  touched a running experiment in the ledger) and the prefix's total after,
  and touches no entry outside the prefix. `--dry-run` prints what it would
  delete and deletes nothing.

Agents drive experiments only through `ci-experiment:push`. A branch pushed
by hand skips the pre-check, and its in-run gate is no barrier: the gate
runs the harness from the very tree it judges, so a hand push can edit the
gate, or drop the gate job, and nothing in the run would notice. The gate is
a safety net against mistakes made through the push command. What keeps an
experiment away from the release secrets is the `publish` environment,
which admits deployments from `main` alone (checked live; the release
secrets live only there, and the pre-check refuses any push while the policy
is looser), together with who may push to the repository. The networked
commands push through jj with the user's SSH key and read GitHub with the
user's `gh` login, so they are in neither `check` nor `default`; a
transitive-closure guard in `tests/unit/tasks/test_mise.py`, keyed on the
`run` string, enforces that. The package lives in `tasks/ci_experiment/`
rather than `tasks/shared/` because the gate runs a copy of it alone, so it
may import nothing outside itself.

**The pre-check and the gate.** Before pushing, the command refuses a base
not on `main@origin` (run `jj git fetch` if `main` moved), a candidate that
does not descend from the base, an attempt tree whose `tasks/ci_experiment/`,
`pyproject.toml` or `uv.lock` differs from the base's (land such a change on
`main` first, then experiment on its use), and a base whose gate modules
differ from the harness running the push (push from a jj workspace at the
slug's base, or start a new slug). It then runs the guard over every
experiment workflow in each attempt tree, checks that the `publish`
environment admits deployments from `main` alone, and applies the budget to
the live Actions state with every planned run counted. Every run's first
job, `experiment-gate`, applies the guard and the budget again. It runs
`python -E -s -m ci_experiment.gate` from a copy of the package in the
runner's temporary directory, not `python -m tasks.ci_experiment.gate` from
the workspace, so neither the rest of `tasks/` nor the candidate's mise and
uv configuration can change what the gate runs. mise never reads the
candidate's config: the gate's directory sits beside the checkout, not
under it, and no gate step runs mise in the checkout or reads its
`mise.toml`. Trust is not what keeps it out: `jdx/mise-action` exports
`MISE_YES=1`, which trusts any config mise reads. The guard refuses a job
whose condition calls any status function (`success()`, `failure()`,
`always()`, `cancelled()`, in any case), since naming one drops GitHub's
implicit `success()` check, and refuses reusable workflows and local
actions, whose code it cannot see.

**The runner speed probe.** The generator refuses a job under test with
`RunnerSpeedNotProbedError` unless the step straight after its CPU-count
step runs `mise run host:runner-speed` in its one form: `name`, `run` and
`timeout-minutes: 2`, with no `if:` and no `continue-on-error`. Without it,
the job's repetitions could not be placed in a runner speed class. The job
is read from the arm's own `main.yml`, so a slug begun from arms that predate
the probe is refused on its next push; finish it from a workspace at its
base, whose generator does not require the probe, or start a new slug. An
experiment may name the same commit as `--base` and `--candidate`: such an
A/A experiment measures the runners themselves.

**The job token's withdrawal.** The generator refuses a job under test with
`JobTokenNotWithdrawnError` when one of its `jdx/mise-action` steps leaves
mise a GitHub token off `main` and the step straight after it is not
"Withdraw mise's copy of the job token". Only a `github_token` that is
blank, or blank off `main` (`${{ github.ref == 'refs/heads/main' &&
secrets.GITHUB_TOKEN || '' }}`), needs no withdrawal. Any other value is
refused, and so is a step that leaves the input out, since the action then
falls back to `${{ github.token }}`. A slug begun from arms whose mise step
leaves the input out is refused on its next push: start a new slug.

**The budget.** At most 1 macOS experiment job at a time (2 off-peak), 5
concurrent experiment jobs, 60 experiment runs a UTC day, and 2 experiment
runs in flight. macOS job-hours are not limited: the repository is public,
so its runner minutes are free. Experiments pause while a real run has a
job queued for over 3 minutes or a macOS job queued or running, and while 3
or more real runs are in progress. These rules admit an attempt; nothing
stops one already running. So macOS experiments always yield, as below.
A slug begun from a base that still limits macOS job-hours keeps that
base's limit of 4 a UTC day, since it is pushed from a harness matching its
base. Its old gate counts the macOS hours of every experiment run that day,
newer slugs' included, so once they pass 4 hours its macOS attempts are
refused until 00:00 UTC; start a new slug to drop the limit. A newer
harness names such a rejection's `DAILY_MACOS_JOB_HOURS` as transient.
Likewise a slug begun from a base that allows 24 experiment runs a UTC day
keeps that limit. Its gate counts every experiment run that day, newer
slugs' included, so once 24 are used its attempts are refused until 00:00
UTC; start a new slug to take the limit of 60.

**macOS single repetitions.** A job under test on macOS is always pushed as
single-repetition attempts, at any time of day, so each holds its macOS
runner for one repetition and the gate is checked again before the next.
Off-peak and within the macOS concurrency limit, both arms run side by
side, an attempt each. Otherwise the command alternates, the arm with the
larger push first (baseline on a tie). Each attempt is pushed only after
the previous ones' runs have finished; an arm at its cap, or with no
shortfall in its class, is not picked while the other can push. It polls
each run every 30 seconds without holding the push lock, and gives up on a
run not listed within 5 minutes of its push or not complete within its
plan's duration plus 30 minutes. Every push, on any OS, that finds one of the
slug's attempts still in flight waits for that run first. A macOS
command, or any push behind a run in flight, can take hours, so run it in
the background with its output in a file; each line is stamped with UTC time
and each arm's landed repetitions:

```bash
nohup mise run ci-experiment:push -- --slug aa-test-unit \
  --base main@origin --candidate main@origin --job test-unit \
  --os macos-latest > aa-test-unit.log 2>&1 &
```

It stops, naming the reasons and the command that resumes it, when a gate
rejects an attempt or a run is cancelled as a whole, and every poll counts
against the API-request limit. A repetition cancelled for want of a runner
does not by itself stop the push: it is owed again. But after 2 waits in a
row in which every run waited on completed with no repetition landed and
one or more cancelled, the push stops with exit 75, naming the likely
runner shortage and each cancelled job, rather than spend the hour's API
requests, which every `ci-experiment` command and every other reader of
the token shares. The count is of waits, not attempts: a wait can hold an
attempt of each arm, side by side or found in flight, so up to 4
attempts, each spending one of the day's experiment runs, can be lost
before it stops. Re-run it once the repository's queued jobs have cleared
(`gh run list --status queued`); a re-run starts the count afresh, so it
stops again after 2 more such waits.
Each line after a run names the repetitions that did not land, with
their reasons and jobs, so a `cancelled` line warns of a possible runner
shortage before the push stops for it.

It also stops for good on a failure that rules the slug out (see **Failed
repetitions**).

**Caches.** An experiment restores `main`'s cache entries under the keys
`main` computes and saves nothing, unless its first push passes
`--save-caches`. A saving experiment, for a hypothesis about saving
(PP-1017, PP-1016, PP-1028), rewrites every cache step's key to start with
`ci-experiment-<slug>-<arm>-` followed by the step's own key or prefix, so it
restores and saves only within its own prefix and starts cold. GitHub
scopes a saved entry to the branch that saved it, so the isolation is per
attempt branch: a top-up attempt starts cold again, and within one attempt
a later repetition may restore an earlier one's entries, which is why a
saving experiment runs one repetition at a time. Before pushing a saving
attempt, once every other check has passed, the push trims the prefix to
its quota as `ci-experiment:quota` does. The guard refuses a cache step that
saves outside the prefix, but a `run:` step could still save through the
runner's token; the guard does not look inside scripts.

The repository's Actions caches share one storage limit, and GitHub evicts
the least recently used entries, `main`'s included, once the total passes
it. So a saving push, and only a saving push, first reads the repository's
cache usage and storage limit (two counted requests, the limit read in
units of 10^9 bytes) and waits, exiting 75, until the usage plus the
experiments' 20 × 10^9-byte quota fits within the limit, so that a saving
experiment can never push the repository over it. The refusal names the
usage, the limit and the headroom needed; tidying the repository's caches
(PP-1017) frees room. Its dry run reports the reading and whether a saving
push would be admitted. A restore-only push reads neither.

**API requests.** The harness makes at most 1,000 GitHub API requests an
hour, counted in a record every workspace on the machine shares, at
`${XDG_STATE_HOME:-~/.local/state}/accelerator/ci-experiment/<owner>/<repo>/api-requests.json`.
One push runs at a time per repository, under a lock beside the record; a
second command reports that it is waiting for the lock. A push whose run
listing reaches the limit still exits 0: its attempts were pushed and count
as pending. A push's history costs one request per attempt, and one per
page of up to 100 jobs for each run in flight or completed with a
conclusion other than `success` or `startup_failure` (pages are read until
one holds fewer than 100, so a run of exactly 100 jobs costs two);
`ci-experiment:runs` costs the same plus one for each rejected attempt's
gate reasons, and, for a slug with measured lanes, reads each completed
run holding a failed repetition as a push does (below). A push of an experiment that is not A/A also reads each
completed run with a landed repetition through the CI timing tool, saving
its copy under `.accelerator-measure/ci/` (about four requests a run: its
attempt, each page of its jobs, its logs and its workflow file, with
per-job logs for a run awaiting approval); a run whose copy is saved is
never fetched again, by this push or a later one. Those requests count
against the same hourly limit, and a step that reaches it while reading
pushes nothing. A push of a slug with measured lanes, A/A slugs included,
also reads each completed run holding a failed repetition in the same way,
about four requests a run not yet saved, to judge the failure. Polling a
run, and listing a freshly pushed run, cost one
request while the run is in flight, plus one per page of up to 100 jobs
once it has completed with a conclusion other than `success` or
`startup_failure`.

**Failed repetitions.** A repetition job concluded `failure` or
`timed_out`, in either arm and in any run, in flight or completed,
cancelled runs included, has failed. For a slug that names no measured
lane, any failure makes every `ci-experiment:push`, dry runs included,
refuse with exit 1, naming the attempt, its run, the repetition and the
job; for a run still in flight it adds that `gh run cancel <id>` stops it.

*Running every task to its end.* Unlike PR and `main` CI, an experiment
repetition job runs each of its single-line `mise run <task…>` steps,
other than the CPU count report and the speed probe, as `mise run
--continue-on-error <task…>`, so a task that fails does not stop the
others, and a measured lane runs to its end beside an outside-lane
failure. mise still exits non-zero when any task fails, so the step fails
and the job concludes `failure` as before; only the tasks that would have
been stopped run on. A failed job therefore runs longer, within its
timeout; one that overruns it concludes `timed_out`. A job in which no
task fails runs exactly as before, so a landed repetition's figures are
those it would have had without the flag, and both arms share one job
definition. A slug begun from a harness whose repetition jobs stop at the
first failed task is finished as it began: a push from a newer workspace
refuses with `BegunStoppingAtTheFirstFailedTaskError` (exit 1); finish it
from a workspace at its base or start a new slug.

*Set aside and re-run once.* For a slug that names measured lanes (see
`--measured-lane`), a failure in a completed run is judged from the run's
record, read through the CI timing tool. It is set aside when every job
the run's listing reports failed has a record that concluded `failure`
and attributes the failure to one of the job's task steps (those that ran a
`test` task through `mise run`, or the last `mise run` step of a job that has
none), names at least one failing task, each with a failing test, and no
measured lane, and shows every measured lane succeeded in a task step with its
`Finished in` time; it is in the baseline arm; it is not itself a re-run; and
the slug has set aside fewer than 3 repetitions before it. Each repetition is
set aside at
most once. Anything else rules the slug out: a measured lane that failed
or is not shown to have passed (one the job never ran included), a
timeout, a failure in any step but the task steps (set-up, the CPU count
report or the speed probe), a record that cannot be read or does not hold
the failed job as the listing reports it, or that names no attribution,
failing task or failing test, the failure of a re-run, any failure in the
candidate arm (no record of each task's sources exists, so no failure can
be shown to lie outside the candidate's changes), and a 4th set-aside.
Any run of the slug re-run on GitHub (its listing shows an attempt after
the first) rules the slug out too, whether it failed again, succeeded or
is still running: only the harness re-runs a repetition, and a record
already saved describes the attempt it was read from, not the latest.
The refusal (`RepetitionRulesOutTheSlugError`, exit 1) names each
failure's attempt, run, repetition, jobs and every reason it met, why a
record could not be read, and for a failed re-run the run it re-ran; a
run re-run on GitHub it names by its attempt and run, with the attempt
GitHub is on.

A failure in a run still in flight is held: the push prints `held:
<arm> rep <n> failed in run <id>, still in progress; judged once the run
completes`, waits for the run, and judges it then; a dry run lists no
attempt for the arm. A failure in flight whose listing alone rules it out
(a timeout, the candidate arm, a re-run, or the cap already reached) is
ruled out at once.

A set-aside repetition, every one of its jobs on every OS, the passing
ones included, lands in no class and takes no place toward the target or
under the cap. It is owed again like a cancelled one, but re-run only
when its arm is topped up: an arm that has met its target reports it and
does not re-run it. The attempt that pushes the re-run marks it with an
`Experiment-Re-run: rep <m> re-runs rep <n> of run <id>` trailer; a
re-run that does not land is owed again and keeps its marking. Each
set-aside is printed once per command as `set aside: <arm> rep <n>, run
<id> job <job-id> (<job name>): <task> (<test>)…; re-run: not yet pushed
| owed again (rep <m> <standing> in run <id>) | rep <m> failed in run
<id> | rep <m> pending | rep <m> in run <id>`, and the push prints each
re-run as it pushes it. A re-run that failed rules the slug out, so it is
not owed again. A set-aside attempt lands nothing, so it counts toward
the 3 attempts in a row that stop a push.

A set-aside job's figures are used in no figure the harness or
`measure:compare-ci` reports. On macOS each run holds one repetition, so
leaving the set-aside run out of the arm's runs suffices. A run that holds
a set-aside job beside landed repetitions (only on an ubuntu-only slug) is
compared all the same: give that run to `measure:compare-ci` with
`--set-aside` for each of the job IDs listed beside it on the `<arm> runs
holding a set-aside job` line of `ci-experiment:runs`, and record it under
**Run IDs per arm** in the ledger. The arm's `set-aside jobs` line also
names jobs of runs not given, which `measure:compare-ci` refuses.

*Starting again.* A failure that rules the slug out stays in its history,
so the slug can no longer be pushed: fix the cause, then start a new
slug; the refusal ends with the first-push command for one. That command
keeps the recorded base and puts `<fixed-candidate>` where the fixed
candidate goes, or, when the baseline failed, `<fixed-base>` and
`<candidate-on-fixed-base>`; it carries each `--measured-lane`, and
passes `--timeout-minutes` only when the job sets no timeout of its own,
since a fix may change one the job sets. A failed candidate task rules
the candidate out; a failed baseline task that is not set aside leaves
the experiment without a valid baseline.

A push already waiting on a run reads no jobs while the run is in flight,
so it sees a failure in the middle of a run only once the run completes;
a new push, or `ci-experiment:runs`, reads the jobs of a run in flight and
sees it sooner. An attempt pushed by an older harness may still mark its
repetition jobs with GitHub's job-level `continue-on-error`: its run can
then conclude `success`
with a repetition failed, and since the jobs of a successful run are not
read, that failure goes unseen. `ci-experiment:runs` does not refuse.

**Exit codes.** A refusal that clears by waiting exits 75: a budget limit,
the request limit, too little room under the repository's cache limit for
a saving push, a GitHub read that timed out, met a network failure, a rate
limit or a 5xx answer, an origin jj could not reach or that gave no answer
within 5 minutes, a run not listed or not complete in time, a partial
push, or 2 waits in a row in which every run waited on completed with no
repetition landed and one or more cancelled (a likely runner shortage). Re-run the
same command later; a refusal that can name a narrower
command that resumes prints it. A refusal that needs a change exits 1: a guard rule, an
unsupported job, OS or timeout, a job under test that does not probe its
runner (`RunnerSpeedNotProbedError`), the trust boundary, a loosened
`publish` policy, conflicting flags, an unknown measured lane
(`UnknownMeasuredLaneError`), attempts of a slug recording different
measured lanes (`MeasuredLanesDisagreeError`), an unknown slug, a run cancelled as a
whole, a failure that rules the slug out (see **Failed repetitions**;
`FailedRepetitionError` for a slug naming no measured lane,
`RepetitionRulesOutTheSlugError` otherwise), a re-run marking that marks
no failed repetition (`UnmatchedReRunError`), a slug begun stopping at
the first failed task pushed from a newer harness
(`BegunStoppingAtTheFirstFailedTaskError`), measured lanes named from a
base whose harness does not set failures aside
(`BaseCannotJudgeMeasuredLanesError`), landed repetitions none of which can be
placed in a speed class (`RepetitionsCannotBePlacedError`), 3 attempts of
an arm in a row that landed nothing (`RepetitionsNotLandingError`), a
calibration or failure-signatures file that cannot be read, a missing
`gh` or `jj`, a `gh` login that is missing or refused, any other 4xx
answer, or a push `origin` refused. A
gate's rejection exits 75 when every reason it named clears by waiting, and
1 otherwise. A gate that failed without
naming any reason reached `NO_VERDICT` and also exits 75, but its cause can
be deterministic: a harness defect, or a base that predates a gate fix,
fails every attempt the same way. Read the gate job's log before
re-running, and do not leave a retry loop pushing through it. A
runner-shortage stop also exits 75, but each re-run pushes up to 4 more
attempts while the shortage lasts; do not retry it in a loop. "Cap
reached" exits 0, like "nothing to push", since it is a final state and
not a refusal to retry. A dry run exits 0 even when it
marks a limit breached, since it reports headroom.

**Fetching.** A plain `jj git fetch` imports attempt branches as untracked
remote bookmarks. That is harmless: they sit on `main` commits, and jj treats
them as immutable.

**Emergency stop.** First stop whatever agent or loop drives pushes: a
cancelled attempt has not landed, so the next push re-pushes it. Then stop
any running `ci-experiment:push`, background ones included, and cancel the
experiment runs; a cancelled run also stops a macOS push:

```bash
for state in requested waiting pending queued in_progress; do
  gh api --paginate \
    "repos/{owner}/{repo}/actions/runs?status=$state&per_page=100" \
    --jq '.workflow_runs[]
      | select(.head_branch | startswith("ci-experiment/")) | .id'
done | sort -u | xargs -n 1 gh run cancel
```

It pages through every run that has not completed, however many there are.

**Recovery.** A push builds each attempt commit in a temporary jj workspace
named `ci-experiment-<slug>-<arm>-<attempt>`; a resumed push replaces one a
killed push left behind, and `jj workspace forget` removes any other. An
API-request record that cannot be read refuses every push; delete it only
once an hour has passed since the harness's last request, which the refusal
names.

### Criterion constants

The pre-registered numbers a run is judged by, held in lockstep with
`criterion_constants()` in `tasks/measure.py` by
`tests/unit/tasks/test_measure.py`. The work item is authoritative for the
criterion *text*; this block and that function are authoritative for the
*numbers*. Every constant below appears in the function
and every number in the function appears below, so the two cannot drift.

The `darwin-arm64` ceilings are bare-metal figures. The `linux-arm64` ceilings
are VM-scoped and provisional — taken on a native aarch64 guest under
virtualisation — pending a bare-metal or CI-hosted aarch64 confirmation that may
tighten them.

- `RESAMPLES` = 10000
- `CONFIDENCE` = 0.95
- `RATIO_THRESHOLD` = 1.4
- `MEDIAN_TARGET_MS` = 1
- `P90_TARGET_MS` = 2
- `RATIO_TARGET` = 0.0036
- `RATIO_ESCALATION_TARGET` = 0.0018
- `SUPERSEDED_DRIFT_BAND` = 0.005
- `DRIFT_QUANTILE` = 0.95
- `DRIFT_PERMUTATIONS` = 2000
- `BLOCK_A_PAIRS` = 1700
- `BLOCK_B_SAMPLES` = 900
- `BLOCK_A_MAX_PAIRS` = 6900
- `BLOCK_B_MAX_SAMPLES` = 3600
- `PILOT_PAIRS` = 200
- `PILOT_SAMPLES` = 200
- `SEGMENT_SAMPLES` = 100
- `WALL_CLOCK_BUDGET_S` = 2100
- `FLOOR_RETRY_CAP` = 3
- `darwin-arm64.median_ceiling_fast_ms` = 50
- `darwin-arm64.p90_ceiling_fast_ms` = 60
- `darwin-arm64.median_ceiling_fallback_ms` = 70
- `darwin-arm64.p90_ceiling_fallback_ms` = 80
- `darwin-arm64.bash_floor_ms` = 7.8
- `darwin-arm64.true_floor_ms` = 1.95
- `linux-arm64.median_ceiling_fast_ms` = 40
- `linux-arm64.p90_ceiling_fast_ms` = 50
- `linux-arm64.median_ceiling_fallback_ms` = 50
- `linux-arm64.p90_ceiling_fallback_ms` = 60
- `linux-arm64.bash_floor_ms` = 0.78
- `linux-arm64.true_floor_ms` = 0.45
- `linux-arm64.ratio_threshold` = 3.5
- `linux-arm64.ratio_target` = 0.013

### The Rust nightly lane

#### The toolchain

`RUST_NIGHTLY` in `tasks/shared/rust.py` names the **one** nightly toolchain
this repository provisions. It exists because two capabilities are nightly-only:
the `rustc_private` compiler internals a compiler plugin links against, and
rustdoc's JSON output. Everything else — the product build and every other
check — stays on the mise-pinned stable `1.90.0`.

`deps:install:nightly` provisions it, rustup-managed and deliberately *not* a
mise `[tool]`: mise cannot pin two rust toolchains, and a `cargo:` backend would
build a compiler plugin against stable, where its driver fails to load. It is
installed `--profile minimal` plus `rustc-dev`, `rust-src` and
`llvm-tools-preview`, and every consumer reaches it as `cargo +<nightly>` —
never as a rustup default or a directory override.

Every nightly-lane task depends on that one install task, directly or through
its tool's install task, so the toolchain is provisioned once rather than raced
for on `~/.rustup`.

Dated nightlies are GC'd from `static.rust-lang.org` after a window. When the
pinned one disappears, `deps:install:nightly` fails with an actionable message
naming the pin, before any `+nightly` invocation can emit an opaque "override
does not resolve". Bumping it is not free — see the per-step coupling below.

#### The build steps that use it

| Step                     | Tool             | Pin                  | Why nightly                                              |
|--------------------------|------------------|----------------------|----------------------------------------------------------|
| `pup:check`              | cargo-pup        | `PUP_VERSION`        | compiler plugin — links `rustc_private`                  |
| `test:integration:pup`   | cargo-pup        | `PUP_VERSION`        | drives the same plugin against a synthetic workspace     |
| `public-api:check`       | cargo-public-api | `PUBLIC_API_VERSION` | shells out to `rustdoc` for its JSON                     |

`pup:check` enforces the ADR-0053 inward-dependency rule; `public-api:check`
holds each named crate's surface against a committed snapshot. They couple to
`RUST_NIGHTLY` with **different strength**, and that difference decides what a
bump costs:

- **cargo-pup is a matched pair with the nightly.** Its `rustc_private` driver
  only loads under the toolchain it was *built* against, so `RUST_NIGHTLY` and
  `PUP_VERSION` move **together** — take the new date from the cargo-pup
  release's own `rust-toolchain.toml`. The nightly's date is therefore dictated
  by this step, not chosen freely.
- **cargo-public-api is coupled only by a data format.** It has no driver and
  builds on stable, needing the nightly solely for the rustdoc JSON it parses.
  After a `RUST_NIGHTLY` bump, re-verify `PUBLIC_API_VERSION` supports the new
  nightly's JSON format, regenerate every pinned crate's snapshot with `mise run
  public-api:update`, and read the diff as toolchain-induced before accepting
  it.

Before committing either tool bump, verify the upstream release's published
checksum/attestation — mirroring the SHA-256/SLSA discipline the visualiser
binary gets via the signed `manifest.json`.

#### Isolation

Only the steps in the table above and their `deps:install:*` tasks consume the
nightly, and only the `check-architecture` CI job runs them. A nightly break (or
a GC'd pinned nightly) therefore reddens `check-architecture` alone; every
stable-lane check and the product build stay green. The isolation is guarded by
`tests/unit/tasks/test_workflows.py`, which detects a consumer by task name —
**a new nightly-lane step must add its name to that marker list**, or a later
leak of it into a stable job goes unnoticed. Both `pup:check` and
`public-api:check` are wired into the top-level `check`, so a local `mise run
check` still exercises them.

- **First run is slow.** Both tools are built from source (multi-minute each) —
  neither publishes a binary suited to an aqua/ubi pin. A presence probe skips
  each rebuild in steady state, so subsequent runs are fast.
- **`mise.lock` does not cover this lane.** It holds neither the rustup
  nightly nor either tool built against it: three accepted unverified
  surfaces, all confined to this lane. For the tools it does hold, see
  [Locking the tools](#locking-the-tools).

### File-descriptor limit on the cross-compiles

`cargo zigbuild` links through zig, which opens **every** object file of a link
at once, and a release link of the `cli/` workspace passes it several hundred
(~640 for `accelerator`). macOS's launchd default soft limit is **256**
descriptors, so from a stock shell the link dies partway through with
`ProcessFdQuotaExceeded` on an object it cannot open — a failure that reads like
a broken build but is purely an environment limit.

`build:cli:cross-compile` therefore calls `raise_descriptor_limit()`
(`tasks/shared/limits.py`) before its first `cargo zigbuild`. `setrlimit` is
inherited across `fork`/`exec`, so raising it once in the task process covers
cargo, rustc and the zig wrapper beneath them, and no contributor needs a
`ulimit -n` in their shell profile. The raise is best-effort: it never lowers an
adequate limit, clamps to the hard limit (finite on Linux, `RLIM_INFINITY` on
macOS), and warns rather than aborting if `setrlimit` is refused — the link
itself fails loudly if the limit really was the constraint.

### Hook dispatch tokens

The plugin's hooks pass two launcher tokens after the subcommand, each read
only before a `--` separator and forwarded to the sub-binary unchanged, which
declares both:

| Launcher error           | Neither | `--fail-safe` | `--non-blocking` | Both |
|--------------------------|---------|---------------|------------------|------|
| Availability (`Failed`)  | `1`     | `0`           | `1`              | `0`  |
| Integrity refusal        | `2`     | `2`           | `1`              | `1`  |

A `PreToolUse` hook reads exit `2` as a block, so `research guard` passes
both: a guard that cannot start must not block every tool call. `vcs guard`
passes only `--fail-safe` and keeps failing closed on a refusal. A block the
sub-binary itself decides is unaffected, because the launcher `exec`s it and
its own exit `2` reaches Claude Code directly.

### Recovering a release finalise left unfinished

`prerelease:finalise` and `release:finalise` say what reached the remote
when they stop. Only two cases need a maintainer: a push whose outcome is
unknown, and a failure after `main` and the version tag were published.
Re-running either would fail on the existing tag, and nothing creates a
release for an existing tag.

1. Check the remote, read-only, from any clone:

   ```bash
   git ls-remote origin refs/heads/main refs/tags/vX.Y.Z
   gh release view vX.Y.Z --json isDraft,assets
   ```

2. If the remote has no `vX.Y.Z`, nothing was published: re-run the
   release.
3. If it holds `vX.Y.Z`, do not re-run. The release belongs to the tag's
   commit (`git rev-parse 'vX.Y.Z^{commit}'`), never to `main`'s head, which
   may be the merge finalise made. Create the release with
   `gh release create vX.Y.Z --verify-tag --draft --generate-notes`, or reuse
   the draft finalise kept, and upload the run's signed assets. Verify every
   asset against the signed manifest and with `gh attestation verify`, which
   also covers the assets that the manifest does not list. Only then publish
   it with `gh release edit vX.Y.Z --draft=false`. If an asset fails, abandon
   the draft as `RELEASING.md` describes.

A failed `release:finalise` also skips the post-stable prerelease in the
same job. The next push to `main` cuts it, so it needs no recovery.

### System prerequisites

Beyond the `mise`-provisioned tools, `test:integration:research` runs the
research guard's verdicts under both shells Claude Code's Bash tool may use,
and fails naming whichever is missing:

- `bash`
- `zsh` — preinstalled on macOS; `apt-get install zsh` on Debian and Ubuntu

`mise` does not provision git, so every environment uses its system git.
`prerelease:finalise`, `release:finalise` and `test:integration:tasks`
need git 2.38 or later, for `git merge-tree --write-tree`, which merges the
built commit into a moved `main` without touching the working tree.

`build:frontend` swaps its build into `dist/` with an atomic directory
exchange and guards it with `flock` (see "The frontend build's
exchange"), so the checkout needs:

- `renameat2` with `RENAME_EXCHANGE` in the C library (glibc 2.28+ or
  musl 1.2.6+), or `renamex_np` with `RENAME_SWAP` (macOS 10.12+);
- a local filesystem that supports both the exchange and `flock`: APFS
  on macOS, and on Linux ext4 (kernel 3.15+) or a recent xfs, btrfs or
  tmpfs, each of which gained the exchange in a later kernel.

Ruled out: network mounts (NFS, SMB), Docker Desktop bind mounts
(virtiofs, gRPC-FUSE), WSL2 checkouts under `/mnt/<drive>` (drvfs),
eCryptfs, a `dist/` inherited from a lower overlayfs layer (the exchange
fails with `EXDEV`), and distributions whose C library is older (Ubuntu
18.04, Amazon Linux 2, RHEL 7). Where the exchange is missing,
`build:frontend` fails naming it; where `flock` is missing, it fails
naming the lock file, and the stub-gated tasks compile unlocked with a
warning. In the environments ruled out above, `build:frontend`, and so the
bare `mise run`, cannot finish. There is no non-atomic fallback: the
build fails closed rather than let a reader see `dist/` partly written.

`test:integration:design-automation` needs the vendored Playwright driver and
Chromium pinned in `pins.toml`. After a fresh clone, a `cargo clean` or a pin
bump, the lane downloads them, about 140 MB to 170 MB, so `test:integration`
and the bare `mise run` need the network that first time. A pin that no release
has needs more servers and tools; see
[The runtime the lane tests](#the-runtime-the-lane-tests).

### The design-automation unit lane

`test:unit:design-automation` starts every suite file it discovers at once
(`--test-concurrency` equal to the suite count), so its wall time is its
slowest suite's, not the sum of a few rounds of them. The suites mostly sleep,
waiting on forked daemons and on the fake browser's delays, but their daemons
all start together, and on a CI runner's 3–4 CPUs that burst slows each
start-up. On macOS the median delay in a job was 1.7 to 3.7 s, and the largest
of a single case 4.5 s; on Ubuntu the medians were 1.1 to 1.5 s.
Starting them together is safe because of the suites' limits, not because the
burst is cheap: a limit that covers a daemon's start-up allows for the start-up
and for every fixed wait inside it, such as an idle budget or the daemon's
forced exit, and then leaves `CONTENTION_ALLOWANCE_MS` on top.
`DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS` is that limit for a case with no
fixed wait.

Even so, macOS daemons took up to 6.9 s to start and receive their first command
on 1 January 2027, longer than the 6 s deadline of most supervised cases, and 19
cases failed for it. So a supervised case whose subject is not start-up calls
`superviseApartFromStartUp` or `rejectionApartFromStartUp` in place of
`superviseDaemons` or `supervisedRejection`. Its supervision then runs on a
clock that stands still while any of its daemons starts, and its deadline
measures only what the case tests. A start-up that hangs still fails, named
`start-up`, after `START_UP_LIMIT_MS` (10 s) of real time. The case's own
timeout runs in real time, so add that limit to it for each daemon the case
starts in turn. A cold start is measured in real time even while the clock
stands still, so a case starts all its daemons before it sends a cold command.

A daemon that `withDaemon` forks without the supervisor has the same
`START_UP_LIMIT_MS`, and its case's own waits begin once it has started. One
that exits before then fails its case at once, with its stderr. The daemons of
`daemon.test.js` have that limit too, but one that exits early fails its case
only once the limit has passed, without its stderr. A deadline that no clock
holds still, such as the 7 s of the slow-first-launch suite's following tests,
still includes the start-up.

A suite whose top-level `describe` blocks would serialise long waits is split
into files of its own rather than nesting the blocks under one concurrent
`describe`, so each runs in its own process with no shared process state.

The cases of a suite share one event loop, so a case that holds it delays the
deadlines of the others. Reading what a real browser process waits for holds it
for up to 5 s, so `supervisionAgainstTheFakeBrowser` leaves that reading out,
and the one supervised case that takes it has a suite to itself,
`supervised-daemon-browser-sample.test.js`.

Revisit the setting when a daemon's start-up fails a case in this lane, or
when a change adds another suite that forks daemons or brings real CPU load.
The time the burst adds to a start-up on the runners, read from the cases'
`duration_ms` in the CI logs against a quiet local run, has a warning level: a
median over half of `CONTENTION_ALLOWANCE_MS`, which two macOS jobs have
exceeded without a failure. A start-up that really fails is the reason to act.
The fallback is `--test-concurrency=4` on macOS. The measurements are in
`meta/plans/2026-12-29-PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites.md`.

### The design-automation runtime lane

Every test in the lane's two suites, `daemon-runtime.test.js` and
`test-run.js`, is declared through `daemonTest`, which supervises the daemons
it starts. The lane refuses a suite that imports `node:test` or sets a
cold-start bound of its own, so that no test escapes that supervision or its
limits. A daemon interaction that does not complete fails the test, naming
the phase it waited on:

- `start-up`: the daemon has not written `server-info.json`;
- `unrecorded`: the daemon has no record of the request in
  `request-phases.json`, so it has not read the request's body;
- `cold-start`: the daemon is acquiring the browser for the request,
  loading playwright-core, launching Chromium or setting up its page, and
  the failure says which;
- `command`: the daemon received the request and has not answered it;
- `reply`: the daemon answered, and the answer never arrived.

The failure carries the daemon's `server-stopped.json`, or `none` if it had not
stopped, and its stderr. When it arrives depends on what ended the wait. A
test's *daemon deadline* is its declared timeout less 1 s, extended by the time
its daemons' cold starts spend, up to the *cold-start bound*
(`COLD_START_BOUND_MS`, 32 s, in `daemon-test-declaration.js`) for all of its
cold starts together. A cold start that ends in an error counts like one that
succeeds, and time that two spend side by side counts once. So a declared
timeout is the time a test may take apart from its cold start, and `daemonTest`
adds the bound to it for `node --test`. A test that passes its daemon deadline
fails; if no daemon wait was pending then, the failure says the test body
itself overran, and carries no evidence. A cold start still running when the
bound is spent fails then, naming `cold-start`.
Either failure is decided at least 1 s before the `node --test` timeout, and
long before the daemon's own 180 s limit on acquiring its browser. A daemon
that has not started within the suite's own start-up budget (10 s in
`daemon-runtime.test.js`, 6 s in `test-run.js`) fails start-up at that budget,
and a lost connection or a daemon that exits fails at once. Daemon stderr
appears only in a failure; a passing test prints none. Each test's first
browser command reports its cold start as a TAP diagnostic, `# cold start <n>ms
(playwright-core load <n>ms, launch <n>ms, page setup <n>ms)`, so every run
records how long Chromium took to become ready. A supervised daemon is stopped
when its test ends, is aborted or passes its daemon deadline. One that does not
honour SIGTERM within 5 s is SIGKILLed together with the processes it started,
so a wedged Chromium does not outlive it, and one whose test process dies stops
itself.

That stderr includes Playwright's own log of the browser launch, each line
starting with the UTC time it was written. For a failure in `cold-start` that
was launching Chromium, it says how far the launch got:

- no `<launching>` line: Playwright had not got as far as starting Chromium;
- `<launching>` alone: the process was never created;
- `<launched>` followed by Chromium's own messages or `<process did exit>`: the
  launch went wrong, and how;
- `<launched>` followed by silence: Chromium started and has not answered. A
  healthy Chromium is silent too, so read `browser processes` and what follows
  it, above the log.

`browser processes` lists what the daemon had started, read once with `ps` when
a `cold-start` failure was decided:

- Slow: a process is `R` (running or ready to run). It would go on if it could.
- Stuck, most likely: every process is `S` or `I` (asleep). Little CPU time does
  not tell the two apart, but far more than a healthy start's, about 0.2 s on
  macOS and 2 s in an emulated Linux container, means it works or spins.
- Not settled: a process is `D` on Linux or `U` on macOS, an uninterruptible
  wait. It is often for a disk, which would be slow, but a browser stuck in the
  kernel looks the same.

It is one instant, so a slow browser can be caught asleep. Linux shows the
state of a process's main thread, and whole seconds of CPU time. `none` means
that the daemon had no browser process. The reading is given up after 500 ms,
and then the line says so. The list holds no command line, only Chromium's
`--type`.

What the browser's main process waits in comes next, read before anything
stops it:

- On macOS, one second of `/usr/bin/sample`: the first 60 lines of its threads'
  stacks, main thread first, then the calls they end in. The pinned Chromium
  has no symbols of its own, so the names beside `(in chrome-headless-shell)`
  are only the nearest exported ones. The system's calls are right: a main
  thread in `mach_msg2_trap` waits for an answer from another process.
- On Linux, `/proc/<pid>/wchan`, and the kernel's stack if it can be read
  without root. Nothing is printed where the kernel names no wait.

The reading is given up after 5 s. It can run past the `node --test` timeout,
but nothing else in the test's process runs meanwhile, so the failure already
decided is still the one reported. If `sample` is missing or refuses, one line
says so. The header of its output, with the browser's path, is left out, and
the home folder is written `~`.

`machine uptime` ends the list. On a hosted runner it places the failure
against the stall described in "Test jobs and their systems".

The log comes from the one daemon the failure is about. If that daemon had
launched a browser before, the earlier launch comes first. Only the supervisor
turns the log on, not the daemon a real crawl runs, because the log repeats
what pages print to their console. It asks for `pw:browser` alone:
`pw:protocol` would record the auth header. A failure prints at most the first
and the last 8000 characters of the stderr, and says how many it left out.

Before the suites start, filtered or not, the lane warms the browser up once:
`run-browser-warm-up.js` starts one supervised daemon and opens a blank page,
so Chromium's first launch on the runner, and that launch's page setup, use up
no test's cold-start bound and are not paid by both suites at once. It does not shorten any test's own load of playwright-core: every test's
daemon is a fresh Node process that loads it again, so a `cold-start` failure
in the load phase is not something the warm-up absorbed. What does shorten that
load a little is Node's compile cache: the lane points `NODE_COMPILE_CACHE` at
`cli/target/design-automation-compile-cache` for the warm-up and the suites,
and each daemon writes its cache once its browser has launched, so the daemons
after the first reuse the compiled modules. The warm-up prints
`design-automation: Chromium warm-up: cold start …` with the same breakdown,
and gives up after 120 s; the lane cuts it off after 150 s if it has not exited
by then. A warm-up that does not complete prints its failure, naming the phase
it waited on where there was one, and then `the Chromium warm-up did not
complete (see above); the suites run on a cold browser`; the lane still runs
the suites, and only they decide it. After that notice, each suite's first
browser test may make the runner's first launch itself, and fails in
`cold-start` if that outlasts the bound.

A test tolerates a slow cold start, so the lane says when they are all slow. An
unfiltered run whose median finished cold start is above
`SLOW_MEDIAN_COLD_START_MS`, 10 s, in `tasks/test/cold_starts.py`, raises one
warning annotation on the CI job, or on stderr outside CI. It gives the median,
the number of cold starts and the threshold, and it fails nothing. The warm-up
does not count. Over the 32 macOS jobs that set the threshold, the median of a
job was 1.9 to 4.4 s.

#### The runtime the lane tests

The lane takes its driver and browser from the first of these that has them,
and prints which one it was, `design-automation: runtime from …`:

1. The folders in `ACCELERATOR_TREE_DRIVER` and `ACCELERATOR_TREE_BROWSER`, if
   both are set and exist. Nothing compares these with the pins.
2. Archives that an earlier run built and kept in
   `cli/target/design-automation-archives`, if both equal their digests in
   `pins.toml`. The lane compares them at every run, and prints both digests
   of one that differs. It keeps using them after a release has the same
   archives, so it then no longer tests the launcher's download.
3. The launcher, which downloads them from the release with this tree's version
   and keeps them in `cli/target/design-automation-cache`.
4. Its own build, only when the launcher answers `digest-mismatch`, which is
   its answer to a pin that no release has yet. The lane then builds both
   archives for its own platform with the code the release uses, refuses them
   unless both equal their pins, and keeps them for the next run.

Anything else fails the lane: another answer of the launcher, a publisher's
signature that does not verify, or a digest that differs. The lane never skips.

A build needs `gpg`, which `mise` does not install, and `cosign`, which it does.
It needs nodejs.org, the npm registry, Sigstore and Playwright's download
server, and about 1 GB of disk in `cli/target` while it runs. It takes about a
minute on a developer's machine, and two to five on a hosted runner. The
launcher also answers `digest-mismatch` for a damaged download of a good
release, so read its text, which the lane prints, before a build surprises you.

A digest that differs means that the pin is wrong, or that the build is not
reproducible on this machine. Follow "Refreshing the anchors" in `RELEASING.md`,
and change the pin only when an assembly made independently, on another machine,
gives the same digest. One build that differs is no reason to change it.

Every daemon the lane starts, the warm-up's included, runs on the `node` in the
driver, never on the test runner's Node from `mise.toml`. The `ping` tests check
which `node` was started, and compare its version with `node.version` in
`pins.toml` and the version of `playwright-core` with the one in `package.json`.
The warm-up, the suites and their daemons get no GitHub token.

CI keeps both folders in one `actions/cache` entry keyed on `pins.toml`. A pull
request has no macOS integration job (see
[Test jobs and their systems](#test-jobs-and-their-systems)), so a new macOS pin
is first built in CI on `main`. Before the merge of a pin change, run the lane
on a Mac. The lane never builds for macOS x64 or Linux arm64: compare those
digests with an independent assembly before the merge, because CI first compares
them in `prerelease:prepare` on `main`.

To make the lane ask the launcher again, delete
`cli/target/design-automation-archives`. A run that was killed can leave a
`cli/target/design-automation-work-*` folder, which is safe to delete when no
lane is running.

### Opt-in research lanes

Two research lanes stay out of the `test:integration` roll-up and the bare
default task, because each takes minutes. Run them by hand when changing what
they cover:

- `mise run test:integration:research-exhaustive` runs the research guard's
  lexer differential at every splice position, not the default lane's
  fixed-seed sample.
- `mise run test:integration:arxiv-queue-stress` runs 30 concurrent arXiv
  fetches through the fair queue on the real clock, each re-presenting its
  ticket until it settles, and asserts that every one succeeds with arXiv
  requests spaced but never left idle. Its test is `#[ignore]`d, so the
  default nextest run skips it.

### Contributor environment variables

Local-only toolchain escape hatches. **CI ignores both** (it runs the
fail-closed defaults), so the fix for a red job is the underlying finding, not
the env var.

| Variable               | Default | Effect                                                                                                                                    |
|------------------------|---------|-------------------------------------------------------------------------------------------------------------------------------------------|
| `ACCELERATOR_PUP_MODE` | `deny`  | `warn` downgrades a cargo-pup findings failure to advisory (log only). Unrecognised values fail closed to `deny`.                         |
| `ACCELERATOR_COVERAGE` | `on`    | `off`/`false`/`0`/`no` drops `test:unit:cli` from instrumented (profraw-only clean, then `cargo llvm-cov nextest --no-report`, then a totals line, then a sweep of superseded artefacts) to plain `cargo nextest run` (faster inner loop). |

### Permission tests under root

The `cli/` tests that seal a directory or file (`store::test_support`'s
`ReadOnlyDir` and `UnreadableFile`) **fail when run as root**, because root
writes through the seal and the test would pass without exercising anything.
In a container that can only run as root, set
`ACCELERATOR_TEST_SKIP_PERMISSION_TESTS=1` to skip them instead;
`test:unit:cli` prints a one-line warning whenever it is set. CI must never set
it: GitHub-hosted runners run as a non-root user.

### Coverage floor

`COVERAGE_FLOOR` in `tasks/test/cli.py` gates `test:unit:cli` whenever coverage
is on: the lane fails when its line, function or region total falls below that
metric's floor, after printing the totals line.

To set the floors, collect each metric's total from four runs: both CI
`test-unit` legs, a local run, and a run as root that skips the permission
tests. Take the minimum of the four, subtract one percentage point, and round
down to a whole percent. Record each run's OS, architecture and
`cargo llvm-cov --version` beside its totals line. Make the root run in a
disposable x86_64 Linux container, so that root-owned artefacts never land in
the working `cli/target`. Run `mise install` and
`mise run deps:install:rust-components`, then the lane's steps by hand with
`--no-fail-fast`:

```sh
cargo llvm-cov clean --profraw-only --manifest-path cli/Cargo.toml
ACCELERATOR_TEST_SKIP_PERMISSION_TESTS=1 cargo llvm-cov nextest \
  --manifest-path cli/Cargo.toml --workspace \
  --exclude accelerator-visualiser --all-features --no-report --no-fail-fast
cargo llvm-cov report --manifest-path cli/Cargo.toml --json --summary-only
```

The skip variable guards only `store::test_support`'s sealed directories and
files. Other tests seal paths by hand and fail as root, so the lane itself
stops before its report. Take the root run's totals from the report's
`data[0].totals` whatever those failures, and list them beside its totals.

Floors only go up. Raise one as coverage improves; never lower one to get a
change through. The one exception is resetting every floor by the rule above
after a Rust toolchain, llvm-tools or cargo-llvm-cov bump.

If the floor trips and nothing that affects coverage changed, first run
`cargo llvm-cov clean --workspace` and rerun the lane.

## The Mac's virtual machines

The maintainer's Mac can run macOS test jobs of the maintainer's own pull
requests, each in a new virtual machine that is deleted after it. The code is
`tasks/mac_vm`, and the reasons are in the plan of PP-1129. `mise run
mac-vm:setup` shows the seven set-up steps, their state and the next one. Each
step takes `--check`, `--print` and `--undo`.

Two accounts share the work. The **registrar** runs in the maintainer's account
while it serves. It finds a waiting job that may run here and registers one
runner for it. The **keeper** runs in the account `ci-vm` and owns the machines.
Both run from `/opt/ci-vm`, which only root can change.

### Start and stop

| To | Run |
| --- | --- |
| Serve for 8 hours, 12 at most | `mise run mac-vm:start -- --hours 8` |
| Stop, and let the running job finish | `mise run mac-vm:stop`, or Ctrl-C once |
| Stop, and delete the running job's machine within a minute | `mise run mac-vm:stop -- --now` |
| Stop without the Mac | delete the variable `ACCELERATOR_MAC_VM_UNTIL` on GitHub |

The start needs one sign-in to `ci-vm` since the last restart, a yes at step 7
for the installed program and image, power, no VPN, and a person at the
terminal. It asks the keeper for the image's sum, which takes some minutes. It
checks that GitHub asks for an approval of each outside contributor's run, and
that no unknown runner is registered. Only then does it set the switch.

**Never set the switch by hand.** Until the watcher is part of the workflow, a
job that nobody serves waits for up to 24 hours. Cancel such a run. Pull
requests of the hours in which the Mac serves give no sample for the CI timing
tools.

The registrar writes one line for each event into
`~/.config/accelerator-mac-vm/registrar.jsonl`, with the reason when a job is
not served. The keeper's log is on its own volume.

| Event | What happens | What to do |
| --- | --- | --- |
| The end time comes | No new job starts, a running one finishes, the switch is cleared | nothing |
| The lid closes, or the Mac sleeps | A running job is lost | leave the lid open, or stop first |
| A VPN connects, or the network changes | No new machine. A running one ends within 30 seconds | stop first |
| The Mac is on battery | No new machine. A running job may finish | connect the power |
| GitHub gives no answer for ten minutes | The registrar stops, and a running machine is deleted. It tries to clear the switch until the end time, and says so | delete the variable on GitHub, then start again |
| Three jobs are refused within an hour | The registrar clears the switch, says why and stops | look at the log before the next start |
| GitHub lists a runner that the registrar did not register | The same | look at the repository's settings, Actions, Runners |
| The window is closed, Ctrl-C comes twice, or the registrar is killed | Closed or twice: it finishes alone, without a window. Killed: the machine is deleted, but the switch stays on until its end time | `mise run mac-vm:stop` |
| The Mac restarts | Nothing serves, and the switch may stay on. The keeper deletes old machines at the sign-in to `ci-vm` | `mise run mac-vm:stop`, sign in to `ci-vm`, then start |

A job gets one try. When no machine can be made for it, or its runner gets no
job within 11 minutes, the registrar does not try that job again. A stop while a
machine still starts gives it no runner. That machine goes as soon as it has
started, which can take a few minutes.

### Update

**A new program, Tart or Softnet** (about 50 minutes of work in about 3 hours,
asks for the password). The base image and its clicks are kept:

1. `mise run mac-vm:stop`.
2. `/opt/ci-vm/make-job-image --undo` in the account `ci-vm`.
3. With the merged `main` as the parent of the workspace: `mise run
   mac-vm:upgrade-programs`, which puts the old program aside, and `mise run
   mac-vm:install-programs`. Compare the four sums with those of the newest pull
   request that changes `tasks/mac_vm`.
4. In `ci-vm`: `/opt/ci-vm/make-base-image`, which finds the finished base and
   needs no clicks, and `/opt/ci-vm/make-job-image`.
5. `mise run mac-vm:test-walls`, twice, with the restart between, and `mise run
   mac-vm:decide`. An old yes does not count for a new program or image.
6. `mise run mac-vm:upgrade-programs` again, which deletes the old program.

`mise run mac-vm:upgrade-programs --undo` goes back at any time before 6. Before
a pull request changes the pin of Softnet, its author looks whether the open
reports on it (pull requests 252 to 256 of its repository) are fixed.

**The monthly image**: `mise run mac-vm:stop`, then `/opt/ci-vm/make-job-image`
in `ci-vm`, then the commands of step 5 above. An image warns after 45 days and
is refused after 60.

### If a job may have got out

`mise run mac-vm:emergency-stop` in the maintainer's account. It deletes the
account `ci-vm` with all it has. Stay without a network until `mise run
mac-vm:emergency-stop --check` says that it is done. Then delete the variable on
GitHub from any device, and check that no runner is registered.

### Remove

1. `mise run mac-vm:stop -- --now`.
2. A pull request that puts the workflow back to GitHub's labels only.
3. `mise run mac-vm:remove-everything`, and its `--check`. It deletes the
   variable, the machines, the images, the programs, the account, the changed
   network setting, and the notes and log of the registrar.

The strict approval of outside contributors' runs stays. So does the rule in the
timing tools that leaves these jobs out, because old runs still need it.

### The risks that remain

- A flaw in Apple's virtualisation or in Softnet could let a harmful job out. It
  lands in an account with no files and no sign-in, but it can reach the home
  network from there. Softnet starts with root rights.
- A harmful package in one of the maintainer's own pull requests can use the
  Mac's power and internet connection for up to an hour, and can read the job's
  token, which may only read this public repository.
- Whoever holds the maintainer's GitHub account passes every check. So does code
  that others merged into `main`, because it is part of the next pull request.
- GitHub advises against self-hosted runners for public repositories.

## Registering a dispatched sub-binary

A **dispatched sub-binary** is a separate static binary the launcher fetches on
demand from the signed release manifest (ADR-0054). Its **token** is the
subcommand name in `accelerator <token>`, and the same string is also the
`DISPATCHED_SUBBINARIES` entry, the manifest key, and the launcher's cache
filename prefix — while the crate, its `[[bin]]` and the published asset all
carry an `accelerator-` prefix. The registries are spelled `*_SUBBINARIES` for
history. Each point below is tagged with where a mistake surfaces: **[PR]** a
test or a per-PR CI gate catches it, **[release]** it fails the release job,
**[author]** nothing catches it.

1. **Add** the token to `DISPATCHED_SUBBINARIES` (`tasks/shared/paths.py`), then
   update two things in `tests/integration/tasks/test_github.py`: the registry
   pin (a deliberate anti-vacuity anchor, not a count to bump blindly) and the
   `_SUBBINARY_DESCRIPTIONS` entry, which `KeyError`s without one. The upload
   count is derived from the registry rather than written down, and
   `_setup_release` stages every token by looping it, so neither needs
   touching. Then, if a test lane or eval runs its debug binary, **add** the
   token to `_DEV_BUILT` in `tasks/shared/dev_builds.py` (see
   [Debug builds for the test lanes](#debug-builds-for-the-test-lanes)). In
   the same module, map the token to its marker infix `<NAME>` in
   `_LOOPBACK_MARKER_INFIXES` when its package declares `test-loopback`, or
   list it in `_PACKAGES_NAMED_AFTER_THEIR_DIRECTORY` when its package is not
   `accelerator-<token>`. A seamed package depends on `test-loopback-seam`,
   invokes `test_loopback_seam::declare!("<NAME>")` in its `main.rs`, and
   starts `main` with `test_loopback_seam::keep_marker!()`.
   `test_dev_builds.py` names a wrong package or seam,
   `test_test_loopback_seam.py` a seamed package that copies the seam or a
   package on the seam outside the seamed set, and `test_eval_toolchain.py`
   an eval binary missing from `_DEV_BUILT`. A claim of a binary missing
   from `_DEV_BUILT` fails, naming the binary. **[PR]**
2. **Add** an entry to `_SUBBINARY_MANIFESTS` (`tasks/manifest.py`) when the
   crate is not at `cli/<token>/`. Every dispatched token has an entry today,
   because each has a domain crate at `cli/<token>/` and a binary crate
   beside it — `"design": CLI_DIR / "design-cli/Cargo.toml"` is the ordinary
   shape, and `"visualiser": CLI_DIR / "visualiser/server/Cargo.toml"` the
   outlier. **No action when** the crate really is at `cli/<token>/`.
   **[release]**
3. **Add** the crate's `Cargo.toml`: `[[bin]] name = "accelerator-<token>"` (the
   asset name the manifest and signing expect), a mandatory
   `package.description` (the manifest sources the description from it, and it is
   the user-facing help text rendered in the merged `accelerator --help`
   command listing — write a concise, period-free imperative phrase, not
   launcher-internal phrasing such as "The … sub-binary."), and the
   inherited `version.workspace`, `edition.workspace`, `rust-version.workspace`,
   `license.workspace` and `publish.workspace`. Inherit the version so the next
   workspace bump cannot desynchronise the member — the version-coherence check
   in `tasks/build.py` only reports a *mismatch*, so a hardcoded current version
   passes today and breaks at the next bump. For lints, either inherit with
   `[lints] workspace = true` or declare a crate-local `[lints.clippy]` table if
   you need allows, as `cli/visualiser/server/Cargo.toml` does; either way `-D
   warnings` from `lint:cli:check` still promotes warnings to errors, and
   without the workspace table you opt out of the shared pedantic/nursery/
   `unwrap_used` opt-ins rather than out of lint enforcement. **[release]**
4. **Register** the crate in `[workspace].members` in `cli/Cargo.toml`
   (**[release]** — nothing pins the members list, so an omission surfaces as a
   missing cross-compiled binary during signing), and commit the regenerated
   `cli/Cargo.lock` (`lint:cli:check` runs `--locked`, so a stale lock reddens
   `cli:check` as an apparent clippy failure).
5. **Add** `bin/<token>-*` to `.gitignore`. The launcher caches every fetched
   sub-binary as `bin/<token>-<version>-<sha256>` in the plugin root, so this is
   needed whether or not anything is staged there at release time.
   `bin/*.minisig` and `**/bin/*.debug.tar.gz` are already token-generic.
   **[author]** — nothing catches it, and the local-dev release path's `git add
   .` would sweep the cached binary into the version-bump commit.
6. **Add** an entry to `cli/launcher/tests/fixtures/manifest.example.json` only
   if you want the golden contract to stay representative of a multi-binary
   manifest. **No action when** you are adding a new key: both co-readers —
   `tests/unit/tasks/test_manifest_contract.py`, which iterates
   `binaries.values()` generically, and the `include_str!` in
   `cli/launcher/src/launch/outbound/resolve/manifest.rs`, which reads the
   existing entry — are key-agnostic and break only if an existing entry is
   renamed or removed. **[author]**
7. **Add** the skill binding: a skill invoking `accelerator <token>` through the
   `!` preprocessor, plus a `Bash(...)` rule whose subcommand segment is exactly
   `<token>` and which covers that invocation. A rule scoped tighter than the
   token (`Bash(…/accelerator <token> start)`) binds provided it covers the
   invocation; a wildcarded segment (`Bash(…/accelerator <tok>*)`) does not. A
   bare `Bash` tool, a rule authorising the bare launcher, or a rule with a
   wildcarded token segment **anywhere** in that skill's frontmatter
   disqualifies the whole skill as a witness, so pick or write a skill that has
   none of them. The guard reads `skills/**/SKILL.md` for invocations naming
   `${CLAUDE_PLUGIN_ROOT}/bin/accelerator`, whether they appear as
   `!`-preprocessor commands or in fenced blocks inside numbered steps —
   invocations from `hooks/`, `scripts/`, agent bodies and model-driven Bash
   are outside its reach. **[PR]**

   - Note that an **agent** cannot bind a token: `${CLAUDE_PLUGIN_ROOT}` is
     substituted into agent *content* but is not an environment variable a Bash
     call can dereference, so agents invoke the launcher as a bare command
     (a plugin's `bin/` is on the Bash tool's `PATH`) and the guard does not
     see them.
   - Also check: if the binding is satisfied by a *new* skill that injects
     config context or instructions, bump `EXPECTED_INJECTION_SKILLS`
     (`tasks/lint/skill_permissions.py`) in the same change, and keep the `!`
     command free of shell metacharacters — both are separate guards. Authoring
     a new skill is its own registration surface; this checklist covers only the
     binding.
   - Alternatively **add** an entry to `SKILL_EXEMPT_SUBBINARIES` when *no*
     SKILL.md invokes the token. An exemption whose token is invoked is
     rejected, as is one naming an undispatched token, and at least one
     dispatched token must remain non-exempt.
8. **Add** `accelerator-<token>` — the cargo `[[bin]]` name from point 3, not
   the bare token — to `_CLI_RELEASE_BINARIES` (`tasks/build.py`).
   `cli_cross_compile` stages via `cli_binary_path(name, platform)`, i.e.
   `dist/release/<name>-<platform>`, which equals `subbinary_asset_path(token,
   platform)` **only** because of that prefix; a bare token stages
   `dist/release/<token>-<platform>` and signing then fails on a missing
   `accelerator-<token>-<platform>`. It also gives you `_assert_magic_bytes`,
   for musl `_assert_static_elf`, `_assert_no_e2e_insecure`, and the
   test-loopback scan, through `_stage_release_binary`. `build:cli:cross-compile` is already called from
   `prerelease_prepare` and `release_prepare` (`tasks/release.py`).
   **No action when** you take that route — no new task and no `mise.toml` leaf
   are needed. A crate that cannot ride that loop needs its own staging task
   wired into **both** prepare tasks *and* a `mise.toml` leaf. That task must
   stage through `_stage_release_binary`, which scans the binary, and owes
   `_assert_static_elf` explicitly for musl. Run the task in
   `test_every_attached_binary_is_scanned`
   (`tests/unit/tasks/test_build.py`) too, or that test reports the binary as
   unscanned on the pull request. The usual cause of that failure is an
   `accelerator-<token>` missing from `_CLI_RELEASE_BINARIES`. The test does not
   see the rest of a separate task's wiring: one left out of a prepare task
   surfaces only in the release job, and nothing catches a missing
   `_assert_static_elf`. **[PR]**
9. **Add** the file to `published_files()` (`tasks/github.py`) when the release
   publishes something that is neither the sub-binary, its signature nor its
   debug archive. The upload and the attestation both read that list, so the
   workflow needs no change. `attestation:check-published-files` stops a
   release if `dist/release/` holds an unlisted file or a listed file is
   missing. **No action when** the release publishes only those three: points 1
   and 12 put them on the list. **[release]**
10. **Update** `BUILTIN_SUBCOMMANDS` (`tasks/shared/dispatch_coherence.py`) in
    lockstep whenever the launcher's built-in set changes in either direction.
    **No action when** you are only adding a dispatch token — but note a name in
    that set is unavailable as one. A test pins the set against the clap
    `Command` enum, so the two cannot drift. **[PR]**
11. **Document** the sub-binary for users: its own page under
    `docs-site/src/content/docs/`, an entry in the **Concepts** list under
    `## Documentation` in the root `README.md`, and an
    `ACCELERATOR_<TOKEN>_BIN` override row wherever that sub-binary's overrides
    are documented (`docs-site/src/content/docs/visualiser.md` is the
    visualiser's). Starlight derives the sidebar and the prev/next chain from
    `docs-site/astro.config.mjs`, so a new page means adding it there too.
    `docs-site/src/content/docs/internals.md`'s env-var table holds only
    launcher-wide inputs and is already token-generic. **No action when** the
    sub-binary is not user-facing. **[author]**
12. **Add** an entry to `DEBUG_ARCHIVE_DIRS` (`tasks/shared/paths.py`) when the
    sub-binary ships a symbolication archive, and update the registry pin in
    `tests/unit/tasks/shared/test_paths.py`. The value must be a `bin/`
    directory — `.gitignore`'s rule is `**/bin/*.debug.tar.gz`, so an archive
    written elsewhere would be committed by the release path's `git add .`. The
    entry also puts the archive on point 9's list. **No action when** the
    sub-binary ships no symbolication archive — omitting an entry silently
    ships no archive and nothing catches it, though the shape of an entry you
    *do* add is checked by `_debug_archive_targets`. **[author]**
13. **Extend** `cli/deny.toml` when the new crate's dependency graph needs a
    licence or advisory exception, with a comment giving the justification. **No
    action when** `mise run deny:check` is already green. **[PR]**
14. **Add** the crate's `[package.metadata.accelerator]` declaration, with
    `role = "composition-root"`, and its row in
    `tests/unit/tasks/test_crate_dependencies.py`'s `_EXPECTED_DECLARATIONS`
    table. `lint:crate-dependencies:check` (`tasks/lint/crate_dependencies.py`)
    rejects an undeclared member and any normal or build dependency the role
    forbids. **[PR]**

Points 1, 2, 3, 4, 7 and 8 must land in the **same change**. The release path
resolves them together, and only two pairs are caught before the release job:
1↔7 by the dispatch guard, which runs from `tasks/manifest.py` on every release
*and* as `lint:dispatch-coherence:check` in `build-system:check`, and 1↔8 by
`test_every_attached_binary_is_scanned`, in `test:unit:tasks`.

The Cargo **package** is `accelerator-<token>`; where a domain crate already
owns `cli/<token>/`, the binary crate lives elsewhere with a
`_SUBBINARY_MANIFESTS` entry, because `tasks/manifest.py` defaults the manifest
path to `cli/<token>/Cargo.toml` and cargo-pup rules match on whole crate names.
A crate carrying domain modules may also owe a `cli/pup.ron` rule; see
"Registering a library crate" below for that generic add-a-Rust-crate
surface, which is not part of this checklist.

The **token** must match `^[a-z][a-z0-9-]*$`. Underscores are rejected because
the token derives `ACCELERATOR_<TOKEN>_BIN`
(`cli/launcher/src/launch/core.rs`), which the launcher refuses to build from a
name outside that set — so an underscore token can never resolve an override.

`verify` and `launcher` are **reserved**, and a name in `BUILTIN_SUBCOMMANDS` is
unavailable as a token. `verify` collides on the staged asset name:
`cli_binary_path("accelerator-verify", …)` and `subbinary_asset_path("verify",
…)` both yield `dist/release/accelerator-verify-<platform>`, so registering it
would sign the vendored verify shim and advertise it in the manifest. Both
`verify` and `launcher` additionally shadow real `cli/<name>/` crates through
`_SUBBINARY_MANIFESTS`' default. A built-in-shadowed token would be signed and
listed in the manifest but never dispatched. All three constraints are enforced
by the dispatch guard.

## Adding a subcommand to an existing sub-binary

A new subcommand of an already-dispatched token owes much less, because the
token, its manifest entry and its release staging exist already. `vcs guard`
is the worked example.

- **Dispatch coherence.** No action. The guard binds tokens, not
  subcommands, so the new subcommand is covered by its token's existing skill
  binding or `SKILL_EXEMPT_SUBBINARIES` entry.
- **`VCS_SUBCOMMANDS`** (`tasks/lint/skill_cli_refs.py`), for a `vcs`
  subcommand only. A test pins it against the clap `Command` enum, so the
  build fails until the new name is added. **[PR]**
- **Bash permission rules.** A skill that invokes the new subcommand through
  the `!` preprocessor needs a `Bash(...)` rule that covers it. A rule scoped
  to another subcommand of the same token does not. **No action when** only
  the launcher or a hook runs it, as `hooks/hooks.json` runs `vcs guard`.
- **The public-API fixture.** A subcommand usually lives in the binary crate,
  which is exempt from pinning. A type it adds to a pinned domain crate moves
  that crate's snapshot, so regenerate it with `mise run public-api:update`
  after reading the diff.

## Registering a library crate

A plain library crate — no dispatch token, no binary, no launcher wiring —
owes seven things. `cli/tracker/` is the worked example.

- **Workspace membership.** Add the directory to `[workspace].members` in
  `cli/Cargo.toml`, then sync the lockfile with `cargo metadata
  --manifest-path cli/Cargo.toml --format-version 1` (the minimal update, never
  `cargo generate-lockfile`). Clippy runs `--locked`, so an unsynced lockfile
  surfaces as an unrelated clippy failure.
- **Inherited manifest fields.** `version`, `edition`, `rust-version`,
  `license` and `publish` are all `.workspace = true`, and `[lints] workspace =
  true` opts the crate into the shared pedantic/nursery set. A hardcoded
  version passes the coherence check today and breaks at the next bump; a
  missing `[lints]` table silently exempts the crate from every lint the rest
  of the workspace is held to.
- **A role declaration.** Add `[package.metadata.accelerator]` with the
  crate's `role`, plus its `context` for a domain, adapter or declarations
  crate, and the context's `kind` and `downstreams` where the context is new.
  A declarations crate never carries a `kind`, which its context's domain
  crate declares, and neither the declarations assembly nor the views
  assembly carries a `context`. Only composition roots depend on the views
  assembly, never the launcher. Add the same row to `_EXPECTED_DECLARATIONS`
  in `tests/unit/tasks/test_crate_dependencies.py`.
  A context's declarations crate is named `<context>-declarations`, and is
  also added as a dependency of the `declarations` assembly, which combines
  every context's declarations.
  `lint:crate-dependencies:check` rejects an undeclared member, and any
  normal or build dependency the declared role forbids.
- **A `cli/pup.ron` rule.** Nothing derives architectural enforcement from
  membership, so a crate without a rule has none and no check reports it
  missing.
- **The command-runner alternation.** Add the crate to the module regex of
  `only_the_consent_policy_names_the_command_runner` in `cli/pup.ron`. The
  rule matches crates by name, so one missing from the alternation may
  name the production command runner unchecked.
- **A probe pair** in `tests/integration/pup/test_import_rule.py`, driving the
  shipped `cli/pup.ron` against a synthetic workspace named for the crate: a
  violation case and a compliant control that imports something the permit list
  must admit. There is no coverage guard for `pup.ron`, so a rule deleted or
  mistyped is otherwise silent, and a control with no imports proves only that
  nothing was rejected.
- **A classification in `tasks/public_api.py`** — this one is not optional, and
  the build tells you so. Every workspace member appears in either
  `_PINNED_CRATES` or `_EXEMPT_MEMBERS` (with the reason it needs no pin), and
  the coverage guard in `tests/unit/tasks/test_rust.py` fails until a new member
  is in one of them. The line the existing entries draw: a **domain** crate is
  pinned, because its surface is the contract its siblings build against;
  adapters, composition roots and test support are exempt, because theirs is
  incidental to one consumer. A pinned crate's snapshot lives at
  `<crate>/tests/fixtures/public-api.txt` and is regenerated with `mise run
  public-api:update` — never as a way to make a red `public-api:check` go away,
  only after reading the diff and deciding the change was intended.

  One class of diff is **not** a first-party change: a snapshot names the
  third-party types a crate exposes, so a dependency bump moves it on its own.
  Three crates make this live. `document` renders `serde_core::ser::Serialize`,
  serde's internal split crate, so a serde bump that renames that path reddens
  the pin with no first-party edit behind it. `adf` takes and returns
  `serde_json::Value` by design — it is a JSON codec, and `JiraClient` already
  holds the document as a `Value` — so a `serde_json` bump can move its pin the
  same way. `http-client` hands out reqwest's own builders, because its callers
  configure them; reqwest is pinned exactly, so only a deliberate bump moves
  that pin.
  (`__H` in the `corpus` and `tracker` snapshots is *not* an instance: it comes
  from std's `Hash` derive, which no dependency bump touches.)

  If the new crate's tests include a `tests/contract.rs` binary, see
  "Contract-suite filtering" above — it is excluded from `test:unit:cli` by
  name and needs no per-crate registration of its own.

  Read such a diff as the pin doing its job, not as noise to absorb: a crate
  exposing a dependency's type in its own surface is now visible rather than
  merely true. Prefer removing the exposure to accepting the snapshot — a
  consumer must depend on that type to construct or match the value. A derive
  counts as an exposure too, which is why the error types here hand-write
  `Display` and `Error`; a `thiserror` derive renders as `__formatter` in the
  snapshot.

Then run `mise run deny:check`.

A config adapter that needs VCS asks the `vcs` domain's ports, injected at
the composition root, and never depends on `vcs-adapters`.
`cli/config-adapters`' dependents include the launcher and the visualiser
server, so `gix` and `jj-lib` stay out of both.

## Presenting a set as a view

A context presents its set type as a set view through a `<context>-views`
adapter crate. `cli/research-views/` is the worked example.

1. Create the crate and register it as in "Registering a library crate", with
   `role = "adapter"` and the context's `context`.
2. Add it as a dependency of the `views` assembly in `cli/views/Cargo.toml`.
3. Add its presenter to `views::presenters()`.
4. Add its crate to the `views_assembles_only` permit list in `cli/pup.ron`.
5. Add it to `_EXEMPT_MEMBERS` in `tasks/public_api.py` as an adapter.
6. Add its probe pair to `tests/integration/pup/test_import_rule.py`.

`views`' own tests fail when a step is missed: a set-page type with no
presenter, a presenter whose declaration is not the registered `static`, a
second view for one set type, or a name that is not a path segment.

## Registering a shared fixture family

A shared family is built once per `test:unit:cli` run by the
`shared-fixtures` bin and adopted or copied by every test that uses it. Its
Rust and Python halves agree through the files under
`cli/vcs-test-support/contract/`, which tests on both sides read:

1. Add the variant to `Family` and `Family::ALL` in
   `cli/vcs-test-support/src/family.rs`, with its name, flag and handover
   variable.
2. Implement `SharedFamily` for the family's type, and `CopyableFamily` if
   tests copy its parts. A shared build writes a manifest beside the tree, so
   `adopt` builds nothing.
3. Give the type an inherent `build_for_sharing` and an arm for it in
   `build_for_sharing` in `src/shared_build.rs`. A family whose builder needs
   inputs reads them there.
4. Add the `Workbench` method tests reach it through, in `src/workbench.rs`.
5. Add it to `contract/flags.json` and to `handover` in
   `contract/variables.json`, and to `executables` there if its builder runs
   one of the workspace's binaries.
6. Add the member and its `_Traits` to
   `tasks/shared/shared_fixtures/families.py`, matching the contract.
7. List each test binary that uses it in `CONSUMERS` in
   `tasks/shared/shared_fixtures/consumers.py`.
8. Guard any route to its build or copy that bypasses the fixture log in
   `tests/unit/tasks/test_fixture_builds.py`.
9. Name it in "Shared VCS fixtures" above and in the
   `ACCELERATOR_SHARED_FIXTURES_FAIL` row.

## Test jobs and their systems

The three test jobs of `.github/workflows/main.yml` run on these systems:

| Job                | Pull request    | Push to `main`  |
|--------------------|-----------------|-----------------|
| `test-unit`        | Linux and macOS | Linux and macOS |
| `test-integration` | Linux           | Linux and macOS |
| `test-e2e`         | Linux           | Linux and macOS |

GitHub-hosted macOS machines are too scarce for every pull request to wait for
three of them. This lasts until the maintainer's own macOS runner can take the
two jobs. Until then, a fault that only their macOS tests show turns `main` red
after the merge, and no prerelease comes out until it is corrected. When a
change could behave differently on macOS, run `mise run test:integration` and
`mise run test:e2e` on a Mac before the merge.

On macOS, `test-integration` runs `test:integration:design-automation`, the
lane that starts browsers, in a step of its own after
`test:integration-without-browser` has ended. A hosted macOS machine often
stalls for up to 42 s about five minutes into a job, when the lane used to run,
and a browser start fails after 32 s. The browser step runs even if the step
before it failed, and the job fails if either does. On Linux, and in a local
`mise run test:integration`, every lane still starts at once.

The matrix leaves the macOS jobs out, so they do not exist on a pull request
and `CI passed` does not wait for them. An `if:` would skip a whole job
instead, and `CI passed` refuses a skipped job.

## CI job → local command

Each CI check job mirrors a single `mise run` task, so a red job is reproducible
locally with the mapped command:

| CI job (`.github/workflows/main.yml`) | Local command                                                                                                                                                                        |
|---------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `check-build-system`                  | `mise run build-system:check` (+ `scripts:check`)                                                                                                                                    |
| `check-cli`                           | `mise run cli:check`                                                                                                                                                                 |
| `check-supply-chain`                  | `mise run deny:check`                                                                                                                                                                |
| `check-architecture`                  | `mise run pup:check` (+ `test:integration:pup`, `public-api:check`)                                                                                                                  |
| `check-attribution`                   | `mise run notices:check` (regenerate with `mise run notices:update`; the job also warms the cli registry with `cargo fetch --locked`)                                                |
| `check-docs`                          | `mise run docs:check` (absent from the aggregate `check` — needs network + Chromium — but reached by a bare `mise run`)                                                              |
