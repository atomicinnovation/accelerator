import fcntl
import os
from contextlib import contextmanager

HEAD = "abc123"


def check(name, conclusion="SUCCESS", status="COMPLETED", run=100):
    return {
        "__typename": "CheckRun",
        "name": name,
        "status": status,
        "conclusion": conclusion if status == "COMPLETED" else "",
        "detailsUrl": f"https://github.com/o/r/actions/runs/{run}/job/9",
    }


def status_context(context, state):
    return {"__typename": "StatusContext", "context": context, "state": state}


def view(checks=(), state="OPEN", merge_state="CLEAN", review="", head=HEAD):
    return {
        "state": state,
        "mergeStateStatus": merge_state,
        "reviewDecision": review,
        "headRefOid": head,
        "baseRefName": "main",
        "statusCheckRollup": list(checks),
    }


EVERY_REPORTED_CHECK = object()


def names_reported_in(views):
    return {
        entry.get("name") or entry.get("context")
        for each in views
        for entry in each["statusCheckRollup"]
    }


class FakeGitHub:
    def __init__(
        self,
        views,
        busy=(),
        logs=None,
        merge_result=(True, ""),
        required=EVERY_REPORTED_CHECK,
    ):
        self.views = list(views)
        self.required = (
            names_reported_in(views)
            if required is EVERY_REPORTED_CHECK
            else required
        )
        self.outages = 0
        self.busy = list(busy)
        self.logs = logs or {}
        self.merge_result = merge_result
        self.reruns = []
        self.merges = []

    def view(self, pr):
        if self.outages:
            self.outages -= 1
            raise OSError("network down")
        return self.views.pop(0) if len(self.views) > 1 else self.views[0]

    def rerun(self, run_id):
        self.reruns.append(run_id)

    def failed_log(self, run_id):
        return self.logs.get(run_id, "")

    def required_checks(self, base):
        return self.required

    def base_busy(self, base):
        return self.busy.pop(0) if self.busy else False

    def merge(self, pr, method, head, lock):
        self.merges.append((pr, method, head))
        return self.merge_result


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def watch_of_an_item(run_dir):
    return ("--merge", "--run", str(run_dir), "--subject", "a")


@contextmanager
def held(run_dir):
    holder = os.open(run_dir, os.O_RDONLY)
    fcntl.flock(holder, fcntl.LOCK_EX)
    try:
        yield
    finally:
        os.close(holder)


def is_held(run_dir):
    other = os.open(run_dir, os.O_RDONLY)
    try:
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    finally:
        os.close(other)
    return False
