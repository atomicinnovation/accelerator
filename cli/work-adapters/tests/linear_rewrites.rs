//! Each cosmetic rewrite `RecordingTracker::rewriting` can apply reproduces
//! what Linear did to the captured fragments in
//! `tests/fixtures/linear-rewrites`.
#![allow(clippy::expect_used, clippy::unwrap_used, clippy::panic)]

mod captures;

use std::collections::{BTreeMap, BTreeSet};

use captures::{fixture, fragments, lines, read_back, Fragments, TestError};
use document::markdown::{events, MarkdownEvent, MarkdownTag};
use tracker_test_support::Rewrite;

/// The rewrites the capture's README records for each fragment. `X09` and
/// `X20` turn a number into an ordered-list marker, which no rewrite here
/// reproduces. `X19`-`X25` are absent because the simulator works line by
/// line and models neither `mailto` links nor emphasis, headings, tables or
/// HTML.
fn recorded_rewrites() -> Vec<(&'static str, Vec<Rewrite>)> {
    vec![
        ("R01", vec![Rewrite::EscapeTildes]),
        ("R02", vec![]),
        ("R03", vec![Rewrite::BoldPerLine]),
        ("R04", vec![Rewrite::BoldOffCode]),
        ("R05", vec![Rewrite::AngleBracketDestinations]),
        ("R06", vec![Rewrite::AutolinkUrls]),
        ("R07", vec![Rewrite::StarBullets]),
        ("R08", vec![Rewrite::UppercaseTaskMarkers]),
        ("R09", vec![Rewrite::SpacedTableDelimiters]),
        ("R10", vec![Rewrite::StarBullets]),
        ("R11", vec![Rewrite::EscapeWrappedNumbers]),
        ("R12", vec![Rewrite::AutolinkDottedTokens]),
        (
            "R13",
            vec![Rewrite::JoinCodeSpanLines, Rewrite::StarBullets],
        ),
        ("X01", vec![Rewrite::JoinCodeSpanLines]),
        ("X02", vec![Rewrite::EscapeTildes, Rewrite::BoldPerLine]),
        (
            "X03",
            vec![Rewrite::BlankLineBeforeList, Rewrite::StarBullets],
        ),
        ("X04", vec![Rewrite::EscapeWrappedNumbers]),
        (
            "X05",
            vec![Rewrite::EscapeWrappedNumbers, Rewrite::StarBullets],
        ),
        (
            "X06",
            vec![Rewrite::EscapeWrappedNumbers, Rewrite::StarBullets],
        ),
        ("X07", vec![Rewrite::JoinCodeSpanLines]),
        ("X08", vec![Rewrite::JoinCodeSpanLines]),
        ("X10", vec![Rewrite::AutolinkDottedTokens]),
        ("X11", vec![Rewrite::AutolinkDottedTokens]),
        ("X12", vec![Rewrite::AutolinkDottedTokens]),
        ("X13", vec![Rewrite::AutolinkDottedTokens]),
        ("X14", vec![Rewrite::AutolinkDottedTokens]),
        ("X15", vec![Rewrite::AutolinkDottedTokens]),
        ("X16", vec![Rewrite::AutolinkDottedTokens]),
        ("X17", vec![Rewrite::AutolinkDottedTokens]),
        ("X18", vec![Rewrite::AutolinkDottedTokens]),
    ]
}

#[test]
fn each_rewrite_reproduces_the_captured_linear_read_back(
) -> Result<(), TestError> {
    let pushed = fragments(&fixture("linear-rewrites/pushed.md")?, "## ");
    let read_back =
        fragments(&read_back("linear-rewrites/read-back.json")?, "## ");

    for (code, rewrites) in recorded_rewrites() {
        let rewritten = rewrites
            .iter()
            .fold(pushed[code].clone(), |body, rewrite| rewrite.apply(&body));

        assert_eq!(rewritten, read_back[code], "fragment {code}");
    }
    Ok(())
}

