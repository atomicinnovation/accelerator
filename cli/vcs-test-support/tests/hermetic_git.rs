//! Git run in the hermetic environment leaves nothing running behind it, so
//! a test can copy or scan a repository the moment git returns.

use std::fs;

use vcs_test_support::workbench::Workbench;

type TestError = Box<dyn std::error::Error>;

#[test]
fn hermetic_git_never_starts_background_maintenance() -> Result<(), TestError> {
    let workbench = Workbench::for_this_test()?;
    let repository = workbench.path().join("repository");
    fs::create_dir(&repository)?;
    let env = workbench.hermetic();
    env.git(&["init", "--quiet"], &repository)?;

    let automatic_maintenance =
        env.git(&["config", "--get", "maintenance.auto"], &repository)?;

    assert_eq!(automatic_maintenance.trim(), "false");
    Ok(())
}
