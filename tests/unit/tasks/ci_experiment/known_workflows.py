from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.design import CachePolicy, ExperimentDesign
from tasks.ci_experiment.generator import (
    experiment_workflow,
    oses_of,
    supported_job_ids,
)
from tasks.ci_experiment.run_plan import RepetitionRange
from tasks.ci_experiment.workflow import Workflow
from tasks.shared.paths import REPO_ROOT

COMMITTED_WORKFLOWS = sorted(
    path
    for folder in (".github/workflows", "tests/unit/tasks/fixtures")
    for path in (REPO_ROOT / folder).rglob("*.yml")
)
_PIPELINE_TEXT = (REPO_ROOT / ".github/workflows/main.yml").read_text()
REPEATABLE_JOBS = supported_job_ids(Workflow.load(_PIPELINE_TEXT))


def generated_for(job_id: str, cache_policy: CachePolicy) -> Workflow:
    pipeline = Workflow.load(_PIPELINE_TEXT)
    return experiment_workflow(
        pipeline,
        ExperimentDesign(
            branch=ExperimentBranch("probe", Arm.CANDIDATE, 3),
            job_id=job_id,
            oses=oses_of(pipeline.jobs[job_id]),
            repetitions=RepetitionRange(1, 5),
            max_parallel=2,
            timeout_minutes=None,
            cache_policy=cache_policy,
        ),
    )
