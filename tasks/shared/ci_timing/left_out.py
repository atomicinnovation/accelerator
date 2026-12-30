from enum import StrEnum, unique


@unique
class LeftOutReason(StrEnum):
    RUN_DOES_NOT_QUALIFY = "the run does not qualify"
    RUNS_IN_A_MAC_VM = "the job runs in a VM on the maintainer's Mac"
    DID_NOT_COMPLETE = "the job did not complete"
    CPU_COUNT_NOT_REPORTED = "the job ran with no reported CPU count"
    OFF_THE_STRATUMS_CPU_COUNT = "the job ran off the stratum's CPU count"
    PATH_NOT_REPORTED = "the run's critical path is not reported"
    VALUE_NOT_REPORTED = "the run does not report the value"
    LEFT_OUT_FOR_SPEED = "the job's runner speed places it in no speed class"
    PATH_SPANS_SPEED_CLASSES = (
        "the run's critical path runs through jobs of more than one speed class"
    )
    PATH_CROSSES_ANOTHER_STRATUMS_SPEED_CLASSES = (
        "the class's critical paths run through jobs of another stratum in "
        "more than one of its speed classes"
    )
    NO_RUN_OF_THE_FIGURE_UNDER_TEST_IN_ITS_CLASS = (
        "no run of the figure under test was placed in the job's speed class"
    )
    PATH_JOB_IN_NO_STRATUM = (
        "the run's critical path runs through a job that reports no OS, so "
        "no stratum places it"
    )
    SET_ASIDE_FOR_A_RE_RUN = "set aside by ci-experiment:push for a re-run"
