from pathlib import Path

import pytest

from tasks.shared.unexecutable_build_script import UnexecutableBuildScript
from tests.support.cargo_build_script_failures import (
    A_BINARY_RATHER_THAN_A_BUILD_SCRIPT,
    A_BUILD_SCRIPT_EXITING_126_ITSELF,
    A_COMPILE_ERROR,
    A_SHELL_MESSAGE_FOR_ANOTHER_FILE,
    AN_EXEC_FORMAT_ERROR,
    OTHER_EXIT_STATUSES,
    REAL_CARGOS_PROBE_BUILD_SCRIPT,
    REAL_CARGOS_STDERR_FOR_AN_INJECTED_BUILD_SCRIPT,
    THE_SIGNATURE_WITHOUT_THE_CUSTOM_BUILD_COMMAND_HEADER,
    UNEXECUTABLE_VISUALISER_BUILD_SCRIPT,
    VISUALISER_BUILD_SCRIPT,
)


def test_the_failed_runs_error_names_the_visualisers_build_script():
    assert UnexecutableBuildScript.reported_in(
        UNEXECUTABLE_VISUALISER_BUILD_SCRIPT
    ) == UnexecutableBuildScript(
        package="accelerator-visualiser", path=Path(VISUALISER_BUILD_SCRIPT)
    )


def test_a_build_script_exiting_126_by_itself_is_not_recognised():
    assert (
        UnexecutableBuildScript.reported_in(A_BUILD_SCRIPT_EXITING_126_ITSELF)
        is None
    )


def test_a_shell_message_for_another_file_is_not_recognised():
    assert (
        UnexecutableBuildScript.reported_in(A_SHELL_MESSAGE_FOR_ANOTHER_FILE)
        is None
    )


@pytest.mark.parametrize(
    "stderr", OTHER_EXIT_STATUSES.values(), ids=OTHER_EXIT_STATUSES.keys()
)
def test_another_exit_status_is_not_recognised(stderr):
    assert UnexecutableBuildScript.reported_in(stderr) is None


def test_a_compile_error_is_not_recognised():
    assert UnexecutableBuildScript.reported_in(A_COMPILE_ERROR) is None


def test_an_exec_format_error_is_not_recognised():
    assert UnexecutableBuildScript.reported_in(AN_EXEC_FORMAT_ERROR) is None


def test_a_binary_rather_than_a_build_script_is_not_recognised():
    assert (
        UnexecutableBuildScript.reported_in(A_BINARY_RATHER_THAN_A_BUILD_SCRIPT)
        is None
    )


def test_the_signature_without_the_custom_build_command_header_is_ignored():
    assert (
        UnexecutableBuildScript.reported_in(
            THE_SIGNATURE_WITHOUT_THE_CUSTOM_BUILD_COMMAND_HEADER
        )
        is None
    )


def test_the_signature_is_found_among_other_output():
    stderr = (
        "   Compiling serde v1.0.0\nwarning: unused import\n"
        + UNEXECUTABLE_VISUALISER_BUILD_SCRIPT
        + "warning: build failed, waiting for other jobs to finish...\n"
    )

    script = UnexecutableBuildScript.reported_in(stderr)

    assert script is not None
    assert script.path == Path(VISUALISER_BUILD_SCRIPT)


def test_the_signature_is_found_after_another_failing_build_script():
    stderr = (
        A_BUILD_SCRIPT_EXITING_126_ITSELF + UNEXECUTABLE_VISUALISER_BUILD_SCRIPT
    )

    assert UnexecutableBuildScript.reported_in(
        stderr
    ) == UnexecutableBuildScript(
        package="accelerator-visualiser", path=Path(VISUALISER_BUILD_SCRIPT)
    )


def test_real_cargos_stderr_for_an_injected_build_script_is_recognised():
    assert UnexecutableBuildScript.reported_in(
        REAL_CARGOS_STDERR_FOR_AN_INJECTED_BUILD_SCRIPT
    ) == UnexecutableBuildScript(
        package="probe", path=Path(REAL_CARGOS_PROBE_BUILD_SCRIPT)
    )
