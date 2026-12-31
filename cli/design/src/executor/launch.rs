//! The launcher's sequence: reuse if we can, otherwise take the lock, re-check,
//! recover, spawn, wait for readiness, and hand the process image to the client.
//!
//! Two invariants are load-bearing here.
//!
//! **The pre-lock check is read-only.** The state's two files are written as
//! separate atomic renames, so a launcher reading between them — or racing a
//! daemon that has just written both — would judge a *live* daemon stale. Were
//! it free to delete outside the lock, two launchers starting concurrently
//! could orphan a healthy daemon and spawn a second, losing page state
//! mid-crawl. So the pre-lock check short-circuits on a hit or falls through,
//! and removal happens only under the lock.
//!
//! **The lock releases at launcher exit, on every path.** Holding it for the
//! daemon's lifetime would make a stale-start-time recovery while the daemon
//! still lives report `another-launcher-running` falsely.

use std::convert::Infallible;

use crate::executor::envelope::LauncherError;
use crate::executor::ports::BootstrapDiagnostics;
use crate::executor::ports::Clock;
use crate::executor::ports::Lock;
use crate::executor::ports::LockOutcome;
use crate::executor::ports::ProcessControl;
use crate::executor::ports::ProcessProbe;
use crate::executor::ports::RunClient;
use crate::executor::ports::SpawnError;
use crate::executor::ports::Spawner;
use crate::executor::ports::StateStore;
use crate::executor::reuse;
use crate::executor::reuse::Reuse;
use crate::runtime::bootstrap::classify_bootstrap_log;
use crate::runtime::downgrade::DowngradeReason;

/// How long the launcher waits for the daemon to publish its record.
pub const START_TIMEOUT_SECONDS: u64 = 30;

/// Everything the launch sequence needs from the outside world.
pub struct Launcher<'ports> {
    pub clock: &'ports dyn Clock,
    pub probe: &'ports dyn ProcessProbe,
    pub state: &'ports dyn StateStore,
    pub lock: &'ports dyn Lock,
    pub spawner: &'ports dyn Spawner,
    pub control: &'ports dyn ProcessControl,
    /// Reads the failed daemon's bootstrap log so a spawn that never became
    /// ready can be classified into a host-condition downgrade.
    pub diagnostics: &'ports dyn BootstrapDiagnostics,
    /// The path named by the start-failure envelopes, resolved through the path
    /// port rather than recomputed, so the envelope is byte-identical from any
    /// working directory.
    pub bootstrap_log: String,
}

/// Why the launcher did not reach the client.
#[derive(Debug)]
pub enum LaunchFailure {
    /// A launcher-level envelope: stderr, non-zero exit, three keys.
    Envelope(LauncherError),
    /// A host condition the caller renders as a downgrade and decides on: a
    /// code-only fallback for the default and hybrid crawlers, a hard failure
    /// for an explicit `--crawler runtime`.
    Downgrade(DowngradeReason),
    /// An internal failure with no envelope of its own.
    Failed(kernel::Error),
}

impl From<kernel::Error> for LaunchFailure {
    fn from(error: kernel::Error) -> Self {
        Self::Failed(error)
    }
}

enum Start {
    Ready,
    Ended,
    TimedOut,
}

