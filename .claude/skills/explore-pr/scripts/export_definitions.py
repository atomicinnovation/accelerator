"""Export the definitions a pull request uses from files it does not change.

Usage: export_definitions.py WORKSPACE HEAD

Run from the repository root. Reads HEAD from the local repository, through
jj when a jj workspace holds the current directory, colocated or not, and
through git otherwise, and writes `WORKSPACE/data/outside-definitions.json`:
the definitions of the names the pull request's added lines call or name as
types and that no changed file defines. When the head is not local, or there
is no repository, it says so and writes nothing.
"""

import json
import re
import subprocess
import sys
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Protocol

import symbols

MOST_DEFINITIONS_PER_NAME = 3
MOST_EXCERPT_LINES = 40
SKIPPED_DIRECTORIES = frozenset(
    {".git", ".jj", "node_modules", "target", ".venv", "vendor"}
)
OUTPUT = "data/outside-definitions.json"


@dataclass(frozen=True)
class Reading:
    """Which files of a revision are worth reading for definitions."""

    suffixes: frozenset[str]
    set_aside: tuple[PurePosixPath, ...] = ()

    def includes(self, path: str) -> bool:
        file = PurePosixPath(path)
        return (
            file.suffix in self.suffixes
            and SKIPPED_DIRECTORIES.isdisjoint(file.parts[:-1])
            and not any(file.is_relative_to(each) for each in self.set_aside)
        )


def ran(cwd: Path, *command: str, given: bytes | None = None) -> bytes | None:
    try:
        result = subprocess.run(
            command, cwd=cwd, input=given, capture_output=True, check=False
        )
    except OSError:
        return None
    return result.stdout if result.returncode == 0 else None


class Checkout(Protocol):
    root: Path
    fetch_command: str

    def holds(self, revision: str) -> bool: ...

    def sources(
        self, revision: str, reading: Reading
    ) -> Iterator[tuple[str, str]]: ...


FILE_HEADER = b"\0\0explore-pr "


@dataclass(frozen=True)
class JjCheckout:
    root: Path
    fetch_command: str = "jj git fetch"

    def jj(self, *arguments: str) -> bytes | None:
        return ran(self.root, "jj", "--ignore-working-copy", *arguments)

    def holds(self, revision: str) -> bool:
        found = self.jj("log", "-r", revision, "--no-graph", "-T", "commit_id")
        return bool(found)

    def sources(
        self, revision: str, reading: Reading
    ) -> Iterator[tuple[str, str]]:
        filesets = [f"root-glob:**/*{suffix}" for suffix in reading.suffixes]
        header = '"' + FILE_HEADER.decode().replace("\0", "\\0") + '"'
        shown = self.jj(
            "file",
            "show",
            "-r",
            revision,
            "-T",
            f'{header} ++ path ++ "\\n"',
            *filesets,
        )
        for chunk in (shown or b"").split(FILE_HEADER)[1:]:
            path, _, body = chunk.partition(b"\n")
            name = path.decode(errors="replace")
            if reading.includes(name):
                yield name, body.decode(errors="replace")


@dataclass(frozen=True)
class GitCheckout:
    root: Path
    fetch_command: str = "git fetch"

    def git(self, *arguments: str, given: bytes | None = None) -> bytes | None:
        return ran(
            self.root, "git", "-C", str(self.root), *arguments, given=given
        )

    def holds(self, revision: str) -> bool:
        return self.git("cat-file", "-e", f"{revision}^{{commit}}") is not None

    def sources(
        self, revision: str, reading: Reading
    ) -> Iterator[tuple[str, str]]:
        listed = self.git(
            "ls-tree", "-r", "-z", "--full-tree", "--name-only", revision
        )
        paths = [
            path
            for path in (listed or b"").decode(errors="replace").split("\0")
            if path and "\n" not in path and reading.includes(path)
        ]
        if not paths:
            return
        requests = "".join(f"{revision}:{path}\n" for path in paths).encode()
        blobs = self.git("cat-file", "--batch", given=requests) or b""
        at = 0
        for path in paths:
            header_end = blobs.index(b"\n", at)
            header = blobs[at:header_end].split()
            at = header_end + 1
            if header[-1] == b"missing":
                continue
            size = int(header[-1])
            yield path, blobs[at : at + size].decode(errors="replace")
            at += size + 1


