//! How a command that names a work-item file locks, reads and writes it.

use std::os::unix::fs::MetadataExt as _;
use std::path::Path;
use std::path::PathBuf;

use corpus::lock::ExclusiveLock as _;
use corpus::lock::HeldLock;
use corpus::lock::LockName;
use corpus::AtomicWrite;
use corpus::StoreError;
use corpus_adapters::FileCorpusStore;
use corpus_adapters::LockdirLock;

/// `path`, with a bare file name put in the working directory by name: a
/// store cannot be opened at a bare name's parent, which is empty.
pub fn with_directory(path: &Path) -> PathBuf {
    match path.parent() {
        Some(parent) if parent.as_os_str().is_empty() => {
            Path::new(".").join(path)
        }
        _ => path.to_owned(),
    }
}

pub fn work_dir_of(path: &Path) -> &Path {
    path.parent().unwrap_or_else(|| Path::new("."))
}

pub fn store_beside(path: &Path) -> FileCorpusStore {
    FileCorpusStore::new(work_dir_of(path))
}

pub fn lock(path: &Path) -> Result<HeldLock, String> {
    LockdirLock::new(work_dir_of(path))
        .acquire(&LockName::ForFile(path.to_owned()))
        .map_err(|error| not_locked(&error))
}

pub fn not_locked(error: &StoreError) -> String {
    format!("could not acquire the update lock: {error}")
}

pub fn read(path: &Path) -> Result<String, String> {
    std::fs::read_to_string(path).map_err(|error| unreadable(path, &error))
}

pub fn unreadable(path: &Path, error: &std::io::Error) -> String {
    format!("could not read {}: {error}", path.display())
}

pub fn write(path: &Path, content: &str) -> Result<(), String> {
    BesideEachFile
        .write(path, content.as_bytes())
        .map_err(|error| error.to_string())
}

/// Writes each file through a store at its own directory, as a store writes
/// nowhere else.
pub struct BesideEachFile;

impl AtomicWrite for BesideEachFile {
    fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), StoreError> {
        AtomicWrite::write(&store_beside(path), path, bytes)
    }
}

/// Whether both paths lead to one file, through links or another spelling.
///
/// # Errors
///
/// The [`std::io::Error`] of the path that cannot be looked up.
pub fn is_one_file(one: &Path, other: &Path) -> std::io::Result<bool> {
    let (one, other) = (one.metadata()?, other.metadata()?);
    Ok((one.dev(), one.ino()) == (other.dev(), other.ino()))
}

/// The file that `path` leads to when `path` itself is a symbolic link. A
/// link to a directory on the way there does not count: a write goes through
/// it, but would replace a link to the file.
pub fn target_of_link(path: &Path) -> Option<PathBuf> {
    path.is_symlink()
        .then(|| path.canonicalize().ok())
        .flatten()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_a_bare_file_name_is_given_a_directory() {
        for (given, expected) in [
            ("0001.md", "./0001.md"),
            ("./0001.md", "./0001.md"),
            ("meta/work/0001.md", "meta/work/0001.md"),
            ("../0001.md", "../0001.md"),
            ("/meta/work/0001.md", "/meta/work/0001.md"),
        ] {
            assert_eq!(
                with_directory(Path::new(given)).as_os_str(),
                expected,
                "{given}"
            );
        }
    }
}
