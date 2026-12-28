from pathlib import Path

import pytest

from tasks.build import TEST_LOOPBACK_MARKER_SUFFIX
from tasks.shared.cargo_command import CargoCommand
from tasks.shared.ci_timing.workflow import Workflow
from tasks.shared.release_fidelity import (
    DEBUG_ASSERTIONS_UNDER_GUARD,
    MarkerMechanism,
    ReleaseBuildEnvironment,
    ReleaseProfile,
    UnmodelledProfileSourceError,
    UnreadableReleaseBuildError,
    effective_release_profile,
    profile_mismatches,
    seam_mismatches,
)

CANARY = "test-loopback-canary"
SEAMED = ("accelerator", "linear-cli")

WORKSPACE = """\
[workspace]
members = ["launcher", "linear-cli", "test-loopback-canary"]

[profile.release]
strip = true
{extra}
"""


class Repository:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.cli = root / "cli"
        self.cli.mkdir()
        self.cargo_home = root / "cargo-home"
        self.cargo_home.mkdir()
        self.manifest = self.cli / "Cargo.toml"
        self.write_workspace("")

    def write_workspace(self, extra: str) -> None:
        self.manifest.write_text(WORKSPACE.format(extra=extra))

    def environment(self, **overrides: str) -> dict[str, str]:
        return {"CARGO_HOME": str(self.cargo_home), **overrides}

    def profile(self, package: str = CANARY, **overrides: str):
        return effective_release_profile(
            package, self.manifest, self.environment(**overrides)
        )


@pytest.fixture
def repository(tmp_path: Path) -> Repository:
    return Repository(tmp_path)


GUARDED = {"CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS": "true"}


