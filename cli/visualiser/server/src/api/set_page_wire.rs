//! A set page document as the API serves it: every key present, an absent
//! value `null`, and each enumerated value written by its corpus name.

use std::collections::HashMap;

use corpus::set::page;
use serde::Serialize;

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct SetPageDocumentResponse {
    header: PageHeader,
    banner: Option<Notice>,
    default_member: Option<String>,
    sections: Vec<Section>,
    members: Vec<MemberPresentation>,
}

#[derive(Debug, Serialize)]
struct PageHeader {
    title: String,
    marks: Vec<Mark>,
    meta: Option<Text>,
}

#[derive(Debug, Serialize)]
struct Section {
    title: String,
    count: Option<u32>,
    note: Option<Text>,
    empty: Option<EmptyState>,
    groups: Option<Vec<Group>>,
    entries: Option<Vec<Entry>>,
}

#[derive(Debug, Serialize)]
struct EmptyState {
    title: String,
    body: Text,
}

#[derive(Debug, Serialize)]
struct Group {
    tag: Option<String>,
    heading: String,
    subheading: Option<String>,
    empty: Option<Text>,
    entries: Vec<Entry>,
}

#[derive(Debug, Serialize)]
struct Entry {
    href: Option<String>,
    label: Option<Text>,
    path: Option<String>,
    tag: Option<String>,
    tokens: Vec<Token>,
    marks: Vec<Mark>,
    notes: Vec<Text>,
    details: Option<Details>,
    reveal: &'static str,
    children: Vec<Entry>,
}

#[derive(Debug, Serialize)]
struct Token {
    style: &'static str,
    text: String,
}

#[derive(Debug, Serialize)]
struct Details {
    heading: String,
    items: Vec<Text>,
}

#[derive(Debug, Serialize)]
struct MemberPresentation {
    path: String,
    title: Option<String>,
    marks: Vec<Mark>,
    notes: Vec<Text>,
    body: MemberBody,
}

