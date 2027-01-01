import json
from pathlib import Path

import pytest

from tasks.shared.npm_licences import (
    UnattributableClosureError,
    production_attributions,
)

ACCEPTED = frozenset({"MIT", "ISC", "Apache-2.0 WITH LLVM-exception"})


class NpmProject:
    def __init__(self, root: Path):
        self.root = root
        self._write(root, {"name": "app", "private": True})

    def depends_on(self, **manifest_fields) -> None:
        self._write(
            self.root, {"name": "app", "private": True, **manifest_fields}
        )

    def install(
        self,
        folder: str,
        installed_version: str = "1.0.0",
        /,
        *,
        inside: str = "",
        files: dict[str, str] | None = None,
        **manifest_fields,
    ) -> Path:
        directory = self.root / inside / "node_modules" / folder
        manifest = {
            "name": folder,
            "version": installed_version,
            "license": "MIT",
            **manifest_fields,
        }
        self._write(
            directory,
            {key: value for key, value in manifest.items() if value is not ...},
        )
        licence_files = (
            {"LICENSE": f"{folder} text"} if files is None else files
        )
        for filename, text in licence_files.items():
            (directory / filename).write_bytes(text.encode("utf-8"))
        return directory

    def attributions(self):
        return production_attributions(self.root, ACCEPTED)

    def attribution(self):
        [attribution] = self.attributions()
        return attribution

    def package_ids(self) -> list[str]:
        return [f"{a.name}@{a.version}" for a in self.attributions()]

    @staticmethod
    def _write(directory: Path, manifest: dict) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "package.json").write_text(json.dumps(manifest))


@pytest.fixture
def project(tmp_path) -> NpmProject:
    return NpmProject(tmp_path)


@pytest.fixture
def lone_package(project):
    """Installs the project's one dependency, described by the arguments."""

    def install(**description) -> NpmProject:
        project.depends_on(dependencies={"pkg": "^1"})
        project.install("pkg", **description)
        return project

    return install