class TestEffectiveReleaseProfile:
    def test_cargos_defaults_beneath_the_workspace_strip(self, repository):
        assert repository.profile() == ReleaseProfile(
            opt_level="3",
            lto="false",
            strip="symbols",
            codegen_units=16,
            debug_assertions=False,
        )

    def test_a_package_override_beats_the_general_profile(self, repository):
        repository.write_workspace(
            "opt-level = 2\n\n[profile.release.package.accelerator]\n"
            'opt-level = "s"\n'
        )

        assert repository.profile("accelerator").opt_level == "s"
        assert repository.profile(CANARY).opt_level == "2"

    def test_a_package_override_without_strip_strips_debuginfo(
        self, repository
    ):
        repository.write_workspace(
            "\n[profile.release.package.accelerator]\nopt-level = 1\n"
        )

        assert repository.profile("accelerator").strip == "debuginfo"
        assert repository.profile(CANARY).strip == "symbols"

    def test_a_package_override_setting_strip_keeps_it(self, repository):
        repository.write_workspace(
            "\n[profile.release.package.accelerator]\nstrip = true\n"
        )

        assert repository.profile("accelerator").strip == "symbols"

    def test_config_beats_the_general_manifest_profile(self, repository):
        repository.write_workspace('lto = "thin"\n')

        assert repository.profile(CARGO_PROFILE_RELEASE_LTO="fat").lto == "fat"

    def test_a_package_override_in_the_manifest_beats_general_config(
        self, repository
    ):
        repository.write_workspace(
            "\n[profile.release.package.linear-cli]\ncodegen-units = 4\n"
        )

        profile = repository.profile(
            "linear-cli", CARGO_PROFILE_RELEASE_CODEGEN_UNITS="1"
        )

        assert profile.codegen_units == 4

    @pytest.mark.parametrize("package", ["LINEAR_CLI", "TEST_LOOPBACK_CANARY"])
    def test_refuses_a_package_override_variable(self, repository, package):
        variable = f"CARGO_PROFILE_RELEASE_PACKAGE_{package}_OPT_LEVEL"

        with pytest.raises(UnmodelledProfileSourceError, match=variable):
            repository.profile(**{variable: "1"})

    @pytest.mark.parametrize(
        ("extra", "named"),
        [
            ('\n[profile.release.package."*"]\nopt-level = 2\n', '"*"'),
            ("\n[profile.release.build-override]\nopt-level = 0\n", "build"),
            ('inherits = "dev"\n', "inherits"),
            ("debug = true\n", "debug"),
            (
                "\n[profile.release.package.accelerator]\npanic = 'abort'\n",
                "panic",
            ),
            ("\n[profile.release.package.accelerator]\nlto = true\n", "lto"),
        ],
        ids=[
            "every-package",
            "build-override",
            "inherits",
            "unmodelled-key",
            "unmodelled-package-key",
            "package-lto",
        ],
    )
    def test_refuses_a_manifest_source_it_does_not_model(
        self, repository, extra, named
    ):
        repository.write_workspace(extra)

        with pytest.raises(UnmodelledProfileSourceError, match=named):
            repository.profile("accelerator")

    @pytest.mark.parametrize(
        "spec",
        [
            '"accelerator@1.24.0"',
            '"path+file:///repo/cli/launcher#accelerator@1.24.0"',
            '"registry+https://github.com/rust-lang/crates.io-index#minisign-verify"',
        ],
        ids=["name-and-version", "path-url", "registry-url"],
    )
    def test_refuses_a_package_override_keyed_by_a_package_id_spec(
        self, repository, spec
    ):
        repository.write_workspace(
            f"\n[profile.release.package.{spec}]\nopt-level = 1\n"
        )

        with pytest.raises(UnmodelledProfileSourceError, match="package ID"):
            repository.profile("accelerator")

    def test_a_dependency_override_keyed_by_its_bare_name_is_read_past(
        self, repository
    ):
        repository.write_workspace(
            "\n[profile.release.package.minisign-verify]\nopt-level = 1\n"
        )

        assert repository.profile("accelerator").opt_level == "3"

    def test_refuses_an_unmodelled_profile_variable(self, repository):
        with pytest.raises(
            UnmodelledProfileSourceError, match="CARGO_PROFILE_RELEASE_PANIC"
        ):
            repository.profile(CARGO_PROFILE_RELEASE_PANIC="abort")

    @pytest.mark.parametrize(
        "text",
        [
            "[profile.release]\nlto = true\n",
            "[build]\nrustflags = ['-Cdebug-assertions']\n",
            "[target.aarch64-apple-darwin]\nrustflags = ['-Copt-level=1']\n",
        ],
        ids=["profile", "build-rustflags", "target-rustflags"],
    )
    @pytest.mark.parametrize(
        "location",
        ["cli/.cargo/config.toml", ".cargo/config", "cargo-home/config.toml"],
        ids=["in-cli", "above-cli", "cargo-home"],
    )
    def test_refuses_a_profile_source_in_a_config_file(
        self, repository, text, location
    ):
        config = repository.root / location
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(text)

        with pytest.raises(UnmodelledProfileSourceError, match=str(config)):
            repository.profile()

    def test_a_config_file_without_a_profile_source_is_read_past(
        self, repository
    ):
        config = repository.cli / ".cargo" / "config.toml"
        config.parent.mkdir()
        config.write_text("[net]\nretry = 3\n")

        assert repository.profile().opt_level == "3"


