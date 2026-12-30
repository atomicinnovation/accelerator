import textwrap
from collections import Counter

import pytest

from tests.unit.tasks.task_source_scan import (
    ConfigFilePath,
    ConfigOverride,
    InterpolatedWord,
    LiteralWord,
    SourceWord,
    TomlSetting,
    UnreadableValue,
    build_environment_merges,
    cargo_invocations,
    config_overrides,
    environment_assignments,
    runner_bypasses,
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


def _override(source: str) -> ConfigOverride:
    [override] = config_overrides(textwrap.dedent(source))
    return override


def _profile(text: str) -> TomlSetting:
    return TomlSetting(text, key=tuple(text.partition("=")[0].split(".")))


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(
            'ARGS = ("cargo", "build", "--config", "profile.release.lto=true")',
            id="a-tuple",
        ),
        pytest.param(
            'ARGS = ["cargo", "build", "--config", "profile.release.lto=true"]',
            id="a-list",
        ),
        pytest.param(
            "ARGS = (*shipped.arguments, "
            '"--config", "profile.release.lto=true")',
            id="a-starred-tuple",
        ),
        pytest.param(
            'ARGS = ("build", "--config=profile.release.lto=true")',
            id="a-joined-element",
        ),
        pytest.param(
            'run("cargo build --config profile.release.lto=true")',
            id="a-command-string",
        ),
        pytest.param(
            "run(\"cargo build --config 'profile.release.lto=true'\")",
            id="a-shell-quoted-value",
        ),
        pytest.param(
            'run(f"cargo build {flags} --config profile.release.lto=true")',
            id="an-f-string-whose-constant-part-holds-the-override",
        ),
        pytest.param(
            """
            SETTING = "profile.release.lto=true"
            ARGS = ("build", "--config", SETTING)
            """,
            id="a-module-constant",
        ),
        pytest.param(
            'run("jj", "--config", "profile.release.lto=true")',
            id="call-arguments",
        ),
        pytest.param(
            """
            CONFIG_FLAG = "--config"
            run("cargo", CONFIG_FLAG, "profile.release.lto=true")
            """,
            id="a-flag-named-by-a-module-constant",
        ),
    ],
)
def test_each_override_form_is_read_once_as_a_profile_setting(source):
    override = _override(source)

    assert override.value == _profile("profile.release.lto=true")
    assert override.value.table == "profile"


def test_an_f_string_override_reads_its_interpolation_as_braces():
    override = _override('run(f"cargo build --config profile.{name}.lto=true")')

    assert override.value == TomlSetting(
        "profile.{}.lto=true", key=("profile", "{}", "lto")
    )


@pytest.mark.parametrize(
    ("value", "key"),
    [
        ('"profile".release.lto=true', ("profile", "release", "lto")),
        ("'profile'.release.lto=true", ("profile", "release", "lto")),
        ("profile . release.lto=true", ("profile", "release", "lto")),
        ("profile={release={lto=true}}", ("profile",)),
        ("profiler.x=1", ("profiler", "x")),
        (
            'target."cfg(unix)".rustflags=["-Cx"]',
            ("target", "cfg(unix)", "rustflags"),
        ),
    ],
    ids=[
        "double-quoted",
        "single-quoted",
        "spaced-dots",
        "inline-table",
        "profiler",
        "quoted-target",
    ],
)
def test_a_toml_key_is_read_segment_by_segment(value, key):
    override = _override(f"ARGS = ('--config', {value!r})")

    assert override.value == TomlSetting(value, key=key)


@pytest.mark.parametrize(
    "source",
    [
        pytest.param('ARGS = ("--config", setting)', id="a-local-variable"),
        pytest.param('run(f"--config={setting}")', id="a-joined-f-string"),
        pytest.param('run(f"--config {setting}")', id="a-spaced-f-string"),
        pytest.param(
            'ARGS = ("--config", f"{setting}")', id="an-f-string-element"
        ),
        pytest.param(
            'ARGS = ("--config", "profile." + key)', id="a-concatenation"
        ),
        pytest.param('ARGS = ("build", "--config")', id="a-trailing-flag"),
        pytest.param(
            """
            arguments.append("--config")
            arguments.append("profile.release.lto=true")
            """,
            id="a-flag-appended-alone",
        ),
        pytest.param(
            'arguments.insert(0, "--config")', id="a-flag-inserted-alone"
        ),
        pytest.param('run("cargo build --config")', id="a-string-ending-it"),
        pytest.param(
            'run(f"cargo build --config {section}.release.lto=true")',
            id="an-interpolated-first-segment",
        ),
        pytest.param(
            'run(f"cargo build --config \'{setting}")', id="an-unclosed-quote"
        ),
    ],
)
def test_an_override_whose_value_cannot_be_read_is_unreadable(source):
    assert isinstance(_override(source).value, UnreadableValue)


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(
            'ARGS = ["jj", "--config", "git.colocate=false", "git", "init"]',
            id="jj-literal",
        ),
        pytest.param(
            'ARGS = ["jj", "--config", '
            "f\"git.colocate={'true' if colocate else 'false'}\"]",
            id="jj-f-string",
        ),
    ],
)
def test_a_jj_override_sets_the_git_table(source):
    assert _override(source).value.table == "git"


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(
            'run("npx playwright test --config playwright.docker.config.ts")',
            id="playwright",
        ),
        pytest.param(
            'raise Exit("pass --config only in tests")', id="a-refusal-message"
        ),
    ],
)
def test_a_value_without_a_setting_is_a_config_file_path(source):
    assert isinstance(_override(source).value, ConfigFilePath)