def checkout_at(start: Path) -> Checkout | None:
    """Return the checkout holding START: jj wins, as the vcs CLI rules."""
    jj_root = ran(start, "jj", "--ignore-working-copy", "root")
    if jj_root:
        return JjCheckout(Path(jj_root.decode().strip()))
    toplevel = ran(start, "git", "rev-parse", "--show-toplevel")
    if toplevel:
        return GitCheckout(Path(toplevel.decode().strip()))
    return None


PATH_ROOTS = frozenset({"crate", "super", "self"})


def module_names(path: str) -> set[str]:
    file = PurePosixPath(path)
    return {part.replace("-", "_") for part in (*file.parent.parts, file.stem)}


ANSWERING_KINDS = {
    "call": frozenset({"function", "class", "type"}),
    "macro": frozenset({"macro"}),
    "type": frozenset({"type", "trait", "class"}),
}


@dataclass(frozen=True)
class Wanted:
    """A name the change calls or names as a type, through what it names."""

    name: str
    shape: str = "call"
    qualifier: str = ""
    module: str = ""

    def __str__(self) -> str:
        through = self.qualifier or self.module
        return f"{through}::{self.name}" if through else self.name

    def answered_by(self, declaration: symbols.Declaration, path: str) -> bool:
        return (
            declaration.name == self.name
            and declaration.kind in ANSWERING_KINDS[self.shape]
            and declaration.qualifier == self.qualifier
            and (not self.module or self.module in module_names(path))
        )


CALL = re.compile(
    r"(?<![\w$])(?P<name>[A-Za-z_]\w*)\s*(?:::\s*<[^()]*>\s*)?"
    r"(?P<macro>!)?\s*\("
)
CALLED_THROUGH = re.compile(
    r"(?:(?P<qualifier>[A-Za-z_]\w*)\s*)?(?P<separator>::|\.)\s*$"
)
TYPE_SHAPED = re.compile(r"(?<![\w$])[A-Z]\w*[a-z]\w*")
ATTRIBUTE = re.compile(r"^\s*#!?\[")


def added_numbers(entry: dict) -> set[int]:
    added = set()
    for hunk in entry.get("hunks", []):
        number = hunk["n"]
        for line in hunk["l"]:
            if line[0] == "+":
                added.add(number)
            if line[0] != "-":
                number += 1
    return added


def called(code: str, call: re.Match) -> Wanted | None:
    name = call["name"]
    through = CALLED_THROUGH.search(code, 0, call.start())
    if through is None:
        return Wanted(name, "macro" if call["macro"] else "call")
    qualifier = through["qualifier"] or ""
    if qualifier[:1].isupper():
        return Wanted(name, qualifier=qualifier)
    if through["separator"] != "::":
        return None
    module = "" if qualifier in PATH_ROOTS else qualifier
    return Wanted(name, module=module)


def uses_on(code: str) -> Iterator[Wanted]:
    if ATTRIBUTE.match(code):
        return
    for call in CALL.finditer(code):
        if use := called(code, call):
            yield use
    for name in TYPE_SHAPED.findall(code):
        yield Wanted(name, "type")


@dataclass(frozen=True)
class ChangedFile:
    language: symbols.Language
    code: list[str]
    declarations: list[symbols.Declaration]
    added: set[int]

    def uses(self) -> Iterator[Wanted]:
        declaring = {d.line: d.name for d in self.declarations}
        for number in sorted(self.added):
            for use in uses_on(self.code[number - 1]):
                if use.name != declaring.get(number):
                    yield use


def changed_files(diff: dict) -> Iterator[ChangedFile]:
    for path, entry in diff.items():
        language = symbols.language_of(path)
        if language and symbols.indexable(path, entry):
            lines = symbols.side_lines(entry, "-")
            yield ChangedFile(
                language,
                symbols.code_of(lines, language.lexicon),
                symbols.declarations(path, lines),
                added_numbers(entry),
            )


