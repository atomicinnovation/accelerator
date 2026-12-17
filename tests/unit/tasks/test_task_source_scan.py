import textwrap

import pytest

from tests.unit.tasks.task_source_scan import (
    build_environment_merges,
    environment_assignments,
)


def _assigned(source: str) -> set[str]:
    return {
        assignment.variable
        for assignment in environment_assignments(textwrap.dedent(source))
    }


@pytest.mark.parametrize(
    "source",
    [
        pytest.param('env = {"RUSTFLAGS": ""}', id="dict-literal-key"),
        pytest.param('run(env=dict(RUSTFLAGS=""))', id="dict-keyword"),
        pytest.param(
            'os.environ["RUSTFLAGS"] = "-Dwarnings"', id="environ-item"
        ),
        pytest.param(
            'os.environ.setdefault("RUSTFLAGS", "-Dwarnings")', id="setdefault"
        ),
    ],
)
def test_each_assignment_form_assigns_its_variable(source):
    assert _assigned(source) == {"RUSTFLAGS"}


def test_a_key_named_by_a_module_constant_assigns_the_constants_value():
    assert _assigned(
        """
        FLAGS = "RUSTFLAGS"
        env = {FLAGS: "-Dwarnings"}
        """
    ) == {"RUSTFLAGS"}


def test_reading_a_variable_assigns_nothing():
    assert (
        _assigned(
            """
            flags = os.environ["RUSTFLAGS"]
            target = env.get("CARGO_BUILD_TARGET")
            """
        )
        == set()
    )


def test_an_assignment_records_its_line():
    [assignment] = environment_assignments('\n\nenv = {"RUSTFLAGS": ""}\n')

    assert assignment.line == 3


def test_a_merge_of_the_parsed_build_environment_is_found_by_its_line():
    source = textwrap.dedent(
        """
        from tasks.shared import instrumented_build
        env = {**parse_build_environment(text)}
        other = instrumented_build.parse_build_environment(text)
        """
    )

    assert build_environment_merges(source) == [3, 4]
