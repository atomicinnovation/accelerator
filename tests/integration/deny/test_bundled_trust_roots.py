"""Regression: every HTTP client in cli/ trusts only the bundled roots.

From 0.13 reqwest links rustls-platform-verifier whatever its features, so the
host certificate store's crates are in the launcher's graph and the feature
graph test can no longer keep them out. What keeps a reqwest client off the
host store is building it with `tls_certs_only` over webpki-root-certs' roots;
this scan fails any production client builder that does not.

octocrab builds its own connector, which reads the host store unless its
`rustls-webpki-tokio` feature selects the bundled webpki roots. Reading the
macOS store goes through the trust-settings daemon, which times out under the
test suite's process-per-test load and leaves the client unbuildable.

reqwest's roots come from webpki-root-certs and octocrab's from webpki-roots.
The two crates publish the same Mozilla bundle in lockstep, so differing
versions mean one client was left trusting an older bundle.
"""

import re
import subprocess
import tomllib
from pathlib import Path

from tests.support.tools import require

_CLI = Path(__file__).resolve().parents[3] / "cli"
# The shared crate hands out a builder without roots: naming the roots is left
# to each caller, and the scan holds every caller to it.
_SHARED_BUILDER = _CLI / "http-client/src"
_BUILDER = re.compile(r"\b(Client::builder|ClientBuilder::new)\(\)")
_TRUST = re.compile(r"\A\s*\.tls_certs_only\(")
_OCTOCRAB_BUNDLED_ROOTS = 'octocrab feature "rustls-webpki-tokio"'


def _production_sources() -> list[Path]:
    return [
        path
        for path in _CLI.glob("*/src/**/*.rs")
        if "target" not in path.parts
        and not path.is_relative_to(_SHARED_BUILDER)
    ]


def _builders_without_bundled_roots(source: str) -> list[int]:
    lines = source.splitlines()
    return [
        number
        for number, line in enumerate(lines, 1)
        if _BUILDER.search(line)
        and not (number < len(lines) and _TRUST.match(lines[number]))
    ]


def test_every_production_client_trusts_only_the_bundled_roots() -> None:
    unconfined = [
        f"{path.relative_to(_CLI)}:{line}"
        for path in _production_sources()
        for line in _builders_without_bundled_roots(path.read_text())
    ]
    assert not unconfined, (
        "reqwest clients built without `.tls_certs_only(bundled roots)` as "
        f"the first builder call trust the host store: {unconfined}"
    )


def test_the_scan_finds_the_clients_it_guards() -> None:
    building = {
        str(path.relative_to(_CLI))
        for path in _production_sources()
        if _BUILDER.search(path.read_text())
    }

    assert building == {
        "jira-client/src/transport.rs",
        "launcher/src/launch/outbound/resolve/fetcher.rs",
        "linear-client/src/transport.rs",
        "linear-client/src/upload.rs",
        "research-adapters/src/page_transport.rs",
        "research-adapters/src/transport.rs",
        "shortcut-client/src/transport.rs",
    }


def test_the_scan_leaves_out_only_the_shared_builder() -> None:
    left_out = {
        path
        for path in _CLI.glob("*/src/**/*.rs")
        if "target" not in path.parts
    } - set(_production_sources())

    assert left_out == set((_CLI / "http-client/src").rglob("*.rs"))


def test_the_scan_catches_a_client_without_the_bundled_roots() -> None:
    source = "let client = Client::builder()\n    .timeout(limit)\n"

    assert _builders_without_bundled_roots(source) == [1]


def test_the_scan_catches_a_client_builder_without_the_bundled_roots() -> None:
    source = "let client = ClientBuilder::new()\n    .timeout(limit)\n"

    assert _builders_without_bundled_roots(source) == [1]


def test_the_github_client_trusts_only_the_bundled_roots() -> None:
    require("cargo")
    result = subprocess.run(
        ["cargo", "tree", "-e", "features", "-p", "github", "-i", "octocrab"],
        cwd=_CLI,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert _OCTOCRAB_BUNDLED_ROOTS in result.stdout, (
        "octocrab builds its connector over the host certificate store"
    )


_BUNDLED_ROOT_CRATES = ("webpki-root-certs", "webpki-roots")


def _bundled_root_versions(lock_text: str) -> dict[str, set[str]]:
    return {
        crate: {
            package["version"]
            for package in tomllib.loads(lock_text)["package"]
            if package["name"] == crate
        }
        for crate in _BUNDLED_ROOT_CRATES
    }


def _bundles_disagree(versions: dict[str, set[str]]) -> bool:
    return len(set().union(*versions.values())) != 1


def test_every_client_trusts_the_same_root_bundle() -> None:
    versions = _bundled_root_versions((_CLI / "Cargo.lock").read_text())

    assert all(versions.values()), f"a bundled root crate is gone: {versions}"
    assert not _bundles_disagree(versions), (
        f"bump webpki-root-certs and webpki-roots together: {versions}"
    )


def test_the_bundle_check_catches_crates_left_at_different_versions() -> None:
    lock = """
[[package]]
name = "webpki-root-certs"
version = "1.0.12"

[[package]]
name = "webpki-roots"
version = "1.0.11"
"""

    assert _bundles_disagree(_bundled_root_versions(lock))
