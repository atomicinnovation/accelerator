"""Stderr cargo prints when a build fails, real and nearly the signature."""

RUNNER_CHECKOUT = "/Users/runner/work/accelerator/accelerator"
VISUALISER = "accelerator-visualiser v1.24.0-pre.141"
VISUALISER_BUILD_SCRIPT = (
    f"{RUNNER_CHECKOUT}/cli/target/debug/build/"
    "accelerator-visualiser-810b309f653ba0ba/build-script-build"
)

PROBE = "probe v0.1.0 (/tmp/probe)"
PROBE_BUILD_SCRIPT = (
    "/tmp/probe/target/debug/build/probe-0123456789abcdef/build-script-build"
)
REAL_CARGOS_PROBE_BUILD_SCRIPT = (
    "/tmp/probe/target/debug/build/probe-9721a0742c5bb649/build-script-build"
)


def the_shell_could_not_execute(path: str) -> str:
    return f"{path}: {path}: cannot execute binary file"


def failed_build_script(
    crate: str, script: str, status: str, stderr: str
) -> str:
    return (
        f"error: failed to run custom build command for `{crate}`\n"
        "\n"
        "Caused by:\n"
        f"  process didn't exit successfully: `{script}` ({status})\n"
        "  --- stderr\n"
        f"  {stderr}\n"
    )


UNEXECUTABLE_VISUALISER_BUILD_SCRIPT = (
    f"   Compiling {VISUALISER} ({RUNNER_CHECKOUT}/cli/visualiser/server)\n"
    + failed_build_script(
        f"{VISUALISER} ({RUNNER_CHECKOUT}/cli/visualiser/server)",
        VISUALISER_BUILD_SCRIPT,
        "exit status: 126",
        the_shell_could_not_execute(VISUALISER_BUILD_SCRIPT),
    )
)

REAL_CARGOS_STDERR_FOR_AN_INJECTED_BUILD_SCRIPT = (
    f"   Compiling {PROBE}\n"
    + failed_build_script(
        PROBE,
        REAL_CARGOS_PROBE_BUILD_SCRIPT,
        "exit status: 126",
        the_shell_could_not_execute(REAL_CARGOS_PROBE_BUILD_SCRIPT),
    )
)

UNEXECUTABLE_PROBE_BUILD_SCRIPT = failed_build_script(
    PROBE,
    PROBE_BUILD_SCRIPT,
    "exit status: 126",
    the_shell_could_not_execute(PROBE_BUILD_SCRIPT),
)

A_BUILD_SCRIPT_EXITING_126_ITSELF = failed_build_script(
    PROBE, PROBE_BUILD_SCRIPT, "exit status: 126", "refusing to configure"
)

A_SHELL_MESSAGE_FOR_ANOTHER_FILE = failed_build_script(
    PROBE,
    PROBE_BUILD_SCRIPT,
    "exit status: 126",
    the_shell_could_not_execute("/tmp/other"),
)

OTHER_EXIT_STATUSES = {
    status: failed_build_script(
        PROBE,
        PROBE_BUILD_SCRIPT,
        status,
        the_shell_could_not_execute(PROBE_BUILD_SCRIPT),
    )
    for status in (
        "exit status: 1",
        "exit status: 101",
        "exit status: 127",
        "signal: 9, SIGKILL: kill",
    )
}

A_COMPILE_ERROR = (
    f"   Compiling {PROBE}\n"
    "error[E0425]: cannot find value `missing` in this scope\n"
    " --> src/lib.rs:1:13\n"
    "error: could not compile `probe` (lib) due to 1 previous error\n"
)

AN_EXEC_FORMAT_ERROR = (
    f"error: failed to run custom build command for `{PROBE}`\n"
    "\n"
    "Caused by:\n"
    f"  could not execute process `{PROBE_BUILD_SCRIPT}` (never executed)\n"
    "\n"
    "Caused by:\n"
    "  Exec format error (os error 8)\n"
)

PROBE_BINARY = "/tmp/probe/target/debug/probe-0123456789abcdef"
A_BINARY_RATHER_THAN_A_BUILD_SCRIPT = failed_build_script(
    PROBE,
    PROBE_BINARY,
    "exit status: 126",
    the_shell_could_not_execute(PROBE_BINARY),
)

THE_SIGNATURE_WITHOUT_THE_CUSTOM_BUILD_COMMAND_HEADER = "\n".join(
    line
    for line in UNEXECUTABLE_VISUALISER_BUILD_SCRIPT.splitlines()
    if "failed to run custom build command" not in line
)

NEAR_MISSES = {
    "a build script exiting 126 itself": A_BUILD_SCRIPT_EXITING_126_ITSELF,
    "a shell message for another file": A_SHELL_MESSAGE_FOR_ANOTHER_FILE,
    **{
        f"a build script ending with {status}": stderr
        for status, stderr in OTHER_EXIT_STATUSES.items()
    },
    "a compile error": A_COMPILE_ERROR,
    "an exec format error": AN_EXEC_FORMAT_ERROR,
    "a binary rather than a build script": A_BINARY_RATHER_THAN_A_BUILD_SCRIPT,
    "no custom build command header": (
        THE_SIGNATURE_WITHOUT_THE_CUSTOM_BUILD_COMMAND_HEADER
    ),
}
