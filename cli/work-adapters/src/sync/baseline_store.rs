//! The sync record's persistence: every read and write of an entry, through
//! injected ports on both sides.

use std::collections::BTreeSet;
use std::path::Path;
use std::path::PathBuf;

use corpus::scan::DirReader;
use corpus::scan::FileReader;
use corpus::store::StoreError;

use crate::sync::baseline;
use crate::sync::baseline::Baseline;
use crate::sync::baseline::Degradation;
use crate::sync::baseline::Entry;
use crate::sync::files::SyncStore;
use work::sync::MarkChange;
use work::sync::MarkStanding;
use work::sync::PushFidelity;

/// What the record is read through: its files, and the folder that holds them.
pub trait RecordReader: FileReader + DirReader {}

impl<T: FileReader + DirReader + ?Sized> RecordReader for T {}

/// Reads and writes one tracker's sync record.
///
/// An item's entry is in a file of its own. The old document, which older
/// releases write, counts for the items that have no such file. Nothing adds to
/// it or changes an entry in it; an entry that is removed is taken out of it.
///
/// Every mutation reads what it changes again, rather than holding the record
/// for a whole run, which would widen the lost-update window from a single
/// write to the entire run.
///
/// The read side is injected as well as the write side: with a write-only
/// seam, a spy `SyncStore` would see the writes while reads still came
/// from disk, so successive writes would each start from the pre-run record.
pub struct BaselineStore<'a> {
    old_document: PathBuf,
    reader: &'a dyn RecordReader,
    writer: &'a dyn SyncStore,
}

/// What a finished run leaves on the entries it did not write item by item.
#[derive(Debug, Clone, Copy, Default)]
pub struct RunSettlement<'a> {
    pub blank: &'a [&'a str],
    pub judged: &'a [(String, PushFidelity)],
}

/// Whether accepting `id`'s rewrite found one to accept.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RewriteAcceptance {
    Accepted,
    NothingMarked,
    /// A later build recorded something this one cannot read.
    MarkUnreadable,
}

/// One file of the record, and the content a change leaves it with.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RecordChange {
    pub path: PathBuf,
    /// `None` when the change removes the file.
    pub content: Option<String>,
}

enum OwnEntry {
    Absent,
    Held(Box<Entry>),
    Damaged(PathBuf),
}

impl<'a> BaselineStore<'a> {
    #[must_use]
    pub const fn new(
        old_document: PathBuf,
        reader: &'a dyn RecordReader,
        writer: &'a dyn SyncStore,
    ) -> Self {
        Self {
            old_document,
            reader,
            writer,
        }
    }

    /// The old document's path, beside which the entry files have their
    /// folder.
    #[must_use]
    pub fn path(&self) -> &Path {
        &self.old_document
    }

    /// Whether any sync has left a record, a damaged or an unreadable one
    /// included.
    #[must_use]
    pub fn holds_a_record(&self) -> bool {
        let has_no_entry_files =
            matches!(self.ids_with_own_files(), Ok(ids) if ids.is_empty());
        !has_no_entry_files
            || !matches!(self.reader.read(&self.old_document), Ok(None))
    }

    /// Reads every entry, reporting what the record has lost rather than
    /// hiding it.
    ///
    /// # Errors
    ///
    /// [`StoreError`] when the old document or the folder of the entry files
    /// cannot be read for a reason other than "it does not exist".
    pub fn load(&self) -> Result<(Baseline, Vec<Degradation>), StoreError> {
        self.entries_of(&self.ids_with_own_files()?)
    }

    fn ids_with_own_files(&self) -> Result<Vec<String>, StoreError> {
        let folder = baseline::entries_folder(&self.old_document);
        let names = self
            .reader
            .list(&folder)
            .map_err(|error| unreadable(&folder, &error))?;
        let ids: BTreeSet<String> = names
            .unwrap_or_default()
            .iter()
            .filter_map(|name| name.strip_suffix(".json"))
            .map(str::to_ascii_lowercase)
            .collect();
        Ok(ids.into_iter().collect())
    }

    /// The old document's entries with those of `ids` as their own files have
    /// them.
    ///
    /// The own files are read before the old document, the reverse of the
    /// order a removal writes in, so a reader beside a removal never finds the
    /// old entry in use again.
    fn entries_of<S: AsRef<str>>(
        &self,
        ids: &[S],
    ) -> Result<(Baseline, Vec<Degradation>), StoreError> {
        let own: Vec<(&str, OwnEntry)> = ids
            .iter()
            .map(|id| (id.as_ref(), self.own_entry(id.as_ref())))
            .collect();
        let (mut baseline, degradation) = self.old_entries()?;
        let mut degradations = Vec::from_iter(degradation);
        for (id, own) in own {
            match own {
                OwnEntry::Absent => {}
                OwnEntry::Held(entry) => baseline.set(id, *entry),
                OwnEntry::Damaged(path) => {
                    baseline.remove(id);
                    degradations
                        .push(Degradation::EntryFileUnreadable { path });
                }
            }
        }
        Ok((baseline, degradations))
    }

    fn own_entry(&self, id: &str) -> OwnEntry {
        let Some(path) = baseline::entry_path(&self.old_document, id) else {
            return OwnEntry::Absent;
        };
        match self.reader.read(&path) {
            Ok(None) => OwnEntry::Absent,
            Ok(Some(content)) => Entry::read(&content)
                .map_or(OwnEntry::Damaged(path), |entry| {
                    OwnEntry::Held(Box::new(entry))
                }),
            Err(_) => OwnEntry::Damaged(path),
        }
    }

    fn old_entries(
        &self,
    ) -> Result<(Baseline, Option<Degradation>), StoreError> {
        Ok(Baseline::read(self.old_content()?.as_deref()))
    }

    fn old_content(&self) -> Result<Option<String>, StoreError> {
        self.reader
            .read(&self.old_document)
            .map_err(|error| unreadable(&self.old_document, &error))
    }

