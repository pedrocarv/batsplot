"""Lazy PyTecplot reader backend."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

import numpy as np

from batsplot.config import Config
from batsplot.model import Dataset, Zone
from batsplot.variables import unit_from_name


class PyTecplotBackend:
    """Read Tecplot PLT data without exposing Tecplot objects to callers."""

    @staticmethod
    def _import_tecplot() -> Any:
        try:
            import tecplot as tp
        except ImportError as exc:
            raise ImportError(
                "Reading binary .plt files requires PyTecplot and a working Tecplot 360 "
                "runtime. Install batsplot[tecplot] and configure Tecplot's environment."
            ) from exc
        return tp

    @staticmethod
    def _dimensions(zone: Any) -> tuple[int, ...] | None:
        try:
            dimensions = tuple(int(value) for value in zone.dimensions)
        except Exception:
            return None
        return dimensions if dimensions and np.prod(dimensions) == zone.num_points else None

    @staticmethod
    def _connectivity(zone: Any) -> np.ndarray | None:
        try:
            connectivity = np.asarray(zone.nodemap[:], dtype=np.int64)
        except Exception:
            return None
        return connectivity if connectivity.ndim == 2 else None

    @staticmethod
    def _value_location(zone: Any, variable: Any, size: int) -> str:
        try:
            location = str(zone.values(variable).location).lower()
            if "cell" in location:
                return "cell"
            if "nodal" in location:
                return "nodal"
        except Exception:
            pass
        try:
            if size == int(zone.num_elements) and size != int(zone.num_points):
                return "cell"
        except Exception:
            pass
        return "nodal"

    def read(
        self,
        path: Path,
        *,
        zone: int | str | None,
        variables: Sequence[str] | None,
        include_connectivity: bool,
        config: Config,
        section: str | None,
    ) -> Dataset:
        tp = self._import_tecplot()
        requested = None if variables is None else {config.source_name(name) for name in variables}
        try:
            raw = tp.data.load_tecplot(
                str(path.resolve()),
                read_data_option=tp.constant.ReadDataOption.Replace,
                variables=requested,
            )
        except Exception as exc:
            if "Failed to load Tecplot 360 libraries" in str(exc):
                raise RuntimeError(
                    "PyTecplot is installed, but the Tecplot 360 runtime libraries are not "
                    "available. Run Python through Tecplot's tec360-env or configure a "
                    "subprocess conversion environment."
                ) from exc
            raise

        raw_zones = list(raw.zones())
        if zone is None:
            selected = raw_zones
        elif isinstance(zone, int):
            selected = [raw_zones[zone]]
        else:
            selected = [next(item for item in raw_zones if item.name == zone)]

        result_zones: list[Zone] = []
        variable_objects = list(raw.variables())
        for raw_zone in selected:
            dimensions = self._dimensions(raw_zone)
            arrays: dict[str, np.ndarray] = {}
            original_names: dict[str, str] = {}
            units: dict[str, str] = {}
            value_locations: dict[str, str] = {}
            for variable in variable_objects:
                canonical = config.canonical_name(variable.name)
                values = np.array(raw_zone.values(variable).as_numpy_array(), copy=True)
                location = self._value_location(raw_zone, variable, values.size)
                if dimensions is not None:
                    shape = (
                        tuple(max(size - 1, 1) for size in dimensions)
                        if location == "cell"
                        else dimensions
                    )
                    if int(np.prod(shape)) == values.size:
                        values = values.reshape(shape, order="F")
                arrays[canonical] = values
                value_locations[canonical] = location
                original_names[canonical] = variable.name
                unit = unit_from_name(variable.name)
                if unit is not None:
                    units[canonical] = unit

            if section is not None and section in config.sections:
                for source_name in config.section(section).flip:
                    canonical = config.canonical_name(source_name)
                    if canonical in arrays:
                        arrays[canonical] = -arrays[canonical]

            result_zones.append(
                Zone(
                    name=raw_zone.name,
                    arrays=arrays,
                    connectivity=(
                        self._connectivity(raw_zone) if include_connectivity else None
                    ),
                    dimensions=dimensions,
                    zone_type=str(raw_zone.zone_type),
                    original_names=original_names,
                    units=units,
                    value_locations=value_locations,
                )
            )

        return Dataset(
            path=path,
            title=raw.title,
            zones=tuple(result_zones),
            section=section,
            metadata={"backend": "pytecplot"},
        )
