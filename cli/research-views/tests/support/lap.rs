//! The approved export's `llm-agent-planning` fixture
//! (`data-research-sets.jsx`), transcribed file for file, with the variants
//! its renderings 7 and 9 draw on.

use super::Files;

pub const SET_ID: &str = "llm-agent-planning";
pub const AUTHOR: &str = "Toby Clemson";

pub const DECOMPOSE: &str =
    "How do LLM agents decompose and plan multi-step tasks?";
pub const FRAMEWORKS: &str = "Which agent frameworks document a planning API?";
pub const RECOVER: &str = "How do agents recover from failed steps?";
pub const BENCHMARKS: &str = "Which planner do agent benchmarks rank first?";
pub const CONTEXT: &str = "What limits agent context windows?";
pub const HARDWARE: &str = "Which hardware trains agent models fastest?";

pub const FU1: &str =
    "How long a plan does decomposition let an agent complete?";
pub const FU2: &str = "Does decomposition help recovery from failed steps?";
pub const FU3: &str = "Where do decomposed plans first break down?";

pub const PLAN_REPORT: &str =
    "reports/how-do-llm-agents-plan-multi-step-tasks.md";
pub const CONTEXT_REPORT: &str = "reports/what-limits-agent-context-windows.md";
pub const GPU_REPORT: &str = "reports/which-gpus-train-agent-models-fastest.md";
pub const LEVELS: &str = "findings/\
    01-how-do-llm-agents-decompose-and-plan-multi-step-tasks-web.levels";

pub fn slug(question: &str) -> String {
    let mut slug = String::new();
    for character in question.to_lowercase().chars() {
        if character.is_ascii_alphanumeric() {
            slug.push(character);
        } else if !slug.ends_with('-') {
            slug.push('-');
        }
    }
    slug.trim_matches('-').to_owned()
}

pub fn finding_path(index: u32, question: &str, profile: &str) -> String {
    format!("findings/{index:02}-{}-{profile}.md", slug(question))
}

fn quoted(text: &str) -> String {
    format!("\"{}\"", text.replace('"', "\\\""))
}

fn md(frontmatter: &[(&str, String)], body: &str) -> String {
    let lines: Vec<String> = frontmatter
        .iter()
        .map(|(key, value)| format!("{key}: {value}"))
        .collect();
    format!(
        "---\n{}\n---\n\n{}",
        lines.join("\n"),
        body.trim_start_matches('\n')
    )
}

pub fn manifest(status: &str, rounds: u32, findings: u32) -> String {
    md(
        &[
            ("type", quoted("topic-research")),
            ("id", quoted(SET_ID)),
            ("title", quoted("Research Topic: LLM Agent Planning")),
            ("status", quoted(status)),
            ("kind", quoted("manifest")),
            ("slug", quoted(SET_ID)),
            ("round_count", rounds.to_string()),
            ("finding_count", findings.to_string()),
            ("primary", quoted("synthesis.md")),
            ("date", quoted("2026-05-05T14:02:00+00:00")),
            ("author", quoted(AUTHOR)),
            ("producer", quoted("research-topic")),
            ("last_updated", quoted("2026-05-12T16:40:00+00:00")),
            ("schema_version", "1".to_owned()),
        ],
        "\n## Subject\n\nHow LLM agents plan multi-step tasks, and what limits \
         their plans.\n",
    )
}

fn brief() -> String {
    md(
        &[
            ("kind", quoted("brief")),
            ("title", quoted("Brief: LLM Agent Planning")),
            ("status", quoted("complete")),
            ("date", quoted("2026-05-05T14:02:00+00:00")),
            ("author", quoted(AUTHOR)),
            ("source_profiles", "[\"web\", \"openalex\"]".to_owned()),
        ],
        "\n## Subject\n\nHow LLM agents plan multi-step tasks.\n",
    )
}

pub fn outline_rounds() -> String {
    format!(
        "## Round 1\n- [x] {DECOMPOSE} — profiles: web, openalex\n\
         - [x] {FRAMEWORKS} — profiles: web\n\
         - [x] {RECOVER} — profiles: web, openalex\n\
         ## Round 2\n- [x] {BENCHMARKS} — profiles: web, openalex\n\
         - [x] {CONTEXT} — profiles: web, openalex\n\
         ## Round 3\n- [x] {HARDWARE} — profiles: web"
    )
}

