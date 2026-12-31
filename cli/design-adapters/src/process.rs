//! Spawning, signalling, probing and finally replacing the process image.
//!
//! This module spawns by design, which is why `cli/pup.ron` scopes its
//! no-subprocess rule to the sibling `filesystem` and `environment` modules
//! rather than to the crate.
//!
//! Three properties of the spawned daemon are set explicitly rather than
//! inherited. It calls `setsid`, without which a Ctrl-C in an interactive
//! session kills the daemon mid-crawl. It redirects the child's streams to the
//! bootstrap log, keeping the daemon's chatter out of the caller's. And the
//! child's `pre_exec` sets the umask, so every file the daemon creates without
//! an explicit mode — notably screenshot output — lands `0600`.
//!
//! It is deliberately **not** a double fork. Both the kill-on-timeout and the
//! identity handoff need the daemon's own pid; `setsid` before `exec` preserves
//! it, while a double fork loses it, because the launcher never learns the
//! grandchild's.

use std::ffi::OsString;
use std::fmt::Write as _;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write as _;
use std::os::fd::AsRawFd as _;
use std::os::fd::FromRawFd as _;
use std::os::fd::OwnedFd;
use std::os::unix::fs::OpenOptionsExt as _;
use std::os::unix::fs::PermissionsExt as _;
use std::os::unix::process::CommandExt as _;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;

use design::executor::daemon_identity::ObservedDaemon;
use design::executor::daemon_identity::ObservedStartTime;
use design::executor::daemon_identity::RecordedStartTime;
use design::executor::handoff::Identity;
use design::executor::ports::BootstrapDiagnostics;
use design::executor::ports::ProcessControl;
use design::executor::ports::ProcessProbe;
use design::executor::ports::SpawnError;
use design::executor::ports::Spawner;

/// The mode every file the launcher and the daemon create inherits.
const OWNER_ONLY_UMASK: libc::mode_t = 0o077;

/// The only inherited variables the long-lived daemon spawn carries through:
/// the process basics and the caller's budgets for the daemon.
///
/// The spawn `env_clear`s and re-adds exactly these plus the explicit runtime
/// vars, so `ACCELERATOR_BROWSER_AUTH_HEADER` and `ACCELERATOR_BROWSER_LOCATION`
/// never reach the daemon's `/proc/<pid>/environ`. The daemon reads no
/// environment for auth — the client injects both per request into the loopback
/// body — so this asymmetry is deliberate: `ExecClient` keeps the caller's
/// environment (it must read both to inject them), the daemon does not.
const DAEMON_ENV_ALLOWLIST: &[&str] = &[
    "PATH",
    "HOME",
    "TMPDIR",
    "ACCELERATOR_PLAYWRIGHT_IDLE_MS",
    "ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS",
    "ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS",
];

/// The daemon's complete environment: the allowlisted base vars resolved from
/// what this process inherited, then the explicit runtime vars. Applied after
/// `env_clear`, so what this returns is exactly what the child inherits.
fn daemon_environment(
    inherited: impl Fn(&str) -> Option<OsString>,
    runtime: &[(String, String)],
) -> Vec<(OsString, OsString)> {
    let mut environment: Vec<(OsString, OsString)> = DAEMON_ENV_ALLOWLIST
        .iter()
        .filter_map(|name| {
            inherited(name).map(|value| (OsString::from(name), value))
        })
        .collect();
    for (name, value) in runtime {
        environment.push((OsString::from(name), OsString::from(value)));
    }
    environment
}

/// The descriptor the identity pipe's read end is placed on in the child.
///
/// A fixed number the child is told about by name, rather than an inherited
/// stdio slot, so nothing the daemon does to its own streams disturbs it.
pub const IDENTITY_FD: libc::c_int = 3;

const _: () = assert!(IDENTITY_FD < lease::LOWEST_LEASE_DESCRIPTOR);

/// The variable naming [`IDENTITY_FD`] to the child.
pub const IDENTITY_FD_VAR: &str = "ACCELERATOR_PLAYWRIGHT_IDENTITY_FD";

/// Liveness and start time, over the shared epoch read.
#[derive(Debug, Clone, Copy, Default)]
pub struct HostProbe;

impl ProcessProbe for HostProbe {
    fn observe(&self, pid: i32) -> ObservedDaemon {
        if !is_alive(pid) {
            return ObservedDaemon::Absent;
        }
        ObservedDaemon::Live(
            process::start_time(pid).map_or(
                ObservedStartTime::Unavailable,
                ObservedStartTime::Known,
            ),
        )
    }
}

