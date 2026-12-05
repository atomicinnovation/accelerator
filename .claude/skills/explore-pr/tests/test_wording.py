import pytest


def test_content_words_ignore_case_code_spans_emphasis_plurals_and_stop_words(
    script,
):
    wording = script("wording")

    assert wording.content_words("The `serving` slot is held.") == {
        "serving",
        "slot",
        "held",
    }
    assert wording.content_words("*Slots* are HELD") == {"slot", "held"}


def test_overlap_is_the_share_of_the_shorter_text_s_words_the_longer_shares(
    script,
):
    wording = script("wording")

    assert wording.overlap(
        "serving slot held", "serving slot held through backoff retry"
    ) == pytest.approx(1)
    assert wording.overlap(
        "serving slot held backoff", "serving slot released early"
    ) == pytest.approx(0.5)


def test_likeness_is_shared_words_over_all_words(script):
    wording = script("wording")

    assert wording.likeness(
        "serving slot held backoff", "serving slot released early"
    ) == pytest.approx(2 / 6)


def test_a_text_with_no_content_words_is_like_nothing(script):
    wording = script("wording")

    assert wording.overlap("the and of", "the and of") == 0
    assert wording.likeness(None, "serving slot") == 0
