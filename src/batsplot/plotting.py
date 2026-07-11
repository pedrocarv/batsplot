"""Matplotlib plotting functions for normalized batsplot datasets."""

from __future__ import annotations

from dataclasses import dataclass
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
from batsplot.styles import FieldlineStyle, PlotStyle


_DEFAULT = object()


@dataclass(frozen=True, slots=True)
class _PlotGeometry:
    """Coordinate and mesh objects that can be shared by sibling panels."""

    x: np.ndarray
    y: np.ndarray
    xlabel: str
    ylabel: str
    triangulation: mtri.Triangulation | None


@dataclass(frozen=True, slots=True)
class _PreparedField:
    """A magnetic field interpolated once onto a regular plotting grid."""

    xi: np.ndarray
    yi: np.ndarray
    u: np.ndarray
    v: np.ndarray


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
    style: FieldlineStyle | None = None,
    grid_size: int | None = None,
    density: float | None = None,
    color: str | None = None,
    linewidth: float | None = None,
    alpha: float | None = None,
    seed_count: int | None = None,
    seed_radius: float | None = None,
    _geometry: _PlotGeometry | None = None,
    _prepared: _PreparedField | None = None,
) -> object | None:
    """Interpolate and draw the configured in-plane magnetic field."""
    config = coerce_config(config)
    style = style or FieldlineStyle()
    grid_size = style.grid_size if grid_size is None else grid_size
    density = style.density if density is None else density
    color = style.color if color is None else color
    linewidth = style.linewidth if linewidth is None else linewidth
    alpha = style.alpha if alpha is None else alpha
    seed_count = style.seed_count if seed_count is None else seed_count
    seed_radius = style.seed_radius if seed_radius is None else seed_radius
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

    geometry = _geometry or _prepare_geometry(dataset, selected, config)
    prepared = _prepared
    if prepared is None:
        prepared = _prepare_field(dataset, selected, section.field, config, geometry, grid_size)
    if prepared is None:
        return None

    xi, yi, u, v = prepared.xi, prepared.yi, prepared.u, prepared.v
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


def _prepare_field(
    dataset: Dataset,
    zone: Zone,
    field_names: tuple[str, str],
    config: Config,
    geometry: _PlotGeometry,
    grid_size: int,
) -> _PreparedField | None:
    """Interpolate a configured vector field for reuse on one or more axes."""
    component_names = tuple(config.canonical_name(name) for name in field_names)
    try:
        field_x = np.asarray(zone[component_names[0]], dtype=float).ravel()
        field_y = np.asarray(zone[component_names[1]], dtype=float).ravel()
    except KeyError:
        warnings.warn(
            "Field-line variables were not loaded; read the file without a variable filter "
            f"or include {field_names!r}"
        )
        return None

    flat_x = geometry.x.ravel()
    flat_y = geometry.y.ravel()
    triangulation = geometry.triangulation
    if triangulation is None:
        warnings.warn("Field-line overlays currently require a finite-element cut zone")
        return None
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
        xi = np.linspace(float(np.nanmin(geometry.x)), float(np.nanmax(geometry.x)), grid_size)
        yi = np.linspace(float(np.nanmin(geometry.y)), float(np.nanmax(geometry.y)), grid_size)
        grid_x, grid_y = np.meshgrid(xi, yi)
        u = np.ma.filled(interpolate_x(grid_x, grid_y), np.nan)
        v = np.ma.filled(interpolate_y(grid_x, grid_y), np.nan)
    except (RuntimeError, ValueError) as exc:
        warnings.warn(f"Could not interpolate field lines: {exc}")
        return None
    return _PreparedField(xi=xi, yi=yi, u=u, v=v)