    /// Writes `id`'s entry, its rewrite mark as `change` leaves the one
    /// recorded before, and keeping every key the earlier entry held that
    /// this build does not know. An entry that would differ only in the time
    /// of its sync is left as it is. Returns the entry as it then stands.
    ///
    /// # Errors
    ///
    /// [`StoreError`] on either the read or the write, and
    /// [`StoreError::UnsafePath`] holding an `id` that is no file name.
    pub fn record(
        &self,
        id: &str,
        entry: Entry,
        change: MarkChange<'_>,
    ) -> Result<Entry, StoreError> {
        let (held, _) = self.entries_of(&[id])?;
        let held = held.get(id);
        let entry = match (entry, held) {
            (Entry::Split(recorded), Some(Entry::Split(previous))) => {
                Entry::Split(recorded.superseding(previous, change))
            }
            (Entry::Split(recorded), _) => {
                Entry::Split(recorded.marked(change))
            }
            (entry, _) => entry,
        };
        self.save(id, held, entry)
    }

    fn save(
        &self,
        id: &str,
        held: Option<&Entry>,
        entry: Entry,
    ) -> Result<Entry, StoreError> {
        if let Some(held) =
            held.filter(|held| held.records_the_same_sync_as(&entry))
        {
            return Ok(held.clone());
        }
        self.apply(&self.written(id, &entry)?)?;
        Ok(entry)
    }

    fn written(
        &self,
        id: &str,
        entry: &Entry,
    ) -> Result<RecordChange, StoreError> {
        Ok(RecordChange {
            path: baseline::entry_path(&self.old_document, id).ok_or_else(
                || StoreError::UnsafePath {
                    path: id.to_owned(),
                },
            )?,
            content: Some(format!("{}\n", entry.render())),
        })
    }

    fn apply(&self, change: &RecordChange) -> Result<(), StoreError> {
        change
            .content
            .as_ref()
            .map_or_else(
                || self.writer.remove(&change.path),
                |content| self.writer.write(&change.path, content.as_bytes()),
            )
            .map_err(|error| naming_the_file(&change.path, error))
    }

    /// Accepts the rewrite `id`'s entry is marked with, writing nothing when
    /// it is marked with none.
    ///
    /// # Errors
    ///
    /// [`StoreError`] on either the read or the write, and when `id` has no
    /// entry that can be read while a damaged file may hold one.
    pub fn accept_rewrite(
        &self,
        id: &str,
    ) -> Result<RewriteAcceptance, StoreError> {
        let (baseline, degradations) = self.entries_of(&[id])?;
        let Some(held) = baseline.get(id) else {
            return degradations
                .iter()
                .find_map(|degradation| self.hiding_an_entry(degradation))
                .map_or(Ok(RewriteAcceptance::NothingMarked), Err);
        };
        let Entry::Split(entry) = held else {
            return Ok(RewriteAcceptance::NothingMarked);
        };
        match entry.mark().standing() {
            MarkStanding::Marked | MarkStanding::Accepted(_) => {}
            MarkStanding::Unreadable => {
                return Ok(RewriteAcceptance::MarkUnreadable);
            }
            MarkStanding::Unjudged
            | MarkStanding::Preserved
            | MarkStanding::Unjudgeable => {
                return Ok(RewriteAcceptance::NothingMarked);
            }
        }
        let accepted = entry.clone().marked(MarkChange::Accept);
        self.save(id, Some(held), Entry::Split(accepted))?;
        Ok(RewriteAcceptance::Accepted)
    }

    fn hiding_an_entry(&self, degradation: &Degradation) -> Option<StoreError> {
        match degradation {
            Degradation::Unparseable { detail } => {
                Some(malformed(&self.old_document, detail))
            }
            Degradation::EntryFileUnreadable { path } => {
                Some(malformed(path, "the sync entry could not be read"))
            }
            Degradation::EntriesDiscarded { .. } => None,
        }
    }

    /// Writes `id`'s entry exactly as given, for a test to start from.
    ///
    /// # Errors
    ///
    /// [`StoreError`] on the write.
    #[cfg(feature = "test-support")]
    pub fn seed(&self, id: &str, entry: &Entry) -> Result<(), StoreError> {
        self.apply(&self.written(id, entry)?)
    }

    /// Takes `id`'s entry out of both places, writing nothing when it is in
    /// neither.
    ///
    /// # Errors
    ///
    /// [`StoreError`] on a read or a write, and while the old document cannot
    /// be parsed, since restoring it would bring the entry back. The own file
    /// is then still there.
    pub fn remove(&self, id: &str) -> Result<(), StoreError> {
        let (_, degradation) = self.old_entries()?;
        if let Some(Degradation::Unparseable { detail }) = degradation {
            return Err(malformed(&self.old_document, &detail));
        }
        self.apply_all(&self.after_removing(id)?)
    }

    /// Moves `old`'s entry to `new`, leaving every other entry as it is. An
    /// absent entry, or one whose ID changes only in letter case, writes
    /// nothing.
    ///
    /// # Errors
    ///
    /// [`StoreError`] on either a read or a write. A rename that stopped
    /// half-way can be repeated.
    pub fn rename(&self, old: &str, new: &str) -> Result<(), StoreError> {
        self.apply_all(&self.after_renaming(old, new)?)
    }

    /// What [`Self::rename`] has to change, in the order it changes it.
    ///
    /// # Errors
    ///
    /// [`StoreError`] on the read, and when `new` is no file name.
    pub fn after_renaming(
        &self,
        old: &str,
        new: &str,
    ) -> Result<Vec<RecordChange>, StoreError> {
        if old.eq_ignore_ascii_case(new) {
            return Ok(Vec::new());
        }
        let (held, _) = self.entries_of(&[old])?;
        let mut changes = Vec::new();
        if let Some(entry) = held.get(old) {
            changes.push(self.written(new, entry)?);
        }
        changes.extend(self.after_removing(old)?);
        Ok(changes)
    }

