//! Two items change together or not at all, and no failure leaves a moved
//! criterion in neither.

use std::cell::RefCell;
use std::fs;
use std::path::Path;
use std::path::PathBuf;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::mpsc;

use corpus::lock::ExclusiveLock;
use corpus::lock::HeldLock;
use corpus::lock::LockName;
use corpus::scan::FileReader;
use corpus::AtomicWrite;
use corpus::StoreError;
use corpus_adapters::FileCorpusStore;
use corpus_adapters::RealFs;
use work_adapters::item_changes::lock_both;
use work_adapters::item_changes::write_move;
use work_adapters::item_changes::FoundOnDisk;
use work_adapters::item_changes::ItemChange;
use work_adapters::item_changes::Move;
use work_adapters::item_changes::MoveFailure;
use work_adapters::item_changes::MoveObstacle;
use work_adapters::item_changes::Unrestored;

type TestError = Box<dyn std::error::Error>;

const CRITERION: &str = "- [ ] moved\n";
const SOURCE: &str = "- [ ] stays\n- [ ] moved\n";
const SOURCE_AFTER: &str = "- [ ] stays\n";
const FOLLOW_UP: &str = "- [ ] later\n";
const FOLLOW_UP_AFTER: &str = "- [ ] later\n- [ ] moved\n";
const EDITED: &str = "- [ ] edited by someone else\n- [ ] moved\n";

#[derive(Clone, Copy)]
enum Fault {
    NotWritten,
    NotDurable,
}

impl Fault {
    fn of_write(self, count: usize, path: &Path) -> StoreError {
        let path = path.display().to_string();
        match self {
            Self::NotWritten => StoreError::Io {
                path,
                detail: format!("write {count} failed"),
            },
            Self::NotDurable => StoreError::NotDurable {
                path,
                detail: format!("write {count} was not synced"),
            },
        }
    }
}

type Meddling = Box<dyn Fn(&Items)>;

/// Writes for real, but gives each write named in `faults`, counted from
/// zero, its fault. `meddling` happens just after the write it names.
struct Store<'a> {
    items: &'a Items,
    faults: Vec<(usize, Fault)>,
    meddling: Option<(usize, Meddling)>,
    written: RefCell<Vec<PathBuf>>,
}

impl AtomicWrite for Store<'_> {
    fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), StoreError> {
        let count = self.written.borrow().len();
        self.written.borrow_mut().push(path.to_owned());
        let fault = self
            .faults
            .iter()
            .find(|(at, _)| *at == count)
            .map(|(_, fault)| *fault);
        if !matches!(fault, Some(Fault::NotWritten)) {
            self.items.store().write(path, bytes)?;
        }
        let outcome =
            fault.map_or(Ok(()), |fault| Err(fault.of_write(count, path)));
        if let Some((at, meddle)) = &self.meddling {
            if *at == count {
                meddle(self.items);
            }
        }
        outcome
    }
}

struct Items {
    dir: tempfile::TempDir,
}

struct Outcome {
    result: Result<(), MoveFailure>,
    written: Vec<PathBuf>,
}

impl Items {
    fn new() -> Result<Self, TestError> {
        let items = Self {
            dir: tempfile::tempdir()?,
        };
        fs::write(items.source(), SOURCE)?;
        fs::write(items.follow_up(), FOLLOW_UP)?;
        Ok(items)
    }

    fn source(&self) -> PathBuf {
        self.dir.path().join("0001.md")
    }

    fn follow_up(&self) -> PathBuf {
        self.dir.path().join("0002.md")
    }

    fn store(&self) -> FileCorpusStore {
        FileCorpusStore::new(self.dir.path())
    }

    fn write_move(
        &self,
        faults: Vec<(usize, Fault)>,
        meddling: Option<(usize, Meddling)>,
    ) -> Outcome {
        let store = Store {
            items: self,
            faults,
            meddling,
            written: RefCell::new(Vec::new()),
        };
        let result = self.write_move_through(&RealFs, &store);
        Outcome {
            result,
            written: store.written.into_inner(),
        }
    }

