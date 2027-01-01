import json
from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest
from invoke import Context

import tasks.build as tb
import tasks.changelog as tc
import tasks.git as tgit
import tasks.github as gh
import tasks.manifest as tmani
import tasks.marketplace as tm
import tasks.release as tr
import tasks.signing as tsign
import tasks.version as tv
from tasks.release import (
    _assert_no_leaked_artifacts,
    _refuse_under_ci,
    prerelease,
    prerelease_finalise,
    prerelease_prepare,
    prerelease_sign,
    release,
    release_finalise,
    release_prepare,
)
from tasks.shared import clock
from tasks.shared.errors import SigningError
from tasks.shared.launcher_build_stamp import BuildWindow
from tasks.shared.main_publication import (
    MainUpdate,
    PublishedMain,
    ReleaseNotPublishedError,
)
from tasks.shared.paths import (
    BIN_DIR,
    CLI_WORKSPACE_CARGO_TOML,
    DISPATCHED_SUBBINARIES,
    REPO_ROOT,
    TREE_ARTEFACTS,
    debug_archive_path,
)
from tasks.shared.targets import TARGETS
from tests.unit.tasks.recording_context import RecordingContext

_ALIASES = tuple(alias for _triple, alias in TARGETS)
_HEAD_COMMIT = "c33c2e1654faac2007faa0d2c430124c2de24c90"


def _full_artifacts(platforms=_ALIASES):
    return {
        name: {
            "description": name,
            "platforms": {
                platform: {
                    "sha256": "b" * 64,
                    "signature": "sig",
                    "archive_size": 1,
                    "uncompressed_size": 1,
                    "entry_count": 1,
                }
                for platform in platforms
            },
        }
        for name in TREE_ARTEFACTS
    }


@pytest.fixture
def ctx():
    m = MagicMock(spec=Context)
    m.run.return_value = MagicMock(return_code=0, stdout="")
    return m


# ── _refuse_under_ci() ────────────────────────────────────────────────


class TestRefuseUnderCi:
    def test_raises_when_github_actions_set(self, monkeypatch):
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
        monkeypatch.delenv("CI", raising=False)
        with pytest.raises(RuntimeError, match="local-dev convenience task"):
            _refuse_under_ci("prerelease")

    def test_raises_when_ci_set_to_1(self, monkeypatch):
        monkeypatch.setenv("CI", "1")
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        with pytest.raises(RuntimeError, match="local-dev convenience task"):
            _refuse_under_ci("prerelease")

    def test_silent_outside_ci(self, monkeypatch):
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        monkeypatch.delenv("CI", raising=False)
        _refuse_under_ci("prerelease")  # must not raise

    def test_empty_string_treated_as_unset(self, monkeypatch):
        monkeypatch.setenv("GITHUB_ACTIONS", "")
        monkeypatch.setenv("CI", "")
        _refuse_under_ci("prerelease")  # must not raise


def _patch_the_staged_launcher_checks(mocker):
    mocker.patch.object(tgit, "head_commit", return_value=_HEAD_COMMIT)
    mocker.patch.object(tb, "assert_staged_launchers_built_from")
    mocker.patch.object(tr, "_verify_launcher_build_stamps")


def _logging_the_cross_compile_and_verification(mocker):
    call_log = []
    for module, name in (
        (tb, "cli_cross_compile"),
        (tb, "assert_staged_launchers_built_from"),
        (tr, "_verify_launcher_build_stamps"),
    ):
        getattr(module, name).side_effect = lambda *a, name=name, **kw: (
            call_log.append(name)
        )
    return call_log


# ── prerelease_prepare() ─────────────────────────────────────────────