#[derive(Debug, Serialize)]
struct MemberBody {
    replacements: Vec<Replacement>,
    unreadable: Option<Notice>,
    etag: Option<String>,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct Replacement {
    first_line: usize,
    last_line: usize,
    block: Block,
}

#[derive(Debug, Serialize)]
#[serde(tag = "kind", rename_all = "lowercase")]
enum Block {
    Checklist(Checklist),
    Sources(Sources),
}

#[derive(Debug, Serialize)]
struct Checklist {
    summary: Option<Text>,
    groups: Vec<ChecklistGroup>,
}

#[derive(Debug, Serialize)]
struct ChecklistGroup {
    heading: Option<String>,
    items: Vec<ChecklistItem>,
}

#[derive(Debug, Serialize)]
struct ChecklistItem {
    checked: bool,
    tag: Option<String>,
    text: Text,
    meta: Vec<Text>,
    chips: Vec<Mark>,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct Sources {
    heading: String,
    entries: Vec<SourceEntry>,
    empty_state: Option<String>,
    unread: Option<UnreadLines>,
    link_opens_in_new_tab: String,
}

#[derive(Debug, Serialize)]
struct SourceEntry {
    title: String,
    url: Option<String>,
    tier: SourceTier,
    venue: Option<String>,
    metadata: Vec<SourceMetadataPair>,
}

#[derive(Debug, Serialize)]
#[serde(tag = "kind", rename_all = "lowercase")]
enum SourceTier {
    Tiered(Box<TieredSource>),
    Rejected(RejectedTier),
}

#[derive(Debug, Serialize)]
struct TieredSource {
    base: Mark,
    retracted: Option<Mark>,
    withdrawn: Option<Mark>,
    also: Vec<Mark>,
}

#[derive(Debug, Serialize)]
struct RejectedTier {
    label: String,
    text: String,
}

#[derive(Debug, Serialize)]
struct SourceMetadataPair {
    key: String,
    value: String,
}

#[derive(Debug, Serialize)]
struct UnreadLines {
    summary: String,
    lines: Vec<String>,
}

#[derive(Debug, Serialize)]
struct Mark {
    tone: &'static str,
    pip: Option<&'static str>,
    text: String,
    detail: Option<String>,
    href: Option<String>,
}

#[derive(Debug, Serialize)]
struct Notice {
    tone: &'static str,
    title: Option<String>,
    body: Text,
    link: Option<Link>,
}

#[derive(Debug, Serialize)]
struct Text(Vec<Span>);

#[derive(Debug, Serialize)]
#[serde(tag = "kind", rename_all = "lowercase")]
enum Span {
    Plain { text: String },
    Code { text: String },
    Link(Link),
}

#[derive(Debug, Serialize)]
struct Link {
    href: String,
    text: String,
}

fn all<T, U: From<T>>(items: Vec<T>) -> Vec<U> {
    items.into_iter().map(U::from).collect()
}

impl SetPageDocumentResponse {
    /// `body_etags` holds, by member path, the etag of each body the view
    /// read.
    pub(crate) fn of(
        document: page::SetPageDocument,
        body_etags: &HashMap<String, String>,
    ) -> Self {
        Self {
            header: document.header.into(),
            banner: document.banner.map(Notice::from),
            default_member: document.default_member,
            sections: all(document.sections),
            members: document
                .members
                .into_iter()
                .map(|member| {
                    let etag = member
                        .body
                        .etag_vouched_for(
                            body_etags.get(&member.path).map(String::as_str),
                        )
                        .map(str::to_owned);
                    MemberPresentation::of(member, etag)
                })
                .collect(),
        }
    }
}

impl From<page::PageHeader> for PageHeader {
    fn from(header: page::PageHeader) -> Self {
        Self {
            title: header.title,
            marks: all(header.marks),
            meta: header.meta.map(Text::from),
        }
    }
}

impl From<page::Section> for Section {
    fn from(section: page::Section) -> Self {
        let (groups, entries) = match section.content {
            page::SectionContent::Groups(groups) => (Some(all(groups)), None),
            page::SectionContent::Entries(entries) => {
                (None, Some(all(entries)))
            }
        };
        Self {
            title: section.title,
            count: section.count,
            note: section.note.map(Text::from),
            empty: section.empty.map(EmptyState::from),
            groups,
            entries,
        }
    }
}

impl From<page::EmptyState> for EmptyState {
    fn from(empty: page::EmptyState) -> Self {
        Self {
            title: empty.title,
            body: empty.body.into(),
        }
    }
}

impl From<page::Group> for Group {
    fn from(group: page::Group) -> Self {
        Self {
            tag: group.tag,
            heading: group.heading,
            subheading: group.subheading,
            empty: group.empty.map(Text::from),
            entries: all(group.entries),
        }
    }
}

impl From<page::Entry> for Entry {
    fn from(entry: page::Entry) -> Self {
        Self {
            href: entry.href,
            label: entry.label.map(Text::from),
            path: entry.path,
            tag: entry.tag,
            tokens: all(entry.tokens),
            marks: all(entry.marks),
            notes: all(entry.notes),
            details: entry.details.map(Details::from),
            reveal: entry.reveal.name(),
            children: all(entry.children),
        }
    }
}

impl From<page::Token> for Token {
    fn from(token: page::Token) -> Self {
        Self {
            style: token.style.name(),
            text: token.text,
        }
    }
}

impl From<page::Details> for Details {
    fn from(details: page::Details) -> Self {
        Self {
            heading: details.heading,
            items: all(details.items),
        }
    }
}

impl MemberPresentation {
    fn of(member: page::MemberPresentation, etag: Option<String>) -> Self {
        Self {
            path: member.path,
            title: member.title,
            marks: all(member.marks),
            notes: all(member.notes),
            body: MemberBody {
                replacements: all(member.body.replacements),
                unreadable: member.body.unreadable.map(Notice::from),
                etag,
            },
        }
    }
}

impl From<page::Replacement> for Replacement {
    fn from(replacement: page::Replacement) -> Self {
        Self {
            first_line: replacement.first_line,
            last_line: replacement.last_line,
            block: replacement.block.into(),
        }
    }
}

impl From<page::Block> for Block {
    fn from(block: page::Block) -> Self {
        match block {
            page::Block::Checklist(checklist) => {
                Self::Checklist(checklist.into())
            }
            page::Block::Sources(sources) => Self::Sources(sources.into()),
        }
    }
}

impl From<page::Checklist> for Checklist {
    fn from(checklist: page::Checklist) -> Self {
        Self {
            summary: checklist.summary.map(Text::from),
            groups: all(checklist.groups),
        }
    }
}

impl From<page::ChecklistGroup> for ChecklistGroup {
    fn from(group: page::ChecklistGroup) -> Self {
        Self {
            heading: group.heading,
            items: all(group.items),
        }
    }
}

impl From<page::ChecklistItem> for ChecklistItem {
    fn from(item: page::ChecklistItem) -> Self {
        Self {
            checked: item.checked,
            tag: item.tag,
            text: item.text.into(),
            meta: all(item.meta),
            chips: all(item.chips),
        }
    }
}

impl From<page::Sources> for Sources {
    fn from(sources: page::Sources) -> Self {
        Self {
            heading: sources.heading,
            entries: all(sources.entries),
            empty_state: sources.empty_state,
            unread: sources.unread.map(UnreadLines::from),
            link_opens_in_new_tab: sources.link_opens_in_new_tab,
        }
    }
}

impl From<page::SourceEntry> for SourceEntry {
    fn from(entry: page::SourceEntry) -> Self {
        Self {
            title: entry.title,
            url: entry.url.map(|url| url.as_str().to_owned()),
            tier: entry.tier.into(),
            venue: entry.venue,
            metadata: all(entry.metadata),
        }
    }
}

impl From<page::SourceTier> for SourceTier {
    fn from(tier: page::SourceTier) -> Self {
        match tier {
            page::SourceTier::Tiered(tiered) => {
                Self::Tiered(Box::new((*tiered).into()))
            }
            page::SourceTier::Rejected(rejected) => {
                Self::Rejected(rejected.into())
            }
        }
    }
}

impl From<page::TieredSource> for TieredSource {
    fn from(tiered: page::TieredSource) -> Self {
        Self {
            base: tiered.base.into(),
            retracted: tiered.retracted.map(Mark::from),
            withdrawn: tiered.withdrawn.map(Mark::from),
            also: all(tiered.also),
        }
    }
}

impl From<page::RejectedTier> for RejectedTier {
    fn from(rejected: page::RejectedTier) -> Self {
        Self {
            label: rejected.label,
            text: rejected.text,
        }
    }
}

impl From<page::SourceMetadataPair> for SourceMetadataPair {
    fn from(pair: page::SourceMetadataPair) -> Self {
        Self {
            key: pair.key,
            value: pair.value,
        }
    }
}

impl From<page::UnreadLines> for UnreadLines {
    fn from(unread: page::UnreadLines) -> Self {
        Self {
            summary: unread.summary,
            lines: unread.lines,
        }
    }
}

impl From<page::Mark> for Mark {
    fn from(mark: page::Mark) -> Self {
        Self {
            tone: mark.tone.name(),
            pip: mark.pip.map(page::Pip::name),
            text: mark.text,
            detail: mark.detail,
            href: mark.href,
        }
    }
}

impl From<page::Notice> for Notice {
    fn from(notice: page::Notice) -> Self {
        Self {
            tone: notice.tone.name(),
            title: notice.title,
            body: notice.body.into(),
            link: notice.link.map(Link::from),
        }
    }
}

impl From<page::Text> for Text {
    fn from(text: page::Text) -> Self {
        Self(all(text.0))
    }
}

impl From<page::Span> for Span {
    fn from(span: page::Span) -> Self {
        match span {
            page::Span::Plain(text) => Self::Plain { text },
            page::Span::Code(text) => Self::Code { text },
            page::Span::Link(link) => Self::Link(link.into()),
        }
    }
}

impl From<page::Link> for Link {
    fn from(link: page::Link) -> Self {
        Self {
            href: link.href,
            text: link.text,
        }
    }
}

#[cfg(test)]
mod tests {
    use corpus::set::page::{
        Block, Checklist, ChecklistGroup, ChecklistItem, Details, EmptyState,
        Entry, Group, Link, Mark, MemberBody, MemberPresentation, Notice,
        NoticeTone, PageHeader, Pip, RejectedTier, Replacement, Reveal,
        Section, SectionContent, SetPageDocument, SourceEntry,
        SourceMetadataPair, SourceTier, Sources, Span, Stage, Text,
        TieredSource, Token, TokenStyle, Tone, UnreadLines, WebAddress,
    };
    use serde_json::{json, Value};

