import runpy

import pytest
import yaml

from tasks.ci_experiment import yaml_documents
from tasks.ci_experiment.yaml_documents import load_yaml
from tasks.shared.paths import REPO_ROOT

_WORKFLOWS = sorted((REPO_ROOT / ".github").rglob("*.yml"))


@pytest.fixture
def without_libyaml(monkeypatch):
    monkeypatch.delattr(yaml, "CSafeLoader")
    monkeypatch.delattr(yaml, "CSafeDumper")
    return runpy.run_path(yaml_documents.__file__)


def test_libyaml_reads_the_documents():
    assert yaml_documents.SafeLoader is yaml.CSafeLoader


def test_without_libyaml_the_python_loader_reads_them(without_libyaml):
    assert without_libyaml["SafeLoader"] is yaml.SafeLoader
    assert without_libyaml["load_yaml"]("on: push") == {True: "push"}


def test_libyaml_writes_the_documents():
    assert yaml_documents.SafeDumper is yaml.CSafeDumper


def test_without_libyaml_the_python_dumper_writes_them(without_libyaml):
    assert without_libyaml["SafeDumper"] is yaml.SafeDumper


@pytest.mark.parametrize("path", _WORKFLOWS, ids=lambda path: path.name)
def test_both_loaders_read_a_workflow_alike(path):
    text = path.read_text()

    assert load_yaml(text) == yaml.safe_load(text)


@pytest.mark.parametrize("text", ["a: [", "!!python/name:os.system x"])
def test_a_document_that_is_no_safe_yaml_is_refused(text):
    with pytest.raises(yaml.YAMLError):
        load_yaml(text)