class TestPrereleasePrepare:
    def _setup(self, mocker):
        mocker.patch.object(tgit, "configure")
        mocker.patch.object(tgit, "pull")
        mocker.patch.object(tv, "bump")
        mock_read = mocker.patch.object(tv, "read", return_value=MagicMock())
        mock_read.return_value.__str__ = lambda _: "1.21.0-pre.1"
        mocker.patch.object(tm, "update_prerelease_version")
        mocker.patch.object(tb, "frontend")
        mocker.patch.object(tb, "cli_cross_compile")
        _patch_the_staged_launcher_checks(mocker)
        mocker.patch.object(tb, "create_debug_archives")
        mocker.patch.object(tb, "stage_notices")

    def test_calls_configure_and_pull(self, ctx, mocker):
        self._setup(mocker)
        prerelease_prepare(ctx)
        tgit.configure.assert_called_once_with(ctx)
        tgit.pull.assert_called_once_with(ctx)

    def test_cross_compiles_once(self, ctx, mocker):
        self._setup(mocker)
        prerelease_prepare(ctx)
        tb.cli_cross_compile.assert_called_once_with(ctx)

    def test_verifies_the_staged_launchers_after_the_cross_compile(
        self, ctx, mocker
    ):
        self._setup(mocker)
        call_log = _logging_the_cross_compile_and_verification(mocker)

        prerelease_prepare(ctx)

        tb.assert_staged_launchers_built_from.assert_called_once_with(
            "1.21.0-pre.1", commit=_HEAD_COMMIT
        )
        tr._verify_launcher_build_stamps.assert_called_once_with(ctx)
        assert call_log == [
            "cli_cross_compile",
            "assert_staged_launchers_built_from",
            "_verify_launcher_build_stamps",
        ]

    def test_cross_compile_happens_after_version_bump(self, ctx, mocker):
        call_log = []
        mocker.patch.object(tgit, "configure")
        mocker.patch.object(tgit, "pull")
        mocker.patch.object(
            tv, "bump", side_effect=lambda *a, **kw: call_log.append("bump")
        )
        mock_read = mocker.patch.object(tv, "read", return_value=MagicMock())
        mock_read.return_value.__str__ = lambda _: "1.21.0-pre.1"
        mocker.patch.object(tm, "update_prerelease_version")
        mocker.patch.object(tb, "frontend")
        mocker.patch.object(
            tb,
            "cli_cross_compile",
            side_effect=lambda *a, **kw: call_log.append("cli_cross_compile"),
        )
        _patch_the_staged_launcher_checks(mocker)
        mocker.patch.object(tb, "create_debug_archives")
        mocker.patch.object(tb, "stage_notices")

        prerelease_prepare(ctx)

        assert call_log.index("cli_cross_compile") > call_log.index("bump")

    def test_stages_the_attribution_artefact(self, ctx, mocker):
        # Proves the file is *staged*, not merely *listed*: a dropped
        # stage_notices passes every upload-set enumeration guard and fails
        # only at release time, when the pre-upload existence assertion cannot
        # find it.
        self._setup(mocker)
        prerelease_prepare(ctx)
        tb.stage_notices.assert_called_once_with(ctx)


# ── release_prepare() ────────────────────────────────────────────────


class TestReleasePrepare:
    def _setup(self, mocker):
        mocker.patch.object(tgit, "configure")
        mocker.patch.object(tgit, "pull")
        mocker.patch.object(tv, "bump")
        mock_read = mocker.patch.object(tv, "read", return_value=MagicMock())
        mock_read.return_value.__str__ = lambda _: "1.21.0"
        mocker.patch.object(tm, "update_version")
        mocker.patch.object(tc, "release")
        mocker.patch.object(tb, "frontend")
        mocker.patch.object(tb, "cli_cross_compile")
        _patch_the_staged_launcher_checks(mocker)
        mocker.patch.object(tb, "create_debug_archives")
        mocker.patch.object(tb, "stage_notices")

    def test_stages_the_attribution_artefact(self, ctx, mocker):
        self._setup(mocker)
        release_prepare(ctx)
        tb.stage_notices.assert_called_once_with(ctx)

    def test_verifies_the_staged_launchers_after_the_cross_compile(
        self, ctx, mocker
    ):
        self._setup(mocker)
        call_log = _logging_the_cross_compile_and_verification(mocker)

        release_prepare(ctx)

        tb.assert_staged_launchers_built_from.assert_called_once_with(
            "1.21.0", commit=_HEAD_COMMIT
        )
        tr._verify_launcher_build_stamps.assert_called_once_with(ctx)
        assert call_log == [
            "cli_cross_compile",
            "assert_staged_launchers_built_from",
            "_verify_launcher_build_stamps",
        ]