    use std::collections::HashMap;

    use super::SetPageDocumentResponse;

    fn served(document: SetPageDocument) -> Value {
        serde_json::to_value(SetPageDocumentResponse::of(
            document,
            &HashMap::new(),
        ))
        .unwrap()
    }

    fn document(sections: Vec<Section>) -> SetPageDocument {
        SetPageDocument {
            header: PageHeader {
                title: "Set".to_owned(),
                marks: Vec::new(),
                meta: None,
            },
            banner: None,
            default_member: None,
            sections,
            members: Vec::new(),
        }
    }

    fn token(style: TokenStyle, text: &str) -> Token {
        Token {
            style,
            text: text.to_owned(),
        }
    }

    fn split(tone: Tone, text: &str, detail: &str) -> Mark {
        Mark {
            detail: Some(detail.to_owned()),
            ..Mark::new(tone, text)
        }
    }

    const SPEC_EXAMPLE: &str = r#"{
  "header": {
    "title": "LLM agent planning",
    "marks": [
      { "tone": "stage-3", "pip": null, "text": "Researching",
        "detail": null, "href": null },
      { "tone": "strong", "pip": null, "text": "reopened",
        "detail": null, "href": null }
    ],
    "meta": [{ "kind": "plain", "text": "2 rounds · 10 findings" }]
  },
  "banner": null,
  "defaultMember": "synthesis.md",
  "sections": [
    { "title": "Findings", "count": 10, "note": null, "empty": null,
      "groups": [
        { "tag": "Q1", "heading": "How do agents plan?",
          "subheading": "round 1", "empty": null,
          "entries": [
            { "href": "findings/01-how-do-agents-plan-web.md",
              "label": null, "path": null, "tag": null,
              "tokens": [
                { "style": "emphasis", "text": "web" },
                { "style": "muted", "text": "depth 2" },
                { "style": "muted", "text": "round 1" } ],
              "marks": [], "notes": [], "details": null,
              "reveal": "while-open",
              "children": [
                { "href": "findings/01-how-do-agents-plan-web.levels/1.md",
                  "label": [{ "kind": "plain", "text": "What is a plan?" }],
                  "path": null,
                  "tag": "1",
                  "tokens": [{ "style": "muted", "text": "level 1" }],
                  "marks": [], "notes": [],
                  "details": { "heading": "follow-ups",
                    "items": [[{ "kind": "plain",
                                 "text": "How deep do plans go?" }]] },
                  "reveal": "always", "children": [] } ] } ] } ],
      "entries": null }
  ],
  "members": [
    { "path": "synthesis.md", "title": null,
      "marks": [
        { "tone": "amber", "pip": null, "text": "stale",
          "detail": "covers 1 of 2 rounds", "href": null } ],
      "notes": [],
      "body": {
        "replacements": [
          { "firstLine": 24, "lastLine": 28,
            "block": {
              "kind": "sources", "heading": "Sources",
              "entries": [
                { "title": "Planning survey",
                  "url": "https://blog.example/planning",
                  "tier": {
                    "kind": "tiered",
                    "base": { "tone": "strong", "pip": "hollow",
                      "text": "tier-2", "detail": "reputable secondary",
                      "href": null },
                    "retracted": null, "withdrawn": null,
                    "also": [
                      { "tone": "quiet", "pip": null,
                        "text": "also tier-1", "detail": null,
                        "href": null } ] },
                  "venue": "blog.example",
                  "metadata": [{ "key": "accessed", "value": "2026-12-01" }] },
                { "title": "Agent notes", "url": null,
                  "tier": { "kind": "rejected",
                    "label": "unrecognised tier", "text": "tier-4" },
                  "venue": null, "metadata": [] } ],
              "emptyState": null,
              "unread": {
                "summary": "1 line in this section could not be read",
                "lines": ["See the appendix for more."] },
              "linkOpensInNewTab": "opens in a new tab" } } ],
        "unreadable": null,
        "etag": "sha256-1f2e3d4c" } }
  ]
}"#;

