"""Matplotlib plotting functions for normalized batsplot datasets."""

from __future__ import annotations

from typing import Sequence

import matplotlib.colors as colors
import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Wedge
import matplotlib.tri as mtri
import numpy as np

from batsplot.config import Config, coerce_config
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

