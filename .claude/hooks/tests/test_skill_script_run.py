import pytest


@pytest.mark.gate_cases("skill_script_run")
def test_a_skill_script_run_meets_its_expected_verdict(gate_case, judge):
    judgement = judge(gate_case)

    assert judgement.baseline.allowed
    assert judgement.case.outcome is gate_case.expect


@pytest.mark.parametrize(
    ("run", "path", "executable"),
    [
        ("python3 {script}", "{root}/s/scripts/a.py", False),
        ("node {script}", "{root}/s/scripts/a.js", False),
        ("{script}", "{root}/s/bin/a", True),
    ],
    ids=["python3", "node", "direct"],
)
def test_the_allow_reason_names_the_skill_script(
    skill_project, gate, run, path, executable
):
    script = skill_project.add_script(path, executable=executable)

    verdict = gate.consider(
        gate.bash(run.format(script=script), cwd=skill_project.directory)
    )

    assert str(script) in verdict.reason
