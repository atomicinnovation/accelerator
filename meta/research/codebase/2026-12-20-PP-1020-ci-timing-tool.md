---
type: "codebase-research"
id: "2026-12-20-PP-1020-ci-timing-tool"
title: "CI timing tool: what exists to read runs, jobs, logs and timings, and how to build it"
date: "2026-12-20T17:34:39+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1020"
parent: "work-item:PP-1020"
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "codebase-research:2026-10-30-PP-960-build-performance-measurement-harness", "codebase-research:2026-12-17-PP-1039-make-the-cargo-cache-self-correcting"]
topic: "CI timing tool: what exists to read runs, jobs, logs and timings, and how to build it"
tags: ["research", "codebase", "build-system", "ci", "github-actions", "measurement", "build-measurement", "gh", "test-lanes"]
revision: "b56b4fbdca508ed2b515e580516d2620a29d288a"
repository: "accelerator"
last_updated: "2026-12-20T17:34:39+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# CI timing tool: what exists to read runs, jobs, logs and timings, and how to build it

**Date**: 2026-12-20 17:34 UTC
**Author**: Toby Clemson
**Git Commit**: b56b4fbdca508ed2b515e580516d2620a29d288a
**Branch**: none (jj workspace `pp-1020`, detached)
**Repository**: accelerator

## Research Question

For PP-1020 (`meta/work/PP-1020-build-the-ci-timing-tool.md`):

- What code under `tasks/` already reads runs, jobs, logs or timings
  (`timeline.py`, `comparison.py`, `build_measurement`,
  `github_actions_cache.py` and its `GhRunner`, the measure tasks), and how
  much of it can be reused?
- How are invoke tasks and their unit tests structured and registered, and
  how are networked tasks kept out of `check` and `default`?
- How do tests fake `gh` (`StubGh`), and how is fixture data stored?
- How can `main.yml`'s job graph and steps be read at a given commit?
- What does each test lane print that names or counts its tests?
- Where does the epic's "Reference runs" appendix live?

Context: the parent epic PP-1014, the siblings PP-1045 (the CPU-count line
and test naming) and PP-1046 (which consumes the record), and the prior
research `2026-12-16-PP-1014-ci-pipeline-speed.md`.

## Summary

- **Nothing in the repository reads Actions runs, jobs or logs today.** The
  pieces exist separately:
  - the pure log parsers in `tasks/shared/build_measurement/timeline.py`
  - the spread and median helpers in `across_runs.py` and
    `tasks/shared/measurement.py`
  - two copies of a `GhRunner` port, one in `github_actions_cache.py` and
    one in `vendor/pin_guard/github_issues.py`
  - test-side workflow YAML helpers
  - a `measure` namespace already fenced out of `check` and `default` by a
    test keyed on the `run` string
- **A real CI log fits the parsers once the stamp reader is replaced.**
  `gh run view --log --job` prints `<job name>\t<step name>\t<ISO stamp>
  <text>`, so it gives step attribution for free. After the stamp, lines
  carry the ANSI-coloured mise prefix `[task]` and `Finished in Ns`.
  `timeline.read_stamped` cannot read this, because it expects a float
  first token. Everything downstream of `StampedLine` can (`transcripts`,
  `own_figures`, `CargoUnits`, `NEXTEST_SUMMARY`).
- **`comparison.py` cannot be reused as it stands.** It is welded to two
  `MeasuredBuild` records, and its noise rule (current median inside the
  previous min–max) differs from the epic's decision rule. It has no 5%
  rule. The tool needs its own comparison, built from `Spread` and
  `median`. The CI record should be a new schema on `RecordModel`, not a
  revision of `MeasuredBuild` v1. v1 is pinned by `Literal[1]` and by a
  test that parses every committed record.
- **Registering the tasks.**
  - Add `@task`s to `tasks/measure.py`.
  - Add a `[tasks."measure:…"]` block to `mise.toml` with
    `run = "invoke measure.<name>"`. The guard in
    `tests/unit/tasks/test_mise.py:243-301` then keeps them out of `check`
    and `default` automatically.
  - Add the names to the guard's vacuity set.
  - No existing test keeps tasks out of workflows. One must be written, and
    it must not ban all of `invoke measure.`, because
    `test:integration:measure` runs in `check-measure-harness`.
- **`StubGh` needs replacing for this tool.** It is a fake `gh` on `PATH`
  that answers by the first two argv words. It cannot serve different
  responses per endpoint or load fixture files. An injected runner with
  full-argv keying fits better: `RecordingGh`'s in-process style, or a
  recorded transport over saved files. Counting requests is then a thin
  wrapper. `gh api --paginate` hides page counts, so counted requests
  should paginate explicitly.
