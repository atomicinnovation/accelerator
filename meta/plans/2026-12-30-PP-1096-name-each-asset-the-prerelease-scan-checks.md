---
type: "plan"
id: "2026-12-30-PP-1096-name-each-asset-the-prerelease-scan-checks"
title: "Name Each Asset the Prerelease Scan Checks and Cover the Visualiser Servers Implementation Plan"
date: "2026-12-30T00:12:23+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "ready"
work_item_id: "work-item:PP-1096"
parent: "work-item:PP-1096"
derived_from: ["codebase-research:2026-12-29-PP-1096-naming-each-asset-the-prerelease-scan-checks"]
relates_to: ["work-item:PP-1022", "work-item:PP-1026"]
tags: ["build-system", "ci", "release-guard", "test-loopback", "visualiser"]
revision: "aeed79375b76f25dbe17f9ff0a6543466dcc6739"
repository: "accelerator"
last_updated: "2026-12-30T02:06:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Name Each Asset the Prerelease Scan Checks and Cover the Visualiser Servers Implementation Plan

## Overview

The prerelease's test-loopback scan checks 48 CLI binaries and says nothing
when they pass. It never checks the 4 visualiser servers a release attaches.

This plan makes both cross-compile tasks scan every binary they stage, print
one flushed line for each that passes, and name the staged file when they
refuse one. A prepare log will then name 52 binaries: the 48 a release
attaches unarchived, and the 4 `accelerator-verify` shims.

| Phase | Delivers | State |
|---|---|---|
| 1 | The CLI cross-compile names each binary it scans | done |
| 2 | The server cross-compile scans too; documents updated | done |
| 3 | A unit test holds the scanned set to the attached set | approved by the user (D17) |
| 4 | Full local gate, then the check after merge | after 1, 2 and 3 |

## Current State Analysis

Checked against the code at `aeed7937`:

- **The scan.** `_assert_no_test_loopback(src)` (`tasks/build.py:367`) raises
  a `RuntimeError` that begins with the path it was given, or returns
  nothing. Its one caller on the release path is `cli_cross_compile`'s
  staging loop (`:521`), over `_CLI_RELEASE_BINARIES` (`:55`, 12 names) on
  the 4 `TARGETS`.
- **The server.** `server_cross_compile` (`:446`) builds, checks and stages
  it. It calls `_assert_magic_bytes` and `_assert_no_e2e_insecure`, but not
  the test-loopback scan.
- **Order.** `prerelease_prepare` and `release_prepare`
  (`tasks/release.py:229`, `:261`) both run the server cross-compile, then
  the CLI one. Signing and publishing are later workflow steps, so a refusal
  in either task stops both.
- **What is attached.** `_release_uploads` (`tasks/github.py:274`) attaches
  the launcher and every `DISPATCHED_SUBBINARIES` token, the visualiser among
  them. `v1.24.0-pre.146` attaches 135 files, 48 of them unarchived binaries.
- **The line pattern.** The canary proof prints
  `test-loopback scan: sees the canary's marker on <triple>` with
  `flush=True` (`tasks/build.py:440`).

### Two traps

1. **The server is built twice.** `cli_cross_compile` builds the whole
   workspace, which includes the server. That overwrites
   `cli/target/<triple>/release/accelerator-visualiser` after the shipped
   copy was staged. So the server must be scanned in `server_cross_compile`,
   before it is staged. It must not join `_CLI_RELEASE_BINARIES`: the second
   build would replace the shipped copy and skip `_assert_no_e2e_insecure`.
2. **The scan function has callers that ship nothing.** The canary proof
   calls it through `_guard_refuses` (`:390`), and the release-guard lane
   calls it on canary builds
   (`tests/integration/release_guard/test_release_guard.py:155`). So the
   lines are printed on the staging path, not inside
   `_assert_no_test_loopback`.

## Desired End State

- Each cross-compile task prints one line for each binary it scans, before
  staging it:

  ```text
  test-loopback scan: accelerator-visualiser-darwin-arm64 (aarch64-apple-darwin) carries no marker
  ```

- A marked binary stops either task, is not staged, and gets no line. The
  error gives the staged name, then the built path:

  ```text
  accelerator-visualiser-darwin-arm64: <target>/aarch64-apple-darwin/release/accelerator-visualiser: release artifact contains a TEST_LOOPBACK_MARKER — …
  ```