    /// The old document comes first: a removal that stops between the two
    /// leaves the own file, which still wins, and never the older entry alone.
    fn after_removing(
        &self,
        id: &str,
    ) -> Result<Vec<RecordChange>, StoreError> {
        let without_the_entry = self
            .old_content()?
            .and_then(|content| baseline::without_entry(&content, id))
            .map(|content| RecordChange {
                path: self.old_document.clone(),
                content: Some(content),
            });
        let own_file = match self.own_entry(id) {
            OwnEntry::Absent => None,
            OwnEntry::Held(_) | OwnEntry::Damaged(_) => {
                baseline::entry_path(&self.old_document, id)
            }
        };
        Ok(without_the_entry
            .into_iter()
            .chain(own_file.map(|path| RecordChange {
                path,
                content: None,
            }))
            .collect())
    }

    fn apply_all(&self, changes: &[RecordChange]) -> Result<(), StoreError> {
        changes.iter().try_for_each(|change| self.apply(change))
    }

    /// Forgets the named items' local digests and keeps the verdicts the run
    /// reached on entries that recorded none. An entry that stays as it was is
    /// not written, and none takes a new time. One that cannot be written does
    /// not stop the others.
    ///
    /// # Errors
    ///
    /// Every [`StoreError`] met, on the read or on a write.
    pub fn finalise_run(
        &mut self,
        settlement: &RunSettlement<'_>,
    ) -> Result<(), Vec<StoreError>> {
        let RunSettlement { blank, judged } = *settlement;
        let (before, _) = self.load().map_err(|error| vec![error])?;
        let mut settled = before.clone();
        for id in blank {
            if let Some(entry) = settled.get(id).cloned() {
                settled.set(id, entry.without_local_digests());
            }
        }
        for (id, fidelity) in judged {
            settled.judge(id, fidelity);
        }
        let ids: BTreeSet<&str> = blank
            .iter()
            .copied()
            .chain(judged.iter().map(|(id, _)| id.as_str()))
            .collect();
        let failures: Vec<StoreError> = ids
            .into_iter()
            .filter_map(|id| {
                let entry = settled.get(id)?.clone();
                self.save(id, before.get(id), entry).err()
            })
            .collect();
        if failures.is_empty() {
            Ok(())
        } else {
            Err(failures)
        }
    }
}

/// A write refused for its folder names the folder alone, which does not say
/// whose entry was lost.
fn naming_the_file(path: &Path, error: StoreError) -> StoreError {
    match error {
        StoreError::NotWritable { detail, .. } => StoreError::NotWritable {
            path: path.display().to_string(),
            detail,
        },
        other => other,
    }
}

fn malformed(path: &Path, detail: &str) -> StoreError {
    StoreError::Malformed {
        path: path.display().to_string(),
        detail: detail.to_owned(),
    }
}

fn unreadable(path: &Path, error: &kernel::Error) -> StoreError {
    StoreError::Io {
        path: path.display().to_string(),
        detail: error.to_string(),
    }
}

#[cfg(test)]
#[allow(clippy::panic)]
mod tests {
    use std::cell::Cell;
    use std::path::Path;
    use std::path::PathBuf;

    use corpus::scan::DirReader;
    use corpus::scan::FileReader;
    use corpus::store::StoreError;
    use serde_json::Value;
    use tracker::RemoteTimestamp;
    use work::sync::ChangedLine;
    use work::sync::DualRecipeFingerprints;
    use work::sync::LegacyHashes;
    use work::sync::LocalFingerprints;
    use work::sync::MarkChange;
    use work::sync::PushFidelity;
    use work::sync::RemoteFingerprints;
    use work::sync::SplitFingerprints;

    use super::BaselineStore;
    use super::RewriteAcceptance;
    use super::RunSettlement;
    use crate::sync::baseline::Degradation;
    use crate::sync::baseline::Entry;
    use crate::sync::baseline::SyncStamps;
    use crate::sync::push_fidelity::digested;
    use crate::sync::rewrite_mark::MarkState;
    use crate::sync::test_support::entry_of;
    use crate::sync::test_support::old_document;
    use crate::sync::test_support::MemoryFiles;

    const OLD: &str = "linear/last-sync.json";

    fn own(id: &str) -> String {
        format!("linear/last-sync/{id}.json")
    }

