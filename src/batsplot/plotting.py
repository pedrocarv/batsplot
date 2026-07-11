"""Matplotlib plotting functions for normalized batsplot datasets."""

from __future__ import annotations

from pathlib import Path
from typing import Mapping, Sequence
import warnings

import matplotlib.colors as colors
import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Wedge
import matplotlib.tri as mtri
import numpy as np

from batsplot.config import Config, coerce_config
from batsplot.catalog import RunCatalog
from batsplot.io import read
from batsplot.model import Dataset, Zone


def _triangles(connectivity: np.ndarray) -> np.ndarray:
    if connectivity.shape[1] == 3:
        return connectivity
    if connectivity.shape[1] == 4:
        return np.vstack((connectivity[:, [0, 1, 2]], connectivity[:, [0, 2, 3]]))
    raise ValueError("Only triangular and quadrilateral finite-element zones are supported")


def _norm(values: np.ndarray, scale: str):
    finite = values[np.isfinite(values)]
    if finite.size == 0 or finite.min() == finite.max():
        return None
    use_log = scale == "log" or (scale == "auto" and finite.min() > 0)
    if use_log:
        positive = finite[finite > 0]
        if positive.size:
            return colors.LogNorm(float(positive.min()), float(positive.max()))
    return colors.Normalize(float(finite.min()), float(finite.max()))


def add_reference_body(ax: Axes, *, radii: Sequence[float] = (2.5, 1.0)) -> None:
    for radius in radii:
        if np.isclose(radius, 1.0):
            ax.add_patch(Wedge((0, 0), radius, 90, 270, facecolor="white", zorder=4))
            ax.add_patch(Wedge((0, 0), radius, -90, 90, facecolor="black", zorder=4))
            ax.add_patch(Circle((0, 0), radius, fill=False, edgecolor="white", zorder=4.1))
        else:
            ax.add_patch(
                Circle((0, 0), radius, facecolor="0.35", edgecolor="white", zorder=4)
            )


def add_fieldlines(
    ax: Axes,
    dataset: Dataset,
    *,
    zone: int | str = 0,
    config: Config | None = None,
    grid_size: int = 400,
    density: float = 0.8,
    color: str = "black",
    linewidth: float = 0.45,
    alpha: float = 0.5,
    seed_count: int | None = None,
    seed_radius: float = 2.5,
) -> object | None:
    """Interpolate and draw the configured in-plane magnetic field."""
    config = coerce_config(config)
    selected = dataset.zone(zone)
    if dataset.section is None:
        raise ValueError("A section is required to choose field components")
    section = config.section(dataset.section)
    if section.field is None:
        warnings.warn(f"No vector field is configured for section {dataset.section!r}")
        return None
    if selected.connectivity is None:
        warnings.warn("Field-line overlays currently require a finite-element cut zone")
        return None

    x, y, _, _ = _coordinates(dataset, selected, config)
    component_names = tuple(config.canonical_name(name) for name in section.field)
    try:
        field_x = np.asarray(selected[component_names[0]], dtype=float).ravel()
        field_y = np.asarray(selected[component_names[1]], dtype=float).ravel()
    except KeyError:
        warnings.warn(
            "Field-line variables were not loaded; read the file without a variable filter "
            f"or include {section.field!r}"
        )
        return None

    flat_x = x.ravel()
    flat_y = y.ravel()
    triangulation = mtri.Triangulation(
        flat_x, flat_y, _triangles(selected.connectivity)
    )
    try:
        interpolate_x = mtri.LinearTriInterpolator(triangulation, field_x)
        interpolate_y = mtri.LinearTriInterpolator(triangulation, field_y)
    except (RuntimeError, ValueError):
        finite = (
            np.isfinite(flat_x)
            & np.isfinite(flat_y)
            & np.isfinite(field_x)
            & np.isfinite(field_y)
        )
        unique_coordinates, unique_indices = np.unique(
            np.column_stack((flat_x[finite], flat_y[finite])),
            axis=0,
            return_index=True,
        )
        if unique_coordinates.shape[0] < 3:
            warnings.warn("Field-line interpolation needs at least three unique points")
            return None
        triangulation = mtri.Triangulation(
            unique_coordinates[:, 0], unique_coordinates[:, 1]
        )
        flat_mask = mtri.TriAnalyzer(triangulation).get_flat_tri_mask(
            min_circle_ratio=1.0e-12
        )
        if flat_mask is not None:
            triangulation.set_mask(flat_mask)
        interpolate_x = mtri.LinearTriInterpolator(
            triangulation, field_x[finite][unique_indices]
        )
        interpolate_y = mtri.LinearTriInterpolator(
            triangulation, field_y[finite][unique_indices]
        )
    try:
        xi = np.linspace(float(np.nanmin(x)), float(np.nanmax(x)), grid_size)
        yi = np.linspace(float(np.nanmin(y)), float(np.nanmax(y)), grid_size)
        grid_x, grid_y = np.meshgrid(xi, yi)
        u = np.ma.filled(interpolate_x(grid_x, grid_y), np.nan)
        v = np.ma.filled(interpolate_y(grid_x, grid_y), np.nan)
    except (RuntimeError, ValueError) as exc:
        warnings.warn(f"Could not interpolate field lines: {exc}")
        return None
    if not np.isfinite(u).any() or not np.isfinite(v).any():
        warnings.warn("The interpolated field contains no finite vectors")
        return None

    start_points = None
    if seed_count is not None:
        if seed_count <= 0:
            raise ValueError("seed_count must be positive or None")
        angles = np.linspace(0, 2 * np.pi, seed_count, endpoint=False)
        start_points = np.column_stack(
            (seed_radius * np.cos(angles), seed_radius * np.sin(angles))
        )
    return ax.streamplot(
        xi,
        yi,
        u,
        v,
        density=1.0 if start_points is not None else density,
        start_points=start_points,
        color=colors.to_rgba(color, alpha),
        linewidth=linewidth,
        arrowstyle="-",
        integration_direction="both",
        broken_streamlines=False,
        maxlength=5.0,
        zorder=3,
    )