- The documents that describe the scan's coverage are true.
- `mise run` exits 0.
- The first prerelease after merge names all 48 attached binaries, and the 4
  shims besides.

### Key Discoveries:

- `test_refuses_when_the_shipped_artefacts_guard_misses_the_marker`
  (`tests/unit/tasks/test_build.py:1082`) pins that the canary proof uses the
  same guard as the shipped binaries. The staging path must keep calling
  `_assert_no_test_loopback`, or the proof proves nothing about it.
- Several tests replace `_assert_no_test_loopback` with a one-argument
  function, so its signature stays.
- **A test of a whole task's piped output cannot prove each line is
  flushed.** One later flush, such as the canary's line, delivers every line
  buffered before it. The tests below read the pipe at the moment each
  binary is staged.
- `cli_binary_path` and `subbinary_asset_path` bind `RELEASE_STAGING` as a
  default argument (`tasks/shared/paths.py:119-135`), so patching
  `tb.RELEASE_STAGING` alone would let an unstubbed copy write into the real
  `dist/release/`. Phase 1 first makes both loops pass the directory
  explicitly, before any new test runs.
- The code and tests below, Phase 3's included, were run together as a
  prototype, then removed. With them, `test_build.py` and
  `mise run build-system:check` pass. Each red state described for
  `test_build.py` was seen. The document edits were not prototyped.

## Decisions Taken Outside This Plan

- 2026-12-29: the user decided (D7, option A) that a unit test proves a
  marked server is refused. No real marked server can be built.
- 2026-12-29: the user decided (D8, option A) that "attached binary asset"
  means the 48 unarchived binaries. The `driver` and `browser` archives are
  out of scope.
- 2026-12-30: the coordinator decided (Q4, option A) that the error for a
  refused file gives its staged file name, such as
  `accelerator-visualiser-darwin-arm64`, and not only cargo's output path.

- 2026-12-30: the user decided (D17, option A, on Q3) that a unit test fails
  when an unarchived binary in the release's upload set is missing from the
  scanned set, and names it. The item carries the matching criterion. Phase 3
  is that test.

## What We're NOT Doing

- Giving the server a `test-loopback` feature or a marker of its own.
- Unpacking or scanning any archive, or any checksum or signature.
- Changing the server's `E2E_INSECURE` check, which stays silent.
- Changing what the canary proof or the release-guard lane checks or prints.
- Adding a CI job, a workflow step or a call in `tasks/release.py`.
- Splitting the cross-compile. That is PP-1026. Whichever lands second keeps
  the servers in the scan and the named, flushed lines.
- Triggering, re-running or dispatching any release or prerelease.

## Implementation Approach

One helper, `_stage_release_binary`, scans a built file, gives a refusal the
staged name, prints the line on a pass, and copies the file into place. Both
staging loops stage through it, so neither can stage a file without scanning
it. Each phase is red, green, refactor. No planned code carries a comment.

### Documents this plan reads or changes

| Document | Type | Use |
|---|---|---|
| `meta/work/PP-1096-*.md` | work item | the requirements; changed only through the work-item skills |
| `meta/reviews/work/PP-1096-*-review-1.md` | work item review | raised Q3 and Q4 |
| `meta/research/codebase/2026-12-29-PP-1096-*.md` | codebase research | the findings |
| this file | plan | boxes and decision log kept current |
| `RELEASING.md` | maintainer's runbook (how-to, with reference tables) | changed in Phase 2 |
| `tasks/README.md` | build-system reference | changed in Phase 2 |
| three docstrings in `tasks/build.py`, one description in `mise.toml` | code reference | changed in Phases 1 and 2 |

---

## Phase 1: Name each CLI binary the scan checks

### Overview

`cli_cross_compile` prints a flushed line for each of its 48 binaries, and
its refusals give the staged name. What it scans does not change.

### Changes Required:

#### 1. Preparation (refactor, tests green before and after)

**File**: `tasks/build.py`
**Changes**: both staging loops name the staging directory. Do this before any
new test runs: the refusal tests copy real files, and without it a red run
would write stubs into the real `dist/release/`.

```python
            asset = cli_binary_path(name, platform, RELEASE_STAGING)
            shutil.copy2(src, asset)
```