- **Lanes.** There are six runner formats, not five: pytest `-v`, nextest,
  `cargo test`, Vitest, Playwright, and `node --test` TAP. The TAP format
  is used by `test:unit:design-automation` and
  `test:integration:design-automation`. Vitest and Playwright (`dot` on CI)
  name no passing tests until PP-1045 changes their reporters.
  `test:unit:visualiser` runs the same test names twice, under two feature
  sets.
- **Two reference figures disagree with the work item's definitions as
  written.** Both are measured against the live API and logs, and both are
  Open Questions:
  - **Compile count.** The appendix's 243 third-party crates for
    `test:unit:visualiser` on run 49881498629 is a count of distinct
    crates. The task has 273 `Compiling` lines, because 30 crates are
    compiled twice across its two passes.
  - **Release-lock wait.** Run 48501144593's 91.5-minute release-lock wait
    is the prerelease job's whole queue time. Under the work item's
    definition, the lock is held until the previous holder completes. That
    splits it into about 86.4 minutes of lock and 5.1 minutes of runner
    queue, and 86.4 is 5.6% below 91.5, so it fails the 5% tolerance.
- **The "Reference runs" appendix** is at
  `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md:1015-1124`.

## Detailed Findings

### 1. Existing log and timing code (`tasks/shared/build_measurement/`)

**`timeline.py`: pure line parsers**

| Name | Pattern / behaviour | Line |
|---|---|---|
| `ANSI_CSI` | `\x1b\[[0-?]*[ -/]*[@-~]`, stripped before prefix match | `:18`, `:212` |
| `_TASK_PREFIX` | `\[(?P<task>[^\]]+)\] ?(?P<rest>.*)`, **fullmatch**: the text must start with `[` | `:19`, `:213` |
| `_FINISHED_IN` | `Finished in (?P<amount>[\d.]+)(?P<unit>ms\|s)`; no minutes form | `:20`, `:238-243` |
| `_EXITED`, `_SKIPPING`, `_TASK_FAILED` | exit status, `sources up-to-date, skipping`, `ERROR task failed` | `:21-23` |
| `_UNIT` | `(Compiling\|Checking\|Documenting) \S+ v`, searched in every `\r` segment | `:25`, `:321-332` |
| `NEXTEST_SUMMARY` | `\s*Summary \[\s*(?P<seconds>[\d.]+)s\]`; several are summed | `:26`, `:335-342` |

- **Types.** `StampedLine(at: float, text)` (`:29-32`), `TaskOutcome`
  (`:35-41`), `CargoUnits` (`:47-69`), `OwnFigures`/`TaskFigures`
  (`:72-143`) and `Timeline` (`:146-183`).
- **Functions.** `attributed_lines` (`:217`), `transcripts` (`:286`),
  `own_figures` (`:345-369`), `tasks_mise_reported_failing` (`:295`),
  `place_in_graph` (`:372-406`) and `analyse_timeline` (`:415-429`, which
  needs a `TaskGraph`).
- **Blockers.**
  - `read_stamped` (`:198-207`) does `raw.partition(" ")` and `float(at)`,
    so it raises on a GitHub ISO stamp.
  - `Timeline.merged` (`:157-165`) refuses duplicate task names. One task
    runs in several jobs, so CI keys must be qualified by job.
- **Purity is enforced.**
  `tests/unit/tasks/shared/build_measurement/test_imports.py:10-58` allows
  only `wiring` to import the adapters (`build_runner`, `history`,
  `samplers` and the rest).

**`across_runs.py` and `measurement.py`**

- `Spread(minimum, median, maximum)` and `spread(values)` are at
  `across_runs.py:12-21`.
- `median` is at `tasks/shared/measurement.py:45-53`. For an even count it
  takes the mean of the two middle values, which matches PP-1046's
  definition.
- `Presence` is a union of `Measured`, `Flagged` and `Absent` (`:42-58`).
  `task_across_runs` (`:132-148`) records a spread only when every run has
  a value. The CI comparison needs the opposite: admitted values only, with
  the excluded ones listed.

**`comparison.py`**

- `compare_records(previous: MeasuredBuild, current: MeasuredBuild, …)`
  (`:311-342`) reads `.runs`, `.summary`, `.conditions` and the other
  fields of `MeasuredBuild` through `_RecordPair` (`:147-150`).
- **Noise rule** (`:152-157`):
  - `UNJUDGED` if the previous record has 1 run
  - `WITHIN` if `prev.min <= cur.median <= prev.max`
  - `BEYOND` otherwise
