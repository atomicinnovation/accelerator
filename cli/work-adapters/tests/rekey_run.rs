//! The `work rekey` use case: computing, recording and applying a run plan,
//! finishing an interrupted one, and discarding one a revert has undone.

mod support;

use std::collections::BTreeMap;
use std::fs;
use std::path::PathBuf;
use std::rc::Rc;
use std::time::Duration;

use corpus::lock::ExclusiveLock as _;
use corpus::lock::LockName;
use corpus::store::RecoveryCopies as _;
use corpus::StoreError;
use corpus_adapters::FileCorpusStore;
use corpus_adapters::LockdirLock;
use corpus_adapters::RealFs;
use store::lock::LockOptions;
use work::identity_run::HeldIdentityRun;
use work::identity_run::IdentityRun;
use work::identity_run::IdentityRunAttempt;
use work::identity_run::IdentityRunLockError;
use work::rekey::fingerprint::IdentityFingerprint;
use work::rekey::outcome::NotRekeyed;
use work::rekey::outcome::SyncBlocker;
use work::rekey::run_plan::InProgressPlan;
use work::rekey::run_plan::RunPlan;
use work::rekey::write_set::Base;
use work::retirement::Retirement;
use work::retirement::RetirementRecord;
use work_adapters::rekey::execute::write_set;
use work_adapters::rekey::run::Forcing;
use work_adapters::rekey::run::RekeyAction;
use work_adapters::rekey::run::RekeyReport;
use work_adapters::rekey::run_plan_store::RunPlanStore as _;
use work_adapters::retirement_records::FileRetirementRecords;
use work_adapters::retirement_records::RetirementRecords as _;

use support::halted_at;
use support::renumbered;
use support::request;
use support::restore;
use support::scheme;
use support::synced_entry;
use support::Fault;
use support::Mutations;
use support::Ports;
use support::Recorder;
use support::Repo;
use support::ScriptedRepository;
use support::TestError;
use support::BASELINE;
use support::FIRST;
use support::FIRST_TARGET;
use support::NOTE;
use support::PLAN;
use support::RUN_PLAN;
use support::SYNCED;
use support::SYNCED_ENTRY;
use support::SYNCED_TARGET;
use support::SYNCED_TARGET_ENTRY;
use work_adapters::sync::test_support::entry_of;

fn clean(repo: &Repo) -> ScriptedRepository {
    ScriptedRepository::clean_at(repo, "c1")
}

fn base(commit: &str) -> Base {
    Base::new(vec![commit.to_owned()])
}

fn discard(
    ports: &Ports<'_>,
    repo: &Repo,
    forcing: Forcing,
    progress: &Recorder,
) -> Result<RekeyReport, NotRekeyed> {
    ports.rekey(
        &request(RekeyAction::Discard, forcing),
        &clean(repo),
        progress,
        None,
    )
}

/// Halts an apply at its `at`th mutation, leaving the plan in progress.
fn halt_at(repo: &Repo, at: usize) -> Result<(), TestError> {
    let halting = Mutations::new(Fault::HaltAt(at));
    let ports = Ports::new(repo, &halting);
    match halted_at(|| ports.apply(&clean(repo))) {
        Err(Some(halted)) if halted == at => Ok(()),
        other => Err(format!("expected a halt at {at}: {other:?}").into()),
    }
}

fn mutations_of_a_whole_run() -> Result<usize, TestError> {
    mutations_of_a_whole_run_over(|_| Ok(()))
}

fn mutations_of_a_whole_run_over(
    seed: impl FnOnce(&Repo) -> Result<(), TestError>,
) -> Result<usize, TestError> {
    let repo = Repo::seeded_with(seed)?;
    let mutations = Mutations::new(Fault::Never);
    Ports::new(&repo, &mutations).apply(&clean(&repo))?;
    Ok(mutations.count())
}

fn converged() -> Result<BTreeMap<String, String>, TestError> {
    let repo = Repo::new()?;
    let mutations = Mutations::new(Fault::Never);
    Ports::new(&repo, &mutations).apply(&clean(&repo))?;
    assert_the_entry_moved(&repo);
    Ok(repo.tree())
}

fn assert_the_entry_moved(repo: &Repo) {
    let entry = |id| entry_of(&RealFs, repo.path(BASELINE), id);
    assert_eq!(entry("PP-760"), None);
    assert_eq!(repo.read(SYNCED_ENTRY), None);
    assert_eq!(entry("ACC-0042"), Some(synced_entry("synced")));
    assert_eq!(entry("PP-761"), Some(synced_entry("another item")));
}

#[test]
fn every_entry_is_retired_and_the_plan_removed() -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);
    let progress = Recorder::default();

    let report = ports.rekey(
        &request(RekeyAction::Apply, Forcing::Unforced),
        &clean(&repo),
        &progress,
        None,
    )?;

    assert_eq!(report, RekeyReport::Rekeyed { resumed: false });
    assert_eq!(repo.read(RUN_PLAN), None);
    assert_eq!(
        *progress.lines.borrow(),
        vec![
            format!("0041 → ACC-0041\t{FIRST_TARGET}"),
            format!("PP-760 → ACC-0042\t{SYNCED_TARGET}"),
        ]
    );
    Ok(())
}

#[test]
fn a_converged_corpus_rekeys_to_nothing() -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);
    ports.apply(&clean(&repo))?;
    let after = repo.tree();

    assert_eq!(ports.apply(&clean(&repo))?, RekeyReport::AlreadyConverged);
    assert_eq!(repo.tree(), after);
    Ok(())
}