```python
        asset = subbinary_asset_path("visualiser", platform, RELEASE_STAGING)
        shutil.copy2(src, asset)
```

**File**: `tests/unit/tasks/test_build.py`
**Changes**: split the pipe out of `_delivered_through_a_pipe`, so that a test
can read it while a task runs. Import `Iterator` and `contextmanager`.

```python
@contextmanager
def _piped_stdout() -> Iterator[io.BytesIO]:
    pipe = io.BytesIO()
    block_buffered = io.TextIOWrapper(
        pipe, encoding="utf-8", line_buffering=False, write_through=False
    )
    with redirect_stdout(block_buffered):
        yield pipe


def _delivered_through_a_pipe(action: Callable[[], object]) -> str:
    with _piped_stdout() as pipe:
        action()
        return pipe.getvalue().decode()
```

#### 2. Failing tests

**File**: `tests/unit/tasks/test_build.py`
**Changes**: add these after `TestCompilingBuilds`. Write one test at a time:
see it fail, then make it pass.

```python
def _last_line_delivered_before_each_staging(
    monkeypatch, cross_compile: Callable[[], object]
) -> list[tuple[str, str]]:
    delivered = []
    with _piped_stdout() as pipe:

        def record(_source: Path, asset: Path) -> None:
            lines = pipe.getvalue().decode().splitlines()
            delivered.append((asset.name, lines[-1] if lines else ""))

        monkeypatch.setattr(tb.shutil, "copy2", record)
        cross_compile()
    return delivered


def _pass_line(asset: str, triple: str) -> str:
    return f"test-loopback scan: {asset} ({triple}) carries no marker"


_MARKER = b"\0ACCELERATOR_ANY_TEST_LOOPBACK_MARKER\0"


def _write_release_binary(
    target: Path, triple: str, name: str, *, contents: bytes = b""
) -> None:
    magic = b"\xcf\xfa\xed\xfe" if "darwin" in triple else b"\x7fELF"
    binary = target / triple / "release" / name
    binary.parent.mkdir(parents=True, exist_ok=True)
    binary.write_bytes(magic + contents)


@pytest.fixture
def staging(monkeypatch, tmp_path) -> Path:
    directory = tmp_path / "staging"
    monkeypatch.setattr(tb, "raise_descriptor_limit", lambda: None)
    monkeypatch.setattr(tb, "RELEASE_STAGING", directory)
    return directory


class TestScanningReleaseBinaries:
    def test_the_cli_cross_compile_names_each_binary_before_staging_it(
        self, cargo, staging_nothing, monkeypatch
    ):
        delivered = _last_line_delivered_before_each_staging(
            monkeypatch, lambda: tb.cli_cross_compile(cargo)
        )

        assert delivered == [
            (f"{name}-{platform}", _pass_line(f"{name}-{platform}", triple))
            for triple, platform in TARGETS
            for name in tb._CLI_RELEASE_BINARIES
        ]

    def test_the_cli_cross_compile_refuses_a_marked_binary_by_its_staged_name(
        self, cargo, staging, monkeypatch, tmp_path, capsys
    ):
        triple, platform = TARGETS[0]
        target = tmp_path / "target"
        monkeypatch.setattr(tb, "CLI_DIR", tmp_path)
        for name in tb._CLI_RELEASE_BINARIES:
            _write_release_binary(target, triple, name)
        _write_release_binary(
            target, triple, "accelerator-linear", contents=_MARKER
        )
        refused = f"accelerator-linear-{platform}"

        with pytest.raises(RuntimeError, match=f"^{refused}: .*test-loopback"):
            tb.cli_cross_compile(cargo)

        assert not (staging / refused).exists()
        assert refused not in capsys.readouterr().out

    def test_the_cli_cross_compile_neither_stages_nor_names_a_dynamic_binary(
        self, cargo, staging_nothing, monkeypatch, capsys
    ):
        def refuse(binary: Path) -> None:
            raise RuntimeError(f"{binary}: dynamically linked")

        staged = []
        monkeypatch.setattr(tb, "_assert_static_elf", refuse)
        monkeypatch.setattr(
            tb.shutil, "copy2", lambda _, asset: staged.append(asset.name)
        )

        with pytest.raises(RuntimeError, match="dynamically linked"):
            tb.cli_cross_compile(cargo)

        assert not any("linux" in asset for asset in staged)
        assert "linux" not in capsys.readouterr().out
```

