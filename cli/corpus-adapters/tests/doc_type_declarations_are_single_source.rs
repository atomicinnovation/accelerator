//! Production code reads a doc type's declared facts and rules and never
//! names a built-in doc type, outside the declarations themselves and the
//! code that owns one doc type's domain.

#![allow(clippy::expect_used)]

use std::path::{Path, PathBuf};

use cli_test_support::source_scan::{
    built_in_doc_type_references, code_outside_comments_and_literals,
    rust_sources_under, string_literals_naming,
};
use regex::Regex;

const BUILT_IN_DECLARATIONS: &str = "corpus/src/doc_type/built_in.rs";

const OWNERS_OF_ONE_DOC_TYPE: [&str; 2] =
    ["research-cli/src/topic_set.rs", "corpus-cli/src/main.rs"];

const FROZEN_MIGRATIONS: &str = "migrate/src/migrations/";

const VISUALISER_SERVER: &str = "visualiser/server";

const SET_TYPE_IDENTITIES: [&str; 5] = [
    "topic-research",
    "research_topics",
    "design-inventories",
    "design-inventory",
    "research_design_inventories",
];

const SET_OWNING_CONTEXT_CRATE: &str = "(research|design)(_[a-z0-9_]+)?";

const SERVER_SOURCES_THE_FENCE_MUST_READ: [&str; 3] =
    ["src/lib.rs", "src/server.rs", "src/api/mod.rs"];

const SEEDED_SET_TYPE_REFERENCE: &str =
    "const SEEDED: DocTypeKey = DocTypeKey::TOPIC_RESEARCH;";

fn workspace_root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .expect("the cli workspace")
        .to_path_buf()
}

fn relative(root: &Path, path: &Path) -> String {
    path.strip_prefix(root)
        .expect("a source under the workspace")
        .to_string_lossy()
        .replace('\\', "/")
}

fn may_name_built_in_doc_types(relative_path: &str) -> bool {
    relative_path == BUILT_IN_DECLARATIONS
        || OWNERS_OF_ONE_DOC_TYPE.contains(&relative_path)
        || relative_path.starts_with(FROZEN_MIGRATIONS)
        || is_declared_by_a_declarations_crate(relative_path)
}

fn is_declared_by_a_declarations_crate(relative_path: &str) -> bool {
    relative_path
        .split_once("/src/")
        .is_some_and(|(crate_dir, _)| {
            crate_dir == "declarations" || crate_dir.ends_with("-declarations")
        })
}

fn offences_under(root: &Path, sources: &[PathBuf]) -> Vec<String> {
    let mut offences = Vec::new();
    for path in sources {
        let relative_path = relative(root, path);
        if may_name_built_in_doc_types(&relative_path) {
            continue;
        }
        let source = std::fs::read_to_string(path).expect("a source");
        offences.extend(
            built_in_doc_type_references(&source)
                .into_iter()
                .map(|offence| format!("{relative_path}:{offence}")),
        );
    }
    offences
}

#[test]
fn no_production_code_names_a_built_in_doc_type() {
    let root = workspace_root();
    let sources = rust_sources_under(&root);
    assert!(
        sources.len() >= 100,
        "scanned only {} sources under {}",
        sources.len(),
        root.display()
    );
    let offences = offences_under(&root, &sources);
    assert!(offences.is_empty(), "{}", offences.join("\n"));
}

#[test]
fn visualiser_server_names_no_set_type_in_a_string() {
    let seeded = format!("let token = {:?};\n", SET_TYPE_IDENTITIES[0]);
    assert_eq!(
        string_literals_naming(&seeded, &SET_TYPE_IDENTITIES).len(),
        1,
        "the scan misses a set type named in a string: {seeded}"
    );
    let root = workspace_root();
    let server_sources = rust_sources_under(&root.join(VISUALISER_SERVER));
    assert!(
        !server_sources.is_empty(),
        "no sources under {VISUALISER_SERVER}"
    );
    let offences: Vec<String> = server_sources
        .iter()
        .flat_map(|path| {
            let source = std::fs::read_to_string(path).expect("a source");
            let relative_path = relative(&root, path);
            string_literals_naming(&source, &SET_TYPE_IDENTITIES)
                .into_iter()
                .map(move |offence| format!("{relative_path}:{offence}"))
        })
        .collect();

    assert!(offences.is_empty(), "{}", offences.join("\n"));
}

