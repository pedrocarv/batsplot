"""Simple reading and plotting for BATS-R-US Tecplot output."""

from batsplot.catalog import PlotFile, RunCatalog, open_run, parse_filename
from batsplot.cache import load_dataset, save_dataset
from batsplot.config import Config, SectionSpec, SpeciesSpec
from batsplot.io import inspect, read
from batsplot.model import Dataset, Zone
from batsplot.styles import FieldlineStyle, PlotStyle


def plot(*args, **kwargs):
    """Plot one scalar variable, importing Matplotlib only when needed."""
    from batsplot.plotting import plot as plot_scalar

    return plot_scalar(*args, **kwargs)


def plot_species(*args, **kwargs):
    """Plot the standard species grid, importing Matplotlib only when needed."""
    from batsplot.plotting import plot_species as plot_species_grid

    return plot_species_grid(*args, **kwargs)


def add_reference_body(*args, **kwargs):
    """Add the reference body overlay to an existing Matplotlib axes."""
    from batsplot.plotting import add_reference_body as add_body

    return add_body(*args, **kwargs)


def add_fieldlines(*args, **kwargs):
    """Add the configured in-plane magnetic field to an axes."""
    from batsplot.plotting import add_fieldlines as add_lines

    return add_lines(*args, **kwargs)


def plot_series(*args, **kwargs):
    """Create scalar plots for a filtered sequence of run files."""
    from batsplot.plotting import plot_series as plot_run_series

    return plot_run_series(*args, **kwargs)


def save_figure(*args, **kwargs):
    """Save a figure with batsplot's publication-oriented defaults."""
    from batsplot.plotting import save_figure as save_plot_figure

    return save_plot_figure(*args, **kwargs)


__all__ = [
    "Config",
    "Dataset",
    "FieldlineStyle",
    "PlotFile",
    "PlotStyle",
    "RunCatalog",
    "SectionSpec",
    "SpeciesSpec",
    "Zone",
    "add_fieldlines",
    "add_reference_body",
    "open_run",
    "inspect",
    "parse_filename",
    "plot",
    "plot_species",
    "plot_series",
    "read",
    "load_dataset",
    "save_dataset",
    "save_figure",
]

__version__ = "0.1.0"
