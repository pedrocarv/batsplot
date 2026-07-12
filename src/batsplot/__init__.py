"""Simple reading and plotting for BATS-R-US Tecplot output."""

from batsplot.catalog import PlotFile, RunCatalog, open_run, parse_filename
from batsplot.cache import load_dataset, save_dataset
from batsplot.config import Config, SectionSpec, SpeciesSpec
from batsplot.derived import (
    derive_number_density,
    derive_vector_magnitude,
    mass_density_to_number_density,
    vector_magnitude,
)
from batsplot.io import inspect, read
from batsplot.model import Dataset, Zone
from batsplot.styles import FieldlineStyle, Plot3DStyle, PlotStyle
from batsplot._version import __version__


def plot(*args, **kwargs):
    """Plot one scalar variable, importing Matplotlib only when needed."""
    from batsplot.plotting import plot as plot_scalar

    return plot_scalar(*args, **kwargs)


def plot_species(*args, **kwargs):
    """Plot the standard species grid, importing Matplotlib only when needed."""
    from batsplot.plotting import plot_species as plot_species_grid

    return plot_species_grid(*args, **kwargs)


def plot_variables(*args, **kwargs):
    """Plot an arbitrary scalar grid, importing Matplotlib only when needed."""
    from batsplot.workflows import plot_variables as plot_variable_grid

    return plot_variable_grid(*args, **kwargs)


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


def plot_slice(*args, **kwargs):
    """Plot a planar cut extracted from a 3-D dataset."""
    from batsplot.visualization3d import plot_slice as plot_3d_slice

    return plot_3d_slice(*args, **kwargs)


def plot_slices3d(*args, **kwargs):
    """Add orthogonal scalar slices to a PyVista scene."""
    from batsplot.visualization3d import plot_slices3d as plot_orthogonal_slices

    return plot_orthogonal_slices(*args, **kwargs)


def plot_isosurface(*args, **kwargs):
    """Add scalar isosurfaces to a PyVista scene."""
    from batsplot.visualization3d import plot_isosurface as plot_3d_isosurface

    return plot_3d_isosurface(*args, **kwargs)


def plot_fieldlines3d(*args, **kwargs):
    """Add three-dimensional magnetic field lines to a PyVista scene."""
    from batsplot.visualization3d import plot_fieldlines3d as plot_3d_fieldlines

    return plot_3d_fieldlines(*args, **kwargs)


def plot_volume(*args, **kwargs):
    """Add bounded-resolution scalar volume rendering to a PyVista scene."""
    from batsplot.visualization3d import plot_volume as plot_3d_volume

    return plot_3d_volume(*args, **kwargs)


def save_scene(*args, **kwargs):
    """Save a PyVista scene to a PNG image."""
    from batsplot.visualization3d import save_scene as save_3d_scene

    return save_3d_scene(*args, **kwargs)


__all__ = [
    "Config",
    "Dataset",
    "FieldlineStyle",
    "PlotFile",
    "Plot3DStyle",
    "PlotStyle",
    "RunCatalog",
    "SectionSpec",
    "SpeciesSpec",
    "Zone",
    "__version__",
    "add_fieldlines",
    "add_reference_body",
    "derive_number_density",
    "derive_vector_magnitude",
    "open_run",
    "inspect",
    "parse_filename",
    "plot",
    "plot_fieldlines3d",
    "plot_isosurface",
    "plot_slice",
    "plot_slices3d",
    "plot_volume",
    "plot_species",
    "plot_variables",
    "plot_series",
    "read",
    "load_dataset",
    "save_dataset",
    "save_figure",
    "save_scene",
    "mass_density_to_number_density",
    "vector_magnitude",
]
