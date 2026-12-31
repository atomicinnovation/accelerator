"""Reading YAML with the fastest safe loader PyYAML was built with."""

from typing import Any

import yaml

try:
    from yaml import CSafeLoader as SafeLoader
except ImportError:
    from yaml import SafeLoader


def load_yaml(text: str) -> Any:  # noqa: ANN401
    """Read one document of plain YAML types."""
    return yaml.load(text, Loader=SafeLoader)
