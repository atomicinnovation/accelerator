//! The baseline's persistence wrapper: read-modify-write through injected
//! ports on both sides.

use std::path::Path;
use std::path::PathBuf;

use corpus::scan::DirReader;
use corpus::scan::FileReader;
use corpus::store::StoreError;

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
/// Every mutation re-reads before it renders, rather than holding one
/// in-memory document for a whole run, which would widen the lost-update
/// window from a single write to the entire run.
///
/// The read side is injected as well as the write side: with a write-only
/// seam, a spy `SyncStore` would see the writes while reads still came
/// from disk, so successive `set` calls would each start from the pre-run
/// document.
pub struct BaselineStore<'a> {
    old_document: PathBuf,
    reader: &'a dyn RecordReader,
    writer: &'a dyn SyncStore,
}

/// Where a baseline document that could not be parsed is kept once a write
/// replaces it.
#[must_use]
pub fn unparseable_copy(baseline: &Path) -> PathBuf {
    baseline.with_extension("unparseable.json")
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

    /// Reads the document, reporting any degradation rather than hiding it.
    ///
    /// # Errors
    ///
    /// [`StoreError`] when the underlying read fails for a reason other
    /// than "the file does not exist".
    pub fn load(&self) -> Result<(Baseline, Degradation), StoreError> {
        Ok(Baseline::read(self.content()?.as_deref()))
    }

    /// Whether any sync has left a record, a damaged or an unreadable one
    /// included.
    #[must_use]
    pub fn holds_a_record(&self) -> bool {
        !matches!(self.reader.read(&self.old_document), Ok(None))
    }

    fn content(&self) -> Result<Option<String>, StoreError> {
        self.reader
            .read(&self.old_document)
            .map_err(|error| StoreError::Io {
                path: self.old_document.display().to_string(),
                detail: error.to_string(),
            })
    }

    /// Reads the document a write is about to replace. One that cannot be
    /// parsed, such as one holding conflict markers, is first copied to
    /// [`unparseable_copy`], since what it recorded is about to be lost.
    fn load_for_writing(&self) -> Result<Baseline, StoreError> {
        let content = self.content()?;
        let (baseline, degradation) = Baseline::read(content.as_deref());
        if let (Degradation::Unparseable { .. }, Some(content)) =
            (degradation, content)
        {
            self.writer.write(
                &unparseable_copy(&self.old_document),
                content.as_bytes(),
            )?;
        }
        Ok(baseline)
    }

    #[must_use]
    pub fn path(&self) -> &Path {
        &self.old_document
    }

    fn write_document(&self, baseline: &Baseline) -> Result<(), StoreError> {
        self.writer
            .write(&self.old_document, baseline.render().as_bytes())
    }

    /// Writes `id`'s entry, its rewrite mark as `change` leaves the one
    /// recorded before, and keeping every key the earlier entry held that
    /// this build does not know. An entry that would differ only in the time
    /// of its sync is left as it is. Returns the entry as it then stands.
    ///
    /// # Errors
    ///
    /// [`StoreError`] on either the read or the write.
    pub fn record(
        &self,
        id: &str,
        entry: Entry,
        change: MarkChange<'_>,
    ) -> Result<Entry, StoreError> {
        let mut baseline = self.load_for_writing()?;
        let entry = match (entry, baseline.get(id)) {
            (Entry::Split(recorded), Some(Entry::Split(previous))) => {
                Entry::Split(recorded.superseding(previous, change))
            }
            (Entry::Split(recorded), _) => {
                Entry::Split(recorded.marked(change))
            }
            (entry, _) => entry,
        };
        if let Some(held) = baseline
            .get(id)
            .filter(|held| held.records_the_same_sync_as(&entry))
        {
            return Ok(held.clone());
        }
        baseline.set(id, entry.clone());
        self.write_document(&baseline)?;
        Ok(entry)
    }

    /// Accepts the rewrite `id`'s entry is marked with, writing nothing when
    /// it is marked with none.
    ///
    /// # Errors
    ///
    /// [`StoreError`] on either the read or the write.
    pub fn accept_rewrite(
        &self,
        id: &str,
    ) -> Result<RewriteAcceptance, StoreError> {
        let (mut baseline, degradation) = self.load()?;
        if let Degradation::Unparseable { detail } = degradation {
            return Err(StoreError::Io {
                path: self.old_document.display().to_string(),
                detail,
            });
        }
        let Some(Entry::Split(entry)) = baseline.get(id) else {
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
        baseline.set(id, Entry::Split(accepted));
        self.write_document(&baseline)?;
        Ok(RewriteAcceptance::Accepted)
    }

    /// Writes `id`'s entry exactly as given, for a test to start from.
    ///
    /// # Errors
    ///
    /// [`StoreError`] on either the read or the write.
    #[cfg(feature = "test-support")]
    pub fn seed(&self, id: &str, entry: Entry) -> Result<(), StoreError> {
        let mut baseline = self.load_for_writing()?;
        baseline.set(id, entry);
        self.write_document(&baseline)
    }

    /// # Errors
    ///
    /// [`StoreError`] on either the read or the write.
    pub fn remove(&self, id: &str) -> Result<(), StoreError> {
        let mut baseline = self.load_for_writing()?;
        baseline.remove(id);
        self.write_document(&baseline)
    }

    /// Moves `old`'s entry to `new` in one write, leaving every other
    /// entry as the re-read document has it; an absent entry writes nothing.
    ///
    /// # Errors
    ///
    /// [`StoreError`] on either the read or the write.
    pub fn rename(&self, old: &str, new: &str) -> Result<(), StoreError> {
        self.renamed(old, new)?
            .map_or(Ok(()), |baseline| self.write_document(&baseline))
    }

    /// The document [`Self::rename`] would write, rendered, or `None` when
    /// it would write nothing.
    ///
    /// # Errors
    ///
    /// [`StoreError`] on the read.
    pub fn rendered_after_renaming(
        &self,
        old: &str,
        new: &str,
    ) -> Result<Option<String>, StoreError> {
        Ok(self.renamed(old, new)?.map(|baseline| baseline.render()))
    }

    fn renamed(
        &self,
        old: &str,
        new: &str,
    ) -> Result<Option<Baseline>, StoreError> {
        let (mut baseline, _) = self.load()?;
        let Some(entry) = baseline.get(old).cloned() else {
            return Ok(None);
        };
        baseline.remove(old);
        baseline.set(new, entry);
        Ok(Some(baseline))
    }

    /// Forgets the named items' local digests and keeps the verdicts the run
    /// reached on entries that recorded none. An entry that stays as it was is
    /// not written, and none takes a new time.
    ///
    /// # Errors
    ///
    /// [`StoreError`] on either the read or the write.
    pub fn finalise_run(
        &mut self,
        settlement: &RunSettlement<'_>,
    ) -> Result<(), StoreError> {
        let RunSettlement { blank, judged } = *settlement;
        let mut baseline = self.load_for_writing()?;
        let before = baseline.clone();
        for id in blank {
            if let Some(entry) = baseline.get(id).cloned() {
                baseline.set(id, entry.without_local_digests());
            }
        }
        for (id, fidelity) in judged {
            baseline.judge(id, fidelity);
        }
        if baseline == before {
            return Ok(());
        }
        self.write_document(&baseline)
    }
}

#[cfg(test)]
#[allow(clippy::panic)]
mod tests {
    use std::path::PathBuf;

    use corpus::store::StoreError;

    use tracker::RemoteTimestamp;
    use work::sync::DualRecipeFingerprints;
    use work::sync::LegacyHashes;
    use work::sync::LocalFingerprints;
    use work::sync::RemoteFingerprints;
    use work::sync::SplitFingerprints;

    use super::BaselineStore;
    use super::RewriteAcceptance;
    use super::RunSettlement;
    use crate::sync::baseline::Entry;
    use crate::sync::baseline::SyncStamps;
    use crate::sync::push_fidelity::digested;
    use crate::sync::rewrite_mark::MarkState;
    use crate::sync::test_support::MemoryFiles;
    use work::sync::ChangedLine;
    use work::sync::MarkChange;
    use work::sync::PushFidelity;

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

    #[test]
    fn renaming_an_entry_moves_it_in_one_write() -> Result<(), StoreError> {
        let file = MemoryFiles::default();
        let store =
            BaselineStore::new(PathBuf::from("last-sync.json"), &file, &file);
        store.seed("draft-k7mq3x", entry("moved"))?;
        store.seed("0001", entry("kept"))?;
        file.forget_changes();

        store.rename("draft-k7mq3x", "PP-900")?;

        let (baseline, _) = store.load()?;
        assert_eq!(file.write_count(), 1);
        assert_eq!(baseline.get("draft-k7mq3x"), None);
        assert_eq!(baseline.get("PP-900"), Some(&entry("moved")));
        assert_eq!(baseline.get("0001"), Some(&entry("kept")));
        Ok(())
    }

    #[test]
    fn finalise_run_blanks_both_split_local_hashes_and_the_legacy_local_hash(
    ) -> Result<(), StoreError> {
        let file = MemoryFiles::default();
        let mut store =
            BaselineStore::new(PathBuf::from("last-sync.json"), &file, &file);
        let remote = RemoteFingerprints {
            body: "remote-body".to_owned(),
            fields: "remote-fields".to_owned(),
        };
        store.seed(
            "0001",
            Entry::recorded(
                SyncStamps {
                    remote_updated_at: RemoteTimestamp::NotRead,
                    local_synced_at: 0,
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
        )?;

        store.finalise_run(&RunSettlement {
            blank: &["0001"],
            ..RunSettlement::default()
        })?;

        let (baseline, _) = store.load()?;
        let entry = baseline.get("0001");
        assert_eq!(
            entry.and_then(Entry::legacy),
            Some(&LegacyHashes {
                local: None,
                remote: Some("legacy-remote".to_owned()),
            })
        );
        assert_eq!(
            entry.and_then(Entry::split),
            Some(&SplitFingerprints {
                local: None,
                remote: Some(remote),
            })
        );
        Ok(())
    }

    const UNKNOWN_RECIPE: &str =
        "{\"timestamp\":1,\"items\":{\"draft-k7mq3x\":\
        {\"digest_recipe\":2,\"local_hash\":\"l\"}}}\n";

    #[test]
    fn finalise_run_leaves_an_unknown_recipe_entry_unblanked(
    ) -> Result<(), StoreError> {
        let file = MemoryFiles::default();
        file.seed("last-sync.json", UNKNOWN_RECIPE);
        let mut store =
            BaselineStore::new(PathBuf::from("last-sync.json"), &file, &file);

        store.finalise_run(&RunSettlement {
            blank: &["draft-k7mq3x"],
            ..RunSettlement::default()
        })?;

        assert_eq!(
            file.content("last-sync.json"),
            Some(UNKNOWN_RECIPE.to_owned())
        );
        Ok(())
    }

    #[test]
    fn a_rename_carries_an_unknown_recipe_entry_to_the_new_id(
    ) -> Result<(), StoreError> {
        let file = MemoryFiles::default();
        file.seed("last-sync.json", UNKNOWN_RECIPE);
        let store =
            BaselineStore::new(PathBuf::from("last-sync.json"), &file, &file);

        store.rename("draft-k7mq3x", "PP-900")?;

        assert_eq!(
            file.content("last-sync.json"),
            Some(UNKNOWN_RECIPE.replace("draft-k7mq3x", "PP-900"))
        );
        Ok(())
    }

    const MARKED: &str = "{\"timestamp\":1,\"items\":{\"0001\":{\
        \"aardvark\":[1],\"digest_recipe\":1,\"local_body_hash\":\"b\",\
        \"local_fields_hash\":\"f\",\"local_frontmatter_hash\":\"m\",\
        \"local_hash\":\"l\",\"local_synced_at\":1,\
        \"remote_body_hash\":\"rb\",\"remote_fields_hash\":\"rf\",\
        \"remote_hash\":\"r\",\"remote_updated_at\":\"t\",\
        \"rewritten_on_push\":{\"lines\":[{\"section\":\"Notes\",\
        \"sent\":\"a\",\"stored\":\"b\"}],\"more\":0,\
        \"digest\":\"earlier\",\"sections\":[\"Notes\"]}}}}\n";

    fn marked_store(file: &MemoryFiles) -> BaselineStore<'_> {
        file.seed("last-sync.json", MARKED);
        BaselineStore::new(PathBuf::from("last-sync.json"), file, file)
    }

    fn recorded_entry() -> Entry {
        Entry::recorded(
            SyncStamps {
                remote_updated_at: RemoteTimestamp::Reported("u".to_owned()),
                local_synced_at: 2,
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

    fn stored(file: &MemoryFiles) -> String {
        file.content("last-sync.json").unwrap_or_default()
    }

    fn mark_after(
        file: &MemoryFiles,
        store: &BaselineStore<'_>,
    ) -> Result<MarkState, StoreError> {
        let (baseline, _) = store.load()?;
        let Some(Entry::Split(split)) = baseline.get("0001") else {
            panic!("a split entry: {}", stored(file));
        };
        Ok(split.mark().clone())
    }

    fn rewrite() -> PushFidelity {
        PushFidelity::Rewritten {
            changes: digested([ChangedLine::new("Notes", "c", "d")])
                .unwrap_or_else(|| unreachable!("a line is given")),
        }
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
            let file = MemoryFiles::default();
            let store = marked_store(&file);

            store.record("0001", recorded_entry(), change)?;

            assert!(stored(&file).contains("\"aardvark\":[1]"), "{change:?}");
        }
        for rewrite in [
            |store: &mut BaselineStore<'_>| {
                store.finalise_run(&RunSettlement {
                    blank: &["0001"],
                    ..RunSettlement::default()
                })
            },
            |store: &mut BaselineStore<'_>| store.rename("0001", "0002"),
        ] {
            let file = MemoryFiles::default();
            let mut store = marked_store(&file);

            rewrite(&mut store)?;

            assert!(stored(&file).contains("\"aardvark\":[1]"));
            assert!(stored(&file).contains("\"rewritten_on_push\""));
        }
        Ok(())
    }

    #[test]
    fn a_recorded_entry_takes_the_mark_its_change_leaves(
    ) -> Result<(), StoreError> {
        let rewritten = rewrite();
        let file = MemoryFiles::default();
        let store = marked_store(&file);
        let (previous, _) = store.load()?;
        let Some(Entry::Split(previous)) = previous.get("0001").cloned() else {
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
            let file = MemoryFiles::default();
            let store = marked_store(&file);

            store.record("0001", recorded_entry(), change)?;

            assert_eq!(mark_after(&file, &store)?, expected, "{change:?}");
        }
        Ok(())
    }

    #[test]
    fn a_first_record_of_a_rewrite_marks_the_entry() -> Result<(), StoreError> {
        let rewritten = rewrite();
        let file = MemoryFiles::default();
        let store =
            BaselineStore::new(PathBuf::from("last-sync.json"), &file, &file);

        store.record(
            "0001",
            recorded_entry(),
            MarkChange::Created(Some(&rewritten)),
        )?;

        assert!(matches!(mark_after(&file, &store)?, MarkState::Marked(_)));
        Ok(())
    }

    #[test]
    fn accepting_a_marked_rewrite_accepts_it() -> Result<(), StoreError> {
        let file = MemoryFiles::default();
        let store = marked_store(&file);

        assert_eq!(store.accept_rewrite("0001")?, RewriteAcceptance::Accepted);

        assert!(mark_after(&file, &store)?
            .mark()
            .is_some_and(crate::sync::rewrite_mark::RewriteMark::is_accepted));
        Ok(())
    }

    #[test]
    fn accepting_where_no_rewrite_is_marked_writes_nothing(
    ) -> Result<(), StoreError> {
        let absent = MemoryFiles::default();
        let unmarked = MemoryFiles::default();
        let store = BaselineStore::new(
            PathBuf::from("last-sync.json"),
            &absent,
            &absent,
        );
        let recorded = BaselineStore::new(
            PathBuf::from("last-sync.json"),
            &unmarked,
            &unmarked,
        );
        recorded.record("0001", recorded_entry(), MarkChange::Agreed)?;
        let before = stored(&unmarked);

        assert_eq!(
            store.accept_rewrite("0001")?,
            RewriteAcceptance::NothingMarked
        );
        assert_eq!(
            recorded.accept_rewrite("0001")?,
            RewriteAcceptance::NothingMarked
        );

        assert_eq!(stored(&absent), "");
        assert_eq!(stored(&unmarked), before);
        Ok(())
    }

    #[test]
    fn accepting_a_mark_this_build_cannot_read_writes_nothing(
    ) -> Result<(), StoreError> {
        let file = MemoryFiles::default();
        let store =
            BaselineStore::new(PathBuf::from("last-sync.json"), &file, &file);
        let unreadable = MARKED.replace("\"more\":0", "\"more\":\"none\"");
        assert_ne!(unreadable, MARKED);
        file.seed("last-sync.json", &unreadable);

        assert_eq!(
            store.accept_rewrite("0001")?,
            RewriteAcceptance::MarkUnreadable
        );

        assert_eq!(stored(&file), unreadable);
        Ok(())
    }

    #[test]
    fn a_record_returns_the_entry_as_it_then_stands() -> Result<(), StoreError>
    {
        let rewritten = rewrite();
        let file = MemoryFiles::default();
        let store =
            BaselineStore::new(PathBuf::from("last-sync.json"), &file, &file);

        for change in [MarkChange::Created(Some(&rewritten)), MarkChange::Keep]
        {
            let returned = store.record("0001", recorded_entry(), change)?;

            let (stored, _) = store.load()?;
            assert_eq!(stored.get("0001"), Some(&returned), "{change:?}");
        }
        Ok(())
    }

    #[test]
    fn a_legacy_entry_reports_the_rewrite_without_persisting_it(
    ) -> Result<(), StoreError> {
        let rewritten = rewrite();
        let file = MemoryFiles::default();
        let store =
            BaselineStore::new(PathBuf::from("last-sync.json"), &file, &file);
        store.seed("0001", entry("earlier"))?;

        store.record(
            "0001",
            entry("pushed"),
            MarkChange::Judged(&rewritten),
        )?;

        assert_eq!(
            stored(&file),
            "{\"timestamp\":0,\"items\":{\"0001\":{\
             \"remote_updated_at\":\"\",\"remote_hash\":\"\",\
             \"local_hash\":\"pushed\",\"local_synced_at\":0}}}\n"
        );
        Ok(())
    }

    #[test]
    fn a_write_keeps_a_copy_of_a_document_it_cannot_parse(
    ) -> Result<(), StoreError> {
        let conflicted = "<<<<<<< ours\n{}\n=======\n{}\n>>>>>>> theirs\n";
        for write in [
            |store: &BaselineStore<'_>| {
                store
                    .record("0001", recorded_entry(), MarkChange::Keep)
                    .map(drop)
            },
            |store: &BaselineStore<'_>| store.remove("0001"),
        ] {
            let file = MemoryFiles::default();
            file.seed("last-sync.json", conflicted);
            let store = BaselineStore::new(
                PathBuf::from("last-sync.json"),
                &file,
                &file,
            );

            write(&store)?;

            assert_eq!(
                file.content("last-sync.unparseable.json").as_deref(),
                Some(conflicted)
            );
            assert!(stored(&file).starts_with("{\"timestamp\""));
        }
        Ok(())
    }

    #[test]
    fn accepting_from_a_document_that_cannot_be_parsed_fails() {
        let file = MemoryFiles::default();
        file.seed("last-sync.json", "<<<<<<< ours");
        let store =
            BaselineStore::new(PathBuf::from("last-sync.json"), &file, &file);

        assert!(store.accept_rewrite("0001").is_err());
        assert_eq!(file.write_count(), 0);
    }

    #[test]
    fn recording_an_entry_that_differs_only_in_time_writes_nothing(
    ) -> Result<(), StoreError> {
        let file = MemoryFiles::default();
        let store =
            BaselineStore::new(PathBuf::from("last-sync.json"), &file, &file);
        let synced_at = |epoch| {
            Entry::recorded(
                SyncStamps {
                    remote_updated_at: RemoteTimestamp::NotRead,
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
        };
        store.record("0001", synced_at(1), MarkChange::Agreed)?;
        let before = stored(&file);
        file.forget_changes();

        store.record("0001", synced_at(2), MarkChange::Agreed)?;

        assert_eq!(file.write_count(), 0);
        assert_eq!(stored(&file), before);
        Ok(())
    }

    #[test]
    fn renaming_an_absent_entry_is_a_no_op() -> Result<(), StoreError> {
        let file = MemoryFiles::default();
        let store =
            BaselineStore::new(PathBuf::from("last-sync.json"), &file, &file);
        store.seed("0001", entry("kept"))?;
        file.forget_changes();

        store.rename("draft-k7mq3x", "PP-900")?;

        assert_eq!(file.write_count(), 0);
        Ok(())
    }
}