fn outline() -> String {
    md(
        &[
            ("kind", quoted("outline")),
            ("title", quoted("Outline: LLM Agent Planning")),
            ("status", quoted("complete")),
            ("date", quoted("2026-05-05T15:10:00+00:00")),
            ("author", quoted(AUTHOR)),
        ],
        &format!(
            "\nResearch rounds for this set. Each line is one question with \
             the source\nprofiles it should be researched through.\n\n{}\n",
            outline_rounds()
        ),
    )
}

pub fn finding(
    question: &str,
    profile: &str,
    round: u32,
    depth: Option<u32>,
    date: &str,
) -> String {
    let mut frontmatter = vec![
        ("kind", quoted("finding")),
        ("title", quoted(&format!("Finding: {question}"))),
        ("round", round.to_string()),
    ];
    if let Some(depth) = depth {
        frontmatter.push(("depth", depth.to_string()));
    }
    frontmatter.extend([
        ("question", quoted(question)),
        ("source_profile", quoted(profile)),
        ("status", quoted("complete")),
        ("date", quoted(&format!("{date}T10:00:00+00:00"))),
    ]);
    md(&frontmatter, &format!("\n## Question\n\n{question}\n"))
}

pub fn level_note(question: &str, level: u32, follow_ups: &[&str]) -> String {
    let follow_ups: Vec<String> = follow_ups
        .iter()
        .map(|follow_up| quoted(follow_up))
        .collect();
    md(
        &[
            ("kind", quoted("level-note")),
            ("title", quoted(question)),
            ("question", quoted(question)),
            ("source_profile", quoted("web")),
            ("level", level.to_string()),
            ("depth", "3".to_owned()),
            ("follow_ups", format!("[{}]", follow_ups.join(", "))),
        ],
        &format!("\n## Question\n\n{question}\n"),
    )
}

fn synthesis() -> String {
    md(
        &[
            ("kind", quoted("synthesis")),
            ("title", quoted("Synthesis: LLM Agent Planning")),
            ("status", quoted("complete")),
            ("rounds_covered", "3".to_owned()),
            ("date", quoted("2026-05-12T11:30:00+00:00")),
            ("author", quoted(AUTHOR)),
        ],
        "\n## Overview\n\nLLM agents plan by decomposing goals.\n",
    )
}

pub fn report(
    question: &str,
    coverage: &str,
    rounds_covered: u32,
    date: &str,
) -> String {
    md(
        &[
            ("kind", quoted("report")),
            ("title", quoted(&format!("Report: {question}"))),
            ("question", quoted(question)),
            ("coverage", quoted(coverage)),
            ("rounds_covered", rounds_covered.to_string()),
            ("status", quoted("complete")),
            ("date", quoted(&format!("{date}T09:15:00+00:00"))),
            ("author", quoted(AUTHOR)),
        ],
        "\n## Answer\n\nThey decompose the goal.\n",
    )
}

fn leaked(path: String) -> &'static str {
    Box::leak(path.into_boxed_str())
}

