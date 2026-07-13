"""Public reading interface."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from batsplot.cache import cache_path, load_dataset, save_dataset
from batsplot.catalog import PlotFile, parse_filename
from batsplot.config import Config, coerce_config
from batsplot.model import Dataset
from batsplot.readers import NativePltBackend
from batsplot.readers.metadata import FileInfo
from batsplot.readers.native import inspect_native


def inspect(file: str | Path | PlotFile) -> FileInfo:
    """Inspect title, variables, units, and zones without loading field data."""
    path = (file.path if isinstance(file, PlotFile) else Path(file)).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"BATS-R-US plot file not found: {path}")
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

    if backend in {"pytecplot", "subprocess", "tecplot-batch"}:
        raise ValueError(
            f"The {backend!r} compatibility backend was removed after native-reader "
            "validation; use backend='native'"
        )
    if backend not in {"auto", "native"}:
        raise ValueError("backend must be 'auto' or 'native'")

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

    reader = NativePltBackend()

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
