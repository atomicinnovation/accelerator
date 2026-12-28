import pytest

from tests.integration.support.lock_seam import (
    AfterFailedAttempt,
    AttemptsAfter,
    BeforeObservation,
    ClaimFor,
    EmptyClaim,
    MakeUnclaimed,
    Release,
    Rule,
    Scenario,
)


def _a_scenario_of_every_kind() -> Scenario:
    claimed = Rule(ClaimFor(4242), AfterFailedAttempt(2))
    return Scenario(
        [
            claimed,
            Rule(MakeUnclaimed(), BeforeObservation(3)),
            Rule(EmptyClaim(), AttemptsAfter(claimed, 4), must_fire=False),
            Rule(Release(), AfterFailedAttempt(9)),
        ]
    )


def test_a_scenario_survives_its_encoding() -> None:
    scenario = _a_scenario_of_every_kind()
    assert Scenario.decode(scenario.encode()).rules == scenario.rules


def test_decoding_refuses_an_unknown_action() -> None:
    encoded = _a_scenario_of_every_kind().encode()
    encoded[1]["action"] = {"truncate": True}
    with pytest.raises(ValueError, match="truncate"):
        Scenario.decode(encoded)


def test_decoding_refuses_an_unknown_trigger() -> None:
    encoded = _a_scenario_of_every_kind().encode()
    encoded[1]["at"] = {"after_seconds": 3}
    with pytest.raises(ValueError, match="after_seconds"):
        Scenario.decode(encoded)


def test_a_rule_outside_the_scenario_has_no_number() -> None:
    scenario = _a_scenario_of_every_kind()
    stranger = Rule(Release(), AfterFailedAttempt(1))
    with pytest.raises(ValueError, match="not a rule of this scenario"):
        scenario.number_of(stranger)
