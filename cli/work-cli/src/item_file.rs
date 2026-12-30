//! Where a command that names a work-item file writes it.

use std::path::Path;
use std::path::PathBuf;

use corpus_adapters::FileCorpusStore;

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