- It has no percentage rule, no ≥5-runs rule and no accepted, rejected or
  too-few verdicts. A previous median of zero gives `ChangeFromIdle`
  (`:159-165`), which is a useful precedent for "any rise from zero".
- `comparison_report.py` words sides by macOS `HostSettings` (`:38-62`).

**`measured_build.py` and `record.py` (schema v1)**

- `MeasuredBuild.schema_version: Literal[1]` (`measured_build.py:240`).
  `RecordModel` is `frozen=True, strict=True, extra="forbid"`
  (`record_model.py:7-8`).
- v1 is held frozen by:
  - key-order and example-document tests (`test_record.py:128-269`)
  - a test refusing version 2 (`:352-362`)
  - a test parsing every committed `meta/measurements/build_*.json`
    (`:593-601`)
  - the policy at `tasks/README.md:893-897`
- The model is macOS-host-specific: `HostDescription`, `HostSettings` and
  the readings in `host.py`.
- `record.py` has `record_text` (`model_dump_json(indent=2)+"\n"`),
  `parse_record` (which maps `ValidationError` to `UnreadableRecordError`
  naming the file) and atomic writes. These are good patterns to copy for
  a CI record.

**Other reusable parsers**

- `test_durations.py:23-26, 87-122` parses nextest
  `PASS`/`TRY n PASS`/`LEAK [ t] (i/N) <binary> <test>` lines into
  `TestId(binary, test)`. It imports `shared_fixtures`.
- `fetch_failures.py:27-63` holds pure network-failure patterns.

**Not reusable.** `build_runner`, `log_files`, `session`, `wiring`,
`samplers`, `build_group`, `session_lock`, `workspace` and `history` are
local subprocess, signal and lock code. `host.py` is macOS-only.

### 2. `gh` usage and the `GhRunner` port

- **`tasks/shared/github_actions_cache.py`**
  - `GhRunner` Protocol: `__call__(argv: list[str]) -> str` (`:23-24`).
  - `run_gh` (`:27-47`) runs `subprocess.run(["gh", *argv], check=True,
    capture_output=True, text=True, timeout=60)`. Failures become
    `GhCommandError` carrying stderr. It has no retry and no HTTP status.
  - `GhActionsCache(run=run_gh)` injects the runner (`:50-86`), using
    `gh cache list --json …` and `gh cache delete`.
  - Its only consumer is the cargo cache guard (`cargo_cache_guard.py`,
    `cargo.py:80-82`). `CountMemoisedEntries`
    (`cargo_cache_guard.py:269-291`) is the only request-budgeting code in
    the repo: one memoised count per job.
- **`tasks/shared/vendor/pin_guard/github_issues.py`** is a second copy.
  - `GhRunner.__call__(argv, *, stdin=None)` (`:32-33`), with a 30 s
    timeout.
  - It is the only `tasks/` user of
    `gh api --paginate "repos/{owner}/{repo}/…" --jq` with line-per-object
    parsing (`:21-28`, `:69-73`). gh fills `{owner}/{repo}` from the cwd
    remote or `GH_REPO`.
- **`tasks/github.py`** calls `gh` directly for the release tasks.
  `check_auth` runs `gh auth status` (`:65-72`).
- **`.claude/skills/explore-pr/scripts/export_trees.py:34-44`** fetches a
  file at a ref with
  `gh api -H "Accept: application/vnd.github.raw"
  repos/{repo}/contents/{path}?ref={ref}`. This is the only existing
  "file at a commit over the API" code, and it is outside `tasks/`.
- **What does not exist.** Request counting, saving raw responses,
  rate-limit handling and reading runs, jobs or logs. `gh` is pinned at
  2.89.0 (`mise.toml:9`).
- **Verified against the live API.**
  - `GET repos/atomicinnovation/accelerator/actions/runs/49881498629/jobs`
    returns all 24 jobs, including skipped ones, which have an empty
    `runner_name`.
  - Labels show `ubuntu-24.04` for `Run E2E tests (ubuntu-latest)`.
  - `gh run view <run> --log --job <id>` returns the tab-separated format.
    Its first line, and each step's first line, carry a UTF-8 BOM before
    the stamp.

### 3. Task structure, registration and fencing

- **Defining a task.** The template is `tasks/measure.py:3775-3811`
  (`compare-builds`):
  - an explicit kebab-case `name=`, `positional=[…]`, `iterable=[…]`, and
    `help=` for every parameter (a test pins the help keys)
  - `del context` when the context is unused
  - domain errors mapped to `Exit(msg, code=1)`
  - reports printed by pure functions

  `measure:build` (`:3678-3772`) shows the ports split: settings first,
  then `real_ports(root)` (`wiring.py:67-91`), a dataclass of injectable
  callables. That split is the model for a network port.
