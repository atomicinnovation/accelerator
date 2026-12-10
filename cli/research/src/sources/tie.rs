//! Whether a page is where a DOI's registrant says its content lives.

use crate::sources::ports::RegistrableDomains;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PageTie {
    Tied,
    Untied,
}

/// Whether the DOI's registrant places its content on the page's domain.
///
/// The page is tied when its registrable domain is one the registrant
/// declares the content is served from, or, failing that, one the DOI's
/// redirects lead to. Both are the registrant's own word, so a page cannot
/// tie itself to another publication's DOI.
pub fn page_tie(
    page_host: &str,
    content_domains: &[String],
    redirect_hosts: impl FnOnce() -> Vec<String>,
    domains: &dyn RegistrableDomains,
) -> PageTie {
    let Some(page) = domains.of(page_host) else {
        return PageTie::Untied;
    };
    let names_the_page = |hosts: &[String]| {
        hosts
            .iter()
            .any(|host| domains.of(host) == Some(page.clone()))
    };
    if names_the_page(content_domains) || names_the_page(&redirect_hosts()) {
        PageTie::Tied
    } else {
        PageTie::Untied
    }
}