/// `kill(pid, 0)`: permission-denied still proves the process exists.
fn is_alive(pid: i32) -> bool {
    if pid <= 0 {
        return false;
    }
    let result = unsafe { libc::kill(pid, 0) };
    if result == 0 {
        return true;
    }
    std::io::Error::last_os_error().raw_os_error() == Some(libc::EPERM)
}

/// SIGTERM, and only ever to the launcher's own just-spawned child.
///
/// Recovery never signals — see the reuse verdict — so nothing else reaches
/// this.
#[derive(Debug, Clone, Copy, Default)]
pub struct HostControl;

impl ProcessControl for HostControl {
    fn terminate(&self, pid: i32) {
        if pid > 0 {
            unsafe { libc::kill(pid, libc::SIGTERM) };
        }
    }

    fn has_ended(&self, pid: i32) -> bool {
        let mut status = 0;
        let reaped =
            unsafe { libc::waitpid(pid, &raw mut status, libc::WNOHANG) };
        let already_reaped = reaped == -1
            && std::io::Error::last_os_error().raw_os_error()
                == Some(libc::ECHILD);
        reaped == pid || already_reaped
    }
}

/// Everything the daemon spawn needs.
pub struct DaemonSpawner {
    /// The interpreter and script, plus the daemon subcommand and its flags.
    pub program: PathBuf,
    pub arguments: Vec<String>,
    /// Redirect target for the child's stdout and stderr.
    pub bootstrap_log: PathBuf,
    pub environment: Vec<(String, String)>,
}

impl Spawner for DaemonSpawner {
    fn spawn(&self) -> Result<Identity, SpawnError> {
        let log = self.prepare_bootstrap_log()?;
        let (read_end, write_end) = identity_pipe()?;

        let mut command = Command::new(&self.program);
        command.args(&self.arguments);
        command.stdin(std::process::Stdio::null());
        command
            .stdout(log.try_clone().map_err(failed("clone the log handle"))?);
        command.stderr(log);
        // Cleared then rebuilt from an allowlist, so the auth env the client
        // reads never rests in the long-lived daemon's environment.
        command.env_clear();
        for (name, value) in
            daemon_environment(|name| std::env::var_os(name), &self.environment)
        {
            command.env(name, value);
        }
        command.env(IDENTITY_FD_VAR, IDENTITY_FD.to_string());

        let read_fd = read_end.as_raw_fd();
        // Runs in the forked child, before exec, so only async-signal-safe
        // calls are permitted — which is why these are raw libc rather than a
        // safe wrapper.
        unsafe {
            command.pre_exec(move || {
                if libc::setsid() == -1 {
                    // Reported rather than fallen back to a double fork: a
                    // daemon in the caller's session dies with a Ctrl-C.
                    return Err(std::io::Error::last_os_error());
                }
                libc::umask(OWNER_ONLY_UMASK);
                inherit_as(read_fd, IDENTITY_FD)
            });
        }

        // The program is resolved from the driver tree and exists, so an
        // `execve` answering `ENOENT` names an absent dynamic loader rather
        // than a missing program — the distinguishable signal the launch state
        // machine maps to `loader-unresolvable`.
        let child = match command.spawn() {
            Ok(child) => child,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                return Err(SpawnError::NotFound);
            }
            Err(error) => {
                return Err(SpawnError::Failed(kernel::Error::Failed(
                    format!("could not spawn the daemon: {error}"),
                )));
            }
        };
        let pid = i32::try_from(child.id()).map_err(|_| {
            kernel::Error::Failed("daemon pid overflowed".into())
        })?;

        // The child's inherited copy of the write end closed at its own exec,
        // so once this scope drops ours no writable copy remains anywhere and
        // the daemon's read reaches EOF deterministically rather than blocking.
        drop(read_end);

        let identity = Identity {
            pid,
            // Observed with the same probe the reuse check will later use, so
            // the two can never disagree about what they are measuring.
            start_time: process::start_time(pid).map_or(
                RecordedStartTime::WriterUnavailable,
                RecordedStartTime::Probe,
            ),
            token: generate_token(),
        };
        hand_over(&identity, write_end)?;

        Ok(identity)
    }
}

