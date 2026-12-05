import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import time
import tomllib
from collections.abc import Iterable, Mapping
from pathlib import Path

from invoke import Context, Exit, task

from tasks.shared.dev_builds import DEV_BUILDS, cargo_build_command
from tasks.shared.errors import InvalidVersionError
from tasks.shared.files import atomic_write_text
from tasks.shared.limits import raise_descriptor_limit
from tasks.shared.paths import (
    ATTRIBUTION_ARTEFACT,
    ATTRIBUTION_ARTEFACT_STAGED,
    CARGO_TOML,
    CLI_DIR,
    CLI_TARGET_DIR,
    CLI_WORKSPACE_CARGO_TOML,
    DEBUG_ARCHIVE_DIRS,
    DISPATCHED_SUBBINARIES,
    FRONTEND,
    FRONTEND_BUILD_STAMP,
    PLUGIN_JSON,
    RELEASE_STAGING,
    REPO_ROOT,
    VENDOR_SHIM_MARKER,
    cli_binary_path,
    cli_member_manifests,
    debug_archive_path,
    load_toml,
    subbinary_asset_path,
    vendored_shim_path,
)
from tasks.shared.targets import TARGETS

_CLI_RELEASE_BINARIES = (
    "accelerator",
    "accelerator-verify",
    "accelerator-vcs",
    "accelerator-work",
    "accelerator-corpus",
    "accelerator-collaboration",
    "accelerator-migrate",
    "accelerator-design",
    "accelerator-linear",
    "accelerator-jira",
    "accelerator-research",
    "accelerator-shortcut",
)

# The linked/stubbed pair whose size delta proves the VCS dependency trees are
# actually linked. Deliberately NOT in _CLI_RELEASE_BINARIES: that constant
# means "binaries we ship" and drives staging into dist/release/, the tree the
# signed manifest is assembled from and whose `accelerator-*` members are
# provenance-attested. Nothing would be published today, but two unshipped
# diagnostic binaries that print absolute repository paths would sit in the
# release staging directory on every release run, one glob change away from
# being product. The names avoid the `accelerator-` prefix for the same reason.
_CLI_FIXTURE_BINARIES = (
    "vcs-adapters-fixture",
    "vcs-adapters-fixture-stub",
)

# Catches dead-code elimination letting the musl and size checks pass while
# linking almost none of gix/jj-lib. The ratio has wide margin and is asserted
# everywhere; the absolute floor is musl-only, because a stripped darwin delta
# clears it by ~9% and a 9%-margin heuristic does not belong on the release
# path.
_FIXTURE_SIZE_RATIO_FLOOR = 3.0
_FIXTURE_SIZE_DELTA_FLOOR = 1_500_000


class VersionCoherenceError(Exception): ...


_CLI_WORKSPACE_CARGO_TOML_RELATIVE = CLI_WORKSPACE_CARGO_TOML.relative_to(
    REPO_ROOT
)
_PLUGIN_JSON_RELATIVE = PLUGIN_JSON.relative_to(REPO_ROOT)

_MACHO_MAGIC = frozenset(
    [
        b"\xcf\xfa\xed\xfe",
        b"\xce\xfa\xed\xfe",
        b"\xca\xfe\xba\xbe",
    ]
)
_ELF_MAGIC = b"\x7fELF"


def _read_plugin_json_version(root: Path) -> str:
    data = json.loads((root / _PLUGIN_JSON_RELATIVE).read_text())
    return data["version"]


def _read_workspace_version(root: Path) -> str:
    data = load_toml(root / _CLI_WORKSPACE_CARGO_TOML_RELATIVE)
    try:
        return data["workspace"]["package"]["version"]
    except KeyError as exc:
        raise VersionCoherenceError(
            f"{_CLI_WORKSPACE_CARGO_TOML_RELATIVE.as_posix()}: "
            "missing [workspace.package].version"
        ) from exc


