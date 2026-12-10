//! Registrable domains from the Public Suffix List compiled into the binary.

use std::net::IpAddr;

use research::sources::ports::RegistrableDomains;
use research::sources::registrable::RegistrableDomain;

pub struct PublicSuffixDomains;

impl RegistrableDomains for PublicSuffixDomains {
    /// An address has no registrant's name above it, so it stands for itself.
    fn of(&self, host: &str) -> Option<RegistrableDomain> {
        let name = host.trim_end_matches('.').to_ascii_lowercase();
        if name.trim_matches(['[', ']']).parse::<IpAddr>().is_ok() {
            return Some(RegistrableDomain::new(name));
        }
        psl::domain_str(&name).map(RegistrableDomain::new)
    }
}