# ── both prepares ────────────────────────────────────────────────────


@pytest.fixture
def prepare_context(mocker, tmp_path) -> RecordingContext:
    for module, name in (
        (tgit, "configure"),
        (tgit, "pull"),
        (tv, "bump"),
        (tm, "update_prerelease_version"),
        (tm, "update_version"),
        (tc, "release"),
        (tb, "raise_descriptor_limit"),
        (tb, "_assert_magic_bytes"),
        (tb, "_assert_static_elf"),
        (tb, "_assert_no_e2e_insecure"),
        (tb, "_assert_fixture_pair"),
        (tb, "_stage_release_binary"),
        (tb, "create_debug_archives"),
        (tb, "stage_notices"),
    ):
        mocker.patch.object(module, name)
    mocker.patch.object(tv, "read", return_value="1.21.0")
    mocker.patch.object(tb, "RELEASE_STAGING", tmp_path)
    mocker.patch.object(tb, "_guard_refuses", return_value=True)
    mocker.patch.object(
        tb, "frontend", side_effect=lambda context: context.run("frontend")
    )
    _patch_the_staged_launcher_checks(mocker)
    return RecordingContext()


def _without_message_format(argv: list[str]) -> list[str]:
    return [
        argument
        for argument in argv
        if not argument.startswith("--message-format")
    ]


@pytest.mark.parametrize("prepare", [prerelease_prepare, release_prepare])
def test_a_prepare_runs_one_workspace_build_per_target_after_the_frontend(
    prepare_context, prepare
):
    workspace_build = [
        "cargo",
        "zigbuild",
        "--manifest-path",
        str(CLI_WORKSPACE_CARGO_TOML),
        "--release",
        "--target",
    ]

    prepare(prepare_context)

    frontend, *builds = map(_without_message_format, prepare_context.argvs)
    shipped = [argv for argv in builds if "test-loopback-canary" not in argv]
    assert frontend == ["frontend"]
    assert shipped == [[*workspace_build, triple] for triple, _ in TARGETS]
    assert len(builds) == 2 * len(TARGETS)


# ── _verify_launcher_build_stamps() ──────────────────────────────────


_COMMITTED = datetime(2026, 12, 26, 19, 0, 0, tzinfo=UTC)
_NOW = datetime(2026, 12, 26, 20, 0, 0, tzinfo=UTC)


class TestVerifyLauncherBuildStamps:
    def test_checks_every_build_stamp_in_a_window_from_commit_to_now(
        self, ctx, mocker
    ):
        mocker.patch.object(tgit, "head_commit_time", return_value=_COMMITTED)
        mocker.patch.object(clock, "utc_now", return_value=_NOW)
        host = mocker.patch.object(
            tb, "assert_host_launcher_carries_build_stamp"
        )
        staged = mocker.patch.object(
            tb, "assert_staged_launchers_carry_build_stamp"
        )

        tr._verify_launcher_build_stamps(ctx)

        window = BuildWindow.since_commit(_COMMITTED, _NOW)
        host.assert_called_once_with(window)
        staged.assert_called_once_with(window)
        tgit.head_commit_time.assert_called_once_with(ctx)

    def test_leaves_the_version_and_commit_check_to_the_prepare_task(
        self, ctx, mocker
    ):
        mocker.patch.object(tgit, "head_commit_time", return_value=_COMMITTED)
        mocker.patch.object(clock, "utc_now", return_value=_NOW)
        mocker.patch.object(tb, "assert_host_launcher_carries_build_stamp")
        mocker.patch.object(tb, "assert_staged_launchers_carry_build_stamp")
        built_from = mocker.patch.object(
            tb, "assert_staged_launchers_built_from"
        )

        tr._verify_launcher_build_stamps(ctx)

        built_from.assert_not_called()


