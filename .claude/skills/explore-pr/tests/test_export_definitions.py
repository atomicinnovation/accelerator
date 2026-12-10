import json
import os
import shutil
import subprocess

import pytest

needs_git = pytest.mark.skipif(
    shutil.which("git") is None, reason="git is not installed"
)
needs_jj = pytest.mark.skipif(
    shutil.which("jj") is None, reason="jj is not installed"
)

ENGINE = """\
pub fn start() {
    let project = Project::new();
    let clock: Clock = Clock::default();
    let n = count;
    tick(&clock);
}

pub fn tick(clock: &Clock) {}
"""

PROJECT = """\
pub struct Project {
    name: String,
}

impl Project {
    pub fn new() -> Self {
        Project { name: String::new() }
    }
}

pub struct Clock;

pub fn count() -> u32 {
    3
}

pub fn tick() {}
"""

TOOL = """\
class Clock:
    pass


def start():
    return Clock()
"""

UNCHANGED = {"src/project.rs": PROJECT, "scripts/tool.py": TOOL}


@pytest.fixture(autouse=True)
def isolated_vcs(monkeypatch, tmp_path):
    for variable in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Reviewer")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "reviewer@example.com")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Reviewer")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "reviewer@example.com")
    monkeypatch.setenv("JJ_CONFIG", os.devnull)
    monkeypatch.setenv("JJ_USER", "Reviewer")
    monkeypatch.setenv("JJ_EMAIL", "reviewer@example.com")


def run(cwd, *command):
    return subprocess.run(
        command, cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def write_tree(root, files):
    for path, text in files.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)


def git_repository(root, files):
    root.mkdir(parents=True, exist_ok=True)
    run(root, "git", "init", "-q", "-b", "main")
    write_tree(root, files)
    run(root, "git", "add", "-A")
    run(root, "git", "-c", "commit.gpgsign=false", "commit", "-qm", "head")
    return run(root, "git", "rev-parse", "HEAD")


def jj_repository(root, files, colocate):
    root.mkdir(parents=True, exist_ok=True)
    placement = "--colocate" if colocate else "--no-colocate"
    run(root, "jj", "git", "init", placement)
    write_tree(root, files)
    run(root, "jj", "commit", "-m", "head")
    return run(root, "jj", "log", "-r", "@-", "--no-graph", "-T", "commit_id")


def added(text):
    lines = text.splitlines()
    return {
        "status": "added",
        "add": len(lines),
        "del": 0,
        "hunks": [{"o": 0, "n": 1, "l": ["+" + line for line in lines]}],
    }


def workspace_for(root, changed):
    (root / "data").mkdir(parents=True, exist_ok=True)
    diff = {path: added(text) for path, text in changed.items()}
    (root / "data/diff.json").write_text(json.dumps(diff))
    return root.resolve()


def exported(workspace):
    path = workspace / "data/outside-definitions.json"
    return json.loads(path.read_text()) if path.exists() else None


def named(export):
    return sorted(
        (d["path"], d["qualifier"], d["name"]) for d in export["definitions"]
    )


EXPECTED = [
    ("src/project.rs", "", "Clock"),
    ("src/project.rs", "", "Project"),
    ("src/project.rs", "Project", "new"),
]


def export_from(script, start, workspace, head):
    return script("export_definitions").export(workspace, head, start)


@needs_git
def test_a_git_checkout_is_read_through_git(tmp_path, script):
    module = script("export_definitions")
    repo = tmp_path / "repo"
    head = git_repository(repo, {"src/engine.rs": ENGINE, **UNCHANGED})
    workspace = workspace_for(tmp_path / "ws", {"src/engine.rs": ENGINE})

    module.export(workspace, head, repo)

    assert isinstance(module.checkout_at(repo), module.GitCheckout)
    assert exported(workspace)["head"] == head
    assert named(exported(workspace)) == EXPECTED


