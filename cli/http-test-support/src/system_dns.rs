//! What the system's own name lookup answers, observed through `dns-sd`.
#![allow(clippy::panic)]

use std::io::Read as _;
use std::net::IpAddr;
use std::path::Path;
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::thread;
use std::time::{Duration, Instant};

const DNS_SD: &str = "/usr/bin/dns-sd";

const UNRESTRICTED: &str = "(version 1)(allow default)";

/// The socket's path must be the one under `/private`: a rule for
/// `/var/run/mDNSResponder` is accepted and blocks nothing.
const WITHOUT_THE_DAEMON: &str = r#"
(version 1)
(allow default)
(deny network-outbound (literal "/private/var/run/mDNSResponder"))
"#;

/// A name that is always answered, with "no such record".
const CONTROL_NAME: &str = "accelerator-control.invalid";

const EXIT_POLL: Duration = Duration::from_millis(10);
const FIRST_REGISTRATION_LOOKUP: Duration = Duration::from_millis(250);
const REGISTRATION_LIMIT: Duration = Duration::from_secs(10);

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum FamilyAnswer {
    Addresses(Vec<IpAddr>),
    NoSuchRecord,
    Silent,
}

impl FamilyAnswer {
    fn includes(&self, address: IpAddr) -> bool {
        matches!(self, Self::Addresses(found) if found.contains(&address))
    }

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

impl SystemLookup {
    const fn has_silence(&self) -> bool {
        matches!(
            self,
            Self::Heard {
                ipv4: FamilyAnswer::Silent,
                ..
            } | Self::Heard {
                ipv6: FamilyAnswer::Silent,
                ..
            }
        )
    }

    fn includes(&self, addresses: &[IpAddr]) -> bool {
        let Self::Heard { ipv4, ipv6 } = self else {
            return false;
        };
        addresses
            .iter()
            .all(|address| ipv4.includes(*address) || ipv6.includes(*address))
    }
}

/// Asks the system for `name` in both address families and reports what it
/// had answered once `wait` has passed, or at once if it refused to look.
///
/// Panics if a family is silent and a control lookup over the same wait was
/// not answered either.
pub fn system_lookup(name: &str, wait: Duration) -> SystemLookup {
    controlled_answer(
        RunningTool::looking_up(name),
        RunningTool::looking_up(CONTROL_NAME),
        wait,
    )
}

fn controlled_answer(
    lookup: RunningTool,
    control: RunningTool,
    wait: Duration,
) -> SystemLookup {
    let answer = lookup.answer_after(wait);
    if answer.has_silence() {
        let control = control.answer_after(Duration::ZERO);
        assert!(
            matches!(control, SystemLookup::Heard { .. })
                && !control.has_silence(),
            "silence proves nothing: a control lookup of {CONTROL_NAME} over \
             the same {wait:?} got {control:?}"
        );
    }
    answer
}

/// A `.local` name that this machine alone answers for, until it is dropped.
pub struct RegisteredHost {
    name: String,
    registrations: Vec<RunningTool>,
}

impl RegisteredHost {
    #[must_use]
    pub fn at(addresses: &[IpAddr]) -> Self {
        let label = unique_label();
        let mut host = Self {
            name: format!("{label}.local"),
            registrations: Vec::new(),
        };
        for (index, address) in addresses.iter().enumerate() {
            host.register(&format!("{label}-{index}"), *address);
        }
        host.await_answers(addresses);
        host
    }

    #[must_use]
    pub fn name(&self) -> &str {
        &self.name
    }

    fn register(&mut self, service: &str, address: IpAddr) {
        self.registrations.push(RunningTool::start(&[
            "-lo",
            "-P",
            service,
            "_accelerator._tcp",
            "local",
            "9",
            &self.name,
            &address.to_string(),
        ]));
    }

    fn await_answers(&mut self, addresses: &[IpAddr]) {
        let heard = await_addresses(addresses, REGISTRATION_LIMIT, |wait| {
            RunningTool::looking_up(&self.name).answer_after(wait)
        });
        if let Err(last_answer) = heard {
            let registration_output = self.stop_registering();
            panic!(
                "{} was not answered within {REGISTRATION_LIMIT:?}\n\
                 last lookup: {last_answer:?}\n\
                 registering dns-sd: {registration_output}",
                self.name
            );
        }
    }