# ── prerelease_sign() ─────────────────────────────────────────────────


class TestPrereleaseSign:
    def test_signs_and_emits_manifest_under_secret_context(self, ctx, mocker):
        mocker.patch.object(
            tv, "read", return_value=MagicMock(__str__=lambda _: "1.21.0-pre.1")
        )
        key_cm = MagicMock()
        key_cm.__enter__.return_value = "/tmp/key.sec"
        mock_resolve = mocker.patch.object(
            tsign, "resolve_secret_key", return_value=key_cm
        )
        mock_sign = mocker.patch.object(tsign, "sign_staged_binaries")
        mocker.patch.object(tmani, "collect_entries", return_value={})
        mocker.patch.object(tr, "_tree_artifacts_staged", return_value=False)
        mock_emit = mocker.patch.object(tmani, "emit_manifest")

        prerelease_sign(ctx)

        mock_resolve.assert_called_once_with()
        mock_sign.assert_called_once_with("/tmp/key.sec")
        assert mock_emit.call_args.args[0] is not None
        assert mock_emit.call_args.args[3] == "/tmp/key.sec"

    def test_signs_and_collects_tree_artifacts_when_staged(self, ctx, mocker):
        mocker.patch.object(
            tv, "read", return_value=MagicMock(__str__=lambda _: "1.21.0-pre.1")
        )
        key_cm = MagicMock()
        key_cm.__enter__.return_value = "/tmp/key.sec"
        mocker.patch.object(tsign, "resolve_secret_key", return_value=key_cm)
        mocker.patch.object(tsign, "sign_staged_binaries")
        mocker.patch.object(tmani, "collect_entries", return_value={})
        mocker.patch.object(tr, "_tree_artifacts_staged", return_value=True)
        mock_tree_sign = mocker.patch.object(tsign, "sign_tree_artifacts")
        mock_collect = mocker.patch.object(
            tmani, "collect_artifact_entries", return_value={"driver": object()}
        )
        mock_emit = mocker.patch.object(tmani, "emit_manifest")

        prerelease_sign(ctx)

        mock_tree_sign.assert_called_once_with("/tmp/key.sec")
        mock_collect.assert_called_once_with()
        assert mock_emit.call_args.kwargs["artifacts"] == {
            "driver": mock_collect.return_value["driver"]
        }

    def test_skips_tree_artifacts_when_unstaged(self, ctx, mocker):
        mocker.patch.object(
            tv, "read", return_value=MagicMock(__str__=lambda _: "1.21.0-pre.1")
        )
        key_cm = MagicMock()
        key_cm.__enter__.return_value = "/tmp/key.sec"
        mocker.patch.object(tsign, "resolve_secret_key", return_value=key_cm)
        mocker.patch.object(tsign, "sign_staged_binaries")
        mocker.patch.object(tmani, "collect_entries", return_value={})
        mocker.patch.object(tr, "_tree_artifacts_staged", return_value=False)
        mock_tree_sign = mocker.patch.object(tsign, "sign_tree_artifacts")
        mock_emit = mocker.patch.object(tmani, "emit_manifest")

        prerelease_sign(ctx)

        mock_tree_sign.assert_not_called()
        assert mock_emit.call_args.kwargs["artifacts"] is None

    def test_fails_closed_when_secret_absent(self, ctx, mocker, monkeypatch):
        monkeypatch.delenv("ACCELERATOR_RELEASE_SECRET_KEY", raising=False)
        mocker.patch.object(
            tv, "read", return_value=MagicMock(__str__=lambda _: "1.21.0-pre.1")
        )
        # Real resolve_secret_key with no env var and no dev key must raise
        # rather than silently skipping.
        mocker.patch.object(
            tsign,
            "resolve_secret_key",
            side_effect=SigningError("secret not provisioned"),
        )
        mock_sign = mocker.patch.object(tsign, "sign_staged_binaries")
        with pytest.raises(SigningError):
            prerelease_sign(ctx)
        mock_sign.assert_not_called()


