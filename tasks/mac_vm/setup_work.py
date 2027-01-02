"""What the set-up steps do on the real Mac beyond single commands."""

import pwd
import secrets
import shutil
import time
from collections.abc import Callable, Sequence
from pathlib import Path

from .channel import ChannelError
from .fetching import (
    FetchError,
    Opener,
    fetch_pinned,
    open_address,
    sum_of,
)
from .host_state import HostStateError, ThisMac
from .image import ImageError
from .image_record import ImageRecord
from .keeper import may_use_sudo
from .layout import ACCOUNT, Layout
from .pins import pinned
from .program import images_of, keeper_service
from .program_archive import (
    NotAWorkspaceError,
    ProgramSources,
    program_archive,
    sources_at,
)
from .step_runner import (
    SUDO,
    Command,
    Console,
    Desk,
    Notes,
    StepStoppedError,
    Terminal,
    ThisMachine,
)
from .tart import TartError
from .wall_site import KeeperClient, LiveSite, SiteError
from .walls import (
    Row,
    Site,
    all_rows,
    holds,
    report_of,
    rows_after_a_restart,
)

_REPOSITORY = "https://raw.githubusercontent.com/atomicinnovation/accelerator"
_BOOTSTRAP = "tasks/mac_vm/guest/bootstrap.py"
_PLANTED = "ci-vm-wall-test.txt"
_KEEPER_SECONDS = 60


def _sources() -> ProgramSources:
    return sources_at(None, Path(__file__).resolve().parents[2])


REGISTRARS_FILES = ("registrar.json", "registrar.lock", "registrar.jsonl")


