"""Regression coverage for the cargo-pup architecture lane.

Needs the nightly lane, so it lives in its own directory and runs only in
check-architecture (never the test roll-up). Proves the inward-dependency
rule's discriminating power against a probe workspace laid out like the real
cli/ (pup.ron at the workspace root, a version::core domain module plus an
adapters module and a shared kernel crate in member crates), mirroring the
shape of the shipped cli/pup.ron rule that matches `launcher::version::core`.

Contract confirmed against cargo-pup 0.1.8 on the pinned nightly: a
`severity: Error` RestrictImports violation compiles-errors and exits 101,
printing `... is not allowed ...` and naming the rule that applied it. The
bare CLI gates by exit code, so no assert_lints wrapper is needed.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tasks.shared.cargo_metadata import workspace_packages
from tasks.shared.rust import RUST_NIGHTLY

REPO_ROOT = Path(__file__).resolve().parents[3]
CLI_DIR = REPO_ROOT / "cli"
CLI_PUP_RON = CLI_DIR / "pup.ron"

# cargo-pup colours its output even when piped; strip SGR escapes before
# asserting on the text.
_ANSI = re.compile(r"\x1b\[[0-9;]*m")

_CARGO = shutil.which("cargo")
_CARGO_PUP = shutil.which("cargo-pup")

_WORKSPACE_MANIFEST = """\
[workspace]
resolver = "2"
members = ["probe", "kernel"]
"""

_PROBE_MANIFEST = """\
[package]
name = "pup-probe"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
kernel = { path = "../kernel" }
"""

_KERNEL_MANIFEST = """\
[package]
name = "kernel"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

# A two-module kernel: the shared error taxonomy plus one infrastructure module,
# so the probe can exercise both sides of the narrowed allowance.
_KERNEL_LIB = "pub mod logging;\n\npub struct Error;\n"
_KERNEL_LOGGING = "pub fn noop() -> u8 {\n    0\n}\n"

_PROBE_LIB = "pub mod adapters;\npub mod version;\n"
_PROBE_ADAPTERS = "pub struct Client;\n"
_VERSION_MOD = "pub mod core;\n"

# core importing an adapter — the inward-dependency violation.
_CORE_ADAPTER_VIOLATION = (
    "use crate::adapters::Client;\n\npub fn make() -> Client {\n    Client\n}\n"
)
# core importing only its own subtree — compliant (positive control).
_CORE_COMPLIANT = "pub fn make() -> u8 {\n    0\n}\n"
# core importing the shared kernel error taxonomy — permitted by the narrowed
# allowance.
_DOMAIN_KERNEL_ERROR = (
    "use kernel::Error;\n\npub fn make() -> Option<Error> {\n    None\n}\n"
)
# core importing a kernel infrastructure module — rejected: the allowance is
# narrowed to kernel::Error, not the whole kernel crate.
_CORE_KERNEL_INFRA = (
    "use kernel::logging;\n\npub fn make() -> u8 {\n    logging::noop()\n}\n"
)

# Same rule SHAPE as the shipped cli/pup.ron, retargeted at the probe's module,
# including the narrowed kernel::Error allowance.
_PROBE_PUP_RON = """\
(
    lints: [
        Module((
            name: "version_core_imports_only_permitted",
            matches: Module("^pup_probe::version::core($|::)"),
            rules: [
                RestrictImports(
                    allowed_only: Some([
                        "^(std|core|alloc)(::|$)",
                        "^kernel::Error(::|$)",
                        "^crate::version::core(::|$)",
                    ]),
                    denied: None,
                    severity: Error,
                ),
            ],
        )),
    ],
)
"""


