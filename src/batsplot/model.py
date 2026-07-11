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
    value_locations: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "arrays", MappingProxyType(dict(self.arrays)))
        object.__setattr__(self, "original_names", MappingProxyType(dict(self.original_names)))
        object.__setattr__(self, "units", MappingProxyType(dict(self.units)))
        locations = {
            name: self.value_locations.get(name, "nodal").lower()
            for name in self.arrays
        }
        invalid = sorted(set(locations.values()) - {"nodal", "cell"})
        if invalid:
            raise ValueError(
                "value_locations must contain only 'nodal' or 'cell'; got "
                + ", ".join(invalid)
            )
        object.__setattr__(self, "value_locations", MappingProxyType(locations))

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

    @property
    def is_ordered(self) -> bool:
        return self.dimensions is not None

    @property
    def spatial_dimension(self) -> int:
        """Return the topological dimension implied by the zone geometry."""
        if self.dimensions is not None:
            return sum(size > 1 for size in self.dimensions)
        zone_type = self.zone_type.lower()
        if "brick" in zone_type or "tetra" in zone_type:
            return 3
        if "triangle" in zone_type or "quad" in zone_type:
            return 2
        if self.connectivity is None:
            return 0
        nodes_per_element = self.connectivity.shape[1]
        if nodes_per_element in {3, 4}:
            # Four-node elements may be either quads or tetrahedra.
            return 3 if "tetra" in zone_type else 2
        return 3 if nodes_per_element == 8 else 0

    def location(self, variable: str) -> str:
        """Return ``"nodal"`` or ``"cell"`` for a normalized variable."""
        if variable not in self.arrays:
            raise KeyError(
                f"Variable {variable!r} not found. Available: {', '.join(self.variables)}"
            )
        return self.value_locations[variable]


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