class TestProductionClosure:
    def test_follows_dependencies_of_dependencies(self, project):
        project.depends_on(dependencies={"a": "^1"})
        project.install("a", dependencies={"b": "^1"})
        project.install("b")
        assert project.package_ids() == ["a@1.0.0", "b@1.0.0"]

    def test_leaves_out_what_only_development_needs(self, project):
        project.depends_on(
            dependencies={"a": "^1"}, devDependencies={"tool": "^1"}
        )
        project.install("a", devDependencies={"a-tool": "^1"})
        project.install("tool", license="GPL-3.0")
        project.install("a-tool", license="GPL-3.0")
        assert project.package_ids() == ["a@1.0.0"]

    def test_keeps_what_development_and_production_both_need(self, project):
        project.depends_on(
            dependencies={"a": "^1"}, devDependencies={"shared": "^1"}
        )
        project.install("a", dependencies={"shared": "^1"})
        project.install("shared")
        assert project.package_ids() == ["a@1.0.0", "shared@1.0.0"]

    def test_leaves_out_an_extraneous_package(self, project):
        project.depends_on(dependencies={"a": "^1"})
        project.install("a")
        project.install("stray")
        assert project.package_ids() == ["a@1.0.0"]

    def test_follows_installed_peer_and_optional_dependencies(self, project):
        project.depends_on(dependencies={"a": "^1"})
        project.install(
            "a",
            peerDependencies={"peer": "^1", "maybe-peer": "^1"},
            peerDependenciesMeta={"maybe-peer": {"optional": True}},
            optionalDependencies={"extra": "^1"},
        )
        for name in ("peer", "maybe-peer", "extra"):
            project.install(name)
        assert project.package_ids() == [
            "a@1.0.0",
            "extra@1.0.0",
            "maybe-peer@1.0.0",
            "peer@1.0.0",
        ]

    def test_an_absent_optional_dependency_is_no_failure(self, project):
        project.depends_on(dependencies={"a": "^1"})
        project.install(
            "a",
            dependencies={"extra": "^1"},
            optionalDependencies={"extra": "^1"},
            peerDependencies={"maybe-peer": "^1"},
            peerDependenciesMeta={"maybe-peer": {"optional": True}},
        )
        assert project.package_ids() == ["a@1.0.0"]

    @pytest.mark.parametrize("kind", ["dependencies", "peerDependencies"])
    def test_an_absent_required_dependency_fails(self, project, kind):
        project.depends_on(dependencies={"a": "^1"})
        project.install("a", **{kind: {"gone": "^1"}})
        with pytest.raises(
            UnattributableClosureError,
            match=r"gone: needed by a@1\.0\.0 but not installed",
        ):
            project.attributions()

    def test_survives_a_dependency_cycle(self, project):
        project.depends_on(dependencies={"a": "^1"})
        project.install("a", dependencies={"b": "^1"})
        project.install("b", dependencies={"a": "^1"})
        assert project.package_ids() == ["a@1.0.0", "b@1.0.0"]

    def test_scoped_packages_resolve_and_keep_their_scope(self, project):
        project.depends_on(dependencies={"@scope/a": "^1"})
        project.install("@scope/a", dependencies={"@scope/b": "^1"})
        project.install("@scope/b", inside="node_modules/@scope/a")
        assert project.package_ids() == ["@scope/a@1.0.0", "@scope/b@1.0.0"]

    def test_two_versions_of_one_package_both_appear(self, project):
        project.depends_on(dependencies={"a": "^1", "dup": "^2"})
        project.install("dup", "2.0.0")
        project.install("a", dependencies={"dup": "^1"})
        project.install("dup", "1.0.0", inside="node_modules/a")
        assert project.package_ids() == ["a@1.0.0", "dup@1.0.0", "dup@2.0.0"]

    def test_copies_of_one_version_appear_once(self, project):
        project.depends_on(dependencies={"a": "^1", "b": "^1"})
        for parent in ("a", "b"):
            project.install(parent, dependencies={"dup": "^1"})
            project.install("dup", inside=f"node_modules/{parent}")
        assert project.package_ids() == ["a@1.0.0", "b@1.0.0", "dup@1.0.0"]

    def test_each_copy_contributes_its_own_dependencies(self, project):
        project.depends_on(dependencies={"a": "^1", "dup": "^1", "leaf": "^2"})
        project.install("leaf", "2.0.0")
        project.install("dup", dependencies={"leaf": "*"})
        project.install("a", dependencies={"dup": "^1", "leaf": "^1"})
        project.install(
            "dup", inside="node_modules/a", dependencies={"leaf": "*"}
        )
        project.install("leaf", "1.0.0", inside="node_modules/a")
        assert project.package_ids() == [
            "a@1.0.0",
            "dup@1.0.0",
            "leaf@1.0.0",
            "leaf@2.0.0",
        ]

    def test_is_ordered_by_name_and_version_joined(self, project):
        project.depends_on(dependencies={"a": "^1", "a-b": "^1"})
        project.install("a")
        project.install("a-b")
        assert project.package_ids() == ["a-b@1.0.0", "a@1.0.0"]

    def test_an_aliased_package_appears_under_its_own_name(self, project):
        project.depends_on(dependencies={"alias": "npm:real@^1"})
        project.install("alias", name="real")
        assert project.package_ids() == ["real@1.0.0"]

    def test_our_own_linked_private_package_is_left_out_but_still_followed(
        self, project
    ):
        project.depends_on(dependencies={"ours": "file:ours"})
        installed = project.install(
            "ours",
            private=True,
            license="UNLICENSED",
            files={},
            dependencies={"theirs": "^1"},
        )
        source = installed.rename(project.root / "ours")
        installed.symlink_to(source)
        project.install("theirs")
        assert project.package_ids() == ["theirs@1.0.0"]

    def test_a_private_package_of_a_third_party_is_attributed(
        self, lone_package
    ):
        assert lone_package(private=True).package_ids() == ["pkg@1.0.0"]

    @pytest.mark.parametrize(
        "field", ["bundleDependencies", "bundledDependencies"]
    )
    def test_a_package_that_is_only_bundled_is_followed(self, project, field):
        project.depends_on(dependencies={"a": "^1"})
        project.install("a", **{field: ["b"]})
        project.install("b", inside="node_modules/a")
        assert project.package_ids() == ["a@1.0.0", "b@1.0.0"]

    def test_bundling_every_dependency_adds_none(self, project):
        project.depends_on(dependencies={"a": "^1"})
        project.install("a", bundleDependencies=True)
        assert project.package_ids() == ["a@1.0.0"]

    @pytest.mark.parametrize("name", ["../../outside", "/outside", "a/b", ".."])
    def test_a_dependency_name_that_is_a_path_fails(self, project, name):
        project.depends_on(dependencies={name: "^1"})
        with pytest.raises(
            UnattributableClosureError, match="is no package name"
        ):
            project.attributions()

    @pytest.mark.parametrize(
        "manifest",
        [
            b"{",
            b"[]",
            b"\xff",
            b'{"dependencies": null}',
            b'{"dependencies": ["a"]}',
            b'{"bundleDependencies": [1, "b"]}',
        ],
    )
    def test_a_malformed_manifest_names_its_package(
        self, lone_package, manifest
    ):
        project = lone_package()
        directory = project.root / "node_modules" / "pkg"
        (directory / "package.json").write_bytes(manifest)
        with pytest.raises(
            UnattributableClosureError, match=r"node_modules/pkg: .*malformed"
        ):
            project.attributions()

    def test_a_malformed_project_manifest_fails(self, project):
        (project.root / "package.json").write_text("{")
        with pytest.raises(UnattributableClosureError, match="malformed"):
            project.attributions()


