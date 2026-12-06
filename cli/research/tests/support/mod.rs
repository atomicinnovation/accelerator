#![allow(dead_code)]

use std::cell::Cell;
use std::cell::RefCell;
use std::collections::VecDeque;
use std::rc::Rc;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;

use research::sources::arxiv::Entry;
use research::sources::arxiv::RawVersion;
use research::sources::classify::Reason;
use research::sources::classify::Received;
use research::sources::classify::Response;
use research::sources::openalex::Work;
use research::sources::pacing::Pacing;
use research::sources::ports::ArxivDecoder;
use research::sources::ports::Attempted;
use research::sources::ports::Clock;
use research::sources::ports::ConfirmationCache;
use research::sources::ports::Contention;
use research::sources::ports::ContentionLog;
use research::sources::ports::DecodeFailure;
use research::sources::ports::OpenAlexDecoder;
use research::sources::ports::PacingGate;
use research::sources::ports::ServingTurn;
use research::sources::ports::Transport;
use research::sources::ports::WaitTooLong;
use research::sources::queue::Binding;
use research::sources::queue::Joining;
use research::sources::queue::Place;
use research::sources::queue::Position;
use research::sources::queue::Provenance;
use research::sources::queue::Queue;
use research::sources::queue::ServiceQueue;
use research::sources::queue::Standing;
use research::sources::queue::Ticket;
use research::sources::queue::TicketRejection;
use research::sources::request::ArxivId;
use research::sources::request::UpstreamRequest;
use research::sources::schedule::Deadline;
use research::sources::service::Service;

/// A queue of `standings`, beside the tickets whose records could not be
/// parsed.
pub const fn queue_of<B: Binding>(
    standings: Vec<Standing<B>>,
    unparsed: Vec<Ticket>,
) -> Queue<B> {
    Queue::new(standings, unparsed, Vec::new())
}

/// A queue of `standings` that also knows tickets other queues issued.
pub const fn queue_with_foreign<B: Binding>(
    standings: Vec<Standing<B>>,
    foreign: Vec<(Ticket, Provenance)>,
) -> Queue<B> {
    Queue::new(standings, Vec::new(), foreign)
}

pub const fn secs(seconds: u64) -> Duration {
    Duration::from_secs(seconds)
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Event {
    Slept(Duration),
    Served,
    Attempt,
    Released,
    SteppedAside,
    Left,
}

/// One ordered log several doubles write to, so a test can assert how their
/// events interleave.
#[derive(Clone, Default)]
pub struct Timeline(Rc<RefCell<Vec<Event>>>);

impl Timeline {
    pub fn push(&self, event: Event) {
        self.0.borrow_mut().push(event);
    }

    pub fn events(&self) -> Vec<Event> {
        self.0.borrow().clone()
    }
}

/// A virtual timeline: sleeping advances it instead of waiting, and every
/// wait is recorded.
pub struct RecordingClock {
    origin: Instant,
    wall_origin: SystemTime,
    elapsed: Cell<Duration>,
    slept: RefCell<Vec<Duration>>,
    timeline: Timeline,
}

impl RecordingClock {
    pub fn new() -> Self {
        Self::on(Timeline::default())
    }

    pub fn on(timeline: Timeline) -> Self {
        Self {
            origin: Instant::now(),
            wall_origin: SystemTime::UNIX_EPOCH + secs(1_800_000_000),
            elapsed: Cell::new(Duration::ZERO),
            slept: RefCell::new(Vec::new()),
            timeline,
        }
    }

    /// Spends the deadline down so only `left` of it remains.
    pub fn leaving(&self, left: Duration) {
        self.advance(secs(100) - left);
    }

    pub fn advance(&self, by: Duration) {
        self.elapsed.set(self.elapsed.get() + by);
    }

    pub fn slept(&self) -> Vec<Duration> {
        self.slept.borrow().clone()
    }

    pub fn wall_at(&self, offset: Duration) -> SystemTime {
        self.wall_origin + offset
    }

    pub fn instant_at(&self, offset: Duration) -> Instant {
        self.origin + offset
    }

    pub fn deadline(&self) -> Deadline {
        Deadline::starting(self.origin, secs(100), secs(30))
    }
}

impl Clock for RecordingClock {
    fn now(&self) -> Instant {
        self.origin + self.elapsed.get()
    }

    fn wall_now(&self) -> SystemTime {
        self.wall_origin + self.elapsed.get()
    }

    fn sleep(&self, duration: Duration) {
        self.slept.borrow_mut().push(duration);
        self.timeline.push(Event::Slept(duration));
        self.advance(duration);
    }
}

/// Answers each request with the next scripted response, repeating the last
/// once the script runs out, and advances the clock by how long each took.
pub struct ScriptedTransport<'a> {
    clock: &'a RecordingClock,
    script: RefCell<VecDeque<(Response, Duration)>>,
    last: RefCell<Option<(Response, Duration)>>,
    sent: RefCell<Vec<UpstreamRequest>>,
}