class TestProfileMismatches:
    def mismatches(self, repository, canary=None, release=None):
        return profile_mismatches(
            CANARY,
            SEAMED,
            repository.manifest,
            repository.environment(**{**GUARDED, **(canary or {})}),
            repository.environment(**(release or {})),
        )

    def test_a_matching_canary_has_none(self, repository):
        assert self.mismatches(repository) == []

    def test_a_shared_profile_change_keeps_the_canary_matching(
        self, repository
    ):
        repository.write_workspace('lto = "thin"\ncodegen-units = 1\n')

        assert self.mismatches(repository) == []

    def test_a_release_override_applied_to_both_keeps_the_canary_matching(
        self, repository
    ):
        override = {"CARGO_PROFILE_RELEASE_OPT_LEVEL": "s"}

        assert self.mismatches(repository, override, override) == []

    @pytest.mark.parametrize(
        ("attribute", "override"),
        [
            ("opt-level", 'opt-level = "z"\nstrip = true'),
            ("strip", 'strip = "debuginfo"'),
            ("codegen-units", "codegen-units = 1\nstrip = true"),
        ],
    )
    def test_a_canary_differing_in_one_attribute_is_named(
        self, repository, attribute, override
    ):
        repository.write_workspace(
            f"\n[profile.release.package.{CANARY}]\n{override}\n"
        )

        mismatches = self.mismatches(repository)

        assert len(mismatches) == len(SEAMED)
        assert all(attribute in mismatch for mismatch in mismatches)

    def test_a_canary_differing_in_lto_is_named(self, repository):
        mismatches = self.mismatches(
            repository, canary={"CARGO_PROFILE_RELEASE_LTO": "fat"}
        )

        assert mismatches == [
            f"lto: the canary builds fat, {package} ships false"
            for package in SEAMED
        ]

    def test_a_canary_with_debug_assertions_off_is_named(self, repository):
        mismatches = self.mismatches(
            repository,
            canary={"CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS": "false"},
        )

        assert mismatches == [
            "debug-assertions: the canary builds false, the guard needs true"
        ]

    def test_a_release_override_the_canary_misses_is_named(self, repository):
        mismatches = self.mismatches(
            repository, release={"CARGO_PROFILE_RELEASE_LTO": "thin"}
        )

        assert mismatches == [
            f"lto: the canary builds false, {package} ships thin"
            for package in SEAMED
        ]

    @pytest.mark.parametrize("package", [*SEAMED, "research-cli"])
    def test_a_seamed_package_only_override_is_named(self, repository, package):
        repository.write_workspace(
            f"\n[profile.release.package.{package}]\nopt-level = 1\n"
            "strip = true\n"
        )

        mismatches = profile_mismatches(
            CANARY,
            (*SEAMED, "research-cli"),
            repository.manifest,
            repository.environment(**GUARDED),
            repository.environment(),
        )

        assert mismatches == [
            f"opt-level: the canary builds 3, {package} ships 1"
        ]

    def test_the_guards_debug_assertions_are_on(self):
        assert DEBUG_ASSERTIONS_UNDER_GUARD is True

    @staticmethod
    def disarmed(package):
        return (
            f"debug-assertions: {package} ships true, which disarms the "
            "compile guard"
        )

    def test_shipping_debug_assertions_from_the_profile_is_named(
        self, repository
    ):
        repository.write_workspace("debug-assertions = true\n")

        assert self.mismatches(repository) == [
            self.disarmed(package) for package in SEAMED
        ]

    def test_shipping_debug_assertions_from_a_release_job_is_named(
        self, repository
    ):
        mismatches = self.mismatches(repository, release=GUARDED)

        assert mismatches == [self.disarmed(package) for package in SEAMED]

    def test_shipping_debug_assertions_from_a_package_override_is_named(
        self, repository
    ):
        repository.write_workspace(
            f"\n[profile.release.package.{SEAMED[0]}]\n"
            "debug-assertions = true\nstrip = true\n"
        )

        assert self.mismatches(repository) == [self.disarmed(SEAMED[0])]


SEAM_SOURCE = """\
#[macro_export]
macro_rules! declare {
    ($binary:literal) => {
        #[cfg(all(feature = "test-loopback", not(debug_assertions)))]
        compile_error!(
            "test-loopback must never be enabled in a release build"
        );

        #[cfg(feature = "test-loopback")]
        const TEST_LOOPBACK_MARKER: &str =
            ::core::concat!("ACCELERATOR_", $binary, "_TEST_LOOPBACK_MARKER");
    };
}
"""

CANARY_MAIN = """\
test_loopback_seam::declare!("CANARY");

fn main() {
    test_loopback_seam::keep_marker!();
}
"""

FEATURED_MANIFEST = '[package]\nname = "{name}"\n\n[features]\n{feature} = []\n'


class Seam:
    def __init__(self, root: Path) -> None:
        self.source = root / "seam.rs"
        self.source.write_text(SEAM_SOURCE)
        self.canary = root / "canary"
        (self.canary / "src").mkdir(parents=True)
        self.canary_main = self.canary / "src" / "main.rs"
        self.canary_main.write_text(CANARY_MAIN)
        self.manifests = []
        for name in (CANARY, *SEAMED):
            crate = self.canary if name == CANARY else root / name
            crate.mkdir(exist_ok=True)
            manifest = crate / "Cargo.toml"
            manifest.write_text(
                FEATURED_MANIFEST.format(name=name, feature="test-loopback")
            )
            if name != CANARY:
                self.manifests.append(manifest)

    def edit(self, old: str, new: str) -> None:
        self.source.write_text(self.source.read_text().replace(old, new))

    def mismatches(self) -> list[str]:
        return seam_mismatches(
            MarkerMechanism.read(self.source),
            self.canary_main,
            self.manifests,
            scan_marker=TEST_LOOPBACK_MARKER_SUFFIX,
        )


@pytest.fixture
def seam(tmp_path: Path) -> Seam:
    return Seam(tmp_path)


