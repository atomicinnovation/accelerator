from dataclasses import dataclass, replace
from pathlib import Path

ACCOUNT = "ci-vm"
GUEST_PYTHON = "/opt/ci-guest/python/bin/python3"


@dataclass(frozen=True)
class Layout:
    root: Path = Path("/opt/ci-vm")
    volume: Path = Path("/Volumes/ci-vm")

    @property
    def tart(self) -> Path:
        return self.root / "tart.app/Contents/MacOS/tart"

    @property
    def programs(self) -> Path:
        return self.root / "bin"

    @property
    def softnet(self) -> Path:
        return self.programs / "softnet"

    @property
    def commit(self) -> Path:
        return self.root / "program/COMMIT"

    @property
    def client(self) -> Path:
        return self.root / "maintainer"

    @property
    def socket(self) -> Path:
        return self.root / "run/keeper.sock"

    @property
    def base_record(self) -> Path:
        return self.root / "run/base.json"

    @property
    def image_record(self) -> Path:
        return self.root / "run/image.json"

    @property
    def _put_aside(self) -> Layout:
        return replace(self, root=self.root.with_name(f"{self.root.name}-old"))

    @property
    def old_base_record(self) -> Path:
        return self._put_aside.base_record

    @property
    def old_image_record(self) -> Path:
        return self._put_aside.image_record

    @property
    def tart_home(self) -> Path:
        return self.volume / "tart"

    @property
    def log(self) -> Path:
        return self.volume / "log/keeper.jsonl"

    def disk_of(self, vm: str) -> Path:
        return self.tart_home / "vms" / vm