impl DaemonSpawner {
    /// Truncated and `0600` before the daemon writes, so the timeout
    /// envelope's "check this log" points at *this* attempt's output rather
    /// than a previous one's.
    fn prepare_bootstrap_log(&self) -> Result<File, kernel::Error> {
        let log = OpenOptions::new()
            .create(true)
            .write(true)
            .truncate(true)
            .mode(0o600)
            .open(&self.bootstrap_log)
            .map_err(failed("open the bootstrap log"))?;
        // `mode` applies only when the file is created, so an existing log
        // keeps whatever permissions it had. The daemon's stderr lands here,
        // so a world-readable log is a disclosure route for anything it prints.
        log.set_permissions(std::fs::Permissions::from_mode(0o600))
            .map_err(failed("restrict the bootstrap log"))?;
        Ok(log)
    }
}

/// A broken pipe means that the child has ended. The launch sequence learns
/// that from the child itself, and then reads its log for the cause.
fn hand_over(
    identity: &Identity,
    mut write_end: File,
) -> Result<(), kernel::Error> {
    match write_end.write_all(identity.render().as_bytes()) {
        Err(error) if error.kind() == std::io::ErrorKind::BrokenPipe => Ok(()),
        written => written.map_err(failed("write the identity handoff")),
    }
}

/// The pipe carrying the identity record.
///
/// The write end is `O_CLOEXEC` from the start, so the child's inherited copy
/// closes as a side effect of the kernel performing `exec`, leaving the daemon
/// holding only the read side.
fn identity_pipe() -> Result<(OwnedFd, File), kernel::Error> {
    let mut ends: [libc::c_int; 2] = [-1, -1];
    // `pipe` rather than `pipe2`: Darwin has no `pipe2`, so the flag is set
    // afterwards. The window that opens in a multithreaded process does not
    // exist here — the launcher is single-threaded until it spawns.
    if unsafe { libc::pipe(ends.as_mut_ptr()) } != 0 {
        return Err(kernel::Error::Failed(format!(
            "could not create the identity pipe: {}",
            std::io::Error::last_os_error()
        )));
    }
    let read_end = unsafe { OwnedFd::from_raw_fd(ends[0]) };
    let write_end = unsafe { File::from_raw_fd(ends[1]) };
    for end in [read_end.as_raw_fd(), write_end.as_raw_fd()] {
        if unsafe { libc::fcntl(end, libc::F_SETFD, libc::FD_CLOEXEC) } == -1 {
            return Err(kernel::Error::Failed(format!(
                "could not close-on-exec the identity pipe: {}",
                std::io::Error::last_os_error()
            )));
        }
    }
    Ok((read_end, write_end))
}

/// Places `fd` on `target` with `FD_CLOEXEC` clear, so it survives `exec`.
///
/// `dup2` onto the descriptor itself is a no-op that leaves the flag set, so
/// the pipe landing on `target` — whenever it is the lowest free descriptor —
/// clears the flag in place instead. Only async-signal-safe calls, since this
/// runs between `fork` and `exec`.
fn inherit_as(fd: libc::c_int, target: libc::c_int) -> std::io::Result<()> {
    let placed = if fd == target {
        unsafe { libc::fcntl(fd, libc::F_SETFD, 0) }
    } else {
        unsafe { libc::dup2(fd, target) }
    };
    if placed == -1 {
        return Err(std::io::Error::last_os_error());
    }
    Ok(())
}

/// A 128-bit CSPRNG value, hex-encoded.
fn generate_token() -> String {
    use rand::TryRngCore as _;

    let mut bytes = [0u8; 16];
    // An OS entropy failure is not something to paper over with a weaker
    // source, so it panics rather than degrading a security control silently.
    // This is the one place a fallback would be worse than a crash.
    rand::rngs::OsRng
        .try_fill_bytes(&mut bytes)
        .unwrap_or_else(|error| {
            unreachable!("the OS refused to supply entropy: {error}")
        });

    bytes
        .iter()
        .fold(String::with_capacity(32), |mut hex, byte| {
            let _ = write!(hex, "{byte:02x}");
            hex
        })
}

fn failed(what: &'static str) -> impl FnOnce(std::io::Error) -> kernel::Error {
    move |error| kernel::Error::Failed(format!("could not {what}: {error}"))
}

/// Replaces the process image with the client, so its exit status, streams and
/// signal death *are* the launcher's with no forwarding logic.
///
/// The skill's error discrimination depends on that, and forwarding it by hand
/// would be a second place for the mapping to drift.
pub struct ExecClient {
    pub program: PathBuf,
    pub leading_arguments: Vec<String>,
    pub environment: Vec<(String, String)>,
}

