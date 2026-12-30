from . import allowed

_RUN = 1
_COMMIT = "0" * 40


def allowed_job() -> dict[str, object]:
    """Make up a job that the start check must let through."""
    person = min(allowed.PEOPLE)
    repository, branch = allowed.BASE
    job = allowed.LONGEST_FIRST[0].id
    return {
        "chosen": {"run": _RUN, "job": job, "commit": _COMMIT},
        "event": {
            "action": "opened",
            "sender": {"id": person},
            "pull_request": {
                "user": {"id": person},
                "head": {
                    "sha": _COMMIT,
                    "repo": {"full_name": allowed.REPOSITORY},
                },
                "base": {"ref": branch, "repo": {"full_name": repository}},
            },
        },
        "environment": {
            "GITHUB_ACTOR_ID": str(person),
            "GITHUB_EVENT_NAME": "pull_request",
            "GITHUB_JOB": job,
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_RUN_ID": str(_RUN),
            "GITHUB_WORKFLOW_REF": (
                f"{allowed.REPOSITORY}/{allowed.WORKFLOW}@refs/pull/1/merge"
            ),
        },
    }