    fn write_move_through(
        &self,
        reader: &dyn FileReader,
        writer: &dyn AtomicWrite,
    ) -> Result<(), MoveFailure> {
        write_move(
            &Move {
                source: ItemChange {
                    path: &self.source(),
                    original: SOURCE,
                    content: SOURCE_AFTER,
                },
                follow_up: ItemChange {
                    path: &self.follow_up(),
                    original: FOLLOW_UP,
                    content: FOLLOW_UP_AFTER,
                },
                items: &[CRITERION.to_owned()],
            },
            &[HeldLock::new(()), HeldLock::new(())],
            reader,
            writer,
        )
    }

    fn move_then(
        &self,
        meddle: impl Fn(&Self) -> std::io::Result<()> + 'static,
    ) -> Outcome {
        let meddling: Meddling = Box::new(move |items| {
            let _ = meddle(items);
        });
        self.write_move(Vec::new(), Some((1, meddling)))
    }

    fn assert_holds(&self, source: Option<&str>, follow_up: &str) {
        let held = |path: PathBuf| fs::read_to_string(path).ok();
        let (source_now, follow_up_now) =
            (held(self.source()), held(self.follow_up()));
        assert!(
            [&source_now, &follow_up_now]
                .into_iter()
                .flatten()
                .any(|item| item.contains(CRITERION)),
            "the criterion is in neither item"
        );
        assert_eq!(source_now.as_deref(), source);
        assert_eq!(follow_up_now.as_deref(), Some(follow_up));
    }

    fn assert_restore_incomplete(
        &self,
        outcome: &Outcome,
        source: Option<FoundOnDisk>,
        follow_up: FoundOnDisk,
        failed_undo: Option<StoreError>,
    ) {
        let mut expected: Vec<_> = source
            .map(|found| Unrestored {
                path: self.source(),
                found,
                failed_write: None,
            })
            .into_iter()
            .chain([Unrestored {
                path: self.follow_up(),
                found: follow_up,
                failed_write: None,
            }])
            .collect();
        expected[0].failed_write = failed_undo;
        assert!(
            matches!(
                &outcome.result,
                Err(MoveFailure::RestoreIncomplete { unrestored, .. })
                    if *unrestored == expected
            ),
            "{:?}",
            outcome.result
        );
    }
}

fn assert_rolled_back(outcome: &Outcome, failed_write: &str) {
    assert!(
        matches!(
            &outcome.result,
            Err(MoveFailure::RolledBack {
                cause: MoveObstacle::FailedWrite(error)
            }) if error.to_string().contains(failed_write)
        ),
        "{:?}",
        outcome.result
    );
}

#[test]
fn a_move_writes_the_follow_up_before_the_source() -> Result<(), TestError> {
    let items = Items::new()?;

    let outcome = items.write_move(Vec::new(), None);

    assert_eq!(outcome.result, Ok(()));
    assert_eq!(outcome.written, [items.follow_up(), items.source()]);
    items.assert_holds(Some(SOURCE_AFTER), FOLLOW_UP_AFTER);
    Ok(())
}

#[test]
fn a_failed_first_write_leaves_both_items_untouched() -> Result<(), TestError> {
    let items = Items::new()?;

    let outcome = items.write_move(vec![(0, Fault::NotWritten)], None);

    assert_rolled_back(&outcome, "write 0 failed");
    assert_eq!(outcome.written, [items.follow_up()]);
    items.assert_holds(Some(SOURCE), FOLLOW_UP);
    Ok(())
}

#[test]
fn a_failed_second_write_puts_the_follow_up_back() -> Result<(), TestError> {
    let items = Items::new()?;

    let outcome = items.write_move(vec![(1, Fault::NotWritten)], None);

    assert_rolled_back(&outcome, "write 1 failed");
    assert_eq!(
        outcome.written,
        [items.follow_up(), items.source(), items.follow_up()]
    );
    items.assert_holds(Some(SOURCE), FOLLOW_UP);
    Ok(())
}

