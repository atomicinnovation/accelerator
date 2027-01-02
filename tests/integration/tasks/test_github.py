import hashlib
import json
import os
import shlex
import shutil
import signal
import subprocess
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from functools import partial
from pathlib import Path
from types import MappingProxyType
from unittest.mock import MagicMock

import pytest
from invoke import Config, Context

import tasks.github as gh
from tasks.github import (
    AssetVerificationError,
    create_release,
    download_and_verify,
    download_release_asset,
    is_prerelease_version,
    upload_and_verify_release,
    upload_release_asset,
    verify_release_asset,
)
from tasks.shared.draft_upload import (
    HostedFile,
    IncompleteUploadError,
    ReleaseHostError,
    upload_every_file,
)
from tasks.shared.errors import InvalidVersionError
from tasks.shared.paths import (
    DEBUG_ARCHIVE_DIRS,
    DISPATCHED_SUBBINARIES,
    TREE_ARTEFACTS,
)
from tasks.shared.targets import TARGETS
from tasks.shared.workflow_annotations import ANNOTATIONS_FILE_NAME
from tests.integration.tasks.release_host import (
    SECONDARY_RATE_LIMIT,
    ReleaseHost,
    UploadFault,
)
from tests.support.artefacts import build_shim
from tests.support.tools import require

_PLATFORMS = tuple(platform for _, platform in TARGETS)
_REPO_ROOT = Path(__file__).resolve().parents[3]

# Descriptions the hand-written manifest fixture below carries per token —
# real releases source these from each sub-binary crate's own
# `package.description` (see `tasks.manifest._read_description`); this fixture
# just needs a stable string per token, not the crate's literal text.
_SUBBINARY_DESCRIPTIONS: Mapping[str, str] = MappingProxyType(
    {
        "visualiser": "Launch the interactive meta-directory visualiser",
        "vcs": "The vcs detect|status|log|guard sub-binary.",
        "work": "The work create|show|resolve|diff|update sub-binary.",
        "corpus": "The corpus adr|metadata|linkage|frontmatter sub-binary.",
        "collaboration": (
            "The collaboration pr base-repo|update-body sub-binary."
        ),
        "migrate": "Apply pending meta-directory schema migrations.",
        "design": (
            "The design validate-source|resolve-auth|scrub-secrets|"
            "notify-downgrade|audit-cue-phrases sub-binary."
        ),
        "linear": (
            "The linear create|update|show|search|comment|transition|"
            "attach|init sub-binary."
        ),
        "jira": (
            "The jira create|update|show|search|comment|transition|attach|"
            "init|fields|resolve-fields sub-binary."
        ),
        "research": "The research fetch sub-binary.",
        "shortcut": "The shortcut init|show|search sub-binary.",
    }
)


@pytest.fixture(autouse=True)
def runner_temp(tmp_path_factory, monkeypatch) -> Path:
    runner_temp = tmp_path_factory.mktemp("runner-temp")
    monkeypatch.setenv("RUNNER_TEMP", str(runner_temp))
    return runner_temp


def _annotations(runner_temp: Path) -> list[str]:
    annotations = runner_temp / ANNOTATIONS_FILE_NAME
    return annotations.read_text().splitlines() if annotations.exists() else []


@pytest.fixture
def ctx():
    m = MagicMock(spec=Context)
    m.run.return_value = MagicMock(return_code=0, stdout="")
    return m


# ── create_release() ─────────────────────────────────────────────────


class TestCreateRelease:
    def test_stable_version_no_prerelease_flag(self, ctx):
        create_release(ctx, target_version="1.20.0")
        cmd = ctx.run.call_args.args[0]
        assert "gh release create v1.20.0" in cmd
        assert "--draft" in cmd
        assert "--prerelease" not in cmd

    def test_prerelease_version_adds_prerelease_flag(self, ctx):
        create_release(ctx, target_version="1.20.0-pre.5")
        cmd = ctx.run.call_args.args[0]
        assert "v1.20.0-pre.5" in cmd
        assert "--prerelease" in cmd

    def test_uses_v_prefixed_draft_tag(self, ctx):
        create_release(ctx, target_version="1.20.0")
        cmd = ctx.run.call_args.args[0]
        assert "v1.20.0" in cmd
        assert "--draft" in cmd

    def test_creates_the_release_only_against_an_existing_tag(self, ctx):
        create_release(ctx, target_version="1.20.0")
        assert "--verify-tag" in shlex.split(ctx.run.call_args.args[0])

    def test_malformed_version_raises_before_run(self, ctx):
        with pytest.raises(InvalidVersionError):
            create_release(ctx, target_version="not-a-version")
        ctx.run.assert_not_called()