def _pinned_member_versions(root: Path) -> dict[str, str]:
    """Map each member that pins its own [package].version to that literal.

    A member that inherits (version.workspace = true) parses as a table, not a
    string, so it contributes no entry and can never be a mismatch; only a
    member that opts out of inheritance and hardcodes a version string is named.
    """
    manifest = root / _CLI_WORKSPACE_CARGO_TOML_RELATIVE
    try:
        members = cli_member_manifests(manifest)
    except KeyError as exc:
        raise VersionCoherenceError(
            f"{_CLI_WORKSPACE_CARGO_TOML_RELATIVE.as_posix()}: "
            "missing [workspace].members"
        ) from exc
    pinned = {}
    for member in members:
        try:
            data = load_toml(member)
        except FileNotFoundError as exc:
            raise VersionCoherenceError(
                f"{member.relative_to(root).as_posix()}: listed in "
                "[workspace].members but the manifest is absent"
            ) from exc
        version = data.get("package", {}).get("version")
        if isinstance(version, str):
            pinned[member.relative_to(root).as_posix()] = version
    return pinned


def _assert_magic_bytes(path: Path, triple: str) -> None:
    magic = path.read_bytes()[:4]
    if "darwin" in triple:
        if magic not in _MACHO_MAGIC:
            raise RuntimeError(
                f"unexpected magic bytes for darwin binary "
                f"{path.name}: {magic!r}"
            )
    elif magic != _ELF_MAGIC:
        raise RuntimeError(
            f"unexpected magic bytes for linux binary {path.name}: {magic!r}"
        )


def _is_statically_linked(file_output: str) -> bool:
    """Whether `file`'s output describes a fully-static ELF.

    Accepts the plain-static, static-PIE, and no-interpreter phrasings that
    `file` emits for a musl static binary; a dynamically-linked ELF names its
    interpreter and is rejected.
    """
    return (
        "statically linked" in file_output
        or "static-pie linked" in file_output
        or "not a dynamic executable" in file_output
    )


def _assert_static_elf(path: Path) -> None:
    """Fail closed unless `path` is a fully-static ELF (no interpreter/NEEDED).

    Uses `file`, which reads foreign-arch ELF headers without executing them, so
    all four cross-compiled musl binaries can be checked on the single host
    runner. Raises rather than skipping if `file` is unavailable, so a broken
    cross-compile can never slip through by silently disabling the check.
    """
    reader = shutil.which("file")
    if reader is None:
        raise RuntimeError(
            f"cannot assert static linking for {path.name}: `file` not on PATH"
        )
    result = subprocess.run(
        [reader, "-b", str(path)],
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"`file` failed for {path.name}: {result.stderr.strip()}"
        )
    if not _is_statically_linked(result.stdout):
        raise RuntimeError(
            f"{path.name} is not statically linked: {result.stdout.strip()}"
        )


def assert_fixture_size_floor(
    linked: int,
    stubbed: int,
    *,
    triple: str,
) -> None:
    """Fail unless the linked artefact is enough larger than the stubbed one.

    Pure comparison over sizes so the thresholds are unit-testable without a
    real cross-compile — the only path that otherwise exercises them is the
    release pipeline.
    """
    if stubbed <= 0:
        raise RuntimeError(
            f"stubbed fixture for {triple} has size {stubbed}; cannot compare"
        )
    ratio = linked / stubbed
    delta = linked - stubbed
    if ratio < _FIXTURE_SIZE_RATIO_FLOOR:
        raise RuntimeError(
            f"the VCS reference artefact for {triple} is only {ratio:.2f}x the "
            f"stubbed build ({linked} vs {stubbed} bytes), below the "
            f"{_FIXTURE_SIZE_RATIO_FLOOR}x floor — the gix/jj-lib trees are "
            "probably not linked. Re-measure, then adjust the floor in "
            "tasks/build.py only if the drop is understood."
        )
    if "musl" in triple and delta < _FIXTURE_SIZE_DELTA_FLOOR:
        raise RuntimeError(
            f"the VCS reference artefact for {triple} is only {delta} bytes "
            f"larger than the stubbed build, below the "
            f"{_FIXTURE_SIZE_DELTA_FLOOR}-byte floor (decimal) — see above."
        )


def _assert_fixture_pair(directory: Path, triple: str) -> None:
    """Assert both fixture binaries exist, are sound, and differ enough."""
    linked, stubbed = (directory / name for name in _CLI_FIXTURE_BINARIES)
    for path in (linked, stubbed):
        if not path.is_file():
            raise RuntimeError(f"fixture binary not built: {path}")
        _assert_magic_bytes(path, triple)
        if "musl" in triple:
            _assert_static_elf(path)
    assert_fixture_size_floor(
        linked.stat().st_size, stubbed.stat().st_size, triple=triple
    )


