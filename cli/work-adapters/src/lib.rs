//! Outbound adapters for the `work` domain crate: filesystem reads,
//! in-process section diffing, and VCS-derived authorship.

pub mod author;
pub mod config;
pub mod corpus_trust;
pub mod create_request_fields;
pub mod creation;
pub mod criteria;
pub mod diff;
pub mod draft_id;
pub mod filesystem;
pub mod frontmatter_strings;
pub mod identity_run_lock;
pub mod ignored_dir;
pub mod item_changes;
pub mod promotion;
pub mod promotion_records;
pub mod rekey;
pub mod remote_create;
pub mod retirement;
pub mod retirement_records;
pub mod sync;
pub mod work_item_link;
