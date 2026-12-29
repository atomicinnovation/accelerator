import os

import pytest


@pytest.mark.gate_cases("malformed_input")
def test_malformed_input_meets_its_expected_verdict(gate_case, judge):
    judgement = judge(gate_case)

    assert judgement.baseline.allowed
    assert judgement.case.outcome is gate_case.expect


def test_an_unexpected_error_is_silent_unless_raising_is_asked_for(
    skill_project, gate
):
    with pytest.raises(ValueError, match="null"):
        os.path.realpath("/a\0b")
    skill_project.add_script("{root}/s/scripts/a.py")
    command = skill_project.substitute("python3 {root}/s/scripts/a.py x")
    baseline = gate.bash(command, cwd=skill_project.directory)
    with_nul_in_cwd = gate.bash(command, cwd=f"{skill_project.directory}/\0")

    raising = gate.run(with_nul_in_cwd)
    silenced = gate.consider(
        with_nul_in_cwd, environment={"SKILL_SCRIPT_GATE_RAISE": None}
    )

    assert gate.consider(baseline).allowed
    assert raising.returncode != 0
    assert "ValueError" in raising.stderr
    assert silenced.silent