@needs_jj
def test_a_jj_repository_that_is_not_colocated_is_read_through_jj(
    tmp_path, script
):
    module = script("export_definitions")
    repo = tmp_path / "repo"
    files = {"src/engine.rs": ENGINE, **UNCHANGED}
    head = jj_repository(repo, files, colocate=False)
    workspace = workspace_for(tmp_path / "ws", {"src/engine.rs": ENGINE})

    module.export(workspace, head, repo)

    assert isinstance(module.checkout_at(repo), module.JjCheckout)
    assert named(exported(workspace)) == EXPECTED


@needs_jj
@needs_git
def test_a_colocated_jj_repository_is_read_through_jj(tmp_path, script):
    module = script("export_definitions")
    repo = tmp_path / "repo"
    files = {"src/engine.rs": ENGINE, **UNCHANGED}
    head = jj_repository(repo, files, colocate=True)
    workspace = workspace_for(tmp_path / "ws", {"src/engine.rs": ENGINE})

    module.export(workspace, head, repo)

    assert isinstance(module.checkout_at(repo), module.JjCheckout)
    assert named(exported(workspace)) == EXPECTED


@needs_jj
@needs_git
def test_a_jj_workspace_nested_in_another_git_checkout_is_read_through_jj(
    tmp_path, script
):
    module = script("export_definitions")
    outer = tmp_path / "outer"
    elsewhere = PROJECT.replace("String::new()", '"outer".into()')
    git_repository(outer, {"src/project.rs": elsewhere})
    inner = outer / "inner"
    files = {"src/engine.rs": ENGINE, **UNCHANGED}
    head = jj_repository(inner, files, colocate=False)
    workspace = workspace_for(tmp_path / "ws", {"src/engine.rs": ENGINE})

    module.export(workspace, head, inner / "src")

    assert module.checkout_at(inner / "src").root == inner.resolve()
    texts = [d["text"] for d in exported(workspace)["definitions"]]
    assert not any("outer" in text for text in texts)
    assert named(exported(workspace)) == EXPECTED


@needs_git
def test_run_from_a_subdirectory_the_git_reader_still_sees_the_whole_tree(
    tmp_path, script
):
    repo = tmp_path / "repo"
    head = git_repository(repo, {"src/engine.rs": ENGINE, **UNCHANGED})
    (repo / "docs").mkdir()
    workspace = workspace_for(tmp_path / "ws", {"src/engine.rs": ENGINE})

    export_from(script, repo / "docs", workspace, head)

    assert named(exported(workspace)) == EXPECTED


def test_with_neither_jj_nor_git_the_export_says_so_and_writes_nothing(
    tmp_path, script, monkeypatch, capsys
):
    module = script("export_definitions")
    workspace = workspace_for(tmp_path / "ws", {"src/engine.rs": ENGINE})
    monkeypatch.chdir(tmp_path / "ws")

    status = module.main([str(workspace), "a" * 40])
    monkeypatch.setenv("PATH", str(tmp_path / "no-tools"))
    without_tools = module.main([str(workspace), "a" * 40])

    assert status == without_tools == 0
    assert exported(workspace) is None
    assert "no jj or git checkout" in capsys.readouterr().out


@needs_git
def test_a_head_the_repository_does_not_hold_is_named_with_how_to_fetch_it(
    tmp_path, script
):
    repo = tmp_path / "repo"
    git_repository(repo, {"src/engine.rs": ENGINE, **UNCHANGED})
    workspace = workspace_for(tmp_path / "ws", {"src/engine.rs": ENGINE})
    missing = "0123456789abcdef" * 2 + "01234567"

    said = export_from(script, repo, workspace, missing)

    assert missing in said
    assert "git fetch" in said
    assert exported(workspace) is None


