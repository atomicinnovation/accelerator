#![allow(clippy::expect_used)]

use research::sources::request::ArxivId;
use research::sources::request::ArxivQuery;
use research::sources::request::ArxivRequest;
use research::sources::request::Doi;
use research::sources::request::Limit;
use research_adapters::queue::StoredBinding;
use serde_json::json;
use serde_json::Value;

fn search() -> ArxivRequest {
    ArxivRequest::Search {
        query: ArxivQuery::parse("attention heads").expect("a query"),
        limit: Limit::parse("5").expect("a limit"),
    }
}

fn lookup() -> ArxivRequest {
    ArxivRequest::Lookup(ArxivId::parse("2608.21129v2").expect("an ID"))
}

fn doi() -> Doi {
    Doi::parse("10.48550/arXiv.1706.03762").expect("a DOI")
}

fn stored(call: &impl StoredBinding) -> Value {
    Value::Object(call.stored())
}

#[test]
fn each_family_stores_its_call_under_the_verb_it_was_made_with() {
    assert_eq!(
        stored(&search()),
        json!({"verb": "search", "query": "attention heads", "limit": 5})
    );
    assert_eq!(
        stored(&lookup()),
        json!({"verb": "lookup", "id": "2608.21129v2"})
    );
    assert_eq!(
        stored(&doi()),
        json!({"verb": "metadata", "doi": "10.48550/arxiv.1706.03762"})
    );
}

#[test]
fn a_stored_call_reads_back_as_the_call_it_was_made_with() {
    for call in [search(), lookup()] {
        assert_eq!(ArxivRequest::from_stored(&call.stored()), Some(call));
    }
    assert_eq!(
        Doi::from_stored(&doi().stored()).map(|read| read.canonical()),
        Some(doi().canonical())
    );
}

#[test]
fn a_call_another_family_stored_reads_as_none() {
    assert_eq!(Doi::from_stored(&lookup().stored()), None);
    assert_eq!(ArxivRequest::from_stored(&doi().stored()), None);
}
