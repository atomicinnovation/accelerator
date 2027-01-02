#![cfg(unix)]
#![allow(clippy::expect_used)]

use std::fs;
use std::os::unix::fs::PermissionsExt as _;
use std::process::Command;

use cli_test_support::settled_executable;

fn name_for(test: &str) -> String {
    format!("probe-{test}-{}", std::process::id())
}

#[test]
fn an_executable_is_published_with_its_content_and_runs() {
    let content = "#!/bin/sh\nexit 0\n";

    let published = settled_executable::published(&name_for("runs"), content)
        .expect("published");

    assert_eq!(fs::read_to_string(&published).expect("read"), content);
    assert_eq!(
        fs::metadata(&published)
            .expect("metadata")
            .permissions()
            .mode()
            & 0o777,
        0o755
    );
    assert!(Command::new(&published).status().expect("ran").success());
}

#[test]
fn the_same_content_is_published_once_under_a_stable_name() {
    let name = name_for("stable");

    let first = settled_executable::published(&name, "x").expect("first");
    let second = settled_executable::published(&name, "x").expect("second");

    assert_eq!(first, second);
    assert_eq!(
        first.file_name().and_then(|file| file.to_str()),
        Some(format!("{name}-2d711642b726b044").as_str())
    );
}

#[test]
fn an_executable_that_no_longer_holds_its_content_is_published_again() {
    let name = name_for("damaged");
    let published =
        settled_executable::published(&name, "x").expect("published");
    fs::remove_file(&published).expect("removed");
    fs::write(&published, "damaged").expect("damaged");

    let republished =
        settled_executable::published(&name, "x").expect("republished");

    assert_eq!(republished, published);
    assert_eq!(fs::read_to_string(&republished).expect("read"), "x");
}
