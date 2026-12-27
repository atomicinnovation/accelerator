"""Regression: the DNS resolver can read a zoned link-local nameserver.

hickory-resolver releases before 0.26.4 reject a macOS system nameserver
such as `fe80::1%en0`, and with it the whole system configuration, so every
host lookup fails. CI's runners have no such nameserver, so the resolved
release is what can be asserted on every machine.
"""

_ZONE_TOLERANT_RELEASE = "0.26.4"


def _release_key(release: str) -> tuple[tuple[int, ...], bool]:
    version = release.partition("+")[0]
    numbers, pre_release_marker, _ = version.partition("-")
    is_final = not pre_release_marker
    return tuple(int(part) for part in numbers.split(".")), is_final


def _rejects_zoned_nameservers(release: str) -> bool:
    return _release_key(release) < _release_key(_ZONE_TOLERANT_RELEASE)


def test_an_earlier_release_rejects_zoned_nameservers() -> None:
    for release in ("0.26.3", "0.26.4-alpha.1"):
        assert _rejects_zoned_nameservers(release), release


def test_later_releases_read_zoned_nameservers() -> None:
    for release in ("0.26.4", "0.26.10", "0.27.0", "0.26.4+build.1"):
        assert not _rejects_zoned_nameservers(release), release
