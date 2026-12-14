import pathspec

from tasks.shared import paths
from tasks.shared.directory_exchange import DirectoryExchange
from tasks.shared.files import atomic_write_at
from tasks.shared.frontend_dist import PLACEHOLDER, FrontendDist

REAL_INDEX = "<!doctype html><script src=assets/index-abc123.js></script>\n"


class TestThePlaceholder:
    def test_it_is_written_where_there_is_no_dist(
        self, frontend_dist_in_tmp: FrontendDist
    ):
        frontend_dist_in_tmp.ensure_placeholder()

        assert (
            frontend_dist_in_tmp.live / "index.html"
        ).read_text() == PLACEHOLDER

    def test_it_replaces_an_empty_index(
        self, frontend_dist_in_tmp: FrontendDist
    ):
        frontend_dist_in_tmp.live.mkdir(parents=True)
        (frontend_dist_in_tmp.live / "index.html").touch()

        frontend_dist_in_tmp.ensure_placeholder()

        assert (
            frontend_dist_in_tmp.live / "index.html"
        ).read_text() == PLACEHOLDER

    def test_it_leaves_a_real_index_byte_for_byte(
        self, frontend_dist_in_tmp: FrontendDist
    ):
        frontend_dist_in_tmp.live.mkdir(parents=True)
        (frontend_dist_in_tmp.live / "index.html").write_text(REAL_INDEX)

        frontend_dist_in_tmp.ensure_placeholder()

        assert (
            frontend_dist_in_tmp.live / "index.html"
        ).read_text() == REAL_INDEX

    def test_one_racing_an_exchange_lands_in_the_swapped_out_tree(
        self, frontend_dist_in_tmp: FrontendDist
    ):
        frontend_dist_in_tmp.swap.mkdir(parents=True)
        (frontend_dist_in_tmp.swap / "index.html").write_text(REAL_INDEX)
        exchange = DirectoryExchange.of_this_platform()

        def write_after_an_exchange(directory: int, name: str, text: str):
            exchange(frontend_dist_in_tmp.swap, frontend_dist_in_tmp.live)
            atomic_write_at(directory, name, text)

        frontend_dist_in_tmp.ensure_placeholder(write=write_after_an_exchange)

        assert (
            frontend_dist_in_tmp.live / "index.html"
        ).read_text() == REAL_INDEX
        assert (
            frontend_dist_in_tmp.swap / "index.html"
        ).read_text() == PLACEHOLDER


class TestTheCheckoutsFrontendDist:
    def test_its_swap_directory_is_the_checkouts(self):
        assert FrontendDist.of_checkout().swap == paths.FRONTEND_DIST_SWAP_DIR

    def test_its_live_directory_is_the_checkouts(self):
        assert FrontendDist.of_checkout().live == paths.FRONTEND_DIST_DIR

    def test_its_lock_files_lie_outside_its_directories_and_are_ignored(self):
        checkout = FrontendDist.of_checkout()
        scratch = paths.REPO_ROOT / ".accelerator/tmp"
        ignored = pathspec.GitIgnoreSpec.from_lines(
            (scratch / ".gitignore").read_text().splitlines()
        )

        for lock in (checkout.exchange_lock, checkout.publish_lock):
            assert not lock.is_relative_to(checkout.live)
            assert not lock.is_relative_to(checkout.swap)
            assert ignored.match_file(str(lock.relative_to(scratch)))