#[test]
fn a_run_killed_at_every_write_converges_like_an_uninterrupted_run(
) -> Result<(), TestError> {
    let total = mutations_of_a_whole_run()?;
    let expected = converged()?;
    assert!(total > 0);

    for at in 0..total {
        let repo = Repo::new()?;
        halt_at(&repo, at)?;

        let mutations = Mutations::new(Fault::Never);
        let ports = Ports::new(&repo, &mutations);
        ports.apply(&clean(&repo)).map_err(|stopped| {
            format!("resuming after a halt at {at}: {stopped}")
        })?;

        assert_eq!(repo.tree(), expected, "halted at mutation {at}");
        assert_eq!(repo.read(RUN_PLAN), None, "halted at mutation {at}");
    }
    Ok(())
}

#[test]
fn rekey_holds_the_create_lock_for_its_whole_run() -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);
    let progress = Recorder::default();
    let create_was_free = Rc::new(std::cell::Cell::new(false));
    let seen = Rc::clone(&create_was_free);
    let work_dir = repo.work_dir();
    *progress.on_applied.borrow_mut() = Some(Box::new(move || {
        let contender = LockdirLock::with_options(
            &work_dir,
            LockOptions {
                ceiling_ms: 1,
                base_ms: 1,
                cap_ms: 1,
            },
        );
        if contender.acquire(&LockName::Create).is_ok() {
            seen.set(true);
        }
    }));

    ports.rekey(
        &request(RekeyAction::Apply, Forcing::Unforced),
        &clean(&repo),
        &progress,
        None,
    )?;

    assert!(!create_was_free.get());
    Ok(())
}

#[test]
fn a_fresh_mapping_over_a_partly_applied_corpus_refuses_naming_both_items(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    repo.write(
        FIRST_TARGET,
        "---\nid: \"ACC-0041\"\naliases: [\"0041\"]\n---\n\n# ACC-0041: First\n",
    )?;
    let mutations = Mutations::new(Fault::Never);
    let before = repo.tree();

    let outcome = Ports::new(&repo, &mutations).apply(&clean(&repo));

    assert_eq!(
        outcome,
        Err(NotRekeyed::PartlyApplied {
            items: vec![repo.path(FIRST), repo.path(FIRST_TARGET)],
            recoveries: Vec::new(),
        })
    );
    assert_eq!(repo.tree(), before);
    assert_eq!(repo.read(RUN_PLAN), None);
    Ok(())
}

#[test]
fn a_fresh_mapping_over_a_restore_pending_recovery_child_refuses_naming_it(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);
    let dir = PathBuf::from("retirement-recovery/0041--ACC-0041");
    ports.recovery.prepare(&dir)?;
    ports
        .recovery
        .mark_restore_pending(&dir, &[repo.path(PLAN)])?;

    let outcome = ports.apply(&clean(&repo));

    assert_eq!(
        outcome,
        Err(NotRekeyed::PartlyApplied {
            items: Vec::new(),
            recoveries: vec![repo.state_dir().join(&dir)],
        })
    );
    Ok(())
}

#[test]
fn an_unfinished_sync_retirement_is_reported_as_sync_unfinished_not_partly_applied(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);
    let retirement = Retirement {
        old_id: "draft-k7mq3x",
        new_id: "ENG-42",
        new_external_id: Some("ENG-42"),
    };
    let writer = FileCorpusStore::new(repo.root());
    FileRetirementRecords::new(&repo.state_dir(), &writer)
        .save(&RetirementRecord::of(&retirement)?)?;
    ports.recovery.prepare(&retirement.recovery_dir())?;

    let outcome = ports.apply(&clean(&repo));

    assert_eq!(
        outcome,
        Err(NotRekeyed::SyncUnfinished(vec![SyncBlocker::Retirement {
            old: "draft-k7mq3x".to_owned(),
            new: "ENG-42".to_owned(),
        }]))
    );
    Ok(())
}

struct WritesAPlanWhileAcquiring<'p> {
    ports: &'p Ports<'p>,
    plan: RunPlan,
}

impl IdentityRun for WritesAPlanWhileAcquiring<'_> {
    fn try_acquire(
        &self,
        _command: &str,
    ) -> Result<IdentityRunAttempt, StoreError> {
        self.ports
            .plan_store()
            .save(&self.plan)
            .map_err(|stopped| StoreError::Validation {
                detail: stopped.to_string(),
            })?;
        Ok(IdentityRunAttempt::Acquired(HeldIdentityRun::new(())))
    }

    fn acquire_within(
        &self,
        _command: &str,
        _ceiling: Duration,
    ) -> Result<HeldIdentityRun, IdentityRunLockError> {
        Ok(HeldIdentityRun::new(()))
    }
}

#[test]
fn a_plan_written_while_the_lock_is_acquired_is_seen() -> Result<(), TestError>
{
    let repo = Repo::new()?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);
    let first_only = vec![renumbered("0041", "ACC-0041")];
    let baseline = ports.baseline();
    let recorded =
        write_set(&first_only, &ports.corpus(&baseline), Some(&base("c1")))?;
    let racing = WritesAPlanWhileAcquiring {
        ports: &ports,
        plan: RunPlan::InProgress(InProgressPlan::new(
            IdentityFingerprint::of(&scheme(), &[]),
            first_only,
            recorded,
        )),
    };

    let report = ports.rekey(
        &request(RekeyAction::Apply, Forcing::Unforced),
        &clean(&repo),
        &Recorder::default(),
        Some(&racing),
    )?;

    assert_eq!(report, RekeyReport::Rekeyed { resumed: true });
    assert!(repo.read(FIRST_TARGET).is_some());
    assert!(repo.read(SYNCED).is_some());
    Ok(())
}

#[test]
fn discard_with_no_plan_exits_0() -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);

    let report =
        discard(&ports, &repo, Forcing::Unforced, &Recorder::default());

    assert_eq!(report, Ok(RekeyReport::NothingToDiscard));
    Ok(())
}

#[test]
fn discard_removes_an_in_progress_plan_whose_write_set_matches_its_start_digests(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let before = repo.tree();
    halt_at(&repo, 5)?;
    restore(&repo, &before)?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);

    let report =
        discard(&ports, &repo, Forcing::Unforced, &Recorder::default());

    assert_eq!(report, Ok(RekeyReport::Discarded));
    assert_eq!(repo.read(RUN_PLAN), None);
    Ok(())
}

