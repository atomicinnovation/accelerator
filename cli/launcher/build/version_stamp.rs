//! Only a release build is stamped with the commit and build time. Stamping
//! the commit watches the repository's `.git/HEAD`, which every jj workspace
//! shares, so a commit in one workspace rebuilt every other's launcher.
//!
//! vergen's `fail_on_error()` is intentionally not called: a git-less or
//! shallow build degrades to a placeholder rather than failing to compile.
//!
//! `crate_directory` must lie below the repository root: vergen checks the
//! git dir it watches against the process's own directory, and git prints
//! a relative one at the root.

use std::error::Error;
use std::path::Path;

use vergen_gitcl::{BuildBuilder, CargoBuilder, Emitter, GitclBuilder};

const SHORT_SHA: bool = false;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BuildProfile {
    Release,
    Development,
}

impl BuildProfile {
    pub fn from_cargo_profile(profile: &str) -> Self {
        if profile == "release" {
            Self::Release
        } else {
            Self::Development
        }
    }
}

pub fn version_stamp(
    profile: BuildProfile,
    crate_directory: &Path,
) -> Result<Emitter, Box<dyn Error>> {
    let mut emitter = Emitter::default();
    emitter.add_instructions(
        &CargoBuilder::default().target_triple(true).build()?,
    )?;
    if profile == BuildProfile::Release {
        let mut commit = GitclBuilder::default().sha(SHORT_SHA).build()?;
        commit.at_path(crate_directory.to_path_buf());
        emitter
            .add_instructions(
                &BuildBuilder::default().build_timestamp(true).build()?,
            )?
            .add_instructions(&commit)?;
    }
    Ok(emitter)
}
