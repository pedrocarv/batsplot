"""Simple reading and plotting for BATS-R-US Tecplot output."""

from batsplot.catalog import PlotFile, RunCatalog, open_run, parse_filename
from batsplot.config import Config, SectionSpec, SpeciesSpec
from batsplot.io import read
from batsplot.model import Dataset, Zone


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

__all__ = [
    "Config",
    "Dataset",
    "PlotFile",
    "RunCatalog",
    "SectionSpec",
    "SpeciesSpec",
    "Zone",
    "add_reference_body",
    "open_run",
    "parse_filename",
    "plot",
    "plot_species",
    "read",
]

__version__ = "0.1.0"
