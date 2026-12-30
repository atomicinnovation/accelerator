//! Stands in for the system's DNS daemon on a target without `dns_sd`.

use std::ffi::CStr;

use super::answers::{Answer, Answers, LookupFailure};

pub enum Daemon {}

impl Daemon {
    pub fn ask(_host: &CStr) -> Result<Self, LookupFailure> {
        Err(no_dns_sd())
    }
}

impl Answers for Daemon {
    async fn next_batch(&mut self) -> Result<Vec<Answer>, LookupFailure> {
        Err(no_dns_sd())
    }
}

fn no_dns_sd() -> LookupFailure {
    LookupFailure::unavailable(&"this target has no dns_sd")
}

#[cfg(test)]
mod tests {
    use super::{Daemon, LookupFailure};

    #[test]
    fn asking_fails_and_says_why() {
        let failure = Daemon::ask(c"service.example").err();

        assert_eq!(
            failure,
            Some(LookupFailure::Unavailable(
                "this target has no dns_sd".to_owned()
            ))
        );
    }
}