class LiveWork:
    def __init__(
        self,
        layout: Layout,
        settings: Path,
        sources: Callable[[], ProgramSources] = _sources,
        opener: Opener = open_address,
    ) -> None:
        self._layout = layout
        self._settings = settings
        self._sources = sources
        self._opener = opener
        self._packed_commit = ""

    def fetch(self) -> str:
        try:
            sources = self._sources()
        except NotAWorkspaceError as error:
            raise StepStoppedError(str(error)) from None
        self._settings.mkdir(parents=True, exist_ok=True)
        folder = self._settings / f"build-{secrets.token_hex(4)}"
        try:
            fetch_pinned(
                [pinned(name) for name in ("tart", "softnet", "python")],
                folder,
                self._opener,
            )
        except (FetchError, OSError) as error:
            raise StepStoppedError(str(error)) from None
        archive = folder / "program.tar.gz"
        archive.write_bytes(program_archive(sources))
        self._packed_commit = sources.commit
        return str(folder)

    def commit_to_install(self) -> str:
        return self._packed_commit

    def forget_the_downloads(self) -> None:
        for folder in self._settings.glob("build-*"):
            shutil.rmtree(folder)

    def forget_the_registrar(self) -> None:
        for name in REGISTRARS_FILES:
            (self._settings / name).unlink(missing_ok=True)

    def accept_an_existing_base(self) -> bool:
        try:
            images_of(self._layout).accept_the_base()
        except ImageError, TartError:
            return False
        return True

    def base_is_begun(self) -> bool:
        try:
            return images_of(self._layout).base_is_begun()
        except TartError:
            return False

    def make_the_base(self) -> None:
        try:
            images = images_of(self._layout)
            images.make_the_base()
            images.accept_the_base()
        except (FetchError, ImageError, TartError, OSError) as error:
            raise StepStoppedError(str(error)) from None

    def delete_the_images(self) -> None:
        try:
            images_of(self._layout).delete_all()
        except TartError as error:
            raise StepStoppedError(str(error)) from None

    def build_the_image(self) -> None:
        try:
            images_of(self._layout).build()
        except (ImageError, TartError) as error:
            raise StepStoppedError(str(error)) from None

    def install_the_keeper(self) -> None:
        if not keeper_service().install():
            raise StepStoppedError("the keeper cannot be started")
        deadline = time.monotonic() + _KEEPER_SECONDS
        while not self.keeper_answers():
            if time.monotonic() > deadline:
                raise StepStoppedError("the keeper did not start")
            time.sleep(0.5)

    def remove_the_keeper(self) -> None:
        if not keeper_service().remove():
            raise StepStoppedError(
                "the keeper or one of its machines still runs. Run this again; "
                "if it stays so, restart the Mac"
            )
        self._layout.socket.unlink(missing_ok=True)

    def keeper_is_installed(self) -> bool:
        return keeper_service().is_installed()

    def keeper_answers(self) -> bool:
        return KeeperClient(self._layout.socket, account=0).answers()

    def _commit(self) -> str | None:
        try:
            return self._layout.commit.read_text().strip()
        except OSError:
            return None

    def version(self) -> dict[str, str] | None:
        commit = self._commit()
        image = ImageRecord.read(self._layout.image_record)
        if commit is None or image is None:
            return None
        return {"commit": commit, "image": image.sum}

    def bootstrap(self) -> tuple[str, str]:
        commit = self._commit() or "<the installed commit>"
        text = Path(__file__).with_name("guest") / "bootstrap.py"
        return f"{_REPOSITORY}/{commit}/{_BOOTSTRAP}", sum_of(text)

    def _client(self) -> KeeperClient:
        try:
            account = pwd.getpwnam(ACCOUNT).pw_uid
        except KeyError:
            raise StepStoppedError("there is no account ci-vm") from None
        return KeeperClient(self._layout.socket, account)

    def _site(
        self, console: Console, device: str, commands: Sequence[Command]
    ) -> Site:
        machine = ThisMachine()
        planted = Path.home() / _PLANTED
        [end_the_keeper] = commands
        reading_as_staff = [
            *(SUDO, "-u", "nobody", "-g", "staff"),
            *("/bin/cat", str(planted)),
        ]
        return LiveSite(
            self._client(),
            ThisMac(),
            other_device=device,
            planted=str(planted),
            staff_reads=lambda: machine.run(reading_as_staff),
            may_use_sudo=may_use_sudo,
            end_the_keeper=lambda: self._end(machine, end_the_keeper),
            ask_for_a_vpn=lambda: console.confirm(
                "Does this Mac have a VPN that you can connect now?"
            ),
            say=console.say,
        )

    @staticmethod
    def _end(machine: ThisMachine, command: Command) -> None:
        words = [word for word in command.words if isinstance(word, str)]
        if not machine.run(words):
            raise SiteError("the keeper cannot be ended")

    def _judge(
        self, find: Callable[[], list[Row]], file: str
    ) -> tuple[bool, str]:
        try:
            rows = find()
        except (ChannelError, HostStateError, SiteError, OSError) as error:
            raise StepStoppedError(f"the wall tests broke off: {error}") from (
                None
            )
        report = report_of(rows)
        self._settings.mkdir(parents=True, exist_ok=True)
        (self._settings / file).write_text(report + "\n")
        return holds(rows), report

    def try_the_walls(
        self, console: Console, device: str, commands: Sequence[Command]
    ) -> tuple[bool, str]:
        planted = Path.home() / _PLANTED
        planted.write_text("a planted file\n")
        planted.chmod(0o640)
        try:
            site = self._site(console, device, commands)
            return self._judge(lambda: all_rows(site), "walls.txt")
        finally:
            planted.unlink()

    def _plain_site(self) -> LiveSite:
        return LiveSite(
            self._client(),
            ThisMac(),
            other_device="",
            planted="",
            staff_reads=lambda: False,
            may_use_sudo=lambda: False,
            end_the_keeper=lambda: None,
            ask_for_a_vpn=lambda: False,
            say=lambda _: None,
        )

    def hold_a_vm_until_the_restart(self, note: Callable[[str], None]) -> None:
        try:
            with self._plain_site().held_vm() as vm:
                note(vm.name)
                while not vm.channel.is_closed():
                    time.sleep(1)
        except (ChannelError, SiteError) as error:
            raise StepStoppedError(str(error)) from None

    def try_after_the_restart(self, held: str) -> tuple[bool, str]:
        site = self._plain_site()
        return self._judge(
            lambda: rows_after_a_restart(site, held), "walls-after-restart.txt"
        )


def live_desk() -> Desk:
    settings = Path.home() / ".config/accelerator-mac-vm"
    return Desk(
        ThisMachine(),
        Terminal(),
        Notes(settings / "steps.json"),
        LiveWork(Layout(), settings),
    )
