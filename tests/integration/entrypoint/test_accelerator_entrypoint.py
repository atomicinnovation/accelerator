import concurrent.futures
import contextlib
import functools
import hashlib
import http.server
import json
import os
import platform
import re
import shutil
import socket
import stat
import subprocess
import threading
import time
import tomllib
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from tasks.shared.paths import CLI_WORKSPACE_CARGO_TOML
from tests.integration.support.installation import (
    BASH as _BASH,
)
from tests.integration.support.installation import (
    LAUNCHER_STUB_SRC as _LAUNCHER_SRC,
)
from tests.integration.support.installation import (
    REPO_BIN as _REPO_BIN,
)
from tests.integration.support.installation import (
    REPO_BOOTSTRAP as _REPO_BOOTSTRAP,
)
from tests.integration.support.installation import (
    REPO_ROOT as _REPO_ROOT,
)
from tests.integration.support.installation import (
    VERSION as _VERSION,
)
from tests.integration.support.installation import (
    Installation,
    assert_hermetic,
    copy_bootstrap,
    download_log,
    dumped_env,
    run_bootstrap,
    serve_launcher,
)
from tests.integration.support.installation import (
    sign as sign_with,
)
from tests.integration.support.installation_fixtures import NewInstallation
from tests.integration.support.lock_seam import (
    AfterFailedAttempt,
    AttemptsAfter,
    BeforeObservation,
    ClaimFor,
    EmptyClaim,
    LockSeam,
    MakeUnclaimed,
    Release,
    Rule,
)
from tests.support.artefacts import build_launcher

pytest_plugins = ("tests.integration.support.installation_fixtures",)

_HERE = Path(__file__).resolve().parent

_serve_launcher = serve_launcher
_run_bootstrap = run_bootstrap
_dumped_env = dumped_env
_dl_lines = download_log


def _require_unprivileged() -> None:
    """Hard-fail rather than skip under uid 0.

    Root bypasses both the write permission and the execute bit, so these
    assertions would hold whatever the code did; a skip would report green on a
    lane that verified nothing.
    """
    assert os.getuid() != 0, (
        "these cases assert on permission bits, which are advisory for uid 0; "
        "run them unprivileged, or exclude them with a recorded privilege check"
    )


@pytest.fixture(scope="module")
def launcher_bin() -> Path:
    return build_launcher()


