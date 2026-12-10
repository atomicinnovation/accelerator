#![allow(clippy::expect_used)]

use research::sources::crossref::normalise;
use research::sources::crossref::ContactAddress;
use research::sources::crossref::CrossrefWork;
use research::sources::crossref::DoiMetadata;
use research::sources::crossref::Implausible;
use research::sources::crossref::Venue;

fn work(kind: &str, titles: &[&str], publisher: Option<&str>) -> CrossrefWork {
    CrossrefWork {
        kind: Some(kind.to_owned()),
        container_titles: titles
            .iter()
            .map(|title| Some((*title).to_owned()))
            .collect(),
        publisher: publisher.map(str::to_owned),
        content_domains: Vec::new(),
        update_kinds: Vec::new(),
    }
}

fn venue(metadata: &DoiMetadata) -> Option<&str> {
    metadata.venue.as_ref().map(Venue::as_str)
}

fn entries(metadata: &DoiMetadata) -> Vec<(&str, &str)> {
    metadata.metadata.entries().collect()
}

#[test]
fn a_journal_article_takes_its_container_title_as_its_venue() {
    let normalised =
        normalise(&work("journal-article", &["Nature"], Some("Springer")));

    assert_eq!(venue(&normalised), Some("Nature"));
    assert_eq!(entries(&normalised), [("publisher", "Springer")]);
}

#[test]
fn a_proceedings_article_takes_its_container_title_as_its_venue() {
    let normalised = normalise(&work(
        "proceedings-article",
        &["Proceedings of the 10th international conference on World Wide Web"],
        Some("ACM"),
    ));

    assert_eq!(
        venue(&normalised),
        Some("Proceedings of the 10th international conference on World Wide Web")
    );
}

#[test]
fn a_first_container_title_that_is_not_text_is_no_venue() {
    let normalised = normalise(&CrossrefWork {
        container_titles: vec![None, Some("Second".to_owned())],
        ..work("journal-article", &[], None)
    });

    assert_eq!(venue(&normalised), None);
}

#[test]
fn of_two_container_titles_the_first_is_the_venue() {
    let normalised =
        normalise(&work("journal-article", &["First", "Second"], None));

    assert_eq!(venue(&normalised), Some("First"));
}

#[test]
fn a_venue_has_its_whitespace_collapsed() {
    let normalised =
        normalise(&work("journal-article", &["  Annals of\n  Physics "], None));

    assert_eq!(venue(&normalised), Some("Annals of Physics"));
}

#[test]
fn a_blank_first_container_title_is_no_venue() {
    let normalised =
        normalise(&work("journal-article", &["  ", "Second"], None));

    assert_eq!(venue(&normalised), None);
}

#[test]
fn a_book_chapter_has_no_venue_but_keeps_its_publisher() {
    let normalised = normalise(&work(
        "book-chapter",
        &["Clinical Pharmacology in Psychiatry"],
        Some("Palgrave Macmillan UK"),
    ));

    assert_eq!(venue(&normalised), None);
    assert_eq!(
        entries(&normalised),
        [("publisher", "Palgrave Macmillan UK")]
    );
}

#[test]
fn a_work_of_no_type_has_no_venue() {
    let normalised = normalise(&CrossrefWork {
        kind: None,
        ..work("journal-article", &["Nature"], None)
    });

    assert_eq!(venue(&normalised), None);
}

#[test]
fn an_article_without_container_titles_has_no_venue() {
    let normalised = normalise(&work("journal-article", &[], Some("ACM")));

    assert_eq!(venue(&normalised), None);
    assert_eq!(entries(&normalised), [("publisher", "ACM")]);
}

#[test]
fn a_work_without_a_publisher_has_empty_metadata() {
    let normalised = normalise(&work("journal-article", &["Nature"], None));

    assert_eq!(entries(&normalised), []);
}

#[test]
fn a_blank_publisher_is_skipped() {
    let normalised = normalise(&work("journal-article", &[], Some("  ")));

    assert_eq!(entries(&normalised), []);
}

#[test]
fn a_miss_is_empty_metadata_with_no_venue() {
    let miss = DoiMetadata::default();

    assert_eq!(venue(&miss), None);
    assert_eq!(entries(&miss), []);
}

fn contact(raw: &str) -> Option<String> {
    ContactAddress::parse(raw)
        .expect("a plausible address")
        .map(|address| address.as_str().to_owned())
}

#[test]
fn a_plausible_address_is_a_contact() {
    assert_eq!(
        contact("research@example.org").as_deref(),
        Some("research@example.org")
    );
}

#[test]
fn a_contact_address_is_trimmed() {
    assert_eq!(
        contact(" research@example.org ").as_deref(),
        Some("research@example.org")
    );
}

#[test]
fn a_blank_address_is_no_contact() {
    assert_eq!(contact(""), None);
    assert_eq!(contact(" "), None);
}

#[test]
fn an_implausible_address_is_refused() {
    for raw in [
        "not-an-address",
        "a@b",
        "a@.org",
        "a@example.",
        "@example.org",
        "a@b@example.org",
        "research @example.org",
        "mailto:x@example.org",
        "ré@example.org",
        "a(b)@example.org",
        "a\\b@example.org",
        "a\u{7f}b@example.org",
    ] {
        assert_eq!(
            ContactAddress::parse(raw),
            Err(Implausible),
            "'{raw}' is implausible"
        );
    }
}

#[test]
fn a_work_s_content_domains_travel_with_its_metadata_unprinted() {
    let normalised = normalise(&CrossrefWork {
        content_domains: vec!["dl.acm.org".to_owned()],
        ..work("proceedings-article", &["WWW"], Some("ACM"))
    });

    assert_eq!(normalised.content_domains, ["dl.acm.org"]);
    assert_eq!(entries(&normalised), [("publisher", "ACM")]);
}

fn updated_by(kinds: &[&str]) -> DoiMetadata {
    normalise(&CrossrefWork {
        update_kinds: kinds.iter().map(|kind| (*kind).to_owned()).collect(),
        ..work("journal-article", &["The Lancet"], Some("Elsevier"))
    })
}

#[test]
fn a_work_retracted_withdrawn_or_removed_is_reported_retracted() {
    for kind in ["retraction", "withdrawal", "removal"] {
        assert!(updated_by(&["correction", kind]).retracted, "{kind}");
    }
}

#[test]
fn a_work_only_corrected_or_concerned_about_is_not_retracted() {
    assert!(
        !updated_by(&["correction", "erratum", "expression_of_concern"])
            .retracted
    );
    assert!(!updated_by(&[]).retracted);
}

#[test]
fn a_partially_retracted_work_still_stands() {
    assert!(!updated_by(&["partial_retraction"]).retracted);
}
