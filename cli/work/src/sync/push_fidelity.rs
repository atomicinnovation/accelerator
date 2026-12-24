//! Whether a tracker stored a pushed body with the meaning it was sent
//! with, and the lines that show where it did not.

/// What a push's read-back says about the body sent.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub enum PushFidelity {
    Preserved,
    Rewritten {
        changes: ChangedLines,
    },
    /// Nothing could be judged: the remote was not read, has no Markdown
    /// form, or the tracker refuses the body sent.
    #[default]
    Unjudged,
}

/// Lines of one section that the tracker stored with a different meaning.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ChangedLine {
    pub section: String,
    pub sent: String,
    pub stored: String,
}

/// The lines a rewrite changed: never none, since every rewrite lies
/// somewhere in the body.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ChangedLines(Vec<ChangedLine>);

impl ChangedLines {
    /// `lines`, unless there are none.
    #[must_use]
    pub fn of(lines: Vec<ChangedLine>) -> Option<Self> {
        (!lines.is_empty()).then_some(Self(lines))
    }

    /// The whole body as sent and as stored, for a rewrite that no one
    /// section holds, such as sections stored in another order.
    #[must_use]
    pub fn across_whole_body(sent: &str, stored: &str) -> Self {
        let whole = |body: &str| body.trim_matches(['\n', '\r']).to_owned();
        Self(vec![ChangedLine {
            section: "(whole body)".to_owned(),
            sent: whole(sent),
            stored: whole(stored),
        }])
    }

    #[must_use]
    pub fn as_slice(&self) -> &[ChangedLine] {
        &self.0
    }

    #[must_use]
    pub fn into_vec(self) -> Vec<ChangedLine> {
        self.0
    }
}

impl From<ChangedLine> for ChangedLines {
    fn from(line: ChangedLine) -> Self {
        Self(vec![line])
    }
}

/// How many changed lines a notice shows before counting the rest.
pub const SHOWN_LINES: usize = 5;

/// The most bytes a notice shows of either side of a changed line.
pub const LINE_BYTES: usize = 200;

/// The changed lines a notice shows, so every rendering of one rewrite
/// shows the same text.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RewrittenLines {
    /// Every section a changed line falls in, shown or not.
    pub sections: Vec<String>,
    pub lines: Vec<ChangedLine>,
    /// The changed lines left unshown.
    pub more: usize,
}

impl RewrittenLines {
    #[must_use]
    pub fn bounded(changes: Vec<ChangedLine>) -> Self {
        let sections = sections_of(&changes);
        let more = changes.len().saturating_sub(SHOWN_LINES);
        let lines = changes
            .into_iter()
            .take(SHOWN_LINES)
            .map(|change| ChangedLine {
                sent: cut(&change.sent),
                stored: cut(&change.stored),
                section: change.section,
            })
            .collect();
        Self {
            sections,
            lines,
            more,
        }
    }
}

/// The sections `lines` fall in, each once, in order of first appearance.
#[must_use]
pub fn sections_of(lines: &[ChangedLine]) -> Vec<String> {
    let mut sections: Vec<String> = Vec::new();
    for line in lines {
        if !sections.contains(&line.section) {
            sections.push(line.section.clone());
        }
    }
    sections
}

fn cut(side: &str) -> String {
    if side.len() <= LINE_BYTES {
        return side.to_owned();
    }
    let boundary = (0..=LINE_BYTES)
        .rev()
        .find(|&index| side.is_char_boundary(index))
        .unwrap_or_default();
    format!("{}…", &side[..boundary])
}