impl design::executor::ports::RunClient for ExecClient {
    fn run(
        self: Box<Self>,
        arguments: &[String],
    ) -> Result<std::convert::Infallible, kernel::Error> {
        let mut command = Command::new(&self.program);
        command.args(&self.leading_arguments);
        command.args(arguments);
        // Meant for the user's own Node: ours may refuse to start with them.
        command.env_remove("NODE_OPTIONS");
        for (name, value) in &self.environment {
            command.env(name, value);
        }
        // `exec` only returns on failure.
        Err(kernel::Error::Failed(format!(
            "could not exec the executor client: {}",
            command.exec()
        )))
    }
}

/// Whether `path` names a readable directory, for the state-dir preflight.
#[must_use]
pub fn is_directory(path: &Path) -> bool {
    path.is_dir()
}

/// Reads the daemon's bootstrap log so a failed start can be classified.
///
/// The `DaemonSpawner` writes the same path `0600` and truncates it per
/// attempt, so what this returns is the current attempt's output.
pub struct BootstrapLog {
    pub path: PathBuf,
}

impl BootstrapDiagnostics for BootstrapLog {
    fn read_log(&self) -> Vec<String> {
        std::fs::read_to_string(&self.path)
            .map(|text| text.lines().map(str::to_owned).collect())
            .unwrap_or_default()
    }
}

#[cfg(test)]
#[allow(clippy::expect_used)]
mod tests {
    use std::ffi::OsString;
    use std::fs::File;
    use std::process::Command;
    use std::process::Stdio;
    use std::time::Duration;
    use std::time::Instant;

    use design::executor::ports::ProcessControl as _;
    use design::executor::ports::ProcessProbe as _;

    use super::daemon_environment;
    use super::generate_token;
    use super::hand_over;
    use super::identity_pipe;
    use super::inherit_as;
    use super::is_alive;
    use super::HostControl;
    use super::HostProbe;
    use design::executor::daemon_identity::ObservedDaemon;
    use design::executor::daemon_identity::ObservedStartTime;
    use design::executor::daemon_identity::RecordedStartTime;
    use design::executor::handoff::Identity;

    #[test]
    fn a_handoff_to_a_child_that_has_ended_is_no_failure() {
        let (read_end, write_end) = identity_pipe().expect("pipe");
        drop(read_end);
        let identity = Identity {
            pid: 1,
            start_time: RecordedStartTime::WriterUnavailable,
            token: "t".to_owned(),
        };

        hand_over(&identity, write_end).expect("handoff");
    }

    #[test]
    fn a_handoff_that_fails_for_another_reason_is_a_failure() {
        let unwritable = File::open("/dev/null").expect("open");
        let identity = Identity {
            pid: 1,
            start_time: RecordedStartTime::WriterUnavailable,
            token: "t".to_owned(),
        };

        assert!(hand_over(&identity, unwritable).is_err());
    }

    #[test]
    fn a_child_has_ended_only_once_it_ends_and_from_then_on() {
        let mut child = Command::new("/bin/cat")
            .stdin(Stdio::piped())
            .spawn()
            .expect("spawn");
        let pid = i32::try_from(child.id()).expect("pid");

        assert!(!HostControl.has_ended(pid), "it still runs");

        drop(child.stdin.take());
        let deadline = Instant::now() + Duration::from_secs(60);
        while !HostControl.has_ended(pid) {
            assert!(Instant::now() < deadline, "the child never ended");
            std::thread::sleep(Duration::from_millis(5));
        }
        assert!(HostControl.has_ended(pid), "it has ended for good");
        let _ = child.wait();
    }

    fn close_on_exec(fd: libc::c_int) -> bool {
        let flags = unsafe { libc::fcntl(fd, libc::F_GETFD) };
        assert_ne!(flags, -1, "fd {fd} is not open");
        flags & libc::FD_CLOEXEC != 0
    }

    #[test]
    fn a_descriptor_already_on_its_target_is_made_inheritable() {
        use std::os::fd::AsRawFd as _;

        let (read_end, _write_end) = identity_pipe().expect("pipe");
        let fd = read_end.as_raw_fd();
        assert!(close_on_exec(fd));

        inherit_as(fd, fd).expect("inherit in place");

        assert!(!close_on_exec(fd), "fd {fd} would close at exec");
    }