def _coordinates(dataset: Dataset, zone: Zone, config: Config) -> tuple[np.ndarray, np.ndarray, str, str]:
    if dataset.section is None:
        raise ValueError("A section is required to choose plot coordinates")
    spec = config.section(dataset.section)
    if len(spec.coordinates) != 2 or len(spec.labels) != 2:
        raise ValueError(
            f"Section {dataset.section!r} is {len(spec.coordinates)}-D; "
            "scalar plots currently require a 2-D cut"
        )
    x_name, y_name = (config.canonical_name(name) for name in spec.coordinates)
    return np.asarray(zone[x_name]), np.asarray(zone[y_name]), *spec.labels


def _prepare_geometry(dataset: Dataset, zone: Zone, config: Config) -> _PlotGeometry:
    x, y, xlabel, ylabel = _coordinates(dataset, zone, config)
    triangulation = None
    if zone.connectivity is not None:
        triangulation = mtri.Triangulation(
            x.ravel(), y.ravel(), _triangles(zone.connectivity)
        )
    return _PlotGeometry(x, y, xlabel, ylabel, triangulation)


def plot(
    dataset: Dataset,
    variable: str,
    *,
    zone: int | str = 0,
    ax: Axes | None = None,
    config: Config | None = None,
    style: PlotStyle | None = None,
    cmap: str | None = None,
    scale: str | None = None,
    limits: tuple[float, float] | None | object = _DEFAULT,
    colorbar: bool | None = None,
    reference_body: bool | None = None,
    fieldlines: bool = False,
    fieldline_style: FieldlineStyle | None = None,
    fieldline_options: Mapping[str, object] | None = None,
    norm: colors.Normalize | None = None,
    title: str | None = None,
    colorbar_label: str | None = None,
    _geometry: _PlotGeometry | None = None,
    _prepared_field: _PreparedField | None = None,
) -> tuple[Figure, Axes]:
    """Plot one scalar variable from a 2-D cut."""
    style = style or PlotStyle()
    cmap = style.cmap if cmap is None else cmap
    scale = style.scale if scale is None else scale
    resolved_limits = style.limits if limits is _DEFAULT else limits
    colorbar = style.colorbar if colorbar is None else colorbar
    reference_body = style.reference_body if reference_body is None else reference_body
    if scale not in {"auto", "linear", "log"}:
        raise ValueError("scale must be 'auto', 'linear', or 'log'")
    config = coerce_config(config)
    selected = dataset.zone(zone)
    values = np.asarray(selected[variable], dtype=float)
    geometry = _geometry or _prepare_geometry(dataset, selected, config)
    x, y = geometry.x, geometry.y
    if ax is None:
        figure, ax = plt.subplots(figsize=style.figsize, constrained_layout=True)
    else:
        figure = ax.figure

    normalization = norm if norm is not None else _norm(values.ravel(), scale)
    if selected.connectivity is not None:
        artist = ax.tripcolor(
            geometry.triangulation,
            np.ma.masked_invalid(values.ravel()),
            shading="gouraud",
            cmap=cmap,
            norm=normalization,
            rasterized=True,
        )
    else:
        artist = ax.pcolormesh(x, y, np.ma.masked_invalid(values), cmap=cmap, norm=normalization)

    if colorbar:
        figure.colorbar(artist, ax=ax, pad=0.02).set_label(colorbar_label or variable)
    ax.set(
        title=title or variable,
        xlabel=geometry.xlabel,
        ylabel=geometry.ylabel,
        aspect="equal",
    )
    if resolved_limits is not None:
        ax.set_xlim(*resolved_limits)
        ax.set_ylim(*resolved_limits)
    if reference_body:
        add_reference_body(ax, radii=style.reference_radii)
    if fieldlines:
        add_fieldlines(
            ax,
            dataset,
            zone=zone,
            config=config,
            style=fieldline_style,
            _geometry=geometry,
            _prepared=_prepared_field,
            **dict(fieldline_options or {}),
        )
    return figure, ax