#[test]
fn discard_refuses_an_in_progress_plan_whose_write_set_changed_naming_the_paths_and_both_remedies(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    halt_at(&repo, 5)?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);

    let outcome =
        discard(&ports, &repo, Forcing::Unforced, &Recorder::default());

    let Err(refusal @ NotRekeyed::NotReverted(_)) = outcome else {
        return Err(format!("expected not reverted: {outcome:?}").into());
    };
    let shown = refusal.to_string();
    assert!(shown.contains("Run `accelerator work rekey` to finish it"));
    assert!(shown.contains("re-run `accelerator work rekey --discard`"));
    assert!(shown.contains(&format!("    {PLAN}")), "{shown}");
    assert!(repo.read(RUN_PLAN).is_some());
    Ok(())
}

#[test]
fn not_reverted_lists_paths_to_restore_and_to_remove_and_names_the_base_revision(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    halt_at(&repo, 6)?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);

    let outcome =
        discard(&ports, &repo, Forcing::Unforced, &Recorder::default());

    let Err(NotRekeyed::NotReverted(unreverted)) = outcome else {
        return Err(format!("expected not reverted: {outcome:?}").into());
    };
    assert_eq!(
        unreverted.restore.keys().collect::<Vec<_>>(),
        vec![&Some(base("c1"))]
    );
    assert!(unreverted.restore[&Some(base("c1"))].contains(&PLAN.to_owned()));
    assert!(unreverted.remove.contains(&FIRST_TARGET.to_owned()));
    let shown = NotRekeyed::NotReverted(unreverted).to_string();
    assert!(shown.contains("  restore from c1:"), "{shown}");
    assert!(shown.contains("  remove:"), "{shown}");
    Ok(())
}

fn mutation_writing(path: &str) -> Result<usize, TestError> {
    let repo = Repo::new()?;
    let mutations = Mutations::new(Fault::Never);
    Ports::new(&repo, &mutations).apply(&clean(&repo))?;
    mutations
        .log()
        .iter()
        .position(|written| *written == repo.path(path))
        .ok_or_else(|| format!("nothing writes {path}").into())
}

#[test]
fn a_rename_writes_the_new_entry_then_the_old_document_then_removes(
) -> Result<(), TestError> {
    let order = [SYNCED_TARGET_ENTRY, BASELINE, SYNCED_ENTRY]
        .map(mutation_writing)
        .into_iter()
        .collect::<Result<Vec<_>, _>>()?;

    assert!(order.is_sorted(), "{order:?}");
    Ok(())
}

#[test]
fn discarding_a_re_key_stopped_inside_the_rename_lists_its_files(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    halt_at(&repo, mutation_writing(SYNCED_ENTRY)?)?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);
    let before = repo.tree();

    let outcome =
        discard(&ports, &repo, Forcing::Unforced, &Recorder::default());

    let Err(NotRekeyed::NotReverted(unreverted)) = outcome else {
        return Err(format!("expected not reverted: {outcome:?}").into());
    };
    let restore = &unreverted.restore[&Some(base("c1"))];
    assert!(restore.contains(&BASELINE.to_owned()), "{restore:?}");
    assert!(!restore.contains(&SYNCED_ENTRY.to_owned()), "{restore:?}");
    assert!(unreverted.remove.contains(&SYNCED_TARGET_ENTRY.to_owned()));
    assert_eq!(repo.tree(), before);
    Ok(())
}

/// Leaves a plan as an older release does, naming the old document alone of
/// the record.
fn forget_the_entry_files(repo: &Repo) -> Result<(), TestError> {
    let text = repo.read(RUN_PLAN).ok_or("a plan in progress")?;
    let mut plan: serde_json::Value = serde_json::from_str(&text)?;
    forget_entry_files_in(&mut plan);
    let left = plan.to_string();
    assert!(left.contains("last-sync.json"), "{left}");
    assert!(!left.contains("last-sync/"), "{left}");
    repo.write(RUN_PLAN, &left)
}

fn forget_entry_files_in(value: &mut serde_json::Value) {
    match value {
        serde_json::Value::Object(object) => {
            object.retain(|key, _| !key.contains("last-sync/"));
            object.values_mut().for_each(forget_entry_files_in);
        }
        serde_json::Value::Array(values) => {
            values.retain(|value| !value.to_string().contains("last-sync/"));
            values.iter_mut().for_each(forget_entry_files_in);
        }
        _ => {}
    }
}

#[test]
fn a_run_plan_that_names_only_the_old_document_is_resumed(
) -> Result<(), TestError> {
    for written in [FIRST_TARGET, SYNCED_TARGET, SYNCED_TARGET_ENTRY] {
        let repo = Repo::new()?;
        halt_at(&repo, mutation_writing(written)?)?;
        forget_the_entry_files(&repo)?;
        let mutations = Mutations::new(Fault::Never);
        let ports = Ports::new(&repo, &mutations);

        let report = ports.apply(&clean(&repo))?;

        assert_eq!(report, RekeyReport::Rekeyed { resumed: true });
        assert_eq!(repo.tree(), converged()?, "halted at {written}");
    }
    Ok(())
}

#[test]
fn a_re_key_stops_at_an_entry_file_that_is_no_text() -> Result<(), TestError> {
    let repo = Repo::new()?;
    std::fs::write(repo.path(SYNCED_ENTRY), [0xff, 0xfe])?;
    let mutations = Mutations::new(Fault::Never);

    let stopped = Ports::new(&repo, &mutations).apply(&clean(&repo));

    assert!(
        stopped
            .as_ref()
            .is_err_and(|error| error.to_string().contains("pp-760.json")),
        "{stopped:?}"
    );
    assert!(repo.read(SYNCED).is_some());
    Ok(())
}

