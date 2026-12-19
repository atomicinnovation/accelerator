from pathlib import Path

import pytest

from tasks.shared.cargo_command import (
    CargoCommand,
    MessageFormat,
    cargo_environment,
    cargo_message,
)
from tasks.shared.paths import CLI_DIR, CLI_WORKSPACE_CARGO_TOML, REPO_ROOT


def test_renders_the_toolchain_subcommand_manifest_and_arguments():
    command = CargoCommand(
        ("nextest", "run"), ("--workspace",), toolchain="nightly"
    )

    assert command.argv() == (
        "cargo",
        "+nightly",
        "nextest",
        "run",
        "--manifest-path",
        str(CLI_WORKSPACE_CARGO_TOML),
        "--workspace",
    )


def test_a_command_run_by_its_directory_renders_no_manifest_or_target():
    command = CargoCommand(
        ("pup",),
        toolchain="nightly-2026-01-22",
        builds_into=Path(".pup"),
        manifest=None,
    )

    assert command.argv() == ("cargo", "+nightly-2026-01-22", "pup")


def test_a_message_format_goes_before_the_argument_separator():
    command = CargoCommand(("test",), ("--locked", "--", "--nocapture"))

    formatted = command.with_message_format(MessageFormat.CARGO)

    assert formatted.argv()[-4:] == (
        "--locked",
        "--message-format=json-render-diagnostics",
        "--",
        "--nocapture",
    )


def test_a_message_format_ends_the_arguments_without_a_separator():
    command = CargoCommand(("nextest", "run"), ("--workspace",))

    formatted = command.with_message_format(MessageFormat.FORWARDED)

    assert formatted.argv()[-2:] == (
        "--workspace",
        "--cargo-message-format=json-render-diagnostics",
    )


@pytest.mark.parametrize(
    ("command", "environment", "cwd", "expected"),
    [
        pytest.param(
            CargoCommand(("pup",), builds_into=Path(".pup"), manifest=None),
            {},
            CLI_DIR,
            CLI_DIR / ".pup",
            id="builds-into-relative-to-cwd",
        ),
        pytest.param(
            CargoCommand(("build",), ("--target-dir", "cli/target/guard")),
            {"CARGO_TARGET_DIR": "elsewhere"},
            REPO_ROOT,
            CLI_DIR / "target/guard",
            id="target-dir-argument",
        ),
        pytest.param(
            CargoCommand(("build",), ("--target-dir=cli/target/guard",)),
            {},
            REPO_ROOT,
            CLI_DIR / "target/guard",
            id="target-dir-argument-with-equals",
        ),
        pytest.param(
            CargoCommand(("build",)),
            {"CARGO_TARGET_DIR": "cli/target/llvm-cov-target"},
            REPO_ROOT,
            CLI_DIR / "target/llvm-cov-target",
            id="cargo-target-dir",
        ),
        pytest.param(
            CargoCommand(
                ("build",), manifest=CLI_DIR / "visualiser/server/Cargo.toml"
            ),
            {},
            REPO_ROOT,
            CLI_DIR / "target",
            id="member-manifest",
        ),
        pytest.param(
            CargoCommand(("build",)),
            {},
            REPO_ROOT,
            CLI_DIR / "target",
            id="workspace-default",
        ),
        pytest.param(
            CargoCommand(("build",), manifest=None),
            {},
            CLI_DIR / "visualiser/server",
            CLI_DIR / "target",
            id="workspace-of-the-cwd",
        ),
    ],
)
def test_resolves_the_directory_a_build_writes_into(
    command, environment, cwd, expected
):
    assert command.target_directory(environment, cwd) == expected


def test_a_target_dir_after_the_separator_is_not_cargos(tmp_path: Path):
    command = CargoCommand(("test",), ("--", "--target-dir", "ignored"))

    assert command.target_directory({}, REPO_ROOT) == CLI_DIR / "target"


def test_a_build_outside_any_workspace_writes_beside_its_manifest(
    tmp_path: Path,
):
    (tmp_path / "Cargo.toml").write_text('[package]\nname = "probe"\n')
    command = CargoCommand(("check",), manifest=tmp_path / "Cargo.toml")

    assert command.target_directory({}, REPO_ROOT) == tmp_path / "target"


def test_refuses_a_tool_directory_beside_a_target_dir_argument():
    with pytest.raises(ValueError, match="--target-dir"):
        CargoCommand(("pup",), ("--target-dir", "x"), builds_into=Path(".pup"))


TOKENS = {
    "GH_TOKEN": "gh",
    "GITHUB_TOKEN": "github",
    "MISE_GITHUB_TOKEN": "mise",
}


def test_the_cargo_environment_overlays_the_callers_on_the_base():
    environment = cargo_environment(
        {"PATH": "/bin", "CARGO_TARGET_DIR": "a"}, {"CARGO_TARGET_DIR": "b"}
    )

    assert environment == {"PATH": "/bin", "CARGO_TARGET_DIR": "b"}


def test_the_cargo_environment_holds_no_job_token():
    environment = cargo_environment({**TOKENS, "PATH": "/bin"}, TOKENS)

    assert environment == {"PATH": "/bin"}


def test_reads_a_cargo_message_from_a_json_line():
    assert cargo_message('{"reason":"build-finished"}') == {
        "reason": "build-finished"
    }


def test_reads_a_cargo_message_through_a_carriage_return_and_colours():
    line = '\x1b[0m\x1b[?25h{"reason":"build-finished"}\r'

    assert cargo_message(line) == {"reason": "build-finished"}


@pytest.mark.parametrize(
    "line",
    [
        "   Compiling serde v1.0.0",
        "\x1b[1m\x1b[32m   Compiling\x1b[0m serde v1.0.0\r",
        "[1, 2]",
        "{not json",
        "",
    ],
)
def test_a_line_that_is_no_json_object_is_no_cargo_message(line):
    assert cargo_message(line) is None


def test_reads_a_cargo_message_drawn_over_a_progress_bar():
    line = (
        "\x1b[1m\x1b[36m    Building\x1b[0m [=>   ] 1/11: memchr\r"
        '\x1b[K{"reason":"build-finished"}\r'
    )

    assert cargo_message(line) == {"reason": "build-finished"}
