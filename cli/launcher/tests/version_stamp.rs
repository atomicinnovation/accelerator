#[path = "../build/version_stamp.rs"]
mod version_stamp;

use std::error::Error;
use std::path::{Path, PathBuf};

use time::format_description::well_known::Rfc3339;
use time::OffsetDateTime;
use vcs_test_support::workbench::Workbench;
use version_stamp::{version_stamp, BuildProfile};

const REPOSITORY_ROOT: &str = "PG-r";
const CRATE_DIRECTORY: &str = "PG-s";
const OVERRIDES: [&str; 3] = [
    "VERGEN_IDEMPOTENT",
    "VERGEN_GIT_SHA",
    "VERGEN_BUILD_TIMESTAMP",
];

struct Stamped {
    lines: Vec<String>,
    head_commit: String,
    head_file: PathBuf,
}

fn stamped(profile: BuildProfile) -> Result<Stamped, Box<dyn Error>> {
    for name in OVERRIDES {
        assert!(
            std::env::var_os(name).is_none(),
            "{name} is set, so vergen would use it instead of the fixture"
        );
    }
    let workbench = Workbench::for_this_test()?;
    let matrix = workbench.matrix()?;
    let crate_directory = matrix.start(CRATE_DIRECTORY)?;
    let mut out = Vec::new();
    version_stamp(profile, crate_directory)?.emit_to(&mut out)?;
    Ok(Stamped {
        lines: String::from_utf8(out)?.lines().map(str::to_owned).collect(),
        head_commit: workbench
            .hermetic()
            .git(&["rev-parse", "HEAD"], crate_directory)?,
        head_file: matrix.start(REPOSITORY_ROOT)?.join(".git/HEAD"),
    })
}

impl Stamped {
    fn embedded_env(&self, key: &str) -> Option<&str> {
        let prefix = format!("cargo:rustc-env={key}=");
        self.lines
            .iter()
            .find_map(|line| line.strip_prefix(&prefix))
    }

    fn embedded_timestamp_keys(&self) -> Vec<&str> {
        self.lines
            .iter()
            .filter_map(|line| line.strip_prefix("cargo:rustc-env="))
            .filter_map(|assignment| assignment.split_once('='))
            .filter(|(_, value)| OffsetDateTime::parse(value, &Rfc3339).is_ok())
            .map(|(key, _)| key)
            .collect()
    }

    fn watches(&self, path: &Path) -> bool {
        self.lines
            .iter()
            .filter_map(|line| line.strip_prefix("cargo:rerun-if-changed="))
            .any(|watched| Path::new(watched) == path)
    }
}

#[test]
fn only_the_release_profile_is_a_release_build() {
    assert_eq!(
        BuildProfile::from_cargo_profile("release"),
        BuildProfile::Release
    );
    assert_eq!(
        BuildProfile::from_cargo_profile("debug"),
        BuildProfile::Development
    );
}

#[test]
fn a_release_build_embeds_the_head_commit_build_time_and_target(
) -> Result<(), Box<dyn Error>> {
    let stamp = stamped(BuildProfile::Release)?;
    assert_eq!(
        stamp.embedded_env("VERGEN_GIT_SHA"),
        Some(stamp.head_commit.as_str()),
        "{:#?}",
        stamp.lines
    );
    let built = stamp
        .embedded_env("VERGEN_BUILD_TIMESTAMP")
        .ok_or("no build timestamp")?;
    OffsetDateTime::parse(built, &Rfc3339)?;
    assert!(
        has_the_shape_the_release_check_reads(built),
        "{built} is not the shape the release build-stamp check reads"
    );
    assert_eq!(
        stamp.embedded_timestamp_keys(),
        ["VERGEN_BUILD_TIMESTAMP"],
        "a second embedded timestamp would satisfy the release build-stamp \
         check without a build time"
    );
    assert!(stamp.embedded_env("VERGEN_CARGO_TARGET_TRIPLE").is_some());
    Ok(())
}

const MOST_FRACTION_DIGITS_THE_RELEASE_CHECK_READS: usize = 9;

fn has_the_shape_the_release_check_reads(timestamp: &str) -> bool {
    let Some(instant) = timestamp.strip_suffix('Z') else {
        return false;
    };
    let fraction = instant.split_once('.').map_or("", |(_, digits)| digits);
    fraction.len() <= MOST_FRACTION_DIGITS_THE_RELEASE_CHECK_READS
        && fraction.bytes().all(|digit| digit.is_ascii_digit())
}

#[test]
fn a_release_build_rebuilds_when_head_moves() -> Result<(), Box<dyn Error>> {
    let stamp = stamped(BuildProfile::Release)?;
    assert!(stamp.watches(&stamp.head_file), "{:#?}", stamp.lines);
    Ok(())
}

#[test]
fn a_development_build_embeds_only_the_target() -> Result<(), Box<dyn Error>> {
    let stamp = stamped(BuildProfile::Development)?;
    assert_eq!(stamp.embedded_env("VERGEN_GIT_SHA"), None);
    assert_eq!(stamp.embedded_env("VERGEN_BUILD_TIMESTAMP"), None);
    assert!(stamp.embedded_env("VERGEN_CARGO_TARGET_TRIPLE").is_some());
    Ok(())
}

#[test]
fn a_development_build_ignores_head() -> Result<(), Box<dyn Error>> {
    let stamp = stamped(BuildProfile::Development)?;
    assert!(!stamp.watches(&stamp.head_file), "{:#?}", stamp.lines);
    Ok(())
}