#[test]
fn forced_discard_of_a_changed_plan_sets_it_aside_and_prints_the_mapping_and_the_unreverted_paths(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    halt_at(&repo, 5)?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);

    let report = discard(&ports, &repo, Forcing::Forced, &Recorder::default())?;

    let RekeyReport::SetAside {
        aside,
        mapping,
        unreverted,
    } = report
    else {
        return Err(format!("expected a plan set aside: {report:?}").into());
    };
    assert!(aside.is_file());
    assert_eq!(repo.read(RUN_PLAN), None);
    assert_eq!(mapping, vec!["0041 → ACC-0041", "PP-760 → ACC-0042"]);
    assert!(!unreverted.is_empty());
    Ok(())
}

fn half_applied_with_an_unreadable_plan(repo: &Repo) -> Result<(), TestError> {
    repo.write(
        FIRST_TARGET,
        "---\nid: \"ACC-0041\"\naliases: [\"0041\"]\n---\n\n# ACC-0041: First\n",
    )?;
    repo.write(RUN_PLAN, "{\"schema\": 1, \"state\":")?;
    Ok(())
}

#[test]
fn discard_refuses_an_unreadable_plan_unless_forced_printing_partly_applied_evidence(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    half_applied_with_an_unreadable_plan(&repo)?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);
    let progress = Recorder::default();

    let outcome = discard(&ports, &repo, Forcing::Unforced, &progress);

    assert!(
        matches!(outcome, Err(NotRekeyed::PlanUnreadable(_))),
        "{outcome:?}"
    );
    assert_eq!(
        *progress.lines.borrow(),
        vec![
            format!("item {}", repo.path(FIRST).display()),
            format!("item {}", repo.path(FIRST_TARGET).display()),
        ]
    );
    assert!(repo.read(RUN_PLAN).is_some());
    Ok(())
}

#[test]
fn forced_discard_of_an_unreadable_plan_sets_it_aside_naming_the_file(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    half_applied_with_an_unreadable_plan(&repo)?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);
    let progress = Recorder::default();

    let report = discard(&ports, &repo, Forcing::Forced, &progress)?;

    let RekeyReport::UnreadableSetAside { aside } = report else {
        return Err(format!("expected a plan set aside: {report:?}").into());
    };
    assert_eq!(fs::read_to_string(&aside)?, "{\"schema\": 1, \"state\":");
    assert_eq!(repo.read(RUN_PLAN), None);
    assert_eq!(progress.lines.borrow().len(), 2);
    Ok(())
}

#[test]
fn a_resumed_path_is_listed_under_the_base_of_its_resume(
) -> Result<(), TestError> {
    const LATE: &str = "meta/notes/late.md";
    let repo = Repo::new()?;
    halt_at(&repo, 3)?;
    repo.write(LATE, "Committed after the halt: work-item:0041.\n")?;
    repo.write(
        "meta/work/ACC-0042-other.md",
        "---\nid: \"ACC-0042\"\n---\n\n# ACC-0042: Other\n",
    )?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);
    let resumed_at = ScriptedRepository::clean_at(&repo, "c2");
    let refused = ports.apply(&resumed_at);
    assert!(
        matches!(refused, Err(NotRekeyed::EntryRefused { .. })),
        "{refused:?}"
    );
    fs::remove_file(repo.path("meta/work/ACC-0042-other.md"))?;

    let outcome =
        discard(&ports, &repo, Forcing::Unforced, &Recorder::default());

    let Err(NotRekeyed::NotReverted(unreverted)) = outcome else {
        return Err(format!("expected not reverted: {outcome:?}").into());
    };
    assert_eq!(
        unreverted.restore.get(&Some(base("c2"))),
        Some(&vec![LATE.to_owned()])
    );
    Ok(())
}

fn preview(
    ports: &Ports<'_>,
    repository: &dyn vcs::RepositoryProbe,
    identity_run: Option<&dyn IdentityRun>,
) -> Result<RekeyReport, NotRekeyed> {
    ports.rekey(
        &request(RekeyAction::Preview, Forcing::Unforced),
        repository,
        &Recorder::default(),
        identity_run,
    )
}

/// A plan started with every path recorded as it is now, after which one
/// path the run would write is changed.
fn a_started_plan_whose_write_set_changed(
    repo: &Repo,
    ports: &Ports<'_>,
) -> Result<RunPlan, TestError> {
    let baseline = ports.baseline();
    let recorded =
        write_set(&support::entries(), &ports.corpus(&baseline), None)?;
    repo.write(PLAN, "Edited after the run started.\n")?;
    Ok(RunPlan::InProgress(InProgressPlan::new(
        IdentityFingerprint::of(&scheme(), &[]),
        support::entries(),
        recorded,
    )))
}

#[test]
fn discard_does_not_remove_a_plan_started_while_its_lock_was_acquired(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);
    preview(&ports, &clean(&repo), None)?;
    let racing = WritesAPlanWhileAcquiring {
        ports: &ports,
        plan: a_started_plan_whose_write_set_changed(&repo, &ports)?,
    };

    let outcome = ports.rekey(
        &request(RekeyAction::Discard, Forcing::Unforced),
        &clean(&repo),
        &Recorder::default(),
        Some(&racing),
    );

    assert!(
        matches!(outcome, Err(NotRekeyed::NotReverted(_))),
        "{outcome:?}"
    );
    assert_eq!(ports.plan_store().load(), Ok(Some(racing.plan)));
    Ok(())
}

#[test]
fn preview_does_not_replace_a_plan_started_while_its_lock_was_acquired(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);
    let racing = WritesAPlanWhileAcquiring {
        ports: &ports,
        plan: a_started_plan_whose_write_set_changed(&repo, &ports)?,
    };

    let outcome = preview(&ports, &clean(&repo), Some(&racing));

    assert_eq!(outcome, Err(NotRekeyed::InProgress));
    assert_eq!(ports.plan_store().load(), Ok(Some(racing.plan)));
    Ok(())
}

