//! Shared helpers for the suites that drive `accelerator-migrate` over real
//! git and jj repositories under a hermetic environment.

#![allow(dead_code)]

use std::fs;
use std::path::Path;
use std::path::PathBuf;

use tempfile::TempDir;
use vcs_test_support::hermetic::Hermetic;
use vcs_test_support::stalled_migration::stalling_corpus::mark_applied;
use vcs_test_support::stalled_migration::stalling_corpus::migrate_command;
use vcs_test_support::stalled_migration::stalling_corpus::migrations_before;
use vcs_test_support::stalled_migration::stalling_corpus::work_item;
pub use vcs_test_support::stalled_migration::stalling_corpus::MIGRATION_0007;

pub type TestError = Box<dyn std::error::Error>;

pub const BIN: &str = env!("CARGO_BIN_EXE_accelerator-migrate");

pub const RUN_BASE_FILE: &str = ".accelerator/state/migrations-run.id";

pub const MANIFEST_FILE: &str = ".accelerator/state/migrations-run-paths.txt";

pub struct Outcome {
    pub stdout: String,
    pub stderr: String,
    pub code: i32,
}

pub fn tempdir(tag: &str) -> Result<TempDir, TestError> {
    Ok(tempfile::Builder::new()
        .prefix(&format!("migrate-{tag}-"))
        .tempdir()?)
}

pub fn write(
    root: &Path,
    relative: &str,
    content: &str,
) -> Result<(), TestError> {
    let path = root.join(relative);
    fs::create_dir_all(path.parent().ok_or("no parent")?)?;
    fs::write(path, content)?;
    Ok(())
}

pub fn run(
    env: &Hermetic,
    root: &Path,
    args: &[&str],
    env_extra: &[(&str, &str)],
) -> Result<Outcome, TestError> {
    let mut command = migrate_command(Path::new(BIN), root, env);
    command.args(args);
    for (key, value) in env_extra {
        command.env(key, value);
    }
    let output = command.output()?;
    Ok(Outcome {
        stdout: String::from_utf8(output.stdout)?,
        stderr: String::from_utf8(output.stderr)?,
        code: output.status.code().unwrap_or(-1),
    })
}

pub fn mark_all_migrations_applied(root: &Path) -> Result<(), TestError> {
    mark_registered_migrations_applied(root, |_| true)
}

pub fn mark_all_migrations_applied_except(
    root: &Path,
    pending: &[&str],
) -> Result<(), TestError> {
    mark_registered_migrations_applied(root, |id| !pending.contains(&id))
}

pub fn ledger_of_all_migrations_except(pending: &[&str]) -> String {
    registered_migrations(|id| !pending.contains(&id))
        .iter()
        .flat_map(|id| [*id, "\n"])
        .collect()
}

pub fn mark_migrations_through_applied(
    root: &Path,
    last: &str,
) -> Result<(), TestError> {
    mark_registered_migrations_applied(root, |id| id <= last)
}

pub fn ledger_after_applying(last: &str) -> String {
    ledger_of_all_migrations_except(&[last]) + last + "\n"
}

fn mark_registered_migrations_applied(
    root: &Path,
    applied: impl Fn(&str) -> bool,
) -> Result<(), TestError> {
    Ok(mark_applied(root, &registered_migrations(applied))?)
}

fn registered_migrations(included: impl Fn(&str) -> bool) -> Vec<&'static str> {
    migrate::registry::registry()
        .iter()
        .map(migrate::registry::MigrationEntry::id)
        .filter(|id| included(id))
        .collect()
}

pub fn mark_migrations_before_0007_applied(
    root: &Path,
) -> Result<(), TestError> {
    Ok(mark_applied(root, migrations_before(MIGRATION_0007)?)?)
}

/// One work item whose reference to another resolves ambiguously, so 0007
/// stalls on it when no decision input is available.
pub fn seed_ambiguous_reference(root: &Path) -> Result<(), TestError> {
    write(
        root,
        "meta/work/0042-target.md",
        &work_item("0042", "Target", ""),
    )?;
    write(
        root,
        "meta/work/0001-source.md",
        &work_item(
            "0001",
            "Source",
            "\n## References\n- `meta/work/0042-target.md`\n",
        ),
    )?;
    mark_migrations_before_0007_applied(root)
}

pub fn decisions_file_for(migration_id: &str) -> String {
    format!(".accelerator/state/migrations-{migration_id}-decisions.txt")
}

pub fn applied_ledger(root: &Path) -> Result<String, TestError> {
    Ok(fs::read_to_string(
        root.join(".accelerator/state/migrations-applied"),
    )?)
}

/// `id`'s entry in the sync record beside `old_document`, when it can be read.
pub fn entry_of(
    old_document: PathBuf,
    id: &str,
) -> Option<work_adapters::sync::baseline::Entry> {
    let unwritten = corpus_adapters::FileCorpusStore::new(&old_document);
    let record = work_adapters::sync::baseline_store::BaselineStore::new(
        old_document,
        &corpus_adapters::RealFs,
        &unwritten,
    );
    record.load().ok()?.0.get(id).cloned()
}
