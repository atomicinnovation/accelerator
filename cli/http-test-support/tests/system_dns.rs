#![cfg(target_os = "macos")]
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::net::{IpAddr, Ipv4Addr, Ipv6Addr};
use std::path::Path;
use std::process::{Command, Output};
use std::time::Duration;

use http_test_support::system_dns::{
    denied_the_daemon, system_lookup, FamilyAnswer, RegisteredHost,
    SystemLookup,
};

const LONG_ENOUGH_TO_ANSWER: Duration = Duration::from_secs(3);

const IPV4_LOOPBACK: IpAddr = IpAddr::V4(Ipv4Addr::LOCALHOST);
const IPV6_LOOPBACK: IpAddr = IpAddr::V6(Ipv6Addr::LOCALHOST);

const DAEMON_NOT_RUNNING: i32 = -65563;
const INSIDE_THE_SANDBOX: &str = "SYSTEM_DNS_TEST_INSIDE_THE_SANDBOX";

fn is_inside_the_sandbox() -> bool {
    std::env::var_os(INSIDE_THE_SANDBOX).is_some()
}

fn this_test_binary_denied_the_daemon() -> Option<Command> {
    denied_the_daemon(&std::env::current_exe().unwrap())
}

fn run_inside_the_sandbox(mut sandboxed: Command, test: &str) -> Output {
    sandboxed
        .args(["--exact", test, "--nocapture"])
        .env(INSIDE_THE_SANDBOX, "1")
        .output()
        .unwrap()
}

fn output_of(run: &Output) -> String {
    let stdout = String::from_utf8_lossy(&run.stdout);
    let stderr = String::from_utf8_lossy(&run.stderr);
    format!("{stdout}{stderr}")
}

fn assert_one_test_passed(run: &Output) {
    let output = output_of(run);
    assert!(
        run.status.success() && output.contains("1 passed"),
        "{output}"
    );
}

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

#[test]
fn a_name_registered_in_both_families_is_answered_in_both() {
    let host = RegisteredHost::at(&[IPV4_LOOPBACK, IPV6_LOOPBACK]);

    assert_eq!(
        system_lookup(host.name(), LONG_ENOUGH_TO_ANSWER),
        SystemLookup::Heard {
            ipv4: FamilyAnswer::Addresses(vec![IPV4_LOOPBACK]),
            ipv6: FamilyAnswer::Addresses(vec![IPV6_LOOPBACK]),
        }
    );
}

#[test]
fn a_name_registered_with_an_ipv4_address_alone_is_met_with_silence_for_ipv6() {
    let host = RegisteredHost::at(&[IPV4_LOOPBACK]);

    assert_eq!(
        system_lookup(host.name(), LONG_ENOUGH_TO_ANSWER),
        SystemLookup::Heard {
            ipv4: FamilyAnswer::Addresses(vec![IPV4_LOOPBACK]),
            ipv6: FamilyAnswer::Silent,
        }
    );
}

#[test]
fn a_dropped_host_is_no_longer_registered() {
    let host = RegisteredHost::at(&[IPV4_LOOPBACK]);
    let name = host.name().to_owned();

    drop(host);

    assert_eq!(
        system_lookup(&name, LONG_ENOUGH_TO_ANSWER),
        SystemLookup::Heard {
            ipv4: FamilyAnswer::Silent,
            ipv6: FamilyAnswer::Silent,
        }
    );
}

#[test]
fn hosts_registered_together_have_different_names() {
    let first = RegisteredHost::at(&[IPV4_LOOPBACK]);
    let second = RegisteredHost::at(&[IPV4_LOOPBACK]);

    assert_ne!(first.name(), second.name());
}

#[test]
fn denying_the_daemons_socket_refuses_a_lookup() {
    const ANSWERED_BY_THE_HOSTS_FILE: &str = "broadcasthost";
    let lookup =
        system_lookup(ANSWERED_BY_THE_HOSTS_FILE, LONG_ENOUGH_TO_ANSWER);
    if is_inside_the_sandbox() {
        assert_eq!(lookup, SystemLookup::Refused(DAEMON_NOT_RUNNING));
        return;
    }
    assert!(
        matches!(
            lookup,
            SystemLookup::Heard {
                ipv4: FamilyAnswer::Addresses(_),
                ..
            }
        ),
        "{lookup:?}"
    );
    let Some(sandboxed) = this_test_binary_denied_the_daemon() else {
        return;
    };

    let run = run_inside_the_sandbox(
        sandboxed,
        "denying_the_daemons_socket_refuses_a_lookup",
    );

    assert_one_test_passed(&run);
}

#[test]
fn a_registration_that_fails_says_what_the_daemon_answered() {
    if is_inside_the_sandbox() {
        let _ = RegisteredHost::at(&[IPV4_LOOPBACK]);
        return;
    }
    let Some(sandboxed) = this_test_binary_denied_the_daemon() else {
        return;
    };

    let run = run_inside_the_sandbox(
        sandboxed,
        "a_registration_that_fails_says_what_the_daemon_answered",
    );

    let output = output_of(&run);
    assert!(!run.status.success(), "{output}");
    assert!(
        output.contains(&format!("Refused({DAEMON_NOT_RUNNING})")),
        "{output}"
    );
    assert!(
        output.contains(&format!("returned {DAEMON_NOT_RUNNING}")),
        "{output}"
    );
}

#[test]
fn a_machine_that_cannot_sandbox_skips_locally_and_fails_in_ci() {
    const THIS_TEST: &str =
        "a_machine_that_cannot_sandbox_skips_locally_and_fails_in_ci";
    if is_inside_the_sandbox() {
        assert!(denied_the_daemon(Path::new("/usr/bin/true")).is_none());
        return;
    }
    let (Some(mut locally), Some(mut in_ci)) = (
        this_test_binary_denied_the_daemon(),
        this_test_binary_denied_the_daemon(),
    ) else {
        return;
    };
    locally.env_remove("CI");
    in_ci.env("CI", "true");

    let local_run = run_inside_the_sandbox(locally, THIS_TEST);
    let ci_run = run_inside_the_sandbox(in_ci, THIS_TEST);

    assert_one_test_passed(&local_run);
    let local_output = output_of(&local_run);
    assert!(
        local_output.contains("skipped: sandbox-exec"),
        "{local_output}"
    );
    let ci_output = output_of(&ci_run);
    assert!(!ci_run.status.success(), "{ci_output}");
    assert!(
        ci_output.contains("sandbox-exec does not work here"),
        "{ci_output}"
    );
}