def _in_ci() -> bool:
    return bool(os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"))


def _require_tools() -> None:
    missing = [
        name
        for name, path in (("cargo", _CARGO), ("cargo-pup", _CARGO_PUP))
        if path is None
    ]
    if not missing:
        return
    message = f"tools not on PATH: {', '.join(missing)}"
    if _in_ci():
        pytest.fail(f"{message} — pup provisioning regression in CI")
    pytest.skip(message)


def _pup(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["cargo", f"+{RUST_NIGHTLY}", "pup", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def _write_probe(root: Path, core_body: str) -> None:
    (root / "Cargo.toml").write_text(_WORKSPACE_MANIFEST)
    (root / "pup.ron").write_text(_PROBE_PUP_RON)

    probe_src = root / "probe/src"
    (probe_src / "version").mkdir(parents=True, exist_ok=True)
    (root / "probe/Cargo.toml").write_text(_PROBE_MANIFEST)
    (probe_src / "lib.rs").write_text(_PROBE_LIB)
    (probe_src / "adapters.rs").write_text(_PROBE_ADAPTERS)
    (probe_src / "version/mod.rs").write_text(_VERSION_MOD)
    (probe_src / "version/core.rs").write_text(core_body)

    kernel_src = root / "kernel/src"
    kernel_src.mkdir(parents=True, exist_ok=True)
    (root / "kernel/Cargo.toml").write_text(_KERNEL_MANIFEST)
    (kernel_src / "lib.rs").write_text(_KERNEL_LIB)
    (kernel_src / "logging.rs").write_text(_KERNEL_LOGGING)


def test_core_importing_adapter_is_rejected(tmp_path: Path) -> None:
    _require_tools()
    _write_probe(tmp_path, _CORE_ADAPTER_VIOLATION)
    result = _pup(cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    # The confirmed contract: non-zero exit AND a message naming the rule, so a
    # tool that logged-but-exited-zero would fail this test rather than pass it.
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert "version_core_imports_only_permitted" in output, output


def test_compliant_core_passes(tmp_path: Path) -> None:
    # Positive control: a permitted layout evaluates and passes, so a green run
    # means "evaluated and allowed", not "evaluated nothing" (a rule whose
    # module scope silently matched nothing).
    _require_tools()
    _write_probe(tmp_path, _CORE_COMPLIANT)
    result = _pup(cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


def test_core_importing_kernel_error_passes(tmp_path: Path) -> None:
    # The narrowed allowance permits the shared error taxonomy.
    _require_tools()
    _write_probe(tmp_path, _DOMAIN_KERNEL_ERROR)
    result = _pup(cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


def test_core_importing_kernel_infra_is_rejected(tmp_path: Path) -> None:
    # The narrowing bites: kernel::logging is infrastructure, not the taxonomy.
    # A whole-kernel allowance would pass this; the scoped one rejects it.
    _require_tools()
    _write_probe(tmp_path, _CORE_KERNEL_INFRA)
    result = _pup(cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert "version_core_imports_only_permitted" in output, output


def test_real_cli_pup_ron_loads() -> None:
    # Guards the shipped config: print-modules parses cli/pup.ron and exits 0,
    # so a malformed RON edit fails here.
    _require_tools()
    result = _pup("print-modules", cwd=CLI_DIR)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# Unlike the version/launch probes above (which retarget a rule of the same
# SHAPE at a synthetic module), these drive the SHIPPED cli/pup.ron via
# --pup-config against a workspace whose crate is literally named `config`, so
# the whole-crate `^config($|::)` regex is exercised directly: a typo in the
# shipped rule (or its deletion) makes these fail, where a self-contained probe
# RON would not.

_CONFIG_WORKSPACE = """\
[workspace]
resolver = "2"
members = ["config", "adapters"]
"""

_CONFIG_MANIFEST = """\
[package]
name = "config"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
adapters = { path = "../adapters" }
"""

_ADAPTERS_MANIFEST = """\
[package]
name = "adapters"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

_CONFIG_LIB = "pub mod service;\npub struct Marker;\n"
_ADAPTERS_LIB = "pub struct Client;\n"

# A dependency-free `config` crate, for probes that only need it as an allowed
# import target.
_CONFIG_MANIFEST_MIN = """\
[package]
name = "config"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

# A service module importing an adapter crate — the outbound violation.
_DOMAIN_SERVICE_VIOLATION = (
    "use adapters::Client;\n\npub fn make() -> Client {\n    Client\n}\n"
)
# A service module importing one std:: path and one crate:: path — compliant
# (positive control). It carries both imports because a control with no `use`
# statement proves only that nothing was rejected, exercising neither of the two
# anchors every domain rule shares.
_DOMAIN_SERVICE_COMPLIANT = (
    "use std::path::Path;\n\n"
    "use crate::Marker;\n\n"
    "pub fn make(path: &Path) -> (usize, Marker) {\n"
    "    (path.as_os_str().len(), Marker)\n"
    "}\n"
)


def _write_config_probe(root: Path, service_body: str) -> None:
    (root / "Cargo.toml").write_text(_CONFIG_WORKSPACE)

    config_src = root / "config/src"
    config_src.mkdir(parents=True, exist_ok=True)
    (root / "config/Cargo.toml").write_text(_CONFIG_MANIFEST)
    (config_src / "lib.rs").write_text(_CONFIG_LIB)
    (config_src / "service.rs").write_text(service_body)

    adapters_src = root / "adapters/src"
    adapters_src.mkdir(parents=True, exist_ok=True)
    (root / "adapters/Cargo.toml").write_text(_ADAPTERS_MANIFEST)
    (adapters_src / "lib.rs").write_text(_ADAPTERS_LIB)


def test_real_config_rule_rejects_a_service_importing_an_adapter(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_config_probe(tmp_path, _DOMAIN_SERVICE_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert "config_domain_imports_only_permitted" in output, output


def test_real_config_rule_passes_a_compliant_service(tmp_path: Path) -> None:
    # Positive control: a compliant config::service evaluates and passes under
    # the shipped rule, so a green run means "evaluated and allowed".
    _require_tools()
    _write_config_probe(tmp_path, _DOMAIN_SERVICE_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# config::service reaching the filesystem, a process, or the process
# environment directly — denied even though each sits inside the permitted
# std, so the credential ladder stays behind its ports.
_CONFIG_SERVICE_STD_IO_VIOLATIONS = (
    "use std::fs;\n\npub fn make() -> bool {\n"
    '    fs::metadata("x").is_ok()\n}\n',
    "use std::process::Command;\n\npub fn make() -> Command {\n"
    '    Command::new("bash")\n}\n',
    'use std::env;\n\npub fn make() -> bool {\n    env::var("X").is_ok()\n}\n',
)


@pytest.mark.parametrize("service_body", _CONFIG_SERVICE_STD_IO_VIOLATIONS)
def test_real_config_rule_rejects_direct_std_io(
    tmp_path: Path, service_body: str
) -> None:
    _require_tools()
    _write_config_probe(tmp_path, service_body)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "config_domain_imports_only_permitted" in output, output


# store is infrastructure and carries no inward rule of its own, so the
# whole-crate domain allowance (std / kernel::Error / crate) is what must keep a
# domain crate from importing it. Driven against a crate literally named
# `config` importing one literally named `store`, under the shipped rule.

_CONFIG_STORE_WORKSPACE = """\
[workspace]
resolver = "2"
members = ["config", "store"]
"""

_CONFIG_STORE_MANIFEST = """\
[package]
name = "config"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
store = { path = "../store" }
"""

_STORE_MANIFEST = """\
[package]
name = "store"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

_STORE_LIB = "pub struct Writer;\n"

# config::service importing the shared store crate — denied: the domain
# allowance is std / kernel::Error / crate, and store is none of them.
_CONFIG_SERVICE_STORE_VIOLATION = (
    "use store::Writer;\n\npub fn make() -> Writer {\n    Writer\n}\n"
)


def _write_config_store_probe(root: Path, service_body: str) -> None:
    (root / "Cargo.toml").write_text(_CONFIG_STORE_WORKSPACE)

    config_src = root / "config/src"
    config_src.mkdir(parents=True, exist_ok=True)
    (root / "config/Cargo.toml").write_text(_CONFIG_STORE_MANIFEST)
    (config_src / "lib.rs").write_text(_CONFIG_LIB)
    (config_src / "service.rs").write_text(service_body)

    store_src = root / "store/src"
    store_src.mkdir(parents=True, exist_ok=True)
    (root / "store/Cargo.toml").write_text(_STORE_MANIFEST)
    (store_src / "lib.rs").write_text(_STORE_LIB)


def test_real_config_rule_rejects_a_domain_crate_importing_store(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_config_store_probe(tmp_path, _CONFIG_SERVICE_STORE_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert "config_domain_imports_only_permitted" in output, output


# The launcher's config_command hexagon may name only the config domain and its
# own subtree. Driven against a crate literally named `accelerator` (so the
# `^accelerator::config_command` regex is exercised directly) with a
# `config_command` module, under the shipped cli/pup.ron. Two violations are
# load-bearing: importing a sibling launcher module (`crate::launch::outbound`)
# and importing the composition-root adapter crate (`config_adapters`) — the
# latter is what the injected-ports seam depends on and what a bare `^config`
# allowance would wrongly admit.

_ACCEL_WORKSPACE = """\
[workspace]
resolver = "2"
members = ["accelerator", "config", "config-adapters"]
"""

_ACCEL_MANIFEST = """\
[package]
name = "accelerator"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
config = { path = "../config" }
config-adapters = { path = "../config-adapters" }
"""

_CONFIG_ADAPTERS_MANIFEST = """\
[package]
name = "config-adapters"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

_ACCEL_LIB = "pub mod config_command;\npub mod launch;\n"
_ACCEL_LAUNCH_MOD = "pub mod outbound;\n"
_ACCEL_LAUNCH_OUTBOUND = "pub struct Resolver;\n"
_CONFIG_ADAPTERS_LIB = "pub struct FileConfigStore;\n"

# config_command importing a sibling launcher module — the seam-eroding import.
_CONFIG_COMMAND_LAUNCH_VIOLATION = (
    "use crate::launch::outbound::Resolver;\n\n"
    "pub fn make() -> Resolver {\n    Resolver\n}\n"
)
# config_command importing the adapter crate directly — the load-bearing
# prohibition a bare `^config` allowance would wrongly admit.
_CONFIG_COMMAND_ADAPTERS_VIOLATION = (
    "use config_adapters::FileConfigStore;\n\n"
    "pub fn make() -> FileConfigStore {\n    FileConfigStore\n}\n"
)
# config_command importing the config domain — compliant (positive control).
_CONFIG_COMMAND_COMPLIANT = (
    "use config::Key;\n\npub fn make() -> Option<Key> {\n    None\n}\n"
)


def _write_config_command_probe(root: Path, command_body: str) -> None:
    (root / "Cargo.toml").write_text(_ACCEL_WORKSPACE)

    accel_src = root / "accelerator/src"
    (accel_src / "config_command").mkdir(parents=True, exist_ok=True)
    (accel_src / "launch").mkdir(parents=True, exist_ok=True)
    (root / "accelerator/Cargo.toml").write_text(_ACCEL_MANIFEST)
    (accel_src / "lib.rs").write_text(_ACCEL_LIB)
    (accel_src / "config_command/mod.rs").write_text(command_body)
    (accel_src / "launch/mod.rs").write_text(_ACCEL_LAUNCH_MOD)
    (accel_src / "launch/outbound.rs").write_text(_ACCEL_LAUNCH_OUTBOUND)

    config_src = root / "config/src"
    config_src.mkdir(parents=True, exist_ok=True)
    (root / "config/Cargo.toml").write_text(_CONFIG_MANIFEST_MIN)
    (config_src / "lib.rs").write_text("pub struct Key;\n")

    adapters_src = root / "config-adapters/src"
    adapters_src.mkdir(parents=True, exist_ok=True)
    (root / "config-adapters/Cargo.toml").write_text(_CONFIG_ADAPTERS_MANIFEST)
    (adapters_src / "lib.rs").write_text(_CONFIG_ADAPTERS_LIB)


def test_config_command_rule_rejects_importing_a_launch_module(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_config_command_probe(tmp_path, _CONFIG_COMMAND_LAUNCH_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "config_command_may_not_import_adapters_or_launch" in output, output


def test_config_command_rule_rejects_importing_config_adapters(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_config_command_probe(tmp_path, _CONFIG_COMMAND_ADAPTERS_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "config_command_may_not_import_adapters_or_launch" in output, output


def test_config_command_rule_passes_a_compliant_module(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_config_command_probe(tmp_path, _CONFIG_COMMAND_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# The library-backed VCS adapter's rule is the only shipped rule pairing
# `allowed_only` with `denied`, because the thing it prohibits (std::process)
# sits *inside* the permitted std. Driven against a crate literally named
# `vcs-adapters` with a `library` module, under the shipped cli/pup.ron, so a
# rename of the real module makes these fail.
#
# The grouped-import case pins behaviour rather than asserting a preference:
# cargo-pup resolves `use a::{b, c}` to an empty module name, which an
# allowed_only list rejects. That is why the real module writes one single-item
# `use` per import, and this test is what would notice the constraint lifting.

_VCS_WORKSPACE = """\
[workspace]
resolver = "2"
members = ["vcs-adapters"]
"""

_VCS_ADAPTERS_MANIFEST = """\
[package]
name = "vcs-adapters"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

_VCS_ADAPTERS_LIB = "pub mod library;\n"

# The prohibition the deny clause exists for: std::process is inside the
# permitted std, so the permit list alone would admit it.
_LIBRARY_SPAWNS = (
    "use std::process::Command;\n\npub fn make() -> Command {\n"
    '    Command::new("git")\n}\n'
)
# Single-item imports from the permit list — compliant (positive control).
_LIBRARY_COMPLIANT = (
    "use std::path::Path;\nuse std::path::PathBuf;\n\n"
    "pub fn make(p: &Path) -> PathBuf {\n    p.to_path_buf()\n}\n"
)
# A grouped import of two permitted items, which cargo-pup resolves to an empty
# module name and the permit list therefore rejects.
_LIBRARY_GROUPED = (
    "use std::path::{Path, PathBuf};\n\n"
    "pub fn make(p: &Path) -> PathBuf {\n    p.to_path_buf()\n}\n"
)


def _write_vcs_library_probe(root: Path, library_body: str) -> None:
    (root / "Cargo.toml").write_text(_VCS_WORKSPACE)
    src = root / "vcs-adapters/src"
    src.mkdir(parents=True, exist_ok=True)
    (root / "vcs-adapters/Cargo.toml").write_text(_VCS_ADAPTERS_MANIFEST)
    (src / "lib.rs").write_text(_VCS_ADAPTERS_LIB)
    (src / "library.rs").write_text(library_body)


def test_vcs_library_rule_rejects_importing_std_process(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_vcs_library_probe(tmp_path, _LIBRARY_SPAWNS)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    # "is denied" rather than "is not allowed": the deny clause is what fires,
    # proving it wins over the permit list on overlap.
    assert "is denied" in output, output
    assert "vcs_adapters_library_reads_in_process" in output, output


def test_vcs_library_rule_passes_single_item_imports(tmp_path: Path) -> None:
    # Positive control: a green run means "evaluated and allowed", not a rule
    # whose module scope silently matched nothing.
    _require_tools()
    _write_vcs_library_probe(tmp_path, _LIBRARY_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


def test_vcs_library_rule_rejects_a_grouped_import(tmp_path: Path) -> None:
    _require_tools()
    _write_vcs_library_probe(tmp_path, _LIBRARY_GROUPED)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert "vcs_adapters_library_reads_in_process" in output, output


# The work-adapters filesystem rule is driven against a crate literally named
# `work-adapters` with a `filesystem` module, under the shipped cli/pup.ron.
# The compliant control imports `kernel::Error`, the discovery port's error
# type, so a narrowing of the allowance back to std/work/crate makes it fail.

_WORK_ADAPTERS_WORKSPACE = """\
[workspace]
resolver = "2"
members = ["work-adapters", "kernel", "vcs"]
"""

_WORK_ADAPTERS_MANIFEST = """\
[package]
name = "work-adapters"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
kernel = { path = "../kernel" }
vcs = { path = "../vcs" }
"""

_VCS_MANIFEST = """\
[package]
name = "vcs"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

_WORK_ADAPTERS_LIB = "pub mod filesystem;\n"
_VCS_LIB = "pub struct Probe;\n"

_FILESYSTEM_IMPORTS_VCS = (
    "use vcs::Probe;\n\npub fn make() -> Probe {\n    Probe\n}\n"
)
_FILESYSTEM_IMPORTS_KERNEL_ERROR = (
    "use kernel::Error;\n\npub fn make() -> Option<Error> {\n    None\n}\n"
)


def _write_work_adapters_filesystem_probe(
    root: Path, filesystem_body: str
) -> None:
    (root / "Cargo.toml").write_text(_WORK_ADAPTERS_WORKSPACE)

    adapters_src = root / "work-adapters/src"
    adapters_src.mkdir(parents=True, exist_ok=True)
    (root / "work-adapters/Cargo.toml").write_text(_WORK_ADAPTERS_MANIFEST)
    (adapters_src / "lib.rs").write_text(_WORK_ADAPTERS_LIB)
    (adapters_src / "filesystem.rs").write_text(filesystem_body)

    kernel_src = root / "kernel/src"
    kernel_src.mkdir(parents=True, exist_ok=True)
    (root / "kernel/Cargo.toml").write_text(_KERNEL_MANIFEST)
    (kernel_src / "lib.rs").write_text(_KERNEL_LIB)
    (kernel_src / "logging.rs").write_text(_KERNEL_LOGGING)

    vcs_src = root / "vcs/src"
    vcs_src.mkdir(parents=True, exist_ok=True)
    (root / "vcs/Cargo.toml").write_text(_VCS_MANIFEST)
    (vcs_src / "lib.rs").write_text(_VCS_LIB)


def test_work_adapters_filesystem_rule_rejects_importing_vcs(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_work_adapters_filesystem_probe(tmp_path, _FILESYSTEM_IMPORTS_VCS)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert "work_adapters_filesystem_reads_in_process" in output, output


def test_work_adapters_filesystem_rule_permits_kernel_error(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_work_adapters_filesystem_probe(
        tmp_path, _FILESYSTEM_IMPORTS_KERNEL_ERROR
    )
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# The tracker domain rule is driven against a workspace whose crates are
# literally named `tracker` and `work`, so the shipped `^tracker($|::)` regex is
# exercised directly. The violation is the one the crate exists to prevent: a
# port crate reaching for the lifecycle domain would make every provider client
# depend on it transitively.

_TRACKER_WORKSPACE = """\
[workspace]
resolver = "2"
members = ["tracker", "work"]
"""

_TRACKER_MANIFEST = """\
[package]
name = "tracker"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
work = { path = "../work" }
"""

_WORK_MANIFEST = """\
[package]
name = "work"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

_TRACKER_LIB = "pub mod port;\n\npub struct Marker;\n"
_WORK_LIB = "pub struct WorkItem;\n"

_TRACKER_PORT_VIOLATION = (
    "use work::WorkItem;\n\npub fn make() -> WorkItem {\n    WorkItem\n}\n"
)
_TRACKER_PORT_COMPLIANT = (
    "use std::path::Path;\n\n"
    "use crate::Marker;\n\n"
    "pub fn make(path: &Path) -> (usize, Marker) {\n"
    "    (path.as_os_str().len(), Marker)\n"
    "}\n"
)


def _write_tracker_probe(root: Path, port_body: str) -> None:
    (root / "Cargo.toml").write_text(_TRACKER_WORKSPACE)

    tracker_src = root / "tracker/src"
    tracker_src.mkdir(parents=True, exist_ok=True)
    (root / "tracker/Cargo.toml").write_text(_TRACKER_MANIFEST)
    (tracker_src / "lib.rs").write_text(_TRACKER_LIB)
    (tracker_src / "port.rs").write_text(port_body)

    work_src = root / "work/src"
    work_src.mkdir(parents=True, exist_ok=True)
    (root / "work/Cargo.toml").write_text(_WORK_MANIFEST)
    (work_src / "lib.rs").write_text(_WORK_LIB)


def test_real_tracker_rule_rejects_importing_the_work_domain(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_tracker_probe(tmp_path, _TRACKER_PORT_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert "tracker_domain_imports_only_permitted" in output, output


def test_real_tracker_rule_permits_std_and_crate_imports(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_tracker_probe(tmp_path, _TRACKER_PORT_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# The network domain rule is driven against a workspace whose crates are
# literally named `network` and `serde`, so the shipped `^network($|::)` regex
# is exercised directly. The violation is a serialisation dependency creeping
# into a vocabulary every downstream context would then inherit.

_NETWORK_WORKSPACE = """\
[workspace]
resolver = "2"
members = ["network", "serde"]
"""

_NETWORK_MANIFEST = """\
[package]
name = "network"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
serde = { path = "../serde" }
"""

_NETWORK_LIB = "pub mod host;\n\npub struct Marker;\n"

_NETWORK_HOST_VIOLATION = (
    "use serde::Extra;\n\npub fn make() -> Extra {\n    Extra\n}\n"
)
_NETWORK_HOST_COMPLIANT = (
    "use std::net::IpAddr;\n\n"
    "use crate::Marker;\n\n"
    "pub fn make(address: IpAddr) -> (bool, Marker) {\n"
    "    (address.is_loopback(), Marker)\n"
    "}\n"
)


def _write_network_probe(root: Path, host_body: str) -> None:
    (root / "Cargo.toml").write_text(_NETWORK_WORKSPACE)

    network_src = root / "network/src"
    network_src.mkdir(parents=True, exist_ok=True)
    (root / "network/Cargo.toml").write_text(_NETWORK_MANIFEST)
    (network_src / "lib.rs").write_text(_NETWORK_LIB)
    (network_src / "host.rs").write_text(host_body)

    serde_src = root / "serde/src"
    serde_src.mkdir(parents=True, exist_ok=True)
    (root / "serde/Cargo.toml").write_text(_extra_crate_manifest("serde"))
    (serde_src / "lib.rs").write_text(_EXTRA_CRATE_LIB)


def test_real_network_rule_rejects_importing_serde(tmp_path: Path) -> None:
    _require_tools()
    _write_network_probe(tmp_path, _NETWORK_HOST_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert "network_domain_imports_only_permitted" in output, output


def test_real_network_rule_permits_std_net_imports(tmp_path: Path) -> None:
    _require_tools()
    _write_network_probe(tmp_path, _NETWORK_HOST_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# The tracker-test-support import rule is driven against a workspace whose
# crates are literally named `tracker-test-support` and `work`, so the
# hyphen-to-underscore matcher is exercised directly. The compliant control must
# actually import `tracker`: a matcher that silently resolves nothing would pass
# an import-free control.

_TRACKER_TEST_SUPPORT_WORKSPACE = """\
[workspace]
resolver = "2"
members = ["tracker-test-support", "tracker", "work"]
"""

_TRACKER_TEST_SUPPORT_MANIFEST = """\
[package]
name = "tracker-test-support"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
tracker = { path = "../tracker" }
work = { path = "../work" }
"""

_TRACKER_TEST_SUPPORT_LIB_VIOLATION = (
    "use work::WorkItem;\n\npub fn make() -> WorkItem {\n    WorkItem\n}\n"
)
_TRACKER_TEST_SUPPORT_LIB_COMPLIANT = (
    "use tracker::ExternalId;\n\n"
    "pub fn make() -> ExternalId {\n    ExternalId::new(String::new())\n}\n"
)


def _write_tracker_test_support_probe(root: Path, lib_body: str) -> None:
    (root / "Cargo.toml").write_text(_TRACKER_TEST_SUPPORT_WORKSPACE)

    support_src = root / "tracker-test-support/src"
    support_src.mkdir(parents=True, exist_ok=True)
    (root / "tracker-test-support/Cargo.toml").write_text(
        _TRACKER_TEST_SUPPORT_MANIFEST
    )
    (support_src / "lib.rs").write_text(lib_body)

    tracker_src = root / "tracker/src"
    tracker_src.mkdir(parents=True, exist_ok=True)
    (root / "tracker/Cargo.toml").write_text(_TRACKER_MANIFEST_MIN)
    (tracker_src / "lib.rs").write_text(_TRACKER_LIB_MIN)

    work_src = root / "work/src"
    work_src.mkdir(parents=True, exist_ok=True)
    (root / "work/Cargo.toml").write_text(_WORK_MANIFEST)
    (work_src / "lib.rs").write_text(_WORK_LIB)


_TRACKER_MANIFEST_MIN = """\
[package]
name = "tracker"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

_TRACKER_LIB_MIN = (
    "pub struct ExternalId(String);\n\n"
    "impl ExternalId {\n"
    "    #[must_use]\n"
    "    pub const fn new(value: String) -> Self {\n"
    "        Self(value)\n"
    "    }\n"
    "}\n"
)


def test_tracker_test_support_rule_rejects_importing_the_work_domain(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_tracker_test_support_probe(
        tmp_path, _TRACKER_TEST_SUPPORT_LIB_VIOLATION
    )
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert "tracker_test_support_imports_only_permitted" in output, output


def test_tracker_test_support_rule_permits_importing_tracker(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_tracker_test_support_probe(
        tmp_path, _TRACKER_TEST_SUPPORT_LIB_COMPLIANT
    )
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# Each compliant control imports something real, so a matcher that resolved
# nothing could not pass it silently.

_SHARED_CRATE_WORKSPACE = """\
[workspace]
resolver = "2"
members = ["{crate}", "{dependency}"]
"""

_SHARED_CRATE_MANIFEST = """\
[package]
name = "{crate}"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
{dependency} = {{ path = "../{dependency}" }}
"""

_SHARED_CRATE_STUB_LIB = "pub struct Client;\n"

_SPAWN_VIOLATION = (
    "use std::process::Command;\n\n"
    'pub fn make() -> Command {\n    Command::new("jq")\n}\n'
)


def _client_from(module: str) -> str:
    return (
        f"use {module}::Client;\n\npub fn make() -> Client {{\n    Client\n}}\n"
    )


_PROJECTION_COMPLIANT = (
    "use std::collections::BTreeMap;\n\n"
    "pub fn make() -> BTreeMap<String, String> {\n"
    "    BTreeMap::new()\n"
    "}\n"
)
_MARKDOWN_COMPLIANT = (
    "use std::ops::Range;\n\npub fn make() -> Range<usize> {\n    0..1\n}\n"
)

_LEASE_COMPLIANT = (
    "use std::fs::OpenOptions;\n\n"
    "pub fn make() -> OpenOptions {\n"
    "    OpenOptions::new()\n"
    "}\n"
)


def _write_shared_crate_probe(
    root: Path, crate: str, lib_body: str, *, dependency: str = "reqwest"
) -> None:
    (root / "Cargo.toml").write_text(
        _SHARED_CRATE_WORKSPACE.format(crate=crate, dependency=dependency)
    )

    crate_src = root / crate / "src"
    crate_src.mkdir(parents=True, exist_ok=True)
    (root / crate / "Cargo.toml").write_text(
        _SHARED_CRATE_MANIFEST.format(crate=crate, dependency=dependency)
    )
    (crate_src / "lib.rs").write_text(lib_body)

    stub_src = root / dependency / "src"
    stub_src.mkdir(parents=True, exist_ok=True)
    (root / dependency / "Cargo.toml").write_text(
        _STUB_MANIFEST.format(crate=dependency)
    )
    (stub_src / "lib.rs").write_text(_SHARED_CRATE_STUB_LIB)


def test_remote_projection_rule_rejects_spawning(tmp_path: Path) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "remote-projection", _SPAWN_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "remote_projection_extracts_json_only" in output, output


def test_remote_projection_rule_permits_json_extraction(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shared_crate_probe(
        tmp_path, "remote-projection", _PROJECTION_COMPLIANT
    )
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


def test_http_client_rule_rejects_spawning(tmp_path: Path) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "http-client", _SPAWN_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "http_client_neither_spawns_nor_drives_hickory" in output, output


def test_http_client_rule_rejects_driving_hickory_itself(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shared_crate_probe(
        tmp_path,
        "http-client",
        _client_from("hickory_resolver"),
        dependency="hickory-resolver",
    )
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "http_client_neither_spawns_nor_drives_hickory" in output, output


def test_http_client_rule_permits_wrapping_reqwest(tmp_path: Path) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "http-client", _client_from("reqwest"))
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


def test_lease_rule_rejects_spawning(tmp_path: Path) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "lease", _SPAWN_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "lease_holds_leases_only" in output, output


def test_lease_rule_permits_locking(tmp_path: Path) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "lease", _LEASE_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


def test_markdown_rule_rejects_spawning(tmp_path: Path) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "markdown", _SPAWN_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "markdown_transforms_text_only" in output, output


def test_markdown_rule_permits_text_transformation(tmp_path: Path) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "markdown", _MARKDOWN_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


_FILESYSTEM_VIOLATION = (
    "use std::fs::read_to_string;\n\n"
    "pub fn make() -> String {\n"
    '    read_to_string("doc.json").unwrap_or_default()\n'
    "}\n"
)


_ENVIRONMENT_VIOLATION = (
    'use std::env;\n\npub fn make() -> bool {\n    env::var("X").is_ok()\n}\n'
)


@pytest.mark.parametrize(
    "violation", [_FILESYSTEM_VIOLATION, _ENVIRONMENT_VIOLATION]
)
def test_unicode_text_rule_rejects_reading_the_world(
    tmp_path: Path, violation: str
) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "unicode-text", violation)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "unicode_text_reads_no_world" in output, output


def test_unicode_text_rule_permits_text_facts(tmp_path: Path) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "unicode-text", _MARKDOWN_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


def test_adf_rule_rejects_reading_the_filesystem(tmp_path: Path) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "adf", _FILESYSTEM_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "adf_is_a_pure_codec" in output, output


def test_adf_rule_permits_in_memory_conversion(tmp_path: Path) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "adf", _PROJECTION_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


_SEAM_COMPLIANT = (
    "use std::hint::black_box;\n\n"
    'pub fn make() -> &\'static str {\n    black_box("MARKER")\n}\n'
)


def test_test_loopback_seam_rule_rejects_reading_the_filesystem(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shared_crate_probe(
        tmp_path, "test-loopback-seam", _FILESYSTEM_VIOLATION
    )
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "test_loopback_seam_names_a_marker_only" in output, output


def test_test_loopback_seam_rule_permits_keeping_a_marker(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "test-loopback-seam", _SEAM_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


def test_test_loopback_canary_rule_rejects_reading_the_filesystem(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shared_crate_probe(
        tmp_path, "test-loopback-canary", _FILESYSTEM_VIOLATION
    )
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "test_loopback_canary_keeps_a_marker_only" in output, output


def test_test_loopback_canary_rule_permits_keeping_a_marker(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "test-loopback-canary", _SEAM_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


def test_work_adapters_zero_spawn_rule_rejects_spawning(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "work-adapters", _SPAWN_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "work_adapters_is_zero_spawn" in output, output


def test_work_adapters_zero_spawn_rule_permits_std_imports(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "work-adapters", _PROJECTION_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# work-adapters reaches tracker body rules only through the tracker port, so
# the probe gives it each tracker's own crate to import. The compliant control
# imports their sibling, so a matcher that resolved nothing could not pass it
# silently.

_BODY_PORT_WORKSPACE = """\
[workspace]
resolver = "2"
members = [
    "work-adapters",
    "adf",
    "jira-client",
    "linear-client",
    "markdown",
    "shortcut-client",
    "tracker",
]
"""

_BODY_PORT_MANIFEST = """\
[package]
name = "work-adapters"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
adf = { path = "../adf" }
jira-client = { path = "../jira-client" }
linear-client = { path = "../linear-client" }
markdown = { path = "../markdown" }
shortcut-client = { path = "../shortcut-client" }
tracker = { path = "../tracker" }
"""

_BODY_PORT_STUB_MANIFEST = """\
[package]
name = "{crate}"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

_BODY_PORT_STUB_LIB = """\
pub fn render() -> String {
    String::new()
}

pub mod linear {
    pub fn render() -> String {
        String::new()
    }
}
"""


def _importing_render_from(module: str) -> str:
    return (
        f"use {module}::render;\n\n"
        "pub fn make() -> String {\n    render()\n}\n"
    )


def _write_body_port_probe(root: Path, lib_body: str) -> None:
    (root / "Cargo.toml").write_text(_BODY_PORT_WORKSPACE)
    adapters_src = root / "work-adapters/src"
    adapters_src.mkdir(parents=True, exist_ok=True)
    (root / "work-adapters/Cargo.toml").write_text(_BODY_PORT_MANIFEST)
    (adapters_src / "lib.rs").write_text(lib_body)
    for crate in (
        "adf",
        "jira-client",
        "linear-client",
        "markdown",
        "shortcut-client",
        "tracker",
    ):
        stub_src = root / crate / "src"
        stub_src.mkdir(parents=True, exist_ok=True)
        (root / crate / "Cargo.toml").write_text(
            _BODY_PORT_STUB_MANIFEST.format(crate=crate)
        )
        (stub_src / "lib.rs").write_text(_BODY_PORT_STUB_LIB)


@pytest.mark.parametrize(
    "module",
    [
        "adf",
        "jira_client",
        "linear_client",
        "markdown::linear",
        "shortcut_client",
    ],
)
def test_work_adapters_body_rule_rejects_importing_a_trackers_own_rules(
    tmp_path: Path,
    module: str,
) -> None:
    _require_tools()
    _write_body_port_probe(tmp_path, _importing_render_from(module))
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "work_adapters_reach_tracker_bodies_through_the_port" in output, (
        output
    )


def test_work_adapters_body_rule_permits_importing_the_tracker_port(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_body_port_probe(tmp_path, _importing_render_from("tracker"))
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


def test_vcs_adapters_zero_spawn_rule_rejects_spawning_outside_library(
    tmp_path: Path,
) -> None:
    # The probe writes into the crate root (module vcs_adapters), which the
    # module-scoped library rule never matches — so a firing here proves the
    # widened crate-wide reach, the whole point of the rule.
    _require_tools()
    _write_shared_crate_probe(tmp_path, "vcs-adapters", _SPAWN_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "vcs_adapters_is_zero_spawn" in output, output


def test_vcs_adapters_zero_spawn_rule_permits_std_imports(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "vcs-adapters", _PROJECTION_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# accelerator-vcs must stay free of config: it answers the launcher's tracking
# question for config files, so it is the one place a config edge would look
# natural. The probe crate depends on stubs of both config and vcs, so the
# compliant control imports a real sibling and a matcher that resolved nothing
# could not pass it.

_VCS_CLI_MANIFEST = """\
[package]
name = "accelerator-vcs"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
config = { path = "../config" }
vcs = { path = "../vcs" }
"""

_STUB_MANIFEST = """\
[package]
name = "{crate}"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

_VCS_CLI_CONFIG_VIOLATION = (
    "use config::ConfigService;\n\n"
    "pub fn make() -> ConfigService {\n    ConfigService\n}\n"
)
_VCS_CLI_COMPLIANT = (
    "use vcs::VcsKind;\n\npub fn make() -> VcsKind {\n    VcsKind\n}\n"
)


def _write_vcs_cli_probe(root: Path, lib_body: str) -> None:
    (root / "Cargo.toml").write_text(
        """\
[workspace]
resolver = "2"
members = ["accelerator-vcs", "config", "vcs"]
"""
    )
    probe_src = root / "accelerator-vcs/src"
    probe_src.mkdir(parents=True, exist_ok=True)
    (root / "accelerator-vcs/Cargo.toml").write_text(_VCS_CLI_MANIFEST)
    (probe_src / "lib.rs").write_text(lib_body)
    for crate, lib in [
        ("config", "pub struct ConfigService;\n"),
        ("vcs", "pub struct VcsKind;\n"),
    ]:
        stub_src = root / crate / "src"
        stub_src.mkdir(parents=True, exist_ok=True)
        (root / crate / "Cargo.toml").write_text(
            _STUB_MANIFEST.format(crate=crate)
        )
        (stub_src / "lib.rs").write_text(lib)


def test_vcs_cli_rule_rejects_importing_config(tmp_path: Path) -> None:
    _require_tools()
    _write_vcs_cli_probe(tmp_path, _VCS_CLI_CONFIG_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "vcs_cli_is_free_of_config" in output, output


def test_vcs_cli_rule_permits_importing_vcs(tmp_path: Path) -> None:
    _require_tools()
    _write_vcs_cli_probe(tmp_path, _VCS_CLI_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# accelerator-design depends on lease and process only for its warm-handover
# fixture bin, so both are in its graph and an import from its own sources
# would otherwise pass unnoticed. The compliant control imports
# design-adapters, through which the executor legitimately holds its leases.

_DESIGN_CLI_MANIFEST = """\
[package]
name = "accelerator-design"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
design-adapters = { path = "../design-adapters" }
lease = { path = "../lease" }
process = { path = "../process" }
"""

_DESIGN_CLI_LEASE_VIOLATION = (
    "use lease::SharedLease;\n\n"
    "pub fn make() -> SharedLease {\n    SharedLease\n}\n"
)
_DESIGN_CLI_PROCESS_VIOLATION = (
    "use process::Descriptors;\n\n"
    "pub fn make() -> Descriptors {\n    Descriptors\n}\n"
)
_DESIGN_CLI_COMPLIANT = (
    "use design_adapters::TreeLeases;\n\n"
    "pub fn make() -> TreeLeases {\n    TreeLeases\n}\n"
)


def _write_design_cli_probe(root: Path, lib_body: str) -> None:
    (root / "Cargo.toml").write_text(
        """\
[workspace]
resolver = "2"
members = ["accelerator-design", "design-adapters", "lease", "process"]
"""
    )
    probe_src = root / "accelerator-design/src"
    probe_src.mkdir(parents=True, exist_ok=True)
    (root / "accelerator-design/Cargo.toml").write_text(_DESIGN_CLI_MANIFEST)
    (probe_src / "lib.rs").write_text(lib_body)
    for crate, lib in [
        ("design-adapters", "pub struct TreeLeases;\n"),
        ("lease", "pub struct SharedLease;\n"),
        ("process", "pub struct Descriptors;\n"),
    ]:
        stub_src = root / crate / "src"
        stub_src.mkdir(parents=True, exist_ok=True)
        (root / crate / "Cargo.toml").write_text(
            _STUB_MANIFEST.format(crate=crate)
        )
        (stub_src / "lib.rs").write_text(lib)


def test_design_cli_rule_rejects_importing_lease(tmp_path: Path) -> None:
    _require_tools()
    _write_design_cli_probe(tmp_path, _DESIGN_CLI_LEASE_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "design_cli_leaves_leases_to_its_adapters" in output, output


def test_design_cli_rule_rejects_importing_process(tmp_path: Path) -> None:
    _require_tools()
    _write_design_cli_probe(tmp_path, _DESIGN_CLI_PROCESS_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "design_cli_leaves_leases_to_its_adapters" in output, output


def test_design_cli_rule_permits_importing_design_adapters(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_design_cli_probe(tmp_path, _DESIGN_CLI_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


def test_tracker_support_rule_rejects_a_transport(tmp_path: Path) -> None:
    _require_tools()
    _write_shared_crate_probe(
        tmp_path, "tracker-support", _client_from("reqwest")
    )
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "tracker_support_carries_policy_not_transport" in output, output


def test_tracker_support_rule_rejects_the_shared_http_client(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shared_crate_probe(
        tmp_path,
        "tracker-support",
        _client_from("http_client"),
        dependency="http-client",
    )
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "tracker_support_carries_policy_not_transport" in output, output


def test_every_rule_denying_reqwest_denies_the_shared_http_client() -> None:
    rules = re.findall(
        r'name: "(\w+)",(.*?)(?=name: "|\Z)', CLI_PUP_RON.read_text(), re.DOTALL
    )
    denying_reqwest = {
        name for name, body in rules if '"^reqwest(::|$)"' in body
    }
    denying_http_client = {
        name for name, body in rules if '"^http_client(::|$)"' in body
    }

    assert denying_reqwest
    assert denying_reqwest <= denying_http_client


def test_tracker_support_rule_rejects_spawning(tmp_path: Path) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "tracker-support", _SPAWN_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "tracker_support_carries_policy_not_transport" in output, output


def test_tracker_support_rule_permits_std_imports(tmp_path: Path) -> None:
    _require_tools()
    _write_shared_crate_probe(
        tmp_path, "tracker-support", _PROJECTION_COMPLIANT
    )
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# research-adapters' decoding modules may not spawn, and no research crate may
# reach tracker-support. Driven against crates named for the real ones, with a
# stand-in `tracker-support` so the denied import resolves.

_RESEARCH_WORKSPACE = """\
[workspace]
resolver = "2"
members = ["{crate}", "tracker-support"]
"""

_RESEARCH_MANIFEST = """\
[package]
name = "{crate}"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
tracker-support = {{ path = "../tracker-support" }}
"""

_TRACKER_SUPPORT_STUB_MANIFEST = """\
[package]
name = "tracker-support"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

_TRACKER_SUPPORT_STUB_LIB = "pub struct Policy;\n"

_TRACKER_SUPPORT_VIOLATION = (
    "use tracker_support::Policy;\n\npub fn make() -> Policy {\n    Policy\n}\n"
)


def _write_research_probe(
    root: Path, crate: str, lib_body: str, module: str | None = None
) -> None:
    (root / "Cargo.toml").write_text(_RESEARCH_WORKSPACE.format(crate=crate))

    crate_src = root / crate / "src"
    crate_src.mkdir(parents=True, exist_ok=True)
    (root / crate / "Cargo.toml").write_text(
        _RESEARCH_MANIFEST.format(crate=crate)
    )
    if module is None:
        (crate_src / "lib.rs").write_text(lib_body)
    else:
        (crate_src / "lib.rs").write_text(f"pub mod {module};\n")
        (crate_src / f"{module}.rs").write_text(lib_body)

    stub_src = root / "tracker-support/src"
    stub_src.mkdir(parents=True, exist_ok=True)
    (root / "tracker-support/Cargo.toml").write_text(
        _TRACKER_SUPPORT_STUB_MANIFEST
    )
    (stub_src / "lib.rs").write_text(_TRACKER_SUPPORT_STUB_LIB)


_RESEARCH_DECODERS = ["openalex_json", "arxiv_xml", "web_html"]


@pytest.mark.parametrize("decoder", _RESEARCH_DECODERS)
def test_research_decoder_rule_rejects_spawning(
    tmp_path: Path, decoder: str
) -> None:
    _require_tools()
    _write_research_probe(
        tmp_path, "research-adapters", _SPAWN_VIOLATION, decoder
    )
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "research_adapters_decoders_spawn_nothing" in output, output


@pytest.mark.parametrize("decoder", _RESEARCH_DECODERS)
def test_research_decoder_rule_permits_std_imports(
    tmp_path: Path, decoder: str
) -> None:
    _require_tools()
    _write_research_probe(
        tmp_path, "research-adapters", _PROJECTION_COMPLIANT, decoder
    )
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


@pytest.mark.parametrize("crate", ["research-adapters", "accelerator-research"])
def test_research_tracker_support_rule_rejects_the_import(
    tmp_path: Path, crate: str
) -> None:
    _require_tools()
    _write_research_probe(tmp_path, crate, _TRACKER_SUPPORT_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "research_never_reaches_tracker_support" in output, output


@pytest.mark.parametrize("crate", ["research-adapters", "accelerator-research"])
def test_research_tracker_support_rule_permits_std_imports(
    tmp_path: Path, crate: str
) -> None:
    _require_tools()
    _write_research_probe(tmp_path, crate, _PROJECTION_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# The fetch workflow drives the queue engine and everything below it, so no
# other research module may import it, directly or through `super`. Driven
# against a crate literally named `research` with a `sources` module holding a
# stand-in `fetch` and a stand-in `record`.

_RESEARCH_MODULES_BELOW_FETCH = [
    "admission",
    "classify",
    "pacing",
    "ports",
    "queue",
    "request",
    "schedule",
    "service",
    "serving",
]

_RESEARCH_DOMAIN_MANIFEST = """\
[package]
name = "research"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

_RESEARCH_SOURCES = """\
pub mod fetch;
pub mod record {{
    pub struct Ticket;
}}
pub mod {module};
"""

_FETCH_STAND_IN = "pub struct Workflow;\n"

_IMPORTS_FETCH = (
    "use crate::sources::fetch::Workflow;\n\n"
    "pub fn make() -> Workflow {\n    Workflow\n}\n"
)
_IMPORTS_FETCH_THROUGH_SUPER = (
    "use super::fetch::Workflow;\n\n"
    "pub fn make() -> Workflow {\n    Workflow\n}\n"
)
_IMPORTS_A_COLLABORATOR = (
    "use std::time::Duration;\n\nuse crate::sources::record::Ticket;\n\n"
    "pub fn make() -> (Duration, Ticket) {\n    (Duration::ZERO, Ticket)\n}\n"
)


def _write_research_probe_with_fetch(
    root: Path, module: str, body: str, fetch: str = _FETCH_STAND_IN
) -> None:
    (root / "Cargo.toml").write_text(
        '[workspace]\nresolver = "2"\nmembers = ["research"]\n'
    )
    sources = root / "research/src/sources"
    sources.mkdir(parents=True, exist_ok=True)
    (root / "research/Cargo.toml").write_text(_RESEARCH_DOMAIN_MANIFEST)
    (root / "research/src/lib.rs").write_text("pub mod sources;\n")
    (sources / "mod.rs").write_text(_RESEARCH_SOURCES.format(module=module))
    (sources / "fetch.rs").write_text(fetch)
    (sources / f"{module}.rs").write_text(body)


@pytest.mark.parametrize("module", _RESEARCH_MODULES_BELOW_FETCH)
@pytest.mark.parametrize(
    "body",
    [_IMPORTS_FETCH, _IMPORTS_FETCH_THROUGH_SUPER],
    ids=["crate", "super"],
)
def test_research_rule_rejects_importing_the_fetch_workflow(
    tmp_path: Path, module: str, body: str
) -> None:
    _require_tools()
    _write_research_probe_with_fetch(tmp_path, module, body)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "research_never_reaches_the_fetch_workflow" in output, output


@pytest.mark.parametrize("module", _RESEARCH_MODULES_BELOW_FETCH)
def test_research_rule_permits_importing_a_collaborator(
    tmp_path: Path, module: str
) -> None:
    _require_tools()
    _write_research_probe_with_fetch(tmp_path, module, _IMPORTS_A_COLLABORATOR)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


def test_research_rule_permits_the_fetch_workflow_its_collaborators(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_research_probe_with_fetch(
        tmp_path,
        "queue",
        "pub struct Ticket;\n",
        fetch=(
            "use crate::sources::queue::Ticket;\n\n"
            "pub fn make() -> Ticket {\n    Ticket\n}\n"
        ),
    )
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# research reads the frontmatter a member records through corpus's value and
# frontmatter modules, and no other part of corpus. Driven against a crate
# literally named `research` beside a stand-in `corpus` holding one of each.

_CORPUS_STAND_IN = """\
pub mod value {
    pub struct Mapping;
}
pub mod store {
    pub struct Store;
}
"""

_IMPORTS_A_CORPUS_VALUE = (
    "use corpus::value::Mapping;\n\n"
    "pub fn make() -> Mapping {\n    Mapping\n}\n"
)
_IMPORTS_THE_CORPUS_STORE = (
    "use corpus::store::Store;\n\npub fn make() -> Store {\n    Store\n}\n"
)


def _write_research_probe_with_corpus(root: Path, body: str) -> None:
    (root / "Cargo.toml").write_text(
        '[workspace]\nresolver = "2"\nmembers = ["research", "corpus"]\n'
    )
    research_src = root / "research/src"
    research_src.mkdir(parents=True, exist_ok=True)
    (root / "research/Cargo.toml").write_text(
        _RESEARCH_DOMAIN_MANIFEST
        + '\n[dependencies]\ncorpus = { path = "../corpus" }\n'
    )
    (research_src / "lib.rs").write_text(body)

    corpus_src = root / "corpus/src"
    corpus_src.mkdir(parents=True, exist_ok=True)
    (root / "corpus/Cargo.toml").write_text(_extra_crate_manifest("corpus"))
    (corpus_src / "lib.rs").write_text(_CORPUS_STAND_IN)


def test_research_rule_permits_reading_a_corpus_value(tmp_path: Path) -> None:
    _require_tools()
    _write_research_probe_with_corpus(tmp_path, _IMPORTS_A_CORPUS_VALUE)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


def test_research_rule_rejects_reaching_the_corpus_store(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_research_probe_with_corpus(tmp_path, _IMPORTS_THE_CORPUS_STORE)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert "research_domain_imports_only_permitted" in output, output


# The http-test-support std-only rule is driven against a workspace whose crates
# are literally named `http-test-support` and `reqwest`, so the denied pattern
# is exercised against a real resolved import. The stand-in `reqwest` crate is a
# local stub: the rule matches on the import path, and building the real client
# here would cost a full TLS-stack compile for no extra signal. The compliant
# control must actually import something, so a matcher that resolved nothing
# could not pass it silently.

_HTTP_TEST_SUPPORT_WORKSPACE = """\
[workspace]
resolver = "2"
members = ["http-test-support", "reqwest"]
"""

_HTTP_TEST_SUPPORT_MANIFEST = """\
[package]
name = "http-test-support"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
reqwest = { path = "../reqwest" }
"""

_REQWEST_STUB_MANIFEST = """\
[package]
name = "reqwest"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

_REQWEST_STUB_LIB = "pub struct Client;\n"

_HTTP_TEST_SUPPORT_LIB_VIOLATION = (
    "use reqwest::Client;\n\npub fn make() -> Client {\n    Client\n}\n"
)
_HTTP_TEST_SUPPORT_LIB_COMPLIANT = (
    "use std::net::TcpListener;\n\n"
    "pub fn bind() -> std::io::Result<TcpListener> {\n"
    '    TcpListener::bind("127.0.0.1:0")\n'
    "}\n"
)


def _write_http_test_support_probe(root: Path, lib_body: str) -> None:
    (root / "Cargo.toml").write_text(_HTTP_TEST_SUPPORT_WORKSPACE)

    support_src = root / "http-test-support/src"
    support_src.mkdir(parents=True, exist_ok=True)
    (root / "http-test-support/Cargo.toml").write_text(
        _HTTP_TEST_SUPPORT_MANIFEST
    )
    (support_src / "lib.rs").write_text(lib_body)

    stub_src = root / "reqwest/src"
    stub_src.mkdir(parents=True, exist_ok=True)
    (root / "reqwest/Cargo.toml").write_text(_REQWEST_STUB_MANIFEST)
    (stub_src / "lib.rs").write_text(_REQWEST_STUB_LIB)


def test_http_test_support_rule_rejects_importing_an_http_client(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_http_test_support_probe(tmp_path, _HTTP_TEST_SUPPORT_LIB_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "http_test_support_is_std_only" in output, output


def test_http_test_support_rule_permits_std_imports(tmp_path: Path) -> None:
    _require_tools()
    _write_http_test_support_probe(tmp_path, _HTTP_TEST_SUPPORT_LIB_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# The graphql-test-support mounting rule is driven against a workspace whose
# crates are literally named `graphql-test-support` and `http-test-support`. The
# violation opens its own socket rather than mounting on the HTTP mock; the
# compliant control imports the HTTP mock it must be allowed to mount on.

_GRAPHQL_TEST_SUPPORT_WORKSPACE = """\
[workspace]
resolver = "2"
members = ["graphql-test-support", "http-test-support"]
"""

_GRAPHQL_TEST_SUPPORT_MANIFEST = """\
[package]
name = "graphql-test-support"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
http-test-support = { path = "../http-test-support" }
"""

_HTTP_TEST_SUPPORT_STUB_MANIFEST = """\
[package]
name = "http-test-support"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

_HTTP_TEST_SUPPORT_STUB_LIB = "pub struct MockHTTPServer;\n"

_GRAPHQL_TEST_SUPPORT_LIB_VIOLATION = (
    "use std::net::TcpListener;\n\n"
    "pub fn bind() -> std::io::Result<TcpListener> {\n"
    '    TcpListener::bind("127.0.0.1:0")\n'
    "}\n"
)
_GRAPHQL_TEST_SUPPORT_LIB_COMPLIANT = (
    "use http_test_support::MockHTTPServer;\n\n"
    "pub fn mount() -> MockHTTPServer {\n    MockHTTPServer\n}\n"
)


def _write_graphql_test_support_probe(root: Path, lib_body: str) -> None:
    (root / "Cargo.toml").write_text(_GRAPHQL_TEST_SUPPORT_WORKSPACE)

    support_src = root / "graphql-test-support/src"
    support_src.mkdir(parents=True, exist_ok=True)
    (root / "graphql-test-support/Cargo.toml").write_text(
        _GRAPHQL_TEST_SUPPORT_MANIFEST
    )
    (support_src / "lib.rs").write_text(lib_body)

    http_src = root / "http-test-support/src"
    http_src.mkdir(parents=True, exist_ok=True)
    (root / "http-test-support/Cargo.toml").write_text(
        _HTTP_TEST_SUPPORT_STUB_MANIFEST
    )
    (http_src / "lib.rs").write_text(_HTTP_TEST_SUPPORT_STUB_LIB)


def test_graphql_test_support_rule_rejects_opening_its_own_socket(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_graphql_test_support_probe(
        tmp_path, _GRAPHQL_TEST_SUPPORT_LIB_VIOLATION
    )
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "graphql_test_support_mounts_on_http_test_support" in output, output


def test_graphql_test_support_rule_permits_mounting_on_the_http_mock(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_graphql_test_support_probe(
        tmp_path, _GRAPHQL_TEST_SUPPORT_LIB_COMPLIANT
    )
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# jira-client must not reach up into the work domain nor across to the other
# provider client. Driven against a workspace whose crates are literally named
# for them, under the shipped cli/pup.ron. The compliant control imports the
# port crate, which the rule must admit — a client that could not name
# `tracker` could not implement it.

_PROVIDER_WORKSPACE = """\
[workspace]
resolver = "2"
members = ["jira-client", "linear-client", "work", "tracker"]
"""

_JIRA_CLIENT_MANIFEST = """\
[package]
name = "jira-client"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
linear-client = { path = "../linear-client" }
work = { path = "../work" }
tracker = { path = "../tracker" }
"""

_LINEAR_CLIENT_STUB_MANIFEST = """\
[package]
name = "linear-client"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

_LINEAR_CLIENT_STUB_LIB = "pub struct LinearClient;\n"

_JIRA_CLIENT_WORK_VIOLATION = (
    "use work::WorkItem;\n\npub fn make() -> WorkItem {\n    WorkItem\n}\n"
)
_JIRA_CLIENT_SIBLING_VIOLATION = (
    "use linear_client::LinearClient;\n\n"
    "pub fn make() -> LinearClient {\n    LinearClient\n}\n"
)
_JIRA_CLIENT_COMPLIANT = (
    "use tracker::ExternalId;\n\n"
    "pub fn make() -> ExternalId {\n    ExternalId::new(String::new())\n}\n"
)


def _write_provider_probe(root: Path, lib_body: str) -> None:
    (root / "Cargo.toml").write_text(_PROVIDER_WORKSPACE)

    client_src = root / "jira-client/src"
    client_src.mkdir(parents=True, exist_ok=True)
    (root / "jira-client/Cargo.toml").write_text(_JIRA_CLIENT_MANIFEST)
    (client_src / "lib.rs").write_text(lib_body)

    sibling_src = root / "linear-client/src"
    sibling_src.mkdir(parents=True, exist_ok=True)
    (root / "linear-client/Cargo.toml").write_text(_LINEAR_CLIENT_STUB_MANIFEST)
    (sibling_src / "lib.rs").write_text(_LINEAR_CLIENT_STUB_LIB)

    work_src = root / "work/src"
    work_src.mkdir(parents=True, exist_ok=True)
    (root / "work/Cargo.toml").write_text(_WORK_MANIFEST)
    (work_src / "lib.rs").write_text(_WORK_LIB)

    tracker_src = root / "tracker/src"
    tracker_src.mkdir(parents=True, exist_ok=True)
    (root / "tracker/Cargo.toml").write_text(_TRACKER_MANIFEST_MIN)
    (tracker_src / "lib.rs").write_text(_TRACKER_LIB_MIN)


_LINEAR_CLIENT_MANIFEST = """\
[package]
name = "linear-client"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
jira-client = { path = "../jira-client" }
work = { path = "../work" }
tracker = { path = "../tracker" }
"""

_JIRA_CLIENT_STUB_MANIFEST = """\
[package]
name = "jira-client"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""

_JIRA_CLIENT_STUB_LIB = "pub struct JiraClient;\n"

_LINEAR_CLIENT_SIBLING_VIOLATION = (
    "use jira_client::JiraClient;\n\n"
    "pub fn make() -> JiraClient {\n    JiraClient\n}\n"
)


def _write_linear_probe(root: Path, lib_body: str) -> None:
    """The mirror workspace: linear-client depending on jira-client."""
    (root / "Cargo.toml").write_text(
        """\
[workspace]
resolver = "2"
members = ["linear-client", "jira-client", "work", "tracker"]
"""
    )

    client_src = root / "linear-client/src"
    client_src.mkdir(parents=True, exist_ok=True)
    (root / "linear-client/Cargo.toml").write_text(_LINEAR_CLIENT_MANIFEST)
    (client_src / "lib.rs").write_text(lib_body)

    sibling_src = root / "jira-client/src"
    sibling_src.mkdir(parents=True, exist_ok=True)
    (root / "jira-client/Cargo.toml").write_text(_JIRA_CLIENT_STUB_MANIFEST)
    (sibling_src / "lib.rs").write_text(_JIRA_CLIENT_STUB_LIB)

    work_src = root / "work/src"
    work_src.mkdir(parents=True, exist_ok=True)
    (root / "work/Cargo.toml").write_text(_WORK_MANIFEST)
    (work_src / "lib.rs").write_text(_WORK_LIB)

    tracker_src = root / "tracker/src"
    tracker_src.mkdir(parents=True, exist_ok=True)
    (root / "tracker/Cargo.toml").write_text(_TRACKER_MANIFEST_MIN)
    (tracker_src / "lib.rs").write_text(_TRACKER_LIB_MIN)


def test_linear_client_rule_rejects_importing_the_sibling_client(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_linear_probe(tmp_path, _LINEAR_CLIENT_SIBLING_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "linear_client_is_the_only_linear_transport" in output, output


def test_linear_client_rule_rejects_importing_the_work_domain(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_linear_probe(tmp_path, _JIRA_CLIENT_WORK_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "linear_client_is_the_only_linear_transport" in output, output


def test_linear_client_rule_permits_importing_the_port(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_linear_probe(tmp_path, _JIRA_CLIENT_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


def test_jira_client_rule_rejects_importing_the_work_domain(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_provider_probe(tmp_path, _JIRA_CLIENT_WORK_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "jira_client_is_the_only_jira_transport" in output, output


def test_jira_client_rule_rejects_importing_the_sibling_client(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_provider_probe(tmp_path, _JIRA_CLIENT_SIBLING_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "jira_client_is_the_only_jira_transport" in output, output


def test_jira_client_rule_permits_importing_the_port(tmp_path: Path) -> None:
    _require_tools()
    _write_provider_probe(tmp_path, _JIRA_CLIENT_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# jira-client's transport and discovery must stay off the filesystem; the atomic
# writes and the advisory lock live only in the cache module. Driven against a
# crate named `jira-client` with a `transport` module under the shipped
# cli/pup.ron.

_JIRA_TRANSPORT_FS_VIOLATION = (
    "use std::fs::File;\n\n"
    "pub fn open() -> std::io::Result<File> {\n"
    '    File::open("x")\n}\n'
)
_JIRA_TRANSPORT_COMPLIANT = "pub fn noop() {}\n"


def _write_provider_io_probe(root: Path, transport_body: str) -> None:
    _write_provider_probe(root, "pub mod transport;\n")
    (root / "jira-client/src/transport.rs").write_text(transport_body)


def test_jira_client_io_rule_rejects_std_fs_in_transport(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_provider_io_probe(tmp_path, _JIRA_TRANSPORT_FS_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "jira_client_io_lives_in_cache" in output, output


def test_jira_client_io_rule_permits_a_filesystem_free_transport(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_provider_io_probe(tmp_path, _JIRA_TRANSPORT_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# linear-client's transport, upload and discovery must stay off the filesystem,
# with the atomic writes and the advisory lock confined to the cache module.
# Driven against a crate named `linear-client` with an `upload` module.


def _write_linear_io_probe(root: Path, upload_body: str) -> None:
    _write_linear_probe(root, "pub mod upload;\n")
    (root / "linear-client/src/upload.rs").write_text(upload_body)


def test_linear_client_io_rule_rejects_std_fs_in_upload(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_linear_io_probe(tmp_path, _JIRA_TRANSPORT_FS_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "linear_client_io_lives_in_cache" in output, output


def test_linear_client_io_rule_permits_a_filesystem_free_upload(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_linear_io_probe(tmp_path, _JIRA_TRANSPORT_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# shortcut-client mirrors the linear-client rules: it may reach neither the work
# domain nor a sibling provider, and its transport, discovery and workspace
# modules stay off the filesystem.

_SHORTCUT_CLIENT_MANIFEST = """\
[package]
name = "shortcut-client"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
linear-client = { path = "../linear-client" }
work = { path = "../work" }
tracker = { path = "../tracker" }
"""


def _write_shortcut_probe(root: Path, lib_body: str) -> None:
    """A workspace with shortcut-client depending on linear-client."""
    (root / "Cargo.toml").write_text(
        """\
[workspace]
resolver = "2"
members = ["shortcut-client", "linear-client", "work", "tracker"]
"""
    )

    client_src = root / "shortcut-client/src"
    client_src.mkdir(parents=True, exist_ok=True)
    (root / "shortcut-client/Cargo.toml").write_text(_SHORTCUT_CLIENT_MANIFEST)
    (client_src / "lib.rs").write_text(lib_body)

    sibling_src = root / "linear-client/src"
    sibling_src.mkdir(parents=True, exist_ok=True)
    (root / "linear-client/Cargo.toml").write_text(_LINEAR_CLIENT_STUB_MANIFEST)
    (sibling_src / "lib.rs").write_text(_LINEAR_CLIENT_STUB_LIB)

    work_src = root / "work/src"
    work_src.mkdir(parents=True, exist_ok=True)
    (root / "work/Cargo.toml").write_text(_WORK_MANIFEST)
    (work_src / "lib.rs").write_text(_WORK_LIB)

    tracker_src = root / "tracker/src"
    tracker_src.mkdir(parents=True, exist_ok=True)
    (root / "tracker/Cargo.toml").write_text(_TRACKER_MANIFEST_MIN)
    (tracker_src / "lib.rs").write_text(_TRACKER_LIB_MIN)


def test_shortcut_client_rule_rejects_importing_a_sibling_client(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shortcut_probe(tmp_path, _JIRA_CLIENT_SIBLING_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "shortcut_client_is_the_only_shortcut_transport" in output, output


def test_shortcut_client_rule_rejects_importing_the_work_domain(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shortcut_probe(tmp_path, _JIRA_CLIENT_WORK_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "shortcut_client_is_the_only_shortcut_transport" in output, output


def test_shortcut_client_rule_permits_importing_the_port(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shortcut_probe(tmp_path, _JIRA_CLIENT_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


def _write_shortcut_io_probe(root: Path, discovery_body: str) -> None:
    _write_shortcut_probe(root, "pub mod discovery;\n")
    (root / "shortcut-client/src/discovery.rs").write_text(discovery_body)


def test_shortcut_client_io_rule_rejects_std_fs_in_discovery(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shortcut_io_probe(tmp_path, _JIRA_TRANSPORT_FS_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "shortcut_client_io_lives_in_cache" in output, output


def test_shortcut_client_io_rule_permits_a_filesystem_free_discovery(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shortcut_io_probe(tmp_path, _JIRA_TRANSPORT_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# The remaining whole-crate domain rules are each driven against a workspace
# whose crate is literally named for it, under the shipped cli/pup.ron, so
# deleting or mistyping a rule fails here. corpus and vcs carry config's rule
# shape; work, migrate and design widen it, and the third element pins what
# each widening permits.

_DOMAIN_RULES = [
    ("corpus", "corpus_domain_imports_only_permitted", ()),
    ("vcs", "vcs_domain_imports_only_permitted", ()),
    (
        "research",
        "research_domain_imports_only_permitted",
        ("network", "research_declarations"),
    ),
    ("work", "work_domain_imports_only_permitted", ("corpus", "tracker")),
    ("migrate", "migrate_domain_imports_only_permitted", ("corpus",)),
    ("design", "design_domain_imports_only_permitted", ("network",)),
]

# Every extra allowance a domain rule widens with, plus `document`, which
# migrate's rule once granted and must now be proven to refuse. A probed
# crate depends on every one of these except itself, so the converse
# (cross-rejection) cases below can attempt an import that its own rule does
# not permit and have cargo-pup reject it, rather than the import failing to
# resolve for an unrelated reason.
_ALL_EXTRA_CRATES = (
    "corpus",
    "document",
    "network",
    "research_declarations",
    "tracker",
)


def _extra_crate_manifest(name: str) -> str:
    return f"""\
[package]
name = "{name}"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"
"""


_EXTRA_CRATE_LIB = "pub struct Extra;\n"


def _extra_import_body(extra: str) -> str:
    return f"use {extra}::Extra;\n\npub fn make() -> Extra {{\n    Extra\n}}\n"


def _domain_manifest(crate: str, siblings: list[str]) -> str:
    deps = "\n".join(
        f'{name} = {{ path = "../{name}" }}'
        for name in ("adapters", "kernel", *siblings)
    )
    return f"""\
[package]
name = "{crate}"
version = "0.0.0"
edition = "2021"
license = "MIT"

[lib]
path = "src/lib.rs"

[dependencies]
{deps}
"""


def _domain_workspace(crate: str, siblings: list[str]) -> str:
    members = ", ".join(
        f'"{name}"' for name in (crate, "adapters", "kernel", *siblings)
    )
    return f"""\
[workspace]
resolver = "2"
members = [{members}]
"""


def _write_domain_probe(root: Path, crate: str, service_body: str) -> None:
    siblings = [name for name in _ALL_EXTRA_CRATES if name != crate]

    (root / "Cargo.toml").write_text(_domain_workspace(crate, siblings))

    crate_src = root / f"{crate}/src"
    crate_src.mkdir(parents=True, exist_ok=True)
    (root / f"{crate}/Cargo.toml").write_text(_domain_manifest(crate, siblings))
    (crate_src / "lib.rs").write_text(_CONFIG_LIB)
    (crate_src / "service.rs").write_text(service_body)

    adapters_src = root / "adapters/src"
    adapters_src.mkdir(parents=True, exist_ok=True)
    (root / "adapters/Cargo.toml").write_text(_ADAPTERS_MANIFEST)
    (adapters_src / "lib.rs").write_text(_ADAPTERS_LIB)

    kernel_src = root / "kernel/src"
    kernel_src.mkdir(parents=True, exist_ok=True)
    (root / "kernel/Cargo.toml").write_text(_KERNEL_MANIFEST)
    (kernel_src / "lib.rs").write_text(_KERNEL_LIB)
    (kernel_src / "logging.rs").write_text(_KERNEL_LOGGING)

    for sibling in siblings:
        sibling_src = root / f"{sibling}/src"
        sibling_src.mkdir(parents=True, exist_ok=True)
        (root / f"{sibling}/Cargo.toml").write_text(
            _extra_crate_manifest(sibling)
        )
        (sibling_src / "lib.rs").write_text(_EXTRA_CRATE_LIB)


@pytest.mark.parametrize(("crate", "rule", "extras"), _DOMAIN_RULES)
def test_real_domain_rule_rejects_a_service_importing_an_adapter(
    tmp_path: Path, crate: str, rule: str, extras: tuple[str, ...]
) -> None:
    _require_tools()
    _write_domain_probe(tmp_path, crate, _DOMAIN_SERVICE_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert rule in output, output


@pytest.mark.parametrize(("crate", "rule", "extras"), _DOMAIN_RULES)
def test_real_domain_rule_passes_a_compliant_service(
    tmp_path: Path, crate: str, rule: str, extras: tuple[str, ...]
) -> None:
    # Positive control: a green run means "evaluated and allowed", not a rule
    # whose module scope silently matched nothing.
    _require_tools()
    _write_domain_probe(tmp_path, crate, _DOMAIN_SERVICE_COMPLIANT)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


@pytest.mark.parametrize(("crate", "rule", "extras"), _DOMAIN_RULES)
def test_real_domain_rule_permits_kernel_error(
    tmp_path: Path, crate: str, rule: str, extras: tuple[str, ...]
) -> None:
    _require_tools()
    _write_domain_probe(tmp_path, crate, _DOMAIN_KERNEL_ERROR)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


_EXTRA_ALLOWANCE_CASES = [
    (crate, rule, extra)
    for crate, rule, extras in _DOMAIN_RULES
    for extra in extras
]


@pytest.mark.parametrize(("crate", "rule", "extra"), _EXTRA_ALLOWANCE_CASES)
def test_real_domain_rule_permits_its_own_extra_allowance(
    tmp_path: Path, crate: str, rule: str, extra: str
) -> None:
    _require_tools()
    _write_domain_probe(tmp_path, crate, _extra_import_body(extra))
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# The converse of the case above: a positive case alone detects a widening
# being lost, never one being gained — pasting `^document(::|$)` into
# vcs_domain_imports_only_permitted would pass every case above it.
_EXTRA_ALLOWANCE_REJECTIONS = [
    (crate, rule, extra)
    for crate, rule, extras in _DOMAIN_RULES
    for extra in _ALL_EXTRA_CRATES
    if extra != crate and extra not in extras
]


@pytest.mark.parametrize(
    ("crate", "rule", "extra"), _EXTRA_ALLOWANCE_REJECTIONS
)
def test_real_domain_rule_rejects_an_extra_allowance_not_its_own(
    tmp_path: Path, crate: str, rule: str, extra: str
) -> None:
    _require_tools()
    _write_domain_probe(tmp_path, crate, _extra_import_body(extra))
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert rule in output, output


@pytest.mark.parametrize(("crate", "rule", "extras"), _DOMAIN_RULES)
def test_real_domain_rule_rejects_kernel_infra(
    tmp_path: Path, crate: str, rule: str, extras: tuple[str, ...]
) -> None:
    # Proves the allowance is the narrowed ^kernel::Error, not a bare
    # ^kernel — the analogue of test_core_importing_kernel_infra_is_rejected
    # against the synthetic RON.
    _require_tools()
    _write_domain_probe(tmp_path, crate, _CORE_KERNEL_INFRA)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert rule in output, output


# Each declarations crate, and the assembly, is driven against a workspace
# holding it and one stub crate it imports: a crate its rule refuses, then
# one its rule permits.

_DECLARATIONS_RULES = [
    (
        "research-declarations",
        "research_declarations_imports_only_permitted",
        "research",
        "corpus",
    ),
    (
        "design-declarations",
        "design_declarations_imports_only_permitted",
        "design",
        "corpus",
    ),
    (
        "declarations",
        "declarations_imports_only_permitted",
        "corpus-adapters",
        "research-declarations",
    ),
]


def _write_declarations_probe(root: Path, crate: str, imported: str) -> None:
    (root / "Cargo.toml").write_text(
        f"""\
[workspace]
resolver = "2"
members = ["{crate}", "{imported}"]
"""
    )
    crate_src = root / crate / "src"
    crate_src.mkdir(parents=True, exist_ok=True)
    (root / crate / "Cargo.toml").write_text(
        _extra_crate_manifest(crate)
        + f'\n[dependencies]\n{imported} = {{ path = "../{imported}" }}\n'
    )
    (crate_src / "lib.rs").write_text(
        _extra_import_body(imported.replace("-", "_"))
    )

    imported_src = root / imported / "src"
    imported_src.mkdir(parents=True, exist_ok=True)
    (root / imported / "Cargo.toml").write_text(_extra_crate_manifest(imported))
    (imported_src / "lib.rs").write_text(_EXTRA_CRATE_LIB)


@pytest.mark.parametrize(
    ("crate", "rule", "refused", "permitted"), _DECLARATIONS_RULES
)
def test_real_declarations_rule_rejects_a_crate_beyond_its_reach(
    tmp_path: Path, crate: str, rule: str, refused: str, permitted: str
) -> None:
    _require_tools()
    _write_declarations_probe(tmp_path, crate, refused)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert rule in output, output


@pytest.mark.parametrize(
    ("crate", "rule", "refused", "permitted"), _DECLARATIONS_RULES
)
def test_real_declarations_rule_permits_a_crate_it_declares_against(
    tmp_path: Path, crate: str, rule: str, refused: str, permitted: str
) -> None:
    _require_tools()
    _write_declarations_probe(tmp_path, crate, permitted)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# research-views only words what research decides, so it reads no world and
# holds no serde.


def test_research_views_rule_rejects_reading_the_filesystem(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "research-views", _FILESYSTEM_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "research_views_reads_no_world" in output, output


def test_research_views_rule_rejects_a_crate_it_does_not_present_with(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_declarations_probe(tmp_path, "research-views", "serde")
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert "research_views_reads_no_world" in output, output


@pytest.mark.parametrize(
    "permitted",
    ["research", "unicode-text", "corpus", "research-declarations"],
)
def test_research_views_rule_permits_the_crates_it_presents_with(
    tmp_path: Path, permitted: str
) -> None:
    _require_tools()
    _write_declarations_probe(tmp_path, "research-views", permitted)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


# The views assembly hands every context's presenters to the server, so it
# reaches only the port and the presenting adapters, and reads no world.


def test_views_rule_rejects_a_crate_it_does_not_assemble(
    tmp_path: Path,
) -> None:
    _require_tools()
    _write_declarations_probe(tmp_path, "views", "research-adapters")
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is not allowed" in output, output
    assert "views_assembles_only" in output, output


def test_views_rule_rejects_reading_the_filesystem(tmp_path: Path) -> None:
    _require_tools()
    _write_shared_crate_probe(tmp_path, "views", _FILESYSTEM_VIOLATION)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    output = _ANSI.sub("", result.stdout + result.stderr)
    assert result.returncode != 0, output
    assert "is denied" in output, output
    assert "views_assembles_only" in output, output


@pytest.mark.parametrize("permitted", ["corpus", "research-views"])
def test_views_rule_permits_the_port_and_the_presenters(
    tmp_path: Path, permitted: str
) -> None:
    _require_tools()
    _write_declarations_probe(tmp_path, "views", permitted)
    result = _pup("--pup-config", str(CLI_PUP_RON), cwd=tmp_path)
    assert result.returncode == 0, _ANSI.sub("", result.stdout + result.stderr)


_CONSENT_POLICY_CRATES = {"config", "config_adapters"}
_COMPILED_TARGET_KINDS = {"lib", "rlib", "bin", "proc-macro"}


def _module_pattern(rule: str) -> str:
    match = re.search(
        rf'name: "{rule}",\s*matches: Module\(\s*"([^"]+)"',
        CLI_PUP_RON.read_text(),
    )
    assert match, f"{rule} has no module pattern in {CLI_PUP_RON}"
    return match.group(1)


def _is_test_fixture(target: dict) -> bool:
    return "/tests/fixtures/" in target["src_path"]


def _production_target_names() -> set[str]:
    return {
        target["name"].replace("-", "_")
        for package in workspace_packages()
        for target in package["targets"]
        if _COMPILED_TARGET_KINDS & set(target["kind"])
        and not _is_test_fixture(target)
    }


def test_command_runner_rule_covers_all_but_the_consent_policy() -> None:
    covered = re.compile(
        _module_pattern("only_the_consent_policy_names_the_command_runner")
    )
    targets = _production_target_names()
    uncovered = sorted(
        target
        for target in targets - _CONSENT_POLICY_CRATES
        if not covered.match(target)
    )
    assert uncovered == [], (
        "add these crates to the module regex of "
        "only_the_consent_policy_names_the_command_runner in cli/pup.ron"
    )
    assert targets >= _CONSENT_POLICY_CRATES
    assert not any(covered.match(crate) for crate in _CONSENT_POLICY_CRATES)