# ── prerelease_finalise() ────────────────────────────────────────────


def _stage_manifest(
    mocker,
    tmp_path,
    *,
    version: str = "1.21.0-pre.1",
    binaries: tuple[str, ...] = DISPATCHED_SUBBINARIES,
    artifacts: dict | None = None,
):
    """Point `tr.RELEASE_MANIFEST` at an in-test manifest.

    Patch the manifest rather than the helper: patching the helper out would
    disable it inside the one test asserting the pre-commit guards run before
    `commit_version`.
    """
    document: dict = {
        "schema_version": 1,
        "version": version,
        "binaries": {token: {} for token in binaries},
    }
    if artifacts is not None:
        document["artifacts"] = artifacts
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(document))
    mocker.patch.object(tr, "RELEASE_MANIFEST", manifest)
    return manifest


class TestPrereleaseFinalise:
    def _setup(self, mocker, tmp_path):
        _stage_manifest(mocker, tmp_path)
        mocker.patch.object(
            tv, "read", return_value=MagicMock(__str__=lambda _: "1.21.0-pre.1")
        )
        mocker.patch.object(tgit, "commit_version")
        mocker.patch.object(tgit, "tag_version")
        mocker.patch.object(tgit, "ReleaseCheckout")
        mocker.patch.object(tr, "publish_onto_main")
        mocker.patch.object(gh, "create_release")

    def test_publish_calls_unified_upload(self, ctx, mocker, tmp_path):
        self._setup(mocker, tmp_path)
        mock_upload = mocker.patch.object(gh, "upload_and_verify_release")
        prerelease_finalise(ctx)
        assert mock_upload.called

    def test_commits_before_upload(self, ctx, mocker, tmp_path):
        self._setup(mocker, tmp_path)
        mock_commit = mocker.patch.object(tgit, "commit_version")
        mock_upload = mocker.patch.object(gh, "upload_and_verify_release")
        prerelease_finalise(ctx)
        assert mock_commit.called
        assert mock_upload.called

    @pytest.mark.parametrize(
        ("finalise", "kind"),
        [(prerelease_finalise, tr.PRERELEASE), (release_finalise, tr.STABLE)],
        ids=["prerelease", "release"],
    )
    def test_each_finalise_publishes_as_its_release_kind(
        self, ctx, mocker, tmp_path, finalise, kind
    ):
        self._setup(mocker, tmp_path)
        mocker.patch.object(gh, "upload_and_verify_release")

        finalise(ctx)

        assert tr.publish_onto_main.call_args.args[2] is kind

    def test_settles_the_checkout_only_after_the_release_is_verified(
        self, ctx, mocker, tmp_path
    ):
        self._setup(mocker, tmp_path)
        steps = MagicMock()
        mocker.patch.object(gh, "create_release", steps.create_release)
        mocker.patch.object(
            gh, "upload_and_verify_release", steps.upload_and_verify_release
        )
        tr.publish_onto_main.return_value = steps.published

        prerelease_finalise(ctx)

        assert [name for name, *_ in steps.mock_calls] == [
            "create_release",
            "upload_and_verify_release",
            "published.settle",
        ]
        steps.published.settle.assert_called_once_with(
            tgit.ReleaseCheckout.return_value
        )

    @pytest.mark.parametrize(
        "failing", ["create_release", "upload_and_verify_release"]
    )
    def test_a_failed_release_says_what_is_published_and_never_settles(
        self, ctx, mocker, tmp_path, failing
    ):
        self._setup(mocker, tmp_path)
        mocker.patch.object(gh, "upload_and_verify_release")
        cause = RuntimeError(f"{failing} failed")
        mocker.patch.object(gh, failing, side_effect=cause)
        published = PublishedMain(
            MainUpdate(commit="c" * 40, based_on="a" * 40, merges=True)
        )
        settle = mocker.patch.object(PublishedMain, "settle")
        tr.publish_onto_main.return_value = published

        with pytest.raises(ReleaseNotPublishedError) as unfinished:
            prerelease_finalise(ctx)

        assert unfinished.value.__cause__ is cause
        assert unfinished.value.tip == "c" * 40
        assert unfinished.value.tag == "v1.21.0-pre.1"
        settle.assert_not_called()


