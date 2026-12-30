//! Changes the two items of a move together, or puts both back.

use std::path::Path;
use std::path::PathBuf;

use corpus::lock::ExclusiveLock;
use corpus::lock::HeldLock;
use corpus::lock::LockName;
use corpus::scan::FileReader;
use corpus::AtomicWrite;
use corpus::StoreError;

pub struct ItemChange<'a> {
    pub path: &'a Path,
    pub original: &'a str,
    pub content: &'a str,
}

pub struct Move<'a> {
    pub source: ItemChange<'a>,
    pub follow_up: ItemChange<'a>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FoundOnDisk {
    NewContent,
    OriginalNotDurable,
    SomethingElse,
    Missing,
    Unreadable,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Unrestored {
    pub path: PathBuf,
    pub found: FoundOnDisk,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MoveFailure {
    /// Both items are as they were.
    RolledBack { cause: StoreError },
    /// `unrestored` names each item left changed, the source before the
    /// follow-up.
    RestoreIncomplete {
        cause: StoreError,
        unrestored: Vec<Unrestored>,
    },
}

impl ItemChange<'_> {
    /// `None` when the file holds its original.
    fn found(&self, reader: &dyn FileReader) -> Option<FoundOnDisk> {
        match reader.read(self.path) {
            Ok(Some(text)) if text == self.original => None,
            Ok(Some(text)) if text == self.content => {
                Some(FoundOnDisk::NewContent)
            }
            Ok(Some(_)) => Some(FoundOnDisk::SomethingElse),
            Ok(None) => Some(FoundOnDisk::Missing),
            Err(_) => Some(FoundOnDisk::Unreadable),
        }
    }

    fn put_back(
        &self,
        reader: &dyn FileReader,
        writer: &dyn AtomicWrite,
    ) -> Result<(), Unrestored> {
        let unrestored = |found| Unrestored {
            path: self.path.to_owned(),
            found,
        };
        match self.found(reader) {
            None => Ok(()),
            Some(FoundOnDisk::NewContent) => {
                let written = writer.write(self.path, self.original.as_bytes());
                match (written, self.found(reader)) {
                    (Ok(()), None) => Ok(()),
                    (Err(_), None) => {
                        Err(unrestored(FoundOnDisk::OriginalNotDurable))
                    }
                    (_, Some(found)) => Err(unrestored(found)),
                }
            }
            Some(changed_by_another) => Err(unrestored(changed_by_another)),
        }
    }
}

/// Locks both items in the order of their canonical paths, so two holders
/// never wait on each other.
///
/// # Errors
///
/// A [`StoreError`] when a path cannot be resolved or its lock taken.
pub fn lock_both(
    source: &Path,
    follow_up: &Path,
    locks: &dyn ExclusiveLock,
) -> Result<[HeldLock; 2], StoreError> {
    let (first, second) = if canonical(source)? <= canonical(follow_up)? {
        (source, follow_up)
    } else {
        (follow_up, source)
    };
    let lock = |path: &Path| locks.acquire(&LockName::ForFile(path.to_owned()));
    Ok([lock(first)?, lock(second)?])
}

fn canonical(path: &Path) -> Result<PathBuf, StoreError> {
    path.canonicalize().map_err(|error| StoreError::Io {
        path: path.display().to_string(),
        detail: error.to_string(),
    })
}

/// Writes the follow-up before the source: a move that is cut short then
/// leaves its criteria in both items, never in neither.
///
/// # Errors
///
/// A [`MoveFailure`] when either item could not be written.
pub fn write_move(
    change: &Move<'_>,
    reader: &dyn FileReader,
    writer: &dyn AtomicWrite,
) -> Result<(), MoveFailure> {
    let Move { source, follow_up } = change;
    if let Err(cause) =
        writer.write(follow_up.path, follow_up.content.as_bytes())
    {
        return Err(undo(cause, &[follow_up], reader, writer));
    }
    if let Err(cause) = writer.write(source.path, source.content.as_bytes()) {
        return Err(undo(cause, &[source, follow_up], reader, writer));
    }
    Ok(())
}

/// Stops at the first item that cannot be put back. Were the source left
/// without its criteria, taking them out of the follow-up would lose them.
fn undo(
    cause: StoreError,
    written: &[&ItemChange<'_>],
    reader: &dyn FileReader,
    writer: &dyn AtomicWrite,
) -> MoveFailure {
    for (index, item) in written.iter().enumerate() {
        if let Err(unrestored) = item.put_back(reader, writer) {
            let still_changed =
                written[index + 1..].iter().filter_map(|item| {
                    item.found(reader).map(|found| Unrestored {
                        path: item.path.to_owned(),
                        found,
                    })
                });
            return MoveFailure::RestoreIncomplete {
                cause,
                unrestored: std::iter::once(unrestored)
                    .chain(still_changed)
                    .collect(),
            };
        }
    }
    MoveFailure::RolledBack { cause }
}
