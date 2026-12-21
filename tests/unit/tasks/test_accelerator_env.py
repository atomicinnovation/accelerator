import functools
from pathlib import Path

import pytest
from invoke import Exit

from tasks.shared.dev_binary_claims import claim_or_exit
from tasks.test.helpers import accelerator_env


def test_the_overlay_hands_over_overridden_binaries_without_claiming(
    overlay_binaries_stubbed: dict[str, str],
) -> None:
    claims: list[str] = []

    def claim(binary: str) -> Path:
        claims.append(binary)
        return Path("/claimed") / binary

    overlay = accelerator_env(corpus_bin=True, claim=claim)

    assert overlay.items() >= overlay_binaries_stubbed.items()
    assert claims == []


@pytest.fixture
def no_overrides(monkeypatch):
    monkeypatch.delenv("ACCELERATOR_BIN", raising=False)
    monkeypatch.delenv("ACCELERATOR_CORPUS_BIN", raising=False)


def _built_into(target_dir: Path, binary: str) -> Path:
    built = target_dir / "debug" / binary
    built.parent.mkdir(parents=True, exist_ok=True)
    built.write_bytes(binary.encode())
    built.chmod(0o755)
    return built


def _claiming_from(target_dir: Path):
    return functools.partial(claim_or_exit, target_dir=target_dir, timeout=0.1)


def test_without_overrides_the_overlay_hands_over_a_claimed_launcher(
    no_overrides, tmp_path: Path
) -> None:
    target_dir = tmp_path / "target"
    built = _built_into(target_dir, "accelerator")
    _built_into(target_dir, "accelerator-corpus")

    overlay = accelerator_env(claim=_claiming_from(target_dir))

    launcher = Path(overlay["ACCELERATOR_BIN"])
    assert target_dir not in launcher.parents
    assert launcher.read_bytes() == built.read_bytes()
    assert "ACCELERATOR_CORPUS_BIN" not in overlay


def test_the_corpus_binary_is_claimed_only_when_asked_for(
    no_overrides, tmp_path: Path
) -> None:
    target_dir = tmp_path / "target"
    _built_into(target_dir, "accelerator")
    built = _built_into(target_dir, "accelerator-corpus")

    overlay = accelerator_env(corpus_bin=True, claim=_claiming_from(target_dir))

    corpus = Path(overlay["ACCELERATOR_CORPUS_BIN"])
    assert target_dir not in corpus.parents
    assert corpus.read_bytes() == built.read_bytes()


def test_a_launcher_never_built_exits_naming_cargos_output_path(
    no_overrides, tmp_path: Path
) -> None:
    target_dir = tmp_path / "target"

    with pytest.raises(Exit) as exited:
        accelerator_env(claim=_claiming_from(target_dir))

    assert exited.value.message == (
        f"not built: {target_dir / 'debug' / 'accelerator'}"
    )