# ── upload_release_asset() ────────────────────────────────────────────


class TestUploadReleaseAsset:
    def test_runs_gh_release_upload(self, ctx, tmp_path):
        path = tmp_path / "binary"
        path.write_bytes(b"\x00")
        upload_release_asset(ctx, "v1.20.0", path)
        ctx.run.assert_called_once()
        assert "gh release upload" in ctx.run.call_args.args[0]
        assert "v1.20.0" in ctx.run.call_args.args[0]


# ── download_release_asset() ──────────────────────────────────────────


class TestDownloadReleaseAsset:
    def test_success_writes_file(self, ctx, tmp_path):
        out = tmp_path / "out"
        captured = {}

        def fake_run(cmd, **kwargs):
            captured["cmd"] = cmd
            Path(cmd[cmd.index("--output") + 1]).write_bytes(b"data")
            return MagicMock(returncode=0, stderr="")

        with pytest.MonkeyPatch().context() as mp:
            mp.setattr(subprocess, "run", fake_run)
            download_release_asset(ctx, "v1.20.0", "binary", out)

        assert out.read_bytes() == b"data"
        cmd = captured["cmd"]
        assert "--pattern" in cmd
        assert cmd[cmd.index("--pattern") + 1] == "binary"

    def test_non_zero_exit_raises(self, ctx, tmp_path):
        out = tmp_path / "out"
        with pytest.MonkeyPatch().context() as mp:
            mp.setattr(
                subprocess,
                "run",
                lambda *a, **kw: MagicMock(returncode=1, stderr="not found"),
            )
            with pytest.raises(
                AssetVerificationError, match="gh release download failed"
            ):
                download_release_asset(ctx, "v1.20.0", "binary", out)

    def test_a_download_that_outlasts_its_limit_raises(
        self, ctx, tmp_path, mocker
    ):
        mocker.patch.object(
            subprocess,
            "run",
            side_effect=subprocess.TimeoutExpired(["gh"], 120),
        )

        with pytest.raises(
            AssetVerificationError, match="timed out for binary"
        ):
            download_release_asset(ctx, "v1.20.0", "binary", tmp_path / "out")


# ── verify_release_asset() ────────────────────────────────────────────


class TestVerifyReleaseAsset:
    def test_matching_hash_passes(self, ctx, tmp_path):
        path = tmp_path / "f"
        path.write_bytes(b"hello\n")
        expected = (
            "5891b5b522d5df086d0ff0b110fbd9d21bb4fc7163af34d08286a2e846f6be03"
        )
        verify_release_asset(ctx, path, expected)

    def test_hash_mismatch_raises(self, ctx, tmp_path):
        path = tmp_path / "f"
        path.write_bytes(b"hello\n")
        with pytest.raises(AssetVerificationError, match="expected sha256"):
            verify_release_asset(ctx, path, "b" * 64)


# ── download_and_verify() ─────────────────────────────────────────────


class TestDownloadAndVerify:
    def _fake_download(self, content: bytes):
        def fake(ctx, tag, asset_name, output_path):
            output_path.write_bytes(content)

        return fake

    def test_matching_hash_passes(self, ctx, mocker):
        expected = (
            "5891b5b522d5df086d0ff0b110fbd9d21bb4fc7163af34d08286a2e846f6be03"
        )
        mocker.patch.object(
            gh,
            "download_release_asset",
            side_effect=self._fake_download(b"hello\n"),
        )
        download_and_verify(ctx, "v1.20.0", "binary", expected)

    def test_hash_mismatch_raises(self, ctx, mocker):
        mocker.patch.object(
            gh,
            "download_release_asset",
            side_effect=self._fake_download(b"hello\n"),
        )
        with pytest.raises(AssetVerificationError, match="expected sha256"):
            download_and_verify(ctx, "v1.20.0", "binary", "b" * 64)

    def test_temp_file_cleaned_up_on_success(self, ctx, mocker, tmp_path):
        expected = (
            "5891b5b522d5df086d0ff0b110fbd9d21bb4fc7163af34d08286a2e846f6be03"
        )
        created = []

        original_download = self._fake_download(b"hello\n")

        def tracking_download(ctx, tag, asset_name, output_path):
            created.append(output_path)
            original_download(ctx, tag, asset_name, output_path)

        mocker.patch.object(
            gh, "download_release_asset", side_effect=tracking_download
        )
        download_and_verify(ctx, "v1.20.0", "binary", expected)
        assert len(created) == 1
        assert not created[0].exists()

    def test_temp_file_cleaned_up_on_failure(self, ctx, mocker):
        created = []

        def tracking_download(ctx, tag, asset_name, output_path):
            created.append(output_path)
            output_path.write_bytes(b"hello\n")

        mocker.patch.object(
            gh, "download_release_asset", side_effect=tracking_download
        )
        with pytest.raises(AssetVerificationError):
            download_and_verify(ctx, "v1.20.0", "binary", "b" * 64)
        assert len(created) == 1
        assert not created[0].exists()


