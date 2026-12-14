"""Shared replay values and adapter contract."""

from pathlib import Path


def resource(relative):
    package = Path(__file__).resolve().parent
    # Checkout wrappers and Actions keep the public schemas at repository level.
    root = package.parents[1] if package.parent.name == "src" else package
    return root / relative
