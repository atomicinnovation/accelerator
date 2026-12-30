#![cfg(target_os = "macos")]
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::net::{IpAddr, Ipv4Addr, Ipv6Addr};
use std::time::Duration;

use http_test_support::system_dns::{
    system_lookup, FamilyAnswer, RegisteredHost, SystemLookup,
};

const LONG_ENOUGH_TO_ANSWER: Duration = Duration::from_secs(3);

const IPV4_LOOPBACK: IpAddr = IpAddr::V4(Ipv4Addr::LOCALHOST);
const IPV6_LOOPBACK: IpAddr = IpAddr::V6(Ipv6Addr::LOCALHOST);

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
