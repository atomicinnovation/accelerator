from tasks import pup
from tasks.lint import cli as lint_cli
from tasks.lint import server as lint_server
from tasks.test import integration as test_integration

# Tasks that only *compile* the server, so the placeholder index.html is
# enough. Measured from a dist-less tree: each of these fails in `build.rs`
# without it, which is what a fresh clone now looks like. `test:unit:cli` and
# the two cargo-deny tasks are deliberately absent — measured to pass without
# any dist at all.
STUB_GATED_TASKS = {
    "lint:server:check": ("lint.server.check", lint_server.check),
    "lint:server:fix": ("lint.server.fix", lint_server.fix),
    "lint:cli:check": ("lint.cli.check", lint_cli.check),
    "lint:cli:fix": ("lint.cli.fix", lint_cli.fix),
    "pup:check": ("pup.check", pup.check),
    "test:integration:pup": ("test.integration.pup", test_integration.pup),
    "test:integration:tracker-contract": (
        "test.integration.tracker-contract",
        test_integration.tracker_contract,
    ),
}