#[test]
fn a_write_that_is_not_durable_is_undone_too() -> Result<(), TestError> {
    for failed in [0, 1] {
        let items = Items::new()?;

        let outcome = items.write_move(vec![(failed, Fault::NotDurable)], None);

        assert_rolled_back(&outcome, &format!("write {failed} was not synced"));
        items.assert_holds(Some(SOURCE), FOLLOW_UP);
    }
    Ok(())
}

#[test]
fn a_follow_up_that_cannot_be_put_back_keeps_a_second_copy(
) -> Result<(), TestError> {
    for (undo, found, follow_up) in [
        (Fault::NotWritten, FoundOnDisk::NewContent, FOLLOW_UP_AFTER),
        (
            Fault::NotDurable,
            FoundOnDisk::OriginalNotDurable,
            FOLLOW_UP,
        ),
    ] {
        let items = Items::new()?;

        let outcome =
            items.write_move(vec![(1, Fault::NotWritten), (2, undo)], None);

        items.assert_restore_incomplete(
            &outcome,
            None,
            found,
            Some(undo.of_write(2, &items.follow_up())),
        );
        items.assert_holds(Some(SOURCE), follow_up);
    }
    Ok(())
}

#[test]
fn the_follow_up_keeps_the_criterion_when_the_source_is_not_put_back(
) -> Result<(), TestError> {
    for (undo, found, source) in [
        (Fault::NotWritten, FoundOnDisk::NewContent, SOURCE_AFTER),
        (Fault::NotDurable, FoundOnDisk::OriginalNotDurable, SOURCE),
    ] {
        let items = Items::new()?;

        let outcome =
            items.write_move(vec![(1, Fault::NotDurable), (2, undo)], None);

        items.assert_restore_incomplete(
            &outcome,
            Some(found),
            FoundOnDisk::NewContent,
            Some(undo.of_write(2, &items.source())),
        );
        assert_eq!(
            outcome.written,
            [items.follow_up(), items.source(), items.source()]
        );
        items.assert_holds(Some(source), FOLLOW_UP_AFTER);
    }
    Ok(())
}

#[test]
fn a_follow_up_someone_else_has_changed_is_left_alone() -> Result<(), TestError>
{
    let items = Items::new()?;
    let edit = |items: &Items| {
        let _ = fs::write(items.follow_up(), EDITED);
    };

    let outcome = items
        .write_move(vec![(1, Fault::NotWritten)], Some((1, Box::new(edit))));

    items.assert_restore_incomplete(
        &outcome,
        None,
        FoundOnDisk::SomethingElse,
        None,
    );
    items.assert_holds(Some(SOURCE), EDITED);
    Ok(())
}

#[test]
fn a_source_that_is_gone_leaves_the_criterion_in_the_follow_up(
) -> Result<(), TestError> {
    let items = Items::new()?;
    let delete = |items: &Items| {
        let _ = fs::remove_file(items.source());
    };

    let outcome = items
        .write_move(vec![(1, Fault::NotWritten)], Some((1, Box::new(delete))));

    items.assert_restore_incomplete(
        &outcome,
        Some(FoundOnDisk::Missing),
        FoundOnDisk::NewContent,
        None,
    );
    items.assert_holds(None, FOLLOW_UP_AFTER);
    Ok(())
}

#[test]
fn a_source_that_cannot_be_read_leaves_the_criterion_in_the_follow_up(
) -> Result<(), TestError> {
    let items = Items::new()?;
    let garble = |items: &Items| {
        let _ = fs::write(items.source(), [0xff, 0xfe]);
    };

    let outcome = items
        .write_move(vec![(1, Fault::NotWritten)], Some((1, Box::new(garble))));

    items.assert_restore_incomplete(
        &outcome,
        Some(FoundOnDisk::Unreadable),
        FoundOnDisk::NewContent,
        None,
    );
    items.assert_holds(None, FOLLOW_UP_AFTER);
    Ok(())
}