Expected failures after the preparation: the first test finds an empty line before each
staging on the first triple, and the previous triple's canary line before each
staging on the other three. The second finds an error that begins with the
built path. The third passes at once: it pins the static-linking check, which
the next step moves.

#### 3. The helper and the CLI loop

**File**: `tasks/build.py`
**Changes**: add the helper after `_assert_no_test_loopback`.

```python
def _stage_release_binary(built: Path, asset: Path, triple: str) -> None:
    try:
        _assert_no_test_loopback(built)
    except RuntimeError as refusal:
        raise RuntimeError(f"{asset.name}: {refusal}") from refusal
    print(
        f"test-loopback scan: {asset.name} ({triple}) carries no marker",
        flush=True,
    )
    shutil.copy2(built, asset)
```

The staging loop in `cli_cross_compile` becomes as below. The static-linking
check moves ahead of the scan, so nothing can refuse a binary after its line
is printed.

```python
        for name in _CLI_RELEASE_BINARIES:
            src = CLI_DIR / "target" / triple / "release" / name
            _assert_magic_bytes(src, triple)
            if "musl" in triple:
                _assert_static_elf(src)
            asset = cli_binary_path(name, platform, RELEASE_STAGING)
            _stage_release_binary(src, asset, triple)
```

#### 4. The CLI task's docstring and description

**Files**: `tasks/build.py`, `mise.toml`
**Changes**: `cli_cross_compile`'s docstring becomes the text below, and the
`build:cli:cross-compile` description says "Cross-compile the cli release
binaries" in place of "the cli launcher + verify shim".

```text
    Cross-compile the cli release binaries for all four targets.

    Stages each `_CLI_RELEASE_BINARIES` name into dist/release/ after
    magic-byte, (musl) static-linking and test-loopback assertions, and
    prints one line naming each binary the test-loopback scan passes.
    On each triple it also proves the test-loopback scan sees the marker in
    a canary cross-compiled with test-loopback, staging nothing from it.
```

### Success Criteria:

#### Automated Verification:

- [x] The first two new tests were seen to fail for the reasons given above
      before their code was written.
- [x] With the static-linking check moved for a moment to after
      `_stage_release_binary`, the third new test fails. Restore it.
- [x] `mise run test:unit:tasks --filter test_build` passes, with the
      existing canary and argument tests unedited.
- [x] With `flush=True` removed for a moment from the helper,
      `test_the_cli_cross_compile_names_each_binary_before_staging_it`
      fails. Restore it.
- [x] `mise run build-system:check` exits 0.

#### Manual Verification:

- [x] The diff leaves `_assert_no_test_loopback`, `_guard_refuses` and the
      canary proof unchanged.

---

## Phase 2: Scan the visualiser servers and update the documents

### Overview

`server_cross_compile` scans the build it stages, on every platform. The
documents change in the same phase, because their claims become true with it.

### Changes Required:

#### 1. Failing tests

**File**: `tests/unit/tasks/test_build.py`
**Changes**: add to `TestScanningReleaseBinaries`.

```python
    def test_the_server_cross_compile_names_each_server_before_staging_it(
        self, cargo, staging_nothing, monkeypatch
    ):
        delivered = _last_line_delivered_before_each_staging(
            monkeypatch, lambda: tb.server_cross_compile(cargo)
        )

        assert delivered == [
            (
                f"accelerator-visualiser-{platform}",
                _pass_line(f"accelerator-visualiser-{platform}", triple),
            )
            for triple, platform in TARGETS
        ]

    @pytest.mark.parametrize(("marked_triple", "platform"), TARGETS)
    def test_the_server_cross_compile_refuses_a_marked_server(
        self,
        cargo,
        staging,
        monkeypatch,
        tmp_path,
        capsys,
        marked_triple,
        platform,
    ):
        monkeypatch.setattr(tb, "CLI_TARGET_DIR", tmp_path)
        for triple, _ in TARGETS:
            _write_release_binary(tmp_path, triple, "accelerator-visualiser")
        _write_release_binary(
            tmp_path, marked_triple, "accelerator-visualiser", contents=_MARKER
        )
        refused = f"accelerator-visualiser-{platform}"

        with pytest.raises(RuntimeError, match=f"^{refused}: .*test-loopback"):
            tb.server_cross_compile(cargo)

        assert not (staging / refused).exists()
        assert refused not in capsys.readouterr().out
```

