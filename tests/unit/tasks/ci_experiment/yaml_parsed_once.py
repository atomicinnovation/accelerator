import functools
import pickle
from typing import Any

from tasks.ci_experiment.yaml_documents import load_yaml


def load_yaml_parsed_once(text: str) -> Any:
    """Read the document as `load_yaml` does, into a copy of its own."""
    return pickle.loads(_pickled_document(text))


@functools.cache
def _pickled_document(text: str) -> bytes:
    return pickle.dumps(load_yaml(text))
