"""Public reading interface."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from batsplot.catalog import PlotFile, parse_filename
from batsplot.config import Config, coerce_config
from batsplot.model import Dataset
from batsplot.readers import PyTecplotBackend


def read(
    file: str | Path | PlotFile,
    *,
    zone: int | str | None = 0,
    variables: Sequence[str] | None = None,
    backend: str = "auto",
    config: Config | str | Path | None = None,
    section: str | None = None,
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
    if backend not in {"auto", "pytecplot"}:
        raise ValueError("backend must currently be 'auto' or 'pytecplot'")
    return PyTecplotBackend().read(
        path,
        zone=zone,
        variables=variables,
        config=resolved_config,
        section=section,
    )

