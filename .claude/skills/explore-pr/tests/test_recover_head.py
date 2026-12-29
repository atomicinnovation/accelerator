import json

import pytest

HEAD = "h1"
COMPARISON = {
    "base": "BASE",
    "files": [{"filename": "src/a.rs", "status": "modified"}],
    "commits": [
        {
            "sha": "c1",
            "parents": ["p0"],
            "subject": "Add two",
            "message": "Add two",
            "author": "a",
            "date": "2026-01-01T00:00:00Z",
        }
    ],
}
BODIES = {
    ("BASE", "src/a.rs"): b"one\n",
    (HEAD, "src/a.rs"): b"one\ntwo\n",
    ("c1", "src/a.rs"): b"one\ntwo\n",
}
FILES_OF = {"c1": [{"filename": "src/a.rs", "status": "modified"}]}


def recovering(tmp_path, script):
    recover = script("recover_head")
    asked = []

    def compare(head):
        asked.append(head)
        return COMPARISON

    def recovered(head=HEAD):
        return recover.recover(
            tmp_path,
            head,
            compare,
            lambda ref, path: BODIES.get((ref, path)),
            lambda sha: FILES_OF.get(sha, []),
        )

    return recovered, asked


def test_the_diff_at_an_earlier_head_is_kept_as_a_build_would_have_kept_it(
    tmp_path, script
):
    recovered, _ = recovering(tmp_path, script)

    recovered()

    kept = json.loads((tmp_path / "data/heads/h1.json").read_text())
    assert kept["src/a.rs"]["add"] == 1
    assert kept["src/a.rs"]["hunks"][0]["l"][-1] == "+two"


def test_the_commits_at_an_earlier_head_are_kept_by_their_patches(
    tmp_path, script
):
    recovered, _ = recovering(tmp_path, script)

    recovered()

    patches = json.loads((tmp_path / "data/heads/commits/h1.json").read_text())
    assert list(patches) == ["c1"]


def test_a_head_already_kept_is_left_alone(tmp_path, script):
    recovered, asked = recovering(tmp_path, script)
    recovered()

    again = recovered()

    assert again is False
    assert asked == [HEAD]


def test_recovering_leaves_the_workspace_trees_as_they_were(tmp_path, script):
    recovered, _ = recovering(tmp_path, script)

    recovered()

    assert sorted(p.name for p in tmp_path.iterdir()) == ["data"]
    assert sorted(p.name for p in (tmp_path / "data").iterdir()) == ["heads"]


def test_a_head_that_is_not_a_commit_name_is_refused(tmp_path, script):
    recovered, asked = recovering(tmp_path, script)
    (tmp_path / "data/heads/commits").mkdir(parents=True)

    with pytest.raises(ValueError, match="not a commit name"):
        recovered("commits/../../escaped")

    assert asked == []
    assert not (tmp_path / "data/escaped.json").exists()


def test_main_reports_a_refused_head_and_still_recovers_the_next(
    tmp_path, script, monkeypatch, capsys
):
    recover = script("recover_head")
    (tmp_path / "explore.json").write_text(json.dumps({"pr": {"number": 7}}))
    monkeypatch.setattr(recover, "base_branch_of", lambda repo, number: "main")
    monkeypatch.setattr(
        recover, "gh_compare", lambda repo, base: lambda head: COMPARISON
    )
    monkeypatch.setattr(
        recover.export_trees,
        "gh_fetch",
        lambda repo: lambda ref, path: BODIES.get((ref, path)),
    )
    monkeypatch.setattr(
        recover.export_commits,
        "gh_files_of",
        lambda repo: lambda sha: FILES_OF.get(sha, []),
    )

    recover.main(["o/r", str(tmp_path), "../escaped", HEAD])

    output = capsys.readouterr()
    assert "refused: " in output.err
    assert "../escaped" in output.err
    assert output.out == f"{HEAD}: recovered\n"
    assert (tmp_path / "data/heads/h1.json").exists()