@needs_jj
def test_a_head_a_jj_repository_does_not_hold_suggests_a_jj_fetch(
    tmp_path, script
):
    repo = tmp_path / "repo"
    jj_repository(repo, UNCHANGED, colocate=False)
    workspace = workspace_for(tmp_path / "ws", {"src/engine.rs": ENGINE})

    said = export_from(script, repo, workspace, "0123456789abcdef" * 2)

    assert "jj git fetch" in said
    assert exported(workspace) is None


@needs_git
def test_a_called_name_and_a_type_shaped_name_are_exported_with_their_excerpt(
    tmp_path, script
):
    repo = tmp_path / "repo"
    head = git_repository(repo, {"src/engine.rs": ENGINE, **UNCHANGED})
    workspace = workspace_for(tmp_path / "ws", {"src/engine.rs": ENGINE})

    said = export_from(script, repo, workspace, head)

    new = next(
        d for d in exported(workspace)["definitions"] if d["name"] == "new"
    )
    assert new == {
        "path": "src/project.rs",
        "line": 6,
        "end": 8,
        "kind": "function",
        "name": "new",
        "qualifier": "Project",
        "text": (
            "    pub fn new() -> Self {\n"
            "        Project { name: String::new() }\n"
            "    }"
        ),
    }
    assert "3 definitions" in said


@needs_git
def test_a_name_a_changed_file_defines_is_not_exported(tmp_path, script):
    repo = tmp_path / "repo"
    head = git_repository(repo, {"src/engine.rs": ENGINE, **UNCHANGED})
    workspace = workspace_for(tmp_path / "ws", {"src/engine.rs": ENGINE})

    export_from(script, repo, workspace, head)

    assert "tick" not in [n for _, _, n in named(exported(workspace))]


@needs_git
def test_a_plain_lowercase_identifier_that_is_never_called_is_not_exported(
    tmp_path, script
):
    repo = tmp_path / "repo"
    head = git_repository(repo, {"src/engine.rs": ENGINE, **UNCHANGED})
    workspace = workspace_for(tmp_path / "ws", {"src/engine.rs": ENGINE})

    export_from(script, repo, workspace, head)

    assert "count" not in [n for _, _, n in named(exported(workspace))]


@needs_git
def test_a_call_is_answered_only_by_a_definition_it_can_reach(tmp_path, script):
    repo = tmp_path / "repo"
    calls = (
        "pub fn go(timer: Timer) {\n"
        "    timer.rewind();\n    reset();\n    Timer::reset();\n"
        "    ensure!(ready);\n    clock();\n    let c: Clock = Clock;\n}\n"
    )
    timer = (
        "pub mod clock;\npub fn Clock() {}\n"
        "pub struct Timer;\n\nimpl Timer {\n"
        "    pub fn rewind(&self) {}\n    pub fn reset() {}\n}\n\n"
        "pub fn ensure() {}\n\nmacro_rules! ensure {\n    () => {};\n}\n"
    )
    head = git_repository(repo, {"src/go.rs": calls, "src/timer.rs": timer})
    workspace = workspace_for(tmp_path / "ws", {"src/go.rs": calls})

    export_from(script, repo, workspace, head)

    assert named(exported(workspace)) == [
        ("src/timer.rs", "", "Timer"),
        ("src/timer.rs", "", "ensure"),
        ("src/timer.rs", "Timer", "reset"),
    ]
    kinds = {d["name"]: d["kind"] for d in exported(workspace)["definitions"]}
    assert kinds["ensure"] == "macro"


@needs_git
def test_an_attribute_and_a_declarations_own_name_are_not_uses(
    tmp_path, script
):
    repo = tmp_path / "repo"
    changed = (
        "#[derive(Debug)]\npub struct Local;\n\n"
        "impl Local {\n    pub fn set(&self) {}\n}\n"
    )
    elsewhere = "pub fn derive() {}\n\npub fn set() {}\n"
    head = git_repository(
        repo, {"src/local.rs": changed, "src/e.rs": elsewhere}
    )
    workspace = workspace_for(tmp_path / "ws", {"src/local.rs": changed})

    export_from(script, repo, workspace, head)

    assert exported(workspace)["definitions"] == []


