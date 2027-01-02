//! The identity pass: everything that changes an item's identity settles
//! before the engine plans, so the engine only ever sees the corpus after
//! every retirement has landed.
//!
//! It finishes retirements an earlier run left interrupted, then follows the
//! key changes the run's single remote read revealed.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::path::Path;
use std::path::PathBuf;

use tracker::Ceiling;
use tracker::Completeness;
use tracker::ExternalId;
use work::id_scheme::IdOwnership;
use work::identity::linker_of;
use work::retirement::Retirement;
use work::retirement::RetirementFailure;
use work::retirement::RetirementRecord;
use work::sync::decide_key_change;
use work::sync::IdentityAction;
use work::sync::KeyChange;
use work::sync::PushOrigin;
use work::sync::PushVerdict;
use work::sync::PushedItem;
use work::sync::RewriteNotice;
use work::tracker_key::TrackerKey;

use work::draft_id::DraftId;
use work::promotion::NotPromoted;
use work::promotion::Promotion;
use work::promotion::PromotionMode;
use work::promotion::PromotionStage;
use work::sync::SyncDirection;

use crate::promotion::finish_promotion;
use crate::promotion::promote;
use crate::promotion::promoted_path;
use crate::promotion::PromotionOutcome;
use crate::promotion::PromotionPorts;
use crate::promotion::PromotionRow;
use crate::promotion::RemoteReading;
use crate::promotion_records::PromotionRecords;
use crate::promotion_records::StoredRecord;
use crate::retirement::acquire_retirement_lock;
use crate::retirement::corpus_identities;
use crate::retirement::finish_retirement;
use crate::retirement::retirement_outstanding;
use crate::retirement::FinishFailure;
use crate::retirement::RetirementPorts;
use crate::retirement_records::RetirementRecords;
use crate::sync::adoption_records::AdoptionRecords;
use crate::sync::baseline::Baseline;
use crate::sync::baseline_digester::BaselineDigester;
use crate::sync::baseline_store::BaselineStore;
use crate::sync::fetch;
use crate::sync::fetch::GatheredFacts;
use crate::sync::fetch::IdentityObservation;
use crate::sync::fetch::LocalItem;
use crate::sync::fetch::WorkingCopyStatus;
use crate::sync::run::RunError;
use crate::sync::run::RunMode;
use crate::sync::run::SettledView;
use crate::sync::run::SyncPorts;
use crate::sync::run::SyncRequest;
use work::identity_run::IdentityRunGuard;

pub struct SettlementPorts<'a> {
    pub retirement: &'a RetirementPorts<'a>,
    pub records: &'a dyn RetirementRecords,
    pub promotions: &'a dyn PromotionRecords,
    pub ownership: IdOwnership,
    /// Where recovery directories live, so a failure can name one on disk.
    pub state_dir: &'a Path,
    /// Probes the working copy afresh, so each promotion plans its
    /// retirement over the dirtiness the ones before it left.
    pub probe_status: &'a dyn Fn() -> Box<dyn WorkingCopyStatus>,
    /// Reads a promoted issue, to predict its next sync.
    pub remote: RemoteReading<'a>,
    pub identity_run: &'a IdentityRunGuard,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum IdentityOutcome {
    Applied,
    NotApplied,
    /// The change would have made two items claim one identity.
    Refused(String),
    /// The change was attempted and rolled back.
    Failed(String),
}

/// One item's identity change, keyed by the id the item had when the run
/// started; `settled_id` is the id it has after, which the engine knows it
/// by.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct IdentityRow {
    pub id: String,
    pub settled_id: String,
    pub action: IdentityAction,
    pub detail: String,
    pub outcome: IdentityOutcome,
    /// The tracker's rewrite of the body an interrupted promotion sent, when
    /// this run finished it.
    pub rewrite: Option<Box<RewriteNotice>>,
}

impl IdentityRow {
    /// `action` on the item `id`, now known by `settled_id`, with no rewrite
    /// to report.
    #[must_use]
    pub fn of(
        (id, settled_id): (&str, &str),
        action: IdentityAction,
        detail: String,
        outcome: IdentityOutcome,
    ) -> Self {
        Self {
            id: id.to_owned(),
            settled_id: settled_id.to_owned(),
            action,
            detail,
            outcome,
            rewrite: None,
        }
    }

