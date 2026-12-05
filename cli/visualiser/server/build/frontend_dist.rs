//! rust-embed bakes the frontend's bytes into the binary only where
//! `debug_assertions` is off, and elsewhere reads `dist/` from disk at
//! runtime, so a rebuilt frontend changes nothing the compiler sees. Rerunning
//! the build script for it anyway leaves `cargo check` units permanently
//! stale: rustc does not rewrite an unchanged `.rmeta`, which Cargo judges
//! them by.
//!
//! Cargo does not tell build scripts whether `debug_assertions` is on, so the
//! release profile stands in for it here. `frontend_dist_watched` lets the
//! crate refuse to compile where the two disagree.

use std::io::{self, Write};

// Duplicates `accelerator_visualiser::assets::FRONTEND_DIST_REL`: the build
// script runs before the crate compiles, so it cannot import from it.
pub const FRONTEND_DIST_REL: &str = "../frontend/dist";

const WATCHED_CFG: &str = "frontend_dist_watched";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum FrontendEmbedding {
    Embedded,
    ReadAtRuntime,
}

impl FrontendEmbedding {
    pub fn from_cargo_profile(profile: &str) -> Self {
        if profile == "release" {
            Self::Embedded
        } else {
            Self::ReadAtRuntime
        }
    }
}

pub fn watch_the_built_frontend(
    embedding: FrontendEmbedding,
    out: &mut impl Write,
) -> io::Result<()> {
    if embedding == FrontendEmbedding::Embedded {
        writeln!(out, "cargo:rerun-if-changed={FRONTEND_DIST_REL}")?;
        writeln!(out, "cargo:rustc-cfg={WATCHED_CFG}")?;
    }
    Ok(())
}

pub fn declare_the_frontend_watch_cfg(out: &mut impl Write) -> io::Result<()> {
    writeln!(out, "cargo:rustc-check-cfg=cfg({WATCHED_CFG})")
}
