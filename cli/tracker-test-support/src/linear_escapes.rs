//! A body that needs both of Linear's escapes, and that body as Linear is
//! sent it, written by hand so no test checks the escaper against itself.

pub const NEEDS_BOTH_LINEAR_ESCAPES: &str =
    "- owned by\n  0160.\n\nSee crates.io.\n";

pub const BOTH_LINEAR_ESCAPES: &str =
    "- owned by\n  0160\\.\n\nSee crates\\.io.\n";

/// A body holding the lines of [`NEEDS_BOTH_LINEAR_ESCAPES`] as Linear is
/// sent it.
#[must_use]
pub fn hand_escaped_for_linear(body: &str) -> String {
    body.replace("  0160.\n", "  0160\\.\n")
        .replace("crates.io.", "crates\\.io.")
}
