#![allow(clippy::panic)]

use research::sources::ports::RegistrableDomains;
use research::sources::tie::page_tie;
use research::sources::tie::PageTie;
use research::sources::registrable::RegistrableDomain;

/// The last two labels, which is the Public Suffix List's answer for every
/// host these tests name.
struct LastTwoLabels;

impl RegistrableDomains for LastTwoLabels {
    fn of(&self, host: &str) -> Option<RegistrableDomain> {
        let labels: Vec<&str> = host.split('.').collect();
        (labels.len() >= 2).then(|| {
            RegistrableDomain::new(labels[labels.len() - 2..].join("."))
        })
    }
}

fn domains(names: &[&str]) -> Vec<String> {
    names.iter().map(|name| (*name).to_owned()).collect()
}

fn never_followed() -> Vec<String> {
    panic!("the redirects were followed although the record named the page")
}

#[test]
fn a_page_on_a_domain_the_record_declares_is_tied_without_following_redirects()
{
    let declared = domains(&["cell.com", "elsevier.com", "sciencedirect.com"]);

    assert_eq!(
        page_tie(
            "www.sciencedirect.com",
            &declared,
            never_followed,
            &LastTwoLabels
        ),
        PageTie::Tied
    );
}

#[test]
fn a_page_the_record_misses_is_tied_by_a_host_the_doi_redirects_to() {
    let declared = domains(&["www.plosone.org"]);

    assert_eq!(
        page_tie(
            "journals.plos.org",
            &declared,
            || domains(&["dx.plos.org", "journals.plos.org"]),
            &LastTwoLabels
        ),
        PageTie::Tied
    );
}

#[test]
fn a_page_neither_names_is_untied() {
    assert_eq!(
        page_tie(
            "stripe.com.evil.io",
            &domains(&["nature.com"]),
            || domains(&["www.nature.com"]),
            &LastTwoLabels
        ),
        PageTie::Untied
    );
}

#[test]
fn a_page_with_no_registrable_domain_is_untied() {
    assert_eq!(
        page_tie(
            "localhost",
            &domains(&["localhost"]),
            Vec::new,
            &LastTwoLabels
        ),
        PageTie::Untied
    );
}
