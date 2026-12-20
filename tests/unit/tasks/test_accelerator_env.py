from tasks.test import helpers
from tasks.test.helpers import accelerator_env


def test_the_overlay_hands_over_overridden_binaries_without_claiming(
    overlay_binaries_stubbed, mocker
):
    claims = mocker.spy(helpers, "claim_or_exit")

    overlay = accelerator_env(corpus_bin=True)

    assert overlay.items() >= overlay_binaries_stubbed.items()
    claims.assert_not_called()
