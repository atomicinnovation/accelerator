import hashlib
import select
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from invoke import Exit

from tasks.shared import dev_binary_claims
from tasks.shared.clock import Clock
from tasks.shared.dev_binary_claims import (
    ClaimedBinaries,
    NotBuiltError,
    Provenance,
    claim_or_exit,
    copy_through_uplift_gap,
    overridden_or_claimed,
    provenance_of,
)
from tasks.shared.paths import REPO_ROOT

HANDSHAKE_TIMEOUT = 60.0


def built_into(target_dir: Path, binary: str, payload: bytes) -> Path:
    built = target_dir / "debug" / binary
    built.parent.mkdir(parents=True, exist_ok=True)
    built.write_bytes(payload)
    built.chmod(0o755)
    return built


class AdvancingClock:
    def __init__(self) -> None:
        self.elapsed = 0.0
        self.sleeps: list[float] = []

    def now(self) -> float:
        return self.elapsed

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.elapsed += seconds


class TestCopyThroughUpliftGap:
    def test_a_source_absent_for_a_moment_is_still_copied(
        self, mocker, tmp_path: Path
    ):
        built = built_into(tmp_path / "target", "accelerator", b"payload")
        copy = shutil.copy2
        attempts: list[Path] = []

        def vanishing(source: Path, destination: Path) -> object:
            attempts.append(source)
            if len(attempts) < 3:
                raise FileNotFoundError(source)
            return copy(source, destination)

        mocker.patch.object(
            dev_binary_claims.shutil, "copy2", side_effect=vanishing
        )

        claimed = copy_through_uplift_gap(built, tmp_path / "claimed")

        assert claimed.read_bytes() == b"payload"
        assert len(attempts) == 3

    def test_a_source_never_built_is_reported_once_the_timeout_passes(
        self, tmp_path: Path
    ):
        built = tmp_path / "target" / "debug" / "accelerator"
        advancing = AdvancingClock()

        with pytest.raises(NotBuiltError) as refused:
            copy_through_uplift_gap(
                built,
                tmp_path / "claimed",
                timeout=1.0,
                clock=Clock(sleep=advancing.sleep, now=advancing.now),
            )

        assert str(refused.value) == f"not built: {built}"
        assert advancing.elapsed >= 1.0
        assert set(advancing.sleeps) == {
            dev_binary_claims._RETRY_INTERVAL_SECONDS
        }

    def test_a_copy_records_where_it_came_from_and_what_it_held(
        self, tmp_path: Path
    ):
        built = built_into(tmp_path / "target", "accelerator", b"payload")

        claimed = copy_through_uplift_gap(built, tmp_path / "claimed")
        built.write_bytes(b"relinked")

        assert provenance_of(claimed) == Provenance(
            built=built, digest=hashlib.sha256(b"payload").hexdigest()
        )

    def test_a_path_never_copied_has_no_provenance(self, tmp_path: Path):
        assert provenance_of(tmp_path / "accelerator") is None


class TestClaimOrExit:
    def test_a_binary_never_built_exits_naming_cargos_output_path(
        self, tmp_path: Path
    ):
        empty = tmp_path / "target"

        with pytest.raises(Exit) as exited:
            claim_or_exit("accelerator-research", target_dir=empty, timeout=0.1)

        assert exited.value.code == 1
        assert exited.value.message == (
            f"not built: {empty / 'debug' / 'accelerator-research'}"
        )
        assert Path(
            exited.value.message.removeprefix("not built: ")
        ).is_absolute()

    def test_a_binary_outside_the_dev_build_exits_naming_the_dev_build(
        self, tmp_path: Path
    ):
        with pytest.raises(Exit, match="_DEV_BUILT") as exited:
            claim_or_exit(
                "accelerator-visualiser", target_dir=tmp_path, timeout=0.1
            )

        assert exited.value.code == 1