impl<'ports> Launcher<'ports> {
    /// Runs `arguments` against a reused or freshly-spawned daemon.
    ///
    /// Returns only on failure: the success path hands the process image to
    /// `client`, which cannot come back.
    ///
    /// # Errors
    ///
    /// A [`LaunchFailure`] carrying either a launcher envelope or an internal
    /// error.
    pub fn launch(
        &self,
        arguments: &[String],
        client: Box<dyn RunClient + 'ports>,
    ) -> Result<Infallible, LaunchFailure> {
        if let Reuse::Reuse(_) = self.verdict() {
            return Self::hand_over(arguments, client);
        }

        if self.lock.acquire()? == LockOutcome::HeldByAnother {
            return Err(LaunchFailure::Envelope(
                LauncherError::AnotherLauncherRunning,
            ));
        }

        // Another launcher may have spawned the daemon between our read and
        // our acquisition, so the verdict is taken again — this time with the
        // authority to remove what it judges stale.
        if let Reuse::Reuse(_) = self.verdict() {
            self.lock.release();
            return Self::hand_over(arguments, client);
        }

        self.state.clear()?;
        self.state.clear_stop_reason()?;

        let identity = match self.spawner.spawn() {
            Ok(identity) => identity,
            // The program was resolved from the driver tree and exists, so an
            // `execve` answering `ENOENT` names an absent dynamic loader — the
            // relocated-loader case the pre-fetch probe's fail-open policy lets
            // through.
            Err(SpawnError::NotFound) => {
                self.lock.release();
                return Err(LaunchFailure::Downgrade(
                    DowngradeReason::LoaderUnresolvable,
                ));
            }
            Err(SpawnError::Failed(error)) => {
                self.lock.release();
                return Err(LaunchFailure::Failed(error));
            }
        };
        let bootstrap_log = self.bootstrap_log.clone();
        let failure = match self.await_start(identity.pid) {
            Start::Ready => {
                self.lock.release();
                return Self::hand_over(arguments, client);
            }
            // Not signalled: its pid may belong to another process by now.
            Start::Ended => LauncherError::DaemonEndedAtStart { bootstrap_log },
            Start::TimedOut => {
                self.control.terminate(identity.pid);
                LauncherError::DaemonStartTimeout { bootstrap_log }
            }
        };
        let failure = self.classify_start_failure(failure);
        self.lock.release();
        Err(failure)
    }

    /// A daemon that never became ready is either a host the loader diagnosed —
    /// too-old glibc or a missing shared library, read from the bootstrap log —
    /// or a failure the caller already handles. Only the two the loader names
    /// become downgrades; anything else keeps `failure`'s envelope, so an
    /// unrecognised failure is not guessed into a host condition.
    fn classify_start_failure(&self, failure: LauncherError) -> LaunchFailure {
        let lines = self.diagnostics.read_log();
        let borrowed: Vec<&str> = lines.iter().map(String::as_str).collect();
        match classify_bootstrap_log(&borrowed).reason {
            reason @ (DowngradeReason::GlibcTooOld
            | DowngradeReason::RuntimeLibrariesMissing) => {
                LaunchFailure::Downgrade(reason)
            }
            _ => LaunchFailure::Envelope(failure),
        }
    }

    fn verdict(&self) -> Reuse {
        let recorded = self.state.read();
        let observed = match recorded {
            crate::executor::RecordedState::Daemon(daemon) => {
                self.probe.observe(daemon.pid)
            }
            // Nothing to observe, and nothing a probe could tell us.
            _ => crate::executor::ObservedDaemon::Absent,
        };
        reuse::evaluate(recorded, observed)
    }

    /// Polls until the daemon's record appears, the daemon ends or the deadline
    /// passes.
    ///
    /// The deadline is arithmetic over an injected clock, so a timeout test
    /// costs no real time.
    fn await_start(&self, pid: i32) -> Start {
        let deadline = self.clock.now_seconds() + START_TIMEOUT_SECONDS;
        loop {
            if matches!(
                self.state.read(),
                crate::executor::RecordedState::Daemon(_)
            ) {
                return Start::Ready;
            }
            if self.control.has_ended(pid) {
                return Start::Ended;
            }
            if self.clock.now_seconds() >= deadline {
                return Start::TimedOut;
            }
            self.clock.sleep_poll_interval();
        }
    }

    /// Every caller releases the lock immediately before this: no destructor
    /// runs once the process image is replaced.
    fn hand_over(
        arguments: &[String],
        client: Box<dyn RunClient + 'ports>,
    ) -> Result<Infallible, LaunchFailure> {
        client.run(arguments).map_err(LaunchFailure::Failed)
    }
}

#[cfg(test)]
mod tests {
    use std::cell::Cell;
    use std::cell::RefCell;
    use std::collections::HashMap;
    use std::convert::Infallible;
    use std::path::PathBuf;
    use std::rc::Rc;