#[test]
fn a_preview_records_a_proposed_plan_and_prints_its_lines(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let before = repo.tree();
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);

    let report = preview(&ports, &clean(&repo), None)?;

    assert_eq!(
        report,
        RekeyReport::Previewed {
            lines: vec![
                "0041 → ACC-0041".to_owned(),
                "PP-760 → ACC-0042".to_owned(),
            ],
            dirty: Vec::new(),
        }
    );
    assert!(matches!(
        ports.plan_store().load(),
        Ok(Some(RunPlan::Proposed(_)))
    ));
    assert_eq!(repo.tree(), before);
    Ok(())
}

/// Something that would stop a re-key, set up in an otherwise clean
/// repository.
#[derive(Debug, Clone, Copy)]
enum Obstacle {
    UnfinishedSyncRetirement,
    RestorePendingRecovery,
    DirtyWorkingCopy,
}

impl Obstacle {
    fn set_up(
        self,
        repo: &Repo,
        ports: &Ports<'_>,
        repository: &ScriptedRepository,
    ) -> Result<(), TestError> {
        match self {
            Self::UnfinishedSyncRetirement => {
                let writer = FileCorpusStore::new(repo.root());
                FileRetirementRecords::new(&repo.state_dir(), &writer).save(
                    &RetirementRecord::of(&Retirement {
                        old_id: "draft-k7mq3x",
                        new_id: "ENG-42",
                        new_external_id: Some("ENG-42"),
                    })?,
                )?;
            }
            Self::RestorePendingRecovery => {
                let dir = PathBuf::from("retirement-recovery/0041--ACC-0041");
                ports.recovery.prepare(&dir)?;
                ports
                    .recovery
                    .mark_restore_pending(&dir, &[repo.path(PLAN)])?;
            }
            Self::DirtyWorkingCopy => {
                repository.dirty.borrow_mut().push(PLAN.to_owned());
            }
        }
        Ok(())
    }
}

fn applied_over(
    obstacle: Obstacle,
    previewed_first: bool,
) -> Result<Result<RekeyReport, NotRekeyed>, TestError> {
    let repo = Repo::new()?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);
    let repository = clean(&repo);
    if previewed_first {
        preview(&ports, &repository, None)?;
    }
    obstacle.set_up(&repo, &ports, &repository)?;
    Ok(ports.apply(&repository))
}

#[test]
fn a_proposed_apply_runs_the_same_preflight_as_a_fresh_apply(
) -> Result<(), TestError> {
    for obstacle in [
        Obstacle::UnfinishedSyncRetirement,
        Obstacle::RestorePendingRecovery,
        Obstacle::DirtyWorkingCopy,
    ] {
        let fresh = applied_over(obstacle, false)?;
        let proposed = applied_over(obstacle, true)?;

        assert!(fresh.is_err(), "{obstacle:?}: {fresh:?}");
        assert_eq!(
            proposed.as_ref().map_err(NotRekeyed::code),
            fresh.as_ref().map_err(NotRekeyed::code),
            "{obstacle:?}"
        );
    }
    Ok(())
}

fn dirty_at(repo: &Repo, path: &str) -> ScriptedRepository {
    let repository = clean(repo);
    repository.dirty.borrow_mut().push(path.to_owned());
    repository
}

#[test]
fn a_forced_apply_names_the_uncommitted_paths_it_proceeds_over(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);
    let progress = Recorder::default();

    let report = ports.rekey(
        &request(RekeyAction::Apply, Forcing::Forced),
        &dirty_at(&repo, NOTE),
        &progress,
        None,
    )?;

    assert_eq!(report, RekeyReport::Rekeyed { resumed: false });
    assert_eq!(
        progress.lines.borrow().first(),
        Some(&format!("forced past {NOTE}"))
    );
    Ok(())
}

#[test]
fn a_forced_resume_names_the_uncommitted_paths_it_proceeds_over(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    halt_at(&repo, 6)?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);
    let progress = Recorder::default();

    let report = ports.rekey(
        &request(RekeyAction::Apply, Forcing::Forced),
        &dirty_at(&repo, NOTE),
        &progress,
        None,
    )?;

    assert_eq!(report, RekeyReport::Rekeyed { resumed: true });
    assert_eq!(
        progress.lines.borrow().first(),
        Some(&format!("forced past {NOTE}"))
    );
    Ok(())
}

#[test]
fn a_forced_preview_names_the_uncommitted_paths_an_apply_would_proceed_over(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);

    let report = ports.rekey(
        &request(RekeyAction::Preview, Forcing::Forced),
        &dirty_at(&repo, NOTE),
        &Recorder::default(),
        None,
    )?;

    assert!(
        matches!(&report, RekeyReport::Previewed { dirty, .. } if *dirty == vec![NOTE.to_owned()]),
        "{report:?}"
    );
    Ok(())
}

fn with_mode(dir: &std::path::Path, mode: u32) -> Result<(), TestError> {
    use std::os::unix::fs::PermissionsExt as _;
    fs::create_dir_all(dir)?;
    fs::set_permissions(dir, fs::Permissions::from_mode(mode))?;
    Ok(())
}

#[test]
fn an_identity_run_lock_that_cannot_be_taken_is_named_as_such(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    with_mode(&repo.state_dir().join("locks"), 0o555)?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);

    let outcome = ports.apply(&clean(&repo));
    with_mode(&repo.state_dir().join("locks"), 0o755)?;

    assert!(
        matches!(outcome, Err(NotRekeyed::IdentityRunLockFailed(_))),
        "{outcome:?}"
    );
    Ok(())
}