def plot_species(
    dataset: Dataset,
    *,
    species: Sequence[str] = ("H+", "N+", "O+"),
    quantities: Sequence[str] = ("density", "pressure"),
    config: Config | None = None,
    style: PlotStyle | None = None,
    fieldline_style: FieldlineStyle | None = None,
    figsize: tuple[float, float] | None = None,
    shared_colorbars: bool = True,
    **plot_options: object,
) -> tuple[Figure, np.ndarray]:
    """Plot a grid of species and quantities using the standard aliases."""
    config = coerce_config(config)
    style = style or PlotStyle()
    figure, axes = plt.subplots(
        len(quantities),
        len(species),
        figsize=figsize or (5.2 * len(species), 4.5 * len(quantities)),
        constrained_layout=True,
        squeeze=False,
    )
    zone = dataset.zone(0)
    geometry = _prepare_geometry(dataset, zone, config)
    prepared: dict[tuple[str, str], np.ndarray] = {}
    for quantity in quantities:
        for name in species:
            variable = f"{quantity}.{name}"
            values = np.asarray(zone[variable], dtype=float)
            if quantity == "density":
                values = values / config.species[name].mass_amu
            prepared[(quantity, name)] = values

    scale = str(plot_options.get("scale", style.scale))
    shared_norms = {
        quantity: _norm(
            np.concatenate(
                [prepared[(quantity, name)].ravel() for name in species]
            ),
            scale,
        )
        for quantity in quantities
    }
    panel_options = dict(plot_options)
    for managed_option in ("colorbar", "norm", "title", "colorbar_label"):
        panel_options.pop(managed_option, None)
    prepared_field = None
    if panel_options.get("fieldlines"):
        section = config.section(dataset.section) if dataset.section is not None else None
        if section is not None and section.field is not None and zone.connectivity is not None:
            fieldline_options = dict(panel_options.get("fieldline_options") or {})
            grid_size = int(
                fieldline_options.get(
                    "grid_size",
                    (fieldline_style or FieldlineStyle()).grid_size,
                )
            )
            prepared_field = _prepare_field(
                dataset, zone, section.field, config, geometry, grid_size
            )
    for row, quantity in enumerate(quantities):
        row_artists = []
        for column, name in enumerate(species):
            variable = f"{quantity}.{name}"
            temporary_arrays = dict(zone.arrays)
            temporary_arrays[variable] = prepared[(quantity, name)]
            temporary_units = dict(zone.units)
            if quantity == "density":
                temporary_units[variable] = "cm$^{-3}$"
            temporary_zone = Zone(
                name=zone.name,
                arrays=temporary_arrays,
                connectivity=zone.connectivity,
                dimensions=zone.dimensions,
                zone_type=zone.zone_type,
                original_names=zone.original_names,
                units=temporary_units,
                value_locations=zone.value_locations,
            )
            temporary = Dataset(
                path=dataset.path,
                title=dataset.title,
                zones=(temporary_zone,),
                section=dataset.section,
                metadata=dataset.metadata,
            )
            label = "Number density [cm$^{-3}$]" if quantity == "density" else "Pressure [nPa]"
            plot(
                temporary,
                variable,
                ax=axes[row, column],
                config=config,
                style=style,
                fieldline_style=fieldline_style,
                norm=shared_norms[quantity] if shared_colorbars else None,
                colorbar=not shared_colorbars,
                title=f"{name} {quantity.capitalize()}",
                colorbar_label=label,
                _geometry=geometry,
                _prepared_field=prepared_field,
                **panel_options,
            )
            row_artists.append(axes[row, column].collections[0])
        if shared_colorbars:
            colorbar = figure.colorbar(
                row_artists[0], ax=axes[row, :], pad=0.02, fraction=0.035
            )
            colorbar.set_label(
                "Number density [cm$^{-3}$]"
                if quantity == "density"
                else "Pressure [nPa]"
            )
    figure.suptitle(f"{dataset.title} | {dataset.path.name}")
    return figure, axes


def save_figure(
    figure: Figure,
    path: str | Path,
    *,
    dpi: int = 300,
    close: bool = False,
) -> Path:
    """Save a figure, creating parent directories as needed."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(destination, dpi=dpi, bbox_inches="tight")
    if close:
        plt.close(figure)
    return destination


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
