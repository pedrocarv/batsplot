"""Extract a publication-style 2-D slice from a 3-D BATS-R-US file."""

from __future__ import annotations

import argparse
from pathlib import Path

import batsplot as bp


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--plane", choices=("x", "y", "z"), default="z")
    parser.add_argument("--value", type=float, default=0.0)
    parser.add_argument("--output", type=Path, default=Path("slice3d.png"))
    arguments = parser.parse_args()

    data = bp.read(
        arguments.input,
        variables=["density"],
        include_field=True,
        cache=True,
    )
    figure, _ = bp.plot_slice(
        data,
        "density",
        plane=arguments.plane,
        value=arguments.value,
        fieldlines=True,
        style=bp.PlotStyle(scale="log", limits=(-20.0, 20.0)),
        fieldline_style=bp.FieldlineStyle(seed_count=24),
        title=f"Density at {arguments.plane}={arguments.value:g}",
    )
    print(bp.save_figure(figure, arguments.output, close=True))


if __name__ == "__main__":
    main()
