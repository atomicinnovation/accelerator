//! Whether a page is where a DOI's registrant says its content lives.

/// The name a registrant holds a host under: `journals.plos.org` and
/// `dx.plos.org` are both held under `plos.org`.
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct RegistrableDomain(String);

impl RegistrableDomain {
    pub fn new(name: impl Into<String>) -> Self {
        Self(name.into())
    }

    pub fn as_str(&self) -> &str {
        &self.0
    }
}