@needs_git
def test_a_call_through_a_module_is_answered_only_from_that_module(
    tmp_path, script
):
    repo = tmp_path / "repo"
    calls = (
        "pub fn go() {\n    serde_json::to_string(&1);\n"
        "    store::save();\n    crate::engine::start();\n}\n"
    )
    head = git_repository(
        repo,
        {
            "src/go.rs": calls,
            "src/render.rs": "pub fn to_string() {}\n",
            "src/store/mod.rs": "pub fn save() {}\n",
            "src/engine.rs": "pub fn start() {}\n",
        },
    )
    workspace = workspace_for(tmp_path / "ws", {"src/go.rs": calls})

    export_from(script, repo, workspace, head)

    assert named(exported(workspace)) == [
        ("src/engine.rs", "", "start"),
        ("src/store/mod.rs", "", "save"),
    ]


@needs_git
def test_a_name_with_more_than_three_definitions_outside_is_left_out(
    tmp_path, script
):
    repo = tmp_path / "repo"
    calls = "pub fn go() {\n    shared();\n    once();\n}\n"
    elsewhere = {
        f"src/m{n}.rs": "pub fn shared() {}\npub fn once() {}\n"
        if n == 0
        else "pub fn shared() {}\n"
        for n in range(4)
    }
    head = git_repository(repo, {"src/go.rs": calls, **elsewhere})
    workspace = workspace_for(tmp_path / "ws", {"src/go.rs": calls})

    said = export_from(script, repo, workspace, head)

    export = exported(workspace)
    assert named(export) == [("src/m0.rs", "", "once")]
    assert export["ambiguous"] == ["shared"]
    assert "1 ambiguous name" in said


@needs_git
def test_a_definition_is_only_exported_from_a_file_of_the_same_language(
    tmp_path, script
):
    repo = tmp_path / "repo"
    head = git_repository(repo, {"src/engine.rs": ENGINE, **UNCHANGED})
    workspace = workspace_for(tmp_path / "ws", {"src/engine.rs": ENGINE})

    export_from(script, repo, workspace, head)

    assert all(
        path.endswith(".rs") for path, _, _ in named(exported(workspace))
    )


@needs_git
def test_an_excerpt_stops_at_its_blocks_end_or_at_forty_lines(tmp_path, script):
    repo = tmp_path / "repo"
    body = "".join(f"    step({n});\n" for n in range(60))
    long = f"pub fn long() {{\n{body}}}\n\npub fn short() {{\n    1\n}}\n"
    calls = "pub fn go() {\n    long();\n    short();\n}\n"
    head = git_repository(repo, {"src/go.rs": calls, "src/long.rs": long})
    workspace = workspace_for(tmp_path / "ws", {"src/go.rs": calls})

    export_from(script, repo, workspace, head)

    by_name = {d["name"]: d for d in exported(workspace)["definitions"]}
    assert len(by_name["long"]["text"].splitlines()) == 40
    assert by_name["long"]["end"] == 62
    assert by_name["short"]["text"] == "pub fn short() {\n    1\n}"


@needs_git
def test_files_under_the_tmp_directory_vendor_and_node_modules_are_never_read(
    tmp_path, script
):
    repo = tmp_path / "repo"
    calls = (
        "pub fn go() {\n    vendored();\n    installed();\n    aside();\n}\n"
    )
    head = git_repository(
        repo,
        {
            "src/go.rs": calls,
            "vendor/lib.rs": "pub fn vendored() {}\n",
            "web/node_modules/pkg/lib.rs": "pub fn installed() {}\n",
            ".accelerator/tmp/explore-pr-7/head/lib.rs": "pub fn aside() {}\n",
        },
    )
    workspace = workspace_for(
        repo / ".accelerator/tmp/explore-pr-9", {"src/go.rs": calls}
    )

    export_from(script, repo, workspace, head)

    assert exported(workspace)["definitions"] == []
