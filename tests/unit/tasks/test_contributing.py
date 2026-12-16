from tasks.shared.build_measurement.comparison import compare_records
from tasks.shared.build_measurement.record import read_record
from tasks.shared.sources import repo_root
from tests.support.measured_effect import (
    CONDITION_STEPS,
    FASTER_LOCAL_BUILDS,
    MeasuredEffect,
    faster_local_builds_in,
)

CONTRIBUTING = repo_root() / "CONTRIBUTING.md"


def _host_settings_prose() -> str:
    return " ".join(faster_local_builds_in(CONTRIBUTING.read_text()).split())


def _measured_effect() -> MeasuredEffect:
    return MeasuredEffect.of(CONTRIBUTING.read_text())


def _cited_records(effect: MeasuredEffect):
    return {
        label: read_record(repo_root() / path)
        for label, path in effect.records.items()
    }


class TestHostSettingsGuidance:
    def test_it_follows_local_development(self):
        text = CONTRIBUTING.read_text()
        assert text.index("## Local development") < text.index(
            FASTER_LOCAL_BUILDS
        )

    def test_it_gives_the_developer_tools_steps(self):
        section = _host_settings_prose()
        for required in ("Developer Tools", "Restart", "tmux", "zellij"):
            assert required in section, required

    def test_it_names_the_folders_to_exclude(self):
        section = _host_settings_prose()
        for required in (
            "`cli/target`",
            "`cli/visualiser/frontend/node_modules`",
            "`docs-site/node_modules`",
            "Excluded",
        ):
            assert required in section, required

    def test_it_states_the_exemptions_security_tradeoff(self):
        assert (
            "XProtect no longer scans anything an exempted app launches"
            in _host_settings_prose()
        )

    def test_it_states_that_an_exclusion_does_not_stop_file_watching(self):
        assert (
            "An exclusion stops indexing, not file watching"
            in _host_settings_prose()
        )


class TestMeasuredEffect:
    def test_the_measured_effect_cites_three_condition_records(self):
        effect = _measured_effect()
        assert effect.record_miscitations(_cited_records(effect)) == []
        assert effect.missing_phrases() == []

    def test_every_cited_change_matches_the_comparison(self):
        effect = _measured_effect()
        records = _cited_records(effect)
        comparisons = [
            compare_records(records[step.previous], records[step.current])
            for step in CONDITION_STEPS
        ]
        assert effect.miscitations(comparisons) == [], effect.regeneration_hint

    def test_the_measured_effect_points_at_measure_build(self):
        assert (
            "mise run measure:build -- --host-settings"
            in _measured_effect().prose
        )
