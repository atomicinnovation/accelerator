import textwrap

import pytest

from tests.unit.tasks.task_source_scan import (
    build_environment_merges,
    cargo_invocations,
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


def _invocations(source: str) -> list[str]:
    return [
        invocation.text
        for invocation in cargo_invocations(textwrap.dedent(source))
    ]


@pytest.mark.parametrize(
    "source",
    [
        pytest.param('context.run("cargo check")', id="a-string"),
        pytest.param(
            'context.run(f"cargo build --manifest-path {MANIFEST}")',
            id="an-f-string",
        ),
        pytest.param('run(f"cargo +{NIGHTLY} pup")', id="a-toolchain"),
        pytest.param('run("cargo +nightly public-api -p x")', id="public-api"),
        pytest.param('run("cargo nextest run --profile ci")', id="nextest-run"),
        pytest.param('run("cargo nextest list")', id="nextest-list"),
        pytest.param('run("cargo llvm-cov nextest")', id="llvm-cov-nextest"),
        pytest.param('run("cargo llvm-cov test")', id="llvm-cov-test"),
        pytest.param('run("cargo zigbuild --release")', id="zigbuild"),
        pytest.param('run("cargo clippy")', id="clippy"),
        pytest.param('run("cargo test --lib")', id="test"),
        pytest.param(
            'run("cargo build --release " + flags)', id="a-concatenation"
        ),
        pytest.param('ARGV = ("cargo", "build", "--bin", "x")', id="a-tuple"),
        pytest.param('ARGV = ["cargo", "clippy"]', id="a-list"),
    ],
)
def test_each_compiling_cargo_invocation_is_found(source):
    assert len(_invocations(source)) == 1


@pytest.mark.parametrize(
    "source",
    [
        pytest.param('run("cargo fmt --all")', id="fmt"),
        pytest.param('run("cargo metadata --format-version 1")', id="metadata"),
        pytest.param(
            'run("cargo llvm-cov report --json")', id="llvm-cov-report"
        ),
        pytest.param('run("cargo llvm-cov show-env")', id="llvm-cov-show-env"),
        pytest.param('run(f"cargo +{NIGHTLY} pup --version")', id="a-probe"),
        pytest.param('run("cargo public-api --version")', id="a-tool-probe"),
        pytest.param(
            'Exit("cargo public-api: failed to render")', id="a-message"
        ),
        pytest.param(
            'HINT = "run cargo build -v to see why"', id="cargo-mid-text"
        ),
        pytest.param('ARGV = ("cargo", "--version")', id="a-version-tuple"),
        pytest.param(
            '''
            def build():
                """cargo build compiles the server."""
            ''',
            id="a-docstring",
        ),
    ],
)
def test_a_text_that_compiles_nothing_is_not_an_invocation(source):
    assert _invocations(source) == []


def test_an_invocation_records_its_line_and_text():
    [invocation] = cargo_invocations('\n\nrun(f"cargo +{N} pup")\n')

    assert (invocation.line, invocation.text) == (3, "cargo +{} pup")