# ── is_prerelease_version() ───────────────────────────────────────────


class TestIsPreReleaseVersion:
    def test_stable_returns_false(self):
        assert is_prerelease_version("1.20.0") is False

    def test_pre_suffix_returns_true(self):
        assert is_prerelease_version("1.20.0-pre.1") is True

    def test_rc_suffix_returns_true(self):
        assert is_prerelease_version("1.20.0-rc.1") is True

    def test_pre_with_build_metadata_returns_true(self):
        assert is_prerelease_version("1.20.0-pre.2+build.42") is True

    def test_incomplete_version_raises(self):
        with pytest.raises(InvalidVersionError):
            is_prerelease_version("1.20")

    def test_empty_string_raises(self):
        with pytest.raises(InvalidVersionError):
            is_prerelease_version("")

    def test_none_raises(self):
        with pytest.raises(InvalidVersionError):
            is_prerelease_version(None)


# ── upload_and_verify_release() (unified single-gate publish) ─────────


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _setup_release(mocker, tmp_path: Path, *, create: bool = True) -> None:
    mocker.patch.object(
        gh,
        "debug_archive_path",
        side_effect=lambda token, p, _dir: (
            tmp_path / f"accelerator-{token}-{p}.debug.tar.gz"
        ),
    )
    mocker.patch.object(
        gh,
        "cli_binary_path",
        side_effect=lambda name, p: tmp_path / f"{name}-{p}",
    )
    mocker.patch.object(
        gh,
        "subbinary_asset_path",
        side_effect=lambda token, p: tmp_path / f"accelerator-{token}-{p}",
    )
    mocker.patch.object(
        gh,
        "tree_artifact_asset_path",
        side_effect=lambda name, p: tmp_path / f"accelerator-{name}-{p}.tar.gz",
    )
    manifest = tmp_path / "manifest.json"
    manifest_sig = tmp_path / "manifest.minisig"
    notices = tmp_path / "accelerator-third-party-notices.txt"
    mocker.patch.object(gh, "RELEASE_MANIFEST", manifest)
    mocker.patch.object(gh, "RELEASE_MANIFEST_SIG", manifest_sig)
    mocker.patch.object(gh, "ATTRIBUTION_ARTEFACT_STAGED", notices)
    if create:
        notices.write_text("third-party notices\n")
        for platform in _PLATFORMS:
            for name in TREE_ARTEFACTS:
                archive = tmp_path / f"accelerator-{name}-{platform}.tar.gz"
                archive.write_bytes(b"\x00" * 8)
                archive.with_name(archive.name + ".minisig").write_text("sig")
                archive.with_name(archive.name + ".sealed").write_bytes(b"{}")
                archive.with_name(archive.name + ".sealed.sig").write_text(
                    "sig"
                )
            for token in DISPATCHED_SUBBINARIES:
                (tmp_path / f"accelerator-{token}-{platform}").write_bytes(
                    b"\x00" * 4
                )
                (
                    tmp_path / f"accelerator-{token}-{platform}.minisig"
                ).write_text("sig")
            for token in DEBUG_ARCHIVE_DIRS:
                (
                    tmp_path / f"accelerator-{token}-{platform}.debug.tar.gz"
                ).write_bytes(b"\x00" * 8)
            (tmp_path / f"accelerator-{platform}").write_bytes(b"\x00" * 4)
            (tmp_path / f"accelerator-{platform}.minisig").write_text("sig")
            # The shared accelerator-visualiser-{platform} binary (staged above)
            # doubles as the manifest-flow sub-binary asset; sign it once.
            (
                tmp_path / f"accelerator-visualiser-{platform}.minisig"
            ).write_text("sig")
            (tmp_path / f"accelerator-vcs-{platform}").write_bytes(b"\x00" * 4)
            (tmp_path / f"accelerator-vcs-{platform}.minisig").write_text("sig")
            (tmp_path / f"accelerator-work-{platform}").write_bytes(b"\x00" * 4)
            (tmp_path / f"accelerator-work-{platform}.minisig").write_text(
                "sig"
            )
            (tmp_path / f"accelerator-migrate-{platform}").write_bytes(
                b"\x00" * 4
            )
            (tmp_path / f"accelerator-migrate-{platform}.minisig").write_text(
                "sig"
            )
        manifest.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "version": "1.20.0",
                    "binaries": {
                        token: {
                            "description": _SUBBINARY_DESCRIPTIONS[token],
                            "platforms": {
                                p: {
                                    "sha256": _sha256(b"\x00" * 4),
                                    "signature": "sig",
                                }
                                for p in _PLATFORMS
                            },
                        }
                        for token in DISPATCHED_SUBBINARIES
                    },
                    "artifacts": {
                        name: {
                            "description": name,
                            "platforms": {
                                p: {
                                    "sha256": _sha256(b"\x00" * 8),
                                    "signature": "sig",
                                    "archive_size": 8,
                                    "uncompressed_size": 8,
                                    "entry_count": 1,
                                }
                                for p in _PLATFORMS
                            },
                        }
                        for name in TREE_ARTEFACTS
                    },
                }
            )
        )
        manifest_sig.write_text("sig")


