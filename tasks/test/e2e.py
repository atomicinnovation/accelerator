import os
import shlex
import sys
from collections.abc import Callable

from invoke import Context, Exit, task

from tasks.shared.dev.host_server import run_against_host_server
from tasks.shared.paths import CLI_TARGET_DIR, FRONTEND, SERVER
from tasks.shared.playwright import (
    BROWSER_LOCALE,
    CHROMIUM_CHANNEL,
    E2E_LANG,
    PLAYWRIGHT_PLATFORM,
    playwright_image,
    resolved_playwright_version,
)
from tasks.shared.ports import free_port
from tasks.shared.selection import Selection
from tasks.test.filters import (
    PLAYWRIGHT_DOCKER_FILTER_HELP,
    PLAYWRIGHT_HOST_FILTER_HELP,
    PLAYWRIGHT_REPORTER_NAMING_EACH_TEST,
    command_line,
    nothing_selected_when_playwright_finds_no_tests,
    npm_test_script_arguments,
    selection_from,
)

SERVER_BIN = CLI_TARGET_DIR / "debug/accelerator-visualiser"
MUTABLE_FIXTURE_SET = (
    SERVER / "tests/fixtures/meta/research/topics/llm-agent-planning"
)
MUTABLE_SET_MOUNT = "/mutable-set"


@task(help={"filter_": PLAYWRIGHT_HOST_FILTER_HELP})
def visualiser(context: Context, filter_: str | None = None) -> None:
    """E2E tests for the visualiser (Playwright).

    Requires build.frontend and build.server to have run first.
    When invoked via `mise run test:e2e:visualiser`, those build tasks
    are declared as dependencies and run automatically.
    """
    selection = selection_from(filter_)
    with nothing_selected_when_playwright_finds_no_tests(
        selection, "test:e2e:visualiser"
    ):
        context.run(
            command_line(
                f"npm --prefix {FRONTEND} run test:e2e",
                npm_test_script_arguments(
                    PLAYWRIGHT_REPORTER_NAMING_EACH_TEST,
                    selection.playwright(),
                ),
            ),
            env=playwright_environment(free_port=free_port),
        )


def playwright_environment(free_port: Callable[[], int]) -> dict[str, str]:
    """Environment for one Playwright run of the visualiser specs.

    The health port is allocated per run so concurrent checkouts each get
    their own: a fixed port either fails to bind or, outside CI, lets
    Playwright adopt another checkout's server.
    """
    return {
        "ACCELERATOR_VISUALISER_BIN": str(SERVER_BIN),
        "E2E_HEALTH_PORT": str(free_port()),
    }


_UNFILTERED = Selection()