Expected failures after Phase 1: an empty line before every staging, and
`DID NOT RAISE` on all four platforms.

#### 2. Tests that hold the loop's existing behaviour

**File**: `tests/unit/tasks/test_build.py`
**Changes**: add to `TestScanningReleaseBinaries` before the loop changes.
They pass at once, because they pin what the edit must keep: the
insecure-bypass check, and that the second build of the server is never
staged over the first.

```python
    def test_the_server_cross_compile_refuses_a_server_with_the_e2e_bypass(
        self, cargo, staging, monkeypatch, tmp_path
    ):
        triple, platform = TARGETS[0]
        monkeypatch.setattr(tb, "CLI_TARGET_DIR", tmp_path)
        _write_release_binary(
            tmp_path,
            triple,
            "accelerator-visualiser",
            contents=b"\0ACCELERATOR_VISUALISER_E2E_INSECURE\0",
        )

        with pytest.raises(RuntimeError, match="E2E_INSECURE"):
            tb.server_cross_compile(cargo)

        assert not (staging / f"accelerator-visualiser-{platform}").exists()

    def test_the_cross_compiles_stage_no_binary_twice(
        self, cargo, staging_nothing, monkeypatch
    ):
        staged = []
        monkeypatch.setattr(
            tb.shutil, "copy2", lambda _, asset: staged.append(asset.name)
        )

        tb.server_cross_compile(cargo)
        tb.cli_cross_compile(cargo)

        assert sorted(staged) == sorted(set(staged))
```

#### 3. The server loop

**File**: `tasks/build.py`
**Changes**: the end of the loop in `server_cross_compile` becomes:

```python
        _assert_magic_bytes(src, triple)
        _assert_no_e2e_insecure(src)
        asset = subbinary_asset_path("visualiser", platform, RELEASE_STAGING)
        _stage_release_binary(src, asset, triple)
```

#### 4. Docstrings

**File**: `tasks/build.py`

- `_assert_no_test_loopback`: its last sentence becomes "Without the feature
  this is a no-op." The clause about `_CLI_RELEASE_BINARIES` goes, because
  coverage is described in `tasks/README.md`.
- `server_cross_compile`: its second paragraph ends "after asserting the
  artifact carries neither the dev-frontend insecure-bypass symbol nor a
  test-loopback marker. Prints one line naming each server the test-loopback
  scan passes."

#### 5. The maintainer's runbook

**File**: `RELEASING.md`

- `prerelease_prepare` step 5: "the visualiser + cli launcher" becomes "the
  visualiser server and the cli release binaries". Say that it scans each for
  the test-loopback marker before staging it, and prints the staged name of
  each one that passes. The canary clause stays.
- "If a prepare-time check refuses": before "Re-run the refusing job once",
  add a paragraph for the exception:

  > A refusal that begins with a staged file name and says the artifact
  > contains a `TEST_LOOPBACK_MARKER` is different: do not re-run the job, and
  > never remove the scan. The binary holds the marker's bytes. Either it was
  > built with the `test-loopback` feature or, for a binary without that
  > feature, such as the visualiser server, `cli/test-loopback-seam` or its
  > marker text has reached it. Search the binary's sources and dependencies
  > for `TEST_LOOPBACK_MARKER`. To unblock releases while you look, revert the
  > merge that brought the marker in.

- The opening sentence keeps its three checks, and adds that the marker scan
  of each release binary can refuse too, and is handled differently.
- The closing paragraph's "remove the refusing check as above" applies only
  to those three checks. A marker refusal follows the new paragraph.

- In the same section, "the scan of every shipped artefact" becomes "the scan
  of every unarchived binary a release attaches, the visualiser servers
  included", and "leaves the shipped artefacts scanned" becomes "leaves those
  binaries scanned".

#### 6. The build-system reference and its guard

**File**: `tasks/README.md`

