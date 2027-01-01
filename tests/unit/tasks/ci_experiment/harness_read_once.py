import functools

from tasks.ci_experiment.harness import running_harness

_running_harness = functools.cache(running_harness)


def harness_read_once() -> dict[str, str]:
    return dict(_running_harness())
