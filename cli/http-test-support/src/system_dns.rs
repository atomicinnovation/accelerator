//! What the system's own name lookup answers, observed through `dns-sd`.
#![allow(clippy::panic)]

use std::io::Read as _;
use std::net::IpAddr;
use std::process::{Child, Command, Stdio};
use std::thread;
use std::time::{Duration, Instant};

const DNS_SD: &str = "/usr/bin/dns-sd";
const EXIT_POLL: Duration = Duration::from_millis(10);

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum FamilyAnswer {
    Addresses(Vec<IpAddr>),
    NoSuchRecord,
    Silent,
}

impl FamilyAnswer {
    fn hear(&mut self, report: &Report) {
        let mut addresses = match std::mem::replace(self, Self::Silent) {
            Self::Addresses(addresses) => addresses,
            Self::NoSuchRecord | Self::Silent => Vec::new(),
        };
        match report.change {
            Change::Added => addresses.push(report.address),
            Change::Withdrawn => {
                addresses.retain(|address| *address != report.address);
            }
            Change::ReportedAbsent => {
                *self = Self::NoSuchRecord;
                return;
            }
        }
        if !addresses.is_empty() {
            *self = Self::Addresses(addresses);
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum SystemLookup {
    Heard {
        ipv4: FamilyAnswer,
        ipv6: FamilyAnswer,
    },
    Refused(i32),
}

/// Asks the system for `name` in both address families and reports what it
/// had answered once `wait` has passed, or at once if it refused to look.
pub fn system_lookup(name: &str, wait: Duration) -> SystemLookup {
    let mut lookup = RunningTool::start(&["-G", "v4v6", name]);
    let ended_by_itself = lookup.ends_within(wait);
    let output = lookup.stop();
    let answer = heard_in(&output);
    assert!(
        !ended_by_itself || matches!(answer, SystemLookup::Refused(_)),
        "dns-sd stopped without a refusal: {output}"
    );
    answer
}

struct RunningTool {
    process: Child,
}

impl RunningTool {
    fn start(arguments: &[&str]) -> Self {
        let process = Command::new(DNS_SD)
            .args(arguments)
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .expect("start dns-sd");
        Self { process }
    }

    fn ends_within(&mut self, wait: Duration) -> bool {
        let deadline = Instant::now() + wait;
        while !self.has_ended() {
            if Instant::now() >= deadline {
                return false;
            }
            thread::sleep(EXIT_POLL);
        }
        true
    }

    fn has_ended(&mut self) -> bool {
        self.process.try_wait().expect("observe dns-sd").is_some()
    }

    fn stop(mut self) -> String {
        let answers = self.process.stdout.take().expect("its answers");
        let errors = self.process.stderr.take().expect("its errors");
        drop(self);
        let mut output = String::new();
        answers
            .chain(errors)
            .read_to_string(&mut output)
            .expect("read the dns-sd output");
        output
    }
}

impl Drop for RunningTool {
    fn drop(&mut self) {
        let _ = self.process.kill();
        let _ = self.process.wait();
    }
}

fn heard_in(output: &str) -> SystemLookup {
    if let Some(code) = refusal_in(output) {
        return SystemLookup::Refused(code);
    }
    let mut ipv4 = FamilyAnswer::Silent;
    let mut ipv6 = FamilyAnswer::Silent;
    for line in output.lines() {
        let Some(report) = Report::in_line(line) else {
            continue;
        };
        let family = if report.address.is_ipv4() {
            &mut ipv4
        } else {
            &mut ipv6
        };
        family.hear(&report);
    }
    SystemLookup::Heard { ipv4, ipv6 }
}

fn refusal_in(output: &str) -> Option<i32> {
    let (_, reason) = output.split_once(" failed ")?;
    reason.split_whitespace().next()?.parse().ok()
}

enum Change {
    Added,
    Withdrawn,
    ReportedAbsent,
}

struct Report {
    change: Change,
    address: IpAddr,
}

impl Report {
    fn in_line(line: &str) -> Option<Self> {
        let mut columns = line.split_whitespace().skip(1);
        let added = match columns.next()? {
            "Add" => true,
            "Rmv" => false,
            _ => return None,
        };
        let address = columns
            .nth(3)
            .and_then(|printed| printed.split('%').next())
            .and_then(|address| address.parse().ok());
        let trailer = columns.skip(1).collect::<Vec<_>>().join(" ");
        let change = match (added, trailer.as_str()) {
            (true, "") => Some(Change::Added),
            (false, "") => Some(Change::Withdrawn),
            (_, "No Such Record") => Some(Change::ReportedAbsent),
            _ => None,
        };
        let (Some(change), Some(address)) = (change, address) else {
            panic!("unrecognised dns-sd answer: {line}");
        };
        Some(Self { change, address })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const BANNER: &str = "\
DATE: ---Mon 01 Jan 2024---
10:00:00.000  ...STARTING...
Timestamp     A/R  Flags         IF  Hostname      Address      TTL
";

    fn heard(lines: &str) -> SystemLookup {
        heard_in(&format!("{BANNER}{lines}"))
    }

    fn addresses(addresses: &[&str]) -> FamilyAnswer {
        FamilyAnswer::Addresses(
            addresses
                .iter()
                .map(|address| address.parse().expect("an address"))
                .collect(),
        )
    }

    #[test]
    fn a_banner_alone_is_silence_from_both_families() {
        assert_eq!(
            heard(""),
            SystemLookup::Heard {
                ipv4: FamilyAnswer::Silent,
                ipv6: FamilyAnswer::Silent,
            }
        );
    }

    #[test]
    fn an_ipv6_address_is_read_without_its_interface_suffix() {
        assert_eq!(
            heard(
                "10:00:00.001  Add  2  0  host.test.  \
                 FE80:0000:0000:0000:0000:0000:0000:0001%<0>  240\n"
            ),
            SystemLookup::Heard {
                ipv4: FamilyAnswer::Silent,
                ipv6: addresses(&["fe80::1"]),
            }
        );
    }

    #[test]
    fn every_address_of_a_family_is_kept() {
        assert_eq!(
            heard(
                "10:00:00.001  Add  3  0  host.test.  198.51.100.1  240\n\
                 10:00:00.002  Add  2  0  host.test.  198.51.100.2  240\n"
            ),
            SystemLookup::Heard {
                ipv4: addresses(&["198.51.100.1", "198.51.100.2"]),
                ipv6: FamilyAnswer::Silent,
            }
        );
    }

    #[test]
    fn a_negative_answer_is_not_the_zero_address_it_is_printed_with() {
        assert_eq!(
            heard(
                "10:00:00.001  Add  2  0  host.test.  198.51.100.1  240\n\
                 10:00:00.002  Add  2  0  host.test.  \
                 0000:0000:0000:0000:0000:0000:0000:0000%<0>  108002   \
                 No Such Record\n"
            ),
            SystemLookup::Heard {
                ipv4: addresses(&["198.51.100.1"]),
                ipv6: FamilyAnswer::NoSuchRecord,
            }
        );
    }

    #[test]
    fn a_withdrawn_address_is_dropped() {
        assert_eq!(
            heard(
                "10:00:00.001  Add  3  0  host.test.  198.51.100.1  240\n\
                 10:00:00.002  Add  2  0  host.test.  198.51.100.2  240\n\
                 10:00:00.003  Rmv  0  0  host.test.  198.51.100.1  0\n"
            ),
            SystemLookup::Heard {
                ipv4: addresses(&["198.51.100.2"]),
                ipv6: FamilyAnswer::Silent,
            }
        );
    }

    #[test]
    fn a_failure_to_start_is_a_refusal_with_the_daemons_code() {
        assert_eq!(
            heard_in(
                "DNSServiceGetAddrInfo failed -65563 (Service Not Running)\n"
            ),
            SystemLookup::Refused(-65563)
        );
    }

    #[test]
    #[should_panic(expected = "unrecognised dns-sd answer")]
    fn an_answer_it_cannot_read_is_not_mistaken_for_silence() {
        let _ = heard("10:00:00.001  Add  2  0  host.test.  nonsense  240\n");
    }
}