    /// A refused or failed change, and an issue the tracker cannot find,
    /// each need a person.
    #[must_use]
    pub const fn awaits_human(&self) -> bool {
        matches!(
            self.outcome,
            IdentityOutcome::Refused(_) | IdentityOutcome::Failed(_)
        ) || matches!(self.action, IdentityAction::NotFound)
    }
}

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct IdentityPlan {
    pub key_changes: Vec<KeyChange>,
    pub promotions: Vec<PlannedPromotion>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PlannedPromotion {
    pub draft: DraftId,
    pub path: PathBuf,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ceilings {
    pub max_pulls: Ceiling,
    pub max_pushes: Ceiling,
}

/// Refuses an identity plan whose decided changes exceed a bound: key
/// changes count as pulls, promotions as pushes. Every decided change
/// counts, whether or not it then applies.
///
/// # Errors
///
/// [`RunError::Refused`] when the plan is over a bound.
pub const fn check_ceilings(
    plan: &IdentityPlan,
    limits: &Ceilings,
) -> Result<(), RunError> {
    let pulls = plan.key_changes.len();
    let pushes = plan.promotions.len();
    if limits.max_pulls.exceeds(pulls) || limits.max_pushes.exceeds(pushes) {
        return Err(RunError::Refused {
            pulls,
            pushes,
            max_pulls: limits.max_pulls,
            max_pushes: limits.max_pushes,
            new_local_files: 0,
            new_remote_issues: pushes,
        });
    }
    Ok(())
}

pub struct SettlementReport {
    pub rows: Vec<IdentityRow>,
    /// The run's remote facts, with each applied retirement's fact moved to
    /// the item's new id.
    pub facts: GatheredFacts,
    /// Decided key changes, which the engine's pull budget no longer has.
    pub pulls_used: usize,
    /// Decided promotions, which the engine's push budget no longer has.
    pub pushes_used: usize,
    pub promotions: Vec<PromotionRow>,
    /// Drafts this run set out to promote, which the engine leaves alone.
    pub promoting: BTreeSet<String>,
    pub view: SettledView,
    /// Items whose detected key change was not applied; the engine leaves
    /// them for the next run.
    pub unsettled: BTreeSet<String>,
    /// Old id to new id, for every retirement this run applied.
    pub renamed: BTreeMap<String, String>,
    /// Identity changes that landed, including finished retirements.
    pub applied: usize,
}

fn arrow(old: &str, new: &str) -> String {
    format!("{old}->{new}")
}

fn internal(error: impl std::fmt::Display) -> RunError {
    RunError::Internal(kernel::Error::Failed(error.to_string()))
}

fn incomplete(
    failure: &RetirementFailure,
    retirement: &Retirement<'_>,
    settlement: &SettlementPorts<'_>,
) -> RunError {
    RunError::RetirementIncomplete {
        message: failure.message(
            retirement,
            &settlement.state_dir.join(retirement.recovery_dir()),
        ),
    }
}

/// Finishes a retirement under the held lock and clears its record: landed,
/// or a row explaining why not. A restore that could not complete stops the
/// pass instead, and leaves the record for the next run.
fn finish_locked(
    record: &RetirementRecord,
    settlement: &SettlementPorts<'_>,
    lock: &crate::retirement::RetirementLockGuard,
) -> Result<IdentityOutcome, RunError> {
    let retirement = &record.retirement();
    let outcome =
        match finish_retirement(retirement, settlement.retirement, lock) {
            Ok(()) => IdentityOutcome::Applied,
            Err(FinishFailure::Refused(refusal)) => {
                IdentityOutcome::Refused(refusal.message(retirement))
            }
            Err(FinishFailure::Failed(
                failure @ RetirementFailure::RestoreIncomplete { .. },
            )) => return Err(incomplete(&failure, retirement, settlement)),
            Err(FinishFailure::Failed(failure)) => {
                IdentityOutcome::Failed(failure.message(
                    retirement,
                    &settlement.state_dir.join(retirement.recovery_dir()),
                ))
            }
        };
    settlement.records.remove(record).map_err(internal)?;
    Ok(outcome)
}

/// Finishes every retirement a record says is still in progress, wherever
/// in the corpus it is: reconciliation completes work already started, so
/// it ignores the run's targets and budget.
fn reconcile(
    mode: RunMode,
    settlement: &SettlementPorts<'_>,
) -> Result<Vec<IdentityRow>, RunError> {
    let mut rows = Vec::new();
    for record in settlement.records.outstanding().map_err(internal)? {
        let retirement = record.retirement();
        let row = |outcome| {
            IdentityRow::of(
                (record.old.as_str(), record.new.as_str()),
                IdentityAction::Resumed,
                arrow(record.old.as_str(), record.new.as_str()),
                outcome,
            )
        };
        if mode == RunMode::Preview {
            if retirement_outstanding(&retirement, settlement.retirement)
                .unwrap_or(true)
            {
                rows.push(row(IdentityOutcome::NotApplied));
            }
            continue;
        }
        let lock = acquire_retirement_lock(
            settlement.retirement.lock,
            settlement.identity_run,
        )
        .map_err(internal)?;
        let still_recorded = settlement
            .records
            .outstanding()
            .map_err(internal)?
            .contains(&record);
        if !still_recorded {
            continue;
        }
        if !retirement_outstanding(&retirement, settlement.retirement)
            .unwrap_or(true)
        {
            settlement.records.remove(&record).map_err(internal)?;
            continue;
        }
        rows.push(row(finish_locked(&record, settlement, &lock)?));
    }
    Ok(rows)
}

/// Finishes every retirement an earlier run left interrupted, as a sync
/// does before anything else changes an identity.
///
/// # Errors
///
/// [`RunError::RetirementIncomplete`] when a retirement could not restore
/// the corpus, and [`RunError::Internal`] when the records cannot be read.
pub fn finish_interrupted_retirements(
    settlement: &SettlementPorts<'_>,
) -> Result<Vec<IdentityRow>, RunError> {
    reconcile(RunMode::Apply, settlement)
}

/// Finishes every promotion a record says was retiring its draft when its
/// run stopped. Earlier stages wait for the draft's next promotion, which
/// resumes them.
fn reconcile_promotions(
    mode: RunMode,
    settlement: &SettlementPorts<'_>,
) -> Result<Vec<IdentityRow>, RunError> {
    let mut rows = Vec::new();
    for record in settlement
        .promotions
        .outstanding()
        .map_err(internal)?
        .into_iter()
        .flatten()
    {
        let PromotionStage::Retiring { key, .. } = &record.stage else {
            continue;
        };
        let row = |outcome| {
            IdentityRow::of(
                (record.draft_id.as_str(), key.as_str()),
                IdentityAction::Resumed,
                arrow(record.draft_id.as_str(), key.as_str()),
                outcome,
            )
        };
        if mode == RunMode::Preview {
            rows.push(row(IdentityOutcome::NotApplied));
            continue;
        }
        let lock = acquire_retirement_lock(
            settlement.retirement.lock,
            settlement.identity_run,
        )
        .map_err(internal)?;
        let StoredRecord::Present(current) =
            settlement.promotions.read(&record.draft_id)
        else {
            continue;
        };
        if *current != record {
            continue;
        }
        let retirement = Retirement::onto(record.draft_id.as_str(), key);
        let mut rewrite = None;
        let outcome = match finish_promotion(
            &record,
            PushVerdict::unread(PushOrigin::Pushed),
            &settlement.remote,
            settlement.retirement,
            settlement.promotions,
            &lock,
        ) {
            Ok(finished) => {
                let id = ExternalId::from(key);
                rewrite = promoted_path(&id, settlement.retirement)
                    .and_then(|path| {
                        finished.verdict.into_notice(PushedItem {
                            path: &path,
                            external_id: &id,
                        })
                    })
                    .map(Box::new);
                IdentityOutcome::Applied
            }
            Err(NotPromoted::RetirementFailed(
                failure @ RetirementFailure::RestoreIncomplete { .. },
            )) => return Err(incomplete(&failure, &retirement, settlement)),
            Err(NotPromoted::Refused(refusal)) => {
                IdentityOutcome::Refused(refusal.message(&retirement))
            }
            Err(NotPromoted::RetirementFailed(failure)) => {
                IdentityOutcome::Failed(failure.message(
                    &retirement,
                    &settlement.state_dir.join(retirement.recovery_dir()),
                ))
            }
            Err(other) => IdentityOutcome::Failed(other.keyword().to_owned()),
        };
        rows.push(IdentityRow {
            rewrite,
            ..row(outcome)
        });
    }
    Ok(rows)
}

/// The key of every promotion record that has one and whose draft still
/// exists: its draft's promotion will resume onto it, so it is tracked.
fn keys_held_by_promotions(
    request: &SyncRequest<'_>,
    settlement: &SettlementPorts<'_>,
) -> Result<Vec<ExternalId>, RunError> {
    let draft_exists = |draft: &DraftId| {
        request
            .corpus
            .iter()
            .any(|item| item.id.eq_ignore_ascii_case(draft.as_str()))
    };
    Ok(settlement
        .promotions
        .outstanding()
        .map_err(internal)?
        .into_iter()
        .flatten()
        .filter(|record| draft_exists(&record.draft_id))
        .filter_map(|record| record.stage.key().map(ExternalId::from))
        .collect())
}

fn not_found_row(item: &str, key: &ExternalId) -> IdentityRow {
    IdentityRow::of(
        (item, item),
        IdentityAction::NotFound,
        key.to_string(),
        IdentityOutcome::NotApplied,
    )
}

/// Reads the remote once over the run's items and decides, without
/// applying, every key change it revealed.
fn detect_identity_changes(
    request: &SyncRequest<'_>,
    ports: &SyncPorts<'_>,
    settlement: &SettlementPorts<'_>,
) -> Result<(IdentityPlan, Vec<IdentityRow>, GatheredFacts), RunError> {
    let (baseline, _) = settlement
        .retirement
        .baseline
        .map_or_else(
            || Ok((Baseline::read(None).0, Vec::new())),
            BaselineStore::load,
        )
        .map_err(|error| RunError::Internal(error.into()))?;
    let facts = fetch::gather(
        request.reconciled(),
        &baseline,
        ports.tracker,
        ports.status,
        request.strategy,
        &BaselineDigester::new(ports.tracker, ports.parser),
    );
    if facts.keyed_read == Completeness::CapHit {
        return Err(RunError::KeyedReadCapped);
    }
    let mut plan = IdentityPlan::default();
    let mut not_found = Vec::new();
    for (item, observation) in &facts.identity {
        match observation {
            IdentityObservation::Moved { old, new } => plan
                .key_changes
                .push(decide_key_change(settlement.ownership, item, old, new)),
            IdentityObservation::NotFound { key } => {
                not_found.push(not_found_row(item, key));
            }
        }
    }
    plan.promotions = drafts_to_promote(request, settlement);
    Ok((plan, not_found, facts))
}

/// The drafts a run promotes, in id order: under a tracker-owned pattern,
/// on a run that may push, unless promotion is turned off.
fn drafts_to_promote(
    request: &SyncRequest<'_>,
    settlement: &SettlementPorts<'_>,
) -> Vec<PlannedPromotion> {
    let promotes = settlement.ownership == IdOwnership::Tracker
        && request.direction != SyncDirection::PullOnly
        && request.promote;
    if !promotes {
        return Vec::new();
    }
    let mut drafts: Vec<PlannedPromotion> = request
        .reconciled()
        .iter()
        .filter_map(|item| {
            DraftId::parse(&item.id).map(|draft| PlannedPromotion {
                draft,
                path: item.path.clone(),
            })
        })
        .collect();
    drafts.sort_by(|left, right| left.draft.as_str().cmp(right.draft.as_str()));
    drafts
}

/// Promotes one draft over a working copy probed afresh. A retirement that
/// could not restore the corpus stops the pass, as it does for a key
/// change.
fn promote_draft(
    planned: &PlannedPromotion,
    ports: &SyncPorts<'_>,
    settlement: &SettlementPorts<'_>,
) -> Result<PromotionRow, RunError> {
    let status = (settlement.probe_status)();
    let retirement = RetirementPorts {
        status: status.as_ref(),
        ..*settlement.retirement
    };
    let promotion_ports = PromotionPorts {
        tracker: ports.tracker,
        parser: ports.parser,
        retirement: &retirement,
        records: settlement.promotions,
    };
    let attempt = promote(
        &planned.draft,
        &PromotionMode::Standard,
        &promotion_ports,
        settlement.identity_run,
    );
    if let Err(NotPromoted::RetirementFailed(
        failure @ RetirementFailure::RestoreIncomplete { .. },
    )) = &attempt.result
    {
        if let StoredRecord::Present(record) =
            settlement.promotions.read(&planned.draft)
        {
            if let Some(key) = record.stage.key() {
                return Err(incomplete(
                    failure,
                    &Retirement::onto(planned.draft.as_str(), key),
                    settlement,
                ));
            }
        }
    }
    Ok(PromotionRow::of(
        &planned.draft,
        planned.path.clone(),
        attempt,
        &promotion_ports,
        settlement.state_dir,
    ))
}

fn key_change_row(change: &KeyChange, outcome: IdentityOutcome) -> IdentityRow {
    let settled_id = match (&outcome, change) {
        (IdentityOutcome::Applied, KeyChange::RetireKey { new, .. }) => {
            new.to_string()
        }
        _ => change.item().to_owned(),
    };
    IdentityRow::of(
        (change.item(), &settled_id),
        IdentityAction::KeyChanged,
        arrow(change.old().as_str(), change.new_key().as_str()),
        outcome,
    )
}

fn follow_external_id(
    item: &str,
    old: &ExternalId,
    new: &ExternalId,
    request: &SyncRequest<'_>,
    ports: &SyncPorts<'_>,
    settlement: &SettlementPorts<'_>,
) -> Result<IdentityOutcome, RunError> {
    let Some(local) = request.corpus.iter().find(|local| local.id == item)
    else {
        return Ok(IdentityOutcome::Failed(format!(
            "cannot follow {old} to {new}: {item} is no longer in the corpus"
        )));
    };
    let _lock = acquire_retirement_lock(
        settlement.retirement.lock,
        settlement.identity_run,
    )
    .map_err(internal)?;
    let identities = corpus_identities(settlement.retirement)
        .map_err(|failure| internal(format!("{failure:?}")))?;
    let others: Vec<_> = identities
        .into_iter()
        .filter(|identity| identity.id != item)
        .collect();
    if let Some(linker) = linker_of(new.as_str(), &others) {
        return Ok(IdentityOutcome::Refused(format!(
            "cannot follow {old} to {new} for {item}: {} ({}) is already \
             linked to {new}",
            linker.id,
            linker.path.display()
        )));
    }
    Ok(match ports.author.link_external_id(&local.path, new) {
        Ok(()) => IdentityOutcome::Applied,
        Err(error) => IdentityOutcome::Failed(format!(
            "cannot follow {old} to {new} for {item}: {error}"
        )),
    })
}

fn retire_key(
    item: &str,
    new: &TrackerKey,
    settlement: &SettlementPorts<'_>,
) -> Result<IdentityOutcome, RunError> {
    let retirement = Retirement::onto(item, new);
    let lock = acquire_retirement_lock(
        settlement.retirement.lock,
        settlement.identity_run,
    )
    .map_err(internal)?;
    let record = RetirementRecord::of(&retirement).map_err(internal)?;
    settlement.records.save(&record).map_err(internal)?;
    finish_locked(&record, settlement, &lock)
}

fn apply_key_change(
    change: &KeyChange,
    request: &SyncRequest<'_>,
    ports: &SyncPorts<'_>,
    settlement: &SettlementPorts<'_>,
) -> Result<IdentityOutcome, RunError> {
    let outcome = match change {
        KeyChange::FollowExternalId { item, old, new } => {
            follow_external_id(item, old, new, request, ports, settlement)
        }
        KeyChange::RetireKey { item, new, .. } => {
            retire_key(item, new, settlement)
        }
    }?;
    if outcome == IdentityOutcome::Applied {
        carry_adoption_record(change, request, ports);
    }
    Ok(outcome)
}

/// Keeps an unconfirmed link's adoption record with its item through a key
/// change. Best-effort: a record left under the old key or id no longer
/// vouches for the link, which then counts as confirmed, the safe side.
fn carry_adoption_record(
    change: &KeyChange,
    request: &SyncRequest<'_>,
    ports: &SyncPorts<'_>,
) {
    let records = AdoptionRecords::new(
        request.integrations_root,
        request.integration,
        ports.files.tracking,
    );
    let store = ports.files.integration_state;
    let _ = match change {
        KeyChange::FollowExternalId { item, old, new } => {
            records.follow(store, item, old, new)
        }
        KeyChange::RetireKey { item, old, new } => records.rename(
            store,
            item,
            new.as_str(),
            (old, &ExternalId::from(new)),
        ),
    };
}

/// Moves each applied retirement's fact to the item's new id and drops the
/// identity observations the pass has now dealt with.
fn rekeyed(
    mut facts: GatheredFacts,
    renamed: &BTreeMap<String, String>,
) -> GatheredFacts {
    for (old, new) in renamed {
        if let Some(fact) = facts.per_id.remove(old) {
            facts.per_id.insert(new.clone(), fact);
        }
    }
    facts.identity.clear();
    facts
}

/// Finishes every retirement and every retiring promotion an earlier run
/// left interrupted, before a sync reads the remote. Under preview nothing
/// is finished.
///
/// # Errors
///
/// [`RunError::RetirementIncomplete`] when a retirement could not restore
/// the corpus, and [`RunError::Internal`] when the records cannot be read.
pub fn resume_interrupted(
    mode: RunMode,
    settlement: &SettlementPorts<'_>,
) -> Result<Vec<IdentityRow>, RunError> {
    let mut rows = reconcile(mode, settlement)?;
    rows.extend(reconcile_promotions(mode, settlement)?);
    Ok(rows)
}

/// A pass that stopped, and how many identity changes had landed before it:
/// each is complete in itself, so they stand.
#[derive(Debug)]
pub struct SettlementFailure {
    pub error: RunError,
    pub applied: usize,
    /// Every identity row the pass reported before it stopped.
    pub rows: Vec<IdentityRow>,
    pub promotions: Vec<PromotionRow>,
}

const fn promoted_key(row: &PromotionRow) -> Option<&ExternalId> {
    match &row.outcome {
        PromotionOutcome::Promoted(
            Promotion::Completed(key, _) | Promotion::AlreadyDone(key),
        ) => Some(key),
        PromotionOutcome::Previewed | PromotionOutcome::NotPromoted { .. } => {
            None
        }
    }
}

/// How many of `rows` and `promotions` changed an item's identity.
#[must_use]
pub fn landed(rows: &[IdentityRow], promotions: &[PromotionRow]) -> usize {
    rows.iter()
        .filter(|row| row.outcome == IdentityOutcome::Applied)
        .count()
        + promotions.iter().filter_map(promoted_key).count()
}

/// Settles every identity change before the engine plans, following the
/// key changes the run's one remote read revealed.
///
/// `resumed` are the rows [`resume_interrupted`] reported; `request` must
/// describe the corpus as that resumption left it.
///
/// Every change is decided, and every ceiling checked, before any is
/// applied. Under preview nothing is applied.
///
/// # Errors
///
/// [`RunError::Refused`] when the decided changes exceed the pull bound,
/// [`RunError::RetirementIncomplete`] when a retirement could not restore
/// the corpus, [`RunError::KeyedReadCapped`] when the remote read hit its
/// page cap, and [`RunError::Internal`] when the records, the baseline or
/// the corpus cannot be read.
pub fn settle_identities(
    request: &SyncRequest<'_>,
    ports: &SyncPorts<'_>,
    settlement: &SettlementPorts<'_>,
    resumed: Vec<IdentityRow>,
) -> Result<SettlementReport, SettlementFailure> {
    let mut rows = resumed;
    let stopped = |rows: &[IdentityRow], promotions: &[PromotionRow]| {
        let applied = landed(rows, promotions);
        let rows = rows.to_vec();
        let promotions = promotions.to_vec();
        move |error| SettlementFailure {
            error,
            applied,
            rows,
            promotions,
        }
    };
    let promotion_keys = keys_held_by_promotions(request, settlement)
        .map_err(stopped(&rows, &[]))?;
    let (plan, not_found, facts) =
        detect_identity_changes(request, ports, settlement)
            .map_err(stopped(&rows, &[]))?;
    check_ceilings(
        &plan,
        &Ceilings {
            max_pulls: request.max_pulls,
            max_pushes: request.max_pushes,
        },
    )
    .map_err(stopped(&rows, &[]))?;

    let mut renamed = BTreeMap::new();
    let mut unsettled = BTreeSet::new();
    for change in &plan.key_changes {
        let outcome = if request.mode == RunMode::Preview {
            IdentityOutcome::NotApplied
        } else {
            apply_key_change(change, request, ports, settlement)
                .map_err(stopped(&rows, &[]))?
        };
        match (&outcome, change) {
            (
                IdentityOutcome::Applied,
                KeyChange::RetireKey { item, new, .. },
            ) => {
                renamed.insert(item.clone(), new.to_string());
            }
            (IdentityOutcome::Applied, KeyChange::FollowExternalId { .. }) => {}
            _ => {
                unsettled.insert(change.item().to_owned());
            }
        }
        rows.push(key_change_row(change, outcome));
    }
    rows.extend(not_found);

    let mut promotions = Vec::new();
    for planned in &plan.promotions {
        let row = if request.mode == RunMode::Preview {
            PromotionRow::previewed(&planned.draft, planned.path.clone())
        } else {
            promote_draft(planned, ports, settlement)
                .map_err(stopped(&rows, &promotions))?
        };
        promotions.push(row);
    }

    let promoted_keys: Vec<ExternalId> = promotions
        .iter()
        .filter_map(promoted_key)
        .cloned()
        .collect();
    let applied = landed(&rows, &promotions);
    let view = SettledView::following(
        plan.key_changes
            .iter()
            .map(KeyChange::new_key)
            .chain(promotion_keys),
    )
    .promoting(promoted_keys);
    Ok(SettlementReport {
        rows,
        facts: rekeyed(facts, &renamed),
        pulls_used: plan.key_changes.len(),
        pushes_used: plan.promotions.len(),
        promoting: plan
            .promotions
            .iter()
            .map(|planned| planned.draft.as_str().to_owned())
            .collect(),
        promotions,
        view,
        unsettled,
        renamed,
        applied,
    })
}

/// The ids the engine may plan: re-discovered items the pass has a fact for,
/// and whose identity it settled. The rest are counted as deferred.
#[must_use]
pub fn plannable<'a>(
    items: impl IntoIterator<Item = &'a LocalItem>,
    report: &SettlementReport,
) -> (Vec<LocalItem>, usize) {
    let mut plannable = Vec::new();
    let mut deferred = 0;
    for item in items {
        if report.unsettled.contains(&item.id)
            || report.promoting.contains(&item.id)
            || report.view.promoted(&item.id)
        {
            continue;
        }
        if report.facts.per_id.contains_key(&item.id) {
            plannable.push(item.clone());
        } else {
            deferred += 1;
        }
    }
    (plannable, deferred)
}

#[cfg(test)]
mod tests {
    use tracker::Ceiling;
    use tracker::ExternalId;
    use work::sync::KeyChange;

    use super::check_ceilings;
    use super::Ceilings;
    use super::IdentityPlan;
    use crate::sync::run::RunError;

    fn changes(count: usize) -> IdentityPlan {
        IdentityPlan {
            key_changes: (0..count)
                .map(|index| KeyChange::FollowExternalId {
                    item: format!("{index:04}"),
                    old: ExternalId::new(format!("PP-{index}")),
                    new: ExternalId::new(format!("ENG-{index}")),
                })
                .collect(),
            promotions: Vec::new(),
        }
    }

    #[test]
    fn check_ceilings_counts_decided_actions() {
        let cases = [
            (0, Ceiling::Bounded(0), true),
            (1, Ceiling::Bounded(0), false),
            (2, Ceiling::Bounded(2), true),
            (3, Ceiling::Bounded(2), false),
            (100, Ceiling::Unlimited, true),
        ];
        for (count, max_pulls, allowed) in cases {
            let checked = check_ceilings(
                &changes(count),
                &Ceilings {
                    max_pulls,
                    max_pushes: Ceiling::Bounded(0),
                },
            );

            assert_eq!(checked.is_ok(), allowed, "{count} over {max_pulls}");
            if let Err(RunError::Refused { pulls, pushes, .. }) = checked {
                assert_eq!((pulls, pushes), (count, 0));
            }
        }
    }
}