impl<'a> ScriptedTransport<'a> {
    pub fn new(
        clock: &'a RecordingClock,
        script: Vec<(Response, Duration)>,
    ) -> Self {
        Self {
            clock,
            script: RefCell::new(script.into()),
            last: RefCell::new(None),
            sent: RefCell::new(Vec::new()),
        }
    }

    pub fn immediate(
        clock: &'a RecordingClock,
        responses: Vec<Response>,
    ) -> Self {
        Self::new(
            clock,
            responses
                .into_iter()
                .map(|response| (response, Duration::ZERO))
                .collect(),
        )
    }

    pub fn hits(&self) -> usize {
        self.sent.borrow().len()
    }

    pub fn urls(&self) -> Vec<String> {
        self.sent
            .borrow()
            .iter()
            .map(|request| request.url().to_owned())
            .collect()
    }

    pub fn bearers(&self) -> Vec<Option<String>> {
        self.sent
            .borrow()
            .iter()
            .map(|request| request.bearer().map(str::to_owned))
            .collect()
    }
}

impl Transport for ScriptedTransport<'_> {
    fn send(&self, request: &UpstreamRequest) -> Response {
        self.sent.borrow_mut().push(request.clone());
        if let Some(step) = self.script.borrow_mut().pop_front() {
            *self.last.borrow_mut() = Some(step);
        }
        let (response, took) = self
            .last
            .borrow()
            .clone()
            .unwrap_or((Response::ConnectionFailed, Duration::ZERO));
        self.clock.advance(took);
        response
    }
}

pub fn status(code: u16) -> Response {
    Response::Received(Received::status(code))
}

pub fn body(content: &[u8]) -> Response {
    Response::Received(Received {
        body: content.to_vec(),
        ..Received::status(200)
    })
}

pub fn retry_after(code: u16, seconds: u64) -> Response {
    Response::Received(Received {
        retry_after: Some(secs(seconds)),
        ..Received::status(code)
    })
}

/// Serves a turn at once unless scripted to stay busy, runs every attempt
/// unless scripted to refuse one, and records each deferral the domain asks
/// it to persist.
pub struct RecordingGate {
    pacing: Pacing,
    busy_for: Cell<usize>,
    refuse_from_attempt: Option<usize>,
    turns: Cell<usize>,
    attempts: Cell<usize>,
    deferrals: RefCell<Vec<Option<SystemTime>>>,
    serving: Cell<bool>,
    timeline: Timeline,
}

impl Default for RecordingGate {
    fn default() -> Self {
        Self {
            pacing: Pacing::UNPACED,
            busy_for: Cell::default(),
            refuse_from_attempt: None,
            turns: Cell::default(),
            attempts: Cell::default(),
            deferrals: RefCell::default(),
            serving: Cell::default(),
            timeline: Timeline::default(),
        }
    }
}

impl RecordingGate {
    pub fn on(timeline: Timeline) -> Self {
        Self {
            timeline,
            ..Self::default()
        }
    }

    /// A gate on `timeline` that paces as arXiv's does.
    pub fn paced_as_arxiv(timeline: Timeline) -> Self {
        Self::on(timeline).pacing(Service::Arxiv.pacing())
    }

    #[must_use]
    pub const fn pacing(mut self, pacing: Pacing) -> Self {
        self.pacing = pacing;
        self
    }

    #[must_use]
    pub fn busy_for(self, tries: usize) -> Self {
        self.busy_for.set(tries);
        self
    }

    #[must_use]
    pub fn always_busy(self) -> Self {
        self.busy_for(usize::MAX)
    }

    /// Refuses the `attempt`th attempt, and every one after it, as a wait
    /// too long for the deadline.
    #[must_use]
    pub const fn refusing_from(mut self, attempt: usize) -> Self {
        self.refuse_from_attempt = Some(attempt);
        self
    }

    pub const fn turns_served(&self) -> usize {
        self.turns.get()
    }

    pub const fn attempts(&self) -> usize {
        self.attempts.get()
    }

    pub fn deferrals(&self) -> Vec<Option<SystemTime>> {
        self.deferrals.borrow().clone()
    }

    pub const fn is_serving(&self) -> bool {
        self.serving.get()
    }
}

impl PacingGate for RecordingGate {
    fn pacing(&self) -> Pacing {
        self.pacing
    }