#[test]
fn a_work_directory_the_run_cannot_lock_is_named() -> Result<(), TestError> {
    let repo = Repo::new()?;
    with_mode(&repo.work_dir(), 0o555)?;
    let mutations = Mutations::new(Fault::Never);
    let ports = Ports::new(&repo, &mutations);

    let outcome = ports.apply(&clean(&repo));
    with_mode(&repo.work_dir(), 0o755)?;

    assert!(
        matches!(
            &outcome,
            Err(NotRekeyed::CorpusInaccessible { path, .. })
                if *path == repo.work_dir()
        ),
        "{outcome:?}"
    );
    Ok(())
}

mod in_a_real_repository {
    use vcs_adapters::library::InProcessProbe;
    use vcs_test_support::counted::each_of;
    use vcs_test_support::hermetic::assert_git_is_recent_enough;
    use vcs_test_support::hermetic::assert_jj_matches;
    use vcs_test_support::hermetic::Hermetic;
    use vcs_test_support::repository_state::RepositoryState;
    use work::rekey::outcome::NotRekeyed;
    use work_adapters::rekey::run::Forcing;
    use work_adapters::rekey::run::RekeyAction;
    use work_adapters::rekey::run::RekeyReport;

    use super::assert_the_entry_moved;
    use super::halted_at;
    use super::mutations_of_a_whole_run;
    use super::mutations_of_a_whole_run_over;
    use super::request;
    use super::Fault;
    use super::Mutations;
    use super::Ports;
    use super::Recorder;
    use super::Repo;
    use super::TestError;
    use super::RUN_PLAN;
    use super::SYNCED;

    const SYNCED_ONLY: &str = "meta/notes/synced-only.md";

    #[derive(Clone, Copy, Debug)]
    enum Vcs {
        Git,
        Jj,
    }

    impl Vcs {
        const ALL: [Self; 2] = [Self::Git, Self::Jj];
    }

    fn seed_synced_only(repo: &Repo) -> Result<(), TestError> {
        repo.write(SYNCED_ONLY, "See PP-760.\n")
    }

    /// The corpus committed under one VCS, kept as a template that each
    /// pass of a test copies rather than rebuilds.
    struct Committed {
        template: Repo,
        env: Hermetic,
        vcs: Vcs,
    }

    impl Committed {
        fn build(vcs: Vcs) -> Result<Self, TestError> {
            let template = Repo::new()?;
            let env = Hermetic::rooted_at(template.root())?;
            match vcs {
                Vcs::Git => {
                    assert_git_is_recent_enough()?;
                    env.git(
                        &["init", "--quiet", "--template="],
                        template.root(),
                    )?;
                }
                Vcs::Jj => {
                    assert_jj_matches("0.43.0")?;
                    env.jj(&["git", "init", "--no-colocate"], template.root())?;
                }
            }
            commit_everything(vcs, &template, &env)?;
            Ok(Self { template, env, vcs })
        }

        fn then_committing(
            self,
            seed: impl FnOnce(&Repo) -> Result<(), TestError>,
        ) -> Result<Self, TestError> {
            seed(&self.template)?;
            commit_everything(self.vcs, &self.template, &self.env)?;
            Ok(self)
        }

        /// Packs the objects a copy would otherwise clone one by one.
        fn packed(self) -> Result<Self, TestError> {
            let git_dir = match self.vcs {
                Vcs::Git => ".git",
                Vcs::Jj => ".jj/repo/store/git",
            };
            self.env.git(
                &["--git-dir", git_dir, "repack", "-a", "-d", "-q"],
                self.template.root(),
            )?;
            Ok(self)
        }

        fn fresh_copy(&self) -> Result<(Repo, Hermetic), TestError> {
            let copy = Repo::copy_of(&self.template)?;
            let env = Hermetic::rooted_at(copy.root())?;
            Ok((copy, env))
        }

        fn state(&self) -> Result<RepositoryState, TestError> {
            Ok(RepositoryState::of(self.template.root(), &self.env)?)
        }

        fn into_repository(self) -> (Repo, Hermetic) {
            (self.template, self.env)
        }
    }

    fn commit_everything(
        vcs: Vcs,
        repo: &Repo,
        env: &Hermetic,
    ) -> Result<(), TestError> {
        match vcs {
            Vcs::Git => {
                env.git(&["add", "-A"], repo.root())?;
                env.git(&["commit", "--quiet", "-m", "snapshot"], repo.root())?;
            }
            Vcs::Jj => {
                env.jj(&["commit", "-m", "snapshot"], repo.root())?;
            }
        }
        Ok(())
    }

    fn halt_at(repo: &Repo, at: usize) -> Result<(), TestError> {
        let halting = Mutations::new(Fault::HaltAt(at));
        let ports = Ports::new(repo, &halting);
        match halted_at(|| ports.apply(&InProcessProbe)) {
            Err(Some(halted)) if halted == at => Ok(()),
            other => Err(format!("expected a halt at {at}: {other:?}").into()),
        }
    }

    const FOUR_FILE_MUTATIONS: usize = 15;
    const FIVE_FILE_MUTATIONS: usize = 16;

    fn assert_counted_exactly(
        count: usize,
        template: &Committed,
    ) -> Result<(), TestError> {
        let (halting, _env) = template.fresh_copy()?;
        halt_at(&halting, count - 1)?;
        let (completing, _env) = template.fresh_copy()?;
        let mutations = Mutations::new(Fault::HaltAt(count));
        let ports = Ports::new(&completing, &mutations);

        let outcome = halted_at(|| ports.apply(&InProcessProbe));

        assert!(
            matches!(outcome, Ok(Ok(RekeyReport::Rekeyed { resumed: false }))),
            "halting at mutation {count}: {outcome:?}"
        );
        Ok(())
    }

    #[test]
    fn a_whole_run_makes_exactly_the_counted_mutations() -> Result<(), TestError>
    {
        let four_files = mutations_of_a_whole_run()?;
        let five_files = mutations_of_a_whole_run_over(seed_synced_only)?;

        assert_eq!(four_files, FOUR_FILE_MUTATIONS);
        assert_eq!(five_files, FIVE_FILE_MUTATIONS);
        each_of(2, Vcs::ALL, |vcs| {
            assert_counted_exactly(four_files, &Committed::build(vcs)?)
        })?;
        assert_counted_exactly(
            five_files,
            &Committed::build(Vcs::Git)?.then_committing(seed_synced_only)?,
        )
    }