_LINUX_LONGEST_ARGUMENT_BYTES = 128 * 1024
_MACOS_LONGEST_COMMAND_BYTES = 1024 * 1024

_LISTING_PRINTED_BY_GH = """\
{"assets":[{"apiUrl":"https://api.github.com/repos/o/r/releases/assets/1",\
"contentType":"application/octet-stream","createdAt":"2027-01-01T15:02:09Z",\
"digest":"sha256:5140c9c62dee0915dabccf1754699d9a\
4879d8dafbfb6b4b77f38536e3d2a091","downloadCount":6,\
"id":"RA_kwDORnRTdc46q3gj","label":"","name":"manifest.minisig","size":308,\
"state":"uploaded","updatedAt":"2027-01-01T15:02:09Z",\
"url":"https://github.com/o/r/releases/download/v1/manifest.minisig"}]}
"""


def _preserved_after(failure: type[BaseException]) -> list[str]:
    return [
        "::error title=Launcher/manifest release v1.20.0::"
        f"{failure.__name__} — draft + tag PRESERVED for triage"
    ]


@pytest.fixture
def context() -> Context:
    return Context(Config(overrides={"run": {"in_stream": False}}))


@pytest.fixture
def host(tmp_path, monkeypatch) -> ReleaseHost:
    host = ReleaseHost(tmp_path / "release-host")
    monkeypatch.setenv("PATH", f"{host.root}{os.pathsep}{os.environ['PATH']}")
    return host


@pytest.fixture
def staged(mocker, tmp_path) -> Path:
    staged = tmp_path / "staged"
    staged.mkdir()
    _setup_release(mocker, staged)
    mocker.patch.object(gh, "_run_shim")
    return staged


@pytest.fixture(autouse=True)
def pauses(mocker) -> list[float]:
    pauses: list[float] = []
    mocker.patch.object(
        gh,
        "upload_every_file",
        partial(upload_every_file, sleep=pauses.append),
    )
    return pauses


def _published() -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in gh.published_files()}


def _once_uploaded(mocker, then: Callable[[], None]) -> None:
    upload = gh.upload_every_file

    def upload_then(*arguments):
        upload(*arguments)
        then()

    mocker.patch.object(gh, "upload_every_file", upload_then)


@contextmanager
def _interrupted_when(
    condition: Callable[[], bool],
) -> Iterator[threading.Event]:
    interrupted = threading.Event()
    over = threading.Event()

    def interrupt() -> None:
        while not condition():
            if over.wait(0.02):
                return
        os.kill(os.getpid(), signal.SIGINT)
        interrupted.set()

    thread = threading.Thread(target=interrupt, daemon=True)
    thread.start()
    try:
        yield interrupted
    finally:
        over.set()
        thread.join()