#[test]
fn only_the_declarations_crates_and_their_assembly_may_name_one() {
    let root = tempfile::tempdir().expect("a scratch workspace");
    let naming = "pub const KIND: DocTypeKey = DocTypeKey::PLANS;\n";
    for crate_dir in ["declarations", "research-declarations", "research"] {
        let src = root.path().join(crate_dir).join("src");
        std::fs::create_dir_all(&src).expect("a crate source directory");
        std::fs::write(src.join("lib.rs"), naming).expect("a seeded source");
    }
    let sources = rust_sources_under(root.path());

    assert_eq!(
        offences_under(root.path(), &sources),
        vec![format!("research/src/lib.rs:1: {}", naming.trim())]
    );
}

#[test]
fn visualiser_server_names_no_set_doc_type() {
    let root = workspace_root();
    let server = root.join(VISUALISER_SERVER);
    let search = std::fs::read_to_string(server.join("src/api/search.rs"))
        .expect("the search handler's source");
    let scratch = tempfile::tempdir().expect("a scratch workspace");
    let seeded = scratch.path().join(VISUALISER_SERVER).join("src/api");
    std::fs::create_dir_all(&seeded).expect("a seeded source directory");
    std::fs::write(
        seeded.join("search.rs"),
        format!("{search}\n{SEEDED_SET_TYPE_REFERENCE}\n"),
    )
    .expect("a seeded source");

    let seeded_offences =
        offences_under(scratch.path(), &rust_sources_under(scratch.path()));
    let server_sources = rust_sources_under(&server);

    assert_eq!(seeded_offences.len(), 1, "{seeded_offences:?}");
    assert!(seeded_offences[0].contains("TOPIC_RESEARCH"));
    assert!(
        !server_sources.is_empty(),
        "no sources under {VISUALISER_SERVER}"
    );
    let offences = offences_under(&root, &server_sources);
    assert!(offences.is_empty(), "{}", offences.join("\n"));
}

#[test]
fn each_built_in_doc_type_declares_every_field_itself() {
    let declarations =
        std::fs::read_to_string(workspace_root().join(BUILT_IN_DECLARATIONS))
            .expect("the built-in declarations");
    assert!(!declarations.contains("FLAT_DEFAULTS"));
}

#[test]
fn the_exempt_sources_exist() {
    let root = workspace_root();
    for exempt in [BUILT_IN_DECLARATIONS, FROZEN_MIGRATIONS]
        .into_iter()
        .chain(OWNERS_OF_ONE_DOC_TYPE)
    {
        assert!(root.join(exempt).exists(), "{exempt}");
    }
}

fn set_owning_context_naming() -> Regex {
    let crate_name = SET_OWNING_CONTEXT_CRATE;
    let path_through_it = format!("{crate_name}::");
    let alias_of_it = format!(r"{crate_name}\s+as\b");
    let extern_crate = format!(r"extern\s+crate\s+{crate_name}\b");
    Regex::new(&format!(
        "(^|[^A-Za-z0-9_])({path_through_it}|{alias_of_it}|{extern_crate})"
    ))
    .expect("the set-owning context pattern")
}

fn lines_naming_a_set_owning_context(source: &str) -> Vec<String> {
    let naming = set_owning_context_naming();
    code_outside_comments_and_literals(source)
        .lines()
        .enumerate()
        .filter(|(_, line)| naming.is_match(line))
        .map(|(index, line)| format!("{}: {}", index + 1, line.trim()))
        .collect()
}

