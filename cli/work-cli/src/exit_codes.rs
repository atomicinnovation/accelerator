//! The whole binary's exit-code taxonomy, in one place — the single
//! authoritative source for what each code means. Each subcommand's `--help`
//! cross-references this table rather than restating it, so the two
//! runtime-discoverable surfaces cannot drift.
//!
//! The codes fall into three bands emitted from three distinct sources:
//!
//! Process and selection codes (`0`–`6`), emitted directly by the binary:
//!
//! - `0` `CLEAN` — success.
//! - `1` `ERROR` — an internal error.
//! - `2` `USAGE` — a usage error (bad arguments, mutually-exclusive flags).
//! - `3` `RESOLVE_NOT_FOUND` — an identifier resolved to no work item.
//! - `4` `UNRESOLVED` — the run stopped pending a human: items await one
//!   (unresolved conflicts, skipped-dirty pulls, remote-absent or
//!   indeterminate items), or a pre-flight refusal wrote nothing.
//! - `5` `REFUSED_BULK_OVERWRITE` — a run refused because it would exceed
//!   `--max-pulls`/`--max-pushes`; zero writes occurred.
//! - `6` `RESOLVE_OUTSIDE_WORKDIR` — a path target names a file that exists but
//!   lies outside the managed work directory.
//! - `7` `KEYED_READ_CAPPED` — the bulk keyed reconcile read hit its
//!   `<tracker>.pull.max_pages` cap, so the un-read items' remote state is
//!   unknown. The run aborted before any write, all-or-nothing across both
//!   directions (the read feeds pull *and* push planning, so `--push-only` does
//!   not bypass it). Distinct from `4` `UNRESOLVED`: nothing was reconciled and
//!   nothing awaits a human — raise the cap (or its `keyed_read` override, or
//!   `unlimited`) and re-run.
//! - `8` `REFUSED_UNBOUNDED` — `<tracker>.pull.max_items: unlimited` combines
//!   with a broadened scope (`all_*`, or a non-empty `additional_*`), so the
//!   discovered set could mass-create without a write bound. Refused fail-safe
//!   before any read; the operator re-runs with `--allow-unbounded` to
//!   acknowledge the blast radius, or sets a finite `max_items`. The work skill
//!   drives that confirmation.
//!
//! Tracker-error codes (`70`/`71`/`75`), three of the four [`TrackerError`]
//! classes [`for_tracker_error`] maps; the fourth, `Unconfigured`, maps to `74`
//! below. This distinction is safety-critical — the work skills branch on it:
//!
//! - `70` `RETRYABLE` — nothing for the item had landed, locally or
//!   remotely, so a re-run cannot double-apply: a tracker call that failed
//!   before any remote mutation (argument/validation/auth/connect, a read that
//!   failed, a discovery search that failed transiently), or a local read,
//!   lock, recovery copy or write the store refused for permission. **Safe to
//!   retry**: a re-run succeeds once the cause on stderr is fixed, and a
//!   transient cause (an unreachable tracker, a file changed mid-run) needs no
//!   fix. A tracker read that fails degrades to presence-only and reports
//!   `70`; a tracker read never emits `71`.
//! - `71` `TERMINAL` — the failure is *at or after* something for the item
//!   may have landed — a tracker mutation, an item-file write or a
//!   pending-push marker write — or is a pending-push refusal, where an
//!   earlier attempt may have created an issue. **Never auto-retried.** The
//!   hazard differs by path: a remote `create` is non-idempotent, so a repeat
//!   would *double-apply* (a second issue) — a remote issue may already
//!   exist; a whole-item `update` is idempotent, so there the hazard is
//!   response *uncertainty*, not double-apply. Either way the operator
//!   reconciles by hand.
//! - `75` `REJECTED` — provably unapplied; the request itself must change. It
//!   was refused before sending (a body that cannot be converted, a path that
//!   cannot be composed, a work file whose content is wrong — not UTF-8, or
//!   frontmatter malformed or unparseable — a store refusal a retry would
//!   repeat — an unsafe path, an existing file, invalid content — or a
//!   pending-push order the run would not carry out), so a retry would fail
//!   identically. **Never auto-retried.** Distinct from `71`: nothing for the
//!   item landed.
//!
//! Where one run yields several outcomes, the exit code takes the highest in
//! the precedence `71 > 1 > 4 > 75 > 74 > 70`.
//!
//! Tracker selection/configuration codes (`72`–`74`), a failure to *select or
//! configure* a tracker, or a configured root a run refuses to write under.
//! `72`/`73` and the credential branch of `74` come from `SelectionError`;
//! `74` is also emitted pre-flight when a run's discovery scope names no valid
//! target (`RunError::DiscoveryUnconfigured`), for a configured work,
//! integrations or state root the run refuses, and for a
//! [`TrackerError::Unconfigured`] — a tracker call refused on configuration
//! before anything was sent:
//!
//! - `72` `NOT_AVAILABLE` — the configured tracker is recognised but has no
//!   client wired yet (`trello`/`github-issues`).
//! - `73` `UNRECOGNISED` — `work.integration` is unset or names a tracker
//!   outside `{linear, jira, shortcut, trello, github-issues}`. Fail closed.
//! - `74` `UNCONFIGURED` — the tracker is wired but a run cannot proceed on its
//!   configuration: its credentials are missing or refused, Shortcut has no
//!   committed `catalogue.json` (run `/accelerator:init-shortcut`), or a
//!   non-push-only run's discovery scope names no valid target (an unset or
//!   unresolvable key, or a configured `additional_*`/`all_*` entity the
//!   credential cannot see), or a configured work, integrations or state root it refuses: a
//!   symlink out of the repository, an outside root not set in an untracked
//!   `config.local.md`, or overlapping roots. A run-level refusal is
//!   pre-flight, before the apply/push phase, so **no write was made**. A
//!   broadened scope is confirmed against a live entity-enumeration read, so
//!   a read may have gone out, but nothing was mutated — so save locally and
//!   fix the config; never reconcile against a create that never happened. A
//!   sync report whose worst outcome is a
//!   per-item `unconfigured` failure also exits `74`: that item sent nothing,
//!   but other items in the same run may already have applied.
//!
//! `work create --push` outcomes once an issue exists, each printed as its
//! keyword and key:
//!
//! - `created-unwritten` (`71`) — no local item carries the new issue; under
//!   a numeric pattern no file exists, so the path line is empty. The next
//!   sync links it.
//! - `created-blocked` (`4`) — a local item already claims the new key; a
//!   person resolves the collision, then promotes the draft.
//! - `retirement-incomplete` (`71`) — retiring the draft onto the key could
//!   not restore every path it wrote.
//!
//! A `work create --push` that finds an earlier create of the same content
//! still pending sends nothing and exits `4` (`E_PUSH_PENDING`,
//! `E_DRAFT_EXISTS`).
//!
//! `work create-batch` reports each entry with a `create --push` keyword, or
//! with `declined` (`0`, created without a push) or `pending` (`4`, an
//! earlier create of the same content awaits promotion), and exits with the
//! entry code that ranks highest in the precedence above; `0` when every
//! entry's is. A refused manifest or a parent cycle exits `2` before
//! anything is written.
//!
//! `work sync` and `work promote` report a draft left unpromoted as
//! `not-promoted` with a reason keyword, each folded into the precedence
//! above, with `1` ranked just below `71`:
//!
//! - `tracker-unreachable` — `70`.
//! - `remote-may-exist`, `read-back-failed`, `retirement-failed`,
//!   `retirement-incomplete` — `71`: an issue may exist, or does, and no item
//!   carries it.
//! - `rejected` — `75`.
//! - `possible-duplicate`, `id-taken`, `key-linked`, `target-exists`,
//!   `id-not-one-path-component`, `id-outside-alphabet`,
//!   `adopted-issue-missing`,
//!   `adopt-conflicts-with-recorded-key` — `4`.
//! - `item-not-found` — `4`, or `71` once an issue exists for the vanished
//!   draft.
//! - `record-unwritable` — `71` once an issue exists, otherwise `1`.
//!
//! Four reasons exit differently from `work create --push`, whose job is to
//! save the user's intent rather than to reconcile: an unreachable tracker is
//! `0` there (`local-save`, the draft is saved), an earlier unconfirmed
//! create is `71` there (`loud-terminal`), an unwritable first record is
//! `0` there (`local-save`), and a refused state root is `0` there
//! (`local-save`, with a `warning: -: configure failed:` line naming it).
//!
//! `work rekey` prints `Error: <code>: <what>. <remedy>.` for every refusal.
//! Nothing remote is mutated, so a local failure is `4`, never `70`/`71`:
//!
//! - `4` — `E_REKEY_IN_PROGRESS`, `E_REKEY_PLAN_UNREADABLE`,
//!   `E_REKEY_NOT_REVERTED`, `E_REKEY_PARTLY_APPLIED`,
//!   `E_REKEY_SYNC_UNFINISHED`, `E_REKEY_PENDING_PUSH`,
//!   `E_REKEY_ID_COLLISION`, `E_REKEY_UNCLASSIFIABLE_ID`,
//!   `E_REKEY_NUMBER_SPACE_EXHAUSTED`, `E_REKEY_TARGET_EXISTS`,
//!   `E_REKEY_PREVIEW_STALE`, `E_REKEY_DIRTY_WORKING_COPY`,
//!   `E_REKEY_WORKING_COPY_UNPROBEABLE`, `E_REKEY_ENTRY_REFUSED`,
//!   `E_REKEY_ENTRY_ROLLED_BACK`, `E_REKEY_RESTORE_INCOMPLETE`. The three
//!   `ENTRY`/`RESTORE` codes stop a run mid-way: earlier entries stay
//!   re-keyed and the run plan stays in progress. Every other code wrote
//!   nothing. `--preview` refuses as an apply would, except that it warns
//!   of uncommitted changes rather than refusing over them, and refuses
//!   with `E_REKEY_IN_PROGRESS` while a run is in progress.
//! - `1` — `E_REKEY_STATE_UNWRITABLE` (the run plan cannot be saved or
//!   removed), `E_REKEY_IDENTITY_RUN_LOCK_FAILED` (the identity-run lock
//!   cannot be taken), `E_REKEY_CORPUS_INACCESSIBLE` (a corpus path cannot
//!   be read or written), `E_IDENTITY_RUN_BUSY` and `E_DRAFT_ID_EXHAUSTED`.
//! - `70` — `E_REKEY_TRACKER_UNREACHABLE`: under
//!   `work.id_pattern: "{tracker}"`, a read refreshing synced items' keys
//!   failed, and nothing was written or recorded.
//! - `72`-`74` — under `{tracker}`, the tracker cannot be selected or
//!   configured, as for `work promote`. Finishing a run, applying a
//!   preview and discarding never select one.
//!
//! `work checklists --section` exits `1`, changing nothing, with
//! `E_SECTION_NOT_FOUND` for a reference that no section has, listing those the
//! item has, or `E_SECTION_AMBIGUOUS` for one that fits several, listing the
//! full reference and the line of each. An item without a check box is no
//! refusal: the listing is `[]`.
//!
//! `work update --checklists` prints `Error: <code>: <what>. <remedy>` for the
//! refusals below, changing nothing but where the last three say otherwise.
//! The first item at fault is reported, in the order that the request names
//! them.
//! A file that cannot be read, locked or, for a tick, written, broken
//! frontmatter and a bad field change exit `1` with a plain message and no
//! code, as they do without `--checklists`:
//!
//! - `2` — `E_CHECKLIST_REQUEST`: the request file is missing, is not JSON,
//!   names no item, or has an unknown key, a repeated one or a malformed
//!   entry, as one whose `section` is `null`.
//! - `1` — `E_FOLLOW_UP_NOT_FOUND` (the work item to move to is not a file, or
//!   has no frontmatter), `E_FOLLOW_UP_IS_SOURCE`, `E_ITEM_IS_LINK` (either
//!   work item is named by a symbolic link to it, which a write would
//!   replace), `E_SECTION_NOT_FOUND` and `E_SECTION_AMBIGUOUS` (as above, in
//!   either work item), `E_CHECKLIST_ITEM_NOT_FOUND` (the section has no such
//!   number or text) and `E_CHECKLIST_ITEM_AMBIGUOUS` (several texts of the
//!   section hold the part, listed beneath with their numbers).
//! - `4` — `E_CHECKLIST_ITEM_CHANGED`: an item named by its listed entry has
//!   another box now, its text is gone from the section, or several items have
//!   its text and none its number, so a person looks again.
//! - `1` — `E_CHECKLIST_ITEM_CONFLICT` (one item named for more than one of
//!   tick, untick and move) and `E_CHECKLIST_ITEM_NO_BOX`.
//! - `4` — `E_CHECKLIST_ITEM_DUPLICATE`: the target section already holds the
//!   text of an item to move, as an interrupted move leaves it, or two of
//!   those to move have the same one.
//! - `1` — `E_CHECKLIST_ITEM_MISPLACED` (the changed text would not read back
//!   as the expected headings and items) and `E_MOVE_UNDONE` (a write failed,
//!   and both work items are as they were).
//! - `4` — `E_SOURCE_CHANGED`: a program that takes no lock changed or removed
//!   the source during the move. It is left so, and the follow-up is as it
//!   was.
//! - `4` — `E_FOLLOW_UP_CHANGED`: such a program changed or removed the
//!   follow-up. It is left so, perhaps with a copy, and the move did not
//!   change the source.
//! - `4` — `E_MOVE_RESTORE_INCOMPLETE`: a write failed and a work item could
//!   not be put back. The message names each one left changed and what it
//!   holds; the move itself never leaves a checklist item in neither.
//! - `4` — `E_MOVE_SAVED_OVER`: such a program saved over a finished move, so
//!   that the follow-up lacks moved items, whose lines are printed, or the
//!   source holds them again. Both are left so.
//!
//! Every command that reads the ID scheme (`create`, `create-batch`,
//! `id next`, `id check`, `resolve`, `list`, `promote`, `rekey` and `sync`)
//! reports its config refusals at start, each exiting `1` and naming the
//! setting and value: `E_WORK_ID_PATTERN_INVALID`, `E_WORK_KEY_INVALID` and
//! `E_WORK_KEY_REQUIRED`. `list` reads the scheme without requiring a key, so
//! it never gives `E_WORK_KEY_REQUIRED`, and `id canonicalise` maps them to
//! its own `E_PATTERN*` codes. Commands that never read the scheme (`show`,
//! `checklists`, `diff`, `update`, `template-hints`, `link-external-id`) do
//! not refuse.
//!
//! `work sync`, `work promote`, `work create`, `work create-batch`,
//! `work id next`, `work id check` and `work update --push` hold the
//! identity-run lock for their whole run, and before reading or writing
//! anything refuse with `E_REKEY_IN_PROGRESS` (`4`) while a re-key is in
//! progress, `E_REKEY_PLAN_UNREADABLE` (`4`) while its plan cannot be read,
//! and `E_IDENTITY_RUN_BUSY` (`1`) when another identity command still holds
//! the lock after a 60 s wait. `work create --push` refuses too, writing
//! nothing: a deliberate exception to its save-intent contract, as plain
//! `work create` refuses.
//!
//! `create`, `create-batch`, `id next`, `id check`, `resolve` and `promote`
//! refuse with `E_REKEY_REQUIRED` (`4`), writing nothing, while
//! any item's `id` is not in the configured pattern's exact shape, under any
//! key, or under `{tracker}` is neither a draft nor its issue's key; the
//! refusal counts such items, names one, and points to `/rekey-work-items`
//! after any fix by hand an item re-key cannot read needs. They refuse
//! with `E_WORK_ITEM_MALFORMED` (`4`) too, listing with its own fix every
//! work-item file whose filename does not start with its `id` and a slug,
//! that names an ID in `aliases` or `external_id` with no `id`, that is
//! named only by an ID, or that is not UTF-8. `sync`, `rekey`
//! and `id canonicalise` do not refuse, since only they clear what keeps a
//! re-key from running or read no corpus. `list` prints either refusal as a
//! warning and lists the corpus, so a user can see what to fix.
//!
//! `work create --id` refuses an ID it cannot write under, after the
//! identity-run, config and corpus refusals above, writing nothing and
//! sending no tracker request: `E_ID_WITH_PROJECT`, `E_ID_TRACKER_OWNED`,
//! `E_ID_DRAFT_RESERVED`, `E_ID_PATTERN_MISMATCH` and `E_ID_TAKEN`, in that
//! order. Under `--push`, the pending-push refusals (`E_PUSH_PENDING`,
//! `E_PUSH_MARKER_UNREADABLE`, `E_PUSH_FINGERPRINT_MISMATCH`,
//! `E_PUSH_ALREADY_WRITTEN`) come between `E_ID_PATTERN_MISMATCH` and
//! `E_ID_TAKEN`. `E_ID_TAKEN` exits `4`, as every other collision does; the
//! others exit `1`, as `work create`'s other argument refusals
//! (`E_PATTERN_*`, `E_WORK_*`) do. So a caller tells a bad ID from a taken
//! one by its exit code, and a taken ID from the other exit-`4` refusals
//! above by its `E_ID_TAKEN` code. `work id check` gives the same refusals
//! with the same exit codes, except `E_ID_WITH_PROJECT`, since it takes no
//! `--project`, and like `work create` takes the identity-run lock before
//! reading the scheme.

