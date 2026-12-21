import os
from collections.abc import Callable
from pathlib import Path

from tasks.shared.dev_binary_claims import claim_or_exit, overridden_or_claimed


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def accelerator_env(
    *,
    corpus_bin: bool = False,
    claim: Callable[[str], Path] = claim_or_exit,
) -> dict[str, str]:
    """Return the ACCELERATOR_BIN/ACCELERATOR_PLUGIN_ROOT overlay.

    Repointed production shell scripts read config through
    ``"${ACCELERATOR_BIN:-$PLUGIN_ROOT/bin/accelerator}" config …``. This
    overlay is layered onto a child process via ``context.run(env=...)`` — it is
    *not* written into this process's environment — so it keeps a subtree's
    suites on the compiled binary rather than the signed-release bootstrap with
    no global side effect. ACCELERATOR_PLUGIN_ROOT is included for template
    lookup: the suites invoke the launcher directly, bypassing the bootstrap
    that would otherwise export it.

    The binaries are claimed copies of what the ``build:cli:dev`` mise
    dependency of the test tasks built, so build ordering lives in the task
    graph rather than in an ad-hoc cargo call here, and a concurrent cargo
    build cannot pull them out from under the suites. A caller-supplied
    ACCELERATOR_BIN/ACCELERATOR_PLUGIN_ROOT (a stub or a release build) is
    honoured.

    ``corpus_bin=True`` additionally sets ACCELERATOR_CORPUS_BIN, the
    launcher's dev-only ``accelerator corpus ...`` dispatch override — needed
    by suites that drive `accelerator corpus frontmatter validate`/`linkage
    extract` through the real launcher rather than the `corpus-cli` crate's
    own golden tests (which invoke the compiled binary directly and never go
    through dispatch).
    """
    env = {
        "ACCELERATOR_BIN": overridden_or_claimed(
            "accelerator", override="ACCELERATOR_BIN", claim=claim
        ),
        "ACCELERATOR_PLUGIN_ROOT": os.environ.get(
            "ACCELERATOR_PLUGIN_ROOT", str(repo_root())
        ),
    }
    if corpus_bin:
        env["ACCELERATOR_CORPUS_BIN"] = overridden_or_claimed(
            "accelerator-corpus",
            override="ACCELERATOR_CORPUS_BIN",
            claim=claim,
        )
    return env
