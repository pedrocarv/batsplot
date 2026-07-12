"""Higher-level scientific plotting recipes."""

from __future__ import annotations

from collections import defaultdict
import math
from typing import Mapping, Sequence

import numpy as np

from batsplot.config import Config, coerce_config
from batsplot.model import Dataset
from batsplot.styles import FieldlineStyle, PlotStyle


def plot_variables(
    dataset: Dataset,
    variables: Sequence[str],
    *,
    columns: int = 3,
    zone: int | str = 0,
    config: Config | None = None,
    style: PlotStyle | None = None,
    fieldlines: bool = False,
    fieldline_style: FieldlineStyle | None = None,
    titles: Mapping[str, str] | None = None,
    colorbar_labels: Mapping[str, str] | None = None,
    norm_groups: Mapping[str, str] | None = None,
    group_labels: Mapping[str, str] | None = None,
    shared_colorbars: bool = False,
    figsize: tuple[float, float] | None = None,
    plot_options: Mapping[str, object] | None = None,
):
    """Plot arbitrary scalar variables in a reusable 2-D panel grid.

    Variables assigned the same value in ``norm_groups`` use an identical
    normalization. With ``shared_colorbars=True``, each such group also uses
    one colorbar spanning its member panels.
    """
    if not variables:
        raise ValueError("variables must contain at least one variable name")
    if columns <= 0:
        raise ValueError("columns must be positive")

    import matplotlib.pyplot as plt

    from batsplot.plotting import (
        _norm,
        _prepare_field,
        _prepare_geometry,
        plot,
    )

    config = coerce_config(config)
    style = style or PlotStyle()
    selected = dataset.zone(zone)
    for variable in variables:
        if variable not in selected.arrays:
            raise KeyError(
                f"Variable {variable!r} not found. Available: "
                f"{', '.join(selected.variables)}"
            )

    rows = math.ceil(len(variables) / columns)
    figure, axes = plt.subplots(
        rows,
        columns,
        figsize=figsize or (5.2 * columns, 4.5 * rows),
        constrained_layout=True,
        squeeze=False,
    )
    geometry = _prepare_geometry(dataset, selected, config)
    options = dict(plot_options or {})
    scale = str(options.get("scale", style.scale))
    for managed in ("ax", "zone", "norm", "title", "colorbar_label", "colorbar"):
        options.pop(managed, None)
    options.pop("fieldlines", None)
    options.pop("fieldline_style", None)

    groups = dict(norm_groups or {})
    grouped_variables: dict[str, list[str]] = defaultdict(list)
    for variable in variables:
        if variable in groups:
            grouped_variables[groups[variable]].append(variable)
    group_norms = {
        group: _norm(
            np.concatenate([np.asarray(selected[name], dtype=float).ravel() for name in names]),
            scale,
        )
        for group, names in grouped_variables.items()
    }

    prepared_field = None
    if fieldlines and dataset.section is not None:
        section = config.section(dataset.section)
        if section.field is not None and selected.connectivity is not None:
            field_options = dict(options.get("fieldline_options") or {})
            grid_size = int(
                field_options.get(
                    "grid_size", (fieldline_style or FieldlineStyle()).grid_size
                )
            )
            prepared_field = _prepare_field(
                dataset,
                selected,
                section.field,
                config,
                geometry,
                grid_size,
                str(
                    field_options.get(
                        "interpolation",
                        (fieldline_style or FieldlineStyle()).interpolation,
                    )
                ),
                int(
                    field_options.get(
                        "smoothing", (fieldline_style or FieldlineStyle()).smoothing
                    )
                ),
            )

    axes_by_group: dict[str, list[object]] = defaultdict(list)
    first_artist_by_group: dict[str, object] = {}
    for index, variable in enumerate(variables):
        ax = axes.flat[index]
        group = groups.get(variable)
        unit = selected.units.get(variable)
        label = (colorbar_labels or {}).get(variable)
        if label is None:
            label = f"{variable} [{unit}]" if unit else variable
        plot(
            dataset,
            variable,
            zone=zone,
            ax=ax,
            config=config,
            style=style,
            fieldlines=fieldlines,
            fieldline_style=fieldline_style,
            norm=group_norms.get(group),
            colorbar=not (shared_colorbars and group is not None),
            title=(titles or {}).get(variable, variable),
            colorbar_label=label,
            _geometry=geometry,
            _prepared_field=prepared_field,
            **options,
        )
        if group is not None:
            axes_by_group[group].append(ax)
            if ax.collections:
                first_artist_by_group.setdefault(group, ax.collections[0])

    for index in range(len(variables), axes.size):
        axes.flat[index].set_visible(False)

    if shared_colorbars:
        for group, group_axes in axes_by_group.items():
            artist = first_artist_by_group.get(group)
            if artist is None:
                continue
            colorbar = figure.colorbar(
                artist,
                ax=group_axes,
                orientation="horizontal",
                pad=0.08,
                fraction=0.045,
                aspect=35,
            )
            colorbar.set_label((group_labels or {}).get(group, group))
    figure.suptitle(f"{dataset.title} | {dataset.path.name}")
    return figure, axes


__all__ = ["plot_variables"]
