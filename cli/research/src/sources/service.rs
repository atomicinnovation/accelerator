//! The upstream services whose calls wait in a queue, each with its own
//! pacing, state directory and ticket family.

use std::num::NonZeroU8;
use std::time::Duration;

use crate::sources::pacing::Pacing;
use crate::sources::request::Family;

const ARXIV: Pacing = Pacing::previous_finish(Duration::from_secs(3));
const CROSSREF_PUBLIC: Pacing =
    Pacing::previous_start(Duration::from_millis(210), NonZeroU8::MIN);
// At most ten starts fit in a second (an eleventh would come at 1.1 s),
// leaving each gap 10 ms for the work between stamping a send and its
// leaving, which varies from one process to the next.
const CROSSREF_POLITE: Pacing = Pacing::previous_start(
    Duration::from_millis(110),
    NonZeroU8::MIN.saturating_add(2),
);

/// Which of Crossref's pools serves a call: the polite pool once the caller
/// identifies itself, the public pool otherwise.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum CrossrefPool {
    Public,
    Polite,
}

impl CrossrefPool {
    pub const fn name(self) -> &'static str {
        match self {
            Self::Public => "public",
            Self::Polite => "polite",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Service {
    Arxiv,
    Crossref(CrossrefPool),
}

impl Service {
    pub const ALL: [Self; 3] = [
        Self::Arxiv,
        Self::Crossref(CrossrefPool::Public),
        Self::Crossref(CrossrefPool::Polite),
    ];

    pub const fn pacing(self) -> Pacing {
        match self {
            Self::Arxiv => ARXIV,
            Self::Crossref(CrossrefPool::Public) => CROSSREF_PUBLIC,
            Self::Crossref(CrossrefPool::Polite) => CROSSREF_POLITE,
        }
    }

    /// The source machine-readable output names.
    pub const fn source(self) -> &'static str {
        match self {
            Self::Arxiv => "arxiv",
            Self::Crossref(_) => "crossref",
        }
    }

    pub const fn ticket_family(self) -> Family {
        match self {
            Self::Arxiv => Family::Arxiv,
            Self::Crossref(_) => Family::Doi,
        }
    }

    pub const fn state_directory(self) -> &'static str {
        match self {
            Self::Arxiv => "arxiv",
            Self::Crossref(CrossrefPool::Public) => "crossref-public",
            Self::Crossref(CrossrefPool::Polite) => "crossref-polite",
        }
    }

    /// Opens the service's diagnostic lines, as its calls' own lines begin.
    pub const fn label(self) -> &'static str {
        match self {
            Self::Arxiv => "arxiv",
            Self::Crossref(CrossrefPool::Public) => {
                "doi metadata (Crossref's public pool)"
            }
            Self::Crossref(CrossrefPool::Polite) => {
                "doi metadata (Crossref's polite pool)"
            }
        }
    }
}
