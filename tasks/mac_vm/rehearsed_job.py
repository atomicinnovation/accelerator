from . import allowed

_RUN = 1
_COMMIT = "0" * 40


def _job_started_by(sender: int) -> dict[str, object]:
    person = min(allowed.PEOPLE)
    repository, branch = allowed.BASE
    job = allowed.LONGEST_FIRST[0].id
    return {
        "chosen": {"run": _RUN, "job": job, "commit": _COMMIT},
        "event": {
            "action": "opened",
            "sender": {"id": sender},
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


def allowed_job() -> dict[str, object]:
    """Make up a job that the start check must let through."""
    return _job_started_by(min(allowed.PEOPLE))


def job_of_somebody_else() -> dict[str, object]:
    """Make up a job that differs from the allowed one in its sender alone."""
    return _job_started_by(max(allowed.PEOPLE) + 1)
