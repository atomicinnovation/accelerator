from collections.abc import Sequence

from .job_token import withdraws_the_exported_job_token
from .workflow import MISE_ACTION, Step


def has_its_tools_installed_by_mise(steps: Sequence[Step], index: int) -> bool:
    if withdraws_the_exported_job_token(steps[index]):
        return False
    earlier = list(steps[:index])
    if earlier and withdraws_the_exported_job_token(earlier[-1]):
        earlier.pop()
    return bool(earlier) and earlier[-1].action == MISE_ACTION