class TestMarkerMechanism:
    def test_reads_the_suffix_feature_and_guard_condition(self, seam):
        assert MarkerMechanism.read(seam.source) == MarkerMechanism(
            marker_suffix="_TEST_LOOPBACK_MARKER",
            feature="test-loopback",
            guard_condition=(
                'all(feature = "test-loopback", not(debug_assertions))'
            ),
        )

    def test_refuses_a_seam_it_cannot_read(self, seam):
        seam.source.write_text("// no seam here\n")

        with pytest.raises(UnreadableReleaseBuildError, match=r"seam\.rs"):
            MarkerMechanism.read(seam.source)

    @pytest.mark.parametrize(
        ("written", "rewritten"),
        [
            (
                '::core::concat!("ACCELERATOR_", $binary, '
                '"_TEST_LOOPBACK_MARKER")',
                '::core::format_args!("_TEST_LOOPBACK_MARKER")',
            ),
            (
                "compile_error!(",
                "core::compile_error!(",
            ),
            (
                '#[cfg(feature = "test-loopback")]\n        const',
                "const",
            ),
        ],
        ids=["marker", "guard", "feature"],
    )
    def test_refuses_a_seam_missing_any_one_form_it_reads(
        self, seam, written, rewritten
    ):
        seam.edit(written, rewritten)

        with pytest.raises(UnreadableReleaseBuildError, match=r"seam\.rs"):
            MarkerMechanism.read(seam.source)


class TestSeamMismatches:
    def test_the_shared_seam_has_none(self, seam):
        assert seam.mismatches() == []

    def test_a_renamed_marker_is_named(self, seam):
        seam.edit('"_TEST_LOOPBACK_MARKER"', '"_TEST_SEAM_MARKER"')

        assert seam.mismatches() == [
            "marker suffix _TEST_SEAM_MARKER does not hold the release "
            "scan's TEST_LOOPBACK_MARKER"
        ]

    def test_a_renamed_feature_is_named(self, seam):
        seam.edit('feature = "test-loopback"', 'feature = "loopback"')

        assert seam.mismatches() == [
            f"{manifest.parent.name} declares no loopback feature"
            for manifest in (seam.canary / "Cargo.toml", *seam.manifests)
        ]

    def test_a_changed_guard_condition_is_named(self, seam):
        seam.edit(
            'all(feature = "test-loopback", not(debug_assertions))',
            'all(feature = "test-loopback", debug_assertions)',
        )

        assert seam.mismatches() == [
            'compile_error! condition all(feature = "test-loopback", '
            'debug_assertions) is not all(feature = "test-loopback", '
            "not(debug_assertions))"
        ]

    def test_a_canary_carrying_its_own_marker_is_named(self, seam):
        seam.canary_main.write_text(
            'const TEST_LOOPBACK_MARKER: &str = "X_TEST_LOOPBACK_MARKER";\n'
            "fn main() {}\n"
        )

        assert seam.mismatches() == [
            "the canary defines its own TEST_LOOPBACK_MARKER",
            "the canary does not invoke test_loopback_seam::declare!",
        ]


WORKFLOW = """\
on: push
env:
  {workflow_env}
jobs:
  prerelease:
    runs-on: macos-latest
    env:
      {job_env}
    steps:
      - name: Prepare prerelease
        env:
          {step_env}
        run: mise run prerelease:prepare
  release:
    runs-on: macos-latest
    env:
      {release_env}
    steps:
      - name: Prepare release
        run: mise run release:prepare
      - name: Prepare post-stable prerelease
        run: mise run prerelease:prepare
  test-integration:
    runs-on: ubuntu-latest
    env:
      CARGO_PROFILE_RELEASE_LTO: fat
    steps:
      - run: mise run test:integration
"""

SHIPPED = CargoCommand(
    ("zigbuild",), ("--release", "--target", "aarch64-apple-darwin")
)


def release_overrides(
    workflow_env="NOTHING: x",
    job_env="NOTHING: x",
    step_env="NOTHING: x",
    release_env=None,
    cross_compile=SHIPPED,
):
    text = WORKFLOW.format(
        workflow_env=workflow_env,
        job_env=job_env,
        step_env=step_env,
        release_env=release_env or job_env,
    )
    return ReleaseBuildEnvironment.read(
        Workflow.parse(text), cross_compile
    ).overrides