- **Registration.**
  - `tasks/__init__.py:70`
    (`ns.add_collection(Collection.from_module(measure))`) picks up every
    `@task`.
  - `mise.toml:433-478` declares
    `[tasks."measure:…"] depends = ["deps:install:python"], run = "invoke
    measure.<name>"`.
  - The measure tasks declare no mise `usage`, so words after `--` are
    appended: `mise run measure:compare-builds -- a.json b.json`. Declaring
    `usage` would make mise refuse undeclared words (`tasks/README.md:104-113`).
- **Fencing from `check` and `default`.**
  - `mise.toml:863-869` composes `check` and `default`.
  - `test_mise.py:243-301` defines `_tasks_reaching_measure` (every task
    whose `run` contains `invoke measure.`) and asserts that none is in the
    transitive `depends` closure (`_transitive_depends`, `:260-278`) of
    `check` or `default`.
  - `test_the_measure_module_is_reached_by_at_least_one_task` holds a
    vacuity set; add the new names to it.
  - Sibling networked guards use the same pattern: evals (`:304-332`), pin
    guard (`:335-359`) and the live contract lane (`:362-374`).
  - Naming the accuracy check `test:integration:*` would also require
    entries in `_NOT_IN_INTEGRATION_ROLLUP` (`:211-240`) and
    `_LANES_NEEDING_NO_DEV_BUILD` (`:84-102`). A `measure:*` name avoids
    that.
- **Workflows.**
  - No test keeps tasks out of workflows.
    `test_workflows.py:719-741` shows how to iterate every workflow file
    (`glob("*.yml")` + `yaml.safe_load`), and `_job_run_text_workflows`
    (`:555`) joins a job's `run` text.
  - `check-measure-harness` runs `mise run test:integration:measure`
    (`main.yml:710-757`), so the workflow guard must name the new tasks.
- **README.** `tasks/README.md:676-704` covers the measure namespace and
  has a "Who runs what" paragraph. The networked precedent is the pin guard
  section (`:1053-1081`).
- **Output location.**
  - `tasks/shared/paths.py:7-8` defines `.accelerator-measure` (gitignored,
    `.gitignore:79-89`) and `meta/measurements` (committed).
  - `locations.py:13-15` puts build run directories at
    `.accelerator-measure/build`. A sibling `.accelerator-measure/ci/<run-id>`
    fits the saved-copy layout and keeps raw logs out of the repository.

### 4. Unit tests, `gh` fakes and fixtures

- **Layout.**
  - Task-level tests live in `tests/unit/tasks/test_measure.py`, with one
    class per task (e.g. `TestCompareBuildsTask` `:4020`).
  - Core tests mirror the package under
    `tests/unit/tasks/shared/build_measurement/`, with shared doubles in
    `doubles.py` and `compared_records.py`.
  - There is no `__init__.py`. Tests import as `from tests.unit.tasks.…`.
  - Test names are behavioural sentences.
- **Invoking a task.**
  - Call the decorated function with a real `invoke.Context()` and assert
    through `capsys` and `pytest.raises(Exit)` (`test_measure.py:4020-4054`).
  - Redirect the root with `monkeypatch.setattr(measure_module,
    "REPO_ROOT", tmp_path)`.
  - `no_real_ports` (`:3851-3856`) makes the real wiring raise, which
    guarantees no network access.
  - CLI parsing is tested with `ParserContext`/`Parser` (`:4056-4077`).
- **`StubGh`** (`tests/unit/tasks/stub_gh.py`, fixture
  `conftest.py:67-71`).
  - It writes an executable `gh` Python script onto `PATH`, logs each argv
    to `calls.jsonl`, and answers from `answers.json` keyed by
    `" ".join(argv[1:3])`.
  - It has one answer per key, no sequences, and no file-backed
    responses. `.calls` supports request-count assertions
    (`test_cargo_cache_guard.py:796-812`).
- **`RecordingGh`**
  (`tests/unit/tasks/test_vendor_pin_guard_github_issues.py:23-30`) is an
  in-process fake injected into the adapter. It records `(argv, stdin)` and
  answers from kwargs keyed by the first argv words.
- **`FakeFeeds`** (`tests/unit/tasks/shared/doubles.py:377-435`) is an
  HTTP fake. It answers by URL, supports `successive(...)` sequences,
  records calls and can raise. Its keying by full address is the closest
  model for a recorded `gh` transport.
- **Autouse `outside_a_ci_cache_job`** (`conftest.py:35-51`) deletes
  `GH_TOKEN`, so unit tests never see a real token.
