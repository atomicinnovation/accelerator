import io
import re
import shutil
import tarfile
import time
import traceback
from collections.abc import Callable, Iterator
from contextlib import contextmanager, redirect_stdout
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from invoke import Context, Result, UnexpectedExit

import tasks.build as tb
from tasks.attestation import StagedRelease
from tasks.build import (
    VersionCoherenceError,
    _assert_no_e2e_insecure,
    _assert_no_test_loopback,
    _assert_static_elf,
    _debug_archive_targets,
    _is_statically_linked,
    _write_debug_archives,
    assert_host_launcher_carries_build_stamp,
    assert_launcher_carries_build_stamp,
    assert_staged_launchers_built_from,
    assert_staged_launchers_carry_build_stamp,
    validate_version_coherence,
    vendor_shim_marker_digest,
)
from tasks.shared.errors import InvalidVersionError
from tasks.shared.frontend_dist import PLACEHOLDER, FrontendDist
from tasks.shared.launcher_build_stamp import BuildWindow
from tasks.shared.paths import (
    CANARY_CROSS_TARGET_DIR,
    CARGO_TOML,
    CLI_WORKSPACE_CARGO_TOML,
)
from tasks.shared.targets import TARGETS
from tests.support.cargo_build_script_failures import (
    UNEXECUTABLE_VISUALISER_BUILD_SCRIPT,
)
from tests.unit.tasks.recording_context import RecordingContext
from tests.unit.tasks.task_call_graph import Function, call_graph

_REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def ctx():
    m = MagicMock(spec=Context)
    m.run.return_value = MagicMock(return_code=0, stdout="")
    return m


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


_VENDORED_SHIM_DIR = _REPO_ROOT / "bin"


# ── static-linking assertion ──────────────────────────────────────────


class TestIsStaticallyLinked:
    @pytest.mark.parametrize(
        "output",
        [
            "ELF 64-bit LSB executable, x86-64, statically linked, stripped",
            "ELF 64-bit LSB pie executable, aarch64, static-pie linked",
            "ELF 64-bit LSB executable, not a dynamic executable",
        ],
    )
    def test_accepts_static_phrasings(self, output):
        assert _is_statically_linked(output) is True

    def test_rejects_dynamic_phrasing(self):
        dynamic = (
            "ELF 64-bit LSB pie executable, x86-64, ..., dynamically linked, "
            "interpreter /lib64/ld-linux-x86-64.so.2, ..., stripped"
        )
        assert _is_statically_linked(dynamic) is False


class TestAssertStaticElf:
    def test_accepts_a_real_static_musl_binary(self):
        # The committed linux-x64 shim is a real static musl ELF; anchors the
        # parser to real `file` output rather than to itself.
        _assert_static_elf(_VENDORED_SHIM_DIR / "accelerator-verify-linux-x64")

    def test_rejects_a_real_non_static_binary(self):
        # The committed darwin shim is a Mach-O — real `file` output that is not
        # "statically linked", so the assertion must reject it.
        with pytest.raises(RuntimeError, match="not statically linked"):
            _assert_static_elf(
                _VENDORED_SHIM_DIR / "accelerator-verify-darwin-arm64"
            )

    def test_fails_closed_when_file_reader_absent(self, tmp_path, mocker):
        mocker.patch.object(tb.shutil, "which", return_value=None)
        target = tmp_path / "binary"
        target.write_bytes(b"\x7fELF")
        with pytest.raises(RuntimeError, match="not on PATH"):
            _assert_static_elf(target)


# ── frontend() ───────────────────────────────────────────────────────