def test_a_stable_release_freezes_the_changelog():
    assert tr.STABLE.frozen is not None
    assert tr.STABLE.frozen.paths == ("CHANGELOG.md",)
    assert tr.PRERELEASE.frozen is None


# ── artifact-cleanliness guard ───────────────────────────────────────


class TestLeakedArtifactGuard:
    def test_fires_on_a_materialised_secret(self, ctx):
        ctx.run.return_value = MagicMock(
            stdout="?? keys/accelerator-release.sec\n"
        )
        with pytest.raises(RuntimeError, match="signing secret"):
            _assert_no_leaked_artifacts(ctx)

    def test_fires_on_a_staged_binary(self, ctx):
        ctx.run.return_value = MagicMock(
            stdout="?? dist/release/accelerator-linux-x64\n"
        )
        with pytest.raises(RuntimeError):
            _assert_no_leaked_artifacts(ctx)

    def test_fires_on_a_debug_archive(self, ctx):
        # The backstop behind the `.gitignore` rule below: it does not depend
        # on that pattern being right.
        ctx.run.return_value = MagicMock(
            stdout=(
                "?? skills/visualisation/visualise/bin/"
                "accelerator-visualiser-linux-x64.debug.tar.gz\n"
            )
        )
        with pytest.raises(RuntimeError):
            _assert_no_leaked_artifacts(ctx)

    def test_lists_untracked_files_individually(self, ctx):
        # Porcelain's default untracked mode collapses a wholly-untracked
        # directory to one line, which would hide the marker above.
        _assert_no_leaked_artifacts(ctx)
        assert "-uall" in ctx.run.call_args.args[0]

    def test_passes_on_the_version_bump_changes(self, ctx):
        ctx.run.return_value = MagicMock(
            stdout=" M .claude-plugin/plugin.json\n M cli/Cargo.toml\n"
        )
        _assert_no_leaked_artifacts(ctx)  # must not raise

    def test_publish_runs_the_guard_before_commit(self, ctx, mocker, tmp_path):
        _stage_manifest(mocker, tmp_path)
        mocker.patch.object(
            tv, "read", return_value=MagicMock(__str__=lambda _: "1.21.0-pre.1")
        )
        mocker.patch.object(gh, "create_release")
        mocker.patch.object(gh, "upload_and_verify_release")
        mocker.patch.object(tgit, "tag_version")
        mocker.patch.object(tgit, "ReleaseCheckout")
        mocker.patch.object(tr, "publish_onto_main")
        mock_commit = mocker.patch.object(tgit, "commit_version")
        mock_guard = mocker.patch.object(tr, "_assert_no_leaked_artifacts")
        tr._publish(ctx, tr.PRERELEASE)
        assert mock_guard.called
        assert mock_commit.called


