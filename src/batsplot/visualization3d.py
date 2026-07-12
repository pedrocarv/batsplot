"""Optional PyVista-powered visualization of three-dimensional datasets."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from batsplot.config import Config, coerce_config
from batsplot.model import Dataset, Zone
from batsplot.styles import FieldlineStyle, Plot3DStyle, PlotStyle


_FIELD_VECTOR = "__batsplot_magnetic_field__"
_FIELD_DIRECTION = "__batsplot_magnetic_direction__"
_AXES = {"x": 0, "y": 1, "z": 2}


def _pyvista():
    try:
        import pyvista as pv
    except ImportError as exc:
        raise ImportError(
            "3-D visualization requires PyVista. Install it with "
            "`pip install \"batsplot[visualization3d]\"`."
        ) from exc
    return pv


def _selected_zone(dataset: Dataset, selector: int | str) -> Zone:
    zone = dataset.zone(selector)
    if zone.spatial_dimension != 3:
        raise ValueError(
            f"Zone {zone.name!r} is {zone.spatial_dimension}-D; "
            "3-D visualization requires a three-dimensional zone"
        )
    if zone.connectivity is None:
        raise ValueError(
            "3-D visualization requires element connectivity; reread the file with "
            "include_connectivity=True"
        )
    return zone


def _section(dataset: Dataset, config: Config):
    name = dataset.section if dataset.section in config.sections else "3d"
    return config.section(name)


def _coordinate_names(dataset: Dataset, config: Config) -> tuple[str, str, str]:
    section = _section(dataset, config)
    if len(section.coordinates) != 3:
        raise ValueError("The configured 3-D section must define three coordinates")
    return tuple(config.canonical_name(name) for name in section.coordinates)  # type: ignore[return-value]


def _build_mesh(
    dataset: Dataset,
    *,
    zone: int | str = 0,
    config: Config | str | Path | None = None,
):
    """Convert one normalized finite-element zone to a PyVista grid."""
    pv = _pyvista()
    resolved_config = coerce_config(config)
    selected = _selected_zone(dataset, zone)
    coordinate_names = _coordinate_names(dataset, resolved_config)
    try:
        coordinates = [np.asarray(selected[name], dtype=float).ravel() for name in coordinate_names]
    except KeyError as exc:
        raise ValueError(
            "The 3-D coordinate variables were not loaded; reread the file with its "
            "configured X, Y, and Z coordinates"
        ) from exc
    if len({values.size for values in coordinates}) != 1:
        raise ValueError("The 3-D coordinate arrays must have identical lengths")
    points = np.column_stack(coordinates)
    connectivity = np.ascontiguousarray(selected.connectivity, dtype=np.int64)
    nodes_per_cell = connectivity.shape[1]
    zone_type = selected.zone_type.lower()
    if nodes_per_cell == 8 and "brick" in zone_type:
        cell_type = pv.CellType.HEXAHEDRON
    elif nodes_per_cell == 4 and "tetra" in zone_type:
        cell_type = pv.CellType.TETRA
    else:
        raise ValueError(
            "3-D visualization currently supports FEBrick and FETetrahedron zones; "
            f"got {selected.zone_type!r} with {nodes_per_cell} nodes per element"
        )

    if hasattr(pv.CellArray, "from_regular_cells"):
        cells = pv.CellArray.from_regular_cells(connectivity, deep=False)
    else:  # pragma: no cover - compatibility with the minimum supported PyVista
        legacy = np.empty((len(connectivity), nodes_per_cell + 1), dtype=np.int64)
        legacy[:, 0] = nodes_per_cell
        legacy[:, 1:] = connectivity
        cells = legacy.ravel()
    cell_types = np.full(len(connectivity), cell_type, dtype=np.uint8)
    mesh = pv.UnstructuredGrid(cells, cell_types, points)

    coordinate_set = set(coordinate_names)
    for name, values in selected.arrays.items():
        if name in coordinate_set:
            continue
        array = np.asarray(values).ravel()
        location = selected.location(name)
        expected = mesh.n_points if location == "nodal" else mesh.n_cells
        if array.size != expected:
            raise ValueError(
                f"Variable {name!r} is marked {location} but contains {array.size} values; "
                f"expected {expected}"
            )
        if location == "nodal":
            mesh.point_data[name] = array
        else:
            mesh.cell_data[name] = array

    field_names = _section(dataset, resolved_config).field
    if field_names:
        canonical = tuple(resolved_config.canonical_name(name) for name in field_names)
        if all(name in selected.arrays for name in canonical):
            locations = {selected.location(name) for name in canonical}
            if len(locations) != 1:
                raise ValueError("Magnetic-field components must share one value location")
            vectors = np.column_stack(
                [np.asarray(selected[name], dtype=float).ravel() for name in canonical]
            )
            target = mesh.point_data if locations == {"nodal"} else mesh.cell_data
            target[_FIELD_VECTOR] = vectors
    return mesh


def _scene(
    dataset: Dataset,
    *,
    zone: int | str,
    config: Config | str | Path | None,
    style: Plot3DStyle,
    plotter: Any | None,
):
    """Return a configured plotter and a plotter-scoped cached source mesh."""
    pv = _pyvista()
    created = plotter is None
    if created:
        plotter = pv.Plotter(window_size=style.window_size)
        plotter.set_background(style.background)
        if style.show_axes:
            plotter.add_axes()
        if style.reference_body:
            body = pv.Sphere(radius=style.reference_radius)
            plotter.add_mesh(body, color="gray", smooth_shading=True, name="batsplot-reference-body")
        plotter.camera_position = style.camera_position

    cache = getattr(plotter, "_batsplot_mesh_cache", None)
    if cache is None:
        cache = {}
        setattr(plotter, "_batsplot_mesh_cache", cache)
    key = (id(dataset), str(zone), id(config) if isinstance(config, Config) else str(config))
    if key not in cache:
        cache[key] = _build_mesh(dataset, zone=zone, config=config)
    return plotter, cache[key], created


def _variable_mesh(mesh, variable: str):
    if variable in mesh.point_data:
        return mesh
    if variable in mesh.cell_data:
        return mesh.cell_data_to_point_data(pass_cell_data=True)
    available = sorted(set(mesh.point_data) | set(mesh.cell_data))
    raise KeyError(f"Variable {variable!r} not found. Available: {', '.join(available)}")


def _scalar_options(mesh, variable: str, style: Plot3DStyle) -> dict[str, object]:
    values = np.asarray(mesh[variable], dtype=float).ravel()
    finite = values[np.isfinite(values)]
    if not finite.size:
        raise ValueError(f"Variable {variable!r} contains no finite values")
    use_log = style.scale == "log" or (style.scale == "auto" and finite.min() > 0)
    if use_log and not np.any(finite > 0):
        raise ValueError(f"Logarithmic rendering requires positive {variable!r} values")
    clim = style.clim
    if clim is None:
        visible = finite[finite > 0] if use_log else finite
        clim = (float(visible.min()), float(visible.max()))
    return {"cmap": style.cmap, "clim": clim, "log_scale": use_log}


def _require_field(mesh):
    if _FIELD_VECTOR not in mesh.point_data:
        if _FIELD_VECTOR in mesh.cell_data:
            mesh = mesh.cell_data_to_point_data(pass_cell_data=True)
        else:
            raise ValueError(
                "Magnetic-field components were not loaded; reread with include_field=True"
            )
    return mesh