def docker_visual_command(
    base_url: str,
    image: str,
    update: bool,
    cache_deps: bool = False,
    selection: Selection = _UNFILTERED,
    host_owner: tuple[int, int] | None = None,
) -> str:
    """Assemble the `docker run` command for the visual-regression specs.

    Returned as a single ``shlex.join``-ed string so nested-quote bugs are
    designed out and the unit tests assert on discrete tokens.

    Beyond the frontend, exactly one fixture directory is mounted, read-write:
    the topic-research set a view deletes a member from while it is open. The
    container still runs as root, which its `npm ci` bootstrap needs, so the
    host's uid and gid travel with it and teardown hands every restored file
    back to the host.
    """
    uid, gid = host_owner or (os.getuid(), os.getgid())
    pw = (
        "npx playwright test --config playwright.docker.config.ts "
        f"{PLAYWRIGHT_REPORTER_NAMING_EACH_TEST} --project visual-regression"
    )
    pw = command_line(
        pw, "--update-snapshots" if update else "", selection.playwright()
    )
    # No locale-gen: C.UTF-8 is pre-generated in every Playwright image and the
    # rendering locale is Chromium's explicit en-US (see
    # tasks/shared/playwright.py).
    bootstrap = f"npm ci && {pw}"
    # Either an anonymous mask (default, ephemeral, always correct) or a named
    # volume keyed to the resolved Playwright version (opt-in --cache-deps) so a
    # cached node_modules can never outlive a Playwright bump.
    node_modules_volume = (
        f"pw-node-modules-{resolved_playwright_version()}:/work/node_modules"
        if cache_deps
        else "/work/node_modules"
    )
    args = [
        "docker", "run", "--rm",
        f"--platform={PLAYWRIGHT_PLATFORM}", "--ipc=host",
        "--add-host=host.docker.internal:host-gateway",
        # Mount the frontend dir and the one mutable set (least privilege): the
        # container needs the specs/config/baselines, not the whole repo. The
        # host server runs outside the container and is reached over BASE_URL,
        # so .e2e-port is never read inside it.
        "-v", f"{FRONTEND}:/work",
        # Mask node_modules so the container's Linux-native binaries never
        # clobber the host tree (anonymous by default; named iff --cache-deps).
        "-v", node_modules_volume,
        "-v", f"{MUTABLE_FIXTURE_SET}:{MUTABLE_SET_MOUNT}",
        "-w", "/work",
        "-e", "CI=1",
        "-e", f"BASE_URL={base_url}",
        "-e", f"CHROMIUM_CHANNEL={CHROMIUM_CHANNEL}",
        "-e", f"PLAYWRIGHT_LOCALE={BROWSER_LOCALE}",
        "-e", f"LANG={E2E_LANG}",
        "-e", f"LC_ALL={E2E_LANG}",
        "-e", f"E2E_MUTABLE_SET_DIR={MUTABLE_SET_MOUNT}",
        "-e", f"E2E_HOST_UID={uid}",
        "-e", f"E2E_HOST_GID={gid}",
        image,
        "bash", "-c", bootstrap,
    ]  # fmt: skip
    return shlex.join(args)


@task(help={"filter_": PLAYWRIGHT_DOCKER_FILTER_HELP})
def visualiser_docker(
    context: Context,
    update: bool = False,
    cache_deps: bool = False,
    filter_: str | None = None,
) -> None:
    """Run the visual-regression specs in the pinned Playwright Docker image.

    Only Chromium is containerised: the committed baseline is a function of what
    Chromium renders, so the Rust server runs on the *host* (as in CI) and the
    container reaches it over `host.docker.internal`. `--network=host` is
    deliberately not used locally — under Colima it joins the Lima VM namespace,
    not the macOS host.

    `--update` regenerates the canonical Linux baseline set. `--cache-deps`
    persists node_modules in a named volume across runs to skip the (slow,
    emulated) `npm ci` each iteration; the default anonymous mask is used
    otherwise for correctness.
    """
    selection = selection_from(filter_)
    mise_task = (
        "test:e2e:visualiser:docker:update"
        if update
        else "test:e2e:visualiser:docker"
    )

    # Fail fast with an actionable message if Docker is unavailable, BEFORE
    # spending up to 60s bringing up the host server (and before leaving one
    # started). `docker info` is a cheap daemon-reachability probe.
    if context.run("docker info", hide=True, warn=True).failed:
        raise Exit(
            "Docker daemon not reachable — start Docker Desktop / Colima and "
            "retry. See cli/visualiser/frontend/README.md "
            "(Visual-Regression Baselines).",
            code=1,
        )

    # The mise tasks declare build:server:dev as a dependency, but a direct
    # `invoke` call (e.g. for --cache-deps) bypasses it — so check explicitly.
    if not SERVER_BIN.exists():
        raise Exit(
            f"Server binary not found at {SERVER_BIN} — run "
            "`mise run build:server:dev` first (or use the mise tasks).",
            code=1,
        )

    def on_ready(port: str) -> None:
        with nothing_selected_when_playwright_finds_no_tests(
            selection, mise_task
        ):
            context.run(
                docker_visual_command(
                    base_url=f"http://host.docker.internal:{port}",
                    image=playwright_image(),
                    update=update,
                    cache_deps=cache_deps,
                    selection=selection,
                ),
                # Live Docker/npm output locally; piped (no PTY) on the
                # headless CI runner so the container exit code is reliably
                # propagated.
                pty=sys.stdout.isatty(),
            )

    run_against_host_server(server_bin=SERVER_BIN, on_ready=on_ready)
