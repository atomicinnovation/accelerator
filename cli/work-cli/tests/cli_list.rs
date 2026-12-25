//! CLI-boundary tests for `work list`.

use std::fs;
use std::path::Path;
use std::process::Command;
use std::process::Stdio;

mod common;

type TestError = Box<dyn std::error::Error>;

const SYNCED_ITEM: &str = "---\ntype: \"work-item\"\nid: \"0001\"\n\
    title: \"Existing\"\ndate: \"2026-01-01T00:00:00Z\"\nauthor: \"Fixture\"\n\
    status: \"draft\"\nkind: \"task\"\npriority: \"medium\"\n\
    external_id: \"ENG-1\"\nlast_updated: \"2026-01-01T00:00:00Z\"\n\
    last_updated_by: \"Fixture\"\nschema_version: 1\n---\n\n# 0001: Existing\n";

const STALE_BASELINE: &str = "{\"timestamp\": 1, \"items\": {\"0001\": \
    {\"remote_updated_at\": \"2026-06-01T00:00:00Z\", \"remote_hash\": \
    \"rh\", \"local_hash\": \
    \"0000000000000000000000000000000000000000000000000000000000000000\"}}}\n";

#[test]
fn an_uncredentialed_integration_shows_the_presence_label_despite_a_baseline(
) -> Result<(), TestError> {
    let dir = tempfile::Builder::new()
        .prefix("work-cli-list-")
        .tempdir()?;
    let status = Command::new("git")
        .args(["init", "-q"])
        .current_dir(dir.path())
        .status()?;
    assert!(status.success(), "git init failed");
    fs::create_dir_all(dir.path().join("meta/work"))?;
    fs::create_dir_all(
        dir.path().join(".accelerator/state/integrations/jira"),
    )?;
    fs::write(
        dir.path().join(".accelerator/config.md"),
        "---\nwork:\n  integration: jira\njira:\n  site: acme\n  \
         email: fixture@example.com\n  project_key: ENG\n---\n",
    )?;
    fs::write(dir.path().join("meta/work/0001-existing.md"), SYNCED_ITEM)?;
    fs::write(
        dir.path()
            .join(".accelerator/state/integrations/jira/last-sync.json"),
        STALE_BASELINE,
    )?;
    let mut command = Command::new(env!("CARGO_BIN_EXE_accelerator-work"));
    command
        .arg("list")
        .current_dir(dir.path())
        .env("ACCELERATOR_PLUGIN_ROOT", dir.path())
        .stdin(Stdio::null());
    common::scrub_provider_env(&mut command);

    let output = command.output()?;

    assert!(output.status.success(), "{output:?}");
    assert_eq!(
        String::from_utf8(output.stdout)?,
        "All work items (1 total)\n\
         | ID | Title | Kind | Status | Priority | Sync |\n\
         | --- | --- | --- | --- | --- | --- |\n\
         | 0001 | Existing | task | draft | medium | 🟢 synced |\n"
    );
    Ok(())
}

fn marked_baseline(acceptance: &str) -> String {
    format!(
        "{{\"timestamp\":1,\"items\":{{\"0001\":{{\"digest_recipe\":1,\
         \"local_body_hash\":\"b\",\"local_fields_hash\":\"f\",\
         \"local_frontmatter_hash\":\"m\",\"local_hash\":\"l\",\
         \"local_synced_at\":1,\"remote_body_hash\":\"rb\",\
         \"remote_fields_hash\":\"rf\",\"remote_hash\":\"r\",\
         \"remote_updated_at\":\"2026-06-01T00:00:00Z\",\
         \"rewritten_on_push\":{{{acceptance}\"digest\":\"d\",\"lines\":[{{\
         \"section\":\"Notes\",\"sent\":\"a\",\"stored\":\"b\"}}],\
         \"more\":0,\"sections\":[\"Notes\"]}}}}}}}}\n"
    )
}

#[test]
fn a_rewrite_the_baseline_marks_reaches_the_sync_column(
) -> Result<(), TestError> {
    for (acceptance, label) in [
        ("", "🟢 synced · rewritten on push"),
        ("\"accepted\":true,", "🟢 synced · rewrite accepted"),
    ] {
        let dir = tempfile::Builder::new()
            .prefix("work-cli-list-")
            .tempdir()?;
        let state = dir.path().join(".accelerator/state/integrations/linear");
        fs::create_dir_all(dir.path().join(".git"))?;
        fs::create_dir_all(dir.path().join("meta/work"))?;
        fs::create_dir_all(&state)?;
        fs::write(
            dir.path().join(".accelerator/config.md"),
            "---\nwork:\n  integration: linear\nlinear:\n  team_key: ENG\n\
             ---\n",
        )?;
        fs::write(dir.path().join("meta/work/0001-existing.md"), SYNCED_ITEM)?;
        fs::write(state.join("last-sync.json"), marked_baseline(acceptance))?;

        let output = list(dir.path())?;

        let listed = String::from_utf8(output.stdout)?;
        assert!(listed.contains(&format!("| {label} |")), "{listed}");
    }
    Ok(())
}

