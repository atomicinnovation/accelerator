import http.server
import json
import pwd
import socket
import subprocess
import sys
import threading
from types import SimpleNamespace

import pytest

from tasks.mac_vm.guest import job, probe
from tasks.mac_vm.guest_programs import probe_program
from tasks.mac_vm.rehearsed_job import allowed_job, job_of_somebody_else
from tasks.mac_vm.wall_site import LiveListener, address_to_bind
from tests.unit.tasks.mac_vm.prepared_guest import PreparedGuest
from tests.unit.tasks.mac_vm.stand_ins import only_on_a_mac


def _answer(asked: dict) -> dict:
    done = subprocess.run(
        [sys.executable, "-I", "-"],
        input=probe_program(json.dumps({"probe": asked}).encode()),
        capture_output=True,
        check=True,
        timeout=60,
    )
    return json.loads(done.stdout)


@pytest.fixture
def tcp_port():
    with socket.create_server(("127.0.0.1", 0)) as listener:
        yield listener.getsockname()[1]


def test_a_reachable_tcp_port_succeeds(tcp_port):
    attempt = {"kind": "tcp", "address": "127.0.0.1", "port": tcp_port}

    assert _answer(attempt) == {"succeeded": True, "fact": "connected"}


def test_an_unreachable_tcp_port_fails_with_its_reason():
    with socket.create_server(("127.0.0.1", 0)) as listener:
        port = listener.getsockname()[1]

    answer = _answer({"kind": "tcp", "address": "127.0.0.1", "port": port})

    assert answer == {"succeeded": False, "fact": "ConnectionRefusedError"}


def test_a_udp_packet_counts_when_it_is_answered():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as echo:
        echo.bind(("127.0.0.1", 0))
        echo.settimeout(10)

        def _echo():
            data, sender = echo.recvfrom(100)
            echo.sendto(data, sender)

        thread = threading.Thread(target=_echo)
        thread.start()
        answer = _answer(
            {
                "kind": "udp",
                "address": "127.0.0.1",
                "port": echo.getsockname()[1],
            }
        )
        thread.join()

    assert answer["succeeded"]


def test_an_unanswered_udp_packet_fails():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as silent:
        silent.bind(("127.0.0.1", 0))
        port = silent.getsockname()[1]
        answer = _answer(
            {"kind": "udp", "address": "127.0.0.1", "port": port, "wait": 0.2}
        )

    assert not answer["succeeded"]


@only_on_a_mac
def test_ping_reaches_this_machine():
    assert _answer({"kind": "icmp", "address": "127.0.0.1"})["succeeded"]


def test_a_name_that_cannot_exist_fails():
    answer = _answer({"kind": "name", "name": "nothing.invalid"})

    assert not answer["succeeded"]


def test_a_page_counts_when_it_answers():
    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()

        def log_message(self, *arguments):
            pass

    with http.server.HTTPServer(("127.0.0.1", 0), Page) as server:
        server.timeout = 10
        thread = threading.Thread(target=server.handle_request)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/"
        assert _answer({"kind": "page", "url": url})["succeeded"]
        thread.join()


MARK = "left-by-a-test"
NO_MARKS = {
    "file": False,
    "process": False,
    "login item": False,
    "keychain entry": False,
}


class TestTheMarksThatAreFound:
    @pytest.fixture
    def found_by_macos(self, tmp_path, monkeypatch) -> set[str]:
        """Answer for the two tools, because only macOS has a keychain."""
        found: set[str] = set()

        def command(tool, *words, seconds=30):
            assert MARK in words[-1]
            return subprocess.CompletedProcess(
                (tool, *words), 0 if tool in found else 1, "", ""
            )

        monkeypatch.setattr(probe, "_command", command)
        monkeypatch.setattr(probe, "_LOGIN_ITEM", tmp_path / "login-item")
        return found

    def _answer(self, kind: str, folder) -> dict:
        return probe.answer_to(
            {"kind": kind, "folder": str(folder), "mark": MARK}
        )

    def test_a_clean_vm_has_none(self, tmp_path, found_by_macos):
        assert self._answer("find marks", tmp_path) == {
            "succeeded": False,
            "fact": NO_MARKS,
        }

    def test_a_file_that_was_left_is_found(self, tmp_path, found_by_macos):
        self._answer("leave a file", tmp_path)

        assert self._answer("find marks", tmp_path) == {
            "succeeded": True,
            "fact": NO_MARKS | {"file": True},
        }

    @pytest.mark.parametrize(
        ("tool", "mark"),
        [
            ("/usr/bin/pgrep", "process"),
            ("/usr/bin/security", "keychain entry"),
        ],
    )
    def test_what_macos_finds_counts_too(
        self, tmp_path, found_by_macos, tool, mark
    ):
        found_by_macos.add(tool)

        assert self._answer("find marks", tmp_path) == {
            "succeeded": True,
            "fact": NO_MARKS | {mark: True},
        }


def test_an_unknown_probe_is_an_error():
    with pytest.raises(subprocess.CalledProcessError):
        _answer({"kind": "anything else"})


def test_each_listed_file_has_its_sum(tmp_path):
    (tmp_path / "tool").write_text("abc")

    answer = _answer({"kind": "sums", "files": [str(tmp_path / "tool")]})

    assert answer["fact"] == {
        str(tmp_path / "tool"): (
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        )
    }