    #[test]
    fn the_spec_example_serialises_as_written() {
        let level_note = Entry {
            label: Some(Text::plain("What is a plan?")),
            tag: Some("1".to_owned()),
            tokens: vec![token(TokenStyle::Muted, "level 1")],
            details: Some(Details {
                heading: "follow-ups".to_owned(),
                items: vec![Text::plain("How deep do plans go?")],
            }),
            ..Entry::link("findings/01-how-do-agents-plan-web.levels/1.md")
        };
        let finding = Entry {
            tokens: vec![
                token(TokenStyle::Emphasis, "web"),
                token(TokenStyle::Muted, "depth 2"),
                token(TokenStyle::Muted, "round 1"),
            ],
            reveal: Reveal::WhileOpen,
            children: vec![level_note],
            ..Entry::link("findings/01-how-do-agents-plan-web.md")
        };
        let planning_survey = SourceEntry {
            title: "Planning survey".to_owned(),
            url: WebAddress::parse("https://blog.example/planning"),
            tier: SourceTier::Tiered(Box::new(TieredSource {
                base: Mark {
                    pip: Some(Pip::Hollow),
                    detail: Some("reputable secondary".to_owned()),
                    ..Mark::new(Tone::Strong, "tier-2")
                },
                retracted: None,
                withdrawn: None,
                also: vec![Mark::new(Tone::Quiet, "also tier-1")],
            })),
            venue: Some("blog.example".to_owned()),
            metadata: vec![metadata("accessed", "2026-12-01")],
        };
        let agent_notes = SourceEntry {
            title: "Agent notes".to_owned(),
            url: None,
            tier: SourceTier::Rejected(RejectedTier {
                label: "unrecognised tier".to_owned(),
                text: "tier-4".to_owned(),
            }),
            venue: None,
            metadata: Vec::new(),
        };
        let example = SetPageDocument {
            header: PageHeader {
                title: "LLM agent planning".to_owned(),
                marks: vec![
                    Mark::new(Tone::Stage(Stage::Third), "Researching"),
                    Mark::new(Tone::Strong, "reopened"),
                ],
                meta: Some(Text::plain("2 rounds · 10 findings")),
            },
            banner: None,
            default_member: Some("synthesis.md".to_owned()),
            sections: vec![Section {
                title: "Findings".to_owned(),
                count: Some(10),
                note: None,
                empty: None,
                content: SectionContent::Groups(vec![Group {
                    tag: Some("Q1".to_owned()),
                    heading: "How do agents plan?".to_owned(),
                    subheading: Some("round 1".to_owned()),
                    empty: None,
                    entries: vec![finding],
                }]),
            }],
            members: vec![MemberPresentation {
                path: "synthesis.md".to_owned(),
                title: None,
                marks: vec![split(
                    Tone::Amber,
                    "stale",
                    "covers 1 of 2 rounds",
                )],
                notes: Vec::new(),
                body: MemberBody {
                    replacements: vec![Replacement {
                        first_line: 24,
                        last_line: 28,
                        block: Block::Sources(Sources {
                            heading: "Sources".to_owned(),
                            entries: vec![planning_survey, agent_notes],
                            empty_state: None,
                            unread: Some(UnreadLines {
                                summary:
                                    "1 line in this section could not be read"
                                        .to_owned(),
                                lines: vec![
                                    "See the appendix for more.".to_owned()
                                ],
                            }),
                            link_opens_in_new_tab: "opens in a new tab"
                                .to_owned(),
                        }),
                    }],
                    unreadable: None,
                },
            }],
        };
        let etags = HashMap::from([(
            "synthesis.md".to_owned(),
            "sha256-1f2e3d4c".to_owned(),
        )]);

        assert_eq!(
            serde_json::to_value(SetPageDocumentResponse::of(example, &etags))
                .unwrap(),
            serde_json::from_str::<Value>(SPEC_EXAMPLE).unwrap()
        );
    }

