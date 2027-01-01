//! Persistence and apply for the remote sync engine: digest computation,
//! the baseline document, and the per-item apply sequence over
//! `tracker::RemoteTracker`.

pub mod adoption_records;
pub mod apply;
mod attempt;
pub mod baseline;
pub mod baseline_digester;
pub mod baseline_store;
pub mod body_comparison;
pub mod create;
pub mod created_baseline;
pub mod digest;
pub mod dossiers;
pub mod fetch;
mod file_name;
pub mod files;
pub mod identity_settlement;
pub mod item_snapshot;
pub mod kept_edits;
pub mod operation;
mod ordering;
pub mod pending_push;
pub mod push_fidelity;
pub mod realign;
pub mod recovery_label;
pub mod report;
pub mod rewrite_acceptance;
pub mod rewrite_mark;
pub mod run;
pub mod scope;
pub mod send_refusal;
pub mod settled_run;
pub mod synced_fields;
#[cfg(feature = "test-support")]
pub mod test_support;
pub mod working_copy_status;
