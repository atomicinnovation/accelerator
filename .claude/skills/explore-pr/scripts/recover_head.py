"""Recover what a build would have kept at an earlier head of a pull request.

Usage: recover_head.py OWNER/REPO WORKSPACE HEAD [HEAD ...]

A verdict recorded at a head the workspace kept no diff for claims no lines,
so a reviewer's reading is lost if `data/heads/` was. For each HEAD not yet
kept, this exports the trees and commits at that head from GitHub, which
keeps a force-pushed commit reachable by its SHA, runs them through the
same extraction a build uses, and writes `data/heads/<HEAD>.json` and
`data/heads/commits/<HEAD>.json`. It touches nothing else in WORKSPACE.
GitHub compares at most 250 commits and 300 files.
"""

import json
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import export_commits
import export_trees
import extract_commits
import extract_diff
from build import COMMIT_NAME, commit_patches, commit_patches_dir, heads_dir

Compare = Callable[[str], dict]


class NotACommitNameError(ValueError):
    def __init__(self, head: str) -> None:
        super().__init__(f"{head} is not a commit name")


def recover(
    workspace: Path,
    head: str,
    compare: Compare,
    fetch: export_trees.Fetch,
    files_of: export_commits.FilesOf,
) -> bool:
    """Keep the diff and commit patches at HEAD; say whether either was new."""
    if not COMMIT_NAME.fullmatch(head):
        raise NotACommitNameError(head)
    kept_diff = heads_dir(workspace) / f"{head}.json"
    kept_patches = commit_patches_dir(workspace) / f"{head}.json"
    if kept_diff.exists() and kept_patches.exists():
        return False
    comparison = compare(head)
    with tempfile.TemporaryDirectory() as scratch_dir:
        scratch = Path(scratch_dir)
        export_trees.export(
            comparison["files"], fetch, scratch, comparison["base"], head
        )
        paths = [entry["filename"] for entry in comparison["files"]]
        diff = extract_diff.diff_tree(scratch / "base", scratch / "head", paths)
        export_commits.export(
            comparison["commits"], files_of, fetch, scratch, comparison["base"]
        )
        listed = json.loads((scratch / "data/commit-list.json").read_text())
        traced = extract_commits.trace(scratch / "commits", listed, diff)
    kept_patches.parent.mkdir(parents=True, exist_ok=True)
    kept_diff.write_text(json.dumps(diff, separators=(",", ":")))
    kept_patches.write_text(json.dumps(commit_patches(traced), indent=1))
    return True


COMPARISON = (
    "{base: .merge_base_commit.sha, "
    "files: [.files[] | {filename, status, previous_filename}], "
    "commits: [.commits[] | {sha, parents: [.parents[].sha], "
    "message: .commit.message, author: .commit.author.name, "
    "date: .commit.author.date}]}"
)


def gh_compare(repo: str, base_branch: str) -> Compare:
    def compare(head: str) -> dict:
        result = export_trees.gh(
            "api",
            f"repos/{repo}/compare/{base_branch}...{head}",
            "--jq",
            COMPARISON,
        )
        result.check_returncode()
        comparison = json.loads(result.stdout)
        for commit in comparison["commits"]:
            commit["subject"] = commit["message"].split("\n", 1)[0]
        return comparison

    return compare


def base_branch_of(repo: str, number: str) -> str:
    result = export_trees.gh(
        "pr", "view", number, "-R", repo, "--json", "baseRefName"
    )
    result.check_returncode()
    return json.loads(result.stdout)["baseRefName"]


def main(argv: list[str]) -> None:
    repo, workspace, heads = argv[0], Path(argv[1]), argv[2:]
    manifest = json.loads((workspace / "explore.json").read_text())
    number = str(manifest["pr"]["number"])
    compare = gh_compare(repo, base_branch_of(repo, number))
    fetch = export_trees.gh_fetch(repo)
    files_of = export_commits.gh_files_of(repo)
    for head in heads:
        try:
            kept = recover(workspace, head, compare, fetch, files_of)
        except NotACommitNameError as refusal:
            print(f"refused: {refusal}", file=sys.stderr)
            continue
        print(f"{head[:12]}: {'recovered' if kept else 'already kept'}")


if __name__ == "__main__":
    main(sys.argv[1:])
