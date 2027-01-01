import json
import re
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from invoke import Context, Exit

import tasks.notices as tn
from tasks.notices import (
    _RULE,
    _fold,
    _render_frontend,
    _render_rust,
    _run_cargo_about,
    check,
    frontend_attributions,
)
from tasks.shared.npm_licences import Attribution
from tasks.shared.paths import ATTRIBUTION_ARTEFACT


def _about_json(*crates):
    """A cargo-about JSON payload from (name, version, id, text, repo)."""
    licences: dict[str, dict] = {}
    for name, version, licence_id, text, repository in crates:
        entry = licences.setdefault(
            licence_id, {"id": licence_id, "text": text, "used_by": []}
        )
        entry["used_by"].append(
            {
                "crate": {
                    "name": name,
                    "version": version,
                    "repository": repository,
                }
            }
        )
    return json.dumps({"licenses": list(licences.values())})


def _frontend_package(name, version="1.0.0", **fields):
    return Attribution(
        **{
            "name": name,
            "version": version,
            "licence": "MIT",
            "repository": "https://example.test/x",
            "copyright_line": None,
            "text": "body",
            **fields,
        }
    )


class TestRenderFrontend:
    def test_renders_each_package_in_the_order_given(self):
        out = _render_frontend(
            [
                _frontend_package(
                    "alpha",
                    licence="ISC",
                    copyright_line="Copyright (c) 2019 Alpha",
                ),
                _frontend_package(
                    "zeta", text='Line one\nLine "two" with quotes'
                ),
            ]
        )
        assert out.index("alpha 1.0.0") < out.index("zeta 1.0.0")
        assert 'Line one\nLine "two" with quotes' in out
        assert "License: ISC" in out
        assert "Copyright: Copyright (c) 2019 Alpha" in out

    def test_missing_copyright_omits_the_line_not_the_block(self):
        out = _render_frontend([_frontend_package("no-copyright")])
        assert "no-copyright 1.0.0" in out
        assert "Copyright:" not in out

    def test_missing_repository_falls_back_to_the_npm_page(self):
        out = _render_frontend([_frontend_package("@s/pkg", repository=None)])
        assert "Source: https://www.npmjs.com/package/@s/pkg" in out

    def test_an_empty_closure_renders_nothing(self):
        assert _render_frontend([]) == ""

    def test_mpl_frontend_package_emits_the_corresponding_source(self):
        out = _render_frontend(
            [_frontend_package("copyleft", "1.2.3", licence="MPL-2.0")]
        )
        assert "MPL-2.0 corresponding source (§3.2):" in out
        assert "https://example.test/x" in out
        assert "https://registry.npmjs.org/copyleft/-/copyleft-1.2.3.tgz" in out


class TestRenderRust:
    def test_inverts_licences_into_sorted_per_crate_blocks(self):
        raw = _about_json(
            ("zebra", "1.0.0", "MIT", "MIT body", "https://ex.test/zebra"),
            ("apple", "2.0.0", "ISC", "ISC body", "https://ex.test/apple"),
        )
        out = _render_rust(raw)
        assert out.index("apple 2.0.0") < out.index("zebra 1.0.0")
        assert "License: MIT" in out
        assert "Source: https://ex.test/apple" in out

    def test_block_shape_matches_the_frontend_renderer(self):
        rust = _render_rust(
            _about_json(
                ("crate-x", "1.0.0", "MIT", "body", "https://ex.test/x")
            )
        )
        frontend = _render_frontend(
            [_frontend_package("pkg-x", repository="https://ex.test/x")]
        )
        for section in (rust, frontend):
            assert _RULE in section
            assert "License: MIT" in section
            assert "Source: https://ex.test/x" in section

    def test_mpl_crate_carries_the_section_three_two_source(self):
        out = _render_rust(
            _about_json(
                ("uluru", "3.1.0", "MPL-2.0", "MPL body", "https://ex.test/u")
            )
        )
        assert "MPL-2.0 corresponding source (§3.2):" in out
        assert "https://ex.test/u" in out
        assert "https://crates.io/api/v1/crates/uluru/3.1.0/download" in out

    def test_non_mpl_crate_has_no_corresponding_source(self):
        out = _render_rust(
            _about_json(
                ("plain", "1.0.0", "MIT", "MIT body", "https://ex.test/p")
            )
        )
        assert "corresponding source" not in out

    def test_missing_repository_falls_back_to_crates_io(self):
        out = _render_rust(_about_json(("norepo", "1.0.0", "MIT", "b", None)))
        assert "Source: https://crates.io/crates/norepo" in out


class TestFold:
    def test_header_prefixes_and_both_sections_present(self):
        out = _fold("RUST-BODY", "FRONTEND-BODY")
        assert out.startswith("Accelerator Third-Party Notices")
        assert out.index("Rust components") < out.index("RUST-BODY")
        assert out.index("Frontend components") < out.index("FRONTEND-BODY")
        assert out.index("RUST-BODY") < out.index("FRONTEND-BODY")

    def test_normalises_crlf_and_trailing_newlines_to_lf(self):
        out = _fold("has\r\ncrlf\r\n\r\n", "trailing\n\n\n")
        assert "\r" not in out
        assert out.endswith("\n")
        assert not out.endswith("\n\n")