class TestLicence:
    @pytest.mark.parametrize(
        "expression",
        [
            "MIT",
            "(MIT OR GPL-3.0)",
            "GPL-3.0 OR MIT",
            "MIT AND ISC",
            "MIT AND (GPL-3.0 OR ISC)",
            "GPL-3.0 AND BSD-2-Clause OR MIT",
            "Apache-2.0 WITH LLVM-exception",
        ],
    )
    def test_an_accepted_expression_is_reported_as_declared(
        self, lone_package, expression
    ):
        project = lone_package(license=expression)
        assert project.attribution().licence == expression

    @pytest.mark.parametrize(
        "expression",
        [
            "GPL-3.0",
            "GPL-3.0 OR AGPL-3.0",
            "MIT AND GPL-3.0",
            "GPL-3.0 AND (MIT OR ISC)",
            "Apache-2.0",
            "MIT WITH LLVM-exception",
            "UNLICENSED",
            "mit",
        ],
    )
    def test_a_licence_that_is_not_accepted_fails(
        self, lone_package, expression
    ):
        project = lone_package(license=expression)
        with pytest.raises(
            UnattributableClosureError, match=r"pkg@1\.0\.0: .*not accepted"
        ):
            project.attributions()

    @pytest.mark.parametrize(
        "odd",
        [
            "SEE LICENSE IN LICENSE.md",
            "MIT License",
            "MIT OR",
            "(MIT",
            "MIT)",
            "OR MIT",
            "MIT WITH (ISC)",
            "()",
        ],
    )
    def test_text_that_is_no_spdx_expression_fails(self, lone_package, odd):
        project = lone_package(license=odd)
        with pytest.raises(
            UnattributableClosureError, match="not an SPDX expression"
        ):
            project.attributions()

    @pytest.mark.parametrize(
        "odd", [..., None, "", "  ", 7, {}, [], {"url": "https://ex.test"}]
    )
    def test_a_missing_or_malformed_licence_field_fails(
        self, lone_package, odd
    ):
        project = lone_package(license=odd)
        with pytest.raises(
            UnattributableClosureError, match="declares no licence"
        ):
            project.attributions()

    def test_the_old_object_form_is_read(self, lone_package):
        project = lone_package(license={"type": "ISC", "url": "u"})
        assert project.attribution().licence == "ISC"

    def test_the_old_list_form_is_read_whole(self, lone_package):
        project = lone_package(
            license=..., licenses=[{"type": "MIT"}, {"type": "ISC"}]
        )
        assert project.attribution().licence == "MIT, ISC"

    def test_one_unaccepted_licence_in_the_old_list_form_fails(
        self, lone_package
    ):
        project = lone_package(
            license=..., licenses=[{"type": "MIT"}, {"type": "GPL-3.0"}]
        )
        with pytest.raises(UnattributableClosureError, match=r"GPL-3\.0"):
            project.attributions()