pub fn base() -> Files {
    let finding_at = |index, question, profile, round, depth, date| {
        (
            leaked(finding_path(index, question, profile)),
            finding(question, profile, round, depth, date),
        )
    };
    vec![
        ("manifest.md", manifest("synthesised", 3, 10)),
        ("brief.md", brief()),
        ("outline.md", outline()),
        finding_at(1, DECOMPOSE, "web", 1, Some(3), "2026-05-06"),
        finding_at(1, DECOMPOSE, "openalex", 1, None, "2026-05-06"),
        finding_at(2, FRAMEWORKS, "web", 1, None, "2026-05-07"),
        finding_at(3, RECOVER, "web", 1, None, "2026-05-07"),
        finding_at(3, RECOVER, "openalex", 1, None, "2026-05-07"),
        finding_at(4, BENCHMARKS, "web", 2, None, "2026-05-09"),
        finding_at(4, BENCHMARKS, "openalex", 2, None, "2026-05-09"),
        finding_at(5, CONTEXT, "web", 2, None, "2026-05-10"),
        finding_at(5, CONTEXT, "openalex", 2, None, "2026-05-10"),
        finding_at(6, HARDWARE, "web", 3, None, "2026-05-11"),
        (
            leaked(format!("{LEVELS}/1.md")),
            level_note(DECOMPOSE, 1, &[FU1, FU2]),
        ),
        (
            leaked(format!("{LEVELS}/2-1.md")),
            level_note(FU1, 2, &[FU3]),
        ),
        (leaked(format!("{LEVELS}/2-2.md")), level_note(FU2, 2, &[])),
        (
            leaked(format!("{LEVELS}/3-1-1.md")),
            level_note(FU3, 3, &[]),
        ),
        ("synthesis.md", synthesis()),
        (
            PLAN_REPORT,
            report(
                "How do LLM agents plan multi-step tasks?",
                "answered",
                3,
                "2026-05-12",
            ),
        ),
        (
            CONTEXT_REPORT,
            report(
                "What limits agent context windows?",
                "answered",
                2,
                "2026-05-10",
            ),
        ),
        (
            GPU_REPORT,
            report(
                "Which GPUs train agent models fastest?",
                "partial",
                3,
                "2026-05-12",
            ),
        ),
    ]
}

pub const TRACES: &str = "Do agents plan better with tool-use traces?";
pub const TRACES_FINDING: &str =
    "findings/07-do-agents-plan-better-with-tool-use-traces-web.md";
pub const ORPHAN: &str =
    "findings/09-how-do-agents-share-plans-across-sessions-web.levels/1.md";
pub const MISPLACED: &str =
    "reports/02-which-agent-frameworks-document-a-planning-api-web.md";
pub const MISNAMED: &str = "reports/do-planners-need-tool-traces.MD";

pub fn view_7() -> Files {
    let mut files = base();
    files[0].1 = manifest("synthesised", 3, 11);
    let frameworks = files
        .iter()
        .find(|(path, _)| *path == finding_path(2, FRAMEWORKS, "web"))
        .map(|(_, text)| text.clone())
        .unwrap_or_default();
    files.extend([
        (
            TRACES_FINDING,
            finding(TRACES, "web", 3, None, "2026-05-11"),
        ),
        (
            "findings/notes.md",
            "---\ntitle: \"Scratch notes on planner benchmarks\"\n\
             kind: \"finding\"\n\
             question: \"Which planner do agent benchmarks rank first?\"\n\n\
             PlanBench isolates planning; the leaderboards do not. Check \
             whether the\nleaderboard numbers hold the model fixed.\n"
                .to_owned(),
        ),
        (
            "findings/m.md",
            md(
                &[
                    ("type", quoted("topic-research")),
                    ("id", quoted(SET_ID)),
                    (
                        "title",
                        quoted("Research Topic: LLM Agent Planning (copy)"),
                    ),
                    ("status", quoted("synthesised")),
                    ("kind", quoted("manifest")),
                    ("slug", quoted(SET_ID)),
                ],
                "A copy of the manifest saved into findings/ by mistake.\n",
            ),
        ),
        (
            "findings/scratch.md",
            "# Planner ideas\n\n- Restate the plan every N steps?\n\
             - Cap re-plans at three, then escalate.\n"
                .to_owned(),
        ),
        (MISPLACED, frameworks),
        (
            MISNAMED,
            report("Do planners need tool traces?", "partial", 3, "2026-05-12"),
        ),
        (ORPHAN, {
            md(
                &[
                    ("kind", quoted("level-note")),
                    (
                        "title",
                        quoted("How do agents share plans across sessions?"),
                    ),
                    (
                        "question",
                        quoted("How do agents share plans across sessions?"),
                    ),
                    ("source_profile", quoted("web")),
                    ("level", "1".to_owned()),
                    ("depth", "1".to_owned()),
                    ("follow_ups", "[]".to_owned()),
                ],
                "\n## Notes\n\nLeft behind when its finding was deleted.\n",
            )
        }),
    ]);
    files
}

pub fn view_9() -> Files {
    let mut files = base();
    files[0].1 =
        files[0]
            .1
            .replacen("\n---\n\n## Subject", "\n\n## Subject", 1);
    files
}
