//! The mark a baseline entry carries while the tracker holds a push it
//! stored with a different meaning, as persisted.

use std::collections::BTreeMap;
use std::path::Path;

use serde_json::Map;
use serde_json::Value;
use tracker::ExternalId;
use work::sync::ChangedLine;
use work::sync::LineSpan;
use work::sync::MarkChange;
use work::sync::MarkStanding;
use work::sync::MarkTransition;
use work::sync::RewriteDigest;
use work::sync::RewriteKind;
use work::sync::RewriteNotice;
use work::sync::RewrittenLines;
use work::sync::StorageLimit;

/// The rewrite a push left on the tracker, as persisted with the entry.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RewriteMark {
    sections: Vec<String>,
    lines: Vec<MarkedLine>,
    more: usize,
    cut: bool,
    digest: RewriteDigest,
    limit: Option<StorageLimit>,
    acceptance: Acceptance,
    extra: BTreeMap<String, Value>,
}

/// Whether a person accepted the rewrite as Linear's to keep, so it stands
/// without a warning and stays distinct from a rewrite resolved by a push.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
enum Acceptance {
    #[default]
    Unaccepted,
    Accepted,
}

/// One persisted changed line, with the fields a later build added to it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MarkedLine {
    line: ChangedLine,
    extra: BTreeMap<String, Value>,
}

/// What an entry's stored `rewritten_on_push` holds.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub enum MarkState {
    /// No key: no push was judged, or an older build dropped it.
    #[default]
    Unjudged,
    /// `false`: the tracker keeps the meaning of the body last pushed.
    Preserved,
    /// `"unjudgeable"`: the tracker's copy was read and cannot be compared.
    Unjudgeable,
    Marked(Box<RewriteMark>),
    /// A value this build cannot read, carried only by a write that keeps
    /// the mark.
    Unreadable(Value),
}

impl RewriteMark {
    pub(crate) const KEY: &'static str = "rewritten_on_push";
    const FIELDS: [&'static str; 8] = [
        "accepted",
        "cannot_store",
        "cut",
        "digest",
        "lines",
        "more",
        "sections",
        "unavoidable",
    ];

    #[must_use]
    pub fn is_accepted(&self) -> bool {
        self.acceptance == Acceptance::Accepted
    }

    /// The notice of the rewrite this mark records, standing on the item at
    /// `path` known remotely as `external_id`.
    #[must_use]
    pub fn notice(
        &self,
        path: &Path,
        external_id: &ExternalId,
    ) -> RewriteNotice {
        RewriteNotice {
            kind: RewriteKind::StillOnPush,
            path: path.to_path_buf(),
            external_id: external_id.clone(),
            lines: self.rewritten_lines(),
        }
    }

    /// The lines a notice of this mark shows.
    #[must_use]
    pub fn rewritten_lines(&self) -> RewrittenLines {
        RewrittenLines {
            sections: self.sections.clone(),
            lines: self
                .lines
                .iter()
                .map(|marked| marked.line.clone())
                .collect(),
            more: self.more,
            cut: self.cut,
            digest: self.digest.clone(),
            limit: self.limit.clone(),
        }
    }

    /// `None` when any field is missing or not as this build writes it, so
    /// a later build's change to one is carried rather than half read.
    fn parse(value: &Value) -> Option<Self> {
        let object = value.as_object()?;
        let lines = object
            .get("lines")?
            .as_array()?
            .iter()
            .map(MarkedLine::parse)
            .collect::<Option<Vec<_>>>()?;
        let sections = object
            .get("sections")?
            .as_array()?
            .iter()
            .map(|section| section.as_str().map(str::to_owned))
            .collect::<Option<Vec<_>>>()?;
        let is_sole_cause = flag_field(object, "unavoidable")?;
        let limit = match object.get("cannot_store") {
            None if is_sole_cause => return None,
            None => None,
            Some(characters) => Some(StorageLimit {
                characters: characters.as_str()?.chars().collect(),
                is_sole_cause,
            }),
        };
        Some(Self {
            sections,
            lines,
            more: count_field(object, "more")?,
            cut: flag_field(object, "cut")?,
            digest: RewriteDigest::new(
                object.get("digest")?.as_str()?.to_owned(),
            ),
            limit,
            acceptance: if flag_field(object, "accepted")? {
                Acceptance::Accepted
            } else {
                Acceptance::Unaccepted
            },
            extra: extra_fields(object, &Self::FIELDS),
        })
    }

