import json
from collections.abc import Mapping
from http import HTTPStatus
from typing import Any, Protocol
from urllib.parse import urlencode

from .actions_state import PAGE_SIZE
from .gh import GhRunner
from .publishing import PUBLISH_ENVIRONMENT
from .refusals import (
    ChangeRequiredError,
    GhRequestFailedError,
    GhRequestRejectedError,
)

ADMITTED_BRANCH = "main"
BRANCH = "branch"
MAIN_ONLY = (ADMITTED_BRANCH, BRANCH)


class PublishPolicyLoosenedError(ChangeRequiredError):
    def __init__(self, found: str) -> None:
        super().__init__(
            f"the {PUBLISH_ENVIRONMENT} environment must admit deployments "
            f"from {ADMITTED_BRANCH} alone, through a custom branch policy, "
            f"but {found}; experiments pause until it is restored"
        )


class PublishPolicy(Protocol):
    def require_main_only(self) -> None: ...


class GhPublishPolicy:
    def __init__(self, repository: str, run: GhRunner) -> None:
        self._repository = repository
        self._run = run

    def require_main_only(self) -> None:
        environment = (
            f"repos/{self._repository}/environments/{PUBLISH_ENVIRONMENT}"
        )
        try:
            described = self._read(environment)
        except GhRequestRejectedError as rejected:
            if rejected.status == HTTPStatus.NOT_FOUND:
                raise PublishPolicyLoosenedError(
                    "the environment does not exist"
                ) from rejected
            raise
        _require_custom_policies(described)
        listed = self._read(
            f"{environment}/deployment-branch-policies?"
            f"{urlencode({'per_page': PAGE_SIZE, 'page': 1})}"
        )
        policies = _branch_policies(listed)
        if policies != [MAIN_ONLY] or listed.get("total_count") != 1:
            raise PublishPolicyLoosenedError(
                f"its branch policies are {policies!r}"
            )

    def _read(self, endpoint: str) -> Mapping[str, Any]:
        answer = self._run(["api", endpoint])
        try:
            parsed = json.loads(answer)
        except json.JSONDecodeError as error:
            raise GhRequestFailedError(
                endpoint, "its answer is not JSON"
            ) from error
        if not isinstance(parsed, dict):
            raise GhRequestFailedError(endpoint, "its answer is not an object")
        return parsed


def _require_custom_policies(environment: Mapping[str, Any]) -> None:
    policy = environment.get("deployment_branch_policy")
    if not isinstance(policy, Mapping) or not policy.get(
        "custom_branch_policies"
    ):
        raise PublishPolicyLoosenedError(
            f"its deployment branch policy is {policy!r}"
        )


def _branch_policies(listed: Mapping[str, Any]) -> list[tuple[str, str]]:
    policies = listed.get("branch_policies")
    if not isinstance(policies, list):
        return []
    return [
        (str(entry.get("name")), str(entry.get("type", BRANCH)))
        for entry in policies
        if isinstance(entry, Mapping)
    ]