class TestClaimedBinaries:
    def test_the_store_is_created_on_the_first_claim(
        self, monkeypatch, tmp_path: Path
    ):
        monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
        target_dir = tmp_path / "target"
        built_into(target_dir, "accelerator", b"launcher")
        claims = ClaimedBinaries("accelerator-claims-test-")

        assert list(tmp_path.glob("accelerator-claims-test-*")) == []

        claims.claim("accelerator", target_dir=target_dir, timeout=0.1)

        assert len(list(tmp_path.glob("accelerator-claims-test-*"))) == 1

    def test_a_binary_is_copied_once_however_often_it_is_claimed(
        self, mocker, tmp_path: Path
    ):
        target_dir = tmp_path / "target"
        built = built_into(target_dir, "accelerator", b"launcher")
        copies = mocker.spy(dev_binary_claims.shutil, "copy2")
        claims = ClaimedBinaries("accelerator-claims-test-")

        first = claims.claim("accelerator", target_dir=target_dir, timeout=0.1)
        second = claims.claim("accelerator", target_dir=target_dir, timeout=0.1)

        assert first == second
        assert copies.call_count == 1
        assert first.name == "accelerator"
        assert first.stat().st_mode & 0o111
        assert first.read_bytes() == built.read_bytes()

    def test_target_directories_sharing_a_basename_never_share_a_claim(
        self, tmp_path: Path
    ):
        a = tmp_path / "a" / "target"
        b = tmp_path / "b" / "target"
        built_into(a, "accelerator", b"from a")
        built_into(b, "accelerator", b"from b")
        claims = ClaimedBinaries("accelerator-claims-test-")

        from_a = claims.claim("accelerator", target_dir=a, timeout=0.1)
        from_b = claims.claim("accelerator", target_dir=b, timeout=0.1)

        assert from_a != from_b
        assert from_a.read_bytes() == b"from a"
        assert from_b.read_bytes() == b"from b"

    def test_a_built_artefact_is_claimed_into_a_directory_of_its_own(
        self, tmp_path: Path
    ):
        a = built_into(tmp_path / "a", "artefact", b"from a")
        b = built_into(tmp_path / "b", "artefact", b"from b")
        claims = ClaimedBinaries("accelerator-claims-test-")

        from_a = claims.claim_built(a, timeout=0.1)
        from_b = claims.claim_built(b, timeout=0.1)

        assert from_a.parent != from_b.parent
        assert from_a.read_bytes() == b"from a"
        assert from_b.read_bytes() == b"from b"
        assert claims.claim_built(a, timeout=0.1) == from_a

    def test_a_binary_outside_the_dev_build_is_refused(self, tmp_path: Path):
        built_into(tmp_path, "accelerator-visualiser", b"server")
        claims = ClaimedBinaries("accelerator-claims-test-")

        with pytest.raises(dev_binary_claims.NotInDevBuildError):
            claims.claim(
                "accelerator-visualiser", target_dir=tmp_path, timeout=0.1
            )


class TestOverriddenOrClaimed:
    @pytest.mark.parametrize("override", ["./accelerator", ""])
    def test_a_set_override_is_used_exactly_as_given(
        self, monkeypatch, override: str
    ):
        monkeypatch.setenv("ACCELERATOR_BIN", override)
        claims: list[str] = []

        def claim(binary: str) -> Path:
            claims.append(binary)
            return Path("/claimed") / binary

        resolved = overridden_or_claimed(
            "accelerator", override="ACCELERATOR_BIN", claim=claim
        )

        assert resolved == override
        assert claims == []

    def test_without_an_override_the_binary_is_claimed(self, monkeypatch):
        monkeypatch.delenv("ACCELERATOR_BIN", raising=False)

        resolved = overridden_or_claimed(
            "accelerator",
            override="ACCELERATOR_BIN",
            claim=lambda binary: Path("/claimed") / binary,
        )

        assert resolved == "/claimed/accelerator"


def _invoke_program(task_body: str) -> str:
    return (
        "import sys\n"
        "from pathlib import Path\n"
        "from invoke import Collection, Exit, Program, task\n"
        "from tasks.shared.dev_binary_claims import claim_or_exit\n"
        "target_dir = Path(sys.argv[1])\n"
        "@task\n"
        "def claim(context):\n"
        f"{task_body}"
        "Program(namespace=Collection(claim)).run(['claims', 'claim'])\n"
    )


def _run(script: str, target_dir: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", script, str(target_dir)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


class TestTheTaskSideClaim:
    def test_a_task_claiming_an_unbuilt_binary_exits_without_a_traceback(
        self, tmp_path: Path
    ):
        script = _invoke_program(
            "    claim_or_exit('accelerator-research',"
            " target_dir=target_dir, timeout=0.1)\n"
        )

        finished = _run(script, tmp_path / "target")

        assert finished.returncode != 0
        assert "not built: " in finished.stderr
        assert "Traceback (most recent call last)" not in finished.stderr

    def test_a_claimed_copy_outlives_the_command_that_ran_it(
        self, tmp_path: Path
    ):
        target_dir = tmp_path / "target"
        built_into(target_dir, "accelerator-research", b"#!/bin/sh\n")
        script = _invoke_program(
            "    claimed = claim_or_exit('accelerator-research',"
            " target_dir=target_dir)\n"
            "    context.run(f'test -x {claimed}')\n"
            "    if not claimed.exists():\n"
            "        raise Exit(code=1)\n"
        )

        finished = _run(script, target_dir)

        assert finished.returncode == 0, finished.stderr

    def test_claimed_copies_are_removed_when_the_process_exits(
        self, tmp_path: Path
    ):
        target_dir = tmp_path / "target"
        built_into(target_dir, "accelerator-research", b"research")
        script = (
            "import sys\n"
            "from pathlib import Path\n"
            "from tasks.shared.dev_binary_claims import claim_or_exit\n"
            "claimed = claim_or_exit('accelerator-research',"
            " target_dir=Path(sys.argv[1]))\n"
            "print(claimed, flush=True)\n"
            "sys.stdin.read()\n"
        )
        child = subprocess.Popen(
            [sys.executable, "-c", script, str(target_dir)],
            cwd=REPO_ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        try:
            assert child.stdout is not None
            ready, _, _ = select.select(
                [child.stdout], [], [], HANDSHAKE_TIMEOUT
            )
            assert ready, "the child never reported its claim"
            claimed = Path(child.stdout.readline().strip())

            assert claimed.exists()

            child.communicate(input="", timeout=HANDSHAKE_TIMEOUT)
        finally:
            if child.poll() is None:
                child.kill()
                child.communicate(timeout=HANDSHAKE_TIMEOUT)

        assert child.returncode == 0
        assert not claimed.exists()
