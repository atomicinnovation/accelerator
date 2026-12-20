from tasks.shared.ci_timing.gh_api import GhApiTransport
from tasks.shared.ci_timing.transport import ApiTransport


def live_transport() -> ApiTransport:
    return GhApiTransport()