    #[test]
    fn every_tone_pip_style_and_reveal_is_written_by_its_name() {
        let tones = [
            Tone::Neutral,
            Tone::Quiet,
            Tone::Strong,
            Tone::Accent,
            Tone::Green,
            Tone::Amber,
            Tone::Red,
        ]
        .into_iter()
        .chain(Stage::ALL.map(Tone::Stage));
        let pips = [Some(Pip::Filled), Some(Pip::Hollow), Some(Pip::Faded)];
        let marks = tones
            .zip(pips.into_iter().cycle())
            .map(|(tone, pip)| Mark {
                pip,
                ..Mark::new(tone, "m")
            })
            .collect();
        let entry = Entry {
            tokens: vec![
                token(TokenStyle::Emphasis, "e"),
                token(TokenStyle::Muted, "u"),
                token(TokenStyle::Mono, "o"),
            ],
            marks,
            reveal: Reveal::WhileOpen,
            children: vec![Entry::link("child.md")],
            ..Entry::link("parent.md")
        };
        let section = Section {
            title: "Entries".to_owned(),
            count: None,
            note: None,
            empty: None,
            content: SectionContent::Entries(vec![entry]),
        };

        let mark = |tone: &str, pip: &str| {
            json!({
                "tone": tone, "pip": pip, "text": "m", "detail": null,
                "href": null,
            })
        };
        assert_eq!(
            served(document(vec![section]))["sections"][0]["entries"],
            json!([{
                "href": "parent.md", "label": null, "path": null, "tag": null,
                "tokens": [
                    { "style": "emphasis", "text": "e" },
                    { "style": "muted", "text": "u" },
                    { "style": "mono", "text": "o" },
                ],
                "marks": [
                    mark("neutral", "filled"),
                    mark("quiet", "hollow"),
                    mark("strong", "faded"),
                    mark("accent", "filled"),
                    mark("green", "hollow"),
                    mark("amber", "faded"),
                    mark("red", "filled"),
                    mark("stage-1", "hollow"),
                    mark("stage-2", "faded"),
                    mark("stage-3", "filled"),
                    mark("stage-4", "hollow"),
                    mark("stage-5", "faded"),
                ],
                "notes": [], "details": null, "reveal": "while-open",
                "children": [{
                    "href": "child.md", "label": null, "path": null,
                    "tag": null, "tokens": [], "marks": [], "notes": [],
                    "details": null, "reveal": "always", "children": [],
                }],
            }])
        );
    }

