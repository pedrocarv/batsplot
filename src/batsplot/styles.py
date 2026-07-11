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
    grid_size: int = 400
    density: float = 0.8
    color: str = "black"
    linewidth: float = 0.45
    alpha: float = 0.5
    seed_count: int | None = None
    seed_radius: float = 2.5

    def __post_init__(self) -> None:
        if self.grid_size < 2:
            raise ValueError("grid_size must be at least 2")
        if self.seed_count is not None and self.seed_count <= 0:
            raise ValueError("seed_count must be positive or None")

