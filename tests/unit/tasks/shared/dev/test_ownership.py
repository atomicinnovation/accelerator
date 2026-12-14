from tasks.shared.dev.ownership import OrphanedGroup


class TestOrphanedGroup:
    def test_a_group_holding_strangers_and_unreadable_members_names_both(
        self,
    ):
        group = OrphanedGroup(
            9002, ours=(), strangers=(9004,), unreadable=(9005,)
        )

        report = group.left_running_report()

        assert "outside this dev stack [9004] and holds processes" in report
        assert "could not be read" in report
        assert "[9005]" in report