    #[test]
    fn a_section_of_entries_writes_its_groups_as_null_and_a_note_entry() {
        let note_entry = Entry {
            label: Some(Text::plain("No brief.md")),
            path: Some("brief.md".to_owned()),
            tag: Some("B".to_owned()),
            ..Entry::note(vec![Text(vec![
                Span::Plain("see ".to_owned()),
                Span::Code("brief.md".to_owned()),
                Span::Link(Link {
                    href: "outline.md".to_owned(),
                    text: "the outline".to_owned(),
                }),
            ])])
        };
        let section = Section {
            title: "Set".to_owned(),
            count: Some(1),
            note: Some(Text::plain("a note")),
            empty: Some(EmptyState {
                title: "Nothing yet".to_owned(),
                body: Text::plain("Nothing is here."),
            }),
            content: SectionContent::Entries(vec![note_entry]),
        };

        assert_eq!(
            served(document(vec![section]))["sections"],
            json!([{
                "title": "Set",
                "count": 1,
                "note": [{ "kind": "plain", "text": "a note" }],
                "empty": {
                    "title": "Nothing yet",
                    "body": [{ "kind": "plain", "text": "Nothing is here." }],
                },
                "groups": null,
                "entries": [{
                    "href": null,
                    "label": [{ "kind": "plain", "text": "No brief.md" }],
                    "path": "brief.md",
                    "tag": "B",
                    "tokens": [],
                    "marks": [],
                    "notes": [[
                        { "kind": "plain", "text": "see " },
                        { "kind": "code", "text": "brief.md" },
                        { "kind": "link", "href": "outline.md", "text": "the outline" },
                    ]],
                    "details": null,
                    "reveal": "always",
                    "children": [],
                }],
            }])
        );
    }

    #[test]
    fn a_member_body_writes_its_checklist_replacement() {
        let chip = Mark {
            pip: Some(Pip::Filled),
            detail: Some("researched".to_owned()),
            href: Some("findings/01-a-web.md".to_owned()),
            ..Mark::new(Tone::Accent, "web")
        };
        let member = MemberPresentation {
            path: "outline.md".to_owned(),
            title: Some("Outline".to_owned()),
            marks: vec![Mark::new(Tone::Neutral, "outline")],
            notes: vec![Text::plain("a member note")],
            body: MemberBody {
                replacements: vec![Replacement {
                    first_line: 5,
                    last_line: 9,
                    block: Block::Checklist(Checklist {
                        summary: Some(Text::plain("1 round")),
                        groups: vec![
                            ChecklistGroup {
                                heading: None,
                                items: Vec::new(),
                            },
                            ChecklistGroup {
                                heading: Some("Round 1".to_owned()),
                                items: vec![ChecklistItem {
                                    checked: true,
                                    tag: Some("Q1".to_owned()),
                                    text: Text::plain("A?"),
                                    meta: vec![Text::plain("also round 2")],
                                    chips: vec![chip],
                                }],
                            },
                        ],
                    }),
                }],
                unreadable: None,
            },
        };

        assert_eq!(
            served(SetPageDocument {
                members: vec![member],
                ..document(Vec::new())
            })["members"],
            json!([{
                "path": "outline.md",
                "title": "Outline",
                "marks": [{
                    "tone": "neutral", "pip": null, "text": "outline",
                    "detail": null, "href": null,
                }],
                "notes": [[{ "kind": "plain", "text": "a member note" }]],
                "body": {
                    "replacements": [{
                        "firstLine": 5,
                        "lastLine": 9,
                        "block": {
                            "kind": "checklist",
                            "summary": [{ "kind": "plain", "text": "1 round" }],
                            "groups": [
                                { "heading": null, "items": [] },
                                {
                                    "heading": "Round 1",
                                    "items": [{
                                        "checked": true,
                                        "tag": "Q1",
                                        "text": [{ "kind": "plain", "text": "A?" }],
                                        "meta": [[{ "kind": "plain", "text": "also round 2" }]],
                                        "chips": [{
                                            "tone": "accent",
                                            "pip": "filled",
                                            "text": "web",
                                            "detail": "researched",
                                            "href": "findings/01-a-web.md",
                                        }],
                                    }],
                                },
                            ],
                        },
                    }],
                    "unreadable": null,
                    "etag": null,
                },
            }])
        );
    }

