//! `FileMigrationContext` over the production capabilities: the manifest it
//! records, and how it resolves the integrations root it hands to sync
//! baseline realignment.

mod common;

use std::cell::RefCell;
use std::fs;
use std::path::Path;
use std::path::PathBuf;

use common::Composition;
use corpus::DocTypeCatalogue;
use migrate::ports::ManifestStore as _;
use migrate::ports::MigrationContext as _;
use migrate::ports::MigrationError;
use migrate::ports::SyncBaselines;
use migrate::ports::TextFile;
use migrate_adapters::context::Capabilities;
use migrate_adapters::context::FileMigrationContext;
use migrate_adapters::manifest_store::FileManifestStore;
use tempfile::TempDir;

type TestError = Box<dyn std::error::Error>;

#[derive(Default)]
struct RecordingBaselines {
    roots: RefCell<Vec<PathBuf>>,
}

impl SyncBaselines for RecordingBaselines {
    fn realign(
        &self,
        integrations_root: &Path,
        _pre_migration: &[(PathBuf, String)],
    ) -> Result<usize, MigrationError> {
        self.roots
            .borrow_mut()
            .push(integrations_root.to_path_buf());
        Ok(3)
    }
}

fn write_team_config(root: &Path, content: &str) -> Result<(), TestError> {
    fs::create_dir_all(root.join(".accelerator"))?;
    fs::write(root.join(".accelerator/config.md"), content)?;
    Ok(())
}

#[test]
fn a_write_records_the_path_once_even_across_two_write_points(
) -> Result<(), TestError> {
    let dir = TempDir::new()?;
    let composition = Composition::at(dir.path())?;
    let ctx = FileMigrationContext::new(dir.path(), composition.capabilities());

    ctx.write(&dir.path().join("meta/work/a.md"), "one")?;
    ctx.write(&dir.path().join("meta/work/a.md"), "two")?;
    ctx.write(&dir.path().join("meta/work/b.md"), "three")?;

    let manifest = FileManifestStore::new(dir.path());
    let mut recorded = manifest.manifest()?.unwrap_or_default();
    recorded.sort();
    assert_eq!(
        recorded,
        vec!["meta/work/a.md".to_owned(), "meta/work/b.md".to_owned()]
    );
    Ok(())
}

#[test]
fn a_relative_integrations_root_is_resolved_against_the_project_root(
) -> Result<(), TestError> {
    let dir = TempDir::new()?;
    fs::create_dir_all(dir.path().join(".accelerator/state/integrations"))?;
    let composition = Composition::at(dir.path())?;
    let baselines = RecordingBaselines::default();
    let ctx = FileMigrationContext::new(
        dir.path(),
        Capabilities {
            sync_baselines: &baselines,
            version_control: None,
            ..composition.capabilities()
        },
    );

    let realigned = ctx.realign_sync_baseline(&[])?;

    assert_eq!(realigned, 3);
    assert_eq!(
        *baselines.roots.borrow(),
        vec![dir.path().join(".accelerator/state/integrations")]
    );
    Ok(())
}

#[test]
fn an_absolute_integrations_root_is_used_as_configured() -> Result<(), TestError>
{
    let dir = TempDir::new()?;
    let elsewhere = TempDir::new()?;
    write_team_config(
        dir.path(),
        &format!(
            "---\npaths:\n  integrations: {}\n---\n",
            elsewhere.path().display()
        ),
    )?;
    let composition = Composition::at(dir.path())?;
    let baselines = RecordingBaselines::default();
    let ctx = FileMigrationContext::new(
        dir.path(),
        Capabilities {
            sync_baselines: &baselines,
            version_control: None,
            ..composition.capabilities()
        },
    );

    ctx.realign_sync_baseline(&[])?;

    assert_eq!(*baselines.roots.borrow(), vec![elsewhere.path().to_owned()]);
    Ok(())
}

#[test]
fn an_absent_integrations_root_realigns_nothing() -> Result<(), TestError> {
    let dir = TempDir::new()?;
    let composition = Composition::at(dir.path())?;
    let baselines = RecordingBaselines::default();
    let ctx = FileMigrationContext::new(
        dir.path(),
        Capabilities {
            sync_baselines: &baselines,
            version_control: None,
            ..composition.capabilities()
        },
    );

    assert_eq!(ctx.realign_sync_baseline(&[])?, 0);
    assert!(baselines.roots.borrow().is_empty());
    Ok(())
}

#[test]
#[allow(clippy::literal_string_with_formatting_args)]
fn a_bare_number_is_canonicalised_under_the_configured_pattern(
) -> Result<(), TestError> {
    let dir = TempDir::new()?;
    write_team_config(
        dir.path(),
        "---\nwork:\n  id_pattern: \"{project}-{number:04d}\"\n  \
         default_project_code: ACME\n---\n",
    )?;
    let composition = Composition::at(dir.path())?;
    let ctx = FileMigrationContext::new(dir.path(), composition.capabilities());

    assert_eq!(ctx.canonicalise_work_item_id("7")?, "ACME-0007");
    Ok(())
}

