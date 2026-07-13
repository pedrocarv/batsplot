"""Public reading interface."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Mapping, Sequence
import warnings

from batsplot.cache import cache_path, load_dataset, save_dataset
from batsplot.catalog import PlotFile, parse_filename
from batsplot.config import Config, coerce_config
from batsplot.model import Dataset
from batsplot.readers import (
    NativePltBackend,
    PyTecplotBackend,
    TecplotBatchBackend,
    TecplotSubprocessBackend,
)
from batsplot.readers.batch import discover_tecplot_batch
from batsplot.readers.metadata import FileInfo
from batsplot.readers.native import inspect_native


def inspect(
    file: str | Path | PlotFile,
    *,
    pltview_executable: str | Path | None = None,
) -> FileInfo:
    """Inspect title, variables, units, and zones without loading field data."""
    path = (file.path if isinstance(file, PlotFile) else Path(file)).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"BATS-R-US plot file not found: {path}")
    if pltview_executable is not None:
        warnings.warn(
            "pltview_executable is deprecated; batsplot now inspects TDV112 files natively",
            DeprecationWarning,
            stacklevel=2,
        )
        from batsplot.readers.pltview import inspect_plt

        return inspect_plt(path, pltview_executable)
    return inspect_native(path)


def read(
    file: str | Path | PlotFile,
    *,
    zone: int | str | None = 0,
    variables: Sequence[str] | None = None,
    include_field: bool = False,
    include_connectivity: bool = True,
    backend: str = "auto",
    config: Config | str | Path | None = None,
    section: str | None = None,
    cache: bool = False,
    cache_dir: str | Path = ".batsplot-cache",
    refresh: bool = False,
    subprocess_python: str | Path | None = None,
    subprocess_environment: Mapping[str, str] | None = None,
    batch_executable: str | Path | None = None,
    pltview_executable: str | Path | None = None,
) -> Dataset:
    """Read a BATS-R-US Tecplot file into a backend-independent dataset."""
    plot_file: PlotFile | None = file if isinstance(file, PlotFile) else None
    path = (plot_file.path if plot_file else Path(file)).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"BATS-R-US plot file not found: {path}")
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
        include_connectivity=include_connectivity,
        config=resolved_config,
    )
    if cache and destination.exists() and not refresh:
        return load_dataset(destination)

    if backend not in {"auto", "native", "pytecplot", "subprocess", "tecplot-batch"}:
        raise ValueError(
            "backend must be 'auto', 'native', 'pytecplot', 'subprocess', or "
            "'tecplot-batch'"
        )
    configured_python = subprocess_python or os.environ.get("BATSPLOT_TECPLOT_PYTHON")
    discovered_batch = discover_tecplot_batch() if backend == "auto" else None
    if batch_executable is not None:
        if pltview_executable is None:
            raise ValueError("batch_executable also requires pltview_executable")
        batch_runtime = (Path(batch_executable), Path(pltview_executable))
    elif backend == "tecplot-batch":
        batch_runtime = discover_tecplot_batch()
        if batch_runtime is None:
            raise RuntimeError(
                "Tecplot batch tools were not found. Supply batch_executable and "
                "pltview_executable or configure BATSPLOT_TECPLOT_BATCH and BATSPLOT_PLTVIEW."
            )
    else:
        batch_runtime = discovered_batch

    if backend == "native":
        reader = NativePltBackend()
    elif batch_runtime is not None and backend in {"auto", "tecplot-batch"}:
        reader = TecplotBatchBackend(batch_runtime[0], pltview=batch_runtime[1])
    elif backend == "subprocess" or (backend == "auto" and configured_python):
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
        include_connectivity=include_connectivity,
        config=resolved_config,
        section=section,
    )
    if cache:
        save_dataset(dataset, destination)
    return dataset
