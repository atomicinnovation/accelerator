import pytest

APPROVED = b"""\
diff --git a/src/a.py b/src/a.py
index 1111111..2222222 100644
--- a/src/a.py
+++ b/src/a.py
@@ -10,3 +10,3 @@ def before():
 kept
-old
+new
 kept too
"""
SYNC = ".accelerator/state/integrations/linear/last-sync.json"


@pytest.fixture
def fingerprint(script):
    return script("diff_fingerprint")


def differing(fingerprint, before, after, ignored=frozenset()):
    return fingerprint.differing_paths(
        fingerprint.fingerprint_of(before).parts,
        fingerprint.fingerprint_of(after).parts,
        ignored.__contains__,
    )


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (b"@@ -10,3 +10,3 @@", b"@@ -90,3 +95,3 @@"),
        (b"def before():", b"class Other:"),
        (b"1111111..2222222", b"3333333..4444444"),
    ],
    ids=["line-numbers", "heading", "object-ids"],
)
def test_what_a_rebase_alone_changes_is_no_difference(fingerprint, old, new):
    rebased = APPROVED.replace(old, new)
    assert rebased != APPROVED

    assert differing(fingerprint, APPROVED, rebased) == []


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (b"+new", b"+newer"),
        (b"-old", b"-older"),
        (b"+new", b"+new "),
        (b"+new", b"+new\r"),
        (b"+new", b"+new\x85"),
        (b" kept\n", b" keeps\n"),
        (b"2222222 100644", b"2222222 100755"),
        (b"+new\n", b"+new\n\\ No newline at end of file\n"),
        (b" kept too\n", b" kept too\n\\ No newline at end of file\n"),
    ],
    ids=[
        "added",
        "removed",
        "space",
        "line-ending",
        "not-utf-8",
        "unchanged-line",
        "mode",
        "end-of-an-added-file",
        "end-of-the-file",
    ],
)
def test_every_other_change_is_a_difference_in_its_file(fingerprint, old, new):
    changed = APPROVED.replace(old, new)
    assert changed != APPROVED

    assert differing(fingerprint, APPROVED, changed) == ["src/a.py"]


def test_a_file_that_only_one_diff_holds_differs(fingerprint):
    other = APPROVED.replace(b"src/a.py", b"src/b.py")

    assert differing(fingerprint, APPROVED, APPROVED + other) == ["src/b.py"]
    assert differing(fingerprint, APPROVED + other, APPROVED) == ["src/b.py"]


def renamed(similarity, to=b"new name"):
    return (
        b"diff --git a/old name b/%b\nsimilarity index %b%%\n"
        b"rename from old name\nrename to %b\nindex 1111111..2222222 100644\n"
        b"--- a/old name\t\n+++ b/%b\t\n@@ -1 +1 @@\n-old\n+new\n"
        % (to, similarity, to, to)
    )


def test_the_likeness_of_a_rename_is_no_difference(fingerprint):
    assert differing(fingerprint, renamed(b"97"), renamed(b"95")) == []


def test_another_name_is_a_difference(fingerprint):
    assert differing(
        fingerprint, renamed(b"97"), renamed(b"97", b"third name")
    ) == ["new name", "third name"]


def test_a_rename_is_not_the_same_change_made_in_place(fingerprint):
    in_place = (
        b"diff --git a/new name b/new name\nindex 1111111..2222222 100644\n"
        b"--- a/new name\t\n+++ b/new name\t\n@@ -1 +1 @@\n-old\n+new\n"
    )

    assert differing(fingerprint, renamed(b"97"), in_place) == ["new name"]


def test_a_line_of_content_that_looks_like_a_header_is_content(fingerprint):
    diff = (
        b"diff --git a/n.md b/n.md\nindex 1..2 100644\n--- a/n.md\n+++ b/n.md\n"
        b"@@ -1,2 +1,2 @@\n--- a/other\n+++ b/other\n diff --git a/x b/x\n"
    )

    read = fingerprint.fingerprint_of(diff)

    assert list(read.parts) == ["n.md"]
    assert read.size == (1, 1, 1)


def test_the_size_counts_files_and_changed_lines(fingerprint):
    diff = APPROVED + (
        b"diff --git a/b b/b\nindex 1..2 100644\n--- a/b\n+++ b/b\n"
        b"@@ -1 +1,3 @@\n-x\n+x\n+y\n+z\n@@ -9,2 +11,0 @@\n-x\n-y\n"
    )

    assert fingerprint.fingerprint_of(diff).size == (2, 4, 4)


@pytest.mark.parametrize(
    ("diff", "path"),
    [
        (b"diff --git a/a b/a\nold mode 100644\nnew mode 100755\n", "a"),
        (
            b"diff --git a/a b b/a b\nnew file mode 100644\n"
            b"index 0000000..e69de29\n",
            "a b",
        ),
        (
            b'diff --git "a/\\303" "b/\\303"\n'
            b"new file mode 100644\nindex 0000000..e69de29\n",
            "\\303",
        ),
        (
            b"diff --git a/a b/a\ndeleted file mode 100644\n"
            b"index e69de29..0000000\n",
            "a",
        ),
        (
            b"diff --git a/a b/a\ndeleted file mode 100644\nindex 1..0\n"
            b"--- a/a\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n",
            "a",
        ),
        (
            b'diff --git a/old "b/\\303"\nsimilarity index 100%\n'
            b'rename from old\nrename to "\\303"\n',
            "\\303",
        ),
        (b"diff --git a/\xff b/\xff\nold mode 1\nnew mode 2\n", "\\xff"),
    ],
    ids=[
        "mode-only",
        "empty-file-with-a-space",
        "quoted",
        "deleted-empty-file",
        "deleted",
        "renamed-only",
        "not-utf-8",
    ],
)
def test_the_path_is_read_from_whatever_the_file_gives(fingerprint, diff, path):
    assert list(fingerprint.fingerprint_of(diff).parts) == [path]


