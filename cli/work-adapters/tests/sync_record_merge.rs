//! Two branches that each sync, joined by a real merge and a real rebase: the
//! record conflicts only where both changed the same item's entry.
//!
//! These need real `jj` and `git` binaries and hard-fail when one is absent.
#![allow(clippy::expect_used)]

mod support;

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::path::Path;
use std::path::PathBuf;

use corpus_adapters::RealFs;
use vcs::status::ChangeType;
use vcs::VcsKind;
use vcs::VcsReporter as _;
use vcs_adapters::library::InProcessProbe;
use vcs_test_support::hermetic::Hermetic;
use vcs_test_support::workbench::Workbench;
use work::sync::SyncState;
use work_adapters::sync::baseline::Entry;
use work_adapters::sync::test_support::entry_of;

use support::repo::id;
use support::repo::issue;
use support::repo::outcome_of;
use support::repo::work_item;
use support::repo::LastSynced;
use support::repo::Recorded;
use support::repo::Repo;
use support::repo::Seed;
use support::repo::Tracker;
use support::repo::STAMP;

type TestError = Box<dyn std::error::Error>;
type Record = BTreeMap<PathBuf, Vec<u8>>;

const RECORD: &str = ".accelerator/state/integrations/linear";
const BODY: &str = "As it was last synced.\n";

/// The record held three neighbouring items before either branch, each with a
/// verdict on its last push, in the one document an older release wrote.
const SYNCED: [usize; 3] = [11, 12, 13];
const NEW: [usize; 2] = [14, 15];

fn content(index: usize, body: &str) -> String {
    work_item(index, "Title", "", body)
}

/// The corpus both branches start from, with `edits` made to it since.
fn corpus(edits: &[(usize, &str)]) -> Repo {
    let synced = SYNCED.map(|index| content(index, BODY));
    let remote = format!("Title\n{BODY}");
    let known = SYNCED.iter().zip(&synced).map(|(index, content)| Seed {
        index: *index,
        content,
        remote: issue(*index, &remote, STAMP),
        recorded: Recorded::split(content, &remote),
        last_synced: LastSynced::BeforeItsLastEdit,
    });
    let created = NEW.map(|index| content(index, BODY));
    let new = NEW.iter().zip(&created).map(|(index, content)| Seed {
        index: *index,
        content,
        remote: issue(*index, &remote, STAMP),
        recorded: Recorded::Nothing,
        last_synced: LastSynced::BeforeItsLastEdit,
    });
    let repo = SYNCED.into_iter().fold(
        Repo::with_items(
            Tracker::Linear,
            &known.chain(new).collect::<Vec<_>>(),
        ),
        Repo::judged_as_preserved,
    );
    for (index, body) in edits {
        repo.write(*index, &content(*index, body));
    }
    repo
}

/// One branch's targeted run: the item it syncs, edited first when `edit`
/// says so.
struct Branch {
    item: usize,
    edit: Option<&'static str>,
}

impl Branch {
    fn synced(&self) -> Record {
        let edits: Vec<(usize, &str)> = self
            .edit
            .map(|body| (self.item, body))
            .into_iter()
            .collect();
        let repo = corpus(&edits);
        let report = repo.sync_targeting(self.item);
        let expected = if self.edit.is_some() {
            SyncState::LocallyModified
        } else {
            SyncState::Synced
        };
        assert_eq!(outcome_of(&report, self.item).0, expected);
        repo.record()
    }
}

struct Case {
    name: &'static str,
    ours: Branch,
    theirs: Branch,
    conflicted: &'static [&'static str],
}

const CASES: [Case; 3] = [
    Case {
        name: "two neighbours that are both synced already",
        ours: Branch {
            item: 11,
            edit: Some("Edited on our branch.\n"),
        },
        theirs: Branch {
            item: 12,
            edit: Some("Edited on their branch.\n"),
        },
        conflicted: &[],
    },
    Case {
        name: "two new items with consecutive keys",
        ours: Branch {
            item: 14,
            edit: None,
        },
        theirs: Branch {
            item: 15,
            edit: None,
        },
        conflicted: &[],
    },
    Case {
        name: "the same item, changed differently",
        ours: Branch {
            item: 11,
            edit: Some("Edited on our branch.\n"),
        },
        theirs: Branch {
            item: 11,
            edit: Some("Edited on their branch.\n"),
        },
        conflicted: &["last-sync/0011.json"],
    },
];

#[derive(Debug, Clone, Copy)]
enum Join {
    Merge,
    Rebase,
}

fn write_record(root: &Path, record: &Record) -> Result<(), TestError> {
    for (path, bytes) in record {
        let path = root.join(RECORD).join(path.strip_prefix("/baseline")?);
        std::fs::create_dir_all(path.parent().ok_or("no parent")?)?;
        std::fs::write(path, bytes)?;
    }
    Ok(())
}

