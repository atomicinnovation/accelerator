"""A fake GitHub Actions cache API, answering ``gh api`` by its whole argv."""

import json
import re
from collections.abc import Sequence
from datetime import datetime
from urllib.parse import urlsplit

from tests.unit.tasks.ci_experiment.actions_api import REPOSITORY, stamp

PAGE_SIZE = 100

_LISTING = re.compile(
    rf"api repos/{REPOSITORY}/actions/caches"
    rf"\?key=(?P<key>[^&]*)&per_page={PAGE_SIZE}&page=(?P<page>[0-9]+)"
)
USAGE = f"repos/{REPOSITORY}/actions/cache/usage"
STORAGE_LIMIT = f"repos/{REPOSITORY}/actions/cache/storage-limit"
_DELETION = re.compile(
    rf"api repos/{REPOSITORY}/actions/caches/(?P<id>[0-9]+) -X DELETE"
)


def cache_record(
    cache_id: int,
    key: str,
    size_in_bytes: int,
    *,
    last_accessed_at: datetime,
    created_at: datetime,
) -> dict[str, object]:
    return {
        "id": cache_id,
        "ref": "refs/heads/ci-experiment/s/baseline/1",
        "key": key,
        "version": "0" * 64,
        "last_accessed_at": stamp(last_accessed_at),
        "created_at": stamp(created_at),
        "size_in_bytes": size_in_bytes,
    }


class FakeCaches:
    def __init__(
        self,
        caches: Sequence[dict[str, object]] = (),
        *,
        honours_the_key_filter: bool = True,
    ) -> None:
        self.caches = list(caches)
        self.honours_the_key_filter = honours_the_key_filter
        self.vanished: set[int] = set()
        self.refused_deletions: dict[int, str] = {}
        self.repository_bytes = 100 * 10**9
        self.limit_gb = 250
        self.calls: list[list[str]] = []

    def __call__(self, argv: Sequence[str]) -> str:
        from tasks.ci_experiment.gh import gh_failure

        deletion = _DELETION.fullmatch(" ".join(argv))
        if deletion and int(deletion["id"]) in self.refused_deletions:
            self.calls.append(list(argv))
            raise gh_failure(
                " ".join(["gh", *argv]),
                1,
                self.refused_deletions[int(deletion["id"])],
            )
        answer = self.answer(argv)
        if answer is None:
            raise gh_failure(
                " ".join(["gh", *argv]), 1, "gh: Not Found (HTTP 404)"
            )
        return answer

    def answer(self, argv: Sequence[str]) -> str | None:
        self.calls.append(list(argv))
        request = " ".join(argv)
        if listing := _LISTING.fullmatch(request):
            return self._page(listing["key"], int(listing["page"]))
        if deletion := _DELETION.fullmatch(request):
            return self._delete(int(deletion["id"]))
        if request == f"api {USAGE}":
            return json.dumps(
                {
                    "full_name": REPOSITORY,
                    "active_caches_size_in_bytes": self.repository_bytes,
                    "active_caches_count": len(self.caches),
                }
            )
        if request == f"api {STORAGE_LIMIT}":
            return json.dumps({"max_cache_size_gb": self.limit_gb})
        return None

    def is_cache_request(self, argv: Sequence[str]) -> bool:
        return "/actions/cache" in urlsplit(argv[1]).path

    @property
    def deletions(self) -> list[int]:
        return [
            int(deletion["id"])
            for call in self.calls
            if (deletion := _DELETION.fullmatch(" ".join(call)))
        ]

    @property
    def total(self) -> int:
        return sum(int(str(cache["size_in_bytes"])) for cache in self.caches)

    def _page(self, key: str, page: int) -> str:
        matching = [
            cache
            for cache in self.caches
            if not self.honours_the_key_filter
            or str(cache["key"]).startswith(key)
        ]
        listed = matching[(page - 1) * PAGE_SIZE : page * PAGE_SIZE]
        return json.dumps(
            {"total_count": len(matching), "actions_caches": listed}
        )

    def _delete(self, cache_id: int) -> str | None:
        before = len(self.caches)
        self.caches = [
            cache for cache in self.caches if cache["id"] != cache_id
        ]
        if cache_id in self.vanished or len(self.caches) == before:
            return None
        return ""