def _expire_a_limit_only_on_a_hanging_call(
    monkeypatch, host: ReleaseHost
) -> None:
    class Process(subprocess.Popen):
        def communicate(self, *sent, timeout=None):
            while True:
                try:
                    return super().communicate(*sent, timeout=0.05)
                except subprocess.TimeoutExpired:
                    if not host.hangs_in(self.pid):
                        continue
                if timeout is None:
                    pytest.fail("no limit ends the call that hangs")
                raise subprocess.TimeoutExpired(self.args, timeout)

    monkeypatch.setattr(subprocess, "Popen", Process)


@pytest.mark.usefixtures("staged")
class TestUploadAndVerifyRelease:
    def test_every_published_file_goes_up_in_one_call(self, context, host):
        upload_and_verify_release(context, "1.20.0")

        [upload] = host.uploads
        assert sorted(upload) == sorted(_published())
        [call] = [call for call in host.calls if call[1] == "upload"]
        assert "--clobber" in call
        assert host.files == _published()

    def test_publishing_once_is_the_last_call(self, context, host):
        upload_and_verify_release(context, "1.20.0")

        assert host.calls[-1] == ["release", "edit", "v1.20.0", "--draft=false"]
        assert [call[1] for call in host.calls].count("edit") == 1
        assert not host.draft

    def test_a_broken_upload_sends_only_what_is_missing_and_publishes_all(
        self, context, host, pauses
    ):
        host.script_uploads(UploadFault(stops_after=20, leaves_partial=5))

        upload_and_verify_release(context, "1.20.0")

        first, second = host.uploads
        assert sorted(second) == sorted(first[20:])
        assert host.files == _published()
        assert not host.draft
        assert pauses == [10]

    def test_a_rate_limited_upload_waits_a_minute_before_it_goes_on(
        self, context, host, pauses
    ):
        host.script_uploads(
            UploadFault(stops_after=80, message=SECONDARY_RATE_LIMIT)
        )

        upload_and_verify_release(context, "1.20.0")

        assert pauses == [60]
        assert host.files == _published()

    def test_a_lost_file_that_no_later_check_downloads_is_sent_again(
        self, context, host
    ):
        lost = f"accelerator-visualiser-{_PLATFORMS[0]}.debug.tar.gz"
        host.script_uploads(UploadFault(loses=(lost,)))

        upload_and_verify_release(context, "1.20.0")

        assert host.uploads[1:] == [[lost]]
        assert host.files == _published()

    def test_a_host_without_digests_is_judged_by_sizes(self, context, host):
        host.script_uploads(UploadFault(digests=False))

        upload_and_verify_release(context, "1.20.0")

        assert len(host.uploads) == 1
        assert not host.draft

    def test_an_upload_that_keeps_failing_leaves_a_draft(
        self, context, host, runner_temp
    ):
        host.script_uploads(*[UploadFault(stops_after=0)] * 9)

        with pytest.raises(ReleaseHostError, match="HTTP 502"):
            upload_and_verify_release(context, "1.20.0")

        assert host.draft
        assert len(host.uploads) == 4
        assert {call[1] for call in host.calls} == {"upload", "view"}
        assert _annotations(runner_temp) == _preserved_after(ReleaseHostError)

    def test_a_file_that_never_arrives_leaves_a_draft_and_is_named(
        self, context, host
    ):
        lost = "manifest.minisig"
        host.script_uploads(*[UploadFault(loses=(lost,))] * 9)

        with pytest.raises(IncompleteUploadError, match=f"{lost}: missing"):
            upload_and_verify_release(context, "1.20.0")

        assert host.draft

    def test_an_upload_that_outlasts_its_limit_is_ended_and_retried(
        self, context, host, monkeypatch, capsys
    ):
        _expire_a_limit_only_on_a_hanging_call(monkeypatch, host)
        host.script_uploads(UploadFault(stops_after=5, hangs=True))

        upload_and_verify_release(context, "1.20.0")

        assert len(host.uploads) == 2
        assert host.files == _published()
        assert (
            f"gh release upload did not end within {gh.UPLOAD_LIMIT_SECONDS} s"
            in capsys.readouterr().out
        )

    def test_an_interrupted_upload_leaves_a_draft_that_a_rerun_completes(
        self, context, host, runner_temp
    ):
        host.script_uploads(
            UploadFault(stops_after=20, leaves_partial=5, hangs=True)
        )

        with (
            pytest.raises(KeyboardInterrupt),
            _interrupted_when(lambda: host.hanging),
        ):
            upload_and_verify_release(context, "1.20.0")

        assert host.draft
        assert [call[1] for call in host.calls] == ["upload"]
        assert _annotations(runner_temp) == _preserved_after(KeyboardInterrupt)

        upload_and_verify_release(context, "1.20.0")

        assert host.files == _published()
        assert not host.draft

    def test_a_rerun_replaces_every_file_of_a_preserved_draft(
        self, context, host, mocker
    ):
        mocker.patch.object(
            gh, "_run_shim", side_effect=AssetVerificationError("bad")
        )
        with pytest.raises(AssetVerificationError):
            upload_and_verify_release(context, "1.20.0")
        mocker.patch.object(gh, "_run_shim")

        upload_and_verify_release(context, "1.20.0")

        assert sorted(host.uploads[1]) == sorted(_published())
        assert not host.draft

    def test_reverifies_every_tree_archive_and_attestation(
        self, context, host, mocker
    ):
        inline = mocker.patch.object(gh, "_reverify_subbinary")
        detached = mocker.patch.object(gh, "_reverify_via_shim")
        upload_and_verify_release(context, "1.20.0")
        tree = len(TREE_ARTEFACTS) * len(_PLATFORMS)
        # Each tree archive re-verifies by inline sig, like a sub-binary; each
        # .sealed re-verifies by detached sig, via the shim.
        assert inline.call_count == (
            len(DISPATCHED_SUBBINARIES) * len(_PLATFORMS) + tree
        )
        assert detached.call_count == len(_PLATFORMS) + 1 + tree

    def test_skipped_tree_artifacts_upload_and_reverify_none(
        self, context, host, staged
    ):
        # Drop the artifacts map, mirroring the skip-tree-artifacts escape, and
        # remove the staged archives so a stray upload would fail the run.
        manifest = staged / "manifest.json"
        document = json.loads(manifest.read_text())
        del document["artifacts"]
        manifest.write_text(json.dumps(document))
        for name in TREE_ARTEFACTS:
            for archive in staged.glob(f"accelerator-{name}-*"):
                archive.unlink()

        upload_and_verify_release(context, "1.20.0")

        assert not host.draft
        assert not any(
            uploaded.startswith(f"accelerator-{name}-")
            for name in TREE_ARTEFACTS
            for uploaded in host.files
        )

    def test_missing_asset_raises_before_upload(self, context, host, staged):
        (staged / "manifest.minisig").unlink()

        with pytest.raises(FileNotFoundError, match=r"manifest\.minisig"):
            upload_and_verify_release(context, "1.20.0")

        assert host.calls == []

    @pytest.mark.parametrize(
        "corrupted",
        [f"accelerator-vcs-{_PLATFORMS[0]}", "manifest.json"],
        ids=["inline signature", "detached signature"],
    )
    def test_a_served_file_that_fails_its_check_keeps_the_draft(
        self, context, host, mocker, capsys, runner_temp, corrupted
    ):
        intact = _published()[corrupted]
        _once_uploaded(mocker, lambda: host.tamper_with(corrupted))

        def check_signature(_signature, binary, asset):
            if asset == corrupted and binary.read_bytes() != intact:
                raise AssetVerificationError(f"{asset}: not signed")

        mocker.patch.object(gh, "_run_shim", side_effect=check_signature)

        with pytest.raises(AssetVerificationError, match=corrupted):
            upload_and_verify_release(context, "1.20.0")

        assert host.draft
        assert {call[1] for call in host.calls} == {
            "upload",
            "view",
            "download",
        }
        output = capsys.readouterr()
        assert "PRESERVED" in output.out
        assert "::error" not in output.out + output.err
        assert _annotations(runner_temp) == _preserved_after(
            AssetVerificationError
        )

    def test_every_file_that_fails_its_check_is_named(
        self, context, host, mocker, capsys, runner_temp
    ):
        tampered = [
            f"accelerator-{name}-{_PLATFORMS[0]}" for name in ("vcs", "work")
        ]
        gone = "manifest.json"

        def damage() -> None:
            for name in tampered:
                host.tamper_with(name)
            host.lose(gone)

        _once_uploaded(mocker, damage)

        with pytest.raises(AssetVerificationError):
            upload_and_verify_release(context, "1.20.0")

        output = capsys.readouterr().out
        for name in tampered:
            assert f"{name}: AssetVerificationError: {name}: expected" in output
        assert f"{gone}: AssetVerificationError: gh release download" in output
        assert "3 of 65 checks failed" in output
        assert host.draft
        assert _annotations(runner_temp) == _preserved_after(
            AssetVerificationError
        )

    def test_every_check_is_over_before_the_release_is_published(
        self, context, host, mocker
    ):
        slow = f"accelerator-shortcut-{_PLATFORMS[-1]}"
        drafts_seen = []

        def check_signature(_signature, _binary, asset):
            if asset == slow:
                time.sleep(1)
            drafts_seen.append(host.draft)

        mocker.patch.object(gh, "_run_shim", side_effect=check_signature)

        upload_and_verify_release(context, "1.20.0")

        assert drafts_seen == [True] * 65
        assert not host.draft

    def test_an_interrupted_check_leaves_a_draft(
        self, context, host, mocker, runner_temp
    ):
        checking = threading.Event()

        with (
            pytest.raises(KeyboardInterrupt),
            _interrupted_when(checking.is_set) as interrupted,
        ):

            def check_signature(*_):
                checking.set()
                interrupted.wait()

            mocker.patch.object(gh, "_run_shim", side_effect=check_signature)
            upload_and_verify_release(context, "1.20.0")

        assert host.draft
        assert _annotations(runner_temp) == _preserved_after(KeyboardInterrupt)

    def test_an_unexpected_failure_of_a_check_keeps_the_draft(
        self, context, host, mocker, runner_temp
    ):
        mocker.patch.object(
            gh, "_reverify_subbinary", side_effect=RuntimeError("transient")
        )

        with pytest.raises(RuntimeError, match="transient"):
            upload_and_verify_release(context, "1.20.0")

        assert host.draft
        assert "delete" not in {call[1] for call in host.calls}
        assert _annotations(runner_temp) == _preserved_after(RuntimeError)


