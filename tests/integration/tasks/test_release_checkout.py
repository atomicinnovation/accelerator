import subprocess
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from invoke import Config, Context

from tasks.git import ReleaseCheckout
from tasks.shared.main_publication import CheckoutCommandError


class _RecordingOrigin(BaseHTTPRequestHandler):
    authorisations: list[str | None]

    def do_GET(self) -> None:
        self.authorisations.append(self.headers.get("Authorization"))
        self.send_response(404)
        self.end_headers()

    def log_message(self, *_: object) -> None:
        pass


@pytest.fixture
def origin() -> Iterator[tuple[str, list[str | None]]]:
    authorisations: list[str | None] = []
    handler = type(
        "Recording", (_RecordingOrigin,), {"authorisations": authorisations}
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/o/r.git", authorisations
    finally:
        server.shutdown()
        server.server_close()


def _checkout(path: Path, origin_url: str) -> Path:
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    subprocess.run(
        ["git", "-C", str(path), "remote", "add", "origin", origin_url],
        check=True,
    )
    return path


def _configure(checkout: Path, key: str, value: str) -> None:
    subprocess.run(
        ["git", "-C", str(checkout), "config", "--add", key, value],
        check=True,
    )


def _quiet_context() -> Context:
    return Context(Config(overrides={"run": {"in_stream": False}}))


@pytest.mark.parametrize(
    "scope",
    ["", "{host}/", "{url}"],
    ids=["unscoped", "scoped to the host", "scoped to the remote"],
)
def test_fetching_main_never_sends_a_persisted_extra_header(
    tmp_path, monkeypatch, origin, scope
):
    url, authorisations = origin
    host = url.removesuffix("/o/r.git")
    checkout = _checkout(tmp_path / "checkout", url)
    key = "http.extraheader"
    if scope:
        key = f"http.{scope.format(host=host, url=url)}.extraheader"
    _configure(checkout, key, "Authorization: basic c2VjcmV0")
    monkeypatch.chdir(checkout)

    with pytest.raises(CheckoutCommandError):
        ReleaseCheckout(_quiet_context()).fetch_main()

    assert authorisations
    assert set(authorisations) == {None}