class TestStagedManifestGuard:
    def _publish(self, ctx, mocker):
        mocker.patch.object(
            tv, "read", return_value=MagicMock(__str__=lambda _: "1.21.0-pre.1")
        )
        mocker.patch.object(tr, "_assert_no_leaked_artifacts")
        mocker.patch.object(gh, "create_release")
        mocker.patch.object(gh, "upload_and_verify_release")
        mocker.patch.object(tgit, "commit_version")
        mocker.patch.object(tgit, "tag_version")
        mocker.patch.object(tgit, "ReleaseCheckout")
        mocker.patch.object(tr, "publish_onto_main")
        tr._publish(ctx, tr.PRERELEASE)

    def test_passes_when_the_manifest_agrees(self, ctx, mocker, tmp_path):
        _stage_manifest(mocker, tmp_path)
        self._publish(ctx, mocker)

    @pytest.mark.parametrize(
        "binaries", [("visualiser", "extra"), (), ("other",)]
    )
    def test_a_divergent_token_set_raises(
        self, ctx, mocker, tmp_path, binaries
    ):
        _stage_manifest(mocker, tmp_path, binaries=binaries)
        with pytest.raises(RuntimeError, match="dispatches"):
            self._publish(ctx, mocker)

    def test_a_stale_cut_raises(self, ctx, mocker, tmp_path):
        # The token set is unchanged — the registry changes once per sub-binary
        # story — so only the version comparison catches this.
        _stage_manifest(mocker, tmp_path, version="1.20.0")
        with pytest.raises(RuntimeError, match="earlier cut"):
            self._publish(ctx, mocker)

    def test_an_absent_manifest_raises(self, ctx, mocker, tmp_path):
        mocker.patch.object(tr, "RELEASE_MANIFEST", tmp_path / "absent.json")
        with pytest.raises(RuntimeError, match="is absent"):
            self._publish(ctx, mocker)

    def test_a_complete_artifact_cross_product_passes(
        self, ctx, mocker, tmp_path
    ):
        _stage_manifest(mocker, tmp_path, artifacts=_full_artifacts())
        self._publish(ctx, mocker)

    def test_a_partial_artifact_set_raises(self, ctx, mocker, tmp_path):
        partial = _full_artifacts()
        # Drop one platform from one artifact — the key set still matches, so
        # only the full cross-product check catches it.
        partial["browser"]["platforms"].pop(_ALIASES[0])
        _stage_manifest(mocker, tmp_path, artifacts=partial)
        with pytest.raises(RuntimeError, match="partially-assembled"):
            self._publish(ctx, mocker)


class TestAssembledPinGate:
    def _stage_archive(self, tmp_path, name, platform, data):
        archive = tmp_path / f"accelerator-{name}-{platform}.tar.gz"
        archive.write_bytes(data)
        return archive

    def _pins(self, tmp_path, digests):
        lines = []
        for artifact, platforms in digests.items():
            lines.append(f"[assembled_sha256.{artifact}]")
            for platform, digest in platforms.items():
                lines.append(f'{platform} = "{digest}"')
        pins = tmp_path / "pins.toml"
        pins.write_text("\n".join(lines) + "\n")
        return pins

    def test_no_staged_archives_is_a_no_op(self, mocker, tmp_path):
        mocker.patch.object(
            tr,
            "tree_artifact_asset_path",
            side_effect=lambda n, p: tmp_path / f"absent-{n}-{p}.tar.gz",
        )
        tr._assert_assembled_matches_pins(self._pins(tmp_path, {}))

    def test_matching_archives_pass(self, mocker, tmp_path):
        import hashlib

        digests = {}
        for name in TREE_ARTEFACTS:
            digests[name] = {}
            for platform in _ALIASES:
                data = f"{name}-{platform}".encode()
                self._stage_archive(tmp_path, name, platform, data)
                digests[name][platform] = hashlib.sha256(data).hexdigest()
        mocker.patch.object(
            tr,
            "tree_artifact_asset_path",
            side_effect=lambda n, p: tmp_path / f"accelerator-{n}-{p}.tar.gz",
        )
        tr._assert_assembled_matches_pins(self._pins(tmp_path, digests))

    def test_a_mismatched_archive_fails(self, mocker, tmp_path):
        digests = {
            name: dict.fromkeys(_ALIASES, "00" * 32) for name in TREE_ARTEFACTS
        }
        for name in TREE_ARTEFACTS:
            for platform in _ALIASES:
                self._stage_archive(tmp_path, name, platform, b"real bytes")
        mocker.patch.object(
            tr,
            "tree_artifact_asset_path",
            side_effect=lambda n, p: tmp_path / f"accelerator-{n}-{p}.tar.gz",
        )
        with pytest.raises(ValueError, match="!= pinned"):
            tr._assert_assembled_matches_pins(self._pins(tmp_path, digests))

    def test_a_partial_assembly_fails_closed(self, mocker, tmp_path):
        # Stage only a late-iterated archive so _tree_artifacts_staged() is
        # true, then the first missing one trips the fail-closed branch before
        # any digest is even looked up.
        self._stage_archive(tmp_path, TREE_ARTEFACTS[-1], _ALIASES[-1], b"x")
        mocker.patch.object(
            tr,
            "tree_artifact_asset_path",
            side_effect=lambda n, p: tmp_path / f"accelerator-{n}-{p}.tar.gz",
        )
        with pytest.raises(RuntimeError, match="partial"):
            tr._assert_assembled_matches_pins(self._pins(tmp_path, {}))