- **Fixture files.**
  - Fixtures live under `tests/unit/tasks/fixtures/<area>/`, e.g.
    `fixtures/build-measurement/*.log` and `fixtures/pin-guard/osv/*.json`.
    They are loaded via `repo_root()` or a `Path(__file__)` parent.
  - Goldens are captured by hand, gzipped when large, and documented with
    their capture command in the module docstring
    (`test_captured_run.py:1-105`).
  - There is no snapshot plugin.
  - There are no stored GitHub API responses anywhere in `tests/`.
- **Lane.**
  - `test:unit:tasks` runs `uv run pytest tests/unit/tasks -v`
    (`tasks/test/unit.py:76-86`). It is in `test:unit`, and so in
    `default`, so these tests must be hermetic.
  - pytest config is `--import-mode=importlib` (`pyproject.toml:64-67`).
  - Ruff relaxations for tests are at `pyproject.toml:119-124`.

### 5. Reading `main.yml`'s job graph and steps at a commit

- **Jobs** (`.github/workflows/main.yml`):
  - **On pull requests**, 12 gate jobs run, and `ci-passed` ("CI passed",
    `:786-809`, `if: always()`) needs them all. They are:
    - `test-unit`, `test-integration` and `test-e2e` (each a matrix over
      ubuntu and macOS)
    - `test-visual-regression`
    - the `check-*` jobs
  - **On pushes**, these jobs run as well:
    - `check-measure-harness` (`continue-on-error`, not needed by
      prerelease)
    - `assemble-runtime` and `smoke-runtime` (an `include`-only matrix)
    - `prerelease` (`:924`): it needs the 12 plus the 2 runtime jobs, not
      `ci-passed`; concurrency `accelerator-release`, `queue: max`
      (`:958-961`)
    - `approve-release` (environment `release`, no concurrency)
    - `release` (concurrency `accelerator-release`)
    - `build-docs` and `deploy-docs`
  - Matrix job names in the API are `<name> (<matrix values>)`, e.g.
    `Run unit tests (macos-latest)`. `test-e2e`'s name keeps
    `(ubuntu-latest)` although it runs on `ubuntu-24.04`.
- **Prerelease steps.** `Prepare prerelease` (`:1037`) and
  `Finalise prerelease` (`:1072`) each run one task. No step runs more
  than one `mise run`. The heavy steps run roll-ups (`test:unit`,
  `cli:check`, `prerelease:prepare`, …) whose leaves run in parallel
  inside one step. Per-task time therefore comes from the mise prefixed
  lines, not from steps.
- **CPU counts.** `host:cpu-counts` runs only in `test-unit` (`:89-90`)
  and `test-integration` (`:186-187`), in the step "Report the runner's
  CPU counts". It prints four lines; the contract line is
  `logical CPUs (psutil): <n>` (`tasks/host.py:15-30`).
- **rust-cache.** There are 10 stanzas, each with `id: rust-cache` and
  `key: ${{ steps.cache-pins.outputs.key }}`, and no `prefix-key`,
  `shared-key` or `save-if`. The list is mirrored in
  `tasks/shared/cache_pins.py:161-177`. In the log, verified on job
  153718138113:
  - "Cache cargo build" prints `Cache Key:` followed by the key on the next
    line, and
    `Restored from cache key "v0-rust-test-unit-Linux-x64-b1c81373-0a1b5451" full match: true.`
  - The post step "Post Cache cargo build" prints `Cache up-to-date.` when
    it does not save.
- **Workflow YAML helpers.** All of them are test-side:
  - `test_workflows.py:43-62`: `_needs` (scalar or list), `_conc`,
    `_environment_name`
  - `_push_only_jobs` (`:826-836`)
  - `tests/unit/tasks/workflow_model.py` (step lookups)
  - `tests/unit/tasks/mise_task_graph.py` (expanding a step's `mise run`
    into its task closure, via the production `TaskGraph`)

  PyYAML is pinned in the `build` dependency group (`pyproject.toml:25`),
  so production code may import it. PyYAML parses `on:` as `True`.
- **Reading a file at a commit.**
  - `tasks/measure.py:1045-1053` (`recovery_argv`) already uses
    `jj file show -r <rev> <path>` or `git show <sha>:<path>`.
  - `history.py` has `JjHistory`/`GitHistory` adapters behind an injected
    runner.
  - The git-guard (`cli/vcs/src/guard.rs:19-69`) inspects only Bash tool
    command text. It blocks `git show` there, but not Python subprocess
    calls.
  - The `gh api …/contents/<path>?ref=<sha>` route works offline-first,
    because the response can be saved with the run. It needs no local
    clone of the commit, and experiment branches may not be fetched
    locally.
