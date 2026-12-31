import re

import pytest

from tasks.mac_vm.pins import Pin, PinsError, pinned, read_pins

EVERY_PIN = {"tart", "softnet", "python", "guest-agent", "runner", "macos"}


def test_everything_the_mac_or_a_vm_downloads_is_pinned():
    assert set(read_pins()) == EVERY_PIN


@pytest.mark.parametrize("name", sorted(EVERY_PIN))
def test_a_pin_names_one_version_and_one_sum(name):
    pin = pinned(name)

    assert pin.url.startswith("https://")
    assert re.fullmatch(r"[0-9a-f]{64}", pin.sha256)
    assert pin.version in pin.url.replace("%2B", "+")
    assert "latest" not in pin.url


def test_the_two_programs_of_the_plan_have_the_sums_of_the_plan():
    assert pinned("tart") == Pin(
        name="tart",
        version="2.43.0",
        url="https://github.com/openai/tart/releases/download/2.43.0/tart.tar.gz",
        sha256=(
            "5816bc7d7c292bea1255a0f6a394d3765b07fe776ed899cf8e8de4459a2c1411"
        ),
        published_in=(
            "https://github.com/openai/tart/releases/download/2.43.0/"
            "tart_2.43.0_checksums.txt"
        ),
    )
    assert pinned("softnet").sha256 == (
        "8469759f9cdfaaba52a150b629877985129308461702bc074c3ad7727837db82"
    )


def test_an_unknown_name_is_refused():
    with pytest.raises(PinsError, match="nothing is pinned as 'homebrew'"):
        pinned("homebrew")