fn join_in_git(
    env: &Hermetic,
    root: &Path,
    case: &Case,
    join: Join,
) -> Result<(), TestError> {
    let commit = |record: &Record, message: &str| -> Result<(), TestError> {
        write_record(root, record)?;
        env.git(&["add", "--all"], root)?;
        env.git(&["commit", "--quiet", "-m", message], root)?;
        Ok(())
    };
    env.git(&["init", "--quiet", "--initial-branch=base"], root)?;
    commit(&corpus(&[]).record(), "base")?;
    env.git(&["switch", "--quiet", "--create", "ours"], root)?;
    commit(&case.ours.synced(), "ours")?;
    env.git(&["switch", "--quiet", "--create", "theirs", "base"], root)?;
    commit(&case.theirs.synced(), "theirs")?;
    let joining: &[&str] = match join {
        Join::Merge => &["merge", "--quiet", "--no-edit", "ours"],
        Join::Rebase => &["rebase", "--quiet", "ours"],
    };
    if case.conflicted.is_empty() {
        env.git(joining, root)?;
    } else {
        env.git_allow_failure(joining, root)?;
    }
    Ok(())
}

fn join_in_jj(
    env: &Hermetic,
    root: &Path,
    case: &Case,
    join: Join,
) -> Result<(), TestError> {
    let commit = |record: &Record, name: &str| -> Result<(), TestError> {
        write_record(root, record)?;
        env.jj(&["commit", "-m", name], root)?;
        env.jj(&["bookmark", "create", name, "-r", "@-"], root)?;
        Ok(())
    };
    env.jj(&["git", "init", "--no-colocate"], root)?;
    commit(&corpus(&[]).record(), "base")?;
    commit(&case.ours.synced(), "ours")?;
    env.jj(&["new", "base"], root)?;
    commit(&case.theirs.synced(), "theirs")?;
    match join {
        Join::Merge => env.jj(&["new", "ours", "theirs"], root)?,
        Join::Rebase => {
            env.jj(&["rebase", "-b", "theirs", "-d", "ours"], root)?;
            env.jj(&["new", "theirs"], root)?
        }
    };
    Ok(())
}

fn conflicted_in(
    root: &Path,
    kind: VcsKind,
) -> Result<BTreeSet<String>, TestError> {
    Ok(InProcessProbe
        .status_report(root, kind)?
        .changes
        .into_iter()
        .filter(|change| change.change_type == ChangeType::Conflicted)
        .map(|change| change.path)
        .collect())
}

fn entry_on(branch: &Record, root: &Path, item: usize) -> Entry {
    let alone = root.join("alone");
    write_record(&alone, branch).expect("the branch's record is written");
    let entry = entry_of(
        &RealFs,
        alone.join(RECORD).join("last-sync.json"),
        &id(item),
    )
    .expect("the branch recorded its item");
    std::fs::remove_dir_all(alone).expect("the copy is removed");
    entry
}

fn assert_branches_join(
    kind: VcsKind,
    join_them: fn(&Hermetic, &Path, &Case, Join) -> Result<(), TestError>,
) -> Result<(), TestError> {
    let workbench = Workbench::for_this_test()?;
    for (index, case) in CASES.iter().enumerate() {
        for join in [Join::Merge, Join::Rebase] {
            let what = format!("{join:?} of {}", case.name);
            let root = workbench.path().join(format!("{index}-{join:?}"));
            std::fs::create_dir_all(&root)?;

            join_them(workbench.hermetic(), &root, case, join)?;

            let expected: BTreeSet<String> = case
                .conflicted
                .iter()
                .map(|path| format!("{RECORD}/{path}"))
                .collect();
            assert_eq!(conflicted_in(&root, kind)?, expected, "{what}");
            let found = |item| {
                entry_of(
                    &RealFs,
                    root.join(RECORD).join("last-sync.json"),
                    &id(item),
                )
            };
            assert!(found(13).is_some(), "{what}: the item nobody synced");
            if expected.is_empty() {
                for branch in [&case.ours, &case.theirs] {
                    let recorded =
                        entry_on(&branch.synced(), &root, branch.item);
                    assert_eq!(found(branch.item), Some(recorded), "{what}");
                }
            } else {
                assert_eq!(found(case.ours.item), None, "{what}");
            }
        }
    }
    Ok(())
}

#[test]
fn branches_join_in_git() -> Result<(), TestError> {
    assert_branches_join(VcsKind::Git, join_in_git)
}

#[test]
fn branches_join_in_jj() -> Result<(), TestError> {
    assert_branches_join(VcsKind::Jj, join_in_jj)
}

fn changed(before: &Record, after: &Record) -> BTreeSet<String> {
    before
        .keys()
        .chain(after.keys())
        .filter(|path| before.get(*path) != after.get(*path))
        .map(|path| path.display().to_string())
        .collect()
}

fn own_file(item: usize) -> BTreeSet<String> {
    BTreeSet::from([format!("/baseline/last-sync/{}.json", id(item))])
}

#[test]
fn a_targeted_run_changes_its_items_file_alone() {
    let before = corpus(&[]).record();

    for case in &CASES {
        for branch in [&case.ours, &case.theirs] {
            assert_eq!(
                changed(&before, &branch.synced()),
                own_file(branch.item),
                "{}",
                case.name
            );
        }
    }
}

#[test]
fn a_whole_corpus_run_changes_the_changed_items_file_alone() {
    let repo = corpus(&[]);
    repo.sync_once();
    let settled = repo.record();
    repo.write(12, &content(12, "Edited since.\n"));

    let report = repo.sync_once();

    assert_eq!(outcome_of(&report, 12).0, SyncState::LocallyModified);
    assert_eq!(changed(&settled, &repo.record()), own_file(12));
}
