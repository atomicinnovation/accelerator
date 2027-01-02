from pathlib import Path

from invoke import Context, Exit, Result, task

from tasks.shared.cargo import run_cargo
from tasks.shared.cargo_command import CargoCommand
from tasks.shared.paths import CLI_DIR
from tasks.shared.rust import RUST_NIGHTLY

# The crates whose surface is a deliverable rather than whatever happened to be
# `pub`: every domain crate, plus the shared libraries every layer builds
# against. For a domain crate this pairs with cargo-pup — pup constrains what it
# may import inward, this pin constrains what it exposes outward.
#
# Every entry is a directory name that is also the package name, which the
# snapshot path and the `-p` argument both rely on.
_PINNED_CRATES = (
    "adf",
    "collaboration",
    "config",
    "corpus",
    "declarations",
    "design",
    "design-declarations",
    "document",
    "http-client",
    "kernel",
    "markdown",
    "migrate",
    "network",
    "remote-projection",
    "research",
    "research-declarations",
    "store",
    "tracker",
    "tracker-support",
    "unicode-text",
    "vcs",
    "views",
    "work",
)

_ADAPTER = (
    "an adapter: its surface is a construction API for one composition root, "
    "not a contract siblings build against, and it changes with the technology "
    "it wraps rather than with the domain"
)
_COMPOSITION_ROOT = (
    "a composition root: it owns a binary, and its library surface exists only "
    "to be wired up by its own main"
)
_TEST_SUPPORT = (
    "test support: consumed only by other crates' test targets, where a"
    " widened surface is caught by the tests that use it failing to compile"
)

_EXEMPT_MEMBERS = {
    "config-adapters": _ADAPTER,
    "design-adapters": _ADAPTER,
    "research-adapters": _ADAPTER,
    "research-views": _ADAPTER,
    "corpus-adapters": _ADAPTER,
    "migrate-adapters": _ADAPTER,
    "vcs-adapters": _ADAPTER,
    "work-adapters": _ADAPTER,
    "linear-client": (
        f"{_ADAPTER}. The mirror of jira-client: a provider surface one"
        " composition root wires, tracking Linear's API rather than the domain"
    ),
    "shortcut-client": (
        f"{_ADAPTER}. The third provider surface beside jira-client and"
        " linear-client, tracking Shortcut's API rather than the domain"
    ),
    "jira-client": (
        f"{_ADAPTER}. The provider surface it exposes is what one composition"
        " root wires, and it tracks Jira's API rather than the domain"
    ),
    "github": (
        f"{_ADAPTER}. Named for the forge rather than as"
        " collaboration-adapters, but that is what it is"
    ),
    "collaboration-cli": _COMPOSITION_ROOT,
    "jira-cli": _COMPOSITION_ROOT,
    "linear-cli": _COMPOSITION_ROOT,
    "shortcut-cli": _COMPOSITION_ROOT,
    "corpus-cli": _COMPOSITION_ROOT,
    "design-cli": _COMPOSITION_ROOT,
    "research-cli": _COMPOSITION_ROOT,
    "migrate-cli": _COMPOSITION_ROOT,
    "vcs-cli": _COMPOSITION_ROOT,
    "work-cli": _COMPOSITION_ROOT,
    "launcher": (
        f"{_COMPOSITION_ROOT}. Its dispatch surface is pinned instead by the"
        " fourteen-point registration guard and the bootstrap tests"
    ),
    "verify": "a bin-only crate: it exposes no library surface at all",
    "visualiser/server": (
        f"{_COMPOSITION_ROOT}. Its contract with the outside world is the HTTP"
        " API, held by the server's own integration and E2E suites"
    ),
    "process": (
        "a two-function primitive over one syscall per platform: its contract"
        " is the epoch value itself, held by the fixture-replayed arithmetic"
        " tests and by the identity semantics each caller builds on top"
    ),
    "lease": (
        "a hold and an observe over flock: its contract is the kernel lock"
        " held, covered by its own lock-observation tests and by every"
        " reclaimer that probes it. Its one cross-crate constant,"
        " LOWEST_LEASE_DESCRIPTOR, is enforced by a compile-time assertion in"
        " its consumer"
    ),
    "test-loopback-seam": (
        "two macros that expand in their caller: its contract is the release"
        " guard and marker they emit there, held by the seamed binaries'"
        " release-guard tests and the seam's structural test"
    ),
    "test-loopback-canary": (
        "a never-shipped binary with no library surface: its contract is the"
        " marker the seam emits in it, held by the release-guard lane and the"
        " release path's cross-compiled canary scan"
    ),
    "http-test-support": _TEST_SUPPORT,
    "graphql-test-support": _TEST_SUPPORT,
    "tracker-test-support": _TEST_SUPPORT,
    "vcs-test-support": _TEST_SUPPORT,
    "cli-test-support": _TEST_SUPPORT,
}


def _snapshot(crate: str) -> Path:
    return CLI_DIR / crate / "tests" / "fixtures" / "public-api.txt"


def _render(context: Context, crate: str) -> Result:
    # Runs on RUST_NIGHTLY for one reason: rustdoc emits its JSON only there.
    # function-parameter-names is load-bearing, not cosmetic — without it a
    # same-typed parameter swap (e.g. create's title/body) renders identically
    # and the pin would not catch it.
    return run_cargo(
        context,
        CargoCommand(
            ("public-api",),
            (
                "--omit",
                "blanket-impls,auto-trait-impls",
                "--include",
                "function-parameter-names",
                "-p",
                crate,
            ),
            toolchain=RUST_NIGHTLY,
            manifest=None,
        ),
        cwd=CLI_DIR,
        warn=True,
        hide="out",
    )


@task
def check(context: Context) -> None:
    """Pin each crate's public API against its committed snapshot.

    Provisioning is guaranteed by the mise `depends` edge on
    deps:install:public-api, which pulls the nightly in behind it. Reads rustdoc
    JSON, so the pin is immune to source formatting and catches a derive
    semantically, as the impls it generates.
    """
    for crate in _PINNED_CRATES:
        snapshot = _snapshot(crate)
        if not snapshot.exists() or not snapshot.read_text().strip():
            raise Exit(
                f"{snapshot} is missing or empty — regenerate it with "
                "`mise run public-api:update` only after a deliberate, "
                "reviewed surface change",
                code=1,
            )
        result = _render(context, crate)
        if result.exited != 0:
            raise Exit(
                f"cargo public-api: failed to render {crate}'s surface",
                code=1,
            )
        if result.stdout != snapshot.read_text():
            raise Exit(
                f"{crate}'s public API has drifted from {snapshot} — "
                "review the diff and, if intentional, run "
                "`mise run public-api:update`",
                code=1,
            )


@task
def update(context: Context) -> None:
    """Regenerate every pinned crate's public-API snapshot."""
    for crate in _PINNED_CRATES:
        result = _render(context, crate)
        if result.exited != 0:
            raise Exit(
                f"cargo public-api: failed to render {crate}'s surface",
                code=1,
            )
        snapshot = _snapshot(crate)
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        snapshot.write_text(result.stdout)