@pytest.fixture(scope="session")
def bootstrap_src(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return copy_bootstrap(tmp_path_factory.mktemp("bootstrap") / "accelerator")


@pytest.fixture(scope="session", autouse=True)
def repo_bin_is_untouched() -> Iterator[None]:
    """Backstop for anything that bypasses the `run_bootstrap` funnel.

    Fires after egress rather than preventing it, which is why the funnel's own
    preconditions exist as well.
    """
    before = {entry.name for entry in _REPO_BIN.iterdir()}
    yield
    added = sorted({entry.name for entry in _REPO_BIN.iterdir()} - before)
    assert not added, f"the suite wrote into the shipped bin/: {added}"


@pytest.mark.parametrize(
    ("uname_s", "uname_m", "want"),
    [
        ("Darwin", "arm64", "darwin-arm64"),
        ("Darwin", "aarch64", "darwin-arm64"),
        ("Linux", "x86_64", "linux-x64"),
        ("Linux", "amd64", "linux-x64"),
    ],
)
def test_host_detection_maps_uname_to_target(
    new_installation: NewInstallation,
    downloader: Path,
    shim_bin: Path,
    keys: Path,
    uname_s: str,
    uname_m: str,
    want: str,
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    # Serve + verify the launcher under the *expected* alias; a wrong
    # normalisation would request an alias with no served asset (404).
    shim = root / f"bin/accelerator-verify-{want}"
    shutil.copy(shim_bin, shim)
    shim.chmod(0o755)
    _serve_launcher(server, want, keys / "release.key")

    result = _run_bootstrap(
        root,
        server,
        downloader,
        extra_env={
            "ACCELERATOR_UNAME_S": uname_s,
            "ACCELERATOR_UNAME_M": uname_m,
        },
    )
    requested = _dl_lines(server)
    assert any(line.endswith(f"accelerator-{want}") for line in requested), (
        requested,
        result.stdout + result.stderr,
    )


def test_happy_path_forwards_args_and_exit_code(
    new_installation: NewInstallation,
    downloader: Path,
    tmp_path: Path,
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    args_out = tmp_path / "args.out"
    result = _run_bootstrap(
        root,
        server,
        downloader,
        args=("alpha", "be ta"),
        extra_env={"LAUNCHER_ARGS_OUT": str(args_out), "LAUNCHER_EXIT": "7"},
    )
    assert result.returncode == 7, result.stdout + result.stderr
    assert args_out.read_text().splitlines() == ["alpha", "be ta"]


def test_cache_hit_performs_no_further_fetch(
    new_installation: NewInstallation, downloader: Path
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    _run_bootstrap(root, server, downloader)
    first = len(_dl_lines(server))
    _run_bootstrap(root, server, downloader)
    second = len(_dl_lines(server))
    assert first == second, f"cache refetched: {first} -> {second}"


def test_tampered_cached_launcher_is_refused_and_healed(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    _run_bootstrap(root, server, downloader)  # populate the cache
    launcher = root / f"bin/accelerator-launcher-{_VERSION}-{host_platform}"
    launcher.write_text("poisoned")
    result = _run_bootstrap(
        root, server, downloader, extra_env={"LAUNCHER_EXIT": "0"}
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "poisoned" not in launcher.read_text()


def test_non_release_key_signature_is_refused(
    new_installation: NewInstallation, downloader: Path
) -> None:
    installation = new_installation(secret="attacker")
    root, server = installation.root, installation.server
    result = _run_bootstrap(root, server, downloader)
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "verify" in output, output


def test_unrunnable_verify_shim_fails_closed(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    shim = root / f"bin/accelerator-verify-{host_platform}"
    shim.write_text("not a binary")
    shim.chmod(0o755)
    result = _run_bootstrap(root, server, downloader)
    assert result.returncode != 0, result.stdout + result.stderr


def test_readonly_root_with_override_runs_from_override(
    new_installation: NewInstallation,
    downloader: Path,
    tmp_path: Path,
    host_platform: str,
) -> None:
    _require_unprivileged()
    installation = new_installation()
    root, server = installation.root, installation.server
    bin_dir = root / "bin"
    bin_dir.chmod(0o555)  # no writes into the default cache dir
    alt = tmp_path / "alt"
    alt.mkdir()
    try:
        result = _run_bootstrap(
            root,
            server,
            downloader,
            extra_env={"ACCELERATOR_CACHE_DIR": str(alt)},
        )
        cached = alt / f"accelerator-launcher-{_VERSION}-{host_platform}"
        assert result.returncode == 0, result.stdout + result.stderr
        assert cached.exists() and os.access(cached, os.X_OK)
    finally:
        bin_dir.chmod(0o755)


def test_readonly_root_without_override_is_a_named_error(
    new_installation: NewInstallation, downloader: Path
) -> None:
    _require_unprivileged()
    installation = new_installation()
    root, server = installation.root, installation.server
    bin_dir = root / "bin"
    bin_dir.chmod(0o555)
    try:
        result = _run_bootstrap(root, server, downloader)
        output = result.stdout + result.stderr
        assert result.returncode != 0, output
        assert "cache directory" in output, output
    finally:
        bin_dir.chmod(0o755)


def test_stale_lock_is_reclaimed(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    lock = root / f"bin/.accelerator-lock-{host_platform}"
    lock.mkdir()
    (lock / "pid").write_text("999999\n")  # a PID that is not running
    result = _run_bootstrap(root, server, downloader)
    assert result.returncode == 0, result.stdout + result.stderr


def test_uncreatable_lock_dir_fails_fast(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    # A file at the lock path: mkdir fails and the path is a non-directory.
    (root / f"bin/.accelerator-lock-{host_platform}").write_text("")
    result = _run_bootstrap(
        root,
        server,
        downloader,
        extra_env={"ACCELERATOR_LOCK_MAX_WAIT": "3"},
        timeout=15,
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "cannot create the launcher cache lock" in output, output
    assert "timed out" not in output, output


def test_unremovable_dead_owner_lock_terminates_within_budget(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
) -> None:
    _require_unprivileged()
    installation = new_installation()
    root, server = installation.root, installation.server
    lock = root / f"bin/.accelerator-lock-{host_platform}"
    lock.mkdir()
    (lock / "pid").write_text("999999\n")  # dead PID, unreadable-to-rm below
    with _restricted(lock, 0o555):  # rm of pid fails; the pid persists
        result = _run_bootstrap(
            root,
            server,
            downloader,
            extra_env={"ACCELERATOR_LOCK_MAX_WAIT": "3"},
            timeout=15,
        )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "timed out acquiring the launcher cache lock" in output, output


def test_empty_pid_lock_advances_budget(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    lock = root / f"bin/.accelerator-lock-{host_platform}"
    lock.mkdir()
    (lock / "pid").write_text("")  # competitor made the dir, no pid written yet
    result = _run_bootstrap(
        root,
        server,
        downloader,
        extra_env={"ACCELERATOR_LOCK_MAX_WAIT": "3"},
        timeout=15,
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "timed out acquiring the launcher cache lock" in output, output
    assert "cannot create the launcher cache lock" not in output, output


def test_symlink_lock_path_fails_fast(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    target = root / "foreign-lock-target"
    target.mkdir()
    (target / "pid").write_text(
        "999999\n"
    )  # a dead owner: reclaim would rm this
    (root / f"bin/.accelerator-lock-{host_platform}").symlink_to(target)
    result = _run_bootstrap(
        root,
        server,
        downloader,
        extra_env={"ACCELERATOR_LOCK_MAX_WAIT": "3"},
        timeout=15,
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "cannot create the launcher cache lock" in output, output
    assert "timed out" not in output, output
    assert (target / "pid").read_text() == "999999\n", (
        "reclaim followed symlink"
    )


def _plant_regular_file(lock: Path) -> None:
    lock.write_text("")


def _plant_fifo(lock: Path) -> None:
    os.mkfifo(lock)


def _plant_socket(lock: Path) -> None:
    # macOS caps a socket path near 104 bytes, which tmp_path exceeds.
    with (
        contextlib.chdir(lock.parent),
        socket.socket(socket.AF_UNIX) as listener,
    ):
        listener.bind(lock.name)


def _plant_symlink_to_regular_file(lock: Path) -> None:
    target = lock.parent / "foreign-file"
    target.write_text("")
    lock.symlink_to(target)


def _plant_dangling_symlink(lock: Path) -> None:
    lock.symlink_to(lock.parent / "nothing-here")


@pytest.mark.parametrize(
    "plant_non_directory",
    [
        pytest.param(_plant_regular_file, id="regular-file"),
        pytest.param(_plant_fifo, id="fifo"),
        pytest.param(_plant_socket, id="socket"),
        pytest.param(_plant_symlink_to_regular_file, id="symlink-to-file"),
        pytest.param(_plant_dangling_symlink, id="dangling-symlink"),
    ],
)
def test_a_non_directory_at_the_lock_path_fails_fast(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
    plant_non_directory: Callable[[Path], None],
) -> None:
    installation = new_installation()
    lock = installation.root / f"bin/.accelerator-lock-{host_platform}"
    plant_non_directory(lock)
    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        extra_env={"ACCELERATOR_LOCK_MAX_WAIT": "300"},
        timeout=15,
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "cannot create the launcher cache lock" in output, output
    assert str(lock) in output, output
    assert "timed out" not in output, output


def test_leading_zero_ceiling_is_decimal_not_octal(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    lock = root / f"bin/.accelerator-lock-{host_platform}"
    lock.mkdir()
    (lock / "pid").write_text(
        ""
    )  # empty pid → else arm, bounded by the ceiling
    result = _run_bootstrap(
        root,
        server,
        downloader,
        # 08: invalid octal; base-10 makes it a ceiling of 8, not an error
        extra_env={"ACCELERATOR_LOCK_MAX_WAIT": "08"},
        timeout=15,
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "timed out acquiring the launcher cache lock" in output, output


def test_path_planted_decoy_shim_is_not_used(
    new_installation: NewInstallation,
    downloader: Path,
    tmp_path: Path,
) -> None:
    # Signed by the attacker key so a permissive shim found via PATH would
    # falsely pass; the absolute-path invocation must still refuse.
    installation = new_installation(secret="attacker")
    root, server = installation.root, installation.server
    decoy_dir = tmp_path / "decoy"
    decoy_dir.mkdir()
    decoy = decoy_dir / "accelerator-verify"
    decoy.write_text("#!/bin/sh\nexit 0\n")
    decoy.chmod(0o755)
    result = _run_bootstrap(
        root,
        server,
        downloader,
        path=f"{decoy_dir}:{os.environ['PATH']}",
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "verify" in output, output


# ── Phase 0: local-build override ────────────────────────────────────────────

# A slow injected downloader: sleeps ${DL_SLEEP} before copying, so a cold-cache
# lock holder stays alive long enough that concurrent waiters must extend rather
# than abort.
_SLOW_DOWNLOADER_SRC = """\
#!/usr/bin/env python3
import os
import shutil
import sys
import time

url, dest = sys.argv[1], sys.argv[2]
time.sleep(float(os.environ.get("DL_SLEEP", "1")))
with open(os.environ["DL_LOG"], "a") as log:
    log.write(url + "\\n")
src = os.path.join(os.environ["SERVER_DIR"], os.path.basename(url))
if os.path.isfile(src):
    shutil.copy(src, dest)
    sys.exit(0)
sys.exit(22)
"""


def _local_launcher(
    root: Path, *, rel: str = "cli/target/debug/accelerator"
) -> Path:
    """Write a launcher stub inside the installation root's cli/target/ tree."""
    launcher = root / rel
    launcher.parent.mkdir(parents=True, exist_ok=True)
    launcher.write_text(_LAUNCHER_SRC)
    launcher.chmod(0o755)
    return launcher


def _write_marker(root: Path) -> None:
    (root / ".accelerator-dev-launcher").write_text("")


_HEX64 = re.compile(r"[0-9a-f]{64}")


def _source_shim_digest(root: Path, host_platform: str) -> str:
    shim = root / f"bin/accelerator-verify-{host_platform}"
    return hashlib.sha256(shim.read_bytes()).hexdigest()


def _staged_shim_path(root: Path, host_platform: str) -> Path:
    """The staged shim under the default cache dir.

    Matches the same strict 64-lowercase-hex suffix the production glob admits,
    so a surviving `.staging.$$` temp is never mistaken for it, and resolves the
    candidate whose suffix equals the current source digest when several exist.
    """
    prefix = f"accelerator-verify-{host_platform}-"
    source_digest = _source_shim_digest(root, host_platform)
    candidates = [
        entry
        for entry in (root / "bin").glob(f"{prefix}*")
        if _HEX64.fullmatch(entry.name[len(prefix) :])
    ]
    matching = [c for c in candidates if c.name.endswith(source_digest)]
    assert matching, (
        f"no staged shim under {root / 'bin'} matches the source digest; "
        f"candidates={sorted(c.name for c in candidates)}"
    )
    return matching[0]


def _staged_shim_digest(root: Path, host_platform: str) -> str:
    return _staged_shim_path(root, host_platform).name[-64:]


@pytest.fixture
def slow_downloader(tmp_path: Path) -> Path:
    script = tmp_path / "slow_downloader.py"
    script.write_text(_SLOW_DOWNLOADER_SRC)
    script.chmod(0o755)
    return script


def test_dev_override_execs_named_binary(
    new_installation: NewInstallation,
    downloader: Path,
    tmp_path: Path,
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    _write_marker(root)
    launcher = _local_launcher(root)
    args_out = tmp_path / "args.out"
    result = _run_bootstrap(
        root,
        server,
        downloader,
        args=("config", "get"),
        extra_env={
            "ACCELERATOR_ALLOW_UNVERIFIED_LAUNCHER": "1",
            "ACCELERATOR_LAUNCHER_BIN": str(launcher),
            "LAUNCHER_ARGS_OUT": str(args_out),
            "LAUNCHER_EXIT": "0",
        },
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert args_out.read_text().splitlines() == ["config", "get"]
    assert "WARNING" in result.stderr, result.stderr
    assert _dl_lines(server) == [], "override must perform no fetch"
    log = root / "bin/.accelerator-unverified.log"
    assert log.exists(), "override must leave a durable record"
    assert str(launcher) in log.read_text()


def test_dev_override_ignored_without_optin(
    new_installation: NewInstallation, downloader: Path
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    _write_marker(root)
    launcher = _local_launcher(root)
    result = _run_bootstrap(
        root,
        server,
        downloader,
        extra_env={"ACCELERATOR_LAUNCHER_BIN": str(launcher)},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert _dl_lines(server), "no opt-in → the verified path must fetch"
    assert "WARNING" not in result.stderr


def test_dev_override_ignored_without_marker(
    new_installation: NewInstallation, downloader: Path
) -> None:
    # A pristine tree (no marker) with both env vars set must still take the
    # verified path — the shape a real install ships in.
    installation = new_installation()
    root, server = installation.root, installation.server
    launcher = _local_launcher(root)
    result = _run_bootstrap(
        root,
        server,
        downloader,
        extra_env={
            "ACCELERATOR_ALLOW_UNVERIFIED_LAUNCHER": "1",
            "ACCELERATOR_LAUNCHER_BIN": str(launcher),
        },
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert _dl_lines(server), "no marker → the verified path must fetch"
    assert "WARNING" not in result.stderr


def _run_refused_override(
    new_installation: NewInstallation,
    downloader: Path,
    launcher_bin: str,
) -> subprocess.CompletedProcess[str]:
    installation = new_installation()
    root, server = installation.root, installation.server
    _write_marker(root)
    return _run_bootstrap(
        root,
        server,
        downloader,
        extra_env={
            "ACCELERATOR_ALLOW_UNVERIFIED_LAUNCHER": "1",
            "ACCELERATOR_LAUNCHER_BIN": launcher_bin,
        },
    )


def test_dev_override_refused_when_symlink(
    new_installation: NewInstallation, downloader: Path
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    _write_marker(root)
    real = _local_launcher(root)
    link = root / "cli/target/debug/accelerator-link"
    link.symlink_to(real)
    result = _run_bootstrap(
        root,
        server,
        downloader,
        extra_env={
            "ACCELERATOR_ALLOW_UNVERIFIED_LAUNCHER": "1",
            "ACCELERATOR_LAUNCHER_BIN": str(link),
        },
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "refused" in output, output


def test_dev_override_refused_when_not_executable(
    new_installation: NewInstallation, downloader: Path
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    _write_marker(root)
    binary = root / "cli/target/debug/accelerator"
    binary.parent.mkdir(parents=True, exist_ok=True)
    binary.write_text(_LAUNCHER_SRC)
    binary.chmod(0o644)
    result = _run_bootstrap(
        root,
        server,
        downloader,
        extra_env={
            "ACCELERATOR_ALLOW_UNVERIFIED_LAUNCHER": "1",
            "ACCELERATOR_LAUNCHER_BIN": str(binary),
        },
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "refused" in output, output


def test_dev_override_refused_via_symlinked_ancestor(
    new_installation: NewInstallation,
    downloader: Path,
    tmp_path: Path,
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    _write_marker(root)
    (root / "cli/target").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    real = outside / "accelerator"
    real.write_text(_LAUNCHER_SRC)
    real.chmod(0o755)
    link = root / "cli/target/link"
    link.symlink_to(outside)
    result = _run_bootstrap(
        root,
        server,
        downloader,
        extra_env={
            "ACCELERATOR_ALLOW_UNVERIFIED_LAUNCHER": "1",
            "ACCELERATOR_LAUNCHER_BIN": str(link / "accelerator"),
        },
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "refused" in output, output


def test_dev_override_refused_outside_target(
    new_installation: NewInstallation,
    downloader: Path,
    tmp_path: Path,
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    _write_marker(root)
    (root / "cli/target").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    binary = outside / "accelerator"
    binary.write_text(_LAUNCHER_SRC)
    binary.chmod(0o755)
    result = _run_bootstrap(
        root,
        server,
        downloader,
        extra_env={
            "ACCELERATOR_ALLOW_UNVERIFIED_LAUNCHER": "1",
            "ACCELERATOR_LAUNCHER_BIN": str(binary),
        },
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "refused" in output, output


# ── Phase 0: content-addressed shim staging ──────────────────────────────────


def test_planted_staged_shim_rehashed_then_succeeds(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    digest = _source_shim_digest(root, host_platform)
    planted = root / f"bin/accelerator-verify-{host_platform}-{digest}"
    planted.write_text("garbage that is not the shim")
    planted.chmod(0o755)
    result = _run_bootstrap(root, server, downloader)
    assert result.returncode == 0, result.stdout + result.stderr
    source = root / f"bin/accelerator-verify-{host_platform}"
    assert planted.read_bytes() == source.read_bytes(), "stub must be re-staged"


def test_planted_staged_shim_is_not_trusted(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
) -> None:
    # Launcher signed by a non-release key; a permissive stub pre-written to the
    # content-addressed staging path must be re-staged (bytes mismatch) so the
    # real shim refuses the signature rather than the stub rubber-stamping it.
    installation = new_installation(secret="attacker")
    root, server = installation.root, installation.server
    digest = _source_shim_digest(root, host_platform)
    planted = root / f"bin/accelerator-verify-{host_platform}-{digest}"
    planted.write_text("#!/bin/sh\nexit 0\n")
    planted.chmod(0o755)
    result = _run_bootstrap(root, server, downloader)
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    source = root / f"bin/accelerator-verify-{host_platform}"
    assert planted.read_bytes() == source.read_bytes(), "stub must be re-staged"


def test_planted_staged_shim_via_cache_dir_is_not_trusted(
    new_installation: NewInstallation,
    downloader: Path,
    tmp_path: Path,
    host_platform: str,
) -> None:
    # A caller-chosen cache dir must not let a planted shim be trusted by path,
    # even without the opt-in: the staged bytes are still hash-checked.
    installation = new_installation(secret="attacker")
    root, server = installation.root, installation.server
    alt = tmp_path / "altcache"
    alt.mkdir()
    source = root / f"bin/accelerator-verify-{host_platform}"
    digest = _source_shim_digest(root, host_platform)
    planted = alt / f"accelerator-verify-{host_platform}-{digest}"
    planted.write_text("#!/bin/sh\nexit 0\n")
    planted.chmod(0o755)
    result = _run_bootstrap(
        root, server, downloader, extra_env={"ACCELERATOR_CACHE_DIR": str(alt)}
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert planted.read_bytes() == source.read_bytes(), "stub must be re-staged"


# ── Phase 0: lock ceiling under concurrency ──────────────────────────────────


def test_concurrent_warm_cache_all_succeed(
    new_installation: NewInstallation, downloader: Path
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    _run_bootstrap(root, server, downloader)  # warm the cache
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(
            pool.map(
                lambda _: _run_bootstrap(root, server, downloader), range(8)
            )
        )
    for result in results:
        assert result.returncode == 0, result.stdout + result.stderr


def test_concurrent_cold_cache_slow_downloader_all_succeed(
    new_installation: NewInstallation, slow_downloader: Path
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        results = list(
            pool.map(
                lambda _: _run_bootstrap(
                    root, server, slow_downloader, extra_env={"DL_SLEEP": "1"}
                ),
                range(6),
            )
        )
    for result in results:
        assert result.returncode == 0, result.stdout + result.stderr
    # The lock serialised the cold fetch to exactly one bin+sig pair; a waiter
    # that aborted mid-fetch would have re-fetched.
    assert len(_dl_lines(server)) == 2, _dl_lines(server)


_RACING_MKDIR_SRC = """\
#!/bin/sh
case "$*" in
*.accelerator-lock-*)
\t"{real}" "$@" 2>/dev/null
\texit 0
\t;;
esac
exec "{real}" "$@"
"""


@pytest.fixture
def racing_mkdir_path(tmp_path: Path) -> str:
    """A PATH whose mkdir reports the lock as made even when it exists.

    uutils coreutils' mkdir, the default on Ubuntu 26.04, does this for some
    of a group of concurrent callers.
    """
    real = shutil.which("mkdir")
    assert real, "no mkdir on PATH"
    shims = tmp_path / "racing-mkdir"
    shims.mkdir()
    shim = shims / "mkdir"
    shim.write_text(_RACING_MKDIR_SRC.format(real=real))
    shim.chmod(0o755)
    return f"{shims}{os.pathsep}{os.environ['PATH']}"


def test_a_lock_mkdir_reports_as_made_is_never_shared_with_its_owner(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
    racing_mkdir_path: str,
    tmp_path: Path,
) -> None:
    installation = new_installation()
    root, server = installation.root, installation.server
    lock = root / f"bin/.accelerator-lock-{host_platform}"
    lock.mkdir()
    fetched_while_held = tmp_path / "fetched-while-held"
    downloads = server / "dl.log"
    owner = subprocess.Popen(
        [
            "/bin/sh",
            "-c",
            f'sleep 3; [ -e "{downloads}" ] && : > "{fetched_while_held}"',
        ]
    )
    (lock / "pid").write_text(f"{owner.pid}\n")
    # An unreaped owner stays a zombie, which `kill -0` still reports as live.
    reaper = threading.Thread(target=owner.wait)
    reaper.start()
    try:
        result = _run_bootstrap(
            root, server, downloader, path=racing_mkdir_path, timeout=30
        )
    finally:
        reaper.join()
    assert result.returncode == 0, result.stdout + result.stderr
    assert not fetched_while_held.exists(), (
        "the bootstrap fetched while another session held the lock"
    )
    assert len(_dl_lines(server)) == 2, _dl_lines(server)


_UNUSABLE_LOCK_CHECK_OBSERVATIONS = 6
_SEAM_RUN_TIMEOUT = 60
_LIVE_OWNER_RESET_RUN_TIMEOUT = 180
_CHECK_OBSERVATIONS_AFTER_THE_FIRST = range(
    2, _UNUSABLE_LOCK_CHECK_OBSERVATIONS + 1
)


def _claim_for_live_owner(lock: Path) -> None:
    lock.mkdir()
    (lock / "pid").write_text(f"{os.getpid()}\n")


def _plant_unclaimed(lock: Path) -> None:
    lock.mkdir()
    (lock / "pid").write_text("")


def _assert_bootstrap_waited_and_succeeded(
    result: subprocess.CompletedProcess[str], lock: Path, seam: LockSeam
) -> None:
    output = result.stdout + result.stderr
    context = (output, seam.describe())
    assert result.returncode == 0, context
    assert not os.path.lexists(lock), context
    assert "cannot create the launcher cache lock" not in output, context
    assert "timed out" not in output, context


def _assert_reached(seam: LockSeam, observation: int) -> None:
    assert seam.reached_observation(observation), (
        f"the check stopped before observation {observation}",
        seam.describe(),
    )


def _run_with_seam(
    installation: Installation,
    downloader: Path,
    seam: LockSeam,
    extra_env: dict[str, str] | None = None,
    timeout: float = _SEAM_RUN_TIMEOUT,
) -> subprocess.CompletedProcess[str]:
    return _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        extra_env={**seam.env, **(extra_env or {})},
        timeout=timeout,
    )


@pytest.mark.parametrize(
    "seam_name",
    [
        pytest.param("exit", id="builtin"),
        pytest.param("fail", id="bootstrap-function"),
    ],
)
def test_a_lock_seam_runs_only_as_an_external_command(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
    seam_name: str,
) -> None:
    installation = new_installation()
    lock = installation.root / f"bin/.accelerator-lock-{host_platform}"
    _plant_regular_file(lock)
    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        extra_env={"ACCELERATOR_LOCK_SEAM": seam_name},
        timeout=15,
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "cannot create the launcher cache lock" in output, output


def test_a_downloader_seam_runs_only_as_an_external_command(
    new_installation: NewInstallation,
    downloader: Path,
) -> None:
    installation = new_installation()
    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        extra_env={"ACCELERATOR_BOOTSTRAP_DOWNLOADER": "fail"},
        timeout=15,
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "could not fetch and verify the accelerator launcher" in output, (
        output
    )


_STREAM_PROBING_SEAM_SRC = """\
#!/bin/sh
printf 'seam wrote to stdout\\n'
if IFS= read -r line; then
\tprintf '%s\\n' "$line" >>"$SEAM_STDIN_MARKER"
fi
"""


def test_the_lock_seam_cannot_touch_the_bootstrap_streams(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
    tmp_path: Path,
) -> None:
    installation = new_installation()
    lock = installation.root / f"bin/.accelerator-lock-{host_platform}"
    _plant_regular_file(lock)
    seam = tmp_path / "stream-probing-seam"
    seam.write_text(_STREAM_PROBING_SEAM_SRC)
    seam.chmod(0o755)
    stdin_marker = tmp_path / "seam-stdin"
    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        extra_env={
            "ACCELERATOR_LOCK_SEAM": str(seam),
            "SEAM_STDIN_MARKER": str(stdin_marker),
        },
        stdin="the hook payload\n",
        timeout=15,
    )
    output = result.stdout + result.stderr
    assert "cannot create the launcher cache lock" in output, output
    assert result.stdout == "", output
    assert "seam wrote to stdout" in result.stderr, output
    assert not stdin_marker.exists(), stdin_marker.read_text()


def test_the_lock_seam_reaches_the_last_declared_observation(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
    tmp_path: Path,
) -> None:
    installation = new_installation()
    lock = installation.root / f"bin/.accelerator-lock-{host_platform}"
    _claim_for_live_owner(lock)
    seam = LockSeam(
        tmp_path / "lock-seam", lock, [Rule(Release(), AfterFailedAttempt(2))]
    )
    result = _run_with_seam(installation, downloader, seam)
    _assert_bootstrap_waited_and_succeeded(result, lock, seam)
    assert seam.last_observation() == _UNUSABLE_LOCK_CHECK_OBSERVATIONS, (
        seam.describe()
    )
    seam.assert_played()


_RELEASING_SLEEP_SRC = """\
#!/bin/sh
printf 'slept\\n' >>"$SLEEP_SHIM_MARKER"
if [ "$(wc -l <"$SLEEP_SHIM_MARKER")" -eq 1 ]; then
\trm -f "$SLEEP_SHIM_RELEASES/pid"
\trmdir "$SLEEP_SHIM_RELEASES"
fi
exec "{real}" "$@"
"""


@pytest.fixture
def releasing_sleep_path(tmp_path: Path) -> str:
    """A PATH whose sleep releases the named lock on its first run.

    The release then lands inside a poll's sleep, never between two of the
    unusable-lock check's observations.
    """
    real = shutil.which("sleep")
    assert real, "no sleep on PATH"
    shims = tmp_path / "releasing-sleep"
    shims.mkdir()
    shim = shims / "sleep"
    shim.write_text(_RELEASING_SLEEP_SRC.format(real=real))
    shim.chmod(0o755)
    return f"{shims}{os.pathsep}{os.environ['PATH']}"


@pytest.mark.parametrize(
    "seam_env",
    [
        pytest.param({}, id="unset"),
        pytest.param({"ACCELERATOR_LOCK_SEAM": ""}, id="empty"),
    ],
)
def test_without_a_lock_seam_a_waiting_bootstrap_is_unchanged(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
    releasing_sleep_path: str,
    tmp_path: Path,
    seam_env: dict[str, str],
) -> None:
    installation = new_installation()
    lock = installation.root / f"bin/.accelerator-lock-{host_platform}"
    _claim_for_live_owner(lock)
    sleeps = tmp_path / "sleeps"
    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        extra_env={
            **seam_env,
            "SLEEP_SHIM_MARKER": str(sleeps),
            "SLEEP_SHIM_RELEASES": str(lock),
        },
        path=releasing_sleep_path,
        timeout=_SEAM_RUN_TIMEOUT,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert sleeps.read_text().splitlines() == ["slept"], output
    assert result.stderr == "", output


@pytest.mark.parametrize(
    "observation",
    [
        pytest.param(k, id=f"before-observation-{k}")
        for k in _CHECK_OBSERVATIONS_AFTER_THE_FIRST
    ],
)
def test_a_lock_removed_mid_check(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
    tmp_path: Path,
    observation: int,
) -> None:
    installation = new_installation()
    lock = installation.root / f"bin/.accelerator-lock-{host_platform}"
    _claim_for_live_owner(lock)
    seam = LockSeam(
        tmp_path / "lock-seam",
        lock,
        [
            Rule(Release(), BeforeObservation(observation)),
            Rule(Release(), AfterFailedAttempt(2), must_fire=False),
        ],
    )
    result = _run_with_seam(installation, downloader, seam)
    _assert_bootstrap_waited_and_succeeded(result, lock, seam)
    _assert_reached(seam, observation)
    seam.assert_played()


@pytest.mark.parametrize(
    "observation",
    [
        pytest.param(k, id=f"before-observation-{k}")
        for k in _CHECK_OBSERVATIONS_AFTER_THE_FIRST
    ],
)
def test_a_lock_created_mid_check(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
    tmp_path: Path,
    observation: int,
) -> None:
    installation = new_installation()
    lock = installation.root / f"bin/.accelerator-lock-{host_platform}"
    _plant_unclaimed(lock)
    created = Rule(MakeUnclaimed(), BeforeObservation(observation))
    seam = LockSeam(
        tmp_path / "lock-seam",
        lock,
        [
            Rule(Release(), AfterFailedAttempt(1)),
            created,
            Rule(Release(), AttemptsAfter(created, 3)),
        ],
    )
    result = _run_with_seam(installation, downloader, seam)
    _assert_bootstrap_waited_and_succeeded(result, lock, seam)
    _assert_reached(seam, observation)
    seam.assert_played()


def test_a_live_owner_resets_the_lock_wait(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
    tmp_path: Path,
) -> None:
    installation = new_installation()
    lock = installation.root / f"bin/.accelerator-lock-{host_platform}"
    max_wait = 5
    unclaimed_attempts = max_wait
    live_owner_attempts = 20
    empty_claim_attempts = 3
    _plant_unclaimed(lock)
    claimed = Rule(
        ClaimFor(os.getpid()), AfterFailedAttempt(unclaimed_attempts)
    )
    emptied = Rule(EmptyClaim(), AttemptsAfter(claimed, live_owner_attempts))
    released = Rule(Release(), AttemptsAfter(emptied, empty_claim_attempts))
    seam = LockSeam(tmp_path / "lock-seam", lock, [claimed, emptied, released])
    result = _run_with_seam(
        installation,
        downloader,
        seam,
        extra_env={"ACCELERATOR_LOCK_MAX_WAIT": str(max_wait)},
        timeout=_LIVE_OWNER_RESET_RUN_TIMEOUT,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, (output, seam.describe())
    assert "timed out" not in output, (output, seam.describe())
    expected_failed_attempts = (
        unclaimed_attempts + live_owner_attempts + empty_claim_attempts
    )
    assert seam.failed_attempts() == expected_failed_attempts, seam.describe()
    assert seam.failed_attempts() > max_wait, seam.describe()
    seam.assert_played()


_LOCK_PATH = r'"?\$(?:\{lock_dir\}|lock_dir\b)"?(?!/)'
_LOCK_PATH_OBSERVATION = re.compile(
    rf"-(?P<kind>[a-zA-Z])\s+{_LOCK_PATH}\s*\]{{0,2}}"
    r"(?P<early>\s*&&\s*return\s+0)?"
)
_EXISTENCE_TEST_OF_THE_LOCK_PATH = re.compile(rf"-[ed]\s+{_LOCK_PATH}")
_LOCK_SEAM_HOOK = re.compile(r"\block_seam\s+(?P<index>\d+)")
_HOOK_BEFORE_THE_CHECK = re.compile(
    r"\block_seam\s+0\s+if\s+lock_path_is_unusable\b"
)


def _function_in(source: str, name: str) -> str:
    match = re.search(
        rf"^{name}\(\) \{{\n.*?^\}}", source, re.DOTALL | re.MULTILINE
    )
    assert match, f"no {name} in the bootstrap"
    return match.group(0)


def _bootstrap_function(name: str) -> str:
    return _function_in(_REPO_BOOTSTRAP.read_text(), name)


def _functions_reached_from(source: str, entry: str) -> set[str]:
    defined = set(re.findall(r"^(\w+)\(\) \{", source, re.MULTILINE))
    reached, pending = set(), [entry]
    while pending:
        name = pending.pop()
        if name in reached:
            continue
        reached.add(name)
        body = _function_in(source, name)
        pending.extend(
            callee
            for callee in defined
            if re.search(rf"\b{callee}\b", body.split("\n", 1)[1])
        )
    return reached


def _observed_kinds(check: str) -> list[str]:
    events = sorted(
        [
            *_LOCK_SEAM_HOOK.finditer(check),
            *_LOCK_PATH_OBSERVATION.finditer(check),
        ],
        key=lambda event: event.start(),
    )
    hooks, observations = events[0::2], events[1::2]
    assert len(hooks) == len(observations), [e.group(0) for e in events]
    kinds = []
    for k, (hook, observation) in enumerate(
        zip(hooks, observations, strict=True), start=1
    ):
        assert hook.re is _LOCK_SEAM_HOOK, (k, hook.group(0))
        assert hook["index"] == str(k), (k, hook.group(0))
        assert observation.re is _LOCK_PATH_OBSERVATION, (
            k,
            observation.group(0),
        )
        is_last = k == len(observations)
        assert (observation["early"] is None) == is_last, (
            k,
            observation.group(0),
        )
        kinds.append(observation["kind"])
    return kinds


def _assert_lock_path_observed_only_positively(source: str) -> None:
    kinds = _observed_kinds(_function_in(source, "lock_path_is_unusable"))
    assert set(kinds) <= set("LfpSbc"), kinds
    assert len(set(kinds)) == len(kinds), kinds
    assert len(kinds) == _UNUSABLE_LOCK_CHECK_OBSERVATIONS, kinds

    for name in _functions_reached_from(source, "acquire_lock"):
        function = _function_in(source, name)
        assert not _EXISTENCE_TEST_OF_THE_LOCK_PATH.search(function), function
    acquire = _function_in(source, "acquire_lock")
    assert _HOOK_BEFORE_THE_CHECK.search(acquire), acquire


def test_every_observation_of_the_unusable_lock_check_is_hooked() -> None:
    _assert_lock_path_observed_only_positively(_REPO_BOOTSTRAP.read_text())


_EXISTENCE_TESTS_OF_THE_LOCK_PATH = {
    "test-e-in-a-called-function": [
        (
            "claim_lock() {\n",
            'claim_lock() {\n\ttest -e "$lock_dir" || return 1\n',
        ),
    ],
    "negated-unbraced-d-in-the-loop": [
        (
            "\t\towner=$(cat",
            "\t\t[[ ! -d $lock_dir ]] && continue\n\t\towner=$(cat",
        ),
    ],
    "single-bracket-e-in-a-new-helper": [
        (
            "acquire_lock() {\n",
            'lock_exists() {\n\t[ -e "${lock_dir}" ]\n}\n\nacquire_lock() {\n',
        ),
        (
            "\t\towner=$(cat",
            "\t\tlock_exists || continue\n\t\towner=$(cat",
        ),
    ],
    "an-unhooked-observation": [("\tlock_seam 3\n", "")],
}


def _with_replacements(source: str, replacements: list[tuple[str, str]]) -> str:
    for original, replacement in replacements:
        assert source.count(original) == 1, original
        source = source.replace(original, replacement)
    return source


@pytest.mark.parametrize(
    "replacements",
    [
        pytest.param(replacements, id=name)
        for name, replacements in _EXISTENCE_TESTS_OF_THE_LOCK_PATH.items()
    ],
)
def test_the_lock_observation_guard_refuses(
    replacements: list[tuple[str, str]],
) -> None:
    source = _with_replacements(_REPO_BOOTSTRAP.read_text(), replacements)
    with pytest.raises(AssertionError):
        _assert_lock_path_observed_only_positively(source)


_REFORMATTINGS_OF_THE_LOCK_CHECK = {
    "unbraced-unquoted-lock-dir": ('"${lock_dir}" ]]', "$lock_dir ]]"),
    "early-return-on-its-own-line": ("]] && return 0", "]] &&\n\t\treturn 0"),
    "blank-line-before-the-check": (
        "\t\tlock_seam 0\n",
        "\t\tlock_seam 0\n\n",
    ),
}


@pytest.mark.parametrize(
    ("original", "reformatted"),
    [
        pytest.param(*replacement, id=name)
        for name, replacement in _REFORMATTINGS_OF_THE_LOCK_CHECK.items()
    ],
)
def test_the_lock_observation_guard_accepts(
    original: str, reformatted: str
) -> None:
    source = _REPO_BOOTSTRAP.read_text()
    assert original in source, original
    _assert_lock_path_observed_only_positively(
        source.replace(original, reformatted)
    )


def _character_device() -> Path:
    return Path("/dev/null")


def _block_device() -> Path:
    for entry in sorted(Path("/dev").iterdir()):
        with contextlib.suppress(OSError):
            if stat.S_ISBLK(entry.lstat().st_mode):
                return entry
    pytest.skip(
        "the host has no block device under /dev, so the -b observation of "
        "the lock path goes untested here"
    )


@pytest.mark.parametrize(
    "device",
    [
        pytest.param(_character_device, id="character-device"),
        pytest.param(_block_device, id="block-device"),
    ],
)
def test_a_device_node_at_the_lock_path_is_unusable(
    device: Callable[[], Path],
) -> None:
    result = subprocess.run(
        [
            _BASH,
            "-c",
            'lock_seam() { :; }; eval "$CHECK"; lock_path_is_unusable',
        ],
        env={
            "CHECK": _bootstrap_function("lock_path_is_unusable"),
            "lock_dir": str(device()),
        },
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert result.returncode == 0, result


# ── Phase 0: the dev-launcher marker is gitignored and unshippable ───────────


def test_dev_launcher_marker_is_gitignored_and_unshipped() -> None:
    import pathspec

    gitignore = (_REPO_ROOT / ".gitignore").read_text()
    spec = pathspec.GitIgnoreSpec.from_lines(gitignore.splitlines())
    assert spec.match_file(".accelerator-dev-launcher"), (
        "the dev-launcher marker must be gitignored so no install carries it"
    )
    assert not (_REPO_ROOT / ".accelerator-dev-launcher").exists(), (
        "remove the dev-launcher marker (rm .accelerator-dev-launcher) "
        "before running the suite"
    )
    assert ".accelerator-dev-launcher" in _REPO_BOOTSTRAP.read_text(), (
        "the ignore rule must correspond to a real bootstrap gate"
    )


# ── Self-location ────────────────────────────────────────────────────────────


def test_the_suite_runs_the_bootstrap_on_the_bash_floor() -> None:
    if platform.system() != "Darwin":
        pytest.skip("the 3.2 floor exists because macOS ships 3.2")
    result = subprocess.run(
        [_BASH, "-c", 'printf "%s" "${BASH_VERSINFO[0]}"'],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout == "3", (
        f"{_BASH} is bash {result.stdout}; the bootstrap is held to 3.2"
    )


def _run_and_capture_env(
    installation: Installation,
    downloader: Path,
    tmp_path: Path,
    **kwargs: object,
) -> tuple[subprocess.CompletedProcess[str], dict[str, str]]:
    """Run the stub launcher and return its run plus its dumped environment.

    Asserting the export directly beats inferring it from rendered output: it
    is cheaper, and it fails at the layer that actually broke.
    """
    env_out = tmp_path / f"{installation.root.name}-env.json"
    extra = dict(kwargs.pop("extra_env", None) or {})  # type: ignore[arg-type]
    extra["LAUNCHER_ENV_OUT"] = str(env_out)
    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        extra_env=extra,
        **kwargs,  # type: ignore[arg-type]
    )
    assert env_out.exists(), result.stdout + result.stderr
    return result, _dumped_env(env_out)


def _link_chain(directory: Path, target: Path, length: int) -> Path:
    """Build `length` chained symlinks and return the outermost."""
    directory.mkdir(parents=True, exist_ok=True)
    current = target
    for index in range(length):
        link = directory / f"link{index}"
        link.symlink_to(current)
        current = link
    return current


def _bare_root(tmp_path: Path, bootstrap_src: Path) -> Path:
    """An installation-shaped directory that carries no plugin.json."""
    root = tmp_path / "bare"
    (root / "bin").mkdir(parents=True)
    entry = root / "bin/accelerator"
    shutil.copy(bootstrap_src, entry)
    entry.chmod(0o755)
    return root


def test_rootless_template_render_resolves_the_fixture_root(
    new_installation: NewInstallation, downloader: Path, launcher_bin: Path
) -> None:
    installation = new_installation(launcher_source=launcher_bin)
    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        args=("config", "template", "adr"),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert installation.sentinel in result.stdout, result.stdout
    assert "accelerator:" not in result.stderr, result.stderr


def test_rootless_instructions_command_degrades_cleanly(
    new_installation: NewInstallation, downloader: Path, launcher_bin: Path
) -> None:
    installation = new_installation(launcher_source=launcher_bin)
    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        args=("config", "instructions", "commit", "--fail-safe"),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "accelerator:" not in result.stderr, result.stderr


def test_rootless_templates_list_carries_the_plugin_default_row(
    new_installation: NewInstallation, downloader: Path, launcher_bin: Path
) -> None:
    installation = new_installation(launcher_source=launcher_bin)
    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        args=("config", "templates", "list"),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    rows = [line for line in result.stdout.splitlines() if "adr" in line]
    assert rows, result.stdout
    assert "plugin default" in rows[0], rows[0]


def test_two_hop_symlink_chain_resolves_to_the_fixture_root(
    new_installation: NewInstallation, downloader: Path, tmp_path: Path
) -> None:
    installation = new_installation()
    plugin_data = tmp_path / "plugin-data/bin"
    plugin_data.mkdir(parents=True)
    channel = plugin_data / "accelerator"
    channel.symlink_to(installation.root / "bin/accelerator")
    userbin = tmp_path / "userbin"
    userbin.mkdir()
    entry = userbin / "accelerator"
    entry.symlink_to(channel)

    _, dumped = _run_and_capture_env(
        installation, downloader, tmp_path, entry=entry
    )
    assert dumped["ACCELERATOR_PLUGIN_ROOT"] == str(installation.root)


def test_a_directory_symlink_in_the_entry_path_resolves_physically(
    new_installation: NewInstallation, downloader: Path, tmp_path: Path
) -> None:
    # A logical `cd ..` collapses the component textually and yields
    # <tmp>/other; only `cd -P` reaches the fixture root.
    installation = new_installation()
    other = tmp_path / "other"
    other.mkdir()
    (other / "bin").symlink_to(
        installation.root / "bin", target_is_directory=True
    )

    _, dumped = _run_and_capture_env(
        installation, downloader, tmp_path, entry=other / "bin/accelerator"
    )
    assert dumped["ACCELERATOR_PLUGIN_ROOT"] == str(installation.root)


@pytest.mark.parametrize("inject", ["old", "new", "both"])
def test_ambient_roots_never_redirect_the_resolved_root(
    new_installation: NewInstallation,
    downloader: Path,
    tmp_path: Path,
    inject: str,
) -> None:
    installation = new_installation("self")
    decoy = new_installation("injected")
    names = {
        "old": ["CLAUDE_PLUGIN_ROOT"],
        "new": ["ACCELERATOR_PLUGIN_ROOT"],
        "both": ["CLAUDE_PLUGIN_ROOT", "ACCELERATOR_PLUGIN_ROOT"],
    }[inject]

    _, dumped = _run_and_capture_env(
        installation,
        downloader,
        tmp_path,
        extra_env={name: str(decoy.root) for name in names},
    )
    assert dumped["ACCELERATOR_PLUGIN_ROOT"] == str(installation.root)


def test_relative_symlink_target_resolves(
    new_installation: NewInstallation, downloader: Path, tmp_path: Path
) -> None:
    installation = new_installation()
    decoy = tmp_path / "decoy"
    (decoy / ".claude-plugin").mkdir(parents=True)
    (decoy / ".claude-plugin/plugin.json").write_text(
        f'{{"name": "accelerator", "version": "{_VERSION}"}}\n'
    )
    links = tmp_path / "links"
    links.mkdir()
    entry = links / "accelerator"
    entry.symlink_to(Path("..") / installation.root.name / "bin/accelerator")

    _, dumped = _run_and_capture_env(
        installation, downloader, tmp_path, entry=entry, cwd=decoy
    )
    assert dumped["ACCELERATOR_PLUGIN_ROOT"] == str(installation.root)
    assert dumped["ACCELERATOR_PLUGIN_ROOT"] != str(decoy)


def test_an_exported_cdpath_does_not_redirect_the_resolved_root(
    new_installation: NewInstallation, downloader: Path, tmp_path: Path
) -> None:
    # CDPATH is consulted only for a relative `cd`, so the invocation has to be
    # relative for the hazard to exist at all. On a match `cd` also prints the
    # directory it chose — inside the command substitution, which would make
    # the resolved root two lines.
    installation = new_installation()
    decoy_parent = tmp_path / "cdpath-decoy"
    (decoy_parent / "bin").mkdir(parents=True)

    _, dumped = _run_and_capture_env(
        installation,
        downloader,
        tmp_path,
        entry=Path("bin/accelerator"),
        cwd=installation.root,
        extra_env={"CDPATH": str(decoy_parent)},
    )
    assert dumped["ACCELERATOR_PLUGIN_ROOT"] == str(installation.root)


def test_a_leading_dash_link_target_resolves(
    new_installation: NewInstallation, downloader: Path, tmp_path: Path
) -> None:
    # readlink output is taken verbatim, so a target whose first component
    # begins with `-` must never reach a command that would read it as an
    # option.
    installation = new_installation()
    links = tmp_path / "dash"
    links.mkdir()
    (links / "-x").symlink_to(
        installation.root / "bin", target_is_directory=True
    )
    entry = links / "accelerator"
    entry.symlink_to(Path("-x/accelerator"))

    _, dumped = _run_and_capture_env(
        installation, downloader, tmp_path, entry=entry
    )
    assert dumped["ACCELERATOR_PLUGIN_ROOT"] == str(installation.root)


def test_a_sixteen_link_chain_resolves(
    new_installation: NewInstallation, downloader: Path, tmp_path: Path
) -> None:
    # The at-boundary partner of the seventeen-link case: without it, relaxing
    # the bound's comparison reddens nothing.
    installation = new_installation()
    entry = _link_chain(
        tmp_path / "chain16", installation.root / "bin/accelerator", 16
    )

    _, dumped = _run_and_capture_env(
        installation, downloader, tmp_path, entry=entry
    )
    assert dumped["ACCELERATOR_PLUGIN_ROOT"] == str(installation.root)


def test_a_seventeen_link_chain_exceeds_the_hop_bound(
    new_installation: NewInstallation, downloader: Path, tmp_path: Path
) -> None:
    installation = new_installation()
    entry = _link_chain(
        tmp_path / "chain17", installation.root / "bin/accelerator", 17
    )
    result = _run_bootstrap(
        installation.root, installation.server, downloader, entry=entry
    )
    assert result.returncode != 0, result.stdout + result.stderr
    assert "exceeded 16 hops" in result.stderr, result.stderr


def test_a_symlink_cycle_terminates_rather_than_hanging(
    new_installation: NewInstallation, downloader: Path, tmp_path: Path
) -> None:
    # Characterises the kernel's ELOOP at open(2), not the in-script counter:
    # with a true cycle bash never reads a byte of the script, so this passes
    # even with the chase removed. The timeout is what makes a hang detectable.
    installation = new_installation()
    cycle = tmp_path / "cycle"
    cycle.mkdir()
    (cycle / "a").symlink_to(cycle / "b")
    (cycle / "b").symlink_to(cycle / "a")
    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        entry=cycle / "a",
        timeout=30,
    )
    assert result.returncode != 0, result.stdout + result.stderr


def test_a_derived_root_that_is_not_an_installation_aborts_by_name(
    new_installation: NewInstallation,
    downloader: Path,
    tmp_path: Path,
    bootstrap_src: Path,
) -> None:
    # Naming the derived path also pins that self-location ran, rather than
    # something else having failed earlier.
    installation = new_installation()
    bare = _bare_root(tmp_path, bootstrap_src)
    entry = bare / "bin/accelerator"

    result = _run_bootstrap(
        installation.root, installation.server, downloader, entry=entry
    )
    assert result.returncode != 0, result.stdout + result.stderr
    assert "plugin.json not found" in result.stderr, result.stderr
    assert str(bare) in result.stderr, result.stderr

    degraded = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        args=("config", "templates", "list", "--fail-safe"),
        entry=entry,
    )
    assert degraded.returncode == 0, degraded.stdout + degraded.stderr
    assert degraded.stdout == "", degraded.stdout
    assert "plugin.json not found" in degraded.stderr, degraded.stderr


@pytest.mark.parametrize(
    "args",
    [
        ("config", "get", "k", "--", "--fail-safe"),
        ("config", "get", "k"),
    ],
)
def test_fail_safe_is_not_honoured_outside_its_scan_window(
    new_installation: NewInstallation,
    downloader: Path,
    tmp_path: Path,
    bootstrap_src: Path,
    args: tuple[str, ...],
) -> None:
    installation = new_installation()
    bare = _bare_root(tmp_path, bootstrap_src)
    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        args=args,
        entry=bare / "bin/accelerator",
    )
    assert result.returncode != 0, result.stdout + result.stderr


def test_trust_chain_failure_records_durably_under_fail_safe(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
) -> None:
    # Nothing unverified is ever exec'd either way, so the record buys
    # detectability: without it a trust-chain abort is byte-identical to the
    # many commands that legitimately emit nothing.
    installation = new_installation()
    (installation.root / f"bin/accelerator-verify-{host_platform}").unlink()
    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        args=("config", "templates", "list", "--fail-safe"),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout == "", result.stdout
    log = installation.root / "bin/.accelerator-unverified.log"
    assert log.exists(), result.stderr
    assert "verify shim missing" in log.read_text().splitlines()[-1]


def test_a_record_is_always_one_line(
    new_installation: NewInstallation,
    downloader: Path,
    tmp_path: Path,
    host_platform: str,
) -> None:
    # A cache dir carrying a newline reaches the staging diagnostic verbatim,
    # so the write-site sanitiser — not any input check — is what keeps the log
    # parseable.
    _require_unprivileged()
    installation = new_installation()
    cache_dir = tmp_path / "cache\nwith-newline"
    cache_dir.mkdir()
    digest = _source_shim_digest(installation.root, host_platform)
    blocked = cache_dir / f"accelerator-verify-{host_platform}-{digest}"
    blocked.mkdir()
    blocked.chmod(0o555)
    try:
        result = _run_bootstrap(
            installation.root,
            installation.server,
            downloader,
            args=("config", "templates", "list", "--fail-safe"),
            extra_env={"ACCELERATOR_CACHE_DIR": str(cache_dir)},
        )
    finally:
        blocked.chmod(0o755)
    assert result.returncode == 0, result.stdout + result.stderr
    log = cache_dir / ".accelerator-unverified.log"
    assert log.exists(), result.stderr
    assert len(log.read_text().splitlines()) == 1, log.read_text()


# ── Exec probe: cold-path only ───────────────────────────────────────────────

_PROBE_FN = "probe_exec_capable"
_ENSURE_FN = "ensure_dir"


@contextlib.contextmanager
def _restricted(path: Path, mode: int) -> Iterator[None]:
    """Apply a mode and always restore it: `tmp_path` teardown cannot remove an
    unwritable directory, and an advisory-permission filesystem (a bind mount,
    WSL drvfs, an inherited ACL) would silently void the case, so every bit the
    mode clears is verified to have bitten. Both bits are checked because the
    two failure shapes differ: 0o555 keeps search and drops write, 0o666 drops
    search and keeps write.
    """
    path.chmod(mode)
    try:
        for owner_bit, probe, label in (
            (0o200, os.W_OK, "write"),
            (0o100, os.X_OK, "search"),
        ):
            assert mode & owner_bit or not os.access(path, probe), (
                f"chmod {mode:#o} left {label} available on {path}; "
                "permission bits appear advisory on this filesystem — "
                "exclude it explicitly"
            )
        yield
    finally:
        path.chmod(0o755)


def _traced(
    installation: Installation,
    downloader: Path,
    *,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        xtrace=True,
        extra_env=extra_env,
        timeout=30,
    )


def _entered(trace: str, function: str) -> bool:
    pattern = rf"^\++{re.escape(function)}:"
    return re.search(pattern, trace, re.MULTILINE) is not None


def _probe_execs(trace: str) -> int:
    # The `:/` anchor is load-bearing: the function's own
    # `probe=/…/.accelerator-probe-<pid>` assignment is traced too, and a looser
    # pattern matches it — passing on an implementation that never execs.
    # Counting rather than searching also pins the idempotence flag.
    pattern = rf"^\++{re.escape(_PROBE_FN)}:/\S*\.accelerator-probe-\d+$"
    return len(re.findall(pattern, trace, re.MULTILINE))


def test_warm_path_survives_a_non_writable_cache_dir(
    new_installation: NewInstallation,
    downloader: Path,
    launcher_bin: Path,
) -> None:
    # Equality against a direct launcher run proves the cached binary is the one
    # the fixture built.
    _require_unprivileged()
    installation = new_installation(launcher_source=launcher_bin)
    root, server = installation.root, installation.server
    warm = _run_bootstrap(root, server, downloader, args=("version",))
    assert warm.returncode == 0, warm.stdout + warm.stderr
    with _restricted(root / "bin", 0o555):
        result = _run_bootstrap(root, server, downloader, args=("version",))
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    direct = subprocess.run(
        [str(launcher_bin), "version"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout == direct.stdout, output


def test_warm_path_does_not_enter_the_probe(
    new_installation: NewInstallation, downloader: Path
) -> None:
    installation = new_installation()
    warm = _run_bootstrap(installation.root, installation.server, downloader)
    assert warm.returncode == 0, warm.stdout + warm.stderr
    traced = _traced(installation, downloader)
    assert traced.returncode == 0, traced.stdout + traced.stderr
    trace = traced.stderr
    # `verify_launcher` bounds the trace from the far end: `ensure_dir` alone
    # only proves the run reached `resolve_cache_dir`, which is upstream of both
    # gates, so a truncated trace would satisfy the negative assertion.
    assert _entered(trace, _ENSURE_FN), trace
    assert _entered(trace, "verify_launcher"), trace
    assert not _entered(trace, _PROBE_FN), trace


def test_cold_path_enters_and_executes_the_probe(
    new_installation: NewInstallation, downloader: Path, tmp_path: Path
) -> None:
    installation = new_installation()
    cache = tmp_path / "fresh-cache"
    result = _traced(
        installation,
        downloader,
        extra_env={"ACCELERATOR_CACHE_DIR": str(cache)},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert cache.is_dir(), "the always-run ensure_dir half must create it"
    assert _entered(result.stderr, _PROBE_FN), result.stderr
    # Exactly one: a cold run reaches both gates, so a broken idempotence flag
    # would probe twice.
    assert _probe_execs(result.stderr) == 1, result.stderr
    assert not list(cache.glob(".accelerator-probe-*")), "probe not cleaned up"


def test_cold_happy_path_creates_a_missing_cache_dir(
    new_installation: NewInstallation,
    downloader: Path,
    tmp_path: Path,
    launcher_bin: Path,
) -> None:
    installation = new_installation(launcher_source=launcher_bin)
    cache = tmp_path / "absent" / "cache"
    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        args=("version",),
        extra_env={"ACCELERATOR_CACHE_DIR": str(cache)},
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert cache.is_dir(), output
    assert result.stdout.startswith("accelerator "), output


def test_cold_path_keeps_the_noexec_diagnostic(
    new_installation: NewInstallation, downloader: Path, tmp_path: Path
) -> None:
    _require_unprivileged()
    installation = new_installation()
    cache = tmp_path / "noexec-cache"
    cache.mkdir()
    with _restricted(cache, 0o666):
        result = _run_bootstrap(
            installation.root,
            installation.server,
            downloader,
            extra_env={"ACCELERATOR_CACHE_DIR": str(cache)},
        )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "no writable, exec-capable cache directory" in output, output
    assert str(cache) in output, output
    assert "is not writable" in output, output


def test_warmed_then_non_executable_cache_keeps_the_diagnostic(
    new_installation: NewInstallation, downloader: Path, tmp_path: Path
) -> None:
    _require_unprivileged()
    installation = new_installation()
    cache = tmp_path / "warm-cache"
    cache.mkdir()
    env = {"ACCELERATOR_CACHE_DIR": str(cache)}
    first = _run_bootstrap(
        installation.root, installation.server, downloader, extra_env=env
    )
    assert first.returncode == 0, first.stdout + first.stderr
    with _restricted(cache, 0o666):
        result = _run_bootstrap(
            installation.root, installation.server, downloader, extra_env=env
        )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "no writable, exec-capable cache directory" in output, output


def test_unverifiable_launcher_in_readonly_cache_fails_fast(
    new_installation: NewInstallation,
    downloader: Path,
    tmp_path: Path,
    host_platform: str,
) -> None:
    # 0o555, not 0o666: keeping the search bit means the cached artefacts still
    # stat and the staged shim still hashes equal, so staging is skipped and
    # verification is genuinely reached. `timeout` sits between the sub-second
    # pass and the ~30s lock-timeout budget the gate prevents.
    _require_unprivileged()
    installation = new_installation()
    cache = tmp_path / "readonly-cache"
    cache.mkdir()
    env = {"ACCELERATOR_CACHE_DIR": str(cache)}
    first = _run_bootstrap(
        installation.root, installation.server, downloader, extra_env=env
    )
    assert first.returncode == 0, first.stdout + first.stderr
    launcher = cache / f"accelerator-launcher-{_VERSION}-{host_platform}"
    launcher.write_bytes(b"poisoned")
    with _restricted(cache, 0o555):
        result = _run_bootstrap(
            installation.root,
            installation.server,
            downloader,
            extra_env=env,
            timeout=15,
        )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "no writable, exec-capable cache directory" in output, output


def test_uncreatable_cache_dir_is_a_named_error(
    new_installation: NewInstallation, downloader: Path, tmp_path: Path
) -> None:
    # The cause clause is what distinguishes this site from the two probe
    # gates, which emit the same leading substring.
    _require_unprivileged()
    installation = new_installation()
    parent = tmp_path / "readonly-parent"
    parent.mkdir()
    with _restricted(parent, 0o555):
        result = _run_bootstrap(
            installation.root,
            installation.server,
            downloader,
            extra_env={"ACCELERATOR_CACHE_DIR": str(parent / "nested")},
        )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "no writable, exec-capable cache directory" in output, output
    assert "could not be created" in output, output


# ── Batched shim digest: one backend fork, no awk ────────────────────────────


def _backend_execs(trace: str) -> int:
    # `command -v sha256sum` is traced too; anchoring on the path argument
    # counts only a real hashing invocation, not the detection line.
    pattern = r"^\++\S*:(?:sha256sum|shasum(?: -a 256)?) /"
    return len(re.findall(pattern, trace, re.MULTILINE))


def test_warm_path_forks_the_sha256_backend_once_without_awk(
    new_installation: NewInstallation, downloader: Path
) -> None:
    installation = new_installation()
    warm = _run_bootstrap(installation.root, installation.server, downloader)
    assert warm.returncode == 0, warm.stdout + warm.stderr
    traced = _traced(installation, downloader)
    assert traced.returncode == 0, traced.stdout + traced.stderr
    assert _backend_execs(traced.stderr) == 1, traced.stderr
    assert not re.search(r"^\++\S*:awk\b", traced.stderr, re.MULTILINE), (
        traced.stderr
    )


def test_cold_path_forks_the_backend_once_with_no_missing_input(
    new_installation: NewInstallation, downloader: Path, tmp_path: Path
) -> None:
    installation = new_installation()
    cache = tmp_path / "fresh-cache"
    traced = _traced(
        installation,
        downloader,
        extra_env={"ACCELERATOR_CACHE_DIR": str(cache)},
    )
    assert traced.returncode == 0, traced.stdout + traced.stderr
    assert _backend_execs(traced.stderr) == 1, traced.stderr
    assert not re.search(r"^\++\S*:awk\b", traced.stderr, re.MULTILINE), (
        traced.stderr
    )
    combined = traced.stdout + traced.stderr
    assert "No such file" not in combined, combined
    assert "unbound variable" not in combined, combined


def test_warm_path_on_the_shasum_fallback_batches_and_trusts(
    new_installation: NewInstallation,
    downloader: Path,
    tmp_path: Path,
    host_platform: str,
) -> None:
    # Curate a PATH that resolves `shasum` but not `sha256sum`, so detection
    # misses and the batched multi-input `shasum -a 256 f1 f2` form runs — the
    # parse that is otherwise untested. Prime with the real PATH first so the
    # traced run is a warm cache hit that finds a staged candidate; the digest
    # is identical whichever backend computed it.
    shasum = shutil.which("shasum")
    if shasum is None:
        pytest.skip("no shasum backend to exercise the fallback")
    fallback_bin = tmp_path / "fallback-bin"
    fallback_bin.mkdir()
    for tool in (
        "shasum",
        "python3",
        "env",
        "uname",
        "sed",
        "date",
        "readlink",
    ):
        resolved = shutil.which(tool)
        if resolved:
            (fallback_bin / tool).symlink_to(resolved)
    installation = new_installation()
    warm = _run_bootstrap(installation.root, installation.server, downloader)
    assert warm.returncode == 0, warm.stdout + warm.stderr
    traced = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        path=str(fallback_bin),
        xtrace=True,
    )
    assert traced.returncode == 0, traced.stdout + traced.stderr
    assert re.search(r"^\++\S*:shasum -a 256 /", traced.stderr, re.MULTILINE), (
        traced.stderr
    )
    assert not re.search(r"^\++\S*:sha256sum /", traced.stderr, re.MULTILINE), (
        traced.stderr
    )
    assert _backend_execs(traced.stderr) == 1, traced.stderr
    assert not re.search(r"^\++\S*:awk\b", traced.stderr, re.MULTILINE), (
        traced.stderr
    )
    assert _staged_shim_digest(
        installation.root, host_platform
    ) == _source_shim_digest(installation.root, host_platform)


def test_stale_staged_shim_is_ignored_not_trusted_or_removed(
    new_installation: NewInstallation, downloader: Path, host_platform: str
) -> None:
    # A valid-shaped stale candidate (garbage bytes, a hex suffix that is not
    # the current source digest) beside the real staged shim forces the batched,
    # path-keyed multi-input parse. If the source digest were mis-keyed by
    # output position the run would compute a wrong `${shim}`, fail to match the
    # real candidate, and spuriously re-stage — changing the inode.
    installation = new_installation()
    warm = _run_bootstrap(installation.root, installation.server, downloader)
    assert warm.returncode == 0, warm.stdout + warm.stderr
    shim = _staged_shim_path(installation.root, host_platform)
    before = shim.stat()
    stale = shim.with_name(shim.name[:-64] + "0" * 64)
    stale.write_bytes(b"#!/bin/sh\nexit 3\n")
    stale.chmod(0o755)
    again = _run_bootstrap(installation.root, installation.server, downloader)
    assert again.returncode == 0, again.stdout + again.stderr
    after = shim.stat()
    assert (after.st_ino, after.st_mtime_ns) == (
        before.st_ino,
        before.st_mtime_ns,
    )
    assert stale.exists()


def _verify_then(
    installation: Installation, host_platform: str, action: str
) -> None:
    """Replace the shim with one that passes, then does `action` to the
    launcher it was asked about, as a prune or a remount would between the
    bootstrap's verification and its `exec`."""
    shim = installation.root / f"bin/accelerator-verify-{host_platform}"
    shim.write_text(f'#!/bin/sh\n{action} "$3"\nexit 0\n')
    shim.chmod(0o755)


def test_a_launcher_removed_before_exec_honours_fail_safe(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
) -> None:
    installation = new_installation()
    _run_bootstrap(installation.root, installation.server, downloader)
    _verify_then(installation, host_platform, "rm -f")

    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        args=("visualiser", "--fail-safe"),
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "vanished before it could run" in result.stderr, result.stderr


def test_a_launcher_removed_before_exec_fails_with_the_diagnostic(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
) -> None:
    installation = new_installation()
    _run_bootstrap(installation.root, installation.server, downloader)
    _verify_then(installation, host_platform, "rm -f")

    result = _run_bootstrap(
        installation.root, installation.server, downloader, args=("visualiser",)
    )

    assert result.returncode == 1, result.stdout + result.stderr
    assert "vanished before it could run" in result.stderr, result.stderr
    assert not (installation.root / "bin/.accelerator-unverified.log").exists()


def test_a_launcher_removed_once_before_exec_is_fetched_again_and_runs(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
) -> None:
    installation = new_installation()
    _run_bootstrap(installation.root, installation.server, downloader)
    removed_once = installation.root / "removed-once"
    _verify_then(
        installation,
        host_platform,
        f'[ -e "{removed_once}" ] || {{ touch "{removed_once}"; rm -f "$3"; }};'
        " true",
    )

    result = _run_bootstrap(
        installation.root, installation.server, downloader, args=("visualiser",)
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "vanished" not in result.stderr, result.stderr


def test_an_unexecutable_launcher_still_fails_under_fail_safe(
    new_installation: NewInstallation,
    downloader: Path,
    host_platform: str,
) -> None:
    installation = new_installation()
    _run_bootstrap(installation.root, installation.server, downloader)
    _verify_then(installation, host_platform, "chmod -x")

    result = _run_bootstrap(
        installation.root,
        installation.server,
        downloader,
        args=("visualiser", "--fail-safe"),
    )

    assert result.returncode == 126, result.stdout + result.stderr


_DAYS = 24 * 60 * 60
_BEYOND_THE_CLAIM_WINDOW = 30 * _DAYS
_VISUALISER_MARKER = "C-VISUALISER-RAN"


def _crate_version() -> str:
    cargo = tomllib.loads(CLI_WORKSPACE_CARGO_TOML.read_text())
    return cargo["workspace"]["package"]["version"]


def _pinned_digest(artifact: str, alias: str) -> str:
    pins = tomllib.loads((_REPO_ROOT / "pins.toml").read_text())
    return pins["assembled_sha256"][artifact][alias]


@contextlib.contextmanager
def _release_server(directory: Path) -> Iterator[tuple[str, list[str]]]:
    """Serve `directory` on loopback, yielding its base URL and the paths
    requested of it."""
    requests: list[str] = []

    class Handler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self) -> None:
            requests.append(self.path)
            super().do_GET()

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            pass

    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Handler, directory=str(directory))
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", requests
    finally:
        server.shutdown()
        server.server_close()


def _signature(path: Path) -> str:
    return path.with_name(path.name + ".minisig").read_text()


def _publish_visualiser(server: Path, keys: Path, alias: str) -> str:
    """Serve a sub-binary and a manifest naming it, signed by the run's
    release key; return the asset's digest."""
    asset = server / f"accelerator-visualiser-{alias}"
    asset.write_text(f"#!/bin/sh\necho {_VISUALISER_MARKER}\n")
    asset.chmod(0o755)
    sign_with(keys / "release.key", asset)
    digest = hashlib.sha256(asset.read_bytes()).hexdigest()
    manifest = server / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "version": _crate_version(),
                "binaries": {
                    "visualiser": {
                        "description": "Visualiser",
                        "platforms": {
                            alias: {
                                "sha256": digest,
                                "signature": _signature(asset),
                            }
                        },
                    }
                },
            }
        )
    )
    sign_with(keys / "release.key", manifest)
    manifest.with_name("manifest.json.minisig").rename(
        server / "manifest.minisig"
    )
    return digest


class _Root:
    """A relocated cache root, seeded file by file at chosen ages."""

    def __init__(self, path: Path, now: float) -> None:
        self.path = path
        self.now = now

    def file(self, name: str, age: float, body: str = "x") -> Path:
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
        os.utime(path, (self.now - age, self.now - age))
        return path

    def directory(self, name: str, age: float) -> Path:
        path = self.path / name
        path.mkdir(parents=True, mode=0o700)
        os.utime(path, (self.now - age, self.now - age))
        return path

    def signed(self, name: str, age: float) -> None:
        self.file(name, age)
        self.file(f"{name}.minisig", age)

    def tree(
        self, artifact: str, alias: str, digest: str, age: float
    ) -> list[str]:
        generation = f"{artifact}-{alias}-{digest}-1-0011223344556677"
        names = [
            f"trees/{artifact}-{alias}-{digest}.ref",
            f"trees/{generation}",
            *(
                f"trees/{generation}{sidecar}"
                for sidecar in (".sealed", ".sealed.sig", ".lease")
            ),
            f"trees/.tmp-{artifact}-{alias}.lock",
            f"trees/claims/{digest}.fedcba9876543210",
        ]
        self.file(names[0], age, body=generation)
        self.directory(names[1], age)
        for name in names[2:]:
            self.file(name, age, body="")
        return names

    def names(self) -> set[str]:
        return {
            str(path.relative_to(self.path)) for path in self.path.rglob("*")
        }


def _seed_a_superseded_version(
    root: _Root, version: str, seed: str, retired_seed: str, alias: str
) -> None:
    """Leave what a dispatch and a materialise of `version` would, none of it
    claimed within the window, plus a `driver` tree at a digest the current
    version does not pin and a tree of an artifact it no longer ships."""
    digest = seed * 64
    old = _BEYOND_THE_CLAIM_WINDOW
    for binary in ("visualiser", "vcs"):
        root.signed(f"{binary}-{version}-{digest}", old)
        root.file(f".tmp-{binary}-{digest}-1-2", old)
    root.signed(f"accelerator-launcher-{version}-{alias}", old)
    root.file(f"claims/{version}.fedcba987654321{seed}", old, body="")
    root.file(f"accelerator-verify-{alias}-{digest}", old)
    root.tree("driver", alias, digest, old)
    root.tree(f"retired-{seed}", alias, retired_seed * 64, old)


def test_a_relocated_root_keeps_only_the_current_versions_footprint(
    new_installation: NewInstallation,
    downloader: Path,
    tmp_path: Path,
    keys: Path,
    host_platform: str,
    launcher_bin: Path,
) -> None:
    installation = new_installation(launcher_source=launcher_bin)
    visualiser_digest = _publish_visualiser(
        installation.server, keys, host_platform
    )
    cache = tmp_path / "cache"
    cache.mkdir()
    cache.chmod(0o700)
    assert stat.S_IMODE(cache.stat().st_mode) == 0o700
    root = _Root(cache, time.time())
    root.file("claims/.since", _BEYOND_THE_CLAIM_WINDOW, body="")
    _seed_a_superseded_version(root, "0.1.0", "a", "e", host_platform)
    _seed_a_superseded_version(root, "0.2.0", "b", "f", host_platform)
    root.file(f".tmp-visualiser-{'c' * 64}-1-2", 2 * 60 * 60)
    c_trees = [
        name
        for artifact in ("browser", "driver")
        for name in root.tree(
            artifact,
            host_platform,
            _pinned_digest(artifact, host_platform),
            0,
        )
    ]

    with _release_server(installation.server) as (base_url, requests):
        env = {
            "ACCELERATOR_CACHE_DIR": str(cache),
            "ACCELERATOR_RELEASE_BASE_URL": base_url,
            "ACCELERATOR_TEST_RELEASE_PUBLIC_KEY": str(keys / "release.pub"),
        }
        result = _run_bootstrap(
            installation.root,
            installation.server,
            downloader,
            args=("visualiser",),
            extra_env=env,
        )
        pruned = _run_bootstrap(
            installation.root,
            installation.server,
            downloader,
            args=("cache", "prune"),
            extra_env=env,
        )

    assert result.returncode == 0, result.stdout + result.stderr
    assert _VISUALISER_MARKER in result.stdout, result.stdout + result.stderr
    assert pruned.returncode == 0, pruned.stdout + pruned.stderr
    asset = f"/accelerator-visualiser-{host_platform}"
    assert requests.count(asset) == 1, requests
    crate = _crate_version()
    shim = installation.root / f"bin/accelerator-verify-{host_platform}"
    shim_digest = hashlib.sha256(shim.read_bytes()).hexdigest()
    remaining = root.names() - {".accelerator-unverified.log"}
    claims = {
        name
        for name in remaining
        if name.startswith("claims/") and name != "claims/.since"
    }
    assert len(claims) == 1, claims
    assert re.fullmatch(
        rf"claims/{re.escape(crate)}\.[0-9a-f]{{16}}", next(iter(claims))
    ), claims
    assert remaining - claims == {
        f"visualiser-{crate}-{visualiser_digest}",
        f"visualiser-{crate}-{visualiser_digest}.minisig",
        f"accelerator-launcher-{_VERSION}-{host_platform}",
        f"accelerator-launcher-{_VERSION}-{host_platform}.minisig",
        f"accelerator-verify-{host_platform}-{shim_digest}",
        ".accelerator-prune.lock",
        "claims",
        "claims/.since",
        "trees",
        "trees/claims",
        *c_trees,
    }


@pytest.mark.parametrize(
    "base_url",
    [
        "https://github.com/atomicinnovation/accelerator/releases",
        "https://127.0.0.1:8123",
        "http://localhost:8123",
        "http://127.0.0.1.example",
    ],
)
def test_the_funnel_refuses_a_release_host_neither_invalid_nor_loopback(
    tmp_path: Path, base_url: str
) -> None:
    env = {
        "ACCELERATOR_BOOTSTRAP_DOWNLOADER": "downloader",
        "ACCELERATOR_RELEASE_BASE_URL": base_url,
    }

    with pytest.raises(AssertionError, match="release base URL"):
        assert_hermetic(env, tmp_path / "bin/accelerator")
