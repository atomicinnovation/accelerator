//! A configuration whose doc roots overlap still lets `accelerator-migrate`
//! list and apply migrations, so one can repair it; a migration that needs
//! the doc roots is refused.

use std::fs;
use std::path::Path;
use std::process::Command;
use std::process::Output;

use tempfile::TempDir;

type TestError = Box<dyn std::error::Error>;

const BIN: &str = env!("CARGO_BIN_EXE_accelerator-migrate");

const LEDGER: &str = ".accelerator/state/migrations-applied";

const EVERY_MIGRATION: &str = "0001-rename-tickets-to-work\n\
     0002-rename-work-items-with-project-prefix\n\
     0003-relocate-accelerator-state\n\
     0004-restructure-meta-research-into-subject-subcategories\n\
     0005-rename-work-item-type-to-kind\n\
     0006-canonicalise-work-item-id-and-author\n\
     0007-unify-meta-corpus-frontmatter\n\
     0008-canonical-frontmatter-quoting\n\
     0009-split-work-key-from-tracker-scope-key\n\
     0010-strip-research-title-prefix\n\
     0011-ignore-machine-local-sync-state\n\
     0012-backfill-work-item-tags\n";

fn overlapping_project() -> Result<TempDir, TestError> {
    let dir = TempDir::new()?;
    fs::create_dir_all(dir.path().join(".git"))?;
    fs::create_dir_all(dir.path().join(".accelerator"))?;
    fs::write(
        dir.path().join(".accelerator/config.md"),
        "---\npaths:\n  research_codebase: meta/research\n---\n",
    )?;
    Ok(dir)
}

fn fully_applied_overlapping_project() -> Result<TempDir, TestError> {
    let dir = overlapping_project()?;
    fs::create_dir_all(dir.path().join(".accelerator/state"))?;
    fs::write(dir.path().join(LEDGER), EVERY_MIGRATION)?;
    Ok(dir)
}

fn migrate(root: &Path, args: &[&str]) -> Result<Output, TestError> {
    Ok(Command::new(BIN)
        .args(args)
        .current_dir(root)
        .env_remove("ACCELERATOR_FORCE")
        .env_remove("ACCELERATOR_MIGRATE_FORCE")
        .env_remove("ACCELERATOR_MIGRATE_DECISIONS_FILE")
        .output()?)
}

fn assert_refused(output: &Output) {
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert_ne!(output.status.code(), Some(0), "{stderr}");
    assert!(
        stderr.contains("paths.research_codebase")
            && stderr.contains("paths.research_issues"),
        "the refusal does not name both keys: {stderr}"
    );
}

fn assert_succeeded(output: &Output) {
    assert_eq!(
        output.status.code(),
        Some(0),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
}

#[test]
fn a_run_over_overlapping_doc_roots_stops_at_the_first_migration_needing_them(
) -> Result<(), TestError> {
    let dir = overlapping_project()?;

    let output = migrate(dir.path(), &[])?;

    assert_refused(&output);
    let ledger =
        fs::read_to_string(dir.path().join(LEDGER)).unwrap_or_default();
    assert_eq!(
        ledger.lines().last(),
        Some("0006-canonicalise-work-item-id-and-author")
    );
    Ok(())
}

#[test]
fn a_listing_over_overlapping_doc_roots_is_refused_by_the_migration_needing_them(
) -> Result<(), TestError> {
    let dir = overlapping_project()?;

    let output = migrate(dir.path(), &["--list"])?;

    assert_refused(&output);
    assert!(String::from_utf8_lossy(&output.stderr)
        .contains("[0007-unify-meta-corpus-frontmatter]"));
    Ok(())
}

#[test]
fn an_up_to_date_run_over_overlapping_doc_roots_succeeds(
) -> Result<(), TestError> {
    let dir = fully_applied_overlapping_project()?;

    let output = migrate(dir.path(), &[])?;

    assert_succeeded(&output);
    assert_eq!(
        fs::read_to_string(dir.path().join(LEDGER))?,
        EVERY_MIGRATION
    );
    Ok(())
}

#[test]
fn an_up_to_date_listing_over_overlapping_doc_roots_succeeds(
) -> Result<(), TestError> {
    let dir = fully_applied_overlapping_project()?;

    let output = migrate(dir.path(), &["--list"])?;

    assert_succeeded(&output);
    Ok(())
}
