import subprocess
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from tasks.shared.build_measurement.errors import HistoryError


class HistoryCommandRunner(Protocol):
    def __call__(self, argv: Sequence[str], *, cwd: Path) -> str: ...


def checked_run(argv: Sequence[str], *, cwd: Path) -> str:
    completed = subprocess.run(
        argv, cwd=cwd, check=False, capture_output=True, text=True
    )
    if completed.returncode != 0:
        raise HistoryError(argv, completed.stderr.strip())
    return completed.stdout


def _lines(output: str) -> tuple[str, ...]:
    return tuple(line for line in output.splitlines() if line)


@dataclass(frozen=True, slots=True)
class JjHistory:
    root: Path
    run: HistoryCommandRunner = checked_run

    def first_parent_chain(self) -> Iterator[str]:
        return iter(
            self._lines(
                "--ignore-working-copy",
                "log",
                "--no-graph",
                "-r",
                "first_ancestors(first_parent(@)) ~ root()",
                "-T",
                'commit_id ++ "\\n"',
            )
        )

    def changed_paths(self, commit: str) -> tuple[str, ...]:
        sources_and_targets = self._lines(
            "--ignore-working-copy",
            "diff",
            "--from",
            f"first_parent({commit})",
            "--to",
            commit,
            "-T",
            'source.path() ++ "\\n" ++ target.path() ++ "\\n"',
        )
        return tuple(dict.fromkeys(sources_and_targets))

    def working_copy_changes(self, commit: str) -> tuple[str, ...]:
        return self._lines("diff", "--from", commit, "--to", "@", "--name-only")

    def has_commit(self, commit: str) -> bool:
        return bool(self._commits_in(f"present({commit})"))

    def is_ancestor(self, ancestor: str, descendant: str) -> bool:
        return bool(self._commits_in(f"{ancestor} & ::{descendant}"))

    def _commits_in(self, revset: str) -> tuple[str, ...]:
        return self._lines(
            "--ignore-working-copy",
            "log",
            "--no-graph",
            "-T",
            'commit_id ++ "\\n"',
            "-r",
            revset,
        )

    def _lines(self, *arguments: str) -> tuple[str, ...]:
        return _lines(self.run(["jj", *arguments], cwd=self.root))


@dataclass(frozen=True, slots=True)
class GitHistory:
    root: Path
    run: HistoryCommandRunner = checked_run

    def first_parent_chain(self) -> Iterator[str]:
        return iter(self._lines("rev-list", "--first-parent", "HEAD"))

    def changed_paths(self, commit: str) -> tuple[str, ...]:
        return self._paths(
            "diff-tree",
            "-r",
            "--root",
            "--no-commit-id",
            "--name-only",
            "--diff-merges=first-parent",
            commit,
        )

    def working_copy_changes(self, commit: str) -> tuple[str, ...]:
        return (
            *self._paths("diff", "--name-only", commit),
            *self._paths("ls-files", "--others", "--exclude-standard"),
        )

    def has_commit(self, commit: str) -> bool:
        return bool(
            self._lines(
                "rev-list",
                "--no-walk",
                "--ignore-missing",
                f"{commit}^{{commit}}",
            )
        )

    def is_ancestor(self, ancestor: str, descendant: str) -> bool:
        return not self._lines(
            "rev-list", "-n", "1", ancestor, f"^{descendant}"
        )

    def _lines(self, *arguments: str) -> tuple[str, ...]:
        return _lines(self.run(["git", *arguments], cwd=self.root))

    def _paths(self, *arguments: str) -> tuple[str, ...]:
        output = self.run(["git", *arguments, "-z"], cwd=self.root)
        return tuple(path for path in output.split("\0") if path)
