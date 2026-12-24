from .branches import ExperimentBranch
from .run_plan import OS_AXIS, REPETITION_AXIS


def repetition_job_name(
    branch: ExperimentBranch, os: str, repetition: int
) -> str:
    return _named(branch, os, str(repetition))


def matrix_repetition_job_name(branch: ExperimentBranch) -> str:
    return _named(
        branch,
        f"${{{{ matrix.{OS_AXIS} }}}}",
        f"${{{{ matrix.{REPETITION_AXIS} }}}}",
    )


def _named(branch: ExperimentBranch, os: str, repetition: str) -> str:
    return f"{branch.slug} / {branch.arm} / {os} / rep {repetition}"