    fn member_with(replacements: Vec<Replacement>) -> MemberPresentation {
        MemberPresentation {
            path: "findings/01-a-web.md".to_owned(),
            title: None,
            marks: Vec::new(),
            notes: Vec::new(),
            body: MemberBody {
                replacements,
                unreadable: None,
            },
        }
    }

    #[test]
    fn a_member_without_replacements_serves_no_etag() {
        let checklist = Replacement {
            first_line: 1,
            last_line: 1,
            block: Block::Checklist(Checklist {
                summary: None,
                groups: Vec::new(),
            }),
        };
        let rewritten = MemberPresentation {
            path: "outline.md".to_owned(),
            ..member_with(vec![checklist])
        };
        let untouched = member_with(Vec::new());
        let etags = HashMap::from([
            ("outline.md".to_owned(), "sha256-a".to_owned()),
            ("findings/01-a-web.md".to_owned(), "sha256-b".to_owned()),
        ]);

        let served = serde_json::to_value(SetPageDocumentResponse::of(
            SetPageDocument {
                members: vec![rewritten, untouched],
                ..document(Vec::new())
            },
            &etags,
        ))
        .unwrap();

        let served_etags: Vec<&Value> = served["members"]
            .as_array()
            .unwrap()
            .iter()
            .map(|member| &member["body"]["etag"])
            .collect();
        assert_eq!(served_etags, [&json!("sha256-a"), &Value::Null]);
    }

    fn metadata(key: &str, value: &str) -> SourceMetadataPair {
        SourceMetadataPair {
            key: key.to_owned(),
            value: value.to_owned(),
        }
    }

    #[test]
    fn a_member_body_writes_its_sources_replacement() {
        let tiered = SourceEntry {
            title: "Agent survey".to_owned(),
            url: WebAddress::parse("https://a.example/survey"),
            tier: SourceTier::Tiered(Box::new(TieredSource {
                base: Mark {
                    pip: Some(Pip::Faded),
                    detail: Some("unvetted".to_owned()),
                    ..Mark::new(Tone::Quiet, "tier-3")
                },
                retracted: Some(Mark::new(Tone::Red, "retracted")),
                withdrawn: Some(Mark::new(Tone::Red, "withdrawn")),
                also: vec![
                    Mark::new(Tone::Quiet, "also tier-2"),
                    Mark::new(Tone::Quiet, "also tier-1"),
                ],
            })),
            venue: Some("Example Blog".to_owned()),
            metadata: vec![
                metadata("doi", "10.1/x"),
                metadata("accessed", "2026-12-01"),
            ],
        };
        let rejected = SourceEntry {
            title: "Odd source".to_owned(),
            url: None,
            tier: SourceTier::Rejected(RejectedTier {
                label: "unrecognised tier".to_owned(),
                text: "tier-4".to_owned(),
            }),
            venue: None,
            metadata: Vec::new(),
        };
        let listed = Replacement {
            first_line: 12,
            last_line: 18,
            block: Block::Sources(Sources {
                heading: "Sources".to_owned(),
                entries: vec![tiered, rejected],
                empty_state: None,
                unread: Some(UnreadLines {
                    summary: "1 line in this section could not be read"
                        .to_owned(),
                    lines: vec!["  - doi: 10.1/x".to_owned()],
                }),
                link_opens_in_new_tab: "opens in a new tab".to_owned(),
            }),
        };
        let declared_empty = Replacement {
            first_line: 20,
            last_line: 22,
            block: Block::Sources(Sources {
                heading: "Sources".to_owned(),
                entries: Vec::new(),
                empty_state: Some("No sources found.".to_owned()),
                unread: None,
                link_opens_in_new_tab: "opens in a new tab".to_owned(),
            }),
        };

        let mark = |tone: &str, pip: Value, text: &str, detail: Value| {
            json!({
                "tone": tone, "pip": pip, "text": text, "detail": detail,
                "href": null,
            })
        };
        assert_eq!(
            served(SetPageDocument {
                members: vec![member_with(vec![listed, declared_empty])],
                ..document(Vec::new())
            })["members"][0]["body"]["replacements"],
            json!([
                {
                    "firstLine": 12,
                    "lastLine": 18,
                    "block": {
                        "kind": "sources",
                        "heading": "Sources",
                        "entries": [
                            {
                                "title": "Agent survey",
                                "url": "https://a.example/survey",
                                "tier": {
                                    "kind": "tiered",
                                    "base": mark(
                                        "quiet", json!("faded"), "tier-3",
                                        json!("unvetted"),
                                    ),
                                    "retracted": mark(
                                        "red", Value::Null, "retracted",
                                        Value::Null,
                                    ),
                                    "withdrawn": mark(
                                        "red", Value::Null, "withdrawn",
                                        Value::Null,
                                    ),
                                    "also": [
                                        mark(
                                            "quiet", Value::Null,
                                            "also tier-2", Value::Null,
                                        ),
                                        mark(
                                            "quiet", Value::Null,
                                            "also tier-1", Value::Null,
                                        ),
                                    ],
                                },
                                "venue": "Example Blog",
                                "metadata": [
                                    { "key": "doi", "value": "10.1/x" },
                                    { "key": "accessed", "value": "2026-12-01" },
                                ],
                            },
                            {
                                "title": "Odd source",
                                "url": null,
                                "tier": {
                                    "kind": "rejected",
                                    "label": "unrecognised tier",
                                    "text": "tier-4",
                                },
                                "venue": null,
                                "metadata": [],
                            },
                        ],
                        "emptyState": null,
                        "unread": {
                            "summary": "1 line in this section could not be read",
                            "lines": ["  - doi: 10.1/x"],
                        },
                        "linkOpensInNewTab": "opens in a new tab",
                    },
                },
                {
                    "firstLine": 20,
                    "lastLine": 22,
                    "block": {
                        "kind": "sources",
                        "heading": "Sources",
                        "entries": [],
                        "emptyState": "No sources found.",
                        "unread": null,
                        "linkOpensInNewTab": "opens in a new tab",
                    },
                },
            ])
        );
    }