def _coordinates(dataset: Dataset, zone: Zone, config: Config) -> tuple[np.ndarray, np.ndarray, str, str]:
    if dataset.section is None:
        raise ValueError("A section is required to choose plot coordinates")
    spec = config.section(dataset.section)
    x_name, y_name = (config.canonical_name(name) for name in spec.coordinates)
    return np.asarray(zone[x_name]), np.asarray(zone[y_name]), *spec.labels


def plot(
    dataset: Dataset,
    variable: str,
    *,
    zone: int | str = 0,
    ax: Axes | None = None,
    config: Config | None = None,
    cmap: str = "turbo",
    scale: str = "auto",
    limits: tuple[float, float] | None = (-20.0, 20.0),
    colorbar: bool = True,
    reference_body: bool = True,
    fieldlines: bool = False,
    fieldline_options: Mapping[str, object] | None = None,
) -> tuple[Figure, Axes]:
    """Plot one scalar variable from a 2-D cut."""
    if scale not in {"auto", "linear", "log"}:
        raise ValueError("scale must be 'auto', 'linear', or 'log'")
    config = coerce_config(config)
    selected = dataset.zone(zone)
    values = np.asarray(selected[variable], dtype=float)
    x, y, xlabel, ylabel = _coordinates(dataset, selected, config)
    if ax is None:
        figure, ax = plt.subplots(figsize=(7, 6), constrained_layout=True)
    else:
        figure = ax.figure

    normalization = _norm(values.ravel(), scale)
    if selected.connectivity is not None:
        triangulation = mtri.Triangulation(x.ravel(), y.ravel(), _triangles(selected.connectivity))
        artist = ax.tripcolor(
            triangulation,
            np.ma.masked_invalid(values.ravel()),
            shading="gouraud",
            cmap=cmap,
            norm=normalization,
            rasterized=True,
        )
    else:
        artist = ax.pcolormesh(x, y, np.ma.masked_invalid(values), cmap=cmap, norm=normalization)

    if colorbar:
        figure.colorbar(artist, ax=ax, pad=0.02).set_label(variable)
    ax.set(title=variable, xlabel=xlabel, ylabel=ylabel, aspect="equal")
    if limits is not None:
        ax.set_xlim(*limits)
        ax.set_ylim(*limits)
    if reference_body:
        add_reference_body(ax)
    if fieldlines:
        add_fieldlines(
            ax,
            dataset,
            zone=zone,
            config=config,
            **dict(fieldline_options or {}),
        )
    return figure, ax


def plot_species(
    dataset: Dataset,
    *,
    species: Sequence[str] = ("H+", "N+", "O+"),
    quantities: Sequence[str] = ("density", "pressure"),
    config: Config | None = None,
    figsize: tuple[float, float] | None = None,
    **plot_options: object,
) -> tuple[Figure, np.ndarray]:
    """Plot a grid of species and quantities using the standard aliases."""
    config = coerce_config(config)
    figure, axes = plt.subplots(
        len(quantities),
        len(species),
        figsize=figsize or (5.2 * len(species), 4.5 * len(quantities)),
        constrained_layout=True,
        squeeze=False,
    )
    zone = dataset.zone(0)
    for row, quantity in enumerate(quantities):
        for column, name in enumerate(species):
            variable = f"{quantity}.{name}"
            values = zone[variable]
            if quantity == "density":
                values = values / config.species[name].mass_amu
                temporary_arrays = dict(zone.arrays)
                temporary_arrays[variable] = values
                temporary_zone = Zone(
                    zone.name,
                    temporary_arrays,
                    zone.connectivity,
                    zone.dimensions,
                    zone.zone_type,
                    zone.original_names,
                )
                temporary = Dataset(
                    dataset.path,
                    dataset.title,
                    (temporary_zone,),
                    dataset.section,
                    dataset.metadata,
                )
            else:
                temporary = dataset
            plot(
                temporary,
                variable,
                ax=axes[row, column],
                config=config,
                **plot_options,
            )
    figure.suptitle(f"{dataset.title} | {dataset.path.name}")
    return figure, axes


def plot_series(
    catalog: RunCatalog,
    variable: str,
    output_dir: str | Path,
    *,
    section: str,
    var_id: int | None = None,
    time_steps: Sequence[int] | None = None,
    dump_index: int | None = None,
    overwrite: bool = False,
    close: bool = True,
    read_options: Mapping[str, object] | None = None,
    plot_options: Mapping[str, object] | None = None,
) -> list[Path]:
    """Read and save one scalar plot for each matching file in a run."""
    records = catalog.files(section=section, var_id=var_id, dump_index=dump_index)
    if time_steps is not None:
        requested = set(time_steps)
        records = [record for record in records if record.time_step in requested]
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for record in records:
        output = destination / f"{record.path.stem}-{variable.replace('.', '_')}.png"
        if output.exists() and not overwrite:
            saved.append(output)
            continue
        current_plot_options = dict(plot_options or {})
        current_read_options = dict(read_options or {})
        if current_plot_options.get("fieldlines"):
            current_read_options.setdefault("include_field", True)
        dataset = read(record, variables=[variable], **current_read_options)
        figure, _ = plot(dataset, variable, **current_plot_options)
        figure.savefig(output, dpi=300, bbox_inches="tight")
        if close:
            plt.close(figure)
        saved.append(output)
    return saved