- "The test-loopback release guard", first paragraph: both
  `build:cli:cross-compile` and `build:server:cross-compile` refuse to stage
  a binary carrying a `*_TEST_LOOPBACK_MARKER`, and give its staged file name
  in the error. Each prints one flushed line for each binary that passes;
  show the example line from Desired End State.
- Add a paragraph on coverage:
  - Together the tasks scan every unarchived binary a release attaches, and
    the `accelerator-verify` shims they build. Those shims are not attached.
    The plugin ships the copies in `bin/`, which `build:vendor-verify-shims`
    refreshes from the staged ones on demand.
  - The debug archives are not scanned separately: each wraps a staged server
    that was. The third-party `driver` and `browser` archives are not scanned.
    They are pinned by digest.
  - The server is scanned in its own task because the CLI workspace build
    compiles it again, into the same path, after the shipped copy is staged.
  - The server has no `test-loopback` feature. The scan would catch a marker
    if it ever took the seam.
- "Registering a dispatched sub-binary", step 8: the `_CLI_RELEASE_BINARIES`
  loop also gives the binary its test-loopback scan, through
  `_stage_release_binary`. A crate that needs its own staging task must stage
  through that helper, besides `_assert_static_elf`.

**File**: `tests/unit/tasks/test_registration_docs.py`
**Changes**: before editing step 8, add `"_stage_release_binary"` to `_NAMED`
and `("tasks/build.py", "_stage_release_binary")` to `_RESOLVES`. The `_NAMED`
entry fails until the README names the helper.

### Success Criteria:

#### Automated Verification:

- [x] The naming and marked-server tests were seen to fail for the reasons
      given above before the loop changed.
- [x] `mise run test:unit:tasks --filter 'test_build or registration_docs'`
      passes.
- [x] `mise run build-system:check` exits 0.
- [x] With `accelerator-visualiser` added for a moment to
      `_CLI_RELEASE_BINARIES`,
      `test_the_cross_compiles_stage_no_binary_twice` fails. Restore it.
- [x] With `_assert_no_e2e_insecure(src)` removed for a moment from the
      server loop, the bypass test fails. Restore it.
- [x] `grep -rlI TEST_LOOPBACK_MARKER cli --exclude-dir=target
      --exclude-dir=node_modules` lists only `cli/launcher/src/main.rs` and
      `cli/test-loopback-seam/src/lib.rs`, neither of which the server
      builds in.
- [x] `grep -n "scan of every shipped artefact" RELEASING.md` finds nothing.

#### Manual Verification:

- [x] A reader of the two documents can tell which binaries are scanned,
      which are not, and why the server is scanned in its own task.

---

## Phase 3: Hold the scanned set to the attached set

### Overview

A binary attached to a release but missing from the scan fails a unit test on
its pull request.

### Changes Required:

#### 1. The coverage test

**File**: `tests/unit/tasks/test_build.py`
**Changes**: import `re` and `TREE_ARTEFACTS`, and add to
`TestScanningReleaseBinaries`.

```python
    def test_every_attached_binary_is_scanned(
        self, cargo, staging_nothing, capsys
    ):
        from tasks.github import _release_uploads

        accompanying = {".gz", ".json", ".minisig", ".sealed", ".sig", ".txt"}
        attached = {
            upload.name
            for upload in _release_uploads(tree_tokens=TREE_ARTEFACTS)
            if upload.suffix not in accompanying
        }

        tb.server_cross_compile(cargo)
        tb.cli_cross_compile(cargo)

        scanned = set(
            re.findall(
                r"^test-loopback scan: (\S+) \(\S+\) carries no marker$",
                capsys.readouterr().out,
                re.MULTILINE,
            )
        )
        assert attached
        assert attached - scanned == set()
```

An upload counts as a binary unless its suffix is known to be something else.
A new kind of attachment therefore fails the test until someone classifies
it.

This test pins behaviour that Phases 1 and 2 already deliver, so it passes
when first written. Its red state is shown by breaking the code, as below. No
production code changes.

#### 2. The registration checklist

