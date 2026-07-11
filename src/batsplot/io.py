"""Public reading interface."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Mapping, Sequence

from batsplot.cache import cache_path, load_dataset, save_dataset
from batsplot.catalog import PlotFile, parse_filename
from batsplot.config import Config, coerce_config
from batsplot.model import Dataset
from batsplot.readers import PyTecplotBackend, TecplotSubprocessBackend


def read(
    file: str | Path | PlotFile,
    *,
    zone: int | str | None = 0,
    variables: Sequence[str] | None = None,
    include_field: bool = False,
    backend: str = "auto",
    config: Config | str | Path | None = None,
    section: str | None = None,
    cache: bool = False,
    cache_dir: str | Path = ".batsplot-cache",
    refresh: bool = False,
    subprocess_python: str | Path | None = None,
    subprocess_environment: Mapping[str, str] | None = None,
) -> Dataset:
    """Read a BATS-R-US Tecplot file into a backend-independent dataset."""
    plot_file: PlotFile | None = file if isinstance(file, PlotFile) else None
    path = plot_file.path if plot_file else Path(file)
    if section is None:
        if plot_file is not None:
            section = plot_file.section
        else:
            try:
                section = parse_filename(path).section
            except ValueError:
                section = None

    resolved_config = coerce_config(config)
    expanded_variables = list(variables) if variables is not None else None
    if expanded_variables is not None and section in resolved_config.sections:
        section_spec = resolved_config.section(section)
        required = list(section_spec.coordinates)
        if include_field and section_spec.field:
            required.extend(section_spec.field)
        for coordinate in required:
            if coordinate not in expanded_variables:
                expanded_variables.append(coordinate)

    destination = cache_path(
        path,
        cache_dir=cache_dir,
        zone=zone,
        variables=expanded_variables,
        config=resolved_config,
    )
    if cache and destination.exists() and not refresh:
        return load_dataset(destination)

    if backend not in {"auto", "pytecplot", "subprocess"}:
        raise ValueError("backend must be 'auto', 'pytecplot', or 'subprocess'")
    configured_python = subprocess_python or os.environ.get("BATSPLOT_TECPLOT_PYTHON")
    if backend == "subprocess" or (backend == "auto" and configured_python):
        if configured_python is None:
            raise ValueError(
                "The subprocess backend needs subprocess_python or the "
                "BATSPLOT_TECPLOT_PYTHON environment variable"
            )
        reader = TecplotSubprocessBackend(
            configured_python,
            environment=subprocess_environment,
        )
    else:
        reader = PyTecplotBackend()

    dataset = reader.read(
        path,
        zone=zone,
        variables=expanded_variables,
        config=resolved_config,
        section=section,
    )
    if cache:
        save_dataset(dataset, destination)
    return dataset
