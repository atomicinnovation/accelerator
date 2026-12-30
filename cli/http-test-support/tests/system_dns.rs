#![cfg(target_os = "macos")]
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::time::Duration;

use http_test_support::system_dns::{
    system_lookup, FamilyAnswer, SystemLookup,
};

const LONG_ENOUGH_TO_ANSWER: Duration = Duration::from_secs(3);

fn unregistered(domain: &str) -> String {
    format!("accelerator-absent-{}.{domain}", std::process::id())
}

#[test]
fn a_local_name_nobody_registered_is_met_with_silence() {
    assert_eq!(
        system_lookup(&unregistered("local"), LONG_ENOUGH_TO_ANSWER),
        SystemLookup::Heard {
            ipv4: FamilyAnswer::Silent,
            ipv6: FamilyAnswer::Silent,
        }
    );
}

#[test]
fn a_nonexistent_unicast_name_is_told_apart_from_silence() {
    assert_eq!(
        system_lookup(&unregistered("invalid"), LONG_ENOUGH_TO_ANSWER),
        SystemLookup::Heard {
            ipv4: FamilyAnswer::NoSuchRecord,
            ipv6: FamilyAnswer::NoSuchRecord,
        }
    );
}