class TestLicenceText:
    @pytest.mark.parametrize(
        "filename",
        [
            "LICENSE",
            "license.md",
            "Licence.txt",
            "LICENSE-MIT",
            "LICENSE-APACHE-2.0.txt",
            "LICENSE.MIT",
            "MIT-LICENSE.txt",
            "UNLICENSE",
            "COPYING",
            "THIRD-PARTY-LICENSES.txt",
            "LICENSE_APACHE",
            "THIRD_PARTY_LICENSES",
        ],
    )
    def test_is_read_from_the_package_folder(self, lone_package, filename):
        project = lone_package(files={filename: "\n the text \n\n"})
        assert project.attribution().text == "the text"

    def test_carries_every_licence_file_then_the_notices(self, lone_package):
        project = lone_package(
            files={
                "NOTICE": "notice",
                "LICENSE-MIT": "mit",
                "LICENSE-APACHE": "apache",
                "LICENSE": "choice",
            }
        )
        assert project.attribution().text == "choice\n\napache\n\nmit\n\nnotice"

    @pytest.mark.parametrize(
        "filename",
        [
            "NOTICE",
            "COPYRIGHT",
            "THIRD-PARTY-NOTICES.txt",
            "THIRD_PARTY_NOTICES.txt",
        ],
    )
    def test_carries_a_notice_file(self, lone_package, filename):
        project = lone_package(files={"LICENSE": "mit", filename: "notice"})
        assert project.attribution().text == "mit\n\nnotice"

    @pytest.mark.parametrize(
        "files",
        [
            {},
            {"README.md": "MIT"},
            {"LICENSE": " \n"},
            {"license.js": "code", "license.d.ts": "", "LICENSE.json": "{}"},
            {"NOTICE": "a notice is no licence"},
        ],
    )
    def test_a_package_without_any_fails(self, lone_package, files):
        project = lone_package(files=files)
        with pytest.raises(
            UnattributableClosureError, match="ships no licence text"
        ):
            project.attributions()

    def test_carries_the_files_of_a_licence_folder(self, lone_package):
        project = lone_package()
        folder = project.root / "node_modules" / "pkg" / "LICENSES"
        folder.mkdir()
        (folder / "BSD.txt").write_text("bsd")
        assert project.attribution().text == "pkg text\n\nbsd"

    @pytest.mark.parametrize(
        "filename", ["MIT", "BSD-3.0", "mit.md", "nested/MIT.txt"]
    )
    def test_may_live_only_in_a_licence_folder(self, lone_package, filename):
        project = lone_package(files={})
        file = project.root / "node_modules" / "pkg" / "license" / filename
        file.parent.mkdir(parents=True)
        file.write_text("the text")
        assert project.attribution().text == "the text"

    @pytest.mark.parametrize("filename", ["style.css", "index.tsx", "logo.png"])
    def test_other_files_of_a_licence_folder_are_no_text(
        self, lone_package, filename
    ):
        project = lone_package(files={})
        folder = project.root / "node_modules" / "pkg" / "license"
        folder.mkdir()
        (folder / filename).write_bytes(b"\xff")
        with pytest.raises(
            UnattributableClosureError, match="ships no licence text"
        ):
            project.attributions()

    def test_a_dangling_link_is_no_text(self, lone_package):
        project = lone_package(files={})
        link = project.root / "node_modules" / "pkg" / "LICENSE.md"
        link.symlink_to("gone.md")
        with pytest.raises(
            UnattributableClosureError, match="ships no licence text"
        ):
            project.attributions()

    def test_that_is_not_utf_8_fails(self, lone_package):
        project = lone_package()
        licence = project.root / "node_modules" / "pkg" / "LICENSE"
        licence.write_bytes("Copyright © José".encode("latin-1"))
        with pytest.raises(
            UnattributableClosureError, match=r"pkg@1\.0\.0: .*not UTF-8"
        ):
            project.attributions()


