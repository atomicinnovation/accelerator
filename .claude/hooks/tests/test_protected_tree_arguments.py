import pytest


@pytest.mark.gate_cases("protected_tree_arguments")
def test_an_argument_meets_its_expected_verdict(gate_case, judge):
    judgement = judge(gate_case)

    assert judgement.baseline.allowed
    assert judgement.case.outcome is gate_case.expect
