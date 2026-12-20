//! Test machinery shared by the provider sub-binaries' test lanes.
//!
//! Homes the reusable pieces that would otherwise be mirrored across
//! `linear-cli` and `jira-cli`: the `exit_codes.rs` textual parser (so a parity
//! test reads the constants the same way in both crates) and the scenario-JSON
//! loader that turns a retired mock's expectation set into
//! `http-test-support` routes and `graphql-test-support` answers. It also
//! reads Rust source lexically for the workspace's source-boundary tests, and
//! publishes the settled executables that tests run under a deadline.

pub mod exit_codes;
pub mod scenario;
#[cfg(unix)]
pub mod settled_executable;
pub mod source_scan;

pub use crate::exit_codes::parse_u8_consts;
pub use crate::scenario::Scenario;