use tracker::TrackerError;
use work::requested_id::RequestedIdRefusal;

pub const CLEAN: u8 = 0;
pub const ERROR: u8 = 1;
pub const USAGE: u8 = 2;
pub const RESOLVE_NOT_FOUND: u8 = 3;
pub const UNRESOLVED: u8 = 4;
pub const REFUSED_BULK_OVERWRITE: u8 = 5;
pub const RESOLVE_OUTSIDE_WORKDIR: u8 = 6;
pub const KEYED_READ_CAPPED: u8 = 7;
pub const REFUSED_UNBOUNDED: u8 = 8;

pub const RETRYABLE: u8 = 70;
pub const TERMINAL: u8 = 71;
pub const NOT_AVAILABLE: u8 = 72;
pub const UNRECOGNISED: u8 = 73;
pub const UNCONFIGURED: u8 = 74;
pub const REJECTED: u8 = 75;

#[must_use]
pub const fn for_tracker_error(error: &TrackerError) -> u8 {
    match error {
        TrackerError::Retryable { .. } => RETRYABLE,
        TrackerError::Terminal { .. } => TERMINAL,
        TrackerError::Unconfigured { .. } => UNCONFIGURED,
        TrackerError::Rejected { .. } => REJECTED,
    }
}

/// The exit code a `--id` refusal exits with: a taken ID is a collision,
/// exiting [`UNRESOLVED`] like every other, and any other refusal is
/// [`ERROR`].
#[must_use]
pub const fn of_requested_id_refusal(refusal: &RequestedIdRefusal) -> u8 {
    match refusal {
        RequestedIdRefusal::Taken { .. } => UNRESOLVED,
        _ => ERROR,
    }
}

