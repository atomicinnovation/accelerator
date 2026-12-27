"""Regression: the locked DNS resolver is at least the zone-tolerant release.

hickory-resolver releases before the zone-tolerant one reject a macOS system
nameserver such as `fe80::1%en0`, and with it the whole system configuration,
so every host lookup fails. CI's runners have no such nameserver, so the
resolved release is what can be asserted on every machine.
"""

import tomllib
from pathlib import Path

import pytest
import semver

_CLI_LOCK = Path(__file__).resolve().parents[3] / "cli" / "Cargo.lock"
_DNS_RESOLVER = "hickory-resolver"
_ZONE_TOLERANT_RELEASE = semver.Version.parse("0.26.4")


def _rejects_zoned_nameservers(release: str) -> bool:
    return semver.Version.parse(release) < _ZONE_TOLERANT_RELEASE


def _rejecting_releases(releases: set[str]) -> list[str]:
    return sorted(
        filter(_rejects_zoned_nameservers, releases),
        key=semver.Version.parse,
    )


def _resolved_releases(lock_text: str) -> set[str]:
    return {
        package["version"]
        for package in tomllib.loads(lock_text)["package"]
        if package["name"] == _DNS_RESOLVER
    }


def test_the_locked_dns_resolver_is_at_least_the_zone_tolerant_release() -> (
    None
):
    releases = _resolved_releases(_CLI_LOCK.read_text())

    assert releases, f"{_DNS_RESOLVER} is no longer in cli/Cargo.lock"
    rejecting = _rejecting_releases(releases)
    assert not rejecting, (
        f"{_DNS_RESOLVER} {rejecting} rejects zoned link-local nameservers; "
        f"it must be at least {_ZONE_TOLERANT_RELEASE}"
    )


@pytest.mark.parametrize("release", ["0.26.3", "0.26.4-alpha.1"])
def test_an_earlier_release_rejects_zoned_nameservers(release: str) -> None:
    assert _rejects_zoned_nameservers(release)


@pytest.mark.parametrize(
    "release", ["0.26.4", "0.26.10", "0.27.0", "0.26.4+build.1"]
)
def test_a_later_release_reads_zoned_nameservers(release: str) -> None:
    assert not _rejects_zoned_nameservers(release)


def test_only_the_resolver_crate_is_read_from_the_lock() -> None:
    lock = """
[[package]]
name = "hickory-proto"
version = "0.26.4"

[[package]]
name = "hickory-resolver"
version = "0.26.3"
"""

    assert _resolved_releases(lock) == {"0.26.3"}


def test_every_copy_below_the_floor_is_reported_in_release_order() -> None:
    releases = {"0.26.3", "0.3.0", "0.26.10"}

    assert _rejecting_releases(releases) == ["0.3.0", "0.26.3"]