    fn render(&self) -> String {
        let mut fields = rendered_extra(&self.extra);
        let lines: Vec<String> =
            self.lines.iter().map(MarkedLine::render).collect();
        fields.insert("lines".to_owned(), format!("[{}]", lines.join(",")));
        fields.insert("more".to_owned(), self.more.to_string());
        fields.insert("digest".to_owned(), render_string(self.digest.as_str()));
        if let Some(limit) = &self.limit {
            fields.insert(
                "cannot_store".to_owned(),
                render_string(&String::from_iter(&limit.characters)),
            );
            if limit.is_sole_cause {
                fields.insert("unavoidable".to_owned(), "true".to_owned());
            }
        }
        if self.cut {
            fields.insert("cut".to_owned(), "true".to_owned());
        }
        let sections: Vec<String> =
            self.sections.iter().map(|s| render_string(s)).collect();
        fields
            .insert("sections".to_owned(), format!("[{}]", sections.join(",")));
        if self.is_accepted() {
            fields.insert("accepted".to_owned(), "true".to_owned());
        }
        render_object(&fields)
    }
}

impl From<RewrittenLines> for RewriteMark {
    fn from(rewritten: RewrittenLines) -> Self {
        Self {
            sections: rewritten.sections,
            lines: rewritten
                .lines
                .into_iter()
                .map(|line| MarkedLine {
                    line,
                    extra: BTreeMap::new(),
                })
                .collect(),
            more: rewritten.more,
            cut: rewritten.cut,
            digest: rewritten.digest,
            limit: rewritten.limit,
            acceptance: Acceptance::Unaccepted,
            extra: BTreeMap::new(),
        }
    }
}

