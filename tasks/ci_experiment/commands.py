import os

from invoke import Context, Exit, task

from tasks.shared.paths import REPO_ROOT

from .branches import Arm, ExperimentBranch
from .design import CachePolicy, ExperimentDesign, default_max_parallel
from .generator import experiment_workflow
from .refusals import ExperimentRefusedError, TransientRefusalError
from .run_plan import RepetitionRange
from .workflow import Workflow

PIPELINE = REPO_ROOT / ".github/workflows/main.yml"
EXIT_TRANSIENT = os.EX_TEMPFAIL
EXIT_CHANGE_REQUIRED = 1


@task(
    name="generate",
    iterable=["os_"],
    help={
        "slug": "The experiment's slug: lower-case words joined by hyphens.",
        "arm": "baseline or candidate.",
        "attempt": "The attempt number, 1 or more.",
        "job": "The id of the main.yml job under test, e.g. check-cli.",
        "os_": "An OS the job runs on in main.yml; repeat for several.",
        "first_repetition": "The first repetition's number (default 1).",
        "last_repetition": "The last repetition's number (default 5).",
        "max_parallel": (
            "Repetitions run at once (default 2 on ubuntu, 1 with macOS)."
        ),
        "timeout_minutes": (
            "The job's timeout when main.yml sets none (default 60)."
        ),
    },
)
def generate(
    context: Context,
    slug: str,
    arm: str,
    attempt: int,
    job: str,
    os_: list[str] | None = None,
    first_repetition: int = 1,
    last_repetition: int = 5,
    max_parallel: int | None = None,
    timeout_minutes: int = 60,
) -> None:
    """Print an attempt's experiment workflow, offline.

    The working copy's main.yml is both the arm's and the base's pipeline.

    Example:
        mise run ci-experiment:generate -- --slug probe --arm baseline
        --attempt 1 --job check-cli --os ubuntu-latest

    """
    print(
        generate_with(
            Workflow.load(PIPELINE.read_text()),
            slug=slug,
            arm=arm,
            attempt=_whole_number("--attempt", attempt),
            job=job,
            oses=os_ or [],
            first_repetition=_whole_number(
                "--first-repetition", first_repetition
            ),
            last_repetition=_whole_number("--last-repetition", last_repetition),
            max_parallel=None
            if max_parallel is None
            else _whole_number("--max-parallel", max_parallel),
            timeout_minutes=_whole_number("--timeout-minutes", timeout_minutes),
        ),
        end="",
    )


def generate_with(
    pipeline: Workflow,
    *,
    slug: str,
    arm: str,
    attempt: int,
    job: str,
    oses: list[str],
    first_repetition: int,
    last_repetition: int,
    max_parallel: int | None,
    timeout_minutes: int,
) -> str:
    if not oses:
        raise Exit("pass --os at least once", code=EXIT_CHANGE_REQUIRED)
    try:
        design = ExperimentDesign(
            branch=ExperimentBranch(slug, Arm.named(arm), attempt),
            job_id=job,
            oses=tuple(oses),
            repetitions=RepetitionRange(first_repetition, last_repetition),
            max_parallel=default_max_parallel(oses, CachePolicy.RESTORE_ONLY)
            if max_parallel is None
            else max_parallel,
            timeout_minutes=timeout_minutes,
            cache_policy=CachePolicy.RESTORE_ONLY,
        )
        return experiment_workflow(pipeline, pipeline, design).dump()
    except ExperimentRefusedError as refusal:
        raise refused(refusal) from refusal


def refused(refusal: ExperimentRefusedError) -> Exit:
    transient = isinstance(refusal, TransientRefusalError)
    return Exit(
        str(refusal),
        code=EXIT_TRANSIENT if transient else EXIT_CHANGE_REQUIRED,
    )


def _whole_number(option: str, value: object) -> int:
    try:
        return int(str(value))
    except ValueError:
        raise Exit(
            f"{option} must be a whole number, not {value!r}",
            code=EXIT_CHANGE_REQUIRED,
        ) from None