    use super::LaunchFailure;
    use super::Launcher;
    use super::START_TIMEOUT_SECONDS;
    use crate::executor::daemon_browser::DaemonBrowser;
    use crate::executor::daemon_identity::ObservedDaemon;
    use crate::executor::daemon_identity::ObservedStartTime;
    use crate::executor::daemon_identity::RecordedDaemon;
    use crate::executor::daemon_identity::RecordedStartTime;
    use crate::executor::daemon_identity::RecordedState;
    use crate::executor::envelope::LauncherError;
    use crate::executor::handoff::Identity;
    use crate::executor::ports::BootstrapDiagnostics;
    use crate::executor::ports::Clock;
    use crate::executor::ports::Lock;
    use crate::executor::ports::LockOutcome;
    use crate::executor::ports::ProcessControl;
    use crate::executor::ports::ProcessProbe;
    use crate::executor::ports::RunClient;
    use crate::executor::ports::SpawnError;
    use crate::executor::ports::Spawner;
    use crate::executor::ports::StateStore;
    use crate::runtime::downgrade::DowngradeReason;

    const LIVE_PID: i32 = 4242;

    /// Advances a second per poll, so a timeout is reached in bounded steps
    /// with no real sleeping.
    struct TickingClock {
        now: Cell<u64>,
    }

    impl Clock for TickingClock {
        fn now_seconds(&self) -> u64 {
            self.now.get()
        }
        fn sleep_poll_interval(&self) {
            self.now.set(self.now.get() + 1);
        }
    }

    struct FixedProbe(ObservedDaemon);

    impl ProcessProbe for FixedProbe {
        fn observe(&self, _pid: i32) -> ObservedDaemon {
            self.0
        }
    }

    /// Returns each queued state of the slot it serves in turn, repeating the
    /// last — enough to model "absent before the lock, present after" and
    /// "never becomes ready", and a warm daemon in another browser's slot.
    struct ScriptedStore {
        slots: RefCell<HashMap<DaemonBrowser, Vec<RecordedState>>>,
        serving: DaemonBrowser,
        cleared: Cell<usize>,
        stop_reason_cleared: Cell<usize>,
    }

    impl ScriptedStore {
        fn new(reads: Vec<RecordedState>) -> Self {
            Self {
                slots: RefCell::new(HashMap::from([(
                    DaemonBrowser::Bundled,
                    reads,
                )])),
                serving: DaemonBrowser::Bundled,
                cleared: Cell::new(0),
                stop_reason_cleared: Cell::new(0),
            }
        }

        fn slot(&self, browser: &DaemonBrowser) -> Vec<RecordedState> {
            self.slots
                .borrow()
                .get(browser)
                .cloned()
                .unwrap_or_default()
        }
    }

    impl StateStore for ScriptedStore {
        fn read(&self) -> RecordedState {
            let mut slots = self.slots.borrow_mut();
            let reads = slots.entry(self.serving.clone()).or_default();
            if reads.len() > 1 {
                reads.remove(0)
            } else {
                reads.first().copied().unwrap_or(RecordedState::None)
            }
        }
        fn clear(&self) -> Result<(), kernel::Error> {
            self.cleared.set(self.cleared.get() + 1);
            Ok(())
        }
        fn clear_stop_reason(&self) -> Result<(), kernel::Error> {
            self.stop_reason_cleared
                .set(self.stop_reason_cleared.get() + 1);
            Ok(())
        }
    }

    struct RecordingLock {
        outcome: LockOutcome,
        acquired: Cell<usize>,
        released: Rc<Cell<usize>>,
    }

    impl RecordingLock {
        fn free() -> Self {
            Self {
                outcome: LockOutcome::Acquired,
                acquired: Cell::new(0),
                released: Rc::new(Cell::new(0)),
            }
        }
        fn held() -> Self {
            Self {
                outcome: LockOutcome::HeldByAnother,
                acquired: Cell::new(0),
                released: Rc::new(Cell::new(0)),
            }
        }
    }

    impl Lock for RecordingLock {
        fn acquire(&self) -> Result<LockOutcome, kernel::Error> {
            self.acquired.set(self.acquired.get() + 1);
            Ok(self.outcome)
        }
        fn release(&self) {
            self.released.set(self.released.get() + 1);
        }
    }

    struct RecordingSpawner {
        spawns: Cell<usize>,
        not_found: bool,
    }

    impl Spawner for RecordingSpawner {
        fn spawn(&self) -> Result<Identity, SpawnError> {
            self.spawns.set(self.spawns.get() + 1);
            if self.not_found {
                return Err(SpawnError::NotFound);
            }
            Ok(Identity {
                pid: 9999,
                start_time: RecordedStartTime::Probe(1000),
                token: "t".to_owned(),
            })
        }
    }

