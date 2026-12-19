#![allow(dead_code)]

pub mod lap;

use corpus::set::page::Bodies;
use corpus::set::page::BodyRead;
use corpus::set::page::Entry;
use corpus::set::page::Mark;
use corpus::set::page::MemberBody;
use corpus::set::page::MemberPresentation;
use corpus::set::page::MemberRecord;
use corpus::set::page::Pip;
use corpus::set::page::Section;
use corpus::set::page::SectionContent;
use corpus::set::page::SetPageDocument;
use corpus::set::page::SetSnapshot;
use corpus::set::page::Span;
use corpus::set::page::Text;
use corpus::set::page::Token;
use corpus::set::page::TokenStyle;
use corpus::set::page::Tone;
use research::topic::member::Member;
use research::topic::reading::TopicReading;
use research::topic::recognition::Recognitions;
use research::topic::round_documents::OutlineText;
use research_views::member_sources::MemberSources;
use research_views::topic_page::topic_page;
use research_views::unicode_tables::UnicodeTables;

pub const ROOT: &str = "manifest.md";

pub type Files = Vec<(&'static str, String)>;

pub fn document(frontmatter: &str) -> String {
    format!("---\n{frontmatter}\n---\n\nBody.\n")
}

pub fn record(path: &str, text: &str) -> MemberRecord {
    MemberRecord {
        path: path.to_owned(),
        title: path.to_owned(),
        frontmatter: corpus_adapters::document::parse(text.as_bytes()).state,
    }
}

pub fn snapshot(set_id: &str, files: &[(&str, String)]) -> SetSnapshot {
    let root = files
        .iter()
        .find(|(path, _)| *path == ROOT)
        .map_or_else(|| record(ROOT, ""), |(path, text)| record(path, text));
    SetSnapshot {
        set_id: set_id.to_owned(),
        root,
        members: files
            .iter()
            .filter(|(path, _)| *path != ROOT)
            .map(|(path, text)| record(path, text))
            .collect(),
    }
}

pub fn bodies_of(files: &[(&str, String)]) -> Bodies {
    files
        .iter()
        .map(|(path, text)| ((*path).to_owned(), BodyRead::Read(text.clone())))
        .collect()
}

pub fn reading_with(
    set_id: &str,
    files: &[(&str, String)],
    outline: OutlineText,
) -> TopicReading {
    let set = snapshot(set_id, files);
    let members: Vec<Member> = set
        .members
        .iter()
        .map(|record| Member::of(&record.path, &record.frontmatter))
        .collect();
    TopicReading::of(
        set_id,
        &Member::of(&set.root.path, &set.root.frontmatter),
        &Recognitions::of(&members),
        outline,
        &UnicodeTables,
    )
}

pub fn page_of(set_id: &str, files: &[(&str, String)]) -> SetPageDocument {
    let outline = files
        .iter()
        .find(|(path, _)| *path == "outline.md")
        .map_or(OutlineText::Absent, |(_, text)| {
            OutlineText::Read(text.clone())
        });
    let bodies = bodies_of(files);
    let sources = MemberSources::read_from(&snapshot(set_id, files), &bodies);
    topic_page(&reading_with(set_id, files, outline), &sources)
}

pub fn plain(text: &str) -> Text {
    Text::plain(text)
}

pub fn at_path(path: &str, rest: &str) -> Text {
    Text(vec![
        Span::Code(path.to_owned()),
        Span::Plain(rest.to_owned()),
    ])
}

pub fn mark(tone: Tone, text: &str) -> Mark {
    Mark::new(tone, text)
}

pub fn split(tone: Tone, text: &str, detail: &str) -> Mark {
    Mark {
        detail: Some(detail.to_owned()),
        ..Mark::new(tone, text)
    }
}

pub fn chip(
    tone: Tone,
    pip: Pip,
    profile: &str,
    state: &str,
    href: Option<&str>,
) -> Mark {
    Mark {
        pip: Some(pip),
        detail: Some(state.to_owned()),
        href: href.map(str::to_owned),
        ..Mark::new(tone, profile)
    }
}

pub fn token(style: TokenStyle, text: &str) -> Token {
    Token {
        style,
        text: text.to_owned(),
    }
}

pub fn emphasis(text: &str) -> Token {
    token(TokenStyle::Emphasis, text)
}

pub fn muted(text: &str) -> Token {
    token(TokenStyle::Muted, text)
}

pub fn labelled(label: &str, path: &str) -> Entry {
    Entry {
        label: Some(plain(label)),
        path: Some(path.to_owned()),
        ..Entry::link(path)
    }
}

pub fn empty_note(title: &str, body: &str) -> Entry {
    Entry {
        label: Some(plain(title)),
        ..Entry::note(vec![plain(body)])
    }
}

pub fn presentation(
    path: &str,
    title: &str,
    marks: Vec<Mark>,
) -> MemberPresentation {
    MemberPresentation {
        path: path.to_owned(),
        title: Some(title.to_owned()),
        marks,
        notes: Vec::new(),
        body: MemberBody::default(),
    }
}

pub fn section<'d>(
    page: &'d SetPageDocument,
    title: &str,
) -> Option<&'d Section> {
    page.sections.iter().find(|section| section.title == title)
}

pub fn entries(section: Option<&Section>) -> &[Entry] {
    match section.map(|section| &section.content) {
        Some(SectionContent::Entries(entries)) => entries,
        Some(SectionContent::Groups(_)) | None => &[],
    }
}

pub fn member<'d>(
    page: &'d SetPageDocument,
    path: &str,
) -> Option<&'d MemberPresentation> {
    page.members.iter().find(|member| member.path == path)
}
