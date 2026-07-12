"""Typed style objects for repeatable plots."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PlotStyle:
    cmap: str = "turbo"
    scale: str = "auto"
    limits: tuple[float, float] | None = (-20.0, 20.0)
    figsize: tuple[float, float] = (7.0, 6.0)
    colorbar: bool = True
    reference_body: bool = True
    reference_radii: tuple[float, ...] = (2.5, 1.0)

    def __post_init__(self) -> None:
        if self.scale not in {"auto", "linear", "log"}:
            raise ValueError("scale must be 'auto', 'linear', or 'log'")


@dataclass(frozen=True, slots=True)
class FieldlineStyle:
    grid_size: int = 600
    interpolation: str = "linear"
    smoothing: int = 2
    density: float = 0.8
    color: str = "black"
    linewidth: float = 0.45
    alpha: float = 0.5
    seed_count: int | None = None
    seed_radius: float = 2.5
    integration_step: float | None = None
    max_length: float | None = None

    def __post_init__(self) -> None:
        if self.grid_size < 2:
            raise ValueError("grid_size must be at least 2")
        if self.interpolation not in {"linear", "cubic"}:
            raise ValueError("interpolation must be 'linear' or 'cubic'")
        if self.smoothing < 0:
            raise ValueError("smoothing must be zero or greater")
        if self.seed_count is not None and self.seed_count <= 0:
            raise ValueError("seed_count must be positive or None")
        if self.integration_step is not None and self.integration_step <= 0:
            raise ValueError("integration_step must be positive or None")
        if self.max_length is not None and self.max_length <= 0:
            raise ValueError("max_length must be positive or None")


@dataclass(frozen=True, slots=True)
class Plot3DStyle:
    """Shared presentation options for PyVista-powered 3-D scenes."""

    cmap: str = "turbo"
    scale: str = "auto"
    clim: tuple[float, float] | None = None
    background: str = "white"
    foreground: str = "black"
    window_size: tuple[int, int] = (1200, 900)
    show_axes: bool = True
    reference_body: bool = True
    reference_radius: float = 1.0
    camera_position: str | tuple[object, object, object] = "iso"

    def __post_init__(self) -> None:
        if self.scale not in {"auto", "linear", "log"}:
            raise ValueError("scale must be 'auto', 'linear', or 'log'")
        if len(self.window_size) != 2 or min(self.window_size) <= 0:
            raise ValueError("window_size must contain two positive integers")
        if self.reference_radius <= 0:
            raise ValueError("reference_radius must be positive")
