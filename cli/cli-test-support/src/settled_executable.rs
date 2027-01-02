//! An executable a test can run under a deadline.
//!
//! macOS assesses a new executable the first time it runs, which can take
//! longer than the deadline. So each content is published once, under a name
//! its content fixes, in a directory every test run shares, and is reused
//! while it still holds that content.

use std::fmt::Write as _;
use std::fs;
use std::io::{self, ErrorKind};
use std::os::unix::fs::PermissionsExt as _;
use std::path::{Path, PathBuf};

use sha2::{Digest as _, Sha256};

/// Publishes `content` as an executable named `name` and its content's
/// fingerprint. The caller runs it once before any deadline counts.
///
/// # Errors
///
/// Fails when the shared directory or the executable cannot be written.
pub fn published(name: &str, content: &str) -> io::Result<PathBuf> {
    let dir = std::env::temp_dir().join(format!("accelerator-settled-{name}"));
    fs::create_dir_all(&dir)?;
    let destination = dir.join(format!("{name}-{}", fingerprint(content)));
    if !holds(&destination, content) {
        publish(&dir, content, &destination)?;
    }
    Ok(destination)
}

fn fingerprint(content: &str) -> String {
    Sha256::digest(content).iter().take(8).fold(
        String::new(),
        |mut hex, byte| {
            let _ = write!(hex, "{byte:02x}");
            hex
        },
    )
}

fn holds(executable: &Path, content: &str) -> bool {
    fs::read_to_string(executable).is_ok_and(|held| held == content)
}

/// Links a finished draft into place, so a concurrent test never runs a file
/// still open for writing, and the first executable published stays the one
/// every test runs.
fn publish(dir: &Path, content: &str, destination: &Path) -> io::Result<()> {
    let drafts = tempfile::tempdir_in(dir)?;
    let draft = drafts.path().join("draft");
    fs::write(&draft, content)?;
    fs::set_permissions(&draft, fs::Permissions::from_mode(0o755))?;
    match fs::hard_link(&draft, destination) {
        Err(error) if error.kind() == ErrorKind::AlreadyExists => {
            if holds(destination, content) {
                return Ok(());
            }
            fs::remove_file(destination)?;
            fs::hard_link(&draft, destination)
        }
        linked => linked,
    }
}