- **Cargo workspace members** (third-party compile counts).
  - `cli/Cargo.toml:4-53` lists 48 directories, and package names differ
    from directory names (e.g. `corpus-cli` → `accelerator-corpus`).
  - `tasks/shared/cargo_metadata.py:15-17` (`cargo metadata --no-deps`)
    returns package names, and `paths.py:106-115` reads member manifests.
  - Verified in the log: workspace crates print
    `Compiling <pkg> v<ver> (/home/runner/work/accelerator/accelerator/cli/<dir>)`.
    Registry crates print no path. The path suffix is therefore a
    self-contained discriminator. Reading manifests at the commit only
    cross-checks it.

### 6. What each test lane prints

| Leaf(s) | Runner and command | Per-test line | Summary line |
|---|---|---|---|
| `test:unit:cli` (`tasks/test/cli.py:95-201`) | `cargo llvm-cov nextest … --workspace --exclude accelerator-visualiser` (default profile) | `PASS [   0.017s] (2413/8847) <binary-id> <test::path>`; `TRY n PASS` on retry (four `fetch_doi` tests have `retries = 2`, `cli/.config/nextest.toml:21-28`) | `Summary [  87.256s] 8847 tests run: 8847 passed, 2 skipped` |
| `test:unit:visualiser` (`unit.py:27-59`) | `cargo test --lib` **twice** (dev-frontend features, then default) | `test a::b ... ok` / `ignored`, with the **same names in both passes** | one `test result: ok. 372 passed; 0 failed; 1 ignored; …` per pass |
| `test:integration:visualiser` (`integration.py:36-68`) | `cargo test --test '*'` | libtest lines without the binary; the binary comes from cargo's `Running tests/x.rs (…)` line | one `test result:` per binary |
| pytest lanes: `test:unit:{tasks,frontend-licenses,vcs}` and `test:integration:{dev,entrypoint,tasks,eval-fixtures,evals,hooks,research,pup,release-guard,skill-invocation,conformance,deny}` | `uv run pytest <dir> -v`; `test:integration:dev` adds `-n auto` | `path::test[param] PASSED [ 12%]`; under xdist `[gw0] [ 12%] PASSED path::test` | `== 6448 passed, 3 skipped in 206.60s (0:03:26) ==` |
| `test:unit:design-automation`, `test:integration:design-automation` | `node --test --test-reporter=tap` | `ok N - name` / `not ok N - name`, with nested `# Subtest:` | `# tests`, `# pass`, `# fail`, `# skipped` (`design_automation.py:14-24`) |
| `test:unit:frontend` (`unit.py:62-73`) | Vitest 5.1.0, default reporter | per-file lines only; no passing test names | `Tests  2697 passed \| 7 skipped (2697)` |
| `test:e2e:visualiser`, `test:e2e:visualiser:docker` (`e2e.py`) | Playwright 1.59.1, `dot` on CI (`CI=true`); docker has `retries: 1` | glyphs only | `  355 passed (2.1m)`, plus `N skipped`/`N flaky` |
| `test:integration:fixture-size` | `cargo build --release` under **`[build:cli:fixture-size]`** (no `run` of its own) | none | `vcs reference artefact: linked …` |
| `test:integration:measure` | `invoke measure.smoke-check` | none | plain report lines |

- **Interleaving.** The roll-ups run their leaves in parallel in one step.
  Each line keeps its `[task]` prefix (verified: `[test:unit:cli]`,
  `[test:unit:visualiser]`, `[test:unit:tasks]` interleave in job
  153718138113). stdout and stderr within a lane are separate pipes, so
  their relative order is approximate.
- **Failure signals.**
  - nextest: `FAIL [` and the final list. nextest is fail-fast by default.
  - libtest: `---- name stdout ----` / `failures:`. A failing first pass of
    `test:unit:visualiser` skips the second.
  - pytest: `FAILED path::test - msg` in the short summary.
  - TAP: `not ok`.
  - Playwright: `N) [project] › file:line:col › title`.
  - Vitest: `FAIL file > suite > name`.
  - mise: `ERROR task failed` and `exited with status N`
    (`tasks_mise_reported_failing`).
- **Existing summary parsers.** `tasks/test/filters.py:61-72, 183-212`
  parses the libtest `test result:` line, the Vitest `Tests` line and TAP
  points, for `--filter` vacuity.
- **`counts.txt`** exists nowhere. It is only mentioned at research
  `:920`. Earlier lane counts were taken by hand
  (`meta/measurements/2026-12-18-PP-1039-baseline-arm.md:331-339`).

