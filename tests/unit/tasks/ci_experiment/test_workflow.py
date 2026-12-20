import pytest

from tasks.ci_experiment.workflow import UnreadableWorkflowError, Workflow

TEXT = """\
name: Experiment
on:
  push:
    branches:
      - ci-experiment/**
jobs:
  zeta:
    runs-on: ubuntu-latest
    steps:
      - name: Second
        run: |
          echo one
          echo two
      - name: First
        run: echo three
  alpha:
    runs-on: ubuntu-latest
    steps:
      - run: echo four
"""


def test_loading_reads_the_trigger_key_that_yaml_gave_as_true():
    workflow = Workflow.load(TEXT)

    assert workflow.triggers == {"push": {"branches": ["ci-experiment/**"]}}


def test_loading_reads_the_trigger_key_given_as_a_string():
    workflow = Workflow.load(TEXT.replace("\non:", '\n"on":'))

    assert workflow.triggers == {"push": {"branches": ["ci-experiment/**"]}}


def test_dumping_writes_the_trigger_key_as_on():
    dumped = Workflow.load(TEXT).dump()

    assert "\non:\n" in dumped
    assert "true:" not in dumped
    assert "'on':" not in dumped


def test_dumping_keeps_job_and_step_order():
    dumped = Workflow.load(TEXT).dump()

    assert dumped.index("zeta:") < dumped.index("alpha:")
    assert dumped.index("name: Second") < dumped.index("name: First")


def test_dumping_writes_multi_line_strings_as_literal_blocks():
    dumped = Workflow.load(TEXT).dump()

    assert "run: |" in dumped


def test_a_dumped_workflow_round_trips():
    workflow = Workflow.load(TEXT)

    assert Workflow.load(workflow.dump()) == workflow


def test_a_string_valued_on_elsewhere_round_trips_as_a_string():
    workflow = Workflow.load(TEXT.replace("echo four", "'on'"))

    assert Workflow.load(workflow.dump()) == workflow


def test_a_python_object_tag_is_rejected():
    text = TEXT + "extra: !!python/object:os.system {}\n"

    with pytest.raises(UnreadableWorkflowError):
        Workflow.load(text)


@pytest.mark.parametrize("text", ["jobs: [", "- a list\n", "just text\n"])
def test_text_that_is_not_a_workflow_mapping_is_rejected(text):
    with pytest.raises(UnreadableWorkflowError):
        Workflow.load(text)
