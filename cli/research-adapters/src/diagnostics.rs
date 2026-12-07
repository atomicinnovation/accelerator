//! Where an adapter reports a degraded but survivable condition.
//!
//! One line, never a secret, and never a reason to fail the call. Each is a
//! warning, so the researcher repeats it to the person running the research.

pub use research::sources::ports::Diagnostics;

pub struct Stderr;

impl Diagnostics for Stderr {
    fn report(&self, line: &str) {
        eprintln!("warning: {line}");
    }
}
