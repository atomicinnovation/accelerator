//! Each queued service's gate, queue and contention log, built together so
//! one call names the service once and the three can never disagree.

use std::path::PathBuf;
use std::rc::Rc;

use research::sources::ports::Clock;
use research::sources::queue::Nonce;
use research::sources::queue::Provenance;
use research::sources::request::ArxivRequest;
use research::sources::request::Doi;
use research::sources::service::CrossrefPool;
use research::sources::service::Service;

use crate::contention::FileContentionLog;
use crate::diagnostics::Diagnostics;
use crate::pacing::FilePacingGate;
use crate::queue::queue_directory;
use crate::queue::FileServiceQueue;
use crate::queue::ForeignSource;
use crate::queue::StoredBinding;
use crate::scratch::ScratchDir;

/// What every service's adapters share.
pub struct AdapterContext {
    pub research: ScratchDir,
    pub clock: Rc<dyn Clock>,
    pub diagnostics: Rc<dyn Diagnostics>,
    pub nonces: Rc<dyn Fn() -> Nonce>,
}

/// Where the release before per-service state kept arXiv's queue and lock.
pub struct PreviousRelease {
    queue: ScratchDir,
    lock: PathBuf,
}

impl PreviousRelease {
    pub fn arxiv_layout(research: &ScratchDir) -> Self {
        Self {
            queue: research.nested("arxiv-queue"),
            lock: research.path("arxiv.lock"),
        }
    }
}

pub struct ServiceAdapters<B> {
    pub service: Service,
    pub gate: FilePacingGate,
    pub queue: FileServiceQueue<B>,
    pub contention: FileContentionLog,
}

impl ServiceAdapters<ArxivRequest> {
    /// While a previous release may still run, arXiv's gate also holds its
    /// lock, so the two releases keep one arXiv connection at a time, and
    /// its tickets are refused rather than joined afresh.
    pub fn for_arxiv(
        context: &AdapterContext,
        previous_release: Option<PreviousRelease>,
    ) -> Self {
        Self::of(Service::Arxiv, context, previous_release)
    }
}

impl ServiceAdapters<Doi> {
    pub fn for_crossref(pool: CrossrefPool, context: &AdapterContext) -> Self {
        Self::of(Service::Crossref(pool), context, None)
    }
}

impl<B: StoredBinding> ServiceAdapters<B> {
    fn of(
        service: Service,
        context: &AdapterContext,
        previous_release: Option<PreviousRelease>,
    ) -> Self {
        let mut foreign = foreign_queues(service, &context.research);
        let mut companions = Vec::new();
        if let Some(previous) = previous_release {
            foreign.push(ForeignSource {
                directory: previous.queue,
                provenance: Provenance::IssuedBeforeUpgrade,
            });
            companions.push(previous.lock);
        }
        let nonces = context.nonces.clone();
        Self {
            service,
            gate: FilePacingGate::new(
                service,
                &context.research,
                context.clock.clone(),
                context.diagnostics.clone(),
                companions,
            ),
            queue: FileServiceQueue::new(
                service,
                &context.research,
                context.clock.clone(),
                context.diagnostics.clone(),
                Box::new(move || nonces()),
                foreign,
            ),
            contention: FileContentionLog::new(
                service,
                &context.research,
                context.clock.clone(),
                context.diagnostics.clone(),
            ),
        }
    }
}

fn foreign_queues(
    service: Service,
    research: &ScratchDir,
) -> Vec<ForeignSource> {
    Service::ALL
        .into_iter()
        .filter(|other| *other != service)
        .map(|other| ForeignSource {
            directory: queue_directory(other, research),
            provenance: match other {
                Service::Crossref(pool)
                    if other.ticket_family() == service.ticket_family() =>
                {
                    Provenance::IssuedInOtherPool(pool)
                }
                _ => Provenance::IssuedElsewhere(other.ticket_family()),
            },
        })
        .collect()
}