class TestGeneratorFailures:
    def _ctx(self, exited):
        ctx = MagicMock(spec=Context)
        ctx.run.return_value = MagicMock(exited=exited, stdout="{}")
        return ctx

    def test_cargo_about_failure_names_the_generator(self):
        with pytest.raises(Exit, match="cargo-about"):
            _run_cargo_about(self._ctx(1))

    def test_cargo_about_without_json_object_raises(self):
        with pytest.raises(Exit, match="no JSON object"):
            _run_cargo_about(self._ctx(0))

    def test_an_unattributable_frontend_package_is_named(self, tmp_path):
        package = tmp_path / "node_modules" / "copyleft"
        package.mkdir(parents=True)
        (tmp_path / "package.json").write_text(
            json.dumps({"dependencies": {"copyleft": "^1"}})
        )
        (package / "package.json").write_text(
            json.dumps(
                {"name": "copyleft", "version": "1.0.0", "license": "GPL-3.0"}
            )
        )
        with pytest.raises(Exit, match=r"copyleft@1\.0\.0: .*not accepted"):
            frontend_attributions(tmp_path)


_STRADDLING_TEXT = "a" * 989 + "—"
_STRADDLING_PAYLOAD = json.dumps({"text": _STRADDLING_TEXT}, ensure_ascii=False)


class _StandInGenerator(Context):
    """Runs a stand-in for a generator, emitting `payload` as UTF-8 to the file
    its command names after `--output-file`, or to stdout."""

    def __init__(self, source: Path):
        super().__init__()
        self._source = source

    def run(self, command, **kwargs):
        target = re.search(r"--output-file (\S+)", command)
        sink = f" > {target.group(1)}" if target else ""
        return super().run(
            f"cat {self._source}{sink}", **kwargs, in_stream=False
        )


class TestGeneratorOutput:
    """The generator's JSON reaches the render whole, a multi-byte character
    straddling a 1000-byte read included, under an ASCII locale too."""

    @pytest.fixture(autouse=True)
    def _ascii_locale(self, monkeypatch):
        monkeypatch.setattr(
            "invoke.runners.Runner.default_encoding", lambda _self: "ascii"
        )

    @pytest.fixture
    def generator(self, tmp_path):
        source = tmp_path / "payload.json"
        source.write_bytes(_STRADDLING_PAYLOAD.encode("utf-8"))
        assert _STRADDLING_PAYLOAD.encode("utf-8").index("—".encode()) < 1000
        assert (
            _STRADDLING_PAYLOAD.encode("utf-8").index("—".encode()) + 3 > 1000
        )
        return _StandInGenerator(source)

    def test_cargo_about_output_is_read_whole(self, generator):
        assert json.loads(_run_cargo_about(generator))["text"] == (
            _STRADDLING_TEXT
        )


class TestCheck:
    def _patch_artefact(self, monkeypatch, tmp_path, content=None):
        path = tmp_path / "notices.txt"
        if content is not None:
            path.write_text(content, encoding="utf-8")
        monkeypatch.setattr(tn, "ATTRIBUTION_ARTEFACT", path)
        return path

    def test_passes_when_the_render_matches(self, monkeypatch, tmp_path):
        self._patch_artefact(monkeypatch, tmp_path, content="RENDER")
        monkeypatch.setattr(tn, "_render", lambda _ctx: "RENDER")
        check(MagicMock(spec=Context))  # must not raise

    def test_drift_raises_naming_update(self, monkeypatch, tmp_path):
        self._patch_artefact(monkeypatch, tmp_path, content="OLD")
        monkeypatch.setattr(tn, "_render", lambda _ctx: "NEW")
        with pytest.raises(Exit, match="notices:update"):
            check(MagicMock(spec=Context))

    def test_missing_file_raises_naming_update(self, monkeypatch, tmp_path):
        self._patch_artefact(monkeypatch, tmp_path, content=None)
        monkeypatch.setattr(tn, "_render", lambda _ctx: "ANYTHING")
        with pytest.raises(Exit, match="notices:update"):
            check(MagicMock(spec=Context))


class TestCommittedArtefact:
    def _blocks(self):
        return ATTRIBUTION_ARTEFACT.read_text(encoding="utf-8")

    def test_every_mpl_block_carries_a_corresponding_source(self):
        text = self._blocks()
        mpl_licence_lines = sum(
            1
            for line in text.splitlines()
            if line.startswith("License: ") and "MPL-2.0" in line
        )
        section_three_two = text.count("MPL-2.0 corresponding source (§3.2):")
        assert mpl_licence_lines >= 1
        assert section_three_two == mpl_licence_lines

    def test_uluru_resolves_to_an_obtainable_crates_io_source(self):
        text = self._blocks()
        assert "uluru" in text
        assert (
            "https://crates.io/api/v1/crates/uluru/" in text
            and "/download" in text
        )