### 7. The "Reference runs" appendix

The appendix is at
`meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md:1015-1124`.
It has five sections:

- **Pull-request runs** (`:1030-1063`): 10 runs with their wall time to
  `CI passed`, the "Batched" column, and macOS integration jobs by CPU
  count, which adds attempts of 49655686661 and 49856472226. It also gives
  the `test:integration:release-guard` `Finished in` ranges by OS and CPU
  count.
- **Third-party crates compiled on a full cache match** (`:1065-1081`):
  stale-key run 49881498629 against fresh-key run 49756386066, per job and
  task.
- **Merge to prerelease** (`:1083-1104`): 8 prereleases with gate,
  execution, `Prepare prerelease`, `Finalise prerelease` and total, plus
  medians. It also holds the 91.5-minute lock wait on 48501144593 and the
  92.2-minute cli cross-compile in job 153044823550.
- **Prerelease race** (`:1106-1111`): 7 rejected-push run IDs.
- **Window figures** (`:1113-1123`): marked as not re-derivable.

The `PP-1039` baseline arm (`meta/measurements/2026-12-18-PP-1039-baseline-arm.md`)
is the nearest worked example of reading these figures by hand: lane
counts, full-match flags and per-task crate counts.

## Code References

- `tasks/shared/build_measurement/timeline.py:18-26` - prefix,
  `Finished in`, unit and nextest regexes
- `tasks/shared/build_measurement/timeline.py:198-207` - `read_stamped`
  (float stamp only)
- `tasks/shared/build_measurement/timeline.py:286-369` - `transcripts`,
  `own_figures`
- `tasks/shared/build_measurement/across_runs.py:12-21` - `Spread`,
  `spread`
- `tasks/shared/measurement.py:45-53` - `median`
- `tasks/shared/build_measurement/comparison.py:147-180, 311-342` -
  `MeasuredBuild`-bound comparison and noise rule
- `tasks/shared/build_measurement/measured_build.py:35, 239-323` - schema
  v1
- `tasks/shared/build_measurement/record.py:27-112` - record IO patterns
- `tasks/shared/build_measurement/record_model.py:7-8` - strict frozen
  base model
- `tasks/shared/build_measurement/test_durations.py:23-26, 87-122` -
  nextest per-test parser
- `tasks/shared/github_actions_cache.py:23-86` - `GhRunner`, `run_gh`,
  adapter
- `tasks/shared/vendor/pin_guard/github_issues.py:21-73` - second
  `GhRunner`, `gh api --paginate`
- `.claude/skills/explore-pr/scripts/export_trees.py:34-44` - file at a
  ref via the contents API
- `tasks/measure.py:1045-1053` - `jj file show` / `git show` at a revision
- `tasks/measure.py:3678-3811` - `measure:build`, `measure:compare-builds`
- `tasks/__init__.py:70` - measure collection registration
- `mise.toml:433-478, 863-869` - measure tasks; `check` and `default`
- `tests/unit/tasks/test_mise.py:243-301` - measure fence for `check` and
  `default`
- `tests/unit/tasks/test_workflows.py:43-62, 719-741, 826-856` - workflow
  helpers, all-workflow iteration, CI-passed needs
- `tests/unit/tasks/stub_gh.py`, `tests/unit/tasks/conftest.py:35-71` -
  `StubGh`, autouse token removal
- `tests/unit/tasks/shared/doubles.py:377-435` - `FakeFeeds`
- `tests/unit/tasks/shared/build_measurement/test_captured_run.py:1-105` -
  golden capture convention
- `tests/unit/tasks/shared/build_measurement/test_imports.py:10-58` -
  purity guard
- `tasks/test/filters.py:61-72, 183-212` - runner summary parsers
- `tasks/test/cli.py:95-201`, `tasks/test/unit.py:27-179`,
  `tasks/test/integration.py`, `tasks/test/e2e.py` - lane commands
- `.github/workflows/main.yml:786-809, 924-1082` - `ci-passed`,
  `prerelease`
- `tasks/shared/cache_pins.py:161-177` - rust-cache jobs
- `tasks/shared/paths.py:7-8`,
  `tasks/shared/build_measurement/locations.py:13-15` - measure output
  directories

## Architecture Insights

- **Ports and adapters with a purity guard.** `build_measurement` keeps
  I/O in adapters wired only through `wiring.py`, and a test enforces it.
  A CI reader fits the same shape:
  - a `RunSource` port, served live through `gh` or from the saved-copy
    directory
  - pure parsing and record building
  - a pure comparison

  The saved-copy layout then becomes the seam that offline rebuild,
  PP-1029's preserved copies and the recorded-transport tests all share.
