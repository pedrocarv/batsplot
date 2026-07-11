"""Backend-independent derived-variable helpers."""

from __future__ import annotations

from typing import Sequence

import numpy as np

from batsplot.config import Config, coerce_config
from batsplot.model import Dataset, Zone


def vector_magnitude(*components: np.ndarray) -> np.ndarray:
    """Return the Euclidean magnitude of equally shaped vector components."""
    if not components:
        raise ValueError("vector_magnitude requires at least one component")
    arrays = [np.asarray(component, dtype=float) for component in components]
    shape = arrays[0].shape
    if any(array.shape != shape for array in arrays[1:]):
        raise ValueError("All vector components must have the same shape")
    squared = np.zeros(shape, dtype=float)
    for array in arrays:
        np.add(squared, array * array, out=squared)
    np.sqrt(squared, out=squared)
    return squared


def mass_density_to_number_density(
    mass_density: np.ndarray,
    mass_amu: float,
) -> np.ndarray:
    """Convert ``amu/cm^3`` mass density to ``cm^-3`` number density."""
    if not np.isfinite(mass_amu) or mass_amu <= 0:
        raise ValueError("mass_amu must be a positive finite value")
    return np.asarray(mass_density, dtype=float) / mass_amu


def _replace_zone(dataset: Dataset, selected: Zone, replacement: Zone) -> Dataset:
    zones = tuple(replacement if zone is selected else zone for zone in dataset.zones)
    return Dataset(
        path=dataset.path,
        title=dataset.title,
        zones=zones,
        section=dataset.section,
        metadata=dataset.metadata,
    )


def _with_variable(
    dataset: Dataset,
    name: str,
    values: np.ndarray,
    *,
    zone: int | str,
    unit: str | None,
    original_name: str,
    value_location: str,
) -> Dataset:
    selected = dataset.zone(zone)
    arrays = dict(selected.arrays)
    arrays[name] = np.asarray(values)
    original_names = dict(selected.original_names)
    original_names[name] = original_name
    units = dict(selected.units)
    if unit is None:
        units.pop(name, None)
    else:
        units[name] = unit
    value_locations = dict(selected.value_locations)
    value_locations[name] = value_location
    replacement = Zone(
        name=selected.name,
        arrays=arrays,
        connectivity=selected.connectivity,
        dimensions=selected.dimensions,
        zone_type=selected.zone_type,
        original_names=original_names,
        units=units,
        value_locations=value_locations,
    )
    return _replace_zone(dataset, selected, replacement)


def derive_vector_magnitude(
    dataset: Dataset,
    name: str,
    components: Sequence[str],
    *,
    zone: int | str = 0,
    unit: str | None = None,
) -> Dataset:
    """Return a dataset with a vector magnitude added to one zone."""
    if not components:
        raise ValueError("components must contain at least one variable name")
    selected = dataset.zone(zone)
    locations = {selected.location(component) for component in components}
    if len(locations) != 1:
        raise ValueError("Vector components must use the same value location")
    values = vector_magnitude(*(selected[component] for component in components))
    if unit is None:
        component_units = [selected.units.get(component) for component in components]
        distinct_units = set(component_units)
        unit = (
            component_units[0]
            if None not in distinct_units and len(distinct_units) == 1
            else None
        )
    return _with_variable(
        dataset,
        name,
        values,
        zone=zone,
        unit=unit,
        original_name=f"magnitude({', '.join(components)})",
        value_location=locations.pop(),
    )


def derive_number_density(
    dataset: Dataset,
    species: str,
    *,
    zone: int | str = 0,
    config: Config | None = None,
    source: str | None = None,
    name: str | None = None,
) -> Dataset:
    """Return a dataset with one species number density in ``cm^-3``."""
    config = coerce_config(config)
    try:
        species_spec = config.species[species]
    except KeyError as exc:
        raise KeyError(
            f"Species {species!r} is not configured. Available: "
            f"{', '.join(config.species)}"
        ) from exc
    source = source or f"density.{species}"
    name = name or f"number_density.{species}"
    selected = dataset.zone(zone)
    values = mass_density_to_number_density(selected[source], species_spec.mass_amu)
    return _with_variable(
        dataset,
        name,
        values,
        zone=zone,
        unit="cm^-3",
        original_name=f"number_density({selected.original_names.get(source, source)})",
        value_location=selected.location(source),
    )


__all__ = [
    "derive_number_density",
    "derive_vector_magnitude",
    "mass_density_to_number_density",
    "vector_magnitude",
]