    fn store(files: &MemoryFiles) -> BaselineStore<'_> {
        BaselineStore::new(PathBuf::from(OLD), files, files)
    }

    fn files_with_old(entries: &[(&str, Entry)]) -> MemoryFiles {
        let files = MemoryFiles::default();
        files.seed(OLD, &old_document(entries));
        files
    }

    fn entry_in(files: &MemoryFiles, id: &str) -> Option<Entry> {
        entry_of(files, OLD, id)
    }

    fn entry(local_hash: &str) -> Entry {
        Entry::Legacy {
            stamps: SyncStamps {
                remote_updated_at: RemoteTimestamp::NotRead,
                local_synced_at: 0,
            },
            legacy: LegacyHashes {
                local: Some(local_hash.to_owned()),
                remote: None,
            },
        }
    }

    fn recorded_at(epoch: u64) -> Entry {
        Entry::recorded(
            SyncStamps {
                remote_updated_at: RemoteTimestamp::Reported("u".to_owned()),
                local_synced_at: epoch,
            },
            DualRecipeFingerprints {
                legacy: LegacyHashes::default(),
                split: SplitFingerprints {
                    local: None,
                    remote: None,
                },
            },
        )
    }

    fn write_failure(path: &str) -> StoreError {
        StoreError::Io {
            path: path.to_owned(),
            detail: "injected failure".to_owned(),
        }
    }

    fn removals_and_writes(files: &MemoryFiles) -> usize {
        files.write_count() + files.removals().len()
    }

    const UNKNOWN_RECIPE: &str = "{\"digest_recipe\":2,\"local_hash\":\"l\"}";

    const MARKED: &str = "{\
        \"aardvark\":[1],\"digest_recipe\":1,\"local_body_hash\":\"b\",\
        \"local_fields_hash\":\"f\",\"local_frontmatter_hash\":\"m\",\
        \"local_hash\":\"l\",\"local_synced_at\":1,\
        \"remote_body_hash\":\"rb\",\"remote_fields_hash\":\"rf\",\
        \"remote_hash\":\"r\",\"remote_updated_at\":\"t\",\
        \"rewritten_on_push\":{\"digest\":\"earlier\",\
        \"lines\":[{\"section\":\"Notes\",\
        \"sent\":\"a\",\"stored\":\"b\"}],\"more\":0,\
        \"sections\":[\"Notes\"]}}";

    fn read(entry: &str) -> Entry {
        Entry::read(entry).unwrap_or_else(|| panic!("an entry: {entry}"))
    }

    fn rewrite() -> PushFidelity {
        PushFidelity::Rewritten {
            changes: digested([ChangedLine::new("Notes", "c", "d")])
                .unwrap_or_else(|| unreachable!("a line is given")),
        }
    }

    fn mark_in(files: &MemoryFiles, id: &str) -> MarkState {
        match entry_in(files, id) {
            Some(Entry::Split(split)) => split.mark().clone(),
            other => panic!("a split entry: {other:?}"),
        }
    }

    #[test]
    fn an_entry_is_written_to_its_own_file() -> Result<(), StoreError> {
        let files = MemoryFiles::default();

        store(&files).record("PP-12", recorded_at(1), MarkChange::Keep)?;

        assert_eq!(
            files.content(own("pp-12")),
            Some(format!("{}\n", recorded_at(1).render()))
        );
        assert_eq!(files.snapshot().len(), 1);
        Ok(())
    }

    #[test]
    fn recording_an_entry_leaves_the_old_document_alone(
    ) -> Result<(), StoreError> {
        let files = files_with_old(&[("A", entry("a")), ("B", entry("b"))]);
        let before = files.content(OLD);

        store(&files).record("A", entry("newer"), MarkChange::Keep)?;

        assert_eq!(files.content(OLD), before);
        assert_eq!(entry_in(&files, "A"), Some(entry("newer")));
        assert_eq!(entry_in(&files, "B"), Some(entry("b")));
        Ok(())
    }

    #[test]
    fn an_own_file_wins_over_the_old_document() {
        let files =
            files_with_old(&[("PP-12", entry("old")), ("pp-12", entry("o"))]);
        files.seed(own("pp-12"), &entry("own").render());

        for id in ["PP-12", "pp-12"] {
            assert_eq!(entry_in(&files, id), Some(entry("own")), "{id}");
        }
    }

    #[test]
    fn an_entry_of_every_kind_is_read_from_either_place(
    ) -> Result<(), StoreError> {
        let without_a_mark = recorded_at(3).render();
        for raw in [
            MARKED,
            UNKNOWN_RECIPE,
            &without_a_mark,
            &entry("legacy").render(),
        ] {
            let in_the_old_document = files_with_old(&[("0001", read(raw))]);
            let in_its_own_file = MemoryFiles::default();
            in_its_own_file.seed(own("0001"), raw);

            for files in [&in_the_old_document, &in_its_own_file] {
                let (record, degradations) = store(files).load()?;

                assert_eq!(degradations, [], "{raw}");
                assert_eq!(
                    record.get("0001").map(Entry::render).as_deref(),
                    Some(raw)
                );
            }
        }
        Ok(())
    }

    #[test]
    fn unknown_keys_survive_every_write() -> Result<(), StoreError> {
        let rewritten = rewrite();
        for change in [
            MarkChange::Judged(&rewritten),
            MarkChange::Created(Some(&PushFidelity::Preserved)),
            MarkChange::Agreed,
            MarkChange::Keep,
        ] {
            let files = files_with_old(&[("0001", read(MARKED))]);

            store(&files).record("0001", recorded_at(2), change)?;

            assert!(
                files
                    .content(own("0001"))
                    .is_some_and(|own| own.contains("\"aardvark\":[1]")),
                "{change:?}"
            );
        }
        let blanked = files_with_old(&[("0001", read(MARKED))]);
        store(&blanked)
            .finalise_run(&RunSettlement {
                blank: &["0001"],
                ..RunSettlement::default()
            })
            .map_err(|mut failures| failures.remove(0))?;
        let own_file = blanked.content(own("0001")).unwrap_or_default();
        assert!(own_file.contains("\"aardvark\":[1]"), "{own_file}");
        assert!(own_file.contains("\"rewritten_on_push\""), "{own_file}");
        Ok(())
    }

    #[test]
    fn an_entry_that_differs_from_the_old_document_only_in_time_gets_no_file(
    ) -> Result<(), StoreError> {
        let files = files_with_old(&[("0001", recorded_at(1))]);
        let before = files.snapshot();

        let held =
            store(&files).record("0001", recorded_at(2), MarkChange::Keep)?;

        assert_eq!(held, recorded_at(1));
        assert_eq!(files.snapshot(), before);
        assert_eq!(removals_and_writes(&files), 0);
        Ok(())
    }

    #[test]
    fn recording_an_entry_that_differs_only_in_time_writes_nothing(
    ) -> Result<(), StoreError> {
        let files = MemoryFiles::default();
        store(&files).record("0001", recorded_at(1), MarkChange::Keep)?;
        let before = files.snapshot();
        files.forget_changes();

        store(&files).record("0001", recorded_at(2), MarkChange::Keep)?;

        assert_eq!(files.snapshot(), before);
        assert_eq!(removals_and_writes(&files), 0);
        Ok(())
    }

    fn damaged() -> Vec<(&'static str, MemoryFiles)> {
        let damaged_by = |content: &[u8]| {
            let files =
                files_with_old(&[("A", entry("old")), ("B", entry("b"))]);
            files.seed(own("a"), content);
            files
        };
        let whole = entry("own").render();
        let refused = damaged_by(whole.as_bytes());
        refused.refuse_reads_of(own("a"));
        vec![
            (
                "conflict markers",
                damaged_by(b"<<<<<<< ours\n{}\n=======\n{}\n>>>>>>> theirs\n"),
            ),
            (
                "two whole entries",
                damaged_by(format!("{whole}\n{whole}\n").as_bytes()),
            ),
            ("cut off", damaged_by(&whole.as_bytes()[..whole.len() - 4])),
            ("empty", damaged_by(b"")),
            ("an array", damaged_by(b"[]\n")),
            ("not UTF-8", damaged_by(&[b'{', 0xff, b'}'])),
            ("a read error", refused),
        ]
    }

    #[test]
    fn a_damaged_own_file_hides_the_old_entry() -> Result<(), StoreError> {
        for (damage, files) in damaged() {
            let (record, degradations) = store(&files).load()?;

            assert_eq!(record.get("A"), None, "{damage}");
            assert_eq!(record.get("B"), Some(&entry("b")), "{damage}");
            assert_eq!(
                degradations,
                [Degradation::EntryFileUnreadable {
                    path: PathBuf::from(own("a"))
                }],
                "{damage}"
            );
        }
        Ok(())
    }

    #[test]
    fn recording_over_a_damaged_own_file_replaces_it() -> Result<(), StoreError>
    {
        for (damage, files) in damaged() {
            store(&files).record("A", entry("whole"), MarkChange::Keep)?;

            assert_eq!(
                files.content(own("a")),
                Some(format!("{}\n", entry("whole").render())),
                "{damage}"
            );
        }
        Ok(())
    }

    #[test]
    fn a_folder_or_an_old_document_that_cannot_be_read_stops_a_load() {
        for refused in [OLD, "linear/last-sync"] {
            let files = files_with_old(&[("A", entry("a"))]);
            files.seed(own("b"), &entry("b").render());
            files.refuse_reads_of(refused);

            let error = store(&files).load().err().map(|e| e.to_string());

            assert!(
                error.is_some_and(|error| error.contains(refused)),
                "{refused}"
            );
            assert!(store(&files).holds_a_record(), "{refused}");
        }
    }

    #[test]
    fn a_record_is_held_by_either_place() {
        let old = files_with_old(&[]);
        let own_file = MemoryFiles::default();
        own_file.seed(own("a"), &entry("a").render());
        let beside = MemoryFiles::default();
        beside.seed("linear/last-sync/note.md", "");
        beside.seed("linear/catalogue.json", "{}");

        assert!(store(&old).holds_a_record());
        assert!(store(&own_file).holds_a_record());
        assert!(!store(&beside).holds_a_record());
        assert!(!store(&MemoryFiles::default()).holds_a_record());
        beside.refuse_reads_of("linear/last-sync");
        assert!(store(&beside).holds_a_record());
    }

    const AWKWARD_OLD: &str = "{\"timestamp\":9,\"later\":{\"x\":[null]},\
        \"items\":{\"PP-12\":{\"local_hash\":\"a\"},\"odd\":\"no object\",\
        \"pp-12\":{\"local_hash\":\"b\"},\
        \"PP-13\":{\"digest_recipe\":1,\"novel\":[1.5,\"é\"]}}}\n";

    #[test]
    fn a_removal_reaches_both_places() -> Result<(), StoreError> {
        let files = MemoryFiles::default();
        files.seed(OLD, AWKWARD_OLD);
        files.seed(own("pp-12"), &entry("own").render());

        store(&files).remove("Pp-12")?;

        assert_eq!(files.content(own("pp-12")), None);
        let mut expected = json(AWKWARD_OLD);
        if let Some(items) = expected["items"].as_object_mut() {
            items.remove("PP-12");
            items.remove("pp-12");
        }
        let left = files.content(OLD).unwrap_or_default();
        assert_eq!(json(&left), expected);
        assert_eq!(left.matches('\n').count(), 1, "{left}");
        assert!(left.ends_with('\n'), "{left}");
        Ok(())
    }

    fn json(text: &str) -> Value {
        serde_json::from_str(text).unwrap_or_else(|error| panic!("{error}"))
    }

    #[test]
    fn a_removal_of_an_entry_in_neither_place_writes_nothing(
    ) -> Result<(), StoreError> {
        for files in
            [MemoryFiles::default(), files_with_old(&[("B", entry("b"))])]
        {
            store(&files).remove("A")?;

            assert_eq!(removals_and_writes(&files), 0);
        }
        Ok(())
    }

    #[test]
    fn a_removal_that_cannot_change_the_old_document_keeps_the_own_file() {
        let unwritable = files_with_old(&[("A", entry("old"))]);
        unwritable.fail_changes_to(OLD, write_failure(OLD));
        let unparseable = MemoryFiles::default();
        unparseable.seed(OLD, "<<<<<<< ours\n{}\n");

        for files in [unwritable, unparseable] {
            files.seed(own("a"), &entry("own").render());
            let before = files.snapshot();

            let refused = store(&files).remove("A");

            assert!(refused.is_err_and(|error| error.to_string().contains(OLD)));
            assert_eq!(files.snapshot(), before);
        }
    }

    #[test]
    fn a_removal_that_stops_half_way_never_leaves_the_older_entry() {
        let files = files_with_old(&[("A", entry("old"))]);
        files.seed(own("a"), &entry("own").render());
        files.fail_changes_to(own("a"), write_failure("own"));

        assert!(store(&files).remove("A").is_err());

        assert_eq!(entry_in(&files, "A"), Some(entry("own")));
        assert_eq!(files.writes(), [PathBuf::from(OLD)]);
    }

    struct RemovingBeforeRead<'a> {
        files: &'a MemoryFiles,
        nth: usize,
        reads: Cell<usize>,
    }

    impl FileReader for RemovingBeforeRead<'_> {
        fn read(&self, path: &Path) -> Result<Option<String>, kernel::Error> {
            self.reads.set(self.reads.get() + 1);
            if self.reads.get() == self.nth {
                store(self.files)
                    .remove("A")
                    .unwrap_or_else(|error| panic!("{error}"));
            }
            self.files.read(path)
        }
    }

    impl DirReader for RemovingBeforeRead<'_> {
        fn list(
            &self,
            dir: &Path,
        ) -> Result<Option<Vec<String>>, kernel::Error> {
            self.files.list(dir)
        }
    }

    #[test]
    fn a_load_beside_a_removal_never_finds_the_older_entry(
    ) -> Result<(), StoreError> {
        for (nth, found) in [(1, None), (2, Some(entry("own")))] {
            let files = files_with_old(&[("A", entry("old"))]);
            files.seed(own("a"), &entry("own").render());
            let reader = RemovingBeforeRead {
                files: &files,
                nth,
                reads: Cell::new(0),
            };

            let (record, _) =
                BaselineStore::new(PathBuf::from(OLD), &reader, &files)
                    .load()?;

            assert_eq!(record.get("A"), found.as_ref(), "{nth}");
        }
        Ok(())
    }

    #[test]
    fn a_removal_reads_the_old_document_again() -> Result<(), StoreError> {
        let files = files_with_old(&[("A", entry("a"))]);
        let record = store(&files);
        record.load()?;
        files.seed(OLD, &old_document(&[("A", entry("a")), ("B", entry("b"))]));

        record.remove("A")?;

        assert_eq!(entry_in(&files, "A"), None);
        assert_eq!(entry_in(&files, "B"), Some(entry("b")));
        Ok(())
    }

    #[test]
    fn a_rename_moves_an_entry_from_either_place() -> Result<(), StoreError> {
        let others = [("0002", entry("kept"))];
        let old_only =
            files_with_old(&[("0001", read(MARKED)), others[0].clone()]);
        let own_only = files_with_old(&others);
        own_only.seed(own("0001"), MARKED);
        let both =
            files_with_old(&[("0001", entry("stale")), others[0].clone()]);
        both.seed(own("0001"), MARKED);
        let unknown = files_with_old(&others);
        unknown.seed(own("0001"), UNKNOWN_RECIPE);

        for (files, moved) in [
            (old_only, MARKED),
            (own_only, MARKED),
            (both, MARKED),
            (unknown, UNKNOWN_RECIPE),
        ] {
            store(&files).rename("0001", "PP-900")?;

            assert_eq!(entry_in(&files, "0001"), None);
            assert_eq!(files.content(own("0001")), None);
            assert_eq!(
                files.content(own("pp-900")),
                Some(format!("{moved}\n"))
            );
            assert_eq!(entry_in(&files, "0002"), Some(entry("kept")));
            assert_eq!(
                store(&files).after_renaming("0001", "PP-900")?,
                [],
                "nothing is left to change"
            );
        }
        Ok(())
    }

    #[test]
    fn a_rename_that_stops_anywhere_can_be_repeated() -> Result<(), StoreError>
    {
        for nth in 1..=3 {
            let files = files_with_old(&[("0001", entry("stale"))]);
            files.seed(own("0001"), &entry("own").render());
            files.fail_nth_change(nth, write_failure("any"));

            assert!(store(&files).rename("0001", "PP-900").is_err(), "{nth}");
            assert_eq!(entry_in(&files, "0001"), Some(entry("own")), "{nth}");

            files.forget_changes();
            files.recover();
            store(&files).rename("0001", "PP-900")?;
            assert_eq!(entry_in(&files, "0001"), None, "{nth}");
            assert_eq!(entry_in(&files, "PP-900"), Some(entry("own")), "{nth}");
        }
        Ok(())
    }

    #[test]
    fn a_rename_goes_on_when_the_old_document_cannot_be_parsed(
    ) -> Result<(), StoreError> {
        let files = MemoryFiles::default();
        files.seed(OLD, "<<<<<<< ours\n");
        files.seed(own("0001"), MARKED);

        store(&files).rename("0001", "PP-900")?;

        assert_eq!(files.content(OLD).as_deref(), Some("<<<<<<< ours\n"));
        assert_eq!(entry_in(&files, "PP-900"), Some(read(MARKED)));
        assert_eq!(files.content(own("0001")), None);
        assert_eq!(store(&files).after_renaming("0001", "PP-900")?, []);
        Ok(())
    }

    #[test]
    fn a_rename_of_case_alone_writes_nothing() -> Result<(), StoreError> {
        for files in [files_with_old(&[("PP-12", entry("a"))]), {
            let files = MemoryFiles::default();
            files.seed(own("pp-12"), &entry("a").render());
            files
        }] {
            store(&files).rename("PP-12", "pp-12")?;

            assert_eq!(removals_and_writes(&files), 0);
            assert_eq!(entry_in(&files, "pp-12"), Some(entry("a")));
            assert_eq!(store(&files).after_renaming("PP-12", "pp-12")?, []);
        }
        Ok(())
    }

    #[test]
    fn renaming_an_absent_entry_is_a_no_op() -> Result<(), StoreError> {
        let files = files_with_old(&[("0001", entry("kept"))]);

        store(&files).rename("draft-k7mq3x", "PP-900")?;

        assert_eq!(removals_and_writes(&files), 0);
        Ok(())
    }

    #[test]
    fn an_id_that_is_no_file_name_is_refused() -> Result<(), StoreError> {
        for id in ["", ".", "..", "a/b", "a/", "/abs", "../last-sync"] {
            let files = files_with_old(&[("0001", entry("a"))]);
            let before = files.snapshot();
            let refused = Some(StoreError::UnsafePath {
                path: id.to_owned(),
            });

            let recorded =
                store(&files).record(id, recorded_at(1), MarkChange::Keep);

            assert_eq!(recorded.err(), refused);
            assert_eq!(store(&files).rename("0001", id).err(), refused);
            assert_eq!(files.snapshot(), before, "{id}");
            store(&files).remove(id)?;
            assert_eq!(files.snapshot(), before, "{id}");
        }
        Ok(())
    }

    fn settled(
        files: &MemoryFiles,
        settlement: &RunSettlement<'_>,
    ) -> Result<(), Vec<String>> {
        store(files).finalise_run(settlement).map_err(|failures| {
            failures.iter().map(ToString::to_string).collect()
        })
    }

    #[test]
    fn a_verdict_reaches_an_own_file_in_either_case() {
        for id in ["PP-12", "pp-12"] {
            let files = files_with_old(&[("PP-12", recorded_at(1))]);

            let outcome = settled(
                &files,
                &RunSettlement {
                    judged: &[(id.to_owned(), PushFidelity::Preserved)],
                    ..RunSettlement::default()
                },
            );

            assert_eq!(outcome, Ok(()));
            assert_eq!(files.writes(), [PathBuf::from(own("pp-12"))]);
            assert_eq!(mark_in(&files, "PP-12"), MarkState::Preserved);
        }
    }

    #[test]
    fn a_settlement_writes_only_what_it_changes() {
        let files = files_with_old(&[
            ("0001", recorded_at(1)),
            ("0002", recorded_at(1)),
            ("0003", entry("legacy")),
        ]);

        let outcome = settled(
            &files,
            &RunSettlement {
                blank: &["0001", "absent"],
                judged: &[
                    ("0002".to_owned(), PushFidelity::Preserved),
                    ("0003".to_owned(), PushFidelity::Preserved),
                ],
            },
        );

        assert_eq!(outcome, Ok(()));
        assert_eq!(files.writes(), [PathBuf::from(own("0002"))]);
    }

    #[test]
    fn a_settlement_that_fails_for_one_entry_saves_the_others() {
        let files = files_with_old(&[
            ("0001", recorded_at(1)),
            ("0002", recorded_at(1)),
            ("0003", recorded_at(1)),
        ]);
        files.fail_changes_to(own("0002"), write_failure(&own("0002")));

        let outcome = settled(
            &files,
            &RunSettlement {
                judged: &["0001", "0002", "0003"]
                    .map(|id| (id.to_owned(), PushFidelity::Preserved)),
                ..RunSettlement::default()
            },
        );

        assert_eq!(outcome, Err(vec![write_failure(&own("0002")).to_string()]));
        assert_eq!(mark_in(&files, "0001"), MarkState::Preserved);
        assert_eq!(mark_in(&files, "0002"), MarkState::Unjudged);
        assert_eq!(mark_in(&files, "0003"), MarkState::Preserved);
    }

    #[test]
    fn a_write_refused_for_its_folder_names_the_file() {
        let files = files_with_old(&[("0001", recorded_at(1))]);
        files.fail_changes_to(
            own("0001"),
            StoreError::NotWritable {
                path: "linear/last-sync".to_owned(),
                detail: "permission denied".to_owned(),
            },
        );

        let refused =
            store(&files).record("0001", entry("new"), MarkChange::Keep);

        assert_eq!(
            refused.err(),
            Some(StoreError::NotWritable {
                path: own("0001"),
                detail: "permission denied".to_owned(),
            })
        );
    }

    #[test]
    fn a_settlement_blanks_both_split_local_hashes_and_the_legacy_local_hash() {
        let remote = RemoteFingerprints {
            body: "remote-body".to_owned(),
            fields: "remote-fields".to_owned(),
        };
        let files = files_with_old(&[(
            "0001",
            Entry::recorded(
                SyncStamps {
                    remote_updated_at: RemoteTimestamp::NotRead,
                    local_synced_at: 7,
                },
                DualRecipeFingerprints {
                    legacy: LegacyHashes {
                        local: Some("legacy-local".to_owned()),
                        remote: Some("legacy-remote".to_owned()),
                    },
                    split: SplitFingerprints {
                        local: Some(LocalFingerprints {
                            frontmatter: "frontmatter".to_owned(),
                            fields: "fields".to_owned(),
                            body: "body".to_owned(),
                        }),
                        remote: Some(remote.clone()),
                    },
                },
            ),
        )]);

        let outcome = settled(
            &files,
            &RunSettlement {
                blank: &["0001"],
                ..RunSettlement::default()
            },
        );

        assert_eq!(outcome, Ok(()));
        let blanked = entry_in(&files, "0001");
        assert_eq!(
            blanked.as_ref().and_then(Entry::legacy),
            Some(&LegacyHashes {
                local: None,
                remote: Some("legacy-remote".to_owned()),
            })
        );
        assert_eq!(
            blanked.as_ref().and_then(Entry::split),
            Some(&SplitFingerprints {
                local: None,
                remote: Some(remote),
            })
        );
        assert_eq!(
            blanked
                .as_ref()
                .and_then(Entry::stamps)
                .map(|stamps| stamps.local_synced_at),
            Some(7)
        );
    }

    #[test]
    fn a_settlement_leaves_an_unknown_recipe_entry_unblanked() {
        let files = files_with_old(&[("draft-k7mq3x", read(UNKNOWN_RECIPE))]);

        let outcome = settled(
            &files,
            &RunSettlement {
                blank: &["draft-k7mq3x"],
                judged: &[("draft-k7mq3x".to_owned(), PushFidelity::Preserved)],
            },
        );

        assert_eq!(outcome, Ok(()));
        assert_eq!(removals_and_writes(&files), 0);
    }

    #[test]
    fn only_entry_files_are_read() -> Result<(), StoreError> {
        let files = MemoryFiles::default();
        for name in [".tmp-a1B2c3", "note.md", "x.json/y", "pp-1.json.orig"] {
            files.seed(Path::new("linear/last-sync").join(name), "no entry");
        }
        store(&files).record(".0001", entry("dotted"), MarkChange::Keep)?;

        let (record, degradations) = store(&files).load()?;

        assert_eq!(degradations, []);
        assert_eq!(record.get(".0001"), Some(&entry("dotted")));
        assert_eq!(record.get("x"), None);
        Ok(())
    }

    #[test]
    fn a_recorded_entry_takes_the_mark_its_change_leaves(
    ) -> Result<(), StoreError> {
        let rewritten = rewrite();
        let Entry::Split(previous) = read(MARKED) else {
            panic!("a split entry");
        };

        for (change, expected) in [
            (MarkChange::Keep, previous.mark().clone()),
            (MarkChange::Unread, previous.mark().clone()),
            (MarkChange::Created(None), MarkState::Unjudged),
            (
                MarkChange::Judged(&PushFidelity::Preserved),
                MarkState::Preserved,
            ),
            (MarkChange::Agreed, MarkState::Preserved),
            (
                MarkChange::Judged(&rewritten),
                previous.mark().after(MarkChange::Judged(&rewritten)),
            ),
        ] {
            let files = files_with_old(&[("0001", read(MARKED))]);

            store(&files).record("0001", recorded_at(2), change)?;

            assert_eq!(mark_in(&files, "0001"), expected, "{change:?}");
        }
        Ok(())
    }

    #[test]
    fn a_first_record_of_a_rewrite_marks_the_entry() -> Result<(), StoreError> {
        let rewritten = rewrite();
        let files = MemoryFiles::default();

        store(&files).record(
            "0001",
            recorded_at(2),
            MarkChange::Created(Some(&rewritten)),
        )?;

        assert!(matches!(mark_in(&files, "0001"), MarkState::Marked(_)));
        Ok(())
    }

    #[test]
    fn a_record_returns_the_entry_as_it_then_stands() -> Result<(), StoreError>
    {
        let rewritten = rewrite();
        let files = MemoryFiles::default();

        for change in [MarkChange::Created(Some(&rewritten)), MarkChange::Keep]
        {
            let returned =
                store(&files).record("0001", recorded_at(2), change)?;

            assert_eq!(entry_in(&files, "0001"), Some(returned), "{change:?}");
        }
        Ok(())
    }

    #[test]
    fn a_legacy_entry_reports_the_rewrite_without_persisting_it(
    ) -> Result<(), StoreError> {
        let rewritten = rewrite();
        let files = files_with_old(&[("0001", entry("earlier"))]);

        store(&files).record(
            "0001",
            entry("pushed"),
            MarkChange::Judged(&rewritten),
        )?;

        assert_eq!(
            files.content(own("0001")).as_deref(),
            Some(
                "{\"remote_updated_at\":\"\",\"remote_hash\":\"\",\
                 \"local_hash\":\"pushed\",\"local_synced_at\":0}\n"
            )
        );
        Ok(())
    }

    #[test]
    fn accepting_a_marked_rewrite_accepts_it_in_its_own_file(
    ) -> Result<(), StoreError> {
        let files = files_with_old(&[("0001", read(MARKED))]);
        let before = files.content(OLD);

        assert_eq!(
            store(&files).accept_rewrite("0001")?,
            RewriteAcceptance::Accepted
        );

        assert!(mark_in(&files, "0001")
            .mark()
            .is_some_and(crate::sync::rewrite_mark::RewriteMark::is_accepted));
        assert_eq!(files.content(OLD), before);
        Ok(())
    }

    #[test]
    fn accepting_where_no_rewrite_is_marked_writes_nothing(
    ) -> Result<(), StoreError> {
        let with_another_entry_discarded = MemoryFiles::default();
        with_another_entry_discarded.seed(OLD, AWKWARD_OLD);
        for files in [
            MemoryFiles::default(),
            files_with_old(&[("0001", recorded_at(1))]),
            files_with_old(&[("0001", entry("legacy"))]),
            with_another_entry_discarded,
        ] {
            assert_eq!(
                store(&files).accept_rewrite("0001")?,
                RewriteAcceptance::NothingMarked
            );
            assert_eq!(removals_and_writes(&files), 0);
        }
        Ok(())
    }

    #[test]
    fn accepting_a_mark_this_build_cannot_read_writes_nothing(
    ) -> Result<(), StoreError> {
        let unreadable = MARKED.replace("\"more\":0", "\"more\":\"none\"");
        assert_ne!(unreadable, MARKED);
        let files = files_with_old(&[("0001", read(&unreadable))]);

        assert_eq!(
            store(&files).accept_rewrite("0001")?,
            RewriteAcceptance::MarkUnreadable
        );

        assert_eq!(removals_and_writes(&files), 0);
        Ok(())
    }

    #[test]
    fn accepting_where_a_damaged_file_may_hold_the_entry_names_it() {
        let old = MemoryFiles::default();
        old.seed(OLD, "<<<<<<< ours");
        let own_file = files_with_old(&[("0001", read(MARKED))]);
        own_file.seed(own("0001"), "<<<<<<< ours");

        for (files, damaged) in [(old, OLD.to_owned()), (own_file, own("0001"))]
        {
            let refused = store(&files).accept_rewrite("0001");

            assert!(refused
                .is_err_and(|error| error.to_string().contains(&damaged)));
            assert_eq!(removals_and_writes(&files), 0);
        }
    }

    #[test]
    fn a_damaged_old_document_does_not_stop_accepting_from_an_own_file(
    ) -> Result<(), StoreError> {
        let files = MemoryFiles::default();
        files.seed(OLD, "<<<<<<< ours");
        files.seed(own("0001"), MARKED);

        assert_eq!(
            store(&files).accept_rewrite("0001")?,
            RewriteAcceptance::Accepted
        );
        Ok(())
    }
}