/// The probes the simulator is known to link differently from Linear.
const UNMODELLED_PROBES: [(&str, &str); 10] = [
    ("Q251", "a token inside `_` emphasis"),
    ("Q255", "a token that is already a link's text"),
    ("Q256", "a token that is an image's alternative text"),
    ("Q260", "a token straight after `<br>`"),
    ("S019", "a `~` inside a label"),
    ("S021", "a `~~` that opens no strikethrough"),
    ("S024", "a `~` inside a label"),
    ("S032", "a token between a tag and a space"),
    ("S033", "a token after an element with text"),
    ("S139", "a path opened by an entity"),
];

struct Probes {
    pushed: Fragments,
    read_back: Fragments,
}

impl Probes {
    fn under_headings(
        pushed: &str,
        read_back_path: &str,
    ) -> Result<Self, TestError> {
        Ok(Self {
            pushed: fragments(&fixture(pushed)?, "#### "),
            read_back: fragments(&read_back(read_back_path)?, "#### "),
        })
    }

    fn tld_sweep() -> Result<Self, TestError> {
        Ok(Self {
            pushed: lines(&fixture("linear-autolink-probes/tld-sweep.md")?),
            read_back: lines(&read_back(
                "linear-autolink-probes/tld-sweep.read-back.json",
            )?),
        })
    }
}

/// The text of each link to a bare host name, leaving out scheme URLs and
/// `mailto` links, which other rewrites make.
fn dotted_token_link_texts(markdown: &str) -> Vec<String> {
    let mut texts = Vec::new();
    let mut open: Option<(String, String)> = None;
    for (event, _) in events(markdown) {
        match (event, open.as_mut()) {
            (
                MarkdownEvent::Start(MarkdownTag::Link { destination, .. }),
                _,
            ) => {
                open = Some((destination, String::new()));
            }
            (
                MarkdownEvent::Text(text) | MarkdownEvent::Code(text),
                Some((_, link_text)),
            ) => link_text.push_str(&text),
            (MarkdownEvent::End(MarkdownTag::Link { .. }), _) => {
                texts.extend(open.take().and_then(|(destination, text)| {
                    (destination.starts_with("http://") && destination != text)
                        .then_some(text)
                }));
            }
            _ => {}
        }
    }
    texts
}

#[test]
fn the_simulator_links_what_linear_linked_in_every_modelled_probe(
) -> Result<(), TestError> {
    let corpora = [
        Probes::under_headings(
            "linear-autolink-probes/probes.md",
            "linear-autolink-probes/probes.created.json",
        )?,
        Probes::under_headings(
            "linear-autolink-probes/follow-ups.md",
            "linear-autolink-probes/follow-ups.read-back.json",
        )?,
        Probes::under_headings(
            "linear-autolink-probes/split-tokens.md",
            "linear-autolink-probes/split-tokens.read-back.json",
        )?,
        Probes::under_headings(
            "linear-autolink-probes/url-and-idn.md",
            "linear-autolink-probes/url-and-idn.read-back.json",
        )?,
        Probes::tld_sweep()?,
    ];
    let mut mismatched = BTreeMap::new();
    for corpus in &corpora {
        assert!(!corpus.pushed.is_empty());
        assert_eq!(
            corpus.pushed.keys().collect::<Vec<_>>(),
            corpus.read_back.keys().collect::<Vec<_>>()
        );
        for (code, pushed) in &corpus.pushed {
            let simulated = dotted_token_link_texts(
                &Rewrite::AutolinkDottedTokens.apply(pushed),
            );
            let linked = dotted_token_link_texts(&corpus.read_back[code]);
            if simulated != linked {
                mismatched.insert(
                    code.as_str(),
                    format!(
                        "{code} {pushed:?}: simulated {simulated:?}, Linear \
                         linked {linked:?}"
                    ),
                );
            }
        }
    }
    let unmodelled = BTreeSet::from(UNMODELLED_PROBES.map(|(code, _)| code));
    assert_eq!(
        mismatched.keys().copied().collect::<BTreeSet<_>>(),
        unmodelled,
        "{}",
        mismatched.values().cloned().collect::<Vec<_>>().join("\n")
    );
    Ok(())
}