def validate_version_coherence(
    expected_version: str,
    repo_root: Path | None = None,
    *,
    manifest_path: Path | None = None,
) -> None:
    if not expected_version:
        raise InvalidVersionError("expected_version must not be empty")
    root = repo_root or REPO_ROOT
    found = {
        "plugin.json": _read_plugin_json_version(root),
        _CLI_WORKSPACE_CARGO_TOML_RELATIVE.as_posix(): _read_workspace_version(
            root
        ),
        **_pinned_member_versions(root),
    }
    if manifest_path is not None:
        found["manifest.json"] = json.loads(manifest_path.read_text())[
            "version"
        ]
    mismatches = {k: v for k, v in found.items() if v != expected_version}
    if mismatches:
        raise VersionCoherenceError(
            f"expected {expected_version!r}, found mismatches: {mismatches}"
        )


@task
def frontend(context: Context) -> None:
    """Build the visualiser frontend (Vite production build into dist/).

    The stamp mise judges the build by is written only once the build has
    succeeded, but dated to when it started, so a source saved mid-build is
    newer than the stamp and the next run rebuilds.
    """
    started = time.time()
    FRONTEND_BUILD_STAMP.unlink(missing_ok=True)
    context.run(f"npm --prefix {FRONTEND} run build")
    FRONTEND_BUILD_STAMP.parent.mkdir(parents=True, exist_ok=True)
    FRONTEND_BUILD_STAMP.touch()
    os.utime(FRONTEND_BUILD_STAMP, (started, started))


@task
def frontend_stub(context: Context) -> None:
    """Write a placeholder frontend/dist/index.html if absent (lint-only stub).

    Satisfies the embed-dist build.rs existence check for lint-only compiles
    (cargo clippy) without a full Vite build. Never clobbers a real build; a
    real `build.frontend` overwrites it. A zero-byte file is treated as absent
    so a torn prior write self-heals rather than being embedded.
    """
    index = FRONTEND / "dist" / "index.html"
    if index.is_file() and index.stat().st_size > 0:
        return
    index.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(
        index, "<!-- accelerator lint stub — not a real build -->\n"
    )


@task
def server_dev(context: Context) -> None:
    """Build the visualiser server binary with the dev-frontend feature.

    Serves the frontend from the filesystem at runtime; used for local
    development and E2E tests. Not for release.
    """
    context.run(
        f"cargo build --manifest-path {CARGO_TOML} "
        f"--no-default-features --features dev-frontend"
    )


@task(help={"group": f"one of: {', '.join(DEV_BUILDS)}"})
def cli_dev(context: Context, group: str = "launcher") -> None:
    """Build one named group of debug cli binaries into cli/target/debug/.

    Each group is one cargo invocation, so its members compile in a single
    parallel pass rather than queueing on the target lock. Declared as a mise
    build dependency of the test tasks so build ordering lives in the task
    graph, not in ad-hoc cargo calls inside the tests.
    """
    binaries = DEV_BUILDS.get(group)
    if binaries is None:
        raise Exit(
            f"unknown dev build {group!r}; known: {', '.join(DEV_BUILDS)}",
            code=1,
        )
    context.run(cargo_build_command(binaries))


@task
def server_release(context: Context) -> None:
    """Build the visualiser server binary for release.

    Uses the default embed-dist feature, which bakes the frontend assets
    into the binary at compile time for a self-contained release artifact.
    """
    context.run(f"cargo build --manifest-path {CARGO_TOML} --release")


def _assert_no_e2e_insecure(src: Path) -> None:
    """Fail staging if a release artifact carries the insecure-bypass symbol.

    ``ACCELERATOR_VISUALISER_E2E_INSECURE`` gates the non-loopback bind + the
    relaxed Host guard and is compiled only into the ``dev-frontend`` (test)
    binary, never a default (``embed-dist``) release. Match the full symbol, not
    the ``ACCELERATOR_VISUALISER_`` prefix — the release binary legitimately
    embeds other ``ACCELERATOR_VISUALISER_*`` literals (idle_timeout/editor).
    """
    marker = b"ACCELERATOR_VISUALISER_E2E_INSECURE"
    if marker in src.read_bytes():
        raise RuntimeError(
            f"{src}: release artifact contains {marker.decode()} — it must be "
            "built with default (embed-dist) features only, never dev-frontend"
        )