    #[test]
    fn a_descriptor_placed_on_another_target_is_inheritable_there() {
        use std::os::fd::AsRawFd as _;

        let (read_end, _write_end) = identity_pipe().expect("pipe");
        let (target, _target_write_end) = identity_pipe().expect("pipe");
        let target = target.as_raw_fd();

        inherit_as(read_end.as_raw_fd(), target).expect("inherit");

        assert!(!close_on_exec(target), "fd {target} would close at exec");
        assert!(close_on_exec(read_end.as_raw_fd()));
    }

    #[test]
    fn this_process_is_observed_live() {
        let me = i32::try_from(std::process::id()).unwrap_or(-1);
        let observed = HostProbe.observe(me);
        assert!(
            matches!(observed, ObservedDaemon::Live(_)),
            "got {observed:?}"
        );
    }

    /// The host can answer for a live process on both supported platforms, so
    /// the unavailable branch is a container concern rather than a normal one.
    #[test]
    #[cfg(any(target_os = "linux", target_os = "macos"))]
    fn a_live_process_reports_a_known_start_time() {
        let me = i32::try_from(std::process::id()).unwrap_or(-1);
        assert!(matches!(
            HostProbe.observe(me),
            ObservedDaemon::Live(ObservedStartTime::Known(_))
        ));
    }

    #[test]
    fn an_implausible_pid_is_absent() {
        for pid in [-1, 0] {
            assert_eq!(HostProbe.observe(pid), ObservedDaemon::Absent, "{pid}");
            assert!(!is_alive(pid), "{pid}");
        }
    }

    #[test]
    fn a_token_is_128_bits_of_lowercase_hex() {
        let token = generate_token();
        assert_eq!(token.len(), 32);
        assert!(
            token
                .bytes()
                .all(|byte| byte.is_ascii_digit()
                    || (b'a'..=b'f').contains(&byte))
        );
    }

    #[test]
    fn two_tokens_differ() {
        assert_ne!(generate_token(), generate_token());
    }

    fn inheriting(
        variables: &'static [(&'static str, &'static str)],
    ) -> impl Fn(&str) -> Option<OsString> {
        move |name| {
            variables
                .iter()
                .find(|(inherited, _)| *inherited == name)
                .map(|(_, value)| OsString::from(value))
        }
    }

    #[test]
    fn the_daemon_environment_carries_the_callers_daemon_budgets() {
        let environment = daemon_environment(
            inheriting(&[
                ("ACCELERATOR_PLAYWRIGHT_IDLE_MS", "1000"),
                ("ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS", "2000"),
                ("ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS", "3000"),
            ]),
            &[],
        );

        for budget in [
            ("ACCELERATOR_PLAYWRIGHT_IDLE_MS", "1000"),
            ("ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS", "2000"),
            ("ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS", "3000"),
        ] {
            assert!(
                environment.contains(&(
                    OsString::from(budget.0),
                    OsString::from(budget.1)
                )),
                "{budget:?} missing from {environment:?}"
            );
        }
    }

    #[test]
    fn a_daemon_budget_the_caller_did_not_set_is_absent() {
        let environment = daemon_environment(inheriting(&[]), &[]);

        assert!(
            !environment.iter().any(|(name, _)| name
                .to_string_lossy()
                .starts_with("ACCELERATOR_PLAYWRIGHT_")),
            "{environment:?}"
        );
    }

    /// The daemon's whole environment is this list (applied after `env_clear`),
    /// so proving no `ACCELERATOR_BROWSER_*` name appears in it proves neither
    /// the header nor the location can reach the daemon.
    #[test]
    fn the_daemon_environment_carries_no_browser_auth_variable() {
        let runtime = vec![(
            "ACCELERATOR_PLAYWRIGHT_STATE_DIR".to_owned(),
            "/tmp/state".to_owned(),
        )];
        let environment = daemon_environment(
            inheriting(&[
                ("ACCELERATOR_BROWSER_AUTH_HEADER", "Authorization: secret"),
                ("ACCELERATOR_BROWSER_LOCATION", "https://app.example.com/"),
            ]),
            &runtime,
        );
        let names: Vec<String> = environment
            .iter()
            .map(|(name, _)| name.to_string_lossy().into_owned())
            .collect();
        assert!(
            !names
                .iter()
                .any(|name| name.starts_with("ACCELERATOR_BROWSER_")),
            "{names:?}"
        );
        assert!(names
            .iter()
            .any(|name| name == "ACCELERATOR_PLAYWRIGHT_STATE_DIR"));
    }
}
