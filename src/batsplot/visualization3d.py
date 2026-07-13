"""Optional PyVista-powered visualization of three-dimensional datasets."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence
import warnings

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
    return tuple(  # type: ignore[return-value]
        config.canonical_name(name) for name in section.coordinates
    )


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
        coordinate_arrays = [np.asarray(selected[name]).ravel() for name in coordinate_names]
    except KeyError as exc:
        raise ValueError(
            "The 3-D coordinate variables were not loaded; reread the file with its "
            "configured X, Y, and Z coordinates"
        ) from exc
    if len({values.size for values in coordinate_arrays}) != 1:
        raise ValueError("The 3-D coordinate arrays must have identical lengths")
    # Rendering does not benefit from float64 coordinates, and filling the compact
    # array column-by-column avoids a second full-size coordinate temporary.
    points = np.empty((coordinate_arrays[0].size, 3), dtype=np.float32)
    for index, values in enumerate(coordinate_arrays):
        points[:, index] = values

    connectivity = np.ascontiguousarray(selected.connectivity, dtype=pv.ID_TYPE)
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

    cell_types = np.full(len(connectivity), cell_type, dtype=np.uint8)
    if hasattr(pv.CellArray, "from_regular_cells"):
        cells = pv.CellArray.from_regular_cells(connectivity, deep=False)
        # Set the modern offsets/connectivity representation directly. Passing the
        # legacy flattened cell array to UnstructuredGrid duplicates hundreds of
        # MiB for representative BATS-R-US meshes.
        from vtkmodules.util.numpy_support import numpy_to_vtk

        mesh = pv.UnstructuredGrid()
        mesh.SetPoints(pv.vtk_points(points, deep=False))
        mesh.SetCells(numpy_to_vtk(cell_types, deep=False), cells)
    else:  # pragma: no cover - compatibility with older PyVista releases
        legacy = np.empty((len(connectivity), nodes_per_cell + 1), dtype=np.int64)
        legacy[:, 0] = nodes_per_cell
        legacy[:, 1:] = connectivity
        mesh = pv.UnstructuredGrid(legacy.ravel(), cell_types, points)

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
    mesh._batsplot_field_components = (
        tuple(resolved_config.canonical_name(name) for name in field_names)
        if field_names
        else ()
    )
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
            plotter.add_axes(color=style.foreground)
        if style.reference_body:
            body = pv.Sphere(radius=style.reference_radius)
            plotter.add_mesh(
                body,
                color="gray",
                smooth_shading=True,
                name="batsplot-reference-body",
                render=False,
            )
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
    if _FIELD_VECTOR not in mesh.point_data and _FIELD_VECTOR not in mesh.cell_data:
        components = getattr(mesh, "_batsplot_field_components", ())
        if len(components) == 3:
            point_components = all(name in mesh.point_data for name in components)
            cell_components = all(name in mesh.cell_data for name in components)
            loaded_locations = {
                "point" if name in mesh.point_data else "cell"
                for name in components
                if name in mesh.point_data or name in mesh.cell_data
            }
            if len(loaded_locations) > 1:
                raise ValueError("Magnetic-field components must share one value location")
            if point_components or cell_components:
                source = mesh.point_data if point_components else mesh.cell_data
                vectors = np.empty((len(source[components[0]]), 3), dtype=np.float32)
                for index, name in enumerate(components):
                    vectors[:, index] = np.asarray(source[name]).ravel()
                source[_FIELD_VECTOR] = vectors
    if _FIELD_VECTOR not in mesh.point_data:
        if _FIELD_VECTOR in mesh.cell_data:
            mesh = mesh.cell_data_to_point_data(pass_cell_data=True)
        else:
            raise ValueError(
                "Magnetic-field components were not loaded; reread with include_field=True"
            )
    return mesh


def _plane(
    plane: str,
    value: float,
    origin: Sequence[float] | None,
    normal: Sequence[float] | None,
) -> tuple[np.ndarray, np.ndarray, tuple[np.ndarray, np.ndarray], tuple[str, str]]:
    if (origin is None) != (normal is None):
        raise ValueError("origin and normal must be provided together")
    if origin is not None and normal is not None:
        plane_origin = np.asarray(origin, dtype=float)
        plane_normal = np.asarray(normal, dtype=float)
        if plane_origin.shape != (3,) or plane_normal.shape != (3,):
            raise ValueError("origin and normal must each contain three values")
        magnitude = float(np.linalg.norm(plane_normal))
        if magnitude == 0:
            raise ValueError("normal must not be the zero vector")
        plane_normal /= magnitude
        reference = np.eye(3)[int(np.argmin(np.abs(plane_normal)))]
        basis_x = np.cross(plane_normal, reference)
        basis_x /= np.linalg.norm(basis_x)
        basis_y = np.cross(plane_normal, basis_x)
        return plane_origin, plane_normal, (basis_x, basis_y), ("Plane u [R]", "Plane v [R]")

    axis = plane.lower()
    if axis not in _AXES:
        raise ValueError("plane must be 'x', 'y', or 'z'")
    index = _AXES[axis]
    plane_origin = np.zeros(3)
    plane_origin[index] = value
    plane_normal = np.zeros(3)
    plane_normal[index] = 1.0
    if axis == "x":
        basis = (np.array((0.0, 1.0, 0.0)), np.array((0.0, 0.0, 1.0)))
        labels = ("Y [R]", "Z [R]")
    elif axis == "y":
        basis = (np.array((1.0, 0.0, 0.0)), np.array((0.0, 0.0, 1.0)))
        labels = ("X [R]", "Z [R]")
    else:
        basis = (np.array((1.0, 0.0, 0.0)), np.array((0.0, 1.0, 0.0)))
        labels = ("X [R]", "Y [R]")
    return plane_origin, plane_normal, basis, labels


def _slice_surface(mesh, variable: str, origin: np.ndarray, normal: np.ndarray):
    point_mesh = _variable_mesh(mesh, variable)
    surface = point_mesh.slice(normal=normal, origin=origin).triangulate()
    if surface.n_points == 0 or surface.n_cells == 0:
        raise ValueError("The requested plane does not intersect the 3-D mesh")
    if variable not in surface.point_data:
        raise ValueError(f"Slicing did not produce nodal values for {variable!r}")
    return surface


def _projected_coordinates(
    points: np.ndarray,
    origin: np.ndarray,
    basis: tuple[np.ndarray, np.ndarray],
) -> np.ndarray:
    relative = np.asarray(points) - origin
    return np.column_stack((relative @ basis[0], relative @ basis[1]))


def _slice_triangles(surface) -> np.ndarray:
    faces = np.asarray(surface.faces, dtype=np.int64)
    if faces.size % 4:
        raise ValueError("The extracted slice could not be triangulated")
    triangles = faces.reshape(-1, 4)
    if not np.all(triangles[:, 0] == 3):
        raise ValueError("The extracted slice contains non-triangular faces")
    return triangles[:, 1:]


def _add_slice_fieldlines(
    ax,
    surface,
    coordinates: np.ndarray,
    triangles: np.ndarray,
    basis: tuple[np.ndarray, np.ndarray],
    plane_origin: np.ndarray,
    plane_normal: np.ndarray,
    style: FieldlineStyle,
) -> None:
    import matplotlib.colors as mcolors
    import matplotlib.tri as mtri

    from batsplot.plotting import (
        _PreparedField,
        _draw_seeded_fieldlines,
        _smooth_regular_grid,
    )

    if _FIELD_VECTOR not in surface.point_data:
        raise ValueError(
            "Magnetic-field components were not loaded; reread with include_field=True"
        )
    vectors = np.asarray(surface.point_data[_FIELD_VECTOR], dtype=float)
    field_u = vectors @ basis[0]
    field_v = vectors @ basis[1]
    finite = (
        np.isfinite(coordinates).all(axis=1)
        & np.isfinite(field_u)
        & np.isfinite(field_v)
    )
    unique, inverse = np.unique(coordinates[finite], axis=0, return_inverse=True)
    if len(unique) < 3:
        raise ValueError("The slice contains fewer than three finite field points")

    def average_duplicates(values: np.ndarray) -> np.ndarray:
        totals = np.zeros(len(unique), dtype=float)
        counts = np.zeros(len(unique), dtype=np.int64)
        np.add.at(totals, inverse, values[finite])
        np.add.at(counts, inverse, 1)
        return totals / counts

    safe_u = average_duplicates(field_u)
    safe_v = average_duplicates(field_v)
    triangulation = mtri.Triangulation(unique[:, 0], unique[:, 1])
    flat_mask = mtri.TriAnalyzer(triangulation).get_flat_tri_mask(
        min_circle_ratio=1.0e-12
    )
    if flat_mask is not None:
        triangulation.set_mask(flat_mask)
    interpolate_u = mtri.LinearTriInterpolator(triangulation, safe_u)
    interpolate_v = mtri.LinearTriInterpolator(triangulation, safe_v)
    xi = np.linspace(
        float(coordinates[:, 0].min()),
        float(coordinates[:, 0].max()),
        style.grid_size,
    )
    yi = np.linspace(
        float(coordinates[:, 1].min()),
        float(coordinates[:, 1].max()),
        style.grid_size,
    )
    grid_x, grid_y = np.meshgrid(xi, yi)
    u = np.ma.filled(interpolate_u(grid_x, grid_y), np.nan)
    v = np.ma.filled(interpolate_v(grid_x, grid_y), np.nan)
    if style.smoothing:
        u = _smooth_regular_grid(u, style.smoothing)
        v = _smooth_regular_grid(v, style.smoothing)
    prepared = _PreparedField(xi=xi, yi=yi, u=u, v=v)

    distance = abs(float(np.dot(plane_origin, plane_normal)))
    seed_radius = np.sqrt(max(0.0, style.seed_radius**2 - distance**2))
    center = _projected_coordinates(
        np.zeros((1, 3)), plane_origin, basis
    )[0]
    if style.seed_count is not None and seed_radius > 0:
        angles = np.linspace(0, 2 * np.pi, style.seed_count, endpoint=False)
        starts = center + np.column_stack(
            (seed_radius * np.cos(angles), seed_radius * np.sin(angles))
        )
        _draw_seeded_fieldlines(
            ax,
            prepared,
            starts,
            color=mcolors.to_rgba(style.color, style.alpha),
            linewidth=style.linewidth,
            integration_step=style.integration_step,
            max_length=style.max_length,
        )
    else:
        ax.streamplot(
            xi,
            yi,
            u,
            v,
            density=style.density,
            color=mcolors.to_rgba(style.color, style.alpha),
            linewidth=style.linewidth,
            arrowstyle="-",
            broken_streamlines=True,
            integration_direction="both",
            zorder=3,
        )


def plot_slice(
    dataset: Dataset,
    variable: str,
    *,
    plane: str = "z",
    value: float = 0.0,
    origin: Sequence[float] | None = None,
    normal: Sequence[float] | None = None,
    zone: int | str = 0,
    config: Config | str | Path | None = None,
    fieldlines: bool = False,
    style: PlotStyle | None = None,
    fieldline_style: FieldlineStyle | None = None,
    title: str | None = None,
    colorbar_label: str | None = None,
):
    """Extract a plane from a 3-D mesh and render it as a Matplotlib plot."""
    import matplotlib.pyplot as plt
    import matplotlib.tri as mtri
    from matplotlib.patches import Circle

    from batsplot.plotting import _norm

    style = style or PlotStyle(limits=None)
    fieldline_style = fieldline_style or FieldlineStyle()
    plane_origin, plane_normal, basis, labels = _plane(plane, value, origin, normal)
    mesh = _build_mesh(dataset, zone=zone, config=config)
    if fieldlines:
        mesh = _require_field(mesh)
    surface = _slice_surface(mesh, variable, plane_origin, plane_normal)
    coordinates = _projected_coordinates(surface.points, plane_origin, basis)
    triangles = _slice_triangles(surface)
    values = np.asarray(surface.point_data[variable], dtype=float)
    triangulation = mtri.Triangulation(
        coordinates[:, 0], coordinates[:, 1], triangles
    )
    figure, ax = plt.subplots(figsize=style.figsize, constrained_layout=True)
    artist = ax.tripcolor(
        triangulation,
        np.ma.masked_invalid(values),
        shading="gouraud",
        cmap=style.cmap,
        norm=_norm(values, style.scale),
        rasterized=True,
    )
    if style.colorbar:
        unit = dataset.zone(zone).units.get(variable)
        label = colorbar_label or (f"{variable} [{unit}]" if unit else variable)
        figure.colorbar(artist, ax=ax, pad=0.02).set_label(label)
    ax.set(title=title or variable, xlabel=labels[0], ylabel=labels[1], aspect="equal")
    if style.limits is not None:
        ax.set_xlim(*style.limits)
        ax.set_ylim(*style.limits)

    if style.reference_body:
        center = _projected_coordinates(np.zeros((1, 3)), plane_origin, basis)[0]
        distance = abs(float(np.dot(plane_origin, plane_normal)))
        for radius in style.reference_radii:
            if distance < radius:
                section_radius = np.sqrt(radius**2 - distance**2)
                ax.add_patch(
                    Circle(
                        center,
                        section_radius,
                        facecolor="0.35",
                        edgecolor="white",
                        zorder=4,
                    )
                )
    if fieldlines:
        _add_slice_fieldlines(
            ax,
            surface,
            coordinates,
            triangles,
            basis,
            plane_origin,
            plane_normal,
            fieldline_style,
        )
    return figure, ax


def plot_slices3d(
    dataset: Dataset,
    variable: str,
    *,
    planes: Mapping[str, float] | None = None,
    opacity: float = 1.0,
    zone: int | str = 0,
    config: Config | str | Path | None = None,
    style: Plot3DStyle | None = None,
    plotter: Any | None = None,
):
    """Add axis-aligned scalar slices to a composable PyVista scene."""
    style = style or Plot3DStyle()
    requested = dict(planes or {"x": 0.0, "y": 0.0, "z": 0.0})
    if not requested:
        raise ValueError("planes must contain at least one slice")
    if not 0 <= opacity <= 1:
        raise ValueError("opacity must be between zero and one")
    invalid = sorted(set(requested) - set(_AXES))
    if invalid:
        raise ValueError(f"Unknown slice planes: {', '.join(invalid)}")
    plotter, source, _ = _scene(
        dataset, zone=zone, config=config, style=style, plotter=plotter
    )
    mesh = _variable_mesh(source, variable)
    scalar_options = _scalar_options(mesh, variable, style)
    for index, (axis, position) in enumerate(requested.items()):
        origin = np.zeros(3)
        normal = np.zeros(3)
        origin[_AXES[axis]] = float(position)
        normal[_AXES[axis]] = 1.0
        surface = _slice_surface(mesh, variable, origin, normal)
        plotter.add_mesh(
            surface,
            scalars=variable,
            opacity=opacity,
            show_scalar_bar=index == 0,
            scalar_bar_args={"title": variable, "color": style.foreground},
            name=f"batsplot-slice-{axis}",
            render=False,
            reset_camera=True,
            **scalar_options,
        )
    return plotter


def plot_isosurface(
    dataset: Dataset,
    variable: str,
    *,
    levels: float | Sequence[float],
    opacity: float = 0.65,
    zone: int | str = 0,
    config: Config | str | Path | None = None,
    style: Plot3DStyle | None = None,
    plotter: Any | None = None,
):
    """Add one or more scalar isosurfaces to a composable PyVista scene."""
    if not 0 <= opacity <= 1:
        raise ValueError("opacity must be between zero and one")
    requested = np.atleast_1d(np.asarray(levels, dtype=float))
    if requested.size == 0 or not np.isfinite(requested).all():
        raise ValueError("levels must contain at least one finite value")
    style = style or Plot3DStyle()
    plotter, source, _ = _scene(
        dataset, zone=zone, config=config, style=style, plotter=plotter
    )
    mesh = _variable_mesh(source, variable)
    values = np.asarray(mesh.point_data[variable], dtype=float)
    finite = values[np.isfinite(values)]
    outside = requested[(requested < finite.min()) | (requested > finite.max())]
    if outside.size:
        raise ValueError(
            f"Isosurface levels {outside.tolist()} are outside the finite "
            f"{variable!r} range {float(finite.min())}..{float(finite.max())}"
        )
    contours = mesh.contour(isosurfaces=requested, scalars=variable)
    if contours.n_points == 0:
        raise ValueError("The requested isosurface produced no geometry")
    plotter.add_mesh(
        contours,
        scalars=variable,
        opacity=opacity,
        smooth_shading=True,
        scalar_bar_args={"title": variable, "color": style.foreground},
        name=f"batsplot-isosurface-{variable}",
        render=False,
        reset_camera=True,
        **_scalar_options(mesh, variable, style),
    )
    return plotter


def _fibonacci_sphere(
    count: int, radius: float, center: Sequence[float]
) -> np.ndarray:
    if count <= 0:
        raise ValueError("seed_count must be positive")
    if radius <= 0:
        raise ValueError("seed_radius must be positive")
    center_array = np.asarray(center, dtype=float)
    if center_array.shape != (3,):
        raise ValueError("seed_center must contain three values")
    indices = np.arange(count, dtype=float) + 0.5
    z = 1.0 - 2.0 * indices / count
    radial = np.sqrt(np.maximum(0.0, 1.0 - z * z))
    golden_angle = np.pi * (3.0 - np.sqrt(5.0))
    azimuth = indices * golden_angle
    points = np.column_stack(
        (radial * np.cos(azimuth), radial * np.sin(azimuth), z)
    )
    return center_array + radius * points


def plot_fieldlines3d(
    dataset: Dataset,
    *,
    seed_count: int = 64,
    seed_radius: float = 2.5,
    seed_center: Sequence[float] = (0.0, 0.0, 0.0),
    max_length: float | None = None,
    line_width: float = 1.0,
    color: str = "black",
    tube_radius: float | None = None,
    zone: int | str = 0,
    config: Config | str | Path | None = None,
    style: Plot3DStyle | None = None,
    plotter: Any | None = None,
):
    """Trace magnetic field lines from a Fibonacci-distributed seed sphere."""
    if line_width <= 0:
        raise ValueError("line_width must be positive")
    if tube_radius is not None and tube_radius <= 0:
        raise ValueError("tube_radius must be positive or None")
    style = style or Plot3DStyle()
    plotter, source, _ = _scene(
        dataset, zone=zone, config=config, style=style, plotter=plotter
    )
    mesh = _require_field(source)
    vectors = np.asarray(mesh.point_data[_FIELD_VECTOR], dtype=np.float32)
    magnitude = np.linalg.norm(vectors, axis=1)
    direction = np.zeros_like(vectors)
    valid = np.isfinite(magnitude) & (magnitude > 0)
    direction[valid] = vectors[valid] / magnitude[valid, None]
    mesh.point_data[_FIELD_DIRECTION] = direction

    pv = _pyvista()
    seeds = pv.PolyData(_fibonacci_sphere(seed_count, seed_radius, seed_center))
    diagonal = float(mesh.length)
    limit = 2.0 * diagonal if max_length is None else float(max_length)
    if limit <= 0:
        raise ValueError("max_length must be positive or None")
    streamlines = mesh.streamlines_from_source(
        seeds,
        vectors=_FIELD_DIRECTION,
        integrator_type=45,
        integration_direction="both",
        initial_step_length=max(diagonal / 1000.0, 1.0e-6),
        min_step_length=max(diagonal / 10000.0, 1.0e-7),
        max_step_length=max(diagonal / 100.0, 1.0e-5),
        step_unit="l",
        max_steps=10000,
        terminal_speed=1.0e-12,
        compute_vorticity=False,
        max_length=limit,
    )
    if streamlines.n_points == 0:
        raise ValueError(
            "No magnetic field lines reached the mesh from the requested seed sphere"
        )
    rendered = streamlines.tube(radius=tube_radius) if tube_radius else streamlines
    plotter.add_mesh(
        rendered,
        color=color,
        line_width=line_width,
        render_lines_as_tubes=tube_radius is None,
        name="batsplot-fieldlines",
        render=False,
        reset_camera=True,
    )
    return plotter


def _volume_grid(mesh, variable: str, resolution: int, bounds: Sequence[float] | None):
    if resolution < 2:
        raise ValueError("resolution must be at least 2")
    if resolution > 256:
        warnings.warn(
            "Volume resolutions above 256 can require substantial memory",
            stacklevel=2,
        )
    source_bounds = np.asarray(mesh.bounds, dtype=float)
    requested = source_bounds if bounds is None else np.asarray(bounds, dtype=float)
    if requested.shape != (6,):
        raise ValueError("bounds must contain (xmin, xmax, ymin, ymax, zmin, zmax)")
    minimum = requested[[0, 2, 4]]
    maximum = requested[[1, 3, 5]]
    lengths = maximum - minimum
    if not np.isfinite(requested).all() or np.any(lengths <= 0):
        raise ValueError("bounds must be finite and have increasing axis limits")
    domain_minimum = source_bounds[[0, 2, 4]]
    domain_maximum = source_bounds[[1, 3, 5]]
    if np.any(minimum < domain_minimum) or np.any(maximum > domain_maximum):
        raise ValueError("volume bounds must lie within the 3-D mesh bounds")
    dimensions = np.maximum(
        2,
        np.rint((resolution - 1) * lengths / lengths.max()).astype(int) + 1,
    )
    spacing = lengths / (dimensions - 1)
    pv = _pyvista()
    image = pv.ImageData(
        dimensions=tuple(int(value) for value in dimensions),
        spacing=tuple(float(value) for value in spacing),
        origin=tuple(float(value) for value in minimum),
    )

    sampling_source = mesh.copy(deep=False)
    values = np.asarray(mesh.point_data[variable])
    sampling_source.clear_data()
    sampling_source.point_data[variable] = values
    sampled = image.sample(sampling_source, pass_cell_data=False)
    valid = np.asarray(sampled.point_data["vtkValidPointMask"], dtype=bool)
    sampled_values = np.asarray(sampled.point_data[variable], dtype=float).copy()
    sampled_values[~valid] = np.nan
    sampled.point_data[variable] = sampled_values
    return sampled


def plot_volume(
    dataset: Dataset,
    variable: str,
    *,
    resolution: int = 192,
    bounds: Sequence[float] | None = None,
    opacity: str | Sequence[float] = "sigmoid",
    threshold: float | None = None,
    zone: int | str = 0,
    config: Config | str | Path | None = None,
    style: Plot3DStyle | None = None,
    plotter: Any | None = None,
):
    """Resample a scalar onto a bounded uniform grid and volume-render it."""
    style = style or Plot3DStyle()
    plotter, source, _ = _scene(
        dataset, zone=zone, config=config, style=style, plotter=plotter
    )
    mesh = _variable_mesh(source, variable)
    sampled = _volume_grid(mesh, variable, resolution, bounds)
    if threshold is not None:
        values = np.asarray(sampled.point_data[variable], dtype=float).copy()
        values[values < threshold] = np.nan
        sampled.point_data[variable] = values
    pv = _pyvista()
    scalar_options = _scalar_options(sampled, variable, style)
    from matplotlib import colormaps
    from matplotlib.colors import LogNorm, Normalize

    clim = scalar_options["clim"]
    values = np.asarray(sampled.point_data[variable], dtype=float)
    valid = np.isfinite(values)
    render_values = values.copy()
    render_values[~valid] = clim[0]
    normalization = (
        LogNorm(*clim, clip=True)
        if scalar_options["log_scale"]
        else Normalize(*clim, clip=True)
    )
    normalized = np.asarray(normalization(render_values), dtype=float)
    rgba = np.asarray(colormaps[style.cmap](normalized, bytes=True))
    opacity_values = pv.opacity_transfer_function(opacity, 256)
    opacity_values[0] = 0
    opacity_indices = np.clip(np.rint(normalized * 255), 0, 255).astype(np.uint8)
    rgba[:, 3] = opacity_values[opacity_indices]
    rgba[~valid, 3] = 0
    rgba_name = "__batsplot_volume_rgba"
    sampled.point_data[rgba_name] = rgba
    plotter.add_volume(
        sampled,
        scalars=rgba_name,
        opacity="linear",
        show_scalar_bar=False,
        name=f"batsplot-volume-{variable}",
        render=False,
        reset_camera=True,
    )
    legend = pv.PolyData(np.zeros((2, 3)))
    legend.point_data[variable] = np.asarray(clim)
    plotter.add_mesh(
        legend,
        scalars=variable,
        opacity=0.0,
        point_size=0.0,
        cmap=style.cmap,
        clim=clim,
        log_scale=bool(scalar_options["log_scale"]),
        scalar_bar_args={"title": variable, "color": style.foreground},
        name=f"batsplot-volume-legend-{variable}",
        render=False,
        reset_camera=False,
    )
    return plotter


def save_scene(
    plotter: Any,
    path: str | Path,
    *,
    window_size: tuple[int, int] | None = None,
    close: bool = False,
) -> Path:
    """Render and save a PyVista scene, creating parent directories as needed."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.suffix.lower() != ".png":
        raise ValueError("3-D scene screenshots must use a .png extension")
    try:
        plotter.render()
        plotter.screenshot(str(destination), window_size=window_size)
    except RuntimeError:
        plotter.show(
            screenshot=str(destination),
            window_size=window_size,
            interactive=False,
            auto_close=False,
        )
    if close:
        plotter.close()
    return destination