fn list(dir: &std::path::Path) -> Result<std::process::Output, TestError> {
    let mut command = Command::new(env!("CARGO_BIN_EXE_accelerator-work"));
    command
        .arg("list")
        .current_dir(dir)
        .env("ACCELERATOR_PLUGIN_ROOT", dir)
        .stdin(Stdio::null());
    common::scrub_provider_env(&mut command);
    Ok(command.output()?)
}

#[test]
fn list_warns_about_a_work_item_that_is_not_utf8() -> Result<(), TestError> {
    let dir = tempfile::Builder::new()
        .prefix("work-cli-list-")
        .tempdir()?;
    fs::create_dir_all(dir.path().join(".git"))?;
    fs::create_dir_all(dir.path().join("meta/work"))?;
    fs::write(dir.path().join("meta/work/0001-existing.md"), SYNCED_ITEM)?;
    fs::write(
        dir.path().join("meta/work/0002-other.md"),
        SYNCED_ITEM.replace("0001", "0002"),
    )?;
    let without = list(dir.path())?;

    fs::write(dir.path().join("meta/work/0400-x.md"), [0xff, 0xfe, 0xfd])?;
    let with = list(dir.path())?;

    assert!(without.status.success(), "{without:?}");
    assert!(with.status.success(), "{with:?}");
    assert_eq!(
        String::from_utf8(with.stdout)?,
        String::from_utf8(without.stdout)?
    );
    let stderr = String::from_utf8(with.stderr)?;
    assert!(
        stderr.contains(
            "warning: E_WORK_ITEM_MALFORMED: meta/work/0400-x.md is not \
             UTF-8 text. Re-save it as UTF-8, or move it out of the work \
             directory\n"
        ),
        "{stderr}"
    );
    assert!(!stderr.contains("re-run this command"), "{stderr}");
    Ok(())
}

fn listed_under(work_body: &str) -> Result<std::process::Output, TestError> {
    listed_in_repository(work_body, write_item)
}

fn listed_in_repository(
    work_body: &str,
    populate: fn(&Path) -> Result<(), TestError>,
) -> Result<std::process::Output, TestError> {
    let dir = tempfile::Builder::new()
        .prefix("work-cli-list-")
        .tempdir()?;
    fs::create_dir_all(dir.path().join(".git"))?;
    fs::create_dir_all(dir.path().join(".accelerator"))?;
    fs::write(
        dir.path().join(".accelerator/config.md"),
        format!("---\nwork:\n{work_body}---\n"),
    )?;
    populate(dir.path())?;
    let mut command = Command::new(env!("CARGO_BIN_EXE_accelerator-work"));
    command
        .arg("list")
        .current_dir(dir.path())
        .env("ACCELERATOR_PLUGIN_ROOT", dir.path())
        .stdin(Stdio::null());
    common::scrub_provider_env(&mut command);
    Ok(command.output()?)
}

fn write_item(root: &Path) -> Result<(), TestError> {
    fs::create_dir_all(root.join("meta/work"))?;
    fs::write(
        root.join("meta/work/0001-existing.md"),
        "---\nid: \"0001\"\ntitle: \"Existing\"\nstatus: \"draft\"\n---\n",
    )?;
    Ok(())
}

#[test]
#[allow(clippy::literal_string_with_formatting_args)]
fn list_refuses_a_malformed_pattern() -> Result<(), TestError> {
    let output = listed_under("  id_pattern: \"{number:4d}\"\n")?;

    assert_eq!(output.status.code(), Some(1));
    let stderr = String::from_utf8(output.stderr)?;
    assert!(
        stderr.contains(
            "E_WORK_ID_PATTERN_INVALID: work.id_pattern '{number:4d}':"
        ),
        "{stderr}"
    );
    Ok(())
}

#[test]
#[allow(clippy::literal_string_with_formatting_args)]
fn list_refuses_a_malformed_pattern_without_a_work_directory(
) -> Result<(), TestError> {
    let output =
        listed_in_repository("  id_pattern: \"{number:4d}\"\n", |_| Ok(()))?;

    assert_eq!(output.status.code(), Some(1));
    let stderr = String::from_utf8(output.stderr)?;
    assert!(
        stderr.contains(
            "E_WORK_ID_PATTERN_INVALID: work.id_pattern '{number:4d}':"
        ),
        "{stderr}"
    );
    Ok(())
}

#[test]
#[allow(clippy::literal_string_with_formatting_args)]
fn list_reads_a_key_pattern_without_a_key() -> Result<(), TestError> {
    let output = listed_in_repository(
        "  id_pattern: \"{key}-{number:04d}\"\n",
        |root| {
            fs::create_dir_all(root.join("meta/work"))?;
            fs::write(
                root.join("meta/work/PP-0001-existing.md"),
                "---\nid: \"PP-0001\"\ntitle: \"Existing\"\n\
                 status: \"draft\"\n---\n",
            )?;
            Ok(())
        },
    )?;

    assert!(output.status.success(), "{output:?}");
    assert!(String::from_utf8(output.stdout)?.contains("Existing"));
    Ok(())
}