- **Request counting belongs at the transport.** One counting wrapper
  around the runner reports requests for live runs and 0 for offline
  rebuilds. `--paginate` would hide pages from it, so explicit
  `per_page`/`page` requests keep the count true.
- **The `measure` fence is keyed on the `run` string**, not on a list. A
  new `measure:*` task is fenced from `check` and `default` as soon as it
  exists. The workflow fence is the one new invariant needed.
- **Records are strict, frozen pydantic models**, and a version change is
  pinned by committed records. A CI schema built on `RecordModel` inherits
  that discipline. PP-1046 consumes it, so PP-1046's needs set its
  contents: steps with their `run`/`uses` text, and step execution times.
- **Per-task attribution in CI comes from mise prefixes, not steps.**
  Roll-up steps fan out in parallel. The `<job>\t<step>\t<stamp>` columns
  of `gh run view --log --job` give the step, and `[task]` gives the task.

## Historical Context

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md` - E0
  proposal (`:597-665`, `:887-922`) and the reference-runs appendix
  (`:1015-1124`).
- `meta/plans/2026-10-30-PP-960-build-performance-measurement-harness.md`
  and `meta/research/codebase/2026-10-30-PP-960-build-performance-measurement-harness.md` -
  origin of `measure:build`, schema v1 and the noise rule.
- `meta/plans/2026-11-15-PP-956-parallelise-the-serial-test-suites.md` -
  the 5% regression rule and paired comparison.
- `meta/measurements/2026-12-18-PP-1039-baseline-arm.md` - hand-read CI
  figures: lane counts, cache full-match and crate counts.
- `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md` -
  rust-cache log lines and `GhRunner` usage.
- `meta/decisions/ADR-0050-mise-invoke-task-runner.md` - the mise and
  invoke model; `default` mirrors CI. No ADR covers the measure fence; it
  lives in `tasks/README.md:676-704` and the tests.
- `meta/reviews/work/PP-1020-build-the-ci-timing-tool-review-1.md` - the
  work item's review.

## Related Research

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- `meta/research/codebase/2026-10-30-PP-960-build-performance-measurement-harness.md`
- `meta/research/codebase/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`
- `meta/research/codebase/2026-11-15-PP-956-parallelise-the-serial-test-suites.md`

## Open Questions

1. **Crate count: lines or distinct crates.** The work item counts
   "`Compiling` lines for crates outside the workspace". In job
   153718138113 (run 49881498629), `test:unit:cli` has 385 such lines,
   which matches the appendix. `test:unit:visualiser` has 273 lines but 243
   distinct `name vversion` pairs, because its two `cargo test` passes
   compile 30 crates twice. The appendix's 243 is the distinct count. The
   tool must count distinct crates per task (job + task) to reproduce the
   appendix exactly. Alternatively, the appendix figure is amended.
2. **Release-lock wait on 48501144593.**
   - Prerelease job 149014168829 was created at 08:39:22 and started at
     10:10:49, giving 91.45 minutes of queue time.
   - The previous holder, job 149009682350, completed at 10:05:46.
   - Under the work item's definition (the lock is held until the previous
     holder completes), the lock wait is 86.4 minutes and the runner queue
     5.05 minutes. 86.4 is 5.6% below the 91.5 the criterion expects.
   - Either the criterion's expected value moves to about 86.4 (with
     5.1 minutes of runner queue reported apart), or the definition
     changes.
3. **TAP lanes.** `test:unit:design-automation` and
   `test:integration:design-automation` use `node --test` TAP. Neither the
   work item's runner list nor its fixture criterion (pytest, nextest,
   `cargo test`, Playwright, Vitest) includes TAP. The reader needs a TAP
   parser and a fixture for it.
4. **Duplicate names in `test:unit:visualiser`.** It names each test once
   per pass, and the names are identical across the two feature sets.
   PP-1045 requires names unique within a lane. Either PP-1045 changes this
   lane, which its "only Playwright and Vitest change" expectation does not
   anticipate, or the reader qualifies identities by pass, for example by
   the preceding `Running` line or by order.
5. **`test:integration:fixture-size` prints under `[build:cli:fixture-size]`,**
   not under its own leaf name. Counting it as one single-check test "named
   by its leaf" needs a mapping from the leaf to its dependency's prefix.
6. **Pagination and counting.** `gh api --paginate` makes several HTTP
   requests in one invocation. Explicit page requests are needed for the
   request count to equal what a recorded transport receives. For the
   jobs list, use `/runs/{id}/attempts/{n}/jobs` for a given attempt.
