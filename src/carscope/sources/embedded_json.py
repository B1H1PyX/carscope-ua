"""Both marketplaces render search pages on the server and embed the state as JSON."""

from __future__ import annotations

import json
import re
from typing import Any

from carscope.sources.base import ParseError

_DECODER = json.JSONDecoder()


def object_after(html: str, marker: str) -> Any:
    """Decode the JSON value that follows ``marker`` (e.g. ``window.__PINIA__ = ``)."""
    start = html.find(marker)
    if start < 0:
        raise ParseError(f"marker {marker!r} not found")
    try:
        value, _ = _DECODER.raw_decode(html, start + len(marker))
    except json.JSONDecodeError as exc:
        raise ParseError(f"invalid JSON after {marker!r}: {exc}") from exc
    return value


def string_encoded_object(html: str, variable: str) -> Any:
    """Decode ``window.X = "<json escaped as a JS string>";``."""
    match = re.search(rf'window\.{re.escape(variable)}\s*=\s*"((?:[^"\\]|\\.)*)"', html, re.S)
    if match is None:
        raise ParseError(f"window.{variable} not found")
    try:
        return json.loads(json.loads(f'"{match.group(1)}"'))
    except json.JSONDecodeError as exc:
        raise ParseError(f"window.{variable} is not valid JSON: {exc}") from exc
