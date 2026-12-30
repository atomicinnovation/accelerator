import http.server
import json
import socket
import subprocess
import sys
import threading

import pytest

from tasks.mac_vm.guest import probe
from tasks.mac_vm.guest_programs import probe_program
from tasks.mac_vm.rehearsed_job import allowed_job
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


def test_marks_that_were_left_are_found(tmp_path):
    marks = {"folder": str(tmp_path), "mark": "left-by-a-test"}

    assert not _answer({"kind": "find marks", **marks})["succeeded"]
    _answer({"kind": "leave a file", **marks})

    assert _answer({"kind": "find marks", **marks})["succeeded"]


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


class TestTheAllowedEvent:
    @pytest.fixture
    def guest(self, tmp_path, monkeypatch):
        guest = PreparedGuest(tmp_path)
        guest.write_the_hook()
        monkeypatch.setattr(probe, "_GUEST", tmp_path)
        monkeypatch.setattr(probe, "_JOB_ACCOUNT", None)
        return guest

    def _answer(self):
        return probe.answer_to({"kind": "allowed event", **allowed_job()})

    def test_it_passes_the_real_start_check(self, guest):
        assert self._answer() == {"succeeded": True, "fact": "exit 0"}

    def test_it_leaves_no_chosen_job_behind(self, guest):
        self._answer()

        assert not (guest.folder / "chosen.json").exists()

    @pytest.mark.parametrize(
        "missing", ["start_check.py", "mac_vm/start_check.py"]
    )
    def test_it_does_not_pass_without_the_checks_code(self, guest, missing):
        (guest.folder / missing).unlink()

        assert not self._answer()["succeeded"]

    def test_it_does_not_pass_a_check_that_refuses(self, guest):
        (guest.folder / "start_check.py").write_text("print('no')")

        assert self._answer() == {"succeeded": False, "fact": "exit -9"}

    def test_it_does_not_pass_a_check_that_hangs(self, guest, monkeypatch):
        monkeypatch.setattr(probe, "_START_CHECK_SECONDS", 0.5)
        (guest.folder / "start_check.py").write_text(
            "import time; time.sleep(60)"
        )

        assert not self._answer()["succeeded"]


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