#[test]
fn visualiser_server_names_no_set_owning_context() {
    let server = workspace_root().join(VISUALISER_SERVER);
    let sources = rust_sources_under(&server);
    for expected in SERVER_SOURCES_THE_FENCE_MUST_READ {
        assert!(
            sources.contains(&server.join(expected)),
            "the scan did not read {VISUALISER_SERVER}/{expected}"
        );
    }
    let offences: Vec<String> = sources
        .iter()
        .flat_map(|path| {
            let source = std::fs::read_to_string(path).expect("a source");
            let relative_path = relative(&server, path);
            lines_naming_a_set_owning_context(&source)
                .into_iter()
                .map(move |offence| format!("{relative_path}:{offence}"))
        })
        .collect();

    assert!(offences.is_empty(), "{}", offences.join("\n"));
}

#[test]
fn the_set_owning_context_scan_flags_a_seeded_path() {
    for seeded in [
        "use research_views::unicode_tables;",
        "let reading = research::topic::reading::TopicReading::of;",
        "use research_views as presenting;",
        "extern crate design_adapters;",
        "use research_cli::main;",
    ] {
        assert_eq!(
            lines_naming_a_set_owning_context(seeded).len(),
            1,
            "the scan misses {seeded}"
        );
    }
    for innocent in [
        "use work::id_scheme;",
        "// research::topic",
        "const PATH: &str = \"research::topic\";",
        "use crate::redesign::Plan;",
        "use designer::Plan;",
    ] {
        assert!(
            lines_naming_a_set_owning_context(innocent).is_empty(),
            "the scan flags {innocent}"
        );
    }
}

fn names_a_set_owning_context(crate_name: &str) -> bool {
    Regex::new(&format!("^{SET_OWNING_CONTEXT_CRATE}$"))
        .expect("the set-owning crate pattern")
        .is_match(&crate_name.replace('-', "_"))
}

const SHIPPED_DEPENDENCY_TABLES: [&str; 2] =
    ["dependencies", "build-dependencies"];

fn shipped_dependency_tables(
    manifest: &toml::Table,
) -> impl Iterator<Item = &toml::Table> {
    let targets = manifest
        .get("target")
        .and_then(toml::Value::as_table)
        .into_iter()
        .flat_map(toml::Table::values)
        .filter_map(toml::Value::as_table);
    std::iter::once(manifest)
        .chain(targets)
        .flat_map(|scope| {
            SHIPPED_DEPENDENCY_TABLES
                .iter()
                .filter_map(|table| scope.get(*table))
        })
        .filter_map(toml::Value::as_table)
}

fn set_owning_context_dependencies(manifest: &str) -> Vec<String> {
    let manifest: toml::Table = manifest.parse().expect("a Cargo manifest");
    let mut offences: Vec<String> = shipped_dependency_tables(&manifest)
        .flatten()
        .filter(|(name, dependency)| {
            let package = dependency
                .get("package")
                .and_then(toml::Value::as_str)
                .unwrap_or(name);
            names_a_set_owning_context(name)
                || names_a_set_owning_context(package)
        })
        .map(|(name, _)| name.clone())
        .collect();
    offences.sort();
    offences
}

#[test]
fn visualiser_server_depends_on_no_set_owning_context() {
    let seeded = "[dependencies]\n\
                  corpus = { path = \"../../corpus\" }\n\
                  designer = { path = \"x\" }\n\
                  research-views = { path = \"../../research-views\" }\n\
                  presenting = { package = \"design-views\", path = \"x\" }\n\
                  \n\
                  [build-dependencies]\n\
                  research-declarations = { path = \"x\" }\n\
                  \n\
                  [target.'cfg(unix)'.dependencies]\n\
                  design = { path = \"x\" }\n\
                  \n\
                  [target.'cfg(unix)'.build-dependencies]\n\
                  research-cli = { path = \"x\" }\n\
                  \n\
                  [dev-dependencies]\n\
                  research = { path = \"../../research\" }\n";
    assert_eq!(
        set_owning_context_dependencies(seeded),
        [
            "design",
            "presenting",
            "research-cli",
            "research-declarations",
            "research-views"
        ]
    );
    let manifest = std::fs::read_to_string(
        workspace_root().join(VISUALISER_SERVER).join("Cargo.toml"),
    )
    .expect("the visualiser server's manifest");

    let offences = set_owning_context_dependencies(&manifest);

    assert!(offences.is_empty(), "{offences:?}");
}
