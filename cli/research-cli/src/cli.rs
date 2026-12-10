//! The clap inbound adapter: the `accelerator-research` command-line surface.
//!
//! Families, verbs and the limit are taken as raw text so the domain's
//! `FetchRequest::parse` owns every usage message.

use clap::Parser;
use clap::Subcommand;

const FETCH_HELP: &str = "\
Fetch tiered scholarly records from OpenAlex or arXiv, the metadata a public
web page declares about itself, or the venue and publisher Crossref holds for
a DOI.

Families and their verbs: openalex and arxiv take search (free text) or lookup
(one ID: an OpenAlex W… ID or DOI, or an arXiv ID); web takes metadata (one
http or https page URL); doi takes metadata (one DOI, bare or a doi.org URL).

A records call prints compact JSON on stdout: {\"status\":\"ok\",\"records\":[…]},
each record carrying title, authors, url, venue, venue_signals, abstract, tier,
retracted, withdrawn and metadata; or
{\"status\":\"unavailable\",\"source\":…,\"reason\":…} with a reason of
rate_limited, budget_exhausted or upstream_error when the source cannot answer
now. Record fields are only ever added, so ignore any you do not know.

metadata maps doi, arxiv_id, openalex_id, published, updated and accessed (the
UTC date of the call) to their values, omitting any the source lacks. Its keys
are in their canonical order, which only the raw stdout bytes preserve: a
JSON parser may reorder them.

web metadata prints {\"status\":\"ok\",\"metadata\":{…}}, mapping the doi,
published and updated dates the page declares, and accessed, in the same
canonical order. It follows at most 5 redirects, admitting each hop only when
every address its host resolves to is public, reads at most 2 MiB of the page
and never uses a proxy. A page it cannot read exits 1 with one E_WEB_* line on
stderr and nothing on stdout; a URL that is not a fetchable http(s) URL exits 2
with E_WEB_URL_MALFORMED.

doi metadata prints {\"status\":\"ok\",\"metadata\":{…},\"venue\":\"…\"}: venue is
the first container title of a journal or proceedings article, absent for
any other type, and metadata maps the publisher, whose key follows every key
web metadata prints in canonical order. A DOI Crossref holds no record for
prints {\"status\":\"ok\",\"metadata\":{}}. It asks only Crossref, with no key;
setting crossref.mailto to a contact address selects Crossref's faster pool.
It prints {\"status\":\"unavailable\",\"source\":\"crossref\",\"reason\":…} with a
reason of rate_limited or upstream_error when Crossref cannot answer or
rejects the request. A DOI it cannot parse exits 2 with E_DOI_MALFORMED.

arXiv and DOI calls wait their turn in a queue each service shares across the
project. One that cannot be served in time prints
{\"status\":\"waiting\",\"source\":…,\"ticket\":…,\"position\":…}, with a source of
arxiv or crossref: re-present the same call with --ticket set to that ticket,
and repeat until the status is no longer waiting. ok, unavailable and waiting
all exit 0. Treat any status other than ok, unavailable or waiting as
unavailable, reporting the status verbatim as its reason.

Every call finishes within 100 s of starting, though a waiting arXiv or DOI
call can take re-presentations over up to about 1,000 s to settle. Usage
errors exit 2 before any request; credential refusals and rejected requests
exit 1. A ticket presented with other arguments also exits 2, as does one
another call is presenting right now (E_ARXIV_TICKET_LIVE or
E_DOI_TICKET_LIVE), which clears once that call returns.";

#[derive(Parser)]
#[command(name = "accelerator-research", disable_version_flag = true)]
pub struct Cli {
    #[command(subcommand)]
    pub command: Command,
}

#[derive(Subcommand)]
pub enum Command {
    /// Fetch tiered scholarly records from OpenAlex or arXiv, a web page's
    /// declared metadata, or a DOI's venue and publisher.
    #[command(long_about = FETCH_HELP)]
    Fetch {
        /// openalex, arxiv, web or doi.
        family: String,
        /// search or lookup for openalex and arxiv; metadata for web and doi.
        verb: String,
        /// The search query, the ID to look up, the page URL, or the DOI.
        /// Several words of a query or ID are joined with single spaces.
        terms: Vec<String>,
        /// How many records a search returns, 1–25 (default 10).
        #[arg(long)]
        limit: Option<String>,
        /// Re-present the ticket a waiting arXiv or DOI call printed (source
        /// arxiv or crossref), with the same arguments.
        #[arg(long)]
        ticket: Option<String>,
        /// For doi metadata: the page citing the DOI. The output then says
        /// whether the DOI is tied to the page, and an untied DOI prints no
        /// venue and no publisher.
        #[arg(long)]
        page: Option<String>,
    },
    /// Conventions of a `topic-research` set.
    Topic {
        #[command(subcommand)]
        action: TopicAction,
    },
    /// Judge a `PreToolUse` hook call from stdin, confining the researcher
    /// subagent to the fetch and to finding files. Exits 2 to block.
    Guard {
        /// Accepted for parity with the launcher, which acts on it.
        #[arg(long)]
        fail_safe: bool,
        /// Accepted for parity with the launcher, which acts on it.
        #[arg(long)]
        non_blocking: bool,
    },
}

#[derive(Subcommand)]
pub enum TopicAction {
    /// The (focus area, profile) pairs a `conduct` round must still research,
    /// each with its finding's absolute path, and, at `--depth` above 1, each
    /// pair's missing level-note nodes or the notes it composes from, and
    /// every outline item's completeness, as JSON. Read-only unless `--start`
    /// or `--run` is given; fields are only ever added.
    ///
    /// Every number and run flag is a raw string, hand-validated in the
    /// command layer, so an invalid value or combination exits 1 with this
    /// tool's own error text rather than clap's exit 2.
    Outstanding {
        /// The set's slug, set directory, or sub-document path.
        slug: String,
        /// How many levels each pair's tree is researched to, 1 to 10.
        /// Defaults to 1 and is never read from `research.topic.depth`, so a
        /// hand run must pass the depth `conduct` resolved.
        #[arg(long, default_value = "1", allow_hyphen_values = true)]
        depth: String,
        /// The most spawns to offer; the rest are counted in `remaining`.
        /// Defaults to `research.topic.concurrency`, else 20. Clamped to
        /// the subagent cap: `ACCELERATOR_SUBAGENT_CAP`, else the harness's
        /// own setting, else 20; raising the harness's setting raises it.
        #[arg(long, allow_hyphen_values = true)]
        concurrency: Option<String>,
        /// Begin a `conduct` run, recording its ledger in the set.
        #[arg(long)]
        start: bool,
        /// Continue the `conduct` run with this id.
        #[arg(long, allow_hyphen_values = true)]
        run: Option<String>,
        /// Acknowledge this batch of the run as spawned.
        #[arg(long, allow_hyphen_values = true)]
        spawned: Option<String>,
        /// Withhold researcher spawns of this profile for the rest of the
        /// run; repeatable. Needs `--run`, and a profile the plugin installs.
        #[arg(long, allow_hyphen_values = true)]
        withhold_profile: Vec<String>,
    },
    /// Remove the ledger of a `conduct` run that has finished. Succeeds when
    /// the set has no ledger.
    EndRun {
        /// The set's slug, set directory, or sub-document path.
        slug: String,
        /// The run whose ledger is removed.
        #[arg(long, allow_hyphen_values = true)]
        run: String,
    },
    /// One offered node's context in a `conduct` run, as JSON: what its
    /// researcher is told. Answers only for the run's current offered batch,
    /// from the snapshot taken when the node was offered. Writes nothing.
    Node {
        /// The set's slug, set directory, or sub-document path.
        slug: String,
        /// The run whose offered batch holds the node.
        #[arg(long, allow_hyphen_values = true)]
        run: String,
        /// The node's spawn ref, `<stem>:<lineage>`.
        #[arg(long, allow_hyphen_values = true)]
        node: String,
    },
    /// The absolute path a new report on QUESTION takes in the set:
    /// `reports/<question-slug>.md`, or the first free `-2`, `-3`, … suffix.
    /// Writes nothing.
    ReportPath {
        /// The set's slug, set directory, or sub-document path.
        slug: String,
        /// The report's question, as one quoted argument or as separate words
        /// joined with single spaces.
        #[arg(allow_hyphen_values = true)]
        question: Vec<String>,
    },
    /// The counts the set's files give, beside those its manifest and
    /// synthesis record, and whether they agree, as JSON. Writes nothing;
    /// fields are only ever added.
    Counts {
        /// The set's slug, set directory, or sub-document path.
        slug: String,
    },
    /// Whether `ask` and `report` may consult the set, or the first gate it
    /// fails, as JSON. Writes nothing; fields are only ever added, and `gate`
    /// is one of `status`, `freshness` and `conducted`.
    Consultable {
        /// The set's slug, set directory, or sub-document path.
        slug: String,
    },
}

#[cfg(test)]
#[allow(clippy::expect_used, clippy::panic)]
mod tests {
    use clap::CommandFactory as _;
    use research::sources::request::Family;

    use super::Cli;
    use super::FETCH_HELP;

    fn fetch_arg_doc(id: &str) -> String {
        let command = Cli::command();
        let help = command
            .find_subcommand("fetch")
            .expect("fetch")
            .get_arguments()
            .find(|argument| argument.get_id() == id)
            .and_then(|argument| argument.get_help())
            .map(ToString::to_string);
        help.unwrap_or_else(|| panic!("no help for {id}"))
    }

    fn paragraph_naming(phrase: &str) -> &'static str {
        FETCH_HELP
            .split("\n\n")
            .find(|paragraph| paragraph.contains(phrase))
            .unwrap_or_else(|| panic!("no paragraph names {phrase:?}"))
    }

    #[test]
    fn the_ticket_paragraph_names_both_queued_families_and_their_sources() {
        let paragraph = paragraph_naming("--ticket");
        for named in ["arXiv", "DOI", "arxiv", "crossref"] {
            assert!(paragraph.contains(named), "{named} in {paragraph:?}");
        }
    }

    #[test]
    fn the_ticket_and_family_arguments_name_the_doi_family() {
        assert!(fetch_arg_doc("ticket").contains("DOI"));
        assert!(fetch_arg_doc("family").contains("doi"));
        assert!(fetch_arg_doc("verb").contains("metadata for web and doi"));
    }

    #[test]
    fn the_fetch_help_describes_the_doi_metadata_document() {
        let paragraph = paragraph_naming("doi metadata prints");
        for named in ["venue", "publisher", "crossref", "E_DOI_MALFORMED"] {
            assert!(paragraph.contains(named), "{named} in {paragraph:?}");
        }
    }

    #[test]
    fn the_doi_metadata_paragraph_says_crossref_mailto_selects_the_faster_pool()
    {
        let paragraph = paragraph_naming("doi metadata prints");
        assert!(paragraph.contains("crossref.mailto"), "{paragraph:?}");
        assert!(paragraph.contains("faster pool"), "{paragraph:?}");
    }

    fn family_clauses() -> Vec<&'static str> {
        let (_, after) = FETCH_HELP
            .split_once("Families and their verbs:")
            .expect("a families paragraph");
        let (paragraph, _) = after.split_once("\n\n").expect("its end");
        paragraph.split(';').collect()
    }

    fn clause_for(family: Family) -> &'static str {
        let naming = family_clauses()
            .into_iter()
            .filter(|clause| {
                clause.split_once(" take").is_some_and(|(subject, _)| {
                    subject.split_whitespace().any(|word| word == family.code())
                })
            })
            .collect::<Vec<_>>();
        assert_eq!(naming.len(), 1, "{} in {naming:?}", family.code());
        naming[0]
    }

    #[test]
    fn the_fetch_help_pairs_each_family_with_exactly_its_verbs() {
        let every_verb = Family::ALL
            .iter()
            .flat_map(|family| family.verbs())
            .collect::<Vec<_>>();
        for family in Family::ALL {
            let clause = clause_for(family);
            for verb in &every_verb {
                assert_eq!(
                    clause.contains(verb.code()),
                    family.verbs().contains(verb),
                    "{} {} in {clause:?}",
                    family.code(),
                    verb.code()
                );
            }
        }
    }
}