    /// Returns whatever bootstrap-log lines a start-failure test scripts, so
    /// the classification runs over injected fixtures rather than a real log.
    struct FakeDiagnostics {
        lines: Vec<String>,
        lock_releases: Rc<Cell<usize>>,
        read_after_release: Cell<bool>,
    }

    impl BootstrapDiagnostics for FakeDiagnostics {
        fn read_log(&self) -> Vec<String> {
            self.read_after_release.set(self.lock_releases.get() > 0);
            self.lines.clone()
        }
    }

    struct RecordingControl {
        signalled: RefCell<Vec<i32>>,
        child_ended: bool,
    }

    impl ProcessControl for RecordingControl {
        fn terminate(&self, pid: i32) {
            self.signalled.borrow_mut().push(pid);
        }

        fn has_ended(&self, _pid: i32) -> bool {
            self.child_ended
        }
    }

    struct RecordingClient {
        ran: Rc<Cell<bool>>,
    }

    impl RunClient for RecordingClient {
        fn run(
            self: Box<Self>,
            _arguments: &[String],
        ) -> Result<Infallible, kernel::Error> {
            self.ran.set(true);
            Err(kernel::Error::Failed("client reached".to_owned()))
        }
    }

    struct Harness {
        clock: TickingClock,
        probe: FixedProbe,
        state: ScriptedStore,
        lock: RecordingLock,
        spawner: RecordingSpawner,
        control: RecordingControl,
        diagnostics: FakeDiagnostics,
    }

    impl Harness {
        fn new(
            reads: Vec<RecordedState>,
            observed: ObservedDaemon,
            lock: RecordingLock,
        ) -> Self {
            let lock_releases = Rc::clone(&lock.released);
            Self {
                clock: TickingClock { now: Cell::new(0) },
                probe: FixedProbe(observed),
                state: ScriptedStore::new(reads),
                lock,
                spawner: RecordingSpawner {
                    spawns: Cell::new(0),
                    not_found: false,
                },
                control: RecordingControl {
                    signalled: RefCell::new(Vec::new()),
                    child_ended: false,
                },
                diagnostics: FakeDiagnostics {
                    lines: Vec::new(),
                    lock_releases,
                    read_after_release: Cell::new(false),
                },
            }
        }

        /// A warm daemon in `warm`'s slot, and an executor whose vetted
        /// browser is `vetted`, whose own slot is empty until it spawns.
        fn after_a_browser_change(
            warm: DaemonBrowser,
            vetted: DaemonBrowser,
        ) -> Self {
            let mut harness =
                Self::new(Vec::new(), matching(), RecordingLock::free());
            harness.state.slots = RefCell::new(HashMap::from([
                (warm, vec![live_record()]),
                (
                    vetted.clone(),
                    vec![
                        RecordedState::None,
                        RecordedState::None,
                        live_record(),
                    ],
                ),
            ]));
            harness.state.serving = vetted;
            harness
        }

        fn spawn_not_found(mut self) -> Self {
            self.spawner.not_found = true;
            self
        }

        fn whose_daemon_ends_as_it_starts() -> Self {
            let mut harness = Self::new(
                vec![RecordedState::None],
                ObservedDaemon::Absent,
                RecordingLock::free(),
            );
            harness.control.child_ended = true;
            harness
        }

        fn with_bootstrap_lines(mut self, lines: &[&str]) -> Self {
            self.diagnostics.lines =
                lines.iter().map(|line| (*line).to_owned()).collect();
            self
        }