    fn try_serve(&self) -> Option<Box<dyn ServingTurn + '_>> {
        let busy = self.busy_for.get();
        if busy == usize::MAX {
            return None;
        }
        if busy > 0 {
            self.busy_for.set(busy - 1);
            return None;
        }
        self.turns.set(self.turns.get() + 1);
        self.serving.set(true);
        self.timeline.push(Event::Served);
        Some(Box::new(RecordingTurn { gate: self }))
    }
}

struct RecordingTurn<'g> {
    gate: &'g RecordingGate,
}

impl ServingTurn for RecordingTurn<'_> {
    fn paced(
        &self,
        attempt: &mut dyn FnMut() -> Attempted,
        _deadline: &Deadline,
    ) -> Result<(), WaitTooLong> {
        let gate = self.gate;
        let number = gate.attempts.get() + 1;
        if gate.refuse_from_attempt.is_some_and(|from| number >= from) {
            return Err(WaitTooLong);
        }
        gate.attempts.set(number);
        gate.timeline.push(Event::Attempt);
        let attempted = attempt();
        gate.deferrals.borrow_mut().push(attempted.defer_until);
        Ok(())
    }
}

impl Drop for RecordingTurn<'_> {
    fn drop(&mut self) {
        self.gate.serving.set(false);
        self.gate.timeline.push(Event::Released);
    }
}

#[derive(Default)]
pub struct RecordingContention(RefCell<Vec<Contention>>);

impl RecordingContention {
    pub fn recorded(&self) -> Vec<Contention> {
        self.0.borrow().clone()
    }
}

impl ContentionLog for RecordingContention {
    fn record(&self, contention: Contention) {
        self.0.borrow_mut().push(contention);
    }
}

/// Decodes `b"garbage"` as undecodable and anything else as its works.
pub struct StubOpenAlexDecoder {
    pub works: Vec<Work>,
}

impl OpenAlexDecoder for StubOpenAlexDecoder {
    fn works(&self, body: &[u8]) -> Result<Vec<Work>, DecodeFailure> {
        if body == b"garbage" {
            return Err(DecodeFailure::Undecodable);
        }
        Ok(self.works.clone())
    }

    fn work(&self, body: &[u8]) -> Result<Work, DecodeFailure> {
        self.works(body)?
            .into_iter()
            .next()
            .ok_or(DecodeFailure::Undecodable)
    }
}

pub const WITHDRAWN_RAW: &[u8] = b"raw:withdrawn";
pub const LIVE_RAW: &[u8] = b"raw:live";
pub const ERROR_FEED: &[u8] = b"error-feed";
pub const EMPTY_FEED: &[u8] = b"empty-feed";
pub const FEED: &[u8] = b"feed";

/// Decodes the named bodies above; anything else is undecodable.
pub struct StubArxivDecoder {
    pub entries: Vec<Entry>,
}

impl ArxivDecoder for StubArxivDecoder {
    fn entries(&self, body: &[u8]) -> Result<Vec<Entry>, DecodeFailure> {
        match body {
            FEED => Ok(self.entries.clone()),
            EMPTY_FEED => Ok(Vec::new()),
            ERROR_FEED => {
                Err(DecodeFailure::ErrorFeed("incorrect id format".to_owned()))
            }
            _ => Err(DecodeFailure::Undecodable),
        }
    }

    fn raw_versions(
        &self,
        body: &[u8],
    ) -> Result<Vec<RawVersion>, DecodeFailure> {
        let version = |size: &str, source_type: &str| RawVersion {
            size: size.to_owned(),
            source_type: Some(source_type.to_owned()),
        };
        match body {
            WITHDRAWN_RAW => {
                Ok(vec![version("412kb", "D"), version("0kb", "I")])
            }
            LIVE_RAW => Ok(vec![version("412kb", "D")]),
            _ => Err(DecodeFailure::Undecodable),
        }
    }
}

/// Remembers verdicts in memory and whether the gate was serving a turn
/// when each was recalled or recorded.
pub struct MemoryConfirmations<'a> {
    gate: &'a RecordingGate,
    verdicts: RefCell<Vec<(ArxivId, bool)>>,
    recalled_while_serving: RefCell<Vec<bool>>,
    recorded_while_serving: RefCell<Vec<bool>>,
}

impl<'a> MemoryConfirmations<'a> {
    pub const fn new(gate: &'a RecordingGate) -> Self {
        Self {
            gate,
            verdicts: RefCell::new(Vec::new()),
            recalled_while_serving: RefCell::new(Vec::new()),
            recorded_while_serving: RefCell::new(Vec::new()),
        }
    }

    pub fn remembering(
        gate: &'a RecordingGate,
        id: &str,
        withdrawn: bool,
    ) -> Self {
        let confirmations = Self::new(gate);
        confirmations.verdicts.borrow_mut().push((
            ArxivId::parse(id).unwrap_or_else(|error| panic!("{error}")),
            withdrawn,
        ));
        confirmations
    }