#[test]
fn a_follow_up_changed_since_its_write_keeps_the_source_as_it_was(
) -> Result<(), TestError> {
    let meddlings: [fn(&Items) -> std::io::Result<()>; 3] = [
        |items| fs::write(items.follow_up(), "- [ ] without the criterion\n"),
        |items| fs::write(items.follow_up(), FOLLOW_UP),
        |items| fs::remove_file(items.follow_up()),
    ];
    for meddle in meddlings {
        let items = Items::new()?;

        let outcome = items.write_move(
            Vec::new(),
            Some((
                0,
                Box::new(move |items| {
                    let _ = meddle(items);
                }),
            )),
        );

        assert_eq!(outcome.result, Err(MoveFailure::FollowUpChanged));
        assert_eq!(outcome.written, [items.follow_up()]);
        assert_eq!(fs::read_to_string(items.source())?, SOURCE);
    }
    Ok(())
}

const NOTHING: [PathBuf; 0] = [];
const SAVED: &str = "- [ ] stays\n- [ ] moved\nsaved by someone else\n";

const SOURCE_CHANGED: Result<(), MoveFailure> = Err(MoveFailure::RolledBack {
    cause: MoveObstacle::SourceChanged,
});

#[test]
fn an_item_changed_before_the_first_write_stops_the_move(
) -> Result<(), TestError> {
    let items = Items::new()?;
    fs::write(items.source(), SAVED)?;

    let outcome = items.write_move(Vec::new(), None);

    assert_eq!(outcome.result, SOURCE_CHANGED);
    assert_eq!(outcome.written, NOTHING);
    items.assert_holds(Some(SAVED), FOLLOW_UP);

    let items = Items::new()?;
    fs::write(items.follow_up(), EDITED)?;

    let outcome = items.write_move(Vec::new(), None);

    assert_eq!(outcome.result, Err(MoveFailure::FollowUpChanged));
    assert_eq!(outcome.written, NOTHING);
    items.assert_holds(Some(SOURCE), EDITED);
    Ok(())
}

#[test]
fn a_source_changed_between_the_writes_is_kept_and_the_follow_up_put_back(
) -> Result<(), TestError> {
    type Meddle = fn(&Items) -> std::io::Result<()>;
    let meddlings: [(Meddle, Option<&str>); 2] = [
        (|items| fs::write(items.source(), SAVED), Some(SAVED)),
        (|items| fs::remove_file(items.source()), None),
    ];
    for (meddle, source) in meddlings {
        let items = Items::new()?;

        let outcome = items.write_move(
            Vec::new(),
            Some((
                0,
                Box::new(move |items| {
                    let _ = meddle(items);
                }),
            )),
        );

        assert_eq!(outcome.result, SOURCE_CHANGED);
        assert_eq!(outcome.written, [items.follow_up(), items.follow_up()]);
        assert_eq!(fs::read_to_string(items.source()).ok().as_deref(), source);
        assert_eq!(fs::read_to_string(items.follow_up())?, FOLLOW_UP);
    }
    Ok(())
}

#[test]
fn a_follow_up_not_put_back_after_a_change_of_the_source_is_named(
) -> Result<(), TestError> {
    let items = Items::new()?;
    let save = |items: &Items| {
        let _ = fs::write(items.source(), SAVED);
    };

    let outcome = items
        .write_move(vec![(1, Fault::NotWritten)], Some((0, Box::new(save))));

    items.assert_restore_incomplete(
        &outcome,
        None,
        FoundOnDisk::NewContent,
        Some(Fault::NotWritten.of_write(1, &items.follow_up())),
    );
    items.assert_holds(Some(SAVED), FOLLOW_UP_AFTER);
    Ok(())
}

#[test]
fn a_follow_up_changed_together_with_the_source_is_left_alone(
) -> Result<(), TestError> {
    let items = Items::new()?;
    let save_both = |items: &Items| {
        let _ = fs::write(items.source(), SAVED);
        let _ = fs::write(items.follow_up(), EDITED);
    };

    let outcome = items.write_move(Vec::new(), Some((0, Box::new(save_both))));

    assert_eq!(outcome.result, Err(MoveFailure::FollowUpChanged));
    items.assert_holds(Some(SAVED), EDITED);
    Ok(())
}