/// [`of_requested_id_refusal`] for a real create's failure, which reaches
/// the binary as its message alone.
#[must_use]
pub fn of_failure(message: &str) -> u8 {
    if message.starts_with("E_ID_TAKEN:") {
        UNRESOLVED
    } else {
        ERROR
    }
}

#[cfg(test)]
mod tests {
    use std::path::PathBuf;

    use work::requested_id::ExampleShape;
    use work::requested_id::Holding;
    use work::requested_id::ProjectRemedy;
    use work::requested_id::RequestedIdRefusal;

    use super::*;

    #[test]
    fn a_taken_requested_id_exits_as_a_collision_and_the_rest_as_errors() {
        let shape = || ExampleShape {
            pattern: "{number:04d}".to_owned(),
            description: "four digits".to_owned(),
            first: None,
        };
        let taken = RequestedIdRefusal::Taken {
            requested: "0400".to_owned(),
            holder: PathBuf::from("meta/work/0400-a.md"),
            holding: Holding::Filename,
            held: "0400".to_owned(),
        };
        assert_eq!(of_requested_id_refusal(&taken), UNRESOLVED);
        for refusal in [
            RequestedIdRefusal::WithProject {
                pattern: "{number:04d}".to_owned(),
                remedy: ProjectRemedy::DropProject,
            },
            RequestedIdRefusal::TrackerOwned {
                pattern: "{tracker}".to_owned(),
            },
            RequestedIdRefusal::DraftReserved {
                requested: "draft-k7mq3x".to_owned(),
                shape: shape(),
            },
            RequestedIdRefusal::PatternMismatch {
                requested: "400".to_owned(),
                shape: shape(),
                correction: None,
            },
        ] {
            assert_eq!(of_requested_id_refusal(&refusal), ERROR, "{refusal:?}");
        }
    }