def _staging_a_build_into(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text("<!doctype html>")


class TestFrontendBuild:
    @pytest.fixture
    def ctx(self, ctx, frontend_dist_in_tmp: FrontendDist):
        ctx.run.side_effect = lambda *_args, **_kwargs: _staging_a_build_into(
            frontend_dist_in_tmp.swap
        )
        return ctx

    @pytest.fixture
    def stamp(self, frontend_dist_in_tmp: FrontendDist) -> Path:
        return frontend_dist_in_tmp.live / ".build-complete"

    def test_vite_builds_into_the_swap_directory(
        self, ctx, frontend_dist_in_tmp: FrontendDist
    ):
        tb.frontend(ctx)

        ctx.run.assert_called_once_with(
            f"npm --prefix {tb.FRONTEND} run build -- "
            f"--outDir {frontend_dist_in_tmp.swap}"
        )

    def test_a_successful_build_leaves_the_stamp(self, ctx, stamp):
        tb.frontend(ctx)

        assert stamp.is_file()

    def test_a_failed_build_keeps_the_live_stamp_of_the_earlier_build(
        self, ctx, stamp
    ):
        tb.frontend(ctx)
        earlier = stamp.stat().st_mtime_ns
        ctx.run.side_effect = RuntimeError("vite failed")

        with pytest.raises(RuntimeError, match="vite failed"):
            tb.frontend(ctx)

        assert stamp.stat().st_mtime_ns == earlier

    def test_a_source_saved_during_the_build_is_newer_than_the_stamp(
        self, ctx, stamp, tmp_path, frontend_dist_in_tmp: FrontendDist
    ):
        source = tmp_path / "App.tsx"

        def build_while_a_source_is_saved(*_args, **_kwargs):
            time.sleep(0.01)
            source.write_text("edited mid-build")
            _staging_a_build_into(frontend_dist_in_tmp.swap)

        ctx.run.side_effect = build_while_a_source_is_saved

        tb.frontend(ctx)

        assert source.stat().st_mtime_ns > stamp.stat().st_mtime_ns


# ── frontend_stub() ──────────────────────────────────────────────────


class TestFrontendStub:
    def test_it_leaves_a_placeholder_index_in_the_frontend_dist(
        self, ctx, frontend_dist_in_tmp: FrontendDist
    ):
        tb.frontend_stub(ctx)

        index = frontend_dist_in_tmp.live / "index.html"
        assert index.read_text() == PLACEHOLDER


# ── assert_staged_launchers_built_from() ─────────────────────────────

_HEAD_COMMIT = "c33c2e1654faac2007faa0d2c430124c2de24c90"


class TestAssertStagedLaunchersBuiltFrom:
    def _stage(self, mocker, tmp_path):
        mocker.patch.object(
            tb,
            "cli_binary_path",
            side_effect=lambda n, p: tmp_path / f"{n}-{p}",
        )
        for _, platform in TARGETS:
            (tmp_path / f"accelerator-{platform}").write_bytes(
                f"prefix 1.21.0-pre.4 {_HEAD_COMMIT} suffix".encode()
            )

    def test_passes_when_every_launcher_embeds_the_version_and_commit(
        self, mocker, tmp_path
    ):
        self._stage(mocker, tmp_path)
        assert_staged_launchers_built_from("1.21.0-pre.4", commit=_HEAD_COMMIT)

    def test_raises_when_a_launcher_embeds_the_wrong_version(
        self, mocker, tmp_path
    ):
        self._stage(mocker, tmp_path)
        (tmp_path / "accelerator-linux-x64").write_bytes(
            f"1.21.0-pre.3 {_HEAD_COMMIT}".encode()
        )
        with pytest.raises(
            RuntimeError, match="does not embed the release version"
        ):
            assert_staged_launchers_built_from(
                "1.21.0-pre.4", commit=_HEAD_COMMIT
            )

    def test_raises_when_a_launcher_lacks_the_head_commit(
        self, mocker, tmp_path
    ):
        self._stage(mocker, tmp_path)
        (tmp_path / "accelerator-linux-x64").write_bytes(
            b"prefix 1.21.0-pre.4 suffix"
        )
        with pytest.raises(
            RuntimeError,
            match=(
                r"does not embed the commit .*release-profile build without "
                r"VERGEN_IDEMPOTENT"
            ),
        ):
            assert_staged_launchers_built_from(
                "1.21.0-pre.4", commit=_HEAD_COMMIT
            )


_COMMITTED = datetime(2026, 12, 26, 19, 0, 0, tzinfo=UTC)
_WINDOW = BuildWindow.since_commit(
    _COMMITTED, datetime(2026, 12, 26, 20, 0, 0, tzinfo=UTC)
)
_IN_WINDOW = "2026-12-26T19:30:21Z"


def _launcher_reporting(directory: Path, built: str) -> Path:
    launcher = directory / "accelerator-darwin-arm64"
    launcher.write_text(
        "#!/bin/sh\n"
        "printf 'accelerator 1.21.0-pre.4\\n"
        f"commit: {_HEAD_COMMIT}\\n"
        f"built:  {built}\\n"
        "target: aarch64-apple-darwin\\n'\n"
    )
    launcher.chmod(0o755)
    return launcher


class TestAssertLauncherCarriesBuildStamp:
    @pytest.mark.parametrize(
        "built",
        [_IN_WINDOW, "2026-12-26T19:30:21.123456789Z"],
        ids=["whole-second", "nanosecond-fraction"],
    )
    def test_passes_on_an_in_window_stamp(self, tmp_path, capsys, built):
        launcher = _launcher_reporting(tmp_path, built)

        assert_launcher_carries_build_stamp(launcher, _WINDOW)

        assert capsys.readouterr().out == (
            f"build stamp: {launcher.name} reports {built}\n"
        )

    def test_the_success_line_reaches_a_piped_stdout_at_once(self, tmp_path):
        launcher = _launcher_reporting(tmp_path, _IN_WINDOW)

        delivered = _delivered_through_a_pipe(
            lambda: assert_launcher_carries_build_stamp(launcher, _WINDOW)
        )

        assert delivered == (
            f"build stamp: {launcher.name} reports {_IN_WINDOW}\n"
        )

    @pytest.mark.parametrize(
        ("built", "cause"),
        [
            ("unknown", "release-profile build"),
            ("VERGEN_IDEMPOTENT_OUTPUT", "release-profile build"),
            ("2026-12-26T18:54:59Z", "earlier build"),
            ("2026-12-26T20:05:01Z", "earlier build"),
        ],
        ids=["unknown", "idempotent", "before", "after"],
    )
    def test_refuses_a_launcher_without_a_stamp_from_this_build(
        self, tmp_path, built, cause
    ):
        launcher = _launcher_reporting(tmp_path, built)

        with pytest.raises(RuntimeError) as refusal:
            assert_launcher_carries_build_stamp(launcher, _WINDOW)

        message = str(refusal.value)
        assert repr(built) in message
        assert "2026-12-26T18:55:00Z" in message
        assert "2026-12-26T20:05:00Z" in message
        assert cause in message

    def test_the_host_check_reads_the_staged_launcher_for_the_host(
        self, mocker, tmp_path
    ):
        launcher = _launcher_reporting(tmp_path, "unknown")
        mocker.patch.object(tb, "host_platform", return_value="darwin-arm64")
        located = mocker.patch.object(
            tb, "cli_binary_path", return_value=launcher
        )

        with pytest.raises(RuntimeError, match="'unknown'"):
            assert_host_launcher_carries_build_stamp(_WINDOW)

        located.assert_called_once_with("accelerator", "darwin-arm64")


class TestAssertStagedLaunchersCarryBuildStamp:
    def _stage(self, mocker, tmp_path, stamp: str) -> None:
        mocker.patch.object(
            tb,
            "cli_binary_path",
            side_effect=lambda n, p: tmp_path / f"{n}-{p}",
        )
        for _, platform in TARGETS:
            self._embed(tmp_path, platform, stamp)

    def _embed(self, tmp_path, platform: str, *stamps: str) -> None:
        (tmp_path / f"accelerator-{platform}").write_bytes(
            b"\x00".join(
                [b"1.21.0-pre.4", _HEAD_COMMIT.encode()]
                + [stamp.encode() for stamp in stamps]
            )
        )

    @pytest.mark.parametrize(
        "stamp",
        [_IN_WINDOW, "2026-12-26T19:30:21.123456789Z"],
        ids=["whole-second", "nanosecond-fraction"],
    )
    def test_passes_when_every_launcher_embeds_an_in_window_stamp(
        self, mocker, tmp_path, capsys, stamp
    ):
        self._stage(mocker, tmp_path, stamp)

        assert_staged_launchers_carry_build_stamp(_WINDOW)

        assert capsys.readouterr().out == (
            "build stamp: all 4 staged launchers in window\n"
        )

    def test_the_success_line_reaches_a_piped_stdout_at_once(
        self, mocker, tmp_path
    ):
        self._stage(mocker, tmp_path, _IN_WINDOW)

        delivered = _delivered_through_a_pipe(
            lambda: assert_staged_launchers_carry_build_stamp(_WINDOW)
        )

        assert delivered == "build stamp: all 4 staged launchers in window\n"

    def test_refuses_a_launcher_with_only_the_idempotent_placeholder(
        self, mocker, tmp_path
    ):
        self._stage(mocker, tmp_path, _IN_WINDOW)
        self._embed(tmp_path, "linux-x64", "VERGEN_IDEMPOTENT_OUTPUT")

        with pytest.raises(RuntimeError) as refusal:
            assert_staged_launchers_carry_build_stamp(_WINDOW)

        message = str(refusal.value)
        assert "accelerator-linux-x64" in message
        assert "found: none" in message
        assert "release-profile build" in message

    @pytest.mark.parametrize(
        "stamp",
        ["2026-12-26T18:54:59Z", "2026-12-26T20:05:01Z"],
        ids=["before", "after"],
    )
    def test_refuses_a_launcher_whose_only_stamp_is_out_of_window(
        self, mocker, tmp_path, stamp
    ):
        self._stage(mocker, tmp_path, _IN_WINDOW)
        self._embed(tmp_path, "linux-x64", stamp)

        with pytest.raises(RuntimeError) as refusal:
            assert_staged_launchers_carry_build_stamp(_WINDOW)

        message = str(refusal.value)
        assert "accelerator-linux-x64" in message
        assert f"found: {stamp}" in message
        assert "earlier build" in message

    @pytest.mark.parametrize(
        "beside",
        ["2026-12-26T18:54:59Z", "2026-13-45T99:00:00Z"],
        ids=["out-of-window", "invalid-calendar"],
    )
    def test_passes_when_another_timestamp_sits_beside_the_stamp(
        self, mocker, tmp_path, beside
    ):
        self._stage(mocker, tmp_path, _IN_WINDOW)
        self._embed(tmp_path, "linux-x64", beside, _IN_WINDOW)

        assert_staged_launchers_carry_build_stamp(_WINDOW)

    def test_refuses_once_only_the_out_of_window_timestamp_is_left(
        self, mocker, tmp_path
    ):
        self._stage(mocker, tmp_path, _IN_WINDOW)
        self._embed(
            tmp_path,
            "linux-x64",
            "2026-12-26T18:54:59Z",
            "2026-13-45T99:00:00Z",
        )

        with pytest.raises(RuntimeError, match="found: 2026-12-26T18:54:59Z"):
            assert_staged_launchers_carry_build_stamp(_WINDOW)


class TestAssertNoE2eInsecure:
    def test_passes_when_marker_absent(self, tmp_path):
        artifact = tmp_path / "visualiser-linux-x64"
        artifact.write_bytes(b"\x00\x01harmless release bytes\x00")
        _assert_no_e2e_insecure(artifact)  # must not raise

    def test_ignores_other_visualiser_env_symbols(self, tmp_path):
        # Phase-3 config reading embeds these in every release binary; a prefix
        # scan would false-positive and block all releases.
        artifact = tmp_path / "visualiser-linux-x64"
        artifact.write_bytes(
            b"ACCELERATOR_VISUALISER_IDLE_TIMEOUT\x00"
            b"ACCELERATOR_VISUALISER_EDITOR\x00"
        )
        _assert_no_e2e_insecure(artifact)  # must not raise

    def test_raises_when_insecure_symbol_present(self, tmp_path):
        artifact = tmp_path / "visualiser-linux-x64"
        artifact.write_bytes(b"x\x00ACCELERATOR_VISUALISER_E2E_INSECURE\x00y")
        with pytest.raises(RuntimeError, match="E2E_INSECURE"):
            _assert_no_e2e_insecure(artifact)


class TestAssertNoTestLoopback:
    def test_passes_when_marker_absent(self, tmp_path):
        artifact = tmp_path / "accelerator-linear-linux-x64"
        artifact.write_bytes(b"\x00\x01an ordinary release binary\x00")
        _assert_no_test_loopback(artifact)  # must not raise

    def test_raises_for_the_linear_marker(self, tmp_path):
        artifact = tmp_path / "accelerator-linear-linux-x64"
        artifact.write_bytes(
            b"x\x00ACCELERATOR_LINEAR_TEST_LOOPBACK_MARKER\x00y"
        )
        with pytest.raises(RuntimeError, match="test-loopback"):
            _assert_no_test_loopback(artifact)

    def test_raises_for_the_jira_marker(self, tmp_path):
        # The shared suffix covers jira before its binary phase lands, so no
        # per-provider edit is needed when it joins the release set.
        artifact = tmp_path / "accelerator-jira-linux-x64"
        artifact.write_bytes(b"ACCELERATOR_JIRA_TEST_LOOPBACK_MARKER\x00")
        with pytest.raises(RuntimeError, match="test-loopback"):
            _assert_no_test_loopback(artifact)


class TestDebugArchiveTargets:
    def _dirs(self, tmp_path: Path) -> dict[str, Path]:
        return {token: tmp_path / token / "bin" for token in ("alpha", "beta")}

    def test_one_pair_per_token_per_target(self, tmp_path):
        dirs = self._dirs(tmp_path)
        targets = _debug_archive_targets(
            dirs, ("alpha", "beta"), tmp_path / "staging"
        )

        assert len(targets) == len(dirs) * len(TARGETS)
        for token, directory in dirs.items():
            for _triple, platform in TARGETS:
                pair = (
                    tmp_path / "staging" / f"accelerator-{token}-{platform}",
                    directory / f"accelerator-{token}-{platform}.debug.tar.gz",
                )
                assert pair in targets

    def test_an_undispatched_registry_key_raises(self, tmp_path):
        # Nothing cross-compiles it, so the archive source would be absent.
        with pytest.raises(RuntimeError, match="undispatched token"):
            _debug_archive_targets(self._dirs(tmp_path), ("alpha",), tmp_path)

    def test_a_non_bin_directory_raises(self, tmp_path):
        dirs = {"alpha": tmp_path / "alpha" / "artefacts"}
        with pytest.raises(RuntimeError, match="must be `bin/` trees"):
            _debug_archive_targets(dirs, ("alpha",), tmp_path)


class TestWriteDebugArchives:
    def test_writes_one_archive_per_pair(self, tmp_path):
        staging = tmp_path / "staging"
        staging.mkdir()
        targets = []
        for index in range(3):
            binary = staging / f"accelerator-alpha-{index}"
            binary.write_bytes(b"\x00" * 8)
            targets.append(
                (binary, tmp_path / f"nested/{index}/bin/alpha.debug.tar.gz")
            )

        _write_debug_archives(targets)

        for binary, archive in targets:
            assert archive.is_file()
            with tarfile.open(archive) as tar:
                assert tar.getnames() == [binary.name]


# ── vendor_shim_marker_digest() ───────────────────────────────────────


def _seed_digest_inputs(tmp_path: Path) -> Path:
    """Copy just the tree `vendor_shim_marker_digest` reads into `tmp_path`.

    It reads `cli/verify/**`, the `minisign-verify` pin in `cli/Cargo.toml`
    and `cli/Cargo.lock` — three inputs, ~12 KB. Copying the whole of `cli/`
    instead walked 46k files including the ~200 MB
    `cli/visualiser/frontend/node_modules`, following its symlinks, so the
    copy raced any concurrently-running frontend task and raised
    `shutil.Error` on a link whose target moved. That was the macOS CI flake.

    Each caller asserts against a baseline digest taken over the *real* tree,
    so an input missed here shows up as a mismatch rather than a false pass.
    """
    cli_dst = tmp_path / "cli"
    cli_dst.mkdir(parents=True, exist_ok=True)
    shutil.copytree(_REPO_ROOT / "cli" / "verify", cli_dst / "verify")
    for name in ("Cargo.toml", "Cargo.lock"):
        shutil.copy2(_REPO_ROOT / "cli" / name, cli_dst / name)
    return cli_dst


class TestVendorShimMarkerDigest:
    def test_matches_committed_marker(self):
        recorded = (
            (_VENDORED_SHIM_DIR / "accelerator-verify.vendored.sha256")
            .read_text()
            .strip()
        )
        assert vendor_shim_marker_digest() == recorded

    def test_ignores_a_release_version_bump(self, tmp_path, mocker):
        # Copy the cli tree, bump the accelerator-verify lock version, and
        # assert the digest is unchanged: a version bump is not shim drift.
        baseline = vendor_shim_marker_digest()
        cli_dst = _seed_digest_inputs(tmp_path)
        lock = cli_dst / "Cargo.lock"
        lock.write_text(
            lock.read_text().replace(
                'name = "accelerator-verify"\nversion = "',
                'name = "accelerator-verify"\nversion = "99.',
                1,
            )
        )
        assert vendor_shim_marker_digest(root=tmp_path) == baseline

    def test_detects_a_minisign_verify_bump(self, tmp_path):
        baseline = vendor_shim_marker_digest()
        cli_dst = _seed_digest_inputs(tmp_path)
        cargo = cli_dst / "Cargo.toml"
        cargo.write_text(
            cargo.read_text().replace(
                'minisign-verify = "=0.2.5"', 'minisign-verify = "=0.2.6"'
            )
        )
        assert vendor_shim_marker_digest(root=tmp_path) != baseline

    def test_ignores_a_dev_dependency_change(self, tmp_path):
        # A dev-dependency compiles only into the crate's tests, never the
        # shim, so adding one under [dev-dependencies] (and to the lock block)
        # must not register as drift.
        baseline = vendor_shim_marker_digest()
        cli_dst = _seed_digest_inputs(tmp_path)
        manifest = cli_dst / "verify" / "Cargo.toml"
        manifest.write_text(
            manifest.read_text().rstrip() + '\nfastrand = "2"\n'
        )
        lock = cli_dst / "Cargo.lock"
        lock.write_text(
            lock.read_text().replace(
                ' "tempfile",\n', ' "tempfile",\n "fastrand",\n', 1
            )
        )
        assert vendor_shim_marker_digest(root=tmp_path) == baseline

    def test_ignores_package_metadata(self, tmp_path):
        baseline = vendor_shim_marker_digest()
        cli_dst = _seed_digest_inputs(tmp_path)
        manifest = cli_dst / "verify" / "Cargo.toml"
        manifest.write_text(
            manifest.read_text().replace(
                "[lints]",
                "[package.metadata.other]\nkey = 1\n\n[lints]",
            )
        )
        assert vendor_shim_marker_digest(root=tmp_path) == baseline


# ── validate_version_coherence() ─────────────────────────────────────


class TestValidateVersionCoherence:
    def test_all_match_returns_none(self, fake_repo_tree: Path):
        result = validate_version_coherence("1.20.0", repo_root=fake_repo_tree)
        assert result is None

    def test_visualiser_inheriting_covered_by_workspace_version(
        self, fake_repo_tree: Path
    ):
        # The visualiser inherits its version, so a skewed visualiser version
        # reduces to a workspace-version skew; _read_workspace_version catches
        # it now the standalone member-literal reader is gone.
        (fake_repo_tree / "cli/Cargo.toml").write_text(
            "[workspace]\n"
            'members = ["launcher", "visualiser/server"]\n\n'
            "[workspace.package]\n"
            'version = "0.9.0"\n'
        )
        with pytest.raises(VersionCoherenceError) as exc_info:
            validate_version_coherence("1.20.0", repo_root=fake_repo_tree)
        assert "cli/Cargo.toml" in str(exc_info.value)
        assert "0.9.0" in str(exc_info.value)

    def test_visualiser_member_pinning_drift_is_named(
        self, fake_repo_tree: Path
    ):
        # If the visualiser opts out of inheritance and pins a drifting literal,
        # _pinned_member_versions must still name it — the member stays covered.
        server_cargo = fake_repo_tree / "cli/visualiser/server/Cargo.toml"
        server_cargo.write_text(
            '[package]\nname = "accelerator-visualiser"\nversion = "0.9.0"\n'
        )
        with pytest.raises(VersionCoherenceError) as exc_info:
            validate_version_coherence("1.20.0", repo_root=fake_repo_tree)
        assert "cli/visualiser/server/Cargo.toml" in str(exc_info.value)
        assert "0.9.0" in str(exc_info.value)

    def test_plugin_json_mismatch_raises(self, fake_repo_tree: Path):
        plugin = fake_repo_tree / ".claude-plugin/plugin.json"
        plugin.write_text('{"name":"accelerator","version":"0.9.0"}')
        with pytest.raises(VersionCoherenceError) as exc_info:
            validate_version_coherence("1.20.0", repo_root=fake_repo_tree)
        assert "plugin.json" in str(exc_info.value)

    def test_missing_file_raises_file_not_found(self, fake_repo_tree: Path):
        (fake_repo_tree / ".claude-plugin/plugin.json").unlink()
        with pytest.raises(FileNotFoundError):
            validate_version_coherence("1.20.0", repo_root=fake_repo_tree)

    def test_empty_expected_version_raises_invalid_version(
        self, fake_repo_tree: Path
    ):
        with pytest.raises(InvalidVersionError):
            validate_version_coherence("", repo_root=fake_repo_tree)


# ── cli/ workspace coherence ──────────────────────────────────────────


class TestCliWorkspaceCoherence:
    def _cli_cargo(self, root: Path) -> Path:
        return root / "cli/Cargo.toml"

    def _launcher_cargo(self, root: Path) -> Path:
        return root / "cli/launcher/Cargo.toml"

    def test_workspace_match_and_member_inherits_passes(
        self, fake_repo_tree: Path
    ):
        # The launcher member inherits (version.workspace = true), so it
        # contributes no entry and can never be a mismatch.
        result = validate_version_coherence("1.20.0", repo_root=fake_repo_tree)
        assert result is None

    def test_workspace_version_mismatch_names_cli_cargo_toml(
        self, fake_repo_tree: Path
    ):
        self._cli_cargo(fake_repo_tree).write_text(
            "[workspace]\n"
            'members = ["launcher"]\n\n'
            "[workspace.package]\n"
            'version = "0.9.0"\n'
        )
        with pytest.raises(VersionCoherenceError) as exc_info:
            validate_version_coherence("1.20.0", repo_root=fake_repo_tree)
        assert "cli/Cargo.toml" in str(exc_info.value)
        assert "0.9.0" in str(exc_info.value)

    def test_member_pinning_drifting_version_is_named(
        self, fake_repo_tree: Path
    ):
        self._launcher_cargo(fake_repo_tree).write_text(
            '[package]\nname = "launcher"\nversion = "0.9.0"\n'
        )
        with pytest.raises(VersionCoherenceError) as exc_info:
            validate_version_coherence("1.20.0", repo_root=fake_repo_tree)
        assert "cli/launcher/Cargo.toml" in str(exc_info.value)
        assert "0.9.0" in str(exc_info.value)

    def test_member_pinning_matching_version_passes(self, fake_repo_tree: Path):
        # A member may opt out of inheritance and still be coherent if it pins
        # the same version.
        self._launcher_cargo(fake_repo_tree).write_text(
            '[package]\nname = "launcher"\nversion = "1.20.0"\n'
        )
        assert (
            validate_version_coherence("1.20.0", repo_root=fake_repo_tree)
            is None
        )

    def test_empty_members_is_a_no_op(self, fake_repo_tree: Path):
        # No members to enumerate, but the workspace version is still checked;
        # this must not silently pass while masking absent coverage.
        self._cli_cargo(fake_repo_tree).write_text(
            "[workspace]\n"
            "members = []\n\n"
            "[workspace.package]\n"
            'version = "1.20.0"\n'
        )
        assert (
            validate_version_coherence("1.20.0", repo_root=fake_repo_tree)
            is None
        )

    def test_missing_workspace_package_version_raises(
        self, fake_repo_tree: Path
    ):
        self._cli_cargo(fake_repo_tree).write_text(
            "[workspace]\nmembers = []\n"
        )
        with pytest.raises(VersionCoherenceError) as exc_info:
            validate_version_coherence("1.20.0", repo_root=fake_repo_tree)
        assert "cli/Cargo.toml" in str(exc_info.value)
        assert "[workspace.package].version" in str(exc_info.value)

    def test_missing_workspace_members_key_raises(self, fake_repo_tree: Path):
        self._cli_cargo(fake_repo_tree).write_text(
            '[workspace]\n\n[workspace.package]\nversion = "1.20.0"\n'
        )
        with pytest.raises(VersionCoherenceError) as exc_info:
            validate_version_coherence("1.20.0", repo_root=fake_repo_tree)
        assert "[workspace].members" in str(exc_info.value)

    def test_listed_but_absent_member_manifest_raises(
        self, fake_repo_tree: Path
    ):
        self._launcher_cargo(fake_repo_tree).unlink()
        with pytest.raises(VersionCoherenceError) as exc_info:
            validate_version_coherence("1.20.0", repo_root=fake_repo_tree)
        assert "cli/launcher/Cargo.toml" in str(exc_info.value)


class TestFixtureSizeFloor:
    """The guard against this story's headline false pass: dead-code
    elimination letting the musl and size checks succeed while linking almost
    none of gix/jj-lib.

    Threshold logic only — no real tb. The cross-compile that otherwise
    exercises it runs solely in the release pipeline, which is exactly why the
    comparison is a pure function.
    """

    MUSL = "aarch64-unknown-linux-musl"
    DARWIN = "aarch64-apple-darwin"

    def test_the_measured_musl_figures_pass(self) -> None:
        # 2,422,864 vs 391,416 — the delivered two-binary shape.
        tb.assert_fixture_size_floor(2_422_864, 391_416, triple=self.MUSL)

    def test_the_measured_darwin_figures_pass(self) -> None:
        tb.assert_fixture_size_floor(2_031_288, 391_416, triple=self.DARWIN)

    def test_a_collapsed_ratio_fails_on_every_triple(self) -> None:
        for triple in (self.MUSL, self.DARWIN):
            with pytest.raises(RuntimeError, match=r"below the .* floor"):
                tb.assert_fixture_size_floor(1_000_000, 400_000, triple=triple)

    def test_the_absolute_floor_is_musl_only(self) -> None:
        # A wide ratio but a small delta: musl rejects, darwin accepts. This is
        # the scoping rule — `[profile.release] strip = true` means every triple
        # is stripped and the darwin delta clears the floor by only ~9%, so
        # gating darwin would put a 9%-margin heuristic on the release path.
        with pytest.raises(RuntimeError, match="bytes larger"):
            tb.assert_fixture_size_floor(1_600_000, 400_000, triple=self.MUSL)
        tb.assert_fixture_size_floor(1_600_000, 400_000, triple=self.DARWIN)

    def test_a_zero_sized_stub_is_rejected_rather_than_dividing_by_zero(
        self,
    ) -> None:
        with pytest.raises(RuntimeError, match="cannot compare"):
            tb.assert_fixture_size_floor(2_000_000, 0, triple=self.MUSL)

    def test_the_fixture_binaries_are_never_release_artefacts(self) -> None:
        # They print absolute repository paths and are not product. Keeping them
        # out of _CLI_RELEASE_BINARIES is what keeps them out of dist/release/,
        # the tree the signed manifest is assembled from.
        overlap = set(tb._CLI_FIXTURE_BINARIES) & set(tb._CLI_RELEASE_BINARIES)
        assert not overlap, f"fixture binaries staged as product: {overlap}"

    def test_no_fixture_binary_is_a_release_upload(self) -> None:
        # The direct assertion, not just the constants: published_files()
        # enumerates assets explicitly rather than globbing, so nothing would be
        # published today — but these binaries print absolute repository paths
        # and must stay one deliberate decision away from being product.
        from tasks.github import published_files

        names = {path.name for path in published_files()}
        for fixture in tb._CLI_FIXTURE_BINARIES:
            assert not any(fixture in name for name in names), (
                f"{fixture} is enumerated as a release upload"
            )

    def test_the_attribution_artefact_is_a_release_upload(self) -> None:
        # The positive counterpart to the negative guard above: a dropped
        # append in published_files() would let the release ship with no
        # discharge for the notice-and-attribution licences it carries.
        from tasks.github import published_files

        names = {path.name for path in published_files()}
        assert "accelerator-third-party-notices.txt" in names


# ── compiling builds ──────────────────────────────────────────────────


_GUARDED = "--message-format=json-render-diagnostics"


@pytest.fixture
def cargo() -> RecordingContext:
    return RecordingContext()


@pytest.fixture
def staging_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(tb, "raise_descriptor_limit", lambda: None)
    monkeypatch.setattr(tb, "RELEASE_STAGING", tmp_path / "release")
    for check in (
        "_assert_magic_bytes",
        "_assert_no_e2e_insecure",
        "_assert_static_elf",
        "_assert_fixture_pair",
    ):
        monkeypatch.setattr(tb, check, lambda *_: None)
    monkeypatch.setattr(tb, "_assert_no_test_loopback", _refusing_the_canary)
    monkeypatch.setattr(tb.shutil, "copy2", lambda *_: None)


def _refusing_the_canary(binary: Path) -> None:
    if CANARY_CROSS_TARGET_DIR in binary.parents:
        raise RuntimeError(f"{binary}: carries the test-loopback marker")


class TestCompilingBuilds:
    def test_the_dev_server_build_prints_cargos_messages(self, cargo):
        tb.server_dev(cargo)

        assert cargo.argvs == [
            [
                "cargo",
                "build",
                "--manifest-path",
                str(CARGO_TOML),
                "--no-default-features",
                "--features",
                "dev-frontend",
                _GUARDED,
            ]
        ]

    def test_the_release_server_build_prints_cargos_messages(self, cargo):
        tb.server_release(cargo)

        assert cargo.argvs == [
            [
                "cargo",
                "build",
                "--manifest-path",
                str(CARGO_TOML),
                "--release",
                _GUARDED,
            ]
        ]

    def test_the_fixture_size_build_prints_cargos_messages_through_a_pty(
        self, cargo, monkeypatch, tmp_path
    ):
        monkeypatch.setattr(tb, "CLI_DIR", tmp_path)
        release = tmp_path / "target" / "release"
        release.mkdir(parents=True)
        (release / "vcs-adapters-fixture").write_bytes(b"x" * 400)
        (release / "vcs-adapters-fixture-stub").write_bytes(b"x" * 100)

        tb.cli_fixture_size_check(cargo)

        _, _, kwargs = cargo.only_call
        assert kwargs["pty"] is True
        assert cargo.argvs == [
            [
                "cargo",
                "build",
                "--manifest-path",
                str(CLI_WORKSPACE_CARGO_TOML),
                "--release",
                "--bin",
                "vcs-adapters-fixture",
                "--bin",
                "vcs-adapters-fixture-stub",
                _GUARDED,
            ]
        ]

    def test_the_cli_cross_compile_builds_the_shipped_binaries_then_the_canary(
        self, cargo, staging_nothing
    ):
        tb.cli_cross_compile(cargo)

        shipped = [
            "cargo",
            "zigbuild",
            "--manifest-path",
            str(CLI_WORKSPACE_CARGO_TOML),
            "--release",
            "--target",
        ]
        assert cargo.argvs == [
            argv
            for triple, _ in TARGETS
            for argv in (
                [*shipped, triple, _GUARDED],
                [
                    *shipped,
                    triple,
                    "-p",
                    "test-loopback-canary",
                    "--features",
                    "test-loopback",
                    "--target-dir",
                    str(CANARY_CROSS_TARGET_DIR),
                    "--config",
                    "profile.release.debug-assertions=true",
                    _GUARDED,
                ],
            )
        ]
        assert all(kwargs["pty"] is True for _, _, kwargs in cargo.calls)

    def test_the_shipped_cross_compile_carries_no_config_override(self):
        for triple, _ in TARGETS:
            arguments = tb.shipped_cli_cross_compile(triple).arguments
            assert arguments == ("--release", "--target", triple)

    def test_the_cli_cross_compile_stops_when_the_canary_lacks_the_marker(
        self, cargo, staging_nothing, monkeypatch
    ):
        staged = []
        monkeypatch.setattr(
            tb.shutil, "copy2", lambda source, _: staged.append(source)
        )
        monkeypatch.setattr(tb, "_assert_no_test_loopback", lambda _: None)

        with pytest.raises(RuntimeError, match="does not see the marker"):
            tb.cli_cross_compile(cargo)

        assert len(cargo.argvs) == 2
        assert not any(
            CANARY_CROSS_TARGET_DIR in Path(source).parents for source in staged
        )


def _last_line_delivered_before_each_staging(
    monkeypatch, cross_compile: Callable[[], object]
) -> list[tuple[Path, str, str]]:
    delivered = []
    with _piped_stdout() as pipe:

        def record(source: Path, asset: Path) -> None:
            lines = pipe.getvalue().decode().splitlines()
            delivered.append((source, asset.name, lines[-1] if lines else ""))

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


def _write_linux_binary_for_macos(
    target: Path, macos_triple: str, name: str
) -> None:
    binary = target / macos_triple / "release" / name
    binary.parent.mkdir(parents=True, exist_ok=True)
    binary.write_bytes(b"\x7fELF")


def _write_clean_release_but_one_server(
    target: Path, tainted_triple: str, contents: bytes
) -> None:
    for triple, _ in TARGETS:
        for name in tb._CLI_RELEASE_BINARIES:
            _write_release_binary(target, triple, name)
    _write_release_binary(
        target, tainted_triple, "accelerator-visualiser", contents=contents
    )


@pytest.fixture
def staging(monkeypatch, tmp_path) -> Path:
    directory = tmp_path / "staging"
    monkeypatch.setattr(tb, "raise_descriptor_limit", lambda: None)
    monkeypatch.setattr(tb, "RELEASE_STAGING", directory)
    return directory


@pytest.fixture
def staging_only(staging, monkeypatch, tmp_path) -> Path:
    monkeypatch.setattr(tb, "CLI_DIR", tmp_path)
    for later_check in (
        "_assert_static_elf",
        "_assert_fixture_pair",
        "_prove_scan_sees_cross_compiled_canary",
    ):
        monkeypatch.setattr(tb, later_check, lambda *_: None)
    return staging


class TestScanningReleaseBinaries:
    def test_the_cli_cross_compile_names_each_binary_before_staging_it(
        self, cargo, staging_nothing, monkeypatch
    ):
        delivered = _last_line_delivered_before_each_staging(
            monkeypatch, lambda: tb.cli_cross_compile(cargo)
        )

        assert delivered == [
            (
                tb.CLI_DIR / "target" / triple / "release" / name,
                f"{name}-{platform}",
                _pass_line(f"{name}-{platform}", triple),
            )
            for triple, platform in TARGETS
            for name in tb._CLI_RELEASE_BINARIES
        ]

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

    def test_the_cli_cross_compile_requires_every_linux_binary_to_be_static(
        self, cargo, staging_nothing, monkeypatch
    ):
        checked = []
        monkeypatch.setattr(tb, "_assert_static_elf", checked.append)

        tb.cli_cross_compile(cargo)

        assert checked == [
            tb.CLI_DIR / "target" / triple / "release" / name
            for triple, platform in TARGETS
            if platform.startswith("linux")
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

    def test_the_cli_cross_compile_neither_stages_nor_names_a_foreign_binary(
        self, cargo, staging, monkeypatch, tmp_path, capsys
    ):
        triple, platform = TARGETS[0]
        target = tmp_path / "target"
        monkeypatch.setattr(tb, "CLI_DIR", tmp_path)
        for name in tb._CLI_RELEASE_BINARIES:
            _write_release_binary(target, triple, name)
        _write_linux_binary_for_macos(target, triple, "accelerator-linear")
        refused = f"accelerator-linear-{platform}"

        with pytest.raises(RuntimeError, match="unexpected magic bytes"):
            tb.cli_cross_compile(cargo)

        assert not (staging / refused).exists()
        assert refused not in capsys.readouterr().out

    def test_the_cli_cross_compile_neither_stages_nor_names_a_foreign_server(
        self, cargo, staging_only, tmp_path, capsys
    ):
        triple, platform = TARGETS[0]
        target = tmp_path / "target"
        _write_clean_release_but_one_server(target, triple, b"")
        _write_linux_binary_for_macos(target, triple, "accelerator-visualiser")
        refused = f"accelerator-visualiser-{platform}"

        with pytest.raises(RuntimeError, match="unexpected magic bytes"):
            tb.cli_cross_compile(cargo)

        assert not (staging_only / refused).exists()
        assert refused not in capsys.readouterr().out

    def test_a_marker_refusal_shows_only_the_message_with_the_staged_name(
        self, cargo, staging_only, tmp_path
    ):
        triple, platform = TARGETS[0]
        _write_clean_release_but_one_server(
            tmp_path / "target", triple, _MARKER
        )

        with pytest.raises(RuntimeError) as refusal:
            tb.cli_cross_compile(cargo)

        shown = "".join(traceback.format_exception(refusal.value))
        assert re.findall(r"^RuntimeError: (\S+)", shown, re.MULTILINE) == [
            f"accelerator-visualiser-{platform}:"
        ]

    @pytest.mark.parametrize(("bypassed_triple", "platform"), TARGETS)
    def test_the_cli_cross_compile_refuses_a_server_with_the_e2e_bypass(
        self, cargo, staging_only, tmp_path, bypassed_triple, platform
    ):
        _write_clean_release_but_one_server(
            tmp_path / "target",
            bypassed_triple,
            b"\0ACCELERATOR_VISUALISER_E2E_INSECURE\0",
        )

        with pytest.raises(RuntimeError, match="E2E_INSECURE"):
            tb.cli_cross_compile(cargo)

        assert not (
            staging_only / f"accelerator-visualiser-{platform}"
        ).exists()

    def test_the_cli_cross_compile_stages_the_server_of_every_target(
        self, cargo, staging_only, tmp_path
    ):
        target = tmp_path / "target"
        for triple, _ in TARGETS:
            _write_clean_release_but_one_server(target, triple, b"")
        for triple, _ in TARGETS:
            _write_release_binary(
                target,
                triple,
                "accelerator-visualiser",
                contents=triple.encode(),
            )

        tb.cli_cross_compile(cargo)

        assert {
            platform: (staging_only / f"accelerator-visualiser-{platform}")
            .read_bytes()
            .endswith(triple.encode())
            for triple, platform in TARGETS
        } == {platform: True for _, platform in TARGETS}

    def test_the_cli_cross_compile_stages_no_binary_twice(
        self, cargo, staging_nothing, monkeypatch
    ):
        staged = []
        monkeypatch.setattr(
            tb.shutil, "copy2", lambda _, asset: staged.append(asset.name)
        )

        tb.cli_cross_compile(cargo)

        assert sorted(staged) == sorted(set(staged))

    def test_the_cli_cross_compile_stages_only_what_the_release_check_allows(
        self, cargo, staging_nothing, monkeypatch
    ):
        release = StagedRelease.in_checkout()
        allowed = {
            path.name for path in (*release.published, *release.verify_programs)
        }
        staged = set()
        monkeypatch.setattr(
            tb.shutil, "copy2", lambda _, asset: staged.add(asset.name)
        )

        tb.cli_cross_compile(cargo)

        assert staged
        assert staged - allowed == set()

    @pytest.mark.parametrize(("marked_triple", "platform"), TARGETS)
    def test_the_cli_cross_compile_refuses_a_marked_server(
        self, cargo, staging_only, tmp_path, capsys, marked_triple, platform
    ):
        _write_clean_release_but_one_server(
            tmp_path / "target", marked_triple, _MARKER
        )
        refused = f"accelerator-visualiser-{platform}"

        with pytest.raises(RuntimeError, match=f"^{refused}: .*test-loopback"):
            tb.cli_cross_compile(cargo)

        assert not (staging_only / refused).exists()
        assert refused not in capsys.readouterr().out

    def test_every_attached_binary_is_scanned(
        self, cargo, staging_nothing, capsys
    ):
        from tasks.github import published_files

        accompanying = {".gz", ".json", ".minisig", ".sealed", ".sig", ".txt"}
        attached = {
            upload.name
            for upload in published_files()
            if upload.suffix not in accompanying
        }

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


_CANARY_TRIPLE = "aarch64-apple-darwin"
_CANARY_MACH_O = b"\xcf\xfa\xed\xfe"


class TestProveScanSeesCrossCompiledCanary:
    def _canary(self, monkeypatch, tmp_path, contents: bytes | None) -> Path:
        monkeypatch.setattr(tb, "CANARY_CROSS_TARGET_DIR", tmp_path)
        canary = tmp_path / _CANARY_TRIPLE / "release" / "test-loopback-canary"
        if contents is not None:
            canary.parent.mkdir(parents=True)
            canary.write_bytes(contents)
        return canary

    def test_passes_on_a_canary_carrying_the_marker(
        self, cargo, monkeypatch, tmp_path, capsys
    ):
        self._canary(
            monkeypatch,
            tmp_path,
            _CANARY_MACH_O + b"\0ACCELERATOR_CANARY_TEST_LOOPBACK_MARKER\0",
        )

        tb._prove_scan_sees_cross_compiled_canary(cargo, _CANARY_TRIPLE)

        assert capsys.readouterr().out.splitlines()[-1] == (
            f"test-loopback scan: sees the canary's marker on {_CANARY_TRIPLE}"
        )

    def test_the_success_line_reaches_a_piped_stdout_at_once(
        self, cargo, monkeypatch, tmp_path
    ):
        self._canary(
            monkeypatch,
            tmp_path,
            _CANARY_MACH_O + b"\0ACCELERATOR_CANARY_TEST_LOOPBACK_MARKER\0",
        )

        delivered = _delivered_through_a_pipe(
            lambda: tb._prove_scan_sees_cross_compiled_canary(
                cargo, _CANARY_TRIPLE
            )
        )

        assert delivered.splitlines()[-1:] == [
            f"test-loopback scan: sees the canary's marker on {_CANARY_TRIPLE}"
        ]

    def test_refuses_a_canary_without_the_marker(
        self, cargo, monkeypatch, tmp_path
    ):
        canary = self._canary(
            monkeypatch, tmp_path, _CANARY_MACH_O + b"\0no marker here\0"
        )

        with pytest.raises(RuntimeError) as refusal:
            tb._prove_scan_sees_cross_compiled_canary(cargo, _CANARY_TRIPLE)

        assert str(refusal.value).startswith(
            f"{canary}: the test-loopback scan does not see the marker in a "
            "canary built with test-loopback"
        )

    def test_refuses_when_the_shipped_artefacts_guard_misses_the_marker(
        self, cargo, monkeypatch, tmp_path
    ):
        self._canary(
            monkeypatch,
            tmp_path,
            _CANARY_MACH_O + b"\0ACCELERATOR_CANARY_TEST_LOOPBACK_MARKER\0",
        )
        monkeypatch.setattr(tb, "_assert_no_test_loopback", lambda _: None)

        with pytest.raises(RuntimeError, match="does not see the marker"):
            tb._prove_scan_sees_cross_compiled_canary(cargo, _CANARY_TRIPLE)

    def test_refuses_a_canary_of_the_wrong_format(
        self, cargo, monkeypatch, tmp_path
    ):
        self._canary(
            monkeypatch,
            tmp_path,
            b"\x7fELF\0ACCELERATOR_CANARY_TEST_LOOPBACK_MARKER\0",
        )

        with pytest.raises(RuntimeError, match="magic bytes"):
            tb._prove_scan_sees_cross_compiled_canary(cargo, _CANARY_TRIPLE)

    def test_raises_when_no_canary_was_built(
        self, cargo, monkeypatch, tmp_path
    ):
        self._canary(monkeypatch, tmp_path, None)

        with pytest.raises(FileNotFoundError):
            tb._prove_scan_sees_cross_compiled_canary(cargo, _CANARY_TRIPLE)


# ── retrying a build script cargo could not execute ───────────────────

RETRYING = Function(
    "tasks.shared.build_script_retry",
    "run_cargo_retrying_an_unexecutable_build_script",
)


def _unexecutable_then(*results: Result) -> RecordingContext:
    return RecordingContext.replaying(
        Result(
            stdout="", stderr=UNEXECUTABLE_VISUALISER_BUILD_SCRIPT, exited=101
        ),
        *results,
    )


class TestRetryingAnUnexecutableBuildScript:
    @pytest.mark.parametrize("dev_build", [tb.server_dev, tb.cli_dev])
    def test_the_dev_builds_retry_an_unexecutable_build_script_once(
        self, dev_build
    ):
        context = _unexecutable_then(Result(stdout="", exited=0))

        dev_build(context)

        first, second = context.argvs
        assert first == second

    def test_release_builds_never_retry(self):
        context = _unexecutable_then()

        with pytest.raises(UnexpectedExit):
            tb.server_release(context)

        assert len(context.calls) == 1

    def test_only_the_dev_builds_retry_an_unexecutable_build_script(self):
        graph = call_graph(_REPO_ROOT)

        retrying = {
            function
            for function in graph.references
            if function.module != RETRYING.module
            and graph.reaches(function, RETRYING)
        }

        assert retrying == {
            Function("tasks.build", "server_dev"),
            Function("tasks.build", "cli_dev"),
        }
