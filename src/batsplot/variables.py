"""Variable-name and unit helpers."""

from __future__ import annotations

import re


def unit_from_name(name: str) -> str | None:
    """Extract a trailing bracketed unit from a Tecplot variable name."""
    match = re.search(r"\[([^]]+)]\s*$", name)
    return match.group(1).strip() if match else None

