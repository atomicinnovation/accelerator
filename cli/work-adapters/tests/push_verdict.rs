//! What a push's read-back means for the entry's rewrite mark and for the
//! notice the push reports, by where the pushed body came from.
#![allow(clippy::expect_used, clippy::panic)]

use std::path::Path;

use corpus_adapters::CommonMarkBody;
use tracker::ExternalId;
use tracker::PlainDialect;
use work::sync::ChangedLine;
use work::sync::PushOrigin;
use work::sync::PushVerdict;
use work::sync::PushedItem;
use work::sync::RewriteKind;
use work::sync::RewrittenLines;
use work_adapters::sync::body_comparison::BodyComparison;
use work_adapters::sync::push_fidelity::digested;
use work_adapters::sync::rewrite_mark::MarkState;
use work_adapters::sync::rewrite_mark::RewriteMark;

const SENT: &str = "---\ntitle: \"t\"\n---\n\n## Notes\n\nSee crates.io.\n";
const PRESERVED: &str = "t\n## Notes\n\nSee crates.io.\n";
const REWRITTEN: &str = "t\n## Notes\n\nSee [crates.io](http://crates.io).\n";

fn plain() -> BodyComparison<'static> {
    BodyComparison::new(&PlainDialect, &CommonMarkBody)
}

fn verdict(origin: PushOrigin, read_back: Option<&str>) -> PushVerdict {
    plain().push_verdict(origin, SENT, read_back)
}

fn earlier_mark() -> MarkState {
    MarkState::Marked(Box::new(RewriteMark::from(RewrittenLines::bounded(
        &digested([ChangedLine::new("Earlier", "a", "b")]).expect("a line"),
    ))))
}

fn sections_marked(
    origin: PushOrigin,
    read_back: Option<&str>,
) -> Option<Vec<String>> {
    let verdict = verdict(origin, read_back);
    earlier_mark()
        .after(verdict.mark_change())
        .mark()
        .map(|mark| mark.rewritten_lines().sections)
}

fn notice_kind(
    origin: PushOrigin,
    read_back: Option<&str>,
) -> Option<RewriteKind> {
    verdict(origin, read_back)
        .into_notice(PushedItem {
            path: Path::new("meta/work/0001.md"),
            external_id: &ExternalId::new("PP-1".to_owned()),
        })
        .map(|notice| notice.kind)
}

#[test]
fn a_rewritten_push_marks_the_entry_and_notices_the_rewrite() {
    for origin in [PushOrigin::Pushed, PushOrigin::Created] {
        assert_eq!(
            sections_marked(origin, Some(REWRITTEN)),
            Some(vec!["Notes".to_owned()]),
            "{origin:?}"
        );
        assert_eq!(
            notice_kind(origin, Some(REWRITTEN)),
            Some(RewriteKind::OnPush),
            "{origin:?}"
        );
    }
}

#[test]
fn a_preserved_push_clears_the_mark_and_notices_nothing() {
    for origin in [PushOrigin::Pushed, PushOrigin::Created] {
        assert_eq!(
            sections_marked(origin, Some(PRESERVED)),
            None,
            "{origin:?}"
        );
        assert_eq!(notice_kind(origin, Some(PRESERVED)), None, "{origin:?}");
    }
}

#[test]
fn an_unread_push_keeps_the_mark() {
    assert_eq!(
        sections_marked(PushOrigin::Pushed, None),
        Some(vec!["Earlier".to_owned()])
    );
    assert_eq!(notice_kind(PushOrigin::Pushed, None), None);
}

#[test]
fn a_create_never_inherits_a_mark() {
    assert_eq!(sections_marked(PushOrigin::Created, None), None);
}
