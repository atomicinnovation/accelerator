from pathlib import Path

import pytest

from tasks.shared.dev_builds import DEV_BUILD_NAMES
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.cargo_output_readers import (
    CargoOutputReader,
    TooFewSourcesScannedError,
    cargo_output_readers,
    cargo_output_readers_in,
)

FIXTURES = Path(__file__).parent / "fixtures" / "cargo-output-readers"

A_READER = "tests/integration/example/test_x.py"

EXEMPT = (
    "tests/support/artefacts.py",
    "tests/support/claimed_copies.py",
    "tests/unit/tasks/fixtures/x.py",
)

READER_LINES_BY_FORM = {
    "string_literal": [1, 2, 3, 4, 5, 6, 7, 8, 9],
    "slash_joined": [1, 2, 3, 4, 5, 6, 7, 8, 10],
    "segment_joined": [1, 2, 3, 4, 5, 6, 7],
    "os_path_join": [1, 2, 3, 4, 5, 6, 7, 8],
    "f_string": [1, 2, 3, 4, 5, 6, 7, 8],
    "local_alias": [4, 5, 6, 7, 8, 9, *range(22, 32), 41],
    "toolchain_debug": [1, 2, 3, 4, 5, 6, 7, 8],
    "output_path_mapping": [1, 2, 3],
}

UNMIGRATED_READERS = [
    CargoOutputReader(
        "tests/integration/research/test_lexer_differential.py", 40
    ),
    CargoOutputReader(
        "tests/integration/research/test_profile_invocations.py", 24
    ),
    CargoOutputReader(
        "tests/integration/hooks/test_research_guard_registration.py", 21
    ),
    CargoOutputReader(
        "tests/integration/hooks/test_research_guard_registration.py", 22
    ),
    CargoOutputReader("tests/integration/conformance/test_conformance.py", 76),
    CargoOutputReader(
        "tests/integration/evals/test_work_skill_eval_contract.py", 29
    ),
    CargoOutputReader(
        "tests/integration/eval-fixtures/test_reference_corpus.py", 29
    ),
    CargoOutputReader("tests/unit/tasks/test_ask_and_report_runs.py", 14),
    CargoOutputReader("tasks/test/helpers.py", 35),
    CargoOutputReader("tasks/test/helpers.py", 44),
]


def _fixture(name: str) -> str:
    return (FIXTURES / f"{name}.source").read_text()


def _reader_lines(source: str, path: str = A_READER, **rules) -> list[int]:
    return sorted(
        reader.line for reader in cargo_output_readers(source, path, **rules)
    )


@pytest.mark.parametrize("form", sorted(READER_LINES_BY_FORM))
def test_every_form_of_cargos_output_path_is_reported_once_at_its_line(
    form,
):
    assert _reader_lines(_fixture(form)) == READER_LINES_BY_FORM[form]


def test_a_reader_names_the_module_it_was_found_in():
    assert cargo_output_readers(_fixture("non_dev_build"), A_READER) == []
    assert cargo_output_readers(_fixture("segment_joined"), A_READER)[0] == (
        CargoOutputReader(A_READER, 1)
    )


@pytest.mark.parametrize("path", EXEMPT)
@pytest.mark.parametrize("form", sorted(READER_LINES_BY_FORM))
def test_the_claim_helpers_and_guard_fixtures_are_exempt(form, path):
    assert _reader_lines(_fixture(form), path) == []


def test_paths_rooted_elsewhere_or_not_wholly_constant_are_not_readers():
    assert _reader_lines(_fixture("other_roots")) == []


def test_a_binary_outside_the_dev_build_is_not_a_reader():
    assert _reader_lines(_fixture("non_dev_build")) == []


def test_the_dev_build_decides_which_binaries_are_readers():
    assert _reader_lines(
        _fixture("non_dev_build"),
        dev_build_names=DEV_BUILD_NAMES | {"accelerator-visualiser"},
    ) == [1]


def test_the_tree_holds_only_the_readers_not_yet_migrated():
    readers = cargo_output_readers_in(REPO_ROOT)

    assert sorted(readers) == sorted(UNMIGRATED_READERS)


def test_the_visualiser_lane_is_not_a_reader():
    assert "tasks/test/e2e.py" not in {
        reader.path for reader in cargo_output_readers_in(REPO_ROOT)
    }


def test_a_scan_that_finds_too_few_sources_fails_rather_than_passing(
    tmp_path,
):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_only.py").write_text("")

    with pytest.raises(TooFewSourcesScannedError, match="only 1"):
        cargo_output_readers_in(tmp_path)
