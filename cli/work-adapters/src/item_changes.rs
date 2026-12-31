//! Changes the two work items of a move together, or puts both back.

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
    /// The lines of each moved item.
    pub items: &'a [String],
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
    /// Why putting the work item back failed, when that was tried.
    pub failed_write: Option<StoreError>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MoveObstacle {
    FailedWrite(StoreError),
    /// Another program changed or removed the source since it was read.
    SourceChanged,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MoveFailure {
    /// The move left neither work item changed.
    RolledBack { cause: MoveObstacle },
    /// `unrestored` names each work item left changed, the source before the
    /// follow-up.
    RestoreIncomplete {
        cause: MoveObstacle,
        unrestored: Vec<Unrestored>,
    },
    /// Another program changed or removed the follow-up, which is left as
    /// found. The move did not change the source.
    FollowUpChanged,
    /// Another program saved over a work item that the move had written. Both
    /// are left as found.
    SavedOver {
        /// The lines of each moved item that the follow-up does not hold as
        /// the move wrote them.
        missing: Vec<String>,
        /// Whether the source holds a moved item again.
        is_back_in_source: bool,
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

    fn write(&self, writer: &dyn AtomicWrite) -> Result<(), StoreError> {
        writer.write(self.path, self.content.as_bytes())
    }

    fn put_back(
        &self,
        reader: &dyn FileReader,
        writer: &dyn AtomicWrite,
    ) -> Result<(), Unrestored> {
        let unrestored = |found, failed_write| Unrestored {
            path: self.path.to_owned(),
            found,
            failed_write,
        };
        match self.found(reader) {
            None => Ok(()),
            Some(FoundOnDisk::NewContent) => {
                let failed_write =
                    writer.write(self.path, self.original.as_bytes()).err();
                match (self.found(reader), failed_write) {
                    (None, None) => Ok(()),
                    (None, not_durable) => Err(unrestored(
                        FoundOnDisk::OriginalNotDurable,
                        not_durable,
                    )),
                    (Some(found), failed_write) => {
                        Err(unrestored(found, failed_write))
                    }
                }
            }
            Some(not_ours) => Err(unrestored(not_ours, None)),
        }
    }
}

/// Locks both work items in the order of their canonical paths, so two holders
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
/// leaves its checklist items in both work items, never in neither.
///
/// A program that takes no lock may save either work item meanwhile, so each
/// is read again just before a write that would overwrite its save, and both
/// once more after the last write.
///
/// # Errors
///
/// A [`MoveFailure`] when either work item could not be written, or did not
/// stay as it was read or written.
pub fn write_move(
    change: &Move<'_>,
    _locks: &[HeldLock; 2],
    reader: &dyn FileReader,
    writer: &dyn AtomicWrite,
) -> Result<(), MoveFailure> {
    let Move {
        source, follow_up, ..
    } = change;
    let undo = |cause, written: &[_]| undo(cause, written, reader, writer);
    if source.found(reader).is_some() {
        return Err(undo(MoveObstacle::SourceChanged, &[]));
    }
    if follow_up.found(reader).is_some() {
        return Err(MoveFailure::FollowUpChanged);
    }
    if let Err(error) = follow_up.write(writer) {
        return Err(undo(MoveObstacle::FailedWrite(error), &[follow_up]));
    }
    if follow_up.found(reader) != Some(FoundOnDisk::NewContent) {
        return Err(MoveFailure::FollowUpChanged);
    }
    if source.found(reader).is_some() {
        return Err(undo(MoveObstacle::SourceChanged, &[follow_up]));
    }
    if let Err(error) = source.write(writer) {
        return Err(undo(
            MoveObstacle::FailedWrite(error),
            &[source, follow_up],
        ));
    }
    look_for_a_later_save(change, reader)
}

/// Puts nothing back: another program is saving these files just now, and a
/// further write could replace one more of its saves.
fn look_for_a_later_save(
    change: &Move<'_>,
    reader: &dyn FileReader,
) -> Result<(), MoveFailure> {
    let Move {
        source,
        follow_up,
        items,
    } = change;
    let now = |path| reader.read(path).ok().flatten().unwrap_or_default();
    let source_now = now(source.path);
    let follow_up_now = now(follow_up.path);
    let is_back_in_source = items.iter().any(|item| {
        copies_of(item, &source_now) > copies_of(item, source.content)
    });
    let missing: Vec<_> = items
        .iter()
        .filter(|item| {
            copies_of(item, &follow_up_now) < copies_of(item, follow_up.content)
        })
        .cloned()
        .collect();
    if missing.is_empty() && !is_back_in_source {
        return Ok(());
    }
    Err(MoveFailure::SavedOver {
        missing,
        is_back_in_source,
    })
}

/// How often the lines of `item` stand in `text`, whatever ends each line.
fn copies_of(item: &str, text: &str) -> usize {
    let item: Vec<_> = item.lines().collect();
    let text: Vec<_> = text.lines().collect();
    text.windows(item.len().max(1))
        .filter(|lines| *lines == item)
        .count()
}

/// Stops at the first work item that cannot be put back. Were the source left
/// without the moved items, taking them out of the follow-up would lose them.
fn undo(
    cause: MoveObstacle,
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
                        failed_write: None,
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