def _assert_no_test_loopback(src: Path) -> None:
    """Fail staging if a release artifact carries a `test-loopback` marker.

    The test-only `test-loopback` feature lets a binary trust a loopback
    mock: an API URL for the tracker and research CLIs, a test-signed release
    for the launcher. Under it each binary reads a ``*_TEST_LOOPBACK_MARKER``
    string at start-up, so the bytes survive stripping and LTO and their
    presence proves the feature leaked into a release. Without the feature
    this is a no-op, so a seamed binary is covered once it joins
    ``_CLI_RELEASE_BINARIES``.
    """
    marker = b"TEST_LOOPBACK_MARKER"
    if marker in src.read_bytes():
        raise RuntimeError(
            f"{src}: release artifact contains a {marker.decode()} — the "
            "test-loopback feature must never be built into a release binary"
        )


@task
def server_cross_compile(context: Context) -> None:
    """Cross-compile the visualiser server for all four release targets.

    Produces stripped default (embed-dist) binaries staged to
    dist/release/accelerator-visualiser-{platform} (the single published binary
    the manifest flow signs and the launcher fetches), after asserting the
    artifact carries no dev-frontend insecure-bypass symbol.
    """
    raise_descriptor_limit()
    RELEASE_STAGING.mkdir(parents=True, exist_ok=True)
    for triple, platform in TARGETS:
        context.run(
            f"cargo zigbuild --release --target {triple} "
            f"--manifest-path {CARGO_TOML}",
            pty=True,
        )
        src = CLI_TARGET_DIR / triple / "release" / "accelerator-visualiser"
        _assert_magic_bytes(src, triple)
        _assert_no_e2e_insecure(src)
        shutil.copy2(src, subbinary_asset_path("visualiser", platform))


@task
def cli_fixture_size_check(context: Context) -> None:
    """Assert the host-native VCS reference artefact links its dependency trees.

    The same ratio floor the cross-compile applies, on the PR path. Without it a
    contributor who deletes a result print — letting the linker drop gix/jj-lib
    again — sees green everywhere they look, and the guard first fires during a
    release.
    """
    context.run(
        "cargo build --release "
        f"--manifest-path {CLI_WORKSPACE_CARGO_TOML} "
        + " ".join(f"--bin {name}" for name in _CLI_FIXTURE_BINARIES),
        pty=True,
    )
    directory = CLI_DIR / "target" / "release"
    linked, stubbed = (directory / name for name in _CLI_FIXTURE_BINARIES)
    for path in (linked, stubbed):
        if not path.is_file():
            raise RuntimeError(f"fixture binary not built: {path}")
    linked_size = linked.stat().st_size
    stubbed_size = stubbed.stat().st_size
    # Host-native, so the ratio only — the absolute floor is calibrated on the
    # musl-static artefact the release pipeline ships.
    assert_fixture_size_floor(linked_size, stubbed_size, triple="host")
    print(
        f"vcs reference artefact: linked {linked_size} B, "
        f"stubbed {stubbed_size} B, "
        f"ratio {linked_size / stubbed_size:.2f}x"
    )


@task
def cli_cross_compile(context: Context) -> None:
    """Cross-compile the cli launcher + verify shim for all four targets.

    Stages each `accelerator-{platform}` and `accelerator-verify-{platform}`
    into dist/release/ after magic-byte and (musl) static-linking assertions.
    """
    raise_descriptor_limit()
    RELEASE_STAGING.mkdir(parents=True, exist_ok=True)
    for triple, platform in TARGETS:
        context.run(
            f"cargo zigbuild --release --target {triple} "
            f"--manifest-path {CLI_WORKSPACE_CARGO_TOML}",
            pty=True,
        )
        for name in _CLI_RELEASE_BINARIES:
            src = CLI_DIR / "target" / triple / "release" / name
            _assert_magic_bytes(src, triple)
            _assert_no_test_loopback(src)
            if "musl" in triple:
                _assert_static_elf(src)
            shutil.copy2(src, cli_binary_path(name, platform))

        # Asserted in place under cli/target/, never copied into dist/release/:
        # these are diagnostics, not product.
        _assert_fixture_pair(CLI_DIR / "target" / triple / "release", triple)


