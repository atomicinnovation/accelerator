import pytest


@pytest.mark.gate_cases("plain_command")
def test_a_plain_command_meets_its_expected_verdict(gate_case, judge):
    judgement = judge(gate_case)

    assert judgement.baseline.allowed
    assert judgement.case.outcome is gate_case.expect
