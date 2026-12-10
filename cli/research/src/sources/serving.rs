//! The queue engine every queued service shares: a call joins the service's
//! queue, waits its turn, and is served by its family's own requests,
//! retried on the schedule within the call's deadline.

use std::time::Duration;
use std::time::SystemTime;

use crate::sources::admission::admitted;
use crate::sources::classify::FetchError;
use crate::sources::classify::OversizedBody;
use crate::sources::classify::Reason;
use crate::sources::classify::Response;
use crate::sources::classify::Verdict;
use crate::sources::pacing::Pacing;
use crate::sources::pacing::SpacedFrom;
use crate::sources::ports::Attempted;
use crate::sources::ports::Clock;
use crate::sources::ports::Contention;
use crate::sources::ports::ContentionLog;
use crate::sources::ports::OutOfBudget;
use crate::sources::ports::PacingGate;
use crate::sources::ports::ServingTurn;
use crate::sources::ports::Transport;
use crate::sources::ports::Unavailable;
use crate::sources::queue::Binding;
use crate::sources::queue::Joining;
use crate::sources::queue::Position;
use crate::sources::queue::ServiceQueue;
use crate::sources::queue::Ticket;
use crate::sources::queue::TicketRejection;
use crate::sources::request::UpstreamRequest;
use crate::sources::schedule::Deadline;
use crate::sources::schedule::RetryNumber;
use crate::sources::schedule::RetrySchedule;

/// How a queued call ended, whatever its family serves.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Queued<T, B: Binding> {
    Served(T),
    /// The upstream or the queue left nothing to serve.
    Unavailable(Unavailable),
    /// The call ran out of budget but kept its place; re-presenting the
    /// ticket resumes it.
    Waiting {
        ticket: Ticket,
        position: Position,
    },
    Rejected(TicketRejection<B>),
}

pub(crate) struct QueuePorts<'a, B: Binding> {
    pub transport: &'a dyn Transport,
    pub clock: &'a dyn Clock,
    pub gate: &'a dyn PacingGate,
    pub queue: &'a dyn ServiceQueue<B>,
    pub contention: &'a dyn ContentionLog,
}

/// How a family's turn answered when its budget lasted: what it served, or an
/// `Unavailable` the engine reports as is.
pub(crate) enum Answered<T> {
    Served(T),
    Unavailable(Unavailable),
}

