//! Where a command that names a work-item file writes it.

use std::path::Path;

use corpus_adapters::FileCorpusStore;

pub fn work_dir_of(path: &Path) -> &Path {
    path.parent().unwrap_or_else(|| Path::new("."))
}

pub fn store_beside(path: &Path) -> FileCorpusStore {
    FileCorpusStore::new(work_dir_of(path))
}
