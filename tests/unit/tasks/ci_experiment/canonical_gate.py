from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.gate_job import canonical_gate_job
from tasks.ci_experiment.workflow import Step

GATE_BRANCH = ExperimentBranch("aa-check", Arm.BASELINE, 1)


def canonical_gate_steps() -> dict[str, Step]:
    steps = map(Step, canonical_gate_job(GATE_BRANCH)["steps"])
    return {step.name: step for step in steps}
