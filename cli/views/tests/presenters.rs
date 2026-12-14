use std::collections::BTreeMap;
use std::error::Error;
use std::sync::Arc;

use corpus::set::page::SetPresenter;
use corpus::set::Presentation;
use corpus::DocTypeCatalogue;
use corpus::DocTypeKey;

type TestResult = Result<(), Box<dyn Error>>;

fn presented_type(
    catalogue: &DocTypeCatalogue,
    presenter: &Arc<dyn SetPresenter>,
) -> Option<DocTypeKey> {
    catalogue.from_set_declaration(presenter.declaration())
}

fn is_dispatch_token(name: &str) -> bool {
    let mut characters = name.chars();
    characters
        .next()
        .is_some_and(|first| first.is_ascii_lowercase())
        && characters.all(|character| {
            character.is_ascii_lowercase()
                || character.is_ascii_digit()
                || character == '-'
        })
}

#[test]
fn every_built_in_set_page_type_has_a_presenter() -> TestResult {
    let catalogue = declarations::catalogue()?;
    let presented: Vec<DocTypeKey> = views::presenters()
        .iter()
        .filter_map(|presenter| presented_type(&catalogue, presenter))
        .collect();
    let set_page_types: Vec<DocTypeKey> = catalogue
        .doc_types()
        .iter()
        .copied()
        .filter(|kind| {
            catalogue.set_matcher(*kind).is_some_and(|matcher| {
                matcher.presentation() == Presentation::SetPage
            })
        })
        .collect();

    assert!(set_page_types.contains(&DocTypeKey::TOPIC_RESEARCH));
    for kind in set_page_types {
        assert!(
            presented.contains(&kind),
            "the set type {} is presented as a set page, but no presenter \
             presents it; follow \"Presenting a set as a view\" in \
             tasks/README.md, or declare the type `entry-point` until it \
             has a presenter",
            kind.wire_token()
        );
    }
    Ok(())
}

#[test]
fn each_presenter_pairs_with_one_catalogued_set_type() -> TestResult {
    let catalogue = declarations::catalogue()?;
    for presenter in views::presenters() {
        assert!(
            presented_type(&catalogue, &presenter).is_some(),
            "the presenter {} pairs with no catalogued set type: its \
             declaration() must return the very static the declarations \
             assembly registers, compared by address, as \
             research_declarations::topic::SET is",
            presenter.name()
        );
    }
    Ok(())
}

#[test]
fn each_set_type_presents_at_most_one_view() -> TestResult {
    let catalogue = declarations::catalogue()?;
    let mut views_by_type: BTreeMap<&str, Vec<&str>> = BTreeMap::new();
    let presenters = views::presenters();
    for presenter in &presenters {
        if let Some(kind) = presented_type(&catalogue, presenter) {
            views_by_type
                .entry(kind.wire_token())
                .or_default()
                .push(presenter.name());
        }
    }
    for (wire_token, names) in views_by_type {
        assert!(
            names.len() <= 1,
            "the set type {wire_token} presents the views {names:?}; a \
             second view needs a decision on which view the set page \
             renders"
        );
    }
    Ok(())
}

#[test]
fn presenter_names_are_dispatch_tokens() {
    for presenter in views::presenters() {
        assert!(
            is_dispatch_token(presenter.name()),
            "the presenter {:?} is not named as a path segment, \
             ^[a-z][a-z0-9-]*$",
            presenter.name()
        );
    }
}