def _minisign_verify_pin(cargo_toml_text: str) -> str:
    for line in cargo_toml_text.splitlines():
        if line.strip().startswith("minisign-verify"):
            return line.strip()
    raise RuntimeError("minisign-verify pin not found in cli/Cargo.toml")


def _cargo_lock_package_block(
    lock_text: str, name: str, *, drop_version: bool = False
) -> str:
    for block in lock_text.split("[[package]]"):
        if f'name = "{name}"' in block:
            lines = block.strip().splitlines()
            if drop_version:
                lines = [
                    line
                    for line in lines
                    if not line.strip().startswith("version = ")
                ]
            return "\n".join(lines)
    raise RuntimeError(f"package {name!r} not found in cli/Cargo.lock")


def _dev_only_dependency_names(manifest_path: Path) -> set[str]:
    """Names declared under `[dev-dependencies]` but not `[dependencies]`.

    Dev-dependencies compile only into the crate's own tests, never into the
    release shim binary, so they are not shim build inputs. A name that is
    also a normal dependency is a real build input and stays counted.
    """
    manifest = tomllib.loads(manifest_path.read_text())
    dev = set(manifest.get("dev-dependencies", {}))
    normal = set(manifest.get("dependencies", {}))
    return dev - normal


_NON_BUILD_TABLES = (
    "[dev-dependencies]",
    "[dev-dependencies.",
    "[package.metadata.",
)


def _strip_non_build_tables(text: str) -> str:
    """Return `text` without its `[dev-dependencies]` and metadata tables.

    Mirrors the tests exclusion: neither table builds into the shim, so a
    change to one must not perturb the drift marker. Each table goes with one
    blank separator, so removing a table inserted with a separator reproduces
    the pre-table bytes exactly.
    """
    lines = text.splitlines(keepends=True)
    kept: list[str] = []
    index = 0
    while index < len(lines):
        header = lines[index].lstrip()
        if header.startswith(_NON_BUILD_TABLES):
            separated = bool(kept) and kept[-1].strip() == ""
            if separated:
                kept.pop()
            index += 1
            while index < len(lines) and not lines[index].lstrip().startswith(
                "["
            ):
                index += 1
            if separated and index < len(lines):
                kept.append("\n")
            continue
        kept.append(lines[index])
        index += 1
    return "".join(kept)


def _strip_lock_dependencies(block: str, names: set[str]) -> str:
    """Drop `dependencies = [...]` entries in `block` naming `names`.

    A Cargo.lock package block merges every dependency kind into one list, so
    a dev-only dependency surfaces here as a plain entry; removing it keeps the
    hashed block stable across dev-dependency changes.
    """
    kept: list[str] = []
    for line in block.splitlines():
        entry = line.strip()
        if entry.startswith('"') and entry.rstrip(",").endswith('"'):
            dep = entry.rstrip(",").strip('"').split(" ", 1)[0]
            if dep in names:
                continue
        kept.append(line)
    return "\n".join(kept)


def vendor_shim_marker_digest(root: Path = REPO_ROOT) -> str:
    """SHA-256 over the verify shim's build inputs.

    Covers `cli/verify` source (excluding the crate's own tests, its
    `[dev-dependencies]` and its `[package.metadata.*]` tables, none of which
    builds into the shim) plus the
    `minisign-verify` pin and its resolved lockfile closure, so a dependency
    bump that never touches `cli/verify/**` still trips the drift guard. The
    `accelerator-verify` lock block's own version line and its dev-only
    dependency entries are dropped so a routine release version bump or a
    test-only dev-dependency change is not drift.
    """
    hasher = hashlib.sha256()
    verify_dir = root / "cli" / "verify"
    tests_dir = verify_dir / "tests"
    manifest_path = verify_dir / "Cargo.toml"
    dev_only = _dev_only_dependency_names(manifest_path)
    for path in sorted(p for p in verify_dir.rglob("*") if p.is_file()):
        if tests_dir in path.parents:
            continue
        hasher.update(path.relative_to(verify_dir).as_posix().encode())
        hasher.update(b"\0")
        if path == manifest_path:
            hasher.update(_strip_non_build_tables(path.read_text()).encode())
        else:
            hasher.update(path.read_bytes())
        hasher.update(b"\0")
    cargo_toml = (root / "cli" / "Cargo.toml").read_text()
    hasher.update(_minisign_verify_pin(cargo_toml).encode())
    hasher.update(b"\0")
    lock_text = (root / "cli" / "Cargo.lock").read_text()
    hasher.update(
        _strip_lock_dependencies(
            _cargo_lock_package_block(
                lock_text, "accelerator-verify", drop_version=True
            ),
            dev_only,
        ).encode()
    )
    hasher.update(b"\0")
    hasher.update(
        _cargo_lock_package_block(lock_text, "minisign-verify").encode()
    )
    return hasher.hexdigest()


