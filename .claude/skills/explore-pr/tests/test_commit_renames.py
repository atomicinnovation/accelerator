import json


def commit(sha, *rows, path="a.rs", at=1, merge=False):
    hunks = [{"o": at, "n": at, "l": list(rows)}]
    file = {
        "path": path,
        "headPath": path,
        "status": "modified",
        "hunks": hunks,
    }
    files = [] if merge else [file | {"fate": []}]
    return {"sha": sha, "subject": sha, "merge": merge, "files": files}


def build_at(root, script, head, *commits):
    (root / "content").mkdir(parents=True, exist_ok=True)
    (root / "data").mkdir(exist_ok=True)
    (root / "data/diff.json").write_text(json.dumps({}))
    (root / "data/commits.json").write_text(json.dumps({"commits": commits}))
    (root / "explore.json").write_text(
        json.dumps({"pr": {"number": 1, "head": head}})
    )
    build = script("build")
    build.main([str(root)])
    return build.assemble(root)[0]


def test_a_build_remembers_each_commits_patch_at_its_head(tmp_path, script):
    build_at(tmp_path, script, "head-one", commit("c1", "+x"))

    kept = json.loads(
        (tmp_path / "data/heads/commits/head-one.json").read_text()
    )

    assert list(kept) == ["c1"]


def test_a_commit_rewritten_with_the_same_patch_is_renamed_to_its_new_sha(
    tmp_path, script
):
    build_at(tmp_path, script, "head-one", commit("c1-old", " a", "+x"))

    model = build_at(
        tmp_path, script, "head-two", commit("c1-new", " moved", "+x", at=9)
    )

    assert model["commitRenames"] == {"c1-old": "c1-new"}


def test_a_commit_still_in_the_pull_request_is_not_renamed(tmp_path, script):
    build_at(tmp_path, script, "head-one", commit("c1", "+x"))

    model = build_at(tmp_path, script, "head-two", commit("c1", "+x"))

    assert model["commitRenames"] == {}


def test_a_commit_whose_patch_changed_is_not_renamed(tmp_path, script):
    build_at(tmp_path, script, "head-one", commit("c1-old", "+x"))

    model = build_at(tmp_path, script, "head-two", commit("c1-new", "+y"))

    assert model["commitRenames"] == {}


def test_a_patch_two_commits_now_share_names_neither(tmp_path, script):
    build_at(tmp_path, script, "head-one", commit("c1-old", "+x"))

    model = build_at(
        tmp_path,
        script,
        "head-two",
        commit("c1-new", "+x"),
        commit("c2-new", "+x"),
    )

    assert model["commitRenames"] == {}


def test_a_merge_commit_is_never_renamed(tmp_path, script):
    build_at(tmp_path, script, "head-one", commit("m-old", merge=True))

    model = build_at(tmp_path, script, "head-two", commit("m-new", merge=True))

    assert model["commitRenames"] == {}


def test_a_build_without_commits_renames_nothing(tmp_path, script):
    build_at(tmp_path, script, "head-one")

    model = build_at(tmp_path, script, "head-two")

    assert model["commitRenames"] == {}