    fn assert_a_copy_matches_its_template(
        template: &Committed,
    ) -> Result<RepositoryState, TestError> {
        let (copy, env) = template.fresh_copy()?;
        let copied = RepositoryState::of(copy.root(), &env)?;

        assert_eq!(copied, template.state()?);
        Ok(copied)
    }

    #[test]
    fn the_kill_tests_copied_repository_matches_its_template(
    ) -> Result<(), TestError> {
        each_of(2, Vcs::ALL, |vcs| -> Result<(), TestError> {
            assert_a_copy_matches_its_template(
                &Committed::build(vcs)?.packed()?,
            )?;
            Ok(())
        })
    }

    #[test]
    fn the_edit_refusal_tests_copied_repository_matches_its_template(
    ) -> Result<(), TestError> {
        let copied = assert_a_copy_matches_its_template(
            &Committed::build(Vcs::Git)?
                .then_committing(seed_synced_only)?
                .packed()?,
        )?;

        assert_eq!(copied.commits.len(), 2);
        Ok(())
    }

    #[test]
    fn discard_refuses_a_committed_half_run() -> Result<(), TestError> {
        for vcs in [Vcs::Git, Vcs::Jj] {
            let (repo, env) = Committed::build(vcs)?.into_repository();
            halt_at(&repo, 5)?;
            commit_everything(vcs, &repo, &env)?;
            let mutations = Mutations::new(Fault::Never);
            let ports = Ports::new(&repo, &mutations);

            let outcome = ports.rekey(
                &request(RekeyAction::Discard, Forcing::Unforced),
                &InProcessProbe,
                &Recorder::default(),
                None,
            );

            assert!(
                matches!(outcome, Err(NotRekeyed::NotReverted(_))),
                "{vcs:?}: {outcome:?}"
            );
        }
        Ok(())
    }

    fn assert_a_run_killed_at_every_write_resumes(
        vcs: Vcs,
    ) -> Result<(), TestError> {
        let halts = 0..mutations_of_a_whole_run()?;
        let template = Committed::build(vcs)?.packed()?;
        each_of(FOUR_FILE_MUTATIONS, halts, |at| -> Result<(), TestError> {
            let (repo, _env) = template.fresh_copy()?;
            halt_at(&repo, at)?;
            let mutations = Mutations::new(Fault::Never);
            let ports = Ports::new(&repo, &mutations);

            let report = ports.apply(&InProcessProbe);

            assert!(
                matches!(report, Ok(RekeyReport::Rekeyed { .. })),
                "{vcs:?} halted at mutation {at}: {report:?}"
            );
            assert_the_entry_moved(&repo);
            Ok(())
        })
    }

    #[test]
    fn a_run_killed_at_every_write_resumes_over_its_own_writes_in_git(
    ) -> Result<(), TestError> {
        assert_a_run_killed_at_every_write_resumes(Vcs::Git)
    }

    #[test]
    fn a_run_killed_at_every_write_resumes_over_its_own_writes_in_jj(
    ) -> Result<(), TestError> {
        assert_a_run_killed_at_every_write_resumes(Vcs::Jj)
    }

    #[test]
    fn a_resume_refuses_an_edit_since_the_halt_to_a_path_not_yet_written(
    ) -> Result<(), TestError> {
        let halts = 0..mutations_of_a_whole_run_over(seed_synced_only)?;
        let template = Committed::build(Vcs::Git)?
            .then_committing(seed_synced_only)?
            .packed()?;
        let mut checked = 0;
        each_of(FIVE_FILE_MUTATIONS, halts, |at| -> Result<(), TestError> {
            let (repo, _env) = template.fresh_copy()?;
            halt_at(&repo, at)?;
            let unreached = repo.read(SYNCED).is_some()
                && repo.read(SYNCED_ONLY).as_deref() == Some("See PP-760.\n");
            if repo.read(RUN_PLAN).is_none() || !unreached {
                return Ok(());
            }
            repo.write(SYNCED_ONLY, "See PP-760, edited since the halt.\n")?;
            let mutations = Mutations::new(Fault::Never);
            let ports = Ports::new(&repo, &mutations);

            let report = ports.apply(&InProcessProbe);

            assert_eq!(
                report,
                Err(NotRekeyed::DirtyWorkingCopy(vec![SYNCED_ONLY.to_owned()])),
                "halted at mutation {at}"
            );
            checked += 1;
            Ok(())
        })?;
        assert_eq!(checked, 6, "halts leaving the synced-only entry unreached");
        Ok(())
    }

    #[test]
    fn a_resume_after_a_completed_synced_entry_is_not_refused_as_dirty(
    ) -> Result<(), TestError> {
        let last = mutations_of_a_whole_run()? - 1;
        for vcs in [Vcs::Git, Vcs::Jj] {
            let (repo, _env) = Committed::build(vcs)?.into_repository();
            halt_at(&repo, last)?;
            let mutations = Mutations::new(Fault::Never);
            let ports = Ports::new(&repo, &mutations);

            let report = ports.apply(&InProcessProbe);

            assert_eq!(
                report,
                Ok(RekeyReport::Rekeyed { resumed: true }),
                "{vcs:?}"
            );
        }
        Ok(())
    }
}

mod an_unsynced_store_writes_as_the_file_store_does {
    use std::fs;
    use std::os::unix::fs::PermissionsExt as _;
    use std::path::Path;

    use corpus::store::ExclusiveCreate;
    use corpus::AtomicWrite;
    use corpus::FileRemove;
    use corpus::StoreError;
    use corpus_adapters::FileCorpusStore;