def assert_staged_launchers_built_from(version: str, *, commit: str) -> None:
    """Confirm each staged launcher embeds the release version and commit.

    The launcher bakes `CARGO_PKG_VERSION` in as the manifest anti-rollback
    check, so a stale cross-compile would later reject its own manifest. The
    commit shows the launcher's build script last ran at the HEAD current at
    this check, so a cross-compile left over from an earlier commit is
    refused too. The three foreign-arch launchers cannot be executed on the
    host runner, so both strings are grepped out of the binary bytes rather
    than read via `version`.
    """
    for _triple, platform in TARGETS:
        binary = cli_binary_path("accelerator", platform)
        contents = binary.read_bytes()
        if version.encode() not in contents:
            raise RuntimeError(
                f"staged launcher {binary.name} does not embed the release "
                f"version {version}"
            )
        if commit.encode() not in contents:
            raise RuntimeError(
                f"staged launcher {binary.name} does not embed the commit "
                f"{commit}; the launcher's build script stamps it only in a "
                "release-profile build without VERGEN_IDEMPOTENT"
            )


@task
def vendor_verify_shims(context: Context) -> None:
    """Copy the cross-compiled verify shims into the committed bin/ tree.

    The shims are the bootstrap's root of trust; they ship inside the plugin
    package (a different lifecycle from the uploaded, gitignored binaries) and
    are refreshed on demand, never in the release hot path. Records a marker
    over the shims' build inputs so the drift guard can flag a stale vendor.
    """
    for _triple, platform in TARGETS:
        source = cli_binary_path("accelerator-verify", platform)
        destination = vendored_shim_path(platform)
        shutil.copy2(source, destination)
        destination.chmod(0o755)
    atomic_write_text(VENDOR_SHIM_MARKER, vendor_shim_marker_digest() + "\n")


def _debug_archive_targets(
    dirs: Mapping[str, Path] = DEBUG_ARCHIVE_DIRS,
    tokens: Iterable[str] = DISPATCHED_SUBBINARIES,
    staging_dir: Path = RELEASE_STAGING,
) -> list[tuple[Path, Path]]:
    """Each (staged binary, archive path) pair the debug archives cover."""
    unknown = sorted(set(dirs) - set(tokens))
    if unknown:
        raise RuntimeError(
            f"debug-archive registry names undispatched token(s): {unknown} — "
            "nothing cross-compiles them, so the archive source would be absent"
        )
    stray = sorted(str(d) for d in dirs.values() if d.name != "bin")
    if stray:
        raise RuntimeError(
            f"debug-archive directories must be `bin/` trees: {stray} — "
            "`.gitignore`'s archive rule is `**/bin/*.debug.tar.gz`, so an "
            "archive written elsewhere would be committed by `git add .`"
        )
    return [
        (
            subbinary_asset_path(token, platform, staging_dir),
            debug_archive_path(token, platform, directory),
        )
        for token, directory in dirs.items()
        for _triple, platform in TARGETS
    ]


def _write_debug_archives(targets: list[tuple[Path, Path]]) -> None:
    for binary, archive in targets:
        archive.parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(binary, arcname=binary.name)


@task
def create_debug_archives(context: Context) -> None:
    """Archive each cross-compiled sub-binary that ships symbolication data.

    Archives the shared dist/release binary into the sub-binary's committed
    tree, where the provenance glob covers it.
    """
    _write_debug_archives(_debug_archive_targets())


@task
def stage_notices(context: Context) -> None:
    """Copy the committed third-party notices artefact into dist/release/."""
    RELEASE_STAGING.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ATTRIBUTION_ARTEFACT, ATTRIBUTION_ARTEFACT_STAGED)
