//! The `accelerator-linear` command surface.

use std::path::Path;
use std::path::PathBuf;

use clap::ArgGroup;
use clap::Args;
use clap::Parser;
use clap::Subcommand;
use linear_client::filter::FilterKey;
use linear_client::resolution::FilterFamily;

#[derive(Parser)]
#[command(name = "accelerator-linear", disable_version_flag = true)]
pub struct Cli {
    #[command(subcommand)]
    pub command: Command,
}

#[derive(Subcommand)]
pub enum Command {
    /// Create an issue from a work-item file or an explicit title.
    Create(CreateArgs),
    /// Update an issue's fields.
    Update(UpdateArgs),
    /// Show an issue as JSON.
    Show(ShowArgs),
    /// Search issues, rendering a JSON envelope.
    Search(SearchArgs),
    /// Comment on an issue.
    Comment {
        #[command(subcommand)]
        action: CommentAction,
    },
    /// Transition an issue to a named workflow state.
    Transition(TransitionArgs),
    /// Attach a link or a file to an issue.
    Attach(AttachArgs),
    /// Verify credentials, list teams, or discover a team's states.
    Init {
        #[command(subcommand)]
        action: InitAction,
    },
}

#[derive(Args)]
#[command(group = ArgGroup::new("description_input")
    .args(["file", "body_file"])
    .multiple(true))]
pub struct CreateArgs {
    /// A work-item file whose frontmatter and body seed the issue.
    pub file: Option<PathBuf>,
    /// The issue title (the no-file mode).
    #[arg(long)]
    pub title: Option<String>,
    /// A Markdown body file for the no-file mode.
    #[arg(long)]
    pub body_file: Option<PathBuf>,
    /// Send the description exactly as given, without the escaping that keeps
    /// Linear from reading dotted tokens as links or wrapped numbers as lists.
    /// For capturing what Linear's parser does.
    #[arg(long, requires = "description_input")]
    pub verbatim: bool,
    #[arg(long, short)]
    pub quiet: bool,
}

#[derive(Args)]
#[command(group = ArgGroup::new("description_source")
    .args(["description", "body_file"])
    .multiple(false))]
pub struct UpdateArgs {
    pub id: String,
    #[arg(long)]
    pub title: Option<String>,
    #[arg(long)]
    pub description: Option<String>,
    /// A Markdown file sent as the description.
    #[arg(long)]
    pub body_file: Option<PathBuf>,
    #[arg(long)]
    pub state: Option<String>,
    #[arg(long)]
    pub assignee_id: Option<String>,
    #[arg(long)]
    pub priority: Option<i64>,
    /// Send the description exactly as given, without the escaping that keeps
    /// Linear from reading dotted tokens as links or wrapped numbers as lists.
    /// For capturing what Linear's parser does.
    #[arg(long, requires = "description_source")]
    pub verbatim: bool,
    #[arg(long, short)]
    pub quiet: bool,
}

/// Where an update's description comes from.
pub enum DescriptionSource<'a> {
    Text(&'a str),
    File(&'a Path),
}

impl UpdateArgs {
    /// The one source given, which the `description_source` group keeps from
    /// being both.
    pub fn description_source(&self) -> Option<DescriptionSource<'_>> {
        self.description
            .as_deref()
            .map(DescriptionSource::Text)
            .or_else(|| self.body_file.as_deref().map(DescriptionSource::File))
    }

    pub fn names_no_field(&self) -> bool {
        self.title.is_none()
            && self.description_source().is_none()
            && self.state.is_none()
            && self.assignee_id.is_none()
            && self.priority.is_none()
    }
}

#[derive(Args)]
pub struct ShowArgs {
    pub id: String,
    /// Include the most recent N comments.
    #[arg(long)]
    pub comments: Option<usize>,
}

#[derive(Args)]
pub struct SearchArgs {
    #[arg(long)]
    pub state: Option<String>,
    #[arg(long)]
    pub assignee: Option<String>,
    #[arg(long)]
    pub label: Option<String>,
    #[arg(long)]
    pub text: Option<String>,
    #[arg(long)]
    pub limit: Option<u32>,
    #[arg(long, short)]
    pub quiet: bool,
}

impl SearchArgs {
    /// The flags as the filter pairs a pull scope carries.
    pub fn filter_pairs(&self) -> Vec<(String, String)> {
        [
            (FilterKey::Named(FilterFamily::State), &self.state),
            (FilterKey::Named(FilterFamily::Assignee), &self.assignee),
            (FilterKey::Named(FilterFamily::Label), &self.label),
            (FilterKey::Text, &self.text),
        ]
        .into_iter()
        .filter_map(|(key, value)| {
            value.clone().map(|value| (key.as_str().to_owned(), value))
        })
        .collect()
    }
}

#[derive(Subcommand)]
pub enum CommentAction {
    /// Add a Markdown comment to an issue.
    Add(CommentAddArgs),
}

#[derive(Args)]
pub struct CommentAddArgs {
    pub id: String,
    #[arg(long)]
    pub body: Option<String>,
    #[arg(long)]
    pub body_file: Option<PathBuf>,
    #[arg(long, short)]
    pub quiet: bool,
}

#[derive(Args)]
pub struct TransitionArgs {
    pub id: String,
    /// The target state name, positional or via `--state`.
    pub state: Option<String>,
    #[arg(long = "state", value_name = "STATE")]
    pub state_flag: Option<String>,
    #[arg(long, short)]
    pub quiet: bool,
}

#[derive(Args)]
pub struct AttachArgs {
    pub id: String,
    #[arg(long)]
    pub url: Option<String>,
    #[arg(long)]
    pub file: Option<PathBuf>,
    #[arg(long)]
    pub title: Option<String>,
    #[arg(long, short)]
    pub quiet: bool,
}

#[derive(Subcommand)]
pub enum InitAction {
    /// Verify credentials without printing them.
    Verify,
    /// List the teams the token can see.
    ListTeams,
    /// Discover a team's workflow states.
    Discover {
        #[arg(long)]
        team_id: String,
        /// Overwrite an existing, differing `linear.team_key` without a
        /// prompt — for unattended re-init.
        #[arg(long)]
        force: bool,
    },
}
