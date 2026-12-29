import json

FILES = {
    ("BASE", "src/kept.rs"): b"old kept\n",
    ("HEAD", "src/kept.rs"): b"new kept\n",
    ("HEAD", "src/added.rs"): b"added\n",
    ("BASE", "src/gone.rs"): b"gone\n",
    ("BASE", "src/before.rs"): b"moved\n",
    ("HEAD", "src/after.rs"): b"moved and edited\n",
}
ENTRIES = [
    {"filename": "src/kept.rs", "status": "modified"},
    {"filename": "src/added.rs", "status": "added"},
    {"filename": "src/gone.rs", "status": "removed"},
    {
        "filename": "src/after.rs",
        "status": "renamed",
        "previous_filename": "src/before.rs",
    },
    {"filename": "src/missing.rs", "status": "modified"},
]


def fetched():
    calls = []

    def fetch(ref, path):
        calls.append((ref, path))
        return FILES.get((ref, path))

    return fetch, calls


def test_each_side_holds_the_files_that_exist_on_it(tmp_path, script):
    export = script("export_trees")
    fetch, _ = fetched()

    export.export(ENTRIES, fetch, tmp_path, "BASE", "HEAD")

    assert (tmp_path / "base/src/kept.rs").read_bytes() == b"old kept\n"
    assert (tmp_path / "head/src/kept.rs").read_bytes() == b"new kept\n"
    assert not (tmp_path / "base/src/added.rs").exists()
    assert not (tmp_path / "head/src/gone.rs").exists()


def test_a_renamed_file_keeps_its_old_body_under_its_new_name(tmp_path, script):
    export = script("export_trees")
    fetch, _ = fetched()

    export.export(ENTRIES, fetch, tmp_path, "BASE", "HEAD")

    assert (tmp_path / "base/src/after.rs").read_bytes() == b"moved\n"
    assert not (tmp_path / "base/src/before.rs").exists()


def test_no_side_is_fetched_where_the_status_rules_it_out(tmp_path, script):
    export = script("export_trees")
    fetch, calls = fetched()

    export.export(ENTRIES, fetch, tmp_path, "BASE", "HEAD")

    assert ("BASE", "src/added.rs") not in calls
    assert ("HEAD", "src/gone.rs") not in calls


def test_the_changed_file_list_keeps_the_pull_requests_order(tmp_path, script):
    export = script("export_trees")
    fetch, _ = fetched()

    export.export(ENTRIES, fetch, tmp_path, "BASE", "HEAD")

    assert (tmp_path / "data/changed-files.txt").read_text().splitlines() == [
        "src/kept.rs",
        "src/added.rs",
        "src/gone.rs",
        "src/after.rs",
        "src/missing.rs",
    ]


def test_a_path_cannot_escape_its_tree(tmp_path, script):
    export = script("export_trees")
    hostile = [{"filename": "../../outside.rs", "status": "added"}]

    export.export(hostile, lambda ref, path: b"x", tmp_path / "ws", "B", "H")

    assert not (tmp_path / "outside.rs").exists()


def test_renamed_and_copied_files_are_listed_with_their_previous_names(
    tmp_path, script
):
    export = script("export_trees")
    fetch, _ = fetched()
    copied = {
        "filename": "src/copy.rs",
        "status": "copied",
        "previous_filename": "src/kept.rs",
    }

    export.export([*ENTRIES, copied], fetch, tmp_path, "BASE", "HEAD")

    assert json.loads((tmp_path / "data/renames.json").read_text()) == {
        "src/after.rs": "src/before.rs",
        "src/copy.rs": "src/kept.rs",
    }


def test_a_pull_request_with_no_renames_lists_none(tmp_path, script):
    export = script("export_trees")
    fetch, _ = fetched()

    export.export(ENTRIES[:3], fetch, tmp_path, "BASE", "HEAD")

    assert json.loads((tmp_path / "data/renames.json").read_text()) == {}


def test_a_side_root_that_is_a_symlink_is_not_followed(tmp_path, script):
    export = script("export_trees")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "head").symlink_to(elsewhere)
    added = [{"filename": "a.py", "status": "added"}]

    refused = export.export(added, lambda ref, path: b"x", workspace, "B", "H")

    assert list(elsewhere.iterdir()) == []
    assert refused == [("head", "a.py")]


def test_a_symlink_below_a_side_root_is_not_followed(tmp_path, script):
    export = script("export_trees")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    workspace = tmp_path / "ws"
    (workspace / "head").mkdir(parents=True)
    (workspace / "head/a").symlink_to(elsewhere)
    added = [{"filename": "a/b.py", "status": "added"}]

    refused = export.export(added, lambda ref, path: b"x", workspace, "B", "H")

    assert list(elsewhere.iterdir()) == []
    assert refused == [("head", "a/b.py")]


def test_an_existing_file_that_is_a_symlink_is_not_written_through(
    tmp_path, script
):
    export = script("export_trees")
    victim = tmp_path / "victim"
    victim.write_bytes(b"kept")
    workspace = tmp_path / "ws"
    (workspace / "head").mkdir(parents=True)
    (workspace / "head/a.py").symlink_to(victim)
    added = [{"filename": "a.py", "status": "added"}]

    refused = export.export(added, lambda ref, path: b"x", workspace, "B", "H")

    assert victim.read_bytes() == b"kept"
    assert refused == [("head", "a.py")]


def test_a_pull_requests_own_claude_files_are_exported(tmp_path, script):
    export = script("export_trees")
    path = ".claude/skills/s/scripts/a.py"
    added = [{"filename": path, "status": "added"}]

    refused = export.export(added, lambda ref, p: b"x", tmp_path, "B", "H")

    assert (tmp_path / "head" / path).read_bytes() == b"x"
    assert refused == []


def test_a_workspace_reached_through_a_symlink_is_followed(tmp_path, script):
    export = script("export_trees")
    real = tmp_path / "real"
    real.mkdir()
    (tmp_path / "alias").symlink_to(real)
    added = [{"filename": "a.py", "status": "added"}]

    refused = export.export(
        added, lambda ref, path: b"x", tmp_path / "alias", "B", "H"
    )

    assert (real / "head/a.py").read_bytes() == b"x"
    assert refused == []


def test_main_reports_each_refused_file(tmp_path, script, monkeypatch, capsys):
    export = script("export_trees")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "head").symlink_to(elsewhere)
    added = [{"filename": "a.py", "status": "added"}]
    monkeypatch.setattr(export, "revisions", lambda repo, number: ("B", "H"))
    monkeypatch.setattr(export, "pr_files", lambda repo, number: added)
    monkeypatch.setattr(export, "gh_fetch", lambda repo: lambda ref, p: b"x")

    export.main(["o/r", "7", str(workspace)])

    assert "refused head/a.py: " in capsys.readouterr().err
    assert list(elsewhere.iterdir()) == []