        fn launcher(&self) -> Launcher<'_> {
            Launcher {
                clock: &self.clock,
                probe: &self.probe,
                state: &self.state,
                lock: &self.lock,
                spawner: &self.spawner,
                control: &self.control,
                diagnostics: &self.diagnostics,
                bootstrap_log: "/state/server.bootstrap.log".to_owned(),
            }
        }
    }

    fn live_record() -> RecordedState {
        RecordedState::Daemon(RecordedDaemon {
            pid: LIVE_PID,
            start_time: RecordedStartTime::Probe(1000),
        })
    }

    fn matching() -> ObservedDaemon {
        ObservedDaemon::Live(ObservedStartTime::Known(1000))
    }

    /// Runs the sequence and reports both the outcome and whether the client
    /// was reached, which is the observable the reuse and refusal paths differ
    /// on.
    fn run(harness: &Harness) -> (Result<Infallible, LaunchFailure>, bool) {
        let ran = Rc::new(Cell::new(false));
        let client: Box<dyn RunClient> = Box::new(RecordingClient {
            ran: Rc::clone(&ran),
        });
        let outcome = harness.launcher().launch(&["ping".to_owned()], client);
        (outcome, ran.get())
    }

    /// Warm reuse: no lock taken, no spawn, straight to the client.
    #[test]
    fn a_reusable_daemon_is_reached_without_taking_the_lock() {
        let harness = Harness::new(
            vec![live_record()],
            matching(),
            RecordingLock::free(),
        );

        let (outcome, ran) = run(&harness);
        assert!(matches!(outcome, Err(LaunchFailure::Failed(_))));
        assert!(ran, "the client must be reached");
        assert_eq!(harness.lock.acquired.get(), 0);
        assert_eq!(harness.spawner.spawns.get(), 0);
        assert_eq!(
            harness.state.cleared.get(),
            0,
            "the pre-lock path must never remove state"
        );
    }

    /// Cold start: lock, clear, spawn, wait, release, client.
    #[test]
    fn a_cold_start_spawns_once_and_releases_the_lock() {
        // Absent for the pre-lock read and the under-lock re-check, then
        // present once the daemon publishes.
        let harness = Harness::new(
            vec![RecordedState::None, RecordedState::None, live_record()],
            matching(),
            RecordingLock::free(),
        );

        let (outcome, ran) = run(&harness);
        assert!(matches!(outcome, Err(LaunchFailure::Failed(_))));
        assert!(ran);
        assert_eq!(harness.lock.acquired.get(), 1);
        assert_eq!(harness.spawner.spawns.get(), 1);
        assert_eq!(harness.lock.released.get(), 1);
        assert!(harness.control.signalled.borrow().is_empty());
    }

    /// A stale record is removed only under the lock, and the previous
    /// daemon's stop reason goes with it so a failed start is not read as a
    /// completed shutdown.
    #[test]
    fn recovery_clears_the_record_and_the_stale_stop_reason_under_the_lock() {
        let harness = Harness::new(
            vec![live_record(), live_record(), live_record()],
            ObservedDaemon::Absent,
            RecordingLock::free(),
        );

        let _ = run(&harness);
        assert_eq!(harness.state.cleared.get(), 1);
        assert_eq!(harness.state.stop_reason_cleared.get(), 1);
    }

    /// The PID-recycle case reaches recovery, and signals nothing on the way.
    #[test]
    fn a_recycled_pid_recovers_without_signalling_the_live_process() {
        let harness = Harness::new(
            vec![live_record(), live_record(), live_record()],
            ObservedDaemon::Live(ObservedStartTime::Known(9999)),
            RecordingLock::free(),
        );

        let _ = run(&harness);
        assert_eq!(harness.spawner.spawns.get(), 1);
        assert!(
            !harness.control.signalled.borrow().contains(&LIVE_PID),
            "the process now holding the recorded pid must not be signalled"
        );
    }

    #[test]
    fn the_loser_of_a_contended_lock_reports_another_launcher_running(
    ) -> Result<(), String> {
        let harness = Harness::new(
            vec![RecordedState::None],
            ObservedDaemon::Absent,
            RecordingLock::held(),
        );

        let (outcome, ran) = run(&harness);
        let Err(LaunchFailure::Envelope(error)) = outcome else {
            return Err("expected an envelope".to_owned());
        };
        assert_eq!(error, LauncherError::AnotherLauncherRunning);
        assert!(!ran, "the client must not be reached");
        assert_eq!(harness.spawner.spawns.get(), 0);
        Ok(())
    }

    /// A daemon spawned between our read and our acquisition is reused rather
    /// than duplicated — and the lock is released before the handover.
    #[test]
    fn a_daemon_that_appears_under_the_lock_is_reused_not_duplicated() {
        let harness = Harness::new(
            vec![RecordedState::None, live_record()],
            matching(),
            RecordingLock::free(),
        );

        let _ = run(&harness);
        assert_eq!(harness.spawner.spawns.get(), 0, "no second daemon");
        assert_eq!(harness.lock.released.get(), 1);
        assert_eq!(harness.state.cleared.get(), 0);
    }

    /// A daemon that never publishes is killed, the lock released, and the
    /// timeout envelope names the bootstrap log.
    #[test]
    fn a_daemon_that_never_becomes_ready_is_killed_and_reported(
    ) -> Result<(), String> {
        let harness = Harness::new(
            vec![RecordedState::None],
            ObservedDaemon::Absent,
            RecordingLock::free(),
        );

        let (outcome, ran) = run(&harness);
        let Err(LaunchFailure::Envelope(error)) = outcome else {
            return Err("expected an envelope".to_owned());
        };
        assert_eq!(
            error,
            LauncherError::DaemonStartTimeout {
                bootstrap_log: "/state/server.bootstrap.log".to_owned()
            }
        );
        assert_eq!(
            *harness.control.signalled.borrow(),
            vec![9999],
            "the launcher's own just-spawned child is the only thing signalled"
        );
        assert_eq!(harness.lock.released.get(), 1);
        assert!(!ran);
        assert!(
            harness.clock.now_seconds() >= START_TIMEOUT_SECONDS,
            "the deadline must be reached by clock arithmetic, not sleeping"
        );
        Ok(())
    }

    /// A program that exists but whose `execve` answers `ENOENT` — an absent
    /// dynamic loader — downgrades to `loader-unresolvable` rather than being
    /// reported as an internal failure.
    #[test]
    fn a_not_found_spawn_downgrades_to_loader_unresolvable(
    ) -> Result<(), String> {
        let harness = Harness::new(
            vec![RecordedState::None, RecordedState::None],
            ObservedDaemon::Absent,
            RecordingLock::free(),
        )
        .spawn_not_found();

        let (outcome, ran) = run(&harness);
        let Err(LaunchFailure::Downgrade(reason)) = outcome else {
            return Err(format!("expected a downgrade, got {outcome:?}"));
        };
        assert_eq!(reason, DowngradeReason::LoaderUnresolvable);
        assert!(!ran, "the client must not be reached");
        assert_eq!(harness.lock.released.get(), 1);
        Ok(())
    }

    /// A daemon that dies with a glibc-version error in its bootstrap log
    /// downgrades to `glibc-too-old` rather than the generic timeout.
    #[test]
    fn a_glibc_error_in_the_log_downgrades_to_glibc_too_old(
    ) -> Result<(), String> {
        let harness = Harness::new(
            vec![RecordedState::None],
            ObservedDaemon::Absent,
            RecordingLock::free(),
        )
        .with_bootstrap_lines(&[
            "/cache/node: /lib/x86_64-linux-gnu/libm.so.6: version \
             `GLIBC_2.34' not found (required by /cache/node)",
        ]);

        let (outcome, _) = run(&harness);
        let Err(LaunchFailure::Downgrade(reason)) = outcome else {
            return Err(format!("expected a downgrade, got {outcome:?}"));
        };
        assert_eq!(reason, DowngradeReason::GlibcTooOld);
        Ok(())
    }

    /// A missing shared library in the log downgrades to
    /// `runtime-libraries-missing`.
    #[test]
    fn a_missing_library_in_the_log_downgrades() -> Result<(), String> {
        let harness = Harness::new(
            vec![RecordedState::None],
            ObservedDaemon::Absent,
            RecordingLock::free(),
        )
        .with_bootstrap_lines(&[
            "chrome-headless-shell: error while loading shared libraries: \
             libnss3.so: cannot open shared object file: No such file",
        ]);

        let (outcome, _) = run(&harness);
        let Err(LaunchFailure::Downgrade(reason)) = outcome else {
            return Err(format!("expected a downgrade, got {outcome:?}"));
        };
        assert_eq!(reason, DowngradeReason::RuntimeLibrariesMissing);
        Ok(())
    }

    /// An unrecognised failure keeps the timeout envelope — the classifier does
    /// not guess a host condition from output it cannot read.
    #[test]
    fn an_unrecognised_start_failure_keeps_the_timeout_envelope(
    ) -> Result<(), String> {
        let harness = Harness::new(
            vec![RecordedState::None],
            ObservedDaemon::Absent,
            RecordingLock::free(),
        )
        .with_bootstrap_lines(&["daemon exited with code 1", "no idea why"]);

        let (outcome, _) = run(&harness);
        let Err(LaunchFailure::Envelope(LauncherError::DaemonStartTimeout {
            ..
        })) = outcome
        else {
            return Err(format!(
                "expected a timeout envelope, got {outcome:?}"
            ));
        };
        Ok(())
    }

    #[test]
    fn a_daemon_that_ended_is_classified_at_once_and_never_signalled(
    ) -> Result<(), String> {
        let harness = Harness::whose_daemon_ends_as_it_starts()
            .with_bootstrap_lines(&[
                "/cache/node: error while loading shared libraries: \
                 libatomic.so.1: cannot open shared object file: No such file",
            ]);

        let (outcome, ran) = run(&harness);
        let Err(LaunchFailure::Downgrade(reason)) = outcome else {
            return Err(format!("expected a downgrade, got {outcome:?}"));
        };
        assert_eq!(reason, DowngradeReason::RuntimeLibrariesMissing);
        assert_eq!(harness.clock.now_seconds(), 0, "it waited");
        assert!(harness.control.signalled.borrow().is_empty());
        assert_eq!(harness.lock.released.get(), 1);
        assert!(!ran, "the client must not be reached");
        Ok(())
    }

    #[test]
    fn a_daemon_that_ended_for_an_unknown_reason_is_reported_with_its_log(
    ) -> Result<(), String> {
        let harness = Harness::whose_daemon_ends_as_it_starts()
            .with_bootstrap_lines(&["dyld[1]: Symbol not found: _something"]);

        let (outcome, _) = run(&harness);
        let Err(LaunchFailure::Envelope(error)) = outcome else {
            return Err(format!("expected an envelope, got {outcome:?}"));
        };
        assert_eq!(
            error,
            LauncherError::DaemonEndedAtStart {
                bootstrap_log: "/state/server.bootstrap.log".to_owned()
            }
        );
        Ok(())
    }

    /// The next launcher empties the log as soon as it holds the lock.
    #[test]
    fn a_failed_start_is_classified_before_the_lock_is_released() {
        let never_ready = Harness::new(
            vec![RecordedState::None],
            ObservedDaemon::Absent,
            RecordingLock::free(),
        );
        for harness in [Harness::whose_daemon_ends_as_it_starts(), never_ready]
        {
            let (outcome, _) = run(&harness);

            assert!(matches!(outcome, Err(LaunchFailure::Envelope(_))));
            assert!(!harness.diagnostics.read_after_release.get());
            assert_eq!(harness.lock.released.get(), 1);
        }
    }

    #[test]
    fn a_daemon_that_published_its_record_is_ready_even_if_it_then_ended() {
        let mut harness = Harness::new(
            vec![RecordedState::None, RecordedState::None, live_record()],
            matching(),
            RecordingLock::free(),
        );
        harness.control.child_ended = true;

        let (_, ran) = run(&harness);
        assert!(ran, "the client must be reached");
    }

    /// A browser change is served by a daemon of its own: the previous
    /// browser's daemon is never reused, signalled or cleared, and idles out.
    #[test]
    fn a_daemon_in_another_browsers_slot_is_invisible() {
        let chrome = DaemonBrowser::Custom(PathBuf::from("/opt/chrome"));
        let chromium = DaemonBrowser::Custom(PathBuf::from("/opt/chromium"));
        for (warm, vetted) in [
            (DaemonBrowser::Bundled, chrome.clone()),
            (chrome.clone(), DaemonBrowser::Bundled),
            (chrome, chromium),
        ] {
            let harness =
                Harness::after_a_browser_change(warm.clone(), vetted.clone());

            let (_, ran) = run(&harness);
            assert!(ran, "{warm:?} to {vetted:?}");
            assert_eq!(
                harness.spawner.spawns.get(),
                1,
                "{warm:?} to {vetted:?}"
            );
            assert!(
                harness.control.signalled.borrow().is_empty(),
                "{warm:?} to {vetted:?}"
            );
            assert_eq!(
                harness.state.slot(&warm),
                vec![live_record()],
                "{warm:?} to {vetted:?}"
            );
        }
    }
}