class TestGhDraftRelease:
    def test_reads_each_files_state_from_what_gh_prints(self, host):
        host.answer_view_with(_LISTING_PRINTED_BY_GH)

        assert gh.GhDraftRelease("v1.20.0").files() == [
            HostedFile(
                name="manifest.minisig",
                size=308,
                uploaded=True,
                sha256="5140c9c62dee0915dabccf1754699d9a"
                "4879d8dafbfb6b4b77f38536e3d2a091",
            )
        ]

    def test_another_tags_release_is_not_read(self, host):
        with pytest.raises(ReleaseHostError, match="release not found"):
            gh.GhDraftRelease("v1.19.0").files()


class TestBuilderSeams:
    """Pure list derivation — no signing key, no network."""

    def test_subbinary_uploads_pairs_each_asset_with_its_signature(
        self, mocker, tmp_path
    ):
        _setup_release(mocker, tmp_path, create=False)
        uploads = gh._subbinary_uploads(("alpha", "beta"))

        assert len(uploads) == 2 * len(_PLATFORMS) * 2
        for token in ("alpha", "beta"):
            for platform in _PLATFORMS:
                asset = tmp_path / f"accelerator-{token}-{platform}"
                assert asset in uploads
                assert asset.with_name(asset.name + ".minisig") in uploads

    def test_subbinary_uploads_defaults_to_todays_asset_set(self):
        uploads = gh._subbinary_uploads()

        assert len(uploads) == len(DISPATCHED_SUBBINARIES) * len(_PLATFORMS) * 2
        for token in DISPATCHED_SUBBINARIES:
            assert any(token in path.name for path in uploads)

    @pytest.mark.parametrize("platform", _PLATFORMS)
    @pytest.mark.parametrize("artefact", TREE_ARTEFACTS)
    def test_published_files_hold_each_runtime_archive_with_its_sidecars(
        self, artefact, platform
    ):
        archive = f"accelerator-{artefact}-{platform}.tar.gz"

        published = {path.name for path in gh.published_files()}

        assert published >= {
            archive,
            f"{archive}.minisig",
            f"{archive}.sealed",
            f"{archive}.sealed.sig",
        }

    def test_subbinary_reverifies_yields_one_item_per_token_per_target(
        self, ctx, mocker, tmp_path
    ):
        _setup_release(mocker, tmp_path, create=False)
        (tmp_path / "manifest.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "version": "1.20.0",
                    "binaries": {
                        token: {
                            "description": token,
                            "platforms": {
                                p: {"sha256": "a" * 64, "signature": "sig"}
                                for p in _PLATFORMS
                            },
                        }
                        for token in ("alpha", "beta")
                    },
                }
            )
        )

        items = gh._subbinary_reverifies(ctx, "v1.20.0", ("alpha", "beta"))

        assert len(items) == 2 * len(_PLATFORMS)

    def test_subbinary_reverifies_defaults_to_todays_asset_set(
        self, ctx, mocker, tmp_path
    ):
        _setup_release(mocker, tmp_path)

        items = gh._subbinary_reverifies(ctx, "v1.20.0")

        assert len(items) == len(DISPATCHED_SUBBINARIES) * len(_PLATFORMS)

    def test_the_upload_command_fits_every_systems_limits(self):
        room_for_a_long_checkout_path = 1024
        arguments = [
            len(str(path)) + room_for_a_long_checkout_path
            for path in gh.published_files()
        ]

        assert max(arguments) < _LINUX_LONGEST_ARGUMENT_BYTES
        assert sum(arguments) < _MACOS_LONGEST_COMMAND_BYTES / 2

    def test_no_two_published_files_share_a_name(self):
        names = [path.name for path in gh.published_files()]

        assert len(names) == len(set(names))

    def test_the_dispatched_registry_holds_all_sub_binary_tokens(self):
        # A deliberate anti-vacuity anchor, not a count to bump blindly: every
        # default-call assertion above would pass on an emptied registry.
        assert DISPATCHED_SUBBINARIES == (
            "visualiser",
            "vcs",
            "work",
            "corpus",
            "collaboration",
            "migrate",
            "design",
            "linear",
            "jira",
            "research",
            "shortcut",
        )


