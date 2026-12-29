import pytest


@pytest.mark.gate_cases("malformed_input")
def test_malformed_input_meets_its_expected_verdict(gate_case, judge):
    judgement = judge(gate_case)

    assert judgement.baseline.allowed
    assert judgement.case.outcome is gate_case.expect