impl MarkedLine {
    const TEXTS: [&'static str; 3] = ["section", "sent", "stored"];
    const FIELDS: [&'static str; 5] =
        ["first_line", "line_count", "section", "sent", "stored"];

    fn parse(value: &Value) -> Option<Self> {
        let object = value.as_object()?;
        let text = |key: &str| object.get(key)?.as_str().map(str::to_owned);
        let line =
            ChangedLine::new(text("section")?, text("sent")?, text("stored")?);
        let is_placed = object.contains_key("first_line")
            || object.contains_key("line_count");
        Some(Self {
            line: if is_placed {
                line.at(LineSpan {
                    first: count_field(object, "first_line")?,
                    count: count_field(object, "line_count")?,
                })
            } else {
                line
            },
            extra: extra_fields(object, &Self::FIELDS),
        })
    }

    fn render(&self) -> String {
        let mut fields = rendered_extra(&self.extra);
        for (key, text) in Self::TEXTS.into_iter().zip([
            &self.line.section,
            &self.line.sent,
            &self.line.stored,
        ]) {
            fields.insert(key.to_owned(), render_string(text));
        }
        if let Some(span) = self.line.span {
            fields.insert("first_line".to_owned(), span.first.to_string());
            fields.insert("line_count".to_owned(), span.count.to_string());
        }
        render_object(&fields)
    }
}

impl MarkState {
    const UNJUDGEABLE: &'static str = "unjudgeable";

    pub(crate) fn parse(object: &Map<String, Value>) -> Self {
        match object.get(RewriteMark::KEY) {
            None => Self::Unjudged,
            Some(Value::Bool(false)) => Self::Preserved,
            Some(Value::String(text)) if text == Self::UNJUDGEABLE => {
                Self::Unjudgeable
            }
            Some(value) => RewriteMark::parse(value).map_or_else(
                || Self::Unreadable(value.clone()),
                |mark| Self::Marked(Box::new(mark)),
            ),
        }
    }

    /// The value persisted under [`RewriteMark::KEY`], if any.
    pub(crate) fn rendered(&self) -> Option<String> {
        match self {
            Self::Unjudged => None,
            Self::Preserved => Some("false".to_owned()),
            Self::Unjudgeable => Some(render_string(Self::UNJUDGEABLE)),
            Self::Marked(mark) => Some(mark.render()),
            Self::Unreadable(raw) => Some(raw.to_string()),
        }
    }

    #[must_use]
    pub const fn mark(&self) -> Option<&RewriteMark> {
        match self {
            Self::Marked(mark) => Some(&**mark),
            Self::Unjudged
            | Self::Preserved
            | Self::Unjudgeable
            | Self::Unreadable(_) => None,
        }
    }

    #[must_use]
    pub fn standing(&self) -> MarkStanding {
        match self {
            Self::Unjudged => MarkStanding::Unjudged,
            Self::Preserved => MarkStanding::Preserved,
            Self::Unjudgeable => MarkStanding::Unjudgeable,
            Self::Marked(mark) if mark.is_accepted() => {
                MarkStanding::Accepted(mark.digest.clone())
            }
            Self::Marked(_) => MarkStanding::Marked,
            Self::Unreadable(_) => MarkStanding::Unreadable,
        }
    }

    /// The state `change` leaves over this one.
    #[must_use]
    pub fn after(&self, change: MarkChange<'_>) -> Self {
        match (change.over(&self.standing()), self) {
            (MarkTransition::Forget, _) => Self::Unjudged,
            (MarkTransition::Preserve, _) => Self::Preserved,
            (MarkTransition::Unjudgeable, _) => Self::Unjudgeable,
            (MarkTransition::Mark(changes), _) => Self::Marked(Box::new(
                RewriteMark::from(RewrittenLines::bounded(changes)),
            )),
            (MarkTransition::Accept, Self::Marked(mark)) => {
                Self::Marked(Box::new(RewriteMark {
                    acceptance: Acceptance::Accepted,
                    ..(**mark).clone()
                }))
            }
            (MarkTransition::Keep | MarkTransition::Accept, _) => self.clone(),
        }
    }
}

fn count_field(object: &Map<String, Value>, key: &str) -> Option<usize> {
    usize::try_from(object.get(key)?.as_u64()?).ok()
}

/// An absent flag is unset.
fn flag_field(object: &Map<String, Value>, key: &str) -> Option<bool> {
    object.get(key).map_or(Some(false), Value::as_bool)
}

fn extra_fields(
    object: &Map<String, Value>,
    known: &[&str],
) -> BTreeMap<String, Value> {
    object
        .iter()
        .filter(|(key, _)| !known.contains(&key.as_str()))
        .map(|(key, value)| (key.clone(), value.clone()))
        .collect()
}

fn rendered_extra(extra: &BTreeMap<String, Value>) -> BTreeMap<String, String> {
    extra
        .iter()
        .map(|(key, value)| (key.clone(), value.to_string()))
        .collect()
}

pub(crate) fn render_string(value: &str) -> String {
    serde_json::to_string(value).unwrap_or_default()
}

/// A JSON object from already-rendered values, its keys in the map's
/// alphabetical order.
pub(crate) fn render_object(fields: &BTreeMap<String, String>) -> String {
    let members: Vec<String> = fields
        .iter()
        .map(|(key, value)| format!("{}:{value}", render_string(key)))
        .collect();
    format!("{{{}}}", members.join(","))
}

#[cfg(test)]
mod tests {

    use super::MarkChange;
    use super::MarkState;
    use super::RewriteMark;
    use crate::sync::push_fidelity::digested;
    use work::sync::ChangedLine;
    use work::sync::LineSpan;
    use work::sync::PushFidelity;
    use work::sync::RewrittenLines;
    use work::sync::StorageLimit;

    fn change(section: &str) -> ChangedLine {
        ChangedLine::new(
            section,
            "See crates.io.",
            "See [crates.io](<http://crates.io>).",
        )
    }

    fn changes(
        lines: impl IntoIterator<Item = ChangedLine>,
    ) -> work::sync::ChangedLines {
        digested(lines).unwrap_or_else(|| unreachable!("a line is given"))
    }

    fn rewritten(section: &str) -> PushFidelity {
        PushFidelity::Rewritten {
            changes: changes([change(section)]),
        }
    }

    fn mark(section: &str) -> RewriteMark {
        RewriteMark::from(RewrittenLines::bounded(&changes([change(section)])))
    }

    fn persisted(state: &MarkState) -> serde_json::Result<MarkState> {
        let mut object = serde_json::Map::new();
        if let Some(rendered) = state.rendered() {
            object.insert(
                RewriteMark::KEY.to_owned(),
                serde_json::from_str(&rendered)?,
            );
        }
        Ok(MarkState::parse(&object))
    }

    fn sections(state: &MarkState) -> Option<Vec<String>> {
        state.mark().map(|mark| mark.rewritten_lines().sections)
    }

    #[test]
    fn a_persisted_mark_names_every_section_including_unshown_lines(
    ) -> serde_json::Result<()> {
        let mut lines = vec![change("Notes"); 5];
        lines.push(change("Summary"));
        let state = MarkState::Marked(Box::new(RewriteMark::from(
            RewrittenLines::bounded(&changes(lines)),
        )));

        let reread = persisted(&state)?;

        assert_eq!(
            sections(&reread),
            Some(vec!["Notes".to_owned(), "Summary".to_owned()])
        );
        Ok(())
    }

    #[test]
    fn a_mark_persists_where_its_lines_were() -> serde_json::Result<()> {
        let placed = change("Notes").at(LineSpan {
            first: 12,
            count: 2,
        });
        let state = MarkState::Marked(Box::new(RewriteMark::from(
            RewrittenLines::bounded(&changes([placed])),
        )));

        assert_eq!(persisted(&state)?, state);
        Ok(())
    }

    #[test]
    fn a_mark_persists_what_its_rewrite_owes_to_a_storage_limit(
    ) -> serde_json::Result<()> {
        for is_sole_cause in [true, false] {
            let limited = change("Notes").limited_by(Some(StorageLimit {
                characters: vec!['&', '<'],
                is_sole_cause,
            }));
            let state = MarkState::Marked(Box::new(RewriteMark::from(
                RewrittenLines::bounded(&changes([limited])),
            )));

            assert_eq!(persisted(&state)?, state);
        }
        Ok(())
    }

    #[test]
    fn a_push_rewritten_otherwise_beyond_what_is_shown_loses_its_acceptance() {
        let with_a_sixth = |stored: &str| PushFidelity::Rewritten {
            changes: changes(
                std::iter::repeat_n(change("Notes"), 5)
                    .chain([ChangedLine::new("Notes", "sixth", stored)]),
            ),
        };
        let accepted = MarkState::Unjudged
            .after(MarkChange::Judged(&with_a_sixth("one")))
            .after(MarkChange::Accept);

        assert!(is_accepted(
            &accepted.after(MarkChange::Judged(&with_a_sixth("one")))
        ));
        assert!(!is_accepted(
            &accepted.after(MarkChange::Judged(&with_a_sixth("other")))
        ));
    }

    fn accepted(section: &str) -> MarkState {
        MarkState::Marked(Box::new(mark(section))).after(MarkChange::Accept)
    }

    fn is_accepted(state: &MarkState) -> bool {
        state.mark().is_some_and(RewriteMark::is_accepted)
    }

    #[test]
    fn accepting_marks_only_a_rewrite_already_marked() {
        let unreadable = MarkState::Unreadable(serde_json::json!("garbled"));

        assert!(is_accepted(&accepted("Notes")));
        assert_eq!(
            MarkState::Unjudged.after(MarkChange::Accept),
            MarkState::Unjudged
        );
        assert_eq!(unreadable.after(MarkChange::Accept), unreadable);
    }

    #[test]
    fn an_accepted_mark_persists_its_acceptance() -> serde_json::Result<()> {
        let unaccepted = MarkState::Marked(Box::new(mark("Notes")));

        assert!(is_accepted(&persisted(&accepted("Notes"))?));
        assert!(!is_accepted(&persisted(&unaccepted)?));
        assert!(!unaccepted
            .rendered()
            .is_some_and(|rendered| rendered.contains("accepted")));
        Ok(())
    }

    #[test]
    fn a_push_rewritten_alike_keeps_the_acceptance() {
        let same =
            accepted("Notes").after(MarkChange::Judged(&rewritten("Notes")));
        let other =
            accepted("Notes").after(MarkChange::Judged(&rewritten("Summary")));
        let preserved = accepted("Notes")
            .after(MarkChange::Judged(&PushFidelity::Preserved));

        assert!(is_accepted(&same));
        assert_eq!(sections(&other), Some(vec!["Summary".to_owned()]));
        assert!(!is_accepted(&other));
        assert_eq!(preserved, MarkState::Preserved);
    }

    #[test]
    fn an_unreadable_mark_survives_every_change_without_a_verdict() {
        let unreadable = MarkState::Unreadable(serde_json::json!("garbled"));

        assert_eq!(unreadable.after(MarkChange::Keep), unreadable);
        assert_eq!(unreadable.after(MarkChange::Unread), unreadable);
        assert_eq!(
            unreadable.after(MarkChange::Judged(&PushFidelity::Preserved)),
            MarkState::Preserved
        );
        assert_eq!(unreadable.after(MarkChange::Agreed), MarkState::Preserved);
    }

    #[test]
    fn each_verdict_survives_persistence() -> serde_json::Result<()> {
        for state in [
            MarkState::Unjudged,
            MarkState::Preserved,
            MarkState::Unjudgeable,
            MarkState::Marked(Box::new(mark("Notes"))),
            MarkState::Unreadable(serde_json::json!("garbled")),
        ] {
            assert_eq!(persisted(&state)?, state);
        }
        Ok(())
    }
}