/// Queues `binding`'s call and serves it with `serve` once its turn comes.
///
/// A call that runs out of budget keeps its place and is
/// [`Queued::Waiting`]; one that never got a place reports its last upstream
/// failure or lock contention instead.
pub(crate) fn queued<T, B: Binding>(
    binding: &B,
    presented: Option<&Ticket>,
    ports: &QueuePorts<'_, B>,
    deadline: &Deadline,
    serve: &mut dyn FnMut(&Attempts<'_>) -> Result<Answered<T>, OutOfBudget>,
) -> Queued<T, B> {
    match ports.queue.join(binding, presented, deadline) {
        Joining::Rejected(rejection) => Queued::Rejected(rejection),
        Joining::OverCap {
            ticket,
            last_retryable,
        } => upstream_reason_or_contention(
            ports,
            last_retryable,
            Contention::TicketPastCap(ticket),
        ),
        Joining::Unqueued => {
            match served_when(&|| true, ports, deadline, serve) {
                Ok(served) => folded(served),
                Err(out_of_budget) => upstream_reason_or_contention(
                    ports,
                    out_of_budget.last_retryable,
                    Contention::QueueUnusable,
                ),
            }
        }
        Joining::Unheld { ticket, position } => {
            served_when(&|| true, ports, deadline, serve)
                .map_or(Queued::Waiting { ticket, position }, folded)
        }
        Joining::Queued(place) => {
            match served_when(&|| place.is_front(), ports, deadline, serve) {
                Ok(served) => {
                    place.leave(deadline);
                    folded(served)
                }
                Err(out_of_budget) => {
                    let ticket = place.ticket().clone();
                    let position = place
                        .step_aside(out_of_budget.last_retryable, deadline);
                    Queued::Waiting { ticket, position }
                }
            }
        }
    }
}

fn folded<T, B: Binding>(answered: Answered<T>) -> Queued<T, B> {
    match answered {
        Answered::Served(answer) => Queued::Served(answer),
        Answered::Unavailable(unavailable) => Queued::Unavailable(unavailable),
    }
}

/// The only place the engine records contention: a call that ended with no
/// upstream failure to report instead.
fn upstream_reason_or_contention<T, B: Binding>(
    ports: &QueuePorts<'_, B>,
    last_retryable: Option<Reason>,
    contention: Contention,
) -> Queued<T, B> {
    Queued::Unavailable(last_retryable.map_or_else(
        || {
            ports.contention.record(contention);
            Unavailable::lock_contention()
        },
        Unavailable::new,
    ))
}

fn served_when<T, B: Binding>(
    ready: &dyn Fn() -> bool,
    ports: &QueuePorts<'_, B>,
    deadline: &Deadline,
    serve: &mut dyn FnMut(&Attempts<'_>) -> Result<Answered<T>, OutOfBudget>,
) -> Result<Answered<T>, OutOfBudget> {
    let turn = admitted(ports.gate, ports.clock, deadline, ready)?;
    let attempts = Attempts::within(
        turn.as_ref(),
        ports.transport,
        ports.clock,
        ports.gate,
        deadline,
    );
    let served = serve(&attempts);
    drop(turn);
    served
}

pub(crate) enum Settled<T, F = FetchError> {
    Delivered(T),
    Empty,
    Unavailable(Unavailable),
    Failed(F),
}

enum Step<T, F> {
    Settled(Settled<T, F>),
    Retry {
        reason: Reason,
        retry_after: Option<Duration>,
    },
}

/// The attempts one turn makes, every one paced by the turn's gate.
pub(crate) struct Attempts<'a> {
    transport: &'a dyn Transport,
    clock: &'a dyn Clock,
    turn: &'a dyn ServingTurn,
    pacing: Pacing,
    deadline: &'a Deadline,
}

impl<'a> Attempts<'a> {
    pub(crate) fn within(
        turn: &'a dyn ServingTurn,
        transport: &'a dyn Transport,
        clock: &'a dyn Clock,
        gate: &dyn PacingGate,
        deadline: &'a Deadline,
    ) -> Self {
        Self {
            transport,
            clock,
            turn,
            pacing: gate.pacing(),
            deadline,
        }
    }

    /// Attempts `request` until it settles or the retries run out, the last
    /// retryable attempt then deciding the reason. Each attempt must leave
    /// room for a serving window after its wait, or the call is out of
    /// budget. A delivered body is accepted inside the turn.
    pub(crate) fn until_settled<T, F>(
        &self,
        request: &UpstreamRequest,
        classify: &dyn Fn(Response) -> Verdict<F>,
        accept: &mut dyn FnMut(Result<Vec<u8>, OversizedBody>) -> Result<T, F>,
    ) -> Result<Settled<T, F>, OutOfBudget> {
        let mut next_retry = RetryNumber::first();
        let mut wait = Duration::ZERO;
        let mut last_retryable = None;
        loop {
            let serving_window = wait + self.pacing.interval();
            if !self
                .deadline
                .admits_attempt_after(self.clock.now(), serving_window)
            {
                return Err(OutOfBudget { last_retryable });
            }
            if !wait.is_zero() {
                self.clock.sleep(wait);
            }

            let mut step = None;
            let passed = self.turn.paced(
                &mut || {
                    let verdict = classify(self.transport.send(request));
                    let defer_until = self.deferral(&verdict, next_retry);
                    step = Some(Self::step(verdict, accept));
                    Attempted { defer_until }
                },
                self.deadline,
            );
            if passed.is_err() {
                return Err(OutOfBudget { last_retryable });
            }

            match step {
                Some(Step::Settled(settled)) => return Ok(settled),
                Some(Step::Retry {
                    reason,
                    retry_after,
                }) => {
                    last_retryable = Some(reason);
                    let next_wait = if self.shares(reason, retry_after) {
                        RetrySchedule::wait_beside_a_deferral(
                            next_retry,
                            retry_after,
                        )
                    } else {
                        RetrySchedule::wait_before(next_retry, retry_after)
                    };
                    let Some(next_wait) = next_wait else {
                        return Ok(Settled::Unavailable(Unavailable::new(
                            reason,
                        )));
                    };
                    wait = next_wait;
                    next_retry = next_retry.next();
                }
                None => return Err(OutOfBudget { last_retryable }),
            }
        }
    }

    fn deferral<F>(
        &self,
        verdict: &Verdict<F>,
        next_retry: RetryNumber,
    ) -> Option<SystemTime> {
        let Verdict::Retry {
            reason,
            retry_after,
        } = verdict
        else {
            return None;
        };
        (verdict.is_throttling() || self.shares(*reason, *retry_after)).then(
            || {
                self.clock.wall_now()
                    + RetrySchedule::deferral_after(next_retry, *retry_after)
            },
        )
    }

    /// Whether an upstream error's `Retry-After` defers every caller rather
    /// than only this one. A service that spaces starts serves several
    /// callers between sends, so its slot is held through no more than the
    /// backoff; one that spaces finishes keeps one connection, and waits
    /// alone.
    fn shares(&self, reason: Reason, retry_after: Option<Duration>) -> bool {
        reason == Reason::UpstreamError
            && retry_after.is_some()
            && matches!(
                self.pacing.spaced_from(),
                SpacedFrom::PreviousStart { .. }
            )
    }

    fn step<T, F>(
        verdict: Verdict<F>,
        accept: &mut dyn FnMut(Result<Vec<u8>, OversizedBody>) -> Result<T, F>,
    ) -> Step<T, F> {
        Step::Settled(match verdict {
            Verdict::Deliver(body) => accept(Ok(body))
                .map_or_else(Settled::Failed, Settled::Delivered),
            Verdict::Withheld(oversized) => accept(Err(oversized))
                .map_or_else(Settled::Failed, Settled::Delivered),
            Verdict::Empty => Settled::Empty,
            Verdict::Unavailable(reason) => {
                Settled::Unavailable(Unavailable::new(reason))
            }
            Verdict::Fail(error) => Settled::Failed(error),
            Verdict::Retry {
                reason,
                retry_after,
            } => {
                return Step::Retry {
                    reason,
                    retry_after,
                }
            }
        })
    }
}
