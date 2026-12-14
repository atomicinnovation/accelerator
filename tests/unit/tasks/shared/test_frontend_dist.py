from pathlib import Path

import pytest

from tasks.shared import paths
from tasks.shared.directory_exchange import DirectoryExchange
from tasks.shared.files import atomic_write_at
from tasks.shared.frontend_dist import PLACEHOLDER, FrontendDist

REAL_INDEX = "<!doctype html><script src=assets/index-abc123.js></script>\n"


@pytest.fixture
def frontend_dist(tmp_path: Path) -> FrontendDist:
    return FrontendDist(
        live=tmp_path / "frontend" / "dist",
        exchange_lock=tmp_path / "locks" / "exchange.lock",
        publish_lock=tmp_path / "locks" / "publish.lock",
    )


class TestThePlaceholder:
    def test_it_is_written_where_there_is_no_dist(
        self, frontend_dist: FrontendDist
    ):
        frontend_dist.ensure_placeholder()

        assert (frontend_dist.live / "index.html").read_text() == PLACEHOLDER

    def test_it_replaces_an_empty_index(self, frontend_dist: FrontendDist):
        frontend_dist.live.mkdir(parents=True)
        (frontend_dist.live / "index.html").touch()

        frontend_dist.ensure_placeholder()

        assert (frontend_dist.live / "index.html").read_text() == PLACEHOLDER

    def test_it_leaves_a_real_index_byte_for_byte(
        self, frontend_dist: FrontendDist
    ):
        frontend_dist.live.mkdir(parents=True)
        (frontend_dist.live / "index.html").write_text(REAL_INDEX)

        frontend_dist.ensure_placeholder()

        assert (frontend_dist.live / "index.html").read_text() == REAL_INDEX

    def test_one_racing_an_exchange_lands_in_the_swapped_out_tree(
        self, frontend_dist: FrontendDist
    ):
        frontend_dist.swap.mkdir(parents=True)
        (frontend_dist.swap / "index.html").write_text(REAL_INDEX)
        exchange = DirectoryExchange.of_this_platform()

        def write_after_an_exchange(directory: int, name: str, text: str):
            exchange(frontend_dist.swap, frontend_dist.live)
            atomic_write_at(directory, name, text)

        frontend_dist.ensure_placeholder(write=write_after_an_exchange)

        assert (frontend_dist.live / "index.html").read_text() == REAL_INDEX
        assert (frontend_dist.swap / "index.html").read_text() == PLACEHOLDER


class TestTheCheckoutsFrontendDist:
    def test_its_swap_directory_is_the_checkouts(self):
        assert FrontendDist.of_checkout().swap == paths.FRONTEND_DIST_SWAP_DIR

    def test_its_live_directory_is_the_checkouts(self):
        assert FrontendDist.of_checkout().live == paths.FRONTEND_DIST_DIR
