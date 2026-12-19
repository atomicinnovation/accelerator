import shlex

from invoke import MockContext, Result


class RecordingContext(MockContext):
    def __init__(self, stdout: str = "", exited: int = 0):
        super().__init__(run=Result(stdout=stdout, exited=exited))
        self.calls: list[tuple[str, str, dict]] = []
        result = Result(stdout=stdout, exited=exited)

        def record(command, **kwargs):
            self.calls.append((command, self.cwd, kwargs))
            return result

        self.run.side_effect = record

    @property
    def only_call(self) -> tuple[str, str, dict]:
        [call] = self.calls
        return call

    @property
    def argvs(self) -> list[list[str]]:
        return [shlex.split(command) for command, _, _ in self.calls]