def wanted_names(diff: dict) -> dict[str, set[Wanted]]:
    """Return, per language, the names added lines use and no file defines."""
    files = list(changed_files(diff))
    declared = {
        (file.language.name, d.name, d.qualifier)
        for file in files
        for d in file.declarations
    }
    wanted: dict[str, set[Wanted]] = defaultdict(set)
    for file in files:
        language = file.language.name
        wanted[language].update(
            use
            for use in file.uses()
            if (language, use.name, use.qualifier) not in declared
        )
    return {language: names for language, names in wanted.items() if names}


@dataclass(frozen=True)
class OutsideDefinitions:
    definitions: list[dict]
    ambiguous: list[str]


def excerpt(lines: list[str], declaration: symbols.Declaration) -> str:
    last = min(declaration.end, declaration.line + MOST_EXCERPT_LINES - 1)
    return "\n".join(lines[declaration.line - 1 : last])


def outside_definitions(
    checkout: Checkout, head: str, diff: dict, workspace: Path
) -> OutsideDefinitions:
    """Return the definitions of wanted names in files the PR leaves alone."""
    wanted = wanted_names(diff)
    reading = reading_for(checkout, wanted, workspace)
    by_name: dict[tuple[str, str], list[Wanted]] = defaultdict(list)
    for language, uses in wanted.items():
        for use in uses:
            by_name[(language, use.name)].append(use)
    found: dict[tuple[str, Wanted], list[dict]] = defaultdict(list)
    for path, text in checkout.sources(head, reading):
        language = symbols.language_of(path)
        if path in diff or language is None:
            continue
        lines = text.splitlines()
        for declaration in symbols.declarations(path, lines):
            answers = [
                use
                for use in by_name[(language.name, declaration.name)]
                if use.answered_by(declaration, path)
            ]
            for use in answers:
                found[(language.name, use)].append(
                    {
                        "path": path,
                        "line": declaration.line,
                        "end": declaration.end,
                        "kind": declaration.kind,
                        "name": declaration.name,
                        "qualifier": declaration.qualifier,
                        "text": excerpt(lines, declaration),
                    }
                )
    kept: dict[tuple[str, int], dict] = {}
    ambiguous = set()
    for (_, use), definitions in found.items():
        if len(definitions) > MOST_DEFINITIONS_PER_NAME:
            ambiguous.add(str(use))
            continue
        for definition in definitions:
            kept[(definition["path"], definition["line"])] = definition
    ordered = sorted(kept.values(), key=lambda d: (d["path"], d["line"]))
    return OutsideDefinitions(ordered, sorted(ambiguous))


def reading_for(
    checkout: Checkout, wanted: dict[str, set[Wanted]], workspace: Path
) -> Reading:
    suffixes = frozenset(
        suffix
        for language in symbols.LANGUAGES
        if language.name in wanted
        for suffix in language.suffixes
    )
    tmp = workspace.resolve().parent
    root = checkout.root.resolve()
    set_aside = (
        (PurePosixPath(tmp.relative_to(root).as_posix()),)
        if tmp.is_relative_to(root) and tmp != root
        else ()
    )
    return Reading(suffixes, set_aside)


def counted(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def export(workspace: Path, head: str, start: Path) -> str:
    """Write the outside definitions at HEAD; return what was done."""
    checkout = checkout_at(start)
    if checkout is None:
        return (
            "no jj or git checkout here, so no definitions outside the "
            "changed files were exported"
        )
    if not checkout.holds(head):
        return (
            f"the repository does not hold head {head}; run "
            f"`{checkout.fetch_command}` and run export_definitions.py again"
        )
    diff = json.loads((workspace / "data/diff.json").read_text())
    found = outside_definitions(checkout, head, diff, workspace)
    target = workspace / OUTPUT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(
            {
                "head": head,
                "definitions": found.definitions,
                "ambiguous": found.ambiguous,
            },
            indent=1,
            ensure_ascii=False,
        )
        + "\n"
    )
    return (
        f"{counted(len(found.definitions), 'definition')} outside the "
        f"changed files at head {head[:12]}; "
        f"{counted(len(found.ambiguous), 'ambiguous name')} left out"
    )


def main(argv: list[str]) -> int:
    workspace, head = Path(argv[0]), argv[1]
    print(export(workspace, head, Path.cwd()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