class TestReleaseBuildEnvironment:
    @pytest.mark.parametrize(
        ("levels", "expected"),
        [
            ({}, {}),
            (
                {"workflow_env": "CARGO_PROFILE_RELEASE_LTO: thin"},
                {"CARGO_PROFILE_RELEASE_LTO": "thin"},
            ),
            (
                {"job_env": "CARGO_PROFILE_RELEASE_LTO: thin"},
                {"CARGO_PROFILE_RELEASE_LTO": "thin"},
            ),
            (
                {
                    "step_env": "CARGO_PROFILE_RELEASE_LTO: thin",
                    "release_env": "CARGO_PROFILE_RELEASE_LTO: thin",
                },
                {"CARGO_PROFILE_RELEASE_LTO": "thin"},
            ),
            (
                {
                    "workflow_env": "CARGO_PROFILE_RELEASE_LTO: off",
                    "job_env": "CARGO_PROFILE_RELEASE_LTO: thin",
                    "step_env": "CARGO_PROFILE_RELEASE_LTO: fat",
                    "release_env": "CARGO_PROFILE_RELEASE_LTO: fat",
                },
                {"CARGO_PROFILE_RELEASE_LTO": "fat"},
            ),
        ],
        ids=["none", "workflow", "job", "step", "step-over-job-over-workflow"],
    )
    def test_reads_the_release_jobs_profile_overrides(self, levels, expected):
        assert release_overrides(**levels) == expected

    def test_ignores_a_variable_on_an_unrelated_job(self):
        assert release_overrides() == {}

    def test_refuses_release_jobs_that_disagree(self):
        with pytest.raises(UnreadableReleaseBuildError, match="disagree"):
            release_overrides(
                job_env="CARGO_PROFILE_RELEASE_LTO: thin",
                release_env="CARGO_PROFILE_RELEASE_LTO: fat",
            )

    def test_refuses_a_workflow_with_no_prepare_step(self):
        with pytest.raises(UnreadableReleaseBuildError, match="runs no"):
            ReleaseBuildEnvironment.read(
                Workflow.parse(
                    "on: push\njobs:\n  a:\n    steps:\n      - run: x\n"
                ),
                SHIPPED,
            )

    @pytest.mark.parametrize(
        "variable",
        [
            "RUSTFLAGS",
            "CARGO_ENCODED_RUSTFLAGS",
            "CARGO_BUILD_RUSTFLAGS",
            "CARGO_TARGET_AARCH64_APPLE_DARWIN_RUSTFLAGS",
        ],
    )
    def test_refuses_rustflags_on_a_release_job(self, variable):
        with pytest.raises(UnreadableReleaseBuildError, match=variable):
            release_overrides(job_env=f"{variable}: -Copt-level=1")

    @pytest.mark.parametrize(
        "written",
        ["CARGO_PROFILE_RELEASE_LTO=thin", "RUSTFLAGS=-Copt-level=1"],
    )
    def test_refuses_a_release_job_step_writing_the_job_environment(
        self, written
    ):
        text = WORKFLOW.format(
            workflow_env="NOTHING: x",
            job_env="NOTHING: x",
            step_env="NOTHING: x",
            release_env="NOTHING: x",
        ).replace(
            "    steps:\n      - name: Prepare prerelease",
            "    steps:\n"
            f'      - run: echo "{written}" >> "$GITHUB_ENV"\n'
            "      - name: Prepare prerelease",
            1,
        )

        with pytest.raises(UnreadableReleaseBuildError, match="GITHUB_ENV"):
            ReleaseBuildEnvironment.read(Workflow.parse(text), SHIPPED)

    @pytest.mark.parametrize(
        "arguments",
        [
            ("--config", "profile.release.lto=true"),
            ("--config=profile.release.lto=true",),
        ],
        ids=["separate", "joined"],
    )
    def test_refuses_a_cross_compile_carrying_a_config_override(
        self, arguments
    ):
        cross_compile = CargoCommand(
            SHIPPED.subcommand, (*SHIPPED.arguments, *arguments)
        )

        with pytest.raises(
            UnreadableReleaseBuildError, match="config override"
        ):
            release_overrides(cross_compile=cross_compile)


def _workflow_text(**levels: str) -> str:
    return WORKFLOW.format(
        **{
            "workflow_env": "NOTHING: x",
            "job_env": "NOTHING: x",
            "step_env": "NOTHING: x",
            "release_env": "NOTHING: x",
            **levels,
        }
    )


