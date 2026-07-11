"""Portable, versioned serialization for normalized batsplot datasets."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
from typing import Sequence

import numpy as np

from batsplot.config import Config
from batsplot.model import Dataset, Zone


CACHE_SCHEMA_VERSION = 3


def cache_path(
    source: str | Path,
    *,
    cache_dir: str | Path,
    zone: int | str | None,
    variables: Sequence[str] | None,
    include_connectivity: bool,
    config: Config,
) -> Path:
    """Return a deterministic cache path that changes when the source changes."""
    source = Path(source).resolve()
    try:
        stat = source.stat()
        fingerprint = {"size": stat.st_size, "mtime_ns": stat.st_mtime_ns}
    except FileNotFoundError:
        fingerprint = {"size": None, "mtime_ns": None}
    identity = {
        "schema": CACHE_SCHEMA_VERSION,
        "source": str(source),
        "fingerprint": fingerprint,
        "zone": zone,
        "variables": list(variables) if variables is not None else None,
        "include_connectivity": include_connectivity,
        "config": config.to_mapping(),
    }
    digest = hashlib.sha256(
        json.dumps(identity, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:20]
    return Path(cache_dir) / f"{source.stem}-{digest}.npz"


def save_dataset(dataset: Dataset, path: str | Path) -> Path:
    """Save a normalized dataset without pickle or backend-specific objects."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, np.ndarray] = {}
    zones: list[dict[str, object]] = []

    for zone_index, zone in enumerate(dataset.zones):
        variables: list[dict[str, object]] = []
        for variable_index, (name, values) in enumerate(zone.arrays.items()):
            key = f"zone_{zone_index}_variable_{variable_index}"
            payload[key] = np.asarray(values)
            variables.append(
                {
                    "name": name,
                    "source_name": zone.original_names.get(name, name),
                    "unit": zone.units.get(name),
                    "value_location": zone.value_locations.get(name, "nodal"),
                    "key": key,
                }
            )
        connectivity_key = None
        if zone.connectivity is not None:
            connectivity_key = f"zone_{zone_index}_connectivity"
            payload[connectivity_key] = np.asarray(zone.connectivity, dtype=np.int64)
        zones.append(
            {
                "name": zone.name,
                "zone_type": zone.zone_type,
                "dimensions": list(zone.dimensions) if zone.dimensions else None,
                "connectivity_key": connectivity_key,
                "variables": variables,
            }
        )

    metadata = {
        "schema_version": CACHE_SCHEMA_VERSION,
        "source_path": str(dataset.path),
        "title": dataset.title,
        "section": dataset.section,
        "metadata": dict(dataset.metadata),
        "zones": zones,
    }
    payload["__metadata__"] = np.frombuffer(
        json.dumps(metadata, default=str, separators=(",", ":")).encode("utf-8"),
        dtype=np.uint8,
    )

    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".npz", delete=False) as stream:
        temporary = Path(stream.name)
        np.savez_compressed(stream, **payload)
    temporary.replace(path)
    return path


def load_dataset(path: str | Path) -> Dataset:
    """Load a dataset produced by :func:`save_dataset`."""
    path = Path(path)
    with np.load(path, allow_pickle=False) as payload:
        metadata = json.loads(payload["__metadata__"].tobytes().decode("utf-8"))
        schema_version = metadata.get("schema_version")
        if schema_version not in {1, 2, CACHE_SCHEMA_VERSION}:
            raise ValueError(
                f"Unsupported batsplot cache schema {schema_version!r}; "
                f"supported versions are 1, 2, and {CACHE_SCHEMA_VERSION}"
            )
        zones: list[Zone] = []
        for zone_info in metadata["zones"]:
            arrays = {
                variable["name"]: np.array(payload[variable["key"]], copy=True)
                for variable in zone_info["variables"]
            }
            original_names = {
                variable["name"]: variable["source_name"]
                for variable in zone_info["variables"]
            }
            units = {
                variable["name"]: variable["unit"]
                for variable in zone_info["variables"]
                if variable.get("unit") is not None
            }
            value_locations = {
                variable["name"]: variable.get("value_location", "nodal")
                for variable in zone_info["variables"]
            }
            connectivity_key = zone_info["connectivity_key"]
            connectivity = (
                np.array(payload[connectivity_key], copy=True)
                if connectivity_key is not None
                else None
            )
            dimensions = zone_info["dimensions"]
            zones.append(
                Zone(
                    name=zone_info["name"],
                    arrays=arrays,
                    connectivity=connectivity,
                    dimensions=tuple(dimensions) if dimensions else None,
                    zone_type=zone_info["zone_type"],
                    original_names=original_names,
                    units=units,
                    value_locations=value_locations,
                )
            )
    return Dataset(
        path=Path(metadata["source_path"]),
        title=metadata["title"],
        zones=tuple(zones),
        section=metadata["section"],
        metadata=metadata["metadata"],
    )