    use super::support::unsynced_store::UnsyncedStore;
    use super::TestError;

    trait Store: AtomicWrite + ExclusiveCreate + FileRemove {}
    impl<S: AtomicWrite + ExclusiveCreate + FileRemove> Store for S {}

    fn for_each_store(
        case: impl Fn(&dyn Store, &Path) -> Result<(), TestError>,
    ) -> Result<(), TestError> {
        let synced = tempfile::tempdir()?;
        case(&FileCorpusStore::new(synced.path()), synced.path())?;
        let unsynced = tempfile::tempdir()?;
        case(&UnsyncedStore::new(unsynced.path()), unsynced.path())
    }

    fn mode(path: &Path) -> Result<u32, TestError> {
        Ok(fs::metadata(path)?.permissions().mode() & 0o777)
    }

    #[test]
    fn a_write_replaces_the_whole_file_and_keeps_its_mode(
    ) -> Result<(), TestError> {
        for_each_store(|store, root| {
            let path = root.join("item.md");
            fs::write(&path, "old content that is longer")?;
            fs::set_permissions(&path, fs::Permissions::from_mode(0o640))?;

            store.write(&path, b"new")?;

            assert_eq!(fs::read_to_string(&path)?, "new");
            assert_eq!(mode(&path)?, 0o640);
            Ok(())
        })
    }

    #[test]
    fn a_write_makes_missing_parents_and_a_file_at_the_umask_mode(
    ) -> Result<(), TestError> {
        let fresh = 0o666 & !store::current_umask();
        for_each_store(|store, root| {
            let path = root.join("a/b/item.md");

            store.write(&path, b"new")?;

            assert_eq!(fs::read_to_string(&path)?, "new");
            assert_eq!(mode(&path)?, fresh);
            Ok(())
        })
    }

    #[test]
    fn creating_an_existing_file_is_refused_and_leaves_it_untouched(
    ) -> Result<(), TestError> {
        for_each_store(|store, root| {
            let path = root.join("lock");
            fs::write(&path, "kept")?;

            let refused = store.create_new(&path, b"replacement");

            assert!(
                matches!(refused, Err(StoreError::AlreadyExists { .. })),
                "{refused:?}"
            );
            assert_eq!(fs::read_to_string(&path)?, "kept");
            Ok(())
        })
    }

    #[test]
    fn creating_makes_missing_parents_and_a_file_at_the_umask_mode(
    ) -> Result<(), TestError> {
        let fresh = 0o666 & !store::current_umask();
        for_each_store(|store, root| {
            let path = root.join("a/b/lock");

            store.create_new(&path, b"held")?;

            assert_eq!(fs::read_to_string(&path)?, "held");
            assert_eq!(mode(&path)?, fresh);
            Ok(())
        })
    }

    #[test]
    fn creating_in_a_directory_that_cannot_be_written_is_not_writable(
    ) -> Result<(), TestError> {
        for_each_store(|store, root| {
            let locked = root.join("locked");
            fs::create_dir(&locked)?;
            fs::set_permissions(&locked, fs::Permissions::from_mode(0o555))?;

            let refused = store.create_new(&locked.join("lock"), b"held");
            fs::set_permissions(&locked, fs::Permissions::from_mode(0o755))?;

            assert!(
                matches!(refused, Err(StoreError::NotWritable { .. })),
                "{refused:?}"
            );
            Ok(())
        })
    }

    #[test]
    fn a_write_through_a_symlink_out_of_the_root_is_refused(
    ) -> Result<(), TestError> {
        let outside = tempfile::tempdir()?;
        for_each_store(|store, root| {
            std::os::unix::fs::symlink(outside.path(), root.join("escape"))?;

            let write = store.write(&root.join("escape/item.md"), b"new");
            let create = store.create_new(&root.join("escape/lock"), b"held");

            assert!(
                matches!(write, Err(StoreError::UnsafePath { .. })),
                "{write:?}"
            );
            assert!(
                matches!(create, Err(StoreError::UnsafePath { .. })),
                "{create:?}"
            );
            Ok(())
        })?;
        assert_eq!(fs::read_dir(outside.path())?.count(), 0);
        Ok(())
    }

    #[test]
    fn a_target_that_is_a_symlink_out_of_the_root_is_refused(
    ) -> Result<(), TestError> {
        let outside = tempfile::tempdir()?;
        let escaped = outside.path().join("item.md");
        fs::write(&escaped, "outside")?;
        for_each_store(|store, root| {
            let path = root.join("item.md");
            std::os::unix::fs::symlink(&escaped, &path)?;

            let write = store.write(&path, b"new");
            let create = store.create_new(&path, b"held");

            assert!(
                matches!(write, Err(StoreError::UnsafePath { .. })),
                "{write:?}"
            );
            assert!(
                matches!(create, Err(StoreError::UnsafePath { .. })),
                "{create:?}"
            );
            Ok(())
        })?;
        assert_eq!(fs::read_to_string(&escaped)?, "outside");
        Ok(())
    }

    #[test]
    fn removing_deletes_a_file_and_accepts_an_absent_one(
    ) -> Result<(), TestError> {
        for_each_store(|store, root| {
            let path = root.join("item.md");
            fs::write(&path, "gone")?;

            store.remove(&path)?;
            store.remove(&path)?;

            assert!(!path.exists());
            Ok(())
        })
    }

    #[test]
    fn a_failed_write_leaves_no_temporary_behind() -> Result<(), TestError> {
        for_each_store(|store, root| {
            let path = root.join("lock");
            fs::write(&path, "kept")?;

            let _refused = store.create_new(&path, b"replacement");

            let entries: Vec<_> = fs::read_dir(root)?
                .map(|entry| entry.map(|entry| entry.file_name()))
                .collect::<Result<_, _>>()?;
            assert_eq!(entries, vec![std::ffi::OsString::from("lock")]);
            Ok(())
        })
    }
}
