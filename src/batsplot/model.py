"""Backend-independent data objects returned by batsplot."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

import numpy as np
from numpy.typing import NDArray


Array = NDArray[np.generic]


@dataclass(frozen=True, slots=True)
class Zone:
    name: str
    arrays: Mapping[str, Array]
    connectivity: NDArray[np.integer] | None = None
    dimensions: tuple[int, ...] | None = None
    zone_type: str = "unknown"
    original_names: Mapping[str, str] = field(default_factory=dict)
    units: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "arrays", MappingProxyType(dict(self.arrays)))
        object.__setattr__(self, "original_names", MappingProxyType(dict(self.original_names)))
        object.__setattr__(self, "units", MappingProxyType(dict(self.units)))

    @property
    def variables(self) -> tuple[str, ...]:
        return tuple(self.arrays)

    def __getitem__(self, variable: str) -> Array:
        try:
            return self.arrays[variable]
        except KeyError as exc:
            raise KeyError(
                f"Variable {variable!r} not found. Available: {', '.join(self.variables)}"
            ) from exc


@dataclass(frozen=True, slots=True)
class Dataset:
    path: Path
    title: str
    zones: tuple[Zone, ...]
    section: str | None = None
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))

    @property
    def variables(self) -> tuple[str, ...]:
        return self.zones[0].variables if self.zones else ()

    def zone(self, selector: int | str = 0) -> Zone:
        if isinstance(selector, int):
            return self.zones[selector]
        for zone in self.zones:
            if zone.name == selector:
                return zone
        raise KeyError(f"Zone {selector!r} not found")