    fn stop_registering(&mut self) -> String {
        self.registrations
            .drain(..)
            .map(RunningTool::stop)
            .collect()
    }
}

/// Repeats `look_up`, for longer each time, until it finds `addresses`, or
/// returns the last answer once `limit` has passed. A lookup that ends early
/// is not repeated until its wait has passed.
fn await_addresses(
    addresses: &[IpAddr],
    limit: Duration,
    mut look_up: impl FnMut(Duration) -> SystemLookup,
) -> Result<(), SystemLookup> {
    let deadline = Instant::now() + limit;
    let mut wait = FIRST_REGISTRATION_LOOKUP;
    loop {
        let started = Instant::now();
        let answer = look_up(wait);
        if answer.includes(addresses) {
            return Ok(());
        }
        thread::sleep(wait.saturating_sub(started.elapsed()));
        let remaining = deadline.saturating_duration_since(Instant::now());
        if remaining.is_zero() {
            return Err(answer);
        }
        wait = (wait * 2).min(remaining);
    }
}

fn unique_label() -> String {
    static REGISTERED: AtomicUsize = AtomicUsize::new(0);
    let index = REGISTERED.fetch_add(1, Ordering::Relaxed);
    format!("accelerator-{}-{index}", std::process::id())
}

/// `program` in a sandbox that cannot reach the system's DNS daemon, or
/// `None`, with the reason printed, on a machine where no sandbox works.
///
/// Panics instead when `CI` is set, where a skipped test would go unnoticed.
#[must_use]
pub fn denied_the_daemon(program: &Path) -> Option<Command> {
    if let Err(reason) = sandboxing_works() {
        assert!(
            std::env::var_os("CI").is_none(),
            "sandbox-exec does not work here: {reason}"
        );
        eprintln!("skipped: sandbox-exec does not work here: {reason}");
        return None;
    }
    Some(sandboxed(WITHOUT_THE_DAEMON, program))
}

fn sandboxing_works() -> Result<(), String> {
    let trial = sandboxed(UNRESTRICTED, Path::new("/usr/bin/true"))
        .output()
        .map_err(|error| error.to_string())?;
    if trial.status.success() {
        Ok(())
    } else {
        Err(String::from_utf8_lossy(&trial.stderr).trim().to_owned())
    }
}

fn sandboxed(profile: &str, program: &Path) -> Command {
    let mut command = Command::new("/usr/bin/sandbox-exec");
    command.args(["-p", profile]).arg(program);
    command
}

struct RunningTool {
    process: Child,
}

impl RunningTool {
    fn looking_up(name: &str) -> Self {
        Self::start(&["-G", "v4v6", name])
    }

    fn start(arguments: &[&str]) -> Self {
        Self::run(Command::new(DNS_SD).args(arguments))
    }

    fn run(command: &mut Command) -> Self {
        let process = command
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .expect("start dns-sd");
        Self { process }
    }

    fn answer_after(mut self, wait: Duration) -> SystemLookup {
        let ended_by_itself = self.ends_within(wait);
        let output = self.stop();
        let answer = heard_in(&output);
        assert!(
            !ended_by_itself || matches!(answer, SystemLookup::Refused(_)),
            "dns-sd stopped without a refusal: {output}"
        );
        answer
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

    fn suspended_before_asking_for(name: &str) -> RunningTool {
        const SUSPEND_THEN_RUN: &str = r#"kill -STOP $$; exec "$0" "$@""#;
        RunningTool::run(Command::new("/bin/sh").args([
            "-c",
            SUSPEND_THEN_RUN,
            DNS_SD,
            "-G",
            "v4v6",
            name,
        ]))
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
    fn no_output_is_silence_from_both_families() {
        assert_eq!(
            heard_in(""),
            SystemLookup::Heard {
                ipv4: FamilyAnswer::Silent,
                ipv6: FamilyAnswer::Silent,
            }
        );
    }

    #[test]
    #[should_panic(expected = "silence proves nothing")]
    fn a_lookup_that_never_asked_is_not_mistaken_for_silence() {
        let _ = controlled_answer(
            suspended_before_asking_for("host.test"),
            suspended_before_asking_for(CONTROL_NAME),
            Duration::from_millis(100),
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
    fn a_refused_lookup_is_not_repeated_until_its_wait_has_passed() {
        let refused = SystemLookup::Refused(-65563);
        let limit = FIRST_REGISTRATION_LOOKUP * 2;
        let mut lookups = 0;

        let heard = await_addresses(&[], limit, |_| {
            lookups += 1;
            refused.clone()
        });

        assert_eq!(heard, Err(refused));
        assert!(lookups <= 2, "{lookups} lookups");
    }

    #[test]
    #[should_panic(expected = "unrecognised dns-sd answer")]
    fn an_answer_it_cannot_read_is_not_mistaken_for_silence() {
        let _ = heard("10:00:00.001  Add  2  0  host.test.  nonsense  240\n");
    }
}
