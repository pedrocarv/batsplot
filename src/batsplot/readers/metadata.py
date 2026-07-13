"""Backend-neutral metadata returned by :func:`batsplot.inspect`."""

from __future__ import annotations

from dataclasses import dataclass

from batsplot.variables import unit_from_name


@dataclass(frozen=True, slots=True)
class ZoneInfo:
    index: int
    name: str
    num_points: int
    num_elements: int
    zone_type: str
    value_locations: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class FileInfo:
    title: str
    variables: tuple[str, ...]
    zones: tuple[ZoneInfo, ...]

    @property
    def units(self) -> dict[str, str]:
        """Units inferred from bracketed variable names."""
        return {
            name: unit
            for name in self.variables
            if (unit := unit_from_name(name)) is not None
        }
