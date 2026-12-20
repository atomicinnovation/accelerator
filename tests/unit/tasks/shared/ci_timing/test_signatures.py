import hashlib
import re
import tomllib

import pytest

from tasks.shared.ci_timing.errors import UnreadableSignaturesError
from tasks.shared.ci_timing.failures import SIGNATURES_FILE, load_signatures

COMMITTED = tomllib.loads(SIGNATURES_FILE.read_text())["signature"]


def test_the_committed_file_parses():
    signatures = load_signatures(SIGNATURES_FILE)

    assert [each.name for each in signatures.signatures] == [
        entry["name"] for entry in COMMITTED
    ]


@pytest.mark.parametrize("entry", COMMITTED, ids=lambda entry: entry["name"])
def test_every_committed_entry_declares_a_step_task_or_pattern(entry):
    assert {"step", "task", "pattern"} & entry.keys()


@pytest.mark.parametrize(
    "entry",
    [entry for entry in COMMITTED if "pattern" in entry],
    ids=lambda entry: entry["name"],
)
def test_every_committed_pattern_compiles(entry):
    re.compile(entry["pattern"])


def test_the_source_names_the_committed_file_from_the_repository_root():
    source = load_signatures(SIGNATURES_FILE).source

    assert source.path == "tasks/shared/ci_timing/failure_signatures.toml"
    assert (
        source.sha256
        == hashlib.sha256(SIGNATURES_FILE.read_bytes()).hexdigest()
    )


def test_a_file_outside_the_repository_is_named_by_its_full_path(tmp_path):
    path = tmp_path / "signatures.toml"
    path.write_text('[[signature]]\nname = "any"\nstep = "Build"\n')

    assert load_signatures(path).source.path == str(path.resolve())


@pytest.mark.parametrize(
    ("text", "complaint"),
    [
        ('[[signature]]\nname = "bare"\n', "bare.*step, task or pattern"),
        (
            '[[signature]]\nname = "broken"\npattern = "(unclosed"\n',
            "broken.*pattern",
        ),
        ('[[signature]]\nname = "odd"\nstep = "a"\ncolour = "red"\n', "odd"),
        ('[[signature]]\nstep = "a"\n', "name"),
        ('[[signature]]\nname = "lone"\ntask = "deny:check"\n', "lone"),
        (
            '[[signature]]\nname = "twice"\nstep = "a"\n'
            '[[signature]]\nname = "twice"\nstep = "b"\n',
            "twice.*more than once",
        ),
        ("[[signature]\n", "TOML"),
        ('[[signatures]]\nname = "a"\nstep = "a"\n', "signatures"),
    ],
)
def test_an_unreadable_file_is_refused_naming_it_and_why(
    tmp_path, text, complaint
):
    path = tmp_path / "signatures.toml"
    path.write_text(text)

    with pytest.raises(UnreadableSignaturesError) as refusal:
        load_signatures(path)

    assert str(path) in str(refusal.value)
    assert re.search(complaint, str(refusal.value))


def test_a_missing_file_is_refused_naming_it(tmp_path):
    path = tmp_path / "absent.toml"

    with pytest.raises(UnreadableSignaturesError, match=str(path)):
        load_signatures(path)
