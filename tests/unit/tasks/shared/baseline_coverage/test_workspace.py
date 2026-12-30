import pytest

from tasks.shared.baseline_coverage.workspace import (
    CrateDirectory,
    NotInTheWorkspace,
    TreeWorkspace,
    WorkspaceUnreadable,
)
from tasks.shared.paths import REPO_ROOT, load_toml
from tests.unit.tasks.shared.baseline_coverage.histories import (
    FakeTree,
    workspace_files,
)

CRATES = {
    "accelerator": "launcher",
    "accelerator-visualiser": "visualiser/server",
}
ROOT_MANIFEST = "cli/Cargo.toml"
MEMBER_MANIFEST = "cli/launcher/Cargo.toml"


class _CheckoutTree:
    def holds(self, path):
        return (REPO_ROOT / path).is_file()

    def text_of(self, path):
        return (REPO_ROOT / path).read_text() if self.holds(path) else None


@pytest.mark.parametrize(
    ("package", "directory"),
    [
        ("accelerator", "cli/launcher"),
        ("accelerator-visualiser", "cli/visualiser/server"),
    ],
)
def test_a_package_is_found_at_its_member_directory(package, directory):
    workspace = TreeWorkspace(FakeTree(workspace_files(CRATES)))

    assert workspace.directory_of(package) == CrateDirectory(directory)


def test_a_package_no_member_names_is_not_in_the_workspace():
    workspace = TreeWorkspace(FakeTree(workspace_files(CRATES)))

    assert workspace.directory_of("no-such-crate") == NotInTheWorkspace(
        "no-such-crate"
    )


@pytest.mark.parametrize(
    ("path", "text", "reason"),
    [
        (ROOT_MANIFEST, None, f"the parent tree holds no {ROOT_MANIFEST}"),
        (ROOT_MANIFEST, "[workspace", f"{ROOT_MANIFEST} is not TOML: "),
        (
            ROOT_MANIFEST,
            "[workspace]",
            f"{ROOT_MANIFEST} lists no workspace members",
        ),
        (MEMBER_MANIFEST, None, f"the parent tree holds no {MEMBER_MANIFEST}"),
        (MEMBER_MANIFEST, "[package", f"{MEMBER_MANIFEST} is not TOML: "),
        (MEMBER_MANIFEST, "[package]", f"{MEMBER_MANIFEST} names no package"),
    ],
    ids=[
        "no root manifest",
        "a root manifest that is not TOML",
        "no members",
        "a member with no manifest",
        "a member manifest that is not TOML",
        "a member naming no package",
    ],
)
def test_an_unreadable_workspace_says_why(path, text, reason):
    files = workspace_files(CRATES)
    if text is None:
        del files[path]
    else:
        files[path] = text

    lookup = TreeWorkspace(FakeTree(files)).directory_of("accelerator")

    assert isinstance(lookup, WorkspaceUnreadable)
    assert lookup.reason.startswith(reason)


def test_the_workspace_is_read_only_when_a_package_is_looked_up():
    tree = FakeTree(workspace_files(CRATES))

    TreeWorkspace(tree)

    assert tree.texts_asked == []


def test_the_workspace_is_read_once_per_tree():
    tree = FakeTree(workspace_files(CRATES))
    workspace = TreeWorkspace(tree)

    workspace.directory_of("accelerator")
    workspace.directory_of("no-such-crate")

    assert sorted(tree.texts_asked) == sorted(tree.files)


def test_the_repositorys_workspace_resolves_every_member_package():
    workspace = TreeWorkspace(_CheckoutTree())
    directories = [
        f"cli/{member}"
        for member in load_toml(REPO_ROOT / ROOT_MANIFEST)["workspace"][
            "members"
        ]
    ]
    packages = [
        load_toml(REPO_ROOT / directory / "Cargo.toml")["package"]["name"]
        for directory in directories
    ]

    assert len(set(packages)) == len(packages)
    assert [workspace.directory_of(package) for package in packages] == [
        CrateDirectory(directory) for directory in directories
    ]