#[test]
fn a_path_through_a_dotdot_in_a_missing_directory_is_refused(
) -> Result<(), TestError> {
    let dir = TempDir::new()?;
    let composition = Composition::at(dir.path())?;
    let ctx = FileMigrationContext::new(dir.path(), composition.capabilities());
    let target = dir.path().join("missing/../templates/plan.md");

    let written = ctx.write(&target, "x");
    let read = ctx.read(&target);

    assert!(written.is_err());
    assert!(read.is_err());
    assert!(!dir.path().join("missing").exists());
    assert!(!dir.path().join("templates/plan.md").exists());
    Ok(())
}

#[test]
fn read_text_returns_utf8_content_unchanged() -> Result<(), TestError> {
    let dir = TempDir::new()?;
    let composition = Composition::at(dir.path())?;
    let ctx = FileMigrationContext::new(dir.path(), composition.capabilities());
    let file = dir.path().join("a.md");
    fs::write(&file, "a\r\nb\u{FFFD}")?;

    assert_eq!(
        ctx.read_text(&file)?,
        Some(TextFile::Utf8("a\r\nb\u{FFFD}".to_owned()))
    );
    Ok(())
}

#[test]
fn read_text_reports_a_file_that_is_not_utf8() -> Result<(), TestError> {
    let dir = TempDir::new()?;
    let composition = Composition::at(dir.path())?;
    let ctx = FileMigrationContext::new(dir.path(), composition.capabilities());
    let file = dir.path().join("a.md");
    fs::write(&file, b"a\xFFb")?;

    assert_eq!(ctx.read_text(&file)?, Some(TextFile::NotUtf8));
    Ok(())
}

#[test]
fn read_text_is_none_for_a_missing_file() -> Result<(), TestError> {
    let dir = TempDir::new()?;
    let composition = Composition::at(dir.path())?;
    let ctx = FileMigrationContext::new(dir.path(), composition.capabilities());

    assert_eq!(ctx.read_text(&dir.path().join("absent.md"))?, None);
    Ok(())
}

fn work_item_dir(
    ctx: &FileMigrationContext<'_>,
) -> Result<Option<PathBuf>, MigrationError> {
    Ok(ctx
        .doc_type_dirs()?
        .into_iter()
        .find(|resolved| resolved.doc_type == "work-item")
        .map(|resolved| resolved.dir))
}

#[test]
fn an_unsafe_doc_type_path_is_refused_with_the_config_layer_s_reason(
) -> Result<(), TestError> {
    let dir = TempDir::new()?;
    write_team_config(
        dir.path(),
        "---\npaths:\n  work: /elsewhere/work\n---\n",
    )?;
    let composition = Composition::at(dir.path())?;
    let ctx = FileMigrationContext::new(dir.path(), composition.capabilities());

    let refusal = work_item_dir(&ctx).err().map(|error| error.to_string());

    assert_eq!(
        refusal.as_deref(),
        Some("paths.work resolves to an unsafe path: /elsewhere/work")
    );
    Ok(())
}

#[test]
fn an_empty_doc_type_path_resolves_to_its_default() -> Result<(), TestError> {
    let dir = TempDir::new()?;
    write_team_config(dir.path(), "---\npaths:\n  work: \"\"\n---\n")?;
    let composition = Composition::at(dir.path())?;
    let ctx = FileMigrationContext::new(dir.path(), composition.capabilities());

    assert_eq!(work_item_dir(&ctx)?, Some(dir.path().join("meta/work")));
    Ok(())
}

#[test]
fn the_doc_type_dirs_of_an_overlapping_configuration_are_refused(
) -> Result<(), TestError> {
    let dir = TempDir::new()?;
    write_team_config(
        dir.path(),
        "---\npaths:\n  research_codebase: meta/research\n---\n",
    )?;
    let composition = Composition::at(dir.path())?;
    let ctx = FileMigrationContext::new(dir.path(), composition.capabilities());

    let message = ctx.doc_type_dirs().err().map(|error| error.to_string());

    assert!(
        message
            .as_deref()
            .is_some_and(|text| text.contains("paths.research_codebase")
                && text.contains("paths.research_issues")),
        "the doc type dirs were not refused naming both keys: {message:?}"
    );
    Ok(())
}

#[test]
fn the_doc_type_dirs_follow_a_config_rewritten_mid_run() -> Result<(), TestError>
{
    let dir = TempDir::new()?;
    let composition = Composition::at(dir.path())?;
    let ctx = FileMigrationContext::new(dir.path(), composition.capabilities());
    let notes_dir = |ctx: &FileMigrationContext<'_>| {
        ctx.doc_type_dirs().map(|dirs| {
            dirs.into_iter()
                .find(|resolved| resolved.doc_type == "note")
                .map(|resolved| resolved.dir)
        })
    };
    assert_eq!(notes_dir(&ctx)?, Some(dir.path().join("meta/notes")));

    ctx.write(
        &dir.path().join(".accelerator/config.md"),
        "---\npaths:\n  notes: meta/jottings\n---\n",
    )?;

    assert_eq!(notes_dir(&ctx)?, Some(dir.path().join("meta/jottings")));
    Ok(())
}

#[test]
fn migrations_read_the_doc_types_the_context_is_composed_with(
) -> Result<(), TestError> {
    let dir = TempDir::new()?;
    let composition = Composition::at(dir.path())?;
    let catalogue = DocTypeCatalogue::new(Vec::new())?;
    let ctx = FileMigrationContext::new(
        dir.path(),
        Capabilities {
            doc_types: &catalogue,
            ..composition.capabilities()
        },
    );

    assert!(ctx.doc_types().doc_types().is_empty());
    Ok(())
}