class TestCopyright:
    def test_is_the_paragraph_that_starts_with_it(self, lone_package):
        project = lone_package(
            files={
                "LICENSE": "MIT License\r\n\r\n"
                "Copyright (c) A\r\nCopyright (c) B\r\n\r\nBody"
            }
        )
        assert project.attribution().copyright_line == (
            "Copyright (c) A. Copyright (c) B"
        )

    def test_names_every_distinct_statement(self, lone_package):
        project = lone_package(
            files={
                "LICENSE-A": "Copyright A\n\nBody\n\nCopyright B",
                "LICENSE-B": "Copyright A\n\nBody",
            }
        )
        assert project.attribution().copyright_line == (
            "Copyright A; Copyright B"
        )

    def test_licence_prose_is_no_statement(self, lone_package):
        project = lone_package(
            files={
                "LICENSE": "Copyright notice follows\n\n"
                "Copyright and related rights are waived\n\n"
                "The copyright holder"
            }
        )
        assert project.attribution().copyright_line is None


class TestRepository:
    @pytest.mark.parametrize(
        ("declared", "expected"),
        [
            (..., None),
            ("owner/repo", "https://github.com/owner/repo"),
            ("github:owner/repo", "https://github.com/owner/repo"),
            ("gitlab:owner/repo", "https://gitlab.com/owner/repo"),
            ("https://ex.test/repo.git", "https://ex.test/repo"),
            (
                "https://github.com/owner/repo/tree/main/packages/pkg",
                "https://github.com/owner/repo.git#main",
            ),
            (
                {"type": "git", "url": "git+https://github.com/owner/repo.git"},
                "https://github.com/owner/repo",
            ),
            (
                {"url": "git+ssh://git@github.com/owner/repo.git"},
                "https://github.com/owner/repo",
            ),
            (
                {"url": "git://github.com/owner/repo.git"},
                "https://github.com/owner/repo",
            ),
            (
                {"url": "git@github.com:owner/repo.git"},
                "https://github.com/owner/repo",
            ),
            ({"type": "git"}, None),
        ],
    )
    def test_is_a_browsable_address(self, lone_package, declared, expected):
        project = lone_package(repository=declared)
        assert project.attribution().repository == expected


def test_every_failing_package_is_named_at_once(project):
    project.depends_on(dependencies={"a": "^1", "b": "^1"})
    project.install("a", license="GPL-3.0")
    project.install("b", files={})
    with pytest.raises(UnattributableClosureError) as failure:
        project.attributions()
    assert "a@1.0.0" in str(failure.value)
    assert "b@1.0.0" in str(failure.value)


@pytest.mark.parametrize("field", ["name", "version"])
def test_a_package_without_an_identity_fails(lone_package, field):
    project = lone_package(**{field: ...})
    with pytest.raises(
        UnattributableClosureError, match=f"node_modules/pkg: has no {field}"
    ):
        project.attributions()