fn saved_over(
    missing: &[&str],
    is_back_in_source: bool,
) -> Result<(), MoveFailure> {
    Err(MoveFailure::SavedOver {
        missing: missing.iter().map(|item| (*item).to_owned()).collect(),
        is_back_in_source,
    })
}

#[test]
fn an_item_gone_from_the_follow_up_after_the_move_is_given_in_full(
) -> Result<(), TestError> {
    let ticked = FOLLOW_UP_AFTER.replace("[ ] moved", "[x] moved");
    let lengthened = FOLLOW_UP_AFTER.replace("moved", "moved on");
    for follow_up in [FOLLOW_UP, "", &ticked, &lengthened] {
        let items = Items::new()?;
        let saved = follow_up.to_owned();

        let outcome =
            items.move_then(move |items| fs::write(items.follow_up(), &saved));

        assert_eq!(outcome.result, saved_over(&[CRITERION], false));
        assert_eq!(outcome.written, [items.follow_up(), items.source()]);
        assert_eq!(fs::read_to_string(items.source())?, SOURCE_AFTER);
        assert_eq!(fs::read_to_string(items.follow_up())?, follow_up);
    }

    for hide in [
        |items: &Items| fs::remove_file(items.follow_up()),
        |items: &Items| fs::write(items.follow_up(), [0xff, 0xfe]),
    ] {
        let items = Items::new()?;

        let outcome = items.move_then(hide);

        assert_eq!(outcome.result, saved_over(&[CRITERION], false));
        assert_eq!(outcome.written, [items.follow_up(), items.source()]);
    }
    Ok(())
}

#[test]
fn a_save_after_the_move_that_keeps_the_item_is_no_failure(
) -> Result<(), TestError> {
    for follow_up in [
        format!("# Edited\n\n{FOLLOW_UP_AFTER}- [ ] added\n"),
        FOLLOW_UP_AFTER.replace('\n', "\r\n"),
        FOLLOW_UP_AFTER.trim_end().to_owned(),
    ] {
        let items = Items::new()?;
        let source = format!("{SOURCE_AFTER}- [ ] added\n");

        let outcome = items.move_then(move |items| {
            fs::write(items.follow_up(), &follow_up)?;
            fs::write(items.source(), &source)
        });

        assert_eq!(outcome.result, Ok(()));
    }
    Ok(())
}

#[test]
fn an_item_back_in_the_source_after_the_move_is_reported(
) -> Result<(), TestError> {
    let items = Items::new()?;

    let outcome = items.move_then(|items| fs::write(items.source(), SAVED));

    assert_eq!(outcome.result, saved_over(&[], true));
    items.assert_holds(Some(SAVED), FOLLOW_UP_AFTER);

    let items = Items::new()?;

    let outcome = items.move_then(|items| {
        fs::write(items.source(), SAVED)?;
        fs::write(items.follow_up(), EDITED.replace("moved", "other"))
    });

    assert_eq!(outcome.result, saved_over(&[CRITERION], true));
    Ok(())
}

#[test]
fn a_copy_elsewhere_in_the_follow_up_does_not_stand_for_the_moved_item(
) -> Result<(), TestError> {
    let items = Items::new()?;
    let original = format!("# One\n{CRITERION}# Two\n");
    let content = format!("{original}{CRITERION}");
    fs::write(items.follow_up(), &original)?;
    let saved = original.clone();
    let store = Store {
        items: &items,
        faults: Vec::new(),
        meddling: Some((
            1,
            Box::new(move |items| {
                let _ = fs::write(items.follow_up(), &saved);
            }),
        )),
        written: RefCell::new(Vec::new()),
    };

    let result = write_move(
        &Move {
            source: ItemChange {
                path: &items.source(),
                original: SOURCE,
                content: SOURCE_AFTER,
            },
            follow_up: ItemChange {
                path: &items.follow_up(),
                original: &original,
                content: &content,
            },
            items: &[CRITERION.to_owned()],
        },
        &[HeldLock::new(()), HeldLock::new(())],
        &RealFs,
        &store,
    );

    assert_eq!(result, saved_over(&[CRITERION], false));
    Ok(())
}