@pytest.mark.parametrize(
    "source",
    [
        pytest.param('run("claude --config-dir ~/.probe")', id="config-dir"),
        pytest.param(
            '''
            def build():
                """Runs cargo --config profile.release.lto=true."""
            ''',
            id="a-docstring",
        ),
        pytest.param('found = "--config" in arguments', id="a-membership"),
        pytest.param(
            'found = argument.startswith("--config=")', id="a-prefix-test"
        ),
        pytest.param(
            'where = arguments.index("--config")', id="an-index-lookup"
        ),
    ],
)
def test_naming_the_flag_is_no_override(source):
    assert config_overrides(textwrap.dedent(source)) == []


def test_an_override_records_its_line_and_command_words():
    override = _override(
        "\n\nARGS = (*shipped.arguments, '-p', 'canary', '--target-dir',"
        " str(CANARY_DIR), f'--x={y}', '--config',"
        " 'profile.release.debug-assertions=true')\n"
    )
    words = override.command

    assert override.line == 3
    assert words.passes("--target-dir", SourceWord("str(CANARY_DIR)"))
    assert words.passes("-p", LiteralWord("canary"))
    assert not words.passes("-p", LiteralWord("other"))
    assert words.values_of("-p") == (LiteralWord("canary"),)
    assert words.contains(SourceWord("*shipped.arguments"))
    assert words.contains(InterpolatedWord("--x={}"))
    assert words.words_starting("--target") == (LiteralWord("--target-dir"),)


def test_a_command_strings_words_are_its_shell_words():
    words = _override(
        'run("cargo build -p canary --config profile.release.lto=true")'
    ).command

    assert words.passes("-p", LiteralWord("canary"))


def test_every_fact_of_a_source_comes_from_one_parse(parses):
    source = 'env = {"RUSTFLAGS": ""}\nrun("cargo build")\n'

    for _ in range(2):
        environment_assignments(source)
        build_environment_merges(source)
        cargo_invocations(source)
        config_overrides(source)
        runner_bypasses(source)

    assert parses == Counter({source: 1})


SOURCE_WITH_EVERY_FACT = (
    'env = {"RUSTFLAGS": ""}\n'
    "parse_build_environment(text)\n"
    'run("cargo build --config profile.release.lto=true")\n'
    "import invoke\n"
    'invoke.run("x")\n'
)


@pytest.mark.parametrize(
    "scan",
    [
        environment_assignments,
        build_environment_merges,
        cargo_invocations,
        config_overrides,
        runner_bypasses,
    ],
)
def test_a_scan_hands_each_caller_its_own_list(scan):
    expected = scan(SOURCE_WITH_EVERY_FACT)
    scan(SOURCE_WITH_EVERY_FACT).clear()

    assert expected
    assert scan(SOURCE_WITH_EVERY_FACT) == expected


def _bypasses(source: str) -> list[str]:
    return [
        bypass.description
        for bypass in runner_bypasses(textwrap.dedent(source))
    ]


@pytest.mark.parametrize(
    ("source", "description"),
    [
        pytest.param(
            "from invoke import Context\nContext()",
            "builds a Context",
            id="a-context",
        ),
        pytest.param(
            "import invoke\ninvoke.Context()",
            "builds a Context",
            id="a-qualified-context",
        ),
        pytest.param(
            "from invoke import Context as Ctx\nCtx()",
            "builds a Context",
            id="an-aliased-context",
        ),
        pytest.param(
            "from invoke.context import Context as Ctx\nCtx()",
            "builds a Context",
            id="an-aliased-context-from-its-module",
        ),
        pytest.param(
            'import invoke\ninvoke.run("x")',
            "calls invoke.run",
            id="invoke-run",
        ),
        pytest.param(
            'import invoke as inv\ninv.run("x")',
            "calls invoke.run",
            id="an-aliased-invoke-run",
        ),
        pytest.param(
            "from invoke import run",
            "imports run from invoke",
            id="run-imported",
        ),
        pytest.param(
            "from invoke import run as execute",
            "imports run from invoke",
            id="run-imported-under-an-alias",
        ),
    ],
)
def test_each_way_round_the_tasks_runner_is_a_bypass(source, description):
    assert _bypasses(source) == [description]


@pytest.mark.parametrize(
    "source",
    [
        pytest.param('context.run("x")', id="the-tasks-context"),
        pytest.param(
            'import subprocess\nsubprocess.run(["x"])', id="subprocess-run"
        ),
        pytest.param("from invoke import Context, task", id="a-type-import"),
        pytest.param(
            'import invoke as inv\ninv.task(lambda c: c.run("x"))',
            id="another-invoke-call",
        ),
    ],
)
def test_running_through_the_tasks_context_is_no_bypass(source):
    assert _bypasses(source) == []


def test_a_bypass_records_its_line():
    [bypass] = runner_bypasses("\n\nimport invoke as inv\ninv.run('x')\n")

    assert bypass.line == 4