    #[test]
    fn a_taken_id_exits_as_a_collision_and_other_refusals_as_errors() {
        assert_eq!(
            of_failure("E_ID_TAKEN: '0400' is already held"),
            UNRESOLVED
        );
        for message in [
            "E_ID_PATTERN_MISMATCH: '400' is not",
            "E_PATTERN_OVERFLOW: number space exhausted",
            "could not create the work-item directory",
        ] {
            assert_eq!(of_failure(message), ERROR, "{message}");
        }
    }

    #[test]
    fn the_keyed_read_abort_has_its_own_code_distinct_from_the_rest() {
        let others = [
            CLEAN,
            ERROR,
            USAGE,
            RESOLVE_NOT_FOUND,
            UNRESOLVED,
            REFUSED_BULK_OVERWRITE,
            RESOLVE_OUTSIDE_WORKDIR,
            RETRYABLE,
            TERMINAL,
            NOT_AVAILABLE,
            UNRECOGNISED,
            UNCONFIGURED,
            REJECTED,
        ];
        assert!(
            !others.contains(&KEYED_READ_CAPPED),
            "the keyed-read abort must not collide with another code, \
             especially the exit-4 indeterminate code"
        );
        assert_ne!(KEYED_READ_CAPPED, UNRESOLVED);
    }

    #[test]
    fn a_rejected_tracker_error_exits_75() {
        assert_eq!(
            for_tracker_error(&TrackerError::Rejected {
                detail: String::new(),
            }),
            75
        );
    }

    #[test]
    fn an_unconfigured_tracker_error_exits_74() {
        assert_eq!(
            for_tracker_error(&TrackerError::Unconfigured {
                detail: String::new(),
            }),
            74
        );
    }
}