    pub fn verdicts(&self) -> Vec<(ArxivId, bool)> {
        self.verdicts.borrow().clone()
    }

    pub fn recalled_while_serving(&self) -> Vec<bool> {
        self.recalled_while_serving.borrow().clone()
    }

    pub fn recorded_while_serving(&self) -> Vec<bool> {
        self.recorded_while_serving.borrow().clone()
    }
}

impl ConfirmationCache for MemoryConfirmations<'_> {
    fn recall(&self, entry: &ArxivId) -> Option<bool> {
        self.recalled_while_serving
            .borrow_mut()
            .push(self.gate.is_serving());
        self.verdicts
            .borrow()
            .iter()
            .find(|(id, _)| id == entry)
            .map(|(_, withdrawn)| *withdrawn)
    }

    fn record(&self, entry: &ArxivId, withdrawn: bool) {
        self.recorded_while_serving
            .borrow_mut()
            .push(self.gate.is_serving());
        self.verdicts.borrow_mut().push((entry.clone(), withdrawn));
    }
}

#[derive(Clone)]
pub enum ScriptedJoin<B: Binding> {
    Queued,
    Unqueued,
    Unheld,
    Rejected(TicketRejection<B>),
    OverCap {
        ticket: Ticket,
        last_retryable: Option<Reason>,
    },
}

/// Answers every join as scripted. A place is front unless scripted not to
/// be for its first few asks, and stepping aside or leaving is recorded on
/// the shared timeline.
pub struct ScriptedQueue<B: Binding> {
    timeline: Timeline,
    verdict: ScriptedJoin<B>,
    ticket: Ticket,
    position: Position,
    not_front_for: Cell<usize>,
    stepped_aside: RefCell<Vec<Option<Reason>>>,
    left: Cell<usize>,
}

impl<B: Binding> ScriptedQueue<B> {
    pub fn on(timeline: Timeline) -> Self {
        Self {
            timeline,
            verdict: ScriptedJoin::Queued,
            ticket: Ticket::parse("1-000001")
                .unwrap_or_else(|error| panic!("{error}")),
            position: Position::new(1),
            not_front_for: Cell::new(0),
            stepped_aside: RefCell::new(Vec::new()),
            left: Cell::new(0),
        }
    }

    #[must_use]
    pub fn joining(mut self, verdict: ScriptedJoin<B>) -> Self {
        self.verdict = verdict;
        self
    }

    #[must_use]
    pub fn not_front_for(self, asks: usize) -> Self {
        self.not_front_for.set(asks);
        self
    }

    #[must_use]
    pub const fn at_position(mut self, position: u32) -> Self {
        self.position = Position::new(position);
        self
    }

    pub fn ticket(&self) -> Ticket {
        self.ticket.clone()
    }

    pub fn stepped_aside(&self) -> Vec<Option<Reason>> {
        self.stepped_aside.borrow().clone()
    }

    pub const fn left(&self) -> usize {
        self.left.get()
    }
}

impl<B: Binding> ServiceQueue<B> for ScriptedQueue<B> {
    fn join(
        &self,
        _binding: &B,
        _presented: Option<&Ticket>,
        _deadline: &Deadline,
    ) -> Joining<'_, B> {
        match self.verdict.clone() {
            ScriptedJoin::Queued => {
                Joining::Queued(Box::new(ScriptedPlace { queue: self }))
            }
            ScriptedJoin::Unqueued => Joining::Unqueued,
            ScriptedJoin::Unheld => Joining::Unheld {
                ticket: self.ticket.clone(),
                position: self.position,
            },
            ScriptedJoin::Rejected(rejection) => Joining::Rejected(rejection),
            ScriptedJoin::OverCap {
                ticket,
                last_retryable,
            } => Joining::OverCap {
                ticket,
                last_retryable,
            },
        }
    }
}

struct ScriptedPlace<'q, B: Binding> {
    queue: &'q ScriptedQueue<B>,
}

impl<B: Binding> Place for ScriptedPlace<'_, B> {
    fn ticket(&self) -> &Ticket {
        &self.queue.ticket
    }

    fn is_front(&self) -> bool {
        let waiting = self.queue.not_front_for.get();
        if waiting == 0 {
            return true;
        }
        self.queue.not_front_for.set(waiting - 1);
        false
    }

    fn step_aside(
        self: Box<Self>,
        last_retryable: Option<Reason>,
        _deadline: &Deadline,
    ) -> Position {
        self.queue.stepped_aside.borrow_mut().push(last_retryable);
        self.queue.timeline.push(Event::SteppedAside);
        self.queue.position
    }

    fn leave(self: Box<Self>, _deadline: &Deadline) {
        self.queue.left.set(self.queue.left.get() + 1);
        self.queue.timeline.push(Event::Left);
    }
}
