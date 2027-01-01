"""The fastest safe YAML loader and dumper that PyYAML was built with."""

from typing import TYPE_CHECKING, Any

import yaml

if TYPE_CHECKING:
    from yaml import SafeDumper, SafeLoader
else:
    try:
        from yaml import CSafeDumper as SafeDumper
        from yaml import CSafeLoader as SafeLoader
    except ImportError:
        from yaml import SafeDumper, SafeLoader

__all__ = ["SafeDumper", "load_yaml"]


def load_yaml(text: str) -> Any:  # noqa: ANN401
    """Read one document of plain YAML types."""
    return yaml.load(text, Loader=SafeLoader)
