use cli_test_support::source_scan::{
    built_in_doc_type_references, code_outside_comments_and_literals,
    production_code, production_code_and_literals, string_literals_naming,
};

#[test]
fn a_qualified_built_in_constant_is_found() {
    let source = "fn rank(kind: DocTypeKey) -> bool {\n    \
                  kind == corpus::DocTypeKey::PLANS\n}\n";
    assert_eq!(
        built_in_doc_type_references(source),
        ["2: kind == corpus::DocTypeKey::PLANS"]
    );
}

#[test]
fn a_constant_named_through_an_alias_of_the_key_is_found() {
    let source = "use corpus::DocTypeKey as Kind;\n\
                  fn plans() -> Kind { Kind::PLANS }\n";
    assert_eq!(
        built_in_doc_type_references(source),
        ["2: fn plans() -> Kind { Kind::PLANS }"]
    );
}

#[test]
fn a_constant_named_through_a_type_alias_of_the_key_is_found() {
    let source = "type Kind = corpus::DocTypeKey;\n\
                  const NOTES: Kind = Kind::NOTES;\n";
    assert_eq!(
        built_in_doc_type_references(source),
        ["2: const NOTES: Kind = Kind::NOTES;"]
    );
}

#[test]
fn an_import_from_the_built_in_declarations_is_found() {
    let source = "use crate::doc_type::built_in::IN_CATALOGUE_ORDER;\n";
    assert_eq!(
        built_in_doc_type_references(source),
        ["1: use crate::doc_type::built_in::IN_CATALOGUE_ORDER;"]
    );
}

#[test]
fn reading_a_key_s_declared_facts_is_not_a_reference() {
    let source = "fn shown(kind: DocTypeKey) -> bool {\n    \
                  !kind.is_virtual()\n        \
                  && DocTypeKey::declared(&X).in_kanban()\n}\n";
    assert!(built_in_doc_type_references(source).is_empty());
}

#[test]
fn a_constant_inside_a_test_gated_item_is_ignored() {
    let source = "#[cfg(test)]\n\
                  #[allow(clippy::expect_used)]\n\
                  mod tests {\n    \
                  fn plans() { let _ = DocTypeKey::PLANS; }\n\
                  }\n\
                  #[cfg(test)]\n\
                  fn notes() -> DocTypeKey { DocTypeKey::NOTES }\n";
    assert!(built_in_doc_type_references(source).is_empty());
}

#[test]
fn a_constant_after_a_test_gated_module_is_found() {
    let source = "#[cfg(test)]\n\
                  mod testing;\n\
                  #[cfg(test)]\n\
                  mod tests {\n    \
                  fn brace_in_a_string() { let _ = \"}\"; }\n\
                  }\n\
                  fn plans() -> DocTypeKey { DocTypeKey::PLANS }\n";
    assert_eq!(
        built_in_doc_type_references(source),
        ["7: fn plans() -> DocTypeKey { DocTypeKey::PLANS }"]
    );
}

#[test]
fn a_test_gated_field_ends_at_its_comma() {
    let source = "struct Indexer {\n    \
                  #[cfg(test)]\n    \
                  hook: Mutex<Option<Hook>>,\n    \
                  kind: Kind,\n\
                  }\n";
    let production = production_code(source);
    assert!(production.contains("kind: Kind"), "{production}");
    assert!(!production.contains("hook"), "{production}");
    assert_eq!(production.lines().count(), source.lines().count());
}

#[test]
fn a_constant_inside_a_comment_or_literal_is_not_a_reference() {
    let source = "// DocTypeKey::PLANS\n\
                  const NAME: &str = \"DocTypeKey::PLANS\";\n\
                  const RAW: &str = r#\"doc_type::built_in\"#;\n";
    assert!(built_in_doc_type_references(source).is_empty());
}

#[test]
fn a_string_literal_naming_an_identity_is_found() {
    let source = "fn topics() -> &'static str {\n    \
                  \"topic-research\"\n}\n\
                  const KEY: &str = r#\"research_topics\"#;\n";
    assert_eq!(
        string_literals_naming(source, &["topic-research", "research_topics"]),
        [
            "2: \"topic-research\"",
            "4: const KEY: &str = r#\"research_topics\"#;"
        ]
    );
}

#[test]
fn a_literal_holding_an_identity_as_part_of_a_longer_string_is_not_one() {
    let source = "const PATH: &str = \"meta/research/topics\";\n\
                  const TOKEN: &str = \"topic-research-x\";\n";
    assert!(
        string_literals_naming(source, &["topic-research", "topics"])
            .is_empty()
    );
}

#[test]
fn an_identity_in_a_comment_or_a_test_gated_item_is_ignored() {
    let source = "// \"topic-research\"\n\
                  #[cfg(test)]\n\
                  mod tests {\n    \
                  const T: &str = \"topic-research\";\n\
                  }\n";
    assert!(string_literals_naming(source, &["topic-research"]).is_empty());
}

#[test]
fn code_keeps_test_gated_items_and_blanks_comments_and_literals() {
    let source = "use crate::a; // research::b\n\
                  const NAME: &str = \"research::c\";\n\
                  #[cfg(test)]\n\
                  mod tests {\n    \
                  use research::d;\n\
                  }\n";
    let code = code_outside_comments_and_literals(source);
    assert!(code.contains("use crate::a;"), "{code}");
    assert!(code.contains("use research::d;"), "{code}");
    assert!(!code.contains("research::b"), "{code}");
    assert!(!code.contains("research::c"), "{code}");
    assert_eq!(code.lines().count(), source.lines().count());
}

#[test]
fn production_code_and_literals_keeps_literals_and_blanks_comments_and_tests() {
    let source = "const NAME: &str = \"findings/\"; // \"reports/\"\n\
                  #[cfg(test)]\n\
                  mod tests {\n    \
                  const T: &str = \"outline.md\";\n\
                  }\n";
    let code = production_code_and_literals(source);
    assert!(code.contains("const NAME: &str = \"findings/\";"), "{code}");
    assert!(!code.contains("reports/"), "{code}");
    assert!(!code.contains("outline.md"), "{code}");
    assert_eq!(code.lines().count(), source.lines().count());
}