    #[test]
    fn notices_write_their_tone_and_a_title_or_none() {
        let unreadable = MemberPresentation {
            path: "outline.md".to_owned(),
            title: None,
            marks: Vec::new(),
            notes: Vec::new(),
            body: MemberBody {
                replacements: Vec::new(),
                unreadable: Some(Notice {
                    tone: NoticeTone::Neutral,
                    title: None,
                    body: Text::plain("could not be read"),
                    link: None,
                }),
            },
        };
        let served = served(SetPageDocument {
            banner: Some(Notice {
                tone: NoticeTone::Error,
                title: Some("Set manifest unreadable".to_owned()),
                body: Text::plain("no status"),
                link: Some(Link {
                    href: "manifest.md".to_owned(),
                    text: "Open manifest.md".to_owned(),
                }),
            }),
            members: vec![unreadable],
            ..document(vec![Section {
                title: "Warnings".to_owned(),
                count: None,
                note: None,
                empty: None,
                content: SectionContent::Groups(vec![Group {
                    tag: None,
                    heading: "Group".to_owned(),
                    subheading: None,
                    empty: Some(Text::plain("none")),
                    entries: Vec::new(),
                }]),
            }])
        });

        assert_eq!(
            served["banner"],
            json!({
                "tone": "error",
                "title": "Set manifest unreadable",
                "body": [{ "kind": "plain", "text": "no status" }],
                "link": { "href": "manifest.md", "text": "Open manifest.md" },
            })
        );
        assert_eq!(
            served["members"][0]["body"],
            json!({
                "replacements": [],
                "unreadable": {
                    "tone": "neutral",
                    "title": null,
                    "body": [{ "kind": "plain", "text": "could not be read" }],
                    "link": null,
                },
                "etag": null,
            })
        );
        assert_eq!(
            served["sections"][0],
            json!({
                "title": "Warnings", "count": null, "note": null,
                "empty": null,
                "groups": [{
                    "tag": null, "heading": "Group", "subheading": null,
                    "empty": [{ "kind": "plain", "text": "none" }], "entries": [],
                }],
                "entries": null,
            })
        );
        assert_eq!(
            [NoticeTone::Neutral, NoticeTone::Warn, NoticeTone::Error]
                .map(|tone| { served_tone(tone) }),
            ["neutral", "warn", "error"]
        );
    }

    fn served_tone(tone: NoticeTone) -> String {
        let notice = Notice {
            tone,
            title: None,
            body: Text(Vec::new()),
            link: None,
        };
        served(SetPageDocument {
            banner: Some(notice),
            ..document(Vec::new())
        })["banner"]["tone"]
            .as_str()
            .unwrap()
            .to_owned()
    }
}
