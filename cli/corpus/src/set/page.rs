//! A set page as a set's owning context presents it: the page's layout
//! and presentation as data, and the port through which a context presents
//! a set.

use std::fmt;

use crate::frontmatter::FrontmatterState;
use crate::set::SetDeclaration;

pub trait SetPresenter: Send + Sync {
    /// The very `static` the presenter's context registers for its set
    /// type, which the catalogue finds the type by, comparing addresses: an
    /// equal copy pairs with no set type.
    fn declaration(&self) -> &'static SetDeclaration;

    /// The view's name in its URL: one path segment, matching
    /// `^[a-z][a-z0-9-]*$`, and unique among the views of its set type.
    fn name(&self) -> &'static str;

    /// The set-relative paths of the members whose bodies `present` reads.
    /// They are read after the snapshot was taken, so a body can be newer
    /// than the frontmatter beside it.
    fn bodies_needed(&self, set: &SetSnapshot) -> Vec<String>;

    /// The page, from the snapshot and the bodies alone: the presenter
    /// reads nothing else.
    fn present(&self, set: &SetSnapshot, bodies: &Bodies) -> SetPageDocument;
}

impl fmt::Debug for dyn SetPresenter {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("SetPresenter")
            .field("name", &self.name())
            .finish()
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct SetSnapshot {
    pub set_id: String,
    pub root: MemberRecord,
    pub members: Vec<MemberRecord>,
}

impl SetSnapshot {
    #[must_use]
    pub fn document_paths(&self) -> Vec<String> {
        std::iter::once(&self.root)
            .chain(&self.members)
            .map(|record| record.path.clone())
            .collect()
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct MemberRecord {
    pub path: String,
    pub title: String,
    pub frontmatter: FrontmatterState,
}

#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Bodies(Vec<(String, BodyRead)>);

impl Bodies {
    /// `None` for a path that was not asked for or is not a member of the
    /// set, which the shell never reads; `Unreadable` for a member whose
    /// body could not be read as text.
    #[must_use]
    pub fn body(&self, path: &str) -> Option<&BodyRead> {
        self.0
            .iter()
            .find(|(read_at, _)| read_at == path)
            .map(|(_, body)| body)
    }
}

impl FromIterator<(String, BodyRead)> for Bodies {
    fn from_iter<I: IntoIterator<Item = (String, BodyRead)>>(iter: I) -> Self {
        Self(iter.into_iter().collect())
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BodyRead {
    Read(String),
    Unreadable,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SetPageDocument {
    pub header: PageHeader,
    pub banner: Option<Notice>,
    pub default_member: Option<String>,
    pub sections: Vec<Section>,
    pub members: Vec<MemberPresentation>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PageHeader {
    pub title: String,
    pub marks: Vec<Mark>,
    pub meta: Option<Text>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Section {
    pub title: String,
    pub count: Option<u32>,
    pub note: Option<Text>,
    pub empty: Option<EmptyState>,
    pub content: SectionContent,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum SectionContent {
    Groups(Vec<Group>),
    Entries(Vec<Entry>),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct EmptyState {
    pub title: String,
    pub body: Text,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Group {
    pub tag: Option<String>,
    pub heading: String,
    pub subheading: Option<String>,
    pub empty: Option<Text>,
    pub entries: Vec<Entry>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Entry {
    pub href: Option<String>,
    pub label: Option<Text>,
    pub path: Option<String>,
    pub tag: Option<String>,
    pub tokens: Vec<Token>,
    pub marks: Vec<Mark>,
    pub notes: Vec<Text>,
    pub details: Option<Details>,
    pub reveal: Reveal,
    pub children: Vec<Entry>,
}

impl Entry {
    #[must_use]
    pub fn link(href: &str) -> Self {
        Self {
            href: Some(href.to_owned()),
            ..Self::bare()
        }
    }

    #[must_use]
    pub fn note(notes: Vec<Text>) -> Self {
        Self {
            notes,
            ..Self::bare()
        }
    }

    const fn bare() -> Self {
        Self {
            href: None,
            label: None,
            path: None,
            tag: None,
            tokens: Vec::new(),
            marks: Vec::new(),
            notes: Vec::new(),
            details: None,
            reveal: Reveal::Always,
            children: Vec::new(),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Token {
    pub style: TokenStyle,
    pub text: String,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TokenStyle {
    Emphasis,
    Muted,
    Mono,
}

impl TokenStyle {
    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::Emphasis => "emphasis",
            Self::Muted => "muted",
            Self::Mono => "mono",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Details {
    pub heading: String,
    pub items: Vec<Text>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Reveal {
    WhileOpen,
    Always,
}

impl Reveal {
    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::WhileOpen => "while-open",
            Self::Always => "always",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MemberPresentation {
    pub path: String,
    pub title: Option<String>,
    pub marks: Vec<Mark>,
    pub notes: Vec<Text>,
    pub body: MemberBody,
}

#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct MemberBody {
    pub replacements: Vec<Replacement>,
    pub unreadable: Option<Notice>,
}

impl MemberBody {
    /// The etag vouches that the replacements' line numbers count lines in
    /// the body it names. A body with nothing to rewrite needs no such
    /// promise, and a renderer given none never holds it back.
    #[must_use]
    pub const fn etag_vouched_for<'etag>(
        &self,
        body_etag: Option<&'etag str>,
    ) -> Option<&'etag str> {
        if self.replacements.is_empty() {
            None
        } else {
            body_etag
        }
    }
}

/// A block shown in place of lines `first_line` to `last_line`, inclusive and
/// counted from 1, of the body served for the member. A member's
/// replacements never overlap, and are ordered by `first_line`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Replacement {
    pub first_line: usize,
    pub last_line: usize,
    pub block: Block,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Block {
    Checklist(Checklist),
    Sources(Sources),
}

/// The sources a member cites. `empty_state` and `unread` hold what is
/// shown, and are `None` when it is not. `link_opens_in_new_tab` is what a
/// reader is told of each source's link.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Sources {
    pub heading: String,
    pub entries: Vec<SourceEntry>,
    pub empty_state: Option<String>,
    pub unread: Option<UnreadLines>,
    pub link_opens_in_new_tab: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SourceEntry {
    pub title: String,
    pub url: Option<WebAddress>,
    pub tier: SourceTier,
    pub venue: Option<String>,
    pub metadata: Vec<SourceMetadataPair>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum SourceTier {
    Tiered(Box<TieredSource>),
    Rejected(RejectedTier),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TieredSource {
    pub base: Mark,
    pub retracted: Option<Mark>,
    pub withdrawn: Option<Mark>,
    pub also: Vec<Mark>,
}

/// A tier that could not be read: `label` says so, and `text` is the tier
/// as written.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RejectedTier {
    pub label: String,
    pub text: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SourceMetadataPair {
    pub key: String,
    pub value: String,
}

/// Lines of a Sources section that could not be read as a source, exactly
/// as written.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct UnreadLines {
    pub summary: String,
    pub lines: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Checklist {
    pub summary: Option<Text>,
    pub groups: Vec<ChecklistGroup>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ChecklistGroup {
    pub heading: Option<String>,
    pub items: Vec<ChecklistItem>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ChecklistItem {
    pub checked: bool,
    pub tag: Option<String>,
    pub text: Text,
    pub meta: Vec<Text>,
    pub chips: Vec<Mark>,
}

/// An address written with a literal `http://` or `https://` prefix.
///
/// The prefix is matched on the untrimmed input, so no character a browser
/// strips before reading a scheme can smuggle in another.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct WebAddress(String);

impl WebAddress {
    const SCHEMES: [&'static str; 2] = ["http://", "https://"];

    #[must_use]
    pub fn parse(written: &str) -> Option<Self> {
        Self::SCHEMES
            .iter()
            .any(|scheme| {
                written
                    .get(..scheme.len())
                    .is_some_and(|prefix| prefix.eq_ignore_ascii_case(scheme))
            })
            .then(|| Self(written.to_owned()))
    }

    #[must_use]
    pub fn as_str(&self) -> &str {
        &self.0
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Mark {
    pub tone: Tone,
    pub pip: Option<Pip>,
    pub text: String,
    pub detail: Option<String>,
    pub href: Option<String>,
}

impl Mark {
    #[must_use]
    pub fn new(tone: Tone, text: &str) -> Self {
        Self {
            tone,
            pip: None,
            text: text.to_owned(),
            detail: None,
            href: None,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Tone {
    Neutral,
    Quiet,
    Strong,
    Accent,
    Green,
    Amber,
    Red,
    Stage(Stage),
}

impl Tone {
    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::Neutral => "neutral",
            Self::Quiet => "quiet",
            Self::Strong => "strong",
            Self::Accent => "accent",
            Self::Green => "green",
            Self::Amber => "amber",
            Self::Red => "red",
            Self::Stage(stage) => stage.name(),
        }
    }
}

/// A step of the renderer's five-step ordinal palette.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub enum Stage {
    First,
    Second,
    Third,
    Fourth,
    Fifth,
}

impl Stage {
    pub const ALL: [Self; 5] = [
        Self::First,
        Self::Second,
        Self::Third,
        Self::Fourth,
        Self::Fifth,
    ];

    /// The stage at `ordinal`, counted from 1.
    #[must_use]
    pub fn at(ordinal: usize) -> Option<Self> {
        Self::ALL.get(ordinal.checked_sub(1)?).copied()
    }

    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::First => "stage-1",
            Self::Second => "stage-2",
            Self::Third => "stage-3",
            Self::Fourth => "stage-4",
            Self::Fifth => "stage-5",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Pip {
    Filled,
    Hollow,
    Faded,
}

impl Pip {
    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::Filled => "filled",
            Self::Hollow => "hollow",
            Self::Faded => "faded",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Notice {
    pub tone: NoticeTone,
    pub title: Option<String>,
    pub body: Text,
    pub link: Option<Link>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum NoticeTone {
    Neutral,
    Warn,
    Error,
}

impl NoticeTone {
    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::Neutral => "neutral",
            Self::Warn => "warn",
            Self::Error => "error",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Text(pub Vec<Span>);

impl Text {
    #[must_use]
    pub fn plain(text: &str) -> Self {
        Self(vec![Span::Plain(text.to_owned())])
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Span {
    Plain(String),
    Code(String),
    Link(Link),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Link {
    pub href: String,
    pub text: String,
}

#[cfg(test)]
mod tests {
    use super::Block;
    use super::Bodies;
    use super::BodyRead;
    use super::Checklist;
    use super::MemberBody;
    use super::MemberRecord;
    use super::NoticeTone;
    use super::PageHeader;
    use super::Pip;
    use super::Replacement;
    use super::Reveal;
    use super::SetPageDocument;
    use super::SetPresenter;
    use super::SetSnapshot;
    use super::Stage;
    use super::TokenStyle;
    use super::Tone;
    use super::WebAddress;
    use crate::frontmatter::FrontmatterState;
    use crate::set::Presentation;
    use crate::set::SetDeclaration;
    use crate::set::SetShape;

    #[test]
    fn each_tone_pip_style_reveal_and_notice_tone_has_its_name() {
        let tones = [
            Tone::Neutral,
            Tone::Quiet,
            Tone::Strong,
            Tone::Accent,
            Tone::Green,
            Tone::Amber,
            Tone::Red,
            Tone::Stage(Stage::First),
            Tone::Stage(Stage::Fifth),
        ]
        .map(Tone::name);
        assert_eq!(
            tones,
            [
                "neutral", "quiet", "strong", "accent", "green", "amber",
                "red", "stage-1", "stage-5"
            ]
        );
        assert_eq!(
            [Pip::Filled, Pip::Hollow, Pip::Faded].map(Pip::name),
            ["filled", "hollow", "faded"]
        );
        assert_eq!(
            [TokenStyle::Emphasis, TokenStyle::Muted, TokenStyle::Mono]
                .map(TokenStyle::name),
            ["emphasis", "muted", "mono"]
        );
        assert_eq!(
            [Reveal::WhileOpen, Reveal::Always].map(Reveal::name),
            ["while-open", "always"]
        );
        assert_eq!(
            [NoticeTone::Neutral, NoticeTone::Warn, NoticeTone::Error]
                .map(NoticeTone::name),
            ["neutral", "warn", "error"]
        );
    }

    #[test]
    fn a_set_s_documents_are_its_root_then_its_members() {
        let record = |path: &str| MemberRecord {
            path: path.to_owned(),
            title: path.to_owned(),
            frontmatter: FrontmatterState::Absent,
        };
        let set = SetSnapshot {
            set_id: "a-set".to_owned(),
            root: record("manifest.md"),
            members: vec![record("brief.md"), record("outline.md")],
        };

        assert_eq!(
            set.document_paths(),
            ["manifest.md", "brief.md", "outline.md"]
        );
    }

    #[test]
    fn a_body_etag_vouches_only_for_a_body_with_replacements() {
        let rewritten = MemberBody {
            replacements: vec![Replacement {
                first_line: 1,
                last_line: 1,
                block: Block::Checklist(Checklist {
                    summary: None,
                    groups: Vec::new(),
                }),
            }],
            unreadable: None,
        };
        let untouched = MemberBody::default();

        assert_eq!(
            rewritten.etag_vouched_for(Some("sha256-a")),
            Some("sha256-a")
        );
        assert_eq!(rewritten.etag_vouched_for(None), None);
        assert_eq!(untouched.etag_vouched_for(Some("sha256-a")), None);
    }

    #[test]
    fn a_stage_admits_one_to_five_only() {
        assert_eq!(Stage::at(0), None);
        assert_eq!(Stage::at(6), None);
        let named: Vec<&str> =
            (1..=5).filter_map(Stage::at).map(Stage::name).collect();
        assert_eq!(
            named,
            ["stage-1", "stage-2", "stage-3", "stage-4", "stage-5"]
        );
    }

    #[test]
    fn a_presenter_debugs_as_the_view_it_presents() {
        struct Digest;

        impl SetPresenter for Digest {
            fn declaration(&self) -> &'static SetDeclaration {
                &DIGESTED
            }

            fn name(&self) -> &'static str {
                "digest"
            }

            fn bodies_needed(&self, _set: &SetSnapshot) -> Vec<String> {
                Vec::new()
            }

            fn present(
                &self,
                set: &SetSnapshot,
                _bodies: &Bodies,
            ) -> SetPageDocument {
                SetPageDocument {
                    header: PageHeader {
                        title: set.set_id.clone(),
                        marks: Vec::new(),
                        meta: None,
                    },
                    banner: None,
                    default_member: None,
                    sections: Vec::new(),
                    members: Vec::new(),
                }
            }
        }

        static DIGESTED: SetDeclaration = SetDeclaration {
            shape: SetShape {
                root: "index.md",
                member_slots: &[],
            },
            presentation: Presentation::SetPage,
            status_ramp: None,
        };

        let presenter: std::sync::Arc<dyn SetPresenter> =
            std::sync::Arc::new(Digest);

        assert_eq!(
            format!("{presenter:?}"),
            "SetPresenter { name: \"digest\" }"
        );
    }

    #[test]
    fn bodies_find_a_read_body_by_path() {
        let bodies: Bodies = [
            (
                "outline.md".to_owned(),
                BodyRead::Read("# Rounds".to_owned()),
            ),
            ("brief.md".to_owned(), BodyRead::Read("# Brief".to_owned())),
        ]
        .into_iter()
        .collect();

        assert_eq!(
            bodies.body("outline.md"),
            Some(&BodyRead::Read("# Rounds".to_owned()))
        );
    }

    #[test]
    fn bodies_tell_a_path_not_asked_for_from_an_unreadable_one() {
        let bodies: Bodies =
            std::iter::once(("outline.md".to_owned(), BodyRead::Unreadable))
                .collect();

        assert_eq!(bodies.body("outline.md"), Some(&BodyRead::Unreadable));
        assert_eq!(bodies.body("brief.md"), None);
    }

    #[test]
    fn a_web_address_is_http_or_https() {
        let accepted = ["https://a.example/x", "HTTP://A.EXAMPLE"];
        let refused = [
            "javascript:alert(1)",
            "data:text/html,x",
            "mailto:a@b",
            "//a.example",
            "ftp://a.example",
            "https:a.example",
            "",
            " https://a.example",
            "\u{0}javascript:x",
            "ht\ttps://a.example",
            "java\tscript:x",
            "https:\\\\a.example",
        ];

        for written in accepted {
            assert!(WebAddress::parse(written).is_some(), "{written:?}");
        }
        for written in refused {
            assert!(WebAddress::parse(written).is_none(), "{written:?}");
        }
    }

    #[test]
    fn a_web_address_reads_as_written() {
        let address = WebAddress::parse("HTTPS://A.example/Path?q=1#f");

        assert_eq!(
            address.as_ref().map(WebAddress::as_str),
            Some("HTTPS://A.example/Path?q=1#f")
        );
    }
}