@pytest.mark.parametrize(
    ("diff", "cause"),
    [
        (APPROVED[:-3], "cut short"),
        (APPROVED.removesuffix(b" kept too\n"), "cut short"),
        (APPROVED.removesuffix(b" kept too\n") + APPROVED, "cut short"),
        (
            b"diff --git a/i.png b/i.png\nindex 1..2 100644\n"
            b"Binary files a/i.png and b/i.png differ\n",
            "i.png is a binary file",
        ),
        (
            b"diff --git a/i.png b/i.png\nindex 1..2 100644\n"
            b"GIT binary patch\n",
            "i.png is a binary file",
        ),
        (b"diff --git a/a b/a\nan unknown line\n", "unknown line"),
        (b'{"message": "no diff"}\n', "not a diff"),
        (b"", "the diff is empty"),
        (b"diff --git a/a b/a\nindex 1..2 100644\n", "left out"),
        (b"diff --git a/a b/a\nindex e69de29..2 100644\n", "left out"),
        (b"diff --git a/a b/a\nindex e69de29..1234560 100644\n", "left out"),
        (
            b"diff --git a/a b/a\nnew file mode 100644\nindex 0000000..2\n",
            "left out",
        ),
        (b"diff --git a/a b/a\n", "left out"),
        (
            b"diff --git a/a b/b\nsimilarity index 97%\nrename from a\n"
            b"rename to b\n",
            "left out",
        ),
        (APPROVED + APPROVED, "holds src/a.py twice"),
    ],
    ids=[
        "cut-within-a-line",
        "cut-within-a-hunk",
        "cut-before-the-next-file",
        "binary",
        "binary-patch",
        "unknown-header",
        "no-diff",
        "empty",
        "changed-file-without-content",
        "filled-file-without-content",
        "filled-file-whose-id-ends-in-zero",
        "new-file-without-content",
        "name-alone",
        "changed-rename-without-content",
        "one-path-twice",
    ],
)
def test_a_diff_that_cannot_be_compared_is_refused(fingerprint, diff, cause):
    with pytest.raises(fingerprint.IncomparableError, match=cause):
        fingerprint.fingerprint_of(diff)


def sync_record(header, line=b"+1"):
    path = SYNC.encode()
    return b"diff --git a/%b b/%b\n%b@@ -0,0 +1 @@\n%b\n" % (
        path,
        path,
        header,
        line,
    )


CHANGED = sync_record(b"index 1..2 100644\n")
ADDED = sync_record(b"new file mode 100644\nindex 0..1\n", b"+2")


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (APPROVED + CHANGED, APPROVED + ADDED),
        (APPROVED + CHANGED, APPROVED),
        (APPROVED, APPROVED + ADDED),
    ],
    ids=["both", "only-the-approved-one", "only-the-new-one"],
)
def test_the_content_of_the_sync_record_can_be_left_out(
    fingerprint, before, after
):
    assert differing(fingerprint, before, after, {SYNC}) == []
    assert differing(fingerprint, before, after) == [SYNC]


@pytest.mark.parametrize(
    "header",
    [
        b"deleted file mode 100644\nindex 1..0\n",
        b"old mode 100644\nnew mode 100755\nindex 1..2\n",
        b"index 1..2 100755\n",
        b"rename from x\nrename to %b\nindex 1..2 100644\n" % SYNC.encode(),
        b"new file mode 120000\nindex 0..1\n",
    ],
    ids=["deleted", "mode", "executable", "renamed", "link"],
)
@pytest.mark.parametrize(
    "approved",
    [APPROVED, APPROVED + CHANGED],
    ids=["was-not-changed", "was-changed"],
)
def test_any_other_change_of_the_sync_record_counts(
    fingerprint, header, approved
):
    after = APPROVED + sync_record(header)

    assert differing(fingerprint, approved, after, {SYNC}) == [SYNC]


def test_the_sync_record_moved_elsewhere_counts(fingerprint):
    moved = APPROVED + (
        b"diff --git a/%b b/x\nsimilarity index 100%%\nrename from %b\n"
        b"rename to x\n" % (SYNC.encode(), SYNC.encode())
    )

    assert differing(fingerprint, APPROVED, moved, {SYNC}) == ["x"]


def test_a_digest_tells_whether_the_parts_are_the_same(fingerprint):
    parts = fingerprint.fingerprint_of(APPROVED).parts
    changed = fingerprint.fingerprint_of(APPROVED.replace(b"new", b"n")).parts
    other = {"b": parts["src/a.py"]}

    assert fingerprint.digest_of(parts | other) == fingerprint.digest_of(
        other | parts
    )
    assert fingerprint.digest_of(parts) != fingerprint.digest_of(changed)
