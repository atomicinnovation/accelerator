import contextlib
from collections.abc import Callable, Iterator

from tasks.shared.locking import held_exclusive_flock

from .api_requests import state_directory_of
from .github_repository import GitHubRepository

PUSH_LOCK_NAME = "push.lock"


@contextlib.contextmanager
def held_push_lock(
    repository: GitHubRepository, *, on_wait: Callable[[], None]
) -> Iterator[None]:
    lock = state_directory_of(repository) / PUSH_LOCK_NAME
    with held_exclusive_flock(lock, on_wait=on_wait):
        yield
