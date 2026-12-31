"""The two assembly stages for one platform, over the repository's anchors."""

from pathlib import Path

from tasks.shared.paths import KEYS_DIR, PINS_TOML, PLAYWRIGHT_PACKAGE_JSON
from tasks.shared.targets import Platform
from tasks.shared.vendor import assemble, upstream


def verify_inputs(
    platform: Platform, inputs: Path, *, pins: Path = PINS_TOML
) -> None:
    upstream.verify_upstream_inputs(
        platform=platform,
        staging_dir=inputs,
        package_json=PLAYWRIGHT_PACKAGE_JSON,
        keys_dir=KEYS_DIR,
        pins_path=pins,
    )


def assemble_archives(
    platform: Platform,
    *,
    inputs: Path,
    staging: Path,
    archives: Path,
    pins: Path = PINS_TOML,
) -> None:
    assemble.assemble_tree_artifacts(
        playwright_tarball=next(inputs.glob("playwright-core-*.tgz")),
        node_tarball=next(inputs.glob("node-v*.tar.gz")),
        chromium_archive=next(inputs.glob("chromium-headless-shell-*.zip")),
        platform=platform,
        staging_dir=staging,
        dist_dir=archives,
        spec_builder=assemble.default_spec_builder,
        run_smoke=False,
        pins_path=pins,
    )
