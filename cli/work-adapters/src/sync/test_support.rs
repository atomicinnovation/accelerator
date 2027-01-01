//! A sync record held in memory, for the tests of what reads or writes one.

use std::cell::Cell;
use std::cell::RefCell;
use std::collections::BTreeMap;
use std::path::Path;
use std::path::PathBuf;

use corpus::scan::DirReader;
use corpus::scan::FileReader;
use corpus::store::AtomicWrite;
use corpus::store::FileRemove;
use corpus::store::StoreError;

use crate::sync::baseline::Baseline;
use crate::sync::baseline::Entry;
use crate::sync::baseline_store::BaselineStore;
use crate::sync::baseline_store::RecordReader;

/// Files by path, each change counted and open to an injected failure.
#[derive(Default)]
pub struct MemoryFiles {
    files: RefCell<BTreeMap<PathBuf, Vec<u8>>>,
    writes: RefCell<Vec<PathBuf>>,
    removals: RefCell<Vec<PathBuf>>,
    changes: Cell<usize>,
    faults: RefCell<Vec<(Trigger, StoreError)>>,
    unreadable: RefCell<Vec<PathBuf>>,
}

enum Trigger {
    NthChange(usize),
    Path(PathBuf),
}

impl MemoryFiles {
    pub fn seed(
        &self,
        path: impl AsRef<Path>,
        content: &(impl AsRef<[u8]> + ?Sized),
    ) {
        self.files
            .borrow_mut()
            .insert(path.as_ref().to_path_buf(), content.as_ref().to_vec());
    }

    pub fn content(&self, path: impl AsRef<Path>) -> Option<String> {
        self.files
            .borrow()
            .get(path.as_ref())
            .map(|bytes| String::from_utf8_lossy(bytes).into_owned())
    }

    pub fn snapshot(&self) -> BTreeMap<PathBuf, Vec<u8>> {
        self.files.borrow().clone()
    }

    pub fn writes(&self) -> Vec<PathBuf> {
        self.writes.borrow().clone()
    }

    pub fn write_count(&self) -> usize {
        self.writes.borrow().len()
    }

    pub fn removals(&self) -> Vec<PathBuf> {
        self.removals.borrow().clone()
    }

    pub fn forget_changes(&self) {
        self.writes.borrow_mut().clear();
        self.removals.borrow_mut().clear();
        self.changes.set(0);
    }

    /// Fails the `nth` write or removal, counted from one.
    pub fn fail_nth_change(&self, nth: usize, error: StoreError) {
        self.faults
            .borrow_mut()
            .push((Trigger::NthChange(nth), error));
    }

    pub fn fail_changes_to(&self, path: impl AsRef<Path>, error: StoreError) {
        self.faults
            .borrow_mut()
            .push((Trigger::Path(path.as_ref().to_path_buf()), error));
    }

    pub fn refuse_reads_of(&self, path: impl AsRef<Path>) {
        self.unreadable
            .borrow_mut()
            .push(path.as_ref().to_path_buf());
    }

    fn admit_change(&self, path: &Path) -> Result<(), StoreError> {
        self.changes.set(self.changes.get() + 1);
        self.faults
            .borrow()
            .iter()
            .find(|(trigger, _)| match trigger {
                Trigger::NthChange(nth) => *nth == self.changes.get(),
                Trigger::Path(faulty) => faulty == path,
            })
            .map_or(Ok(()), |(_, error)| Err(error.clone()))
    }

    fn admit_read(&self, path: &Path) -> Result<(), kernel::Error> {
        if self.unreadable.borrow().iter().any(|held| held == path) {
            return Err(kernel::Error::Failed(format!(
                "reading {}: permission denied",
                path.display()
            )));
        }
        Ok(())
    }
}

impl FileReader for MemoryFiles {
    fn read(&self, path: &Path) -> Result<Option<String>, kernel::Error> {
        self.admit_read(path)?;
        self.files
            .borrow()
            .get(path)
            .map(|bytes| {
                String::from_utf8(bytes.clone()).map_err(|error| {
                    kernel::Error::Failed(format!(
                        "reading {}: {error}",
                        path.display()
                    ))
                })
            })
            .transpose()
    }
}

impl DirReader for MemoryFiles {
    fn list(&self, dir: &Path) -> Result<Option<Vec<String>>, kernel::Error> {
        self.admit_read(dir)?;
        let mut names: Vec<String> = self
            .files
            .borrow()
            .keys()
            .filter_map(|path| path.strip_prefix(dir).ok()?.iter().next())
            .map(|name| name.to_string_lossy().into_owned())
            .collect();
        names.dedup();
        Ok((!names.is_empty()).then_some(names))
    }
}

impl AtomicWrite for MemoryFiles {
    fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), StoreError> {
        self.admit_change(path)?;
        self.writes.borrow_mut().push(path.to_path_buf());
        self.seed(path, bytes);
        Ok(())
    }
}

impl FileRemove for MemoryFiles {
    fn remove(&self, path: &Path) -> Result<(), StoreError> {
        self.admit_change(path)?;
        self.removals.borrow_mut().push(path.to_path_buf());
        self.files.borrow_mut().remove(path);
        Ok(())
    }
}

/// `id`'s entry in the record beside `old_document`.
///
/// # Panics
///
/// When the record cannot be read.
#[allow(clippy::expect_used)]
pub fn entry_of(
    reader: &dyn RecordReader,
    old_document: impl AsRef<Path>,
    id: &str,
) -> Option<Entry> {
    recorded(reader, old_document).get(id).cloned()
}

/// Every entry of the record beside `old_document`.
///
/// # Panics
///
/// When the record cannot be read.
#[allow(clippy::expect_used)]
pub fn recorded(
    reader: &dyn RecordReader,
    old_document: impl AsRef<Path>,
) -> Baseline {
    let unwritten = MemoryFiles::default();
    let store = BaselineStore::new(
        old_document.as_ref().to_path_buf(),
        reader,
        &unwritten,
    );
    store.load().expect("the record is readable").0
}
