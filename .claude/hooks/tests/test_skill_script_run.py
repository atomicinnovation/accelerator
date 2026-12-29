import pytest


@pytest.mark.gate_cases("skill_script_run")
def test_a_skill_script_run_meets_its_expected_verdict(gate_case, judge):
    judgement = judge(gate_case)

    assert judgement.baseline.allowed
    assert judgement.case.outcome is gate_case.expect


def test_the_allow_reason_names_the_skill_script(skill_project, gate):
    script = skill_project.add_script("{root}/s/scripts/a.py")

    verdict = gate.consider(
        gate.bash(f"python3 {script}", cwd=skill_project.directory)
    )

    assert str(script) in verdict.reason
