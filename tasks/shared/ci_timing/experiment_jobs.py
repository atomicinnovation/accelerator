"""The job names the CI experiment harness gives the jobs it runs.

The harness (`tasks/ci_experiment/`) names each repetition of the job under
test `<slug> / <arm> / <os> / rep <n>` and each gate job
`<slug> / <arm> / gate / attempt <n>`; these patterns mirror its slug
pattern, arms and name templates.
"""

import re

_SLUG = "[a-z0-9]+(?:-[a-z0-9]+)*"
_ARM = "baseline|candidate"
_REPETITION = re.compile(
    rf"(?P<slug>{_SLUG}) / (?P<arm>{_ARM}) / (?P<os>[^ /]+)"
    r" / rep (?P<number>[0-9]+)"
)
_GATE = re.compile(rf"{_SLUG} / (?:{_ARM}) / gate / attempt [0-9]+")


def repetition_figure(job: str) -> str | None:
    repetition = _REPETITION.fullmatch(job)
    if repetition is None:
        return None
    return f"{repetition['slug']} / {repetition['os']}"


def repetition_arm(job: str) -> str | None:
    repetition = _REPETITION.fullmatch(job)
    return None if repetition is None else repetition["arm"]


def repetition_number(job: str) -> int | None:
    repetition = _REPETITION.fullmatch(job)
    return None if repetition is None else int(repetition["number"])


def is_experiment_gate(job: str) -> bool:
    return _GATE.fullmatch(job) is not None