/// Lets the other program save an old follow-up while the source is written.
struct RacingStore<'a> {
    items: &'a Items,
    start: mpsc::Sender<()>,
    is_saved: &'a AtomicBool,
    waits_for_the_save: bool,
}

impl AtomicWrite for RacingStore<'_> {
    fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), StoreError> {
        if path == self.items.source() {
            let _ = self.start.send(());
            while self.waits_for_the_save
                && !self.is_saved.load(Ordering::SeqCst)
            {
                std::thread::yield_now();
            }
        }
        self.items.store().write(path, bytes)
    }
}

/// Notes whether the save had ended when the follow-up was last read.
struct NotingReader<'a> {
    follow_up: PathBuf,
    is_saved: &'a AtomicBool,
    was_saved_before_the_last_read: RefCell<bool>,
}

impl FileReader for NotingReader<'_> {
    fn read(&self, path: &Path) -> Result<Option<String>, kernel::Error> {
        if path == self.follow_up {
            *self.was_saved_before_the_last_read.borrow_mut() =
                self.is_saved.load(Ordering::SeqCst);
        }
        RealFs.read(path)
    }
}

#[test]
fn no_item_is_lost_in_silence_to_a_save_that_the_last_read_can_see(
) -> Result<(), TestError> {
    for round in 0..60 {
        let waits_for_the_save = round % 2 == 0;
        let items = Items::new()?;
        let is_saved = AtomicBool::new(false);
        let (start, started) = mpsc::channel();
        let store = RacingStore {
            items: &items,
            start,
            is_saved: &is_saved,
            waits_for_the_save,
        };
        let reader = NotingReader {
            follow_up: items.follow_up(),
            is_saved: &is_saved,
            was_saved_before_the_last_read: RefCell::new(false),
        };

        let (follow_up, saved) = (items.follow_up(), &is_saved);
        let result = std::thread::scope(|scope| {
            scope.spawn(move || {
                if started.recv().is_ok() {
                    let _ = fs::write(&follow_up, FOLLOW_UP);
                }
                saved.store(true, Ordering::SeqCst);
            });
            items.write_move_through(&reader, &store)
        });

        assert_eq!(fs::read_to_string(items.source())?, SOURCE_AFTER);
        assert_eq!(fs::read_to_string(items.follow_up())?, FOLLOW_UP);
        if waits_for_the_save
            || reader.was_saved_before_the_last_read.into_inner()
        {
            assert_eq!(result, saved_over(&[CRITERION], false), "{round}");
        }
    }
    Ok(())
}

#[derive(Default)]
struct RecordingLock {
    acquired: RefCell<Vec<LockName>>,
}

impl ExclusiveLock for RecordingLock {
    fn acquire(&self, name: &LockName) -> Result<HeldLock, StoreError> {
        self.acquired.borrow_mut().push(name.clone());
        Ok(HeldLock::new(()))
    }

    fn clear_abandoned(&self, _name: &LockName) {}
}

fn locked(source: &Path, follow_up: &Path) -> Result<Vec<LockName>, TestError> {
    let locks = RecordingLock::default();
    lock_both(source, follow_up, &locks)?;
    Ok(locks.acquired.into_inner())
}

#[test]
fn two_opposite_moves_lock_their_items_in_one_order() -> Result<(), TestError> {
    let items = Items::new()?;
    let in_order = [items.source(), items.follow_up()].map(LockName::ForFile);

    assert_eq!(locked(&items.source(), &items.follow_up())?, in_order);
    assert_eq!(locked(&items.follow_up(), &items.source())?, in_order);
    Ok(())
}

#[test]
fn the_lock_order_ignores_how_a_path_is_spelt() -> Result<(), TestError> {
    let items = Items::new()?;
    let link = items.dir.path().join("zz-link");
    std::os::unix::fs::symlink(items.dir.path(), &link)?;
    let linked_source = link.join("0001.md");
    let in_order =
        [linked_source.clone(), items.follow_up()].map(LockName::ForFile);

    assert_eq!(locked(&linked_source, &items.follow_up())?, in_order);
    assert_eq!(locked(&items.follow_up(), &linked_source)?, in_order);
    Ok(())
}