def _read(text: str) -> ReleaseBuildEnvironment:
    return ReleaseBuildEnvironment.read(Workflow.parse(text), SHIPPED)


_PRERELEASE_STEPS = "    steps:\n      - name: Prepare prerelease"


def _with_a_step_before_the_prerelease_prepare(step: str) -> str:
    return _workflow_text().replace(
        _PRERELEASE_STEPS,
        f"    steps:\n{step}      - name: Prepare prerelease",
        1,
    )


class TestReleaseBuildEnvironmentRefusesWhatItCannotRead:
    @pytest.mark.parametrize(
        "script",
        [
            "CARGO_PROFILE_RELEASE_STRIP=none mise run prerelease:prepare",
            "RUSTFLAGS=-Copt-level=1 mise run prerelease:prepare",
            "export CARGO_PROFILE_RELEASE_LTO=thin\n"
            "          mise run prerelease:prepare",
        ],
        ids=["an-inline-profile", "inline-rustflags", "an-export"],
    )
    def test_refuses_a_build_variable_set_in_the_prepare_script(self, script):
        text = _workflow_text().replace(
            "        run: mise run prerelease:prepare",
            f"        run: |\n          {script}",
            1,
        )

        with pytest.raises(UnreadableReleaseBuildError, match="script"):
            _read(text)

    def test_refuses_a_build_variable_exported_by_an_earlier_step(self):
        text = _with_a_step_before_the_prerelease_prepare(
            "      - run: export RUSTFLAGS=-Copt-level=1\n"
        )

        with pytest.raises(UnreadableReleaseBuildError, match="script"):
            _read(text)

    def test_refuses_an_action_it_does_not_know_sets_no_build_variable(self):
        text = _with_a_step_before_the_prerelease_prepare(
            "      - uses: example/set-rustflags@v1\n"
        )

        with pytest.raises(
            UnreadableReleaseBuildError, match="example/set-rustflags"
        ):
            _read(text)

    @pytest.mark.parametrize(
        "action",
        [
            "actions/create-github-app-token@bcd2ba49218906704ab6c1aa796996da409d3eb1",
            "actions/checkout@9c091bb21b7c1c1d1991bb908d89e4e9dddfe3e0",
            "jdx/mise-action@e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d",
            "Swatinem/rust-cache@c19371144df3bb44fab255c43d04cbc2ab54d1c4",
            "actions/download-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093",
            "actions/attest-build-provenance@0f67c3f4856b2e3261c31976d6725780e5e4c373",
        ],
    )
    def test_reads_past_an_action_known_to_set_no_build_variable(self, action):
        text = _with_a_step_before_the_prerelease_prepare(
            f"      - uses: {action}\n"
        )

        assert _read(text).overrides == {}

    @pytest.mark.parametrize(
        "declared",
        [
            "on: push\nenv:\n  NOTHING: x",
            "    runs-on: macos-latest\n    env:\n      NOTHING: x",
            "        env:\n          NOTHING: x",
        ],
        ids=["workflow", "job", "step"],
    )
    def test_refuses_an_environment_given_by_an_expression(self, declared):
        text = _workflow_text()
        assert declared in text
        expressed = declared.rpartition("\n")[0] + (
            " ${{ fromJSON(vars.RELEASE_ENV) }}"
        )

        with pytest.raises(UnreadableReleaseBuildError, match="fromJSON"):
            _read(text.replace(declared, expressed, 1))

    @pytest.mark.parametrize(
        ("job", "spelled"),
        [
            (
                "prerelease",
                "        run: mise run prerelease:prepare\n  release:",
            ),
            ("release", "        run: mise run release:prepare\n"),
        ],
    )
    def test_refuses_a_release_job_whose_prepare_step_it_cannot_find(
        self, job, spelled
    ):
        text = _workflow_text()
        respelled = spelled.replace("mise run ", "invoke ").replace(
            ":prepare", ".prepare"
        )
        if job == "release":
            text = text.replace(
                "        run: mise run prerelease:prepare\n  test-integration:",
                "        run: invoke prerelease.prepare\n  test-integration:",
            )
        text = text.replace(spelled, respelled, 1)

        with pytest.raises(UnreadableReleaseBuildError, match=f"the {job} job"):
            _read(text)