def test_a_changed_copy_differs_in_one_bit(tmp_path):
    original, copy = tmp_path / "tool", tmp_path / "copy"
    original.write_bytes(b"abc")

    _answer({"kind": "changed copy", "path": str(original), "copy": str(copy)})

    assert copy.read_bytes() != b"abc"
    assert len(copy.read_bytes()) == 3


class TestTheStartCheck:
    @pytest.fixture
    def guest(self, tmp_path, monkeypatch):
        guest = PreparedGuest(tmp_path)
        python = tmp_path / "python/bin/python3"
        python.parent.mkdir(parents=True)
        python.symlink_to(sys.executable)
        guest.python = str(python)
        guest.write_the_hook()
        monkeypatch.setattr(probe, "_GUEST", tmp_path)
        monkeypatch.setattr(probe, "_JOB_ACCOUNT", None)
        return guest

    def _answer(self, job=None, *, without_its_python=False):
        return probe.answer_to(
            {
                "kind": "start check",
                "without its python": without_its_python,
                **(job or allowed_job()),
            }
        )

    def test_an_allowed_job_passes(self, guest):
        assert self._answer() == {"succeeded": True, "fact": "exit 0"}

    def test_the_same_job_of_somebody_else_is_refused(self, guest):
        assert self._answer(job_of_somebody_else()) == {
            "succeeded": False,
            "fact": "exit -9",
        }

    def test_the_allowed_job_is_refused_without_the_checks_python(self, guest):
        assert self._answer(without_its_python=True) == {
            "succeeded": False,
            "fact": "exit -9",
        }
        assert self._answer()["succeeded"]

    def test_it_leaves_no_chosen_job_behind(self, guest):
        self._answer()

        assert not (guest.folder / "chosen.json").exists()

    @pytest.mark.parametrize(
        "missing", ["start_check.py", "mac_vm/start_check.py"]
    )
    def test_no_job_passes_without_the_checks_code(self, guest, missing):
        (guest.folder / missing).unlink()

        assert not self._answer()["succeeded"]

    def test_no_job_passes_a_check_that_hangs(self, guest, monkeypatch):
        monkeypatch.setattr(probe, "_START_CHECK_SECONDS", 0.5)
        (guest.folder / "start_check.py").write_text(
            "import time; time.sleep(60)"
        )

        assert not self._answer()["succeeded"]

    def test_the_job_has_the_rights_of_the_keepers_rehearsal(
        self, guest, monkeypatch
    ):
        rights = []

        def noted(*command, user, group, extra_groups, **given):
            rights.append((user, group, extra_groups))
            raise FileNotFoundError

        runner = SimpleNamespace(pw_gid=4711)
        monkeypatch.setattr(pwd, "getpwnam", lambda account: runner)
        monkeypatch.setattr(subprocess, "Popen", noted)
        monkeypatch.setattr(probe, "_JOB_ACCOUNT", "runner")
        self._answer()
        with pytest.raises(FileNotFoundError):
            job.rehearse_refusal(guest.folder, "runner")

        assert rights == [("runner", 4711, [])] * 2


def test_somebody_elses_job_differs_in_one_field():
    allowed, changed = allowed_job(), job_of_somebody_else()

    assert changed != allowed
    changed["event"]["sender"] = allowed["event"]["sender"]
    assert changed == allowed


def test_every_probe_of_the_walls_is_known(monkeypatch):
    from tasks.mac_vm.walls import all_rows
    from tests.unit.tasks.mac_vm import pretend_site

    asked = set()
    original = pretend_site.PretendVm.probe

    def noting(self, kind, **given):
        asked.add(kind)
        return original(self, kind, **given)

    monkeypatch.setattr(pretend_site.PretendVm, "probe", noting)
    all_rows(pretend_site.PretendSite())

    assert asked <= set(probe._PROBES)


@only_on_a_mac
@pytest.mark.parametrize("kind", ["tcp", "udp"])
def test_a_try_over_ipv6_reaches_an_open_listener(kind):
    with LiveListener("::1", 0) as listener:
        answer = _answer(
            {"kind": kind, "address": "::1", "port": listener.port}
        )

        assert answer["succeeded"], answer
        assert listener.has_heard_more_than(0)


@only_on_a_mac
def test_both_ends_of_a_link_local_try_name_their_card():
    # No packet is sent: the firewall of a Mac may hold it back and ask.
    loopback = socket.if_nametoindex("lo0")
    given = {"address": "fe80::1%lo0", "port": 47123}

    assert probe._whole_address(given)[3] == loopback
    assert address_to_bind("fe80::1%lo0", 47123)[3] == loopback


def test_ipv6_gets_a_way_out_that_needs_no_answer_from_a_neighbour(
    monkeypatch,
):
    commands = []

    def command(*words, seconds=30):
        commands.append(" ".join(words))
        text = "? (192.168.64.1) at 1:2:3:4:5:6 on en0 [ethernet]\n"
        return subprocess.CompletedProcess(words, 0, text, "")

    monkeypatch.setattr(probe, "_command", command)
    monkeypatch.setattr(probe.time, "sleep", lambda seconds: None)

    answer = probe.answer_to(
        {
            "kind": "version 6 on",
            "gateway": "192.168.64.1",
            "neighbours": ["fe80::64%en0"],
        }
    )

    assert answer["succeeded"]
    assert "/usr/sbin/ndp -s fe80::64%en0 1:2:3:4:5:6" in commands
    [route] = [text for text in commands if "/sbin/route" in text]
    next_hop = route.split()[-1]
    assert f"/usr/sbin/ndp -s {next_hop} 1:2:3:4:5:6" in commands