class TestReverifyViaShim:
    @pytest.fixture(scope="class")
    def shim_bin(self) -> Path:
        return build_shim()

    def _keypair(self, tmp_path: Path, name: str) -> tuple[Path, Path]:
        require("minisign")
        pub = tmp_path / f"{name}.pub"
        sec = tmp_path / f"{name}.sec"
        subprocess.run(
            ["minisign", "-G", "-W", "-f", "-p", str(pub), "-s", str(sec)],
            check=True,
            capture_output=True,
            text=True,
        )
        return pub, sec

    def _sign(self, sec: Path, target: Path) -> Path:
        sig = target.with_name(target.name + ".minisig")
        subprocess.run(
            [
                "minisign",
                "-S",
                "-s",
                str(sec),
                "-x",
                str(sig),
                "-m",
                str(target),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        return sig

    def _serve(self, mocker, payload: Path, sig: Path) -> None:
        def fake(_ctx, _tag, asset, out):
            src = sig if asset.endswith(".minisig") else payload
            shutil.copy(src, out)

        mocker.patch.object(gh, "download_release_asset", side_effect=fake)

    def test_accepts_a_committed_key_signature(
        self, ctx, mocker, tmp_path, shim_bin
    ):
        pub, sec = self._keypair(tmp_path, "release")
        payload = tmp_path / "accelerator-darwin-arm64"
        payload.write_bytes(b"launcher bytes")
        sig = self._sign(sec, payload)
        self._serve(mocker, payload, sig)
        mocker.patch.object(gh, "vendored_shim_path", return_value=shim_bin)
        mocker.patch.object(gh, "host_platform", return_value="darwin-arm64")
        mocker.patch.object(gh, "RELEASE_PUBLIC_KEY", pub)

        gh._reverify_via_shim(
            ctx, "v1", payload.name, payload.name + ".minisig"
        )

    def test_rejects_a_non_committed_key_signature(
        self, ctx, mocker, tmp_path, shim_bin
    ):
        release_pub, _release_sec = self._keypair(tmp_path, "release")
        _attacker_pub, attacker_sec = self._keypair(tmp_path, "attacker")
        payload = tmp_path / "accelerator-darwin-arm64"
        payload.write_bytes(b"launcher bytes")
        sig = self._sign(attacker_sec, payload)
        self._serve(mocker, payload, sig)
        mocker.patch.object(gh, "vendored_shim_path", return_value=shim_bin)
        mocker.patch.object(gh, "host_platform", return_value="darwin-arm64")
        # Verified against the committed key, not the (attacker) signing key —
        # so the pinning is guarded and cannot pass tautologically.
        mocker.patch.object(gh, "RELEASE_PUBLIC_KEY", release_pub)

        with pytest.raises(AssetVerificationError, match="verification failed"):
            gh._reverify_via_shim(
                ctx, "v1", payload.name, payload.name + ".minisig"
            )
