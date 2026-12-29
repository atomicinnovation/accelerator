#![allow(clippy::expect_used)]

use std::fs;
use std::path::Path;
use std::path::PathBuf;

use research::topic::sources_section::SourcesSection;
use research::topic::sources_section::TierReading;

const HEADING_LINE: &str = "## Sources\n";
const FOLLOWING_SECTION: &str = "## Next\n\nWhat follows.\n";

struct Document {
    path: PathBuf,
    before: String,
    listing: String,
}

impl Document {
    fn read(path: PathBuf) -> Option<Self> {
        let text = fs::read_to_string(&path).expect("a readable document");
        let (before, listing) =
            text.split_once(&format!("\n{HEADING_LINE}"))?;
        Some(Self {
            path,
            before: format!("{before}\n"),
            listing: listing.to_owned(),
        })
    }

    fn followed_by_another_section(&self) -> String {
        let Self {
            before, listing, ..
        } = self;
        format!("{before}{HEADING_LINE}{listing}\n{FOLLOWING_SECTION}")
    }

    fn lines_opening_with(&self, opening: &str) -> usize {
        self.listing
            .lines()
            .filter(|line| line.starts_with(opening))
            .count()
    }
}

fn documents_with_sources() -> Vec<Document> {
    let evals = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../skills/research/research-topic/evals");
    let documents: Vec<Document> = markdown_files_under(&evals)
        .into_iter()
        .filter_map(Document::read)
        .collect();
    assert!(!documents.is_empty(), "{}", evals.display());
    documents
}

fn markdown_files_under(directory: &Path) -> Vec<PathBuf> {
    fs::read_dir(directory)
        .expect("a readable directory")
        .map(|entry| entry.expect("a readable directory entry").path())
        .flat_map(|path| {
            if path.is_dir() {
                markdown_files_under(&path)
            } else if path.extension().is_some_and(|it| it == "md") {
                vec![path]
            } else {
                vec![]
            }
        })
        .collect()
}

#[test]
fn every_line_of_the_eval_corpus_sources_is_read() {
    for document in documents_with_sources() {
        let path = document.path.display();
        let body = document.followed_by_another_section();
        let parsed = SourcesSection::parse(&body);

        assert_eq!(parsed.unread(), [], "{path}");
        assert_eq!(
            parsed.entries().len(),
            document.lines_opening_with("- ["),
            "{path}"
        );
        let pairs: usize = parsed
            .entries()
            .iter()
            .map(|entry| entry.metadata.len())
            .sum();
        assert_eq!(pairs, document.lines_opening_with("  - "), "{path}");
        for entry in parsed.entries() {
            assert!(
                matches!(entry.tier, TierReading::Parsed(_)),
                "{path}: {entry:?}"
            );
        }
    }
}

#[test]
fn an_eval_corpus_document_lists_sources_unless_it_declares_none_found() {
    for document in documents_with_sources() {
        let path = document.path.display();
        let body = document.followed_by_another_section();
        let declares_none = document.lines_opening_with("None found.") > 0;
        let as_declared = match SourcesSection::parse(&body) {
            SourcesSection::DeclaredEmpty { .. } => declares_none,
            SourcesSection::Populated { .. } => !declares_none,
            SourcesSection::Absent | SourcesSection::UndeclaredEmpty { .. } => {
                false
            }
        };
        assert!(as_declared, "{path}");
    }
}

#[test]
fn an_eval_corpus_document_is_cut_exactly_around_its_sources() {
    for document in documents_with_sources() {
        let path = document.path.display();
        let body = document.followed_by_another_section();
        let span = SourcesSection::parse(&body).span().expect("a span");
        assert_eq!(
            span.split(),
            (document.before.as_str(), FOLLOWING_SECTION),
            "{path}"
        );
    }
}