**File**: `tasks/README.md`
**Changes**: step 8 adds that a crate with its own staging task must also have
that task run in `test_every_attached_binary_is_scanned`, or the test reports
the binary as unscanned.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter test_every_attached_binary` passes.
- [ ] With `server_cross_compile` changed for a moment to call
      `shutil.copy2` directly, it fails and names the 4 servers. Restore it.
- [ ] With `accelerator-linear` removed for a moment from
      `_CLI_RELEASE_BINARIES`, it fails and names that binary on 4
      platforms. The CLI refusal test fails too. Restore it.
- [ ] `mise run build-system:check` exits 0.

#### Manual Verification:

- [ ] The item carries the matching criterion, added through
      `/accelerator:refine-work-item`.

---

## Phase 4: Full local gate, and the check after merge

### Overview

The first part completes the change before a pull request. The second waits
for a real prerelease and proves the third acceptance criterion.

### Changes Required:

#### 1. Before the pull request

Run the bare `mise run` on the finished change. It must exit 0. If it
reformats a file, commit that and run it again. A phase that is merged on its
own needs this run at its own merge.

#### 2. After merge: the third criterion

Wait for a `main` push run that contains the merge and whose
`Create prerelease` job publishes. **Nobody may dispatch, re-run or otherwise
trigger one for this check.** On 2026-12-30 the three latest completed `main`
runs had skipped that job, because an earlier job failed, so the wait may be
long. The item stays open until the check is made.

Use the job from the push run, not the prerelease that follows a stable
release: that job runs prepare twice. The commands only read:

```bash
repo=atomicinnovation/accelerator
gh api "repos/$repo/actions/jobs/<job id>/logs" |
  sed -nE 's/.*test-loopback scan: ([^ ]+) \([^)]*\) carries no marker.*/\1/p' |
  sort > scanned.txt
gh release view "<tag the job published>" -R "$repo" --json assets \
  --jq '.assets[].name | select(test("-(darwin|linux)-(arm64|x64)$"))' |
  sort > attached.txt
