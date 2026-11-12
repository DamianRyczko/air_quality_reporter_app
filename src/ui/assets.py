"""Bundled images as data URIs, so components can place them in plain HTML."""

import base64
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "assets"
PIXEL = ROOT / "pixel"


@cache
def _uri(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def pixel(name: str) -> str:
    """A sprite from assets/pixel/, or an empty string if it has not been generated."""
    path = PIXEL / f"{name}.png"
    return _uri(path) if path.exists() else ""