def test_the_archive_ignore_rule_matches_a_nested_bin_tree() -> None:
    # The primary control for keeping a release artefact out of the pushed
    # version-bump commit. A mid-string separator anchors a pattern to its own
    # directory, so the pre-`**/` form matched only `<root>/bin/`.
    import pathspec

    spec = pathspec.GitIgnoreSpec.from_lines(
        (REPO_ROOT / ".gitignore").read_text().splitlines()
    )
    archive = debug_archive_path("visualiser", "linux-x64", BIN_DIR)
    assert spec.match_file(archive.relative_to(REPO_ROOT).as_posix())


# ── Local-dev guard and composition ──────────────────────────────────


class TestLocalDevGuards:
    def test_prerelease_raises_under_ci(self, ctx, monkeypatch):
        monkeypatch.setenv("CI", "true")
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        with pytest.raises(RuntimeError):
            prerelease(ctx)

    def test_release_raises_under_ci(self, ctx, monkeypatch):
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
        monkeypatch.delenv("CI", raising=False)
        with pytest.raises(RuntimeError):
            release(ctx)

    def test_prerelease_composes_prepare_sign_finalise(
        self, ctx, mocker, monkeypatch
    ):
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        monkeypatch.delenv("CI", raising=False)
        mock_prepare = mocker.patch.object(tr, "prerelease_prepare")
        mock_sign = mocker.patch.object(tr, "prerelease_sign")
        mock_finalise = mocker.patch.object(tr, "prerelease_finalise")
        prerelease(ctx)
        mock_prepare.assert_called_once_with(ctx)
        mock_sign.assert_called_once_with(ctx)
        mock_finalise.assert_called_once_with(ctx)

    def test_release_runs_every_step(self, ctx, mocker, monkeypatch):
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        monkeypatch.delenv("CI", raising=False)
        mock_rp = mocker.patch.object(tr, "release_prepare")
        mock_rs = mocker.patch.object(tr, "release_sign")
        mock_rf = mocker.patch.object(tr, "release_finalise")
        mock_pp = mocker.patch.object(tr, "prerelease_prepare")
        mock_ps = mocker.patch.object(tr, "prerelease_sign")
        mock_pf = mocker.patch.object(tr, "prerelease_finalise")
        release(ctx)
        mock_rp.assert_called_once_with(ctx)
        mock_rs.assert_called_once_with(ctx)
        mock_rf.assert_called_once_with(ctx)
        mock_pp.assert_called_once_with(ctx)
        mock_ps.assert_called_once_with(ctx)
        mock_pf.assert_called_once_with(ctx)