uniq -d scanned.txt
comm -13 scanned.txt attached.txt
comm -23 scanned.txt attached.txt
```

The asset filter was checked on `v1.24.0-pre.146`: it selects 48 of 135.

### Success Criteria:

#### Automated Verification:

- [ ] The bare `mise run` exits 0 on the finished change.

#### Manual Verification:

After merge, on the first prerelease that publishes:

- [ ] `scanned.txt` has 52 names at today's counts, and `uniq -d` prints
      nothing.
- [ ] `attached.txt` has 48 names at today's counts, and `comm -13` prints
      nothing: every attached binary was scanned.
- [ ] `comm -23` prints exactly the 4 `accelerator-verify-<platform>` shims.
- [ ] The run, job, tag and counts are recorded under the item's third
      criterion, and it is ticked, through `/accelerator:refine-work-item`.

---

## Testing Strategy

| Criterion | Proof |
|---|---|
| 1: one line for each binary, from both tasks | `test_the_cli_cross_compile_names_each_binary_before_staging_it`, `test_the_server_cross_compile_names_each_server_before_staging_it` |
| 1: each line is flushed | the same two tests, which read the pipe as each binary is staged |
| 2: a marked server is refused, named and not staged | `test_the_server_cross_compile_refuses_a_marked_server`, on all 4 platforms |
| 3: the log matches the release | Phase 4, after merge |
| 4: a unit test holds the scanned set to the upload set | `test_every_attached_binary_is_scanned` |
| 5: `mise run` exits 0 | Phase 4 |

The existing release-guard lane still proves that the scan sees the marker in
a real build. The canary proof still proves it on each cross-compiled triple.
Neither changes.

No pull-request lane runs a real cross-compile, so the server's scan first
meets a real binary in the first prerelease after merge. A false refusal there
is unlikely: PP-1022's manual search found no marker in the servers of
`v1.24.0-pre.145` or `v1.24.0-pre.146`, and Phase 2 checks that no source the
server builds in holds the marker's text.

## Performance Considerations

Four more whole-file reads of a server binary on each prepare, against a
cross-compile that takes over an hour. No measurable cost.

## Migration Notes

None. A revert restores today's behaviour.

## Decision Log

The numbering skips D7, D8 and D17, which are the user's decisions above. An
implementer's own entries start at D9.

### D1: Scan and stage in one step

- **Decided in**: plan
- **Status**: active
- **Alternatives**: scan `dist/release/` once, after both cross-compiles; add
  the server to `_CLI_RELEASE_BINARIES`; a helper that scans but leaves the
  copy to each loop
- **Why**: a refused binary is never staged, both standalone build tasks stay
  covered, and `tasks/release.py` does not change. Adding the server to the
  CLI list would ship the wrong build. A separate copy call is how the server
  came to be staged unscanned.
- **Cost**: a future staging task must use the helper. Step 8 of the
  registration checklist says so. Only Phase 3's test, if it is approved,
  would catch an omission. The static-linking check now runs before the scan.
- **For PP-1026**: what lasts is that every attached binary is scanned and
  named, on a flushed line, before anything is signed. Scanning before the
  copy, and tests that observe `copy2`, belong to today's single-job layout.
- **Enforced at**: `tasks/build.py` — `shutil.copy2(built, asset)`
- **Pinned by**: both `names_each` tests in
  `tests/unit/tasks/test_build.py::TestScanningReleaseBinaries`

### D2: The helper adds the staged name around the scan's own error

- **Decided in**: plan, from the coordinator's Q4 decision
- **Status**: active
- **Alternatives**: give `_assert_no_test_loopback` a name argument; scan
  through the marker predicate directly
- **Why**: the canary proof and the shipped binaries keep one guard with one
  signature, and the error keeps the built path for diagnosis.
- **Cost**: the error carries two names for one binary.
- **Enforced at**: `tasks/build.py` — `def _stage_release_binary(`
- **Pinned by**: both refusal tests in
  `tests/unit/tasks/test_build.py::TestScanningReleaseBinaries`

### D3: CLI refusals give the staged name too

- **Decided in**: plan
- **Status**: active
- **Alternatives**: name only the servers, as the second criterion asks
- **Why**: one helper gives one error form, and Q4's answer speaks of any
  refused file.
- **Cost**: one more test.
- **Enforced at**: `tasks/build.py` — `def _stage_release_binary(`
- **Pinned by**: `tests/unit/tasks/test_build.py::TestScanningReleaseBinaries::test_the_cli_cross_compile_refuses_a_marked_binary_by_its_staged_name`

### D4: The line follows the canary's wording

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a summary line for each task or triple
- **Why**: one prefix finds every scan line in a log, and the ending
  `carries no marker` separates shipped binaries from the canary's lines.
- **Cost**: 52 more lines in a prepare log.
- **Enforced at**: `tasks/build.py` — `carries no marker`
- **Pinned by**: `tests/unit/tasks/test_build.py` — `def _pass_line(`

### D5: The flush is tested as each binary is staged

- **Decided in**: plan
- **Status**: active
- **Alternatives**: check a whole task's piped output; test the helper alone
- **Why**: a later flush hides an earlier missing one, and a helper test does
  not show that both tasks use it.
- **Cost**: the test double for `copy2` reads the pipe.
- **Enforced at**: `tests/unit/tasks/test_build.py` — `def _last_line_delivered_before_each_staging(`
- **Pinned by**: itself

### D6: The documents land with the server scan

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a phase of their own
- **Why**: between two phases the documents would describe coverage that does
  not exist, or omit coverage that does.
- **Cost**: Phase 2 is larger.
- **Enforced at**: this plan's phasing
- **Pinned by**: nothing automated

### D9: A unit test holds the scanned set to the upload set

- **Decided in**: plan, from the user's D17 decision (2026-12-30, on Q3)
- **Status**: active
- **Alternatives**: compare the two sets only once, by hand, after merge
- **Why**: a binary attached later but never scanned fails on its pull
  request, and the failure names it. The omission that D1's cost describes is
  now caught. An upload counts as a binary unless its suffix is known to be
  something else, so a new kind of attachment fails until it is classified.
- **Cost**: a future staging task must also be run in the test. Step 8 of the
  registration checklist says so.
- **Enforced at**: `tests/unit/tasks/test_build.py` — `def test_every_attached_binary_is_scanned(`
- **Pinned by**: itself

## References

- Work item: `meta/work/PP-1096-name-each-asset-the-prerelease-scan-checks-and-cover-the.md`
- Work item review: `meta/reviews/work/PP-1096-name-each-asset-the-prerelease-scan-checks-and-cover-the-review-1.md`
- Codebase research: `meta/research/codebase/2026-12-29-PP-1096-naming-each-asset-the-prerelease-scan-checks.md`
- Related work items: PP-1022 (the canary proof), PP-1026 (the per-target
  split)
