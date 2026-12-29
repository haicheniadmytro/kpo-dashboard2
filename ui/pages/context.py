"""Shared context passed from the Streamlit entry point to tab renderers."""

from collections.abc import Mapping, MutableMapping
from typing import Any


class PageContext:
    """Snapshot of values prepared by app.py for the current Streamlit rerun.

    The bind method is a compatibility bridge that lets the extracted tab bodies
    keep their existing variable references while avoiding imports from app.py.
    It intentionally excludes module dunder attributes.
    """

    def __init__(self, namespace: Mapping[str, Any]) -> None:
        self._values = {
            name: value
            for name, value in namespace.items()
            if not name.startswith("__")
        }

    def bind(self, target: MutableMapping[str, Any]) -> None:
        target.update(self._values)
